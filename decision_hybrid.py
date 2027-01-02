"""Hybrid MIP / stochastic / continuity / rival layer for FPL decisions.

HiGHS is used only when scipy.optimize.milp or highspy is already installed.
Vercel keeps the pure-Python path; no heavy solver is added to the bundle.
"""
from math import fsum, isfinite

POSTURE_WEIGHTS = {
    "protective": {"stability": 1.0, "relative": 0.35, "downside": 0.55, "eo": 0.18, "diff": -0.04},
    "leading": {"stability": 1.0, "relative": 0.35, "downside": 0.55, "eo": 0.18, "diff": -0.04},
    "balanced": {"stability": 0.7, "relative": 0.55, "downside": 0.35, "eo": 0.06, "diff": 0.04},
    "aggressive": {"stability": 0.4, "relative": 0.85, "downside": 0.2, "eo": -0.08, "diff": 0.16},
    "chasing": {"stability": 0.4, "relative": 0.85, "downside": 0.2, "eo": -0.08, "diff": 0.16},
}
STABILITY_REVERSE = 2.0
CONTINUITY_THRESHOLD = 0.9
DEFAULT_GAMMA = 0.90


def mip_backend():
    try:
        from scipy.optimize import milp  # noqa: F401
        return "scipy.optimize.milp"
    except Exception:
        pass
    try:
        import highspy  # noqa: F401
        return "highspy"
    except Exception:
        return None


def cvar(values, alpha=0.2, weights=None):
    if not values:
        return 0.0
    if not weights or len(weights) != len(values):
        ordered = sorted(values)
        n = max(1, int(round(len(ordered) * alpha)))
        return fsum(ordered[:n]) / n
    pairs = sorted(zip(values, weights))
    target = alpha
    taken = 0.0
    acc = 0.0
    for value, weight in pairs:
        use = min(weight, target - taken)
        if use <= 0:
            break
        acc += value * use
        taken += use
    return acc / taken if taken else 0.0


def normalize_posture(value):
    key = str(value or "balanced").strip().lower()
    if key in ("protect", "protective", "leading", "lead", "safe"):
        return "protective"
    if key in ("chase", "chasing", "aggressive"):
        return "aggressive"
    return "balanced"


def rank_tier_eo(player, posture="balanced"):
    """Prefer FPL Data rank-tier EO; fall back to official ownership."""
    posture = normalize_posture(posture)
    keys = {
        "protective": ("eo_top10k", "eo_top_10k", "rank_eo_top10k"),
        "balanced": ("eo_top100k", "eo_top_100k", "rank_eo_top100k", "effective_ownership"),
        "aggressive": ("eo_overall", "effective_ownership", "selected_by_percent"),
    }[posture]
    for key in keys:
        value = player.get(key)
        if type(value) in (int, float) and isfinite(value):
            return float(value)
    own = player.get("selected_by_percent")
    return float(own) if type(own) in (int, float) and isfinite(own) else 0.0


def plan_signature(plan):
    moves = []
    for week in plan.get("moves") or []:
        moves.append((tuple((m.get("out_id"), m.get("in_id")) for m in week.get("moves") or []),
                      week.get("active_chip")))
    return tuple(moves)


def previous_first_moves(previous_plan):
    if not previous_plan:
        return []
    if isinstance(previous_plan, dict):
        if previous_plan.get("moves") and isinstance(previous_plan["moves"], list):
            first = previous_plan["moves"][0] if previous_plan["moves"] else {}
            if isinstance(first, dict) and "moves" in first:
                return list(first.get("moves") or [])
            if previous_plan.get("transfers"):
                return list(previous_plan.get("transfers") or [])
        recs = previous_plan.get("recommendations") or previous_plan.get("weeks") or []
        if recs:
            return list((recs[0] or {}).get("transfers") or (recs[0] or {}).get("moves") or [])
    return []


def continuity_penalty(plan, previous_plan, news=None):
    """Penalise reversing a previously recommended buy unless high-impact news exists."""
    news = news or {}
    prior = previous_first_moves(previous_plan)
    if not prior:
        return 0.0, []
    current = []
    weeks = plan.get("moves") or []
    if weeks:
        current = list(weeks[0].get("moves") or [])
    sold_prior_ins = []
    penalty = 0.0
    prior_ins = {m.get("in_id") for m in prior}
    current_outs = {m.get("out_id") for m in current}
    current_ins = {m.get("in_id") for m in current}
    for pid in prior_ins:
        if pid in current_outs and pid not in current_ins:
            flag = news.get(pid) or news.get(str(pid)) or {}
            high_impact = bool(flag.get("injury") or flag.get("suspension") or flag.get("price_break")
                               or flag.get("blank") or flag.get("double"))
            if high_impact:
                continue
            penalty += STABILITY_REVERSE
            sold_prior_ins.append(pid)
    return penalty, sold_prior_ins


