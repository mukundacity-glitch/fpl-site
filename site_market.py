"""Serve the published FPL FDR market board without recalculating its odds."""
import asyncio
from datetime import datetime, timezone
import json
import math
import os
import re

from fpl_fdr.render import metric_band, metric_text
import site_fdr

SOURCE = "FPL FDR"
_BANDS = {"green", "cyan", "grey", "red", "unknown"}


def _from_feed(payload, schedule, now):
    if payload["execution_mode"] != "live" or payload["stale"] is not False:
        raise ValueError("Market export is not live")
    board = payload["market_intelligence"]
    stamp = site_fdr.instant(board["as_of_utc"])
    quote = site_fdr.instant(board["quote_as_of"])
    if not quote <= stamp <= now or now - quote > site_fdr.MAX_AGE:
        raise ValueError("Market quotes are no longer current")
    if board["covered"] != len(schedule):
        raise ValueError("Market coverage is incomplete")
    kickoffs = {row["fixture_id"]: row["kickoff"] for row in payload["rows"]
                if row["gameweek"] == board["gameweek"]}
    last = board.get("last_market") or {}
    deltas = last.get("deltas", {}) if last.get("source") else {}
    rows = []
    for row in board["rows"]:
        goals = row["goals"]
        games = row["fixtures"]
        cs = row["cs"]
        if row["covered"] != games:
            raise ValueError("Market club coverage is incomplete")
        delta = deltas.get(str(row["team_id"]))
        rows.append({
            "team": row["team_id"],
            "goals": metric_text("goals", goals),
            "goals_band": metric_band("goals", goals / games if games else None),
            "cs": metric_text("cs", cs),
            "cs_band": metric_band("cs", cs),
            "delta": f"{delta:+.2f}".replace("-", "−") if delta else "0.00" if delta == 0 else None,
        })
    matches = [
        {"id": g["fixture_id"], "home": g["home"], "away": g["away"],
         "kickoff": kickoffs[g["fixture_id"]], "score": g["estimate"]["score"]}
        for g in board["matches"]
    ]
    return {"gameweek": board["gameweek"], "season": payload["season"], "published_at": board["as_of_utc"],
            "comparison_gameweek": last.get("gameweek") if deltas else None, "rows": rows, "matches": matches}


def _verify(edition, gameweek, season, deadline, schedule, teams, now):
    published = site_fdr.instant(edition["published_at"])
    if (edition["gameweek"] != gameweek or edition["season"] != season
            or not published <= now < deadline or now - published > site_fdr.MAX_AGE):
        raise ValueError("Market edition does not match this upcoming gameweek")
    rows = edition["rows"]
    matches = edition["matches"]
    if (len(rows) != len(teams) or {r["team"] for r in rows} != teams
            or len(matches) != len(schedule) or {g["id"] for g in matches} != set(schedule)):
        raise ValueError("Market edition does not cover the official fixtures and clubs")
    for match in matches:
        official = schedule[match["id"]]
        if (match["home"], match["away"], site_fdr.instant(match["kickoff"])) != (
                official["team_h"], official["team_a"], site_fdr.instant(official["kickoff_time"])):
            raise ValueError("Market fixture identity has changed")
        if len(match["score"]) != 2 or any(type(n) is not int or not 0 <= n <= 20 for n in match["score"]):
            raise ValueError("Invalid market score")
    for row in rows:
        if (not re.fullmatch(r"(?:\d{1,2}\.\d{2}|—)", row["goals"])
                or not re.fullmatch(r"(?:\d{1,2}|100)%|—", row["cs"])
                or row["goals_band"] not in _BANDS or row["cs_band"] not in _BANDS
                or row["delta"] is not None and not re.fullmatch(r"[+−]?\d{1,2}\.\d{2}", row["delta"])):
            raise ValueError("Invalid published market metric")
    previous = edition.get("comparison_gameweek")
    if previous is not None and (type(previous) is not int or not 1 <= previous < gameweek):
        raise ValueError("Invalid comparison gameweek")
    return {**edition, "source": SOURCE}


def board_for_week(gameweek, boot, fixtures, now=None):
    now = now or datetime.now(timezone.utc)
    events = {e["id"]: e for e in boot["events"]}
    if [e["id"] for e in events.values() if e.get("is_next")] != [gameweek]:
        raise ValueError("Market odds are available for the next gameweek only")
    year = int(events[1]["deadline_time"][:4])
    season = f"{year}-{(year + 1) % 100:02d}"
    deadline = site_fdr.instant(events[gameweek]["deadline_time"])
    schedule = {f["id"]: f for f in fixtures if f["event"] == gameweek}
    if not schedule or not all(f.get("kickoff_time") and not (f["started"] or f["finished"]) for f in schedule.values()):
        raise ValueError("No official market fixtures")
    teams = {t["id"] for t in boot["teams"]}
    stored = os.environ.get("VORTEX_HOME_MARKET_EDITION")
    if stored and len(stored) <= 32_000:
        try:
            return _verify(json.loads(stored), gameweek, season, deadline, schedule, teams, now)
        except (KeyError, TypeError, ValueError):
            pass
    return _verify(_from_feed(site_fdr._remote_payload(), schedule, now),
                   gameweek, season, deadline, schedule, teams, now)


