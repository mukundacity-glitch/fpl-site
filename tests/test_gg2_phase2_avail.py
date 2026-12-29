"""Tests for TASK GG2 Phase 2 — Horizon availability across GW+1..GW+10 & xMins overrides."""
import unittest
from datetime import date

import availability_horizon as ah
import solver_gg


GW_DEADLINES = {
    "18": "2026-12-29T18:00:00Z",
    "19": "2027-01-01T18:30:00Z",
    "20": "2027-01-05T18:00:00Z",
    "21": "2027-01-16T11:00:00Z",
    "22": "2027-01-23T11:00:00Z",
    "23": "2027-01-30T11:00:00Z",
    "24": "2027-02-06T11:00:00Z",
    "25": "2027-02-13T11:00:00Z",
    "26": "2027-02-20T11:00:00Z",
    "27": "2027-02-27T11:00:00Z",
}


def make_player(pid, pos=3, xpts=6.0, xmins=90, status="a", chance=None, news="", weeks=None, price=6.0):
    if weeks is None:
        weeks = [
            {
                "gw": 18 + i,
                "xpts": xpts,
                "xmins": xmins,
                "coverage": "complete",
                "fixtures": [{"opp_short": "OPP", "home": i % 2 == 0, "fdr": 3}],
            }
            for i in range(10)
        ]
    return {
        "id": pid,
        "name": f"Player{pid}",
        "team_short": f"T{(pid % 10) + 1}",
        "team_id": (pid % 10) + 1,
        "element_type": pos,
        "position": {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}[pos],
        "price": price,
        "price_tenths": int(round(price * 10)),
        "selected_by_percent": 10.0,
        "status": status,
        "chance": chance,
        "news": news,
        "xmins": xmins,
        "next_xpts": xpts,
        "ep_next": xpts,
        "weeks": weeks,
    }


def base_squad():
    pos_list = [1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4]
    sq = []
    for i in range(15):
        # Give MID #12 lower xPts (2.5) so a single-position MID upgrade naturally targets #12
        xp = 2.5 if i == 11 else 5.0
        sq.append(make_player(i + 1, pos=pos_list[i], xpts=xp, xmins=90, price=5.0))
    return sq


