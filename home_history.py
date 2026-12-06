import asyncio
import math

HISTORY_METRICS = ("total_points", "minutes", "goals_scored", "assists", "expected_goals",
                   "expected_assists", "expected_goal_involvements", "clean_sheets",
                   "defensive_contribution", "saves", "bonus", "bps", "yellow_cards")

def history_payload(events, results, next_gw=None):
    """Official event statistics, no invented values for missing weeks or DNPs."""
    weeks = sorted(int(e["id"]) for e in events)
    through = min(38, max(0, int(next_gw) - 1)) if next_gw is not None else (weeks[-1] if weeks else 0)
    prior = [g for g in weeks if g <= through]
    latest = weeks[-4:]
    earlier = weeks[:-4]
    data = {}
    available = []
    for gw, result in zip(weeks, results):
        if not isinstance(result, dict) or not result.get("elements"):
            continue
        available.append(gw)
        for el in result["elements"]:
            st = el.get("stats") or {}
            if not st.get("minutes") and not st.get("total_points"):
                continue
            vals = {}
            for metric in HISTORY_METRICS:
                if st.get(metric) is not None:
                    try:
                        value = float(st[metric])
                        if math.isfinite(value):
                            vals[metric] = value
                    except (ValueError, TypeError):
                        pass
            data.setdefault(str(int(el["id"])), {})[str(gw)] = vals
    rows = {}
    for pid, by_week in data.items():
        def averages(window):
            avg = {}
            for metric in HISTORY_METRICS:
                values = [by_week[str(g)][metric] for g in window
                          if metric in by_week.get(str(g), {})]
                if values:
                    avg[metric] = round(sum(values) / len(values), 3)
            return avg
        rows[pid] = {"avg": averages(earlier), "season_avg": averages(prior),
                     "weeks": {str(g): by_week[str(g)] for g in latest if str(g) in by_week}}
    return {"weeks": latest, "earlier": earlier, "available": available, "players": rows,
            "through": through, "next_gw": next_gw,
            "live": [int(e["id"]) for e in events if not e.get("finished")]}

async def home_history():
    import FPL_VORTEX_9_1_0 as vortex
    boot = await vortex.bootstrap()
    events = sorted((e for e in boot.get("events", []) if e.get("finished") or e.get("is_current")), key=lambda e: int(e["id"]))
    slots = asyncio.Semaphore(4)
    async def one(e):
        async with slots:
            try:
                return await vortex.fpl_get(f"event/{int(e['id'])}/live/", 86400 if e.get("finished") and e.get("data_checked") else 1800, allow_fail=True)
            except Exception:
                return None
    results = await asyncio.gather(*(one(e) for e in events))
    # Only fill unavailable settled weeks from the local verified season archive.
    # Live results and current successful official calls retain precedence.
    if any(not isinstance(r, dict) or not r.get("elements") for r in results):
        try:
            from historical_archive import archived_actuals, official_season
            stored = await asyncio.to_thread(archived_actuals, official_season(boot))
            results = [stored.get(int(e["id"]), r)
                       if e.get("finished") and e.get("data_checked")
                       and (not isinstance(r, dict) or not r.get("elements")) else r
                       for e, r in zip(events, results)]
        except (ValueError, OSError, KeyError):
            pass
    return history_payload(events, results, next_gw=vortex.next_planning_gw(boot))
