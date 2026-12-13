"""Validate the site-local V3 snapshot before exposing research estimates."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import fsum, isfinite, isclose
from pathlib import Path
import json
import os

MASTER_COMMIT = "99bbd5471c3224e43cb50a55d90f6d82e8aa65b6"
MODEL = "VORTEX-V3-LIVE-ROLE-VERIFIED-DEFCON"
ENV = "VORTEX_SITE_PLAYER_EDITION"


def instant(value):
    x = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if x.tzinfo is None:
        raise ValueError("Unzoned master forecast timestamp")
    return x


def absent(value):
    return value is None or str(value) in ("nan", "NaT", "<NA>")


def number(value, name, lo=None, hi=None):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("Nonfinite master forecast " + name)
    if (lo is not None and value < lo) or (hi is not None and value > hi):
        raise ValueError("Out-of-range master forecast " + name)
    return float(value)


def validate_edition(doc, bootstrap, fixtures, gw, *, now=None):
    now = now or datetime.now(timezone.utc)
    events = {int(e["id"]): e for e in bootstrap["events"]}
    year = min(int(e["deadline_time"][:4]) for e in events.values())
    deadline = instant(events[gw]["deadline_time"])
    cutoff, calculated = instant(doc["cutoff"]), instant(doc["calculated_at"])
    if (doc["schema"] != "day1-live-forecast-v1" or doc["model"] != "original"
            or doc["master_source_commit"] != MASTER_COMMIT or doc["selected_player_model"] != MODEL
            or doc["consumer_scope"] != "day1_research_estimates"
            or doc["forecast_recomputed"] is not True or doc["production_enabled"] is not False
            or doc["season"] != f"{year}-{(year+1)%100:02d}" or doc["start_gameweek"] != gw
            or doc["through_gameweek"] != 38 or instant(doc["deadline"]) != deadline
            or not cutoff <= calculated <= now < deadline
            or now-cutoff > timedelta(hours=12)):
        raise ValueError("Stale or mismatched master V3 research edition")
    players = {int(p["id"]): p for p in bootstrap["elements"]}
    if len(players) != len(bootstrap["elements"]):
        raise ValueError("Duplicate official player ID")
    # Match the current official future schedule including unresolved assignments.
    def normalized(f):
        return (None if absent(f.get("event")) else int(f["event"]),
                int(f["team_h"]), int(f["team_a"]),
                None if absent(f.get("kickoff_time")) else instant(f["kickoff_time"]))
    live = {int(f["id"]): normalized(f) for f in fixtures
            if absent(f.get("event")) or int(f["event"]) >= gw}
    tables = doc["tables"]
    teams = {}
    for row in tables["team_fixture"]:
        fid = int(row["fixture_id"])
        if fid in teams:
            raise ValueError("Duplicate master team fixture")
        teams[fid] = (int(row["gameweek"]), int(row["home_team_id"]), int(row["away_team_id"]),
                      instant(row["kickoff_time"]))
    pending = {}
    for row in tables["pending_fixtures"]:
        fid = int(row["id"])
        if fid in teams or fid in pending:
            raise ValueError("Duplicate pending master fixture")
        pending[fid] = normalized(row)
    if {**teams, **pending} != live:
        raise ValueError("Master player forecast official schedule changed")
    known_by_club = defaultdict(set)
    pending_by_club = defaultdict(set)
    for fid, (week,h,a,_) in teams.items():
        for club in (h,a):
            known_by_club[club,week].add(fid)
    for fid, (week,h,a,_) in pending.items():
        for g in (range(gw,39) if week is None else (week,)):
            for club in (h,a):
                pending_by_club[club,g].add(fid)
    groups = defaultdict(list)
    seen = set()
    for row in tables["player_fixture"]:
        pid, fid = int(row["player_id"]), int(row["fixture_id"])
        p = players.get(pid)
        fx = teams.get(fid)
        if (p is None or fx is None or (pid,fid) in seen
                or (row["player_code"], row["team_id"]) != (p["code"], p["team"])
                or row["gameweek"] != fx[0] or p["team"] not in fx[1:3]
                or row["calculation_status"] != "READY" or row["model_version"] != MODEL
                or instant(row["forecast_timestamp"]) != cutoff):
            raise ValueError("Master player fixture identity or source mismatch")
        seen.add((pid,fid))
        for field in ("appearance_points", "goal_points", "assist_points", "clean_sheet_points",
                      "save_points", "penalty_save_points", "bonus_points", "defcon_points",
                      "negative_event_deductions", "goals_conceded_deduction"):
            number(row[field], field)
        number(row["player_clean_sheet_probability"], "clean sheet", 0, 1)
        xp = number(row["fixture_expected_points"],"xPts")
        if xp != number(row["analytical_xpts"],"analytical xPts"):
            raise ValueError("Master player xPts alias mismatch")
        number(row["expected_minutes"],"minutes",0,90)
        app = number(row["appearance_probability"],"appearance",0,1)
        number(row["start_probability"],"start",0,1)
        number(row["sixty_minute_probability"],"60 minutes",0,app)
        groups[pid,fx[0]].append(row)
    week_index = {}
    for row in tables["player_gameweek"]:
        pid, week = int(row["player_id"]), int(row["gameweek"])
        p = players.get(pid)
        key = pid,week
        if p is None or key in week_index or not gw <= week <= 38 or row["team_id"] != p["team"]:
            raise ValueError("Master weekly player identity mismatch")
        part = groups[key]
        planned = known_by_club[p["team"],week]
        missing = pending_by_club[p["team"],week]
        status = "pending" if missing else "complete" if planned else "blank"
        if ({x["fixture_id"] for x in part} != planned or len(part)!=len(planned)
                or row["fixture_count"] != len(planned) or row["coverage"] != status):
            raise ValueError("Master weekly coverage mismatch")
        for dest,src in (("analytical_xpts","fixture_expected_points"),("expected_minutes","expected_minutes")):
            if missing:
                if row[dest] is not None:
                    raise ValueError("Pending master forecast is not unknown")
            elif not isclose(number(row[dest],dest),fsum(x[src] for x in part),rel_tol=0,abs_tol=1e-10):
                raise ValueError("Master weekly forecast does not reconcile")
        week_index[key] = row
    if set(week_index) != {(pid,g) for pid in players for g in range(gw,39)}:
        raise ValueError("Incomplete master weekly forecast")
    return doc


def load_edition(bootstrap, fixtures, gw, *, now=None):
    path = os.environ.get(ENV)
    if not path:
        local = Path(__file__).parent / "data" / "v3" / "players.json"
        if local.is_file():
            path = local
    if not path:
        if os.environ.get("VORTEX_SITE_MASTER_REQUIRED") == "1":
            raise ValueError("Fresh master player edition is required")
        return None
    path = Path(path)
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != path.with_suffix(".sha256").read_text().strip():
        raise ValueError("Master player edition checksum mismatch")
    return validate_edition(json.loads(raw), bootstrap, fixtures, gw, now=now)


def projections(boot, fixtures, upcoming):
    """Index once for the whole pool. Skip unavailable or outdated local editions."""
    try:
        doc = load_edition(boot, fixtures, upcoming)
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        if os.environ.get("VORTEX_SITE_MASTER_REQUIRED") == "1":
            raise
        return None
    if not doc:
        return None
    tables = doc["tables"]
    return {
        "as_of": doc["cutoff"],
        "weeks": {(r["player_id"], r["gameweek"]): r for r in tables["player_gameweek"]},
        "matches": {(r["player_id"], r["fixture_id"]): r for r in tables["player_fixture"]},
    }


def apply_projection(row, edition):
    """Replace complete windows only, preserving the site's own manual scenarios."""
    if not edition or not row["weeks"]:
        return False
    pid = row["id"]
    window = []
    for week in row["weeks"]:
        gw = week["gw"]
        if gw > 38 and not week["fixtures"]:
            continue
        model = edition["weeks"].get((pid, gw))
        if not model or model["coverage"] == "pending" or model["fixture_count"] != len(week["fixtures"]):
            return False
        fixtures = []
        for f in week["fixtures"]:
            r = edition["matches"].get((pid, f["fixture_id"]))
            if not r or r["gameweek"] != gw or r["team_id"] != row["team_id"]:
                return False
            components = dict(appearance=r["appearance_points"], goals=r["goal_points"],
                              assists=r["assist_points"], clean_sheet=r["clean_sheet_points"],
                              saves=r["save_points"] + r["penalty_save_points"], bonus=r["bonus_points"],
                              def_contrib=r["defcon_points"], discipline=r["negative_event_deductions"],
                              conceded=r["goals_conceded_deduction"], cs_prob=r["player_clean_sheet_probability"],
                              p_play=r["appearance_probability"], p60=r["sixty_minute_probability"])
            fixtures.append(dict(f, xpts=r["analytical_xpts"], expected_minutes=r["expected_minutes"],
                                 components=components))
        window.append(dict(week, fixtures=fixtures, xpts=model["analytical_xpts"],
                           expected_minutes=model["expected_minutes"]))
    if not window:
        return False
    row.update(weeks=window + row["weeks"][len(window):], xpts_model=MODEL,
               forecast_source=MODEL, forecast_at=edition["as_of"],
               xmins=window[0]["expected_minutes"], xmins_confidence="V3",
               next_xpts=window[0]["xpts"], horizon_xpts=fsum(w["xpts"] for w in window))
    return True