class ReturnSignalAndCurveTests(unittest.TestCase):
    def test_parse_return_signal_handles_real_fpl_news(self):
        ref = date(2026, 12, 29)
        s_jan2 = ah.parse_return_signal("Thigh injury - Expected back 2 Jan", ref_date=ref)
        self.assertFalse(s_jan2["permanent"])
        self.assertEqual(s_jan2["return_date"], date(2027, 1, 2))

        s_perm = ah.parse_return_signal("Has joined Al Hilal permanently", ref_date=ref)
        self.assertTrue(s_perm["permanent"])

        s_wks = ah.parse_return_signal("Hamstring - Out for 3 weeks", ref_date=ref)
        self.assertEqual(s_wks["weeks_out"], 3)

        s_unk = ah.parse_return_signal("Knee injury - Unknown return date", ref_date=ref)
        self.assertFalse(s_unk["permanent"])
        self.assertIsNone(s_unk["return_date"])
        self.assertIsNone(s_unk["weeks_out"])

    def test_schedule_curves_across_10_gws(self):
        # 1) Injury expected back 2 Jan -> out GW18 (Dec 29) & GW19 (Jan 1), back GW20 (Jan 5) at 0.85, then 1.0
        p_jan2 = make_player(101, status="i", chance=0, news="Thigh injury - Expected back 2 Jan")
        sc1 = ah.horizon_availability_schedule(p_jan2, 18, 10, gw_deadlines=GW_DEADLINES)
        self.assertEqual(sc1["factors"][:4], [0.0, 0.0, 0.85, 1.0])
        self.assertEqual(sc1["flag"]["code"], "INJ")
        self.assertEqual(sc1["flag"]["label"], "INJ · Back GW20")
        self.assertEqual(sc1["flag"]["returnGw"], 20)

        # 2) Suspended until 2 Jan -> out GW18 & GW19, full 1.0 from GW20
        p_susp = make_player(102, status="s", chance=0, news="Suspended until 2 Jan")
        sc2 = ah.horizon_availability_schedule(p_susp, 18, 10, gw_deadlines=GW_DEADLINES)
        self.assertEqual(sc2["factors"][:4], [0.0, 0.0, 1.0, 1.0])
        self.assertEqual(sc2["flag"]["label"], "SUSP · Back GW20")

        # 3) Expected back 16 Jan -> out GW18..20, back GW21 (Jan 16, gap=0 -> 0.75), GW22+ -> 1.0
        p_jan16 = make_player(103, status="i", chance=0, news="Unspecified injury - Expected back 16 Jan")
        sc3 = ah.horizon_availability_schedule(p_jan16, 18, 10, gw_deadlines=GW_DEADLINES)
        self.assertEqual(sc3["factors"][:5], [0.0, 0.0, 0.0, 0.75, 1.0])
        self.assertEqual(sc3["flag"]["label"], "INJ · Back GW21")

        # 4) Unknown return injury -> smooth recovery curve across GW18..27
        p_unk = make_player(104, status="i", chance=0, news="Knee injury - Unknown return date")
        sc4 = ah.horizon_availability_schedule(p_unk, 18, 10, gw_deadlines=GW_DEADLINES)
        self.assertEqual(sc4["factors"], list(ah.UNKNOWN_INJURY_CURVE))
        self.assertEqual(sc4["flag"]["label"], "INJ 0%")

        # 5) Permanent departure -> 0 across all 10 GWs
        p_perm = make_player(105, status="u", chance=0, news="Has joined Al Hilal permanently")
        sc5 = ah.horizon_availability_schedule(p_perm, 18, 10, gw_deadlines=GW_DEADLINES)
        self.assertEqual(sc5["factors"], [0.0] * 10)
        self.assertEqual(sc5["flag"]["label"], "OUT")

        # 6) Doubtful 75% -> 0.75 GW18, geometric recovery across future GWs
        p_dbt = make_player(106, status="d", chance=75, news="Foot injury - 75% chance of playing")
        sc6 = ah.horizon_availability_schedule(p_dbt, 18, 6, gw_deadlines=GW_DEADLINES)
        self.assertAlmostEqual(sc6["factors"][0], 0.75)
        self.assertGreater(sc6["factors"][1], 0.85)
        self.assertLess(sc6["factors"][1], 0.92)
        self.assertGreater(sc6["factors"][3], sc6["factors"][1])
        self.assertEqual(sc6["flag"]["label"], "DOUBT 75%")

    def test_no_double_scale_week0_and_manual_xmins_override(self):
        # Week 0 already overlaid by vortex_math_site (xpts=4.5, xmins=67.5 on 75% doubt)
        weeks = [
            {"gw": 18, "xpts": 4.5, "xmins": 68, "coverage": "complete", "live_availability_overlay": {"factor": 0.75}},
            {"gw": 19, "xpts": 6.0, "xmins": 90, "coverage": "complete"},
            {"gw": 20, "xpts": 0.0, "xmins": 0, "coverage": "blank"},
        ]
        p = make_player(201, status="d", chance=75, news="Knock - 75% chance of playing", weeks=weeks)
        res = ah.apply_horizon_availability_to_player(p, 18, 3, gw_deadlines=GW_DEADLINES)
        # Week 0 stays 4.5 (not multiplied by 0.75 again)
        self.assertAlmostEqual(res["weeks"][0]["xpts"], 4.5)
        # Week 1 recovers smoothly (1 - 0.25 * 0.45 = 0.8875)
        self.assertAlmostEqual(res["weeks"][1]["xpts"], round(6.0 * res["factors"][1], 3))
        # Week 2 blank remains 0
        self.assertEqual(res["weeks"][2]["xpts"], 0.0)

        # Manual override = 0 zeroes non-blank weeks and tags OVR
        res0 = ah.apply_horizon_availability_to_player(p, 18, 3, gw_deadlines=GW_DEADLINES, xmins_override=0)
        self.assertEqual([w["xpts"] for w in res0["weeks"]], [0.0, 0.0, 0.0])
        self.assertEqual(res0["flag"]["code"], "OVR")
        self.assertEqual(res0["flag"]["label"], "xMins 0m")

        # Manual override = 75 on injured 0-min week revives via healthy rate (6/90) without un-blanking blank GW
        weeks_inj = [
            {"gw": 18, "xpts": 0.0, "xmins": 0, "coverage": "complete", "fixtures": [{"opp_short": "A", "home": True, "fdr": 2}]},
            {"gw": 19, "xpts": 6.0, "xmins": 90, "coverage": "complete", "fixtures": [{"opp_short": "B", "home": False, "fdr": 3}]},
            {"gw": 20, "xpts": 0.0, "xmins": 0, "coverage": "blank", "fixtures": []},
        ]
        p_inj = make_player(202, status="i", chance=0, news="Expected back 2 Jan", weeks=weeks_inj)
        res75 = ah.apply_horizon_availability_to_player(p_inj, 18, 3, gw_deadlines=GW_DEADLINES, xmins_override=75)
        self.assertAlmostEqual(res75["weeks"][0]["xpts"], 5.0, places=2)
        self.assertEqual(res75["weeks"][0]["xmins"], 75.0)
        self.assertAlmostEqual(res75["weeks"][1]["xpts"], 5.0, places=2)
        self.assertEqual(res75["weeks"][2]["xpts"], 0.0)


