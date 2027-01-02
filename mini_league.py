"""Self-contained public mini-league directory, bounded live standings, and full League Comparison Workspace."""
import asyncio
from collections import Counter
from datetime import datetime, timezone
import time

import FPL_VORTEX_9_1_0 as vx
from rival_tracker import valid_id, player_visual, estimate_ft, in_play_summary, season_summary, finance_summary, published_rank

WINDOW = 10
MAX_PAGE = 1_000_000
WORKSPACE_ROWS = 25
ENRICH_LIMIT = 25

TIER_PAGES = {
    "top_1000": (20, "Top 1,000"),
    "top_10000": (200, "Top 10,000"),
    "top_100000": (2000, "Top 100,000"),
    "top_500000": (10000, "Top 500,000"),
    "top_1000000": (20000, "Top 1,000,000"),
    "top_3000000": (60000, "Top 3,000,000"),
    "all_teams": (1, "All Teams"),
}

PUBLIC_LEAGUES = {
    "overall": ("classic", 314, "Overall"),
    "314": ("classic", 314, "Overall"),
    "usa": ("classic", 249, "USA"),
    "249": ("classic", 249, "USA"),
    "content_creators": ("special", 0, "Content Creators"),
}

# Active YouTube and social media FPL creators (curated creator leaderboard; distinct from subscriber leagues).
CONTENT_CREATORS_ROSTER = (
    (8781, "FPL Calle"),
    (12949, "FPL Paz (All About FPL)"),
    (22728, "Tom (FPLCruyff74)"),
    (2325, "Andy (FPLMode)"),
    (2913, "Lee (FPL Family)"),
    (31703, "David (Dayvy FPL)"),
    (194497, "BlackWolf (FPLUSA)"),
    (850, "FPL Pickle"),
    (16, "Tom (FF Scout)"),
    (660, "FPL Joe"),
    (1735, "Josh (FPL Graduates)"),
    (5133, "BigManBakar (FF Hub)"),
    (3333334, "Sertalp Çay (Solio Analytics)"),
    (199, "Ross (FPL Raptor)"),
    (174, "Jonas (ASC_FPL)"),
    (2177, "Zophar (FPL Wire)"),
    (70, "Fpl_Salah (FF Hub)"),
    (3315, "Pras (The FPL Wire)"),
    (222160, "FPL Brandon"),
    (84298, "Sujan (Planet FPL)"),
    (918, "FPL Nima (FPL Meets)"),
    (41, "Andy (Let's Talk FPL)"),
    (15764, "Emma (Jumpthewave)"),
    (120, "Dan (FPL Mate)"),
    (5406, "FPL Tom"),
    (71, "Luke (Inspected Goals)"),
    (19518, "FPL Goat"),
    (1600, "FPL Architect"),
    (148, "Flapjack FPL"),
    (10079, "FPL Physio"),
    (209763, "Rich Clarke (FF Hub)"),
    (16021, "FPL Plug"),
    (1932, "FPL_Pig"),
    (125, "FPL Pricey (WGTA)"),
    (2977, "Sam (FPL Family)"),
    (19233, "FPLFella"),
    (1029432, "Nathan Bacon FC FPL"),
    (2157, "FPL_Chai (FFScout)"),
    (53517, "Ben Crellin (FF Hub)"),
    (3054, "FPL Harry"),
    (42, "Hibbo FPL (FFScout)"),
    (4470, "Baker343 (Above Average)"),
    (334289, "Brian (FPLUSA)"),
    (6816, "Lateriser12 (FPL Wire)"),
    (298, "Oscar (FPL Focal)"),
    (21, "FPL Fran (The FPL Script)"),
    (36932, "Hamza (FPL Pattern)"),
    (157, "Adam (Above Average FPL)"),
    (4282, "Charlie (FPL Meerkat)"),
    (3304, "FPL Marcello"),
    (4226, "Siva (FPL Banger)"),
    (185594, "Sam (FPL Banger)"),
    (7241, "Paul (FPL Addict)"),
    (176749, "FPLGeneral (59th Minute pod)"),
    (225, "Tom (Golden Goal FF)"),
    (70063, "Holly Shand (FPL Show)"),
    (454, "Tom (WGTA)"),
    (327213, "FPL MV"),
    (1194, "James (Planet FPL)"),
    (19663, "FPL Rockstar"),
    (18135, "David Hunter (Planet FPL)"),
    (1420249, "Clayton (Planet FPL)"),
    (15489, "Jian Batra (FF Hub)"),
    (5784, "Andy (FPL Tactician)"),
    (405, "Ash (FPL Hints)"),
    (47742, "FPL Cim"),
    (116170, "FPL The English Aussie"),
    (15716, "Alex Vollo"),
    (2472, "Nick (FPL Juice)"),
)


async def _content_creators_standings(page: int):
    """Fetch live standings for curated active YouTube & social media FPL creators."""
    sem = asyncio.Semaphore(12)
    entries = []

    async def load_creator(eid, label):
        async with sem:
            try:
                ent = await vx.manager_entry(eid, ttl=60)
                if isinstance(ent, dict) and ent.get("id") == eid:
                    entries.append((eid, label, ent))
            except Exception:
                return

    await asyncio.gather(*(load_creator(eid, label) for eid, label in CONTENT_CREATORS_ROSTER))
    entries.sort(
        key=lambda item: (
            -(number(item[2].get("summary_overall_points")) or 0),
            -(number(item[2].get("summary_event_points")) or 0),
            item[0],
        )
    )
    ranked = []
    prev_pts = None
    prev_rank = 0
    for idx, (eid, label, ent) in enumerate(entries, start=1):
        pts = number(ent.get("summary_overall_points"))
        ev_pts = number(ent.get("summary_event_points"))
        rk = prev_rank if (pts is not None and pts == prev_pts) else idx
        prev_pts = pts
        prev_rank = rk
        raw_team = str(ent.get("name") or "").strip()
        player_name = " ".join(
            str(ent.get(k) or "").strip() for k in ("player_first_name", "player_last_name")
        ).strip()
        mgr_sub = raw_team if (raw_team and raw_team.lower() != label.lower()) else (player_name or label)
        ranked.append({
            "entry": eid,
            "rank": rk,
            "last_rank": None,
            "entry_name": label,
            "player_name": mgr_sub,
            "total": pts,
            "event_total": ev_pts,
        })
    offset = max(0, (page - 1) * WORKSPACE_ROWS)
    page_rows = ranked[offset: offset + WORKSPACE_ROWS]
    has_next = (offset + WORKSPACE_ROWS) < len(ranked)
    return page_rows, has_next


CHIP_LABELS = {
    "wildcard": ("WC", "Wildcard"),
    "bboost": ("BB", "Bench Boost"),
    "freehit": ("FH", "Free Hit"),
    "3xc": ("TC", "Triple Captain"),
}


def number(v):
    return v if type(v) is int else None


def chip_short(name, gw):
    pair = CHIP_LABELS.get(str(name or "").lower())
    if not pair or not isinstance(gw, int):
        return None
    half = "1" if gw <= 19 else "2"
    return f"{pair[0]}{half}"


def _format_kickoff(iso_str):
    if not isinstance(iso_str, str) or not iso_str:
        return "TBD", "TBD"
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(timezone.utc)
        return dt.strftime("%a %H:%M"), dt.strftime("%a %d %b %H:%M")
    except Exception:
        return "TBD", "TBD"


def _team_fdr_for_gw(boot, fx, tmap, gw):
    """Resolve canonical VORTEX FDR for the requested GW using team edition fallback."""
    edition = None
    try:
        edition = vx.current_team_edition(boot, fx)
    except Exception:
        edition = None
    if edition is None:
        try:
            import site_fdr
            edition = site_fdr.bundled_team_edition(boot, fx)
        except Exception:
            edition = None
    if edition is not None and tmap:
        try:
            fi = vx.fixture_index(fx, tmap, gw, 1, edition=edition)
            out = {}
            for tid, rows in fi.items():
                wk_rows = (rows or {}).get(gw) or []
                if wk_rows:
                    out[int(tid)] = wk_rows
            if out:
                return out
        except Exception:
            pass
    # Fallback strictly to official fixture difficulty when bundled edition unavailable
    out = {}
    for f in fx or []:
        if f.get("event") != gw:
            continue
        th, ta = f.get("team_h"), f.get("team_a")
        if th in tmap and ta in tmap:
            out.setdefault(int(th), []).append({
                "opp": int(ta), "opp_short": tmap[ta].get("short_name", "TBD"),
                "home": True, "fdr": float(f.get("team_h_difficulty") or 3),
            })
            out.setdefault(int(ta), []).append({
                "opp": int(th), "opp_short": tmap[th].get("short_name", "TBD"),
                "home": False, "fdr": float(f.get("team_a_difficulty") or 3),
            })
    return out


def _player_xpts_for_gw(boot, fx, gw, pmap):
    """Return canonical VORTEX GW xPts per player when available, else official ep_next/ep_this."""
    xpts = {}
    try:
        from vortex_math_bridge import current_candidate
        cand = current_candidate(boot, fx)
        if cand and cand.gameweek == gw:
            for pid in pmap:
                try:
                    proj = cand.project(int(pid), gw)
                    val = proj.get("xpts") if isinstance(proj, dict) else None
                    if isinstance(val, (int, float)):
                        xpts[int(pid)] = round(float(val), 2)
                except Exception:
                    pass
    except Exception:
        pass
    if not xpts:
        for pid, p in pmap.items():
            raw = p.get("ep_this") or p.get("ep_next")
            try:
                if raw is not None:
                    xpts[int(pid)] = round(float(raw), 2)
            except Exception:
                pass
    return xpts


_HORIZON5_CACHE = {}


def _horizon_5gw_scores(boot, fx, pmap, tmap, start_gw, eo_pct_map, owned_ids):
    """Compute real 5-GW VORTEX xPts + FDR for owned squad and top pool targets (cached per start_gw)."""
    h_start = min(38, int(start_gw))
    horizon = min(5, max(1, 39 - h_start))
    h_gws = list(range(h_start, h_start + horizon))

    edition = None
    try:
        edition = vx.current_team_edition(boot, fx)
    except Exception:
        edition = None
    if edition is None:
        try:
            import site_fdr
            edition = site_fdr.bundled_team_edition(boot, fx)
        except Exception:
            edition = None

    team_fdr_5 = {}
    if edition is not None and tmap:
        try:
            fi = vx.fixture_index(fx, tmap, h_start, horizon, edition=edition)
            for tid, week_map in fi.items():
                vals = []
                opps = []
                for g in h_gws:
                    for row in (week_map or {}).get(g) or []:
                        if isinstance(row.get("fdr"), (int, float)):
                            vals.append(float(row["fdr"]))
                        if row.get("opp_short"):
                            opps.append(row["opp_short"])
                if vals:
                    team_fdr_5[int(tid)] = (round(sum(vals) / len(vals), 2), len(vals), opps)
        except Exception:
            team_fdr_5 = {}

    if not team_fdr_5:
        for tid in tmap:
            vals, opps = [], []
            for f in fx or []:
                g = f.get("event")
                if g not in h_gws:
                    continue
                if f.get("team_h") == tid:
                    vals.append(float(f.get("team_h_difficulty") or 3))
                    opps.append(tmap.get(f.get("team_a"), {}).get("short_name", "TBD"))
                elif f.get("team_a") == tid:
                    vals.append(float(f.get("team_a_difficulty") or 3))
                    opps.append(tmap.get(f.get("team_h"), {}).get("short_name", "TBD"))
            team_fdr_5[int(tid)] = (round(sum(vals) / len(vals), 2) if vals else 3.2, len(vals), opps)

    cand = None
    cand_gw = None
    try:
        from vortex_math_bridge import current_candidate
        cand = current_candidate(boot, fx)
        cand_gw = getattr(cand, "gameweek", None)
    except Exception:
        cand = None

    cache_key = (h_start, cand_gw)
    cand_xp5 = _HORIZON5_CACHE.get(cache_key)
    if cand_xp5 is None:
        cand_xp5 = {}
        # Score top candidates by official EP/form/ownership so runtime stays sub-second
        ranked_pids = sorted(
            pmap.keys(),
            key=lambda pid: (
                float(pmap[pid].get("ep_next") or 0.0) * 1.4
                + float(pmap[pid].get("form") or 0.0) * 0.7
                + float(pmap[pid].get("selected_by_percent") or 0.0) * 0.05
            ),
            reverse=True,
        )[:85]
        target_pids = set(ranked_pids) | set(owned_ids)
        if cand is not None:
            for pid in target_pids:
                if pid not in pmap:
                    continue
                s = 0.0
                for g in h_gws:
                    try:
                        pr = cand.project(int(pid), g)
                        if isinstance(pr, dict) and isinstance(pr.get("xpts"), (int, float)):
                            s += float(pr["xpts"])
                    except Exception:
                        pass
                if s > 0:
                    cand_xp5[int(pid)] = round(s, 1)
        if len(_HORIZON5_CACHE) > 8:
            _HORIZON5_CACHE.clear()
        _HORIZON5_CACHE[cache_key] = cand_xp5
    elif cand is not None:
        # Ensure any newly encountered owned squad IDs also have exact 5-GW candidate totals
        missing_owned = [pid for pid in owned_ids if int(pid) not in cand_xp5 and pid in pmap]
        for pid in missing_owned:
            s = 0.0
            for g in h_gws:
                try:
                    pr = cand.project(int(pid), g)
                    if isinstance(pr, dict) and isinstance(pr.get("xpts"), (int, float)):
                        s += float(pr["xpts"])
                except Exception:
                    pass
            if s > 0:
                cand_xp5[int(pid)] = round(s, 1)

    xp5_map = {}
    for pid, raw in pmap.items():
        if int(pid) in cand_xp5:
            xp5_map[int(pid)] = cand_xp5[int(pid)]
            continue
        ep = float(raw.get("ep_next") or raw.get("ep_this") or 0.0)
        form = float(raw.get("form") or 0.0)
        ppg = float(raw.get("points_per_game") or 0.0)
        base = ep if ep > 0 else (form * 0.65 + ppg * 0.35)
        tid = int(raw.get("team") or 0)
        avg_fdr, fx_cnt, _ = team_fdr_5.get(tid, (3.2, horizon, []))
        fdr_mult = max(0.75, min(1.25, 1.0 + (3.0 - avg_fdr) * 0.09))
        st = raw.get("status")
        chance = raw.get("chance_of_playing_next_round")
        avail = 0.0 if st in ("i", "s", "u", "n") else ((float(chance) / 100.0) if isinstance(chance, (int, float)) else 1.0)
        xp5_map[int(pid)] = round(base * max(1, fx_cnt) * fdr_mult * avail, 1)

    return h_gws, team_fdr_5, xp5_map


def _build_mini_league_advice(my_team, standings_rows, pmap, tmap, fx, boot, eo_pct_map, target_gw):
    """Build real-data Buy(5)/Sell(5)/Hold(5) + Target 10K Next-5 GW Mini-League strategy."""
    if not my_team or not my_team.get("players"):
        return None

    h_start = min(38, int(target_gw) + 1) if int(target_gw) < 38 else 38
    owned_ids = {int(p["id"]) for p in my_team.get("players", []) if p.get("id")}
    h_gws, team_fdr_5, xp5_map = _horizon_5gw_scores(boot, fx, pmap, tmap, h_start, eo_pct_map, owned_ids)
    h_label = f"GW{h_gws[0]}–GW{h_gws[-1]}" if len(h_gws) > 1 else f"GW{h_gws[0]}"

    live_rank = my_team.get("live_rank")
    chasing_10k = (not isinstance(live_rank, int)) or live_rank > 10000
    bank_m = float(my_team.get("bank_m") or 0.0)
    next_ft = my_team.get("next_ft") if my_team.get("next_ft") is not None else (my_team.get("saved_ft") or 1)
    max_sell_m = max(((p.get("price_tenths") or 45) / 10.0 for p in my_team.get("players", [])), default=6.0)
    max_budget_m = max_sell_m + bank_m

    # Rank Sell & Hold from the manager's actual 15-player squad
    squad_scored = []
    for p in my_team.get("players", []):
        pid = int(p["id"])
        raw = pmap.get(pid, {})
        tid = int(raw.get("team") or 0)
        avg_fdr, fx_cnt, _ = team_fdr_5.get(tid, (3.2, len(h_gws), []))
        xp5 = float(xp5_map.get(pid, 0.0))
        st = raw.get("status") or "a"
        chance = raw.get("chance_of_playing_next_round")
        eo = float(eo_pct_map.get(pid, 0.0))
        avail_pen = 0.0
        if st in ("i", "s", "u", "n"):
            avail_pen = 28.0
        elif st == "d" or (isinstance(chance, (int, float)) and chance <= 50):
            avail_pen = 16.0
        elif isinstance(chance, (int, float)) and chance <= 75:
            avail_pen = 6.0
        # Higher sell_score = stronger sell candidate
        sell_score = avail_pen + max(0.0, avg_fdr - 3.0) * 3.8 + max(0.0, 24.0 - xp5) - (eo * 0.03)
        if not p.get("is_starter") and xp5 < 12.0:
            sell_score += 2.0
        # Higher hold_score = stronger keep/core candidate
        hold_score = xp5 + (3.2 - avg_fdr) * 2.5 + eo * 0.05 - avail_pen * 1.5
        squad_scored.append({
            "id": pid,
            "name": p.get("name") or raw.get("web_name") or "",
            "club": tmap.get(tid, {}).get("short_name", ""),
            "xp5": round(xp5, 1),
            "fdr5": avg_fdr,
            "eo": round(eo, 1),
            "status": st,
            "chance": chance,
            "sell_score": sell_score,
            "hold_score": hold_score,
        })

    sell_sorted = sorted(squad_scored, key=lambda x: (-x["sell_score"], x["xp5"], x["id"]))
    sell_items = sell_sorted[:5]
    sell_ids = {x["id"] for x in sell_items}

    hold_pool = [x for x in squad_scored if x["id"] not in sell_ids]
    hold_sorted = sorted(hold_pool, key=lambda x: (-x["hold_score"], -x["xp5"], x["id"]))
    hold_items = hold_sorted[:5]

    # Rank Top 5 Buy candidates from non-owned available players
    buy_candidates = []
    for pid, raw in pmap.items():
        pid = int(pid)
        if pid in owned_ids:
            continue
        st = raw.get("status")
        chance = raw.get("chance_of_playing_next_round")
        if st not in ("a", None):
            continue
        if isinstance(chance, (int, float)) and chance < 75:
            continue
        if (raw.get("minutes") or 0) <= 0:
            continue
        price_m = (raw.get("now_cost") or 0) / 10.0
        if price_m <= 0 or price_m > max_budget_m + 0.5:
            continue
        tid = int(raw.get("team") or 0)
        avg_fdr, fx_cnt, _ = team_fdr_5.get(tid, (3.2, len(h_gws), []))
        xp5 = float(xp5_map.get(pid, 0.0))
        if xp5 <= 0:
            continue
        eo = float(eo_pct_map.get(pid, 0.0))
        # Blend 5-GW xPts, fixture ease, and Top 10K rank chase vs shield EO balance
        if chasing_10k:
            diff_boost = 2.4 if eo < 35.0 else (1.2 if eo >= 75.0 else 0.6)
        else:
            diff_boost = eo * 0.04
        buy_score = xp5 + (3.1 - avg_fdr) * 2.2 + diff_boost
        buy_candidates.append({
            "id": pid,
            "name": raw.get("web_name") or "",
            "club": tmap.get(tid, {}).get("short_name", ""),
            "price_m": round(price_m, 1),
            "xp5": round(xp5, 1),
            "fdr5": avg_fdr,
            "eo": round(eo, 1),
            "buy_score": buy_score,
        })

    buy_candidates.sort(key=lambda x: (-x["buy_score"], -x["xp5"], x["id"]))
    buy_items = buy_candidates[:5]

    # League leader / chasing edge analysis
    leader_row = min(
        (r for r in (standings_rows or []) if isinstance(r.get("total"), int)),
        key=lambda r: (r.get("rank") if isinstance(r.get("rank"), int) else 999999, -r["total"]),
        default=(standings_rows[0] if standings_rows else None),
    )
    my_tot = my_team.get("total_points")
    leader_tot = leader_row.get("total") if leader_row else None
    league_gap = (leader_tot - my_tot) if isinstance(leader_tot, int) and isinstance(my_tot, int) else None
    top_threat = (my_team.get("other_important") or [None])[0]
    top_buy = buy_items[0] if buy_items else None
    top_sell = sell_items[0] if sell_items else None
    top_hold = hold_items[0] if hold_items else None

    if isinstance(live_rank, int):
        rank_label = f"Top 10K (#{live_rank:,})" if live_rank <= 10000 else f"OR {live_rank:,} → 10K"
    else:
        rank_label = "Target 10K"

    parts = []
    if league_gap is not None and league_gap > 0:
        per_gw = round(league_gap / max(1, len(h_gws)), 1)
        parts.append(f"Target 10K ({h_label}): trail ML #1 by {league_gap} pts (~+{per_gw}/GW).")
    elif leader_row and leader_row.get("id") and my_team.get("id") and int(leader_row["id"]) == int(my_team["id"]):
        runners = [r for r in standings_rows if r.get("id") != my_team["id"] and isinstance(r.get("total"), int)]
        runner = max(runners, key=lambda r: r["total"], default=None)
        lead_by = (my_tot - runner["total"]) if (runner and isinstance(my_tot, int) and my_tot > runner["total"]) else None
        parts.append(f"Target 10K ({h_label}): lead ML by {lead_by} pts over #{runner.get('rank', 2)}." if lead_by else f"Target 10K ({h_label}): leading ML.")
    else:
        parts.append(f"Target 10K ({h_label}) plan ({next_ft} FT, £{bank_m:.1f}m ITB).")

    if top_sell and top_buy:
        if top_sell["status"] != "a":
            parts.append(
                f"With {next_ft} FT & £{bank_m:.1f}m ITB, prioritize moving {top_sell['name']} ({top_sell['club']}) → {top_buy['name']} ({top_buy['club']}, {top_buy['xp5']} xP, FDR {top_buy['fdr5']:.1f})."
            )
        else:
            parts.append(
                f"Target {top_buy['name']} ({top_buy['club']}, {top_buy['xp5']} xP / FDR {top_buy['fdr5']:.1f}) over {top_sell['name']} (FDR {top_sell['fdr5']:.1f}) using {next_ft} FT."
            )

    if top_threat and top_hold:
        if chasing_10k:
            parts.append(
                f"Cover or outscore {top_threat['name']} ({top_threat['eo_pct']:.0f}% LE) by riding {top_hold['name']} ({top_hold['xp5']} xP) & fixture-swing differentials."
            )
        else:
            parts.append(
                f"Protect Top 10K by anchoring captaincy on {top_hold['name']} ({top_hold['xp5']} xP) and monitoring {top_threat['name']} ({top_threat['eo_pct']:.0f}% LE)."
            )
    elif top_hold:
        parts.append(
            f"Anchor core around {top_hold['name']} ({top_hold['xp5']} xP) across {h_label}."
        )

    return {
        "horizon_label": h_label,
        "rank_label": rank_label,
        "live_rank": live_rank,
        "next_ft": next_ft,
        "bank_m": round(bank_m, 1),
        "buy": [x["name"] for x in buy_items],
        "sell": [x["name"] for x in sell_items],
        "hold": [x["name"] for x in hold_items],
        "advice_text": " ".join(parts),
    }


def memberships(entry):
    groups = entry.get("leagues") or {}
    result = []
    for kind in ("classic", "h2h"):
        for x in groups.get(kind, []) or []:
            if not valid_id(x.get("id")):
                continue
            rank, last = number(x.get("entry_rank")), number(x.get("entry_last_rank"))
            result.append({
                "id": int(x["id"]), "kind": kind, "name": str(x.get("name") or "League"),
                "type": x.get("league_type"), "rank": rank, "last_rank": last,
                "movement": last - rank if rank and last else None,
                "size": number(x.get("rank_count")), "percentile": x.get("entry_percentile_rank"),
                "start_event": number(x.get("start_event")),
            })
    return result


async def directory(mid):
    if not valid_id(mid):
        raise ValueError("Invalid manager")
    entry = await vx.manager_entry(int(mid))
    if entry.get("id") != int(mid):
        raise ValueError("Manager unavailable")
    return {
        "id": int(mid), "team": entry.get("name"),
        "manager": " ".join(str(entry.get(k) or "").strip() for k in ("player_first_name", "player_last_name")).strip(),
        "leagues": memberships(entry), "source_time": vx.CACHE_META.get(f"entry/{mid}/"),
    }


def league_total(history, start, gw, net):
    """Classic full-season-phase points, including hits exactly once.
    Missing prior/baseline history is not treated as zero."""
    if type(start) is not int or not 1 <= start <= gw or type(net) is not int:
        return None
    rows = {r.get("event"): r for r in history}
    def cumulative(n):
        return 0 if n == 0 else number(rows.get(n, {}).get("total_points"))
    prior, base = cumulative(gw - 1), cumulative(start - 1)
    if prior is None or base is None:
        return None
    return prior - base + net


def detailed_row(row, picks, hist, pmap, tmap, scores, tfx, gw, event, kind, start, live_ok):
    h = sorted((x for x in hist.get("current", []) if type(x.get("event")) is int and x["event"] <= gw), key=lambda x: x["event"])
    eh = picks.get("entry_history") or {}
    chip = picks.get("active_chip")
    hits = number(eh.get("event_transfers_cost"))
    result = dict(row)
    result.update(
        bank=number(eh.get("bank")), value=number(eh.get("value")), hits=hits,
        transfers=number(eh.get("event_transfers")), chip=chip,
        recent=[{"gw": x["event"], "points": number(x.get("points"))} for x in h[-5:]],
        history=[{"gw": x["event"], "rank": number(x.get("overall_rank")), "points": number(x.get("points")), "total": number(x.get("total_points"))} for x in h],
        chips=[{"name": x.get("name"), "gw": x.get("event")} for x in hist.get("chips", []) if type(x.get("event")) is int and x["event"] <= gw],
        next_ft=estimate_ft(hist, h[0]["event"], gw) if h else None,
    )
    valid = picks.get("picks") or []
    if len(valid) != 15 or len({p.get("element") for p in valid}) != 15 or sorted(p.get("position", 0) for p in valid) != list(range(1, 16)) or any(p.get("element") not in pmap for p in valid):
        return result
    cap = next((p for p in valid if p.get("is_captain")), None)
    result["captain"] = player_visual(cap["element"], pmap, tmap) if cap else None
    if not live_ok or hits is None or any(p["element"] not in scores for p in valid):
        return result
    res = vx.score_team(valid, chip, hits, scores, vx._pinfo(pmap), tfx)
    finished = bool(event.get("finished") and event.get("data_checked"))
    current = next((x for x in h if x["event"] == gw), {})
    prev = next((x for x in h if x["event"] == gw - 1), {})
    net = res["net"]
    if finished and type(current.get("total_points")) is int and (gw == 1 or type(prev.get("total_points")) is int):
        net = current["total_points"] - (prev.get("total_points") if gw > 1 else 0)
    players = []
    for p in res["rows"]:
        tf = tfx.get(pmap[p["id"]]["team"], {"started": 0, "finished": 0})
        players.append({**p, "playing_now": p["minutes"] > 0 and tf["started"] > tf["finished"]})
    cp = next((p for p in players if p["id"] == res["captain_effective"]), None)
    result.update(
        live_net=net, bench=res["bench_points"], in_play=in_play_summary(players, chip, True),
        captain=player_visual(cp["id"], pmap, tmap) if cp else result["captain"],
        captain_points=cp["contribution"] if cp else None,
        yet_to_play=sum(p["mult"] > 0 and p["status"] == "pending" for p in players),
        live_total=league_total(h, start, gw, net) if kind == "classic" else None,
        final=finished,
    )
    return result


async def standings(mid, kind, lid, page, window):
    if not valid_id(mid) or not valid_id(lid) or kind not in ("classic", "h2h") or not 1 <= page <= MAX_PAGE or not 0 <= window < 5:
        raise ValueError("Invalid league request")
    mid, lid = int(mid), int(lid)
    entry = await vx.manager_entry(mid)
    membership = next((x for x in memberships(entry) if x["id"] == lid and x["kind"] == kind), None)
    if entry.get("id") != mid or not membership:
        raise ValueError("League not found in manager's memberships")
    boot = await vx.bootstrap()
    gw = vx.live_target_gw(boot)
    key = f"leagues-{kind}/{lid}/standings/?page_standings={page}"
    data = await vx.fpl_get(key, 60)
    league = data.get("league") or {}
    if league.get("id") != lid:
        raise ValueError("League response mismatch")
    block = data.get("standings") or {}
    if not isinstance(block.get("results"), list):
        raise ValueError("Standings unavailable")
    raw = block["results"]
    start = number(league.get("start_event")) or membership.get("start_event")
    rows = []
    for x in raw[window * WINDOW:(window + 1) * WINDOW]:
        if not valid_id(x.get("entry")):
            continue
        rank, last = number(x.get("rank")), number(x.get("last_rank"))
        rows.append({
            "id": int(x["entry"]), "rank": rank, "last_rank": last,
            "movement": last - rank if rank and last else None,
            "team": x.get("entry_name"), "manager": x.get("player_name"),
            "total": number(x.get("total")), "event_total": number(x.get("event_total")),
            "won": number(x.get("matches_won")), "drawn": number(x.get("matches_drawn")),
            "lost": number(x.get("matches_lost")), "h2h_points": number(x.get("points_total")),
            "points_for": number(x.get("points_for")),
        })
    event = next((x for x in boot.get("events", []) if x.get("id") == gw), {})
    live_ok = False
    stamp = None
    if gw:
        live, fx = await vx._live_inputs(gw)
        stamp = vx.CACHE_META.get(f"event/{gw}/live/")
        live_ok = bool(live.get("elements") and fx and stamp and time.time() - stamp < 180)
        scores = vx.live_player_scores(live, fx) if live_ok else {}
        tfx = vx.team_fixture_status(fx)
        pmap, tmap = vx.maps(boot)
        sem = asyncio.Semaphore(4)
        async def enrich(row):
            async with sem:
                try:
                    picks, hist = await asyncio.gather(vx.manager_picks(row["id"], gw), vx.manager_history(row["id"]))
                    if not isinstance(hist, dict) or not isinstance(picks, dict) or time.time() - vx.CACHE_META.get(f"entry/{row['id']}/event/{gw}/picks/", 0) > 180 or time.time() - vx.CACHE_META.get(f"entry/{row['id']}/history/", 0) > 300:
                        return row
                    return detailed_row(row, picks, hist, pmap, tmap, scores, tfx, gw, event, kind, start, live_ok)
                except Exception:
                    return row
        rows = await asyncio.gather(*(enrich(x) for x in rows))
    ranked = kind == "classic" and page == 1 and window == 0 and not block.get("has_next") and len(raw) == len(rows) and bool(rows) and all(type(x.get("live_total")) is int for x in rows)
    if ranked:
        for x in rows:
            x["live_rank"] = 1 + sum(y["live_total"] > x["live_total"] for y in rows)
    matches = None
    if kind == "h2h" and gw:
        try:
            match_key = f"leagues-h2h-matches/league/{lid}/?event={gw}&page={page}"
            m = await vx.fpl_get(match_key, 60)
            if isinstance(m.get("results"), list) and time.time() - vx.CACHE_META.get(match_key, 0) < 180:
                matches = [{"home": x.get("entry_1_name"), "away": x.get("entry_2_name"),
                            "home_points": number(x.get("entry_1_points")), "away_points": number(x.get("entry_2_points")),
                            "finished": x.get("finished")} for x in m["results"] if x.get("event") == gw]
        except Exception:
            pass
    return {
        "matches": matches,
        "league": {**membership, "name": league.get("name") or membership["name"], "start_event": start},
        "gw": gw, "page": page, "window": window, "page_count": len(raw), "has_next": bool(block.get("has_next")),
        "rows": rows, "live_rank_complete": ranked, "live_available": live_ok, "live_source_time": stamp,
        "standings_source_time": vx.CACHE_META.get(key), "final": bool(event.get("finished") and event.get("data_checked")),
    }


def _fixture_info_by_team(fx, tmap, gw):
    """Map club_id -> list of GW fixture metadata with status string and kickoff time."""
    by_team = {}
    matches_live = []
    matches_upcoming = []
    for f in fx or []:
        if f.get("event") != gw:
            continue
        th, ta = f.get("team_h"), f.get("team_a")
        if th not in tmap or ta not in tmap:
            continue
        ht, at = tmap[th], tmap[ta]
        started = bool(f.get("started"))
        finished = bool(f.get("finished") or f.get("finished_provisional"))
        mins = f.get("minutes") or 0
        hs, as_ = f.get("team_h_score"), f.get("team_a_score")
        ko_short, ko_long = _format_kickoff(f.get("kickoff_time"))
        if finished:
            status = "FT"
        elif started:
            status = f"In play ({mins})" if mins else "In play"
        else:
            status = ko_short
        m_item = {
            "id": f.get("id"),
            "home_id": th, "away_id": ta,
            "home": ht.get("short_name") or ht.get("name", ""),
            "home_full": ht.get("name", ""),
            "home_badge_urls": vx.badge_candidates(ht),
            "away": at.get("short_name") or at.get("name", ""),
            "away_full": at.get("name", ""),
            "away_badge_urls": vx.badge_candidates(at),
            "home_score": hs if isinstance(hs, int) else None,
            "away_score": as_ if isinstance(as_, int) else None,
            "started": started, "finished": finished, "minutes": mins,
            "status": status, "kickoff_short": ko_short, "kickoff_long": ko_long,
            "kickoff_time": f.get("kickoff_time") or "",
        }
        if started or finished:
            matches_live.append(m_item)
        else:
            matches_upcoming.append(m_item)
        by_team.setdefault(int(th), []).append({
            "opp": at.get("short_name", "TBD"), "opp_full": at.get("name") or at.get("short_name", "TBD"),
            "home": True, "started": started,
            "finished": finished, "status": status, "kickoff": ko_short,
            "opp_code": at.get("code"), "opp_badge_urls": vx.badge_candidates(at),
        })
        by_team.setdefault(int(ta), []).append({
            "opp": ht.get("short_name", "TBD"), "opp_full": ht.get("name") or ht.get("short_name", "TBD"),
            "home": False, "started": started,
            "finished": finished, "status": status, "kickoff": ko_short,
            "opp_code": ht.get("code"), "opp_badge_urls": vx.badge_candidates(ht),
        })
    matches_live.sort(key=lambda m: (m["finished"], m["kickoff_time"]))
    matches_upcoming.sort(key=lambda m: m["kickoff_time"])
    return by_team, {"live_finished": matches_live, "upcoming": matches_upcoming}


_ML_BREAKDOWN_STATS = {
    1: (
        ("goals_scored", "Goals", lambda v: f"- {v}"),
        ("assists", "Assists", lambda v: f"- {v}"),
        ("clean_sheets", "Clean sheet", lambda v: f"- {v}"),
        ("saves", "Saves", lambda v: f"- {v}"),
        ("penalties_saved", "Penalties saved", lambda v: f"- {v}"),
        ("goals_conceded", "Goals conceded", lambda v: f"- {v}"),
        ("penalties_missed", "Missed Penalty", lambda v: f"- {v}"),
        ("own_goals", "Own goals", lambda v: f"- {v}"),
        ("yellow_cards", "Yellow cards", lambda v: f"- {v}"),
        ("red_cards", "Red cards", lambda v: f"- {v}"),
        ("minutes", "Played", lambda v: f"- {v}min"),
    ),
    2: (
        ("goals_scored", "Goals", lambda v: f"- {v}"),
        ("assists", "Assists", lambda v: f"- {v}"),
        ("clean_sheets", "Clean sheet", lambda v: f"- {v}"),
        ("goals_conceded", "Goals conceded", lambda v: f"- {v}"),
        ("defensive_contribution", "Defensive contribution", lambda v: f"- {v}"),
        ("penalties_missed", "Missed Penalty", lambda v: f"- {v}"),
        ("own_goals", "Own goals", lambda v: f"- {v}"),
        ("yellow_cards", "Yellow cards", lambda v: f"- {v}"),
        ("red_cards", "Red cards", lambda v: f"- {v}"),
        ("minutes", "Played", lambda v: f"- {v}min"),
    ),
    3: (
        ("goals_scored", "Goals", lambda v: f"- {v}"),
        ("assists", "Assists", lambda v: f"- {v}"),
        ("clean_sheets", "Clean sheet", lambda v: f"- {v}"),
        ("defensive_contribution", "Defensive contribution", lambda v: f"- {v}"),
        ("penalties_missed", "Missed Penalty", lambda v: f"- {v}"),
        ("own_goals", "Own goals", lambda v: f"- {v}"),
        ("yellow_cards", "Yellow cards", lambda v: f"- {v}"),
        ("red_cards", "Red cards", lambda v: f"- {v}"),
        ("minutes", "Played", lambda v: f"- {v}min"),
    ),
    4: (
        ("goals_scored", "Goals", lambda v: f"- {v}"),
        ("assists", "Assists", lambda v: f"- {v}"),
        ("defensive_contribution", "Defensive contribution", lambda v: f"- {v}"),
        ("penalties_missed", "Missed Penalty", lambda v: f"- {v}"),
        ("own_goals", "Own goals", lambda v: f"- {v}"),
        ("yellow_cards", "Yellow cards", lambda v: f"- {v}"),
        ("red_cards", "Red cards", lambda v: f"- {v}"),
        ("minutes", "Played", lambda v: f"- {v}min"),
    ),
}


def _player_live_breakdown(pid, element_type, team_id, live_by_id, finfo, fx_by_fid, tmap, gw):
    """Compact per-fixture point breakdown matching live_player_scores() math exactly."""
    if not live_by_id:
        return []
    el = live_by_id.get(int(pid))
    if not el:
        return []
    spec = _ML_BREAKDOWN_STATS.get(int(element_type or 3), _ML_BREAKDOWN_STATS[3])
    blocks = []
    tid = int(team_id or 0)
    el_bps = int((el.get("stats") or {}).get("bps") or 0)
    seen = set()
    for ex in el.get("explain") or []:
        fid = int(ex.get("fixture") or 0)
        if fid:
            seen.add(fid)
        fx = (fx_by_fid or {}).get(fid) or {}
        fi = (finfo or {}).get(fid) or {}
        if fx:
            is_home = int(fx.get("team_h") or 0) == tid
            opp_id = int(fx.get("team_a") or 0) if is_home else int(fx.get("team_h") or 0)
            opp_tm = tmap.get(opp_id) or {}
            opp_short = opp_tm.get("short_name") or "?"
            opp_full = opp_tm.get("name") or opp_short
            my_sc = fx.get("team_h_score") if is_home else fx.get("team_a_score")
            op_sc = fx.get("team_a_score") if is_home else fx.get("team_h_score")
            started = bool(fx.get("started") or fx.get("finished") or fx.get("finished_provisional"))
            sc_txt = f" {my_sc}-{op_sc}" if (started and my_sc is not None and op_sc is not None) else ""
            title = f"{opp_short}[{'H' if is_home else 'A'}]{sc_txt}"
            full_title = f"{opp_full} ({'H' if is_home else 'A'})"
            if fx.get("finished") or fx.get("finished_provisional"):
                st_lbl = "FT"
            elif fx.get("started"):
                fm = fx.get("minutes")
                st_lbl = f"LIVE {fm}'" if fm is not None else "LIVE"
            else:
                st_lbl = ""
        else:
            title = f"GW {gw}"
            full_title = title
            st_lbl = ""
            started = False
        st_map = {}
        for row in ex.get("stats") or []:
            ident = row.get("identifier")
            if ident:
                st_map[ident] = row
        rows = []
        tot = 0
        for ident, label, fmt in spec:
            item = st_map.get(ident)
            pts = int((item or {}).get("points") or 0)
            if pts != 0:
                val = int((item or {}).get("value") or 0)
                rows.append({"label": label, "detail": fmt(val), "pts": pts})
                tot += pts
        api_bonus = int((st_map.get("bonus") or {}).get("points") or 0)
        if fi.get("api_bonus_added") or api_bonus > 0:
            eff_bonus = api_bonus
            is_prov = False
        elif fi.get("state") in ("LIVE", "FT"):
            eff_bonus = int((fi.get("prov") or {}).get(int(pid), 0))
            is_prov = eff_bonus > 0
        else:
            eff_bonus = 0
            is_prov = False
        bps_val = int((fi.get("bps") or {}).get(int(pid), el_bps))
        if eff_bonus != 0:
            rows.append({
                "label": "Bonus",
                "detail": f"- {bps_val}(bps){' prov' if is_prov else ''}",
                "pts": eff_bonus,
            })
            tot += eff_bonus
        detail_rows = []
        et_int = int(element_type or 3)
        gl_item = st_map.get("goals_scored") or {}
        gl_val = int(gl_item.get("value") or 0)
        gl_pts = int(gl_item.get("points") or 0)
        if gl_pts != 0 or gl_val > 0:
            detail_rows.append({"label": f"{gl_val} goal{'' if gl_val == 1 else 's'}", "pts": gl_pts})
        as_item = st_map.get("assists") or {}
        as_val = int(as_item.get("value") or 0)
        as_pts = int(as_item.get("points") or 0)
        if as_pts != 0 or as_val > 0:
            detail_rows.append({"label": f"{as_val} assist{'' if as_val == 1 else 's'}", "pts": as_pts})
        min_item = st_map.get("minutes") or {}
        min_val = int(min_item.get("value") or 0)
        min_pts = int(min_item.get("points") or 0)
        if et_int in (2, 3, 4):
            dc_item = st_map.get("defensive_contribution") or {}
            dc_val = int(dc_item.get("value") or 0)
            dc_pts = int(dc_item.get("points") or 0)
            if dc_val > 0 or dc_pts != 0 or min_val > 0:
                detail_rows.append({"label": f"{dc_val} def. contribution{'' if dc_val == 1 else 's'}", "pts": dc_pts})
        for ident, label, _fmt in spec:
            if ident in ("goals_scored", "assists", "defensive_contribution", "minutes"):
                continue
            item = st_map.get(ident)
            pts = int((item or {}).get("points") or 0)
            val = int((item or {}).get("value") or 0)
            if pts != 0:
                if ident == "clean_sheets":
                    lbl_txt = "Clean sheet"
                elif ident == "saves":
                    lbl_txt = f"{val} save{'' if val == 1 else 's'}"
                elif ident == "penalties_saved":
                    lbl_txt = f"{val} pen. saved" if val > 1 else "Penalty saved"
                elif ident == "goals_conceded":
                    lbl_txt = f"{val} goal{'' if val == 1 else 's'} conceded"
                elif ident == "penalties_missed":
                    lbl_txt = f"{val} pen. missed" if val > 1 else "Missed penalty"
                elif ident == "own_goals":
                    lbl_txt = f"{val} own goal{'' if val == 1 else 's'}"
                elif ident == "yellow_cards":
                    lbl_txt = f"{val} yellow card{'' if val == 1 else 's'}"
                elif ident == "red_cards":
                    lbl_txt = f"{val} red card{'' if val == 1 else 's'}"
                else:
                    lbl_txt = f"{label} ({val})" if val > 1 else f"{label}"
                detail_rows.append({"label": lbl_txt, "pts": pts})
        if min_val > 0 or min_pts != 0:
            detail_rows.append({"label": f"Played {min_val} min", "pts": min_pts})
        if eff_bonus != 0 or started or bps_val > 0:
            detail_rows.append({
                "label": f"Bonus ({bps_val} bps{' prov' if is_prov else ''})",
                "pts": eff_bonus,
            })
        blocks.append({
            "title": title,
            "full_title": full_title,
            "state": st_lbl,
            "rows": rows,
            "detail_rows": detail_rows,
            "total": tot,
            "started": bool(started or rows),
        })
    return blocks


def _enrich_manager_workspace(
    mid_target, entry, picks, hist, base_row, pmap, tmap, scores, tfx, gw, event,
    fx_by_team, fdr_map, xpts_map, eo_pct_map, safety_val, month_total_map=None,
    live_by_id=None, finfo=None, fx_by_fid=None,
    owned_league_pct_map=None, starts_league_pct_map=None,
):
    """Build complete per-manager card + 15-player table + Pitch View roster + impact bars."""
    h = sorted((x for x in (hist or {}).get("current", []) if type(x.get("event")) is int and x["event"] <= gw), key=lambda x: x["event"])
    eh = (picks or {}).get("entry_history") or {}
    active_chip = (picks or {}).get("active_chip")
    hits = number(eh.get("event_transfers_cost")) or 0
    transfers_n = number(eh.get("event_transfers")) or 0
    fin = finance_summary(entry or {}, eh, gw)
    seasons_info = season_summary(hist or {})
    rank_info = published_rank(entry or {}, hist or {}, gw)
    started_ev = (entry or {}).get("started_event") or (h[0]["event"] if h else 1)
    saved_ft = estimate_ft(hist or {}, started_ev, gw - 1) if h and gw > 1 else 1
    if saved_ft is None:
        saved_ft = 1
    next_gw = (gw + 1) if isinstance(gw, int) and gw < 38 else None
    next_ft = None
    if next_gw is not None:
        rows_next = list((hist or {}).get("current") or [])
        chips_next = list((hist or {}).get("chips") or [])
        if eh.get("event") == gw and type(eh.get("event_transfers")) is int and type(eh.get("event_transfers_cost")) is int:
            rows_next = [r for r in rows_next if r.get("event") != gw] + [eh]
            chips_next = [r for r in chips_next if r.get("event") != gw]
            if active_chip:
                chips_next.append({"event": gw, "name": active_chip})
        elif active_chip and not any(r.get("event") == gw for r in chips_next):
            chips_next.append({"event": gw, "name": active_chip})
        next_ft = estimate_ft({"current": rows_next, "chips": chips_next}, started_ev, gw)
        if next_ft is None:
            next_ft = 1

    valid = (picks or {}).get("picks") or []
    scored_rows = {}
    live_net = base_row.get("event_total")
    live_gross = base_row.get("event_total")
    finished_gw = bool(event.get("finished") and event.get("data_checked"))
    if len(valid) == 15 and scores:
        try:
            res = vx.score_team(valid, active_chip, hits, scores, vx._pinfo(pmap), tfx)
            live_net = res["net"]
            live_gross = res["gross"]
            scored_rows = {r["id"]: r for r in res["rows"]}
        except Exception:
            scored_rows = {}

    if finished_gw:
        cur_h = next((x for x in h if x["event"] == gw), {})
        if type(cur_h.get("points")) is int:
            live_gross = cur_h["points"]
            live_net = live_gross - hits

    players = []
    cap_name = "—"
    cap_id = None
    cap_live_state = None
    in_play_n = 0
    to_start_n = 0
    players_left_eff = 0.0
    expected_final = 0.0

    for pk in sorted(valid, key=lambda p: p.get("position", 99)):
        pid = pk.get("element")
        if pid not in pmap:
            continue
        raw = pmap[pid]
        tid = int(raw.get("team") or 0)
        tm = tmap.get(tid, {})
        sr = scored_rows.get(pid, {})
        vis = player_visual(pid, pmap, tmap) or {"id": pid, "name": raw.get("web_name") or "Unavailable"}
        mult = sr.get("mult") if isinstance(sr.get("mult"), int) else (pk.get("multiplier") if isinstance(pk.get("multiplier"), int) else (1 if pk["position"] <= 11 else 0))
        is_cap = bool(pk.get("is_captain"))
        is_vc = bool(pk.get("is_vice_captain"))
        if is_cap:
            cap_name = vis["name"]
            cap_id = pid

        fx_list = fx_by_team.get(tid, [])
        fdr_list = fdr_map.get(tid, [])
        if fx_list:
            opp_str = " + ".join(f"{x['opp']} ({'H' if x['home'] else 'A'})" for x in fx_list[:2])
            opp_full_str = " + ".join(f"{x.get('opp_full') or x['opp']} ({'H' if x['home'] else 'A'})" for x in fx_list[:2])
            fdr_vals = [x.get("fdr") for x in fdr_list if isinstance(x.get("fdr"), (int, float))]
            fdr_val = round(sum(fdr_vals) / len(fdr_vals), 1) if fdr_vals else 3.0
            st_text = fx_list[0]["status"]
            started = fx_list[0]["started"]
            finished = fx_list[0]["finished"]
        else:
            opp_str = "BGW"
            opp_full_str = "Blank Gameweek"
            fdr_val = None
            st_text = "Blank"
            started = False
            finished = True

        pts_raw = sr.get("points") if isinstance(sr.get("points"), int) else (scores.get(pid, {}).get("points") if scores else None)
        mins = sr.get("minutes") if isinstance(sr.get("minutes"), int) else (scores.get(pid, {}).get("minutes", 0) if scores else 0)
        if started and not finished and mins > 0:
            live_state = "playing"
        elif finished or (started and mins > 0):
            live_state = "played"
        elif not started and fx_list:
            live_state = "pending"
        else:
            live_state = "dnp"

        if is_cap:
            cap_live_state = live_state

        if mult > 0:
            if live_state == "playing":
                in_play_n += 1
            elif live_state == "pending":
                to_start_n += 1
            if not finished:
                players_left_eff += float(mult)

        gw_xp = xpts_map.get(int(pid))
        if finished or live_state == "played":
            expected_final += float(pts_raw or 0) * mult
        elif started and isinstance(pts_raw, int):
            rem_frac = max(0.0, (90 - mins) / 90.0)
            est_more = float(gw_xp or 0) * rem_frac
            expected_final += (float(pts_raw) + est_more) * mult
        else:
            expected_final += float(gw_xp or 0) * mult

        eo_pct = eo_pct_map.get(pid, 0.0)
        imp_pct = round(mult * 100.0 - eo_pct)
        try:
            owned_overall = round(float(raw.get("selected_by_percent") or 0), 1)
        except Exception:
            owned_overall = 0.0
        owned_league = round((owned_league_pct_map or {}).get(pid, 0.0), 1)
        starts_league = round((starts_league_pct_map or {}).get(pid, 0.0), 1)

        players.append({
            **vis,
            "team_code": tm.get("code"),
            "element_type": raw.get("element_type"),
            "slot": pk["position"],
            "is_starter": pk["position"] <= 11,
            "is_captain": is_cap,
            "is_vice": is_vc,
            "armband": "C" if is_cap else ("V" if is_vc else ""),
            "mult": mult,
            "opp": opp_str,
            "opp_full": opp_full_str,
            "opp_short": fx_list[0]["opp"] if fx_list else "BGW",
            "opp_home": fx_list[0]["home"] if fx_list else None,
            "opp_badge_urls": fx_list[0].get("opp_badge_urls", []) if fx_list else [],
            "kickoff": fx_list[0].get("kickoff", "") if fx_list else "",
            "fixtures_detail": [
                {
                    "opp": x["opp"],
                    "opp_full": x.get("opp_full") or x["opp"],
                    "home": x["home"],
                    "opp_badge_urls": x.get("opp_badge_urls", []),
                    "status": x["status"],
                    "kickoff": x.get("kickoff", ""),
                }
                for x in fx_list[:2]
            ],
            "fdr": fdr_val,
            "status": st_text,
            "live_state": live_state,
            "pts": pts_raw if isinstance(pts_raw, int) else 0,
            "contribution": (pts_raw * mult) if isinstance(pts_raw, int) else 0,
            "xpts": round(float(gw_xp), 1) if isinstance(gw_xp, (int, float)) else None,
            "minutes": mins,
            "eo_pct": round(eo_pct, 1),
            "starts_effective_pct": round(eo_pct, 1),
            "starts_league_pct": starts_league,
            "owned_league_pct": owned_league,
            "owned_overall_pct": owned_overall,
            "imp_pct": imp_pct,
            "price_tenths": raw.get("now_cost"),
            "breakdown": _player_live_breakdown(pid, raw.get("element_type"), tid, live_by_id, finfo, fx_by_fid, tmap, gw),
        })

    expected_final = round(expected_final - hits)

    chips_hist = []
    for c in (hist or {}).get("chips", []):
        g = c.get("event")
        code = chip_short(c.get("name"), g)
        if code and isinstance(g, int) and g <= gw:
            chips_hist.append({"code": code, "name": c.get("name"), "gw": g})
    if active_chip and chip_short(active_chip, gw):
        sc = chip_short(active_chip, gw)
        if not any(x["gw"] == gw for x in chips_hist):
            chips_hist.append({"code": sc, "name": active_chip, "gw": gw})

    total_pts = base_row.get("total")
    cur_h_row = next((x for x in h if x["event"] == gw), {})
    prev_h = next((x for x in h if x["event"] == gw - 1), {})
    if finished_gw and isinstance(cur_h_row.get("total_points"), int):
        total_pts = cur_h_row["total_points"]
    elif isinstance(prev_h.get("total_points"), int) and isinstance(live_net, int):
        total_pts = prev_h["total_points"] + live_net
    elif gw == started_ev and isinstance(live_net, int):
        total_pts = live_net

    ev_avg = event.get("average_entry_score") if isinstance(event.get("average_entry_score"), int) and event.get("average_entry_score") > 0 else None
    safe_ref = safety_val if isinstance(safety_val, int) else ev_avg
    safe_diff = (live_net - safe_ref) if isinstance(live_net, int) and isinstance(safe_ref, int) else None

    owned_ids = {p["id"] for p in players}
    other_important = []
    for pid, eo in sorted(eo_pct_map.items(), key=lambda x: (-x[1], x[0])):
        if pid in owned_ids or eo < 1.0 or pid not in pmap:
            continue
        raw = pmap[pid]
        tid = int(raw.get("team") or 0)
        vis = player_visual(pid, pmap, tmap) or {"id": pid, "name": raw.get("web_name") or ""}
        fx_list = fx_by_team.get(tid, [])
        fdr_list = fdr_map.get(tid, [])
        opp_str = " + ".join(f"{x['opp']} ({'H' if x['home'] else 'A'})" for x in fx_list[:2]) if fx_list else "BGW"
        opp_full_str = " + ".join(f"{x.get('opp_full') or x['opp']} ({'H' if x['home'] else 'A'})" for x in fx_list[:2]) if fx_list else "Blank Gameweek"
        fdr_vals = [x.get("fdr") for x in fdr_list if isinstance(x.get("fdr"), (int, float))]
        fdr_val = round(sum(fdr_vals) / len(fdr_vals), 1) if fdr_vals else None
        pts_raw = scores.get(pid, {}).get("points", 0) if scores else 0
        try:
            owned_overall = round(float(raw.get("selected_by_percent") or 0), 1)
        except Exception:
            owned_overall = 0.0
        other_important.append({
            **vis,
            "team_code": (tmap.get(tid) or {}).get("code"),
            "element_type": raw.get("element_type"),
            "price_tenths": raw.get("now_cost"),
            "opp": opp_str, "opp_full": opp_full_str, "fdr": fdr_val,
            "status": fx_list[0]["status"] if fx_list else "Blank",
            "pts": pts_raw if isinstance(pts_raw, int) else 0,
            "imp_pct": -round(eo),
            "eo_pct": round(eo, 1),
            "starts_effective_pct": round(eo, 1),
            "starts_league_pct": round((starts_league_pct_map or {}).get(pid, 0.0), 1),
            "owned_league_pct": round((owned_league_pct_map or {}).get(pid, 0.0), 1),
            "owned_overall_pct": owned_overall,
            "breakdown": _player_live_breakdown(pid, raw.get("element_type"), tid, live_by_id, finfo, fx_by_fid, tmap, gw),
        })
        if len(other_important) >= 13:
            break

    val_m = round(fin["value"] / 10, 1) if isinstance(fin.get("value"), int) else None
    sq_m = round(fin["squad_value"] / 10, 1) if isinstance(fin.get("squad_value"), int) else None
    bank_m = round(fin["bank"] / 10, 1) if isinstance(fin.get("bank"), int) else None
    cur_chip_short = chip_short(active_chip, gw)

    past_seasons = [
        {
            "season": str(r.get("season_name") or ""),
            "rank": number(r.get("rank")),
            "points": number(r.get("total_points")),
        }
        for r in sorted(
            (x for x in (hist or {}).get("past", []) if isinstance(x.get("season_name"), str) and x.get("season_name")),
            key=lambda x: x.get("season_name", ""),
            reverse=True,
        )
    ]

    rich_history = []
    chip_by_gw = {c["gw"]: c["code"] for c in chips_hist if c.get("gw")}
    seen_gws = set()
    for x in sorted(h, key=lambda r: int(r.get("event") or 0)):
        egw = int(x.get("event") or 0)
        if not egw or egw > gw:
            continue
        seen_gws.add(egw)
        or_val = x.get("overall_rank")
        gw_rk = x.get("rank")
        pts_v = x.get("points")
        tc_v = -int(x.get("event_transfers_cost") or 0)
        tot_v = x.get("total_points")
        if egw == gw:
            if rank_info.get("official_rank"):
                or_val = rank_info["official_rank"]
            if rank_info.get("gw_rank"):
                gw_rk = rank_info["gw_rank"]
            if isinstance(live_gross, int):
                pts_v = live_gross
            if isinstance(hits, int):
                tc_v = -int(hits)
            if isinstance(total_pts, int):
                tot_v = total_pts
        rich_history.append({
            "gw": egw,
            "total": tot_v,
            "points": pts_v,
            "tc": tc_v,
            "rank": or_val,
            "gw_rank": gw_rk,
            "chip": chip_by_gw.get(egw) or (cur_chip_short if egw == gw else None),
        })
    if gw not in seen_gws and (rank_info.get("official_rank") or isinstance(live_gross, int)):
        rich_history.append({
            "gw": gw,
            "total": total_pts,
            "points": live_gross,
            "tc": -int(hits or 0),
            "rank": rank_info.get("official_rank"),
            "gw_rank": rank_info.get("gw_rank"),
            "chip": cur_chip_short,
        })

    return {
        "id": mid_target,
        "team": base_row.get("team") or (entry or {}).get("name") or f"Team {mid_target}",
        "manager": base_row.get("manager") or " ".join(str((entry or {}).get(k) or "").strip() for k in ("player_first_name", "player_last_name")).strip(),
        "rank": base_row.get("rank"),
        "last_rank": base_row.get("last_rank"),
        "movement": base_row.get("movement"),
        "seasons": seasons_info.get("season_count"),
        "last3_avg": seasons_info.get("season_avg"),
        "past_seasons": past_seasons,
        "total_points": total_pts,
        "gw_net": live_net if isinstance(live_net, int) else 0,
        "gw_gross": live_gross if isinstance(live_gross, int) else 0,
        "expected_final_points": expected_final,
        "transfers_count": transfers_n,
        "saved_ft": saved_ft,
        "next_ft": next_ft,
        "next_gw": next_gw,
        "hits": hits,
        "live_rank": rank_info.get("official_rank"),
        "rank_change": rank_info.get("rank_change"),
        "gw_rank": rank_info.get("gw_rank"),
        "chip": cur_chip_short,
        "used_chips": chips_hist,
        "value_m": val_m,
        "squad_value_m": sq_m,
        "bank_m": bank_m,
        "safety_score": safe_ref,
        "safety_margin": safe_diff,
        "captain_name": cap_name,
        "captain_id": cap_id,
        "captain_live_state": cap_live_state,
        "in_play": in_play_n,
        "to_start": to_start_n,
        "players_left": round(players_left_eff, 1),
        "month_total": (month_total_map or {}).get(mid_target) or sum(int(x.get("points") or 0) - int(x.get("event_transfers_cost") or 0) for x in h[-4:]) if h else None,
        "players": players,
        "other_important": other_important,
        "history": rich_history,
    }


def _build_phases(boot, target_gw):
    """Build started official FPL monthly phases + Start to Date option."""
    raw_phases = [p for p in (boot.get("phases") or []) if isinstance(p, dict)]
    months = []
    for p in raw_phases:
        pid = p.get("id")
        name = str(p.get("name") or "").strip()
        s = number(p.get("start_event"))
        e = number(p.get("stop_event"))
        if not name or name.lower() == "overall" or pid == 1 or not isinstance(s, int) or not isinstance(e, int):
            continue
        if pid in range(2, 12) and 1 <= s <= target_gw:
            months.append({
                "key": str(pid),
                "id": pid,
                "name": name,
                "start_event": s,
                "stop_event": min(e, target_gw),
                "official_stop": e,
            })
    active = next((m for m in months if m["start_event"] <= target_gw <= m["official_stop"]), None)
    if active is None and months:
        active = months[-1]
    items = [{
        "key": "start_to_date",
        "id": 0,
        "name": "Start to Date",
        "start_event": 1,
        "stop_event": target_gw,
    }] + list(reversed(months))
    return {
        "default_key": active["key"] if active else "start_to_date",
        "active": active,
        "items": items,
    }


def _phase_points(rich_history, start_gw, stop_gw):
    """Exact net FPL points (points + tc) across [start_gw, stop_gw]."""
    if not rich_history or not isinstance(start_gw, int) or not isinstance(stop_gw, int):
        return None
    pts = 0
    seen = False
    for r in rich_history:
        g = r.get("gw")
        if isinstance(g, int) and start_gw <= g <= stop_gw:
            if r.get("points") is not None:
                pts += int(r.get("points") or 0) + int(r.get("tc") or 0)
                seen = True
    return pts if seen else None


def _compute_stats_and_feed(
    my_id, teams_by_id, pmap, tmap, scores, live, fx, gw, league_eo_pct,
    owned_league_pct_map=None, starts_league_pct_map=None, live_by_id=None, finfo=None,
):
    """Build exact Stats tab comparison (Overview, Used Chips, Captains) + compact Matchday Brief."""
    my_team = teams_by_id.get(my_id)
    rest = [t for tid, t in teams_by_id.items() if tid != my_id]
    rest_all = rest if rest else ([my_team] if my_team else [])

    def avg_field(lst, key):
        vals = [float(x[key]) for x in lst if x and isinstance(x.get(key), (int, float))]
        return round(sum(vals) / len(vals), 1) if vals else 0.0

    overview = {
        "my_gw_net": round(float(my_team["gw_net"]), 1) if my_team else 0.0,
        "rest_gw_net": avg_field(rest_all, "gw_net"),
        "my_players_left": round(float(my_team["players_left"]), 1) if my_team else 0.0,
        "rest_players_left": avg_field(rest_all, "players_left"),
        "my_total": round(float(my_team["total_points"]), 1) if my_team and my_team.get("total_points") is not None else 0.0,
        "rest_total": avg_field(rest_all, "total_points"),
        "my_value": round(float(my_team["value_m"]), 1) if my_team and my_team.get("value_m") is not None else 0.0,
        "rest_value": avg_field(rest_all, "value_m"),
    }

    chip_specs = [
        ("wildcard", "Wildcard", 1),
        ("bboost", "Bench Boost", 1),
        ("freehit", "Free Hit", 1),
        ("3xc", "Triple Captain", 1),
        ("wildcard", "Wildcard 2", 2),
        ("bboost", "Bench Boost 2", 2),
        ("freehit", "Free Hit 2", 2),
        ("3xc", "Triple Captain 2", 2),
    ]
    used_chips = []
    for raw_name, label, half in chip_specs:
        g_lo, g_hi = (1, 19) if half == 1 else (20, 38)
        my_use = next((c["gw"] for c in (my_team or {}).get("used_chips", []) if c["name"] == raw_name and g_lo <= c["gw"] <= g_hi), None)
        cur_gw_cnt = sum(1 for t in rest_all if any(c["name"] == raw_name and c["gw"] == gw and g_lo <= gw <= g_hi for c in t.get("used_chips", [])))
        season_cnt = sum(1 for t in rest_all if any(c["name"] == raw_name and g_lo <= c["gw"] <= g_hi for c in t.get("used_chips", [])))
        denom = max(1, len(rest_all))
        used_chips.append({
            "label": label,
            "half": half,
            "my_team": f"GW {my_use}" if my_use else "Not used",
            "my_used": bool(my_use),
            "current_gw_pct": round(100.0 * cur_gw_cnt / denom, 1),
            "season_pct": round(100.0 * season_cnt / denom, 1),
        })

    cap_counts = Counter()
    all_teams = list(teams_by_id.values())
    n_teams = max(1, len(all_teams))
    for t in all_teams:
        cap = next((p for p in t.get("players", []) if p.get("is_captain")), None)
        if cap:
            cap_counts[cap["id"]] += 1
    captains = []
    for pid, cnt in cap_counts.most_common(8):
        vis = player_visual(pid, pmap, tmap) or {"id": pid, "name": "Player"}
        pts = scores.get(pid, {}).get("points", 0) if scores else 0
        captains.append({
            **vis,
            "pts": pts if isinstance(pts, int) else 0,
            "count": cnt,
            "pct": round(100.0 * cnt / n_teams, 1),
        })

    # Compact Matchday Brief: one row per player-fixture
    my_mult_by_id = {p["id"]: p.get("mult", 0) for p in (my_team or {}).get("players", [])}
    rest_eo = Counter()
    for t in rest_all:
        for p in t.get("players", []):
            rest_eo[p["id"]] += p.get("mult", 0)
    denom_rest = max(1, len(rest_all))

    fx_by_fid = {int(f["id"]): f for f in (fx or []) if f.get("id")}
    feed_events = []
    for el in (live or {}).get("elements", []) or []:
        pid = int(el.get("id") or 0)
        if pid not in pmap:
            continue
        my_m = my_mult_by_id.get(pid, 0)
        r_eo = rest_eo[pid] / denom_rest
        if my_m == 0 and r_eo < 0.08:
            continue
        raw = pmap[pid]
        vis = player_visual(pid, pmap, tmap) or {"id": pid, "name": raw.get("web_name") or "Player", "badge_urls": []}
        tm_name = tmap.get(raw.get("team"), {}).get("short_name") or tmap.get(raw.get("team"), {}).get("name") or ""
        el_mins = int((el.get("stats") or {}).get("minutes") or 0)
        for ex in el.get("explain") or []:
            fi = fx_by_fid.get(int(ex.get("fixture") or 0), {})
            if not fi.get("started") and not fi.get("finished"):
                continue
            ko_short, _ = _format_kickoff(fi.get("kickoff_time"))
            mins = None
            tot_pts = 0
            parts = []
            for st in ex.get("stats") or []:
                ident = st.get("identifier")
                pts = int(st.get("points") or 0)
                if ident == "minutes":
                    mins = int(st.get("value") or 0)
                tot_pts += pts
                if pts != 0:
                    lbl = {
                        "minutes": "Played",
                        "goals_scored": "Goal",
                        "assists": "Assist",
                        "clean_sheets": "CS",
                        "bonus": "Bonus",
                        "saves": "Saves",
                        "penalties_saved": "Pen Save",
                        "yellow_cards": "YC",
                        "red_cards": "RC",
                        "own_goals": "OG",
                        "penalties_missed": "Pen Miss",
                    }.get(ident, str(ident or "").replace("_", " ").title())
                    parts.append(f"{lbl} {'+' if pts > 0 else ''}{pts}")
            if mins is None:
                mins = el_mins
            if tot_pts == 0 and mins == 0:
                continue
            imp = round(tot_pts * (my_m - r_eo), 1)
            if abs(imp) < 0.05 and my_m == 0:
                continue
            try:
                owned_ov = round(float(raw.get("selected_by_percent") or 0), 1)
            except Exception:
                owned_ov = 0.0
            tid_raw = int(raw.get("team") or 0)
            feed_events.append({
                "id": pid,
                "gw": gw,
                "minutes": mins,
                "time": ko_short,
                "kickoff": fi.get("kickoff_time") or "",
                "player": vis.get("name") or raw.get("web_name") or "Player",
                "badge_urls": vis.get("badge_urls") or [],
                "club": tm_name,
                "team_short": vis.get("team_short") or tm_name,
                "team_code": (tmap.get(tid_raw) or {}).get("code"),
                "element_type": raw.get("element_type"),
                "price_tenths": raw.get("now_cost"),
                "owned_overall_pct": owned_ov,
                "starts_effective_pct": round((league_eo_pct or {}).get(pid, 0.0), 1),
                "starts_league_pct": round((starts_league_pct_map or {}).get(pid, 0.0), 1),
                "owned_league_pct": round((owned_league_pct_map or {}).get(pid, 0.0), 1),
                "pts": tot_pts,
                "pts_text": f"+{tot_pts}" if tot_pts > 0 else str(tot_pts),
                "detail": ", ".join(parts) if parts else f"{mins} min",
                "impact": imp,
            })
    feed_events.sort(key=lambda e: (abs(e["impact"]), abs(e["pts"]), e["kickoff"]), reverse=True)
    top_events = feed_events[:12]
    if live_by_id:
        for ev in top_events:
            pid = int(ev["id"])
            raw = pmap.get(pid) or {}
            ev["breakdown"] = _player_live_breakdown(pid, raw.get("element_type"), raw.get("team"), live_by_id, finfo, fx_by_fid, tmap, gw)

    return {
        "overview": overview,
        "used_chips": used_chips,
        "captains": captains,
        "my_feed": {
            "points_diff": round(overview["my_gw_net"] - overview["rest_gw_net"], 1),
            "players_left_diff": round(overview["my_players_left"] - overview["rest_players_left"], 1),
            "events": feed_events[:12],
        },
    }


def _transfer_suggestions(
    my_team, pmap, tmap, fx_by_team, fdr_map, xpts_map, boot,
    eo_pct_map=None, owned_league_pct_map=None, starts_league_pct_map=None,
    scores=None, live_by_id=None, finfo=None, fx_by_fid=None, gw=None,
):
    """Build concise transfer suggestions sorted by VORTEX projected points."""
    if not my_team:
        return []
    owned = {p["id"] for p in my_team.get("players", [])}
    bank_tenths = round((my_team.get("bank_m") or 0.0) * 10)
    max_sell = max((p.get("price_tenths") or 45 for p in my_team.get("players", [])), default=60)
    budget = max_sell + bank_tenths
    cands = []
    for pid, raw in pmap.items():
        if pid in owned or raw.get("status") not in ("a", None):
            continue
        cost = raw.get("now_cost") or 0
        if cost <= 0 or cost > budget:
            continue
        xp = xpts_map.get(int(pid))
        if not isinstance(xp, (int, float)) or xp <= 0:
            continue
        tid = int(raw.get("team") or 0)
        fx_list = fx_by_team.get(tid, [])
        fdr_list = fdr_map.get(tid, [])
        opp_str = " + ".join(f"{x['opp']} ({'H' if x['home'] else 'A'})" for x in fx_list[:2]) if fx_list else "BGW"
        opp_full_str = " + ".join(f"{x.get('opp_full') or x['opp']} ({'H' if x['home'] else 'A'})" for x in fx_list[:2]) if fx_list else "Blank Gameweek"
        fdr_vals = [x.get("fdr") for x in fdr_list if isinstance(x.get("fdr"), (int, float))]
        fdr_val = round(sum(fdr_vals) / len(fdr_vals), 1) if fdr_vals else None
        vis = player_visual(pid, pmap, tmap) or {"id": pid, "name": raw.get("web_name") or ""}
        try:
            owned_overall = round(float(raw.get("selected_by_percent") or 0), 1)
        except Exception:
            owned_overall = 0.0
        eo_v = round((eo_pct_map or {}).get(pid, 0.0), 1)
        pts_raw = scores.get(pid, {}).get("points", 0) if scores else 0
        cands.append({
            **vis,
            "team_code": (tmap.get(tid) or {}).get("code"),
            "element_type": raw.get("element_type"),
            "price_tenths": cost,
            "opp": opp_str, "opp_full": opp_full_str, "fdr": fdr_val,
            "status": f"£{cost / 10:.1f}m",
            "pts": pts_raw if isinstance(pts_raw, int) else 0,
            "xpts": round(float(xp), 1),
            "form": raw.get("form"),
            "eo_pct": eo_v,
            "starts_effective_pct": eo_v,
            "starts_league_pct": round((starts_league_pct_map or {}).get(pid, 0.0), 1),
            "owned_league_pct": round((owned_league_pct_map or {}).get(pid, 0.0), 1),
            "owned_overall_pct": owned_overall,
            "breakdown": _player_live_breakdown(pid, raw.get("element_type"), tid, live_by_id, finfo, fx_by_fid, tmap, gw) if live_by_id else [],
        })
    cands.sort(key=lambda c: (-c["xpts"], c["id"]))
    return cands[:13]


async def workspace(mid, category, kind, lid_or_key, page=1, gw=None):
    """Fetch complete single-page League Workspace: Standings, My Team, All Rivals, Stats, Feed, Matches."""
    if not valid_id(mid):
        raise ValueError("Invalid manager ID")
    mid = int(mid)
    boot, fx, own_entry = await asyncio.gather(vx.bootstrap(), vx.fixtures(), vx.manager_entry(mid))
    if own_entry.get("id") != mid:
        raise ValueError("Manager unavailable")

    current_gw = vx.live_target_gw(boot) or 1
    target_gw = gw if (isinstance(gw, int) and 1 <= gw <= current_gw) else current_gw
    event = next((e for e in boot.get("events", []) if e.get("id") == target_gw), {})
    pmap, tmap = vx.maps(boot)

    # Resolve league or tier target
    league_meta = {"id": None, "kind": "classic", "name": "League", "category": category}
    if category == "special" and lid_or_key == "content_creators":
        fetch_kind, fetch_lid = "classic", 0
        league_meta = {
            "id": "content_creators",
            "kind": "classic",
            "name": "Content Creators",
            "category": "special",
            "subtitle": "Active YouTube & social media FPL creators",
        }
        raw_rows, cc_has_next = await _content_creators_standings(page)
        block = {"has_next": cc_has_next}
    else:
        if category == "tier" and lid_or_key in TIER_PAGES:
            target_page, label = TIER_PAGES[lid_or_key]
            fetch_kind, fetch_lid = "classic", 314
            use_page = target_page + (page - 1)
            league_meta = {"id": 314, "kind": "classic", "name": f"Overall · {label}", "category": category, "tier_key": lid_or_key}
        elif category in ("general", "special") and lid_or_key in PUBLIC_LEAGUES:
            fetch_kind, fetch_lid, label = PUBLIC_LEAGUES[lid_or_key]
            use_page = page
            # If user is in a matching country/special league, prefer that label
            own_match = next((x for x in memberships(own_entry) if x["id"] == fetch_lid), None)
            league_meta = {"id": fetch_lid, "kind": fetch_kind, "name": (own_match or {}).get("name") or label, "category": category}
        else:
            if kind not in ("classic", "h2h") or not valid_id(lid_or_key):
                raise ValueError("Invalid league ID")
            fetch_kind, fetch_lid = kind, int(lid_or_key)
            use_page = page
            own_match = next((x for x in memberships(own_entry) if x["id"] == fetch_lid and x["kind"] == fetch_kind), None)
            league_meta = {"id": fetch_lid, "kind": fetch_kind, "name": (own_match or {}).get("name") or f"League {fetch_lid}", "category": "league"}

        st_key = f"leagues-{fetch_kind}/{fetch_lid}/standings/?page_standings={use_page}"
        st_data = await vx.fpl_get(st_key, 60)
        league_obj = st_data.get("league") or {}
        block = st_data.get("standings") or {}
        raw_rows = (block.get("results") or [])[:WORKSPACE_ROWS]
        league_meta["name"] = league_obj.get("name") or league_meta["name"]
        if category == "tier" and lid_or_key in TIER_PAGES:
            league_meta["name"] = TIER_PAGES[lid_or_key][1]

    # Build base standings rows & ensure own manager mid is included for comparison
    base_rows = {}
    ordered_ids = []
    for x in raw_rows:
        eid = x.get("entry")
        if not valid_id(eid):
            continue
        eid = int(eid)
        rk, lr = number(x.get("rank")), number(x.get("last_rank"))
        row = {
            "id": eid, "rank": rk, "last_rank": lr,
            "movement": lr - rk if rk and lr else None,
            "team": x.get("entry_name") or f"Team {eid}",
            "manager": x.get("player_name") or "",
            "total": number(x.get("total")),
            "event_total": number(x.get("event_total")),
            "is_self": eid == mid,
        }
        base_rows[eid] = row
        ordered_ids.append(eid)

    if mid not in base_rows:
        own_m = next((x for x in memberships(own_entry) if x["id"] == fetch_lid and x["kind"] == fetch_kind), None)
        base_rows[mid] = {
            "id": mid,
            "rank": (own_m or {}).get("rank") or own_entry.get("summary_overall_rank"),
            "last_rank": (own_m or {}).get("last_rank"),
            "movement": (own_m or {}).get("movement"),
            "team": own_entry.get("name") or f"Team {mid}",
            "manager": " ".join(str(own_entry.get(k) or "").strip() for k in ("player_first_name", "player_last_name")).strip(),
            "total": own_entry.get("summary_overall_points"),
            "event_total": own_entry.get("summary_event_points"),
            "is_self": True,
        }

    enrich_ids = list(dict.fromkeys([mid] + ordered_ids[:ENRICH_LIMIT]))

    live, fx_gw = await vx._live_inputs(target_gw)
    stamp = vx.CACHE_META.get(f"event/{target_gw}/live/")
    live_ok = bool(live.get("elements") and fx_gw)
    scores = vx.live_player_scores(live, fx_gw) if live_ok else {}
    live_by_id = {int(el["id"]): el for el in (live.get("elements") or []) if el.get("id") is not None} if live_ok else {}
    finfo = vx.live_fixture_table(fx_gw) if fx_gw else {}
    fx_by_fid = {int(f["id"]): f for f in (fx_gw or []) if f.get("id")} if fx_gw else {}
    tfx = vx.team_fixture_status(fx_gw)
    fx_by_team, matches_obj = _fixture_info_by_team(fx_gw, tmap, target_gw)
    fdr_map = _team_fdr_for_gw(boot, fx, tmap, target_gw)
    xpts_map = _player_xpts_for_gw(boot, fx, target_gw, pmap)

    safety_val = None
    try:
        import home_live_tracker
        s_res = await asyncio.wait_for(home_live_tracker.completed_safety(mid, target_gw, summary_only=True), timeout=2.5)
        if isinstance(s_res.get("safety"), int):
            safety_val = s_res["safety"]
    except Exception:
        safety_val = None

    sem = asyncio.Semaphore(8)
    fetched = {}

    async def load_one(eid):
        async with sem:
            try:
                ent = own_entry if eid == mid else await vx.manager_entry(eid)
                picks, hist = await asyncio.gather(vx.manager_picks(eid, target_gw), vx.manager_history(eid))
                fetched[eid] = (ent if isinstance(ent, dict) else {}, picks if isinstance(picks, dict) else {}, hist if isinstance(hist, dict) else {})
            except Exception:
                fetched[eid] = ({}, {}, {})

    await asyncio.gather(*(load_one(eid) for eid in enrich_ids))

    # First pass: compute league-wide effective ownership %, starts %, and owned % across loaded managers
    eo_sum = Counter()
    owned_sum = Counter()
    starts_sum = Counter()
    valid_league_teams = [eid for eid in enrich_ids if len((fetched.get(eid, ({}, {}, {}))[1]).get("picks") or []) == 15]
    denom = max(1, len(valid_league_teams))
    for eid in valid_league_teams:
        picks_d = fetched[eid][1]
        seen_pid = set()
        for pk in picks_d.get("picks") or []:
            pid = pk.get("element")
            mult = pk.get("multiplier")
            if isinstance(pid, int):
                if pid not in seen_pid:
                    owned_sum[pid] += 1
                    seen_pid.add(pid)
                if isinstance(mult, int):
                    eo_sum[pid] += mult
                    if mult > 0:
                        starts_sum[pid] += 1
    eo_pct_map = {pid: 100.0 * total / denom for pid, total in eo_sum.items()}
    owned_league_pct_map = {pid: 100.0 * total / denom for pid, total in owned_sum.items()}
    starts_league_pct_map = {pid: 100.0 * total / denom for pid, total in starts_sum.items()}

    phases_payload = _build_phases(boot, target_gw)
    active_phase = phases_payload.get("active")

    # Second pass: build rich workspace profiles
    teams_by_id = {}
    for eid in enrich_ids:
        ent, picks_d, hist_d = fetched.get(eid, ({}, {}, {}))
        if not picks_d.get("picks"):
            continue
        prof = _enrich_manager_workspace(
            eid, ent, picks_d, hist_d, base_rows[eid], pmap, tmap, scores, tfx,
            target_gw, event, fx_by_team, fdr_map, xpts_map, eo_pct_map, safety_val,
            live_by_id=live_by_id, finfo=finfo, fx_by_fid=fx_by_fid,
            owned_league_pct_map=owned_league_pct_map,
            starts_league_pct_map=starts_league_pct_map,
        )
        if active_phase and prof.get("history"):
            exact_mo = _phase_points(prof["history"], active_phase["start_event"], active_phase["stop_event"])
            if exact_mo is not None:
                prof["month_total"] = exact_mo
        teams_by_id[eid] = prof

    # Merge enriched summary metrics back into standings rows
    standings_rows = []
    for eid in ordered_ids:
        row = dict(base_rows[eid])
        tm = teams_by_id.get(eid)
        if tm:
            row.update({
                "captain_name": tm["captain_name"],
                "captain_id": tm.get("captain_id"),
                "captain_live_state": tm.get("captain_live_state"),
                "chip": tm["chip"],
                "in_play": tm["in_play"],
                "to_start": tm["to_start"],
                "gw_net": tm["gw_net"],
                "safety_score": tm["safety_score"],
                "safety_margin": tm["safety_margin"],
                "month_total": tm["month_total"],
                "total": tm["total_points"] if tm.get("total_points") is not None else row["total"],
                "enriched": True,
            })
        else:
            ev_tot = row.get("event_total")
            row.update({
                "captain_name": "—", "captain_id": None, "captain_live_state": None,
                "chip": None, "in_play": None, "to_start": None,
                "gw_net": ev_tot, "safety_score": safety_val,
                "safety_margin": (ev_tot - safety_val) if (isinstance(ev_tot, int) and isinstance(safety_val, int)) else None,
                "month_total": None, "enriched": False,
            })
        standings_rows.append(row)

    stats_feed = _compute_stats_and_feed(
        mid, teams_by_id, pmap, tmap, scores, live, fx_gw, target_gw, eo_pct_map,
        owned_league_pct_map=owned_league_pct_map,
        starts_league_pct_map=starts_league_pct_map,
        live_by_id=live_by_id,
        finfo=finfo,
    )
    my_team = teams_by_id.get(mid)
    suggestions = _transfer_suggestions(
        my_team, pmap, tmap, fx_by_team, fdr_map, xpts_map, boot,
        eo_pct_map=eo_pct_map,
        owned_league_pct_map=owned_league_pct_map,
        starts_league_pct_map=starts_league_pct_map,
        scores=scores, live_by_id=live_by_id, finfo=finfo, fx_by_fid=fx_by_fid, gw=target_gw,
    )
    ml_advice = _build_mini_league_advice(my_team, standings_rows, pmap, tmap, fx, boot, eo_pct_map, target_gw)

    return {
        "league": league_meta,
        "gw": target_gw,
        "current_gw": current_gw,
        "page": page,
        "has_next": bool(block.get("has_next")),
        "my_id": mid,
        "safety_score": safety_val,
        "phases": phases_payload,
        "standings": standings_rows,
        "my_team": my_team,
        "teams": {str(k): v for k, v in teams_by_id.items()},
        "stats": {
            "overview": stats_feed["overview"],
            "used_chips": stats_feed["used_chips"],
            "captains": stats_feed["captains"],
        },
        "my_feed": stats_feed["my_feed"],
        "matches": matches_obj,
        "transfer_suggestions": suggestions,
        "mini_league_advice": ml_advice,
        "source_time": stamp,
    }


async def single_team(mid, target_mid, gw=None):
    """Fetch enriched team breakdown on demand when clicking a standings row beyond initial enrichment."""
    if not valid_id(mid) or not valid_id(target_mid):
        raise ValueError("Invalid manager ID")
    mid, target_mid = int(mid), int(target_mid)
    boot, fx = await asyncio.gather(vx.bootstrap(), vx.fixtures())
    target_gw = gw if (isinstance(gw, int) and 1 <= gw <= (vx.live_target_gw(boot) or 1)) else (vx.live_target_gw(boot) or 1)
    event = next((e for e in boot.get("events", []) if e.get("id") == target_gw), {})
    pmap, tmap = vx.maps(boot)
    live, fx_gw = await vx._live_inputs(target_gw)
    live_ok = bool(live.get("elements") and fx_gw)
    scores = vx.live_player_scores(live, fx_gw) if live_ok else {}
    live_by_id = {int(el["id"]): el for el in (live.get("elements") or []) if el.get("id") is not None} if live_ok else {}
    finfo = vx.live_fixture_table(fx_gw) if fx_gw else {}
    fx_by_fid = {int(f["id"]): f for f in (fx_gw or []) if f.get("id")} if fx_gw else {}
    tfx = vx.team_fixture_status(fx_gw)
    fx_by_team, _ = _fixture_info_by_team(fx_gw, tmap, target_gw)
    fdr_map = _team_fdr_for_gw(boot, fx, tmap, target_gw)
    xpts_map = _player_xpts_for_gw(boot, fx, target_gw, pmap)
    ent, picks_d, hist_d = await asyncio.gather(vx.manager_entry(target_mid), vx.manager_picks(target_mid, target_gw), vx.manager_history(target_mid))
    if ent.get("id") != target_mid:
        raise ValueError("Manager unavailable")
    base_row = {
        "id": target_mid,
        "rank": ent.get("summary_overall_rank"),
        "last_rank": None,
        "movement": None,
        "team": ent.get("name"),
        "manager": " ".join(str(ent.get(k) or "").strip() for k in ("player_first_name", "player_last_name")).strip(),
        "total": ent.get("summary_overall_points"),
        "event_total": ent.get("summary_event_points"),
    }
    eo_pct_map = {}
    for pk in picks_d.get("picks") or []:
        raw_own = pmap.get(pk.get("element"), {}).get("selected_by_percent")
        try:
            eo_pct_map[pk["element"]] = float(raw_own or 0.0)
        except Exception:
            eo_pct_map[pk["element"]] = 0.0
    return _enrich_manager_workspace(
        target_mid, ent, picks_d, hist_d, base_row, pmap, tmap, scores, tfx,
        target_gw, event, fx_by_team, fdr_map, xpts_map, eo_pct_map, None,
        live_by_id=live_by_id, finfo=finfo, fx_by_fid=fx_by_fid,
    )


def apply(page):
    anchors = {
        '<section id="rivals" class="page"></section>': '<section id="rivals" class="page"></section><section id="minileague" class="page"></section>',
        "if(id==='rivals')rvOpen();": "if(id==='rivals')rvOpen();if(id==='minileague')mlOpen();",
        "</style></head>": CSS + "\n</style></head>",
        "</script></body></html>": JS + "\n</script></body></html>",
    }
    for old, new in anchors.items():
        if page.count(old) != 1:
            raise RuntimeError("Mini League anchor changed: " + old)
        page = page.replace(old, new, 1)
    marker = "'+homeSocial()+'"
    if page.count(marker) != 1:
        raise RuntimeError("Home community insertion changed")
    page = page.replace(marker, "", 1)
    start = page.index("function homeSocial(){")
    end = page.index("\n", start)
    page = page[:start] + SOCIAL_JS + page[end:]
    anchor = '</main>\n<nav class="footer">'
    if page.count(anchor) != 1:
        raise RuntimeError("Shared community insertion changed")
    page = page.replace(anchor, '<nav id="vxCommunityStrip" aria-label="VORTEX COMMUNITY"></nav><div class="vx-soc-note" role="note"><p>FPL VORTEX | Independent, data-driven Fantasy Premier League analytics. Official FPL data and independent VORTEX mathematical projections.</p><p>Forecasts are estimates, not guarantees. Not affiliated with or endorsed by the Premier League. Third-party imagery and trademarks belong to their respective rights holders.</p></div>' + anchor, 1)
    notes = {
        "Actual official FPL statistics. AVG = earlier played gameweeks; — = no appearance or missing data.": "",
        " *Current GW may still change.": "",
        "Official FPL gameweek transfer totals.": "",
        "Official FPL injury, doubt and suspension statuses only. News dates are supplied by FPL; older active injuries remain visible. Loans and departed players excluded.": "",
        " · current price and ownership. Click any column to sort.": "",
        "Official FPL price-change predictor · scheduled 00:00 UK daily · estimates are not guarantees. Dashboard refreshes every 30 minutes.": "Price forecasts · estimates",
        "Published overall rank, logarithmic scale, best rank at top. Current page only; not historic mini-league rank.": "Overall rank · log scale · displayed managers",
        "*FT is next-GW opening allowance reconstructed from published history. Data is enriched in batches of 10; unavailable data stays blank.": "*FT = reconstructed next-GW allowance.",
    }
    for old, new in notes.items():
        page = page.replace(old, new)
    return page.replace("</script></body></html>", CHIP_DISPLAY_JS + "\n</script></body></html>", 1)


SOCIAL_JS = r"""HOME_CFG.tiktok='https://www.tiktok.com/@fpl_vortex';SOC_ICONS.tiktok='<svg viewBox="0 0 24 24"><path d="M16.6 2c.4 2.8 2 4.5 4.8 4.7v3.5a9 9 0 0 1-4.8-1.5v7.1a6.2 6.2 0 1 1-6.2-6.2c.4 0 .8 0 1.2.1v3.6a2.8 2.8 0 1 0 1.5 2.5V2z"/></svg>';function homeSocial(){const labels={youtube:'YouTube',discord:'Discord',telegram:'Telegram',x:'X',tiktok:'TikTok'};return Object.keys(labels).map(k=>'<a class="socBtn '+k+'" href="'+esc(HOME_CFG[k])+'" target="_blank" rel="noopener noreferrer" aria-label="'+labels[k]+'" title="'+labels[k]+'"><span class="socIc" aria-hidden="true">'+SOC_ICONS[k]+'</span></a>').join('')}
document.getElementById('vxCommunityStrip').innerHTML=homeSocial();"""


CSS = r'''
#rivals .ml-launch{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
#rivals .ml-launch-btn{background:#08a34f;color:white;border:1px solid #8cfac3;border-radius:10px;font-size:clamp(17px,2vw,30px);font-weight:950;padding:8px 18px;cursor:pointer;letter-spacing:.035em}
html[data-theme=light] #rivals .ml-launch-btn{background:#1E2FD6;color:#ffffff;border-color:#1725AD}

/* ===========================
   MAIN MINI-LEAGUES LANDING
   =========================== */
#minileague{font-size:16px;min-width:0}
body:has(#minileague.active) .shell{padding-left:8px!important;padding-right:12px!important;padding-bottom:10px!important}
#minileague#minileague .ml-panel{background:var(--vx-surface,var(--panel));border:1px solid var(--vx-border,var(--line));border-radius:16px;padding:10px 12px;margin:8px 0;min-width:0;box-shadow:0 12px 32px rgba(2,6,23,.22)}
html[data-theme=light] #minileague#minileague .ml-panel{box-shadow:0 8px 24px rgba(15,23,42,.06);background:#ffffff;border-color:rgba(15,23,42,.12)}

#minileague#minileague .ml-panel.ml-landing{position:relative;overflow:hidden;margin:2px 0;padding:clamp(18px,2.5vw,30px) clamp(20px,3vw,38px);border-radius:16px;border:1px solid rgba(114,215,234,.14);background:radial-gradient(520px 340px at 7% 10%,rgba(16,120,98,.26) 0%,transparent 65%),radial-gradient(480px 360px at 88% 22%,rgba(22,108,130,.28) 0%,transparent 68%),linear-gradient(152deg,#06141e 0%,#071925 50%,#091b29 100%);box-shadow:0 18px 44px rgba(2,8,16,.45)}
html[data-theme=light] #minileague#minileague .ml-panel.ml-landing{background:radial-gradient(520px 320px at 7% 10%,rgba(16,185,129,.12) 0%,transparent 65%),radial-gradient(480px 340px at 88% 22%,rgba(14,165,233,.12) 0%,transparent 68%),linear-gradient(155deg,#f8fbfd 0%,#f1f6fa 52%,#eef5f8 100%);border-color:rgba(15,23,42,.12);box-shadow:0 12px 32px rgba(15,23,42,.08)}

#minileague#minileague .ml-hero{display:flex;flex-direction:column;align-items:flex-start;gap:4px;margin:0 0 clamp(16px,2.4vh,26px);padding:0}
#minileague#minileague .ml-hero-eyebrow{font-family:var(--vx-font-sans,system-ui,sans-serif);font-size:clamp(10.5px,.9vw,12px);font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#d8b46a;line-height:1.2}
html[data-theme=light] #minileague#minileague .ml-hero-eyebrow{color:#9a6b16}
#minileague#minileague .ml-hero-title-row{display:inline-flex;align-items:center;gap:12px;flex-wrap:wrap}
#minileague#minileague .ml-hero-brand{display:inline-flex;align-items:center;border-radius:10px;padding:2px 6px}
html[data-theme=light] #minileague#minileague .ml-hero-brand{background:#111b30;padding:4px 10px}
#minileague#minileague .ml-hero-logo{display:block;height:clamp(42px,4.4vw,62px);width:auto;aspect-ratio:3/1;object-fit:contain}
#minileague#minileague .ml-hero-title{margin:0;padding:0;font-family:Georgia,"Times New Roman",serif;font-size:clamp(30px,3.3vw,46px);font-weight:800;letter-spacing:.025em;line-height:1.05;background:linear-gradient(92deg,#f3d79e 0%,#f6e3ba 34%,#a7e4ea 66%,#73d7ea 100%);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:#f3d79e}
html[data-theme=light] #minileague#minileague .ml-hero-title{background:linear-gradient(92deg,#9a6715 0%,#0f766e 55%,#0369a1 100%);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:#0f172a}
#minileague#minileague .ml-hero-crown{width:clamp(26px,2.4vw,34px);height:clamp(22px,2vw,28px);color:#e6bd6b;filter:drop-shadow(0 0 10px rgba(230,189,107,.45));flex:none}
html[data-theme=light] #minileague#minileague .ml-hero-crown{color:#B45309}
#minileague#minileague .ml-hero-sub{margin:2px 0 0;font-family:var(--vx-font-sans,system-ui,sans-serif);font-size:clamp(12.5px,1.05vw,14px);font-weight:450;color:#93a6b8;line-height:1.35}
html[data-theme=light] #minileague#minileague .ml-hero-sub{color:#1E293B}

#minileague#minileague .ml-columns-layout{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(0,.92fr);gap:clamp(18px,2.8vw,42px);align-items:start;min-width:0;width:100%}
#minileague#minileague .ml-col{min-width:0;display:flex;flex-direction:column;gap:clamp(14px,2vh,22px);padding:2px 0;border:0;background:transparent;box-shadow:none;box-sizing:border-box}
#minileague#minileague .ml-col-right{border-left:1px solid rgba(255,255,255,.09);padding-left:clamp(16px,2.6vw,40px)}
html[data-theme=light] #minileague#minileague .ml-col-right{border-left-color:rgba(15,23,42,.12)}

#minileague#minileague .ml-group{display:flex;flex-direction:column;align-items:flex-start;gap:7px;min-width:0}
#minileague#minileague .ml-subheading{display:flex!important;align-items:center!important;gap:9px!important;width:100%!important;box-sizing:border-box!important;margin:0 0 2px!important;padding:0!important;border:0!important;background:transparent!important;box-shadow:none!important;font-family:Georgia,"Times New Roman",serif!important;font-size:clamp(12.5px,1.05vw,14.5px)!important;font-weight:700!important;letter-spacing:.055em!important;line-height:1.25!important;text-transform:uppercase!important;text-align:left!important;color:#f8fafc!important;-webkit-text-fill-color:#f8fafc!important}
html[data-theme=light] #minileague#minileague .ml-subheading{color:#0f172a!important;-webkit-text-fill-color:#0f172a!important}
#minileague#minileague .ml-hicon{display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;flex:none}
#minileague#minileague .ml-hicon svg{width:16px;height:16px;display:block}
#minileague#minileague .ml-hicon-dot{width:8px;height:8px;border-radius:50%;background:#4ade80;box-shadow:0 0 0 4px rgba(74,222,128,.22),0 0 12px rgba(74,222,128,.75);margin:0 5px}
#minileague#minileague .ml-hicon-users{color:#d8b46a}
#minileague#minileague .ml-hicon-globe{color:#41c9a0}
#minileague#minileague .ml-hicon-trend{color:#5bd5c9}
html[data-theme=light] #minileague#minileague .ml-hicon-users{color:#b45309}
html[data-theme=light] #minileague#minileague .ml-hicon-globe{color:#047857}
html[data-theme=light] #minileague#minileague .ml-hicon-trend{color:#0369a1}

#minileague#minileague .ml-btn-list{display:flex;flex-direction:column;align-items:flex-start;gap:5px;padding-left:6px;width:100%;box-sizing:border-box}
#minileague#minileague .ml-league-btn{appearance:none;display:inline-flex;align-items:center;justify-content:flex-start;gap:9px;width:auto;max-width:100%;min-height:28px;padding:3px 8px 3px 4px;border-radius:7px;border:0;background:transparent;color:#e2e8f0;font-family:var(--vx-font-sans,system-ui,sans-serif);font-size:clamp(13px,1.05vw,14.5px);font-weight:500;line-height:1.3;text-align:left;cursor:pointer;box-sizing:border-box;overflow-wrap:anywhere;transition:background-color .15s ease,transform .12s ease,color .15s ease}
html[data-theme=light] #minileague#minileague .ml-league-btn{background:transparent;border:0;color:#1e293b}
#minileague#minileague .ml-btn-dot{width:4px;height:4px;border-radius:50%;background:rgba(203,213,225,.7);flex:none;transition:transform .14s ease,background-color .14s ease,box-shadow .14s ease}
html[data-theme=light] #minileague#minileague .ml-btn-dot{background:rgba(51,65,85,.6)}
#minileague#minileague .ml-btn-sub{color:#8da0b3;font-weight:400}
html[data-theme=light] #minileague#minileague .ml-btn-sub{color:#1E293B}
#minileague#minileague .ml-league-btn.is-featured{color:#ebd088;font-weight:600}
#minileague#minileague .ml-league-btn.is-featured .ml-btn-dot{width:6px;height:6px;background:#f4ca6c;box-shadow:0 0 0 4px rgba(244,202,108,.22),0 0 10px rgba(244,202,108,.75)}
html[data-theme=light] #minileague#minileague .ml-league-btn.is-featured{color:#b45309}
html[data-theme=light] #minileague#minileague .ml-league-btn.is-featured .ml-btn-dot{background:#d97706;box-shadow:0 0 0 3px rgba(217,119,6,.18)}
#minileague#minileague .ml-league-btn:hover{background:rgba(255,255,255,.06);color:#ffffff;transform:translateX(3px)}
#minileague#minileague .ml-league-btn.is-featured:hover{color:#fde68a;background:rgba(244,202,108,.09)}
html[data-theme=light] #minileague#minileague .ml-league-btn:hover{background:rgba(15,23,42,.05);color:#0f172a}
#minileague#minileague .ml-league-btn:focus-visible{outline:2px solid #f4ca6c;outline-offset:2px}
#minileague#minileague .ml-league-btn .ml-btn-chev{font-size:14px;color:rgba(148,163,184,.78);margin-left:2px;transition:transform .14s ease,color .14s ease}
#minileague#minileague .ml-league-btn.is-featured .ml-btn-chev{color:rgba(235,208,136,.85)}
#minileague#minileague .ml-league-btn:hover .ml-btn-chev{color:#7ee3f2;transform:translateX(2px)}

#minileague#minileague .ml-empty-note{margin:0 0 0 6px;padding:8px 12px;border-radius:8px;border:1px dashed rgba(148,163,184,.3);color:#94a3b8;font-size:clamp(11.5px,1vw,13px);line-height:1.4}
#minileague#minileague .ml-connect-row{display:flex;flex-direction:row;flex-wrap:wrap;align-items:center;gap:8px;padding-left:6px;max-width:440px}
#minileague#minileague .ml-connect-row .ml-empty-note{flex:1 0 100%;margin:0}
#minileague#minileague .ml-connect-row input{flex:1 1 160px;min-width:140px;box-sizing:border-box;padding:8px 12px;border-radius:999px;border:1px solid rgba(114,215,234,.28);background:rgba(8,22,34,.72);color:#f8fafc;font:inherit;font-size:13px}
html[data-theme=light] #minileague#minileague .ml-connect-row input{background:#ffffff;color:#0f172a;border-color:#cbd5e1}
#minileague#minileague .ml-connect-btn{appearance:none;min-height:36px;padding:7px 16px;border-radius:999px;border:1px solid rgba(230,189,107,.5);background:linear-gradient(135deg,#f3d79e 0%,#d8b46a 100%);color:#071925;font:inherit;font-size:13px;font-weight:800;cursor:pointer;width:fit-content}

/* ==========================================
   SINGLE-PAGE LEAGUE WORKSPACE (4-COLUMN)
   ========================================== */
#minileague#minileague .ml-panel{background:var(--vx-surface,var(--panel));border:1px solid var(--vx-border,var(--line));border-radius:14px;padding:7px 10px;margin:4px 0;min-width:0;box-shadow:0 12px 32px rgba(2,6,23,.22)}
#minileague#minileague .ml-ws{display:flex;flex-direction:column;gap:6px;min-width:0}
#minileague#minileague .ml-ws-bar{display:flex;flex-direction:column;gap:5px;padding:7px 10px;border-radius:11px;background:var(--vx-surface-alt,var(--panel2));border:1px solid var(--vx-border,var(--line))}
html[data-theme=light] #minileague#minileague .ml-ws-bar{background:#f8fafc;border-color:rgba(15,23,42,.12)}
#minileague#minileague .ml-ws-row-top,#minileague#minileague .ml-ws-row-sub{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;min-width:0}
#minileague#minileague .ml-ws-left{display:flex;align-items:center;gap:10px;flex-wrap:wrap;min-width:0}
#minileague#minileague .ml-ws-brand{display:inline-flex;align-items:center;gap:7px;min-width:0}
#minileague#minileague .ml-ws-back-arrow{appearance:none;display:inline-grid;place-items:center;width:30px;height:30px;min-width:30px;min-height:30px;padding:0;border-radius:8px;border:1px solid var(--vx-border,var(--line));background:var(--vx-surface,var(--panel));color:var(--vx-text,var(--text));font:inherit;font-size:15px;font-weight:800;line-height:1;cursor:pointer;flex:none}
html[data-theme=light] #minileague#minileague .ml-ws-back-arrow{background:#ffffff;border-color:#cbd5e1;color:#0f172a}
#minileague#minileague .ml-ws-back-arrow:hover{border-color:#10b981;color:#10b981}
#minileague#minileague .ml-ws-title{margin:0!important;padding:0!important;border:0!important;background:transparent!important;box-shadow:none!important;min-height:0!important;font-size:clamp(16px,1.4vw,20px)!important;font-weight:900!important;color:var(--vx-text,var(--text))!important;-webkit-text-fill-color:var(--vx-text,var(--text))!important;letter-spacing:-.015em!important;line-height:1.15!important;text-transform:none!important}
html[data-theme=light] #minileague#minileague .ml-ws-title{color:#0f172a!important;-webkit-text-fill-color:#0f172a!important}
#minileague#minileague .ml-ws-meta{font-size:11.5px;font-weight:700;color:var(--vx-text-secondary,var(--muted));line-height:1.25;text-align:left}
#minileague#minileague .ml-ws-right{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-left:auto}
#minileague#minileague .ml-ws-back,#minileague#minileague .ml-ws-refresh{appearance:none;min-height:31px;padding:5px 11px;border-radius:8px;border:1px solid var(--vx-border,var(--line));background:var(--vx-surface,var(--panel));color:var(--vx-text,var(--text));font:inherit;font-size:12px;font-weight:800;cursor:pointer;white-space:nowrap}
html[data-theme=light] #minileague#minileague .ml-ws-back,html[data-theme=light] #minileague#minileague .ml-ws-refresh{background:#ffffff;border-color:#cbd5e1;color:#0f172a}
#minileague#minileague .ml-ws-back:hover,#minileague#minileague .ml-ws-refresh:hover{border-color:#10b981;color:#10b981}
#minileague#minileague .ml-ws-select,#minileague#minileague .ml-ws-search{min-height:31px;padding:4px 9px;border-radius:8px;border:1px solid var(--vx-border,var(--line));background:var(--vx-surface,var(--panel));color:var(--vx-text,var(--text));font:inherit;font-size:12px;font-weight:700;box-sizing:border-box}
html[data-theme=light] #minileague#minileague .ml-ws-select,html[data-theme=light] #minileague#minileague .ml-ws-search{background:#ffffff;border-color:#cbd5e1;color:#0f172a}
#minileague#minileague .ml-ws-search{width:155px;min-width:120px}
#minileague#minileague .ml-ws-team-select{max-width:170px;text-overflow:ellipsis}
#minileague#minileague .ml-ws-league-select{max-width:250px;text-overflow:ellipsis;cursor:pointer}
#minileague#minileague .ml-ws-league-select.is-selected{background:linear-gradient(135deg,#059669 0%,#0284c7 100%)!important;border-color:rgba(125,211,252,.45)!important;color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;font-weight:800!important;box-shadow:0 4px 12px rgba(2,132,199,.25)!important}
#minileague#minileague .ml-ws-league-select.is-selected option,#minileague#minileague .ml-ws-league-select.is-selected optgroup{background:#0f172a;color:#f8fafc}
html[data-theme=light] #minileague#minileague .ml-ws-league-select.is-selected option,html[data-theme=light] #minileague#minileague .ml-ws-league-select.is-selected optgroup{background:#ffffff;color:#0f172a}

#minileague#minileague .ml-ws-grid{display:grid;grid-template-columns:minmax(275px,1.08fr) minmax(272px,1.03fr) minmax(272px,1.03fr) minmax(222px,0.86fr);gap:8px;align-items:start;min-width:0}
#minileague#minileague .ml-col-standings{display:flex;flex-direction:column;gap:8px;min-width:0}
#minileague#minileague .ml-col-my,#minileague#minileague .ml-col-opp,#minileague#minileague .ml-col-rail{min-width:0}
@media(max-width:1120px){#minileague#minileague .ml-ws-grid{grid-template-columns:minmax(265px,1.06fr) minmax(260px,1fr) minmax(260px,1fr)}#minileague#minileague .ml-col-rail{grid-column:1/-1}}
@media(max-width:980px){#minileague#minileague .ml-ws-grid{grid-template-columns:repeat(2,minmax(0,1fr))}#minileague#minileague .ml-col-standings{grid-column:1/-1}}
@media(max-width:680px){#minileague#minileague .ml-ws-grid{grid-template-columns:minmax(0,1fr)}}

#minileague#minileague .ml-card{border-radius:10px;border:1px solid var(--vx-border,var(--line));background:var(--vx-surface,var(--panel));overflow:hidden;min-width:0;box-sizing:border-box}
html[data-theme=light] #minileague#minileague .ml-card{background:#ffffff;border-color:#cbd5e1}
#minileague#minileague .ml-cardhead{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:5px 9px;background:#1e3a5f;color:#ffffff;font-weight:850;font-size:13px;min-height:30px;box-sizing:border-box;flex:none}
#minileague#minileague .ml-cardhead-title{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#minileague#minileague .ml-cardhead-badge{font-size:10.5px;font-weight:650;color:#cbd5e1;white-space:nowrap;flex:none}
#minileague#minileague .ml-toggle{display:inline-flex;align-items:center;gap:6px;cursor:pointer;font-size:11.5px;font-weight:750;color:#e2e8f0;background:transparent;border:0;padding:0;white-space:nowrap}
#minileague#minileague .ml-switch{position:relative;width:30px;height:16px;border-radius:999px;background:rgba(255,255,255,.35);display:inline-block;transition:background .15s}
#minileague#minileague .ml-switch::after{content:'';position:absolute;top:2px;left:2px;width:12px;height:12px;border-radius:50%;background:#ffffff;transition:transform .15s}
#minileague#minileague .ml-toggle[aria-pressed="true"] .ml-switch{background:#10b981}
#minileague#minileague .ml-toggle[aria-pressed="true"] .ml-switch::after{transform:translateX(14px)}

/* Standings & Monthly Highest Score Tables */
#minileague#minileague .ml-tbl-wrap{overflow-x:hidden;scrollbar-width:thin}
#minileague#minileague .ml-standings-wrap{overflow-x:hidden}
#minileague#minileague .ml-tbl{width:100%!important;min-width:0!important;max-width:100%!important;table-layout:fixed!important;border-collapse:collapse!important;font-size:11px;font-variant-numeric:tabular-nums}
#minileague#minileague .ml-tbl th{height:auto!important;padding:5px 2px!important;text-align:left;font-size:9.5px!important;font-weight:700!important;text-transform:none!important;letter-spacing:0!important;line-height:1.15!important;color:var(--vx-text-secondary,var(--muted));border-bottom:1px solid var(--vx-border,var(--line));white-space:normal;position:static!important;background:var(--vx-surface-alt,var(--panel2))!important}
html[data-theme=light] #minileague#minileague .ml-tbl th{background:#f1f5f9!important;color:#334155!important;font-weight:700!important}
#minileague#minileague .ml-tbl th.num,#minileague#minileague .ml-tbl td.num{text-align:right!important}
#minileague#minileague .ml-tbl th:last-child,#minileague#minileague .ml-tbl td:last-child{padding-right:6px!important}
#minileague#minileague .ml-tbl th:first-child,#minileague#minileague .ml-tbl td:first-child{padding-left:6px!important}
#minileague#minileague .ml-tbl td{height:auto!important;padding:5px 2px!important;font-size:10.8px!important;font-weight:400!important;line-height:1.25!important;border-bottom:1px solid color-mix(in srgb,var(--vx-border,var(--line)) 55%,transparent);vertical-align:middle;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
html[data-theme=light] #minileague#minileague .ml-tbl td{font-weight:400!important;color:#0f172a}
#minileague#minileague .ml-standings tbody tr,#minileague#minileague .ml-month-tbl tbody tr{height:auto!important;min-height:0!important;cursor:pointer;transition:background-color .12s}
#minileague#minileague .ml-standings tbody tr:hover td,#minileague#minileague .ml-month-tbl tbody tr:hover td{background:color-mix(in srgb,#38bdf8 12%,transparent)!important}
#minileague#minileague .ml-standings tbody tr.is-self td,#minileague#minileague .ml-month-tbl tbody tr.is-self td{background:color-mix(in srgb,#94a3b8 22%,transparent)!important}
#minileague#minileague .ml-standings tbody tr.is-active td,#minileague#minileague .ml-month-tbl tbody tr.is-active td{background:color-mix(in srgb,#3b82f6 22%,transparent)!important}
html[data-theme=light] #minileague#minileague .ml-standings tbody tr.is-self td,html[data-theme=light] #minileague#minileague .ml-month-tbl tbody tr.is-self td{background:#e2e8f0!important}
html[data-theme=light] #minileague#minileague .ml-standings tbody tr.is-active td,html[data-theme=light] #minileague#minileague .ml-month-tbl tbody tr.is-active td{background:#dbeafe!important}
#minileague#minileague .ml-st-rank{font-weight:700!important}
#minileague#minileague .ml-st-team{min-width:0;max-width:none;overflow:hidden;line-height:1.25}
#minileague#minileague .ml-st-line1{display:flex;align-items:baseline;gap:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
#minileague#minileague .ml-st-tname{font-size:11px;font-weight:700;color:var(--vx-text,var(--text));overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:0 1 auto;min-width:0}
html[data-theme=light] #minileague#minileague .ml-st-tname{color:#0f172a}
#minileague#minileague .ml-st-mgr-btn{appearance:none;border:0;background:none;padding:0;margin:0;font:inherit;font-size:10.5px;font-weight:400!important;color:var(--vx-text-secondary,var(--muted));cursor:pointer;white-space:nowrap;flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}
#minileague#minileague .ml-st-mgr-btn:hover{text-decoration:underline;color:#60a5fa}
html[data-theme=light] #minileague#minileague .ml-st-mgr-btn{color:#334155}
html[data-theme=light] #minileague#minileague .ml-st-mgr-btn:hover{color:#0000ee}
#minileague#minileague .ml-st-cap{display:inline-flex;align-items:center;gap:4px;font-size:10px;font-weight:400;color:var(--vx-text-secondary,var(--muted));margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
#minileague#minileague .ml-st-cap .ml-cap-dot{display:inline-grid;place-items:center;width:13px;height:13px;border-radius:50%;background:#0f172a;color:#fff;font-size:8.5px;font-weight:900;flex:none}
html[data-theme=light] #minileague#minileague .ml-st-cap .ml-cap-dot{background:#1e293b}
#minileague#minileague .ml-month-sel{max-width:100%;padding:2px 6px;border-radius:5px;border:1px solid var(--vx-border,rgba(148,163,184,.45));background:var(--vx-surface,var(--panel));color:var(--vx-text,var(--text));font:inherit;font-size:10px;font-weight:700;cursor:pointer}
html[data-theme=light] #minileague#minileague .ml-month-sel{background:#ffffff;border-color:#94a3b8;color:#0f172a}
#minileague#minileague .ml-month-top{color:#10b981;font-weight:800!important}
html[data-theme=light] #minileague#minileague .ml-month-top{color:#047857}
#minileague#minileague .ml-chip-tag{display:inline-block;padding:1px 3.5px;border-radius:3px;font-size:8.5px;font-weight:700;color:#fff;line-height:1.2}
#minileague#minileague .ml-chip-tag[data-c^="WC"]{background:#be123c}
#minileague#minileague .ml-chip-tag[data-c^="BB"]{background:#0f766e}
#minileague#minileague .ml-chip-tag[data-c^="FH"]{background:#0369a1}
#minileague#minileague .ml-chip-tag[data-c^="TC"]{background:#15803d}
#minileague#minileague .ml-pager{display:flex;align-items:center;justify-content:space-between;padding:4px 8px;font-size:11.5px;background:var(--vx-surface-alt,var(--panel2));flex:none}
#minileague#minileague .ml-pager button{padding:3px 9px;border-radius:6px;border:1px solid var(--vx-border,var(--line));background:var(--vx-surface,var(--panel));color:var(--vx-text,var(--text));font-size:11.5px;font-weight:700;cursor:pointer}
#minileague#minileague .ml-pager button:disabled{opacity:.45;cursor:default}

/* Manager Profile Summary + GW Net & Safety & Players Left Box */
#minileague#minileague .ml-summary{display:flex;align-items:flex-start;justify-content:space-between;gap:6px;padding:5px 8px;border-bottom:1px solid var(--vx-border,var(--line));font-size:11px;line-height:1.25;min-height:150px;box-sizing:border-box;flex:none}
#minileague#minileague .ml-meta-grid{display:grid;grid-template-columns:72px minmax(0,1fr);row-gap:2px;column-gap:4px;flex:1;min-width:0;align-items:center}
#minileague#minileague .ml-meta-k{color:var(--vx-text-secondary,var(--muted));font-weight:400!important;white-space:nowrap;height:17px;line-height:17px}
#minileague#minileague .ml-meta-v{color:var(--vx-text,var(--text));font-weight:400!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;height:17px;line-height:17px;display:flex;align-items:center;gap:4px;min-width:0}
html[data-theme=light] #minileague#minileague .ml-meta-v{color:#0f172a}
#minileague#minileague .ml-meta-sub{color:var(--vx-text-secondary,var(--muted));font-weight:400!important;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#minileague#minileague .ml-mgr-name-btn{appearance:none;border:0;background:none;padding:0;margin:0;font:inherit;font-weight:400!important;color:inherit;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:left;max-width:100%;display:inline-block}
#minileague#minileague .ml-mgr-name-btn:hover{text-decoration:underline;color:#60a5fa}
html[data-theme=light] #minileague#minileague .ml-mgr-name-btn:hover{color:#0000ee}
#minileague#minileague .ml-link-btn{appearance:none;border:0;background:none;padding:0;margin:0;font:inherit;font-weight:400!important;color:#60a5fa;cursor:pointer;white-space:nowrap;display:inline-flex;align-items:center}
#minileague#minileague .ml-link-btn.is-bold{font-weight:700!important}
#minileague#minileague .ml-link-btn:hover{text-decoration:underline}
html[data-theme=light] #minileague#minileague .ml-link-btn{color:#0000ee}
#minileague#minileague .ml-meta-v .ml-blue{color:#60a5fa;font-weight:400!important}
html[data-theme=light] #minileague#minileague .ml-meta-v .ml-blue{color:#0000ee}
#minileague#minileague .ml-used-chips{display:inline-flex;align-items:center;gap:2px;flex-wrap:nowrap;overflow:hidden}
#minileague#minileague .ml-kpi-stack{flex:0 0 60px;display:flex;flex-direction:column;border-radius:6px;overflow:hidden;border:1px solid var(--vx-border,var(--line));text-align:center;font-variant-numeric:tabular-nums}
#minileague#minileague .ml-kpi-net{padding:4px 3px;background:var(--vx-surface-alt,var(--panel2));color:var(--vx-text,var(--text))}
html[data-theme=light] #minileague#minileague .ml-kpi-net{background:#f1f5f9;color:#0f172a}
#minileague#minileague .ml-kpi-net small{display:block;font-size:9px;font-weight:700;color:var(--vx-text-secondary,var(--muted))}
#minileague#minileague .ml-kpi-net b{display:block;font-size:18px;font-weight:800;line-height:1.1}
#minileague#minileague .ml-kpi-safe{padding:4px;background:#881337;color:#ffffff;font-size:9.5px;font-weight:700;line-height:1.2}
#minileague#minileague .ml-kpi-safe.is-pos{background:#065f46}
#minileague#minileague .ml-kpi-safe b{display:block;font-size:11px;font-weight:800}
#minileague#minileague .ml-kpi-left{appearance:none;border:0;border-top:1px solid var(--vx-border,var(--line));padding:4px;background:var(--vx-surface,var(--panel));color:#60a5fa;cursor:pointer;text-align:center;font:inherit;line-height:1.15}
html[data-theme=light] #minileague#minileague .ml-kpi-left{background:#ffffff;color:#0000ee}
#minileague#minileague .ml-kpi-left:hover{background:color-mix(in srgb,#3b82f6 14%,transparent)}
#minileague#minileague .ml-kpi-left small{display:block;font-size:8.5px;font-weight:600;color:var(--vx-text-secondary,var(--muted))}
#minileague#minileague .ml-kpi-left b{display:block;font-size:11.5px;font-weight:700}

/* Team Roster Table + Impact Bar (Fixed layout, zero horizontal scroll, exact row alignment) */
#minileague#minileague .ml-roster-tbl{table-layout:fixed!important;width:100%!important}
#minileague#minileague .ml-roster-tbl tbody tr{height:29px!important;min-height:29px!important}
#minileague#minileague .ml-roster-tbl th,#minileague#minileague .ml-roster-tbl td{height:29px!important;padding:2px 4px!important;font-size:11px!important;font-weight:400!important;white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important}
#minileague#minileague .ml-roster-tbl th{height:27px!important;font-weight:700!important}
#minileague#minileague .ml-roster-tbl tr.is-bench td{background:color-mix(in srgb,var(--vx-surface-alt,var(--panel2)) 78%,#64748b 22%)!important}
html[data-theme=light] #minileague#minileague .ml-roster-tbl tr.is-bench td{background:#cbd5e1!important;color:#0f172a!important}
#minileague#minileague .ml-pcell{display:flex;align-items:center;gap:4px;min-width:0;width:100%}
#minileague#minileague .ml-pcell img.ml-badge{width:13px;height:13px;object-fit:contain;flex:none}
#minileague#minileague .ml-pname{font-weight:400!important;color:var(--vx-text,var(--text));overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1 1 auto;min-width:0}
html[data-theme=light] #minileague#minileague .ml-pname{color:#0f172a}
#minileague#minileague .ml-pname.is-threat{color:#f87171}
html[data-theme=light] #minileague#minileague .ml-pname.is-threat{color:#dc2626}
#minileague#minileague .ml-arm-tag{display:inline-grid;place-items:center;width:13px;height:13px;border-radius:50%;background:#0f172a;color:#fff;font-size:8px;font-weight:800;flex:none}
#minileague#minileague .ml-opp-pill{display:inline-block;width:100%;max-width:56px;padding:1.5px 3px;border-radius:3px;font-size:9.5px;font-weight:700;text-align:center;line-height:1.15;overflow:hidden;text-overflow:ellipsis}
#minileague#minileague .ml-status-live{display:inline-block;padding:1.5px 4px;border-radius:3px;background:#0369a1;color:#fff;font-size:9px;font-weight:700}
#minileague#minileague .ml-status-ft{display:inline-block;padding:1.5px 4px;border-radius:3px;background:#475569;color:#fff;font-size:9px;font-weight:700}
#minileague#minileague .ml-imp-cell{display:flex;align-items:center;gap:3px;min-width:0;width:100%}
#minileague#minileague .ml-imp-track{flex:1 1 auto;min-width:18px;height:11px;background:color-mix(in srgb,var(--vx-border,var(--line)) 45%,transparent);border-radius:2px;overflow:hidden;position:relative}
#minileague#minileague .ml-imp-fill{height:100%;display:block}
#minileague#minileague .ml-imp-fill.pos{background:#0284c7}
#minileague#minileague .ml-imp-fill.neg{background:#be123c}
#minileague#minileague .ml-imp-val{flex:0 0 auto;font-size:10px;font-weight:400!important;font-variant-numeric:tabular-nums}

/* Pitch View inside Mini-Leagues (Matches Home/Plan Emerald Pitch Format) */
#minileague#minileague .ml-pitch{background:linear-gradient(180deg,#009e4d 0%,#05a854 55%,#009648 100%);padding:12px 6px 10px;position:relative;overflow:hidden}
#minileague#minileague .ml-pitch::before{content:'';position:absolute;inset:8px 10px;border:1.5px solid rgba(255,255,255,.32);border-radius:4px;pointer-events:none}
#minileague#minileague .ml-pitch::after{content:'';position:absolute;left:24%;right:24%;top:8px;height:46px;border:1.5px solid rgba(255,255,255,.3);border-top:0;pointer-events:none}
#minileague#minileague .ml-pitch-lines{display:flex;flex-direction:column;gap:8px;position:relative;z-index:1}
#minileague#minileague .ml-pitch-row{display:flex;justify-content:space-evenly;gap:4px;align-items:stretch}
#minileague#minileague .ml-pcard{flex:0 1 78px;width:calc((100% - 16px)/5);max-width:86px;min-width:0;display:flex;flex-direction:column;background:#ffffff;color:#0f172a;border-radius:7px;padding:2px 2px 3px;box-shadow:0 2px 8px rgba(0,0,0,.22);text-align:center;box-sizing:border-box}
#minileague#minileague .ml-pcard-top{position:relative;height:44px;border-radius:5px 5px 2px 2px;background:linear-gradient(180deg,#2563eb 0%,#60a5fa 70%,#93c5fd 100%);display:flex;align-items:flex-end;justify-content:center;overflow:hidden}
#minileague#minileague .ml-pcard-top img.ml-pcard-photo{height:40px;width:auto;max-width:94%;object-fit:contain;object-position:bottom center;display:block}
#minileague#minileague .ml-pcard-top img.ml-pcard-badge{position:absolute;top:2px;left:2px;width:13px;height:13px;object-fit:contain}
#minileague#minileague .ml-pcard-arm{position:absolute;top:2px;right:2px;width:14px;height:14px;border-radius:50%;background:#facc15;color:#111827;border:1px solid #1f2937;font-size:8px;font-weight:900;display:grid;place-items:center}
#minileague#minileague .ml-pcard-arm.is-v{background:#fff}
#minileague#minileague .ml-pcard-name{font-size:9.5px;font-weight:800;line-height:1.15;padding:2px 2px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#0f172a}
#minileague#minileague .ml-pcard-val{font-size:11px;font-weight:900;line-height:1.15;padding:1px 2px;color:#0f172a;font-variant-numeric:tabular-nums}
#minileague#minileague .ml-pcard-fdr{font-size:7.6px;font-weight:850;padding:1.5px 2px;border-radius:3px;line-height:1.1;margin:1px 1px 0;white-space:nowrap;overflow:hidden}
#minileague#minileague .ml-pcard-imp{font-size:8px;font-weight:800;color:#334155;background:#e2e8f0;border-radius:3px;padding:1px 2px;margin:2px 1px 0;white-space:nowrap;overflow:hidden}
#minileague#minileague .ml-pitch-bench{background:#064e3b;padding:7px 6px 8px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px;justify-items:center}
#minileague#minileague .ml-bench-slot{display:flex;flex-direction:column;align-items:center;gap:2px;width:100%}
#minileague#minileague .ml-bench-slot small{color:#fff;font-size:8.5px;font-weight:850}
#minileague#minileague .ml-bench-slot .ml-pcard{width:100%;max-width:86px}

/* Sub-tabs & Upper-Row Navigation Tabs */
#minileague#minileague .ml-subtabs{display:flex;align-items:flex-end;gap:2px;padding:4px 8px 0;min-height:28px;box-sizing:border-box;background:var(--vx-surface-alt,var(--panel2));border-top:1px solid var(--vx-border,var(--line));border-bottom:1px solid var(--vx-border,var(--line));overflow-x:hidden;flex:none}
html[data-theme=light] #minileague#minileague .ml-subtabs{background:#f1f5f9}
#minileague#minileague .ml-subtab{appearance:none;padding:4px 8px;border:1px solid transparent;border-bottom:0;border-radius:5px 5px 0 0;background:transparent;color:var(--vx-text-secondary,var(--muted));font:inherit;font-size:11px;font-weight:700;cursor:pointer;white-space:nowrap}
#minileague#minileague .ml-subtab.is-on{background:#1e3a5f;color:#ffffff;border-color:#1e3a5f}
#minileague#minileague .ml-ws-nav-tabs{display:flex;align-items:center;flex-wrap:wrap;gap:5px;margin-left:auto}
#minileague#minileague .ml-rtab{appearance:none;display:inline-flex;align-items:center;gap:5px;padding:4px 10px;border:1px solid var(--vx-border,var(--line));border-radius:7px;background:var(--vx-surface,var(--panel));color:var(--vx-text,var(--text));font:inherit;font-size:11.5px;font-weight:750;cursor:pointer;white-space:nowrap;flex:none;transition:transform .14s ease,background-color .14s ease,border-color .14s ease}
html[data-theme=light] #minileague#minileague .ml-rtab{background:#ffffff;color:#1e293b;border-color:#cbd5e1}
#minileague#minileague .ml-rtab:hover{border-color:#38bdf8;transform:translateY(-1px)}
#minileague#minileague .ml-rtab.is-on{background:linear-gradient(135deg,#1e3a5f 0%,#0f4c81 100%);color:#ffffff;border-color:#38bdf8;box-shadow:0 2px 8px rgba(14,165,233,.22)}
#minileague#minileague .ml-rtab.is-self-tab.is-on{background:linear-gradient(135deg,#0f4c81 0%,#047857 100%);border-color:#34d399}
#minileague#minileague .ml-rtab-race{background:linear-gradient(135deg,rgba(245,158,11,.14) 0%,rgba(14,165,233,.14) 100%);border-color:rgba(245,196,81,.45)}
#minileague#minileague .ml-rtab-race.is-on{background:linear-gradient(135deg,#b45309 0%,#1e3a5f 55%,#0369a1 100%);border-color:#f5c451;color:#fff}
#minileague#minileague .ml-rtab-live-dot{width:7px;height:7px;border-radius:50%;background:#10b981;box-shadow:0 0 0 3px rgba(16,185,129,.22);display:inline-block}
#minileague#minileague .ml-empty-opp{padding:22px 14px;color:var(--vx-text-secondary,var(--muted));font-size:12.5px;line-height:1.5}

/* Artistic In Play & League Race Views */
#minileague#minileague .ml-race-list{padding:10px;display:flex;flex-direction:column;gap:7px}
#minileague#minileague .ml-race-item{width:100%;appearance:none;text-align:left;border:1px solid var(--vx-border,var(--line));border-radius:10px;padding:8px 10px;background:var(--vx-surface-alt,var(--panel2));color:var(--vx-text,var(--text));cursor:pointer;display:flex;flex-direction:column;gap:5px;transition:transform .14s ease,border-color .14s ease,box-shadow .14s ease}
html[data-theme=light] #minileague#minileague .ml-race-item{background:#f8fafc;border-color:#cbd5e1;color:#0f172a}
#minileague#minileague .ml-race-item:hover{border-color:#38bdf8;transform:translateX(2px);box-shadow:0 3px 10px rgba(2,132,199,.14)}
#minileague#minileague .ml-race-item.is-self{border-color:#10b981;background:color-mix(in srgb,#10b981 10%,var(--vx-surface-alt,var(--panel2)))}
#minileague#minileague .ml-race-top{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px}
#minileague#minileague .ml-race-name{display:flex;align-items:center;gap:6px;min-width:0;overflow:hidden}
#minileague#minileague .ml-race-medal{display:inline-grid;place-items:center;min-width:22px;height:20px;padding:0 5px;border-radius:6px;font-size:10.5px;font-weight:800;background:rgba(148,163,184,.2);color:var(--vx-text,var(--text));flex:none}
#minileague#minileague .ml-race-medal.r1{background:linear-gradient(135deg,#fde047,#eab308);color:#111827}
#minileague#minileague .ml-race-medal.r2{background:linear-gradient(135deg,#e2e8f0,#94a3b8);color:#0f172a}
#minileague#minileague .ml-race-medal.r3{background:linear-gradient(135deg,#fdba74,#c2410c);color:#ffffff}
#minileague#minileague .ml-race-track{height:8px;border-radius:999px;background:color-mix(in srgb,var(--vx-border,var(--line)) 45%,transparent);overflow:hidden}
#minileague#minileague .ml-race-fill{height:100%;border-radius:999px;background:linear-gradient(90deg,#0ea5e9 0%,#22d3ee 55%,#10b981 100%)}
#minileague#minileague .ml-race-item.r1 .ml-race-fill{background:linear-gradient(90deg,#f59e0b 0%,#fbbf24 60%,#fde047 100%)}
#minileague#minileague .ml-race-meta{display:flex;align-items:center;justify-content:space-between;font-size:10.5px;color:var(--vx-text-secondary,var(--muted))}
#minileague#minileague .ml-clickable-row{cursor:pointer}
#minileague#minileague .ml-clickable-row:hover td{background:color-mix(in srgb,#38bdf8 12%,transparent)!important}

/* Reference Stats Tab (Zero horizontal scroll, crisp proportions) */
#minileague#minileague table{min-width:0!important;max-width:100%!important}
#minileague#minileague .ml-stats-box{display:flex;flex-direction:column;gap:0;width:100%;min-width:0;overflow:hidden}
#minileague#minileague .ml-stats-sec{padding:9px 10px 5px;font-size:12px;font-weight:800;letter-spacing:.02em;color:var(--vx-text,var(--text));background:color-mix(in srgb,var(--vx-surface-alt,var(--panel2)) 70%,transparent);border-top:1px solid var(--vx-border,var(--line));border-bottom:1px solid var(--vx-border,var(--line))}
html[data-theme=light] #minileague#minileague .ml-stats-sec{color:#0f172a;background:#f8fafc}
#minileague#minileague .ml-stat-tbl{width:100%!important;min-width:0!important;max-width:100%!important;border-collapse:collapse!important;font-size:11px;font-variant-numeric:tabular-nums;table-layout:fixed!important}
#minileague#minileague .ml-stat-tbl tr{height:auto!important;min-height:0!important}
#minileague#minileague .ml-stat-tbl th{position:static!important;height:auto!important;padding:5px 4px!important;text-align:left;font-size:10px!important;font-weight:700!important;text-transform:none!important;letter-spacing:0!important;line-height:1.2!important;color:var(--vx-text-secondary,var(--muted))!important;border-bottom:1px solid var(--vx-border,var(--line));background:var(--vx-surface-alt,var(--panel2))!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
html[data-theme=light] #minileague#minileague .ml-stat-tbl th{color:#334155!important;background:#f1f5f9!important}
#minileague#minileague .ml-stat-tbl th.num,#minileague#minileague .ml-stat-tbl td.num{text-align:right!important}
#minileague#minileague .ml-stat-tbl th:last-child,#minileague#minileague .ml-stat-tbl td:last-child{padding-right:6px!important}
#minileague#minileague .ml-stat-tbl th:first-child,#minileague#minileague .ml-stat-tbl td:first-child{padding-left:6px!important}
#minileague#minileague .ml-stat-tbl th small{display:block;font-size:8.5px;font-weight:500;opacity:.85}
#minileague#minileague .ml-stat-tbl td{height:auto!important;padding:5px 4px!important;font-size:10.8px!important;font-weight:400!important;line-height:1.25!important;border-bottom:1px solid color-mix(in srgb,var(--vx-border,var(--line)) 45%,transparent);color:var(--vx-text,var(--text));white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
html[data-theme=light] #minileague#minileague .ml-stat-tbl td{color:#0f172a;font-weight:400!important}
#minileague#minileague .ml-stat-tbl td.ml-my-val{font-weight:700!important;color:#38bdf8!important}
html[data-theme=light] #minileague#minileague .ml-stat-tbl td.ml-my-val{color:#0369a1!important}
#minileague#minileague .ml-stat-tbl td.ml-muted{color:var(--vx-text-secondary,var(--muted))!important}
#minileague#minileague .ml-stat-tbl tr.is-divider td{border-top:2px solid var(--vx-text-secondary,var(--muted))}
#minileague#minileague .ml-pct-bar{position:relative;height:18px;border:1px solid color-mix(in srgb,var(--vx-border,var(--line)) 70%,transparent);border-radius:4px;background:color-mix(in srgb,var(--vx-surface-alt,var(--panel2)) 75%,transparent);overflow:hidden;display:flex;align-items:center}
html[data-theme=light] #minileague#minileague .ml-pct-bar{background:#f1f5f9;border-color:#cbd5e1}
#minileague#minileague .ml-pct-fill{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(90deg,#0284c7 0%,#0ea5e9 100%);transition:width .2s}
#minileague#minileague .ml-pct-txt{position:relative;z-index:1;width:100%;padding:0 3px;font-size:10px;font-weight:700!important;text-align:center;color:var(--vx-text,var(--text))}
html[data-theme=light] #minileague#minileague .ml-pct-txt{color:#0f172a!important;font-weight:700!important}
#minileague#minileague .ml-pct-txt.is-hi,html[data-theme=light] #minileague#minileague .ml-pct-txt.is-hi{color:#ffffff!important;text-shadow:0 1px 2px rgba(0,0,0,.45)}

/* Popups (Manager 9.27, FPL History 9.30, Transfers 9.31/2.47, Live Rank History 2.49, Players Left) — zero horizontal scroll */
dialog.ml-dialog{width:min(490px,95vw);max-width:95vw;max-height:92vh;margin:auto;padding:0;border:1px solid var(--vx-border,rgba(148,163,184,.32));border-radius:14px;background:var(--vx-surface,#0e1525);color:var(--vx-text,#f8fafc);box-shadow:0 24px 60px rgba(0,0,0,.52);overflow-x:hidden;overflow-y:auto;box-sizing:border-box;font-family:var(--vx-font,system-ui,sans-serif)}
dialog.ml-dialog.ml-dialog-wide{width:min(540px,96vw)}
html[data-theme=light] dialog.ml-dialog{background:#ffffff;color:#0f172a;border-color:#cbd5e1}
dialog.ml-dialog::backdrop{background:rgba(2,6,23,.65);backdrop-filter:blur(3px)}
dialog.ml-dialog table{width:100%!important;min-width:0!important;max-width:100%!important;table-layout:fixed!important;border-collapse:collapse!important}
dialog.ml-dialog th,dialog.ml-dialog td{position:static!important;height:auto!important;background:transparent!important;color:inherit!important}
.ml-dlg-head{display:flex!important;align-items:center!important;justify-content:space-between!important;gap:8px!important;width:100%!important;box-sizing:border-box!important;padding:10px 14px!important;background:linear-gradient(135deg,#1e3a5f 0%,#0f4c81 100%)!important;color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;border-bottom:1px solid rgba(255,255,255,.16);position:sticky;top:0;z-index:5}
.ml-dlg-title{display:inline-flex!important;align-items:center;gap:6px;padding:4px 10px;border-radius:8px;background:rgba(255,255,255,.15);border:1px solid rgba(255,255,255,.26);color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;font-size:14px;font-weight:800;line-height:1.2;max-width:calc(100% - 36px);min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ml-dlg-close{appearance:none;width:26px!important;height:26px!important;min-width:26px!important;min-height:26px!important;border-radius:50%!important;border:0!important;background:#ffffff!important;color:#1e3a5f!important;-webkit-text-fill-color:#1e3a5f!important;font-size:16px!important;font-weight:900!important;line-height:1!important;display:grid!important;place-items:center!important;cursor:pointer;flex:none!important;padding:0!important}
.ml-dlg-close:hover{background:#e2e8f0!important}
.ml-dlg-body{padding:12px 14px;font-size:12.5px;overflow-x:hidden;box-sizing:border-box;width:100%;max-width:100%}
.ml-dlg-meta{display:grid;grid-template-columns:92px minmax(0,1fr);row-gap:5px;column-gap:10px;align-items:center}
.ml-dlg-meta .ml-mk{color:var(--vx-text-secondary,#94a3b8);font-weight:400}
html[data-theme=light] .ml-dlg-meta .ml-mk{color:#334155}
.ml-dlg-meta .ml-mv{font-weight:400;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:flex;align-items:center;gap:5px;min-width:0}
.ml-dlg-meta .ml-link-btn{appearance:none;border:0;background:none;padding:0;margin:0;font:inherit;font-weight:400;color:#60a5fa;cursor:pointer}
.ml-dlg-meta .ml-link-btn.is-bold{font-weight:700}
.ml-dlg-meta .ml-link-btn:hover{text-decoration:underline}
.ml-dlg-meta .ml-blue{color:#60a5fa}
html[data-theme=light] .ml-dlg-meta .ml-link-btn,html[data-theme=light] .ml-dlg-meta .ml-blue{color:#0000ee}
.ml-tr-banner{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px;margin-bottom:8px;padding:7px 10px;border-radius:8px;background:color-mix(in srgb,#0ea5e9 12%,var(--vx-surface-alt,rgba(15,23,42,.45)));border:1px solid color-mix(in srgb,#38bdf8 30%,transparent);font-size:11.5px;font-weight:700}
html[data-theme=light] .ml-tr-banner{background:#f0f9ff;border-color:#bae6fd;color:#0f172a}
.ml-tr-banner-sub{font-weight:500;font-size:11px;color:var(--vx-text-secondary,#94a3b8)}
html[data-theme=light] .ml-tr-banner-sub{color:#1E293B}
.ml-tr-box{margin:6px 0;border:1px solid var(--vx-border,rgba(148,163,184,.35));border-radius:10px;padding:9px 10px;background:var(--vx-surface-alt,rgba(15,23,42,.35));box-sizing:border-box;width:100%;overflow:hidden}
html[data-theme=light] .ml-tr-box{background:#ffffff;border-color:#cbd5e1}
.ml-tr-tbl{font-size:12px;font-variant-numeric:tabular-nums}
.ml-tr-tbl th{padding:4px 3px 6px!important;text-align:left;font-size:11.5px!important;font-weight:750!important;border-bottom:1px solid color-mix(in srgb,var(--vx-border,rgba(148,163,184,.35)) 70%,transparent)!important}
.ml-tr-tbl th.num,.ml-tr-tbl td.num{text-align:right!important;padding-right:6px!important}
.ml-tr-tbl td{padding:5px 3px!important;vertical-align:middle;font-size:12px!important;font-weight:400!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border-bottom:1px solid color-mix(in srgb,var(--vx-border,rgba(148,163,184,.2)) 55%,transparent)!important}
.ml-tr-p{display:flex;align-items:center;gap:5px;min-width:0;overflow:hidden}
.ml-tr-kit{width:17px;height:21px;object-fit:contain;flex:none}
.ml-tr-out-nm{text-decoration:line-through;opacity:.88;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ml-tr-in-nm{font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ml-tr-foot{display:flex;justify-content:space-between;align-items:center;padding:4px 3px 2px;font-weight:750;font-size:12.5px;font-variant-numeric:tabular-nums}
.ml-tr-diff.is-pos{color:#10b981!important}
.ml-tr-diff.is-neg{color:#f43f5e!important}
html[data-theme=light] .ml-tr-diff.is-pos{color:#047857!important}
html[data-theme=light] .ml-tr-diff.is-neg{color:#be123c!important}
.ml-hist-tbl{font-size:13px;font-variant-numeric:tabular-nums}
.ml-hist-tbl th{padding:7px 8px!important;border-bottom:1px solid var(--vx-border,rgba(148,163,184,.35))!important;font-size:12px!important;font-weight:750!important;text-align:right}
.ml-hist-tbl th:first-child{text-align:left}
.ml-hist-tbl td{padding:7px 8px!important;border-bottom:1px solid color-mix(in srgb,var(--vx-border,rgba(148,163,184,.25)) 60%,transparent)!important;text-align:right;font-size:13px!important;font-weight:400!important}
.ml-hist-tbl td:first-child{text-align:left;font-weight:700!important}
.ml-dlg-ok{display:block!important;width:100%!important;margin-top:10px;padding:9px 14px!important;border:0!important;border-radius:8px!important;background:#0b6efd!important;color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;font:inherit;font-size:14px!important;font-weight:700!important;cursor:pointer}
.ml-dlg-ok:hover{background:#0958d0!important}
.ml-left-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;width:100%;box-sizing:border-box}
@media(max-width:480px){.ml-left-grid{grid-template-columns:minmax(0,1fr)}}
.ml-left-card{display:flex;align-items:center;justify-content:space-between;gap:5px;padding:7px 8px;border:1px solid var(--vx-border,rgba(148,163,184,.32));border-radius:10px;background:var(--vx-surface-alt,rgba(20,29,48,.55));box-sizing:border-box;min-width:0;overflow:hidden}
html[data-theme=light] .ml-left-card{background:#f8fafc;border-color:#cbd5e1}
.ml-left-player{display:flex;align-items:center;gap:6px;min-width:0;flex:1}
.ml-left-photo{width:32px;height:38px;object-fit:contain;object-position:bottom center;border-radius:6px;background:linear-gradient(180deg,#1e3a8a,#60a5fa);flex:none}
.ml-left-pinfo{min-width:0;display:flex;flex-direction:column;gap:1px}
.ml-left-pname{font-size:11px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ml-left-ko{font-size:9.5px;color:var(--vx-text-secondary,#94a3b8);white-space:nowrap}
.ml-left-vs{font-size:9.5px;font-weight:700;color:var(--vx-text-secondary,#94a3b8);flex:none;padding:0 1px}
.ml-left-opp{display:flex;flex-direction:column;align-items:center;gap:3px;flex:0 0 auto;max-width:68px;overflow:hidden}
.ml-left-crest{width:22px;height:22px;object-fit:contain}
.ml-left-fx{display:inline-block;max-width:100%;padding:2px 5px;border-radius:4px;font-size:9.5px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.15}

/* Live Rank Gameweek History Chart & Table (2.49) */
.ml-gh-chart-wrap{position:relative;margin-bottom:10px;padding:8px 8px 4px;border:1px solid var(--vx-border,rgba(148,163,184,.28));border-radius:10px;background:var(--vx-surface-alt,rgba(15,23,42,.35));box-sizing:border-box}
html[data-theme=light] .ml-gh-chart-wrap{background:#ffffff;border-color:#e2e8f0}
.ml-gh-svg{display:block;width:100%;height:auto;overflow:visible}
.ml-gh-tip{position:absolute;top:8px;left:12px;z-index:6;min-width:155px;max-width:210px;padding:7px 9px;border-radius:8px;background:rgba(15,23,42,.95);border:1px solid #38bdf8;color:#f8fafc;font-size:11px;line-height:1.35;box-shadow:0 10px 24px rgba(0,0,0,.4);pointer-events:none;font-variant-numeric:tabular-nums;display:none}
html[data-theme=light] .ml-gh-tip{background:#ffffff;border-color:#0284c7;color:#0f172a;box-shadow:0 8px 20px rgba(15,23,42,.16)}
.ml-gh-tip-hd{display:flex;align-items:center;justify-content:space-between;gap:6px;font-weight:800;margin-bottom:3px;padding-bottom:3px;border-bottom:1px solid rgba(148,163,184,.28)}
.ml-gh-tip-row{display:flex;justify-content:space-between;gap:8px}
.ml-gh-tbl{font-size:11px;font-variant-numeric:tabular-nums}
.ml-gh-tbl th{padding:5px 3px!important;font-size:10.5px!important;font-weight:750!important;text-align:right;border-bottom:1px solid var(--vx-border,rgba(148,163,184,.38))!important}
.ml-gh-tbl th:first-child,.ml-gh-tbl td:first-child{text-align:left!important}
.ml-gh-tbl th:last-child,.ml-gh-tbl td:last-child{text-align:center!important}
.ml-gh-tbl td{padding:4.5px 3px!important;font-size:11px!important;font-weight:400!important;text-align:right;border-bottom:1px solid color-mix(in srgb,var(--vx-border,rgba(148,163,184,.24)) 55%,transparent)!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ml-gh-tbl td:first-child{font-weight:700!important}
.ml-gh-arrow{font-size:10px;font-weight:900;margin-left:3px}
.ml-gh-arrow.up{color:#10b981}
.ml-gh-arrow.down{color:#f43f5e}
html[data-theme=light] .ml-gh-arrow.up{color:#047857}
html[data-theme=light] .ml-gh-arrow.down{color:#be123c}

/* Rail: Matchday Brief (compact single-row-per-player table) */
#minileague#minileague .ml-feed-head{padding:5px 8px;border-bottom:1px solid var(--vx-border,var(--line));font-size:10.8px;line-height:1.35;color:var(--vx-text-secondary,var(--muted));flex:none}
#minileague#minileague .ml-feed-head b{font-weight:800;color:var(--vx-text,var(--text))}
html[data-theme=light] #minileague#minileague .ml-feed-head b{color:#0f172a}
#minileague#minileague .ml-brief-tbl th,#minileague#minileague .ml-brief-tbl td{padding:4px 3px!important}
#minileague#minileague .ml-brief-tbl th:last-child,#minileague#minileague .ml-brief-tbl td:last-child{padding-right:6px!important}
#minileague#minileague .ml-brief-gw{display:flex;flex-direction:column;line-height:1.1}
#minileague#minileague .ml-brief-gw b{font-size:10px;font-weight:750;color:var(--vx-text,var(--text))}
html[data-theme=light] #minileague#minileague .ml-brief-gw b{color:#0f172a}
#minileague#minileague .ml-brief-gw small{font-size:9px;color:var(--vx-text-secondary,var(--muted))}
#minileague#minileague .ml-brief-imp{font-weight:700;font-variant-numeric:tabular-nums}
#minileague#minileague .ml-brief-imp.is-pos{color:#10b981}
#minileague#minileague .ml-brief-imp.is-neg{color:#f43f5e}
html[data-theme=light] #minileague#minileague .ml-brief-imp.is-pos{color:#047857}
html[data-theme=light] #minileague#minileague .ml-brief-imp.is-neg{color:#be123c}

/* Single-Page Desktop Fit (all 4 columns & tables inside viewport without shrinking font sizes or row heights) */
@media(min-width:1121px){
 #minileague#minileague .ml-ws-grid{height:calc(100vh - 150px);min-height:540px;align-items:stretch}
 #minileague#minileague .ml-col-standings{height:100%;min-height:0;overflow:hidden}
 #minileague#minileague .ml-col-standings>.ml-card{flex:1.45 1 0;min-height:0;display:flex;flex-direction:column}
 #minileague#minileague .ml-col-standings>.ml-card.ml-month-card{flex:1 1 0}
 #minileague#minileague .ml-col-standings .ml-tbl-wrap{flex:1 1 auto;min-height:0;overflow-y:auto;overflow-x:hidden}
 #minileague#minileague .ml-col-my,#minileague#minileague .ml-col-opp,#minileague#minileague .ml-col-rail{height:100%;min-height:0;display:flex;flex-direction:column;overflow:hidden}
 #minileague#minileague .ml-col-my>.ml-card,#minileague#minileague .ml-col-opp>.ml-card{flex:1 1 auto;min-height:0;display:flex;flex-direction:column;overflow-y:auto;overflow-x:hidden}
 #minileague#minileague .ml-col-my>.ml-card>.ml-cardhead,#minileague#minileague .ml-col-opp>.ml-card>.ml-cardhead{position:sticky;top:0;z-index:3}
 #minileague#minileague .ml-col-rail>.ml-card{flex:1 1 auto;min-height:0;display:flex;flex-direction:column;overflow:hidden}
 #minileague#minileague .ml-col-rail .ml-tbl-wrap{flex:1 1 auto;min-height:0;overflow-y:auto;overflow-x:hidden}
 #minileague#minileague .ml-col-standings .ml-tbl thead th,#minileague#minileague .ml-col-rail .ml-tbl thead th{position:sticky!important;top:0;z-index:2}
}

@media(max-width:700px){
 #minileague#minileague .ml-panel.ml-landing{padding:14px 12px}
 #minileague#minileague .ml-hero{margin-bottom:14px}
 #minileague#minileague .ml-columns-layout{grid-template-columns:minmax(0,1fr);gap:14px}
 #minileague#minileague .ml-col-right{border-left:0;border-top:1px solid rgba(255,255,255,.09);padding-left:0;padding-top:12px}
 html[data-theme=light] #minileague#minileague .ml-col-right{border-top-color:rgba(15,23,42,.12)}
 #minileague#minileague .ml-subheading{font-size:12px!important}
 #minileague#minileague .ml-btn-list{padding-left:4px;gap:4px}
 #minileague#minileague .ml-league-btn{min-height:30px;padding:4px 6px;font-size:13px}
}
@media(prefers-reduced-motion:reduce){#minileague#minileague .ml-league-btn{transition:none;transform:none}}

/* Shared, logo-only community strip. */
#vxCommunityStrip{display:flex;justify-content:center;align-items:center;gap:8px;margin:3px 0 6px;padding:3px 6px;background:var(--panel);border:1px solid var(--line);border-radius:10px;min-width:0}
#vxCommunityStrip .socBtn{padding:0!important;min-height:0!important;border:0;background:none;display:grid;place-items:center;flex:0 0 42px;width:42px;height:42px;border-radius:12px}
#vxCommunityStrip .socIc{width:42px;height:42px;border-radius:11px;box-shadow:none}
#vxCommunityStrip .socIc svg{width:24px;height:24px}
#vxCommunityStrip .socBtn.x .socIc,#vxCommunityStrip .socBtn.tiktok .socIc{background:#111}
#vxCommunityStrip .socBtn:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#pitch .vxHomeMedia{grid-template-columns:minmax(0,1fr)!important}
.shell:has(#minileague.active){width:100%;max-width:1680px!important;min-width:0;box-sizing:border-box}
#minileague,#minileague .ml-panel{min-width:0;max-width:100%;box-sizing:border-box}

.vx-chip-mark{display:inline-flex;align-items:center;justify-content:center;vertical-align:middle;width:1.6em;height:1.6em;min-width:1.6em;border-radius:7px;background:#37003c;color:#fff;line-height:1;font-size:1em;font-weight:950;margin-inline-end:.3em;border:1px solid #d9a5e0;box-sizing:border-box}
.vx-chip-mark[data-chip="BB"]{background:#14795e;border-color:#80e8c6}
.vx-chip-mark[data-chip="TC"]{background:#613c86;border-color:#d4b6ff}
.vx-chip-mark[data-chip="FH"]{background:#235ca1;border-color:#9bd1ff}
.vx-chip-mark[data-chip="WC"]{background:#87511d;border-color:#ffc981}
.chipGlyph .vx-chip-mark{margin:0}

/* Mini-League clickable player names, counted roster totals & compact breakdown popup */
#minileague#minileague .ml-pname-btn{appearance:none;background:none;border:0;padding:0;margin:0;font:inherit;text-align:left;cursor:pointer;display:block;max-width:100%}
#minileague#minileague .ml-pname-btn:hover,#minileague#minileague .ml-pname-btn:focus-visible{text-decoration:underline;text-underline-offset:2px;outline:none}
#minileague#minileague .ml-pcard.is-clickable,#minileague#minileague .ml-left-card.is-clickable{cursor:pointer}
#minileague#minileague .ml-bench-pts{opacity:.68;font-size:10px}
#minileague#minileague .ml-roster-tbl tfoot tr td{height:25px!important;padding:3px 4px!important;font-size:11px!important;font-weight:750!important;border-top:1px solid color-mix(in srgb,var(--vx-border,rgba(148,163,184,.45)) 85%,transparent)!important;background:color-mix(in srgb,var(--vx-surface-alt,rgba(15,23,42,.55)) 82%,transparent)!important;color:var(--vx-text,var(--text))!important}
html[data-theme=light] #minileague#minileague .ml-roster-tbl tfoot tr td{background:#e2e8f0!important;color:#0f172a!important;border-top-color:#94a3b8!important}
#minileague#minileague .ml-roster-tbl tfoot tr.ml-tfoot-hit td{height:22px!important;font-weight:600!important;color:#f87171!important}
html[data-theme=light] #minileague#minileague .ml-roster-tbl tfoot tr.ml-tfoot-hit td{color:#b91c1c!important}
dialog.ml-dialog.ml-ppts-dlg{width:min(312px,calc(100vw - 24px))!important;max-width:312px!important;padding:0!important;border-radius:10px!important;border:1px solid rgba(56,189,248,.42)!important;background:linear-gradient(160deg,#0f1c2e,#0b1322)!important;color:#f1f5f9!important;box-shadow:0 18px 42px rgba(0,0,0,.55)!important;overflow:hidden!important}
html[data-theme=light] dialog.ml-dialog.ml-ppts-dlg{background:#ffffff!important;color:#0f172a!important;border-color:#cbd5e1!important;box-shadow:0 16px 36px rgba(15,23,42,.2)!important}
dialog.ml-dialog.ml-ppts-dlg::backdrop{background:rgba(2,6,23,.55);backdrop-filter:blur(2px)}
.ml-ppts-head{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:9px 11px;border-bottom:1px solid rgba(148,163,184,.24);background:rgba(15,23,42,.55)}
html[data-theme=light] .ml-ppts-head{background:#f1f5f9;border-bottom-color:#cbd5e1}
.ml-ppts-hinfo{min-width:0;display:flex;flex-direction:column;gap:1px}
.ml-ppts-title{font-size:13.5px;font-weight:800;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#f8fafc}
html[data-theme=light] .ml-ppts-title{color:#0f172a}
.ml-ppts-sub{font-size:10.5px;font-weight:600;color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
html[data-theme=light] .ml-ppts-sub{color:#475569}
.ml-ppts-close{flex:none;width:24px;height:24px;border-radius:6px;border:1px solid rgba(148,163,184,.35);background:transparent;color:#cbd5e1;font-size:15px;line-height:1;cursor:pointer;display:grid;place-items:center;padding:0}
html[data-theme=light] .ml-ppts-close{color:#334155;border-color:#cbd5e1}
.ml-ppts-close:hover{background:rgba(148,163,184,.18)}
.ml-ppts-body{padding:8px 11px 10px;font-variant-numeric:tabular-nums;max-height:min(68vh,360px);overflow:auto}
.ml-ppts-block+.ml-ppts-block{margin-top:8px;padding-top:7px;border-top:1px solid rgba(148,163,184,.22)}
.ml-ppts-fx{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:11px;font-weight:750;color:#38bdf8;margin-bottom:4px}
html[data-theme=light] .ml-ppts-fx{color:#0369a1}
.ml-ppts-fx small{font-size:10px;font-weight:700;color:#94a3b8}
html[data-theme=light] .ml-ppts-fx small{color:#64748b}
.ml-ppts-row{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:2.5px 0;font-size:12px;line-height:1.25}
.ml-ppts-lbl{min-width:0;color:#e2e8f0}
html[data-theme=light] .ml-ppts-lbl{color:#1e293b}
.ml-ppts-det{color:#94a3b8;font-size:11px;margin-left:3px}
html[data-theme=light] .ml-ppts-det{color:#64748b}
.ml-ppts-pts{flex:none;font-weight:750;color:#f8fafc;min-width:24px;text-align:right}
html[data-theme=light] .ml-ppts-pts{color:#0f172a}
.ml-ppts-pts.is-pos{color:#34d399}
html[data-theme=light] .ml-ppts-pts.is-pos{color:#047857}
.ml-ppts-pts.is-neg{color:#fb7185}
html[data-theme=light] .ml-ppts-pts.is-neg{color:#be123c}
.ml-ppts-empty{font-size:11.5px;color:#94a3b8;padding:4px 0}
html[data-theme=light] .ml-ppts-empty{color:#64748b}
.ml-ppts-total{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:6px;padding-top:6px;border-top:1px solid rgba(148,163,184,.34);font-size:12.5px;font-weight:850;color:#f8fafc}
html[data-theme=light] .ml-ppts-total{color:#0f172a;border-top-color:#cbd5e1}
.ml-ppts-mult{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:4px;font-size:11.5px;font-weight:750;color:#34d399}
html[data-theme=light] .ml-ppts-mult{color:#047857}

/* Mobile-only visibility & Two-Rectangle Player Breakdown Popup */
#minileague#minileague .ml-mob-only{display:none!important}
#minileague#minileague col.ml-mob-col,#minileague#minileague th.ml-mob-col,#minileague#minileague td.ml-mob-col{display:none!important}
#minileague#minileague .ml-st-cap-btn{appearance:none;background:none;border:0;padding:0;margin:0;font:inherit;color:inherit;cursor:pointer;display:inline-flex;align-items:center;gap:4px;max-width:100%;min-width:0;text-align:left}
#minileague#minileague .ml-st-cap-btn:hover .ml-st-cap-nm,#minileague#minileague .ml-st-cap-btn:focus-visible .ml-st-cap-nm{text-decoration:underline;text-underline-offset:2px}
#minileague#minileague .ml-st-cap-nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
dialog.ml-dialog.ml-ppts-dlg.is-mob-2box{width:min(430px,calc(100vw - 16px))!important;max-width:calc(100vw - 16px)!important;border-radius:12px!important;border:1px solid rgba(56,189,248,.42)!important;background:var(--vx-surface,#0f172a)!important;color:var(--vx-text,#f1f5f9)!important;box-shadow:0 20px 50px rgba(0,0,0,.55)!important;padding:0!important;overflow:hidden!important}
html[data-theme=light] dialog.ml-dialog.ml-ppts-dlg.is-mob-2box{background:#ffffff!important;color:#0f172a!important;border-color:#cbd5e1!important;box-shadow:0 18px 42px rgba(15,23,42,.24)!important}
.ml-p2-head{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:9px 11px;background:linear-gradient(135deg,#16243D 0%,#0F4C81 100%);color:#ffffff;-webkit-text-fill-color:#ffffff;border-bottom:1px solid rgba(255,255,255,.16)}
.ml-p2-ident{display:flex;align-items:center;gap:8px;min-width:0;flex:1}
.ml-p2-kit{width:24px;height:29px;flex:none;display:inline-flex;align-items:center;justify-content:center}
.ml-p2-kit img{width:24px;height:28px;object-fit:contain;display:block}
.ml-p2-title{font-size:13.5px;font-weight:800;line-height:1.2;color:#ffffff!important;-webkit-text-fill-color:#ffffff!important;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.ml-p2-close{appearance:none;flex:none;width:26px;height:26px;min-width:26px;min-height:26px;border-radius:50%;border:0;background:#ffffff;color:#16243D;-webkit-text-fill-color:#16243D;font-size:16px;font-weight:900;line-height:1;display:grid;place-items:center;cursor:pointer;padding:0}
.ml-p2-close:hover{background:#e2e8f0}
.ml-p2-grid{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(0,.92fr);gap:8px;padding:10px;background:transparent;font-variant-numeric:tabular-nums;align-items:stretch}
.ml-p2-box{border:1px solid rgba(148,163,184,.32);border-radius:8px;padding:8px 9px;background:rgba(15,23,42,.48);display:flex;flex-direction:column;gap:4px;min-width:0;box-sizing:border-box}
html[data-theme=light] .ml-p2-box{background:#f8fafc;border-color:#cbd5e1}
.ml-p2-fx{display:flex;align-items:center;justify-content:space-between;gap:5px;font-size:12px;font-weight:800;line-height:1.2;color:#f8fafc}
html[data-theme=light] .ml-p2-fx{color:#0f172a}
.ml-p2-fx small{font-size:9.5px;font-weight:750;color:#38bdf8;flex:none}
html[data-theme=light] .ml-p2-fx small{color:#0369a1}
.ml-p2-sep{height:1px;background:rgba(148,163,184,.28);margin:2px 0;width:100%}
html[data-theme=light] .ml-p2-sep{background:#cbd5e1}
.ml-p2-row{display:flex;align-items:baseline;justify-content:space-between;gap:6px;font-size:11.5px;line-height:1.32;color:#e2e8f0}
html[data-theme=light] .ml-p2-row{color:#1e293b}
.ml-p2-k{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ml-p2-v{flex:none;font-weight:600;text-align:right;color:#f8fafc}
html[data-theme=light] .ml-p2-v{color:#0f172a}
.ml-p2-v.is-pos{color:#34d399}
html[data-theme=light] .ml-p2-v.is-pos{color:#047857}
.ml-p2-v.is-neg{color:#fb7185}
html[data-theme=light] .ml-p2-v.is-neg{color:#be123c}
.ml-p2-empty{font-size:11px;color:#94a3b8;padding:4px 0}
html[data-theme=light] .ml-p2-empty{color:#64748b}
.ml-p2-total{display:flex;align-items:center;justify-content:space-between;gap:6px;font-size:12.5px;font-weight:850;color:#f8fafc;margin-top:auto;padding-top:2px}
html[data-theme=light] .ml-p2-total{color:#0f172a}
.ml-p2-mult{display:flex;align-items:center;justify-content:space-between;gap:6px;font-size:11px;font-weight:750;color:#34d399}
html[data-theme=light] .ml-p2-mult{color:#047857}
.ml-p2-block+.ml-p2-block{margin-top:5px;padding-top:5px;border-top:1px dashed rgba(148,163,184,.3)}
@media(max-width:359px){.ml-p2-grid{grid-template-columns:minmax(0,1fr)}}
'''


JS = r'''
const ML={
 owner:null,dir:null,busy:false,seq:0,error:'',
 view:'home',
 target:null, // {category,kind,id,label}
 ws:null,wsBusy:false,wsError:'',wsSeq:0,wsGw:null,wsPage:1,wsFilter:'',
 opponentId:null,opponentLoading:false,
 pitchSelf:false,pitchOpp:false,
 selfSubTab:'important',oppSubTab:'important',rightTab:'opponent',
 stViewMode:'standard',
 stSavedOnly:false,
 diffOnly:false,
 feedFilter:'all',
 savedRivals:new Set((()=>{try{return JSON.parse(localStorage.getItem('vx_ml_saved_rivals')||'[]')}catch(_){return []}})()),
 selectedMonth:null,
 stSortKey:null,stSortDir:'desc',
 transfersCache:new Map(),
 historyCache:new Map(),
 chipCache:new Map()
};
const ML_TIER_ITEMS=[
 ['top_1000','Top 1,000'],
 ['top_10000','Top 10,000'],
 ['top_100000','Top 100,000'],
 ['top_500000','Top 500,000'],
 ['top_1000000','Top 1,000,000'],
 ['top_3000000','Top 3,000,000'],
 ['all_teams','All Teams']
];
function mlEnter(){showTab('minileague')}
function mlOpen(){
 const own=rvOwn();
 if(String(ML.owner)!==String(own)){
  ML.seq++;ML.owner=own;ML.dir=null;ML.ws=null;ML.busy=false;ML.error='';ML.view='home';
  ML.target=null;ML.opponentId=null;ML.wsGw=null;ML.wsPage=1;ML.wsFilter='';ML.selectedMonth=null;
  ML.transfersCache.clear();ML.historyCache.clear();ML.chipCache.clear();
 }
 mlDraw();
 if(own&&!ML.dir&&!ML.busy)mlDirectory();
}
async function mlDirectory(force=false){
 const owner=rvOwn();if(!owner||ML.busy)return;
 const token=++ML.seq;ML.busy=true;ML.error='';mlDraw();
 try{
  const d=await api('/api/mini-leagues/'+owner+(force?'?refresh=1':''),{timeout:30000,retries:1,cache:force?'no-store':'default'});
  if(String(d.id)!==String(owner)||!Array.isArray(d.leagues))throw Error('League directory mismatch');
  if(token===ML.seq){ML.dir=d;if(force&&typeof toast==='function')toast('Mini-leagues refreshed')}
 }catch(e){
  if(token===ML.seq)ML.error=e.message||'League directory unavailable';
 }finally{
  if(token===ML.seq){ML.busy=false;mlDraw()}
 }
}
function mlJoinedLeagues(){
 return (ML.dir?.leagues||[]).filter(x=>x.type==='x'||x.kind==='h2h');
}
function mlConnectManager(){
 const raw=(document.querySelector('#mlMid')?.value||'').trim();
 const mid=Number(raw);
 if(!/^\d+$/.test(raw)||!Number.isSafeInteger(mid)||mid<=0){if(typeof toast==='function')toast('Enter a valid FPL Manager ID');return}
 const id=String(mid);
 if(typeof vxStoreManager==='function')vxStoreManager(id);
 else try{localStorage.setItem('vortex_manager',id)}catch(_){}
 state.managerId=id;
 mlOpen();
 if(typeof syncManager==='function')void syncManager(true,id);
}
function mlBackHome(){
 ML.view='home';ML.ws=null;ML.wsError='';ML.opponentId=null;ML.wsFilter='';ML.selectedMonth=null;mlDraw();
}
function mlOpenTarget(btn){
 const owner=rvOwn();
 if(!owner){if(typeof toast==='function')toast('Connect your FPL Manager ID first');return}
 const category=btn?.dataset?.mlCategory||'league';
 const key=btn?.dataset?.mlKey||'314';
 const label=btn?.dataset?.mlLabel||'League';
 const leagueId=btn?.dataset?.mlLeagueId||key;
 const leagueKind=btn?.dataset?.mlLeagueKind||'classic';
 ML.target={category,kind:leagueKind,id:leagueId,label};
 ML.view='workspace';ML.opponentId=null;ML.wsPage=1;ML.wsGw=null;ML.wsFilter='';ML.selectedMonth=null;ML.rightTab='opponent';ML.selfSubTab='important';ML.pitchSelf=false;ML.pitchOpp=false;
 void mlLoadWorkspace(true);
}
function mlSwitchLeague(encoded){
 if(!encoded)return;
 const parts=String(encoded).split('||');
 if(parts.length<4)return;
 const [category,kind,id,label]=parts;
 ML.target={category,kind,id,label};
 ML.wsPage=1;ML.opponentId=null;ML.wsFilter='';ML.selectedMonth=null;
 void mlLoadWorkspace(true);
}
function mlFocusMyTeam(){
 const el=document.querySelector('#minileague .ml-col-my');
 if(el&&window.innerWidth<=980)el.scrollIntoView({behavior:'smooth',block:'nearest'});
}
function mlLeagueSwitcherHtml(){
 const joined=mlJoinedLeagues();
 const curVal=[ML.target?.category||'league',ML.target?.kind||'classic',String(ML.target?.id||'314'),ML.target?.label||''].join('||');
 const hasTarget=Boolean(ML.target&&ML.target.id);
 const mkOpt=(cat,kind,id,label)=>{
  const val=[cat,kind,String(id),label].join('||');
  const sel=(ML.target?.category===cat&&String(ML.target?.id)===String(id)&&ML.target?.kind===kind)?'selected':'';
  return '<option value="'+esc(val)+'" '+sel+'>'+esc(label)+'</option>';
 };
 let groups='';
 if(joined.length){
  groups+='<optgroup label="Private Mini-Leagues">'+joined.map(x=>mkOpt('league',x.kind||'classic',x.id,x.name)).join('')+'</optgroup>';
 }
 groups+='<optgroup label="Invitational &amp; Creator">'+mkOpt('special','classic','content_creators','Content Creators')+'</optgroup>';
 groups+='<optgroup label="Global &amp; Regional">'+mkOpt('general','classic','314','Overall Standings')+mkOpt('general','classic','249','United States (USA)')+'</optgroup>';
 groups+='<optgroup label="Global Rank Benchmarks">'+ML_TIER_ITEMS.map(([k,lbl])=>mkOpt('tier','classic',k,lbl)).join('')+'</optgroup>';
 if(!joined.length&&ML.target?.category==='league'){
  groups='<optgroup label="Current League">'+mkOpt(ML.target.category,ML.target.kind,ML.target.id,ML.ws?.league?.name||ML.target.label||'League')+'</optgroup>'+groups;
 }
 return '<select id="mlLeagueSelect" class="ml-ws-select ml-ws-league-select'+(hasTarget?' is-selected':'')+'" aria-label="Choose league" data-cur="'+esc(curVal)+'" onchange="mlSwitchLeague(this.value)">'+groups+'</select>';
}
async function mlLoadWorkspace(resetOpp=false,bust=false){
 const owner=rvOwn();if(!owner||!ML.target)return;
 if(!ML.dir&&!ML.busy)void mlDirectory();
 const token=++ML.wsSeq;ML.wsBusy=true;ML.wsError='';
 if(resetOpp)ML.opponentId=null;
 mlDraw();
 try{
  const p=new URLSearchParams({
   category:ML.target.category||'league',
   kind:ML.target.kind||'classic',
   id:String(ML.target.id||'314'),
   page:String(ML.wsPage||1)
  });
  if(ML.wsGw)p.set('gw',String(ML.wsGw));
  if(bust)p.set('refresh','1');
  const data=await api('/api/mini-leagues/'+owner+'/workspace?'+p.toString(),{timeout:45000,retries:1});
  if(token!==ML.wsSeq)return;
  ML.ws=data;ML.wsGw=data.gw;
  if(window.VX_MINILEAGUE_FIX_AT&&!ML.opponentId&&Array.isArray(data?.standings)){
   const alt=data.standings.find(r=>Number(r.id)!==Number(data.my_id));
   if(alt){
    ML.opponentId=Number(alt.id);
    if(!data.teams?.[String(alt.id)]&&ML.owner)void mlSelectOpponent(alt.id);
   }
  }
 }catch(e){
  if(token===ML.wsSeq)ML.wsError=e.message||'League workspace unavailable';
 }finally{
  if(token===ML.wsSeq){ML.wsBusy=false;mlDraw()}
 }
}
async function mlEnsureTeam(eid){
 const id=Number(eid);if(!id||!ML.ws)return null;
 if(ML.ws.teams?.[String(id)])return ML.ws.teams[String(id)];
 if(!ML.owner)return null;
 const q=ML.wsGw?('?gw='+ML.wsGw):'';
 const tm=await api('/api/mini-leagues/'+ML.owner+'/team/'+id+q,{timeout:25000,retries:1});
 if(ML.ws){ML.ws.teams=ML.ws.teams||{};ML.ws.teams[String(id)]=tm}
 return tm;
}
function mlIsMobileView(){
 return typeof window!=='undefined'&&window.matchMedia&&window.matchMedia('(max-width: 780px)').matches;
}
function mlStandingsRowClick(mid){
 mlSelectOpponent(mid);
 if(mlIsMobileView())mlOpenManagerPopup(mid);
}
function mlStandingsCapClick(pid,mid){
 if(mlIsMobileView()){
  if(mid!=null){mlSelectOpponent(mid);mlOpenManagerPopup(mid);}
  return;
 }
 mlOpenPlayerBreakdown(pid,mid);
}
async function mlSelectOpponent(eid){
 const id=Number(eid);if(!id||!ML.ws)return;
 ML.opponentId=id;ML.rightTab='opponent';
 if(!ML.ws.teams?.[String(id)]&&ML.owner){
  ML.opponentLoading=true;mlDraw();
  try{
   await mlEnsureTeam(id);
  }catch(e){
   if(typeof toast==='function')toast(e.message||'Team details unavailable');
  }finally{
   ML.opponentLoading=false;
  }
 }
 mlDraw();
}
function mlFmtNum(n){return n==null?'—':Number(n).toLocaleString('en-US')}
function mlFmtCompact(n){
 if(n==null)return '—';
 const v=Number(n);
 if(!Number.isFinite(v))return '—';
 if(Math.abs(v)>=1000000)return (v/1000000).toFixed(2).replace(/\.?0+$/,'')+'M';
 if(Math.abs(v)>=1000)return Math.round(v/1000)+'k';
 return mlFmtNum(v);
}
function mlSigned(n){return n==null?'—':(n>0?'+'+n:String(n))}
function mlFdrClass(fdr){
 if(fdr==null)return 'vfdrUnknown';
 if(typeof fdrClassVal==='function')return fdrClassVal(fdr);
 return fdr<=2.6?'vfdrGreen':fdr<=3.5?'vfdrCyan':fdr<=4?'vfdrGrey':'vfdrRed';
}
function mlImpBar(imp){
 const pct=Math.max(0,Math.min(100,Math.abs(Number(imp)||0)));
 const cls=imp>=0?'pos':'neg';
 return '<div class="ml-imp-cell"><span class="ml-imp-track"><i class="ml-imp-fill '+cls+'" style="width:'+pct+'%"></i></span><span class="ml-imp-val">'+(imp>=0?imp+'%':imp+'%')+'</span></div>';
}
function mlImgErr(el){
 const raw=el?.dataset?.fb||'';
 if(raw){
  const parts=raw.split('|').filter(Boolean);
  if(parts.length){
   el.src=parts.shift();
   el.dataset.fb=parts.join('|');
   return;
  }
 }
 el.style.display='none';
}
function mlBadgeHtml(p,cls='ml-badge'){
 const urls=p?.badge_urls||p?.opp_badge_urls||[];
 const u=urls[0]||'';
 const fb=urls.slice(1).join('|');
 return u?'<img class="'+cls+'" src="'+esc(u)+'" data-fb="'+esc(fb)+'" onerror="mlImgErr(this)" alt="" loading="lazy">':'';
}
function mlTeamCodeFromObj(p){
 if(p?.team_code)return Number(p.team_code);
 for(const u of (p?.badge_urls||[])){
  const m=String(u||'').match(/\/t(\d+)\.png/);
  if(m)return Number(m[1]);
 }
 return 0;
}
function mlKitHtml(p){
 const code=mlTeamCodeFromObj(p);
 const badges=p?.badge_urls||[];
 if(!code)return mlBadgeHtml(p,'ml-tr-kit');
 const isGk=Number(p?.type||p?.element_type)===1;
 const primary='https://fantasy.premierleague.com/dist/img/shirts/standard/shirt_'+code+(isGk?'_1':'')+'-66.png';
 const fallbacks=[
  ...(isGk?['https://fantasy.premierleague.com/dist/img/shirts/standard/shirt_'+code+'-66.png']:[]),
  ...badges
 ].join('|');
 return '<img class="ml-tr-kit" src="'+esc(primary)+'" data-fb="'+esc(fallbacks)+'" onerror="mlImgErr(this)" alt="" loading="lazy">';
}
function mlPlayersLeftDenom(chip){
 return (chip&&String(chip).toUpperCase().startsWith('BB'))?15:11;
}
function mlEnsureDlg(id,wide=false,extraCls=''){
 let dlg=document.getElementById(id);
 if(!dlg){
  dlg=document.createElement('dialog');
  dlg.id=id;
  dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close()});
  document.body.appendChild(dlg);
 }
 dlg.className='ml-dialog'+(wide?' ml-dialog-wide':'')+(extraCls?(' '+extraCls):'');
 return dlg;
}
function mlDlgHeadHtml(title,idAttr=''){
 return '<div class="ml-dlg-head"><span class="ml-dlg-title"'+(idAttr?' id="'+idAttr+'"':'')+'>'+esc(title)+'</span><button type="button" class="ml-dlg-close" aria-label="Close" onclick="this.closest(\'dialog\').close()">×</button></div>';
}
const ML_OPEN_ICON='<svg class="ml-xy-open-ic" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 1.5h3.5V5"/><path d="M10.5 1.5L5.25 6.75"/><path d="M9 7v3a1 1 0 0 1-1 1H2a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h3"/></svg>';
function mlChipBadgeHtml(code,mid,gw,stopProp=false){
 if(!code)return '';
 const c=String(code);
 if(!window.VX_MINILEAGUE_FIX_XY||!mid){
  return '<span class="ml-chip-tag" data-c="'+esc(c)+'">'+esc(c)+'</span>';
 }
 const gwArg=(gw!=null&&Number(gw)>0)?Number(gw):'null';
 const sp=stopProp?'event.stopPropagation();':'';
 return '<button type="button" class="ml-chip-tag ml-chip-btn" data-c="'+esc(c)+'" onclick="'+sp+'mlOpenChipModal('+Number(mid)+',\''+esc(c)+'\','+gwArg+')" title="View '+esc(c)+' pitch layout'+(gwArg!=='null'?' (GW '+gwArg+')':'')+'">'+esc(c)+'</button>';
}
async function mlOpenChipModal(mid,chipCode,chipGw=null){
 const dlg=mlEnsureDlg('mlChipDlg',true,'ml-dialog-pitch');
 const owner=ML.owner||rvOwn();
 let tm=ML.ws?.teams?.[String(mid)]||null;
 let targetGw=Number(chipGw||0);
 if(!targetGw&&tm?.used_chips){
  const m=tm.used_chips.find(x=>String(x.code)===String(chipCode));
  if(m?.gw)targetGw=Number(m.gw);
 }
 if(!targetGw)targetGw=Number(ML.ws?.gw||ML.wsGw||state.gw||1);
 const chipLabels={BB:'Bench Boost',FH:'Free Hit',TC:'Triple Captain',WC:'Wildcard'};
 const chipName=chipLabels[String(chipCode||'').slice(0,2)]||'Chip';
 const baseTitle=chipName+' ('+esc(chipCode||'')+') · GW '+targetGw;
 dlg.innerHTML=mlDlgHeadHtml(baseTitle,'mlChipTitle')+'<div class="ml-dlg-body" id="mlChipBody"><div style="padding:18px 0;text-align:center">Loading GW '+targetGw+' pitch layout…</div></div>';
 if(!dlg.open)dlg.showModal();
 try{
  const key=mid+':'+targetGw;
  let chipTm=ML.chipCache.get(key)||null;
  if(!chipTm&&tm&&Number(ML.ws?.gw)===targetGw&&Array.isArray(tm.players)&&tm.players.length){
   chipTm=tm;
   ML.chipCache.set(key,chipTm);
  }
  if(!chipTm){
   if(!owner)throw Error('Manager ID unavailable');
   chipTm=await api('/api/mini-leagues/'+owner+'/team/'+Number(mid)+'?gw='+targetGw,{timeout:25000,retries:1});
   if(chipTm)ML.chipCache.set(key,chipTm);
  }
  if(!chipTm||!dlg.open)return;
  const titleEl=dlg.querySelector('#mlChipTitle');
  const who=chipTm.team||chipTm.manager||tm?.team||tm?.manager||'';
  if(titleEl)titleEl.textContent=chipName+' ('+(chipCode||chipTm.chip||'')+') · GW '+targetGw+(who?(' · '+who):'');
  const hitsSub=(chipTm.hits&&Number(chipTm.hits)>0)?(' (-'+mlFmtNum(chipTm.hits)+' hit)'):'';
  const ptsScored=(chipTm.gw_net!=null?mlFmtNum(chipTm.gw_net):'—')+hitsSub;
  const bodyEl=dlg.querySelector('#mlChipBody');
  bodyEl.innerHTML='<div class="ml-chip-dlg-meta">'+
   '<div class="ml-chip-stat"><small>Gameweek</small><b>GW '+esc(targetGw)+' <span class="ml-chip-tag" data-c="'+esc(chipCode||chipTm.chip||'')+'">'+esc(chipCode||chipTm.chip||'')+'</span></b></div>'+
   '<div class="ml-chip-stat"><small>Points Scored</small><b>'+esc(ptsScored)+'</b></div>'+
   '<div class="ml-chip-stat"><small>Total Points</small><b>'+mlFmtNum(chipTm.total_points)+'</b></div>'+
  '</div><div class="ml-chip-pitch-wrap">'+mlPitchViewHtml(chipTm)+'</div>'+
  '<button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }catch(e){
  const bodyEl=dlg.querySelector('#mlChipBody');
  if(bodyEl&&dlg.open)bodyEl.innerHTML='<p style="padding:12px 0;text-align:center">'+(e.message||'Chip squad unavailable for this gameweek')+'</p><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }
}
async function mlFetchTransfersData(mid,gw){
 const key=mid+':'+gw;
 if(ML.transfersCache.has(key))return ML.transfersCache.get(key);
 const d=await api('/api/rivals/'+mid+'/transfers/'+gw,{timeout:25000,retries:1});
 ML.transfersCache.set(key,d);
 return d;
}
function mlTransfersBoxHtml(data,tm,withBanner=false){
 if(!data)return '<div class="ml-tr-box"><div style="text-align:center;padding:8px 0">Loading transfers…</div></div>';
 const rows=data.rows||[];
 const hits=data.hits??tm?.hits??0;
 let delta=data.delta;
 if(delta==null&&rows.length){
  let sumIn=0,sumOut=0;
  for(const r of rows){sumIn+=(r.in?.points??0);sumOut+=(r.out?.points??0)}
  delta=sumIn-sumOut-hits;
 }else if(delta==null){
  delta=-hits;
 }
 const deltaNum=Number(delta||0);
 const deltaStr=deltaNum>0?('+'+mlFmtNum(deltaNum)):mlFmtNum(deltaNum);
 const deltaCls=deltaNum>0?'is-pos':deltaNum<0?'is-neg':'';
 const chip=tm?.chip||'';
 let bannerHtml='';
 if(withBanner){
  let leftBadge='',rightSub='';
  if(chip&&chip.startsWith('WC')){
   leftBadge='<span class="ml-chip-tag" data-c="'+esc(chip)+'">'+esc(chip)+'</span> Wildcard Transfers';
   rightSub=rows.length+' move'+(rows.length===1?'':'s');
  }else if(chip&&chip.startsWith('FH')){
   leftBadge='<span class="ml-chip-tag" data-c="'+esc(chip)+'">'+esc(chip)+'</span> Free Hit Squad Changes';
   rightSub=rows.length+' move'+(rows.length===1?'':'s');
  }else if(!rows.length){
   leftBadge='Saved Free Transfers: '+(tm?.saved_ft??'—');
   rightSub='0 transfers made';
  }else{
   leftBadge=rows.length+' Transfer'+(rows.length===1?'':'s')+' Made';
   rightSub=hits?('Cost: -'+hits+' pts'):'No hit taken';
  }
  bannerHtml='<div class="ml-tr-banner"><span>'+leftBadge+'</span><span class="ml-tr-banner-sub">'+esc(rightSub)+'</span></div>';
 }
 const emptyMsg=(chip&&chip.startsWith('WC'))?'No wildcard moves recorded.':(chip&&chip.startsWith('FH'))?'No free hit squad differences recorded.':'No transfers made this gameweek (Saved FT: '+(tm?.saved_ft??'—')+').';
 const trBody=rows.length
  ?rows.map(r=>{
    const o=r.out,i=r.in;
    const oPts=o?.points!=null?o.points:0;
    const iPts=i?.points!=null?i.points:0;
    return '<tr>'+
     '<td><div class="ml-tr-p">'+(o?mlKitHtml(o)+'<span class="ml-tr-out-nm" title="'+esc(o.name)+'">'+esc(o.name)+'</span>':'—')+'</div></td>'+
     '<td class="num">'+(o?oPts:'—')+'</td>'+
     '<td><div class="ml-tr-p">'+(i?mlKitHtml(i)+'<span class="ml-tr-in-nm" title="'+esc(i.name)+'">'+esc(i.name)+'</span>':'—')+'</div></td>'+
     '<td class="num">'+(i?iPts:'—')+'</td>'+
    '</tr>';
   }).join('')
  :'<tr><td colspan="4" style="text-align:center;padding:10px 4px;white-space:normal;color:var(--vx-text-secondary,#94a3b8)">'+esc(emptyMsg)+'</td></tr>';
 return bannerHtml+'<div class="ml-tr-box">'+
  '<table class="ml-tr-tbl"><colgroup><col style="width:38%"><col style="width:12%"><col style="width:38%"><col style="width:12%"></colgroup>'+
  '<thead><tr><th>Player Out</th><th class="num">Pts</th><th>Player In</th><th class="num">Pts</th></tr></thead>'+
  '<tbody>'+trBody+'</tbody></table>'+
  '<div class="ml-tr-foot"><span>Transfer Cost:</span><span>'+mlFmtNum(hits)+'</span></div>'+
  '<div class="ml-tr-foot"><span>Total Points Difference:</span><span class="ml-tr-diff '+deltaCls+'">'+deltaStr+'</span></div>'+
 '</div>';
}
async function mlOpenTransfersModal(mid){
 const dlg=mlEnsureDlg('mlTransfersDlg');
 const gw=Number(ML.ws?.gw||ML.wsGw||state.gw||1);
 let tm=ML.ws?.teams?.[String(mid)]||null;
 const trHead=tm?.chip&&tm.chip.startsWith('WC')?('Wildcard Transfers · GW '+gw):tm?.chip&&tm.chip.startsWith('FH')?('Free Hit Transfers · GW '+gw):((tm?.transfers_count||0)===0?('Saved Transfers · GW '+gw):('Actual Transfers · GW '+gw));
 dlg.innerHTML=mlDlgHeadHtml(trHead,'mlTrHeadTitle')+'<div class="ml-dlg-body"><div id="mlTrBody">'+mlTransfersBoxHtml(null,tm,true)+'</div><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button></div>';
 if(!dlg.open)dlg.showModal();
 try{
  if(!tm)tm=await mlEnsureTeam(mid).catch(()=>null);
  const headEl=dlg.querySelector('#mlTrHeadTitle');
  if(headEl&&tm){
   const nm=tm.manager||tm.team||'Transfers';
   const tag=tm.chip&&tm.chip.startsWith('WC')?'Wildcard':tm.chip&&tm.chip.startsWith('FH')?'Free Hit':((tm.transfers_count||0)===0?'Saved Transfers':'Actual Transfers');
   headEl.textContent=tag+' · '+nm;
  }
  const data=await mlFetchTransfersData(mid,gw);
  const box=dlg.querySelector('#mlTrBody');
  if(box&&dlg.open)box.innerHTML=mlTransfersBoxHtml(data,tm,true);
 }catch(e){
  const box=dlg.querySelector('#mlTrBody');
  if(box&&dlg.open)box.innerHTML='<div class="ml-tr-box"><div style="padding:8px 0">'+(e.message||'Transfers unavailable')+'</div></div>';
 }
}
async function mlOpenHistoryModal(mid){
 const dlg=mlEnsureDlg('mlHistoryDlg');
 dlg.innerHTML=mlDlgHeadHtml('FPL History','mlHistTitle')+'<div class="ml-dlg-body"><div id="mlHistBody" style="padding:12px 0;text-align:center">Loading FPL History…</div><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button></div>';
 if(!dlg.open)dlg.showModal();
 try{
  let tm=ML.ws?.teams?.[String(mid)]||null;
  if(!tm)tm=await mlEnsureTeam(mid).catch(()=>null);
  const tEl=dlg.querySelector('#mlHistTitle');
  if(tEl&&tm)tEl.textContent='FPL History · '+(tm.manager||tm.team||'');
  let past=tm?.past_seasons;
  if(!Array.isArray(past)){
   if(ML.historyCache.has(String(mid)))past=ML.historyCache.get(String(mid));
   else{
    const ins=await api('/api/rivals/'+mid+'/season-insights',{timeout:25000,retries:1});
    past=[...(ins?.past||[])].sort((a,b)=>String(b.season||'').localeCompare(String(a.season||'')));
    ML.historyCache.set(String(mid),past);
   }
  }
  const box=dlg.querySelector('#mlHistBody');
  if(!box||!dlg.open)return;
  if(!past||!past.length){
   box.innerHTML='<p style="padding:10px 0;text-align:center">No prior FPL seasons recorded.</p>';
   return;
  }
  box.innerHTML='<table class="ml-hist-tbl"><colgroup><col style="width:36%"><col style="width:34%"><col style="width:30%"></colgroup><thead><tr><th>Season</th><th>Rank</th><th>Points</th></tr></thead><tbody>'+
   past.map(r=>'<tr><td>'+esc(r.season)+'</td><td>'+mlFmtNum(r.rank)+'</td><td>'+mlFmtNum(r.points)+'</td></tr>').join('')+
  '</tbody></table>';
 }catch(e){
  const box=dlg.querySelector('#mlHistBody');
  if(box&&dlg.open)box.innerHTML='<p style="padding:10px 0;text-align:center">'+(e.message||'History unavailable')+'</p>';
 }
}
const ML_GH_STATE={rows:[]};
function mlGhTip(idx){
 const tip=document.getElementById('mlGhTip');
 const r=ML_GH_STATE.rows[idx];
 if(!tip||!r)return;
 const diffHtml=r.diff==null?'—':('<span style="color:'+(r.diff<0?'#10b981':r.diff>0?'#f43f5e':'inherit')+'">'+(r.diff<0?'▲ ':'▼ ')+mlFmtNum(Math.abs(r.diff))+(r.diff_pct!=null?' ('+r.diff_pct+'%)':'')+'</span>');
 tip.innerHTML='<div class="ml-gh-tip-hd"><span>GW '+r.gw+'</span>'+(r.chip?'<span class="ml-chip-tag" data-c="'+esc(r.chip)+'">'+esc(r.chip)+'</span>':'')+'</div>'+
  '<div class="ml-gh-tip-row"><span>Overall Rank</span><b>'+mlFmtNum(r.rank)+'</b></div>'+
  '<div class="ml-gh-tip-row"><span>Change</span><b>'+diffHtml+'</b></div>'+
  '<div class="ml-gh-tip-row"><span>GW Points</span><b>'+mlFmtNum(r.points)+' (TC: '+mlFmtNum(r.tc)+')</b></div>'+
  '<div class="ml-gh-tip-row"><span>GW Rank</span><b>'+mlFmtNum(r.gw_rank)+'</b></div>';
 tip.style.display='block';
 if(r._x!=null&&Number(r._x)<250){tip.style.left='auto';tip.style.right='12px'}
 else{tip.style.right='auto';tip.style.left='12px'}
 const dot=document.getElementById('mlGhActiveDot');
 const vline=document.getElementById('mlGhActiveLine');
 if(dot&&vline&&r._x!=null&&r._y!=null){
  dot.setAttribute('cx',r._x);dot.setAttribute('cy',r._y);dot.style.display='';
  vline.setAttribute('x1',r._x);vline.setAttribute('x2',r._x);vline.style.display='';
 }
}
function mlGhOut(){
 const tip=document.getElementById('mlGhTip');
 const dot=document.getElementById('mlGhActiveDot');
 const vline=document.getElementById('mlGhActiveLine');
 if(tip)tip.style.display='none';
 if(dot)dot.style.display='none';
 if(vline)vline.style.display='none';
}
function mlRankChartSvg(chronRows){
 const valid=chronRows.filter(r=>Number.isFinite(Number(r.rank))&&Number(r.rank)>0);
 if(!valid.length)return '<p style="text-align:center;padding:12px 0;margin:0">No rank trajectory data available yet.</p>';
 const W=480,H=200,L=62,R=16,T=14,B=26,cw=W-L-R,ch=H-T-B;
 const rawMax=Math.max(...valid.map(r=>Number(r.rank)),50000);
 const step=rawMax<=100000?25000:rawMax<=500000?50000:rawMax<=2000000?250000:1000000;
 const yMax=Math.ceil(rawMax/step)*step;
 const n=valid.length;
 const xFor=i=>L+(n===1?cw/2:(i/(n-1))*cw);
 const yFor=rk=>T+Math.max(0,Math.min(1,Number(rk)/yMax))*ch;
 let yTicks='';
 const tickCnt=8;
 for(let i=0;i<=tickCnt;i++){
  const v=Math.round((i/tickCnt)*yMax);
  const y=T+(i/tickCnt)*ch;
  yTicks+='<line x1="'+L+'" y1="'+y.toFixed(1)+'" x2="'+(W-R)+'" y2="'+y.toFixed(1)+'" stroke="currentColor" stroke-opacity="0.14" stroke-width="1"/>'+
   '<text x="'+(L-6)+'" y="'+(y+3).toFixed(1)+'" text-anchor="end" font-size="9.5" fill="currentColor" fill-opacity="0.72">'+mlFmtNum(v)+'</text>';
 }
 let xTicks='';
 const xStep=n<=10?1:2;
 const pts=valid.map((r,i)=>{
  const x=xFor(i),y=yFor(r.rank);
  r._x=x.toFixed(1);r._y=y.toFixed(1);
  if(i%xStep===0||i===n-1){
   xTicks+='<line x1="'+x.toFixed(1)+'" y1="'+T+'" x2="'+x.toFixed(1)+'" y2="'+(T+ch)+'" stroke="currentColor" stroke-opacity="0.1" stroke-width="1"/>'+
    '<text x="'+x.toFixed(1)+'" y="'+(H-8)+'" text-anchor="middle" font-size="9.5" fill="currentColor" fill-opacity="0.75">'+r.gw+'</text>';
  }
  return x.toFixed(1)+','+y.toFixed(1);
 }).join(' ');
 const chipColors={BB:'#0f766e',FH:'#475569',WC:'#be123c',TC:'#15803d'};
 const chipTags=valid.filter(r=>r.chip).map(r=>{
  const cKey=String(r.chip).slice(0,2);
  const bg=chipColors[cKey]||'#1e3a5f';
  const cx=Math.max(L+16,Math.min(W-R-16,Number(r._x))),cy=Math.max(T+10,Math.min(T+ch-8,Number(r._y)));
  return '<g style="pointer-events:none"><rect x="'+(cx-15).toFixed(1)+'" y="'+(cy-8).toFixed(1)+'" width="30" height="14" rx="3" fill="'+bg+'"/><text x="'+cx.toFixed(1)+'" y="'+(cy+2).toFixed(1)+'" text-anchor="middle" font-size="8.5" font-weight="800" fill="#ffffff">'+esc(r.chip)+'</text></g>';
 }).join('');
 ML_GH_STATE.rows=valid;
 const bandW=n>1?(cw/(n-1)):cw;
 const hits=valid.map((r,i)=>{
  const bx=Math.max(L,Number(r._x)-bandW/2);
  return '<rect x="'+bx.toFixed(1)+'" y="'+T+'" width="'+bandW.toFixed(1)+'" height="'+ch+'" fill="transparent" style="cursor:crosshair" onmouseenter="mlGhTip('+i+')" onclick="mlGhTip('+i+')"/>';
 }).join('');
 return '<div class="ml-gh-chart-wrap" onmouseleave="mlGhOut()">'+
  '<div id="mlGhTip" class="ml-gh-tip"></div>'+
  '<svg class="ml-gh-svg" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Overall Rank by Gameweek">'+
   '<defs><linearGradient id="mlGhFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#f59e0b" stop-opacity="0.22"/><stop offset="100%" stop-color="#f59e0b" stop-opacity="0.02"/></linearGradient></defs>'+
   yTicks+xTicks+
   '<polygon points="'+L+','+(T+ch)+' '+pts+' '+(valid[valid.length-1]._x)+','+(T+ch)+'" fill="url(#mlGhFill)"/>'+
   '<polyline fill="none" stroke="#f5b041" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" points="'+pts+'"/>'+
   '<line id="mlGhActiveLine" x1="0" y1="'+T+'" x2="0" y2="'+(T+ch)+'" stroke="#38bdf8" stroke-width="1.2" stroke-dasharray="3 2" style="display:none;pointer-events:none"/>'+
   '<circle id="mlGhActiveDot" cx="0" cy="0" r="4.5" fill="#38bdf8" stroke="#ffffff" stroke-width="1.5" style="display:none;pointer-events:none"/>'+
   chipTags+hits+
  '</svg>'+
 '</div>';
}
async function mlOpenRankHistoryModal(mid){
 const dlg=mlEnsureDlg('mlRankHistDlg',true);
 dlg.innerHTML=mlDlgHeadHtml('Gameweek History','mlGhTitle')+'<div class="ml-dlg-body"><div id="mlGhBody" style="padding:14px 0;text-align:center">Loading Gameweek History…</div><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button></div>';
 if(!dlg.open)dlg.showModal();
 try{
  const tm=await mlEnsureTeam(mid);
  if(!tm||!dlg.open)return;
  const tEl=dlg.querySelector('#mlGhTitle');
  if(tEl)tEl.textContent='Gameweek History · '+(tm.manager||tm.team||'');
  const raw=[...(tm.history||[])].sort((a,b)=>(a.gw||0)-(b.gw||0));
  const chron=raw.map((r,i)=>{
   const prev=i>0?raw[i-1]:null;
   const diff=(r.rank!=null&&prev?.rank!=null)?(Number(r.rank)-Number(prev.rank)):null;
   const diffPct=(diff!=null&&prev?.rank>0)?Math.round((diff/Number(prev.rank))*100):null;
   return {...r,tc:r.tc??0,diff,diff_pct:diffPct};
  });
  const desc=[...chron].reverse();
  const chartHtml=mlRankChartSvg(chron);
  const tbody=desc.length?desc.map(r=>{
   const arrow=r.diff==null?'':(r.diff<0?'<span class="ml-gh-arrow up">▲</span>':r.diff>0?'<span class="ml-gh-arrow down">▼</span>':'');
   const chipBadge=r.chip?mlChipBadgeHtml(r.chip,tm.id,r.gw):'';
   return '<tr>'+
    '<td>'+r.gw+'</td>'+
    '<td>'+mlFmtNum(r.rank)+'</td>'+
    '<td>'+(r.diff==null?'-':mlFmtNum(r.diff))+'</td>'+
    '<td>'+(r.diff_pct==null?'-':(r.diff_pct+'%'))+arrow+'</td>'+
    '<td>'+mlFmtNum(r.tc)+'</td>'+
    '<td>'+mlFmtNum(r.points)+'</td>'+
    '<td>'+mlFmtNum(r.gw_rank)+'</td>'+
    '<td>'+chipBadge+'</td>'+
   '</tr>';
  }).join(''):'<tr><td colspan="8" style="text-align:center;padding:10px 4px">No gameweek history recorded yet.</td></tr>';
  const box=dlg.querySelector('#mlGhBody');
  box.innerHTML=chartHtml+
   '<table class="ml-gh-tbl"><colgroup><col style="width:7%"><col style="width:16%"><col style="width:15%"><col style="width:12%"><col style="width:8%"><col style="width:9%"><col style="width:19%"><col style="width:14%"></colgroup>'+
   '<thead><tr><th>GW</th><th>OR</th><th>Diff</th><th>%</th><th>TC</th><th>Pts</th><th>Gw Rank</th><th>Chip</th></tr></thead>'+
   '<tbody>'+tbody+'</tbody></table>';
 }catch(e){
  const box=dlg.querySelector('#mlGhBody');
  if(box&&dlg.open)box.innerHTML='<p style="padding:10px 0;text-align:center">'+(e.message||'Gameweek history unavailable')+'</p>';
 }
}
async function mlOpenManagerPopup(mid){
 const dlg=mlEnsureDlg('mlManagerDlg');
 const gw=Number(ML.ws?.gw||ML.wsGw||state.gw||1);
 dlg.innerHTML=mlDlgHeadHtml('Manager Profile','mlMgrTitle')+'<div class="ml-dlg-body" id="mlMgrBody"><div style="padding:14px 0;text-align:center">Loading manager profile…</div></div>';
 if(!dlg.open)dlg.showModal();
 try{
  const tm=await mlEnsureTeam(mid);
  if(!tm||!dlg.open)return;
  const titleEl=dlg.querySelector('#mlMgrTitle');
  if(titleEl)titleEl.textContent=tm.manager||tm.team||'Manager Profile';
  const usedHtml=(tm.used_chips||[]).filter(c=>c.gw<=gw).map(c=>mlChipBadgeHtml(c.code,tm.id,c.gw)).join(' ');
  const histTxt=tm.seasons!=null?('<button type="button" class="ml-link-btn" onclick="mlOpenHistoryModal('+tm.id+')">'+tm.seasons+' Seasons</button>'+(tm.last3_avg!=null?' <span>(Last 3 Avg.: '+mlFmtNum(tm.last3_avg)+')</span>':'')):'—';
  const trVal=tm.chip&&tm.chip.startsWith('WC')?('Wildcard '+(tm.chip==='WC2'?'2':'1')):tm.chip&&tm.chip.startsWith('FH')?'Free Hit':(tm.transfers_count>0?(tm.transfers_count+' ('+(tm.hits?'-'+tm.hits:'0')+')'):('0 (Saved: '+(tm.saved_ft??'—')+')'));
  const valTxt=tm.value_m!=null?(tm.value_m.toFixed(1)+'m ('+(tm.squad_value_m!=null?tm.squad_value_m.toFixed(1):'—')+'m + '+(tm.bank_m!=null?tm.bank_m.toFixed(1):'0.0')+'m bank)'):'—';
  const gwRank=tm.gw_rank?(' <span>(GW: '+mlFmtNum(tm.gw_rank)+')</span>'):'';
  const showInlineTr=tm.transfers_count>0||(tm.chip&&(tm.chip.startsWith('WC')||tm.chip.startsWith('FH')));
  const bodyEl=dlg.querySelector('#mlMgrBody');
  bodyEl.innerHTML='<div class="ml-dlg-meta">'+
   '<span class="ml-mk">Name</span><span class="ml-mv">'+esc(tm.manager||'—')+'</span>'+
   '<span class="ml-mk">FPL History</span><span class="ml-mv">'+histTxt+'</span>'+
   '<span class="ml-mk">Total Points</span><span class="ml-mv">'+mlFmtNum(tm.total_points)+'</span>'+
   '<span class="ml-mk">GW Points</span><span class="ml-mv">'+mlFmtNum(tm.gw_net)+' <span>(Expected Final Points: '+mlFmtNum(tm.expected_final_points)+')</span></span>'+
   '<span class="ml-mk">Transfers</span><span class="ml-mv"><button type="button" class="ml-link-btn is-bold" onclick="mlOpenTransfersModal('+tm.id+')">'+esc(trVal)+'</button></span>'+
  '</div><div id="mlMgrTrSlot">'+(showInlineTr?mlTransfersBoxHtml(null,tm,false):'')+'</div><div class="ml-dlg-meta">'+
   '<span class="ml-mk">Live Rank</span><span class="ml-mv"><button type="button" class="ml-link-btn" onclick="mlOpenRankHistoryModal('+tm.id+')">'+mlFmtNum(tm.live_rank)+'</button>'+gwRank+'</span>'+
   '<span class="ml-mk">Chip</span><span class="ml-mv">'+(tm.chip?(mlChipBadgeHtml(tm.chip,tm.id,gw)+' '):'None ')+(usedHtml?'<span>(Used: '+usedHtml+')</span>':'')+'</span>'+
   '<span class="ml-mk">Team Value</span><span class="ml-mv">'+valTxt+'</span>'+
  '</div><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
  if(showInlineTr){
   const trData=await mlFetchTransfersData(mid,gw).catch(()=>null);
   const slot=dlg.querySelector('#mlMgrTrSlot');
   if(slot&&dlg.open)slot.innerHTML=mlTransfersBoxHtml(trData,tm,false);
  }
 }catch(e){
  const bodyEl=dlg.querySelector('#mlMgrBody');
  if(bodyEl&&dlg.open)bodyEl.innerHTML='<p style="padding:10px 0">'+(e.message||'Manager profile unavailable')+'</p><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }
}
async function mlOpenPlayersLeftModal(mid){
 const dlg=mlEnsureDlg('mlLeftDlg');
 dlg.innerHTML=mlDlgHeadHtml('Players Left to Play','mlLeftTitle')+'<div class="ml-dlg-body" id="mlLeftBody"><div style="padding:12px 0;text-align:center">Loading remaining players…</div></div>';
 if(!dlg.open)dlg.showModal();
 try{
  const tm=await mlEnsureTeam(mid);
  if(!tm||!dlg.open)return;
  const denom=mlPlayersLeftDenom(tm.chip);
  const rem=(tm.players||[]).filter(p=>Number(p.mult||0)>0&&p.live_state==='pending');
  const titleEl=dlg.querySelector('#mlLeftTitle');
  if(titleEl)titleEl.textContent=(tm.manager||tm.team)+' · Left ('+rem.length+'/'+denom+')';
  const bodyEl=dlg.querySelector('#mlLeftBody');
  if(!rem.length){
   bodyEl.innerHTML='<p style="padding:10px 0;text-align:center">All active players have started or finished this gameweek.</p><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
   return;
  }
  const cards=rem.map(p=>{
   const purls=p.photo_urls||[],burls=p.badge_urls||[];
   const photo=purls[0]||burls[0]||'';
   const pfb=[...purls.slice(1),...burls].join('|');
   const oppBadges=p.opp_badge_urls||[];
   const oppLogo=oppBadges[0]?'<img class="ml-left-crest" src="'+esc(oppBadges[0])+'" data-fb="'+esc(oppBadges.slice(1).join('|'))+'" onerror="mlImgErr(this)" alt="">':'';
   const fxList=(p.fixtures_detail&&p.fixtures_detail.length)?p.fixtures_detail:[{opp:p.opp_short||'TBD',home:p.opp_home}];
   const fxLabel=fxList.map(fx=>esc(fx.opp||'TBD')+(fx.home==null?'':'['+(fx.home?'H':'A')+']')).join(' + ');
   const arm=p.armband?' ('+esc(p.armband)+')':'';
   return '<div class="ml-left-card is-clickable" onclick="mlOpenPlayerBreakdown('+Number(p.id)+','+Number(mid)+')" title="View point breakdown">'+
    '<div class="ml-left-player">'+(photo?'<img class="ml-left-photo" src="'+esc(photo)+'" data-fb="'+esc(pfb)+'" onerror="mlImgErr(this)" alt="'+esc(p.name)+'">':'')+'<div class="ml-left-pinfo"><span class="ml-left-pname" title="'+esc(p.name)+'">'+esc(p.name)+arm+'</span><span class="ml-left-ko">'+esc(p.status||p.kickoff||'Scheduled')+'</span></div></div>'+
    '<span class="ml-left-vs">vs</span>'+
    '<div class="ml-left-opp">'+oppLogo+'<span class="ml-left-fx vortex-fdr '+mlFdrClass(p.fdr)+'">'+fxLabel+'</span></div>'+
   '</div>';
  }).join('');
  bodyEl.innerHTML='<div class="ml-left-grid">'+cards+'</div><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }catch(e){
  const bodyEl=dlg.querySelector('#mlLeftBody');
  if(bodyEl&&dlg.open)bodyEl.innerHTML='<p style="padding:10px 0">'+(e.message||'Players unavailable')+'</p><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }
}
async function mlOpenPlayersPlayedModal(mid){
 const dlg=mlEnsureDlg('mlPlayedDlg');
 dlg.innerHTML=mlDlgHeadHtml('Players Played','mlPlayedTitle')+'<div class="ml-dlg-body" id="mlPlayedBody"><div style="padding:12px 0;text-align:center">Loading played players…</div></div>';
 if(!dlg.open)dlg.showModal();
 try{
  const tm=await mlEnsureTeam(mid);
  if(!tm||!dlg.open)return;
  const denom=mlPlayersLeftDenom(tm.chip);
  const played=(tm.players||[]).filter(p=>Number(p.mult||0)>0&&p.live_state!=='pending');
  const titleEl=dlg.querySelector('#mlPlayedTitle');
  if(titleEl)titleEl.textContent=(tm.manager||tm.team)+' · Played ('+played.length+'/'+denom+')';
  const bodyEl=dlg.querySelector('#mlPlayedBody');
  if(!played.length){
   bodyEl.innerHTML='<p style="padding:10px 0;text-align:center">No active players have started or finished yet this gameweek.</p><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
   return;
  }
  const cards=played.map(p=>{
   const purls=p.photo_urls||[],burls=p.badge_urls||[];
   const photo=purls[0]||burls[0]||'';
   const pfb=[...purls.slice(1),...burls].join('|');
   const oppBadges=p.opp_badge_urls||[];
   const oppLogo=oppBadges[0]?'<img class="ml-left-crest" src="'+esc(oppBadges[0])+'" data-fb="'+esc(oppBadges.slice(1).join('|'))+'" onerror="mlImgErr(this)" alt="">':'';
   const fxList=(p.fixtures_detail&&p.fixtures_detail.length)?p.fixtures_detail:[{opp:p.opp_short||'TBD',home:p.opp_home}];
   const fxLabel=fxList.map(fx=>esc(fx.opp||'TBD')+(fx.home==null?'':'['+(fx.home?'H':'A')+']')).join(' + ');
   const arm=p.armband?' ('+esc(p.armband)+')':'';
   const ptsNum=p.contribution!=null?p.contribution:p.pts;
   return '<div class="ml-left-card is-clickable" onclick="mlOpenPlayerBreakdown('+Number(p.id)+','+Number(mid)+')" title="View point breakdown">'+
    '<div class="ml-left-player">'+(photo?'<img class="ml-left-photo" src="'+esc(photo)+'" data-fb="'+esc(pfb)+'" onerror="mlImgErr(this)" alt="'+esc(p.name)+'">':'')+'<div class="ml-left-pinfo"><span class="ml-left-pname" title="'+esc(p.name)+'">'+esc(p.name)+arm+'</span><span class="ml-left-ko">'+esc(p.status||'FT')+' · '+mlFmtNum(ptsNum)+' pts</span></div></div>'+
    '<span class="ml-left-vs">vs</span>'+
    '<div class="ml-left-opp">'+oppLogo+'<span class="ml-left-fx vortex-fdr '+mlFdrClass(p.fdr)+'">'+fxLabel+'</span></div>'+
   '</div>';
  }).join('');
  bodyEl.innerHTML='<div class="ml-left-grid">'+cards+'</div><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }catch(e){
  const bodyEl=dlg.querySelector('#mlPlayedBody');
  if(bodyEl&&dlg.open)bodyEl.innerHTML='<p style="padding:10px 0">'+(e.message||'Players unavailable')+'</p><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }
}
async function mlOpenPlayersInPlayModal(mid){
 const dlg=mlEnsureDlg('mlInPlayDlg');
 dlg.innerHTML=mlDlgHeadHtml('Players In Play','mlInPlayTitle')+'<div class="ml-dlg-body" id="mlInPlayBody"><div style="padding:12px 0;text-align:center">Loading live players…</div></div>';
 if(!dlg.open)dlg.showModal();
 try{
  const tm=await mlEnsureTeam(mid);
  if(!tm||!dlg.open)return;
  const denom=mlPlayersLeftDenom(tm.chip);
  const live=(tm.players||[]).filter(p=>Number(p.mult||0)>0&&p.live_state==='playing');
  const titleEl=dlg.querySelector('#mlInPlayTitle');
  if(titleEl)titleEl.textContent=(tm.manager||tm.team)+' · In Play ('+live.length+'/'+denom+')';
  const bodyEl=dlg.querySelector('#mlInPlayBody');
  if(!live.length){
   bodyEl.innerHTML='<p style="padding:10px 0;text-align:center">No active players are currently in play.</p><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
   return;
  }
  const cards=live.map(p=>{
   const purls=p.photo_urls||[],burls=p.badge_urls||[];
   const photo=purls[0]||burls[0]||'';
   const pfb=[...purls.slice(1),...burls].join('|');
   const oppBadges=p.opp_badge_urls||[];
   const oppLogo=oppBadges[0]?'<img class="ml-left-crest" src="'+esc(oppBadges[0])+'" data-fb="'+esc(oppBadges.slice(1).join('|'))+'" onerror="mlImgErr(this)" alt="">':'';
   const fxList=(p.fixtures_detail&&p.fixtures_detail.length)?p.fixtures_detail:[{opp:p.opp_short||'TBD',home:p.opp_home}];
   const fxLabel=fxList.map(fx=>esc(fx.opp||'TBD')+(fx.home==null?'':'['+(fx.home?'H':'A')+']')).join(' + ');
   const arm=p.armband?' ('+esc(p.armband)+')':'';
   const ptsNum=p.contribution!=null?p.contribution:p.pts;
   return '<div class="ml-left-card is-clickable" onclick="mlOpenPlayerBreakdown('+Number(p.id)+','+Number(mid)+')" title="View point breakdown">'+
    '<div class="ml-left-player">'+(photo?'<img class="ml-left-photo" src="'+esc(photo)+'" data-fb="'+esc(pfb)+'" onerror="mlImgErr(this)" alt="'+esc(p.name)+'">':'')+'<div class="ml-left-pinfo"><span class="ml-left-pname" title="'+esc(p.name)+'">'+esc(p.name)+arm+'</span><span class="ml-left-ko">'+esc(p.status||'Live')+' · '+mlFmtNum(ptsNum)+' pts</span></div></div>'+
    '<span class="ml-left-vs">vs</span>'+
    '<div class="ml-left-opp">'+oppLogo+'<span class="ml-left-fx vortex-fdr '+mlFdrClass(p.fdr)+'">'+fxLabel+'</span></div>'+
   '</div>';
  }).join('');
  bodyEl.innerHTML='<div class="ml-left-grid">'+cards+'</div><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }catch(e){
  const bodyEl=dlg.querySelector('#mlInPlayBody');
  if(bodyEl&&dlg.open)bodyEl.innerHTML='<p style="padding:10px 0">'+(e.message||'Players unavailable')+'</p><button type="button" class="ml-dlg-ok" onclick="this.closest(\'dialog\').close()">Ok</button>';
 }
}
function mlSortStandings(key){
 if(ML.stSortKey===key){
  ML.stSortDir=ML.stSortDir==='desc'?'asc':'desc';
 }else{
  ML.stSortKey=key;
  ML.stSortDir=key==='team'?'asc':'desc';
 }
 mlDraw();
}
function mlRowMonthScore(r,ws){
 const phases=ws?.phases||{};
 const all=phases.items||[];
 const months=all.filter(p=>p.key!=='start_to_date');
 const list=months.length?months:all;
 const defKey=(phases.active?.key&&list.some(p=>p.key===phases.active.key))?phases.active.key:((phases.default_key&&list.some(p=>p.key===phases.default_key))?phases.default_key:(list[0]?.key||'start_to_date'));
 const selKey=(ML.selectedMonth&&list.some(p=>p.key===ML.selectedMonth))?ML.selectedMonth:defKey;
 const activePhase=all.find(p=>p.key===selKey)||phases.active||null;
 const rTm=ws?.teams?.[String(r?.id)]||null;
 if(activePhase&&rTm&&Array.isArray(rTm.history)&&rTm.history.length){
  const exact=mlExactPhaseScore(rTm,activePhase);
  if(exact!=null)return exact;
 }
 if(selKey===defKey||selKey===phases.default_key){
  return r?.month_total??rTm?.month_total??null;
 }
 return null;
}
function mlSortedStandings(rows){
 const key=ML.stSortKey;
 if(!key)return rows;
 const dir=ML.stSortDir==='asc'?1:-1;
 const valOf=r=>{
  if(key==='rank')return r.rank!=null?Number(r.rank):null;
  if(key==='team')return String(r.team||'').toLowerCase();
  if(key==='in_play')return r.in_play!=null?Number(r.in_play):null;
  if(key==='to_start')return r.to_start!=null?Number(r.to_start):null;
  if(key==='gw'){
   const g=r.gw_net??r.event_total;
   return g!=null?Number(g):null;
  }
  if(key==='month')return mlRowMonthScore(r,ML.ws);
  if(key==='total')return r.total!=null?Number(r.total):null;
  return null;
 };
 return [...rows].sort((a,b)=>{
  const va=valOf(a),vb=valOf(b);
  if(va==null&&vb==null)return 0;
  if(va==null)return 1;
  if(vb==null)return -1;
  if(typeof va==='string')return dir*va.localeCompare(vb);
  if(va===vb)return (Number(a.rank||0)-Number(b.rank||0));
  return dir*(va-vb);
 });
}
function mlTeamMetaHtml(tm){
 if(!tm)return '<div class="ml-empty-opp">Unavailable.</div>';
 const usedHtml=(tm.used_chips||[]).filter(c=>c.gw<=Number(ML.ws?.gw||38)).map(c=>'<span class="ml-chip-tag" data-c="'+esc(c.code)+'">'+esc(c.code)+'</span>').join('');
 const safe=tm.safety_score;
 const marg=tm.safety_margin;
 const safeCls=(marg!=null&&marg>=0)?' is-pos':'';
 const histTxt=tm.seasons!=null?('<button type="button" class="ml-link-btn" onclick="mlOpenHistoryModal('+tm.id+')">'+tm.seasons+' Seasons</button>'+(tm.last3_avg!=null?' <span class="ml-meta-sub">(Last 3 Avg.: '+mlFmtNum(tm.last3_avg)+')</span>':'')):'—';
 const trDisplay=tm.chip&&tm.chip.startsWith('WC')?('Wildcard '+(tm.chip==='WC2'?'2':'1')):tm.chip&&tm.chip.startsWith('FH')?'Free Hit':(tm.transfers_count>0?(tm.transfers_count+' ('+(tm.hits?'-'+tm.hits:'0')+')'):('0 (Saved: '+(tm.saved_ft??'—')+')'+(tm.hits?(' (-'+tm.hits+')'):'')));
 const valTxt=tm.value_m!=null?(tm.value_m.toFixed(1)+'m ('+(tm.squad_value_m!=null?tm.squad_value_m.toFixed(1):'—')+'m + '+(tm.bank_m!=null?tm.bank_m.toFixed(1):'0.0')+'m bank)'):'—';
 const gwRank=tm.gw_rank?(' <span class="ml-meta-sub">(GW: '+mlFmtNum(tm.gw_rank)+')</span>'):'';
 const denom=mlPlayersLeftDenom(tm.chip);
 const toStartN=Number(tm.to_start??0);
 return '<div class="ml-summary"><div class="ml-meta-grid">'+
  '<span class="ml-meta-k">Name</span><span class="ml-meta-v"><button type="button" class="ml-mgr-name-btn" onclick="mlOpenManagerPopup('+tm.id+')" title="'+esc(tm.manager||'—')+'">'+esc(tm.manager||'—')+'</button></span>'+
  '<span class="ml-meta-k">FPL History</span><span class="ml-meta-v">'+histTxt+'</span>'+
  '<span class="ml-meta-k">Total Points</span><span class="ml-meta-v">'+mlFmtNum(tm.total_points)+'</span>'+
  '<span class="ml-meta-k">GW Points</span><span class="ml-meta-v">'+mlFmtNum(tm.gw_net)+' <span class="ml-meta-sub">(Expected Final Points: '+mlFmtNum(tm.expected_final_points)+')</span></span>'+
  '<span class="ml-meta-k">Transfers</span><span class="ml-meta-v"><button type="button" class="ml-link-btn is-bold" onclick="mlOpenTransfersModal('+tm.id+')">'+esc(trDisplay)+'</button></span>'+
  '<span class="ml-meta-k">Live Rank</span><span class="ml-meta-v"><button type="button" class="ml-link-btn" onclick="mlOpenRankHistoryModal('+tm.id+')">'+mlFmtNum(tm.live_rank)+'</button>'+gwRank+'</span>'+
  '<span class="ml-meta-k">Chip</span><span class="ml-meta-v">'+(tm.chip?'<span class="ml-chip-tag" data-c="'+esc(tm.chip)+'">'+esc(tm.chip)+'</span> ':'None ')+(usedHtml?'<span class="ml-used-chips">(Used: '+usedHtml+')</span>':'')+'</span>'+
  '<span class="ml-meta-k">Team Value</span><span class="ml-meta-v"><span class="ml-meta-sub" style="color:inherit">'+valTxt+'</span></span>'+
 '</div><div class="ml-kpi-stack"><div class="ml-kpi-net"><small>GW Net</small><b>'+mlFmtNum(tm.gw_net)+'</b></div><div class="ml-kpi-safe'+safeCls+'"><small>Safety</small><b>'+(safe!=null?safe+' ('+mlSigned(marg)+')':'—')+'</b></div><button type="button" class="ml-kpi-left" onclick="mlOpenPlayersLeftModal('+tm.id+')" title="View players still to play"><small>Left</small><b>'+toStartN+'/'+denom+'</b></button></div></div>';
}
function mlFxShort(p){
 const d=p?.fixtures_detail;
 if(d&&d.length)return d.map(fx=>'vs '+esc(fx.opp||'TBD')).join('+');
 const s=p?.opp_short;
 if(s&&s!=='BGW')return 'vs '+esc(s);
 const raw=String(p?.opp||'').trim();
 if(!raw||raw==='BGW'||raw==='—')return esc(raw||'—');
 return 'vs '+esc(raw.replace(/\s*\([HA]\)\s*/g,''));
}
const ML_BD_STATS={
 1:[['goals_scored','Goals',v=>'- '+v],['assists','Assists',v=>'- '+v],['clean_sheets','Clean sheet',v=>'- '+v],['saves','Saves',v=>'- '+v],['penalties_saved','Penalties saved',v=>'- '+v],['goals_conceded','Goals conceded',v=>'- '+v],['penalties_missed','Missed Penalty',v=>'- '+v],['own_goals','Own goals',v=>'- '+v],['yellow_cards','Yellow cards',v=>'- '+v],['red_cards','Red cards',v=>'- '+v],['minutes','Played',v=>'- '+v+'min']],
 2:[['goals_scored','Goals',v=>'- '+v],['assists','Assists',v=>'- '+v],['clean_sheets','Clean sheet',v=>'- '+v],['goals_conceded','Goals conceded',v=>'- '+v],['defensive_contribution','Defensive contribution',v=>'- '+v],['penalties_missed','Missed Penalty',v=>'- '+v],['own_goals','Own goals',v=>'- '+v],['yellow_cards','Yellow cards',v=>'- '+v],['red_cards','Red cards',v=>'- '+v],['minutes','Played',v=>'- '+v+'min']],
 3:[['goals_scored','Goals',v=>'- '+v],['assists','Assists',v=>'- '+v],['clean_sheets','Clean sheet',v=>'- '+v],['defensive_contribution','Defensive contribution',v=>'- '+v],['penalties_missed','Missed Penalty',v=>'- '+v],['own_goals','Own goals',v=>'- '+v],['yellow_cards','Yellow cards',v=>'- '+v],['red_cards','Red cards',v=>'- '+v],['minutes','Played',v=>'- '+v+'min']],
 4:[['goals_scored','Goals',v=>'- '+v],['assists','Assists',v=>'- '+v],['defensive_contribution','Defensive contribution',v=>'- '+v],['penalties_missed','Missed Penalty',v=>'- '+v],['own_goals','Own goals',v=>'- '+v],['yellow_cards','Yellow cards',v=>'- '+v],['red_cards','Red cards',v=>'- '+v],['minutes','Played',v=>'- '+v+'min']]
};
function mlFindPlayerRecord(pid,teamMid){
 const numId=Number(pid);if(!numId)return null;
 const teams=ML.ws?.teams||{};
 if(teamMid!=null&&teams[String(teamMid)]){
  const hit=(teams[String(teamMid)].players||[]).find(x=>Number(x.id)===numId);
  if(hit)return hit;
 }
 const myHit=(ML.ws?.my_team?.players||[]).find(x=>Number(x.id)===numId);
 if(myHit)return myHit;
 for(const tm of Object.values(teams)){
  const p=(tm?.players||[]).find(x=>Number(x.id)===numId);
  if(p)return p;
 }
 const imp=(ML.ws?.my_team?.other_important||[]).find(x=>Number(x.id)===numId);
 if(imp)return imp;
 for(const tm of Object.values(teams)){
  const p=(tm?.other_important||[]).find(x=>Number(x.id)===numId);
  if(p)return p;
 }
 const sg=(ML.ws?.transfer_suggestions||[]).find(x=>Number(x.id)===numId);
 if(sg)return sg;
 const ev=(ML.ws?.my_feed?.events||[]).find(x=>Number(x.id)===numId);
 if(ev)return {id:numId,name:ev.player,team_short:ev.team_short||ev.club,team_code:ev.team_code,element_type:ev.element_type,price_tenths:ev.price_tenths,owned_overall_pct:ev.owned_overall_pct,starts_effective_pct:ev.starts_effective_pct,starts_league_pct:ev.starts_league_pct,owned_league_pct:ev.owned_league_pct,breakdown:ev.breakdown,pts:ev.pts};
 return null;
}
function mlClientBreakdown(pid,p){
 const st=window.state;
 const liveEl=st?.liveMap?.[Number(pid)];
 if(!liveEl||!Array.isArray(liveEl.explain))return [];
 const fxById=st.liveFixtures||{};
 const et=Number(p?.element_type||3);
 const spec=ML_BD_STATS[et]||ML_BD_STATS[3];
 const tid=Number(p?.team_id||0);
 const blocks=[];
 for(const ex of liveEl.explain){
  const fid=String(ex?.fixture||'');
  const fx=fxById[fid]||null;
  let title='GW '+(ML.ws?.gw||st.gw||''),fullTitle=title,stLbl='',started=false;
  if(fx){
   const isH=tid?Number(fx.team_h)===tid:false;
   const opp=isH?(fx.team_a_short||'?'):(fx.team_h_short||'?');
   const oppFull=isH?(fx.team_a_name||fx.team_a_short||'?'):(fx.team_h_name||fx.team_h_short||'?');
   const mSc=isH?fx.team_h_score:fx.team_a_score;
   const oSc=isH?fx.team_a_score:fx.team_h_score;
   started=Boolean(fx.started||fx.finished||fx.finished_provisional);
   const scTxt=(started&&mSc!=null&&oSc!=null)?(' '+mSc+'-'+oSc):'';
   title=tid?(opp+'['+(isH?'H':'A')+']'+scTxt):(fx.team_h_short+' vs '+fx.team_a_short+scTxt);
   fullTitle=tid?(oppFull+' ('+(isH?'H':'A')+')'):((fx.team_h_name||fx.team_h_short||'?')+' vs '+(fx.team_a_name||fx.team_a_short||'?'));
   stLbl=(fx.finished||fx.finished_provisional)?'FT':(fx.started?(fx.minutes!=null?'LIVE '+fx.minutes+"'":'LIVE'):'');
  }else if(p?.opp_full&&p.opp_full!=='—'){
   fullTitle=p.opp_full;
  }
  const map=new Map();
  for(const r of (ex?.stats||[])){if(r?.identifier)map.set(r.identifier,r)}
  const rows=[];let tot=0;
  for(const [id,lbl,fmt] of spec){
   const it=map.get(id),pts=Number(it?.points||0);
   if(pts!==0){rows.push({label:lbl,detail:fmt(Number(it?.value||0)),pts});tot+=pts}
  }
  const detailRows=[];
  const glIt=map.get('goals_scored');
  const glVal=Number(glIt?.value||0),glPts=Number(glIt?.points||0);
  if(glPts!==0||glVal>0)detailRows.push({label:glVal+' goal'+(glVal===1?'':'s'),pts:glPts});
  const asIt=map.get('assists');
  const asVal=Number(asIt?.value||0),asPts=Number(asIt?.points||0);
  if(asPts!==0||asVal>0)detailRows.push({label:asVal+' assist'+(asVal===1?'':'s'),pts:asPts});
  const minIt=map.get('minutes');
  const minVal=Number(minIt?.value||0),minPts=Number(minIt?.points||0);
  const dcIt=map.get('defensive_contribution');
  const dcVal=Number(dcIt?.value||0),dcPts=Number(dcIt?.points||0);
  if(et>=2&&(dcPts!==0||dcVal>0||minVal>0)){
   detailRows.push({label:dcVal+' def. contribution'+(dcVal===1?'':'s'),pts:dcPts});
  }
  const csIt=map.get('clean_sheets');
  if(et<=3&&Number(csIt?.points||0)!==0)detailRows.push({label:'Clean sheet',pts:Number(csIt?.points||0)});
  const svIt=map.get('saves');
  if(et===1&&Number(svIt?.points||0)!==0){const svV=Number(svIt?.value||0);detailRows.push({label:svV+' save'+(svV===1?'':'s'),pts:Number(svIt?.points||0)})}
  const psIt=map.get('penalties_saved');
  if(et===1&&Number(psIt?.points||0)!==0){const psV=Number(psIt?.value||0);detailRows.push({label:psV>1?(psV+' pen. saved'):'Penalty saved',pts:Number(psIt?.points||0)})}
  const gcIt=map.get('goals_conceded');
  if(et<=2&&Number(gcIt?.points||0)!==0){const gcV=Number(gcIt?.value||0);detailRows.push({label:gcV+' goal'+(gcV===1?'':'s')+' conceded',pts:Number(gcIt?.points||0)})}
  const pmIt=map.get('penalties_missed');
  if(Number(pmIt?.points||0)!==0){const pmV=Number(pmIt?.value||0);detailRows.push({label:pmV>1?(pmV+' pen. missed'):'Missed penalty',pts:Number(pmIt?.points||0)})}
  const ogIt=map.get('own_goals');
  if(Number(ogIt?.points||0)!==0){const ogV=Number(ogIt?.value||0);detailRows.push({label:ogV+' own goal'+(ogV===1?'':'s'),pts:Number(ogIt?.points||0)})}
  const ycIt=map.get('yellow_cards');
  if(Number(ycIt?.points||0)!==0){const ycV=Number(ycIt?.value||0);detailRows.push({label:ycV+' yellow card'+(ycV===1?'':'s'),pts:Number(ycIt?.points||0)})}
  const rcIt=map.get('red_cards');
  if(Number(rcIt?.points||0)!==0){const rcV=Number(rcIt?.value||0);detailRows.push({label:rcV+' red card'+(rcV===1?'':'s'),pts:Number(rcIt?.points||0)})}
  if(minPts!==0||minVal>0)detailRows.push({label:'Played '+minVal+' min',pts:minPts});
  const apiB=Number(map.get('bonus')?.points||0);
  const provB=Number(fx?.prov_bonus?.[String(pid)]||0);
  const added=Boolean(fx?.bonus_added||st.liveDataChecked);
  const effB=added?apiB:(apiB||provB);
  const bps=Number(fx?.bps?.[String(pid)]??liveEl?.stats?.bps??0);
  if(effB!==0){
   rows.push({label:'Bonus',detail:'- '+bps+'(bps)'+(added?'':' prov'),pts:effB});
   tot+=effB;
  }
  if(effB!==0||bps>0||started){
   detailRows.push({label:'Bonus ('+bps+' bps)',pts:effB});
  }
  blocks.push({title,full_title:fullTitle,state:stLbl,rows,detail_rows:detailRows,total:tot,started:started||rows.length>0});
 }
 return blocks;
}
async function mlOpenPlayerBreakdown(pid,teamMid=null){
 const numId=Number(pid);if(!numId)return;
 let p=mlFindPlayerRecord(numId,teamMid);
 if(!p&&teamMid!=null){
  try{
   await mlEnsureTeam(teamMid);
   p=mlFindPlayerRecord(numId,teamMid);
  }catch(_){}
 }
 p=p||{id:numId,name:'Player'};
 const mult=teamMid!=null?Number(p.mult||0):0;
 const blocks=(Array.isArray(p.breakdown)&&p.breakdown.length)?p.breakdown:mlClientBreakdown(numId,p);
 const sumTotal=blocks.length?blocks.reduce((a,b)=>a+(Number(b.total)||0),0):(Number(p.pts)||0);
 const isMob=typeof window!=='undefined'&&window.matchMedia&&window.matchMedia('(max-width: 780px)').matches;
 const isMlRd=Boolean(window.VX_MINILEAGUE_REDESIGN);
 const dlg=mlEnsureDlg('mlPlayerPtsDlg');
 if(isMlRd||isMob){
  const POS_FULL={1:'Goalkeeper',2:'Defender',3:'Midfielder',4:'Forward'};
  const posLbl=POS_FULL[Number(p.element_type||p.type||0)]||'';
  const clubShort=p.team_short||'';
  const armSuffix=(p.armband==='C'||p.armband==='V')?(' ('+p.armband+')'):'';
  const headTitle=(p.name||'Player')+(clubShort?(' ('+clubShort+')'):'')+(posLbl?(' ('+posLbl+')'):'')+armSuffix;
  const leftHtml=blocks.length?blocks.map(b=>{
   const fxTitle=b.full_title||p.opp_full||b.title||(p.opp&&p.opp!=='—'?p.opp:'Fixture');
   const stTag=b.state?'<small>'+esc(b.state)+'</small>':'';
   const dRows=(Array.isArray(b.detail_rows)&&b.detail_rows.length)?b.detail_rows:(b.rows||[]).map(r=>({label:(r.label+(r.detail?' '+r.detail:'')),pts:r.pts}));
   const rHtml=dRows.length?dRows.map(r=>{
    const pv=Number(r.pts)||0;
    const vc=pv>0?' is-pos':pv<0?' is-neg':'';
    const lbl=String(r.label||'').replace(/:+$/,'');
    return '<div class="ml-p2-row"><span class="ml-p2-k">'+esc(lbl)+':</span><span class="ml-p2-v'+vc+'">'+pv+'</span></div>';
   }).join(''):'<div class="ml-p2-empty">'+(b.started?'No points scored yet.':'Fixture has not started.')+'</div>';
   return '<div class="ml-p2-block"><div class="ml-p2-fx"><span>'+esc(fxTitle)+'</span>'+stTag+'</div><div class="ml-p2-sep"></div>'+rHtml+'</div>';
  }).join(''):'<div class="ml-p2-block"><div class="ml-p2-fx"><span>'+esc((p.opp_full&&p.opp_full!=='—'?p.opp_full:null)||(p.opp&&p.opp!=='—'?p.opp:null)||'Fixture')+'</span></div><div class="ml-p2-sep"></div><div class="ml-p2-empty">No live points breakdown yet.</div></div>';
  const pctStr=v=>(v!=null&&Number.isFinite(Number(v)))?(Number(v).toFixed(1)+'%'):'—';
  const priceStr=(p.price_tenths!=null&&Number(p.price_tenths)>0)?((Number(p.price_tenths)/10).toFixed(1)+'M'):(p.price_m!=null?(Number(p.price_m).toFixed(1)+'M'):'—');
  const rightHtml=[
   ['Starts league:',pctStr(p.starts_league_pct)],
   ['Starts effective:',pctStr(p.starts_effective_pct)],
   ['Owned league:',pctStr(p.owned_league_pct)],
   ['Owned overall:',pctStr(p.owned_overall_pct)],
   ['Price:',priceStr]
  ].map(([k,v])=>'<div class="ml-p2-row"><span class="ml-p2-k">'+k+'</span><span class="ml-p2-v">'+esc(v)+'</span></div>').join('');
  const multRow=(mult>1)?'<div class="ml-p2-mult"><span>'+(mult===3?'Triple Captain (×3):':'Captain (×2):')+'</span><b>'+mlFmtNum(sumTotal*mult)+'</b></div>':'';
  dlg.className='ml-dialog ml-ppts-dlg is-mob-2box'+(isMlRd?' is-mlrd-p2':'');
  dlg.innerHTML='<div class="ml-p2-head"><div class="ml-p2-ident"><span class="ml-p2-kit">'+mlKitHtml(p)+'</span><span class="ml-p2-title">'+esc(headTitle)+'</span></div><button type="button" class="ml-p2-close" aria-label="Close" onclick="this.closest(\'dialog\').close()">×</button></div>'+
   '<div class="ml-p2-grid">'+
    '<div class="ml-p2-box is-left">'+leftHtml+'<div class="ml-p2-sep"></div><div class="ml-p2-total"><span>Total Points:</span><b>'+mlFmtNum(sumTotal)+'</b></div>'+multRow+'</div>'+
    '<div class="ml-p2-box is-right">'+rightHtml+'</div>'+
   '</div>';
  if(!dlg.open)dlg.showModal();
  return;
 }
 const armLbl=p.armband==='C'?' · C':p.armband==='V'?' · V':'';
 const subParts=[];
 if(p.team_short)subParts.push(p.team_short);
 if(ML.ws?.gw)subParts.push('GW '+ML.ws.gw);
 if(p.opp&&p.opp!=='—')subParts.push(p.opp);
 const rowsHtml=blocks.length?blocks.map(b=>{
  const head='<div class="ml-ppts-fx"><span>'+esc(b.title||'Match')+'</span>'+(b.state?'<small>'+esc(b.state)+'</small>':'')+'</div>';
  const body=(b.rows&&b.rows.length)?b.rows.map(r=>{
   const pv=Number(r.pts)||0;
   const pc=pv>0?' is-pos':pv<0?' is-neg':'';
   return '<div class="ml-ppts-row"><span class="ml-ppts-lbl">'+esc(r.label)+'<span class="ml-ppts-det"> '+esc(r.detail||'')+'</span></span><span class="ml-ppts-pts'+pc+'">'+(pv>0?'+':'')+pv+'</span></div>';
  }).join(''):'<div class="ml-ppts-empty">'+(b.started?'No points scored yet.':'Fixture has not started.')+'</div>';
  return '<div class="ml-ppts-block">'+head+body+'</div>';
 }).join(''):'<div class="ml-ppts-empty">No live points breakdown yet.</div>';
 const multHtml=(mult>1)?'<div class="ml-ppts-mult"><span>'+(mult===3?'Triple Captain (×3)':'Captain (×2)')+'</span><span>'+mlFmtNum(sumTotal*mult)+'</span></div>':'';
 dlg.className='ml-dialog ml-ppts-dlg';
 dlg.innerHTML='<div class="ml-ppts-head"><div class="ml-ppts-hinfo"><div class="ml-ppts-title">'+esc((p.name||'Player')+armLbl)+'</div>'+(subParts.length?'<div class="ml-ppts-sub">'+esc(subParts.join(' · '))+'</div>':'')+'</div><button type="button" class="ml-ppts-close" aria-label="Close" onclick="this.closest(\'dialog\').close()">×</button></div>'+
  '<div class="ml-ppts-body">'+rowsHtml+'<div class="ml-ppts-total"><span>Total</span><span>'+mlFmtNum(sumTotal)+'</span></div>'+multHtml+'</div>';
 if(!dlg.open)dlg.showModal();
}
function mlRosterTableHtml(players,compactAc=false,compactAt=false,tm=null){
 if(!players||!players.length)return '<div class="ml-empty-opp">Squad unavailable for this gameweek.</div>';
 const tmId=tm?.id!=null?Number(tm.id):null;
 const tmArg=tmId!=null?String(tmId):'null';
 let sumCounted=0;
 const rows=players.map(p=>{
  const mult=Number(p.mult||0);
  const counted=mult>0;
  const rawPts=Number(p.pts||0);
  const contrib=p.contribution!=null?Number(p.contribution):(rawPts*mult);
  if(counted)sumCounted+=contrib;
  const ptsCell=counted
   ?(mult>1?'<b title="'+mlFmtNum(rawPts)+' × '+mult+' = '+mlFmtNum(contrib)+' pts">'+mlFmtNum(contrib)+'</b>':mlFmtNum(contrib))
   :'<span class="ml-bench-pts" title="Bench (not counted)">('+mlFmtNum(rawPts)+')</span>';
  const arm=p.armband?'<span class="ml-arm-tag">'+esc(p.armband)+'</span>':'';
  const nameCls=p.imp_pct<0?'ml-pname ml-pname-btn is-threat':'ml-pname ml-pname-btn';
  const nameBtn='<button type="button" class="'+nameCls+'" title="'+esc(p.name)+' — click for point breakdown" onclick="event.stopPropagation();mlOpenPlayerBreakdown('+Number(p.id)+','+tmArg+')">'+esc(p.name)+'</button>';
  if(compactAc){
   const fxHtml='<span class="ml-ac-fx vortex-fdr '+mlFdrClass(p.fdr)+'" title="'+esc(p.opp||'—')+'">'+mlFxShort(p)+'</span>';
   return '<tr class="'+(counted?'':'is-bench')+'">'+
    '<td><div class="ml-pcell">'+mlBadgeHtml(p)+nameBtn+arm+fxHtml+'</div></td>'+
    '<td class="num">'+ptsCell+'</td>'+
    '<td>'+mlImpBar(p.imp_pct)+'</td>'+
   '</tr>';
  }
  const stHtml=p.live_state==='playing'?'<span class="ml-status-live">'+esc(p.status)+'</span>':p.status==='FT'?'<span class="ml-status-ft">FT</span>':esc(p.status||'—');
  return '<tr class="'+(counted?'':'is-bench')+'">'+
   '<td><div class="ml-pcell">'+mlBadgeHtml(p)+nameBtn+arm+'</div></td>'+
   '<td><span class="ml-opp-pill vortex-fdr '+mlFdrClass(p.fdr)+'" title="'+esc(p.opp||'—')+'">'+esc(p.opp||'—')+'</span></td>'+
   '<td>'+stHtml+'</td>'+
   '<td class="num">'+ptsCell+'</td>'+
   '<td>'+mlImpBar(p.imp_pct)+'</td>'+
  '</tr>';
 }).join('');
 const hits=Number(tm?.hits||0);
 const totalNet=tm?.gw_net!=null?Number(tm.gw_net):(sumCounted-hits);
 const spanLbl=compactAc?'<td>':'<td colspan="3">';
 const hitRow=hits>0?'<tr class="ml-tfoot-hit">'+spanLbl+'Hit</td><td class="num">-'+mlFmtNum(hits)+'</td><td></td></tr>':'';
 const tfoot='<tfoot>'+hitRow+'<tr class="ml-tfoot-tot">'+spanLbl+'Total</td><td class="num">'+mlFmtNum(totalNet)+'</td><td></td></tr></tfoot>';
 if(compactAc){
  const cg=compactAt?'<colgroup><col style="width:71%"><col style="width:10%"><col style="width:19%"></colgroup>':'<colgroup><col style="width:65%"><col style="width:12%"><col style="width:23%"></colgroup>';
  return '<div class="ml-tbl-wrap"><table class="ml-tbl ml-roster-tbl">'+cg+'<thead><tr><th>Player</th><th class="num">Pts</th><th>Imp</th></tr></thead><tbody>'+rows+'</tbody>'+tfoot+'</table></div>';
 }
 return '<div class="ml-tbl-wrap"><table class="ml-tbl ml-roster-tbl"><colgroup><col style="width:33%"><col style="width:19%"><col style="width:20%"><col style="width:9%"><col style="width:19%"></colgroup><thead><tr><th>Player</th><th>Opp</th><th>Status</th><th class="num">Pts</th><th>Imp</th></tr></thead><tbody>'+rows+'</tbody>'+tfoot+'</table></div>';
}
function mlPitchCardHtml(p,benchLabel='',teamMid=null){
 const arm=p.armband?'<span class="ml-pcard-arm'+(p.armband==='V'?' is-v':'')+'">'+esc(p.armband)+'</span>':'';
 const purls=p.photo_urls||[];
 const photo=purls[0]||'';
 const pfb=purls[1]||'';
 const burls=p.badge_urls||[];
 const badge=burls[0]||'';
 const bfb=burls[1]||'';
 const tShort=esc(p.team_short||'');
 const tCode=esc(p.team_code!=null?String(p.team_code):'');
 const bUrl=esc(badge||'');
 const clickAttr=' onclick="event.stopPropagation();mlOpenPlayerBreakdown('+Number(p.id)+','+(teamMid!=null?Number(teamMid):'null')+')"';
 if(window.VX_MINILEAGUE_FIX_XY){
  const avatar=photo||badge||'';
  const afb=[...purls.slice(1),...burls].filter(Boolean).join('|');
  const recvPts=(Number(p.mult||0)>0?p.contribution:p.pts)??0;
  const recvNum=Number(recvPts)||0;
  const ptsCls=recvNum>=6?' is-hi':recvNum>0?' is-pos':recvNum<0?' is-neg':'';
  const card='<div class="ml-pcard is-xy-circle is-clickable"'+clickAttr+' title="'+esc(p.name+' · '+p.opp+' · '+p.status+' · Imp '+mlSigned(p.imp_pct)+'%')+'">'+
   '<div class="ml-pcard-cwrap"><div class="ml-pcard-circle" data-team-short="'+tShort+'" data-team-code="'+tCode+'" data-badge-url="'+bUrl+'">'+(avatar?'<img class="ml-pcard-photo" src="'+esc(avatar)+'" data-fb="'+esc(afb)+'" onerror="mlImgErr(this)" alt="'+esc(p.name)+'">':'')+'</div>'+arm+'</div>'+
   '<div class="ml-pcard-name">'+esc(p.name)+'</div>'+
   '<div class="ml-pcard-val'+ptsCls+'">'+mlFmtNum(recvNum)+' pts</div>'+
  '</div>';
  return benchLabel?'<div class="ml-bench-slot"><small>'+esc(benchLabel)+'</small>'+card+'</div>':card;
 }
 const valShow=(p.live_state==='playing'||p.live_state==='played')?(p.contribution+' pts'):(p.xpts!=null?(p.xpts.toFixed(1)+' xP'):(p.pts+' pts'));
 const card='<div class="ml-pcard is-clickable"'+clickAttr+' title="'+esc(p.name+' · '+p.opp+' · '+p.status+' · Imp '+mlSigned(p.imp_pct)+'%')+'">'+
  '<div class="ml-pcard-top" data-team-short="'+tShort+'" data-team-code="'+tCode+'" data-badge-url="'+bUrl+'">'+(badge?'<img class="ml-pcard-badge" src="'+esc(badge)+'" data-fb="'+esc(bfb)+'" onerror="mlImgErr(this)" alt="">':'')+arm+(photo?'<img class="ml-pcard-photo" src="'+esc(photo)+'" data-fb="'+esc(pfb)+'" onerror="mlImgErr(this)" alt="'+esc(p.name)+'">':'')+'</div>'+
  '<div class="ml-pcard-name">'+esc(p.name)+'</div>'+
  '<div class="ml-pcard-val">'+esc(valShow)+'</div>'+
  '<div class="ml-pcard-fdr vortex-fdr '+mlFdrClass(p.fdr)+'">'+esc(p.opp||'—')+'</div>'+
  '<div class="ml-pcard-imp">'+esc(p.status)+' · '+mlSigned(p.imp_pct)+'%</div>'+
 '</div>';
 return benchLabel?'<div class="ml-bench-slot"><small>'+esc(benchLabel)+'</small>'+card+'</div>':card;
}
function mlPitchViewHtml(tm){
 const list=tm?.players||[];
 if(!list.length)return '<div class="ml-empty-opp">Squad pitch unavailable.</div>';
 const tmId=tm?.id!=null?Number(tm.id):null;
 const xi=list.filter(p=>p.is_starter),bench=list.filter(p=>!p.is_starter);
 const lines=[1,2,3,4].map(et=>'<div class="ml-pitch-row">'+xi.filter(p=>p.element_type===et).map(p=>mlPitchCardHtml(p,'',tmId)).join('')+'</div>').join('');
 const benchHtml=bench.map((p,i)=>mlPitchCardHtml(p,i===0?'GKP':String(i),tmId)).join('');
 return '<div class="ml-pitch"><div class="ml-pitch-lines">'+lines+'</div></div><div class="ml-pitch-bench">'+benchHtml+'</div>';
}
function mlXyAdviceHtml(ws){
 const adv=ws?.mini_league_advice;
 if(!adv)return '';
 const buyList=(adv.buy||[]).slice(0,5).join(', ')||'—';
 const sellList=(adv.sell||[]).slice(0,5).join(', ')||'—';
 const holdList=(adv.hold||[]).slice(0,5).join(', ')||'—';
 return '<div class="ml-xy-adv">'+
  '<div class="ml-xy-adv-hd"><span class="ml-xy-adv-title">Mini-League Advice · Target 10K (Next 5 GWs)</span><span class="ml-xy-adv-badge">'+esc(adv.horizon_label||'Next 5')+' · '+esc(adv.rank_label||'10K Target')+'</span></div>'+
  '<div class="ml-xy-adv-grid">'+
   '<div class="ml-xy-adv-row"><strong class="ml-xy-tag is-buy">BUY:</strong> <span class="ml-xy-names">'+esc(buyList)+'</span></div>'+
   '<div class="ml-xy-adv-row"><strong class="ml-xy-tag is-sell">SELL:</strong> <span class="ml-xy-names">'+esc(sellList)+'</span></div>'+
   '<div class="ml-xy-adv-row"><strong class="ml-xy-tag is-hold">HOLD:</strong> <span class="ml-xy-names">'+esc(holdList)+'</span></div>'+
  '</div>'+
  (adv.advice_text?'<p class="ml-xy-adv-note">'+esc(adv.advice_text)+'</p>':'')+
 '</div>';
}
function mlBottomExtrasHtml(rows,mode='important',compactAc=false,compactAt=false){
 if(!rows||!rows.length)return '<div class="ml-empty-opp">'+(mode==='suggest'?'No transfer suggestions available for this budget.':'No notable non-owned players found.')+'</div>';
 const body=rows.map(r=>{
  const nb=(cls)=>'<button type="button" class="'+cls+' ml-pname-btn" title="'+esc(r.name)+' — click for point breakdown" onclick="event.stopPropagation();mlOpenPlayerBreakdown('+Number(r.id)+',null)">'+esc(r.name)+'</button>';
  if(mode==='suggest'){
   if(compactAc){
    return '<tr><td><div class="ml-pcell">'+mlBadgeHtml(r)+nb('ml-pname')+'<span class="ml-ac-fx vortex-fdr '+mlFdrClass(r.fdr)+'">'+mlFxShort(r)+'</span></div></td>'+
     '<td class="num">'+esc(r.status||'')+'</td><td class="num">'+esc(r.xpts!=null?r.xpts.toFixed(1):'—')+'</td></tr>';
   }
   return '<tr><td><div class="ml-pcell">'+mlBadgeHtml(r)+nb('ml-pname')+'</div></td>'+
    '<td><span class="ml-opp-pill vortex-fdr '+mlFdrClass(r.fdr)+'">'+esc(r.opp||'—')+'</span></td>'+
    '<td>'+esc(r.status||'')+'</td><td class="num">'+esc(r.xpts!=null?r.xpts.toFixed(1):'—')+'</td></tr>';
  }
  if(compactAc){
   return '<tr><td><div class="ml-pcell">'+mlBadgeHtml(r)+nb('ml-pname is-threat')+'<span class="ml-ac-fx vortex-fdr '+mlFdrClass(r.fdr)+'">'+mlFxShort(r)+'</span></div></td>'+
    '<td class="num">'+mlFmtNum(r.pts)+'</td>'+
    '<td>'+mlImpBar(r.imp_pct)+'</td></tr>';
  }
  return '<tr><td><div class="ml-pcell">'+mlBadgeHtml(r)+nb('ml-pname is-threat')+'</div></td>'+
   '<td><span class="ml-opp-pill vortex-fdr '+mlFdrClass(r.fdr)+'">'+esc(r.opp||'—')+'</span></td>'+
   '<td>'+esc(r.status||'—')+'</td><td class="num">'+mlFmtNum(r.pts)+'</td>'+
   '<td>'+mlImpBar(r.imp_pct)+'</td></tr>';
 }).join('');
 const colgroup=compactAc
  ?(compactAt
   ?(mode==='suggest'?'<colgroup><col style="width:69%"><col style="width:16%"><col style="width:15%"></colgroup>':'<colgroup><col style="width:71%"><col style="width:10%"><col style="width:19%"></colgroup>')
   :(mode==='suggest'?'<colgroup><col style="width:64%"><col style="width:18%"><col style="width:18%"></colgroup>':'<colgroup><col style="width:65%"><col style="width:12%"><col style="width:23%"></colgroup>'))
  :(mode==='suggest'?'<colgroup><col style="width:42%"><col style="width:24%"><col style="width:20%"><col style="width:14%"></colgroup>':'<colgroup><col style="width:33%"><col style="width:19%"><col style="width:20%"><col style="width:9%"><col style="width:19%"></colgroup>');
 const head=compactAc
  ?(mode==='suggest'?'<tr><th>Player</th><th class="num">Price</th><th class="num">xPts</th></tr>':'<tr><th>Player</th><th class="num">Pts</th><th>Imp</th></tr>')
  :(mode==='suggest'?'<tr><th>Player</th><th>Opp</th><th>Price</th><th class="num">xPts</th></tr>':'<tr><th>Player</th><th>Opp</th><th>Status</th><th class="num">Pts</th><th>Imp</th></tr>');
 return '<div class="ml-tbl-wrap"><table class="ml-tbl ml-roster-tbl">'+colgroup+'<thead>'+head+'</thead><tbody>'+body+'</tbody></table></div>';
}
function mlStatsTabHtml(ws){
 const st=ws?.stats||{};
 const ov=st.overview||{};
 const chips=st.used_chips||[];
 const caps=st.captains||[];
 const pctBar=(pct)=>{
  const w=Math.max(0,Math.min(100,Number(pct)||0));
  return '<div class="ml-pct-bar"><div class="ml-pct-fill" style="width:'+w+'%"></div><span class="ml-pct-txt'+(w>=45?' is-hi':'')+'">'+w.toFixed(1)+'%</span></div>';
 };
 const ovHtml='<table class="ml-stat-tbl"><colgroup><col style="width:40%"><col style="width:28%"><col style="width:32%"></colgroup><thead><tr><th>Metric</th><th class="num">My Team</th><th class="num">League Avg</th></tr></thead><tbody>'+
  '<tr><td>GW Net pts</td><td class="num ml-my-val">'+(ov.my_gw_net??0).toFixed(1)+'</td><td class="num">'+(ov.rest_gw_net??0).toFixed(1)+'</td></tr>'+
  '<tr><td>Players left</td><td class="num ml-my-val">'+(ov.my_players_left??0).toFixed(1)+'</td><td class="num">'+(ov.rest_players_left??0).toFixed(1)+'</td></tr>'+
  '<tr><td>Total pts</td><td class="num ml-my-val">'+(ov.my_total??0).toFixed(1)+'</td><td class="num">'+(ov.rest_total??0).toFixed(1)+'</td></tr>'+
  '<tr><td>Team value</td><td class="num ml-my-val">'+(ov.my_value??0).toFixed(1)+'m</td><td class="num">'+(ov.rest_value??0).toFixed(1)+'m</td></tr>'+
 '</tbody></table>';
 const chipRows=chips.map((c,i)=>{
  const divCls=(i>0&&chips[i-1].half!==c.half)?'is-divider':'';
  return '<tr class="'+divCls+'"><td>'+esc(c.label)+'</td><td class="'+(c.my_used?'ml-my-val':'ml-muted')+'">'+esc(c.my_team)+'</td><td>'+pctBar(c.current_gw_pct)+'</td><td>'+pctBar(c.season_pct)+'</td></tr>';
 }).join('');
 const chipHtml='<div class="ml-stats-sec">Used Chips</div><table class="ml-stat-tbl"><colgroup><col style="width:33%"><col style="width:21%"><col style="width:23%"><col style="width:23%"></colgroup><thead><tr><th>Chip</th><th>Mine</th><th>This GW<small>League</small></th><th>Season<small>League</small></th></tr></thead><tbody>'+chipRows+'</tbody></table>';
 const capRows=caps.map(c=>'<tr><td><div class="ml-pcell">'+mlBadgeHtml(c)+'<span class="ml-pname" title="'+esc(c.name)+'">'+esc(c.name)+'</span></div></td><td class="num">'+mlFmtNum(c.pts)+'</td><td>'+pctBar(c.pct)+'</td></tr>').join('');
 const capHtml='<div class="ml-stats-sec">Captains</div><table class="ml-stat-tbl"><colgroup><col style="width:47%"><col style="width:15%"><col style="width:38%"></colgroup><thead><tr><th>Player</th><th class="num">Pts</th><th>Owned (C)</th></tr></thead><tbody>'+(capRows||'<tr><td colspan="3">No captain data yet.</td></tr>')+'</tbody></table>';
 return '<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">League Stats</span></div><div class="ml-stats-box">'+ovHtml+chipHtml+capHtml+'</div></div>';
}
function mlExtraTabHtml(ws,tab){
 const mlb=Boolean(window.VX_MINILEAGUE_FIX_B);
 const teams=Object.values(ws?.teams||{});
 if(tab==='inplay'){
  const rows=[...teams].sort((a,b)=>((b.in_play||0)-(a.in_play||0))||((b.to_start||0)-(a.to_start||0))).map(t=>{
   const denom=mlPlayersLeftDenom(t.chip);
   return '<tr class="ml-clickable-row" onclick="mlSelectOpponent('+t.id+')">'+
    '<td><div class="ml-st-line1"><span class="ml-st-tname" title="'+esc(t.team)+'">'+esc(t.team)+'</span><button type="button" class="ml-st-mgr-btn" onclick="event.stopPropagation();mlOpenManagerPopup('+t.id+')" title="'+esc(t.manager)+'">('+esc(t.manager)+')</button></div></td>'+
    '<td class="num">'+(t.in_play>0?'<span class="ml-status-live">'+t.in_play+'</span>':0)+'</td>'+
    '<td class="num"><button type="button" class="ml-link-btn" onclick="event.stopPropagation();mlOpenPlayersLeftModal('+t.id+')">'+(t.to_start??0)+'/'+denom+'</button></td>'+
    '<td class="num"><b>'+mlFmtNum(t.gw_net)+'</b></td>'+
   '</tr>';
  }).join('');
  return '<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+(mlb?'Live &amp; Remaining':'In Play &amp; Remaining')+'</span></div><table class="ml-stat-tbl"><colgroup><col style="width:45%"><col style="width:16%"><col style="width:19%"><col style="width:20%"></colgroup><thead><tr><th>Team</th><th class="num">Live</th><th class="num">Left</th><th class="num">GW</th></tr></thead><tbody>'+rows+'</tbody></table></div>';
 }
 if(tab==='race'){
  const sorted=[...teams].sort((a,b)=>(b.total_points||0)-(a.total_points||0)).slice(0,15);
  const topPts=sorted[0]?.total_points||1;
  const minPts=sorted[sorted.length-1]?.total_points??0;
  const span=Math.max(15,topPts-minPts+10);
  const items=sorted.map((t,i)=>{
   const pts=t.total_points||0;
   const gap=pts-topPts;
   const pct=Math.max(16,Math.min(100,Math.round(100*(pts-minPts+10)/span)));
   const isSelf=Number(t.id)===Number(ws?.my_id);
   const medalCls=i===0?'r1':(i===1?'r2':(i===2?'r3':''));
   return '<button type="button" class="ml-race-item '+medalCls+(isSelf?' is-self':'')+'" onclick="mlSelectOpponent('+t.id+')">'+
    '<div class="ml-race-top"><span class="ml-race-name"><span class="ml-race-medal '+medalCls+'">#'+(i+1)+'</span><strong style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+esc(t.team)+'</strong><span style="font-weight:400;color:var(--vx-text-secondary,#94a3b8);white-space:nowrap">('+esc(t.manager)+')</span></span><span style="font-weight:700;white-space:nowrap">'+mlFmtNum(pts)+' pts</span></div>'+
    '<div class="ml-race-track"><div class="ml-race-fill" style="width:'+pct+'%"></div></div>'+
    '<div class="ml-race-meta"><span>'+(i===0?'League Leader':(gap+' pts behind'))+'</span><span>GW Net: '+mlFmtNum(t.gw_net)+' · Left: '+(t.to_start??0)+'/'+mlPlayersLeftDenom(t.chip)+'</span></div>'+
   '</button>';
  }).join('');
  return '<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+(mlb?'Title Race':'League Race')+'</span></div><div class="ml-race-list">'+(items||'<div class="ml-empty-opp">No race standings available.</div>')+'</div></div>';
 }
 return '';
}
function mlExactPhaseScore(tm,phase){
 if(!tm||!phase)return null;
 const s=Number(phase.start_event||1),e=Number(phase.stop_event||ML.ws?.gw||38);
 const hist=tm.history||[];
 if(hist.length){
  let sum=0,seen=false;
  for(const r of hist){
   const g=Number(r.gw||0);
   if(g>=s&&g<=e&&r.points!=null){
    sum+=Number(r.points||0)+Number(r.tc||0);
    seen=true;
   }
  }
  if(seen)return sum;
 }
 if(phase.key==='start_to_date'&&tm.total_points!=null)return Number(tm.total_points);
 return tm.month_total!=null?Number(tm.month_total):null;
}
function mlMonthlyScoresHtml(ws){
 const phases=ws?.phases||{};
 const items=phases.items||[];
 const validKeys=new Set(items.map(p=>p.key));
 const selKey=(ML.selectedMonth&&validKeys.has(ML.selectedMonth))?ML.selectedMonth:(phases.default_key||items[0]?.key||'start_to_date');
 const activePhase=items.find(p=>p.key===selKey)||{key:'start_to_date',name:'Start to Date',start_event:1,stop_event:Number(ws?.gw||1)};
 const q=ML.wsFilter.trim().toLowerCase();
 const seen=new Set();
 const teams=[];
 for(const r of (ws?.standings||[])){
  const tm=ws?.teams?.[String(r.id)];
  if(tm&&!seen.has(Number(tm.id))){seen.add(Number(tm.id));teams.push(tm)}
 }
 if(!teams.length){
  for(const tm of Object.values(ws?.teams||{})){
   if(tm&&!seen.has(Number(tm.id))){seen.add(Number(tm.id));teams.push(tm)}
  }
 }
 const scored=teams
  .filter(t=>!q||String(t.team||'').toLowerCase().includes(q)||String(t.manager||'').toLowerCase().includes(q))
  .map(t=>({tm:t,score:mlExactPhaseScore(t,activePhase)}))
  .sort((a,b)=>((b.score??-999999)-(a.score??-999999))||((b.tm.total_points||0)-(a.tm.total_points||0)));
 const optHtml=items.map(p=>'<option value="'+esc(p.key)+'" '+(p.key===selKey?'selected':'')+'>'+esc(p.name)+'</option>').join('');
 const rowsHtml=scored.length?scored.map((x,idx)=>{
  const t=x.tm;
  const isSelf=Number(t.id)===Number(ws?.my_id);
  const isAct=Number(t.id)===Number(ML.opponentId);
  const cls=(isSelf?'is-self ':'')+(isAct?'is-active':'');
  const scoreTxt=x.score!=null?mlFmtNum(x.score):'—';
  return '<tr class="'+cls.trim()+'" onclick="mlSelectOpponent('+t.id+')">'+
   '<td><div class="ml-st-line1"><span class="ml-st-rank" style="margin-right:4px">'+(idx+1)+'.</span><button type="button" class="ml-st-mgr-btn" onclick="event.stopPropagation();mlOpenManagerPopup('+t.id+')" title="'+esc(t.manager)+'">'+esc(t.manager||t.team)+'</button><span class="ml-btn-sub" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">('+esc(t.team)+')</span></div></td>'+
   '<td class="num '+(idx===0?'ml-month-top':'')+'"><b>'+scoreTxt+'</b></td>'+
  '</tr>';
 }).join(''):'<tr><td colspan="2" style="text-align:center;padding:10px 4px">No monthly scores available.</td></tr>';
 const gwSpan='GW '+activePhase.start_event+(activePhase.stop_event>activePhase.start_event?('–'+activePhase.stop_event):'');
 const monthTitle=window.VX_MINILEAGUE_FIX_B?'Manager of the Month':'Monthly Highest Score';
 if(window.VX_MINILEAGUE_FIX_A||window.VX_MINILEAGUE_FIX_B){
  return '<div class="ml-card ml-month-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+monthTitle+'</span><span class="ml-cardhead-right"><span class="ml-cardhead-badge">'+esc(gwSpan)+'</span><select id="mlMonthSelect" class="ml-month-sel" aria-label="Month" onchange="ML.selectedMonth=this.value;mlDraw()">'+optHtml+'</select></span></div>'+
   '<div class="ml-tbl-wrap"><table class="ml-tbl ml-month-tbl"><colgroup><col style="width:78%"><col style="width:22%"></colgroup>'+
   '<thead><tr><th>Manager</th><th class="num">Pts</th></tr></thead>'+
   '<tbody>'+rowsHtml+'</tbody></table></div></div>';
 }
 return '<div class="ml-card ml-month-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+monthTitle+'</span><span class="ml-cardhead-badge">'+esc(gwSpan)+'</span></div>'+
  '<div class="ml-tbl-wrap"><table class="ml-tbl ml-month-tbl"><colgroup><col style="width:60%"><col style="width:40%"></colgroup>'+
  '<thead><tr><th>Manager</th><th class="num"><select id="mlMonthSelect" class="ml-month-sel" aria-label="Month" onchange="ML.selectedMonth=this.value;mlDraw()">'+optHtml+'</select></th></tr></thead>'+
  '<tbody>'+rowsHtml+'</tbody></table></div></div>';
}
function mlMlbSideHtml(tm,isOpp,gw){
 if(!tm){
  return '<div class="ml-mlb-side is-opp"><div class="ml-mlb-side-top"><div class="ml-mlb-ident"><span class="ml-mlb-tname">Select an opponent</span><div class="ml-mlb-mgr-row">Click any manager in League Table below or pick from the Team selector</div></div><div class="ml-mlb-score-grp"><span class="ml-mlb-gw-pts">—</span></div></div></div>';
 }
 const usedHtml=(tm.used_chips||[]).filter(c=>c.gw<=Number(gw||38)).map(c=>mlChipBadgeHtml(c.code,tm.id,c.gw)).join(' ');
 const safe=tm.safety_score;
 const marg=tm.safety_margin;
 const safeCls=(marg!=null&&marg>=0)?' is-pos':'';
 const safePill=safe!=null?('<span class="ml-h2h-safe'+safeCls+'">Safe '+safe+' ('+mlSigned(marg)+')</span>'):'';
 const denom=mlPlayersLeftDenom(tm.chip);
 const toStartN=Number(tm.to_start??0);
 const top='<div class="ml-mlb-side-top">'+
  '<div class="ml-mlb-ident">'+
   '<span class="ml-mlb-tname" title="'+esc(tm.team||'Team')+'">'+esc(tm.team||'Team')+'</span>'+
   '<div class="ml-mlb-mgr-row"><button type="button" class="ml-mgr-name-btn" onclick="mlOpenManagerPopup('+tm.id+')" title="'+esc(tm.manager||'—')+'">'+esc(tm.manager||'—')+'</button>'+(tm.chip?' '+mlChipBadgeHtml(tm.chip,tm.id,gw):'')+'</div>'+
  '</div>'+
  '<div class="ml-mlb-score-grp">'+safePill+' <span class="ml-mlb-gw-pts" title="GW Net Points">'+mlFmtNum(tm.gw_net)+'</span></div>'+
 '</div>';
 if(window.VX_MINILEAGUE_FIX_AT){
  let trHtml='';
  if(window.VX_MINILEAGUE_FIX_XY){
   const trHead=(tm.chip&&(tm.chip.startsWith('WC')||tm.chip.startsWith('FH')))?tm.chip.slice(0,2):String(tm.transfers_count??0);
   const nextFtVal=tm.next_ft!=null?tm.next_ft:(tm.saved_ft??'—');
   const nextGwTxt=tm.next_gw!=null?(' GW'+tm.next_gw):'';
   const trFmt=trHead+'-FT '+nextFtVal+nextGwTxt;
   const trTitle=(tm.hits&&Number(tm.hits)>0)?('Cost: -'+tm.hits+' pts · Click for transfer details'):'Click for transfer details';
   trHtml='<button type="button" class="ml-link-btn" onclick="mlOpenTransfersModal('+tm.id+')" title="'+esc(trTitle)+'">'+esc(trFmt)+'</button>';
  }else{
   const trMain=tm.chip&&tm.chip.startsWith('WC')?('WC'+(tm.chip==='WC2'?'2':'1')):tm.chip&&tm.chip.startsWith('FH')?'FH':String(tm.transfers_count||0);
   const trSub=tm.chip&&(tm.chip.startsWith('WC')||tm.chip.startsWith('FH'))?'':(tm.transfers_count>0?(tm.hits?('-'+tm.hits+' hit'):'0 hit'):('FT '+(tm.saved_ft??'—')+(tm.hits?(' (-'+tm.hits+')'):'')));
   trHtml='<button type="button" class="ml-link-btn" onclick="mlOpenTransfersModal('+tm.id+')">'+esc(trMain)+'</button>'+(trSub?' <span class="ml-at-stat-sub">· '+esc(trSub)+'</span>':'');
  }
  const gwRankSub=tm.gw_rank?('<span class="ml-at-stat-sub" title="GW Rank: '+mlFmtNum(tm.gw_rank)+'">GW '+mlFmtCompact(tm.gw_rank)+'</span>'):'';
  const histMain=tm.seasons!=null?('<button type="button" class="ml-link-btn" onclick="mlOpenHistoryModal('+tm.id+')">'+tm.seasons+' Seasons</button>'):'<span class="ml-at-stat-v">—</span>';
  const histSub=tm.last3_avg!=null?('<span class="ml-at-stat-sub" title="Last 3 Avg: '+mlFmtNum(tm.last3_avg)+'">L3: '+mlFmtCompact(tm.last3_avg)+'</span>'):'';
  const valFmt=tm.value_m!=null?('£'+tm.value_m.toFixed(1)+'m'):'—';
  const box=(k,rowHtml)=>'<div class="ml-at-stat-box"><span class="ml-at-stat-k">'+k+'</span><div class="ml-at-stat-row">'+rowHtml+'</div></div>';
  const grid='<div class="ml-at-stat-grid">'+
   box('Total','<b class="ml-at-stat-v">'+mlFmtNum(tm.total_points)+'</b>'+(tm.expected_final_points!=null?' <span class="ml-at-stat-sub">· Exp '+mlFmtNum(tm.expected_final_points)+'</span>':''))+
   box('Live Rank','<button type="button" class="ml-link-btn" onclick="mlOpenRankHistoryModal('+tm.id+')">'+mlFmtNum(tm.live_rank)+'</button>'+(gwRankSub?' <span class="ml-at-stat-sub">·</span> '+gwRankSub:''))+
   box('Transfers',trHtml)+
   box('History',histMain+(histSub?' <span class="ml-at-stat-sub">·</span> '+histSub:''))+
   box('Value','<b class="ml-at-stat-v">'+valFmt+'</b>')+
   box('Chips Used',usedHtml?('<span class="ml-used-chips">'+usedHtml+'</span>'):'<span class="ml-at-stat-sub">None</span>')+
   box('Left','<button type="button" class="ml-link-btn" onclick="mlOpenPlayersLeftModal('+tm.id+')">'+toStartN+'/'+denom+'</button>')+
  '</div>';
  return '<div class="ml-mlb-side'+(isOpp?' is-opp':'')+'">'+top+grid+'</div>';
 }
 const histTxt=tm.seasons!=null?('<button type="button" class="ml-link-btn" onclick="mlOpenHistoryModal('+tm.id+')">'+tm.seasons+' Seasons</button>'+(tm.last3_avg!=null?' <span class="ml-meta-sub">(L3: '+mlFmtNum(tm.last3_avg)+')</span>':'')):'—';
 const trDisplay=tm.chip&&tm.chip.startsWith('WC')?('WC'+(tm.chip==='WC2'?'2':'1')):tm.chip&&tm.chip.startsWith('FH')?'FH':(tm.transfers_count>0?(tm.transfers_count+' ('+(tm.hits?'-'+tm.hits:'0')+')'):('0 (FT '+(tm.saved_ft??'—')+')'+(tm.hits?(' (-'+tm.hits+')'):'')));
 const valTxt=tm.value_m!=null?(tm.value_m.toFixed(1)+'m'):'—';
 const gwRank=tm.gw_rank?(' <span class="ml-meta-sub">(GW '+mlFmtNum(tm.gw_rank)+')</span>'):'';
 const strip='<div class="ml-mlb-stats-strip">'+
  '<span class="ml-mlb-stat"><span class="ml-mlb-stat-k">Total</span><b>'+mlFmtNum(tm.total_points)+'</b>'+(tm.expected_final_points!=null?' <span class="ml-meta-sub">(Exp '+mlFmtNum(tm.expected_final_points)+')</span>':'')+'</span>'+
  '<span class="ml-mlb-stat"><span class="ml-mlb-stat-k">Live Rank</span><button type="button" class="ml-link-btn" onclick="mlOpenRankHistoryModal('+tm.id+')">'+mlFmtNum(tm.live_rank)+'</button>'+gwRank+'</span>'+
  '<span class="ml-mlb-stat"><span class="ml-mlb-stat-k">Transfers</span><button type="button" class="ml-link-btn is-bold" onclick="mlOpenTransfersModal('+tm.id+')">'+esc(trDisplay)+'</button></span>'+
  '<span class="ml-mlb-stat"><span class="ml-mlb-stat-k">FPL History</span>'+histTxt+'</span>'+
  '<span class="ml-mlb-stat"><span class="ml-mlb-stat-k">Value</span><b>'+valTxt+'</b></span>'+
  (usedHtml?'<span class="ml-mlb-stat"><span class="ml-mlb-stat-k">Used</span><span class="ml-used-chips">'+usedHtml+'</span></span>':'')+
  '<span class="ml-mlb-stat"><span class="ml-mlb-stat-k">Left</span><button type="button" class="ml-link-btn is-bold" onclick="mlOpenPlayersLeftModal('+tm.id+')">'+toStartN+'/'+denom+'</button></span>'+
 '</div>';
 return '<div class="ml-mlb-side'+(isOpp?' is-opp':'')+'">'+top+strip+'</div>';
}
function mlH2hBannerHtml(my,opp,gw){
 const myPts=my?.gw_net!=null?Number(my.gw_net):null;
 const oppPts=opp?.gw_net!=null?Number(opp.gw_net):null;
 const delta=(myPts!=null&&oppPts!=null)?(myPts-oppPts):null;
 const dCls=delta==null?'':(delta>0?'is-pos':delta<0?'is-neg':'');
 const dTxt=delta==null?'VS':(delta===0?'EVEN':mlSigned(delta));
 if(window.VX_MINILEAGUE_FIX_B){
  const badgeTitle=window.VX_MINILEAGUE_FIX_AT?'H2H':('GW '+(gw||''));
  const center='<div class="ml-mlb-center-delta '+dCls+'"><small>'+badgeTitle+'</small><b>'+dTxt+'</b></div>';
  return '<div class="ml-h2h-banner is-mlb">'+mlMlbSideHtml(my,false,gw)+center+mlMlbSideHtml(opp,true,gw)+'</div>';
 }
 const safePill=tm=>{
  if(!tm||tm.safety_score==null)return '';
  const m=tm.safety_margin;
  return '<span class="ml-h2h-safe'+(m!=null&&m>=0?' is-pos':'')+'">Safe '+tm.safety_score+' ('+mlSigned(m)+')</span>';
 };
 const mySide='<div class="ml-h2h-side"><div class="ml-h2h-ident"><span class="ml-h2h-name" title="'+esc(my?.team||'My Team')+'">'+esc(my?.team||'My Team')+'</span><span class="ml-h2h-sub">Total '+mlFmtNum(my?.total_points)+(my?.chip?' · '+esc(my.chip):'')+'</span></div><div class="ml-h2h-score">'+safePill(my)+'<span class="ml-h2h-pts">'+mlFmtNum(my?.gw_net)+'</span></div></div>';
 const oppName=opp?(opp.team||opp.manager||'Opponent'):'Select an opponent';
 const oppSub=opp?('Total '+mlFmtNum(opp.total_points)+(opp.chip?' · '+esc(opp.chip):'')):'Click any manager in Standings';
 const oppSide='<div class="ml-h2h-side is-opp"><div class="ml-h2h-ident"><span class="ml-h2h-name" title="'+esc(oppName)+'">'+esc(oppName)+'</span><span class="ml-h2h-sub">'+oppSub+'</span></div><div class="ml-h2h-score">'+safePill(opp)+'<span class="ml-h2h-pts">'+(opp?mlFmtNum(opp.gw_net):'—')+'</span></div></div>';
 const center='<div class="ml-h2h-delta '+dCls+'"><small>GW '+(gw||'')+' Net</small><b>'+dTxt+'</b></div>';
 return '<div class="ml-h2h-banner">'+mySide+center+oppSide+'</div>';
}
function mlToggleStView(){
 ML.stViewMode=ML.stViewMode==='compact'?'standard':'compact';
 mlDraw();
}
function mlToggleSavedRival(mid){
 const id=Number(mid);
 if(!id)return;
 if(ML.savedRivals.has(id))ML.savedRivals.delete(id);
 else ML.savedRivals.add(id);
 try{localStorage.setItem('vx_ml_saved_rivals',JSON.stringify([...ML.savedRivals]))}catch(_){}
 if(typeof toast==='function')toast(ML.savedRivals.has(id)?'Rival bookmarked':'Bookmark removed');
 mlDraw();
}
async function mlInviteRival(mid){
 try{
  const u=new URL(window.location.href);
  if(ML.target?.id)u.searchParams.set('league',String(ML.target.id));
  if(mid)u.searchParams.set('rival',String(mid));
  const txt=u.toString();
  if(navigator.clipboard?.writeText){
   await navigator.clipboard.writeText(txt);
   if(typeof toast==='function')toast('Mini-League invite link copied');
   return;
  }
 }catch(_){}
 if(typeof toast==='function')toast('Invite link ready in address bar');
}
function mlRdImpBar(imp){
 const v=Number(imp)||0;
 const abs=Math.min(100,Math.abs(v));
 const filled=abs<=0?0:Math.max(1,Math.min(5,Math.round(abs/20)));
 const cls=v>=0?'pos':'neg';
 let segs='';
 for(let i=0;i<5;i++){
  segs+='<i class="ml-rd-seg'+(i<filled?(' is-on '+cls):'')+'"></i>';
 }
 const sign=v>0?'':(v<0?'':'');
 return '<div class="ml-rd-imp-cell" title="League impact: '+mlSigned(v)+'%"><span class="ml-rd-segs" aria-hidden="true">'+segs+'</span><span class="ml-rd-imp-val '+cls+'">'+sign+v+'%</span></div>';
}
function mlRdTeamMetaHtml(tm,gw){
 if(!tm)return '<div class="ml-empty-opp">Unavailable.</div>';
 const gwNum=Number(gw||1);
 const half=gwNum<=19?'1':'2';
 const halfStart=gwNum<=19?1:20;
 const halfEnd=gwNum<=19?19:38;
 const usedChips=(tm.used_chips||[]).filter(c=>Number(c.gw||0)>=halfStart&&Number(c.gw||0)<=Math.min(gwNum,halfEnd));
 const usedMap={};
 for(const c of usedChips){
  const prefix=String(c.code||'').slice(0,2);
  if(prefix&&!usedMap[prefix])usedMap[prefix]=Number(c.gw);
 }
 if(tm.chip){
  const curPref=String(tm.chip).slice(0,2);
  if(curPref&&!usedMap[curPref])usedMap[curPref]=gwNum;
 }
 const chipSlots=['BB','FH','TC','WC'].map(pref=>{
  const code=pref+half;
  const usedGw=usedMap[pref];
  const badge=usedGw!=null
   ?mlChipBadgeHtml(code,tm.id,usedGw,true)
   :'<span class="ml-chip-tag is-unused" data-c="'+esc(code)+'" title="'+esc(code)+' not used yet">'+esc(code)+'</span>';
  const stHtml=usedGw!=null
   ?'<span class="ml-rd-chip-st is-used">G'+usedGw+'</span>'
   :'<span class="ml-rd-chip-st">N.Used</span>';
  return '<span class="ml-rd-chip-slot">'+badge+stHtml+'</span>';
 }).join('');
 const safe=tm.safety_score;
 const marg=tm.safety_margin;
 const safeState=marg==null?'':(marg>=0?' is-pos':' is-neg');
 const scoreTxt=mlFmtNum(tm.gw_net)+(safe!=null?('/'+safe+' ('+mlSigned(marg)+')'):'');
 const scoreTitle='GW Net: '+mlFmtNum(tm.gw_net)+(safe!=null?(' · Rank Safety: '+safe+' ('+mlSigned(marg)+')'):'');
 const trDisplay=tm.chip&&tm.chip.startsWith('WC')?('WC'+(tm.chip==='WC2'?'2':'1')):tm.chip&&tm.chip.startsWith('FH')?'FH':(tm.transfers_count>0?(tm.transfers_count+(tm.hits?(' (-'+tm.hits+')'):'')):('0'+(tm.saved_ft!=null?(' (FT '+tm.saved_ft+')'):'')+(tm.hits?(' (-'+tm.hits+')'):'')));
 const valTxt=tm.value_m!=null?('£'+tm.value_m.toFixed(1)+'m'):'—';
 const valTitle=tm.value_m!=null?((tm.squad_value_m!=null?tm.squad_value_m.toFixed(1):'—')+'m squad + '+(tm.bank_m!=null?tm.bank_m.toFixed(1):'0.0')+'m bank'):'';
 const gwRank=tm.gw_rank?(' <span class="ml-rd-val-sub">(GW '+mlFmtCompact(tm.gw_rank)+')</span>'):'';
 const rcVal=Number(tm.rank_change||0);
 const rcInd=rcVal>0?'<span class="ml-rd-rank-arr is-up" title="Rank improved"> ▲</span>':rcVal<0?'<span class="ml-rd-rank-arr is-down" title="Rank dropped"> ▼</span>':'';
 const seasonBtn=tm.seasons!=null?('<button type="button" class="ml-link-btn ml-rd-val-link ml-rd-season-btn" onclick="mlOpenHistoryModal('+tm.id+')" title="'+(tm.last3_avg!=null?('Last 3 Avg: '+mlFmtNum(tm.last3_avg)):'View past seasons')+'">Season -'+tm.seasons+'</button>'):'';
 const kv=(lbl,valHtml,extraCls='')=>'<div class="ml-rd-kv-line'+(extraCls?' '+extraCls:'')+'"><span class="ml-rd-kl">'+lbl+'</span><span class="ml-rd-vl">'+valHtml+'</span></div>';
 return '<div class="ml-rd-summary">'+
  '<div class="ml-rd-meta-head">'+
   '<div class="ml-rd-meta-mgr">'+
    '<span class="ml-rd-kl">Manager:</span>'+
    '<span class="ml-rd-mgr-team" title="'+esc(tm.team||'Team')+'">'+esc(tm.team||'Team')+'</span>'+
    '<button type="button" class="ml-mgr-name-btn ml-rd-mgr-nm" onclick="mlOpenManagerPopup('+tm.id+')" title="'+esc(tm.manager||'—')+'">('+esc(tm.manager||'—')+')</button>'+
    (seasonBtn?('<span class="ml-rd-mgr-sep">·</span>'+seasonBtn):'')+
   '</div>'+
   '<span class="ml-rd-score-pill'+safeState+'" title="'+esc(scoreTitle)+'">'+esc(scoreTxt)+'</span>'+
  '</div>'+
  '<div class="ml-rd-meta-grid">'+
   kv('Tot Pts:','<b>'+mlFmtNum(tm.total_points)+'</b>')+
   kv('Exp Pts:','<b>'+(tm.expected_final_points!=null?mlFmtNum(tm.expected_final_points):'—')+'</b>')+
   kv('Transfer:','<button type="button" class="ml-link-btn ml-rd-val-link" onclick="mlOpenTransfersModal('+tm.id+')" title="Click for transfer details">'+esc(trDisplay)+'</button>')+
   kv('Ovr Rank:','<button type="button" class="ml-link-btn ml-rd-val-link'+(rcVal>0?' is-up':rcVal<0?' is-down':'')+'" onclick="mlOpenRankHistoryModal('+tm.id+')">'+mlFmtNum(tm.live_rank)+'</button>'+rcInd+gwRank)+
  '</div>'+
  '<div class="ml-rd-kv-chips-row">'+
   '<div class="ml-rd-chips-left"><span class="ml-rd-kl">Chips:</span><div class="ml-rd-chips-row">'+chipSlots+'</div></div>'+
   '<div class="ml-rd-val-inline"><span class="ml-rd-kl">Value:</span><span class="ml-rd-vl" title="'+esc(valTitle)+'">'+esc(valTxt)+'</span></div>'+
  '</div>'+
 '</div>';
}
function mlRdRosterTableHtml(players,tm,peerPlayers=null){
 if(!players||!players.length)return '<div class="ml-empty-opp">Squad unavailable for this gameweek.</div>';
 const tmId=tm?.id!=null?Number(tm.id):null;
 const tmArg=tmId!=null?String(tmId):'null';
 const peerIds=Array.isArray(peerPlayers)&&peerPlayers.length?new Set(peerPlayers.map(x=>Number(x.id))):null;
 let sumCounted=0;
 for(const p of players){
  const mult=Number(p.mult||0);
  if(mult>0)sumCounted+=(p.contribution!=null?Number(p.contribution):(Number(p.pts||0)*mult));
 }
 const listFiltered=(peerIds&&ML.diffOnly)?players.filter(p=>!peerIds.has(Number(p.id))):players;
 const starters=listFiltered.filter(p=>p.is_starter!==false&&Number(p.slot||0)<=11);
 const bench=listFiltered.filter(p=>!(p.is_starter!==false&&Number(p.slot||0)<=11));
 const renderRow=(p,isBenchRow)=>{
  const mult=Number(p.mult||0);
  const counted=mult>0;
  const rawPts=Number(p.pts||0);
  const contrib=p.contribution!=null?Number(p.contribution):(rawPts*mult);
  const ptsCell=counted
   ?(mult>1?'<b title="'+mlFmtNum(rawPts)+' × '+mult+' = '+mlFmtNum(contrib)+' pts">'+mlFmtNum(contrib)+'</b>':mlFmtNum(contrib))
   :'<span class="ml-bench-pts" title="Bench (not counted)">'+mlFmtNum(rawPts)+'</span>';
  const arm=p.armband?'<span class="ml-arm-tag" title="'+(p.armband==='C'?'Captain':'Vice-Captain')+'">'+esc(p.armband)+'</span>':'';
  const isDiff=peerIds&&!peerIds.has(Number(p.id));
  const diffPill=isDiff?'<span class="ml-rd-diff-tag" title="Differential vs comparison squad">Diff</span>':'';
  const nameCls=p.imp_pct<0?'ml-pname ml-pname-btn is-threat':'ml-pname ml-pname-btn';
  const nameBtn='<button type="button" class="'+nameCls+'" title="'+esc(p.name)+' — click for point breakdown" onclick="event.stopPropagation();mlOpenPlayerBreakdown('+Number(p.id)+','+tmArg+')">'+esc(p.name)+'</button>';
  const oppTitle=p.opp_full||p.opp||'—';
  const stHtml=p.live_state==='playing'?'<span class="ml-status-live">'+esc(p.status)+'</span>':p.status==='FT'?'<span class="ml-status-ft">FT</span>':'<span class="ml-status-ko">'+esc(p.status||'—')+'</span>';
  const benchPill=isBenchRow?'<span class="ml-rd-bench-badge">Bench</span>':'';
  return '<tr class="'+(isBenchRow?'is-bench':'is-starter')+(isDiff?' is-diff':'')+'">'+
   '<td class="ml-c-player"><div class="ml-pcell">'+mlBadgeHtml(p)+nameBtn+arm+diffPill+benchPill+'</div></td>'+
   '<td class="ml-c-opp"><span class="ml-opp-pill vortex-fdr '+mlFdrClass(p.fdr)+'" title="'+esc(oppTitle)+'">'+esc(p.opp||'—')+'</span></td>'+
   '<td class="ml-c-ko">'+stHtml+'</td>'+
   '<td class="num ml-c-pts ml-rd-pts-cell">'+ptsCell+'</td>'+
   '<td class="ml-c-imp">'+mlRdImpBar(p.imp_pct)+'</td>'+
  '</tr>';
 };
 const starterRows=starters.map(p=>renderRow(p,false)).join('');
 const benchDivider=bench.length?'<tr class="ml-rd-sec-row is-bench-sep"><td colspan="5"><div class="ml-rd-sec-bar"><span>BENCH</span></div></td></tr>':'';
 const benchRows=bench.map(p=>renderRow(p,true)).join('');
 const emptyDiff=ML.diffOnly&&!starters.length&&!bench.length?'<tr><td colspan="5" class="ml-empty-opp">No differential players — identical 15-man squads.</td></tr>':'';
 const hits=Number(tm?.hits||0);
 const totalNet=tm?.gw_net!=null?Number(tm.gw_net):(sumCounted-hits);
 const hitRow=hits>0?'<tr class="ml-tfoot-hit"><td colspan="3">Hit</td><td class="num">-'+mlFmtNum(hits)+'</td><td></td></tr>':'';
 const tfoot='<tfoot>'+hitRow+'<tr class="ml-tfoot-tot"><td colspan="3">Total Points</td><td class="num">'+mlFmtNum(totalNet)+'</td><td></td></tr></tfoot>';
 return '<div class="ml-tbl-wrap"><table class="ml-tbl ml-roster-tbl ml-rd-roster-tbl">'+
  '<thead><tr><th class="ml-c-player">Player</th><th class="ml-c-opp">Next Opponent</th><th class="ml-c-ko">Kick-off</th><th class="num ml-c-pts">Points</th><th class="ml-c-imp">Impact</th></tr></thead>'+
  '<tbody>'+starterRows+benchDivider+benchRows+emptyDiff+'</tbody>'+tfoot+'</table></div>';
}
function mlRdExtrasTableHtml(rows,mode='important'){
 if(!rows||!rows.length)return '<div class="ml-empty-opp">'+(mode==='suggest'?'No transfer suggestions available for this budget.':'No notable non-owned players found.')+'</div>';
 const body=rows.map(r=>{
  const nb=(cls)=>'<button type="button" class="'+cls+' ml-pname-btn" title="'+esc(r.name)+' — click for point breakdown" onclick="event.stopPropagation();mlOpenPlayerBreakdown('+Number(r.id)+',null)">'+esc(r.name)+'</button>';
  const oppTitle=r.opp_full||r.opp||'—';
  if(mode==='suggest'){
   return '<tr><td class="ml-c-player"><div class="ml-pcell">'+mlBadgeHtml(r)+nb('ml-pname')+'</div></td>'+
    '<td class="ml-c-opp"><span class="ml-opp-pill vortex-fdr '+mlFdrClass(r.fdr)+'" title="'+esc(oppTitle)+'">'+esc(r.opp||'—')+'</span></td>'+
    '<td class="ml-c-ko"><span class="ml-status-ko">'+esc(r.status||'')+'</span></td><td class="num ml-c-pts ml-rd-pts-cell">'+esc(r.xpts!=null?r.xpts.toFixed(1):'—')+'</td></tr>';
  }
  const stHtml=r.live_state==='playing'?'<span class="ml-status-live">'+esc(r.status)+'</span>':r.status==='FT'?'<span class="ml-status-ft">FT</span>':'<span class="ml-status-ko">'+esc(r.status||'—')+'</span>';
  return '<tr><td class="ml-c-player"><div class="ml-pcell">'+mlBadgeHtml(r)+nb('ml-pname is-threat')+'</div></td>'+
   '<td class="ml-c-opp"><span class="ml-opp-pill vortex-fdr '+mlFdrClass(r.fdr)+'" title="'+esc(oppTitle)+'">'+esc(r.opp||'—')+'</span></td>'+
   '<td class="ml-c-ko">'+stHtml+'</td><td class="num ml-c-pts ml-rd-pts-cell">'+mlFmtNum(r.pts)+'</td>'+
   '<td class="ml-c-imp">'+mlRdImpBar(r.imp_pct)+'</td></tr>';
 }).join('');
 const head=mode==='suggest'
  ?'<tr><th class="ml-c-player">Player</th><th class="ml-c-opp">Next Opponent</th><th class="ml-c-ko">Price</th><th class="num ml-c-pts">xPts</th></tr>'
  :'<tr><th class="ml-c-player">Player</th><th class="ml-c-opp">Next Opponent</th><th class="ml-c-ko">Kick-off</th><th class="num ml-c-pts">Points</th><th class="ml-c-imp">Impact</th></tr>';
 return '<div class="ml-tbl-wrap"><table class="ml-tbl ml-roster-tbl ml-rd-roster-tbl'+(mode==='suggest'?' is-suggest':'')+'"><thead>'+head+'</thead><tbody>'+body+'</tbody></table></div>';
}
function mlRdSubPanelHtml(ws,tm,isOpp){
 const activeKey=isOpp?ML.oppSubTab:ML.selfSubTab;
 const stateProp=isOpp?'ML.oppSubTab':'ML.selfSubTab';
 const mode=activeKey==='suggest'?'suggest':'important';
 const rows=mode==='suggest'?(tm?.transfer_suggestions||ws?.transfer_suggestions||[]):(tm?.other_important||[]).slice(0,8);
 const impCount=(tm?.other_important||[]).length;
 const sugCount=((tm?.transfer_suggestions||ws?.transfer_suggestions||[])).length;
 return '<div class="ml-rd-subpanel">'+
  '<div class="ml-rd-subdivider"></div>'+
  '<div class="ml-rd-pill-tabs" role="tablist">'+
   '<button type="button" role="tab" aria-selected="'+(mode==='important'?'true':'false')+'" class="ml-rd-pill-tab'+(mode==='important'?' is-on':'')+'" onclick="'+stateProp+'=\'important\';mlDraw()">Players to Watch <span class="ml-rd-tab-cnt">'+impCount+'</span></button>'+
   '<button type="button" role="tab" aria-selected="'+(mode==='suggest'?'true':'false')+'" class="ml-rd-pill-tab'+(mode==='suggest'?' is-on':'')+'" onclick="'+stateProp+'=\'suggest\';mlDraw()">Transfer Suggestions <span class="ml-rd-tab-cnt">'+sugCount+'</span></button>'+
  '</div>'+
  '<div class="ml-rd-subbody">'+mlRdExtrasTableHtml(rows,mode)+'</div>'+
 '</div>';
}
function mlRdLiveUpdatesHtml(ws){
 const feed=ws?.my_feed||{};
 const pDiff=Number(feed.points_diff);
 const lDiff=Number(feed.players_left_diff);
 const pCls=Number.isFinite(pDiff)?(pDiff>0?'is-pos':pDiff<0?'is-neg':''):'';
 const lCls=Number.isFinite(lDiff)?(lDiff>0?'is-pos':lDiff<0?'is-neg':''):'';
 const allEvs=feed.events||[];
 const fKey=ML.feedFilter||'all';
 const evs=fKey==='pos'?allEvs.filter(e=>Number(e.impact||0)>0):fKey==='neg'?allEvs.filter(e=>Number(e.impact||0)<0):allEvs;
 const rowsHtml=evs.length?evs.map(ev=>{
  const gwNum=ev.gw||ws?.gw||'';
  const timeLbl=ev.time?esc(ev.time):('GW '+esc(gwNum));
  const minLbl=ev.minutes!=null?(ev.minutes+' min'):'—';
  const impVal=Number(ev.impact||0);
  const impCls=impVal>0?'is-pos':impVal<0?'is-neg':'is-flat';
  const indHtml=impVal>0?'<span class="ml-rd-ev-dot is-pos" aria-hidden="true">✓</span>':impVal<0?'<span class="ml-rd-ev-dot is-neg" aria-hidden="true">−</span>':'<span class="ml-rd-ev-dot" aria-hidden="true"></span>';
  const pnameHtml=ev.id
   ?'<button type="button" class="ml-pname ml-pname-btn ml-rd-ev-player" title="'+esc(ev.player||'')+'" onclick="event.stopPropagation();mlOpenPlayerBreakdown('+Number(ev.id)+',null)">'+esc(ev.player)+'</button>'
   :'<span class="ml-pname ml-rd-ev-player" title="'+esc(ev.player||'')+'">'+esc(ev.player)+'</span>';
  return '<div class="ml-rd-ev-row">'+
   '<div class="ml-rd-ev-time"><b>'+timeLbl+'</b><small>'+esc(minLbl)+'</small></div>'+
   '<div class="ml-rd-ev-crest">'+mlBadgeHtml(ev)+'</div>'+
   '<div class="ml-rd-ev-main">'+
    '<div class="ml-rd-ev-top">'+pnameHtml+'<span class="ml-rd-ev-club" title="'+esc(ev.club||'')+'">'+esc(ev.club||'')+'</span></div>'+
    '<div class="ml-rd-ev-bot"><span class="ml-rd-ev-detail">'+esc(ev.detail||'')+'</span><span class="ml-rd-ev-rpts '+(Number(ev.pts)>0?'is-pos':Number(ev.pts)<0?'is-neg':'')+'">'+esc(ev.pts_text||(ev.pts+' pts'))+'</span></div>'+
   '</div>'+
   '<div class="ml-rd-ev-imp '+impCls+'"><span>'+mlSigned(ev.impact)+' pts</span>'+indHtml+'</div>'+
  '</div>';
 }).join(''):'<div class="ml-empty-opp">'+(allEvs.length?'No events match the active filter.':'No live match events yet for GW '+esc(ws?.gw||'')+'.')+'</div>';
 const fBtn=(k,lbl)=>'<button type="button" class="ml-rd-mini-pill'+(fKey===k?' is-on':'')+'" onclick="ML.feedFilter=\''+k+'\';mlDraw()">'+lbl+'</button>';
 return '<div class="ml-card ml-rd-card ml-rd-feed-card">'+
  '<div class="ml-cardhead ml-rd-cardhead"><span class="ml-cardhead-title is-emerald">Live Updates</span><div class="ml-rd-head-actions ml-rd-feed-filters">'+fBtn('all','All')+fBtn('pos','Gains')+fBtn('neg','Threats')+'</div></div>'+
  '<div class="ml-rd-feed-summary">'+
   '<div class="ml-rd-feed-subttl">You vs. Rest of League (This Week)</div>'+
   '<div class="ml-rd-feed-kpis">'+
    '<div class="ml-rd-feed-kpi"><span class="ml-rd-feed-klbl">Points:</span><b class="ml-rd-feed-kval '+pCls+'">'+mlSigned(feed.points_diff)+'</b></div>'+
    '<div class="ml-rd-feed-kpi"><span class="ml-rd-feed-klbl">Players left:</span><b class="ml-rd-feed-kval '+lCls+'">'+mlSigned(feed.players_left_diff)+'</b></div>'+
   '</div>'+
  '</div>'+
  '<div class="ml-rd-ev-list">'+rowsHtml+'</div>'+
 '</div>';
}
function mlRdMatchCrest(urls){
 const u=(urls||[])[0]||'';
 const fb=(urls||[]).slice(1).join('|');
 return u?'<img class="ml-rd-fx-crest" src="'+esc(u)+'" data-fb="'+esc(fb)+'" onerror="mlImgErr(this)" alt="" loading="lazy">':'';
}
function mlRdFixturesHtml(ws){
 const m=ws?.matches||{};
 const liveList=m.live_finished||[];
 const upList=m.upcoming||[];
 const fxRow=(item)=>{
  const hasScore=item.home_score!=null&&item.away_score!=null&&(item.started||item.finished);
  const midHtml=hasScore?('<span class="ml-rd-fx-score">'+item.home_score+' - '+item.away_score+'</span>'):'<span class="ml-rd-fx-vs">vs</span>';
  const stHtml=item.finished?'<span class="ml-status-ft">FT</span>':(item.started?'<span class="ml-status-live">'+esc(item.status||'Live')+'</span>':'<span class="ml-rd-fx-ko">'+esc(item.kickoff_short||item.status||'—')+'</span>');
  const hCode=item.home||item.home_full||'';
  const aCode=item.away||item.away_full||'';
  const hFull=item.home_full||hCode;
  const aFull=item.away_full||aCode;
  return '<div class="ml-rd-fx-row">'+
   '<div class="ml-rd-fx-match">'+
    '<span class="ml-rd-fx-side is-home" title="'+esc(hFull)+'"><span class="ml-rd-fx-nm">'+esc(hCode)+'</span>'+mlRdMatchCrest(item.home_badge_urls)+'</span>'+
    midHtml+
    '<span class="ml-rd-fx-side is-away" title="'+esc(aFull)+'">'+mlRdMatchCrest(item.away_badge_urls)+'<span class="ml-rd-fx-nm">'+esc(aCode)+'</span></span>'+
   '</div>'+
   '<div class="ml-rd-fx-st">'+stHtml+'</div>'+
  '</div>';
 };
 const liveHtml=liveList.length?liveList.map(x=>fxRow(x)).join(''):'<div class="ml-rd-fx-empty">No live or finished fixtures yet this gameweek.</div>';
 const upHtml=upList.length?upList.map(x=>fxRow(x)).join(''):'<div class="ml-rd-fx-empty">No upcoming fixtures remaining this gameweek.</div>';
 return '<div class="ml-card ml-rd-card ml-rd-fx-card">'+
  '<div class="ml-cardhead ml-rd-cardhead"><span class="ml-cardhead-title is-blue">Fixtures &amp; Scores</span></div>'+
  '<div class="ml-rd-fx-body">'+
   '<div class="ml-rd-fx-sec">Live &amp; Finished</div>'+liveHtml+
   '<div class="ml-rd-fx-sec is-up">Coming Up</div>'+upHtml+
  '</div>'+
 '</div>';
}
function mlWorkspaceHtml(){
 const ws=ML.ws;
 const mlb=Boolean(window.VX_MINILEAGUE_FIX_B);
 const mlac=mlb&&Boolean(window.VX_MINILEAGUE_FIX_AC);
 const mlat=mlac&&Boolean(window.VX_MINILEAGUE_FIX_AT);
 const mlxy=mlat&&Boolean(window.VX_MINILEAGUE_FIX_XY);
 const mlrd=Boolean(window.VX_MINILEAGUE_REDESIGN);
 const mla=!mlb&&Boolean(window.VX_MINILEAGUE_FIX_A);
 const metaLabel=ML.target?.label||'League';
 const leagueTitle=ws?.league?.name||metaLabel;
 const teamRows=ws?.standings||[];
 const teamOpts='<option value="">Team...</option>'+teamRows.map(r=>'<option value="'+r.id+'" '+(Number(r.id)===Number(ML.opponentId)?'selected':'')+'>#'+mlFmtNum(r.rank)+' · '+esc(r.team)+(Number(r.id)===Number(ws?.my_id)?' (You)':'')+'</option>').join('');
 const gwOpts=Array.from({length:Math.max(1,Number(ws?.current_gw||state.gw||17))},(_,i)=>i+1).reverse().map(g=>'<option value="'+g+'" '+(Number(ws?.gw||ML.wsGw)===g?'selected':'')+'>GW '+g+'</option>').join('');
 const activeGw=ws?.gw||ML.wsGw||state.gw||'—';
 const navTabsHtml=mlb
  ?('<div class="ml-ws-nav-tabs" role="tablist" aria-label="Workspace views">'+
   [
    ['opponent','<span class="ml-rtab-live-dot is-red" aria-hidden="true"></span><span class="ml-desk-only">Live</span><span class="ml-mob-only">League</span>',''],
    ['stats','Stats',''],
    ['race','Title Race','ml-rtab-race'],
    ...(mlrd?[['month','Month','']]:[])
   ].map(([k,l,extra])=>'<button type="button" class="ml-rtab '+extra+(ML.rightTab===k?' is-on':'')+'" onclick="ML.rightTab=\''+k+'\';mlDraw()">'+l+'</button>').join('')+
  '</div>')
  :('<div class="ml-ws-nav-tabs" role="tablist" aria-label="Workspace views">'+
   '<button type="button" class="ml-rtab is-self-tab'+(mla?(ML.rightTab==='opponent'?' is-on':''):' is-on')+'" onclick="mlFocusMyTeam()">My Team</button>'+
   [
    ['opponent','Opponent',''],
    ['stats','Stats',''],
    ['inplay','<span class="ml-rtab-live-dot" aria-hidden="true"></span>In Play',''],
    ['race','League Race','ml-rtab-race']
   ].map(([k,l,extra])=>'<button type="button" class="ml-rtab '+extra+(ML.rightTab===k?' is-on':'')+'" onclick="ML.rightTab=\''+k+'\';mlDraw()">'+(k==='race'&&!mla?'🏆 '+l:l)+'</button>').join('')+
  '</div>');
 const creatorMeta=ws?.league?.subtitle?(' · '+esc(ws.league.subtitle)):'';
 const topBar=mlrd
  ?('<div class="ml-ws-bar is-mlb is-mlrd-bar">'+
    '<div class="ml-mlb-tb-left">'+
     '<button type="button" class="ml-ws-back-arrow" onclick="mlBackHome()" aria-label="Back to Mini-Leagues" title="Back to Mini-Leagues">←</button>'+
     mlLeagueSwitcherHtml()+
     navTabsHtml+
    '</div>'+
    '<div class="ml-mlb-tb-right">'+
     '<select id="mlTeamSelect" class="ml-ws-select ml-ws-team-select" aria-label="Team" onchange="if(this.value)mlSelectOpponent(+this.value);else{ML.opponentId=null;mlDraw();}">'+teamOpts+'</select>'+
     '<select class="ml-ws-select ml-ws-gw-select" aria-label="Gameweek" onchange="ML.wsGw=+this.value;mlLoadWorkspace(true)">'+gwOpts+'</select>'+
     '<button type="button" class="ml-ws-refresh" aria-label="Refresh" title="Refresh" onclick="mlLoadWorkspace(false,true)"><span class="ml-refresh-ic" aria-hidden="true">↻</span><span class="ml-desk-only"> Refresh</span></button>'+
    '</div>'+
   '</div>')
  :mlb
   ?('<div class="ml-ws-bar is-mlb">'+
     '<div class="ml-mlb-tb-left">'+
      '<button type="button" class="ml-ws-back-arrow" onclick="mlBackHome()" aria-label="Back to Mini-Leagues" title="Back to Mini-Leagues">←</button>'+
      '<h2 class="ml-ws-title">Mini-Leagues</h2>'+
      mlLeagueSwitcherHtml()+
      (mlat?'':('<span class="ml-mlb-gw-chip">GW '+esc(activeGw)+'</span>'))+
     '</div>'+
     '<div class="ml-mlb-tb-right">'+
      '<input id="mlWsSearch" class="ml-ws-search" type="search" placeholder="Filter teams..." value="'+esc(ML.wsFilter)+'" oninput="ML.wsFilter=this.value;mlDraw()">'+
      '<select id="mlTeamSelect" class="ml-ws-select ml-ws-team-select" aria-label="Team" onchange="if(this.value)mlSelectOpponent(+this.value);else{ML.opponentId=null;mlDraw();}">'+teamOpts+'</select>'+
      '<select class="ml-ws-select ml-ws-gw-select" aria-label="Gameweek" onchange="ML.wsGw=+this.value;mlLoadWorkspace(true)">'+gwOpts+'</select>'+
      '<button type="button" class="ml-ws-refresh" aria-label="Refresh" title="Refresh" onclick="mlLoadWorkspace(false,true)"><span class="ml-refresh-ic" aria-hidden="true">↻</span><span class="ml-desk-only"> Refresh</span></button>'+
      navTabsHtml+
     '</div>'+
    '</div>')
  :mla
   ?('<div class="ml-ws-bar is-mla">'+
     '<div class="ml-mla-tb-left">'+
      '<button type="button" class="ml-ws-back-arrow" onclick="mlBackHome()" aria-label="Back to Mini-Leagues" title="Back to Mini-Leagues">←</button>'+
      '<h2 class="ml-ws-title">Mini-Leagues</h2>'+
      mlLeagueSwitcherHtml()+
      '<span class="ml-mla-gw-chip">GW '+esc(activeGw)+'</span>'+
     '</div>'+
     '<div class="ml-mla-tb-right">'+
      '<input id="mlWsSearch" class="ml-ws-search" type="search" placeholder="Filter teams..." value="'+esc(ML.wsFilter)+'" oninput="ML.wsFilter=this.value;mlDraw()">'+
      '<select id="mlTeamSelect" class="ml-ws-select ml-ws-team-select" aria-label="Team" onchange="if(this.value)mlSelectOpponent(+this.value);else{ML.opponentId=null;mlDraw();}">'+teamOpts+'</select>'+
      '<select class="ml-ws-select" aria-label="Gameweek" onchange="ML.wsGw=+this.value;mlLoadWorkspace(true)">'+gwOpts+'</select>'+
      '<button type="button" class="ml-ws-refresh" onclick="mlLoadWorkspace(false,true)">↻ Refresh</button>'+
      navTabsHtml+
     '</div>'+
    '</div>')
   :('<div class="ml-ws-bar">'+
     '<div class="ml-ws-row-top">'+
      '<div class="ml-ws-left">'+
       '<div class="ml-ws-brand">'+
        '<button type="button" class="ml-ws-back-arrow" onclick="mlBackHome()" aria-label="Back to Mini-Leagues" title="Back to Mini-Leagues">←</button>'+
        '<h2 class="ml-ws-title">Mini-Leagues</h2>'+
       '</div>'+
       mlLeagueSwitcherHtml()+
      '</div>'+
      '<div class="ml-ws-right">'+
       '<input id="mlWsSearch" class="ml-ws-search" type="search" placeholder="Filter teams..." value="'+esc(ML.wsFilter)+'" oninput="ML.wsFilter=this.value;mlDraw()">'+
       '<select id="mlTeamSelect" class="ml-ws-select ml-ws-team-select" aria-label="Team" onchange="if(this.value)mlSelectOpponent(+this.value);else{ML.opponentId=null;mlDraw();}">'+teamOpts+'</select>'+
       '<select class="ml-ws-select" aria-label="Gameweek" onchange="ML.wsGw=+this.value;mlLoadWorkspace(true)">'+gwOpts+'</select>'+
       '<button type="button" class="ml-ws-refresh" onclick="mlLoadWorkspace(false,true)">↻ Refresh</button>'+
      '</div>'+
     '</div>'+
     '<div class="ml-ws-row-sub">'+
      '<div class="ml-ws-meta">GW '+activeGw+' · Live standings &amp; manager comparison'+creatorMeta+'</div>'+
      navTabsHtml+
     '</div>'+
    '</div>');

 const panelCls=mlrd?' ml-rd-panel':(mlb?' ml-mlb-panel':(mla?' ml-mla-panel':''));
 const wsCls=mlrd?' is-mlrd':((mlb?' is-mlb':'')+(mlac?' is-mlac':'')+(mlat?' is-mlat':'')+(mlxy?' is-mlxy':'')+(mla?' is-mla':''));
 if(ML.wsBusy&&!ws)return '<div class="ml-panel'+panelCls+'"><div class="ml-ws'+wsCls+'">'+topBar+'<p class="ml-empty-note" role="status">Loading league standings &amp; team comparisons…</p></div></div>';
 if(ML.wsError&&!ws)return '<div class="ml-panel'+panelCls+'"><div class="ml-ws'+wsCls+'">'+topBar+'<p class="ml-empty-note" role="alert">'+esc(ML.wsError)+'</p></div></div>';

 const q=ML.wsFilter.trim().toLowerCase();
 const stFiltered=(ws?.standings||[]).filter(r=>!q||String(r.team||'').toLowerCase().includes(q)||String(r.manager||'').toLowerCase().includes(q));
 const stRows=mlac?mlSortedStandings(stFiltered):stFiltered;
 const stSortTh=(key,label,isNum=false,extraCls='')=>{
  const on=ML.stSortKey===key;
  const ind=on?(ML.stSortDir==='desc'?'▼':'▲'):'⇅';
  const plainLbl=String(label||'').replace(/<[^>]*>/g,' ').replace(/\s+/g,' ').trim();
  const clsStr=[isNum?'num':'',extraCls].filter(Boolean).join(' ');
  return '<th'+(clsStr?' class="'+clsStr+'"':'')+'><button type="button" class="ml-st-sort-btn'+(on?' is-on':'')+'" onclick="mlSortStandings(\''+key+'\')" title="Sort by '+esc(plainLbl)+'"><span>'+label+'</span><span class="ml-st-sort-ind" aria-hidden="true">'+ind+'</span></button></th>';
 };
 const stCols=mlac
  ?('<colgroup>'+(mlxy?'<col class="ml-col-rk"><col class="ml-col-tm"><col class="ml-col-ip"><col class="ml-col-ts"><col class="ml-col-gw"><col class="ml-col-mo ml-mob-col"><col class="ml-col-tot">':'<col style="width:8%"><col style="width:37%"><col style="width:13%"><col style="width:14%"><col style="width:14%"><col style="width:14%">')+'</colgroup><thead><tr>'+
    stSortTh('rank','#',false)+
    stSortTh('team','Team',false)+
    stSortTh('in_play',mlxy?'In<span class="ml-desk-only"> </span><br class="ml-mob-only">Play':'In Play',true)+
    stSortTh('to_start',mlxy?'To<span class="ml-desk-only"> </span><br class="ml-mob-only">Start':'To Start',true)+
    stSortTh('gw',mlxy?'GW<span class="ml-desk-only">'+esc(activeGw)+'</span><span class="ml-mob-only"><br>Net</span>':('GW'+esc(activeGw)),true)+
    (mlxy?stSortTh('month','Month<br>Total',true,'ml-mob-col'):'')+
    stSortTh('total','Total',true)+
   '</tr></thead>')
  :mlb
   ?('<colgroup><col style="width:9%"><col style="width:53%"><col style="width:19%"><col style="width:19%"></colgroup><thead><tr><th>#</th><th>Team</th><th class="num">GW'+esc(activeGw)+'</th><th class="num">Total</th></tr></thead>')
   :mla
    ?'<colgroup><col style="width:6%"><col style="width:41%"><col style="width:8%"><col style="width:7%"><col style="width:9%"><col style="width:8%"><col style="width:9%"><col style="width:12%"></colgroup><thead><tr><th>#</th><th>Manager</th><th>Chip</th><th class="num">Play</th><th class="num">Left</th><th class="num">GW</th><th class="num">Mo</th><th class="num">Tot</th></tr></thead>'
    :'<colgroup><col style="width:7%"><col style="width:34%"><col style="width:9%"><col style="width:9%"><col style="width:10%"><col style="width:9%"><col style="width:10%"><col style="width:12%"></colgroup><thead><tr><th>#</th><th>Manager</th><th>Chip</th><th class="num">In<br>Play</th><th class="num">To<br>Start</th><th class="num">GW<br>Net</th><th class="num">Month<br>Total</th><th class="num">Total</th></tr></thead>';
 const standingsRowsHtml=stRows.map(r=>{
  const isSelf=Number(r.id)===Number(ws?.my_id);
  const isAct=Number(r.id)===Number(ML.opponentId);
  const cls=(isSelf?'is-self ':'')+(isAct?'is-active':'');
  const denom=mlPlayersLeftDenom(r.chip);
  if(mlac){
   const rTm=ws?.teams?.[String(r.id)]||null;
   const capId=r.captain_id??rTm?.captain_id??null;
   const capState=r.captain_live_state??rTm?.captain_live_state??null;
   const chipBadge=r.chip?mlChipBadgeHtml(r.chip,r.id,ws?.gw||ML.wsGw,true):'';
   const openIc=mlxy?ML_OPEN_ICON:'';
   const capInPlayPill=(mlxy&&(capState==='playing'||capState==='played'))?'<span class="ml-mob-only ml-mob-c-pill" title="Captain in play or played">C</span>':'';
   const capPendingPill=(mlxy&&capState==='pending')?'<span class="ml-mob-only ml-mob-c-pill" title="Captain yet to start">C</span>':'';
   const inPlayCell=r.in_play!=null?'<button type="button" class="ml-st-num-btn is-live" onclick="event.stopPropagation();mlOpenPlayersInPlayModal('+r.id+')" title="View players in play">'+capInPlayPill+'<span>'+r.in_play+'</span>'+openIc+'</button>':'—';
   const toStartCell=r.to_start!=null?'<button type="button" class="ml-st-num-btn" onclick="event.stopPropagation();mlOpenPlayersLeftModal('+r.id+')" title="View players to start">'+capPendingPill+'<span>'+r.to_start+'</span>'+openIc+'</button>':'—';
   const gwPts=r.gw_net??r.event_total;
   const wsSafe=ws?.safety_score??ws?.my_team?.safety_score??null;
   const safeMargin=r.safety_margin!=null?Number(r.safety_margin):((gwPts!=null&&wsSafe!=null)?(Number(gwPts)-Number(wsSafe)):null);
   const safeCls=safeMargin==null?'':(safeMargin>=0?'is-pos':'is-neg');
   const safeHtml=safeMargin!=null?('<span class="ml-st-safe '+safeCls+'">('+mlSigned(safeMargin)+')</span>'):'';
   const curRk=r.rank!=null?Number(r.rank):null,prevRk=r.last_rank!=null?Number(r.last_rank):null;
   const mvHtml=mlxy?((curRk!=null&&prevRk!=null&&prevRk>0&&curRk<prevRk)?'<span class="ml-mob-only ml-mob-mv is-up" aria-label="Up">▲</span>':(curRk!=null&&prevRk!=null&&prevRk>0&&curRk>prevRk)?'<span class="ml-mob-only ml-mob-mv is-down" aria-label="Down">▼</span>':'<span class="ml-mob-only ml-mob-mv is-flat" aria-label="Same">—</span>'):'';
   const capCell=(r.captain_name&&r.captain_name!=='—')
    ?(capId?'<button type="button" class="ml-st-cap ml-st-cap-btn" onclick="event.stopPropagation();mlStandingsCapClick('+Number(capId)+','+Number(r.id)+')" title="'+esc(r.captain_name)+' — click for point breakdown"><span class="ml-cap-dot ml-desk-only">C</span><span class="ml-st-cap-nm">'+esc(r.captain_name)+'</span></button>':'<span class="ml-st-cap"><span class="ml-cap-dot ml-desk-only">C</span><span class="ml-st-cap-nm">'+esc(r.captain_name)+'</span></span>')
    :'';
   const moVal=r.month_total??rTm?.month_total??null;
   return '<tr class="'+cls.trim()+'" onclick="mlStandingsRowClick('+r.id+')">'+
    '<td class="ml-st-rank"><b>'+mlFmtNum(r.rank)+(mlxy?'<span class="ml-desk-only">.</span>':'.')+'</b>'+mvHtml+'</td>'+
    '<td class="ml-st-team"><div class="ml-st-line1"><span class="ml-st-tname" title="'+esc(r.team)+'">'+esc(r.team)+'</span>'+(mlxy?'<button type="button" class="ml-st-mgr-btn ml-mob-only ml-mob-mgr-inl" onclick="event.stopPropagation();mlOpenManagerPopup('+r.id+')" title="'+esc(r.manager)+'">('+esc(r.manager)+')</button><span class="ml-desk-only">'+chipBadge+'</span>':chipBadge)+'</div><div class="ml-st-subline"><button type="button" class="ml-st-mgr-btn'+(mlxy?' ml-desk-only':'')+'" onclick="event.stopPropagation();mlOpenManagerPopup('+r.id+')" title="'+esc(r.manager)+'">'+esc(r.manager)+'</button>'+capCell+(mlxy&&chipBadge?('<span class="ml-mob-only ml-mob-chip-inl">'+chipBadge+'</span>'):'')+'</div></td>'+
    '<td class="num">'+inPlayCell+'</td>'+
    '<td class="num">'+toStartCell+'</td>'+
    '<td class="num ml-st-gwcell"><span class="ml-st-gwval">'+mlFmtNum(gwPts)+'</span>'+(mlxy?'<span class="ml-desk-only">'+safeHtml+'</span>':safeHtml)+'</td>'+
    (mlxy?'<td class="num ml-mob-col ml-st-mocell">'+(moVal!=null?mlFmtNum(moVal):'—')+'</td>':'')+
    '<td class="num ml-st-totcell"><b>'+mlFmtNum(r.total)+'</b></td>'+
   '</tr>';
  }
  if(mlb){
   const leftN=r.to_start!=null?Number(r.to_start):null;
   const playedN=leftN!=null?Math.max(0,denom-leftN):null;
   const progHtml=leftN!=null
    ?('<span class="ml-st-prog"><button type="button" class="ml-st-circ is-left" onclick="event.stopPropagation();mlOpenPlayersLeftModal('+r.id+')" title="'+leftN+' left to play — click to view">'+leftN+'</button><span class="ml-st-dash" aria-hidden="true">-</span><button type="button" class="ml-st-circ is-played" onclick="event.stopPropagation();mlOpenPlayersPlayedModal('+r.id+')" title="'+playedN+' of '+denom+' played — click to view">'+playedN+'/'+denom+'</button></span>')
    :'';
   const chipBadge=r.chip?'<span class="ml-chip-tag" data-c="'+esc(r.chip)+'">'+esc(r.chip)+'</span>':'';
   const gwPts=r.gw_net??r.event_total;
   const wsSafe=ws?.safety_score??ws?.my_team?.safety_score??null;
   const safeMargin=r.safety_margin!=null?Number(r.safety_margin):((gwPts!=null&&wsSafe!=null)?(Number(gwPts)-Number(wsSafe)):null);
   const safeCls=safeMargin==null?'':(safeMargin>=0?'is-pos':'is-neg');
   const safeHtml=safeMargin!=null?('<span class="ml-st-safe '+safeCls+'">('+mlSigned(safeMargin)+')</span>'):'';
   return '<tr class="'+cls.trim()+'" onclick="mlSelectOpponent('+r.id+')">'+
    '<td class="ml-st-rank"><b>'+mlFmtNum(r.rank)+'.</b></td>'+
    '<td class="ml-st-team"><div class="ml-st-line1"><span class="ml-st-tname" title="'+esc(r.team)+'">'+esc(r.team)+'</span>'+chipBadge+progHtml+'</div><div class="ml-st-subline"><button type="button" class="ml-st-mgr-btn" onclick="event.stopPropagation();mlOpenManagerPopup('+r.id+')" title="'+esc(r.manager)+'">'+esc(r.manager)+'</button>'+(r.captain_name&&r.captain_name!=='—'?'<span class="ml-st-cap"><span class="ml-cap-dot">C</span>'+esc(r.captain_name)+'</span>':'')+'</div></td>'+
    '<td class="num ml-st-gwcell"><span class="ml-st-gwval">'+mlFmtNum(gwPts)+'</span>'+safeHtml+'</td>'+
    '<td class="num ml-st-totcell"><b>'+mlFmtNum(r.total)+'</b></td>'+
   '</tr>';
  }
  const toStartCell=r.to_start!=null?'<button type="button" class="ml-link-btn" onclick="event.stopPropagation();mlOpenPlayersLeftModal('+r.id+')" title="Players left to play">'+r.to_start+'/'+denom+'</button>':'—';
  return '<tr class="'+cls.trim()+'" onclick="mlSelectOpponent('+r.id+')">'+
   '<td class="ml-st-rank"><b>'+mlFmtNum(r.rank)+'</b></td>'+
   '<td class="ml-st-team"><div class="ml-st-line1"><span class="ml-st-tname" title="'+esc(r.team)+'">'+esc(r.team)+'</span><button type="button" class="ml-st-mgr-btn" onclick="event.stopPropagation();mlOpenManagerPopup('+r.id+')" title="'+esc(r.manager)+'">('+esc(r.manager)+')</button></div><span class="ml-st-cap"><span class="ml-cap-dot">C</span>'+esc(r.captain_name||'—')+'</span></td>'+
   '<td>'+(r.chip?'<span class="ml-chip-tag" data-c="'+esc(r.chip)+'">'+esc(r.chip)+'</span>':'')+'</td>'+
   '<td class="num">'+(r.in_play??'—')+'</td><td class="num">'+toStartCell+'</td>'+
   '<td class="num">'+(r.gw_net??'—')+'</td><td class="num">'+(r.month_total??'—')+'</td>'+
   '<td class="num">'+mlFmtNum(r.total)+'</td>'+
  '</tr>';
 }).join('');
 const pagerHtml='<div class="ml-pager"><button type="button" '+(ML.wsPage<=1?'disabled':'')+' onclick="ML.wsPage=Math.max(1,ML.wsPage-1);mlLoadWorkspace(true)">‹ Prev</button><span>Page '+ML.wsPage+'</span><button type="button" '+(ws?.has_next?'':'disabled')+' onclick="ML.wsPage++;mlLoadWorkspace(true)">Next ›</button></div>';
 const stHeadBadge=mlat?('<span class="ml-cardhead-badge">Page '+ML.wsPage+'</span>'):(mlb?'<span class="ml-cardhead-badge">'+esc(leagueTitle)+' · P'+ML.wsPage+'</span>':'');
 const standingsCard='<div class="ml-card ml-mlb-standings"><div class="ml-cardhead"><span class="ml-cardhead-title">'+(mlb?'League Table':esc(leagueTitle))+'</span>'+stHeadBadge+'</div><div class="ml-tbl-wrap ml-standings-wrap"><table class="ml-tbl ml-standings">'+stCols+'<tbody>'+standingsRowsHtml+'</tbody></table></div>'+pagerHtml+'</div>';
 const standingsHtml='<div class="ml-col-standings">'+standingsCard+mlMonthlyScoresHtml(ws)+'</div>';

 const my=ws?.my_team;
 const myBodyRaw=ML.pitchSelf?mlPitchViewHtml(my):mlRosterTableHtml(my?.players,mlac,mlat,my);
 const myExtras=ML.selfSubTab==='suggest'?mlBottomExtrasHtml(ws?.transfer_suggestions,'suggest',mlac,mlat):mlBottomExtrasHtml(my?.other_important,'important',mlac,mlat);
 const myThreatsCount=(my?.other_important||[]).length;
 const mySuggestCount=(ws?.transfer_suggestions||[]).length;
 const myExtrasBadge=mlat?'':('<span class="ml-mlb-extras-badge">'+(ML.selfSubTab==='suggest'?'VORTEX xPts Targets':'Non-Owned Impact')+'</span>');
 const myCol=mlb
  ?('<div class="ml-mlb-col"><div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+esc(my?.team||'My Team')+(my?.manager?'<span class="ml-mlb-card-sub">· '+esc(my.manager)+'</span>':'')+'</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchSelf?'true':'false')+'" onclick="ML.pitchSelf=!ML.pitchSelf;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+
    '<div class="'+(ML.pitchSelf?'ml-pitch-scroll':'ml-roster-scroll')+'">'+myBodyRaw+'</div>'+
   '</div>'+
   '<div class="ml-mlb-extras-card '+(ML.selfSubTab==='suggest'?'is-suggest':'is-threat')+'"><div class="ml-mlb-extras-head"><div class="ml-mlb-subtabs"><button type="button" data-dock="threat" class="ml-mlb-subtab '+(ML.selfSubTab==='important'?'is-on':'')+'" onclick="ML.selfSubTab=\'important\';mlDraw()">Rival Threats ('+myThreatsCount+')</button><button type="button" data-dock="suggest" class="ml-mlb-subtab '+(ML.selfSubTab==='suggest'?'is-on':'')+'" onclick="ML.selfSubTab=\'suggest\';mlDraw()">Suggested Moves ('+mySuggestCount+')</button></div>'+myExtrasBadge+'</div><div class="ml-mlb-extras-body">'+myExtras+'</div></div>'+
  '</div>')
  :mla
   ?('<div class="ml-col-my"><div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+esc(my?.team||'My Team')+'</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchSelf?'true':'false')+'" onclick="ML.pitchSelf=!ML.pitchSelf;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+mlTeamMetaHtml(my)+
     '<div class="'+(ML.pitchSelf?'ml-pitch-scroll':'ml-roster-scroll')+'">'+myBodyRaw+'</div>'+
     '<div class="ml-dock '+(ML.selfSubTab==='suggest'?'is-suggest':'is-threat')+'"><div class="ml-subtabs"><button type="button" data-dock="threat" class="ml-subtab '+(ML.selfSubTab==='important'?'is-on':'')+'" onclick="ML.selfSubTab=\'important\';mlDraw()">Threat</button><button type="button" data-dock="suggest" class="ml-subtab '+(ML.selfSubTab==='suggest'?'is-on':'')+'" onclick="ML.selfSubTab=\'suggest\';mlDraw()">Recommended Transfer</button></div><div class="ml-dock-body">'+myExtras+'</div></div>'+
    '</div></div>')
   :('<div class="ml-col-my"><div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+esc(my?.team||'My Team')+'</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchSelf?'true':'false')+'" onclick="ML.pitchSelf=!ML.pitchSelf;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+mlTeamMetaHtml(my)+myBodyRaw+
    '<div class="ml-subtabs"><button type="button" class="ml-subtab '+(ML.selfSubTab==='important'?'is-on':'')+'" onclick="ML.selfSubTab=\'important\';mlDraw()">Threat</button><button type="button" class="ml-subtab '+(ML.selfSubTab==='suggest'?'is-on':'')+'" onclick="ML.selfSubTab=\'suggest\';mlDraw()">Recommended Transfer</button></div>'+myExtras+'</div></div>');

 const opp=ML.opponentId?(ws?.teams?.[String(ML.opponentId)]||null):null;
 let rContent='';
 if(ML.rightTab==='opponent'){
  if(!ML.opponentId){
   rContent='<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">Select Rival</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchOpp?'true':'false')+'" onclick="ML.pitchOpp=!ML.pitchOpp;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div><div class="ml-empty-opp">Click on a team from the League Table or choose from the Team selector above to compare head-to-head.</div></div>';
  }else if(ML.opponentLoading&&!opp){
   rContent='<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">Loading team…</span></div><div class="ml-empty-opp">Fetching selected manager squad and stats…</div></div>';
  }else{
   const oppBodyRaw=ML.pitchOpp?mlPitchViewHtml(opp):mlRosterTableHtml(opp?.players,mlac,mlat,opp);
   const oppThreatsCount=(opp?.other_important||[]).length;
   const oppExtrasBadge=mlat?'':'<span class="ml-mlb-extras-badge">Non-Owned Impact</span>';
   rContent=mlb
    ?('<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+esc(opp?.team||'Selected Team')+(opp?.manager?'<span class="ml-mlb-card-sub">· '+esc(opp.manager)+'</span>':'')+'</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchOpp?'true':'false')+'" onclick="ML.pitchOpp=!ML.pitchOpp;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+
      '<div class="'+(ML.pitchOpp?'ml-pitch-scroll':'ml-roster-scroll')+'">'+oppBodyRaw+'</div>'+
     '</div>'+
     '<div class="ml-mlb-extras-card is-threat"><div class="ml-mlb-extras-head"><div class="ml-mlb-subtabs"><button type="button" data-dock="threat" class="ml-mlb-subtab is-on">Rival Threats ('+oppThreatsCount+')</button></div>'+oppExtrasBadge+'</div><div class="ml-mlb-extras-body">'+mlBottomExtrasHtml(opp?.other_important,'important',mlac,mlat)+'</div></div>')
    :mla
     ?('<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+esc(opp?.team||'Selected Team')+'</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchOpp?'true':'false')+'" onclick="ML.pitchOpp=!ML.pitchOpp;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+mlTeamMetaHtml(opp)+
       '<div class="'+(ML.pitchOpp?'ml-pitch-scroll':'ml-roster-scroll')+'">'+oppBodyRaw+'</div>'+
       '<div class="ml-dock is-threat"><div class="ml-subtabs"><button type="button" data-dock="threat" class="ml-subtab is-on">Threat</button></div><div class="ml-dock-body">'+mlBottomExtrasHtml(opp?.other_important,'important')+'</div></div>'+
      '</div>')
     :('<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+esc(opp?.team||'Selected Team')+'</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchOpp?'true':'false')+'" onclick="ML.pitchOpp=!ML.pitchOpp;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+mlTeamMetaHtml(opp)+oppBodyRaw+
      '<div class="ml-subtabs"><button type="button" class="ml-subtab is-on">Threat</button></div>'+mlBottomExtrasHtml(opp?.other_important,'important')+'</div>');
  }
 }else if(ML.rightTab==='stats'){
  rContent=mla?'<div class="ml-tab-scroll">'+mlStatsTabHtml(ws)+'</div>':mlStatsTabHtml(ws);
 }else{
  rContent=mla?'<div class="ml-tab-scroll">'+mlExtraTabHtml(ws,ML.rightTab)+'</div>':mlExtraTabHtml(ws,ML.rightTab);
 }
 const rightCol=mlb?('<div class="ml-mlb-col">'+rContent+'</div>'):('<div class="ml-col-opp">'+rContent+'</div>');

 const feed=ws?.my_feed||{};
 const pDiff=Number(feed.points_diff);
 const lDiff=Number(feed.players_left_diff);
 const pPillCls=Number.isFinite(pDiff)?(pDiff>0?'is-pos':pDiff<0?'is-neg':''):'';
 const lPillCls=Number.isFinite(lDiff)?(lDiff>0?'is-pos':lDiff<0?'is-neg':''):'';
 const feedSub=mlat
  ?('<div class="ml-feed-head"><span>vs League Avg</span> <span class="ml-brief-pills"><span class="ml-brief-pill '+pPillCls+'"><span>Pts</span> <b>'+mlSigned(feed.points_diff)+'</b></span> <span class="ml-brief-pill '+lPillCls+'"><span>Left</span> <b>'+mlSigned(feed.players_left_diff)+'</b></span></span></div>')
  :(mla||mlb)
   ?('<div class="ml-feed-head"><span>vs League Avg</span><span class="ml-brief-pills"><span class="ml-brief-pill '+pPillCls+'">Pts '+mlSigned(feed.points_diff)+'</span><span class="ml-brief-pill '+lPillCls+'">Left '+mlSigned(feed.players_left_diff)+'</span></span></div>')
   :('<div class="ml-feed-head"><div>vs League Avg · <b>Pts '+mlSigned(feed.points_diff)+'</b> · <b>Left '+mlSigned(feed.players_left_diff)+'</b></div></div>');
 const feedHtml='<div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+(mlb?'Matchday Pulse':'Matchday Brief')+'</span></div>'+feedSub+
  '<div class="ml-tbl-wrap"><table class="ml-tbl ml-brief-tbl"><colgroup><col style="width:19%"><col style="width:37%"><col style="width:20%"><col style="width:24%"></colgroup><thead><tr><th>GW</th><th>Player</th><th class="num">'+(mlb?'Pts':'Point')+'</th><th class="num">Gain/Loss</th></tr></thead><tbody>'+
  ((feed.events||[]).length?(feed.events||[]).map(ev=>{
   const gwNum=ev.gw||ws?.gw||'';
   const minsTxt=ev.minutes!=null?(ev.minutes+' min'):'—';
   const impCls=Number(ev.impact)>0?'is-pos':Number(ev.impact)<0?'is-neg':'';
   return '<tr>'+
    '<td><div class="ml-brief-gw"><b>GW'+esc(gwNum)+'</b><small>'+esc(minsTxt)+'</small></div></td>'+
    '<td><div class="ml-pcell" title="'+esc((ev.player||'')+(ev.club?' · '+ev.club:''))+'">'+mlBadgeHtml(ev)+(ev.id?'<button type="button" class="ml-pname ml-pname-btn" onclick="event.stopPropagation();mlOpenPlayerBreakdown('+Number(ev.id)+',null)">'+esc(ev.player)+'</button>':'<span class="ml-pname">'+esc(ev.player)+'</span>')+'</div></td>'+
    '<td class="num" title="'+esc(ev.detail||'')+'">'+esc(ev.pts_text||(ev.pts+' pts'))+'</td>'+
    '<td class="num"><span class="ml-brief-imp '+impCls+'">'+mlSigned(ev.impact)+'</span></td>'+
   '</tr>';
  }).join(''):'<tr><td colspan="4" style="padding:10px 6px!important;text-align:center">No live match events yet for GW '+(ws?.gw||'')+'.</td></tr>')+
  '</tbody></table></div></div>';

 const railCol='<div class="ml-col-rail">'+feedHtml+'</div>';
 if(mlrd){
  const rdStList=stRows;
  const rdStCols='<thead><tr>'+
   stSortTh('rank','#',false,'ml-col-rk')+
   stSortTh('team','Team/Cap',false,'ml-col-tm')+
   '<th class="ml-col-chip">Chips</th>'+
   stSortTh('in_play','In<br>Play',true,'ml-col-ip')+
   stSortTh('to_start','To<br>Start',true,'ml-col-ts')+
   stSortTh('gw','GW'+esc(activeGw),true,'ml-col-gw')+
   stSortTh('total','Total',true,'ml-col-tot')+
  '</tr></thead>';
  const rdStRows=rdStList.length?rdStList.map(r=>{
   const isSelf=Number(r.id)===Number(ws?.my_id);
   const isAct=Number(r.id)===Number(ML.opponentId);
   const cls=(isSelf?'is-self ':'')+(isAct?'is-active':'');
   const rTm=ws?.teams?.[String(r.id)]||null;
   const capId=r.captain_id??rTm?.captain_id??null;
   const chipBadge=r.chip?mlChipBadgeHtml(r.chip,r.id,ws?.gw||ML.wsGw,true):'<span class="ml-rd-dash">—</span>';
   const inPlayCell=r.in_play!=null?'<button type="button" class="ml-st-num-btn is-live" onclick="event.stopPropagation();mlOpenPlayersInPlayModal('+r.id+')" title="View players in play">'+r.in_play+'</button>':'<span class="ml-rd-dash">—</span>';
   const toStartCell=r.to_start!=null?'<button type="button" class="ml-st-num-btn" onclick="event.stopPropagation();mlOpenPlayersLeftModal('+r.id+')" title="View players to start">'+r.to_start+'</button>':'<span class="ml-rd-dash">—</span>';
   const gwPts=r.gw_net??r.event_total;
   const curRk=r.rank!=null?Number(r.rank):null,prevRk=r.last_rank!=null?Number(r.last_rank):null;
   const rkDelta=(curRk!=null&&prevRk!=null&&prevRk>0&&curRk!==prevRk)?(curRk<prevRk?('<span class="ml-rd-rk-mv is-up" title="Up from #'+prevRk+'">▲'+(prevRk-curRk)+'</span>'):('<span class="ml-rd-rk-mv is-down" title="Down from #'+prevRk+'">▼'+(curRk-prevRk)+'</span>')):'';
   const capInline=(r.captain_name&&r.captain_name!=='—')
    ?('<span class="ml-rd-tm-sep" aria-hidden="true">-</span>'+(capId
      ?'<button type="button" class="ml-st-cap ml-st-cap-btn ml-rd-cap-inline" onclick="event.stopPropagation();mlStandingsCapClick('+Number(capId)+','+Number(r.id)+')" title="'+esc(r.captain_name)+' — click for point breakdown"><span class="ml-st-cap-nm">'+esc(r.captain_name)+'</span><span class="ml-rd-cap-c">(c)</span></button>'
      :'<span class="ml-st-cap ml-rd-cap-inline"><span class="ml-st-cap-nm">'+esc(r.captain_name)+'</span><span class="ml-rd-cap-c">(c)</span></span>'))
    :'';
   return '<tr class="'+cls.trim()+'" onclick="mlStandingsRowClick('+r.id+')">'+
    '<td class="ml-st-rank ml-col-rk"><div class="ml-rd-rk-wrap"><b>'+mlFmtNum(r.rank)+'</b>'+rkDelta+'</div></td>'+
    '<td class="ml-st-team ml-col-tm"><div class="ml-rd-tm-stack">'+
     '<div class="ml-rd-tm-line1"><span class="ml-st-tname" title="'+esc(r.team)+'">'+esc(r.team)+'</span>'+capInline+'</div>'+
     '<div class="ml-rd-tm-line2"><button type="button" class="ml-st-mgr-btn" onclick="event.stopPropagation();mlOpenManagerPopup('+r.id+')" title="'+esc(r.manager)+'">'+esc(r.manager)+'</button></div>'+
    '</div></td>'+
    '<td class="ml-rd-chip-cell ml-col-chip">'+chipBadge+'</td>'+
    '<td class="num ml-col-ip">'+inPlayCell+'</td>'+
    '<td class="num ml-col-ts">'+toStartCell+'</td>'+
    '<td class="num ml-st-gwcell ml-col-gw">'+mlFmtNum(gwPts)+'</td>'+
    '<td class="num ml-st-totcell ml-col-tot"><b>'+mlFmtNum(r.total)+'</b></td>'+
   '</tr>';
  }).join(''):'<tr><td colspan="7" class="ml-empty-opp">No league rows available.</td></tr>';
  const rdStandingsCard='<div class="ml-card ml-rd-card ml-rd-standings-card">'+
   '<div class="ml-cardhead ml-rd-cardhead">'+
    '<span class="ml-cardhead-title is-emerald">League Table</span>'+
   '</div>'+
   '<div class="ml-tbl-wrap ml-standings-wrap"><table class="ml-tbl ml-standings ml-rd-standings-tbl">'+rdStCols+'<tbody>'+rdStRows+'</tbody></table></div>'+
   pagerHtml+
  '</div>';
  const rdCol1='<div class="ml-rd-col ml-rd-col-1">'+rdStandingsCard+'</div>';
  const peerOppPlayers=ML.rightTab==='opponent'&&opp?.players?.length?opp.players:null;
  const rdMyBody=ML.pitchSelf?mlPitchViewHtml(my):(mlRdRosterTableHtml(my?.players,my,peerOppPlayers)+mlRdSubPanelHtml(ws,my,false));
  const rdCol2='<div class="ml-rd-col ml-rd-col-2"><div class="ml-card ml-rd-card ml-rd-mgr-card">'+
   '<div class="ml-cardhead ml-rd-cardhead">'+
    '<span class="ml-cardhead-title is-emerald">'+esc(my?.team||'My Team')+'</span>'+
    '<div class="ml-rd-head-actions"><button type="button" class="ml-toggle ml-rd-pitch-pill" aria-pressed="'+(ML.pitchSelf?'true':'false')+'" onclick="ML.pitchSelf=!ML.pitchSelf;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+
   '</div>'+
   mlRdTeamMetaHtml(my,activeGw)+
   '<div class="'+(ML.pitchSelf?'ml-pitch-scroll':'ml-rd-mgr-body')+'">'+rdMyBody+'</div>'+
  '</div></div>';
  let rdCol3='';
  if(ML.rightTab==='opponent'){
   if(!ML.opponentId){
    rdCol3='<div class="ml-rd-col ml-rd-col-3"><div class="ml-card ml-rd-card ml-rd-mgr-card"><div class="ml-cardhead ml-rd-cardhead"><span class="ml-cardhead-title is-blue">Select Rival</span></div><div class="ml-empty-opp">Click on any manager in League Standings or choose from the Team selector above to compare squads side by side.</div></div></div>';
   }else if(ML.opponentLoading&&!opp){
    rdCol3='<div class="ml-rd-col ml-rd-col-3"><div class="ml-card ml-rd-card ml-rd-mgr-card"><div class="ml-cardhead ml-rd-cardhead"><span class="ml-cardhead-title is-blue">Loading team…</span></div><div class="ml-empty-opp">Fetching selected manager squad and stats…</div></div></div>';
   }else{
    const isSaved=ML.savedRivals.has(Number(opp?.id));
    const rdOppBody=ML.pitchOpp?mlPitchViewHtml(opp):(mlRdRosterTableHtml(opp?.players,opp,my?.players||null)+mlRdSubPanelHtml(ws,opp,true));
    rdCol3='<div class="ml-rd-col ml-rd-col-3"><div class="ml-card ml-rd-card ml-rd-mgr-card">'+
     '<div class="ml-cardhead ml-rd-cardhead">'+
      '<span class="ml-cardhead-title is-blue">'+esc(opp?.team||'Selected Team')+'</span>'+
      '<div class="ml-rd-head-actions">'+
       '<button type="button" class="ml-toggle ml-rd-pitch-pill" aria-pressed="'+(ML.pitchOpp?'true':'false')+'" onclick="ML.pitchOpp=!ML.pitchOpp;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button>'+
       '<button type="button" class="ml-rd-icon-btn'+(isSaved?' is-on':'')+'" onclick="mlToggleSavedRival('+(opp?.id||0)+')" title="Bookmark rival" aria-label="Bookmark rival">'+(isSaved?'★':'☆')+'</button>'+
       '<button type="button" class="ml-rd-outline-btn" onclick="mlInviteRival('+(opp?.id||0)+')">Invite</button>'+
      '</div>'+
     '</div>'+
     mlRdTeamMetaHtml(opp,activeGw)+
     '<div class="'+(ML.pitchOpp?'ml-pitch-scroll':'ml-rd-mgr-body')+'">'+rdOppBody+'</div>'+
    '</div></div>';
   }
  }
  let h2hStripHtml='';
  if(ML.rightTab==='opponent'&&my&&opp){
   const myNet=Number(my.gw_net),oppNet=Number(opp.gw_net);
   const h2hDelta=(Number.isFinite(myNet)&&Number.isFinite(oppNet))?(myNet-oppNet):null;
   const dCls=h2hDelta==null?'':(h2hDelta>0?'is-pos':h2hDelta<0?'is-neg':'is-even');
   const dLabel=h2hDelta==null?'—':(h2hDelta>0?('+'+h2hDelta+' pts ahead'):h2hDelta<0?(h2hDelta+' pts behind'):'All Square');
   const mySet=new Set((my.players||[]).map(p=>Number(p.id)));
   const oppSet=new Set((opp.players||[]).map(p=>Number(p.id)));
   const diffCount=(my.players||[]).filter(p=>!oppSet.has(Number(p.id))).length;
   const sharedCount=(my.players||[]).filter(p=>oppSet.has(Number(p.id))).length;
   const myCap=(my.players||[]).find(p=>p.armband==='C');
   const oppCap=(opp.players||[]).find(p=>p.armband==='C');
   const sameCap=myCap&&oppCap&&Number(myCap.id)===Number(oppCap.id);
   const totGap=(my.total_points!=null&&opp.total_points!=null)?(Number(my.total_points)-Number(opp.total_points)):null;
   h2hStripHtml='<div class="ml-rd-h2h-strip">'+
    '<div class="ml-rd-h2h-metrics">'+
     '<span class="ml-rd-h2h-pill '+dCls+'">GW H2H: <b>'+esc(dLabel)+'</b></span>'+
     (totGap!=null?'<span class="ml-rd-h2h-pill '+(totGap>=0?'is-pos':'is-neg')+'">Overall Gap: <b>'+mlSigned(totGap)+' pts</b></span>':'')+
     '<span class="ml-rd-h2h-pill">Shared: <b>'+sharedCount+'/15</b> · Diffs: <b>'+diffCount+'</b></span>'+
     (myCap&&oppCap?'<span class="ml-rd-h2h-pill '+(sameCap?'':'is-split')+'">Captains: <b>'+esc(myCap.name)+'</b> vs <b>'+esc(oppCap.name)+'</b>'+(sameCap?' (Matched)':' (Split)')+'</span>':'')+
    '</div>'+
    '<button type="button" class="ml-rd-diff-toggle'+(ML.diffOnly?' is-on':'')+'" onclick="ML.diffOnly=!ML.diffOnly;mlDraw()" title="Filter squad tables to differential players not owned by the other manager">'+(ML.diffOnly?'Showing Differentials ('+diffCount+')':'Show Differentials Only ('+diffCount+')')+'</button>'+
   '</div>';
  }
  const rdAdviceHtml=ML.rightTab==='opponent'?mlXyAdviceHtml(ws):'';
  const rdLowerHtml=ML.rightTab==='opponent'?('<div class="ml-rd-lower-grid">'+mlRdLiveUpdatesHtml(ws)+mlRdFixturesHtml(ws)+'</div>'):'';
  let rdMidHtml='';
  if(ML.rightTab==='opponent'){
   rdMidHtml=rdCol2+rdCol3;
  }else if(ML.rightTab==='month'){
   rdMidHtml='<div class="ml-rd-col-span2">'+mlMonthlyScoresHtml(ws)+'</div>';
  }else if(ML.rightTab==='stats'){
   rdMidHtml='<div class="ml-rd-col-span2">'+mlStatsTabHtml(ws)+'</div>';
  }else{
   rdMidHtml='<div class="ml-rd-col-span2">'+mlExtraTabHtml(ws,ML.rightTab)+'</div>';
  }
  return '<div class="ml-panel ml-rd-panel"><div class="ml-ws'+wsCls+'">'+topBar+h2hStripHtml+'<div class="ml-rd-grid-wrap"><div class="ml-rd-grid'+(ML.rightTab==='opponent'?'':' is-tab')+'">'+rdCol1+rdMidHtml+'</div></div>'+rdAdviceHtml+rdLowerHtml+'</div></div>';
 }
 if(mlxy){
  const mobTeamMeta=tm=>{
   if(!tm)return '';
   const denom=mlPlayersLeftDenom(tm.chip);
   const toStartN=Number(tm.to_start??0);
   const chipHtml=tm.chip?mlChipBadgeHtml(tm.chip,tm.id,activeGw,true):'';
   const trTxt=tm.chip&&(tm.chip.startsWith('WC')||tm.chip.startsWith('FH'))?tm.chip.slice(0,2):(tm.transfers_count>0?(tm.transfers_count+(tm.hits?(' (-'+tm.hits+')'):'')):'0');
   return '<div class="ml-mob-only ml-mob-tmeta">'+
    '<button type="button" class="ml-mob-tm-btn is-mgr" onclick="mlOpenManagerPopup('+tm.id+')">'+esc(tm.manager||'Manager')+'</button>'+
    '<span class="ml-mob-tm-pill">GW <b>'+mlFmtNum(tm.gw_net)+'</b></span>'+
    '<span class="ml-mob-tm-pill">Tot <b>'+mlFmtNum(tm.total_points)+'</b></span>'+
    '<button type="button" class="ml-mob-tm-btn" onclick="mlOpenRankHistoryModal('+tm.id+')">OR <b>'+mlFmtCompact(tm.live_rank)+'</b></button>'+
    '<button type="button" class="ml-mob-tm-btn" onclick="mlOpenTransfersModal('+tm.id+')">TR <b>'+esc(trTxt)+'</b></button>'+
    '<button type="button" class="ml-mob-tm-btn" onclick="mlOpenPlayersLeftModal('+tm.id+')">Left <b>'+toStartN+'/'+denom+'</b></button>'+
    chipHtml+
   '</div>';
  };
  const myTeamCard='<div class="ml-mlb-col"><div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+esc(my?.team||'My Team')+(my?.manager?'<span class="ml-mlb-card-sub">· '+esc(my.manager)+'</span>':'')+'</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchSelf?'true':'false')+'" onclick="ML.pitchSelf=!ML.pitchSelf;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+mobTeamMeta(my)+
   '<div class="'+(ML.pitchSelf?'ml-pitch-scroll':'ml-roster-scroll')+'">'+myBodyRaw+'</div>'+
  '</div></div>';
  let oppTeamCard='';
  if(ML.rightTab==='opponent'){
   if(!ML.opponentId){
    oppTeamCard='<div class="ml-mlb-col"><div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">Select Rival</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchOpp?'true':'false')+'" onclick="ML.pitchOpp=!ML.pitchOpp;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div><div class="ml-empty-opp">Click on a team from the League Table or choose from the Team selector above to inspect their squad.</div></div></div>';
   }else if(ML.opponentLoading&&!opp){
    oppTeamCard='<div class="ml-mlb-col"><div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">Loading team…</span></div><div class="ml-empty-opp">Fetching selected manager squad and stats…</div></div></div>';
   }else{
    const oppBodyXy=ML.pitchOpp?mlPitchViewHtml(opp):mlRosterTableHtml(opp?.players,mlac,mlat,opp);
    oppTeamCard='<div class="ml-mlb-col"><div class="ml-card"><div class="ml-cardhead"><span class="ml-cardhead-title">'+esc(opp?.team||'Selected Team')+(opp?.manager?'<span class="ml-mlb-card-sub">· '+esc(opp.manager)+'</span>':'')+'</span><button type="button" class="ml-toggle" aria-pressed="'+(ML.pitchOpp?'true':'false')+'" onclick="ML.pitchOpp=!ML.pitchOpp;mlDraw()"><span>Pitch View</span><span class="ml-switch" aria-hidden="true"></span></button></div>'+mobTeamMeta(opp)+
     '<div class="'+(ML.pitchOpp?'ml-pitch-scroll':'ml-roster-scroll')+'">'+oppBodyXy+'</div>'+
    '</div></div>';
   }
  }
  const monthCard=mlMonthlyScoresHtml(ws);
  const upperXy=ML.rightTab==='opponent'
   ?('<div class="ml-xy-upper">'+myTeamCard+oppTeamCard+monthCard+'</div>')
   :('<div class="ml-xy-upper is-tab"><div class="ml-mlb-view-full">'+rContent+'</div>'+monthCard+'</div>');
  const oppThreatsCount=(opp?.other_important||[]).length;
  const activeSub=(ML.selfSubTab==='opp'&&(!opp||!oppThreatsCount))?'important':ML.selfSubTab;
  const rivalMode=activeSub==='suggest'?'suggest':'important';
  const rivalRows=activeSub==='suggest'?ws?.transfer_suggestions:(activeSub==='opp'?opp?.other_important:(my?.other_important||[]).slice(0,8));
  const rivalCardCls=(activeSub==='suggest'?'is-suggest':'is-threat')+(activeSub==='important'&&ws?.mini_league_advice?' has-adv':'');
  const rivalBadge=activeSub==='suggest'?'VORTEX xPts Targets':(activeSub==='opp'?(esc(opp?.team||'Opponent')+' Non-Owned'):'My Non-Owned Impact');
  const adviceBlock=activeSub==='important'?mlXyAdviceHtml(ws):'';
  const rivalCard='<div class="ml-mlb-extras-card ml-xy-rival-card '+rivalCardCls+'"><div class="ml-mlb-extras-head"><div class="ml-mlb-subtabs">'+
   '<button type="button" data-dock="threat" class="ml-mlb-subtab '+(activeSub==='important'?'is-on':'')+'" onclick="ML.selfSubTab=\'important\';mlDraw()">Rival Threats ('+myThreatsCount+')</button>'+
   '<button type="button" data-dock="suggest" class="ml-mlb-subtab '+(activeSub==='suggest'?'is-on':'')+'" onclick="ML.selfSubTab=\'suggest\';mlDraw()">Suggested Moves ('+mySuggestCount+')</button>'+
   (opp?'<button type="button" data-dock="opp" class="ml-mlb-subtab '+(activeSub==='opp'?'is-on':'')+'" onclick="ML.selfSubTab=\'opp\';mlDraw()">Opp Threats ('+oppThreatsCount+')</button>':'')+
  '</div><span class="ml-mlb-extras-badge">'+rivalBadge+'</span></div><div class="ml-mlb-extras-body">'+mlBottomExtrasHtml(rivalRows,rivalMode,false,false)+adviceBlock+'</div></div>';
  const lowerXy='<div class="ml-xy-lower">'+rivalCard+feedHtml+'</div>';
  const boardXy='<div class="ml-xy-board'+(ML.rightTab==='opponent'?'':' is-tab')+'">'+standingsCard+'<div class="ml-xy-right">'+upperXy+lowerXy+'</div></div>';
  return '<div class="ml-panel ml-mlb-panel"><div class="ml-ws'+wsCls+'">'+topBar+mlH2hBannerHtml(my,opp,activeGw)+boardXy+'</div></div>';
 }
 if(mlac){
  const col4='<div class="ml-mlb-col-4">'+mlMonthlyScoresHtml(ws)+feedHtml+'</div>';
  const mainView=ML.rightTab==='opponent'
   ?('<div class="ml-mlb-upper is-ac">'+standingsCard+myCol+rightCol+col4+'</div>')
   :('<div class="ml-mlb-upper is-tab is-ac">'+standingsCard+'<div class="ml-mlb-view-full">'+rContent+'</div>'+col4+'</div>');
  return '<div class="ml-panel ml-mlb-panel"><div class="ml-ws'+wsCls+'">'+topBar+mlH2hBannerHtml(my,opp,activeGw)+mainView+'</div></div>';
 }
 if(mlb){
  const mainView=ML.rightTab==='opponent'
   ?('<div class="ml-mlb-upper">'+standingsCard+myCol+rightCol+'</div>')
   :('<div class="ml-mlb-upper is-tab">'+standingsCard+'<div class="ml-mlb-view-full">'+rContent+'</div></div>');
  const lowerSection='<div class="ml-mlb-lower"><div class="ml-mlb-lower-pair">'+mlMonthlyScoresHtml(ws)+feedHtml+'</div></div>';
  return '<div class="ml-panel ml-mlb-panel"><div class="ml-ws is-mlb">'+topBar+mlH2hBannerHtml(my,opp,activeGw)+mainView+lowerSection+'</div></div>';
 }
 if(mla){
  const arena='<div class="ml-zone-arena">'+mlH2hBannerHtml(my,opp,activeGw)+'<div class="ml-arena-split">'+myCol+rightCol+'</div></div>';
  return '<div class="ml-panel ml-mla-panel"><div class="ml-ws is-mla">'+topBar+'<div class="ml-ws-grid is-mla">'+standingsHtml+arena+railCol+'</div></div></div>';
 }
 return '<div class="ml-panel"><div class="ml-ws">'+topBar+'<div class="ml-ws-grid">'+standingsHtml+myCol+rightCol+railCol+'</div></div></div>';
}
const ML_HERO_CROWN='<svg class="ml-hero-crown" viewBox="0 0 32 26" fill="currentColor" aria-hidden="true"><path d="M3 19.5L1.2 6.8a1.1 1.1 0 0 1 1.85-.94l6.25 5.45 5.64-8.45a1.25 1.25 0 0 1 2.12 0l5.64 8.45 6.25-5.45a1.1 1.1 0 0 1 1.85.94L29 19.5H3zm1 2.5h24a1.2 1.2 0 0 1 0 2.4H4a1.2 1.2 0 0 1 0-2.4zm12-10.2l-2.3 3.2 2.3 2.5 2.3-2.5-2.3-3.2z"/></svg>';
const ML_ICON_USERS='<span class="ml-hicon ml-hicon-users" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg></span>';
const ML_ICON_GLOBE='<span class="ml-hicon ml-hicon-globe" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19"/><path d="M12 2.5a14.5 14.5 0 0 1 0 19 14.5 14.5 0 0 1 0-19z"/></svg></span>';
const ML_ICON_TREND='<span class="ml-hicon ml-hicon-trend" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg></span>';
function mlFormatLabel(label){
 const s=String(label||'');
 const sep=' — ';
 const idx=s.indexOf(sep);
 if(idx>0)return esc(s.slice(0,idx))+' <span class="ml-btn-sub">— '+esc(s.slice(idx+sep.length))+'</span>';
 const dash=s.match(/^(.+?)\s+-\s+((?:https?:\/\/|www\.)\S.*)$/i);
 if(dash)return esc(dash[1])+' <span class="ml-btn-sub">— '+esc(dash[2])+'</span>';
 return esc(s);
}
function mlLeagueBtn(category,key,label,leagueId='',leagueKind='',featured=false){
 return '<button type="button" class="ml-league-btn'+(featured?' is-featured':'')+'" data-ml-category="'+esc(category)+'" data-ml-key="'+esc(key)+'" data-ml-label="'+esc(label)+'" data-ml-league-id="'+esc(leagueId)+'" data-ml-league-kind="'+esc(leagueKind)+'" onclick="mlOpenTarget(this)"><span class="ml-btn-dot" aria-hidden="true"></span><span>'+mlFormatLabel(label)+'</span><span class="ml-btn-chev" aria-hidden="true">›</span></button>';
}
let mlTitleObs=null;
function mlSyncPageTitle(){
 if(!window.VX_MINILEAGUE_FIX_B)return;
 const root=$('#minileague');
 const wt=document.getElementById('vxWorkspaceTitle');
 if(wt&&!mlTitleObs){
  mlTitleObs=new MutationObserver(()=>{
   if($('#minileague')?.classList.contains('active')&&wt.textContent!=='MINI-LEAGUES')wt.textContent='MINI-LEAGUES';
  });
  mlTitleObs.observe(wt,{childList:true,characterData:true,subtree:true});
 }
 if(!root?.classList.contains('active'))return;
 if(wt&&wt.textContent!=='MINI-LEAGUES')wt.textContent='MINI-LEAGUES';
}
function mlDraw(){
 const root=$('#minileague');if(!root?.classList.contains('active'))return;
 mlSyncPageTitle();
 if(window.VX_MINILEAGUE_FIX_B)requestAnimationFrame(mlSyncPageTitle);
 const wasSearch=document.activeElement?.id==='mlWsSearch';
 const selStart=wasSearch?document.activeElement.selectionStart:null;
 if(ML.view==='workspace'&&ML.target){
  root.innerHTML=mlWorkspaceHtml();
  if(wasSearch){
   const el=$('#mlWsSearch');
   if(el){el.focus();try{if(selStart!=null)el.setSelectionRange(selStart,selStart)}catch(_){}}
  }
  return;
 }
 const joined=mlJoinedLeagues();
 let yourLeaguesHtml='';
 if(!ML.owner){
  yourLeaguesHtml='<div class="ml-connect-row"><p class="ml-empty-note">Connect your FPL Manager ID to list your private mini-leagues.</p><input id="mlMid" class="input" inputmode="numeric" placeholder="FPL Manager ID" aria-label="FPL Manager ID" onkeydown="if(event.key===\'Enter\')mlConnectManager()"><button type="button" class="ml-connect-btn" onclick="mlConnectManager()">Connect ID</button></div>';
 }else if(ML.busy&&!ML.dir){
  yourLeaguesHtml='<p class="ml-empty-note" role="status">Loading your leagues…</p>';
 }else if(ML.error&&!ML.dir){
  yourLeaguesHtml='<div class="ml-connect-row"><p class="ml-empty-note" role="alert">'+esc(ML.error)+'</p><button type="button" class="ml-league-btn" onclick="mlDirectory(true)"><span class="ml-btn-dot" aria-hidden="true"></span><span>Retry loading leagues</span><span class="ml-btn-chev" aria-hidden="true">↻</span></button></div>';
 }else if(joined.length){
  yourLeaguesHtml='<div class="ml-btn-list">'+joined.map(x=>mlLeagueBtn('league',x.kind+'_'+x.id,x.name,x.id,x.kind)).join('')+'</div>';
 }else{
  yourLeaguesHtml='<p class="ml-empty-note">No joined mini-leagues found for this Manager ID.</p>';
 }
 const leftCol='<div class="ml-col ml-col-left">'+
  '<div class="ml-group"><h3 class="ml-subheading" data-ml-group="your"><span class="ml-hicon"><span class="ml-hicon-dot" aria-hidden="true"></span></span><span>PRIVATE MINI-LEAGUES</span></h3>'+yourLeaguesHtml+'</div>'+
  '<div class="ml-group"><h3 class="ml-subheading" data-ml-group="special">'+ML_ICON_USERS+'<span>INVITATIONAL &amp; CREATOR LEAGUES</span></h3><div class="ml-btn-list">'+mlLeagueBtn('special','content_creators','Content Creators — Active YouTube & Social Media FPL Creators','content_creators','classic')+'</div></div>'+
  '<div class="ml-group"><h3 class="ml-subheading" data-ml-group="general">'+ML_ICON_GLOBE+'<span>GLOBAL &amp; REGIONAL LEAGUES</span></h3><div class="ml-btn-list">'+mlLeagueBtn('general','overall','Overall Standings','314','classic')+mlLeagueBtn('general','usa','United States (USA)','249','classic')+'</div></div>'+
 '</div>';
 const rightCol='<div class="ml-col ml-col-right">'+
  '<div class="ml-group"><h3 class="ml-subheading" data-ml-group="overall">'+ML_ICON_TREND+'<span>GLOBAL RANK BENCHMARKS</span></h3><div class="ml-btn-list">'+ML_TIER_ITEMS.map(([k,label])=>mlLeagueBtn('tier',k,label,k,'classic',k==='top_1000')).join('')+'</div></div>'+
 '</div>';
 const hero='<div class="ml-hero"><div class="ml-hero-eyebrow">WELCOME TO THE ELITE TIER</div><div class="ml-hero-title-row"><div class="ml-hero-brand"><img class="ml-hero-logo" src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX" width="2172" height="724" decoding="async"></div>'+ML_HERO_CROWN+'</div><p class="ml-hero-sub">Mini-League Intelligence &amp; Comparative Rank Analytics</p></div>';
 root.innerHTML='<div class="ml-panel ml-landing">'+hero+'<div class="ml-columns-layout">'+leftCol+rightCol+'</div></div>';
}
'''


# Use the existing site glyphs consistently.
CHIP_DISPLAY_JS = r'''
function vxChipMark(code){
 const glyph={BB:'▥',TC:'3×',FH:'⚡',WC:'↻'},s=document.createElement('span');
 s.className='vx-chip-mark';s.dataset.chip=code;s.setAttribute('aria-hidden','true');s.textContent=glyph[code];return s
}
function vxDecorateChipLabels(root){
 if(!root||root.nodeType!==1||root.closest('.vx-chip-mark,script,style,select,textarea,input,[contenteditable]'))return;
 const names={'bench boost':'BB','benchboost':'BB','triple captain':'TC','free hit':'FH','wildcard':'WC','wild card':'WC'};
 const direct='button,b,strong,span,small,th,td,h2,h3,h4,label,.ml-kpi';
 const nodes=[...(root.matches(direct)?[root]:[]),...root.querySelectorAll(direct)];
 for(const el of nodes){
  if(el.closest('.vx-chip-mark,script,style,select,textarea,input,[contenteditable]')||el.querySelector('.vx-chip-mark'))continue;
  if(el.classList.contains('chipGlyph')){
   const c=({'▥':'BB','3×':'TC','⚡':'FH','↻':'WC'})[el.textContent.trim()];
   if(c)el.replaceChildren(vxChipMark(c));continue
  }
  if(el.closest('.ml-name,.ml-pname,.ml-pcard-name,.ml-st-team,.ml-stat-tbl,.rv-watch-identity,.rv-identity,.vxPlayer,.pCard,.mp-profile'))continue;
  if(el.closest('.homeChip,.plannerChip'))continue;
  if(!el.closest('#chips,#manualplan,#planner,#rivals,#minileague,#modalBody,#rvHistorical,#pitch'))continue;
  const t=[...el.childNodes].find(n=>n.nodeType===3&&n.textContent.trim());
  if(!t)continue;
  const raw=t.textContent.trim(),match=raw.match(/^(bench boost|benchboost|triple captain|free hit|wildcard|wild card)(?=$|\s*[·:–-]|\s+GW\s*\d)/i);
  const short=el.matches('button')&&/\bmpChip\(/.test(el.getAttribute('onclick')||'')&&/^(BB|TC|FH|WC)$/.test(raw)?raw:null;
  const code=short||(match?names[match[1].toLowerCase()]:null);
  if(code)el.insertBefore(vxChipMark(code),t);
 }
}
const vxChipQueue=new Set();let vxChipRaf=0;
function vxFlushChips(){
 vxChipRaf=0;
 for(const el of [...vxChipQueue]){
  vxChipQueue.delete(el);
  if(el.isConnected&&!el.closest('#vxShareDialog,#vxShareStage,.vx-chip-mark'))vxDecorateChipLabels(el);
 }
}
const vxChipObserver=new MutationObserver(records=>{
 for(const record of records){
  const tgt=record.target?.nodeType===1?record.target:record.target?.parentElement;
  if(!tgt||tgt.closest('#vxShareDialog,#vxShareStage,.vx-chip-mark,#vxInsightsStatsPanel,#vxForecastPanel,#players,#ownership,#prices,#injuries,#press,#videos,#fixtureinsights,#insights,#settings,#teamMatrix')||!tgt.closest('#chips,#manualplan,#planner,#rivals,#minileague,#modalBody,#rvHistorical,#pitch'))continue;
  for(const n of record.addedNodes){
   if(!n||n.nodeType!==1)continue;
   if(!n.closest('.vx-chip-mark,#vxShareDialog,#vxShareStage,#teamMatrix'))vxChipQueue.add(n);
  }
 }
 if(vxChipQueue.size&&!vxChipRaf)vxChipRaf=requestAnimationFrame(vxFlushChips);
});
vxDecorateChipLabels(document.body);
const vxChipRoot=document.querySelector('main.shell')||document.body;
vxChipObserver.observe(vxChipRoot,{childList:true,subtree:true});
'''
