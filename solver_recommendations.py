"""Structured, evidence-labelled Solver recommendations.

This module projects decisions from the existing bounded Policy engine. It does
not create forecasts, change scoring equations, or claim global optimality.
"""
from __future__ import annotations

from collections import defaultdict
from math import isfinite
from typing import Any

from decision_optimizer import State, chip_history, select_counted_lineup

_POSITION = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
_CHIP_EXPIRY = {"first_pool": 19, "second_pool": 38}


def _player(engine: Any, player_id: int) -> dict[str, Any]:
    row = engine.p[player_id]
    return {
        "id": int(player_id),
        "name": str(row.get("name") or player_id),
        "position": _POSITION.get(engine.pos[player_id], "UNK"),
        "team_id": int(engine.club[player_id]),
    }


def _captaincy(
    engine: Any,
    selected_plan: dict[str, Any],
    ids: tuple[int, ...],
    displayed_week: dict[str, Any] | None = None,
) -> dict[str, Any]:
    moves = selected_plan.get("moves") or []
    first = moves[0] if moves else {}
    chip = first.get("active_chip") or ""
    if displayed_week:
        captain_id = int(displayed_week.get("captain_id") or 0)
        vice_id = int(displayed_week.get("vice_id") or 0)
    else:
        squad_ids = tuple(first.get("squad_ids") or ids)
        if not engine.legal(squad_ids):
            squad_ids = ids
        lineup = select_counted_lineup(
            squad_ids,
            engine.pos,
            {i: engine.x[i][0] for i in squad_ids},
            {i: engine.m[i][0] for i in squad_ids},
            chip=chip,
            appear={i: engine.a[i][0] for i in squad_ids},
            zero={i: engine.z[i][0] for i in squad_ids},
            sixty={i: engine.s60[i][0] for i in squad_ids},
        )
        captain_id, vice_id = int(lineup["captain"]), int(lineup["vice"])
    if captain_id not in engine.p or vice_id not in engine.p or captain_id == vice_id:
        raise ValueError("Selected route has invalid captain/vice identifiers.")
    captain, vice = _player(engine, captain_id), _player(engine, vice_id)
    captain.update({
        "xpts": round(float(engine.x[captain_id][0]), 3),
        "appearance_probability": round(float(engine.a[captain_id][0]), 4),
    })
    vice.update({
        "xpts": round(float(engine.x[vice_id][0]), 3),
        "appearance_probability": round(float(engine.a[vice_id][0]), 4),
    })
    return {
        "gameweek": int((displayed_week or {}).get("gw", first.get("gw", engine.gws[0]))),
        "captain": captain,
        "vice_captain": vice,
        "active_chip": (displayed_week or {}).get("active_chip") or chip or None,
        "method": "captain/vice selected by the same scorer as the displayed Planner route",
        "vice_fallback_status": "vice appearance is not independently calibrated as a joint conditional probability",
    }


