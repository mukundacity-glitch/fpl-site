"""Read MY-FPL-DATA inputs without selecting a downstream strategy."""
from datetime import datetime, timedelta, timezone
import json
import math
from urllib.request import urlopen

BASE = "https://raw.githubusercontent.com/mukundacity-glitch/MY-FPL-DATA/main/exports/metrics_current/"
MODEL = "VORTEX-V3-LIVE-ROLE-VERIFIED-DEFCON"


def get(name, limit):
    with urlopen(BASE + name, timeout=12) as response:
        raw = response.read(limit+1)
        if response.geturl() != BASE + name or len(raw) > limit:
            raise ValueError("Unexpected hub response")
    return raw


def instant(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def planning(boot, fixtures, *, now=None):
    payload = json.loads(get("planning.json", 2_000_000))
    now = now or datetime.now(timezone.utc)
    r = payload["receipt"]
    gw = r["start_gameweek"]
    events = {e["id"]: e for e in boot["events"]}
    year = int(events[1]["deadline_time"][:4])
    settled = payload["settled"]
    if (payload["version"] != 1 or payload["status"] != "provisional"
            or r["season"] != f"{year}-{(year+1)%100:02d}"
            or r["selected_math"]["player_forecast"] != MODEL
            or not timedelta() <= now - instant(r["calculated_at"]) <= timedelta(hours=12)
            or not now < instant(r["target_deadline"]) == instant(events[gw]["deadline_time"])
            or [e["id"] for e in boot["events"] if e.get("is_next")] != [gw]
            or not settled or sorted(set(settled)) != settled
            or any(not 1 <= g < gw or not events[g]["finished"] for g in settled)
            or {k for k in r["source_sha256"] if k.startswith("event/")} !=
               {f"event/{g}/live/" for g in settled}):
        raise ValueError("Expired or mismatched hub edition")
    roster = {p["id"]: (p["code"],p["team"]) for p in boot["elements"]}
    if (not roster or len(roster) != len(payload["players"]) or roster !=
            {p["player_id"]: (p["player_code"],p["team_id"]) for p in payload["players"]}):
        raise ValueError("Hub roster changed")
    for p in payload["players"]:
        if p["gameweek"] != gw or p["coverage"] not in ("complete","blank","pending"):
            raise ValueError("Unexpected hub coverage")
        if p["coverage"] == "complete":
            for key in ("expected_minutes","analytical_xpts","expected_goals"):
                if not math.isfinite(p[key]):
                    raise ValueError("Invalid player estimate")
    live = {f["id"]:(f["event"],f["team_h"],f["team_a"],instant(f["kickoff_time"]))
            for f in fixtures if (f.get("event") or 0)>=gw and f.get("kickoff_time")}
    if (not live or len(live)!=len(payload["fixtures"]) or live !=
            {f["fixture_id"]:(f["gameweek"],f["home_team_id"],f["away_team_id"],instant(f["kickoff_time"]))
             for f in payload["fixtures"]}):
        raise ValueError("Hub fixtures changed")
    for f in payload["fixtures"]:
        for side in ("home","away"):
            if not (0 <= f[side+"_clean_sheet_probability"] <= 1 and 0 <= f["model_lambda_"+side] <= 40):
                raise ValueError("Invalid team estimate")
    return payload


def team_inputs(boot, fixtures):
    """Attach comparable inputs separately so incumbent FDR values remain intact."""
    try:
        view = planning(boot, fixtures)
        return dict(status=view["status"], through=max(view["settled"]),
                    digest=view["receipt"]["forecast_sha256"], fixtures=view["fixtures"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("::warning::No verified hub comparison:", type(exc).__name__)
        return dict(status="unavailable")
