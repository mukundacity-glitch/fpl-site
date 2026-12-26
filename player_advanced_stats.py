"""Season-to-date Premier League advanced player statistics aggregator.

Loads the bundled snapshot in data/2026-2027/player_advanced_stats.json immediately
and can incrementally refresh newer completed gameweeks from FPL-Core-Insights
in the background without blocking request threads.
"""
from __future__ import annotations

from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "2026-2027" / "player_advanced_stats.json"
RAW_BASE = "https://raw.githubusercontent.com/olbauday/FPL-Core-Insights/main/data/2026-2027/By%20Gameweek"
USER_AGENT = "FPL-Vortex-Site/1.0"

_LOCK = threading.Lock()
_CACHE: dict | None = None
_REFRESHING = False


def _f(val) -> float:
    if val is None or val == "":
        return 0.0
    try:
        v = float(val)
        return v if v == v else 0.0
    except (TypeError, ValueError):
        return 0.0


def _fetch_csv(url: str, timeout: float = 12.0) -> list[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/csv,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        text = resp.read().decode("utf-8", errors="replace")
    return list(csv.DictReader(io.StringIO(text)))


def _load_team_code_map() -> dict[int, int]:
    boot_file = ROOT / "data" / "fpl_api" / "bootstrap.json"
    if not boot_file.is_file():
        return {}
    try:
        boot = json.loads(boot_file.read_text(encoding="utf-8"))
        out: dict[int, int] = {}
        for t in boot.get("teams", []):
            if t.get("code") is not None and t.get("id") is not None:
                out[int(t["code"])] = int(t["id"])
        return out
    except Exception:
        return {}


def _load_matches_gw(gw: int) -> list[dict]:
    local_file = ROOT / "data" / "matches" / "2026-2027" / f"GW{gw}.csv"
    if local_file.is_file():
        try:
            text = local_file.read_text(encoding="utf-8-sig", errors="replace")
            return list(csv.DictReader(io.StringIO(text)))
        except Exception:
            pass
    try:
        return _fetch_csv(f"{RAW_BASE}/GW{gw}/matches.csv")
    except Exception:
        return []


def _empty_team_rec() -> dict:
    return {
        "attack": {
            "played": 0,
            "goals": 0,
            "xg": 0.0,
            "shots": 0,
            "sot": 0,
            "touches_box": 0,
            "woodwork": 0,
            "offsides": 0,
            "pen_att": 0,
            "pen_goals": 0,
            "fk_att": 0,
            "fk_goals": 0,
            "hdr_att": 0,
            "hdr_goals": 0,
            "fb_att": 0,
            "fb_goals": 0,
        },
        "defence": {
            "played": 0,
            "goals": 0,
            "xg": 0.0,
            "shots": 0,
            "sot": 0,
            "shots_in_box": 0,
            "goals_in_box": 0,
        },
    }


def aggregate_gws(max_gw: int, start_gw: int = 1, seed: dict | None = None) -> dict:
    players: dict[str, dict] = {}
    if seed and isinstance(seed.get("players"), dict):
        for k, v in seed["players"].items():
            players[str(k)] = dict(v)

    teams: dict[str, dict] = {}
    if seed and isinstance(seed.get("teams"), dict):
        for k, v in seed["teams"].items():
            if isinstance(v, dict):
                teams[str(k)] = {
                    "attack": dict(v.get("attack") or _empty_team_rec()["attack"]),
                    "defence": dict(v.get("defence") or _empty_team_rec()["defence"]),
                }

    code_to_id = _load_team_code_map()
    last_gw = int(seed.get("max_gw", 0)) if seed else 0

    for gw in range(max(1, start_gw), max_gw + 1):
        try:
            pms_rows = _fetch_csv(f"{RAW_BASE}/GW{gw}/playermatchstats.csv")
        except Exception:
            break

        try:
            shot_rows = _fetch_csv(f"{RAW_BASE}/GW{gw}/shots.csv")
        except Exception:
            shot_rows = []

        match_rows = _load_matches_gw(gw)
        match_teams: dict[str, tuple[int, int]] = {}
        match_has_sib: set[str] = set()
        for m in match_rows:
            mid = m.get("match_id") or ""
            if "-prem-" not in mid:
                continue
            h_raw = m.get("home_team")
            a_raw = m.get("away_team")
            if not h_raw or not a_raw:
                continue
            h_code = int(round(_f(h_raw)))
            a_code = int(round(_f(a_raw)))
            hid = code_to_id.get(h_code)
            aid = code_to_id.get(a_code)
            if not hid or not aid:
                continue
            match_teams[mid] = (hid, aid)

            h_score = int(round(_f(m.get("home_score"))))
            a_score = int(round(_f(m.get("away_score"))))
            h_xg = _f(m.get("home_expected_goals_xg"))
            a_xg = _f(m.get("away_expected_goals_xg"))
            h_shots = int(round(_f(m.get("home_total_shots"))))
            a_shots = int(round(_f(m.get("away_total_shots"))))
            h_sot = int(round(_f(m.get("home_shots_on_target"))))
            a_sot = int(round(_f(m.get("away_shots_on_target"))))
            h_sib_raw = m.get("home_shots_inside_box")
            a_sib_raw = m.get("away_shots_inside_box")
            has_sib = h_sib_raw not in (None, "") and a_sib_raw not in (None, "")
            if has_sib:
                match_has_sib.add(mid)

            h_rec = teams.setdefault(str(hid), _empty_team_rec())
            a_rec = teams.setdefault(str(aid), _empty_team_rec())

            h_rec["attack"]["played"] += 1
            h_rec["attack"]["goals"] += h_score
            h_rec["attack"]["xg"] = round(h_rec["attack"]["xg"] + h_xg, 4)
            h_rec["attack"]["shots"] += h_shots
            h_rec["attack"]["sot"] += h_sot
            h_rec["attack"]["touches_box"] = h_rec["attack"].get("touches_box", 0) + int(round(_f(m.get("home_touches_in_opposition_box"))))
            h_rec["attack"]["woodwork"] = h_rec["attack"].get("woodwork", 0) + int(round(_f(m.get("home_hit_woodwork"))))
            h_rec["attack"]["offsides"] = h_rec["attack"].get("offsides", 0) + int(round(_f(m.get("home_offsides"))))

            a_rec["attack"]["played"] += 1
            a_rec["attack"]["goals"] += a_score
            a_rec["attack"]["xg"] = round(a_rec["attack"]["xg"] + a_xg, 4)
            a_rec["attack"]["shots"] += a_shots
            a_rec["attack"]["sot"] += a_sot
            a_rec["attack"]["touches_box"] = a_rec["attack"].get("touches_box", 0) + int(round(_f(m.get("away_touches_in_opposition_box"))))
            a_rec["attack"]["woodwork"] = a_rec["attack"].get("woodwork", 0) + int(round(_f(m.get("away_hit_woodwork"))))
            a_rec["attack"]["offsides"] = a_rec["attack"].get("offsides", 0) + int(round(_f(m.get("away_offsides"))))

            h_rec["defence"]["played"] += 1
            h_rec["defence"]["goals"] += a_score
            h_rec["defence"]["xg"] = round(h_rec["defence"]["xg"] + a_xg, 4)
            h_rec["defence"]["shots"] += a_shots
            h_rec["defence"]["sot"] += a_sot
            if has_sib:
                h_rec["defence"]["shots_in_box"] += int(round(_f(a_sib_raw)))

            a_rec["defence"]["played"] += 1
            a_rec["defence"]["goals"] += h_score
            a_rec["defence"]["xg"] = round(a_rec["defence"]["xg"] + h_xg, 4)
            a_rec["defence"]["shots"] += h_shots
            a_rec["defence"]["sot"] += h_sot
            if has_sib:
                a_rec["defence"]["shots_in_box"] += int(round(_f(h_sib_raw)))

        # Aggregate penalties per player + team attacking/defending shot breakdowns from shots.csv
        gw_pen_shots: dict[int, int] = defaultdict(int)
        gw_pen_sot: dict[int, int] = defaultdict(int)
        gw_pen_xg: dict[int, float] = defaultdict(float)
        for s in shot_rows:
            mid = s.get("match_id") or ""
            if "-prem-" not in mid:
                continue
            outcome = (s.get("outcome") or "").strip().lower()
            situation = (s.get("situation") or "").strip().lower()
            body_part = (s.get("body_part") or "").strip().lower()
            is_goal = outcome == "goal"

            if mid in match_teams:
                hid, aid = match_teams[mid]
                is_home = str(s.get("is_home") or "").strip().lower() == "true"
                att_id = hid if is_home else aid
                dfn_id = aid if is_home else hid

                att_rec = teams.setdefault(str(att_id), _empty_team_rec())["attack"]
                if situation == "penalty":
                    att_rec["pen_att"] = att_rec.get("pen_att", 0) + 1
                    if is_goal:
                        att_rec["pen_goals"] = att_rec.get("pen_goals", 0) + 1
                elif situation == "free-kick":
                    att_rec["fk_att"] = att_rec.get("fk_att", 0) + 1
                    if is_goal:
                        att_rec["fk_goals"] = att_rec.get("fk_goals", 0) + 1
                elif situation == "fast-break":
                    att_rec["fb_att"] = att_rec.get("fb_att", 0) + 1
                    if is_goal:
                        att_rec["fb_goals"] = att_rec.get("fb_goals", 0) + 1
                if body_part == "head":
                    att_rec["hdr_att"] = att_rec.get("hdr_att", 0) + 1
                    if is_goal:
                        att_rec["hdr_goals"] = att_rec.get("hdr_goals", 0) + 1

                sx = _f(s.get("start_x"))
                sy = _f(s.get("start_y"))
                in_box = sx <= 17.0 and 20.0 <= sy <= 80.0
                if in_box:
                    d_rec = teams.setdefault(str(dfn_id), _empty_team_rec())["defence"]
                    if mid not in match_has_sib:
                        d_rec["shots_in_box"] += 1
                    if is_goal:
                        d_rec["goals_in_box"] += 1

            if situation != "penalty":
                continue
            pid_raw = (s.get("player_id") or "").strip()
            if not pid_raw:
                continue
            pid = int(float(pid_raw))
            gw_pen_shots[pid] += 1
            gw_pen_xg[pid] += _f(s.get("xg"))
            if outcome in ("goal", "save"):
                gw_pen_sot[pid] += 1

        seen_prem = False
        for row in pms_rows:
            mid = row.get("match_id") or ""
            if "-prem-" not in mid:
                continue
            seen_prem = True
            pid_raw = (row.get("player_id") or "").strip()
            if not pid_raw:
                continue
            pid = int(float(pid_raw))
            key = str(pid)
            rec = players.get(key)
            if rec is None:
                rec = {
                    "apps": 0,
                    "mins": 0,
                    "goals": 0,
                    "pen_goals": 0,
                    "pen_missed": 0,
                    "xg": 0.0,
                    "pen_xg": 0.0,
                    "shots": 0,
                    "pen_shots": 0,
                    "sot": 0,
                    "pen_sot": 0,
                    "tackles": 0,
                    "tackles_won": 0,
                    "ints": 0,
                    "pos_won": 0,
                    "blocks": 0,
                    "clearances": 0,
                    "gd_won": 0,
                    "gd_total": 0,
                    "ad_won": 0,
                    "ad_total": 0,
                    "fouls": 0,
                    "was_fouled": 0,
                    "dribbled_past": 0,
                    "gc": 0,
                    "saves": 0,
                    "xgot_faced": 0.0,
                    "goals_prevented": 0.0,
                }
                players[key] = rec

            mins = _f(row.get("minutes_played"))
            if mins > 0:
                rec["apps"] += 1
            rec["mins"] += int(round(mins))
            rec["goals"] += int(round(_f(row.get("goals"))))
            rec["pen_goals"] += int(round(_f(row.get("penalties_scored"))))
            rec["pen_missed"] += int(round(_f(row.get("penalties_missed"))))
            rec["xg"] = round(rec["xg"] + _f(row.get("xg")), 4)
            rec["shots"] += int(round(_f(row.get("total_shots"))))
            rec["sot"] += int(round(_f(row.get("shots_on_target"))))
            rec["tackles"] += int(round(_f(row.get("tackles"))))
            rec["tackles_won"] += int(round(_f(row.get("tackles_won"))))
            rec["ints"] += int(round(_f(row.get("interceptions"))))
            rec["pos_won"] += int(round(_f(row.get("recoveries"))))
            rec["blocks"] += int(round(_f(row.get("blocks"))))
            rec["clearances"] += int(round(_f(row.get("clearances"))))
            rec["fouls"] += int(round(_f(row.get("fouls_committed"))))
            rec["was_fouled"] += int(round(_f(row.get("was_fouled"))))
            rec["dribbled_past"] += int(round(_f(row.get("dribbled_past"))))
            rec["gc"] += int(round(_f(row.get("goals_conceded"))))
            rec["saves"] += int(round(_f(row.get("saves"))))
            rec["xgot_faced"] = round(rec["xgot_faced"] + _f(row.get("xgot_faced")), 3)
            rec["goals_prevented"] = round(rec["goals_prevented"] + _f(row.get("goals_prevented")), 3)

            gdw = _f(row.get("ground_duels_won"))
            gdp = _f(row.get("ground_duels_won_percent"))
            adw = _f(row.get("aerial_duels_won"))
            adp = _f(row.get("aerial_duels_won_percent"))
            dw = _f(row.get("duels_won"))
            dl = _f(row.get("duels_lost"))
            tot_duels = int(round(dw + dl))

            g_tot = int(round(gdw / (gdp / 100.0))) if gdw > 0 and gdp > 0 else None
            a_tot = int(round(adw / (adp / 100.0))) if adw > 0 and adp > 0 else None
            if g_tot is not None and a_tot is None:
                a_tot = max(int(round(adw)), tot_duels - g_tot)
            elif a_tot is not None and g_tot is None:
                g_tot = max(int(round(gdw)), tot_duels - a_tot)
            elif g_tot is None and a_tot is None:
                g_tot = int(round(gdw))
                a_tot = int(round(adw))
                rem = max(0, tot_duels - g_tot - a_tot)
                g_tot += rem

            rec["gd_won"] += int(round(gdw))
            rec["gd_total"] += g_tot
            rec["ad_won"] += int(round(adw))
            rec["ad_total"] += a_tot

        for pid, cnt in gw_pen_shots.items():
            rec = players.get(str(pid))
            if rec is not None:
                rec["pen_shots"] += cnt
                rec["pen_sot"] += gw_pen_sot[pid]
                rec["pen_xg"] = round(rec["pen_xg"] + gw_pen_xg[pid], 4)

        if seen_prem:
            last_gw = gw

    return {
        "season": "2026-2027",
        "max_gw": last_gw,
        "updated_at": int(time.time()),
        "players": players,
        "teams": teams,
    }


def _load_disk() -> dict:
    if DATA_FILE.is_file():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("players"), dict):
                data.setdefault("teams", {})
                return data
        except Exception:
            pass
    return {"season": "2026-2027", "max_gw": 0, "updated_at": 0, "players": {}, "teams": {}}