def _transfer_rankings(
    engine: Any,
    ids: tuple[int, ...],
    bank: int,
    ft: int,
    sale_prices: dict[int, int],
    used: Any,
    unknown_sale_ids: set[int],
    limit_per_sell: int = 8,
    week_offset: int = 0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    history = chip_history(used)
    marks, last_fh = history if history is not None else (frozenset(), 0)
    opening_prices = tuple(sorted(
        (i, int(sale_prices.get(i, engine.cost[i]))) for i in ids
    ))
    initial = State(ids, bank, ft, opening_prices, marks, last_fh)
    week_offset = max(0, min(int(week_offset), engine.h - 1))
    baseline_week = float(engine._score(ids, week_offset, ""))
    by_sell: dict[int, list[dict[str, Any]]] = defaultdict(list)

    # _targets is the Policy engine's bounded whole-squad marginal shortlist.
    # _transition then enforces exact price, squad, club, hit and keeper rules.
    for gain, out_id, in_id, next_ids in engine._targets(ids, week_offset):
        if out_id in unknown_sale_ids or out_id not in ids or in_id in ids:
            continue
        if not engine.legal(next_ids):
            continue
        sale_value = sale_prices.get(out_id)
        buy_price = engine.cost.get(in_id)
        if type(sale_value) is not int or type(buy_price) is not int:
            continue
        if bank + sale_value < buy_price:
            continue
        child = engine._transition(initial, week_offset, ((out_id, in_id),))
        if child is None or not child.moves:
            continue
        first = child.moves[0]
        if not isfinite(float(gain)):
            continue
        by_sell[out_id].append({
            "sell_id": int(out_id),
            "sell_name": str(engine.p[out_id].get("name") or out_id),
            "buy_id": int(in_id),
            "buy_name": str(engine.p[in_id].get("name") or in_id),
            "position": _POSITION.get(engine.pos[in_id], "UNK"),
            "discounted_counted_xpts_gain": round(float(gain), 3),
            "first_week_net_xpts_delta": round(float(first["score"]) - baseline_week, 3),
            "sale_value_tenths": sale_value,
            "buy_price_tenths": buy_price,
            "bank_after_tenths": int(first["bank"]),
            "hits": int(first["hits"]),
            "hit_cost_points": 4 * int(first["hits"]),
            "free_transfers_after": int(first["ft_after"]),
            "sale_price_status": "known",
        })

    buy_rankings: list[dict[str, Any]] = []
    sell_rankings: list[dict[str, Any]] = []
    for out_id, rows in by_sell.items():
        rows.sort(key=lambda r: (
            -r["discounted_counted_xpts_gain"],
            -r["first_week_net_xpts_delta"],
            r["buy_id"],
        ))
        for rank, row in enumerate(rows[:limit_per_sell], 1):
            buy_rankings.append({"rank_for_sell": rank, **row})
        best = rows[0]
        sell_rankings.append({
            "rank": 0,
            "sell_id": int(out_id),
            "sell_name": best["sell_name"],
            "best_buy_id": best["buy_id"],
            "best_buy_name": best["buy_name"],
            "discounted_counted_xpts_gain": best["discounted_counted_xpts_gain"],
            "first_week_net_xpts_delta": best["first_week_net_xpts_delta"],
            "bank_after_tenths": best["bank_after_tenths"],
            "hits": best["hits"],
            "sale_price_status": best["sale_price_status"],
        })

    buy_rankings.sort(key=lambda r: (
        r["sell_id"],
        r["rank_for_sell"],
        -r["discounted_counted_xpts_gain"],
    ))
    sell_rankings.sort(key=lambda r: (
        -r["discounted_counted_xpts_gain"],
        -r["first_week_net_xpts_delta"],
        r["sell_id"],
    ))
    for rank, row in enumerate(sell_rankings, 1):
        row["rank"] = rank
    return buy_rankings, sell_rankings



def build_path_week_rankings(
    engine: Any,
    week: dict[str, Any],
    unknown_sale_ids: list[int] | tuple[int, ...] | set[int] = (),
) -> dict[str, Any]:
    """Rank replacements against one replayed path-week state, not the opening squad."""
    players = week.get("all_players") or []
    squad = tuple(sorted(int(row["id"]) for row in players))
    if len(squad) != 15 or not engine.legal(squad):
        raise ValueError("Path-week rankings require a legal 15-player route squad.")
    prices = {
        int(row["id"]): int(row["selling_price_tenths"])
        for row in players
        if type(row.get("selling_price_tenths")) is int
    }
    unknown = {int(i) for i in unknown_sale_ids} & set(squad)
    wi = max(0, min(int(week.get("wi", 0)), engine.h - 1))
    ft_before = int(week.get("ft_before") or 0)
    path_moves = week.get("transfers") or []
    chip = str(week.get("active_chip") or "").upper()
    ft_available = ft_before if chip in ("FH", "WC") else max(0, ft_before - len(path_moves))
    buys, sells = _transfer_rankings(
        engine, squad, int(week.get("bank") or 0),
        ft_available, prices, None, unknown,
        week_offset=wi,
    )
    return {
        "week_offset": wi,
        "gameweek": int(week.get("gw") or engine.gws[wi]),
        "squad_ids": list(squad),
        "bank_tenths": int(week.get("bank") or 0),
        "free_transfers_before": ft_before,
        "path_transfers_already_counted": len(path_moves),
        "free_transfers_available_for_candidate": ft_available,
        "buy_rankings": buys,
        "sell_rankings": sells,
    }


def build_solver_recommendations(
    engine: Any,
    result: dict[str, Any],
    ids: list[int] | tuple[int, ...],
    bank: int,
    ft: int,
    sale_prices: dict[int, int],
    used: Any,
    unknown_sale_ids: list[int] | tuple[int, ...] | set[int] = (),
    displayed_week: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return structured Solver advice without introducing a second scoring model."""
    squad = tuple(sorted(int(i) for i in ids))
    if not engine.legal(squad):
        raise ValueError("Recommendations require a legal opening squad.")
    decision = result.get("decision") or {}
    selected = result.get("recommended") or {}
    selected_moves = selected.get("moves") or []
    first = selected_moves[0] if selected_moves else {}
    first_moves = first.get("moves") or []
    hits = int(first.get("hits") or 0)
    chip = first.get("active_chip") or None
    verdict = str(decision.get("verdict") or "ROLL").upper()
    action = "CHIP" if chip else "HIT" if hits else "TRANSFER" if first_moves else "ROLL"

    buy_rankings, sell_rankings = _transfer_rankings(
        engine, squad, int(bank), int(ft), sale_prices or {}, used,
        {int(i) for i in unknown_sale_ids},
    )
    captaincy = _captaincy(engine, selected, squad, displayed_week=displayed_week)
    chip_events = [
        {"gameweek": int(row["gw"]), "chip": row["active_chip"]}
        for row in selected_moves if row.get("active_chip")
    ]
    chip_status = "provided_history" if used is not None else "history_missing"

    reasons = []
    explanation = str(decision.get("explanation") or "No additional decision explanation was supplied.")
    reasons.append({"code": "PRIMARY_VERDICT", "text": explanation})
    if decision.get("net_ev") is not None:
        reasons.append({
            "code": "NET_EV_VS_OPTIMIZED_ROLL",
            "value": round(float(decision["net_ev"]), 3),
            "unit": "points",
            "text": "Difference against the optimizer's roll continuation, not a calibrated probability.",
        })
    if hits:
        reasons.append({
            "code": "HIT_COST",
            "value": -4 * hits,
            "unit": "points",
            "text": "Official four-point cost per paid transfer is included in the first-week net score.",
        })
    sensitivity = decision.get("sensitivity") or {}
    if sensitivity.get("status") == "close_call_roll":
        reasons.append({
            "code": "SENSITIVITY_GUARD",
            "text": "The headline action changes under tested free-transfer values or time decay; the policy falls back to roll.",
        })
    if decision.get("probability_beats_roll") is None:
        reasons.append({
            "code": "RISK_UNCALIBRATED",
            "text": "A calibrated probability of beating roll is unavailable and is deliberately withheld.",
        })
    if unknown_sale_ids:
        reasons.append({
            "code": "UNKNOWN_SELLING_PRICES",
            "value": sorted(int(i) for i in unknown_sale_ids),
            "text": "Players with unknown selling prices are excluded from affordable buy/sell pair rankings.",
        })
    if used is None:
        reasons.append({
            "code": "CHIP_HISTORY_MISSING",
            "text": "Chip availability is unknown; chip recommendations are withheld.",
        })

    rival_model = decision.get("rival_model") or {}
    top_plans = decision.get("top_plans") or []
    return {
        "schema_version": 1,
        "action_summary": {
            "action": action,
            "verdict": verdict,
            "gameweek": int(first.get("gw", engine.gws[0])),
            "moves": [
                {"sell_id": int(m["out_id"]), "sell_name": str(m["out"]),
                 "buy_id": int(m["in_id"]), "buy_name": str(m["in"])}
                for m in first_moves
            ],
            "hits": hits,
            "hit_cost_points": 4 * hits,
            "net_ev_vs_optimized_roll": decision.get("net_ev"),
            "optimized_roll_score": decision.get("roll_counterfactual"),
            "free_transfers_before": int(first.get("ft_before", ft)),
            "free_transfers_after": int(first.get("ft_after", ft)),
            "bank_after_tenths": int(first.get("bank", bank)),
            "active_chip": chip,
            "sensitivity_status": sensitivity.get("status", "not_available"),
        },
        "buy_rankings": buy_rankings,
        "sell_rankings": sell_rankings,
        "captaincy": captaincy,
        "chip_plan": {
            "history_status": chip_status,
            "availability": "known_from_supplied_history" if used is not None else "unknown",
            "events": chip_events,
            "expiry_gameweeks": dict(_CHIP_EXPIRY),
            "note": "Schedules are bounded to the supplied forecast horizon and supplied chip history.",
        },
        "rival_comparison": {
            "status": rival_model.get("status", "not_available"),
            "count": int(rival_model.get("count") or 0),
            "top_plan_comparisons": top_plans,
            "note": "Mini-league rival comparisons are not expert-pick consensus.",
        },
        "expert_comparison": {
            "status": "unavailable",
            "source": None,
            "reason": "No verified expert or elite-manager pick feed is present in this preview request.",
            "available_non_expert_comparators": [
                "official_fpl_ownership",
                "user_supplied_mini_league_rivals",
            ],
        },
        "explanation": {
            "summary": explanation,
            "factors": reasons,
            "validation_status": decision.get("validation_status", "not_set"),
            "risk_data_status": decision.get("risk_data_status", "not_available"),
            "sale_price_status": decision.get("sale_price_status", "not_available"),
        },
        "scope": {
            "buy_sell_method": "bounded whole-squad marginal shortlist followed by exact single-transfer legality checks",
            "buy_options_per_selling_player": 8,
            "global_optimum_claimed": False,
            "forecast_or_scoring_model_changed": False,
        },
    }
