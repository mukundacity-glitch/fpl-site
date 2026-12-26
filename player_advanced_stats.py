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


def aggregate_gws(max_gw: int, start_gw: int = 1, seed: dict | None = None) -> dict:
    players: dict[str, dict] = {}
    if seed and isinstance(seed.get("players"), dict):
        for k, v in seed["players"].items():
            players[str(k)] = dict(v)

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

        # Aggregate penalties per player from shots.csv
        gw_pen_shots: dict[int, int] = defaultdict(int)
        gw_pen_sot: dict[int, int] = defaultdict(int)
        gw_pen_xg: dict[int, float] = defaultdict(float)
        for s in shot_rows:
            if "-prem-" not in (s.get("match_id") or ""):
                continue
            if (s.get("situation") or "").strip().lower() != "penalty":
                continue
            pid_raw = (s.get("player_id") or "").strip()
            if not pid_raw:
                continue
            pid = int(float(pid_raw))
            gw_pen_shots[pid] += 1
            gw_pen_xg[pid] += _f(s.get("xg"))
            if (s.get("outcome") or "").strip().lower() in ("goal", "save"):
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
    }


def _load_disk() -> dict:
    if DATA_FILE.is_file():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("players"), dict):
                return data
        except Exception:
            pass
    return {"season": "2026-2027", "max_gw": 0, "updated_at": 0, "players": {}}


def _maybe_refresh_async(target_gw: int) -> None:
    global _REFRESHING, _CACHE
    with _LOCK:
        if _REFRESHING:
            return
        cur_gw = int((_CACHE or {}).get("max_gw", 0))
        if target_gw <= cur_gw:
            return
        _REFRESHING = True

    def _worker():
        global _CACHE, _REFRESHING
        try:
            with _LOCK:
                seed = _CACHE or _load_disk()
            cur = int(seed.get("max_gw", 0))
            if target_gw > cur:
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
    if current_finished_gw and current_finished_gw > int(data.get("max_gw", 0)):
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
    print(f"Wrote {len(result['players'])} players up to GW{result['max_gw']} -> {DATA_FILE}")
