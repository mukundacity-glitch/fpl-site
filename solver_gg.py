"""Fast, legal 1-10 GW FPL transfer solver for Task GG (POST /api/solver/run).

Uses the app's real canonical player projections and enforces official FPL rules:
- 15-player squad (2 GKP, 5 DEF, 5 MID, 3 FWD), max N per club (default 3)
- Live selling prices vs buy prices, ITB >= 0, rolled FTs capped at 5
- Optimal Starting XI (valid formation), Captain (2x / TC 3x), VC, Bench order
- Wildcard (WC), Free Hit (FH with automatic revert), Bench Boost (BB), Triple Captain (TC)
- Time-bounded beam search returning up to 3 distinct legal plans
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from typing import Any

import availability_horizon

POS_ID_TO_CODE = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
POS_CODE_TO_ID = {"GKP": 1, "GK": 1, "DEF": 2, "MID": 3, "FWD": 4}
REQUIRED_COUNTS = {1: 2, 2: 5, 3: 5, 4: 3}
CHIP_KEY_TO_SHORT = {
    "wildcard": "WC",
    "freeHit": "FH",
    "benchBoost": "BB",
    "tripleCaptain": "TC",
}
CHIP_SHORT_NAMES = {
    "WC": "Wildcard",
    "FH": "Free Hit",
    "BB": "Bench Boost",
    "TC": "Triple Captain",
}
HIT_COST = 4.0
MAX_FTS = 5


class SolverValidationError(ValueError):
    """Raised when the solver request contains invalid or conflicting rules."""


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        f = float(v)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return default


def _norm_chip_short(v: Any) -> str | None:
    s = str(v or "").strip().upper()
    if s in ("WC", "WILDCARD"):
        return "WC"
    if s in ("FH", "FREEHIT", "FREE HIT", "FREE_HIT"):
        return "FH"
    if s in ("BB", "BENCHBOOST", "BENCH BOOST", "BBOOST", "BENCH_BOOST"):
        return "BB"
    if s in ("TC", "TRIPLECAPTAIN", "TRIPLE CAPTAIN", "3XC", "TRIPLE_CAPTAIN"):
        return "TC"
    return None


def _player_buy_price(p: dict[str, Any]) -> float:
    if p.get("price") is not None:
        val = _safe_float(p.get("price"), 0.0)
        if val > 0:
            return round(val, 1)
    if p.get("price_tenths") is not None:
        val = _safe_float(p.get("price_tenths"), 0.0) / 10.0
        if val > 0:
            return round(val, 1)
    return 0.0


def _best_xi_and_bench(
    squad_ids: list[int],
    p_by_id: dict[int, dict[str, Any]],
    gw_idx: int,
    xpts_fn,
    chip: str | None = None,
    bench_weight: float = 0.05,
) -> tuple[list[int], list[int], int, int, float, float]:
    """Select legal optimal Starting XI, ordered bench, C, VC, gross xPts, and objective xPts."""
    gks = [pid for pid in squad_ids if p_by_id[pid]["pos_id"] == 1]
    defs = [pid for pid in squad_ids if p_by_id[pid]["pos_id"] == 2]
    mids = [pid for pid in squad_ids if p_by_id[pid]["pos_id"] == 3]
    fwds = [pid for pid in squad_ids if p_by_id[pid]["pos_id"] == 4]

    key_fn = lambda pid: (xpts_fn(pid, gw_idx), p_by_id[pid]["xmins"], -pid)
    gks.sort(key=key_fn, reverse=True)
    defs.sort(key=key_fn, reverse=True)
    mids.sort(key=key_fn, reverse=True)
    fwds.sort(key=key_fn, reverse=True)

    # Start with minimum legal formation: 1 GK, 3 DEF, 2 MID, 1 FWD
    xi: list[int] = []
    if gks:
        xi.append(gks[0])
    xi.extend(defs[:3])
    xi.extend(mids[:2])
    xi.extend(fwds[:1])

    remaining_out = []
    remaining_out.extend(defs[3:])
    remaining_out.extend(mids[2:])
    remaining_out.extend(fwds[1:])
    remaining_out.sort(key=key_fn, reverse=True)

    need = max(0, 11 - len(xi))
    xi.extend(remaining_out[:need])
    xi_set = set(xi)

    gk_bench = [pid for pid in gks if pid not in xi_set]
    out_bench = [pid for pid in squad_ids if pid not in xi_set and p_by_id[pid]["pos_id"] != 1]
    out_bench.sort(key=key_fn, reverse=True)
    bench = gk_bench + out_bench

    xi_sorted = sorted(xi, key=key_fn, reverse=True)
    cap_id = xi_sorted[0] if xi_sorted else (squad_ids[0] if squad_ids else 0)
    vc_id = xi_sorted[1] if len(xi_sorted) > 1 else cap_id

    xi_pts = sum(xpts_fn(pid, gw_idx) for pid in xi)
    cap_pts = xpts_fn(cap_id, gw_idx) if cap_id else 0.0
    bench_pts = sum(xpts_fn(pid, gw_idx) for pid in bench)

    mult = 2.0 if chip == "TC" else 1.0  # extra beyond 1x base already in xi_pts
    gross_xpts = xi_pts + mult * cap_pts + (bench_pts if chip == "BB" else 0.0)
    obj_xpts = gross_xpts + (0.0 if chip == "BB" else bench_weight * bench_pts)

    return xi, bench, cap_id, vc_id, round(gross_xpts, 2), obj_xpts


def _normalize_player_pool(
    raw_players: list[dict[str, Any]],
    start_gw: int,
    horizon: int,
    risk_mode: str,
    gw_deadlines: dict[Any, Any] | None = None,
    xmins_overrides: dict[int, float] | None = None,
) -> tuple[dict[int, dict[str, Any]], list[int]]:
    """Build compact player index aligned to [start_gw .. start_gw + horizon - 1]."""
    gws = [start_gw + i for i in range(horizon)]
    p_by_id: dict[int, dict[str, Any]] = {}
    overrides = xmins_overrides or {}

    for raw in raw_players:
        pid = _safe_int(raw.get("id"), 0)
        if pid <= 0:
            continue
        pos_id = _safe_int(raw.get("element_type"), 0)
        if pos_id not in REQUIRED_COUNTS:
            pos_id = POS_CODE_TO_ID.get(str(raw.get("position") or "").upper(), 0)
        if pos_id not in REQUIRED_COUNTS:
            continue

        weeks_raw = raw.get("weeks") or []
        by_gw: dict[int, dict[str, Any]] = {}
        for idx, w in enumerate(weeks_raw):
            if not isinstance(w, dict):
                continue
            wgw = _safe_int(w.get("gw"), start_gw + idx)
            by_gw[wgw] = w

        own = _safe_float(raw.get("selected_by_percent"), 5.0)
        own = max(0.0, min(100.0, own))
        if risk_mode == "safe":
            own_mult = 1.0 + min(0.06, (own - 15.0) * 0.0012)
        elif risk_mode == "aggressive":
            own_mult = 1.0 + max(-0.04, min(0.08, (20.0 - own) * 0.0022))
        else:
            own_mult = 1.0

        status = str(raw.get("status") or "a").lower()
        ov_mins = overrides.get(pid)
        avail_res = availability_horizon.apply_horizon_availability_to_player(
            raw, start_gw, horizon, gw_deadlines=gw_deadlines, xmins_override=ov_mins
        )
        adj_weeks = avail_res["weeks"]
        avail_factors = (
            [_safe_float(aw.get("avail"), 0.0) for aw in adj_weeks]
            if ov_mins is not None
            else avail_res["factors"]
        )
        avail_flag = avail_res["flag"]

        base_xpts: list[float] = []
        adj_xpts: list[float] = []
        xmins_by_gw: list[float] = []
        fixtures_meta: list[list[dict[str, Any]]] = []

        for i, gw in enumerate(gws):
            w = by_gw.get(gw)
            if w is None and i < len(weeks_raw) and isinstance(weeks_raw[i], dict):
                w = weeks_raw[i]
            aw = adj_weeks[i] if i < len(adj_weeks) else {"xpts": 0.0, "xmins": 0.0, "avail": 0.0}
            xp = max(0.0, _safe_float(aw.get("xpts"), 0.0))
            base_xpts.append(xp)
            adj_xpts.append(xp * own_mult)
            xmins_by_gw.append(_safe_float(aw.get("xmins"), 0.0))

            fxs = []
            for fx in ((w or {}).get("fixtures") or []):
                if isinstance(fx, dict):
                    fxs.append({
                        "opp": str(fx.get("opp_short") or ""),
                        "home": bool(fx.get("home")),
                        "fdr": round(_safe_float(fx.get("fdr"), 3.0), 1),
                    })
            fixtures_meta.append(fxs)

        price = _player_buy_price(raw)
        xmins = xmins_by_gw[0] if xmins_by_gw else _safe_float(raw.get("xmins"), 0.0)
        avail = avail_factors[0] if avail_factors else 1.0

        p_by_id[pid] = {
            "id": pid,
            "name": str(raw.get("name") or raw.get("web_name") or f"#{pid}"),
            "club": str(raw.get("team_short") or raw.get("club") or "").upper(),
            "team_id": _safe_int(raw.get("team_id") or raw.get("team"), 0),
            "pos_id": pos_id,
            "pos": POS_ID_TO_CODE[pos_id],
            "price": price if price > 0 else 4.0,
            "own": own,
            "status": status,
            "avail": avail,
            "avail_factors": avail_factors,
            "availability_flag": avail_flag,
            "xmins": xmins,
            "xmins_by_gw": xmins_by_gw,
            "base_xpts": base_xpts,
            "adj_xpts": adj_xpts,
            "fixtures": fixtures_meta,
            "horizon_xpts": sum(base_xpts),
        }

    return p_by_id, gws


def _validate_and_parse(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise SolverValidationError("Solver request body must be a JSON object.")

    start_gw = _safe_int(payload.get("startGw"), 1)
    if not (1 <= start_gw <= 38):
        raise SolverValidationError("startGw must be between 1 and 38.")

    horizon = _safe_int(payload.get("horizonGws"), 5)
    if not (1 <= horizon <= 10):
        raise SolverValidationError("horizonGws must be between 1 and 10.")
    horizon = min(horizon, 38 - start_gw + 1)
    valid_gws = set(range(start_gw, start_gw + horizon))

    raw_squad = payload.get("squad")
    if not isinstance(raw_squad, list) or len(raw_squad) != 15:
        raise SolverValidationError("Squad must contain exactly 15 players.")

    squad_entries = []
    seen_ids = set()
    for item in raw_squad:
        if not isinstance(item, dict):
            raise SolverValidationError("Each squad entry must be an object.")
        pid = _safe_int(item.get("playerId") or item.get("id"), 0)
        if pid <= 0 or pid in seen_ids:
            raise SolverValidationError("Squad contains invalid or duplicate player IDs.")
        seen_ids.add(pid)
        sell_price = _safe_float(item.get("sellPrice"), -1.0)
        buy_price = _safe_float(item.get("buyPrice"), -1.0)
        squad_entries.append({
            "playerId": pid,
            "position": str(item.get("position") or "").upper(),
            "club": str(item.get("club") or "").upper(),
            "buyPrice": buy_price if buy_price > 0 else None,
            "sellPrice": sell_price if sell_price > 0 else None,
            "locked": bool(item.get("locked")),
        })

    bank = max(0.0, round(_safe_float(payload.get("bank"), 0.0), 1))
    free_transfers = max(0, min(MAX_FTS, _safe_int(payload.get("freeTransfers"), 1)))

    used_raw = payload.get("chipsAlreadyUsedThisHalf") or []
    used_chips = {c for c in (_norm_chip_short(x) for x in used_raw) if c}

    strategy = payload.get("strategy") if isinstance(payload.get("strategy"), dict) else {}
    risk_mode = str(strategy.get("riskMode") or "balanced").lower()
    if risk_mode not in ("safe", "balanced", "aggressive"):
        risk_mode = "balanced"

    hit_allowance = str(strategy.get("hitAllowance") or "smart").lower()
    if hit_allowance not in ("none", "smart", "max1", "max2"):
        hit_allowance = "smart"
    max_hits_per_gw = 0 if hit_allowance == "none" else (1 if hit_allowance == "max1" else (2 if hit_allowance == "max2" else 2))

    ft_roll_bonus_raw = str(strategy.get("ftRollBonus") or "low").lower()
    ft_roll_bonus = {"off": 0.0, "low": 0.9, "medium": 1.8}.get(ft_roll_bonus_raw, 0.9)
    bench_weight = max(0.0, min(0.15, _safe_float(strategy.get("benchWeight"), 0.05)))

    chips_in = payload.get("chips") if isinstance(payload.get("chips"), dict) else {}
    chips_mode = str(chips_in.get("mode") or "none").lower()
    chip_plan: dict[str, dict[str, Any]] = {}
    manual_gw_owner: dict[int, str] = {}
    for key, short in CHIP_KEY_TO_SHORT.items():
        cfg = chips_in.get(key) if isinstance(chips_in.get(key), dict) else {}
        status = str(cfg.get("status") or "off").lower()
        if chips_mode == "none":
            status = "off"
        elif chips_mode == "auto" and status == "off":
            # Respect explicit off per chip; only use auto if requested on chip
            status = "off"
        if status not in ("off", "manual", "auto"):
            status = "off"
        gw_val = _safe_int(cfg.get("gw"), 0) or None
        if status != "off" and short in used_chips:
            raise SolverValidationError(
                f"{CHIP_SHORT_NAMES[short]} ({short}) has already been used this half-season."
            )
        if status == "manual":
            if gw_val not in valid_gws:
                raise SolverValidationError(
                    f"{CHIP_SHORT_NAMES[short]} ({short}) must be scheduled between GW{start_gw} and GW{start_gw + horizon - 1}."
                )
            if gw_val in manual_gw_owner:
                other = manual_gw_owner[gw_val]
                raise SolverValidationError(
                    f"Chip conflict: {CHIP_SHORT_NAMES[other]} ({other}) and {CHIP_SHORT_NAMES[short]} ({short}) are both set to GW{gw_val}. Pick different gameweeks."
                )
            manual_gw_owner[gw_val] = short
        chip_plan[short] = {"status": status, "gw": gw_val if status == "manual" else None}

    rules = payload.get("rules") if isinstance(payload.get("rules"), dict) else {}
    hold_ids = {_safe_int(x, 0) for x in (rules.get("holdPlayerIds") or []) if _safe_int(x, 0) > 0}
    for e in squad_entries:
        if e["locked"]:
            hold_ids.add(e["playerId"])

    force_sell: list[dict[str, Any]] = []
    force_sell_ids: set[int] = set()
    for item in (rules.get("forceSell") or []):
        if isinstance(item, dict):
            pid = _safe_int(item.get("playerId"), 0)
            by_gw = _safe_int(item.get("byGw"), 0) or None
        else:
            pid = _safe_int(item, 0)
            by_gw = None
        if pid > 0:
            if pid in hold_ids:
                raise SolverValidationError(
                    f"Rule conflict: Player #{pid} is both Locked (Hold) and Force Sold. Remove one of those rules."
                )
            if by_gw is not None and by_gw not in valid_gws:
                by_gw = max(start_gw, min(start_gw + horizon - 1, by_gw))
            force_sell.append({"playerId": pid, "byGw": by_gw})
            force_sell_ids.add(pid)

    force_buy: list[dict[str, Any]] = []
    force_buy_ids: set[int] = set()
    for item in (rules.get("forceBuy") or []):
        if isinstance(item, dict):
            pid = _safe_int(item.get("playerId"), 0)
            in_gw = _safe_int(item.get("inGw"), 0) or None
        else:
            pid = _safe_int(item, 0)
            in_gw = None
        if pid > 0:
            if pid in force_sell_ids:
                raise SolverValidationError(
                    f"Rule conflict: Player #{pid} is in both Force Sell and Target / Buy."
                )
            if in_gw is not None and in_gw not in valid_gws:
                in_gw = None
            force_buy.append({"playerId": pid, "inGw": in_gw})
            force_buy_ids.add(pid)

    avoid_clubs = {str(c or "").strip().upper() for c in (rules.get("avoidClubs") or []) if str(c or "").strip()}
    keep_fts_gws = {
        _safe_int(g, 0) for g in (rules.get("keepFtsInGws") or []) if _safe_int(g, 0) in valid_gws
    }

    adv = payload.get("advanced") if isinstance(payload.get("advanced"), dict) else {}
    max_per_club = max(1, min(3, _safe_int(adv.get("maxPerClub"), 3)))
    max_bench_value = _safe_float(adv.get("maxBenchValue"), 0.0) if adv.get("maxBenchValue") is not None else None
    max_gk_price = _safe_float(adv.get("maxGkPrice"), 0.0) if adv.get("maxGkPrice") is not None else None
    target_pos_filter = str(adv.get("targetPositionFilter") or "ANY").upper()
    if target_pos_filter not in ("ANY", "GKP", "GK", "DEF", "MID", "FWD"):
        target_pos_filter = "ANY"
    target_pos_id = None if target_pos_filter == "ANY" else POS_CODE_TO_ID[target_pos_filter]
    max_own_pct = max(0.0, min(100.0, _safe_float(adv.get("maxOwnershipPct"), 100.0)))

    num_plans = max(1, min(8, _safe_int(payload.get("numPlans"), 5)))
    depth_mode = str(payload.get("depth") or "deep").lower()
    if depth_mode not in ("quick", "standard", "deep"):
        depth_mode = "deep"

    raw_ovr = payload.get("xminsOverrides") if isinstance(payload.get("xminsOverrides"), dict) else {}
    xmins_overrides: dict[int, float] = {}
    for k, v in raw_ovr.items():
        pid_k = _safe_int(k, 0)
        if pid_k > 0 and v is not None and v != "":
            xmins_overrides[pid_k] = max(0.0, min(90.0, _safe_float(v, 90.0)))
    gw_deadlines = payload.get("gwDeadlines") if isinstance(payload.get("gwDeadlines"), dict) else {}

    return {
        "teamId": _safe_int(payload.get("teamId"), 0),
        "baseDraftId": str(payload.get("baseDraftId") or "current_team"),
        "startGw": start_gw,
        "horizonGws": horizon,
        "squad": squad_entries,
        "bank": bank,
        "freeTransfers": free_transfers,
        "usedChips": used_chips,
        "riskMode": risk_mode,
        "hitAllowance": hit_allowance,
        "maxHitsPerGw": max_hits_per_gw,
        "ftRollBonus": ft_roll_bonus,
        "benchWeight": bench_weight,
        "chipsMode": chips_mode,
        "chipPlan": chip_plan,
        "holdIds": hold_ids,
        "forceSell": force_sell,
        "forceSellIds": force_sell_ids,
        "forceBuy": force_buy,
        "forceBuyIds": force_buy_ids,
        "avoidClubs": avoid_clubs,
        "keepFtsGws": keep_fts_gws,
        "maxPerClub": max_per_club,
        "maxBenchValue": max_bench_value if (max_bench_value and max_bench_value > 0) else None,
        "maxGkPrice": max_gk_price if (max_gk_price and max_gk_price > 0) else None,
        "targetPosId": target_pos_id,
        "maxOwnPct": max_own_pct,
        "numPlans": num_plans,
        "depthMode": depth_mode,
        "xminsOverrides": xmins_overrides,
        "gwDeadlines": gw_deadlines,
    }


def _evaluate_chip_schedule(
    cfg: dict[str, Any],
    base_squad_ids: list[int],
    p_by_id: dict[int, dict[str, Any]],
    gws: list[int],
) -> dict[int, str]:
    """Assign manual chips and auto-find best non-overlapping GWs for auto chips."""
    assigned: dict[int, str] = {}
    for short, cinfo in cfg["chipPlan"].items():
        if cinfo["status"] == "manual" and cinfo["gw"] in gws:
            assigned[cinfo["gw"]] = short

    auto_chips = [short for short, cinfo in cfg["chipPlan"].items() if cinfo["status"] == "auto"]
    if not auto_chips:
        return assigned

    # Compute baseline per-GW scores for quick auto-placement
    free_gws = [gw for gw in gws if gw not in assigned]
    for chip in auto_chips:
        if not free_gws:
            break
        best_gw = None
        best_gain = -1e9
        for gw in free_gws:
            gi = gws.index(gw)
            _, _, cap_id, _, base_g, _ = _best_xi_and_bench(
                base_squad_ids, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], None, cfg["benchWeight"]
            )
            _, _, _, _, chip_g, _ = _best_xi_and_bench(
                base_squad_ids, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], chip if chip in ("BB", "TC") else None, cfg["benchWeight"]
            )
            if chip == "TC":
                gain = chip_g - base_g
            elif chip == "BB":
                gain = chip_g - base_g
            elif chip == "FH":
                # Free Hit favors the weakest GW for the current squad (blanks/hard run)
                gain = -base_g + 40.0
            else:  # WC
                # Wildcard favors earlier GWs with more remaining horizon to compound
                gain = (len(gws) - gi) * 1.5 - (base_g * 0.05)
            if gain > best_gain:
                best_gain = gain
                best_gw = gw
        if best_gw is not None:
            assigned[best_gw] = chip
            free_gws.remove(best_gw)

    return assigned


def _candidate_chip_schedules(
    cfg: dict[str, Any],
    base_squad_ids: list[int],
    p_by_id: dict[int, dict[str, Any]],
    gws: list[int],
) -> list[dict[int, str]]:
    """Generate up to 4 non-overlapping candidate chip schedules for real beam evaluation."""
    base_assigned: dict[int, str] = {}
    for short, cinfo in cfg["chipPlan"].items():
        if cinfo["status"] == "manual" and cinfo["gw"] in gws:
            base_assigned[cinfo["gw"]] = short

    auto_chips = [short for short, cinfo in cfg["chipPlan"].items() if cinfo["status"] == "auto"]
    if not auto_chips:
        return [base_assigned]

    # Rank candidate GWs per auto chip using real xPts & fixture count (DGW/BGW awareness)
    scored_gws: dict[str, list[tuple[float, int]]] = {}
    for chip in auto_chips:
        rows = []
        for gi, gw in enumerate(gws):
            if gw in base_assigned:
                continue
            _, _, _, _, base_g, _ = _best_xi_and_bench(
                base_squad_ids, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], None, cfg["benchWeight"]
            )
            _, _, _, _, chip_g, _ = _best_xi_and_bench(
                base_squad_ids, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx],
                chip if chip in ("BB", "TC") else None, cfg["benchWeight"]
            )
            dgw_bonus = sum(1 for pid in base_squad_ids if len(p_by_id[pid]["fixtures"][gi]) >= 2) * 0.45
            if chip == "TC":
                score = (chip_g - base_g) + dgw_bonus
            elif chip == "BB":
                score = (chip_g - base_g) + dgw_bonus * 1.2
            elif chip == "FH":
                bgw_bonus = sum(1 for pid in base_squad_ids if len(p_by_id[pid]["fixtures"][gi]) == 0) * 1.6
                score = -base_g + 40.0 + bgw_bonus
            else:  # WC favors earlier GWs with remaining horizon to compound gains
                score = (len(gws) - gi) * 1.4 - (base_g * 0.04)
            rows.append((score, gw))
        rows.sort(reverse=True)
        scored_gws[chip] = rows

    schedules: list[dict[int, str]] = []
    seen: set[tuple[tuple[int, str], ...]] = set()

    def _add(sched: dict[int, str]):
        key = tuple(sorted(sched.items()))
        if key not in seen:
            seen.add(key)
            schedules.append(sched)

    # Primary greedy schedule
    _add(_evaluate_chip_schedule(cfg, base_squad_ids, p_by_id, gws))

    # Alternate schedules shifting each auto chip to its 2nd-best legal GW
    for shift_chip in auto_chips:
        cands = scored_gws.get(shift_chip) or []
        if len(cands) < 2:
            continue
        alt_gw = cands[1][1]
        sched = dict(base_assigned)
        sched[alt_gw] = shift_chip
        used_gws = {alt_gw} | set(base_assigned.keys())
        for other in auto_chips:
            if other == shift_chip:
                continue
            for _, ogw in (scored_gws.get(other) or []):
                if ogw not in used_gws:
                    sched[ogw] = other
                    used_gws.add(ogw)
                    break
        _add(sched)
        if len(schedules) >= 4:
            break

    return schedules or [base_assigned]


def _make_move_candidates(
    squad_ids: list[int],
    sell_prices: dict[int, float],
    bank: float,
    gw_idx: int,
    gw: int,
    cfg: dict[str, Any],
    p_by_id: dict[int, dict[str, Any]],
    buy_pool_by_pos: dict[int, list[int]],
    is_wc_or_fh: bool = False,
) -> list[tuple[float, int, int, float, float]]:
    """Return top legal single-transfer tuples: (gain, out_id, in_id, sell_p, buy_p)."""
    squad_set = set(squad_ids)
    club_counts: dict[str, int] = {}
    for pid in squad_ids:
        c = p_by_id[pid]["club"]
        club_counts[c] = club_counts.get(c, 0) + 1

    # Remaining horizon weights for evaluating transfers
    rem_idxs = [gw_idx] if is_wc_or_fh else list(range(gw_idx, cfg["horizonGws"]))
    def _val(pid: int) -> float:
        arr = p_by_id[pid]["adj_xpts"]
        return sum(arr[i] * (0.94 ** (i - gw_idx)) for i in rem_idxs)

    # Identify forced sells due by this GW
    forced_due = {
        fs["playerId"] for fs in cfg["forceSell"]
        if fs["playerId"] in squad_set and (fs["byGw"] is None or fs["byGw"] <= gw)
    }
    forced_in = {
        fb["playerId"] for fb in cfg["forceBuy"]
        if fb["playerId"] not in squad_set and (fb["inGw"] is None or fb["inGw"] == gw)
    }

    # Pick lowest-value sellable players (plus all forced sells)
    sellable = [pid for pid in squad_ids if pid not in cfg["holdIds"]]
    sellable.sort(key=lambda pid: (0 if pid in forced_due else 1, _val(pid)))
    out_candidates = sellable[:10] if is_wc_or_fh else sellable[:6]
    if forced_due:
        out_candidates = list(dict.fromkeys(list(forced_due) + out_candidates))

    moves: list[tuple[float, int, int, float, float]] = []
    for out_id in out_candidates:
        out_p = p_by_id[out_id]
        pos_id = out_p["pos_id"]
        if cfg["targetPosId"] is not None and pos_id != cfg["targetPosId"] and out_id not in forced_due:
            continue
        sell_p = sell_prices.get(out_id, out_p["price"])
        budget = round(bank + sell_p, 1)
        out_val = _val(out_id)
        out_club = out_p["club"]

        pool = buy_pool_by_pos.get(pos_id, [])
        # Prioritize any forced buys matching this position
        forced_pos = [pid for pid in forced_in if pid in p_by_id and p_by_id[pid]["pos_id"] == pos_id]
        cand_list = list(dict.fromkeys(forced_pos + pool[:24]))

        best_for_out = []
        for in_id in cand_list:
            if in_id in squad_set or in_id == out_id:
                continue
            in_p = p_by_id[in_id]
            in_buy = in_p["price"]
            if in_buy > budget + 1e-6:
                continue
            if in_p["club"] in cfg["avoidClubs"] and in_id not in forced_in:
                continue
            if in_id not in forced_in and in_p["own"] > cfg["maxOwnPct"]:
                continue
            if in_id not in forced_in and pos_id == 1 and cfg["maxGkPrice"] and in_buy > cfg["maxGkPrice"]:
                continue
            # Club limit check
            after_count = club_counts.get(in_p["club"], 0) + (0 if in_p["club"] == out_club else 1)
            if after_count > cfg["maxPerClub"]:
                continue
            avail_gw = in_p.get("avail_factors", [1.0])[gw_idx] if gw_idx < len(in_p.get("avail_factors", [])) else 1.0
            if (in_p["status"] == "u" or avail_gw <= 0.0) and in_id not in forced_in:
                continue

            gain = _val(in_id) - out_val
            if out_id in forced_due:
                gain += 25.0
            if in_id in forced_in:
                gain += 25.0
            if gain > 0.35 or out_id in forced_due or in_id in forced_in:
                best_for_out.append((gain, out_id, in_id, sell_p, in_buy))

        best_for_out.sort(key=lambda x: x[0], reverse=True)
        moves.extend(best_for_out[:4])

    moves.sort(key=lambda x: x[0], reverse=True)
    return moves[:18]


def _build_free_hit_squad(
    base_squad_ids: list[int],
    sell_prices: dict[int, float],
    bank: float,
    gw_idx: int,
    cfg: dict[str, Any],
    p_by_id: dict[int, dict[str, Any]],
    buy_pool_by_pos: dict[int, list[int]],
) -> tuple[list[int], dict[int, float], float, list[dict[str, Any]]]:
    """Greedy unlimited-transfer rebuild targeting a single Free Hit GW."""
    sq = list(base_squad_ids)
    sp = dict(sell_prices)
    cur_bank = bank
    transfers = []
    for _ in range(10):
        moves = _make_move_candidates(
            sq, sp, cur_bank, gw_idx, cfg["startGw"] + gw_idx, cfg, p_by_id, buy_pool_by_pos, is_wc_or_fh=True
        )
        if not moves or moves[0][0] <= 0.6:
            break
        _, out_id, in_id, sell_p, buy_p = moves[0]
        sq = [in_id if pid == out_id else pid for pid in sq]
        sp.pop(out_id, None)
        sp[in_id] = buy_p
        cur_bank = round(cur_bank + sell_p - buy_p, 1)
        transfers.append({
            "outPlayerId": out_id,
            "outName": p_by_id[out_id]["name"],
            "outClub": p_by_id[out_id]["club"],
            "outPrice": round(sell_p, 1),
            "inPlayerId": in_id,
            "inName": p_by_id[in_id]["name"],
            "inClub": p_by_id[in_id]["club"],
            "inPrice": round(buy_p, 1),
        })
    return sq, sp, cur_bank, transfers


def _build_wildcard_squad(
    base_squad_ids: list[int],
    sell_prices: dict[int, float],
    bank: float,
    gw_idx: int,
    cfg: dict[str, Any],
    p_by_id: dict[int, dict[str, Any]],
    buy_pool_by_pos: dict[int, list[int]],
) -> tuple[list[int], dict[int, float], float, list[dict[str, Any]]]:
    """Greedy unlimited-transfer Wildcard rebuild optimizing remaining horizon."""
    sq = list(base_squad_ids)
    sp = dict(sell_prices)
    cur_bank = bank
    transfers = []
    for _ in range(8):
        moves = _make_move_candidates(
            sq, sp, cur_bank, gw_idx, cfg["startGw"] + gw_idx, cfg, p_by_id, buy_pool_by_pos, is_wc_or_fh=False
        )
        if not moves or moves[0][0] <= 1.2:
            break
        _, out_id, in_id, sell_p, buy_p = moves[0]
        sq = [in_id if pid == out_id else pid for pid in sq]
        sp.pop(out_id, None)
        sp[in_id] = buy_p
        cur_bank = round(cur_bank + sell_p - buy_p, 1)
        transfers.append({
            "outPlayerId": out_id,
            "outName": p_by_id[out_id]["name"],
            "outClub": p_by_id[out_id]["club"],
            "outPrice": round(sell_p, 1),
            "inPlayerId": in_id,
            "inName": p_by_id[in_id]["name"],
            "inClub": p_by_id[in_id]["club"],
            "inPrice": round(buy_p, 1),
        })
    return sq, sp, cur_bank, transfers


def _transfer_obj(out_id: int, in_id: int, sell_p: float, buy_p: float, p_by_id: dict[int, dict[str, Any]], gi: int, horizon: int) -> dict[str, Any]:
    out_p = p_by_id[out_id]
    in_p = p_by_id[in_id]
    gain = round(
        sum((in_p["base_xpts"][i] - out_p["base_xpts"][i]) for i in range(gi, min(horizon, len(in_p["base_xpts"])))),
        1,
    )
    return {
        "outPlayerId": out_id,
        "outName": out_p["name"],
        "outClub": out_p["club"],
        "outPrice": round(sell_p, 1),
        "inPlayerId": in_id,
        "inName": in_p["name"],
        "inClub": in_p["club"],
        "inPrice": round(buy_p, 1),
        "xptsGain": gain,
    }


def _run_beam_search(
    cfg: dict[str, Any],
    base_squad_ids: list[int],
    base_sell_prices: dict[int, float],
    p_by_id: dict[int, dict[str, Any]],
    buy_pool_by_pos: dict[int, list[int]],
    gws: list[int],
    chip_schedule: dict[int, str],
    deadline_ts: float,
    max_hits_override: int | None = None,
    ft_roll_override: float | None = None,
    beam_width: int = 12,
    move_cap: int = 8,
    allow_triples: bool = True,
    strategy_tag: str = "Best Overall",
) -> tuple[list[tuple], int]:
    """Run one real multi-GW beam search and return (final_states, paths_evaluated)."""
    eff_max_hits = cfg["maxHitsPerGw"] if max_hits_override is None else max_hits_override
    eff_roll_bonus = cfg["ftRollBonus"] if ft_roll_override is None else ft_roll_override
    horizon = cfg["horizonGws"]
    paths_eval = 0

    init_state = (
        0.0, 0.0, 0.0, 0, 0,
        tuple(base_squad_ids), dict(base_sell_prices), cfg["bank"], cfg["freeTransfers"],
        [], (), strategy_tag,
    )
    beam = [init_state]

    for gi, gw in enumerate(gws):
        chip = chip_schedule.get(gw)
        keep_ft = gw in cfg["keepFtsGws"]
        next_beam = []

        for st in beam:
            if time.monotonic() > deadline_ts and next_beam:
                break
            obj_s, gross_s, hit_s, tr_s, hits_s, sq_t, sp_d, cur_bank, ft_avail, records, sig, stag = st
            sq_list = list(sq_t)

            if chip == "FH":
                fh_sq, _, _, fh_moves = _build_free_hit_squad(
                    sq_list, sp_d, cur_bank, gi, cfg, p_by_id, buy_pool_by_pos
                )
                xi, bench, cap_id, vc_id, gw_gross, gw_obj = _best_xi_and_bench(
                    fh_sq, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], "FH", cfg["benchWeight"]
                )
                rec = {
                    "gw": gw,
                    "chip": "FH",
                    "action": "CHIP_FH",
                    "transfers": fh_moves,
                    "hits": 0,
                    "hitCost": 0.0,
                    "gwGrossXpts": gw_gross,
                    "gwNetXpts": gw_gross,
                    "captainId": cap_id,
                    "captainName": p_by_id[cap_id]["name"] if cap_id in p_by_id else "",
                    "viceCaptainId": vc_id,
                    "viceCaptainName": p_by_id[vc_id]["name"] if vc_id in p_by_id else "",
                    "startingXiIds": xi,
                    "benchOrderIds": bench,
                    "ftAfterGw": min(MAX_FTS, ft_avail),
                    "bankAfterGw": cur_bank,
                }
                next_beam.append((
                    obj_s + gw_obj, gross_s + gw_gross, hit_s, tr_s + len(fh_moves), hits_s,
                    sq_t, sp_d, cur_bank, min(MAX_FTS, ft_avail), records + [rec],
                    sig + ((gw, "FH"),), stag,
                ))
                paths_eval += 1
                continue

            if chip == "WC":
                wc_sq, wc_sp, wc_bank, wc_moves = _build_wildcard_squad(
                    sq_list, sp_d, cur_bank, gi, cfg, p_by_id, buy_pool_by_pos
                )
                xi, bench, cap_id, vc_id, gw_gross, gw_obj = _best_xi_and_bench(
                    wc_sq, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], "WC", cfg["benchWeight"]
                )
                ft_after = min(MAX_FTS, ft_avail)
                rec = {
                    "gw": gw,
                    "chip": "WC",
                    "action": "CHIP_WC",
                    "transfers": wc_moves,
                    "hits": 0,
                    "hitCost": 0.0,
                    "gwGrossXpts": gw_gross,
                    "gwNetXpts": gw_gross,
                    "captainId": cap_id,
                    "captainName": p_by_id[cap_id]["name"] if cap_id in p_by_id else "",
                    "viceCaptainId": vc_id,
                    "viceCaptainName": p_by_id[vc_id]["name"] if vc_id in p_by_id else "",
                    "startingXiIds": xi,
                    "benchOrderIds": bench,
                    "ftAfterGw": ft_after,
                    "bankAfterGw": wc_bank,
                }
                next_beam.append((
                    obj_s + gw_obj, gross_s + gw_gross, hit_s, tr_s + len(wc_moves), hits_s,
                    tuple(wc_sq), wc_sp, wc_bank, ft_after, records + [rec],
                    sig + ((gw, "WC"),), stag,
                ))
                paths_eval += 1
                continue

            # Option 1: ROLL (0 transfers)
            xi_r, bench_r, cap_r, vc_r, gw_gross_r, gw_obj_r = _best_xi_and_bench(
                sq_list, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], chip, cfg["benchWeight"]
            )
            ft_after_r = min(MAX_FTS, ft_avail + 1)
            roll_bonus = eff_roll_bonus if ft_avail < MAX_FTS else 0.0
            rec_r = {
                "gw": gw,
                "chip": chip,
                "action": "ROLL" if not chip else f"CHIP_{chip}",
                "transfers": [],
                "hits": 0,
                "hitCost": 0.0,
                "gwGrossXpts": gw_gross_r,
                "gwNetXpts": gw_gross_r,
                "captainId": cap_r,
                "captainName": p_by_id[cap_r]["name"] if cap_r in p_by_id else "",
                "viceCaptainId": vc_r,
                "viceCaptainName": p_by_id[vc_r]["name"] if vc_r in p_by_id else "",
                "startingXiIds": xi_r,
                "benchOrderIds": bench_r,
                "ftAfterGw": ft_after_r,
                "bankAfterGw": cur_bank,
            }
            next_beam.append((
                obj_s + gw_obj_r + roll_bonus, gross_s + gw_gross_r, hit_s, tr_s, hits_s,
                sq_t, sp_d, cur_bank, ft_after_r, records + [rec_r], sig, stag,
            ))
            paths_eval += 1

            if keep_ft:
                continue

            max_transfers_here = min(ft_avail + eff_max_hits, 3 if allow_triples else 2)
            if max_transfers_here <= 0:
                continue

            moves = _make_move_candidates(
                sq_list, sp_d, cur_bank, gi, gw, cfg, p_by_id, buy_pool_by_pos, is_wc_or_fh=False
            )

            # Single transfers
            for _, out_id, in_id, sell_p, buy_p in moves[:move_cap]:
                hits_n = max(0, 1 - ft_avail)
                if hits_n > eff_max_hits:
                    continue
                h_cost = hits_n * HIT_COST
                new_sq = [in_id if pid == out_id else pid for pid in sq_list]
                new_sp = dict(sp_d)
                new_sp.pop(out_id, None)
                new_sp[in_id] = buy_p
                new_bank = round(cur_bank + sell_p - buy_p, 1)
                ft_after = min(MAX_FTS, max(0, ft_avail - 1) + 1)

                xi, bench, cap_id, vc_id, gw_gross, gw_obj = _best_xi_and_bench(
                    new_sq, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], chip, cfg["benchWeight"]
                )
                tr_obj = _transfer_obj(out_id, in_id, sell_p, buy_p, p_by_id, gi, horizon)
                rec = {
                    "gw": gw,
                    "chip": chip,
                    "action": "TRANSFER",
                    "transfers": [tr_obj],
                    "hits": hits_n,
                    "hitCost": h_cost,
                    "gwGrossXpts": gw_gross,
                    "gwNetXpts": round(gw_gross - h_cost, 2),
                    "captainId": cap_id,
                    "captainName": p_by_id[cap_id]["name"] if cap_id in p_by_id else "",
                    "viceCaptainId": vc_id,
                    "viceCaptainName": p_by_id[vc_id]["name"] if vc_id in p_by_id else "",
                    "startingXiIds": xi,
                    "benchOrderIds": bench,
                    "ftAfterGw": ft_after,
                    "bankAfterGw": new_bank,
                }
                next_beam.append((
                    obj_s + gw_obj - h_cost, gross_s + gw_gross, hit_s + h_cost, tr_s + 1, hits_s + hits_n,
                    tuple(new_sq), new_sp, new_bank, ft_after, records + [rec],
                    sig + ((gw, out_id, in_id),), stag,
                ))
                paths_eval += 1

            # Pair transfers across top-3 anchor moves (deeper than only moves[0])
            if max_transfers_here >= 2 and len(moves) >= 2:
                hits_n2 = max(0, 2 - ft_avail)
                if hits_n2 <= eff_max_hits:
                    h_cost2 = hits_n2 * HIT_COST
                    pair_limit = 3 if time.monotonic() < deadline_ts - 1.0 else 1
                    seen_pairs = set()
                    for a_idx in range(min(pair_limit, len(moves) - 1)):
                        _, o1, i1, sp1, bp1 = moves[a_idx]
                        sq1 = [i1 if pid == o1 else pid for pid in sq_list]
                        sp_d1 = dict(sp_d)
                        sp_d1.pop(o1, None)
                        sp_d1[i1] = bp1
                        b1 = round(cur_bank + sp1 - bp1, 1)
                        added_for_a = 0
                        for _, o2, i2, sp2, bp2 in moves[a_idx + 1:min(len(moves), a_idx + 8)]:
                            if o2 == o1 or i2 == i1 or i2 in sq1:
                                continue
                            pkey = (tuple(sorted((o1, o2))), tuple(sorted((i1, i2))))
                            if pkey in seen_pairs:
                                continue
                            new_bank = round(b1 + sp2 - bp2, 1)
                            if new_bank < -1e-6:
                                continue
                            new_sq = [i2 if pid == o2 else pid for pid in sq1]
                            clubs: dict[str, int] = {}
                            for pid in new_sq:
                                c = p_by_id[pid]["club"]
                                clubs[c] = clubs.get(c, 0) + 1
                            if any(cnt > cfg["maxPerClub"] for cnt in clubs.values()):
                                continue
                            seen_pairs.add(pkey)
                            new_sp = dict(sp_d1)
                            new_sp.pop(o2, None)
                            new_sp[i2] = bp2
                            ft_after = min(MAX_FTS, max(0, ft_avail - 2) + 1)
                            xi, bench, cap_id, vc_id, gw_gross, gw_obj = _best_xi_and_bench(
                                new_sq, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], chip, cfg["benchWeight"]
                            )
                            tr_list = [
                                _transfer_obj(o1, i1, sp1, bp1, p_by_id, gi, horizon),
                                _transfer_obj(o2, i2, sp2, bp2, p_by_id, gi, horizon),
                            ]
                            rec = {
                                "gw": gw,
                                "chip": chip,
                                "action": "TRANSFER",
                                "transfers": tr_list,
                                "hits": hits_n2,
                                "hitCost": h_cost2,
                                "gwGrossXpts": gw_gross,
                                "gwNetXpts": round(gw_gross - h_cost2, 2),
                                "captainId": cap_id,
                                "captainName": p_by_id[cap_id]["name"] if cap_id in p_by_id else "",
                                "viceCaptainId": vc_id,
                                "viceCaptainName": p_by_id[vc_id]["name"] if vc_id in p_by_id else "",
                                "startingXiIds": xi,
                                "benchOrderIds": bench,
                                "ftAfterGw": ft_after,
                                "bankAfterGw": new_bank,
                            }
                            next_beam.append((
                                obj_s + gw_obj - h_cost2, gross_s + gw_gross, hit_s + h_cost2, tr_s + 2, hits_s + hits_n2,
                                tuple(new_sq), new_sp, new_bank, ft_after, records + [rec],
                                sig + ((gw, pkey[0], pkey[1]),), stag,
                            ))
                            paths_eval += 1
                            added_for_a += 1
                            if added_for_a >= 2:
                                break

            # Triple transfers (when 3+ FTs or allowed hits, early-budget guard)
            if allow_triples and max_transfers_here >= 3 and len(moves) >= 3 and time.monotonic() < deadline_ts - 1.4:
                hits_n3 = max(0, 3 - ft_avail)
                if hits_n3 <= eff_max_hits:
                    h_cost3 = hits_n3 * HIT_COST
                    picked = []
                    used_o = set()
                    used_i = set()
                    cur_b3 = cur_bank
                    sq3 = list(sq_list)
                    sp3 = dict(sp_d)
                    for mv in moves:
                        _, ox, ix, spx, bpx = mv
                        if ox in used_o or ix in used_i or ix in sq3:
                            continue
                        if round(cur_b3 + spx - bpx, 1) < -1e-6:
                            continue
                        test_sq = [ix if pid == ox else pid for pid in sq3]
                        clubs: dict[str, int] = {}
                        for pid in test_sq:
                            c = p_by_id[pid]["club"]
                            clubs[c] = clubs.get(c, 0) + 1
                        if any(cnt > cfg["maxPerClub"] for cnt in clubs.values()):
                            continue
                        sq3 = test_sq
                        sp3.pop(ox, None)
                        sp3[ix] = bpx
                        cur_b3 = round(cur_b3 + spx - bpx, 1)
                        used_o.add(ox)
                        used_i.add(ix)
                        picked.append(mv)
                        if len(picked) == 3:
                            break
                    if len(picked) == 3:
                        ft_after = min(MAX_FTS, max(0, ft_avail - 3) + 1)
                        xi, bench, cap_id, vc_id, gw_gross, gw_obj = _best_xi_and_bench(
                            sq3, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], chip, cfg["benchWeight"]
                        )
                        tr_list = [_transfer_obj(ox, ix, spx, bpx, p_by_id, gi, horizon) for _, ox, ix, spx, bpx in picked]
                        tkey = (tuple(sorted(used_o)), tuple(sorted(used_i)))
                        rec = {
                            "gw": gw,
                            "chip": chip,
                            "action": "TRANSFER",
                            "transfers": tr_list,
                            "hits": hits_n3,
                            "hitCost": h_cost3,
                            "gwGrossXpts": gw_gross,
                            "gwNetXpts": round(gw_gross - h_cost3, 2),
                            "captainId": cap_id,
                            "captainName": p_by_id[cap_id]["name"] if cap_id in p_by_id else "",
                            "viceCaptainId": vc_id,
                            "viceCaptainName": p_by_id[vc_id]["name"] if vc_id in p_by_id else "",
                            "startingXiIds": xi,
                            "benchOrderIds": bench,
                            "ftAfterGw": ft_after,
                            "bankAfterGw": cur_b3,
                        }
                        next_beam.append((
                            obj_s + gw_obj - h_cost3, gross_s + gw_gross, hit_s + h_cost3, tr_s + 3, hits_s + hits_n3,
                            tuple(sq3), sp3, cur_b3, ft_after, records + [rec],
                            sig + ((gw, tkey[0], tkey[1]),), stag,
                        ))
                        paths_eval += 1

        next_beam.sort(key=lambda s: s[0], reverse=True)
        deduped = []
        seen_sigs = set()
        for cand in next_beam:
            key = (cand[5], cand[10])
            if key in seen_sigs:
                continue
            seen_sigs.add(key)
            deduped.append(cand)
            if len(deduped) >= beam_width:
                break
        beam = deduped if deduped else beam

    return beam, paths_eval


def solve_plans(payload: dict[str, Any], raw_players: list[dict[str, Any]]) -> dict[str, Any]:
    """Run deep legal multi-GW beam search and return TOP 5 distinct legal transfer plans."""
    t0 = time.monotonic()
    deadline_ts = t0 + 4.8

    cfg = _validate_and_parse(payload)
    p_by_id, gws = _normalize_player_pool(
        raw_players,
        cfg["startGw"],
        cfg["horizonGws"],
        cfg["riskMode"],
        gw_deadlines=cfg.get("gwDeadlines"),
        xmins_overrides=cfg.get("xminsOverrides"),
    )

    base_squad_ids: list[int] = []
    base_sell_prices: dict[int, float] = {}
    for entry in cfg["squad"]:
        pid = entry["playerId"]
        if pid not in p_by_id:
            pos_id = POS_CODE_TO_ID.get(entry["position"], 3)
            p_by_id[pid] = {
                "id": pid,
                "name": f"#{pid}",
                "club": entry["club"] or "UNK",
                "team_id": 0,
                "pos_id": pos_id,
                "pos": POS_ID_TO_CODE[pos_id],
                "price": entry["buyPrice"] or entry["sellPrice"] or 4.5,
                "own": 0.0,
                "status": "a",
                "avail": 1.0,
                "avail_factors": [1.0] * len(gws),
                "availability_flag": None,
                "xmins": 0.0,
                "xmins_by_gw": [0.0] * len(gws),
                "base_xpts": [0.0] * len(gws),
                "adj_xpts": [0.0] * len(gws),
                "fixtures": [[] for _ in gws],
                "horizon_xpts": 0.0,
            }
        base_squad_ids.append(pid)
        sp = entry["sellPrice"] if entry["sellPrice"] is not None else p_by_id[pid]["price"]
        base_sell_prices[pid] = round(sp, 1)

    pos_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    for pid in base_squad_ids:
        pos_counts[p_by_id[pid]["pos_id"]] += 1
    if pos_counts != REQUIRED_COUNTS:
        raise SolverValidationError(
            f"Squad formation invalid: got {pos_counts[1]} GKP, {pos_counts[2]} DEF, {pos_counts[3]} MID, {pos_counts[4]} FWD (need 2/5/5/3)."
        )

    buy_pool_by_pos: dict[int, list[int]] = {1: [], 2: [], 3: [], 4: []}
    for pid, p in p_by_id.items():
        max_av = max(p.get("avail_factors") or [p.get("avail", 1.0)])
        if p["status"] == "u" or max_av <= 0.0:
            if pid not in cfg["forceBuyIds"]:
                continue
        if p["horizon_xpts"] <= 0 and pid not in cfg["forceBuyIds"]:
            continue
        buy_pool_by_pos[p["pos_id"]].append(pid)
    for pos_id, lst in buy_pool_by_pos.items():
        lst.sort(key=lambda pid: (sum(p_by_id[pid]["adj_xpts"]), -p_by_id[pid]["price"]), reverse=True)
        buy_pool_by_pos[pos_id] = lst[:55]

    # Compute baseline (do nothing, 0 transfers, 0 chips)
    base_gw_records = []
    base_net_total = 0.0
    ft_b = cfg["freeTransfers"]
    for gi, gw in enumerate(gws):
        xi, bench, cap_id, vc_id, gross, _ = _best_xi_and_bench(
            base_squad_ids, p_by_id, gi, lambda pid, idx: p_by_id[pid]["base_xpts"][idx], None, cfg["benchWeight"]
        )
        base_net_total += gross
        ft_after = min(MAX_FTS, ft_b + 1)
        base_gw_records.append({
            "gw": gw,
            "chip": None,
            "action": "ROLL",
            "transfers": [],
            "hits": 0,
            "hitCost": 0.0,
            "gwGrossXpts": gross,
            "gwNetXpts": gross,
            "captainId": cap_id,
            "captainName": p_by_id[cap_id]["name"] if cap_id in p_by_id else "",
            "viceCaptainId": vc_id,
            "viceCaptainName": p_by_id[vc_id]["name"] if vc_id in p_by_id else "",
            "startingXiIds": xi,
            "benchOrderIds": bench,
            "ftAfterGw": ft_after,
            "bankAfterGw": cfg["bank"],
            "fixturesByPlayer": {
                str(pid): p_by_id[pid]["fixtures"][gi] for pid in base_squad_ids if gi < len(p_by_id[pid]["fixtures"])
            },
        })
        ft_b = ft_after
    base_net_total = round(base_net_total, 1)

    chip_schedules = _candidate_chip_schedules(cfg, base_squad_ids, p_by_id, gws)
    is_deep = cfg["depthMode"] == "deep"
    beam_w = (16 if cfg["horizonGws"] <= 6 else 12) if is_deep else 8
    move_cap = 10 if is_deep else 6

    all_candidates: list[tuple] = []
    total_paths = 0

    # 1. Primary deep search across candidate chip schedules (auto-chip real optimization!)
    for s_idx, sched in enumerate(chip_schedules):
        if s_idx > 0 and time.monotonic() > deadline_ts - 1.2:
            break
        tag = "Best Overall" if s_idx == 0 else f"Chip Timing {s_idx + 1}"
        b_states, p_eval = _run_beam_search(
            cfg, base_squad_ids, base_sell_prices, p_by_id, buy_pool_by_pos, gws,
            sched, deadline_ts,
            beam_width=beam_w if s_idx == 0 else max(6, beam_w - 4),
            move_cap=move_cap if s_idx == 0 else 7,
            allow_triples=(s_idx == 0),
            strategy_tag=tag,
        )
        total_paths += p_eval
        all_candidates.extend(b_states)

    primary_sched = chip_schedules[0]

    # 2. Diverse strategic branches so top 5 plans offer real tactical choice:
    #    - Zero-Hit / Conservative (save -4s)
    #    - High-Flexibility / Roll-First (value keeping FTs higher)
    if cfg["maxHitsPerGw"] > 0 and time.monotonic() < deadline_ts - 0.8:
        no_hit_states, p_eval = _run_beam_search(
            cfg, base_squad_ids, base_sell_prices, p_by_id, buy_pool_by_pos, gws,
            primary_sched, deadline_ts,
            max_hits_override=0,
            ft_roll_override=max(cfg["ftRollBonus"], 1.0),
            beam_width=8, move_cap=7, allow_triples=False,
            strategy_tag="No-Hit Safe",
        )
        total_paths += p_eval
        all_candidates.extend(no_hit_states[:4])

    if time.monotonic() < deadline_ts - 0.6:
        flex_states, p_eval = _run_beam_search(
            cfg, base_squad_ids, base_sell_prices, p_by_id, buy_pool_by_pos, gws,
            primary_sched, deadline_ts,
            ft_roll_override=max(cfg["ftRollBonus"] + 1.4, 2.2),
            beam_width=8, move_cap=7, allow_triples=False,
            strategy_tag="Bank FT Flex",
        )
        total_paths += p_eval
        all_candidates.extend(flex_states[:4])

    # Sort all candidate paths by real net xPts (gross - hits), breaking ties by objective
    all_candidates.sort(key=lambda s: (s[1] - s[2], s[0]), reverse=True)

    target_n = cfg["numPlans"]
    chosen = []
    chosen_sigs = set()
    chosen_tags = set()

    # Pass 1: pick best overall first, then best candidate from each distinct strategy branch
    for st in all_candidates:
        sig_key = st[10]
        if sig_key in chosen_sigs:
            continue
        if len(chosen) == 0:
            chosen.append(st)
            chosen_sigs.add(sig_key)
            chosen_tags.add(st[11])
            continue
        if len(chosen) < target_n and st[11] not in chosen_tags:
            chosen.append(st)
            chosen_sigs.add(sig_key)
            chosen_tags.add(st[11])
        if len(chosen) >= target_n:
            break

    # Pass 2: fill up to target_n (default 5) with highest-scoring distinct remaining paths
    if len(chosen) < target_n:
        for st in all_candidates:
            sig_key = st[10]
            if sig_key in chosen_sigs:
                continue
            chosen_sigs.add(sig_key)
            chosen.append(st)
            if len(chosen) >= target_n:
                break

    # Guarantee baseline hold plan is always included if fewer than target_n exist
    if len(chosen) < target_n and () not in chosen_sigs:
        chosen.append((
            base_net_total, base_net_total, 0.0, 0, 0,
            tuple(base_squad_ids), dict(base_sell_prices), cfg["bank"], cfg["freeTransfers"],
            base_gw_records, (), "Hold Baseline",
        ))

    # Re-sort final chosen set by real net xPts descending
    chosen.sort(key=lambda s: (s[1] - s[2], s[0]), reverse=True)

    plans = []
    for rank, st in enumerate(chosen, start=1):
        _, gross_s, hit_s, tr_s, hits_s, _, _, end_bank, _, records, _, stag = st
        gross_r = round(gross_s, 1)
        hit_r = round(hit_s, 1)
        net_r = round(gross_s - hit_s, 1)
        plan_chips = [{"chip": r["chip"], "gw": r["gw"]} for r in records if r.get("chip")]
        plans.append({
            "planId": f"plan_{rank}",
            "rank": rank,
            "label": f"Plan {rank}",
            "strategyTag": "Best Overall" if rank == 1 else (stag if stag != "Best Overall" else "Alternative Path"),
            "grossXpts": gross_r,
            "hitCost": hit_r,
            "netXpts": net_r,
            "deltaVsBaseline": round(net_r - base_net_total, 1),
            "totalTransfers": int(tr_s),
            "totalHits": int(hits_s),
            "chipsUsed": plan_chips,
            "endingBank": round(end_bank, 1),
            "gameweeks": records,
        })

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return {
        "runId": f"sol_{stamp}_gw{cfg['startGw']}_h{cfg['horizonGws']}",
        "horizon": {
            "startGw": cfg["startGw"],
            "endGw": cfg["startGw"] + cfg["horizonGws"] - 1,
            "count": cfg["horizonGws"],
        },
        "baselineNetXpts": base_net_total,
        "pathsEvaluated": int(total_paths),
        "chipSchedulesTested": len(chip_schedules),
        "elapsedMs": int((time.monotonic() - t0) * 1000),
        "plans": plans,
    }