class SolverAvailabilityIntegrationTests(unittest.TestCase):
    def test_solver_skips_injured_candidate_while_out_and_respects_xmins_override(self):
        sq = base_squad()
        # Pool candidates (MID id=10 is in squad with 5.0 xPts)
        # Player 501 has raw weeks xpts=9.5 every GW, BUT status='i', Expected back 16 Jan (GW21)
        out_star = make_player(501, pos=3, xpts=9.5, xmins=90, status="i", chance=0, news="Thigh injury - Expected back 16 Jan", price=5.0)
        # Player 502 is fit every GW with xpts=8.0
        fit_star = make_player(502, pos=3, xpts=8.0, xmins=90, status="a", price=5.0)
        pool = sq + [out_star, fit_star]

        payload = {
            "startGw": 18,
            "horizonGws": 3,  # GW18..20: player 501 is 0.0 across ALL 3 GWs!
            "numPlans": 3,
            "squad": [
                {
                    "playerId": p["id"],
                    "position": p["position"],
                    "club": p["team_short"],
                    "buyPrice": 5.0,
                    "sellPrice": 5.0,
                }
                for p in sq
            ],
            "bank": 2.0,
            "freeTransfers": 1,
            "chips": {"mode": "none"},
            "gwDeadlines": GW_DEADLINES,
        }
        res = solver_gg.solve_plans(payload, pool)
        best_transfers = [m["inPlayerId"] for g in res["plans"][0]["gameweeks"] for m in g["transfers"]]
        # Must buy fit_star (502), NOT injured out_star (501)
        self.assertIn(502, best_transfers)
        self.assertNotIn(501, best_transfers)

        # Now apply manual xminsOverrides = {"501": 90} (user expects early return!)
        payload_ovr = dict(payload, xminsOverrides={"501": 90})
        res_ovr = solver_gg.solve_plans(payload_ovr, pool)
        best_ovr_transfers = [m["inPlayerId"] for g in res_ovr["plans"][0]["gameweeks"] for m in g["transfers"]]
        self.assertIn(501, best_ovr_transfers)

    def test_solver_allows_buying_returning_player_once_back_in_later_gw(self):
        sq = base_squad()
        # Player 601 suspended until 2 Jan -> 0.0 in GW18-19, returns 10.0 xPts in GW20 & GW21
        ret_star = make_player(601, pos=3, xpts=10.0, xmins=90, status="s", chance=0, news="Suspended until 2 Jan", price=5.0)
        pool = sq + [ret_star]
        payload = {
            "startGw": 18,
            "horizonGws": 4,  # GW18,19,20,21
            "numPlans": 3,
            "squad": [
                {
                    "playerId": p["id"],
                    "position": p["position"],
                    "club": p["team_short"],
                    "buyPrice": 5.0,
                    "sellPrice": 5.0,
                }
                for p in sq
            ],
            "bank": 2.0,
            "freeTransfers": 2,
            "chips": {"mode": "none"},
            "gwDeadlines": GW_DEADLINES,
        }
        res = solver_gg.solve_plans(payload, pool)
        bought_gws = [
            (g["gw"], m["inPlayerId"])
            for g in res["plans"][0]["gameweeks"]
            for m in g["transfers"]
            if m["inPlayerId"] == 601
        ]
        # Must NOT buy 601 in GW18 or GW19 while suspended; CAN buy in GW20+ once back!
        self.assertTrue(bought_gws, "Expected solver to target returning star in GW20+")
        self.assertTrue(all(gw >= 20 for gw, _ in bought_gws), f"Bought too early: {bought_gws}")


if __name__ == "__main__":
    unittest.main()