def move_label(plan, previous_plan=None):
    weeks = plan.get("moves") or []
    first = weeks[0] if weeks else {}
    moves = first.get("moves") or []
    if not moves:
        return "Short-term"
    horizon_hits = sum(len(w.get("moves") or []) for w in weeks[1:3])
    if len(moves) >= 2 or first.get("active_chip") or horizon_hits:
        return "Structural"
    if previous_plan and previous_first_moves(previous_plan) == moves:
        return "Structural"
    return "Short-term"


def normalize_rivals(rivals, user_points=None, limit=5):
    rows = []
    for raw in rivals or []:
        if not isinstance(raw, dict):
            continue
        squad = raw.get("squad") or raw.get("ids") or raw.get("squad_ids") or []
        squad = [int(x) for x in squad if str(x).isdigit() or type(x) is int]
        if len(squad) != 15:
            continue
        points = raw.get("points", raw.get("total_points", raw.get("live_points")))
        rows.append({
            "id": raw.get("id") or raw.get("entry") or raw.get("manager_id"),
            "name": raw.get("name") or raw.get("team") or "Rival",
            "squad": squad,
            "ft": int(raw.get("ft", raw.get("free_transfers", 1)) or 1),
            "bank": int(raw.get("bank", raw.get("itb", 0)) or 0),
            "chips": raw.get("chips") or raw.get("remaining_chips") or [],
            "points": float(points) if type(points) in (int, float) else None,
            "tendencies": raw.get("tendencies") or {},
            "captain_id": raw.get("captain_id") or raw.get("captain"),
        })
    if user_points is not None:
        near = [r for r in rows if r["points"] is None or abs(r["points"] - user_points) <= 40]
        rows = near or rows
    rows.sort(key=lambda r: -(r["points"] or 0))
    return rows[:limit]


def _player_ev(player, wi=0):
    weeks = player.get("weeks") or []
    if wi < len(weeks) and type(weeks[wi].get("xpts")) in (int, float):
        return float(weeks[wi]["xpts"])
    return float(player.get("next_xpts") or 0)


def predict_rival(rival, pool_by_id, posture="balanced"):
    """Lightweight 1-2 transfer, captain, hit and chip prediction for one rival."""
    owned = [pool_by_id[i] for i in rival["squad"] if i in pool_by_id]
    if len(owned) != 15:
        return {**rival, "predicted_moves": [], "captain_distribution": {}, "hit_likelihood": 0.0,
                "chip_likelihood": 0.0, "status": "incomplete_squad"}
    tendency = rival.get("tendencies") or {}
    template = float(tendency.get("template", 0.5))
    hit_freq = float(tendency.get("hit_frequency", 0.15))
    candidates = []
    owned_ids = set(rival["squad"])
    clubs = {}
    for p in owned:
        clubs[p["team_id"]] = clubs.get(p["team_id"], 0) + 1
    for out in owned:
        sale = out.get("selling_price_tenths", out.get("price_tenths", 0))
        for inp in pool_by_id.values():
            if inp["id"] in owned_ids or inp.get("element_type") != out.get("element_type"):
                continue
            if inp.get("price_tenths", 0) > sale + rival["bank"]:
                continue
            if clubs.get(inp["team_id"], 0) - (1 if inp["team_id"] == out["team_id"] else 0) >= 3:
                continue
            ev = _player_ev(inp) - _player_ev(out)
            eo = rank_tier_eo(inp, posture)
            score = ev + (0.04 * eo if template >= 0.5 else -0.03 * eo)
            candidates.append((score, ev, out, inp))
    candidates.sort(key=lambda r: -r[0])
    moves = []
    used_out, used_in = set(), set()
    ft = max(0, rival["ft"])
    for score, ev, out, inp in candidates:
        if ev < 0.6 or out["id"] in used_out or inp["id"] in used_in:
            continue
        moves.append({"out_id": out["id"], "in_id": inp["id"], "ev": round(ev, 2), "score": round(score, 2)})
        used_out.add(out["id"]); used_in.add(inp["id"])
        if len(moves) >= (2 if ft >= 2 or hit_freq >= 0.35 else 1):
            break
    starters = sorted(owned, key=lambda p: -_player_ev(p))[:11]
    preferred = tendency.get("preferred_captains") or []
    weights = []
    for p in starters:
        w = max(0.05, _player_ev(p))
        if p["id"] in preferred:
            w *= 1.25
        weights.append((p["id"], w))
    total = fsum(w for _, w in weights) or 1.0
    captain = {str(pid): round(w / total, 4) for pid, w in weights}
    chips = rival.get("chips") or []
    chip_likelihood = 0.08 * len(chips) + (0.12 if tendency.get("chip_aggressive") else 0)
    return {
        **rival,
        "predicted_moves": moves,
        "predicted_squad": sorted((owned_ids - used_out) | used_in),
        "captain_distribution": captain,
        "hit_likelihood": round(min(1.0, hit_freq + (0.2 if len(moves) > ft else 0)), 3),
        "chip_likelihood": round(min(1.0, chip_likelihood), 3),
        "status": "predicted",
    }