def _maybe_refresh_async(target_gw: int, full_rebuild: bool = False) -> None:
    global _REFRESHING, _CACHE
    with _LOCK:
        if _REFRESHING:
            return
        cur_gw = int((_CACHE or {}).get("max_gw", 0))
        if not full_rebuild and target_gw <= cur_gw:
            return
        _REFRESHING = True

    def _worker():
        global _CACHE, _REFRESHING
        try:
            with _LOCK:
                seed = _CACHE or _load_disk()
            cur = int(seed.get("max_gw", 0))
            if full_rebuild:
                updated = aggregate_gws(max(target_gw, cur, 1))
                with _LOCK:
                    _CACHE = updated
            elif target_gw > cur:
                updated = aggregate_gws(target_gw, start_gw=cur + 1, seed=seed)
                with _LOCK:
                    _CACHE = updated
        except Exception:
            pass
        finally:
            with _LOCK:
                _REFRESHING = False

    threading.Thread(target=_worker, name="vortex-adv-stats", daemon=True).start()


def get_player_advanced_stats(current_finished_gw: int | None = None) -> dict:
    global _CACHE
    with _LOCK:
        if _CACHE is None:
            _CACHE = _load_disk()
        data = _CACHE
    missing_team_fields = any(
        "touches_box" not in (v.get("attack") or {})
        for v in (data.get("teams") or {}).values()
    )
    if missing_team_fields:
        _maybe_refresh_async(int(current_finished_gw or data.get("max_gw", 0) or 1), full_rebuild=True)
    elif current_finished_gw and current_finished_gw > int(data.get("max_gw", 0)):
        _maybe_refresh_async(current_finished_gw)
    return data


if __name__ == "__main__":
    boot_file = ROOT / "data" / "fpl_api" / "bootstrap.json"
    gw_max = 16
    if boot_file.is_file():
        boot = json.loads(boot_file.read_text(encoding="utf-8"))
        gw_max = max(
            (int(e["id"]) for e in boot.get("events", []) if e.get("finished") or e.get("is_current")),
            default=16,
        )
    result = aggregate_gws(gw_max)
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(result['players'])} players and {len(result['teams'])} teams up to GW{result['max_gw']} -> {DATA_FILE}")
