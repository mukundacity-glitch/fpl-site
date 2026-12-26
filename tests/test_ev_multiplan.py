"""Verification of EV Multi-Plan solver (Plan 1/2/3), funder downgrades, and web transport."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import FPL_VORTEX_9_1_0 as app
import vortex_agent


def _build_fixture_pool():
    positions = [1] * 2 + [2] * 5 + [3] * 5 + [4] * 3
    def mk(i, pos, points=3.0, price=50, team_id=None, name=None, w_pts=None):
        tid = team_id if team_id is not None else ((i - 1) // 2 + 1)
        wks = []
        for k in range(5):
            xp = float(w_pts[k]) if w_pts is not None else float(points)
            wks.append({"gw": 17 + k, "coverage": "complete", "xpts": xp, "xmins": 90, "fixtures": []})
        return {
            "id": i,
            "name": name or f"P{i}",
            "first_name": name or f"P{i}",
            "second_name": name or f"P{i}",
            "team_id": tid,
            "team": f"Team{tid}",
            "team_short": f"T{tid:02d}",
            "position": {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}[pos],
            "element_type": pos,
            "price_tenths": price,
            "xmins": 90,
            "next_xpts": wks[0]["xpts"],
            "horizon_xpts": round(sum(w["xpts"] for w in wks), 2),
            "selected_by_percent": "10.0",
            "status": "a",
            "source_ref": "a" * 40,
            "forecast_at": "2026-12-24T23:00:00Z",
            "weeks": wks,
        }

    squad = [mk(i + 1, pos) for i, pos in enumerate(positions)]
    squad[0] = mk(1, 1, 4.5, 50, team_id=1)
    # Expensive struggling premium FWD (#13, £14.5m, 3.0 xPts) & weak budget MID (#8, £6.0m, 2.5 xPts)
    squad[12] = mk(13, 4, 3.0, 145, team_id=11, name="PremiumOut")
    squad[7] = mk(8, 3, 2.5, 60, team_id=12, name="MidWeak")

    # Targets outside squad:
    # Budget value FWD (#16, £6.5m, 5.8 xPts) frees £8.0m -> enables MidWeak -> StarMid (#17, £12.0m, 9.5 xPts)
    cands = [
        mk(16, 4, 5.8, 65, team_id=14, name="ThiagoValue"),
        mk(17, 3, 9.5, 120, team_id=15, name="PalmerStar"),
        mk(18, 2, 5.2, 60, team_id=16, name="GabrielDef"),
        mk(19, 3, 6.2, 75, team_id=17, name="GibbsMid"),
    ]
    return squad, squad + cands


class EvMultiPlanTests(unittest.TestCase):
    def test_vortex_agent_regression_suite(self):
        res = vortex_agent.run_regression_suite()
        self.assertTrue(res.get("all_passed"), res)

    def test_ev_mode_emits_top_plans_and_finds_funder_reinvest(self):
        squad, pool = _build_fixture_pool()
        ids = [p["id"] for p in squad]
        out = vortex_agent.plan_multi_gw_transfers(
            pool, ids, bank=0, horizon=5, ft_start=1, max_hits=0,
            search_horizon=5, ev_mode=True, top_k=3,
        )
        self.assertNotIn("error", out)
        top_plans = out.get("top_plans") or []
        self.assertGreaterEqual(len(top_plans), 2)
        best_moves = top_plans[0]["moves"]
        all_ins = {m["in_id"] for wk in best_moves for m in (wk.get("moves") or [])}
        # Expect both funder forward (16) and funded star mid (17) over the 5-GW window
        self.assertIn(16, all_ins)
        self.assertIn(17, all_ins)

    def test_planner_paths_ev_mode_returns_plan_1_2_3(self):
        squad, pool = _build_fixture_pool()
        ids = [p["id"] for p in squad]
        with patch.object(app, "planner_source_pool", new_callable=AsyncMock, return_value=(pool, 17, 5, {})), \
             patch.object(app.vortex_agent, "build_eo_map", return_value={"eo": {}, "source": "missing"}):
            result = asyncio.run(app.planner_paths({
                "ids": ids,
                "bank": 0,
                "horizon": 5,
                "free_transfers": 1,
                "custom_solver": {
                    "solver_mode": "ev",
                    "max_hits": 0,
                    "min_xmins": 55,
                    "search_horizon": 5,
                    "rank_mode": "balanced",
                    "gamma": 0.90,
                    "hit_value": 4,
                },
            }))
        self.assertTrue(result["ok"])
        self.assertEqual(result["solver_mode"], "ev")
        self.assertEqual(result["recommended_path_id"], "plan-1")
        top_plans = [p for p in result["paths"] if p.get("is_top_plan")]
        self.assertEqual(len(top_plans), 3)
        self.assertEqual([p["plan_code"] for p in top_plans], ["PLAN_01", "PLAN_02", "PLAN_03"])
        self.assertEqual(top_plans[0]["delta_best"], 0.0)
        self.assertLessEqual(top_plans[1]["delta_best"], 0.0)
        hmc = top_plans[0].get("horizon_mc") or {}
        roll = next(p for p in top_plans if p["is_roll"])
        self.assertEqual(result["decision"]["roll_path_id"], roll["id"])
        self.assertFalse(roll["weeks"][0]["transfers"])
        self.assertEqual(roll["weeks"][0]["ft_after"], 2)
        self.assertTrue(any(w["transfers"] for w in roll["weeks"][1:]))
        self.assertEqual(roll["objective_vs_roll"], 0)
        self.assertIsNone(roll["horizon_mc"]["p_beats_roll"])
        self.assertFalse(hmc["calibrated"])
        self.assertTrue(0 <= hmc["p_beats_roll"] <= 1)
        self.assertIn("cvar20", hmc)
        self.assertIn("p_beats_hold", hmc)
        self.assertGreaterEqual(hmc["p_beats_hold"], 0.0)
        self.assertLessEqual(hmc["p_beats_hold"], 1.0)


class StochasticMathTests(unittest.TestCase):
    def test_minutes_distribution_differentiates_nailed_suboff_and_doubtful(self):
        nailed = {
            "id": 1, "element_type": 2, "status": "a", "xmins": 88, "minutes": 900, "starts": 10,
            "recent_minutes": [90, 90, 90, 90],
            "weeks": [{"gw": 17, "xmins": 88, "xpts": 4.5, "fixtures": [{"appearance_probability": 0.96, "sixty_probability": 0.94, "xpts": 4.5}]}],
        }
        suboff = {
            "id": 2, "element_type": 3, "status": "a", "xmins": 68, "minutes": 680, "starts": 10,
            "recent_minutes": [68, 65, 70, 67],
            "weeks": [{"gw": 17, "xmins": 68, "xpts": 4.5, "fixtures": [{"appearance_probability": 0.94, "sixty_probability": 0.72, "xpts": 4.5}]}],
        }
        doubt = {
            "id": 3, "element_type": 3, "status": "d", "chance": 50, "xmins": 40, "minutes": 500, "starts": 8,
            "weeks": [{"gw": 17, "xmins": 40, "xpts": 2.2, "fixtures": [{"appearance_probability": 0.80, "xpts": 2.2}]}],
        }
        dn = vortex_agent.minutes_distribution(nailed, 0)
        ds = vortex_agent.minutes_distribution(suboff, 0)
        dd = vortex_agent.minutes_distribution(doubt, 0)
        self.assertGreater(dn["p90"], ds["p90"])
        self.assertLess(dd["p_play"], 0.55)
        self.assertAlmostEqual(dn["p0"] + dn["p1_59"] + dn["p60_89"] + dn["p90"], 1.0, places=3)

    def test_calibrate_pool_adds_defcon_and_preserves_synthetic_pools(self):
        _, synth_pool = _build_fixture_pool()
        cal_synth = vortex_agent.calibrate_pool(synth_pool, enabled=True)
        self.assertEqual(cal_synth[0]["weeks"][0]["xpts"], synth_pool[0]["weeks"][0]["xpts"])

        real_def = {
            "id": 501, "name": "Gabriel", "element_type": 2, "team_id": 1, "price_tenths": 63,
            "xmins": 88, "minutes": 1080, "starts": 12, "defensive_contribution": 135,
            "bonus": 10, "yellow_cards": 1, "red_cards": 0, "status": "a",
            "weeks": [{
                "gw": 17, "coverage": "complete", "xmins": 88, "xpts": 5.0,
                "fixtures": [{
                    "xpts": 5.0, "xmins": 88, "home": True, "fdr": 2.2,
                    "cs_probability": 0.44,
                    "components": {"goal_points": 0.45, "assist_points": 0.25, "bonus_points": 0.35, "cs_points": 1.76},
                }],
            }],
        }
        cal = vortex_agent.calibrate_pool([real_def], enabled=True)[0]
        self.assertTrue(cal["weeks"][0].get("ev_components"))
        self.assertGreater(cal["weeks"][0]["ev_components"]["defcon"], 0.5)
        self.assertLess(cal["weeks"][0]["ev_components"]["gc_deduction"], 0.0)

        for flag in ("xpts_reconciled", "adjustments_in_xpts"):
            fx = real_def["weeks"][0]["fixtures"][0]
            fx[flag] = True
            row = vortex_agent.calibrate_pool([real_def], enabled=True)[0]["weeks"][0]
            self.assertEqual(row["xpts"], 5)
            self.assertFalse(row.get("ev_components"))
            del fx[flag]

    def test_ft_value_caps_and_expires(self):
        values = [vortex_agent.saved_ft_value(ft, 2) for ft in range(1, 7)]
        self.assertEqual(values, [0, 2, 3.6, 4.8, 5.6, 5.6])
        squad, _ = _build_fixture_pool()
        for player in squad:
            player["weeks"][0]["gw"] = 38
        res = vortex_agent.plan_multi_gw_transfers(
            squad, [p["id"] for p in squad], bank=30, horizon=1, ft_start=4, ev_mode=True)
        self.assertEqual(res["moves"][0]["continuation_value"], 0)

    def test_chips_and_unconditional_vice_points(self):
        squad, _ = _build_fixture_pool()
        for i, player in enumerate(squad):
            player["weeks"][0].update(xpts=10 if i == 2 else 8 if i == 3 else 2,
                                      minutes_bins={"0": .5 if i in (2,3) else 0})
        regular = vortex_agent.counted_xi_eval(squad, 0)
        boosted = vortex_agent.counted_xi_eval(squad, 0, chip="BB")
        triple = vortex_agent.counted_xi_eval(squad, 0, chip="TC")
        # Captain bonus = 10 + 50% of the vice's unconditional 8 xPts.
        self.assertEqual(triple["score"] - regular["score"], 14)
        self.assertEqual(boosted["score"], 10 + 8 + 13 * 2 + 14)
        self.assertEqual(boosted["autosub_ev"], 0)
        self.assertFalse(vortex_agent.is_opening_roll({"moves": [{"moves": [], "active_chip": "BB"}]}))

    def test_forced_move_cannot_become_roll(self):
        squad, pool = _build_fixture_pool()
        for target in (16, 999):
            res = vortex_agent.plan_multi_gw_transfers(
                pool, [p["id"] for p in squad], bank=0, horizon=1, ev_mode=True,
                locked_ids={13}, forced_moves=[dict(gw=17, out_id=13, in_id=target)])
            self.assertIn("error", res)

    def test_reference_roll_is_unique_and_ranked_by_objective(self):
        plans = [dict(score=points, decayed_objective=value, moves=[dict(moves=transfers)])
                 for points, value, transfers in [(101, 90, []), (102, 91, []), (99, 92, [1])]]
        selected = vortex_agent.include_roll(plans, 3)
        self.assertEqual([p["score"] for p in selected], [99, 102])

    def test_value_of_waiting_rolls_marginal_move_when_disruption_high(self):
        squad, pool = _build_fixture_pool()
        # Only add a marginal +0.35/GW DEF upgrade so value of waiting decides Hold vs Spend
        marginal_pool = squad + [
            {**pool[-2], "id": 18, "team_id": 16, "price_tenths": 50,
             "weeks": [{"gw": 17 + k, "coverage": "complete", "xpts": 3.35, "xmins": 90, "fixtures": []} for k in range(5)],
             "next_xpts": 3.35, "horizon_xpts": 16.75}
        ]
        ids = [p["id"] for p in squad]
        out_high_disrupt = vortex_agent.plan_multi_gw_transfers(
            marginal_pool, ids, bank=10, horizon=4, ft_start=1, max_hits=0,
            ev_mode=True, disruption_prob=0.35, ft_value=2.4,
        )
        gw0_moves = (out_high_disrupt.get("moves") or [{}])[0].get("moves") or []
        self.assertEqual(len(gw0_moves), 0)

    def test_auto_chips_outer_loop_respects_used_and_emits_chip_plans(self):
        squad, pool = _build_fixture_pool()
        ids = [p["id"] for p in squad]
        res = vortex_agent.plan_with_auto_chips(
            pool, ids, bank=10, horizon=5, ft_start=1, max_hits=0,
            used={"WC": [5, 20], "FH": [8, 21], "BB": [], "TC": []}, top_k=3,
        )
        self.assertNotIn("error", res)
        for plan in (res.get("top_plans") or []):
            cp = plan.get("chip_plan") or {}
            self.assertNotIn("WC", cp)
            self.assertNotIn("FH", cp)


def _mk_player(i, pos, points, price, team_id, name, xmins=90, w_pts=None, horizon=8, status="a", chance=None):
    wks = []
    for k in range(horizon):
        xp = float(w_pts[k]) if w_pts is not None else float(points)
        xm = xmins[k] if isinstance(xmins, (list, tuple)) else xmins
        wks.append({"gw": 17 + k, "coverage": "complete", "xpts": xp, "xmins": xm, "fixtures": []})
    player = {
        "id": i,
        "name": name,
        "first_name": name,
        "second_name": name,
        "team_id": team_id,
        "team": f"Team{team_id}",
        "team_short": f"T{team_id:02d}",
        "position": {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}[pos],
        "element_type": pos,
        "price_tenths": price,
        "xmins": xmins[0] if isinstance(xmins, (list, tuple)) else xmins,
        "next_xpts": wks[0]["xpts"],
        "horizon_xpts": round(sum(w["xpts"] for w in wks), 2),
        "selected_by_percent": "10.0",
        "status": status,
        "source_ref": "a" * 40,
        "forecast_at": "2026-12-24T23:00:00Z",
        "weeks": wks,
    }
    if chance is not None:
        player["chance"] = chance
    return player


def _legal_squad(horizon=8):
    positions = [1] * 2 + [2] * 5 + [3] * 5 + [4] * 3
    squad = [
        _mk_player(i + 1, pos, 3.0, 50, i + 1, f"P{i + 1}", horizon=horizon)
        for i, pos in enumerate(positions)
    ]
    squad[0] = _mk_player(1, 1, 4.6, 55, 1, "NailedStarter", xmins=89, horizon=horizon)
    squad[1] = _mk_player(2, 1, 1.0, 40, 2, "CheapBench", xmins=8, horizon=horizon)
    return squad


def _plan_gk_moves(plan):
    moves = []
    for week in plan.get("moves") or []:
        for mv in week.get("moves") or []:
            moves.append((int(week.get("gw") or 0), int(mv["out_id"]), int(mv["in_id"])))
    return moves


class MultiPlanGuardTests(unittest.TestCase):
    def test_nailed_starter_does_not_spend_ft_on_backup_gk_rotation(self):
        squad = _legal_squad(8)
        sels = _mk_player(16, 1, 3.4, 49, 16, "SpikeKeeperA", xmins=90, w_pts=[5.6, 3.2, 3.1, 3.0, 3.0, 3.1, 3.0, 3.0])
        kinsky = _mk_player(17, 1, 3.3, 45, 17, "SpikeKeeperB", xmins=88, w_pts=[3.0, 3.1, 5.4, 3.0, 3.0, 3.0, 3.0, 3.0])
        pool = squad + [sels, kinsky]
        ids = [p["id"] for p in squad]
        self.assertFalse(
            vortex_agent.backup_gk_transfer_allowed(ids, 2, 16, {p["id"]: p for p in pool}, wi=0, bb_horizon=False)
        )
        out = vortex_agent.plan_multi_gw_transfers(
            pool, ids, bank=15, horizon=8, ft_start=1, max_hits=0,
            search_horizon=8, ev_mode=True, top_k=3, min_xmins=55,
        )
        self.assertNotIn("error", out)
        gk_ids = {1, 2, 16, 17}
        for plan in [out] + list(out.get("top_plans") or []):
            gk_moves = [mv for mv in _plan_gk_moves(plan) if mv[1] in gk_ids or mv[2] in gk_ids]
            self.assertEqual(gk_moves, [], plan.get("moves"))
        starter = {p["id"]: p for p in pool}[1]
        weighted = vortex_agent.bench_weighted_gk_horizon_gain(
            2, 16, starter, {p["id"]: p for p in pool}, 0, 8, 0.90,
            {p["id"]: [float(w["xpts"]) for w in p["weeks"]] for p in pool},
        )
        raw = sum(0.90 ** k * (sels["weeks"][k]["xpts"] - squad[1]["weeks"][k]["xpts"]) for k in range(8))
        self.assertLess(weighted, 0.35 * raw)
        self.assertGreater(vortex_agent.bench_gk_spend_penalty([1, 16], {1: squad[0], 16: sels}, 0), 0.0)
        self.assertEqual(vortex_agent.bench_gk_spend_penalty([1, 2], {1: squad[0], 2: squad[1]}, 0), 0.0)

    def test_injured_starter_allows_backup_gk_transfer(self):
        squad = _legal_squad(5)
        squad[0] = _mk_player(
            1, 1, 0.0, 55, 1, "InjuredStarter", xmins=0, horizon=5, status="i", chance=0,
            w_pts=[0.0, 0.0, 0.0, 0.0, 0.0],
        )
        incoming = _mk_player(16, 1, 4.4, 49, 16, "FitKeeper", xmins=88, horizon=5)
        pool = squad + [incoming]
        ids = [p["id"] for p in squad]
        pby = {p["id"]: p for p in pool}
        self.assertTrue(vortex_agent.starter_gk_unreliable(squad[0], 0))
        self.assertTrue(vortex_agent.backup_gk_transfer_allowed(ids, 2, 16, pby, wi=0, bb_horizon=False))
        out = vortex_agent.plan_multi_gw_transfers(
            pool, ids, bank=15, horizon=5, ft_start=1, max_hits=0,
            search_horizon=5, ev_mode=True, top_k=1, min_xmins=0,
        )
        bought = {m["in_id"] for wk in (out.get("moves") or []) for m in (wk.get("moves") or [])}
        self.assertIn(16, bought)

    def test_bench_boost_horizon_allows_backup_gk_upgrade(self):
        squad = _legal_squad(4)
        incoming = _mk_player(16, 1, 4.8, 50, 16, "BoostKeeper", xmins=90, horizon=4)
        pool = squad + [incoming]
        ids = [p["id"] for p in squad]
        pby = {p["id"]: p for p in pool}
        self.assertTrue(
            vortex_agent.backup_gk_transfer_allowed(ids, 2, 16, pby, wi=0, chip="BB", bb_horizon=True)
        )

    def test_backup_gk_downgrade_remains_available_as_funder(self):
        squad = _legal_squad(4)
        cheaper = _mk_player(16, 1, 1.0, 39, 16, "CheaperBench", xmins=10, horizon=4)
        pool = squad + [cheaper]
        ids = [p["id"] for p in squad]
        self.assertTrue(
            vortex_agent.backup_gk_transfer_allowed(ids, 2, 16, {p["id"]: p for p in pool}, wi=0)
        )

    def test_anti_churn_blocks_quick_resale_and_buyback(self):
        squad = _legal_squad(8)
        squad[2] = _mk_player(3, 2, 2.4, 45, 3, "WeakDef", horizon=8)
        first = _mk_player(20, 2, 4.6, 45, 16, "TempDef", w_pts=[5.0, 4.8, 2.4, 2.3, 2.2, 2.2, 2.1, 5.2])
        second = _mk_player(21, 2, 4.7, 50, 17, "SpikeDef", w_pts=[2.6, 2.7, 5.3, 5.1, 2.8, 2.7, 2.6, 2.6])
        pool = squad + [first, second]
        ids = [p["id"] for p in squad]
        out = vortex_agent.plan_multi_gw_transfers(
            pool, ids, bank=10, horizon=8, ft_start=1, max_hits=0,
            search_horizon=8, ev_mode=True, top_k=3, min_xmins=55,
        )
        self.assertNotIn("error", out)
        watched = {20, 21}
        for plan in [out] + list(out.get("top_plans") or []):
            bought_at = {}
            sold_at = {}
            for week in plan.get("moves") or []:
                wi = int(week.get("gw_offset") or 0)
                for mv in week.get("moves") or []:
                    oid, iid = int(mv["out_id"]), int(mv["in_id"])
                    if oid in watched and oid in bought_at and 1 <= (wi - bought_at[oid]) <= 3:
                        sold_player = next(p for p in pool if p["id"] == oid)
                        waived = (
                            vortex_agent.player_availability_shock(sold_player, wi)
                            or vortex_agent._week_xmins(sold_player, wi) < 45.0
                        )
                        self.assertTrue(
                            waived,
                            f"sold recently bought player {oid} in plan {plan.get('moves')}",
                        )
                    if iid in watched and iid in sold_at and (wi - sold_at[iid]) <= vortex_agent.BUYBACK_WINDOW:
                        self.fail(f"bought back {iid} within {vortex_agent.BUYBACK_WINDOW} GWs: {plan.get('moves')}")
                    bought_at[iid] = wi
                    sold_at[oid] = wi
        self.assertGreaterEqual(vortex_agent.recent_buy_sell_penalty(2), 2.5)
        self.assertGreaterEqual(vortex_agent.BUYBACK_PENALTY, 2.5)

    def test_injury_waives_recent_buy_sell_penalty_signal(self):
        injured = _mk_player(20, 2, 0.4, 45, 16, "NowInjured", xmins=0, horizon=3, status="i", chance=0)
        self.assertTrue(vortex_agent.player_availability_shock(injured, 0))
        fit = _mk_player(21, 2, 4.5, 50, 17, "StillFit", xmins=88, horizon=3)
        self.assertFalse(vortex_agent.player_availability_shock(fit, 0))

    def test_plan_cards_rank_by_objective_and_show_separate_net_points(self):
        squad, pool = _build_fixture_pool()
        ids = [p["id"] for p in squad]
        extra = [
            _mk_player(20, 4, 4.4, 60, 18, "FwdAlt", horizon=5),
            _mk_player(21, 3, 5.5, 70, 19, "MidGood", horizon=5),
            _mk_player(22, 2, 4.6, 50, 20, "DefUp", horizon=5),
        ]
        # Keep original 5-week fixture weeks; pad helper players to 5 GWs.
        pool = pool + extra
        with patch.object(app, "planner_source_pool", new_callable=AsyncMock, return_value=(pool, 17, 5, {})), \
             patch.object(app.vortex_agent, "build_eo_map", return_value={"eo": {}, "source": "missing"}):
            result = asyncio.run(app.planner_paths({
                "ids": ids,
                "bank": 20,
                "horizon": 5,
                "free_transfers": 1,
                "custom_solver": {
                    "solver_mode": "ev",
                    "max_hits": 0,
                    "min_xmins": 55,
                    "search_horizon": 5,
                    "rank_mode": "protect",
                    "gamma": 0.90,
                    "hit_value": 4,
                },
            }))
        self.assertTrue(result["ok"])
        top_plans = [p for p in result["paths"] if p.get("is_top_plan")]
        self.assertGreaterEqual(len(top_plans), 2)
        scores = [float(p["decayed_objective"]) for p in top_plans]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(top_plans[0]["plan_code"], "PLAN_01")
        self.assertEqual(top_plans[0]["label"], "Plan 1")
        self.assertEqual(top_plans[0]["delta_best"], 0.0)
        best = scores[0]
        for idx, plan in enumerate(top_plans):
            self.assertEqual(plan["plan_rank"], idx + 1)
            self.assertEqual(plan["plan_code"], f"PLAN_{idx + 1:02d}")
            self.assertEqual(plan["delta_best"], round(float(plan["decayed_objective"]) - best, 2))
            self.assertLessEqual(plan["delta_best"], 0.0)
        ranked = vortex_agent.rank_transfer_plans(
            [{"score": 654.2, "decayed_objective": 10}, {"score": 654.3, "decayed_objective": 9}, {"score": 653.9, "decayed_objective": 8}]
        )
        self.assertEqual([p["score"] for p in ranked], [654.2, 654.3, 653.9])
        self.assertEqual([p["delta_best"] for p in ranked], [0.0, -1.0, -2.0])
        self.assertEqual([p["plan_rank"] for p in ranked], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
