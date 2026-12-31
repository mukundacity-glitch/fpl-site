import unittest

import vortex_math_bridge as bridge
from vortex_math_site import project_window
from test_published_edition import edition_bytes, NOW, SHA
import vortex_agent


class Phase3XpCompletenessTests(unittest.TestCase):
    def _legacy_player(self, *, pos=2, mins=1080, xg=1.2, xa=0.6, defcon=135, yc=3, rc=0, gc=14, cs_prob=0.36):
        return {
            "id": 901,
            "name": "TestLegacy",
            "element_type": pos,
            "team_id": 1,
            "price_tenths": 55,
            "xmins": 88,
            "minutes": mins,
            "starts": max(1, mins // 90),
            "expected_goals": xg,
            "expected_assists": xa,
            "defensive_contribution": defcon,
            "yellow_cards": yc,
            "red_cards": rc,
            "goals_conceded": gc,
            "expected_goals_conceded": float(gc),
            "bonus": 6,
            "status": "a",
            "weeks": [{
                "gw": 18,
                "coverage": "complete",
                "xmins": 88,
                "xpts": 4.5,
                "fixtures": [{
                    "xpts": 4.5,
                    "xmins": 88,
                    "home": True,
                    "fdr": 3.0,
                    "cs_probability": cs_prob,
                    "adjustments_in_xpts": False,
                    "components": {
                        "goals": 0.4,
                        "assists": 0.2,
                        "bonus": 0.3,
                        "clean_sheet": 1.44 if pos in (1, 2) else 0.0,
                    },
                }],
            }],
        }

    def test_gc_penalty_defcon_and_cards_on_legacy_inputs(self):
        defender = self._legacy_player(pos=2, defcon=140, yc=4, rc=0, cs_prob=0.30)
        cal_def = vortex_agent.calibrate_player_week_ev(defender, 0)
        self.assertTrue(cal_def["calibrated"])
        comp = cal_def["ev_components"]
        self.assertGreater(comp["defcon"], 0.4)
        self.assertLess(comp["gc_deduction"], -0.2)
        self.assertLess(comp["discipline"], -0.2)

        mid = self._legacy_player(pos=3, defcon=0, yc=0, rc=0, cs_prob=0.30)
        cal_mid = vortex_agent.calibrate_player_week_ev(mid, 0)
        self.assertEqual(cal_mid["ev_components"]["gc_deduction"], 0.0)

        # Fallback GC penalty when cs_probability is missing
        gk_no_cs = self._legacy_player(pos=1, defcon=0, yc=0, rc=0, gc=18, cs_prob=0.0)
        cal_gk = vortex_agent.calibrate_player_week_ev(gk_no_cs, 0)
        self.assertLess(cal_gk["ev_components"]["gc_deduction"], -0.2)

    def test_eb_shrinkage_on_small_vs_large_sample(self):
        small_hot = self._legacy_player(pos=4, mins=90, xg=2.5, xa=1.0, defcon=0, yc=0)
        large_hot = self._legacy_player(pos=4, mins=1800, xg=2.5 * 20, xa=1.0 * 20, defcon=0, yc=0)
        cal_small = vortex_agent.calibrate_player_week_ev(small_hot, 0)
        cal_large = vortex_agent.calibrate_player_week_ev(large_hot, 0)
        self.assertLess(cal_small["ev_components"]["eb_weight"], 0.2)
        self.assertGreater(cal_large["ev_components"]["eb_weight"], 0.7)
        # Small sample hot streak is pulled far closer to positional prior than 1800-min sample
        self.assertLess(cal_small["xpts"], cal_large["xpts"])

    def test_no_double_count_for_reconciled_canonical_and_partial_fields(self):
        # Validate the real published-edition -> website projection -> decision
        # calibration boundary without a live API request or a vacuous empty sample.
        forecast, receipt, boot, fixtures, _ = edition_bytes()
        edition = bridge.open_candidate(forecast=forecast, forecast_receipt=receipt,
            source_ref=SHA, bootstrap=boot, fixtures=fixtures, now=NOW)
        teams = {t["id"]: t for t in boot["teams"]}
        window = project_window(edition, 1, 1, 17, 1, teams, live_player=boot["elements"][0])
        canonical = self._legacy_player(pos=1)
        canonical.update(window)
        self.assertEqual(canonical["weeks"][0]["xpts"], 4.2)
        self.assertTrue(canonical["weeks"][0]["fixtures"][0]["adjustments_in_xpts"])
        cal = vortex_agent.calibrate_pool([canonical], enabled=True)
        self.assertEqual(len(cal), 1)
        self.assertEqual(cal[0]["weeks"][0]["xpts"], canonical["weeks"][0]["xpts"])
        self.assertEqual(cal[0]["weeks"][0]["fixtures"], canonical["weeks"][0]["fixtures"])
        self.assertFalse(cal[0]["weeks"][0].get("ev_components"))

        # Legacy fixture with pre-supplied defcon_points must not double-add it
        partial = self._legacy_player(pos=2, defcon=140, yc=0, cs_prob=0.35)
        fx = partial["weeks"][0]["fixtures"][0]
        fx["defcon_points"] = 0.80
        res = vortex_agent.calibrate_player_week_ev(partial, 0)
        without_pre = self._legacy_player(pos=2, defcon=0, yc=0, cs_prob=0.35)
        res_clean = vortex_agent.calibrate_player_week_ev(without_pre, 0)
        self.assertAlmostEqual(res["xpts"] - res_clean["xpts"], 0.0, delta=0.05)

    def test_historical_gw15_to_gw17_mae_improves_without_leakage(self):
        report = vortex_agent.evaluate_historical_xp_models((15, 16, 17))
        self.assertEqual(report["gws"], [15, 16, 17])
        self.assertEqual(report["n_total"], 2048)
        self.assertLess(report["vortex_mae"], report["baseline_mae"])
        for row in report["per_gw"]:
            self.assertLess(row["vortex_mae"], row["baseline_mae"], row)
        self.assertEqual(set(report["by_position"].keys()), {"GK", "DEF", "MID", "FWD"})


if __name__ == "__main__":
    unittest.main()