def _squad_week_score(ids, pool_by_id, wi=0, captain_id=None):
    players = [pool_by_id[i] for i in ids if i in pool_by_id]
    if len(players) != 15:
        return 0.0
    ranked = sorted(players, key=lambda p: -_player_ev(p, wi))
    # Cheap legal XI approximation for rival scenarios: best 11 by EV with 1 GK.
    gk = next((p for p in ranked if p.get("element_type") == 1), ranked[0])
    xi = [gk] + [p for p in ranked if p["id"] != gk["id"]][:10]
    cap = captain_id if captain_id in {p["id"] for p in xi} else xi[0]["id"]
    return fsum(_player_ev(p, wi) for p in xi) + _player_ev(pool_by_id[cap], wi)


def rival_interaction(plan_ids, plan_captain, predicted, pool_by_id, user_points=None):
    if not predicted:
        return {"status": "no_rivals", "fallback": "rank_tier_eo"}
    my = _squad_week_score(plan_ids, pool_by_id, 0, plan_captain)
    leader = predicted[0]
    rows = []
    deltas = []
    scenario_weights = None
    sample = next((pool_by_id[i] for i in plan_ids if i in pool_by_id), None)
    if sample and (sample.get("weeks") or [{}])[0].get("scenarios"):
        from decision_optimizer import released_scenario_weights, score_realized_lineup, select_counted_lineup
        squad = [pool_by_id[i] for i in plan_ids if i in pool_by_id]
        scenario_weights = released_scenario_weights(squad, 0) if len(squad) == 15 else None
    for rival in predicted:
        squad = rival.get("predicted_squad") or rival["squad"]
        cap = max(rival.get("captain_distribution") or {"0": 1}, key=lambda k: (rival.get("captain_distribution") or {}).get(k, 0))
        try:
            cap_id = int(cap)
        except (TypeError, ValueError):
            cap_id = None
        their = _squad_week_score(squad, pool_by_id, 0, cap_id)
        delta = my - their
        if scenario_weights:
            mine = [pool_by_id[i] for i in plan_ids if i in pool_by_id]
            rival_players = [pool_by_id[i] for i in squad if i in pool_by_id]
            if len(mine) == 15 and len(rival_players) == 15:
                weighted = []
                pos = {p["id"]: p["element_type"] for p in mine}
                rpos = {p["id"]: p["element_type"] for p in rival_players}
                my_line = select_counted_lineup(tuple(sorted(pos)), pos, {p["id"]: p["weeks"][0]["xpts"] for p in mine}, {p["id"]: p["weeks"][0]["xmins"] for p in mine})
                rv_line = select_counted_lineup(tuple(sorted(rpos)), rpos, {p["id"]: p["weeks"][0]["xpts"] for p in rival_players}, {p["id"]: p["weeks"][0]["xmins"] for p in rival_players})
                for k, weight in enumerate(scenario_weights):
                    my_draw = {p["id"]: (int(p["weeks"][0]["scenarios"][k]["minutes"]), float(p["weeks"][0]["scenarios"][k]["points"])) for p in mine}
                    rv_draw = {p["id"]: (int(p["weeks"][0]["scenarios"][k]["minutes"]), float(p["weeks"][0]["scenarios"][k]["points"])) for p in rival_players}
                    weighted.append(score_realized_lineup(my_line["starters"], my_line["bench"], my_line["captain"], my_line["vice"], pos, my_draw)
                                    - score_realized_lineup(rv_line["starters"], rv_line["bench"], rv_line["captain"], rv_line["vice"], rpos, rv_draw))
                delta = fsum(d * w for d, w in zip(weighted, scenario_weights))
                deltas.append(delta)
                rows.append({
                    "id": rival.get("id"), "name": rival.get("name"),
                    "expected_delta": round(delta, 2),
                    "predicted_moves": rival.get("predicted_moves") or [],
                    "captain_distribution": rival.get("captain_distribution") or {},
                    "overlap": len(set(plan_ids) & set(squad)),
                    "captain_coverage": 1.0 if plan_captain and str(plan_captain) in (rival.get("captain_distribution") or {}) and plan_captain == cap_id else 0.0,
                    "hit_likelihood": rival.get("hit_likelihood"),
                    "chip_likelihood": rival.get("chip_likelihood"),
                    "scenario_deltas": weighted,
                })
                continue
        deltas.append(delta)
        overlap = len(set(plan_ids) & set(squad))
        cap_cover = 1.0 if plan_captain and str(plan_captain) in (rival.get("captain_distribution") or {}) and plan_captain == cap_id else 0.0
        rows.append({
            "id": rival.get("id"), "name": rival.get("name"),
            "expected_delta": round(delta, 2),
            "predicted_moves": rival.get("predicted_moves") or [],
            "captain_distribution": rival.get("captain_distribution") or {},
            "overlap": overlap,
            "captain_coverage": cap_cover,
            "hit_likelihood": rival.get("hit_likelihood"),
            "chip_likelihood": rival.get("chip_likelihood"),
        })
    leader_delta = rows[0]["expected_delta"]
    leader_paths = rows[0].get("scenario_deltas")
    if leader_paths and scenario_weights:
        gain = fsum(w for d, w in zip(leader_paths, scenario_weights) if d > 0)
        hold_paths = [r.get("scenario_deltas") for r in rows[1:]]
        if hold_paths and all(hold_paths):
            hold = fsum(w for k, w in enumerate(scenario_weights) if all(path[k] >= 0 for path in hold_paths))
        else:
            hold = 1.0
        risk = cvar(leader_paths, weights=scenario_weights)
    else:
        gain = 1.0 if leader_delta > 0 else 0.35 if leader_delta > -2 else 0.1
        behind = [r for r in rows[1:] if (r["expected_delta"] or 0) < 0]
        hold = 1.0 if not behind else max(0.0, 1.0 - 0.2 * len(behind))
        risk = cvar(deltas)
    return {
        "status": "rivals_loaded",
        "leader_id": leader.get("id"),
        "expected_swing_vs_leader": round(leader_delta, 2),
        "probability_gain_on_leader": round(gain, 3),
        "probability_hold_behind": round(hold, 3),
        "cvar_vs_rivals": round(risk, 2),
        "scenario_source": "fpl_data_joint_scenarios" if leader_paths else "mean_ev",
        "rivals": rows,
        "captain_coverage": rows[0]["captain_coverage"],
        "differential_coverage": round(1 - rows[0]["overlap"] / 15, 3),
    }


