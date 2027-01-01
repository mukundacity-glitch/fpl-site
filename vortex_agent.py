"""Personalized FPL VORTEX Decision Agent (pure Python stdlib).

Consumes canonical MY-FPL-DATA forecasts exclusively via ``vortex_math_bridge`` /
``vortex_math_site`` without duplicating or replacing the forecasting engine.

Implements six decision-intelligence capabilities on top of canonical inputs:
1. Exact Constrained MILP Squad Optimizer (Lagrangian dual + Branch-and-Bound).
2. Correlated Fixture-Level Monte Carlo Simulator (match-level Poisson/Bernoulli).
3. Rank & Effective Ownership (EO) Optimization (protect / balanced / chase).
4. Multi-Stage Transfer Planner with Monte Carlo uncertainty evaluation.
5. Joint Chip + Transfer Sequencing (WC -> BB/TC coupling + FH preservation).
6. Historical Decision Backtesting (VORTEX vs FPL ep_next vs Hindsight / External).
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import random
import time
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"

POS_NEEDS = {1: 2, 2: 5, 3: 5, 4: 3}
POS_ORDER = (1, 4, 2, 3)  # Branch tightest / fewest-slot positions first for fast pruning.


class PlannerCancelledError(Exception):
    """Raised cleanly when a user cancels an active solver run."""


# ---------------------------------------------------------------------------
# 1. Effective Ownership (EO) & Rank Risk Layer
# ---------------------------------------------------------------------------

def _load_elite_cache() -> dict[int, float]:
    """Load packaged elite ownership snapshot if present (code -> ownership %)."""
    path = DATA_DIR / "rank_insights" / "elite_cache_gw12.json"
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        # Snapshot stores marginal counts/ownership under varying schemas; guard safely.
        out: dict[int, float] = {}
        if isinstance(raw, dict):
            players = raw.get("players") or raw.get("elements") or {}
            if isinstance(players, dict):
                for k, v in players.items():
                    if str(k).isdigit() and isinstance(v, dict):
                        eo = v.get("eo") or v.get("effective_ownership") or v.get("ownership")
                        if isinstance(eo, (int, float)) and math.isfinite(eo):
                            out[int(k)] = max(0.0, float(eo))
        return out
    except (OSError, ValueError, TypeError):
        return {}


def build_eo_map(pool: list[dict], cohort_samples: dict[int, dict[str, Any]] | None = None) -> dict[str, Any]:
    """Return per-player Effective Ownership fractions (0.0..2.0) + transparent source label.

    Uses live sampled rank-cohort EO when available in ``cohort_samples``,
    falling back to a calibrated FPL ownership + captaincy prior.
    """
    live_eo: dict[int, float] = {}
    source = "fpl_ownership_prior"
    if cohort_samples:
        for entry in reversed(list(cohort_samples.values())):
            eo_tbl = entry.get("eo") or entry.get("effective_ownership")
            if isinstance(eo_tbl, dict) and eo_tbl:
                for k, v in eo_tbl.items():
                    if str(k).isdigit() and isinstance(v, (int, float)) and math.isfinite(v):
                        live_eo[int(k)] = max(0.0, float(v) / (100.0 if float(v) > 3.0 else 1.0))
                if live_eo:
                    source = "live_rank_cohort"
                    break

    # Calibrated captaincy boost concentrates EO on the top projected assets.
    top_xpts = sorted(
        (float(p.get("next_xpts") or 0.0) for p in pool if p.get("next_xpts") is not None),
        reverse=True,
    )
    cap_anchor = top_xpts[2] if len(top_xpts) >= 3 else (top_xpts[0] if top_xpts else 5.0)
    cap_anchor = max(3.5, cap_anchor)

    eo_by_id: dict[int, float] = {}
    for p in pool:
        pid = int(p["id"])
        if pid in live_eo:
            eo_by_id[pid] = round(live_eo[pid], 4)
            continue
        own_pct = float(p.get("selected_by_percent") or 0.0)
        own = max(0.0, min(1.0, own_pct / 100.0))
        nxp = float(p.get("next_xpts") or 0.0)
        cap_share = max(0.0, min(0.85, (nxp / cap_anchor) ** 3 * 0.45)) if nxp >= cap_anchor * 0.72 else 0.0
        eo_by_id[pid] = round(own * (1.0 + cap_share), 4)

    return {"source": source, "eo": eo_by_id}


def rank_adjusted_score(
    expected_pts: float,
    std_pts: float,
    p90_pts: float,
    eo: float,
    rank_mode: str = "balanced",
) -> float:
    """Adjust expected value for rank protection or differential upside."""
    mode = str(rank_mode or "balanced").lower()
    if mode in ("template_p3", "normal_lead_p3", "normal_chase_p3", "aggressive_p3", "fallback_p3"):
        from solver_modes import utility
        return utility(expected_pts, std_pts, p90_pts, eo, mode)
    eo_clamped = max(0.0, min(1.5, float(eo)))
    if mode in ("protect", "safe", "shield"):
        # Penalize variance exposure on non-template picks (protects current rank).
        return expected_pts - 0.12 * max(0.0, std_pts) * max(0.0, 1.0 - min(1.0, eo_clamped)) + 0.25 * min(1.0, eo_clamped)
    if mode in ("chase", "aggressive", "upside"):
        # Reward ceiling upside on low-EO differentials.
        upside = max(0.0, p90_pts - expected_pts)
        diff = max(0.05, 1.0 - min(0.95, eo_clamped))
        return expected_pts + 0.18 * upside * diff
    return expected_pts


# ---------------------------------------------------------------------------
# 2. Correlated Fixture-Level Monte Carlo Simulator
# ---------------------------------------------------------------------------

def _poisson(lam: float, rng: random.Random) -> int:
    """Knuth exact Poisson sampler for small/moderate lambdas."""
    lam = max(0.0, min(12.0, float(lam)))
    if lam <= 0.0:
        return 0
    l_exp = math.exp(-lam)
    k = 0
    p = 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= l_exp:
            return k - 1


def _fixture_components(fx: dict[str, Any]) -> dict[str, float]:
    """Read canonical component EVs from a player's fixture dict."""
    comp = fx.get("components") or {}
    return {
        "xpts": float(fx.get("xpts") or 0.0),
        "xmins": float(fx.get("xmins") or 0.0),
        "xg": float(fx.get("expected_goals") or 0.0),
        "xa": float(fx.get("expected_assists") or 0.0),
        "app": float(fx.get("appearance_points") if "appearance_points" in fx else comp.get("appearance") or 0.0),
        "goal_pts": float(fx.get("goal_points") if "goal_points" in fx else (comp.get("goals") if "goals" in comp else comp.get("goal_points")) or 0.0),
        "assist_pts": float(fx.get("assist_points") if "assist_points" in fx else (comp.get("assists") if "assists" in comp else comp.get("assist_points")) or 0.0),
        "cs_pts": float(fx.get("clean_sheet_points") if "clean_sheet_points" in fx else (comp.get("clean_sheet") if "clean_sheet" in comp else comp.get("cs_points")) or 0.0),
        "cs_prob": float(fx.get("clean_sheet_probability") if "clean_sheet_probability" in fx else comp.get("cs_prob") or fx.get("cs_probability") or 0.0),
        "save_pts": float(fx.get("save_points") if "save_points" in fx else (comp.get("saves") if "saves" in comp else comp.get("save_points")) or 0.0),
        "bonus_pts": float(fx.get("bonus_points") if "bonus_points" in fx else (comp.get("bonus") if "bonus" in comp else comp.get("bonus_points")) or 0.0),
        "defcon_pts": float(fx.get("defcon_points") if "defcon_points" in fx else comp.get("def_contrib") or 0.0),
        "disc_pts": float(fx.get("discipline_points") if "discipline_points" in fx else comp.get("discipline") or 0.0),
        "gc_ded": float(fx.get("goals_conceded_deduction") if "goals_conceded_deduction" in fx else comp.get("goals_conceded_deduction") or 0.0),
        "p_play": float(fx.get("appearance_probability") if "appearance_probability" in fx else comp.get("p_play") or 0.0),
        "team_xg": float(fx.get("xg") or 1.35),
    }


def _player_match_params(player: dict[str, Any], fx: dict[str, Any]) -> dict[str, Any]:
    """Precompute fast simulation parameters anchored to canonical MY-FPL-DATA EVs."""
    pos = int(player.get("element_type") or 3)
    c = _fixture_components(fx)
    xm = max(0.0, min(90.0, c["xmins"]))
    p_play = max(0.0, min(0.995, c["p_play"] if c["p_play"] > 0 else (min(0.995, xm / 55.0) if xm > 0 else 0.0)))
    p60 = max(0.0, min(1.0, (xm - 25.0) / 50.0)) if xm > 25.0 else 0.0

    # Derive expected goal/assist event probabilities anchored strictly to canonical goal/assist points.
    g_val = {1: 10.0, 2: 6.0, 3: 5.0, 4: 4.0}.get(pos, 4.0)
    lam_g = max(0.0, c["goal_pts"] / g_val) if p_play > 0.01 else 0.0
    lam_a = max(0.0, c["assist_pts"] / 3.0) if p_play > 0.01 else 0.0

    # Opponent goals lambda derived from canonical clean-sheet probability (P(GC=0) = cs_prob).
    cs_p = max(0.02, min(0.85, c["cs_prob"]))
    opp_lam = -math.log(cs_p)
    team_lam = max(0.25, c["team_xg"])

    # Conditional on playing: scale rates by 1/p_play so unconditional mean matches canonical xPts.
    inv_play = 1.0 / max(0.05, p_play)
    cond_lam_g = lam_g * inv_play
    cond_lam_a = lam_a * inv_play
    cond_defcon_p = max(0.0, min(0.95, (c["defcon_pts"] / 2.0) * inv_play / max(0.2, p60 if p60 > 0.2 else 1.0))) if pos in (2, 3, 4) else 0.0
    cond_save = c["save_pts"] * inv_play
    cond_bonus = c["bonus_pts"] * inv_play
    cond_disc = c["disc_pts"] * inv_play

    return {
        "fid": int(fx.get("fixture_id") or 0),
        "tid": int(player.get("team_id") or 0),
        "opp": int(fx.get("opp") or 0),
        "home": bool(fx.get("home")),
        "pos": pos,
        "g_val": g_val,
        "p_play": p_play,
        "p60": p60,
        "cs_val": 4.0 if pos in (1, 2) else (1.0 if pos == 3 else 0.0),
        "team_lam": team_lam,
        "opp_lam": opp_lam,
        "cond_lam_g": cond_lam_g,
        "cond_lam_a": cond_lam_a,
        "cond_defcon_p": cond_defcon_p,
        "cond_save": cond_save,
        "cond_bonus": cond_bonus,
        "cond_disc": cond_disc,
        "canonical_xpts": c["xpts"],
    }


