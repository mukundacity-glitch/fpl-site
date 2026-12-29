"""Phase 2 (GG2) Availability across the 10-GW horizon verification & before/after checks."""
from datetime import date
import subprocess
import unittest

import FPL_VORTEX_9_1_0 as app
import vortex_agent
import vortex_math_bridge
import vortex_math_site
import vortex_web


def _week_row(gw=17, xpts=6.0, xmins=75.0):
    return {
        "coverage": "complete",
        "gw": gw,
        "xpts": xpts,
        "xmins": xmins,
        "expected_goals": 0.35,
        "expected_assists": 0.25,
        "p_min_0": 0.08,
        "p_min_1_59": 0.12,
        "p_min_60_89": 0.20,
        "p_min_90": 0.60,
        "appearance_probability": 0.92,
        "sixty_probability": 0.80,
        "fixtures": [{
            "fixture_id": 100 + gw,
            "xpts": xpts,
            "xmins": xmins,
            "expected_goals": 0.35,
            "expected_assists": 0.25,
            "appearance_probability": 0.92,
            "sixty_probability": 0.80,
            "appearance_points": 1.8,
            "goal_points": 1.6,
            "assist_points": 0.7,
            "clean_sheet_points": 0.4,
            "save_points": 0.0,
            "bonus_points": 0.4,
            "defcon_points": 0.2,
            "discipline_points": -0.1,
            "clean_sheet_probability": 0.3,
            "minutes_confidence": "high",
            "adjustments_in_xpts": True,
            "p_min_0": 0.08,
            "p_min_1_59": 0.12,
            "p_min_60_89": 0.20,
            "p_min_90": 0.60,
        }],
        "scenarios": [{"minutes": 90, "points": xpts, "weight": 1.0}],
    }


class _FakeEdition:
    source_ref = "d" * 40
    calculated_at = "2026-12-28T00:00:00Z"
    stale_diagnostic = None
    scenarios = None
    published_rows = {}

    def project(self, player_id, gw, minutes_override=None):
        row = _week_row(gw=gw)
        if minutes_override is not None:
            xm = max(0.0, min(90.0, float(minutes_override)))
            scale = xm / 75.0
            row["xmins"] = xm
            row["xpts"] = round(6.0 * scale, 2)
            row["fixtures"][0]["xmins"] = xm
            row["fixtures"][0]["xpts"] = round(6.0 * scale, 2)
            if xm <= 0:
                row["appearance_probability"] = 0.0
                row["sixty_probability"] = 0.0
                row["p_min_0"] = 1.0
                row["p_min_1_59"] = 0.0
                row["p_min_60_89"] = 0.0
                row["p_min_90"] = 0.0
                row["fixtures"][0]["appearance_probability"] = 0.0
                row["fixtures"][0]["sixty_probability"] = 0.0
        return row

    def team_rows(self, team_id, gw):
        return [{
            "fixture_id": 100 + gw,
            "home": True,
            "opponent_id": 2,
            "overall_fdr": 3,
            "attack_fdr": 3,
            "defence_fdr": 3,
            "projected_goals": 1.4,
            "clean_sheet_probability": 0.32,
            "odds": {
                "home_win_probability": 0.45,
                "draw_probability": 0.28,
                "away_win_probability": 0.27,
            },
        }]


_TEAMS = {1: {"short_name": "AAA"}, 2: {"short_name": "BBB"}}
_DEADLINES = {17 + i: f"2027-01-{2 + 7 * i:02d}T11:30:00Z" for i in range(5)}
_DEADLINES.update({
    22: "2027-02-06T11:30:00Z",
    23: "2027-02-13T11:30:00Z",
    24: "2027-02-20T11:30:00Z",
    25: "2027-02-27T11:30:00Z",
    26: "2027-03-06T11:30:00Z",
})