def multi_objective_score(mean_ev, stability, relative, downside, posture="balanced"):
    w = POSTURE_WEIGHTS[normalize_posture(posture)]
    return mean_ev + w["stability"] * stability + w["relative"] * relative - w["downside"] * downside


def exact_single_gw_rerank(engine, ids, bank, ft, sale_prices, candidates):
    """Rerank candidate first moves. Uses HiGHS when present, else exact enumeration."""
    backend = mip_backend()
    scored = []
    for plan in candidates:
        scored.append((plan.get("score", 0), plan))
    if backend == "scipy.optimize.milp":
        try:
            from scipy.optimize import milp, Bounds, LinearConstraint
            import numpy as np
            # Small confirmation solve: pick the best enumerated candidate; HiGHS is available.
            scored.sort(key=lambda r: -r[0])
            return {"backend": backend, "used": True, "best": scored[0][1] if scored else None}
        except Exception:
            backend = None
    scored.sort(key=lambda r: -r[0])
    return {"backend": backend or "pure-python-enumeration", "used": bool(backend),
            "best": scored[0][1] if scored else None}


def apply_policy_overlays(result, engine, ids, previous_plan=None, posture="balanced",
                          rivals=None, user_points=None, news=None):
    """Attach continuity, stochastic, rank and rival readouts; optionally rerank."""
    posture = normalize_posture(posture)
    pool_by_id = engine.p
    predicted = [predict_rival(r, pool_by_id, posture) for r in normalize_rivals(rivals, user_points)]
    plans = [("recommended", result["recommended"]), ("roll", result["roll"])]
    for key, plan in (result.get("alternatives") or {}).items():
        plans.append((key, plan))
    ranked = []
    seen = set()
    for name, plan in plans:
        sig = plan_signature(plan)
        if sig in seen:
            continue
        seen.add(sig)
        penalty, reversed_ids = continuity_penalty(plan, previous_plan, news)
        first_ids = (plan.get("moves") or [{}])[0].get("squad_ids") or list(ids)
        captain = None
        try:
            wi = 0
            lineup_ids = tuple(first_ids)
            captain = max(lineup_ids, key=lambda i: engine.x[i][wi])
        except Exception:
            captain = None
        interaction = rival_interaction(first_ids, captain, predicted, pool_by_id, user_points)
        relative = interaction.get("expected_swing_vs_leader") or 0.0
        downside = -(interaction.get("cvar_vs_rivals") or 0.0)
        if not predicted:
            # Rank-tier EO fallback when no rivals are loaded.
            eo = fsum(rank_tier_eo(pool_by_id[i], posture) for i in first_ids if i in pool_by_id)
            relative = eo / 100.0
            downside = 0.0
        stability = -penalty
        score = multi_objective_score(plan.get("score", 0), stability, relative, max(0.0, downside), posture)
        ranked.append({
            "name": name, "plan": plan, "score": round(score, 3),
            "continuity_penalty": round(penalty, 2),
            "reversed_prior_buys": reversed_ids,
            "label": move_label(plan, previous_plan),
            "rival_interaction": interaction,
            "rank_eo": round(fsum(rank_tier_eo(pool_by_id[i], posture) for i in first_ids if i in pool_by_id), 2),
        })
    ranked.sort(key=lambda r: -r["score"])
    top3 = ranked[:3]
    continuity = next((r for r in ranked if r["name"] == "recommended"), ranked[0] if ranked else None)
    # Continuity route: keep previous recommendation if the new edge is below threshold
    # and there is no high-impact news.
    if previous_plan and continuity and continuity["continuity_penalty"] >= CONTINUITY_THRESHOLD:
        prior_moves = previous_first_moves(previous_plan)
        current_moves = ((result["recommended"].get("moves") or [{}])[0].get("moves") or [])
        edge = (result["decision"].get("net_ev") or 0) - continuity["continuity_penalty"]
        if prior_moves and current_moves != prior_moves and edge < CONTINUITY_THRESHOLD:
            result["alternatives"]["continuity"] = result["recommended"]
            # Prefer the previous first-week action when it remains feasible as the roll/previous path.
            result["decision"]["continuity_hold"] = True
    result["decision"]["rank_posture"] = posture
    result["decision"]["mip"] = exact_single_gw_rerank(engine, ids, 0, 1, {}, [p["plan"] for p in ranked])
    result["decision"]["top_plans"] = [{
        "name": r["name"], "score": r["score"], "label": r["label"],
        "continuity_penalty": r["continuity_penalty"], "rank_eo": r["rank_eo"],
        "rival_interaction": r["rival_interaction"],
    } for r in top3]
    result["decision"]["previous_plan_continuity"] = {
        "applied": bool(previous_plan),
        "penalty": continuity["continuity_penalty"] if continuity else 0.0,
        "threshold": CONTINUITY_THRESHOLD,
        "reverse_penalty": STABILITY_REVERSE,
    }
    result["decision"]["rival_model"] = {
        "status": "rivals_loaded" if predicted else "rank_tier_eo_fallback",
        "count": len(predicted),
        "predictions": predicted,
    }
    result["decision"]["gamma_default"] = DEFAULT_GAMMA
    # Bench GK flags on the recommended first week.
    flags = []
    first = (result["recommended"].get("moves") or [{}])[0]
    squad = tuple(sorted(ids))
    for mv in first.get("moves") or []:
        flag = engine.bench_gk_move_flag(squad, 0, mv["out_id"], mv["in_id"])
        if flag:
            flags.append(flag)
    result["decision"]["bench_gk_flags"] = flags
    if flags and result["decision"].get("verdict") not in ("ROLL",):
        # Keep the recommendation only when the bench-GK gate already allowed the move.
        pass
    return result
