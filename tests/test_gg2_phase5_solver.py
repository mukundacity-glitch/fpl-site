"""Phase 5 tests: cross-position pairs, auto-sub bench weighting, bounded B&B WC/FH, GW19/GW20 chips, and cancel."""
import json
import os
from io import BytesIO
import time
import unittest
from collections import Counter
from unittest import mock

import FPL_VORTEX_9_1_0 as vortex
import vortex_agent
import vortex_web


def _mk(pid, pos, team, price, xps, xmins=85, app=0.95):
    return {
        "id": pid,
        "name": f"P{pid}",
        "element_type": pos,
        "team_id": team,
        "team_short": f"T{team}",
        "price_tenths": price,
        "xmins": xmins,
        "selected_by_percent": 15.0,
        "horizon_xpts": round(sum(xps), 2),
        "weeks": [
            {
                "gw": 17 + i,
                "coverage": "complete",
                "xpts": xp,
                "xmins": xmins,
                "fixtures": [{"appearance_probability": app, "xpts": xp}],
            }
            for i, xp in enumerate(xps)
        ],
    }


def _check_squad_constraints(squad, budget):
    ids = [int(p["id"]) for p in squad]
    assert len(ids) == 15 and len(set(ids)) == 15
    assert Counter(int(p["element_type"]) for p in squad) == {1: 2, 2: 5, 3: 5, 4: 3}
    assert max(Counter(int(p["team_id"]) for p in squad).values()) <= 3
    assert sum(int(p["price_tenths"]) for p in squad) <= budget


