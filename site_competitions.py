"""Compact Home calendar backed by the original FDR renderer and live export."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import os

import site_fdr
from fpl_fdr.render import calendar_table, rolling_table
from fpl_fdr.schedule import validate, instant

ALLOWED = ("EUROPE", "FA_CUP", "LEAGUE_CUP", "CHAMPIONSHIP", "INTERNATIONAL",
           "CLUB_WORLD_CUP", "COMMUNITY_SHIELD", "BREAK")


def render_window(payload, fixtures, teams, start, now=None):
    """Validate the same canonical fixture sides used by the planner before rendering."""
    now = now or datetime.now(timezone.utc)
    if type(start) is not int or not 1 <= start <= 38:
        raise ValueError("Invalid gameweek")
    weeks = list(range(start, min(start + 5, 39)))
    verified = site_fdr.validated_rows(payload, fixtures, teams, now)
    expected = {(int(f["id"]), int(f[side]))
                for f in fixtures if f.get("event") in weeks
                and not f.get("started") and not f.get("finished")
                for side in ("team_h", "team_a")}
    if not expected or not expected.issubset(verified):
        raise site_fdr.FDRUnavailable("Fresh canonical window incomplete")
    rows = []
    for r in payload["rows"]:
        key = (int(r["fixture_id"]), int(r["team_id"]))
        if key not in expected:
            continue
        team = teams[key[1]]
        opponent = teams[int(r["opponent_id"])]
        rows.append({**r, "team": team["short_name"], "opponent": opponent["short_name"]})
    schedule = payload.get("supplemental_schedule")
    status = "Cup/European schedule not yet available in the canonical export; coverage unknown."
    if isinstance(schedule, dict):
        try:
            validate(schedule, list(teams.values()), {"allowed_types": ALLOWED})
            age = now - instant(schedule["as_of_utc"])
            if not -timedelta(minutes=5) <= age <= timedelta(hours=24):
                raise ValueError("Expired supplemental schedule")
            status = ("Verified listed competition events; coverage may be incomplete."
                      if schedule["events"] else
                      "No verified supplemental events in the current feed; coverage incomplete.")
        except (ValueError, TypeError, KeyError):
            schedule = None
            status = "Supplemental schedule unavailable or stale; coverage unknown."
    roster = list(teams.values())
    assets = {"badges": {str(t["id"]):
               "https://resources.premierleague.com/premierleague/badges/50/t" + str(int(t["code"])) + ".png"
               for t in roster}}
    data = {"rows": rows, "teams": roster,
            "supplemental_schedule": schedule or {"events": [], "complete_club_coverage": []}}
    html = calendar_table(data, weeks, assets, {}, "calendar", "overall")
    return {"weeks": weeks, "html": html, "as_of": payload["as_of_utc"],
            "schedule_status": status, "schedule_available": schedule is not None,
            "source": site_fdr.SOURCE}


async def home_calendar(start):
    import asyncio
    import FPL_VORTEX_9_1_0 as vortex
    boot, fixtures = await asyncio.gather(vortex.bootstrap(), vortex.fixtures())
    _, teams = vortex.maps(boot)
    path = os.environ.get("VORTEX_FDR_FILE")
    payload = json.loads(Path(path).read_text(encoding="utf-8")) if path else site_fdr._remote_payload()
    return render_window(payload, fixtures, teams, start)


def render_rotation(payload, fixtures, teams, start, now=None):
    """Six selected Premier League gameweeks; exact original rotation renderer."""
    now = now or datetime.now(timezone.utc)
    if type(start) is not int or not 1 <= start <= 38:
        raise ValueError("Invalid gameweek")
    weeks = list(range(start, min(start + 6, 39)))
    verified = site_fdr.validated_rows(payload, fixtures, teams, now)
    expected = {(int(f["id"]), int(f[side]))
                for f in fixtures if f.get("event") in weeks
                and not f.get("started") and not f.get("finished")
                for side in ("team_h", "team_a")}
    if not expected or not expected.issubset(verified):
        raise site_fdr.FDRUnavailable("Fresh canonical six-GW window incomplete")
    rows = [{**r, "team": teams[int(r["team_id"])]["short_name"],
             "opponent": teams[int(r["opponent_id"])]["short_name"]}
            for r in payload["rows"]
            if (int(r["fixture_id"]), int(r["team_id"])) in expected]
    roster = list(teams.values())
    assets = {"badges": {str(t["id"]):
               "https://resources.premierleague.com/premierleague/badges/50/t" + str(int(t["code"])) + ".png"
               for t in roster}}
    data = {"rows": rows, "teams": roster, "events": payload.get("events", []),
            "calendar": payload.get("calendar", [])}
    return {"weeks": weeks, "html": rolling_table(data, weeks, assets, {}, "overall", interactive=True),
            "as_of": payload["as_of_utc"], "source": site_fdr.SOURCE}


async def home_rotation(start):
    import asyncio
    import FPL_VORTEX_9_1_0 as vortex
    boot, fixtures = await asyncio.gather(vortex.bootstrap(), vortex.fixtures())
    _, teams = vortex.maps(boot)
    path = os.environ.get("VORTEX_FDR_FILE")
    payload = json.loads(Path(path).read_text(encoding="utf-8")) if path else site_fdr._remote_payload()
    return render_rotation(payload, fixtures, teams, start)