class GG2Phase2AvailabilityTest(unittest.TestCase):
    def test_01_expected_back_date_zeroes_before_return_then_ramps(self):
        # GW17=Jan 2, GW18=Jan 9, GW19=Jan 16, GW20=Jan 23
        live = {
            "status": "i",
            "chance_of_playing_next_round": 0,
            "news": "Hamstring injury - Expected back 15 Jan 2027",
        }
        proj = vortex_math_site.project_window(
            _FakeEdition(), 101, 1, 17, 10, _TEAMS,
            live_player=live,
            event_deadlines=_DEADLINES,
            now=date(2026, 12, 29),
        )
        wks = proj["weeks"]
        print(
            "CASE expected_back_date:",
            f"xPts GW17..22={[round(w['xpts'], 2) for w in wks[:6]]}",
            f"xMins GW17..22={[round(w['xmins'], 1) for w in wks[:6]]}",
        )
        # Before return (Jan 2, Jan 9): zeroed
        self.assertEqual(wks[0]["xpts"], 0.0)
        self.assertEqual(wks[1]["xpts"], 0.0)
        # Return GW19 (Jan 16 >= Jan 15): ramped return (0.70 -> 0.90 -> 1.00)
        self.assertGreater(wks[2]["xpts"], 3.0)
        self.assertLess(wks[2]["xpts"], 6.0)
        self.assertGreaterEqual(wks[3]["xpts"], wks[2]["xpts"])
        self.assertEqual(wks[4]["xpts"], 6.0)
        self.assertEqual(proj["availability_summary"]["return_gw"], 19)
        self.assertEqual(proj["availability_summary"]["source"], "return_date")
        self.assertTrue(all(w["minute_event_violations"] == 0 for w in wks))

    def test_02_multi_match_suspension_clears_at_exact_gw(self):
        live = {
            "status": "s",
            "chance_of_playing_next_round": 0,
            "news": "Suspended for 3 matches following red card",
        }
        proj = vortex_math_site.project_window(
            _FakeEdition(), 102, 1, 17, 10, _TEAMS,
            live_player=live,
            event_deadlines=_DEADLINES,
            now=date(2026, 12, 29),
        )
        wks = proj["weeks"]
        print(
            "CASE 3_match_ban:",
            f"xPts GW17..22={[round(w['xpts'], 2) for w in wks[:6]]}",
        )
        # GW17, GW18, GW19 out; GW20 back to full 6.0 (no injury minutes ramp for suspension)
        self.assertEqual(wks[0]["xpts"], 0.0)
        self.assertEqual(wks[1]["xpts"], 0.0)
        self.assertEqual(wks[2]["xpts"], 0.0)
        self.assertEqual(wks[3]["xpts"], 6.0)
        self.assertEqual(proj["availability_summary"]["return_gw"], 20)
        self.assertTrue(all(w["minute_event_violations"] == 0 for w in wks))

    def test_03_duration_weeks_and_season_out(self):
        live_3w = {
            "status": "i",
            "chance_of_playing_next_round": 0,
            "news": "Calf strain - Out for 3 weeks",
        }
        proj_3w = vortex_math_site.project_window(
            _FakeEdition(), 103, 1, 17, 10, _TEAMS,
            live_player=live_3w,
            event_deadlines=_DEADLINES,
            now=date(2026, 12, 29),
        )
        wks_3w = proj_3w["weeks"]
        print(
            "CASE duration_3w:",
            f"xPts GW17..22={[round(w['xpts'], 2) for w in wks_3w[:6]]}",
        )
        self.assertEqual(wks_3w[0]["xpts"], 0.0)
        self.assertEqual(wks_3w[1]["xpts"], 0.0)
        self.assertEqual(wks_3w[2]["xpts"], 0.0)
        self.assertGreater(wks_3w[3]["xpts"], 3.0)
        self.assertEqual(wks_3w[6]["xpts"], 6.0)

        live_season = {
            "status": "i",
            "chance_of_playing_next_round": 0,
            "news": "ACL injury - Out for the season",
        }
        proj_season = vortex_math_site.project_window(
            _FakeEdition(), 104, 1, 17, 10, _TEAMS,
            live_player=live_season,
            event_deadlines=_DEADLINES,
            now=date(2026, 12, 29),
        )
        self.assertTrue(all(w["xpts"] == 0.0 for w in proj_season["weeks"]))
        self.assertEqual(proj_season["availability_summary"]["source"], "season_out")

    def test_04_recovery_curve_fallback_without_news_date(self):
        # Old bug vs Phase 2: unknown-return injured & 25%/50%/75% doubtful players
        # previously reverted to 100% (6.0 xPts, 75' xMins) in GW+2.
        injured_no_date = {"status": "i", "chance_of_playing_next_round": 0, "news": "Knee injury"}
        proj_inj = vortex_math_site.project_window(
            _FakeEdition(), 105, 1, 17, 10, _TEAMS,
            live_player=injured_no_date,
        )
        xp_inj = [round(w["xpts"], 2) for w in proj_inj["weeks"]]
        print("CASE unknown_injury_curve:", f"xPts GW17..26={xp_inj}")
        # GW17=0, GW18..22 monotonically recovering (< 6.0 early, reaching ~6.0 late)
        self.assertEqual(xp_inj[0], 0.0)
        self.assertLess(xp_inj[1], 2.0)
        self.assertLess(xp_inj[2], 3.5)
        for i in range(1, len(xp_inj)):
            self.assertGreaterEqual(xp_inj[i], xp_inj[i - 1])
        self.assertGreater(proj_inj["weeks"][-1]["xpts"], 5.5)

        doubtful_50 = {"status": "d", "chance_of_playing_next_round": 50, "news": "Knock - 50% chance"}
        proj_50 = vortex_math_site.project_window(
            _FakeEdition(), 106, 1, 17, 10, _TEAMS,
            live_player=doubtful_50,
        )
        xp_50 = [round(w["xpts"], 2) for w in proj_50["weeks"]]
        print("CASE doubtful_50_curve:", f"xPts GW17..26={xp_50}")
        self.assertAlmostEqual(xp_50[0], 3.26, delta=0.1)
        self.assertLess(xp_50[1], 5.5)  # GW+2 no longer jumps straight to 6.0!
        self.assertEqual(proj_50["availability_summary"]["source"], "recovery_curve")
        self.assertTrue(all(w["minute_event_violations"] == 0 for w in proj_50["weeks"]))

    def test_05_manual_xmins_override_supersedes_injury_curve(self):
        injured = {"status": "i", "chance_of_playing_next_round": 0, "news": "Knock"}
        proj = vortex_math_site.project_window(
            _FakeEdition(), 107, 1, 17, 10, _TEAMS,
            minutes_override=60,
            live_player=injured,
        )
        self.assertEqual(proj["availability_summary"]["source"], "manual_override")
        self.assertEqual(proj["availability_summary"]["override_minutes"], 60)
        # All 10 weeks reflect the manual 60m override (~4.8 xPts), not zeroed out
        for w in proj["weeks"]:
            self.assertAlmostEqual(w["xmins"], 60.0)
            self.assertGreater(w["xpts"], 4.5)
            self.assertEqual(w["availability_source"], "manual_override")
            self.assertEqual(w["minute_event_violations"], 0)

    def test_06_agent_shock_and_lineup_coherence_across_horizon(self):
        live = {
            "status": "i",
            "chance_of_playing_next_round": 0,
            "news": "Hamstring - Expected back 15 Jan 2027",
        }
        proj = vortex_math_site.project_window(
            _FakeEdition(), 108, 1, 17, 10, _TEAMS,
            live_player=live,
            event_deadlines=_DEADLINES,
            now=date(2026, 12, 29),
        )
        player = {"id": 108, "position": "MID", "status": "i", "chance": 0, "weeks": proj["weeks"]}
        self.assertTrue(vortex_agent.player_availability_shock(player, 0))
        self.assertTrue(vortex_agent.player_availability_shock(player, 1))
        # Once returned (GW20 / wi=3, ~5.4 xPts), solver should NOT treat them as unavailable shock
        self.assertFalse(vortex_agent.player_availability_shock(player, 3))
        self.assertFalse(vortex_agent.player_availability_shock(player, 5))

        # minutes_distribution reflects recovered availability factor at wi=4
        probs_out = vortex_agent.minutes_distribution(player, 0)
        probs_back = vortex_agent.minutes_distribution(player, 4)
        self.assertEqual(probs_out["p0"], 1.0)
        self.assertLess(probs_back["p0"], 0.15)
        self.assertAlmostEqual(
            probs_back["p0"] + probs_back["p1_59"] + probs_back["p60_89"] + probs_back["p90"],
            1.0,
            places=3,
        )

    def test_07_planner_player_view_preserves_per_week_availability_fields(self):
        proj = vortex_math_site.project_window(
            _FakeEdition(), 109, 1, 17, 10, _TEAMS,
            live_player={"status": "d", "chance_of_playing_next_round": 25},
        )
        pool_row = {
            "id": 109,
            "element_type": 3,
            "position": "MID",
            "name": "Test Mid",
            "team_id": 1,
            "team_short": "AAA",
            "price_tenths": 80,
            "selling_price_tenths": 80,
            "status": "d",
            "chance": 25,
            "news": "25% chance",
            "xmins": proj["weeks"][0]["xmins"],
            "weeks": proj["weeks"],
            "horizon_xpts": proj["horizon_xpts"],
            "availability": proj["availability_summary"],
            "manual_xmins": None,
        }
        view = app._planner_player_view(pool_row)
        self.assertEqual(len(view["weeks"]), 10)
        self.assertIn("xmins", view["weeks"][1])
        self.assertIn("availability_factor", view["weeks"][1])
        self.assertIn("availability_source", view["weeks"][1])
        self.assertEqual(view["availability"]["status"], "d")
        self.assertEqual(view["availability"]["source"], "recovery_curve")
        # Recovered GW+5 has noticeably higher xmins than GW+1
        self.assertGreater(view["weeks"][4]["xmins"], view["weeks"][0]["xmins"])

    def test_08_decision_pool_and_ui_js_syntax_and_contracts(self):
        proj = vortex_math_site.project_window(
            _FakeEdition(), 110, 1, 17, 10, _TEAMS,
            live_player={"status": "i", "chance_of_playing_next_round": 0},
        )
        kept = vortex_math_site.decision_pool([{"id": 110, "weeks": proj["weeks"]}], list(range(10)))
        self.assertEqual(len(kept), 1)

        # Syntax check Optimize JS files
        for js_path in ("ui_upgrade/optimize_tab.js", "ui_upgrade/fix-bb-optimize.js"):
            proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, msg=f"{js_path}: {proc.stderr}")

        with open("ui_upgrade/optimize_tab.js", encoding="utf-8") as fh:
            opt_js = fh.read()
        for sym in (
            "optAvailBadgeHtml",
            "tpOptOpenXmins",
            "tpOptSaveModalXm",
            "tpOptApplyXminsFast",
            "optSyncLocalPlayerXmins",
            "renderXminsModal",
        ):
            self.assertIn(sym, opt_js)

        html = vortex_web.web_html()
        self.assertIn("/optimize_tab.js?v=13", html)
        self.assertIn("/fix-bb-optimize.js?v=3", html)
        self.assertIn("/fix-bb-optimize.css?v=3", html)


if __name__ == "__main__":
    unittest.main()