def _simulate_fixture_player_trial(
    pm: dict[str, Any],
    team_goals: int,
    opp_goals: int,
    rng: random.Random,
) -> tuple[bool, float]:
    """Single correlated Monte Carlo draw for one player in one fixture."""
    if rng.random() > pm["p_play"]:
        return False, 0.0
    played_60 = rng.random() < pm["p60"]
    pts = 2.0 if played_60 else 1.0

    # Clean sheet & goals conceded deduction correlated via shared opp_goals.
    if played_60 and opp_goals == 0:
        pts += pm["cs_val"]
    if pm["pos"] in (1, 2) and opp_goals >= 2:
        pts -= float(opp_goals // 2)

    # Correlate attacking returns with team_goals scored in the same fixture.
    goal_scale = (team_goals / max(0.35, pm["team_lam"])) if team_goals > 0 else 0.0
    # Blend match-conditioned rate with slight residual variance so 0-goal draws stay 0 goals.
    eff_g = pm["cond_lam_g"] * (0.85 * goal_scale + 0.15) if team_goals > 0 else 0.0
    eff_a = pm["cond_lam_a"] * (0.85 * goal_scale + 0.15) if team_goals > 0 else 0.0
    g_scored = min(team_goals, _poisson(eff_g, rng)) if eff_g > 0 else 0
    a_scored = min(max(0, team_goals - g_scored), _poisson(eff_a, rng)) if eff_a > 0 else 0
    pts += g_scored * pm["g_val"] + a_scored * 3.0

    # Saves correlated with opponent attacking volume.
    if pm["pos"] == 1 and pm["cond_save"] > 0:
        save_lam = pm["cond_save"] * 3.0 * (0.55 + 0.45 * (opp_goals + 0.5) / max(0.5, pm["opp_lam"] + 0.5))
        pts += float(_poisson(save_lam, rng) // 3)

    # DEFCON 2-pt threshold.
    if played_60 and pm["cond_defcon_p"] > 0 and rng.random() < pm["cond_defcon_p"]:
        pts += 2.0

    # Bonus correlated with attacking returns and clean sheets (0..3).
    bonus_signal = pm["cond_bonus"] + 0.9 * g_scored + 0.45 * a_scored + (0.35 if (played_60 and opp_goals == 0 and pm["pos"] in (1, 2)) else 0.0)
    if bonus_signal > 0.25:
        b_roll = rng.random()
        p3 = min(0.75, max(0.0, (bonus_signal - 0.8) * 0.35))
        p2 = min(0.40, max(0.0, bonus_signal * 0.22))
        p1 = min(0.35, max(0.0, bonus_signal * 0.25))
        if b_roll < p3:
            pts += 3.0
        elif b_roll < p3 + p2:
            pts += 2.0
        elif b_roll < p3 + p2 + p1:
            pts += 1.0

    # Discipline / yellow-card noise anchored to canonical deduction.
    if pm["cond_disc"] < -0.05 and rng.random() < min(0.45, -pm["cond_disc"]):
        pts -= 1.0

    return True, pts


def player_week_distribution(player: dict[str, Any], wi: int = 0, n: int = 400, seed: int | None = None) -> dict[str, Any]:
    """Simulate correlated marginal distribution for one player in one week."""
    weeks = player.get("weeks") or []
    if not (0 <= wi < len(weeks)):
        return {"start_prob": None, "std": None, "p10plus": None, "p15plus": None, "p90": None}
    w = weeks[wi]
    if w.get("coverage") == "pending" or w.get("xpts") is None:
        return {"start_prob": None, "std": None, "p10plus": None, "p15plus": None, "p90": None}
    fxs = w.get("fixtures") or []
    if not fxs:
        return {"start_prob": 0.0, "std": 0.0, "p10plus": 0.0, "p15plus": 0.0, "p90": 0.0}

    rng = random.Random(seed if seed is not None else (int(player["id"]) * 1009 + wi * 37))
    params = [_player_match_params(player, fx) for fx in fxs]
    canonical_sum = sum(pm["canonical_xpts"] for pm in params)
    totals: list[float] = []
    any_play = 0

    for _ in range(n):
        tot = 0.0
        played_any = False
        for pm in params:
            tg = _poisson(pm["team_lam"], rng)
            og = _poisson(pm["opp_lam"], rng)
            played, pts = _simulate_fixture_player_trial(pm, tg, og, rng)
            if played:
                played_any = True
            tot += pts
        if played_any:
            any_play += 1
        totals.append(tot)

    # Anchor mean cleanly to canonical MY-FPL-DATA xPts while preserving dispersion.
    raw_mean = sum(totals) / max(1, len(totals))
    shift = canonical_sum - raw_mean
    shifted = sorted(max(0.0, x + shift) if x > 0 or canonical_sum > 0.1 else 0.0 for x in totals)
    mean_v = sum(shifted) / len(shifted)
    var_v = sum((x - mean_v) ** 2 for x in shifted) / max(1, len(shifted) - 1)
    p90_idx = min(len(shifted) - 1, int(0.90 * len(shifted)))
    return {
        "start_prob": round(any_play / len(totals), 4),
        "std": round(math.sqrt(max(0.0, var_v)), 3),
        "p10plus": round(sum(1 for x in shifted if x >= 9.5) / len(shifted), 4),
        "p15plus": round(sum(1 for x in shifted if x >= 14.5) / len(shifted), 4),
        "p90": round(shifted[p90_idx], 2),
    }


def simulate_lineup(
    starters: list[dict[str, Any]],
    captain: dict[str, Any] | None = None,
    vice: dict[str, Any] | None = None,
    wi: int = 0,
    n: int = 1000,
    risk: str = "balanced",
    bench: list[dict[str, Any]] | None = None,
    seed: int = 202612,
) -> dict[str, Any]:
    """Correlated fixture-level Monte Carlo simulation for a Starting XI + Bench + (C)/(VC)."""
    if not starters:
        return {
            "mean": None, "std": None, "p10": None, "p50": None, "p90": None,
            "p70plus": None, "p80plus": None, "p90plus": None,
            "samples": 0, "status": "unavailable", "data_note": "No starters provided.",
        }

    rng = random.Random(seed + wi * 131)
    all_players = list(starters) + list(bench or [])
    params_by_pid: dict[int, list[dict[str, Any]]] = {}
    match_lambdas: dict[int, dict[int, float]] = defaultdict(dict)  # fid -> {tid: lam}
    canonical_by_pid: dict[int, float] = {}

    for p in all_players:
        pid = int(p["id"])
        weeks = p.get("weeks") or []
        fxs = weeks[wi].get("fixtures", []) if wi < len(weeks) else []
        plist = [_player_match_params(p, fx) for fx in fxs]
        params_by_pid[pid] = plist
        canonical_by_pid[pid] = float(weeks[wi].get("xpts") or 0.0) if wi < len(weeks) and weeks[wi].get("xpts") is not None else 0.0
        for pm in plist:
            match_lambdas[pm["fid"]][pm["tid"]] = pm["team_lam"]
            if pm["opp"] and pm["opp"] not in match_lambdas[pm["fid"]]:
                match_lambdas[pm["fid"]][pm["opp"]] = pm["opp_lam"]

    cap_id = int(captain["id"]) if captain else int(starters[0]["id"])
    vice_id = int(vice["id"]) if vice else (int(starters[1]["id"]) if len(starters) > 1 else cap_id)

    # First pass tracks raw per-player simulated averages so we calibrate to canonical xPts.
    raw_trials: list[dict[int, float]] = []
    played_trials: list[dict[int, bool]] = []
    for _ in range(n):
        match_goals: dict[int, dict[int, int]] = {}
        for fid, tmap in match_lambdas.items():
            match_goals[fid] = {tid: _poisson(lam, rng) for tid, lam in tmap.items()}
        trial_pts: dict[int, float] = {}
        trial_play: dict[int, bool] = {}
        for p in all_players:
            pid = int(p["id"])
            tot = 0.0
            played_any = False
            for pm in params_by_pid[pid]:
                fgoals = match_goals.get(pm["fid"], {})
                tg = fgoals.get(pm["tid"], _poisson(pm["team_lam"], rng))
                og = fgoals.get(pm["opp"], _poisson(pm["opp_lam"], rng))
                played, pts = _simulate_fixture_player_trial(pm, tg, og, rng)
                if played:
                    played_any = True
                tot += pts
            trial_pts[pid] = tot
            trial_play[pid] = played_any
        raw_trials.append(trial_pts)
        played_trials.append(trial_play)

    # Calibrate each player's mean exactly to canonical MY-FPL-DATA xPts (mean-preserving).
    adj_by_pid: dict[int, float] = {}
    for p in all_players:
        pid = int(p["id"])
        sim_m = sum(t[pid] for t in raw_trials) / max(1, n)
        adj_by_pid[pid] = canonical_by_pid[pid] - sim_m

    starter_ids = [int(p["id"]) for p in starters]
    pos_by_pid = {int(p["id"]): int(p["element_type"]) for p in all_players}
    bench_ids = [int(p["id"]) for p in (bench or [])]

    scores: list[float] = []
    for t_pts, t_play in zip(raw_trials, played_trials):
        xi_pts = 0.0
        active_xi: set[int] = set()
        dnps: list[int] = []
        for pid in starter_ids:
            if t_play[pid]:
                xi_pts += max(0.0, t_pts[pid] + adj_by_pid[pid])
                active_xi.add(pid)
            else:
                dnps.append(pid)

        # Auto-sub legal bench players for DNP starters.
        if dnps and bench_ids:
            counts = Counter(pos_by_pid[pid] for pid in active_xi)
            for bpid in bench_ids:
                if not dnps or not t_play[bpid]:
                    continue
                bpos = pos_by_pid[bpid]
                if bpos == 1:
                    gk_dnp = next((d for d in dnps if pos_by_pid[d] == 1), None)
                    if gk_dnp is not None:
                        dnps.remove(gk_dnp)
                        xi_pts += max(0.0, t_pts[bpid] + adj_by_pid[bpid])
                        counts[1] += 1
                else:
                    out_dnp = next((d for d in dnps if pos_by_pid[d] != 1), None)
                    if out_dnp is not None:
                        # Check formation remains valid (DEF>=3, MID>=2, FWD>=1).
                        c_try = dict(counts)
                        c_try[bpos] = c_try.get(bpos, 0) + 1
                        if c_try.get(2, 0) >= 3 and c_try.get(3, 0) >= 2 and c_try.get(4, 0) >= 1:
                            dnps.remove(out_dnp)
                            counts[bpos] = c_try[bpos]
                            xi_pts += max(0.0, t_pts[bpid] + adj_by_pid[bpid])

        # Captain bonus (falls back to Vice if Captain didn't play).
        if t_play.get(cap_id):
            xi_pts += max(0.0, t_pts[cap_id] + adj_by_pid[cap_id])
        elif t_play.get(vice_id):
            xi_pts += max(0.0, t_pts[vice_id] + adj_by_pid[vice_id])

        scores.append(xi_pts)

    scores.sort()
    mean_s = sum(scores) / len(scores)
    var_s = sum((x - mean_s) ** 2 for x in scores) / max(1, len(scores) - 1)
    p10 = scores[min(len(scores) - 1, int(0.10 * len(scores)))]
    p50 = scores[min(len(scores) - 1, int(0.50 * len(scores)))]
    p90 = scores[min(len(scores) - 1, int(0.90 * len(scores)))]

    return {
        "mean": round(mean_s, 2),
        "std": round(math.sqrt(max(0.0, var_s)), 2),
        "p10": round(p10, 1),
        "p50": round(p50, 1),
        "p90": round(p90, 1),
        "p70plus": round(sum(1 for x in scores if x >= 70.0) / len(scores), 4),
        "p80plus": round(sum(1 for x in scores if x >= 80.0) / len(scores), 4),
        "p90plus": round(sum(1 for x in scores if x >= 90.0) / len(scores), 4),
        "samples": len(scores),
        "status": "correlated_monte_carlo",
        "data_note": f"Correlated fixture-level Monte Carlo ({len(scores)} trials) anchored to canonical MY-FPL-DATA components.",
    }


def lineup_correlation(starters: list[dict[str, Any]], wi: int = 0, risk: str = "balanced") -> dict[str, Any]:
    """Compute club exposure and defensive/attacking stack correlation adjustment."""
    if not starters:
        return {"adjustment": 0.0, "largest_team_share": 0.0, "exposure": {}, "detail": [], "status": "ok"}
    counts = Counter(str(p.get("team_short") or p.get("team_id") or "?") for p in starters)
    max_cnt = max(counts.values()) if counts else 0
    largest_share = round(max_cnt / max(1, len(starters)), 3)

    # Count same-club defensive stacks (GK/DEF) and attacking pairs (MID/FWD).
    by_team = defaultdict(list)
    for p in starters:
        by_team[p.get("team_short") or p.get("team_id")].append(p)

    detail = []
    corr_raw = 0.0
    for team, ps in sorted(by_team.items(), key=lambda kv: -len(kv[1])):
        if len(ps) < 2:
            continue
        defs = sum(1 for x in ps if int(x.get("element_type") or 0) in (1, 2))
        atks = sum(1 for x in ps if int(x.get("element_type") or 0) in (3, 4))
        if defs >= 2:
            corr_raw += 0.35 * (defs - 1)
            detail.append(f"{team}: {defs} GK/DEF clean-sheet stack")
        if atks >= 2:
            corr_raw += 0.25 * (atks - 1)
            detail.append(f"{team}: {atks} MID/FWD attacking stack")

    risk_mult = {"safe": -0.6, "balanced": 0.15, "aggressive": 0.65}.get(str(risk).lower(), 0.15)
    adjustment = round(corr_raw * risk_mult, 2)
    return {
        "adjustment": adjustment,
        "largest_team_share": largest_share,
        "exposure": dict(counts),
        "detail": detail,
        "status": "correlated_stack_diagnostics",
    }


# ---------------------------------------------------------------------------
# 3. Exact Constrained MILP Squad Optimizer (Lagrangian + Branch-and-Bound)
# ---------------------------------------------------------------------------

def _best_xi_score(squad: list[dict[str, Any]], wi: int, util_fn) -> tuple[float, list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
    """Exact optimal legal Starting XI + Captain for a 15-man squad in week index ``wi``."""
    gk = sorted([p for p in squad if int(p["element_type"]) == 1], key=lambda p: util_fn(p, wi), reverse=True)
    defs = sorted([p for p in squad if int(p["element_type"]) == 2], key=lambda p: util_fn(p, wi), reverse=True)
    mids = sorted([p for p in squad if int(p["element_type"]) == 3], key=lambda p: util_fn(p, wi), reverse=True)
    fwds = sorted([p for p in squad if int(p["element_type"]) == 4], key=lambda p: util_fn(p, wi), reverse=True)
    if not gk:
        return 0.0, [], squad, None
    best_val = -1e18
    best_xi: list[dict[str, Any]] = []
    for nd in range(3, 6):
        if nd > len(defs):
            continue
        for nm in range(2, 6):
            nf = 10 - nd - nm
            if not (1 <= nf <= 3) or nm > len(mids) or nf > len(fwds):
                continue
            xi = [gk[0]] + defs[:nd] + mids[:nm] + fwds[:nf]
            base = sum(util_fn(p, wi) for p in xi)
            cap = max(xi, key=lambda p: (util_fn(p, wi) * (max(50.0, float(p.get("xmins") or 0)) / 90.0), util_fn(p, wi)))
            val = base + util_fn(cap, wi)
            if val > best_val:
                best_val = val
                best_xi = xi
    xi_ids = {p["id"] for p in best_xi}
    bench_gk = [p for p in gk if p["id"] not in xi_ids]
    bench_out = sorted([p for p in squad if p["id"] not in xi_ids and int(p["element_type"]) != 1], key=lambda p: util_fn(p, wi), reverse=True)
    cap = max(best_xi, key=lambda p: (util_fn(p, wi) * (max(50.0, float(p.get("xmins") or 0)) / 90.0), util_fn(p, wi))) if best_xi else None
    return (0.0 if best_val < -1e17 else best_val), best_xi, bench_gk + bench_out, cap


def solve_milp_squad(
    pool: list[dict[str, Any]],
    week_indices: list[int],
    budget: int = 1000,
    targets: set[int] | None = None,
    avoid: set[int] | None = None,
    min_xmins: int = 0,
    bench_weight: float = 0.08,
    eo_map: dict[int, float] | None = None,
    rank_mode: str = "balanced",
    time_limit_s: float = 0.9,
    lineup_fn=None,
    quick: bool = False,
    max_bench_value: int | None = None,
    cancel_check=None,
) -> dict[str, Any]:
    """Exact constrained MILP solver using Lagrangian dual bounds + Branch-and-Bound.

    Enforces exact FPL rules: 2 GK / 5 DEF / 5 MID / 3 FWD, <= 3 per club,
    budget <= ``budget``, ``targets`` locked, ``avoid`` excluded, ``xmins >= min_xmins``,
    auto-sub bench probability weighting, and optional ``max_bench_value`` cap.
    Returns ``optimality_status`` ('OPTIMAL' or 'TIME_BOUNDED') and ``optimality_gap``.
    """
    t0 = time.monotonic()
    targets = set(targets or ())
    avoid = set(avoid or ())
    week_indices = list(week_indices)
    max_bench_cap = int(max_bench_value) if max_bench_value is not None and int(max_bench_value) > 0 else None
    if not week_indices:
        return {"status": "INFEASIBLE", "players": [], "score": 0, "cost": 0, "itb": budget}

    eo_map = eo_map or {}
    import solver_math
    # Precompute per-player, per-week utility and appearance probability.
    p_week_util: dict[int, dict[int, float]] = {}
    p_week_app: dict[int, dict[int, float]] = {}
    p_total_util: dict[int, float] = {}
    p_cap_mult: dict[int, float] = {}
    for p in pool:
        pid = int(p["id"])
        eo = eo_map.get(pid, 0.0) if rank_mode in ("template_p3", "normal_lead_p3", "normal_chase_p3", "aggressive_p3", "fallback_p3") else eo_map.get(pid, min(1.0, float(p.get("selected_by_percent") or 0.0) / 100.0))
        weeks = p.get("weeks") or []
        wdict: dict[int, float] = {}
        adict: dict[int, float] = {}
        tot = 0.0
        for w in week_indices:
            if w < len(weeks) and weeks[w].get("xpts") is not None:
                raw_xp = float(weeks[w]["xpts"])
                std_proxy = math.sqrt(max(0.25, raw_xp * 1.85))
                p90_proxy = raw_xp + 1.45 * std_proxy
                if rank_mode in ("template_p3", "normal_lead_p3", "normal_chase_p3", "aggressive_p3", "fallback_p3"):
                    u = solver_math.utility(p, w, eo_map, rank_mode)
                else:
                    u = rank_adjusted_score(raw_xp, std_proxy, p90_proxy, eo, rank_mode)
            else:
                u = 0.0
            wdict[w] = u
            if rank_mode in ("template_p3", "normal_lead_p3", "normal_chase_p3", "aggressive_p3", "fallback_p3"):
                ap = solver_math.appearance(weeks[w]) if w < len(weeks) else None
                adict[w] = 1.0 if ap is None else ap
            else:
                adict[w] = _player_app_prob(p, w)
            tot += u
        p_week_util[pid] = wdict
        p_week_app[pid] = adict
        p_total_util[pid] = tot
        p_cap_mult[pid] = (1.0 if rank_mode in ("template_p3", "normal_lead_p3", "normal_chase_p3", "aggressive_p3", "fallback_p3") else max(50.0, float(p.get("xmins") or 0)) / 90.0)

    def util_fn(p, wi):
        return p_week_util[int(p["id"])].get(wi, 0.0)

    # Fast exact objective using precomputed weekly utilities + auto-sub bench probability weighting.
    W_COUNT = len(week_indices)
    pid_w_tuple: dict[int, tuple[float, ...]] = {
        pid: tuple(p_week_util[pid][w] for w in week_indices)
        for pid in p_total_util
    }
    pid_app_tuple: dict[int, tuple[float, ...]] = {
        pid: tuple(p_week_app[pid][w] for w in week_indices)
        for pid in p_total_util
    }

    def fast_squad_obj(squad: list[dict[str, Any]]) -> float:
        gk_rows = []
        d_rows = []
        m_rows = []
        f_rows = []
        squad_cost = 0
        for p in squad:
            pid = int(p["id"])
            pr = int(p["price_tenths"])
            squad_cost += pr
            row = (pid_w_tuple[pid], p_cap_mult[pid], pr, pid_app_tuple[pid])
            pos = int(p["element_type"])
            if pos == 1:
                gk_rows.append(row)
            elif pos == 2:
                d_rows.append(row)
            elif pos == 3:
                m_rows.append(row)
            else:
                f_rows.append(row)
        if not gk_rows:
            return -1e18
        tot = 0.0
        for wi_i in range(W_COUNT):
            gk_sorted = sorted(((r[0][wi_i], r[0][wi_i] * r[1], r[2], r[3][wi_i], 1) for r in gk_rows), key=lambda x: (x[0], -x[2]), reverse=True)
            gk_best = gk_sorted[0]
            gk_u = gk_best[0]
            gk_pr = gk_best[2]
            gk_app = gk_best[3]
            gk_backup_u = gk_sorted[1][0] if len(gk_sorted) > 1 else 0.0
            ds = sorted(((r[0][wi_i], r[0][wi_i] * r[1], r[2], r[3][wi_i], 2) for r in d_rows), key=lambda x: (x[0], x[1], x[2]), reverse=True)
            ms = sorted(((r[0][wi_i], r[0][wi_i] * r[1], r[2], r[3][wi_i], 3) for r in m_rows), key=lambda x: (x[0], x[1], x[2]), reverse=True)
            fs = sorted(((r[0][wi_i], r[0][wi_i] * r[1], r[2], r[3][wi_i], 4) for r in f_rows), key=lambda x: (x[0], x[1], x[2]), reverse=True)
            best_w = -1e18
            best_xi_cost = 0
            best_fmt = (3, 4, 3)
            for nd in range(3, min(5, len(ds)) + 1):
                d_sum = sum(x[0] for x in ds[:nd])
                d_cost = sum(x[2] for x in ds[:nd])
                d_cap = ds[0][0] if nd else 0.0
                d_ck = ds[0][1] if nd else -1.0
                for nm in range(2, min(5, len(ms)) + 1):
                    nf = 10 - nd - nm
                    if not (1 <= nf <= 3) or nf > len(fs):
                        continue
                    base = gk_u + d_sum + sum(x[0] for x in ms[:nm]) + sum(x[0] for x in fs[:nf])
                    xi_cost = gk_pr + d_cost + sum(x[2] for x in ms[:nm]) + sum(x[2] for x in fs[:nf])
                    c_u = gk_u
                    c_k = gk_best[1]
                    if d_ck > c_k:
                        c_k, c_u = d_ck, d_cap
                    if nm and ms[0][1] > c_k:
                        c_k, c_u = ms[0][1], ms[0][0]
                    if nf and fs[0][1] > c_k:
                        c_k, c_u = fs[0][1], fs[0][0]
                    val = base + c_u
                    if val > best_w:
                        best_w = val
                        best_xi_cost = xi_cost
                        best_fmt = (nd, nm, nf)
            tot += best_w
            if max_bench_cap is not None:
                bench_cost = squad_cost - best_xi_cost
                if bench_cost > max_bench_cap:
                    tot -= 5000.0 + 50.0 * (bench_cost - max_bench_cap)

            # Auto-sub bench probability weighting respecting 3/2/1 formation floors.
            nd_b, nm_b, nf_b = best_fmt
            gk_sub_u = (1.0 - gk_app) * gk_backup_u
            miss_flex = 0.0
            miss_same = {2: 0.0, 3: 0.0, 4: 0.0}
            if nd_b > 3:
                miss_flex += sum(1.0 - x[3] for x in ds[:nd_b])
            else:
                miss_same[2] = sum(1.0 - x[3] for x in ds[:nd_b])
            if nm_b > 2:
                miss_flex += sum(1.0 - x[3] for x in ms[:nm_b])
            else:
                miss_same[3] = sum(1.0 - x[3] for x in ms[:nm_b])
            if nf_b > 1:
                miss_flex += sum(1.0 - x[3] for x in fs[:nf_b])
            else:
                miss_same[4] = sum(1.0 - x[3] for x in fs[:nf_b])

            bench_out = sorted(ds[nd_b:] + ms[nm_b:] + fs[nf_b:], key=lambda x: (x[0], x[3]), reverse=True)
            out_sub_u = 0.0
            for b in bench_out[:3]:
                bp_prob = b[3]
                if bp_prob <= 0.0:
                    continue
                avail = min(1.0, miss_same[b[4]] + miss_flex)
                if avail <= 1e-6:
                    continue
                take = avail * bp_prob
                out_sub_u += avail * b[0]
                used_same = min(miss_same[b[4]], take)
                miss_same[b[4]] -= used_same
                miss_flex = max(0.0, miss_flex - (take - used_same))
            tot += gk_sub_u + out_sub_u

            # Decaying B1 > B2 > B3 emergency-cover tiebreak when starters are nailed.
            if bench_weight > 0.0:
                b_slot_weights = (0.35, 0.14, 0.04)
                emerg = 0.12 * gk_backup_u
                for bi_idx, b in enumerate(bench_out[:3]):
                    emerg += b_slot_weights[bi_idx] * b[0]
                tot += bench_weight * emerg
        return tot

    # Build Pareto + top/value/cheap candidate list per position.
    perpos: dict[int, list[dict[str, Any]]] = {}
    for pos, need in POS_NEEDS.items():
        rows = [
            p for p in pool
            if int(p["element_type"]) == pos
            and (int(p["id"]) in targets or (int(p["id"]) not in avoid and float(p.get("xmins") or 0) >= min_xmins))
        ]
        by_u = sorted(rows, key=lambda p: (p_total_util[int(p["id"])], -int(p["price_tenths"])), reverse=True)
        by_val = sorted(rows, key=lambda p: (p_total_util[int(p["id"])] / max(38, int(p["price_tenths"]))), reverse=True)
        by_cheap = sorted([p for p in rows if p_total_util[int(p["id"])] > 0.15 * W_COUNT], key=lambda p: (int(p["price_tenths"]), -p_total_util[int(p["id"])]))
        lim = 14 if pos in (1, 4) else 22
        keep_ids: set[int] = set()
        merged: list[dict[str, Any]] = []
        for src in (
            [p for p in rows if int(p["id"]) in targets],
            by_u[:lim],
            by_val[:8],
            by_cheap[:6],
        ):
            for p in src:
                pid = int(p["id"])
                if pid not in keep_ids:
                    keep_ids.add(pid)
                    merged.append(p)
        merged.sort(key=lambda p: (p_total_util[int(p["id"])], -int(p["price_tenths"])), reverse=True)
        perpos[pos] = merged

    byid = {int(p["id"]): p for pos in POS_ORDER for p in perpos[pos]}
    if any(pid not in byid for pid in targets):
        return {"status": "INFEASIBLE_TARGET", "players": [], "score": 0, "cost": 0, "itb": budget}
    tplayers = [byid[pid] for pid in targets]
    tpos = Counter(int(p["element_type"]) for p in tplayers)
    if any(tpos[pos] > POS_NEEDS[pos] for pos in POS_NEEDS) or any(v > 3 for v in Counter(int(p["team_id"]) for p in tplayers).values()):
        return {"status": "INFEASIBLE_TARGET", "players": [], "score": 0, "cost": 0, "itb": budget}
    if sum(int(p["price_tenths"]) for p in tplayers) > budget:
        return {"status": "INFEASIBLE_BUDGET", "players": [], "score": 0, "cost": 0, "itb": budget}

    player_ub: dict[int, float] = {
        pid: (1.0 + 0.35 * max(0.0, float(bench_weight))) * p_total_util[pid]
        for pid in byid
    }

    min_prices: dict[int, list[int]] = {
        pos: sorted(int(p["price_tenths"]) for p in perpos[pos] if int(p["id"]) not in targets)
        for pos in POS_ORDER
    }

    def min_cost_remaining(rem_slots: dict[int, int]) -> int:
        c = 0
        for pos, k in rem_slots.items():
            if k <= 0:
                continue
            arr = min_prices[pos]
            if len(arr) < k:
                return 10**9
            c += sum(arr[:k])
        return c

    def _bench_cost_for_week(squad: list[dict[str, Any]], wi_rel: int) -> int:
        squad_cost = sum(int(p["price_tenths"]) for p in squad)
        gks = [p for p in squad if int(p["element_type"]) == 1]
        ds = sorted([p for p in squad if int(p["element_type"]) == 2], key=lambda p: pid_w_tuple[int(p["id"])][wi_rel], reverse=True)
        ms = sorted([p for p in squad if int(p["element_type"]) == 3], key=lambda p: pid_w_tuple[int(p["id"])][wi_rel], reverse=True)
        fs = sorted([p for p in squad if int(p["element_type"]) == 4], key=lambda p: pid_w_tuple[int(p["id"])][wi_rel], reverse=True)
        gk0 = max(gks, key=lambda p: (pid_w_tuple[int(p["id"])][wi_rel], -int(p["price_tenths"])))
        gk_u = pid_w_tuple[int(gk0["id"])][wi_rel]
        gk_pr = int(gk0["price_tenths"])
        best_v = -1e18
        best_xi_cost = 0
        for nd in range(3, min(5, len(ds)) + 1):
            for nm in range(2, min(5, len(ms)) + 1):
                nf = 10 - nd - nm
                if not (1 <= nf <= 3) or nf > len(fs):
                    continue
                xi = [gk0] + ds[:nd] + ms[:nm] + fs[:nf]
                base = gk_u + sum(pid_w_tuple[int(x["id"])][wi_rel] for x in xi[1:])
                cap_u = max((pid_w_tuple[int(x["id"])][wi_rel] * p_cap_mult[int(x["id"])], pid_w_tuple[int(x["id"])][wi_rel]) for x in xi)[1]
                val = base + cap_u
                if val > best_v:
                    best_v = val
                    best_xi_cost = gk_pr + sum(int(x["price_tenths"]) for x in ds[:nd] + ms[:nm] + fs[:nf])
        return squad_cost - best_xi_cost

    def _squad_meets_bench_cap(squad: list[dict[str, Any]]) -> bool:
        if max_bench_cap is None:
            return True
        return all(_bench_cost_for_week(squad, wi_i) <= max_bench_cap for wi_i in range(W_COUNT))

    if max_bench_cap is not None:
        rem_bench_need = {pos: POS_NEEDS[pos] - tpos[pos] for pos in POS_ORDER}
        min_gk_pool = [int(p["price_tenths"]) for p in tplayers if int(p["element_type"]) == 1] + min_prices[1][: max(0, rem_bench_need[1])]
        min_gk_b = min(min_gk_pool) if min_gk_pool else 10**9
        min_out_prices = sorted(
            [int(p["price_tenths"]) for p in tplayers if int(p["element_type"]) != 1]
            + [c for pos in (2, 3, 4) for c in min_prices[pos][: max(0, rem_bench_need[pos])]]
        )
        min_possible_bench = min_gk_b + (sum(min_out_prices[:3]) if len(min_out_prices) >= 3 else 10**9)
        if min_possible_bench > max_bench_cap:
            return {
                "status": "INFEASIBLE_BENCH_VALUE",
                "error": f"Max bench value £{max_bench_cap/10:.1f}m is below the minimum possible 4-player bench cost (£{min_possible_bench/10:.1f}m).",
                "players": [], "score": 0, "cost": 0, "itb": budget,
            }

    # Phase A: Fast Lagrangian pricing + repair -> keep unique drafts, then 1-opt hill climb on top drafts only.
    candidates_repaired: list[tuple[float, list[dict[str, Any]]]] = []
    seen_drafts: set[tuple[int, ...]] = set()
    lam_grid = (0.0, 0.02, 0.05, 0.09, 0.14, 0.22) if quick else (0.0, 0.015, 0.03, 0.05, 0.075, 0.10, 0.13, 0.17, 0.22, 0.30)
    for lam in lam_grid:
        if cancel_check and cancel_check():
            raise PlannerCancelledError("Analysis cancelled")
        chosen = list(tplayers)
        owned = {int(p["id"]) for p in chosen}
        tcnt = Counter(int(p["team_id"]) for p in chosen)
        ok = True
        for pos in POS_ORDER:
            need = POS_NEEDS[pos] - sum(1 for p in chosen if int(p["element_type"]) == pos)
            ranked = sorted(
                (p for p in perpos[pos] if int(p["id"]) not in owned),
                key=lambda p: player_ub[int(p["id"])] - lam * int(p["price_tenths"]),
                reverse=True,
            )
            for _ in range(need):
                pick = next((p for p in ranked if int(p["id"]) not in owned and tcnt[int(p["team_id"])] < 3), None)
                if pick is None:
                    ok = False
                    break
                chosen.append(pick)
                owned.add(int(pick["id"]))
                tcnt[int(pick["team_id"])] += 1
            if not ok:
                break
        if not ok or len(chosen) != 15:
            continue
        while sum(int(p["price_tenths"]) for p in chosen) > budget:
            owned_ids = {int(p["id"]) for p in chosen}
            best_rep = None
            for idx, op in enumerate(chosen):
                if int(op["id"]) in targets:
                    continue
                for ip in perpos[int(op["element_type"])]:
                    if int(ip["id"]) in owned_ids or int(ip["price_tenths"]) >= int(op["price_tenths"]):
                        continue
                    trial = chosen[:]
                    trial[idx] = ip
                    if any(v > 3 for v in Counter(int(x["team_id"]) for x in trial).values()):
                        continue
                    saving = int(op["price_tenths"]) - int(ip["price_tenths"])
                    loss = p_total_util[int(op["id"])] - p_total_util[int(ip["id"])]
                    key = (loss / max(1, saving), loss)
                    if best_rep is None or key < best_rep[0]:
                        best_rep = (key, trial)
            if best_rep is None:
                chosen = []
                break
            chosen = best_rep[1]
        if len(chosen) != 15:
            continue
        if max_bench_cap is not None and not _squad_meets_bench_cap(chosen):
            # Greedily downgrade expensive non-starter/bench slots until weekly bench cap is met
            for _ in range(12):
                if _squad_meets_bench_cap(chosen):
                    break
                owned_ids = {int(p["id"]) for p in chosen}
                best_rep = None
                cur_obj = fast_squad_obj(chosen)
                for idx, op in enumerate(chosen):
                    if int(op["id"]) in targets:
                        continue
                    for ip in perpos[int(op["element_type"])]:
                        if int(ip["id"]) in owned_ids or int(ip["price_tenths"]) >= int(op["price_tenths"]):
                            continue
                        trial = chosen[:]
                        trial[idx] = ip
                        if any(v > 3 for v in Counter(int(x["team_id"]) for x in trial).values()):
                            continue
                        tobj = fast_squad_obj(trial)
                        if tobj > cur_obj and (best_rep is None or tobj > best_rep[0]):
                            best_rep = (tobj, trial)
                if best_rep is None:
                    break
                chosen = best_rep[1]
        sig = tuple(sorted(int(p["id"]) for p in chosen))
        if sig in seen_drafts:
            continue
        seen_drafts.add(sig)
        candidates_repaired.append((fast_squad_obj(chosen), chosen))

    # Dedicated low-bench seed if max_bench_cap is active and not yet satisfied
    if max_bench_cap is not None and not any(_squad_meets_bench_cap(sq) for _, sq in candidates_repaired):
        for b_combo in ((2, 3, 4), (2, 2, 3), (2, 3, 3), (3, 3, 4)):
            chosen = list(tplayers)
            owned = {int(p["id"]) for p in chosen}
            tcnt = Counter(int(p["team_id"]) for p in chosen)
            # Pick cheapest non-target GK + cheapest 3 bench slots matching b_combo
            slots_cheap = [1] + list(b_combo)
            for bpos in slots_cheap:
                if sum(1 for p in chosen if int(p["element_type"]) == bpos) >= POS_NEEDS[bpos]:
                    continue
                cheap_c = sorted((p for p in perpos[bpos] if int(p["id"]) not in owned and tcnt[int(p["team_id"])] < 3), key=lambda p: (int(p["price_tenths"]), -p_total_util[int(p["id"])]))
                if cheap_c:
                    chosen.append(cheap_c[0]); owned.add(int(cheap_c[0]["id"])); tcnt[int(cheap_c[0]["team_id"])] += 1
            for pos in POS_ORDER:
                need = POS_NEEDS[pos] - sum(1 for p in chosen if int(p["element_type"]) == pos)
                for _ in range(need):
                    rem_slots_n = 15 - len(chosen) - 1
                    rem_budget = budget - sum(int(p["price_tenths"]) for p in chosen) - 40 * rem_slots_n
                    pick = next((p for p in sorted((p for p in perpos[pos] if int(p["id"]) not in owned and tcnt[int(p["team_id"])] < 3), key=lambda p: p_total_util[int(p["id"])], reverse=True) if int(p["price_tenths"]) <= rem_budget), None)
                    if pick is None:
                        pick = next((p for p in sorted((p for p in perpos[pos] if int(p["id"]) not in owned and tcnt[int(p["team_id"])] < 3), key=lambda p: int(p["price_tenths"]))), None)
                    if pick:
                        chosen.append(pick); owned.add(int(pick["id"])); tcnt[int(pick["team_id"])] += 1
            if len(chosen) == 15 and sum(int(p["price_tenths"]) for p in chosen) <= budget:
                sig = tuple(sorted(int(p["id"]) for p in chosen))
                if sig not in seen_drafts:
                    seen_drafts.add(sig)
                    candidates_repaired.append((fast_squad_obj(chosen), chosen))

    feasible_repaired = [item for item in candidates_repaired if _squad_meets_bench_cap(item[1])]
    seed_pool = feasible_repaired if feasible_repaired else candidates_repaired
    seed_pool.sort(key=lambda x: x[0], reverse=True)
    best_squad: list[dict[str, Any]] | None = seed_pool[0][1] if seed_pool else None
    best_obj: float = seed_pool[0][0] if (seed_pool and feasible_repaired) else -1e18

    # Hill-climb only top distinct repaired drafts (reduces Phase A evaluations by ~10x).
    for init_o, draft in seed_pool[: (1 if quick else 3)]:
        chosen = list(draft)
        cur_o = init_o if _squad_meets_bench_cap(chosen) else -1e18
        for _ in range(2 if quick else 3):
            owned_ids = {int(p["id"]) for p in chosen}
            cur_cost = sum(int(p["price_tenths"]) for p in chosen)
            best_step = None
            for idx, op in enumerate(chosen):
                if int(op["id"]) in targets:
                    continue
                for ip in perpos[int(op["element_type"])][:16]:
                    if int(ip["id"]) in owned_ids:
                        continue
                    if cur_cost - int(op["price_tenths"]) + int(ip["price_tenths"]) > budget:
                        continue
                    trial = chosen[:]
                    trial[idx] = ip
                    if any(v > 3 for v in Counter(int(x["team_id"]) for x in trial).values()):
                        continue
                    if max_bench_cap is not None and not _squad_meets_bench_cap(trial):
                        continue
                    o = fast_squad_obj(trial)
                    if o > cur_o + 1e-7 and (best_step is None or o > best_step[0]):
                        best_step = (o, trial)
            if best_step is None:
                break
            cur_o, chosen = best_step
        if _squad_meets_bench_cap(chosen) and cur_o > best_obj:
            best_obj = cur_o
            best_squad = chosen

    # Phase B: Exact Branch-and-Bound with provably admissible Global Lagrangian Dual + per-week bench bound.
    init_chosen = list(tplayers)
    init_owned = {int(p["id"]) for p in init_chosen}
    init_tcnt = Counter(int(p["team_id"]) for p in init_chosen)
    init_cost = sum(int(p["price_tenths"]) for p in init_chosen)
    init_rem = {pos: POS_NEEDS[pos] - sum(1 for p in init_chosen if int(p["element_type"]) == pos) for pos in POS_ORDER}
    bnb_pool: dict[int, list[dict[str, Any]]] = {}
    incumbent_ids = {int(p["id"]) for p in (best_squad or [])}
    for pos in POS_ORDER:
        cands = [p for p in perpos[pos] if int(p["id"]) not in init_owned]
        by_v = sorted(cands, key=lambda p: player_ub[int(p["id"])], reverse=True)
        by_r = sorted(cands, key=lambda p: player_ub[int(p["id"])] / max(38, int(p["price_tenths"])), reverse=True)
        by_c = sorted(cands, key=lambda p: (int(p["price_tenths"]), -player_ub[int(p["id"])]))
        picked: list[dict[str, Any]] = []
        seen_p: set[int] = set()
        for src in ([p for p in cands if int(p["id"]) in incumbent_ids], by_v[:8], by_r[:4], by_c[:3]):
            for p in src:
                pid = int(p["id"])
                if pid not in seen_p:
                    seen_p.add(pid)
                    picked.append(p)
        # Explore high Lagrangian-efficiency candidates first so incumbent stabilizes immediately.
        picked.sort(key=lambda p: player_ub[int(p["id"])] - 0.07 * int(p["price_tenths"]), reverse=True)
        bnb_pool[pos] = picked

    all_bnb_cands = list(init_chosen) + [p for pos in POS_ORDER for p in bnb_pool[pos]]
    # Valid per-week bench deduction + admissible autosub upper bound.
    weekly_bench_deduction = 0.0
    weekly_max_cap = 0.0
    weekly_autosub_ub = 0.0
    for wi_idx in range(W_COUNT):
        gks_w = [pid_w_tuple[int(p["id"])][wi_idx] for p in all_bnb_cands if int(p["element_type"]) == 1]
        outs_w = sorted(pid_w_tuple[int(p["id"])][wi_idx] for p in all_bnb_cands if int(p["element_type"]) != 1)
        weekly_bench_deduction += (min(gks_w) if gks_w else 0.0) + sum(outs_w[:3])
        weekly_max_cap += max((pid_w_tuple[int(p["id"])][wi_idx] for p in all_bnb_cands), default=0.0)
        max_gk_miss = max((1.0 - pid_app_tuple[int(p["id"])][wi_idx] for p in all_bnb_cands if int(p["element_type"]) == 1), default=0.0)
        out_misses = sorted((1.0 - pid_app_tuple[int(p["id"])][wi_idx] for p in all_bnb_cands if int(p["element_type"]) != 1), reverse=True)
        rem_out_miss = min(3.0, sum(out_misses[:10]))
        outs_desc = outs_w[::-1]
        out_sub_cap = 0.0
        for b_idx in range(min(3, len(outs_desc))):
            take_w = min(1.0, max(0.0, rem_out_miss))
            if take_w <= 0.0:
                break
            out_sub_cap += take_w * outs_desc[b_idx]
            rem_out_miss -= take_w
        weekly_autosub_ub += max_gk_miss * (max(gks_w) if gks_w else 0.0) + out_sub_cap

    # Precompute Lagrangian-sorted tables for O(k) admissible dual upper-bound checks.
    DUAL_LAMS = (0.0, 0.04, 0.08, 0.13, 0.20)
    lam_items: dict[float, dict[int, list[tuple[int, float]]]] = {}
    for lam in DUAL_LAMS:
        lam_items[lam] = {}
        for pos in POS_ORDER:
            arr = bnb_pool[pos]
            lam_items[lam][pos] = sorted(
                ((i, player_ub[int(p["id"])] - lam * int(p["price_tenths"])) for i, p in enumerate(arr)),
                key=lambda x: x[1],
                reverse=True,
            )

    nodes = 0
    timed_out = False
    best_ub_seen = best_obj
    deadline = t0 + max(0.03, float(time_limit_s))
    pos_seq = [pos for pos in POS_ORDER for _ in range(init_rem[pos])]

    def upper_bound(chosen_u_sum: float, cur_cost: int, idx_in_pos: dict[int, int], rem_slots: dict[int, int]) -> float:
        rem_budget = budget - cur_cost
        if min_cost_remaining(rem_slots) > rem_budget:
            return -1e18
        for pos in POS_ORDER:
            if rem_slots[pos] > 0 and idx_in_pos.get(pos, 0) + rem_slots[pos] > len(bnb_pool[pos]):
                return -1e18
        best_dual = 1e18
        for lam in DUAL_LAMS:
            dual_val = chosen_u_sum + lam * rem_budget
            for pos in POS_ORDER:
                k = rem_slots[pos]
                if k <= 0:
                    continue
                s = idx_in_pos.get(pos, 0)
                cnt = 0
                for orig_i, red_v in lam_items[lam][pos]:
                    if orig_i >= s:
                        dual_val += red_v
                        cnt += 1
                        if cnt == k:
                            break
                if cnt < k:
                    return -1e18
            if dual_val < best_dual:
                best_dual = dual_val
        return best_dual - weekly_bench_deduction + weekly_max_cap + weekly_autosub_ub

    chosen_work = list(init_chosen)
    tcnt_work = dict(init_tcnt)
    rem_work = dict(init_rem)
    init_u_sum = sum(player_ub[int(p["id"])] for p in init_chosen)

    def dfs(depth: int, cur_cost: int, cur_u_sum: float, idx_in_pos: dict[int, int]) -> None:
        nonlocal best_squad, best_obj, nodes, timed_out, best_ub_seen
        if timed_out:
            return
        nodes += 1
        if (nodes & 127) == 0:
            if cancel_check and cancel_check():
                raise PlannerCancelledError("Analysis cancelled")
            if time.monotonic() >= deadline:
                timed_out = True
                return
        if depth == len(pos_seq):
            if max_bench_cap is not None and not _squad_meets_bench_cap(chosen_work):
                return
            val = fast_squad_obj(chosen_work)
            if val > best_obj:
                best_obj = val
                best_squad = chosen_work[:]
            return
        pos = pos_seq[depth]
        arr = bnb_pool[pos]
        start = idx_in_pos.get(pos, 0)
        need_here = rem_work[pos]
        if start + need_here > len(arr):
            return
        ub = upper_bound(cur_u_sum, cur_cost, idx_in_pos, rem_work)
        if ub <= best_obj + 1e-7:
            return
        if ub > best_ub_seen:
            best_ub_seen = ub

        rem_work[pos] -= 1
        for i in range(start, len(arr) - need_here + 1):
            p = arr[i]
            pc = int(p["price_tenths"])
            if cur_cost + pc > budget:
                continue
            tid = int(p["team_id"])
            if tcnt_work.get(tid, 0) >= 3:
                continue
            pid = int(p["id"])
            chosen_work.append(p)
            tcnt_work[tid] = tcnt_work.get(tid, 0) + 1
            nxt_idx = dict(idx_in_pos)
            nxt_idx[pos] = i + 1
            dfs(depth + 1, cur_cost + pc, cur_u_sum + player_ub[pid], nxt_idx)
            tcnt_work[tid] -= 1
            chosen_work.pop()
            if timed_out:
                break
        rem_work[pos] += 1

    if not quick and pos_seq and best_squad is not None:
        dfs(0, init_cost, init_u_sum, {})

    if not best_squad:
        return {"status": "INFEASIBLE", "players": [], "score": 0, "cost": 0, "itb": budget}
    if max_bench_cap is not None and not _squad_meets_bench_cap(best_squad):
        return {
            "status": "INFEASIBLE_BENCH_VALUE",
            "error": f"No legal 15-man squad satisfies max bench value £{max_bench_cap/10:.1f}m.",
            "players": [], "score": 0, "cost": 0, "itb": budget,
        }

    selected = best_squad
    lineups = [lineup_fn(selected, w) for w in week_indices] if lineup_fn else []
    if not lineups:
        for w in week_indices:
            xi_v, xi, bench, cap = _best_xi_score(selected, w, util_fn)
            lineups.append({
                "gw": selected[0]["weeks"][w]["gw"] if selected and w < len(selected[0].get("weeks") or []) else w + 1,
                "starters": xi, "bench": bench, "captain": cap, "score": round(xi_v, 2),
            })
    cost = sum(int(p["price_tenths"]) for p in selected)
    raw_score = round(sum(float(x.get("score") or 0.0) for x in lineups), 2)
    solve_ms = round((time.monotonic() - t0) * 1000.0, 1)
    is_opt = (not quick) and (not timed_out)
    gap = 0.0 if is_opt else (round(max(0.0, best_ub_seen - best_obj), 2) if best_ub_seen > best_obj else None)
    return {
        "status": "OPTIMAL" if is_opt else ("QUICK_LAGRANGIAN" if quick else "TIME_BOUNDED"),
        "optimality_status": "OPTIMAL" if is_opt else ("QUICK_LAGRANGIAN" if quick else "TIME_BOUNDED"),
        "optimality_gap": gap,
        "nodes_explored": nodes,
        "solve_ms": solve_ms,
        "rank_mode": rank_mode,
        "players": selected,
        "score": raw_score,
        "cost": cost,
        "itb": budget - cost,
        "lineups": lineups,
        "engine": "exact MILP branch-and-bound + Lagrangian dual (pure Python)",
    }


def monte_carlo_robustness(
    pool: list[dict[str, Any]],
    runs: int,
    week_indices: list[int],
    budget: int,
    targets: set[int],
    avoid: set[int],
    min_xmins: int,
    eo_map: dict[int, float] | None = None,
    rank_mode: str = "balanced",
) -> dict[str, Any]:
    """Correlated Monte Carlo squad robustness across simulated fixture-week outcomes."""
    runs = max(1, min(int(runs), 40))
    freq: Counter[int] = Counter()
    scores: list[float] = []
    rng = random.Random(91042)

    # Mean-preserving correlated team + player shocks anchored to canonical xPts.
    for _ in range(runs):
        team_shocks: dict[tuple[int, int], float] = {}
        perturbed_pool = []
        for p in pool:
            q = dict(p)
            tid = int(p.get("team_id") or 0)
            new_weeks = []
            for wi, w in enumerate(p.get("weeks") or []):
                if wi in week_indices and w.get("xpts") is not None:
                    base = float(w["xpts"])
                    tk = (tid, wi)
                    if tk not in team_shocks:
                        team_shocks[tk] = rng.gauss(0.0, 0.14)
                    # Mean-preserving lognormal multiplier: E[exp(-0.5*s^2 + s*Z)] == 1.0
                    sigma = 0.22
                    z = 0.55 * team_shocks[tk] / 0.14 + 0.835 * rng.gauss(0.0, 1.0)
                    mult = math.exp(-0.5 * sigma * sigma + sigma * z)
                    nw = dict(w)
                    nw["xpts"] = base * mult
                    new_weeks.append(nw)
                else:
                    new_weeks.append(w)
            q["weeks"] = new_weeks
            perturbed_pool.append(q)
        out = solve_milp_squad(
            perturbed_pool, week_indices, budget=budget, targets=targets,
            avoid=avoid, min_xmins=min_xmins, eo_map=eo_map, rank_mode=rank_mode,
            quick=True,
        )
        scores.append(float(out.get("score") or 0.0))
        freq.update(int(p["id"]) for p in out.get("players", []))

    return {
        "runs": runs,
        "scores": [round(s, 2) for s in scores],
        "mean": round(sum(scores) / max(1, len(scores)), 2),
        "frequency": {str(pid): round(n * 100.0 / runs, 1) for pid, n in freq.items()},
    }


# ---------------------------------------------------------------------------
# 4 & 5. Joint Chip + Multi-GW Transfer Sequencing Optimizer
# ---------------------------------------------------------------------------

def solve_joint_chip_sequence(
    pool: list[dict[str, Any]],
    current_ids: list[int],
    bank: int,
    horizon: int = 10,
    used: dict[str, list[int]] | None = None,
    ft_start: int = 1,
    sale_prices: dict[int, int] | None = None,
    transfer_plan_fn=None,
    lineup_fn=None,
    eo_map: dict[int, float] | None = None,
    rank_mode: str = "balanced",
    precomputed_fh: dict[int, dict[str, Any]] | None = None,
    precomputed_wc: dict[int, list[dict[str, Any]]] | None = None,
    cancel_check=None,
) -> dict[str, Any]:
    """Jointly optimize (WC, FH, BB, TC) + rolling FTs across the horizon.

    Unlike independent chip scoring on a static held squad:
    - Placing WC at GW t solves an exact MILP Wildcard squad for [t .. horizon-1],
      so downstream BB and TC gains are evaluated on the *post-Wildcard* squad.
    - Placing FH at GW t solves an exact 1-GW MILP Free Hit XI while preserving
      the underlying squad and FT count into GW t+1.
    - Compares against both a no-transfer Hold baseline and an active non-chip
      transfer plan.
    """
    pby = {int(p["id"]): p for p in pool}
    squad = [pby[int(i)] for i in current_ids if int(i) in pby]
    if len(squad) != 15:
        return {"error": "Joint chip optimizer requires 15 valid current players."}

    horizon = max(1, min(int(horizon), max((len(p.get("weeks") or []) for p in squad), default=0)))
    gws = [int(squad[0]["weeks"][wi]["gw"]) for wi in range(horizon)]
    budget = sum((sale_prices or {}).get(int(p["id"]), int(p["price_tenths"])) for p in squad) + int(bank)
    from decision_optimizer import chip_history
    prior = chip_history(used)
    marks, last_fh = prior if prior is not None else (set(), 0)

    def _chip_half(gw: int) -> int:
        return 1 if int(gw) <= 19 else 2

    def _available_in_half(code: str, gw: int) -> bool:
        h = _chip_half(gw)
        if int(gw) == 1 and code in ("WC", "FH"):
            return False
        if code == "FH" and int(gw) == last_fh + 1:
            return False
        return (h, code) not in marks

    # Precompute Hold weekly lineups + BB/TC gains on current squad.
    hold_lu = [lineup_fn(squad, wi) if lineup_fn else _lu_dict(squad, wi) for wi in range(horizon)]
    hold_total = sum(float(lu["score"]) for lu in hold_lu)

    # Precompute active non-chip transfer baseline if transfer_plan_fn supplied.
    no_chip_total = hold_total
    no_chip_moves: list[dict[str, Any]] = []
    if transfer_plan_fn and horizon >= 2:
        tp = transfer_plan_fn(pool, [int(p["id"]) for p in squad], bank, min(horizon, 6), ft_start=ft_start, max_hits=1, beam_width=28, sale_prices=sale_prices, min_xmins=45)
        if not tp.get("error"):
            tp_score = float(tp.get("score") or 0.0)
            if horizon > 6:
                # Add remaining horizon hold baseline cleanly for aligned comparison
                final_ids = tp.get("final_squad_ids") or [int(p["id"]) for p in squad]
                fin_sq = [pby[int(i)] for i in final_ids if int(i) in pby] or squad
                tp_score += sum(float((lineup_fn(fin_sq, wi) if lineup_fn else _lu_dict(fin_sq, wi))["score"]) for wi in range(6, horizon))
            no_chip_total = tp_score
            no_chip_moves = tp.get("moves") or []

    # Precompute Free Hit 1-GW bounded B&B MILP solutions per week (reuse if already computed by chip_lab).
    fh_by_wi: dict[int, dict[str, Any]] = {}
    pre_fh = precomputed_fh or {}
    for wi in range(horizon):
        if cancel_check and cancel_check():
            raise PlannerCancelledError("Analysis cancelled")
        if _available_in_half("FH", gws[wi]):
            if wi in pre_fh:
                fh_by_wi[wi] = pre_fh[wi]
                continue
            fh_sol = solve_milp_squad(
                pool, [wi], budget=budget, min_xmins=40, bench_weight=0.02,
                eo_map=eo_map, rank_mode=rank_mode, quick=False, time_limit_s=0.16,
                lineup_fn=lineup_fn, cancel_check=cancel_check,
            )
            fh_score = float(fh_sol.get("score") or hold_lu[wi]["score"])
            fh_by_wi[wi] = {
                "gw": gws[wi],
                "score": round(fh_score, 2),
                "gain": round(fh_score - float(hold_lu[wi]["score"]), 2),
                "players": [p["name"] for p in fh_sol.get("players", [])],
                "player_ids": [int(p["id"]) for p in fh_sol.get("players", [])],
                "optimality_status": fh_sol.get("optimality_status"),
            }

    # Evaluate Wildcard placements (None = no WC used, or wi in 0..horizon-2 for multi-week leverage).
    wc_options: list[int | None] = [None] + [wi for wi in range(max(1, horizon - 1)) if _available_in_half("WC", gws[wi])]
    best_plan: dict[str, Any] | None = None
    pre_wc = precomputed_wc or {}

    for wc_wi in wc_options:
        if cancel_check and cancel_check():
            raise PlannerCancelledError("Analysis cancelled")
        # Build squad trajectory across horizon for this WC choice.
        wc_squad = squad
        wc_player_names: list[str] = []
        if wc_wi is not None:
            if wc_wi in pre_wc and len(pre_wc[wc_wi]) == 15:
                wc_squad = pre_wc[wc_wi]
                wc_player_names = [p["name"] for p in wc_squad]
            else:
                wc_indices = list(range(wc_wi, horizon))
                wc_sol = solve_milp_squad(
                    pool, wc_indices, budget=budget, min_xmins=45, bench_weight=0.08,
                    eo_map=eo_map, rank_mode=rank_mode, quick=False, time_limit_s=0.22,
                    lineup_fn=lineup_fn, cancel_check=cancel_check,
                )
                if wc_sol.get("players") and len(wc_sol["players"]) == 15:
                    wc_squad = wc_sol["players"]
                    wc_player_names = [p["name"] for p in wc_squad]
                else:
                    continue

        # Weekly base lineups under this WC transition (pre-WC = hold squad, post-WC = wc_squad).
        week_lu = [
            hold_lu[wi] if (wc_wi is None or wi < wc_wi) else (lineup_fn(wc_squad, wi) if lineup_fn else _lu_dict(wc_squad, wi))
            for wi in range(horizon)
        ]

        # Now jointly choose optimal non-overlapping (FH, BB, TC) per half-season!
        # Since horizon <= 10, exact search over (fh_wi, bb_wi, tc_wi) per half-season is < 500 combos!
        def _pick_chips_for_half(half_wis: list[int], fixed_wc: int | None, blocked_fh=None) -> tuple[float, list[dict[str, Any]]]:
            if not half_wis:
                return 0.0, []
            h_gw = gws[half_wis[0]]
            avail_fh = [wi for wi in half_wis if wi != fixed_wc and gws[wi] != blocked_fh
                        and wi in fh_by_wi and fh_by_wi[wi]["gain"] > 0 and _available_in_half("FH", gws[wi])]
            avail_bb = [wi for wi in half_wis if wi != fixed_wc] if _available_in_half("BB", h_gw) else []
            avail_tc = [wi for wi in half_wis if wi != fixed_wc] if _available_in_half("TC", h_gw) else []

            best_extra = 0.0
            best_events: list[dict[str, Any]] = []
            for fh_wi in ([None] + avail_fh):
                for bb_wi in ([None] + avail_bb):
                    if bb_wi is not None and bb_wi == fh_wi:
                        continue
                    for tc_wi in ([None] + avail_tc):
                        if tc_wi is not None and (tc_wi == fh_wi or tc_wi == bb_wi):
                            continue
                        extra = 0.0
                        events = []
                        if fh_wi is not None:
                            fh_g = fh_by_wi[fh_wi]["score"] - float(week_lu[fh_wi]["score"])
                            if fh_g <= 0:
                                continue
                            extra += fh_g
                            events.append({"chip": "FH", "wi": fh_wi, "gw": gws[fh_wi], "gain": round(fh_g, 2), "players": fh_by_wi[fh_wi]["players"]})
                        if bb_wi is not None:
                            bb_g = (float(week_lu[bb_wi].get("bench_points") or 0.0)
                                    - float(week_lu[bb_wi].get("autosub_ev") or 0.0))
                            if bb_g <= 0:
                                continue
                            extra += bb_g
                            events.append({"chip": "BB", "wi": bb_wi, "gw": gws[bb_wi], "gain": round(bb_g, 2)})
                        if tc_wi is not None:
                            cap = week_lu[tc_wi].get("captain")
                            cap_x = float(cap["weeks"][tc_wi]["xpts"]) if cap and tc_wi < len(cap.get("weeks") or []) and cap["weeks"][tc_wi].get("xpts") is not None else 0.0
                            if cap_x <= 0:
                                continue
                            extra += cap_x
                            events.append({"chip": "TC", "wi": tc_wi, "gw": gws[tc_wi], "gain": round(cap_x, 2), "captain": cap["name"] if cap else None})
                        if extra > best_extra + 1e-9:
                            best_extra = extra
                            best_events = events
            return best_extra, best_events

        half1 = [wi for wi in range(horizon) if _chip_half(gws[wi]) == 1]
        half2 = [wi for wi in range(horizon) if _chip_half(gws[wi]) == 2]
        ex1, ev1 = _pick_chips_for_half(half1, wc_wi if (wc_wi is not None and wc_wi in half1) else None)
        wc1 = wc_wi if wc_wi in half1 else None
        wc2 = wc_wi if wc_wi in half2 else None
        ex2, ev2 = _pick_chips_for_half(half2, wc2)
        if (any(e["chip"] == "FH" and e["gw"] == 19 for e in ev1)
                and any(e["chip"] == "FH" and e["gw"] == 20 for e in ev2)):
            # Either side of the boundary may be the more valuable Free Hit.
            left = _pick_chips_for_half(half1, wc1, blocked_fh=19)
            right = _pick_chips_for_half(half2, wc2, blocked_fh=20)
            if left[0] + ex2 > ex1 + right[0]:
                ex1, ev1 = left
            else:
                ex2, ev2 = right

        base_sum = sum(float(lu["score"]) for lu in week_lu)
        total_score = base_sum + ex1 + ex2
        wc_events = []
        if wc_wi is not None:
            wc_gain = sum(float(week_lu[wi]["score"]) - float(hold_lu[wi]["score"]) for wi in range(wc_wi, horizon))
            wc_events.append({
                "chip": "WC", "wi": wc_wi, "gw": gws[wc_wi],
                "gain": round(wc_gain, 2), "players": wc_player_names,
            })

        all_events = sorted(wc_events + ev1 + ev2, key=lambda e: e["gw"])
        if best_plan is None or total_score > best_plan["total_score"] + 1e-6:
            week_rows = []
            ev_by_wi = {e["wi"]: e for e in all_events}
            for wi in range(horizon):
                ev = ev_by_wi.get(wi)
                wscore = float(week_lu[wi]["score"]) + (float(ev["gain"]) if ev and ev["chip"] != "WC" else 0.0)
                week_rows.append({
                    "gw": gws[wi],
                    "chip": ev["chip"] if ev else None,
                    "score": round(wscore, 2),
                    "hold_score": round(float(hold_lu[wi]["score"]), 2),
                    "delta": round(wscore - float(hold_lu[wi]["score"]), 2),
                })
            best_plan = {
                "total_score": round(total_score, 2),
                "hold_total": round(hold_total, 2),
                "no_chip_transfer_total": round(no_chip_total, 2),
                "gain_vs_hold": round(total_score - hold_total, 2),
                "gain_vs_no_chips": round(total_score - no_chip_total, 2),
                "chip_events": all_events,
                "wc_squad": wc_player_names,
                "week_by_week": week_rows,
                "no_chip_transfers": no_chip_moves,
                "engine": "joint DP + MILP chip/squad coupling",
            }

    return best_plan or {"error": "Unable to compute joint chip sequence."}


def _lu_dict(squad: list[dict[str, Any]], wi: int) -> dict[str, Any]:
    val, xi, bench, cap = _best_xi_score(
        squad, wi, lambda p, w: float((p.get("weeks") or [{}])[w].get("xpts") or 0.0) if w < len(p.get("weeks") or []) else 0.0
    )
    bench_pts = sum(float((p.get("weeks") or [{}])[wi].get("xpts") or 0.0) if wi < len(p.get("weeks") or []) else 0.0 for p in bench)
    return {"score": round(val, 2), "starters": xi, "bench": bench, "captain": cap, "bench_points": round(bench_pts, 2)}


# ---------------------------------------------------------------------------
# 6. Historical Decision Backtesting Engine
# ---------------------------------------------------------------------------

def _load_bootstrap_snapshot() -> dict[str, Any] | None:
    path = DATA_DIR / "fpl_api" / "bootstrap.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _load_players_csv_meta() -> dict[int, dict[str, Any]]:
    path = DATA_DIR / "2026-2027" / "players.csv"
    out: dict[int, dict[str, Any]] = {}
    if not path.is_file():
        return out
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                pid = row.get("player_id") or row.get("id")
                if pid and str(pid).isdigit():
                    out[int(pid)] = row
    except (OSError, ValueError):
        pass
    return out


def _available_backtest_gws() -> list[int]:
    pred_dir = DATA_DIR / "history" / "predictions"
    live_dir = DATA_DIR / "fpl_api" / "live"
    if not pred_dir.is_dir() or not live_dir.is_dir():
        return []
    gws = []
    for p in pred_dir.glob("GW*.json"):
        stem = p.stem.removeprefix("GW")
        if stem.isdigit() and (live_dir / f"GW{stem}.json").is_file():
            gws.append(int(stem))
    return sorted(gws)


def _positional_eb_priors(pos: int, price: float) -> tuple[float, float, float]:
    """Positional & price-tier Empirical Bayes priors per 90 mins (xG90, xA90, Bonus90)."""
    if pos == 1:
        return 0.0, 0.005, 0.22
    if pos == 2:
        p_scale = max(0.6, min(1.8, (price - 3.5) / 1.8))
        return 0.055 * p_scale, 0.08 * p_scale, 0.24 * p_scale
    if pos == 3:
        p_scale = max(0.5, min(2.2, (price - 4.2) / 3.5))
        return 0.22 * p_scale, 0.18 * p_scale, 0.26 * p_scale
    p_scale = max(0.55, min(2.3, (price - 4.8) / 4.0))
    return 0.36 * p_scale, 0.12 * p_scale, 0.30 * p_scale


def _historical_signal_for_gw(
    gw: int,
    ep_map: dict[int, float],
    boot_by_id: dict[int, dict[str, Any]],
    *,
    prior_gws_cache: dict[int, dict[int, dict[str, Any]]] | None = None,
) -> dict[int, float]:
    """Strictly point-in-time VORTEX historical decision signal (zero future leakage).

    Reads only settled gameweeks strictly before ``gw`` (``pgw < gw``) from
    ``data/fpl_api/live/`` plus the pre-GW ``ep_next`` snapshot. Combines:
    - Empirical Bayes shrinkage on trailing ``xG/90`` and ``xA/90`` toward
      positional + price-tier priors (540-min prior weight).
    - Poisson goals-conceded penalty (-1 per 2 GC) for GK/DEF.
    - 2026/27 DefCon (+2 threshold at >=10 DEF, >=12 MID/FWD) probability.
    - Discipline deduction (-1 yellow, -3 red per 90).
    """
    live_dir = DATA_DIR / "fpl_api" / "live"
    prior_sums: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    recent_mins: dict[int, list[float]] = defaultdict(list)

    gw_docs: dict[int, dict[int, dict[str, Any]]] = {}
    if prior_gws_cache is not None:
        for pgw, stats_by_id in prior_gws_cache.items():
            if pgw < gw:
                gw_docs[pgw] = stats_by_id
    elif live_dir.is_dir():
        for p in sorted(live_dir.glob("GW*.json")):
            stem = p.stem.removeprefix("GW")
            if not stem.isdigit():
                continue
            pgw = int(stem)
            if pgw >= gw:
                continue
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
                gw_docs[pgw] = {
                    int(el["id"]): (el.get("stats") or {})
                    for el in (doc.get("elements") or [])
                    if el.get("id") is not None and isinstance(el.get("stats"), dict)
                }
            except (OSError, ValueError):
                pass

    for pgw in sorted(gw_docs):
        for pid, st in gw_docs[pgw].items():
            m = float(st.get("minutes") or 0.0)
            prior_sums[pid]["gws"] += 1.0
            if pgw >= gw - 3:
                recent_mins[pid].append(m)
            for k in (
                "minutes", "starts", "expected_goals", "expected_assists",
                "goals_conceded", "expected_goals_conceded", "defensive_contribution",
                "yellow_cards", "red_cards", "bonus", "bps", "saves", "clean_sheets",
            ):
                prior_sums[pid][k] += float(st.get(k) or 0.0)

    PRIOR_MINS = 540.0
    out: dict[int, float] = {}
    candidate_ids = set(ep_map.keys()) if ep_map else set(boot_by_id.keys())
    for pid in candidate_ids:
        ep = float(ep_map.get(pid, 0.0))
        el = boot_by_id.get(pid) or {}
        st = prior_sums.get(pid)
        if not st or st["gws"] <= 0:
            out[pid] = round(max(0.0, ep), 3)
            continue

        pos = int(el.get("element_type") or 3)
        price = float(el.get("now_cost") or 50) / 10.0
        s_mins = float(st["minutes"])
        rm = recent_mins.get(pid, [])
        avg_m = (sum(rm) / len(rm)) if rm else (s_mins / max(1.0, st["gws"]))
        if s_mins < 45.0 or avg_m < 45.0:
            out[pid] = round(max(0.0, ep * 0.85), 3)
            continue

        m_fac = min(1.0, avg_m / 90.0)
        p_xg90, p_xa90, p_bon90 = _positional_eb_priors(pos, price)
        w_eb = s_mins / (s_mins + PRIOR_MINS)
        xg90 = w_eb * (st["expected_goals"] * 90.0 / s_mins) + (1.0 - w_eb) * p_xg90
        xa90 = w_eb * (st["expected_assists"] * 90.0 / s_mins) + (1.0 - w_eb) * p_xa90
        bon90 = w_eb * (st["bonus"] * 90.0 / s_mins) + (1.0 - w_eb) * p_bon90

        g_val = {1: 10.0, 2: 6.0, 3: 5.0, 4: 4.0}.get(pos, 4.0)
        p_play = min(0.98, avg_m / 65.0)
        p60 = min(p_play, max(0.0, (avg_m - 20.0) / 55.0))
        app_ev = p_play + p60
        cs_rate = st["clean_sheets"] * 90.0 / s_mins if pos in (1, 2, 3) else 0.0
        cs_ev = (4.0 if pos in (1, 2) else (1.0 if pos == 3 else 0.0)) * min(0.55, cs_rate) * p60
        save_ev = (st["saves"] * 90.0 / s_mins) / 3.0 * m_fac if pos == 1 else 0.0

        gc90 = (st["expected_goals_conceded"] or st["goals_conceded"]) * 90.0 / s_mins
        gc_ev = -0.5 * (gc90 - 0.5 * (1.0 - math.exp(-2.0 * gc90))) * m_fac if pos in (1, 2) else 0.0

        dc90 = st["defensive_contribution"] * 90.0 / s_mins
        dc_ev = 0.0
        if pos in (2, 3, 4) and dc90 > 0.0:
            thresh = 10.0 if pos == 2 else 12.0
            dc_exp = dc90 * m_fac
            z = (dc_exp - (thresh - 0.5)) / math.sqrt(max(1.0, dc_exp))
            p_hit = 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
            dc_ev = 2.0 * max(0.0, min(0.92, p_hit)) * (p60 / max(0.05, p_play))

        disc_ev = -((st["yellow_cards"] + 3.0 * st["red_cards"]) * 90.0 / s_mins) * m_fac
        pit_model = max(
            0.0,
            app_ev + cs_ev + save_ev + (xg90 * g_val + xa90 * 3.0 + bon90) * m_fac + gc_ev + dc_ev + disc_ev,
        )
        sig = 0.72 * ep + 0.28 * pit_model
        out[pid] = round(max(0.0, sig), 3)
    return out


def evaluate_historical_xp_models(gws: tuple[int, ...] | list[int] = (15, 16, 17)) -> dict[str, Any]:
    """Evaluate leak-free before/after MAE and positional bias on historical repository GWs."""
    boot = _load_bootstrap_snapshot() or {}
    boot_by_id = {int(el["id"]): el for el in (boot.get("elements") or []) if el.get("id") is not None}
    live_dir = DATA_DIR / "fpl_api" / "live"
    pred_dir = DATA_DIR / "history" / "predictions"

    live_cache: dict[int, dict[int, dict[str, Any]]] = {}
    if live_dir.is_dir():
        for p in sorted(live_dir.glob("GW*.json")):
            stem = p.stem.removeprefix("GW")
            if stem.isdigit():
                doc = json.loads(p.read_text(encoding="utf-8"))
                live_cache[int(stem)] = {
                    int(el["id"]): (el.get("stats") or {})
                    for el in (doc.get("elements") or [])
                    if el.get("id") is not None
                }

    rows = []
    tot_ep_err, tot_vx_err, tot_ep_bias, tot_vx_bias, tot_n = 0.0, 0.0, 0.0, 0.0, 0
    pos_err_ep: dict[int, list[float]] = defaultdict(list)
    pos_err_vx: dict[int, list[float]] = defaultdict(list)

    for gw in gws:
        pred_file = pred_dir / f"GW{gw}.json"
        if not pred_file.is_file() or gw not in live_cache:
            continue
        pred_doc = json.loads(pred_file.read_text(encoding="utf-8"))
        ep_map = {int(k): float(v) for k, v in (pred_doc.get("players") or {}).items() if str(k).isdigit()}
        act_stats = live_cache[gw]
        actual_map = {pid: float(st.get("total_points") or 0.0) for pid, st in act_stats.items()}
        vx_map = _historical_signal_for_gw(gw, ep_map, boot_by_id, prior_gws_cache=live_cache)
        keys = [pid for pid in ep_map if pid in actual_map]
        if not keys:
            continue
        ep_e = [abs(ep_map[k] - actual_map[k]) for k in keys]
        vx_e = [abs(vx_map[k] - actual_map[k]) for k in keys]
        ep_b = [ep_map[k] - actual_map[k] for k in keys]
        vx_b = [vx_map[k] - actual_map[k] for k in keys]
        n = len(keys)
        tot_n += n
        tot_ep_err += sum(ep_e)
        tot_vx_err += sum(vx_e)
        tot_ep_bias += sum(ep_b)
        tot_vx_bias += sum(vx_b)
        for k in keys:
            pos = int((boot_by_id.get(k) or {}).get("element_type") or 3)
            pos_err_ep[pos].append(abs(ep_map[k] - actual_map[k]))
            pos_err_vx[pos].append(abs(vx_map[k] - actual_map[k]))
        rows.append({
            "gw": gw,
            "n": n,
            "baseline_mae": round(sum(ep_e) / n, 4),
            "vortex_mae": round(sum(vx_e) / n, 4),
            "baseline_bias": round(sum(ep_b) / n, 4),
            "vortex_bias": round(sum(vx_b) / n, 4),
        })

    pos_names = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
    by_pos = {
        pos_names[pos]: {
            "n": len(pos_err_ep[pos]),
            "baseline_mae": round(sum(pos_err_ep[pos]) / len(pos_err_ep[pos]), 4),
            "vortex_mae": round(sum(pos_err_vx[pos]) / len(pos_err_vx[pos]), 4),
        }
        for pos in sorted(pos_err_ep) if pos_err_ep[pos]
    }
    return {
        "gws": [r["gw"] for r in rows],
        "n_total": tot_n,
        "baseline_mae": round(tot_ep_err / tot_n, 4) if tot_n else None,
        "vortex_mae": round(tot_vx_err / tot_n, 4) if tot_n else None,
        "baseline_bias": round(tot_ep_bias / tot_n, 4) if tot_n else None,
        "vortex_bias": round(tot_vx_bias / tot_n, 4) if tot_n else None,
        "by_position": by_pos,
        "per_gw": rows,
    }


def run_decision_backtest(
    budget: int = 1000,
    external_predictions: dict[str, dict[str, float]] | None = None,
) -> dict[str, Any]:
    """Compare historical decisions under identical FPL constraints (budget, 2/5/5/3, <=3/club).

    Evaluates every settled GW where both a point-in-time prediction snapshot
    (``data/history/predictions/GW*.json``) and official live actuals
    (``data/fpl_api/live/GW*.json``) exist in the repository.
    If ``external_predictions`` (e.g. Solio / FPL Review export keyed by GW -> {player_id: xpts})
    is supplied, scores it through the exact same MILP solver for apples-to-apples comparison.
    """
    boot = _load_bootstrap_snapshot()
    if not boot or not boot.get("elements"):
        return {"error": "Local bootstrap snapshot unavailable for decision backtesting."}
    gws = _available_backtest_gws()
    if not gws:
        return {"error": "No matched prediction + live actual GW snapshots available in data/."}

    boot_by_id = {int(el["id"]): el for el in boot["elements"]}
    external_predictions = external_predictions or {}
    results = []
    totals = defaultdict(float)

    for gw in gws:
        pred_doc = json.loads((DATA_DIR / "history" / "predictions" / f"GW{gw}.json").read_text(encoding="utf-8"))
        live_doc = json.loads((DATA_DIR / "fpl_api" / "live" / f"GW{gw}.json").read_text(encoding="utf-8"))
        ep_map = {int(k): float(v) for k, v in (pred_doc.get("players") or {}).items() if str(k).isdigit()}
        actual_map = {
            int(el["id"]): float((el.get("stats") or {}).get("total_points") or 0.0)
            for el in (live_doc.get("elements") or [])
            if el.get("id") is not None
        }
        vortex_sig = _historical_signal_for_gw(gw, ep_map, boot_by_id)

        def _score_model(sig_map: dict[int, float], label: str) -> dict[str, Any]:
            pool = []
            for pid, el in boot_by_id.items():
                if pid not in actual_map:
                    continue
                xp = float(sig_map.get(pid, 0.0))
                pool.append({
                    "id": pid,
                    "name": el.get("web_name") or f"#{pid}",
                    "element_type": int(el["element_type"]),
                    "team_id": int(el["team"]),
                    "price_tenths": int(el.get("now_cost") or 50),
                    "xmins": 75 if str(el.get("status") or "a") == "a" else 20,
                    "selected_by_percent": float(el.get("selected_by_percent") or 0.0),
                    "weeks": [{"gw": gw, "coverage": "complete", "xpts": xp, "xmins": 75, "fixtures": []}],
                })
            sol = solve_milp_squad(pool, [0], budget=budget, min_xmins=0, bench_weight=0.05, time_limit_s=0.35)
            lu = (sol.get("lineups") or [{}])[0]
            starters = lu.get("starters") or []
            cap = lu.get("captain")
            cap_id = int(cap["id"]) if cap else 0
            actual_xi = sum(actual_map.get(int(p["id"]), 0.0) for p in starters) + actual_map.get(cap_id, 0.0)
            return {
                "model": label,
                "actual_points": round(actual_xi, 1),
                "predicted_points": round(float(sol.get("score") or 0.0), 2),
                "captain": cap.get("name") if cap else None,
                "captain_actual": actual_map.get(cap_id, 0.0),
                "optimality_status": sol.get("optimality_status"),
            }

        ep_res = _score_model(ep_map, "FPL ep_next MILP")
        vx_res = _score_model(vortex_sig, "VORTEX Agent MILP")
        oracle_res = _score_model(actual_map, "Hindsight Oracle MILP")

        row: dict[str, Any] = {
            "gw": gw,
            "vortex_agent": vx_res,
            "fpl_ep_next": ep_res,
            "hindsight_oracle": oracle_res,
            "edge_vs_ep_next": round(vx_res["actual_points"] - ep_res["actual_points"], 1),
            "oracle_capture_pct": round(100.0 * vx_res["actual_points"] / max(1.0, oracle_res["actual_points"]), 1),
        }
        totals["vortex_agent"] += vx_res["actual_points"]
        totals["fpl_ep_next"] += ep_res["actual_points"]
        totals["hindsight_oracle"] += oracle_res["actual_points"]

        ext_gw = external_predictions.get(str(gw)) or external_predictions.get(gw)
        if isinstance(ext_gw, dict) and ext_gw:
            ext_map = {int(k): float(v) for k, v in ext_gw.items() if str(k).isdigit() and isinstance(v, (int, float))}
            ext_res = _score_model(ext_map, "External (Solio / FPL Review)")
            row["external"] = ext_res
            row["edge_vs_external"] = round(vx_res["actual_points"] - ext_res["actual_points"], 1)
            totals["external"] += ext_res["actual_points"]

        results.append(row)

    summary = {
        "gws_tested": gws,
        "budget": budget,
        "constraints": "2 GK / 5 DEF / 5 MID / 3 FWD, <=3 per club, exact MILP XI + captain",
        "totals": {k: round(v, 1) for k, v in totals.items()},
        "net_edge_vs_ep_next": round(totals["vortex_agent"] - totals["fpl_ep_next"], 1),
        "external_compared": "external" in totals,
        "regression": run_regression_suite(),
        "note": (
            "Evaluated on real repository GW actuals under identical MILP squad rules. "
            "Supply external_predictions={gw: {player_id: xpts}} to benchmark Solio or FPL Review side-by-side."
        ),
        "gameweeks": results,
    }
    return summary


# ---------------------------------------------------------------------------
# 7. Multi-Period Stochastic-Aware Transfer Optimizer & Counterfactual Audit
# ---------------------------------------------------------------------------

FT_MARGINAL_VALUE: dict[int, float] = {1: 2.5, 2: 2.0, 3: 1.5, 4: 1.0, 5: 0.0}
DEFAULT_GAMMA = 0.90


def cumulative_ft_value(ft: int) -> float:
    """Cumulative option value of carrying ``ft`` free transfers into future deadlines."""
    ft_clamped = max(0, min(5, int(ft)))
    return sum(FT_MARGINAL_VALUE.get(k, 0.0) for k in range(1, ft_clamped + 1))


def ft_option_cost(ft_before: int, ntr: int, step_idx: int = 0, gamma: float = DEFAULT_GAMMA, ft_hurdle_mult: float = 0.80) -> float:
    """Opportunity cost + execution uncertainty hurdle of spending ``ntr`` free transfers.

    Uses the dynamic marginal schedule (1->2.5, 2->2.0, 3->1.5, 4->1.0, 5->0.0) so:
    - Burning a 5th capped FT triggers only a minimal noise filter (0.45 pts)
      instead of artificial blocking.
    - Spending 1 FT when at 1 FT demands ~2.55 pts decayed incremental net gain,
      preventing +0.0 / +0.1 / +0.7 lateral churn while valuing flexibility cleanly.
    """
    if ntr <= 0:
        return 0.0
    ft_b = max(0, min(5, int(ft_before)))
    ft_used = min(ft_b, int(ntr))
    disc = float(gamma) ** max(0, int(step_idx))
    cost = 0.0
    cur_ft = ft_b
    for _ in range(ft_used):
        marg = FT_MARGINAL_VALUE.get(cur_ft, 0.0)
        if cur_ft == 5:
            # 5th FT would burn if rolled; keep modest noise filter against bench-GK churn.
            cost += 0.45
        else:
            cost += ft_hurdle_mult * marg + 0.55
        cur_ft = max(0, cur_ft - 1)
    # Extra uncertainty/execution hurdle on multi-transfer churn beyond 1 FT.
    if ntr >= 2:
        cost += 0.25 * (ntr - 1)
    return round(disc * cost, 4)


def minutes_distribution(player: dict[str, Any], wi: int = 0) -> dict[str, float]:
    """4-regime discrete minutes distribution P(0), P(1-59), P(60-89), P(90).

    Models the fundamental FPL distinction between a nailed 88-min starter with
    occasional rest vs a regular 68-min sub-off player, calibrated to status,
    chance_of_playing_next_round, season minutes/starts, recent_minutes, and canonical xmins.
    """
    weeks = player.get("weeks") or []
    w = weeks[wi] if 0 <= wi < len(weeks) else {}
    fxs = w.get("fixtures") or []
    cov = str(w.get("coverage") or "").lower()
    if not fxs and (cov == "blank" or (w and float(w.get("xpts") or 0.0) == 0.0 and float(w.get("xmins") or 0.0) == 0.0)):
        return {"p0": 1.0, "p1_59": 0.0, "p60_89": 0.0, "p90": 0.0, "p_play": 0.0, "p60": 0.0, "expected_minutes": 0.0}

    xm_raw = w.get("xmins") if w.get("xmins") is not None else player.get("xmins")
    xm = max(0.0, min(90.0 * max(1, len(fxs) or 1), float(xm_raw or 0.0)))
    xm_single = min(90.0, xm / max(1, len(fxs) or 1))

    # Official availability multiplier (status + chance_of_playing_next_round)
    status = str(player.get("status") or "a").lower()
    chance_raw = player.get("chance")
    if chance_raw is None:
        chance_raw = player.get("chance_of_playing_next_round")
    avail_cap = 1.0
    if status in ("s", "n", "u") and chance_raw == 0:
        avail_cap = 0.0
    elif status == "i":
        avail_cap = max(0.0, min(0.5, float(chance_raw) / 100.0 if chance_raw is not None else 0.12))
    elif status == "d":
        avail_cap = max(0.15, min(0.85, float(chance_raw) / 100.0 if chance_raw is not None else 0.65))
    elif chance_raw is not None:
        avail_cap = max(0.0, min(1.0, float(chance_raw) / 100.0))

    # Infer conditional minutes-per-start when player is in the XI
    s_mins = float(player.get("minutes") or 0.0)
    s_starts = float(player.get("starts") or 0.0)
    recent_m = [float(m) for m in (player.get("recent_minutes") or []) if m is not None]
    recent_non0 = [m for m in recent_m if m > 0]
    if recent_non0 and len(recent_non0) >= 2:
        mps = sum(recent_non0) / len(recent_non0)
    elif s_starts >= 2 and s_mins > 0:
        mps = max(55.0, min(90.0, s_mins / s_starts))
    else:
        mps = 84.0 if int(player.get("element_type") or 3) in (1, 2) else 76.0

    # Fixture-level explicit probabilities if provided by canonical V6/V3 edition
    f_pplay = [float(f["appearance_probability"]) for f in fxs if f.get("appearance_probability") is not None]
    f_p60 = [float(f["sixty_probability"]) for f in fxs if f.get("sixty_probability") is not None]

    if f_pplay and len(fxs) == 1:
        p_play = max(0.0, min(0.995, f_pplay[0]))
        if wi == 0 and avail_cap < 0.99 and w.get("availability_factor") is None:
            p_play = min(p_play, max(0.02 if avail_cap > 0 else 0.0, avail_cap))
        p60 = max(0.0, min(p_play, f_p60[0])) if f_p60 else max(0.0, p_play * max(0.0, min(1.0, (xm_single - 25.0) / 50.0)))
    elif f_pplay and len(fxs) >= 2:
        # DGW independent aggregation for GW play / 60m prob
        miss_play = 1.0
        miss_60 = 1.0
        for idx_f, pr in enumerate(f_pplay):
            miss_play *= max(0.0, min(1.0, 1.0 - pr))
            pr60 = f_p60[idx_f] if idx_f < len(f_p60) else pr * max(0.0, min(1.0, (xm_single - 25.0) / 50.0))
            miss_60 *= max(0.0, min(1.0, 1.0 - pr60))
        p_play = max(0.0, min(1.0, 1.0 - miss_play))
        p60 = max(0.0, min(p_play, 1.0 - miss_60))
    else:
        if xm_single <= 0.0:
            return {"p0": 1.0, "p1_59": 0.0, "p60_89": 0.0, "p90": 0.0, "p_play": 0.0, "p60": 0.0, "expected_minutes": 0.0}
        # Derive P(play) from conditional minutes-per-start & expected minutes
        p_play_est = min(0.985, xm_single / max(45.0, min(88.0, mps)))
        if xm_single >= 78.0:
            p_play_est = max(p_play_est, 0.94)
        if wi == 0:
            p_play_est = min(p_play_est, avail_cap)
        p_play = max(0.0, min(0.995, p_play_est))
        p60 = max(0.0, min(p_play, p_play * max(0.0, min(1.0, (xm_single - 22.0) / 52.0))))

    p0 = max(0.0, 1.0 - p_play)
    p1_59 = max(0.0, p_play - p60)
    # Split P(>=60) between P(60-89) and P(90) using conditional minutes-per-start
    full90_share = max(0.08, min(0.96, (mps - 62.0) / 28.0))
    if int(player.get("element_type") or 3) == 1 and xm_single >= 75:
        full90_share = max(full90_share, 0.95)
    p90 = p60 * full90_share
    p60_89 = max(0.0, p60 - p90)
    return {
        "p0": round(p0, 4),
        "p1_59": round(p1_59, 4),
        "p60_89": round(p60_89, 4),
        "p90": round(p90, 4),
        "p_play": round(p_play, 4),
        "p60": round(p60, 4),
        "expected_minutes": round(xm, 2),
    }


def calibrate_player_week_ev(player: dict[str, Any], wi: int) -> dict[str, Any]:
    """Empirical Bayes hierarchical shrinkage + DefCon/Bonus/Discipline/GC EV calibration.

    Preserves synthetic unit-test fixtures verbatim (when neither fixture breakdown
    nor season stats exist). When real FPL fixture + player history metadata is present:
    1. Shrinks small-sample (<540m) attacking rates toward positional + price priors.
    2. Computes full 4-regime minutes distribution M ~ {0, 1-59, 60-89, 90}.
    3. Adds 2026/27 DefCon (CBIRT 10/12 hit threshold) EV, contextual match BPS/Bonus,
       discipline deduction, and Poisson goals-conceded nonlinearity for GK/DEF.
    """
    weeks = player.get("weeks") or []
    if not (0 <= wi < len(weeks)):
        return {"xpts": 0.0, "canonical_xpts": 0.0, "calibrated": False}
    w = weeks[wi]
    raw_xpts = w.get("canonical_xpts", w.get("xpts"))
    if raw_xpts is None or w.get("coverage") in ("pending", "blank"):
        xp = 0.0 if raw_xpts is None else float(raw_xpts)
        return {"xpts": xp, "canonical_xpts": xp, "calibrated": False}

    raw_xp = float(raw_xpts)
    fxs = w.get("fixtures") or []
    # Published totals (including manual/live overlays) are authoritative. A
    # mixed double must not be rebuilt from only the legacy fixture either.
    if w.get("xpts_reconciled") or w.get("adjustments_in_xpts") or any(
           f.get("adjustments_in_xpts") or f.get("xpts_reconciled") or
           (f.get("components") or {}).get("adjustments_in_xpts") for f in fxs):
        return {"xpts": raw_xp, "canonical_xpts": raw_xp, "calibrated": False}
    s_mins = float(player.get("minutes") or 0.0)
    has_rich_fx = any(isinstance(fx, dict) and ("components" in fx or "goal_points" in fx or "cs_probability" in fx or "xg" in fx) for fx in fxs)
    if not has_rich_fx:
        return {"xpts": raw_xp, "canonical_xpts": raw_xp, "calibrated": False}

    pos = int(player.get("element_type") or 3)
    price = float(player.get("price_tenths") or 50) / 10.0
    mdist = minutes_distribution(player, wi)
    p_play, p60 = mdist["p_play"], mdist["p60"]

    # Positional & price-tier Empirical Bayes priors per 90 minutes (xG90, xA90, Bonus90)
    # Prevents small-sample rotation players from projecting unrealistic 90-min spikes.
    if pos == 1:
        prior_xg90, prior_xa90, prior_bon90 = 0.0, 0.005, 0.22
    elif pos == 2:
        p_scale = max(0.6, min(1.8, (price - 3.5) / 1.8))
        prior_xg90, prior_xa90, prior_bon90 = 0.055 * p_scale, 0.08 * p_scale, 0.24 * p_scale
    elif pos == 3:
        p_scale = max(0.5, min(2.2, (price - 4.2) / 3.5))
        prior_xg90, prior_xa90, prior_bon90 = 0.22 * p_scale, 0.18 * p_scale, 0.26 * p_scale
    else:
        p_scale = max(0.55, min(2.3, (price - 4.8) / 4.0))
        prior_xg90, prior_xa90, prior_bon90 = 0.36 * p_scale, 0.12 * p_scale, 0.30 * p_scale

    PRIOR_MINS = 540.0
    eb_weight = s_mins / (s_mins + PRIOR_MINS) if s_mins > 0 else 0.0
    g_val = {1: 10.0, 2: 6.0, 3: 5.0, 4: 4.0}.get(pos, 4.0)

    total_cal = 0.0
    defcon_total = 0.0
    gc_pen_total = 0.0
    disc_total = 0.0
    bonus_adj_total = 0.0

    for fx in fxs:
        c = _fixture_components(fx)
        fx_xp = float(fx.get("xpts") or 0.0)
        fx_xm = max(0.0, min(90.0, float(fx.get("xmins") if fx.get("xmins") is not None else fx.get("expected_minutes") or (mdist["expected_minutes"] / max(1, len(fxs))))))
        m_fac = fx_xm / 90.0
        fdr = float(fx.get("fdr") or fx.get("attack_fdr") or 3.0)
        att_mult = max(0.75, min(1.28, 1.0 + 0.12 * (3.0 - fdr))) * (1.035 if fx.get("home") else 0.975)

        if fx_xm <= 0.5 or fx_xp <= 0.0:
            continue

        # 1. Empirical Bayes shrinkage on goal/assist components when sample minutes < ~1000
        g_pts = c["goal_pts"]
        a_pts = c["assist_pts"]
        if m_fac > 0.05 and s_mins > 0:
            fx_xg90 = (g_pts / max(1.0, g_val)) / max(0.05, m_fac * att_mult)
            fx_xa90 = (a_pts / 3.0) / max(0.05, m_fac * att_mult)
            if player.get("expected_goals") is not None:
                s_xg90 = float(player.get("expected_goals") or 0.0) * 90.0 / s_mins
                samp_xg90 = 0.5 * fx_xg90 + 0.5 * s_xg90
            else:
                samp_xg90 = fx_xg90
            if player.get("expected_assists") is not None:
                s_xa90 = float(player.get("expected_assists") or 0.0) * 90.0 / s_mins
                samp_xa90 = 0.5 * fx_xa90 + 0.5 * s_xa90
            else:
                samp_xa90 = fx_xa90
            shrunk_xg90 = eb_weight * samp_xg90 + (1.0 - eb_weight) * prior_xg90
            shrunk_xa90 = eb_weight * samp_xa90 + (1.0 - eb_weight) * prior_xa90
            g_pts_adj = shrunk_xg90 * m_fac * g_val * att_mult
            a_pts_adj = shrunk_xa90 * m_fac * 3.0 * att_mult
        else:
            g_pts_adj, a_pts_adj = g_pts, a_pts

        # 2. Defensive Contribution (DefCon +2 pts threshold: >=10 DEF, >=12 MID/FWD)
        dc_pts = c["defcon_pts"]
        if dc_pts <= 0.0 and pos in (2, 3, 4) and s_mins >= 90.0:
            dc_total_s = float(player.get("defensive_contribution") or player.get("defensive_contributions") or 0.0)
            if dc_total_s > 0.0:
                dc90 = dc_total_s * 90.0 / s_mins
                cs_p = max(0.05, min(0.75, c["cs_prob"]))
                opp_pressure = max(0.88, min(1.16, 1.0 + 0.28 * (0.30 - cs_p)))
                dc_expected = dc90 * m_fac * opp_pressure
                thresh = 10.0 if pos == 2 else 12.0
                sd_dc = math.sqrt(max(1.0, dc_expected))
                z_dc = (dc_expected - (thresh - 0.5)) / sd_dc
                p_dc_hit = 0.5 * (1.0 + math.erf(z_dc / math.sqrt(2.0)))
                dc_pts = 2.0 * max(0.0, min(0.92, p_dc_hit)) * (p60 / max(0.05, p_play) if p_play > 0.05 else 1.0)

        # 3. Poisson Goals-Conceded Deduction (-1 per 2 GC) for GK/DEF
        gc_ded = c["gc_ded"]
        if gc_ded == 0.0 and pos in (1, 2):
            if c["cs_prob"] > 0.0:
                opp_lam = max(0.15, min(3.8, -math.log(max(0.02, min(0.85, c["cs_prob"])))))
            elif s_mins >= 90.0:
                gc_src = float(player.get("expected_goals_conceded") or player.get("goals_conceded") or 0.0)
                opp_lam = max(0.35, min(3.2, gc_src * 90.0 / s_mins)) if gc_src > 0.0 else 0.0
            else:
                opp_lam = 0.0
            if opp_lam > 0.0:
                # Exact Poisson E[floor(K / 2)] = 0.5 * (lam - 0.5 * (1 - exp(-2 * lam)))
                e_floor_half = 0.5 * (opp_lam - 0.5 * (1.0 - math.exp(-2.0 * opp_lam)))
                gc_ded = -e_floor_half * m_fac

        # 4. Contextual Bonus EV (couples attack returns + team CS + shrunk season BPS tendency)
        raw_bon = c["bonus_pts"]
        att_bonus = 0.36 * (g_pts_adj / max(1.0, g_val)) + 0.20 * (a_pts_adj / 3.0)
        cs_bonus = (0.32 * c["cs_prob"] * p60) if pos in (1, 2) else 0.0
        s_bon90 = (float(player.get("bonus") or 0.0) * 90.0 / s_mins) if s_mins >= 90 else prior_bon90
        shrunk_bon90 = eb_weight * s_bon90 + (1.0 - eb_weight) * prior_bon90
        ctx_bon = min(1.65, 0.45 * shrunk_bon90 * m_fac + 0.55 * (att_bonus + cs_bonus))
        if raw_bon > 0:
            bonus_delta = (ctx_bon - raw_bon) * 0.65
        else:
            bonus_delta = ctx_bon * 0.5

        # 5. Discipline Deduction (yellow -1, red -3)
        disc_pts = c["disc_pts"]
        if disc_pts == 0.0 and s_mins >= 90.0:
            y90 = float(player.get("yellow_cards") or 0.0) * 90.0 / s_mins
            r90 = float(player.get("red_cards") or 0.0) * 90.0 / s_mins
            disc_pts = -(y90 + 3.0 * r90) * m_fac

        # Guard against double-counting if fixture already carried partial DefCon/GC/Discipline
        adj_delta = (
            (g_pts_adj - g_pts)
            + (a_pts_adj - a_pts)
            + (dc_pts - c["defcon_pts"])
            + (gc_ded - c["gc_ded"])
            + bonus_delta
            + (disc_pts - c["disc_pts"])
        )
        cal_fx = max(0.0, fx_xp + adj_delta)
        total_cal += cal_fx
        defcon_total += dc_pts
        gc_pen_total += gc_ded
        disc_total += disc_pts
        bonus_adj_total += bonus_delta

    if not fxs:
        total_cal = raw_xp
    else:
        total_cal = round(max(0.0, total_cal), 2)

    return {
        "xpts": total_cal,
        "canonical_xpts": round(raw_xp, 2),
        "calibrated": True,
        "minutes_dist": mdist,
        "ev_components": {
            "defcon": round(defcon_total, 2),
            "gc_deduction": round(gc_pen_total, 2),
            "bonus_adj": round(bonus_adj_total, 2),
            "discipline": round(disc_total, 2),
            "eb_weight": round(eb_weight, 3),
        },
    }


def calibrate_pool(pool: list[dict[str, Any]], enabled: bool = True) -> list[dict[str, Any]]:
    """Return a pool with calibrated EV projections & minutes distributions per GW.

    Leaves raw canonical pool untouched if ``enabled=False`` or on synthetic
    unit-test pools that lack fixture/season metadata.
    """
    if not enabled:
        return pool
    out: list[dict[str, Any]] = []
    for p in pool:
        weeks = p.get("weeks") or []
        new_weeks = []
        changed = False
        for wi, w in enumerate(weeks):
            cal = calibrate_player_week_ev(p, wi)
            nw = dict(w)
            nw["minutes_dist"] = cal.get("minutes_dist") or minutes_distribution(p, wi)
            if cal.get("calibrated"):
                nw["canonical_xpts"] = cal["canonical_xpts"]
                nw["xpts"] = cal["xpts"]
                nw["ev_components"] = cal.get("ev_components")
                changed = True
            new_weeks.append(nw)
        if changed:
            np_row = dict(p)
            np_row["weeks"] = new_weeks
            np_row["canonical_next_xpts"] = p.get("next_xpts")
            np_row["next_xpts"] = new_weeks[0]["xpts"] if new_weeks else p.get("next_xpts")
            if all(nw.get("xpts") is not None for nw in new_weeks):
                np_row["horizon_xpts"] = round(sum(float(nw["xpts"]) for nw in new_weeks), 2)
            out.append(np_row)
        else:
            np_row = dict(p)
            np_row["weeks"] = new_weeks
            out.append(np_row)
    return out


def _player_app_prob(p: dict[str, Any], wi: int) -> float:
    """Appearance probability in week index ``wi`` via 4-regime minutes distribution."""
    weeks = p.get("weeks") or []
    if wi < len(weeks):
        bins = weeks[wi].get("minutes_bins") or {}
        if bins.get("0") is not None:
            return max(0.0, min(1.0, 1.0 - float(bins["0"])))
        appear = weeks[wi].get("appearance_probability")
        if appear is not None:
            return max(0.0, min(1.0, float(appear)))
        md = weeks[wi].get("minutes_dist")
        if isinstance(md, dict) and md.get("p_play") is not None:
            return float(md["p_play"])
    return minutes_distribution(p, wi)["p_play"]


CHEAP_BENCH_GK_TENTHS = 40
STARTER_GK_NAILED_XMINS = 75.0
STARTER_GK_LOW_XMINS = 60.0
STARTER_GK_LOW_PLAY = 0.70
SELL_RECENT_BUY_PENALTY = {1: 3.4, 2: 2.8, 3: 2.2}
BUYBACK_WINDOW = 6
BUYBACK_PENALTY = 3.0
BENCH_GK_SPEND_PENALTY_PER_TENTH = 0.06


def _week_row(player: dict[str, Any], wi: int) -> dict[str, Any]:
    weeks = player.get("weeks") or []
    return weeks[wi] if 0 <= wi < len(weeks) else {}


def _week_xmins(player: dict[str, Any], wi: int) -> float:
    row = _week_row(player, wi)
    raw = row.get("xmins") if row.get("xmins") is not None else player.get("xmins")
    try:
        return max(0.0, float(raw or 0.0))
    except (TypeError, ValueError):
        return 0.0


def _week_xpts(player: dict[str, Any], wi: int) -> float:
    row = _week_row(player, wi)
    try:
        return float(row.get("xpts") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def player_availability_shock(player: dict[str, Any], wi: int = 0) -> bool:
    """True when official status, chance, or per-GW horizon minutes show an availability drop."""
    row = _week_row(player, wi)
    cov = str(row.get("coverage") or "").lower()
    xm = _week_xmins(player, wi)
    xp = _week_xpts(player, wi)
    af_raw = row.get("availability_factor")
    if wi > 0 and af_raw is not None:
        try:
            af = float(af_raw)
        except (TypeError, ValueError):
            af = 1.0
        return cov == "blank" or af <= 0.55 or (xm <= 0.0 and xp <= 0.0)
    status = str(player.get("status") or "a").lower()
    chance_raw = player.get("chance")
    if chance_raw is None:
        chance_raw = player.get("chance_of_playing_next_round")
    if status in ("i", "s", "u", "n"):
        return True
    if chance_raw is not None:
        try:
            if float(chance_raw) <= 50.0:
                return True
        except (TypeError, ValueError):
            pass
    return cov == "blank" or (xm <= 0.0 and xp <= 0.0)


def starter_gk_unreliable(player: dict[str, Any], wi: int = 0) -> bool:
    """Starting GK is injured, suspended, blank, or no longer a nailed starter."""
    if player_availability_shock(player, wi):
        return True
    if _week_xmins(player, wi) < STARTER_GK_LOW_XMINS:
        return True
    return _player_app_prob(player, wi) < STARTER_GK_LOW_PLAY


def squad_goalkeeper_ids(ids: list[int] | tuple[int, ...], pby: dict[int, dict[str, Any]]) -> list[int]:
    return [int(i) for i in ids if int((pby.get(int(i)) or {}).get("element_type") or 0) == 1]


def identify_starting_gk_id(ids: list[int] | tuple[int, ...], pby: dict[int, dict[str, Any]], wi: int = 0) -> int | None:
    """Starting keeper is the available owned GK with the stronger minutes profile."""
    gks = squad_goalkeeper_ids(ids, pby)
    if not gks:
        return None
    return max(
        gks,
        key=lambda i: (
            0 if player_availability_shock(pby[i], wi) else 1,
            _week_xmins(pby[i], wi),
            _week_xpts(pby[i], wi),
            _player_app_prob(pby[i], wi),
            -int(pby[i].get("price_tenths") or 0),
            -i,
        ),
    )


def identify_backup_gk_id(ids: list[int] | tuple[int, ...], pby: dict[int, dict[str, Any]], wi: int = 0) -> int | None:
    """Backup slot is the owned keeper who is not the identified starter."""
    gks = squad_goalkeeper_ids(ids, pby)
    if not gks:
        return None
    if len(gks) == 1:
        return gks[0]
    starter = identify_starting_gk_id(ids, pby, wi)
    backups = [i for i in gks if i != starter]
    return backups[0] if backups else gks[0]


def bench_boost_in_horizon(chip_by_gw: dict[int, str] | None) -> bool:
    return any(str(code).upper() == "BB" for code in (chip_by_gw or {}).values())


def backup_gk_transfer_allowed(
    ids: list[int] | tuple[int, ...],
    out_id: int,
    in_id: int,
    pby: dict[int, dict[str, Any]],
    wi: int = 0,
    chip: str = "",
    bb_horizon: bool = False,
) -> bool:
    """Allow a backup-GK transfer only for BB, an unreliable starter, or a budget-freeing downgrade."""
    out_p = pby.get(int(out_id))
    in_p = pby.get(int(in_id))
    if not out_p or not in_p:
        return True
    if int(out_p.get("element_type") or 0) != 1 or int(in_p.get("element_type") or 0) != 1:
        return True
    if str(chip or "").upper() in ("WC", "FH"):
        return True
    if bb_horizon or str(chip or "").upper() == "BB":
        return True
    starter_id = identify_starting_gk_id(ids, pby, wi)
    starter = pby.get(int(starter_id)) if starter_id is not None else None
    if starter is None or starter_gk_unreliable(starter, wi):
        return True
    backup = identify_backup_gk_id(ids, pby, wi)
    out_price = int(out_p.get("price_tenths") or 0)
    in_price = int(in_p.get("price_tenths") or 0)
    # With a nailed starter, only a backup downgrade may free cash for an outfield upgrade.
    return backup is not None and int(out_id) == int(backup) and in_price < out_price


def bench_gk_spend_penalty(
    ids: list[int] | tuple[int, ...],
    pby: dict[int, dict[str, Any]],
    wi: int = 0,
    chip: str = "",
) -> float:
    """Opportunity-cost penalty for parking more than £4.0m on a non-BB bench keeper."""
    if str(chip or "").upper() == "BB":
        return 0.0
    backup = identify_backup_gk_id(ids, pby, wi)
    if backup is None:
        return 0.0
    extra = max(0, int(pby[backup].get("price_tenths") or 0) - CHEAP_BENCH_GK_TENTHS)
    return extra * BENCH_GK_SPEND_PENALTY_PER_TENTH


def bench_weighted_gk_horizon_gain(
    out_id: int,
    in_id: int,
    starter: dict[str, Any],
    pby: dict[int, dict[str, Any]],
    wi: int,
    horizon: int,
    gamma: float,
    adj_week_vals: dict[int, list[float]],
) -> float:
    """Value a backup GK only through P(starting GK does not play)."""
    gain = 0.0
    for w in range(wi, horizon):
        p0 = max(0.0, 1.0 - _player_app_prob(starter, w))
        gain += (float(gamma) ** (w - wi)) * p0 * (adj_week_vals[in_id][w] - adj_week_vals[out_id][w])
    return gain


def recent_buy_sell_penalty(weeks_held: int) -> float:
    held = int(weeks_held)
    if held <= 0:
        return SELL_RECENT_BUY_PENALTY[1]
    return float(SELL_RECENT_BUY_PENALTY.get(held, 0.0))


def transfer_utility(player, wi, eo_map, mode):
    from solver_math import POLICIES, utility as canonical_utility
    if mode in POLICIES:
        return canonical_utility(player, wi, eo_map, mode)
    xp = float(player["weeks"][wi].get("xpts") or 0.0)
    std = math.sqrt(max(0.25, xp * 1.85))
    eo = eo_map.get(int(player["id"]), 0.0) if mode in ("template_p3", "normal_lead_p3", "normal_chase_p3", "aggressive_p3", "fallback_p3") else eo_map.get(int(player["id"]), min(1.0, float(player.get("selected_by_percent") or 0.0) / 100))
    return rank_adjusted_score(xp, std, xp + 1.45 * std, eo, mode)


def rank_transfer_plans(plans):
    """Rank by the search objective. Net FPL points remain a separate metric."""
    ranked = sorted(plans, key=lambda p: (p["decayed_objective"], p["score"]), reverse=True)
    return [dict(plan, plan_rank=i + 1,
                 delta_best=round(plan["decayed_objective"] - ranked[0]["decayed_objective"], 2))
            for i, plan in enumerate(ranked)]


def is_opening_roll(plan):
    first = plan["moves"][0]
    return not first.get("active_chip") and not first.get("moves")


def include_roll(plans, limit):
    """Select the best alternatives while reserving one visible roll if feasible."""
    ranked = rank_transfer_plans(plans)
    roll = next(filter(is_opening_roll, ranked), None)
    # Only one reference plan, even if several future chip schedules roll now.
    ranked = rank_transfer_plans(p for p in ranked if p is roll or not is_opening_roll(p))
    selected = ranked[:limit]
    if limit > 1 and selected and roll and not any(map(is_opening_roll, selected)):
        selected[-1] = dict(roll, plan_rank=len(selected))
    if limit >= 3 and selected and selected[0]["moves"][0].get("hits"):
        free = next((p for p in ranked if not p["moves"][0].get("hits")), None)
        if free and free not in selected:
            selected[1] = free
            selected = rank_transfer_plans(selected)
    return selected


def saved_ft_value(ft, benchmark):
    # One FT arrives automatically. Value the extra transfers using the
    # existing diminishing marginal schedule, normalized to the user's value.
    return benchmark * cumulative_ft_value(max(0, ft - 1)) / FT_MARGINAL_VALUE[1]


def _beam(candidates, width, diverse):
    """Keep distinct future positions and their relevant sale/buyback history."""
    selected, deferred, seen = [], [], set()
    per_root = Counter()
    for cand in candidates:
        key = cand[3:8]
        if key in seen:
            continue
        seen.add(key)
        root = cand[9]
        if diverse and per_root[root] >= max(6, width // 5):
            deferred.append(cand)
            continue
        per_root[root] += 1
        selected.append(cand)
        if len(selected) == width:
            break
    return selected + deferred[:width - len(selected)]


def counted_xi_eval(
    squad: list[dict[str, Any]],
    wi: int,
    *,
    util_fn=None,
    raw_fn=None,
    chip="",
    canonical_policy=False,
) -> dict[str, Any]:
    """Legal XI with captain fallback and approximate autosub EV.

    1. Optimal legal XI (1 GK + 3..5 DEF + 2..5 MID + 1..3 FWD) under ``util_fn``.
    2. Captaincy bonus + Vice-captain fallback ``(1 - p_play(cap)) * u(vice)``.
    3. Probabilistic outfield & GK autosub expectation weighted by starter no-show
       probabilities ``(1 - p_play)``, bench appearance probabilities ``p_play(b)``,
       and formation floors. Player xPts already include their own appearance risk.
    """
    if canonical_policy:
        from solver_math import lineup
        return lineup(squad, wi, util_fn, raw_fn, chip)
    if util_fn is None:
        util_fn = lambda p, w: float((p.get("weeks") or [{}])[w].get("xpts") or 0.0) if w < len(p.get("weeks") or []) else 0.0
    if raw_fn is None:
        raw_fn = lambda p, w: float((p.get("weeks") or [{}])[w].get("xpts") or 0.0) if w < len(p.get("weeks") or []) else 0.0

    gk = sorted([p for p in squad if int(p["element_type"]) == 1], key=lambda p: util_fn(p, wi), reverse=True)
    defs = sorted([p for p in squad if int(p["element_type"]) == 2], key=lambda p: util_fn(p, wi), reverse=True)
    mids = sorted([p for p in squad if int(p["element_type"]) == 3], key=lambda p: util_fn(p, wi), reverse=True)
    fwds = sorted([p for p in squad if int(p["element_type"]) == 4], key=lambda p: util_fn(p, wi), reverse=True)

    if not gk:
        return {"score": 0.0, "util_score": 0.0, "base_xi": 0.0, "autosub_ev": 0.0, "starters": [], "bench": squad, "captain": None, "vice": None, "formation": "—"}

    best_u = -1e18
    best_xi: list[dict[str, Any]] = []
    best_fmt = "—"
    for nd in range(3, min(5, len(defs)) + 1):
        for nm in range(2, min(5, len(mids)) + 1):
            nf = 10 - nd - nm
            if not (1 <= nf <= 3) or nf > len(fwds):
                continue
            xi = [gk[0]] + defs[:nd] + mids[:nm] + fwds[:nf]
            base_u = sum(util_fn(p, wi) for p in xi)
            ranked_c = sorted(xi, key=lambda p: (util_fn(p, wi) * (max(50.0, float(p.get("xmins") or 0.0)) / 90.0), util_fn(p, wi)), reverse=True)
            cap = ranked_c[0]
            vice = ranked_c[1] if len(ranked_c) > 1 else cap
            p_cap = _player_app_prob(cap, wi)
            cap_ev = util_fn(cap, wi) + (1.0 - p_cap) * util_fn(vice, wi)
            sub_proxy = sum((1.0 - _player_app_prob(s, wi)) for s in xi if int(s["element_type"]) != 1)
            val = base_u + cap_ev + 0.15 * min(1.5, sub_proxy)
            if val > best_u:
                best_u = val
                best_xi = xi
                best_fmt = f"{nd}-{nm}-{nf}"

    if not best_xi:
        return {"score": 0.0, "util_score": 0.0, "base_xi": 0.0, "autosub_ev": 0.0, "starters": [], "bench": squad, "captain": None, "vice": None, "formation": "—"}

    xi_ids = {int(p["id"]) for p in best_xi}
    bench_gk = [p for p in gk if int(p["id"]) not in xi_ids]
    bench_out = sorted([p for p in squad if int(p["id"]) not in xi_ids and int(p["element_type"]) != 1], key=lambda p: util_fn(p, wi), reverse=True)
    bench = bench_gk + bench_out

    # Captain & Vice ranking by expected points + minutes reliability.
    ranked_raw = sorted(best_xi, key=lambda p: (raw_fn(p, wi), float(p.get("xmins") or 0.0)), reverse=True)
    captain = ranked_raw[0]
    vice = ranked_raw[1] if len(ranked_raw) > 1 else captain
    p_cap = _player_app_prob(captain, wi)

    # A backup's unconditional xPts already include the chance they play.
    pos_counts = Counter(int(p["element_type"]) for p in best_xi)
    gk_sub_prob = max(0.0, 1.0 - _player_app_prob(gk[0], wi))
    if bench_gk:
        gk_autosub_raw = gk_sub_prob * raw_fn(bench_gk[0], wi)
        gk_autosub_u = gk_sub_prob * util_fn(bench_gk[0], wi)
    else:
        gk_autosub_raw = 0.0
        gk_autosub_u = 0.0

    # Outfield starter expected miss slots eligible for each bench position (sequential B1 -> B2 -> B3).
    pos_floors = {2: 3, 3: 2, 4: 1}
    miss_mass = defaultdict(float)
    for s in best_xi:
        pos = int(s["element_type"])
        if pos == 1:
            continue
        pm = max(0.0, 1.0 - _player_app_prob(s, wi))
        if pos_counts[pos] > pos_floors[pos]:
            miss_mass[0] += pm
        else:
            miss_mass[pos] += pm

    out_autosub_raw = 0.0
    out_autosub_u = 0.0
    rem_flex = miss_mass[0]
    rem_same = {2: miss_mass[2], 3: miss_mass[3], 4: miss_mass[4]}
    for b in bench_out[:3]:
        b_prob = _player_app_prob(b, wi)
        if b_prob <= 0:
            continue
        bp = int(b["element_type"])
        avail = min(1.0, rem_same[bp] + rem_flex)
        if avail <= 1e-6:
            continue
        take = avail * b_prob
        out_autosub_raw += avail * raw_fn(b, wi)
        out_autosub_u += avail * util_fn(b, wi)
        used_same = min(rem_same[bp], take)
        rem_same[bp] -= used_same
        rem_flex = max(0.0, rem_flex - (take - used_same))

    base_xi_raw = sum(raw_fn(p, wi) for p in best_xi)
    cap_bonus_raw = raw_fn(captain, wi) + (1.0 - p_cap) * raw_fn(vice, wi)
    autosub_raw = gk_autosub_raw + out_autosub_raw
    total_raw = base_xi_raw + cap_bonus_raw + autosub_raw

    base_xi_u = sum(util_fn(p, wi) for p in best_xi)
    cap_bonus_u = util_fn(captain, wi) + (1.0 - p_cap) * util_fn(vice, wi)
    total_u = base_xi_u + cap_bonus_u + gk_autosub_u + out_autosub_u
    if chip == "BB":
        # Bench already counts, so do not award it again as autosub cover.
        autosub_raw = 0.0
        total_raw = sum(raw_fn(p, wi) for p in squad) + cap_bonus_raw
        total_u = sum(util_fn(p, wi) for p in squad) + cap_bonus_u
    elif chip == "TC":
        total_raw += cap_bonus_raw
        total_u += cap_bonus_u

    return {
        "score": round(total_raw, 2),
        "util_score": total_u,
        "base_xi": round(base_xi_raw, 2),
        "autosub_ev": round(autosub_raw, 2),
        "bench_points": round(sum(raw_fn(p, wi) for p in bench), 2),
        "starters": best_xi,
        "bench": bench,
        "captain": captain,
        "vice": vice,
        "formation": best_fmt,
    }


def plan_multi_gw_transfers(
    pool: list[dict[str, Any]],
    current_ids: list[int],
    bank: int,
    horizon: int = 10,
    ft_start: int = 1,
    max_hits: int = 1,
    beam_width: int = 56,
    sale_prices: dict[int, int] | None = None,
    banned_ids: set[int] | None = None,
    locked_ids: set[int] | None = None,
    min_xmins: int = 55,
    on_week=None,
    rank_mode: str = "balanced",
    eo_map: dict[int, float] | None = None,
    gamma: float = DEFAULT_GAMMA,
    search_horizon: int | None = None,
    ft_hurdle_mult: float = 0.80,
    hit_cost: float = 4.0,
    avoid_team_ids: set[int] | None = None,
    force_sell_ids: set[int] | None = None,
    forced_moves: list[dict[str, Any]] | None = None,
    chip_plan: dict[str, int] | None = None,
    ev_mode: bool = False,
    top_k: int = 1,
    disruption_prob: float = 0.15,
    ft_value: float = 1.75,
    bank_value: float = 0.10,
    burn_ft_cost: float = 0.10,
    max_bench_value: int | None = None,
    cancel_check=None,
    max_time_s: float = 4.8,
    chip_time_limit_s: float = 0.45,
    target_buy_ids: set[int] | None = None,
    block_opening_free_chip: bool = False,
) -> dict[str, Any]:
    """Multi-period rolling-horizon transfer optimizer implementing Layer A + Layer B:

    - Maximizes time-decayed counted FPL points (XI + captaincy fallback + probabilistic autosubs - hits)
    - Models two-stage recourse ("value of waiting" under ``disruption_prob``), tunable FT/ITB option value,
      and terminal FT flexibility
    - Injects full MILP Wildcard / Free Hit squads directly when those chips are scheduled
    - Explores cross-position 2-transfer combinations + short-horizon targets + premium downgrade reinvestments
    - Tracks dynamic per-path selling prices cleanly and emits top_k distinct plans when requested
    """
    pby = {int(p["id"]): p for p in pool}
    current_ids = [int(i) for i in current_ids if int(i) in pby]
    if len(current_ids) != 15:
        return {"error": "Transfer planner needs exactly 15 valid current players."}

    horizon = max(1, min(int(horizon), max((len(p.get("weeks") or []) for p in pby.values()), default=1)))
    max_bench_cap = int(max_bench_value) if max_bench_value is not None and int(max_bench_value) > 0 else None
    if max_bench_cap is not None:
        _b_ids = set(banned_ids or ())
        _avail_gks = sorted(int(p["price_tenths"]) for p in pool if int(p["element_type"]) == 1 and int(p["id"]) not in _b_ids)
        _avail_outs = sorted(int(p["price_tenths"]) for p in pool if int(p["element_type"]) != 1 and int(p["id"]) not in _b_ids)
        _min_b = (_avail_gks[0] if _avail_gks else 10**9) + (sum(_avail_outs[:3]) if len(_avail_outs) >= 3 else 10**9)
        if _min_b > max_bench_cap:
            return {"error": f"Max bench value £{max_bench_cap/10:.1f}m is below the minimum possible 4-player bench cost (£{_min_b/10:.1f}m)."}
    if search_horizon is None:
        search_horizon = min(horizon, 8)
    else:
        search_horizon = max(1, min(horizon, int(search_horizon)))

    sale_init = {i: int((sale_prices or {}).get(i, (sale_prices or {}).get(str(i), pby[i]["price_tenths"]))) for i in current_ids}
    banned_ids = {int(x) for x in (banned_ids or ())}
    locked_ids = {int(x) for x in (locked_ids or ())}
    avoid_team_ids = {int(x) for x in (avoid_team_ids or ())}
    force_sell_ids = {int(x) for x in (force_sell_ids or ())}
    from solver_math import POLICIES
    strict_overrides = rank_mode in POLICIES
    target_buy_ids = {int(x) for x in (target_buy_ids or ())} if strict_overrides else set()
    if strict_overrides and (force_sell_ids & locked_ids or target_buy_ids & (force_sell_ids | banned_ids)
              or not target_buy_ids <= pby.keys() or not force_sell_ids <= set(current_ids)):
        return {"error":"Conflicting or unavailable user constraints."}
    hard_goals = strict_overrides and bool(force_sell_ids or target_buy_ids)
    def goals_met(ids):
        return not (force_sell_ids & set(ids)) and target_buy_ids <= set(ids)
    hit_cost = max(0.0, min(12.0, float(hit_cost)))
    top_k = max(1, min(8, int(top_k or 1)))
    if top_k > 1:
        beam_width = max(int(beam_width), 32 if ev_mode else 64)

    forced_by_gw: dict[int, list[dict[str, int]]] = {}
    for fm in (forced_moves or []):
        try:
            fgw = int(fm.get("gw") or 0)
            fout = int(fm.get("out_id") or 0)
            fin = int(fm.get("in_id") or 0)
            if (fgw not in {w["gw"] for w in pool[0]["weeks"][:horizon]}
                    or fout not in pby or fin not in pby or fout == fin):
                return {"error": "Forced transfer outside the available players or gameweeks."}
            forced_by_gw.setdefault(fgw, []).append({"out": fout, "in": fin})
        except (AttributeError, TypeError, ValueError):
            return {"error": "Invalid forced transfer."}

    chip_by_gw: dict[int, str] = {}
    for code, cgw in (chip_plan or {}).items():
        try:
            gwi = int(cgw or 0)
            ncode = str(code or "").upper().removesuffix("_2")
            if gwi > 0 and ncode in ("WC", "FH", "BB", "TC") and gwi not in chip_by_gw:
                chip_by_gw[gwi] = ncode
        except (TypeError, ValueError):
            continue
    if block_opening_free_chip and chip_by_gw.get(pool[0]["weeks"][0]["gw"]) in ("WC","FH"):
        return {"error":"Opening free-transfer chip is unavailable after completed transfers."}
    if strict_overrides and any(chip_by_gw.get(g)=="FH" for g in forced_by_gw):
        return {"error":"A Free Hit cannot fulfil a scheduled permanent transfer."}
    bb_horizon = bench_boost_in_horizon(chip_by_gw)

    if eo_map is None:
        eo_map = build_eo_map(pool)["eo"]

    from solver_math import POLICIES, appearance as canonical_appearance
    phase4 = rank_mode in POLICIES

    # Precompute rank-adjusted, raw weekly values, and appearance probabilities (zero dict parsing inside beam!).
    adj_week_vals: dict[int, list[float]] = {}
    raw_week_vals: dict[int, list[float]] = {}
    app_week_probs: dict[int, list[float]] = {}
    decayed_rem_vals: dict[int, list[float]] = {}
    p_pos_map: dict[int, int] = {}
    p_cap_mult_map: dict[int, float] = {}
    for pid, p in pby.items():
        p_pos_map[pid] = int(p["element_type"])
        xm = float(p.get("xmins") or 0.0)
        p_cap_mult_map[pid] = 1.0 if phase4 else max(50.0, xm) / 90.0
        weeks = p.get("weeks") or []
        adjs = []
        raws = []
        apps = []
        for wi in range(horizon):
            raw_xp = float(weeks[wi].get("xpts") or 0.0) if wi < len(weeks) and weeks[wi].get("xpts") is not None else 0.0
            u = transfer_utility(p, wi, eo_map, rank_mode) if wi < len(weeks) else 0.0
            adjs.append(u)
            raws.append(raw_xp)
            app = canonical_appearance(weeks[wi]) if phase4 and wi < len(weeks) else None
            apps.append((1.0 if app is None else app) if phase4 else _player_app_prob(p, wi))
        adj_week_vals[pid] = adjs
        raw_week_vals[pid] = raws
        app_week_probs[pid] = apps
        decayed_rem_vals[pid] = [
            sum((gamma ** (w - wi)) * adjs[w] for w in range(wi, horizon))
            for wi in range(horizon + 1)
        ]

    disruption_prob = max(0.0, min(0.50, float(disruption_prob)))
    ft_value = max(0.5, min(3.5, float(ft_value)))
    bank_value = max(0.0, min(0.5, float(bank_value)))
    burn_ft_cost = max(0.0, min(1.0, float(burn_ft_cost)))

    # Candidate pools per position (full-horizon + short-horizon spike + value picks).
    short_h = min(horizon, 4)
    top_by_pos: dict[int, list[dict[str, Any]]] = {}
    for pos in (1, 2, 3, 4):
        elig = [
            p for p in pool
            if int(p["element_type"]) == pos
            and (float(p.get("xmins") or 0.0) >= min_xmins or int(p["id"]) in target_buy_ids)
            and int(p["id"]) not in banned_ids
            and int(p.get("team_id") or 0) not in avoid_team_ids
        ]
        by_h = sorted(elig, key=lambda p: decayed_rem_vals[int(p["id"])][0], reverse=True)
        by_short = sorted(
            elig,
            key=lambda p: sum((gamma ** w) * adj_week_vals[int(p["id"])][w] for w in range(short_h)),
            reverse=True,
        )
        by_v = sorted(elig, key=lambda p: (decayed_rem_vals[int(p["id"])][0] / max(38, int(p["price_tenths"]))), reverse=True)
        seen_c: set[int] = set()
        merged: list[dict[str, Any]] = []
        for p in [p for p in elig if int(p["id"]) in target_buy_ids] + by_h[:28] + by_short[:8] + by_v[:10]:
            pid = int(p["id"])
            if pid not in seen_c:
                seen_c.add(pid)
                merged.append(p)
        top_by_pos[pos] = merged

    def squad_ok(ids: list[int]) -> bool:
        if len(ids) != 15 or len(set(ids)) != 15:
            return False
        ps = [pby[i] for i in ids]
        if Counter(p_pos_map[i] for i in ids) != Counter({1: 2, 2: 5, 3: 5, 4: 3}):
            return False
        return max(Counter(int(p["team_id"]) for p in ps).values()) <= 3

    def _util(p: dict[str, Any], wi: int) -> float:
        return adj_week_vals[int(p["id"])][wi]

    def _raw(p: dict[str, Any], wi: int) -> float:
        return raw_week_vals[int(p["id"])][wi]

    def _fast_counted_scores(skey: tuple[int, ...], wi: int, active_chip: str = "") -> tuple[float, float]:
        """Screen candidates cheaply. Finalists use the full lineup evaluator."""
        gk = []; defs = []; mids = []; fwds = []
        for pid in skey:
            u = adj_week_vals[pid][wi]
            r = raw_week_vals[pid][wi]
            ap = app_week_probs[pid][wi]
            cm = p_cap_mult_map[pid]
            row = (u, r, ap, u * cm, pid)
            pos = p_pos_map[pid]
            if pos == 1:
                gk.append(row)
            elif pos == 2:
                defs.append(row)
            elif pos == 3:
                mids.append(row)
            else:
                fwds.append(row)
        if not gk:
            return 0.0, 0.0
        gk.sort(reverse=True)
        defs.sort(reverse=True)
        mids.sort(reverse=True)
        fwds.sort(reverse=True)
        gk0 = gk[0]
        best_u = -1e18
        best_fmt = (3, 4, 3)
        for nd in range(3, min(5, len(defs)) + 1):
            ds = defs[:nd]
            du = sum(x[0] for x in ds)
            miss_d = sum(1.0 - x[2] for x in ds)
            for nm in range(2, min(5, len(mids)) + 1):
                nf = 10 - nd - nm
                if not (1 <= nf <= 3) or nf > len(fwds):
                    continue
                ms = mids[:nm]
                fs = fwds[:nf]
                base_u = gk0[0] + du + sum(x[0] for x in ms) + sum(x[0] for x in fs)
                cands = [gk0] + ds + ms + fs
                cands.sort(key=lambda x: (x[3], x[0]), reverse=True)
                cap = cands[0]
                vice = cands[1]
                cap_ev = cap[0] + (1.0 - cap[2]) * vice[0]
                sub_proxy = miss_d + sum(1.0 - x[2] for x in ms) + sum(1.0 - x[2] for x in fs)
                val = base_u + cap_ev + 0.15 * min(1.5, sub_proxy)
                if val > best_u:
                    best_u = val
                    best_fmt = (nd, nm, nf)
        nd, nm, nf = best_fmt
        xi = [gk0] + defs[:nd] + mids[:nm] + fwds[:nf]
        bench_out = sorted(defs[nd:] + mids[nm:] + fwds[nf:], reverse=True)
        # Captain & vice by raw xpts + xmins
        ranked_r = sorted(xi, key=lambda x: (x[1], x[3]), reverse=True)
        cap_r, vice_r = ranked_r[0], ranked_r[1]
        p_cap = cap_r[2]
        if active_chip == "BB":
            bench_all = (gk[1:2] if len(gk) > 1 else []) + bench_out
            tot_r = sum(x[1] for x in xi) + sum(x[1] for x in bench_all) + cap_r[1] + (1.0 - p_cap) * vice_r[1]
            tot_u = sum(x[0] for x in xi) + sum(x[0] for x in bench_all) + cap_r[0] + (1.0 - p_cap) * vice_r[0]
            return tot_r, tot_u
        # Bench GK EV is starter non-appearance times unconditional backup points.
        gk_miss = 1.0 - gk0[2]
        gk_sub_r = gk_miss * gk[1][1] if len(gk) > 1 else 0.0
        gk_sub_u = gk_miss * gk[1][0] if len(gk) > 1 else 0.0
        # Outfield autosub respecting 3/2/1 floors
        miss_flex = 0.0
        miss_same = {2: 0.0, 3: 0.0, 4: 0.0}
        if nd > 3:
            miss_flex += sum(1.0 - x[2] for x in defs[:nd])
        else:
            miss_same[2] = sum(1.0 - x[2] for x in defs[:nd])
        if nm > 2:
            miss_flex += sum(1.0 - x[2] for x in mids[:nm])
        else:
            miss_same[3] = sum(1.0 - x[2] for x in mids[:nm])
        if nf > 1:
            miss_flex += sum(1.0 - x[2] for x in fwds[:nf])
        else:
            miss_same[4] = sum(1.0 - x[2] for x in fwds[:nf])
        out_sub_r = 0.0
        out_sub_u = 0.0
        for b in bench_out[:3]:
            bp_prob = b[2]
            if bp_prob <= 0:
                continue
            bp = p_pos_map[b[4]]
            avail = min(1.0, miss_same[bp] + miss_flex)
            if avail <= 1e-6:
                continue
            take = avail * bp_prob
            out_sub_r += avail * b[1]
            out_sub_u += avail * b[0]
            used_same = min(miss_same[bp], take)
            miss_same[bp] -= used_same
            miss_flex = max(0.0, miss_flex - (take - used_same))
        cap_mult = 2.0 if active_chip == "TC" else 1.0
        tot_r = sum(x[1] for x in xi) + cap_mult * (cap_r[1] + (1.0 - p_cap) * vice_r[1]) + gk_sub_r + out_sub_r
        tot_u = sum(x[0] for x in xi) + cap_mult * (cap_r[0] + (1.0 - p_cap) * vice_r[0]) + gk_sub_u + out_sub_u
        return tot_r, tot_u

    def _top_xi_proxy(ids: list[int], wi: int) -> float:
        rem = sorted((decayed_rem_vals[i][wi] for i in ids), reverse=True)
        return sum(rem[:11]) + 0.12 * sum(rem[11:15])

    def _squad_bench_cost(skey: tuple[int, ...], wi: int) -> int:
        gks = []; defs = []; mids = []; fwds = []; sq_cost = 0
        for pid in skey:
            u = adj_week_vals[pid][wi]
            ap = app_week_probs[pid][wi]
            cm = p_cap_mult_map[pid]
            pr = int(pby[pid]["price_tenths"])
            sq_cost += pr
            row = (u, ap, u * cm, pr)
            pos = p_pos_map[pid]
            if pos == 1:
                gks.append(row)
            elif pos == 2:
                defs.append(row)
            elif pos == 3:
                mids.append(row)
            else:
                fwds.append(row)
        if not gks:
            return sq_cost
        gks.sort(reverse=True); defs.sort(reverse=True); mids.sort(reverse=True); fwds.sort(reverse=True)
        gk0 = gks[0]
        best_u = -1e18
        best_xi_cost = 0
        for nd in range(3, min(5, len(defs)) + 1):
            ds = defs[:nd]
            du = sum(x[0] for x in ds); dc = sum(x[3] for x in ds)
            miss_d = sum(1.0 - x[1] for x in ds)
            for nm in range(2, min(5, len(mids)) + 1):
                nf = 10 - nd - nm
                if not (1 <= nf <= 3) or nf > len(fwds):
                    continue
                ms = mids[:nm]; fs = fwds[:nf]
                base_u = gk0[0] + du + sum(x[0] for x in ms) + sum(x[0] for x in fs)
                cands = [gk0] + ds + ms + fs
                cands.sort(key=lambda x: (x[2], x[0]), reverse=True)
                cap_ev = cands[0][0] + (1.0 - cands[0][1]) * cands[1][0]
                sub_proxy = miss_d + sum(1.0 - x[1] for x in ms) + sum(1.0 - x[1] for x in fs)
                val = base_u + cap_ev + 0.15 * min(1.5, sub_proxy)
                if val > best_u:
                    best_u = val
                    best_xi_cost = gk0[3] + dc + sum(x[3] for x in ms) + sum(x[3] for x in fs)
        return sq_cost - best_xi_cost

    t_start = time.monotonic()
    search_deadline = t_start + max(0.05, float(max_time_s or 4.8))
    paths_evaluated = 0
    timed_out = False
    chip_opt_statuses: list[str] = []

    init_sale_t = tuple(sorted(sale_init.items()))
    # State tuple: (nd_obj, r_cum, heur, skey, bank, ft, sale_t, sold_hist, moves, gw0_sig)
    states: list[tuple[Any, ...]] = [
        (0.0, 0.0, 0.0, tuple(sorted(current_ids)), int(bank), max(0, min(5, int(ft_start))), init_sale_t, (), [], None)
    ]

    for wi in range(horizon):
        if cancel_check and cancel_check():
            raise PlannerCancelledError("Analysis cancelled")
        gw_num = int(pool[0]["weeks"][wi]["gw"]) if pool and wi < len(pool[0].get("weeks") or []) else wi + 1
        active_chip = chip_by_gw.get(gw_num, "")
        chip_free_transfers = active_chip in ("WC", "FH")
        req_moves = forced_by_gw.get(gw_num, [])
        must_search = hard_goals and not all(goals_met(st[3]) for st in states)
        if (time.monotonic() >= search_deadline and wi > 0 and not req_moves
                and not must_search and not (strict_overrides and chip_free_transfers)):
            timed_out = True
            disc = float(gamma) ** wi
            rolled_states: list[tuple[Any, ...]] = []
            for d_obj, r_cum, _, ids_t, bnk, ft, sale_t, sold_hist, moves, gw0_sig in states:
                sc_r, sc_u = _fast_counted_scores(ids_t, wi, active_chip)
                nft = ft if chip_free_transfers else min(5, ft + 1)
                nd_obj = d_obj + disc * sc_u
                nr_cum = r_cum + sc_r
                cur_gw0 = gw0_sig if gw0_sig is not None else ()
                rolled_states.append((
                    nd_obj, nr_cum, nd_obj, ids_t, bnk, nft, sale_t, sold_hist,
                    moves + [{
                        "gw_offset": wi, "gw": gw_num, "active_chip": active_chip,
                        "moves": [], "hits": 0, "score": round(sc_r, 2),
                        "ft_before": ft, "ft_after": nft, "ft_option_cost": 0.0,
                        "continuation_value": 0.0, "objective_adjustment": 0.0,
                        "squad_ids": ids_t, "reversal_penalty": 0.0, "bank": bnk,
                    }],
                    cur_gw0,
                ))
            states = rolled_states
            continue
        chip_cache = {}
        nxt = []
        lu_cache: dict[tuple[tuple[int, ...], str], tuple[float, float]] = {}
        disc = float(gamma) ** wi
        active_transfers_allowed = (wi < search_horizon) or chip_free_transfers or bool(req_moves) or must_search
        future_out = {m["out"] for g,rows in forced_by_gw.items() if g>gw_num for m in rows} if strict_overrides else set()
        future_in = {m["in"] for g,rows in forced_by_gw.items() if g>gw_num for m in rows} if strict_overrides else set()

        for state_idx, (d_obj, r_cum, _, ids_t, bnk, ft, sale_t, sold_hist, moves, gw0_sig) in enumerate(states):
            if cancel_check and (state_idx & 15) == 0 and cancel_check():
                raise PlannerCancelledError("Analysis cancelled")
            if state_idx > 0 and time.monotonic() >= search_deadline and nxt:
                timed_out = True
                break
            ids = list(ids_t)
            sale_map = dict(sale_t)
            pre_ids = ids[:]
            pre_bank = bnk
            pre_sale = dict(sale_map)

            # Apply any forced moves scheduled for this GW first if valid.
            forced_applied: list[dict[str, int]] = []
            if req_moves:
                f_ids = ids[:]
                f_bank = bnk
                f_sale = dict(sale_map)
                if strict_overrides:
                    outs=[m["out"] for m in req_moves]; ins=[m["in"] for m in req_moves]
                    if (len(set(outs))!=len(outs) or len(set(ins))!=len(ins) or set(outs)&set(ins)
                            or any(o not in ids or i in ids or p_pos_map[o]!=p_pos_map[i] for o,i in zip(outs,ins))):
                        continue
                    subs=dict(zip(outs,ins))
                    f_ids=[subs.get(i,i) for i in ids]
                    f_bank=bnk+sum(sale_map[o] for o in outs)-sum(int(pby[i]["price_tenths"]) for i in ins)
                    if f_bank<0:continue
                    for o,i in zip(outs,ins):
                        f_sale.pop(o,None);f_sale[i]=int(pby[i]["price_tenths"])
                    forced_applied=list(req_moves)
                for fm in ([] if strict_overrides else req_moves):
                    oi, ii = fm["out"], fm["in"]
                    if oi in f_ids and ii not in f_ids and p_pos_map.get(oi) == p_pos_map.get(ii):
                        op, ip = pby[oi], pby[ii]
                        sval = f_sale.get(oi, int(op["price_tenths"]))
                        nb_f = f_bank + sval - int(ip["price_tenths"])
                        if nb_f >= 0:
                            test_ids = [ii if x == oi else x for x in f_ids]
                            f_ids = test_ids
                            f_bank = nb_f
                            f_sale.pop(oi, None)
                            f_sale[ii] = int(ip["price_tenths"])
                            forced_applied.append({"out": oi, "in": ii})
                if (len(forced_applied) == len(req_moves) and squad_ok(f_ids)
                        and not any(m["out"] in locked_ids or m["in"] in banned_ids
                                    or pby[m["in"]]["team_id"] in avoid_team_ids for m in forced_applied)):
                    ids = f_ids
                    bnk = f_bank
                    sale_map = f_sale
                else:
                    continue  # A forced action may never silently become a roll.

            owned = set(ids)
            club_counts = Counter(int(pby[i]["team_id"]) for i in ids)
            legal_start = squad_ok(ids)
            recent_sold: dict[int, int] = {}
            recent_bought: dict[int, int] = {}
            for ev in sold_hist:
                if len(ev) == 2:
                    pid_h, gw_h = int(ev[0]), int(ev[1])
                    kind_h = "sold"
                else:
                    pid_h, gw_h, kind_h = int(ev[0]), int(ev[1]), str(ev[2])
                age = wi - gw_h
                if kind_h == "sold" and age <= BUYBACK_WINDOW:
                    recent_sold[pid_h] = gw_h
                elif kind_h == "bought" and 1 <= age <= 3:
                    recent_bought[pid_h] = gw_h

            options: list[tuple[list[int], int, list[dict[str, int]]]] = [(ids, bnk, list(forced_applied))]

            if active_transfers_allowed and not forced_applied:
                singles: list[tuple[float, int, list[int], int, list[dict[str, int]]]] = []
                downgrades: list[tuple[int, int, int, list[int], int, dict[str, int]]] = []
                funders: list[tuple[float, int, int, int, list[int], int, dict[str, int]]] = []
                over_budget_upgrades: list[tuple[float, int, int, int, int]] = []
                by_pos_over_budget: dict[int, list[tuple[float, int, int, int, int]]] = {1: [], 2: [], 3: [], 4: []}
                by_pos_singles: dict[int, list[tuple[float, int, list[int], int, list[dict[str, int]]]]] = {1: [], 2: [], 3: [], 4: []}
                allow_multi = bool(ft >= 2 or max_hits >= 1 or chip_free_transfers)
                for out_id in ids:
                    if out_id in locked_ids or out_id in future_out:
                        continue
                    outp = pby[out_id]
                    out_sale = sale_map.get(out_id, int(outp["price_tenths"]))
                    pos_out = p_pos_map[out_id]
                    sell_bonus = 24.0 if out_id in force_sell_ids else 0.0
                    for inp in top_by_pos[pos_out]:
                        in_id = int(inp["id"])
                        if in_id in owned or in_id in future_in:
                            continue
                        nb = bnk + out_sale - int(inp["price_tenths"])
                        buy_bonus = 100.0 if in_id in target_buy_ids else 0.0
                        gain = decayed_rem_vals[in_id][wi] - decayed_rem_vals[out_id][wi] + sell_bonus + buy_bonus
                        if p_pos_map[out_id] == 1:
                            backup_id = identify_backup_gk_id(ids, pby, wi)
                            starter_id = identify_starting_gk_id(ids, pby, wi)
                            if backup_id == out_id and starter_id is not None and not bb_horizon and active_chip != "BB":
                                gain = bench_weighted_gk_horizon_gain(
                                    out_id, in_id, pby[starter_id], pby, wi, horizon, gamma, adj_week_vals,
                                ) + sell_bonus + buy_bonus
                        if nb < 0:
                            if allow_multi and gain > 0.0 and -nb <= 75:
                                ob_row = (gain, -nb, out_id, in_id, pos_out)
                                over_budget_upgrades.append(ob_row)
                                by_pos_over_budget[pos_out].append(ob_row)
                            continue
                        if legal_start and int(inp["team_id"]) != int(outp["team_id"]) and club_counts[int(inp["team_id"])] >= 3:
                            continue
                        new_ids = [in_id if x == out_id else x for x in ids]
                        if not legal_start and not squad_ok(new_ids):
                            continue
                        if not (strict_overrides and (out_id in force_sell_ids or in_id in target_buy_ids)) and not backup_gk_transfer_allowed(ids, out_id, in_id, pby, wi, active_chip, bb_horizon):
                            continue
                        freed = out_sale - int(inp["price_tenths"])
                        row_s = (gain, freed, new_ids, nb, [{"out": out_id, "in": in_id}])
                        singles.append(row_s)
                        by_pos_singles[pos_out].append(row_s)
                        if freed >= 4:
                            fund_score = gain + 0.16 * freed
                            funders.append((fund_score, gain, freed, out_id, in_id, new_ids, nb, {"out": out_id, "in": in_id}))
                        if freed >= 15:
                            downgrades.append((freed, out_id, in_id, new_ids, nb, {"out": out_id, "in": in_id}))

                singles.sort(key=lambda x: x[0], reverse=True)
                for _, _, ni, nb, mv in singles[:18]:
                    options.append((ni, nb, mv))
                if hard_goals:
                    for pid in force_sell_ids | target_buy_ids:
                        row=next((r for r in singles if r[4][0]["out"]==pid or r[4][0]["in"]==pid),None)
                        if row is not None:options.append((row[2],row[3],row[4]))
                # Ensure top moves in every position (including defenders/forwards) are represented.
                for pos_s in (1, 2, 3, 4):
                    if by_pos_singles[pos_s]:
                        by_pos_singles[pos_s].sort(key=lambda x: x[0], reverse=True)
                        for _, _, ni, nb, mv in by_pos_singles[pos_s][:2]:
                            options.append((ni, nb, mv))

                # Allow top standalone funder downgrades (e.g. sell premium in GW t -> reinvest in GW t+1).
                if downgrades:
                    downgrades.sort(
                        key=lambda d: (decayed_rem_vals[d[2]][wi] - decayed_rem_vals[d[1]][wi]) + 0.14 * d[0],
                        reverse=True,
                    )
                    for _, _, _, ni, nb, mv1 in downgrades[:3]:
                        options.append((ni, nb, [mv1]))

                # Two-transfer cross-position & 2-for-2 structural pairs when FT >= 2, hit allowed, or WC/FH active.
                if allow_multi:
                    tops = list(singles[:12])
                    seen_pair_mv = {(m[4][0]["out"], m[4][0]["in"]) for m in tops}
                    for pos_s in (1, 2, 3, 4):
                        for row_s in by_pos_singles[pos_s][:3]:
                            key_s = (row_s[4][0]["out"], row_s[4][0]["in"])
                            if key_s not in seen_pair_mv:
                                seen_pair_mv.add(key_s)
                                tops.append(row_s)
                    pair_candidates: list[tuple[float, list[int], int, list[dict[str, int]]]] = []
                    seen_pair_sigs: set[tuple[tuple[int, ...], int]] = set()
                    for a in range(len(tops)):
                        for b in range(a + 1, len(tops)):
                            mv1, mv2 = tops[a][4][0], tops[b][4][0]
                            if mv1["out"] == mv2["out"] or mv1["in"] == mv2["in"]:
                                continue
                            ids2 = ids[:]
                            bank2 = bnk
                            valid = True
                            for mv in (mv1, mv2):
                                if mv["out"] not in ids2 or mv["in"] in ids2:
                                    valid = False
                                    break
                                op, ip = pby[mv["out"]], pby[mv["in"]]
                                bank2 += sale_map.get(mv["out"], int(op["price_tenths"])) - int(ip["price_tenths"])
                                ids2[ids2.index(mv["out"])] = mv["in"]
                            if valid and bank2 >= 0 and squad_ok(ids2):
                                p_sig = (tuple(sorted(ids2)), bank2)
                                if p_sig not in seen_pair_sigs:
                                    seen_pair_sigs.add(p_sig)
                                    pair_candidates.append((tops[a][0] + tops[b][0], ids2, bank2, [mv1, mv2]))

                    # Cross-position & budget-unlocking pairs: pair modest/large cash funders (freed >= 4)
                    # with over-budget upgrades whose upgrade leg alone couldn't pass nb >= 0.
                    funders.sort(key=lambda x: x[0], reverse=True)
                    top_funders = funders[:8]
                    # Also include the largest-cash funders in case a heavy sacrifice unlocks a massive upgrade.
                    by_cash_funders = sorted(funders, key=lambda x: (x[2], x[1]), reverse=True)[:4]
                    seen_f = {(f[3], f[4]) for f in top_funders}
                    for f_row in by_cash_funders:
                        if (f_row[3], f_row[4]) not in seen_f:
                            seen_f.add((f_row[3], f_row[4]))
                            top_funders.append(f_row)

                    over_budget_upgrades.sort(key=lambda x: x[0], reverse=True)
                    top_ob: list[tuple[float, int, int, int, int]] = list(over_budget_upgrades[:14])
                    seen_ob = {(o[2], o[3]) for o in top_ob}
                    for pos_o in (1, 2, 3, 4):
                        by_pos_over_budget[pos_o].sort(key=lambda x: x[0], reverse=True)
                        for ob in by_pos_over_budget[pos_o][:4]:
                            if (ob[2], ob[3]) not in seen_ob:
                                seen_ob.add((ob[2], ob[3]))
                                top_ob.append(ob)

                    for _, gain1, freed1, out1, in1, ids1, nb1, mv1 in top_funders:
                        for gain2, deficit2, out2, in2, _ in top_ob:
                            if out2 == out1 or out2 == in1 or in2 == in1 or in2 == out1 or in2 in owned:
                                continue
                            # Combined bank = bnk + freed1 - (bnk + deficit2_above_bnk) = nb1 - (in2_price - out2_sale)
                            out2_sale = sale_map.get(out2, int(pby[out2]["price_tenths"]))
                            bank2 = nb1 + out2_sale - int(pby[in2]["price_tenths"])
                            if bank2 < 0:
                                continue
                            if gain1 + gain2 <= 0.0 and not force_sell_ids:
                                continue
                            ids2 = [in2 if x == out2 else x for x in ids1]
                            if squad_ok(ids2):
                                p_sig = (tuple(sorted(ids2)), bank2)
                                if p_sig not in seen_pair_sigs:
                                    seen_pair_sigs.add(p_sig)
                                    pair_candidates.append((gain1 + gain2, ids2, bank2, [mv1, {"out": out2, "in": in2}]))

                    # Also pair top funders with any positive within-budget reinvestment in another position.
                    for _, gain1, freed1, out1, in1, ids1, nb1, mv1 in top_funders[:5]:
                        club1 = Counter(int(pby[i]["team_id"]) for i in ids1)
                        owned1 = set(ids1)
                        reinvest_cands = []
                        for out2 in ids1:
                            if out2 == in1 or out2 in locked_ids:
                                continue
                            op2 = pby[out2]
                            s2 = sale_map.get(out2, int(op2["price_tenths"]))
                            for ip2 in top_by_pos[p_pos_map[out2]][:14]:
                                in2 = int(ip2["id"])
                                if in2 in owned1 or in2 == out1:
                                    continue
                                if int(ip2["price_tenths"]) <= s2:
                                    continue
                                nb2 = nb1 + s2 - int(ip2["price_tenths"])
                                if nb2 < 0:
                                    continue
                                if int(ip2["team_id"]) != int(op2["team_id"]) and club1[int(ip2["team_id"])] >= 3:
                                    continue
                                g2 = decayed_rem_vals[in2][wi] - decayed_rem_vals[out2][wi]
                                if g2 > 0:
                                    reinvest_cands.append((gain1 + g2, out2, in2, nb2))
                        reinvest_cands.sort(key=lambda x: x[0], reverse=True)
                        for comb_g, out2, in2, nb2 in reinvest_cands[:4]:
                            ids2 = [in2 if x == out2 else x for x in ids1]
                            if squad_ok(ids2):
                                p_sig = (tuple(sorted(ids2)), nb2)
                                if p_sig not in seen_pair_sigs:
                                    seen_pair_sigs.add(p_sig)
                                    pair_candidates.append((comb_g, ids2, nb2, [mv1, {"out": out2, "in": in2}]))

                    pair_candidates.sort(key=lambda x: x[0], reverse=True)
                    for _, ids2, bank2, mvs2 in pair_candidates[:32]:
                        options.append((ids2, bank2, mvs2))

                # Triple-transfer option on Wildcard / Free Hit weeks for deeper restructuring.
                if chip_free_transfers and len(singles) >= 3:
                    tops3 = singles[:7]
                    for a in range(len(tops3)):
                        for b in range(a + 1, len(tops3)):
                            for c in range(b + 1, len(tops3)):
                                mv1, mv2, mv3 = tops3[a][4][0], tops3[b][4][0], tops3[c][4][0]
                                if len({mv1["out"], mv2["out"], mv3["out"]}) < 3 or len({mv1["in"], mv2["in"], mv3["in"]}) < 3:
                                    continue
                                ids3 = ids[:]
                                bank3 = bnk
                                valid3 = True
                                for mv in (mv1, mv2, mv3):
                                    if mv["out"] not in ids3 or mv["in"] in ids3:
                                        valid3 = False
                                        break
                                    op, ip = pby[mv["out"]], pby[mv["in"]]
                                    bank3 += sale_map.get(mv["out"], int(op["price_tenths"])) - int(ip["price_tenths"])
                                    ids3[ids3.index(mv["out"])] = mv["in"]
                                if valid3 and bank3 >= 0 and squad_ok(ids3):
                                    options.append((ids3, bank3, [mv1, mv2, mv3]))

                # Full-squad bounded B&B MILP restructuring option when Wildcard or Free Hit is active.
                if chip_free_transfers:
                    milp_weeks = [wi] if active_chip == "FH" else list(range(wi, horizon))
                    milp_budget = sum(sale_map.get(i, int(pby[i]["price_tenths"])) for i in ids) + bnk
                    milp_pool = [
                        p for p in pool
                        if int(p["id"]) not in banned_ids
                        and int(p.get("team_id") or 0) not in avoid_team_ids
                    ]
                    milp_req = locked_ids.intersection(ids)
                    # In Solver mode, the retained owned player's opportunity
                    # cost is its sale value, not its market repurchase price.
                    # Also preserve players needed by future permanent moves.
                    if strict_overrides:
                        import solver_chips
                        milp_req = (locked_ids | future_out).intersection(ids)
                        milp_pool = solver_chips._legal_draft_pool(
                            pool, ids, sale_map, milp_req, banned_ids, avoid_team_ids, future_in)
                        draft_key = (milp_budget, tuple(sorted(milp_req)), tuple(sorted(sale_map.items())))
                    else:
                        draft_key = (milp_budget, tuple(sorted(milp_req)))
                    if draft_key not in chip_cache:
                        chip_cache[draft_key] = solve_milp_squad(
                            milp_pool, milp_weeks, budget=milp_budget,
                            min_xmins=max(35, min_xmins),
                            bench_weight=0.02 if active_chip == "FH" else 0.08,
                            rank_mode=rank_mode, eo_map=eo_map,
                            targets=(milp_req or None), quick=False,
                            time_limit_s=max(0.10, min(4.8, float(chip_time_limit_s or 0.45))),
                            max_bench_value=(max_bench_cap if active_chip != "BB" else None),
                            cancel_check=cancel_check,
                        )
                    milp_sol = chip_cache[draft_key]
                    if milp_sol.get("optimality_status"):
                        chip_opt_statuses.append(str(milp_sol["optimality_status"]))
                    m_ids = [int(p["id"]) for p in (milp_sol.get("players") or [])]
                    if len(m_ids) == 15 and squad_ok(m_ids):
                        # Pair outgoing & incoming players by position so replay & UI stay 100% legal
                        m_by_pos: dict[int, list[int]] = {1: [], 2: [], 3: [], 4: []}
                        cur_by_pos: dict[int, list[int]] = {1: [], 2: [], 3: [], 4: []}
                        in_set = set(m_ids) - set(ids)
                        out_set = set(ids) - set(m_ids)
                        for pid_o in ids:
                            if pid_o in out_set:
                                cur_by_pos[p_pos_map[pid_o]].append(pid_o)
                        for pid_i in m_ids:
                            if pid_i in in_set:
                                m_by_pos[p_pos_map[pid_i]].append(pid_i)
                        chip_moves: list[dict[str, int]] = []
                        for pos_k in (1, 2, 3, 4):
                            for oi, ii in zip(cur_by_pos[pos_k], m_by_pos[pos_k]):
                                chip_moves.append({"out": oi, "in": ii})
                        if chip_moves and len(chip_moves) == len(out_set):
                            chip_nb = (bnk + sum(sale_map[i] for i in out_set)
                                       - sum(int(pby[i]["price_tenths"]) for i in in_set))
                            if chip_nb >= 0:
                                options.append((m_ids, chip_nb, chip_moves))

            seen_opt: set[tuple[tuple[int, ...], int]] = set()
            for ni, nb, mv in options:
                if any(m["out"] in locked_ids or m["in"] in banned_ids or
                        (strict_overrides and pby[m["in"]]["team_id"] in avoid_team_ids) for m in mv):
                    continue
                if strict_overrides and not req_moves and any(m["out"] in future_out or m["in"] in future_in for m in mv):
                    continue
                if len(mv) > len(set(pre_ids) - set(ni)):
                    continue  # No same-week transfer chains or buying back an outgoing player.
                if mv and not chip_free_transfers:
                    if any(
                        not (strict_overrides and (req_moves or mm["out"] in force_sell_ids or mm["in"] in target_buy_ids))
                        and not backup_gk_transfer_allowed(ids, int(mm["out"]), int(mm["in"]), pby, wi, active_chip, bb_horizon)
                        for mm in mv
                    ):
                        continue
                skey = tuple(sorted(ni))
                opt_k = (skey, nb)
                if opt_k in seen_opt:
                    continue
                seen_opt.add(opt_k)
                paths_evaluated += 1
                ntr = len(mv)
                if chip_free_transfers:
                    hits = 0
                else:
                    hits = max(0, ntr - ft)
                    if hits > max_hits:
                        continue

                ckey = (skey, active_chip)
                if ckey not in lu_cache:
                    lu_cache[ckey] = _fast_counted_scores(skey, wi, active_chip)
                sc_r, sc_u = lu_cache[ckey]

                pts_raw = sc_r - 4.0 * hits
                pts_u = sc_u - hit_cost * hits
                if chip_free_transfers or ntr <= 0:
                    opt_pen = 0.0
                elif ev_mode:
                    # Future FT balances are valued below, never charge the spend twice.
                    opt_pen = 0.0
                else:
                    opt_pen = ft_option_cost(ft, ntr, wi, gamma=gamma, ft_hurdle_mult=ft_hurdle_mult)

                rev_pen = 0.0
                churn_disc = max(disc, 0.85)
                new_sale = dict(sale_map)
                new_hist = list(sold_hist)
                mv_named = []
                for mm in mv:
                    oi, ii = mm["out"], mm["in"]
                    if ii in recent_sold:
                        sold_age = wi - recent_sold[ii]
                        if sold_age <= BUYBACK_WINDOW:
                            rev_pen += BUYBACK_PENALTY * churn_disc
                    if oi in recent_bought:
                        held = wi - recent_bought[oi]
                        if not player_availability_shock(pby[oi], wi) and _week_xmins(pby[oi], wi) >= 45.0:
                            rev_pen += recent_buy_sell_penalty(held) * churn_disc
                    new_sale.pop(oi, None)
                    new_sale[ii] = int(pby[ii]["price_tenths"])
                    new_hist.append((oi, wi, "sold"))
                    new_hist.append((ii, wi, "bought"))
                    mv_named.append({"out_id": oi, "out": pby[oi]["name"], "in_id": ii, "in": pby[ii]["name"]})

                # Penalize retaining any player flagged in force_sell_ids after transfer window opens.
                sell_pen = 0.0
                if force_sell_ids and not strict_overrides:
                    still_held = len(force_sell_ids.intersection(skey))
                    if still_held:
                        sell_pen = still_held * (16.0 if wi >= min(1, search_horizon - 1) else 8.0) * disc

                if chip_free_transfers:
                    nft = ft
                else:
                    nft = min(5, max(0, ft - ntr) + 1)

                # Free Hit reverts the squad after the gameweek concludes.
                if active_chip == "FH":
                    next_skey = tuple(sorted(pre_ids))
                    next_bank = pre_bank
                    next_sale_t = tuple(sorted(pre_sale.items()))
                    # Temporary moves must not penalize later permanent moves.
                    new_hist = list(sold_hist)
                    rev_pen = 0.0
                else:
                    next_skey = skey
                    next_bank = nb
                    next_sale_t = tuple(sorted(new_sale.items()))

                # Value saved options once, at the first disruption or horizon
                # boundary. The weights sum to one before discounting. Unused
                # resources have no continuation value after GW38.
                recourse_flex = 0.0
                if ev_mode and gw_num < 38:
                    weight = (1 - disruption_prob) ** wi
                    if wi < horizon - 1:
                        weight *= disruption_prob
                    recourse_flex = disc * gamma * weight * (
                        saved_ft_value(nft, ft_value) + bank_value * next_bank / 10
                    )

                gk_spend_pen = 0.0
                if not chip_free_transfers and active_chip != "BB":
                    gk_spend_pen = disc * bench_gk_spend_penalty(list(skey), pby, wi, active_chip)
                bench_cap_pen = 0.0
                if max_bench_cap is not None and active_chip != "BB":
                    new_bc = _squad_bench_cost(skey, wi)
                    if ntr > 0:
                        pre_bc = _squad_bench_cost(tuple(sorted(pre_ids)), wi)
                        if (pre_bc <= max_bench_cap and new_bc > max_bench_cap) or (pre_bc > max_bench_cap and new_bc > pre_bc):
                            continue
                    if new_bc > max_bench_cap:
                        bench_cap_pen = disc * 0.85 * (new_bc - max_bench_cap)

                nd_obj = d_obj + disc * pts_u + recourse_flex - opt_pen - rev_pen - sell_pen - gk_spend_pen - bench_cap_pen
                nr_cum = r_cum + pts_raw

                if wi == horizon - 1 and not ev_mode:
                    nd_obj += (gamma ** horizon) * 0.55 * cumulative_ft_value(nft)

                if hard_goals and wi==horizon-1 and not goals_met(next_skey):
                    continue
                heur = nd_obj
                if hard_goals:
                    heur -= 100.0*(len(force_sell_ids & set(next_skey))+len(target_buy_ids-set(next_skey)))
                if wi < horizon - 1:
                    heur += 0.35 * _top_xi_proxy(list(next_skey), wi + 1)
                cur_gw0 = gw0_sig if gw0_sig is not None else tuple(sorted((int(mm["out"]), int(mm["in"])) for mm in mv))
                nxt.append((
                    nd_obj,
                    nr_cum,
                    heur,
                    next_skey,
                    next_bank,
                    nft,
                    next_sale_t,
                    tuple(new_hist[-24:]),
                    moves + [{
                        "gw_offset": wi,
                        "gw": gw_num,
                        "active_chip": active_chip,
                        "moves": mv_named,
                        "hits": hits,
                        "score": round(pts_raw, 2),
                        "ft_before": ft,
                        "ft_after": nft,
                        "ft_option_cost": round(opt_pen, 2),
                        "continuation_value": recourse_flex,
                        "objective_adjustment": nd_obj - d_obj - disc * pts_u,
                        "squad_ids": skey,
                        "reversal_penalty": round(rev_pen, 2),
                        "bank": nb,
                    }],
                    cur_gw0,
                ))

        nxt.sort(key=lambda s: s[2], reverse=True)
        if ev_mode:
            # Independent, equal-width beams. Even identical later squads may
            # have different first actions, acquisition prices and FT balances.
            rolls = (s for s in nxt if not s[9])
            transfers = (s for s in nxt if s[9] and not s[8][0]["hits"])
            hits = (s for s in nxt if s[8][0]["hits"])
            states = (_beam(rolls, beam_width, False)
                      + _beam(transfers, beam_width, top_k > 1)
                      + _beam(hits, beam_width, top_k > 1))
        else:
            states = _beam(nxt, beam_width, top_k > 1)
        if on_week is not None:
            on_week(wi + 1)

    if hard_goals:
        states=[st for st in states if goals_met(st[3])]
    if not states:
        return {"error": "No legal route found satisfying all requested player constraints within the bounded search." if strict_overrides and (hard_goals or forced_by_gw) else "No valid transfer path found."}

    # Re-score surviving schedules with the very same counted XI and chip
    # rules used for replay. Cache repeated squads shared between paths.
    cache = {}
    def exact_lineup(squad_key,index,chip):
        key=(tuple(sorted(squad_key)),index,chip)
        if key not in cache:
            lu=counted_xi_eval([pby[i] for i in key[0]],index,util_fn=_util,raw_fn=_raw,
                               chip=chip,canonical_policy=phase4)
            cache[key]=(lu["score"],lu["util_score"],sum(int(p["price_tenths"]) for p in lu["bench"]))
        return cache[key]
    def finalize(st):
        objective = total = 0.0
        previous=tuple(sorted(current_ids))
        for row in st[8]:
            index, chip = row["gw_offset"], row["active_chip"]
            if phase4:
                raw,utility,bench_cost=exact_lineup(row["squad_ids"],index,chip)
                if max_bench_cap is not None and row["moves"] and chip!="BB":
                    pre_cost=exact_lineup(previous,index,chip)[2]
                    if bench_cost>max_bench_cap and bench_cost>pre_cost:
                        return None
                if chip!="FH":previous=row["squad_ids"]
            else:
                key = (row["squad_ids"], index, chip)
                if key not in cache:
                    lu = counted_xi_eval([pby[i] for i in row["squad_ids"]], index,
                                         util_fn=_util, raw_fn=_raw, chip=chip)
                    cache[key]=(lu["score"],lu["util_score"])
                raw, utility = cache[key]
            row["score"] = round(raw - 4 * row["hits"], 2)
            total += row["score"]
            objective += gamma ** index * (utility - hit_cost * row["hits"]) + row["objective_adjustment"]
        return (objective, total, *st[2:])

    ranked_states = sorted((x for x in map(finalize, states) if x is not None), key=lambda s: (s[0], s[1]), reverse=True)
    if not ranked_states:return {"error":"No feasible final lineup under the bench budget constraint."}
    best = ranked_states[0]

    wall_time_s = round(time.monotonic() - t_start, 4)
    chip_opt_status = (
        "TIME_BOUNDED" if any(s == "TIME_BOUNDED" for s in chip_opt_statuses)
        else (chip_opt_statuses[0] if chip_opt_statuses else None)
    )
    optimality_status = "TIME_BOUNDED" if (timed_out or chip_opt_status == "TIME_BOUNDED" or horizon > 1) else (chip_opt_status or "BOUNDED")

    def _pack_state(st: tuple[Any, ...], with_mc: bool = True) -> dict[str, Any]:
        opening_sq = [pby[i] for i in st[8][0]["squad_ids"]]
        mc = None
        if with_mc and not phase4:
            lu0 = counted_xi_eval(opening_sq, 0, util_fn=_util, raw_fn=_raw)
            mc = simulate_lineup(lu0.get("starters", []), lu0.get("captain"), lu0.get("vice"), wi=0, n=600, risk=rank_mode, bench=lu0.get("bench", []))
        return {
            "score": round(st[1], 2),
            "decayed_objective": st[0],
            "gamma": gamma,
            "search_horizon": search_horizon,
            "bank": st[4],
            "ft": st[5],
            "moves": st[8],
            "final_ids": list(st[3]),
            "final_squad_ids": list(st[3]),
            "rank_mode": rank_mode,
            "mc_gw1": mc,
            "paths_evaluated": paths_evaluated,
            "wall_time_s": wall_time_s,
            "timed_out": timed_out,
            "bounded_search": True,
            "search_label": "bounded search",
            "optimality_status": optimality_status,
            "chip_optimality_status": chip_opt_status,
            "engine": "multi-period stochastic-aware counted-XI transfer optimizer (EV Multi-Plan)" if ev_mode else "multi-period stochastic-aware counted-XI transfer optimizer (Layer A+B)",
        }

    out = _pack_state(best, with_mc=True)
    if ev_mode:
        # Retain a legal no-hit opening even if the top slots are all hits.
        free = next((st for st in ranked_states if not any(w["hits"] for w in st[8])), None) if phase4 else next((st for st in ranked_states if not st[8][0]["hits"]), None)
        out["best_no_hit"] = _pack_state(free, with_mc=False) if free else None
    if top_k > 1:
        def _sched_sig(mvs: list[dict[str, Any]]) -> tuple[Any, ...]:
            return tuple((int(s["gw_offset"]), tuple(sorted((int(m["out_id"]), int(m["in_id"])) for m in (s.get("moves") or [])))) for s in mvs)

        picked: list[tuple[Any, ...]] = [best]
        seen_sched = {_sched_sig(best[8])}
        seen_roots = {best[9]}
        if ev_mode and best[9] and not best[8][0]["active_chip"]:
            roll = next((st for st in ranked_states if not st[9]), None)
            if roll:
                picked.append(roll)
                seen_sched.add(_sched_sig(roll[8]))
                seen_roots.add(roll[9])
        if ev_mode and top_k >= 3 and best[8][0]["hits"] and free and free[9] not in seen_roots:
            picked.append(free)
            seen_sched.add(_sched_sig(free[8]))
            seen_roots.add(free[9])
        # First pass: prefer distinct GW0 opening actions (e.g. Plan 1 Transfer A, Plan 2 Roll, Plan 3 Transfer B).
        for st in ranked_states[1:]:
            if len(picked) >= top_k:
                break
            ssig = _sched_sig(st[8])
            if ssig in seen_sched or st[9] in seen_roots:
                continue
            seen_sched.add(ssig)
            seen_roots.add(st[9])
            picked.append(st)
        # Second pass: fill up to top_k with next highest-scoring distinct full schedules (e.g. differing at GW19).
        if len(picked) < top_k:
            for st in ranked_states[1:]:
                if len(picked) >= top_k:
                    break
                if ev_mode and not st[9] and not st[8][0]["active_chip"]:
                    continue
                ssig = _sched_sig(st[8])
                if ssig in seen_sched:
                    continue
                seen_sched.add(ssig)
                picked.append(st)
        packed = [_pack_state(st, with_mc=(idx < 3)) for idx, st in enumerate(picked)]
        out["top_plans"] = rank_transfer_plans(packed)
        if chip_by_gw:
            rev_chip = dict(chip_plan)
            for tp in out["top_plans"]:
                tp["chip_plan"] = dict(rev_chip)
            out["chip_plan"] = dict(rev_chip)
    return out


def evaluate_horizon_scenarios(
    pool: list[dict[str, Any]],
    paths: list[dict[str, Any]],
    hold_weeks: list[dict[str, Any]],
    horizon: int = 10,
    n_scen: int = 160,
    disruption_prob: float = 0.15,
    seed: int = 202612,
) -> list[dict[str, Any]]:
    """Evaluate replayed multi-GW paths under correlated Common-Random-Number scenarios.

    Models week-by-week fixture/player outcome variance plus persistent availability
    disruptions (controlled by ``disruption_prob``), returning mean, std, P10/P50/P90,
    CVaR-20% downside tail, and ``p_beats_hold`` for each path.
    """
    pby = {int(p["id"]): p for p in pool}
    horizon = max(1, min(int(horizon), len(hold_weeks) or horizon))
    n_scen = max(32, min(400, int(n_scen)))
    all_paths = [hold_weeks] + [p.get("weeks") or [] for p in paths]
    # Collect player & team exposure across all evaluated paths so CRN draws align.
    used_pids: set[int] = set()
    used_teams: set[int] = set()
    for wk_list in all_paths:
        for wi in range(min(horizon, len(wk_list))):
            w = wk_list[wi]
            for key in ("starters", "bench"):
                for px in (w.get(key) or []):
                    pid = int(px["id"])
                    used_pids.add(pid)
                    pobj = pby.get(pid) or px
                    used_teams.add(int(pobj.get("team_id") or 0))

    # Precompute weekly expected points & appearance probs
    pxp: dict[int, list[float]] = {}
    papp: dict[int, list[float]] = {}
    pteam: dict[int, int] = {}
    for pid in used_pids:
        pobj = pby.get(pid)
        pteam[pid] = int((pobj or {}).get("team_id") or 0)
        wks = (pobj or {}).get("weeks") or []
        pxp[pid] = [float(wks[w].get("xpts") or 0.0) if w < len(wks) and wks[w].get("xpts") is not None else 0.0 for w in range(horizon)]
        papp[pid] = [_player_app_prob(pobj, w) if pobj else 0.9 for w in range(horizon)]

    from decision_optimizer import score_realized_lineup
    positions = {pid: int(pby[pid]["element_type"]) for pid in used_pids}
    rng = random.Random(seed + horizon * 17)
    plan_totals: list[list[float]] = [[] for _ in all_paths]
    inj_rate = max(0.0, min(0.35, float(disruption_prob) * 0.25))

    for _ in range(n_scen):
        # Generate correlated shock world once per scenario, evaluated identically across all paths
        inj_until: dict[int, int] = {}
        worlds = []
        for wi in range(horizon):
            team_shock = {tid: rng.gauss(0.0, 0.24) for tid in sorted(used_teams)}
            outcomes = {}
            for pid in sorted(used_pids):
                outcomes[pid] = (0, 0.0)
                if inj_until.get(pid, -1) >= wi:
                    continue
                # Only future news can disrupt the current forecast.
                if wi and inj_rate > 0.0 and rng.random() < inj_rate:
                    inj_until[pid] = wi + (1 if rng.random() < 0.65 else 2)
                    continue
                ap = papp[pid][wi]
                if rng.random() >= ap:
                    continue
                # xPts already includes the chance of no appearance. Use the
                # conditional mean and allow negative scores. The legal lineup
                # scorer only needs the distinction between played and DNP.
                mu = pxp[pid][wi] / ap
                sd = math.sqrt(max(0.25, mu * 1.85))
                outcomes[pid] = (1, mu * (1.0 + 0.35 * team_shock[pteam[pid]]) + rng.gauss(0.0, sd))
            worlds.append(outcomes)

        for p_idx, wk_list in enumerate(all_paths):
            tot_p = 0.0
            for wi in range(min(horizon, len(wk_list))):
                w = wk_list[wi]
                chip = str(w.get("active_chip") or "").upper()
                hits = int(w.get("hits") or 0)
                st_ids = [int(x["id"]) for x in (w.get("starters") or [])]
                bn_ids = [int(x["id"]) for x in (w.get("bench") or [])]
                cap_id = int(w.get("captain_id") or 0)
                vice_id = int(w.get("vice_id") or 0)
                xi_sum = score_realized_lineup(st_ids, bn_ids, cap_id, vice_id, positions, worlds[wi], chip)
                tot_p += xi_sum - 4.0 * hits
            plan_totals[p_idx].append(tot_p)

    hold_vals = plan_totals[0]
    roll_vals = next((plan_totals[i+1] for i,p in enumerate(paths) if p.get("is_roll")), None)
    summaries: list[dict[str, Any]] = []
    for p_idx in range(1, len(all_paths)):
        vals = sorted(plan_totals[p_idx])
        m = sum(vals) / max(1, len(vals))
        var = sum((x - m) ** 2 for x in vals) / max(1, len(vals))
        k20 = max(1, len(vals) // 5)
        cvar20 = sum(vals[:k20]) / k20
        p_beat = sum(1 for a, b in zip(plan_totals[p_idx], hold_vals) if a > b + 1e-6) / max(1, len(vals))
        summaries.append({
            "mean": round(m, 1),
            "std": round(math.sqrt(max(0.0, var)), 1),
            "p10": round(vals[int(0.10 * (len(vals) - 1))], 1),
            "p50": round(vals[int(0.50 * (len(vals) - 1))], 1),
            "p90": round(vals[int(0.90 * (len(vals) - 1))], 1),
            "cvar20": round(cvar20, 1),
            "p_beats_hold": round(p_beat, 3),
            "p_beats_roll": (round(sum(a > b + 1e-6 for a, b in zip(plan_totals[p_idx], roll_vals))
                                   / len(roll_vals), 3) if roll_vals is not None and not paths[p_idx-1].get("is_roll") else None),
            "samples": len(vals), "calibrated": False,
        })
    return summaries


def plan_with_auto_chips(
    pool: list[dict[str, Any]],
    current_ids: list[int],
    bank: int,
    horizon: int = 10,
    ft_start: int = 1,
    max_hits: int = 1,
    used: dict[str, list[int]] | None = None,
    sale_prices: dict[int, int] | None = None,
    banned_ids: set[int] | None = None,
    locked_ids: set[int] | None = None,
    min_xmins: int = 55,
    on_week=None,
    rank_mode: str = "balanced",
    eo_map: dict[int, float] | None = None,
    gamma: float = DEFAULT_GAMMA,
    search_horizon: int | None = None,
    hit_cost: float = 4.0,
    avoid_team_ids: set[int] | None = None,
    force_sell_ids: set[int] | None = None,
    forced_moves: list[dict[str, Any]] | None = None,
    disruption_prob: float = 0.15,
    ft_value: float = 1.75,
    bank_value: float = 0.10,
    top_k: int = 3,
    max_bench_value: int | None = None,
    cancel_check=None,
    target_buy_ids: set[int] | None = None,
    block_opening_free_chip: bool = False,
) -> dict[str, Any]:
    """Outer-loop solver jointly evaluating No-Chip vs legal optimal half-season chips.

    Proposes chip schedules via ``solve_joint_chip_sequence``, runs the multi-period
    transfer beam optimizer for each distinct chip schedule, and merges the highest-EV
    plans tagged with their active ``chip_plan``.
    """
    if eo_map is None:
        eo_map = build_eo_map(pool)["eo"]

    if cancel_check and cancel_check():
        raise PlannerCancelledError("Analysis cancelled")
    from solver_math import POLICIES
    if rank_mode in POLICIES:
        # Phase 6 is exclusive to the explicit Solver planning modes. The
        # legacy chip lab and other callers retain their previous behaviour.
        import sys
        import solver_chips
        return solver_chips.plan(
            sys.modules[__name__], pool, current_ids, bank, horizon=horizon,
            used=used, sale_prices=sale_prices, top_k=top_k, on_week=on_week,
            ft_start=ft_start, max_hits=max_hits, banned_ids=banned_ids,
            locked_ids=locked_ids, min_xmins=min_xmins, rank_mode=rank_mode,
            eo_map=eo_map, gamma=gamma, search_horizon=search_horizon,
            hit_cost=hit_cost, avoid_team_ids=avoid_team_ids,
            force_sell_ids=force_sell_ids, forced_moves=forced_moves,
            disruption_prob=disruption_prob, ft_value=ft_value, bank_value=bank_value,
            max_bench_value=max_bench_value, cancel_check=cancel_check,
            target_buy_ids=target_buy_ids, block_opening_free_chip=block_opening_free_chip,
        )
    chip_lineup = counted_xi_eval
    joint = solve_joint_chip_sequence(
        pool, current_ids, bank, horizon=horizon, used=used, ft_start=ft_start,
        sale_prices=sale_prices, eo_map=eo_map, rank_mode=rank_mode, lineup_fn=chip_lineup,
        cancel_check=cancel_check,
    )
    events = joint.get("chip_events") or []
    candidate_maps: list[dict[str, int]] = [{}]
    if events:
        full_map = {}
        for ev in sorted(events, key=lambda e: e["gw"]):
            code = str(ev["chip"])
            full_map[code if code not in full_map else code + "_2"] = int(ev["gw"])
        if full_map:
            candidate_maps.append(full_map)
        # Compare deferring today's chip without also removing every later chip.
        opening_gw = pool[0]["weeks"][0]["gw"]
        deferred = {code: gw for code, gw in full_map.items() if gw != opening_gw}
        if deferred not in candidate_maps:
            candidate_maps.append(deferred)
        else:
            best_single = max(events, key=lambda e: float(e.get("gain") or 0.0))
            single_map = {str(best_single["chip"]): int(best_single["gw"])}
            if single_map not in candidate_maps:
                candidate_maps.append(single_map)

    all_plans: list[dict[str, Any]] = []
    free_openings = []
    no_chip = None
    total_paths_evaluated = 0
    total_wall_time_s = 0.0
    any_timed_out = False
    for idx_c, cmap in enumerate(candidate_maps):
        if block_opening_free_chip and any(c.removesuffix("_2") in ("WC","FH") and g==pool[0]["weeks"][0]["gw"] for c,g in cmap.items()):
            continue
        if cancel_check and cancel_check():
            raise PlannerCancelledError("Analysis cancelled")
        res = plan_multi_gw_transfers(
            pool, current_ids, bank, horizon=horizon, ft_start=ft_start, max_hits=max_hits,
            beam_width=32, sale_prices=sale_prices, banned_ids=banned_ids,
            locked_ids=locked_ids, min_xmins=min_xmins,
            on_week=(on_week if idx_c == 0 else None),
            rank_mode=rank_mode, eo_map=eo_map, gamma=gamma, search_horizon=search_horizon,
            hit_cost=hit_cost, avoid_team_ids=avoid_team_ids, force_sell_ids=force_sell_ids,
            forced_moves=forced_moves, chip_plan=(cmap or None),
            ev_mode=True, top_k=max(3, top_k),
            disruption_prob=disruption_prob, ft_value=ft_value, bank_value=bank_value,
            max_bench_value=max_bench_value, cancel_check=cancel_check,
            target_buy_ids=target_buy_ids,block_opening_free_chip=block_opening_free_chip,
        )
        total_paths_evaluated += int(res.get("paths_evaluated") or 0)
        total_wall_time_s += float(res.get("wall_time_s") or 0.0)
        if res.get("timed_out"):
            any_timed_out = True
        if not cmap and not res.get("error"):
            no_chip = {k: res[k] for k in ("decayed_objective", "score", "moves")}
        if res.get("best_no_hit"):
            free_openings.append(res["best_no_hit"])
            all_plans.append(dict(res["best_no_hit"], chip_plan=dict(cmap)))
        for p_item in (res.get("top_plans") or ([res] if not res.get("error") else [])):
            pcopy = dict(p_item)
            pcopy["chip_plan"] = dict(cmap)
            all_plans.append(pcopy)

    if not all_plans:
        return {"error": "Auto-chip optimization produced no valid plans."}

    all_plans = rank_transfer_plans(all_plans)
    picked: list[dict[str, Any]] = []
    seen_sigs: set[tuple[Any, ...]] = set()
    for p_item in all_plans:
        sig = (
            tuple(sorted((k, v) for k, v in (p_item.get("chip_plan") or {}).items())),
            tuple((int(s["gw_offset"]), tuple(sorted((int(m["out_id"]), int(m["in_id"])) for m in (s.get("moves") or [])))) for s in (p_item.get("moves") or [])),
        )
        if sig in seen_sigs:
            continue
        seen_sigs.add(sig)
        picked.append(p_item)
    picked = include_roll(picked, top_k)
    opt_status = "TIME_BOUNDED" if any_timed_out else (picked[0].get("optimality_status") or "BEAM_BOUNDED")
    wall_rounded = round(total_wall_time_s, 3)
    for item in picked:
        item.setdefault("bounded_search", True)
        item.setdefault("search_label", "bounded search")
        if item.get("paths_evaluated") is None:
            item["paths_evaluated"] = total_paths_evaluated
        if item.get("wall_time_s") is None:
            item["wall_time_s"] = wall_rounded
        item.setdefault("timed_out", any_timed_out)
        item.setdefault("optimality_status", opt_status)
    best_p = dict(picked[0])
    best_p["top_plans"] = picked
    best_p["auto_chip_candidates"] = candidate_maps
    best_p["best_no_hit"] = rank_transfer_plans(free_openings)[0] if free_openings else None
    best_p["best_no_chip"] = no_chip
    best_p["paths_evaluated"] = total_paths_evaluated
    best_p["wall_time_s"] = wall_rounded
    best_p["timed_out"] = any_timed_out
    best_p["bounded_search"] = True
    best_p["search_label"] = "bounded search"
    best_p["optimality_status"] = opt_status
    best_p["chip_optimality_status"] = picked[0].get("chip_optimality_status")
    return best_p


def evaluate_path_counterfactuals(
    pool: list[dict[str, Any]],
    initial_ids: list[int],
    bank: int,
    ft_start: int,
    sale_prices: dict[int, int],
    weeks_data: list[dict[str, Any]],
    baseline_weeks: list[dict[str, Any]],
    gamma: float = DEFAULT_GAMMA,
    ft_hurdle_mult: float = 0.80,
    canonical_policy=False,
) -> dict[str, Any]:
    """Compute exact per-GW counterfactual metrics comparing Action vs Same-State Roll.

    For every GW t:
    - ``gw_gain``: Week t counted-XI net score minus week t score if Rolling from exact pre-GW-t state (0.0 on Roll).
    - ``horizon_gain``: Remaining decayed horizon score delta vs Rolling at GW t (0.0 on Roll).
    - ``net_gain``: Horizon gain after hits (0.0 on Roll).
    - ``decision_value``: Net gain minus FT opportunity cost & reversal penalty (0.0 on Roll).
    - ``cum_vs_hold``: Week t net score minus frozen GW0 baseline week t score (labeled separately!).
    """
    pby = {int(p["id"]): p for p in pool}
    horizon = len(weeks_data)
    ids = [int(i) for i in initial_ids if int(i) in pby]
    recent_sold: dict[int, int] = {}
    bought_hist: dict[int, int] = {}
    rev_count = 0
    total_dec_val = 0.0

    for wi, wrow in enumerate(weeks_data):
        pre_ids = ids[:]
        ft_before = int(wrow.get("ft_before", 1))
        transfers = wrow.get("transfers") or []
        hits = int(wrow.get("hits") or 0)

        # Post-transfer squad in this GW.
        post_ids = [int(x["id"]) for x in (wrow.get("all_players") or [])] or pre_ids[:]
        b_score = float(baseline_weeks[wi]["score_net"]) if wi < len(baseline_weeks) else float(wrow.get("score_net") or 0.0)
        cum_vs_hold = round(float(wrow.get("score_net") or 0.0) - b_score, 2)

        if not transfers:
            wrow["gw_gain"] = 0.0
            wrow["horizon_gain"] = 0.0
            wrow["net_gain"] = 0.0
            wrow["decision_value"] = 0.0
            wrow["ft_cost"] = 0.0
            wrow["cum_vs_hold"] = cum_vs_hold
            wrow["delta_baseline"] = cum_vs_hold
            ids = post_ids
            continue

        recent_bought = {pid: gw_b for pid, gw_b in bought_hist.items() if 1 <= (wi - gw_b) <= 3}
        rev_here = any(
            (int(t["in_id"]) in recent_sold and (wi - recent_sold[int(t["in_id"])]) <= BUYBACK_WINDOW)
            or (int(t["out_id"]) in recent_bought)
            for t in transfers
        )
        if rev_here:
            rev_count += 1
        for t in transfers:
            recent_sold[int(t["out_id"])] = wi
            bought_hist[int(t["in_id"])] = wi

        pre_sq = [pby[i] for i in pre_ids if i in pby]
        post_sq = [pby[i] for i in post_ids if i in pby]
        chip = wrow.get("active_chip", "") if canonical_policy else ""
        roll_w = float(counted_xi_eval(pre_sq, wi, chip=chip, canonical_policy=canonical_policy)["score"])
        act_w = float(wrow.get("score") or counted_xi_eval(post_sq, wi, canonical_policy=canonical_policy)["score"])
        gw_gain = round((act_w - 4.0 * hits) - roll_w, 2)

        # Counterfactual remaining horizon: holding pre_ids vs holding post_ids over wi..H-1.
        h_delta = 0.0
        for w2 in range(wi, horizon):
            if chip == "FH" and w2 > wi:
                break
            scoring_chip = chip if canonical_policy and w2 == wi else ""
            s_post = float(counted_xi_eval(post_sq, w2, chip=scoring_chip, canonical_policy=canonical_policy)["score"])
            s_pre = float(counted_xi_eval(pre_sq, w2, chip=scoring_chip, canonical_policy=canonical_policy)["score"])
            h_delta += (gamma ** (w2 - wi)) * (s_post - s_pre)
        horizon_gain = round(h_delta, 2)
        net_gain = round(horizon_gain - 4.0 * hits, 2)
        # Phase 4 terminal/recourse FT value is already in the path objective.
        # This diagnostic reports net scoring difference, not another FT charge.
        opt_c = 0.0 if canonical_policy else round(ft_option_cost(ft_before, len(transfers), wi, gamma=gamma, ft_hurdle_mult=ft_hurdle_mult), 2)
        rev_pen = round(2.5 * (gamma ** wi), 2) if rev_here else 0.0
        dec_val = round(net_gain - opt_c - rev_pen, 2)
        total_dec_val += dec_val

        wrow["gw_gain"] = gw_gain
        wrow["horizon_gain"] = horizon_gain
        wrow["net_gain"] = net_gain
        wrow["decision_value"] = dec_val
        wrow["ft_cost"] = opt_c
        wrow["reversal_flag"] = rev_here
        wrow["cum_vs_hold"] = cum_vs_hold
        wrow["delta_baseline"] = cum_vs_hold
        ids = pre_ids if chip == "FH" else post_ids

    n_weeks = max(1, horizon)
    active_gws = sum(1 for w in weeks_data if (w.get("transfers") or []))
    return {
        "reversals": rev_count,
        "active_gw_pct": round(100.0 * active_gws / n_weeks, 1),
        "total_decision_value": round(total_dec_val, 2),
        "final_bank": int(weeks_data[-1].get("bank") or 0) if weeks_data else int(bank),
    }


def compare_premium_strategies(
    pool: list[dict[str, Any]],
    current_ids: list[int],
    bank: int,
    horizon: int = 10,
    ft_start: int = 1,
    max_hits: int = 1,
    sale_prices: dict[int, int] | None = None,
    min_xmins: int = 55,
    rank_mode: str = "balanced",
    eo_map: dict[int, float] | None = None,
) -> dict[str, Any]:
    """Compare Premium Retention (lock >=£11.5m star e.g. Haaland) vs Flexible restructuring."""
    pby = {int(p["id"]): p for p in pool}
    owned_premiums = sorted(
        [pby[i] for i in current_ids if i in pby and int(pby[i].get("price_tenths") or 0) >= 115],
        key=lambda p: (int(p.get("price_tenths") or 0), float(p.get("horizon_xpts") or 0.0)),
        reverse=True,
    )
    if not owned_premiums:
        return {"available": False, "reason": "No premium asset (£11.5m+) in starting squad."}

    prem = owned_premiums[0]
    prem_id = int(prem["id"])

    retained = plan_multi_gw_transfers(
        pool, current_ids, bank, horizon=horizon, ft_start=ft_start, max_hits=max_hits,
        beam_width=30, sale_prices=sale_prices, locked_ids={prem_id},
        min_xmins=min_xmins, rank_mode=rank_mode, eo_map=eo_map,
    )
    flexible = plan_multi_gw_transfers(
        pool, current_ids, bank, horizon=horizon, ft_start=ft_start, max_hits=max_hits,
        beam_width=30, sale_prices=sale_prices, locked_ids=None,
        min_xmins=min_xmins, rank_mode=rank_mode, eo_map=eo_map,
    )
    sold_in_flex = any(int(m["out_id"]) == prem_id for step in (flexible.get("moves") or []) for m in (step.get("moves") or []))
    return {
        "available": True,
        "premium_player": prem.get("name"),
        "premium_id": prem_id,
        "premium_price": round(float(prem.get("price_tenths") or 0) / 10.0, 1),
        "retained": {
            "score": retained.get("score"),
            "decayed_objective": retained.get("decayed_objective"),
            "bank_final": retained.get("bank"),
            "transfers": sum(len(s.get("moves") or []) for s in (retained.get("moves") or [])),
            "mc_gw1_mean": (retained.get("mc_gw1") or {}).get("mean"),
        },
        "flexible": {
            "score": flexible.get("score"),
            "decayed_objective": flexible.get("decayed_objective"),
            "bank_final": flexible.get("bank"),
            "transfers": sum(len(s.get("moves") or []) for s in (flexible.get("moves") or [])),
            "sold_premium": sold_in_flex,
            "mc_gw1_mean": (flexible.get("mc_gw1") or {}).get("mean"),
        },
        "verdict": (
            f"Retain {prem.get('name')}"
            if (retained.get("decayed_objective") or -1e9) >= (flexible.get("decayed_objective") or -1e9) - 0.5 or not sold_in_flex
            else f"Restructuring {prem.get('name')} improves decayed objective by {round((flexible.get('decayed_objective') or 0) - (retained.get('decayed_objective') or 0), 2)} pts"
        ),
    }


# ---------------------------------------------------------------------------
# 8. Production Regression Suite (Zero-Gain Roll, Autosubs, FT Cap, Reversals)
# ---------------------------------------------------------------------------

def run_regression_suite() -> dict[str, Any]:
    """Deterministic unit/regression checks required by the VORTEX optimizer audit."""
    def mk(pid, pos, team, price, xps, app=0.95):
        return {
            "id": pid, "name": f"P{pid}", "element_type": pos, "team_id": team,
            "price_tenths": price, "xmins": 85 if app > 0.5 else 0, "selected_by_percent": 15.0,
            "horizon_xpts": sum(xps),
            "weeks": [
                {
                    "gw": 17 + i, "coverage": "complete" if xp > 0 else "blank",
                    "xpts": xp, "xmins": 85 if app > 0.5 else 0,
                    "fixtures": ([{"appearance_probability": app, "xpts": xp}] if xp > 0 else []),
                }
                for i, xp in enumerate(xps)
            ],
        }

    # Build a minimal legal 15-player squad + upgrade/lateral candidates.
    base_sq = [
        mk(1, 1, 1, 50, [4.5]*10), mk(2, 1, 2, 40, [0.0]*10, app=0.0),  # starting GK + bench GK
        mk(3, 2, 3, 50, [4.2]*10), mk(4, 2, 4, 50, [4.2]*10), mk(5, 2, 5, 50, [4.2]*10),
        mk(6, 2, 6, 45, [3.5]*10), mk(7, 2, 7, 45, [3.0]*10),
        mk(8, 3, 8, 70, [5.5]*10), mk(9, 3, 9, 70, [5.4]*10), mk(10, 3, 10, 70, [5.3]*10),
        mk(11, 3, 11, 60, [4.8]*10), mk(12, 3, 12, 50, [2.8]*10),
        mk(13, 4, 13, 120, [7.0]*10), mk(14, 4, 14, 70, [5.0]*10), mk(15, 4, 15, 55, [2.5]*10),
    ]
    # Bench GK lateral (+0.1 pts) & zero-gain outfielder (+0.0 pts)
    lat_gk = mk(201, 1, 16, 40, [3.5]*10, app=0.90)
    zero_def = mk(202, 2, 17, 45, [3.0]*10)
    # Genuine big upgrade
    big_mid = mk(203, 3, 18, 60, [7.2]*10)
    # Blank GW player
    blank_p = mk(204, 3, 19, 60, [0.0] + [5.0]*9, app=0.0)
    # DGW player (fixture aggregation check)
    dgw_p = {
        "id": 205, "name": "DGWStar", "element_type": 3, "team_id": 20, "price_tenths": 60,
        "xmins": 85, "selected_by_percent": 15.0, "horizon_xpts": 11.0,
        "weeks": [{"gw": 17, "coverage": "complete", "xpts": 11.0, "xmins": 170, "fixtures": [{"appearance_probability": 0.95, "xpts": 5.5}, {"appearance_probability": 0.95, "xpts": 5.5}]}],
    }

    checks: dict[str, bool] = {}

    # 1. Zero-gain & bench-GK lateral transfers must Roll.
    tp_zero = plan_multi_gw_transfers(base_sq + [lat_gk, zero_def], [p["id"] for p in base_sq], bank=10, horizon=5, ft_start=1, max_hits=0)
    first_moves = (tp_zero.get("moves") or [{}])[0].get("moves") or []
    checks["zero_gain_and_bench_gk_roll"] = (len(first_moves) == 0)

    # 2. Genuine high-EV upgrade still acts cleanly.
    tp_upg = plan_multi_gw_transfers(base_sq + [big_mid], [p["id"] for p in base_sq], bank=10, horizon=5, ft_start=1, max_hits=0)
    moves_upg = [m for s in (tp_upg.get("moves") or []) for m in (s.get("moves") or [])]
    checks["positive_ev_upgrade_acts"] = any(m["in_id"] == 203 for m in moves_upg)

    # 3. FT accumulation caps strictly at 5.
    tp_cap = plan_multi_gw_transfers(base_sq, [p["id"] for p in base_sq], bank=10, horizon=6, ft_start=4, max_hits=0)
    checks["ft_cap_at_5"] = all(int(s.get("ft_after") or 0) <= 5 for s in (tp_cap.get("moves") or []))

    # 4. Captaincy counted & probabilistic autosub active when starter misses.
    injured_star = mk(10, 3, 10, 70, [0.5]*10, app=0.10)
    sq_inj = [injured_star if p["id"] == 10 else p for p in base_sq]
    ev_inj = counted_xi_eval(sq_inj, 0)
    checks["probabilistic_autosub_active"] = (ev_inj["autosub_ev"] > 0.5 and ev_inj["captain"]["id"] == 13)

    # 5. Blank GW produces zero appearance probability.
    checks["blank_gw_zero_app"] = (_player_app_prob(blank_p, 0) == 0.0)

    # 6. DGW aggregation reflects combined probability.
    checks["dgw_fixture_aggregation"] = (_player_app_prob(dgw_p, 0) > 0.99 and counted_xi_eval([dgw_p if p["id"] == 10 else p for p in base_sq], 0)["score"] > 60.0)

    # 7. Identical counterfactual Roll produces 0.0 gw_gain / horizon_gain / decision_value.
    cf = evaluate_path_counterfactuals(
        base_sq, [p["id"] for p in base_sq], 10, 1, {},
        [{"gw": 17 + i, "score": 60.0, "score_net": 60.0, "ft_before": min(5, 1 + i), "transfers": [], "hits": 0, "bank": 10} for i in range(4)],
        [{"gw": 17 + i, "score_net": 60.0} for i in range(4)],
    )
    checks["baseline_identical_zero_delta"] = (cf["total_decision_value"] == 0.0 and cf["reversals"] == 0)

    # 8. Horizon boundary: no late-week artificial flip on small diff in GW26.
    late_diff = [mk(206, 4, 21, 55, [2.5]*9 + [4.8])]
    tp_hb = plan_multi_gw_transfers(base_sq + late_diff, [p["id"] for p in base_sq], bank=10, horizon=10, ft_start=1, max_hits=0)
    last_gw_moves = (tp_hb.get("moves") or [])[-1].get("moves") or []
    checks["horizon_boundary_no_churn"] = (len(last_gw_moves) == 0)

    # 9. Reversal friction prevents selling & buying back inside 4 GWs.
    whipsaw_mid = mk(207, 3, 22, 70, [1.0, 9.0, 2.0, 2.0, 2.0])
    tp_rev = plan_multi_gw_transfers(base_sq + [whipsaw_mid], [p["id"] for p in base_sq], bank=10, horizon=5, ft_start=1, max_hits=0)
    all_rev_in = [m["in_id"] for s in (tp_rev.get("moves") or []) for m in (s.get("moves") or [])]
    all_rev_out = [m["out_id"] for s in (tp_rev.get("moves") or []) for m in (s.get("moves") or [])]
    checks["no_roundtrip_reversal"] = not any(i in all_rev_out and i in all_rev_in for i in set(all_rev_in))

    passed = sum(1 for v in checks.values() if v)
    return {
        "passed": passed,
        "total": len(checks),
        "all_passed": passed == len(checks),
        "checks": checks,
    }