def _model_board(gameweek, boot, fixtures, payload, verified, now=None):
    """Render the same verified canonical team projection used by Fixtures.

    Never label projected probabilities as bookmaker quotes or manufacture
    a modal scoreline. The two displayed match values are canonical xG.
    """
    from vortex_math_bridge import SOURCE_NAME
    now = now or datetime.now(timezone.utc)
    events = {e["id"]: e for e in boot["events"]}
    if [e["id"] for e in events.values() if e.get("is_next")] != [gameweek]:
        raise ValueError("Team projections apply only to the next gameweek")
    year = int(events[1]["deadline_time"][:4])
    deadline = site_fdr.instant(events[gameweek]["deadline_time"])
    stamp = site_fdr.instant(payload["as_of_utc"])
    if (payload.get("source") != SOURCE_NAME or not re.fullmatch(r"[0-9a-f]{40}", str(payload.get("source_ref")))
            or not stamp <= now < deadline or now - stamp > site_fdr.MAX_AGE):
        raise ValueError("Canonical team forecast is stale or unverified")
    schedule = {f["id"]: f for f in fixtures if f["event"] == gameweek}
    teams = {t["id"]: [] for t in boot["teams"]}
    expected = {(fid, f[side]) for fid, f in schedule.items() for side in ("team_h", "team_a")}
    if not schedule or set(verified) != expected:
        raise ValueError("Incomplete canonical team fixture coverage")
    matches = []
    for fid, f in schedule.items():
        if not f.get("kickoff_time") or f["started"] or f["finished"]:
            raise ValueError("Fixture no longer available for forecast")
        xg = []
        for side, opp in (("team_h", "team_a"), ("team_a", "team_h")):
            tid = f[side]
            r = verified[fid, tid]
            if (r["gameweek"], r["fixture_id"], r["team_id"], r["opponent_id"], r["venue"], site_fdr.instant(r["kickoff"])) != (
                gameweek, fid, tid, f[opp], "H" if side == "team_h" else "A", site_fdr.instant(f["kickoff_time"])):
                raise ValueError("Canonical fixture identity changed")
            goals = site_fdr.number(r["projected_goals"], 0, 40)
            cs = site_fdr.number(r["cs_probability"], 0, 1)
            teams[tid].append((goals, cs))
            xg.append(metric_text("goals", goals))
        matches.append({"id": fid, "home": f["team_h"], "away": f["team_a"],
                        "kickoff": f["kickoff_time"], "projected_score": xg})
    rows = []
    for tid, values in teams.items():
        goals = math.fsum(v[0] for v in values) if values else None
        cs = math.fsum(v[1] for v in values) / len(values) if values else None
        rows.append({"team": tid, "goals": metric_text("goals", goals),
                     "goals_band": metric_band("goals", goals / len(values) if values else None),
                     "cs": metric_text("cs", cs), "cs_band": metric_band("cs", cs), "delta": None,
                     "_rank": goals if goals is not None else -1})
    rows.sort(key=lambda row: (-row.pop("_rank"), row["team"]))
    matches.sort(key=lambda m: (m["kickoff"], m["id"]))
    return {"gameweek": gameweek, "season": f"{year}-{(year+1)%100:02d}",
            "published_at": payload["as_of_utc"], "comparison_gameweek": None,
            "source": SOURCE_NAME, "source_ref": payload["source_ref"],
            "market_status": "unavailable", "rows": rows, "matches": matches}


async def home_market_board(gameweek):
    import FPL_VORTEX_9_1_0 as vortex
    from site_competitions import _canonical_payload

    boot, fixtures = await asyncio.gather(vortex.bootstrap(), vortex.fixtures())
    try:
        return await asyncio.to_thread(board_for_week, gameweek, boot, fixtures)
    except (OSError, KeyError, TypeError, ValueError):
        if [e["id"] for e in boot["events"] if e.get("is_next")] != [gameweek]:
            raise ValueError("Market odds are available for the next gameweek only")
        _, teams = vortex.maps(boot)
        payload, verified = await _canonical_payload(boot, fixtures, teams, gameweek, 1)
        return _model_board(gameweek, boot, fixtures, payload, verified)