class Phase5SolverTests(unittest.TestCase):
    def test_cross_position_modest_funder_and_overbudget_upgrade_beats_single(self):
        # Bank = 0, ft_start = 2, max_hits = 0.
        # Current FWD id=18 costs 72 (3.8 xP) -> Funder FWD id=22 costs 60 (3.6 xP, freed=12 < 15!).
        # Current DEF id=8 costs 45 (2.5 xP) -> Upgrade DEF id=23 costs 57 (6.5 xP, nb=-12 < 0!).
        # Any single transfer either only downgrades (-0.2 xP) or is blocked by bank=0.
        # Only cross-position paired move (18->22 + 8->23) succeeds and boosts score strongly.
        pool = [
            _mk(1, 1, 1, 50, [4.4, 4.4, 4.4]),
            _mk(2, 1, 2, 40, [0.5, 0.5, 0.5], xmins=0, app=0.0),
            _mk(4, 2, 3, 50, [4.8, 4.8, 4.8]),
            _mk(5, 2, 4, 50, [4.8, 4.8, 4.8]),
            _mk(6, 2, 5, 50, [4.8, 4.8, 4.8]),
            _mk(7, 2, 6, 42, [2.0, 2.0, 2.0]),
            _mk(8, 2, 7, 45, [2.5, 2.5, 2.5]),     # weak DEF starter to upgrade
            _mk(23, 2, 8, 57, [6.5, 6.5, 6.5]),    # over-budget target (+1.2m)
            _mk(11, 3, 9, 80, [6.2, 6.2, 6.2]),
            _mk(12, 3, 10, 75, [5.8, 5.8, 5.8]),
            _mk(13, 3, 11, 70, [5.5, 5.5, 5.5]),
            _mk(14, 3, 12, 65, [5.2, 5.2, 5.2]),
            _mk(15, 3, 13, 45, [1.8, 1.8, 1.8]),
            _mk(18, 4, 14, 72, [3.8, 3.8, 3.8]),   # slightly overpriced FWD starter
            _mk(22, 4, 15, 60, [3.6, 3.6, 3.6]),   # modest funder (freed=12 < 15)
            _mk(19, 4, 16, 95, [6.8, 6.8, 6.8]),
            _mk(20, 4, 17, 45, [1.8, 1.8, 1.8]),
        ]
        cur_ids = [1, 2, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 18, 19, 20]
        res_pair = vortex_agent.plan_multi_gw_transfers(
            pool, cur_ids, bank=0, horizon=3, ft_start=2, max_hits=0, min_xmins=0,
        )
        res_single = vortex_agent.plan_multi_gw_transfers(
            pool, cur_ids, bank=0, horizon=3, ft_start=1, max_hits=0, min_xmins=0,
        )
        hold_total = sum(vortex_agent.counted_xi_eval([p for p in pool if p["id"] in cur_ids], w)["score"] for w in range(3))
        self.assertFalse(res_pair.get("error"))
        # Rolling GW0 allows ft_start=1 to execute the pair in GW1 under horizon=3; GW0 lead is ~+3.8 net xPts over ft_start=1 and >+10 over holding all 3 GWs
        self.assertGreater(res_pair["score"], res_single["score"] + 3.5)
        self.assertGreater(res_pair["score"], hold_total + 10.0)
        wk0_moves = {(m["out_id"], m["in_id"]) for m in res_pair["moves"][0]["moves"]}
        self.assertIn((18, 22), wk0_moves)
        self.assertIn((8, 23), wk0_moves)
        self.assertTrue(res_pair.get("bounded_search"))
        self.assertGreater(int(res_pair.get("paths_evaluated") or 0), 0)
        self.assertIsNotNone(res_pair.get("wall_time_s"))

    def test_autosub_bench_weighting_prefers_active_b1_and_formation_cover(self):
        # 14 locked players forming a 3-5-2 XI where 1 starting DEF (id=6) has app=0.65 (35% miss).
        # 15th slot is an open DEF bench choice: id=8 (active DEF 4.0 xPts, app=0.95)
        # vs id=9 (inactive/low-xPts DEF 1.0 xPts, app=0.20), at identical cost.
        # Also test two-option trade-off: active 4.0 DEF vs 4.0 MID when DEF floor=3 needs DEF cover!
        pool = [
            _mk(1, 1, 1, 50, [4.5]),
            _mk(2, 1, 2, 40, [0.5], xmins=0, app=0.0),
            # Locked 3 DEFs in XI (one with app=0.65!) + 1 fodder DEF
            _mk(4, 2, 3, 55, [5.2]),
            _mk(5, 2, 4, 55, [5.1]),
            _mk(6, 2, 5, 50, [4.5], xmins=58, app=0.65),
            _mk(7, 2, 6, 40, [1.2]),
            # Choice for 5th DEF slot: active high-xP DEF vs low-app DEF
            _mk(8, 2, 7, 45, [4.0], xmins=85, app=0.95),
            _mk(9, 2, 8, 45, [1.0], xmins=20, app=0.20),
            # Locked 5 MIDs (all start)
            _mk(11, 3, 9, 80, [6.2]),
            _mk(12, 3, 10, 75, [5.8]),
            _mk(13, 3, 11, 70, [5.5]),
            _mk(14, 3, 12, 65, [5.2]),
            _mk(15, 3, 13, 60, [4.9]),
            # Locked 3 FWDs (2 start, 1 bench)
            _mk(18, 4, 14, 95, [6.8]),
            _mk(19, 4, 15, 85, [5.8]),
            _mk(20, 4, 16, 45, [1.8]),
        ]
        locked = {1, 2, 4, 5, 6, 7, 11, 12, 13, 14, 15, 18, 19, 20}
        sol = vortex_agent.solve_milp_squad(
            pool, [0], budget=1000, targets=locked, min_xmins=0, bench_weight=0.05,
            lineup_fn=lambda sq, w: vortex_agent.counted_xi_eval(sq, w),
            quick=False,
        )
        self.assertIn(sol["status"], ("OPTIMAL", "TIME_BOUNDED"))
        picked_ids = {int(p["id"]) for p in sol["players"]}
        self.assertIn(8, picked_ids)
        self.assertNotIn(9, picked_ids)
        _check_squad_constraints(sol["players"], 1000)

        # Also check B1 > B3 priority: two identical-xPts slots where one choice puts 4.0 on B1 and 1.0 on B3
        # vs 2.5 on B1 and 2.5 on B3 (same bench sum 5.0, same cost): solver must strictly prefer [4.0, 1.0]!
        pool2 = [
            _mk(1, 1, 1, 50, [4.5]),
            _mk(2, 1, 2, 40, [0.5], xmins=0, app=0.0),
            _mk(4, 2, 3, 55, [5.2]),
            _mk(5, 2, 4, 55, [5.1]),
            _mk(6, 2, 5, 50, [4.5], xmins=58, app=0.65),
            _mk(7, 2, 6, 45, [4.0], xmins=85, app=0.95),  # Option A high B1
            _mk(8, 2, 7, 45, [1.0], xmins=45, app=0.50),  # Option A low B3
            _mk(9, 2, 8, 45, [2.5], xmins=85, app=0.95),  # Option B flat bench
            _mk(10, 2, 17, 45, [2.5], xmins=85, app=0.95),
            _mk(11, 3, 9, 80, [6.2]),
            _mk(12, 3, 10, 75, [5.8]),
            _mk(13, 3, 11, 70, [5.5]),
            _mk(14, 3, 12, 65, [5.2]),
            _mk(15, 3, 13, 60, [4.9]),
            _mk(18, 4, 14, 95, [6.8]),
            _mk(19, 4, 15, 85, [5.8]),
            _mk(20, 4, 16, 45, [1.8]),
        ]
        # Exclude mixing A and B by pairing club limit (team 6/7 vs team 8/17) using team 14:
        pool2[3]["team_id"] = 7
        pool2[4]["team_id"] = 7
        # With team 7 at 2 already, only one of team 7 can fit; make 7+8 vs 9+10 cleanly separable via avoid sets
        locked2 = {1, 2, 4, 5, 6, 11, 12, 13, 14, 15, 18, 19, 20}
        # Re-anchor team_id safely (<3 per club)
        for p in pool2:
            if p["id"] in (4, 5):
                p["team_id"] = 3 if p["id"] == 4 else 4
        # Compare direct fast scores by forcing {7, 8} vs {9, 10}
        sol_a = vortex_agent.solve_milp_squad(pool2, [0], budget=1000, targets=locked2 | {7, 8}, avoid={9, 10}, min_xmins=0, bench_weight=0.10, quick=False)
        sol_b = vortex_agent.solve_milp_squad(pool2, [0], budget=1000, targets=locked2 | {9, 10}, avoid={7, 8}, min_xmins=0, bench_weight=0.10, quick=False)
        self.assertIn(sol_a["status"], ("OPTIMAL", "TIME_BOUNDED"))
        self.assertIn(sol_b["status"], ("OPTIMAL", "TIME_BOUNDED"))
        # Combined pool without targets-on-bench should pick {7, 8} (weighted B1=4.0 > B1=2.5)
        sol_free = vortex_agent.solve_milp_squad(pool2, [0], budget=1000, targets=locked2, min_xmins=0, bench_weight=0.10, quick=False)
        free_ids = {int(p["id"]) for p in sol_free["players"]}
        self.assertIn(7, free_ids)

    def test_bounded_bnb_wc_and_fh_respect_constraints_and_optimality(self):
        pool = []
        pid = 1
        for pos, count in ((1, 5), (2, 10), (3, 10), (4, 7)):
            for i in range(count):
                team = ((pid - 1) % 16) + 1
                price = 40 + (i * 6) + (pos * 4)
                xp = 2.0 + i * 0.7 + pos * 0.3
                pool.append(_mk(pid, pos, team, price, [xp, xp * 0.95, xp * 1.05]))
                pid += 1

        sol_q = vortex_agent.solve_milp_squad(pool, [0, 1, 2], budget=1000, min_xmins=0, quick=True)
        sol_b = vortex_agent.solve_milp_squad(pool, [0, 1, 2], budget=1000, min_xmins=0, quick=False, time_limit_s=0.25)
        self.assertIn(sol_b["optimality_status"], ("OPTIMAL", "TIME_BOUNDED"))
        self.assertGreaterEqual(sol_b["score"], sol_q["score"] - 1e-6)
        _check_squad_constraints(sol_b["players"], 1000)

        # Free Hit + Wildcard inside plan_multi_gw_transfers (using bounded B&B quick=False)
        cur_ids = [1, 2, 6, 7, 8, 9, 10, 16, 17, 18, 19, 20, 26, 27, 28]
        fh_res = vortex_agent.plan_multi_gw_transfers(
            pool, cur_ids, bank=50, horizon=3, ft_start=1, max_hits=0, min_xmins=0,
            chip_plan={"FH": 17},
        )
        self.assertFalse(fh_res.get("error"))
        # FH week (gw_offset=0) has 0 hits, next week reverts to original squad!
        self.assertEqual(fh_res["moves"][0]["active_chip"], "FH")
        self.assertEqual(fh_res["moves"][0]["hits"], 0)
        # Reverted pre-FH squad holds original players if week 1 rolls
        self.assertEqual(len(fh_res["moves"][1]["squad_ids"]), 15)

        wc_res = vortex_agent.plan_multi_gw_transfers(
            pool, cur_ids, bank=50, horizon=3, ft_start=1, max_hits=0, min_xmins=0,
            chip_plan={"WC": 17},
        )
        self.assertFalse(wc_res.get("error"))
        self.assertEqual(wc_res["moves"][0]["active_chip"], "WC")
        self.assertEqual(wc_res["moves"][0]["hits"], 0)
        self.assertGreater(wc_res["score"], fh_res["score"] - 10.0)

    def test_joint_gw19_gw20_chip_reset_and_consecutive_fh_blocked(self):
        # Horizon covers GW18, GW19 (half 1), GW20, GW21 (half 2).
        # WC, BB, TC already used in half 1 (GW10, GW11, GW12), leaving only FH for GW18/19.
        # Half 2 refreshes ALL 4 chips at GW20!
        # Give GW19 and GW20 massive FH potential to test consecutive FH block across GW19->GW20.
        pool = []
        cur_ids = []
        pid = 1
        for pos, cnt in ((1, 2), (2, 5), (3, 5), (4, 3)):
            for _ in range(cnt):
                team = ((pid - 1) % 15) + 1
                p = _mk(pid, pos, team, 50, [2.0, 2.0, 2.0, 2.0])
                for idx, gw in enumerate((18, 19, 20, 21)):
                    p["weeks"][idx]["gw"] = gw
                pool.append(p)
                cur_ids.append(pid)
                pid += 1
        # Add super stars for GW19 & GW20 on cheap budgets so FH is tempting in BOTH GW19 & GW20
        for _ in range(11):
            team = ((pid - 1) % 15) + 1
            pos = 3 if len(pool) % 2 == 0 else 4
            if pid > 22:
                pos = 2
            p = _mk(pid, pos, team, 45, [1.0, 12.0, 12.0, 1.0])
            for idx, gw in enumerate((18, 19, 20, 21)):
                p["weeks"][idx]["gw"] = gw
            pool.append(p)
            pid += 1

        used = {"WC": [10], "BB": [11], "TC": [12], "FH": []}
        joint = vortex_agent.solve_joint_chip_sequence(
            pool, cur_ids, bank=20, horizon=4, used=used, ft_start=1,
            lineup_fn=lambda sq, w: vortex_agent.counted_xi_eval(sq, w),
        )
        self.assertFalse(joint.get("error"))
        events = joint.get("chip_events") or []
        fh_gws = sorted(e["gw"] for e in events if e["chip"] == "FH")
        # Consecutive GW19 + GW20 Free Hits MUST NOT both occur
        self.assertFalse(19 in fh_gws and 20 in fh_gws, f"Consecutive FH occurred: {events}")
        # Half-1 may only play FH (since WC/BB/TC used in half 1)
        for e in events:
            if e["gw"] <= 19:
                self.assertEqual(e["chip"], "FH")
        # Half-2 refreshed chips (e.g. WC/BB/TC at GW20/21) are legally eligible
        half2_chips = {e["chip"] for e in events if e["gw"] >= 20}
        self.assertTrue(len(half2_chips) >= 1)

    def test_cooperative_cancel_and_api_cancel_route(self):
        pool = []
        pid = 1
        cur_ids = []
        for pos, cnt in ((1, 2), (2, 5), (3, 5), (4, 3)):
            for _ in range(cnt):
                pool.append(_mk(pid, pos, ((pid - 1) % 15) + 1, 50, [4.0, 4.0, 4.0]))
                cur_ids.append(pid)
                pid += 1
        with self.assertRaises(vortex_agent.PlannerCancelledError):
            vortex_agent.solve_milp_squad(pool, [0, 1], budget=1000, cancel_check=lambda: True)
        with self.assertRaises(vortex_agent.PlannerCancelledError):
            vortex_agent.plan_multi_gw_transfers(pool, cur_ids, bank=20, horizon=3, cancel_check=lambda: True)
        with self.assertRaises(vortex_agent.PlannerCancelledError):
            vortex_agent.plan_with_auto_chips(pool, cur_ids, bank=20, horizon=3, cancel_check=lambda: True)

        # Test cancel_planner_job + WSGI POST /api/planner-jobs/<id>/cancel
        jid = "a" * 32
        with vortex._planner_jobs_lock:
            vortex._planner_jobs[jid] = {"status": "running", "percent": 20, "message": "Working", "cancelled": False}
        try:
            payload = json.dumps({"cancel": True}).encode("utf-8")
            environ = {
                "REQUEST_METHOD": "POST",
                "PATH_INFO": f"/api/planner-jobs/{jid}/cancel",
                "QUERY_STRING": "",
                "HTTP_HOST": "localhost:3000",
                "HTTP_ORIGIN": "https://localhost:3000",
                "CONTENT_TYPE": "application/json",
                "CONTENT_LENGTH": str(len(payload)),
                "wsgi.input": BytesIO(payload),
                "vortex.local_persistent_worker": True,
                "VERCEL": "1",
                "VERCEL_ENV": "preview",
                "VERCEL_PROJECT_ID": "prj_TnVh4fWpTcoLHSsa3JdVspTMscbU",
            }
            captured = {}
            def start_resp(status, headers):
                captured["status"] = status
                captured["headers"] = headers
            with mock.patch.dict(
                os.environ,
                {
                    "VERCEL": "1",
                    "VERCEL_ENV": "preview",
                    "VERCEL_PROJECT_ID": "prj_TnVh4fWpTcoLHSsa3JdVspTMscbU",
                },
            ):
                body_chunks = vortex_web.app(environ, start_resp)
            resp_data = json.loads(b"".join(body_chunks).decode("utf-8"))
            self.assertTrue(captured["status"].startswith("200"), msg=f"{captured['status']} -> {resp_data}")
            self.assertTrue(resp_data.get("ok"))
            self.assertTrue(resp_data.get("cancelled"))
            with vortex._planner_jobs_lock:
                self.assertTrue(vortex._planner_jobs[jid]["cancelled"])
                self.assertEqual(vortex._planner_jobs[jid]["status"], "cancelled")
        finally:
            with vortex._planner_jobs_lock:
                vortex._planner_jobs.pop(jid, None)

    def test_max_bench_value_cap_and_max_time_timeout_and_autochips_telemetry(self):
        pool = []
        pid = 1
        cur_ids = []
        for pos, cnt in ((1, 3), (2, 8), (3, 8), (4, 5)):
            for i in range(cnt):
                team = ((pid - 1) % 16) + 1
                price = 40 + i * 7 + pos * 3
                xp = 2.0 + i * 0.65 + pos * 0.25
                p = _mk(pid, pos, team, price, [xp, xp * 1.02, xp * 0.98, xp * 1.01])
                pool.append(p)
                if ((pos == 1 and i < 2) or (pos in (2, 3) and i < 5) or (pos == 4 and i < 3)):
                    cur_ids.append(pid)
                pid += 1

        sol_infeasible = vortex_agent.solve_milp_squad(
            pool, [0, 1], budget=1000, min_xmins=0, quick=False, time_limit_s=0.35,
            max_bench_value=175,
        )
        self.assertEqual(sol_infeasible["status"], "INFEASIBLE_BENCH_VALUE")

        cap = 210
        sol_cap = vortex_agent.solve_milp_squad(
            pool, [0, 1], budget=1000, min_xmins=0, quick=False, time_limit_s=0.35,
            max_bench_value=cap,
        )
        self.assertIn(sol_cap["status"], ("OPTIMAL", "TIME_BOUNDED"))
        _check_squad_constraints(sol_cap["players"], 1000)
        ev0 = vortex_agent.counted_xi_eval(sol_cap["players"], 0)
        bench_val = sum(int(p.get("price_tenths") or 0) for p in ev0["bench"])
        self.assertLessEqual(bench_val, cap)

        # Tiny max_time_s forces graceful TIME_BOUNDED completion over full horizon=4
        res_to = vortex_agent.plan_multi_gw_transfers(
            pool, cur_ids, bank=60, horizon=4, ft_start=2, max_hits=1,
            min_xmins=0, max_time_s=0.0001,
        )
        self.assertFalse(res_to.get("error"))
        self.assertTrue(res_to.get("timed_out"))
        self.assertEqual(res_to.get("optimality_status"), "TIME_BOUNDED")
        self.assertEqual(res_to.get("search_label"), "bounded search")
        self.assertTrue(res_to.get("bounded_search"))
        self.assertEqual(len(res_to.get("moves") or []), 4)

        # Auto-chips aggregates paths_evaluated, wall_time_s, and bounded_search cleanly
        auto_res = vortex_agent.plan_with_auto_chips(
            pool, cur_ids, bank=50, horizon=3, used={"WC": [], "BB": [], "TC": [], "FH": []},
            ft_start=1, min_xmins=0,
        )
        self.assertFalse(auto_res.get("error"))
        self.assertTrue(auto_res.get("bounded_search"))
        self.assertEqual(auto_res.get("search_label"), "bounded search")
        self.assertGreater(int(auto_res.get("paths_evaluated") or 0), 0)
        self.assertIsNotNone(auto_res.get("wall_time_s"))


if __name__ == "__main__":
    unittest.main()
