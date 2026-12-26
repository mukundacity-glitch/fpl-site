"""Never-block stale FPL Data fallback and live official FPL API overlay."""
from datetime import datetime, timedelta, timezone
from math import isclose
import os
import unittest
from unittest.mock import patch

from vortex_math_bridge import overlay_live_availability, stale_diagnostic
from vortex_math_site import coherent_minute_events, decision_pool, project_window
import FPL_VORTEX_9_1_0 as app


def week_row(**extra):
    row = {
        "coverage": "complete", "xpts": 6.0, "xmins": 70.0,
        "expected_goals": 0.3, "expected_assists": 0.2,
        "p_min_0": 0.08, "p_min_1_59": 0.12, "p_min_60_89": 0.20, "p_min_90": 0.60,
        "appearance_probability": 0.92, "sixty_probability": 0.80,
        "fixtures": [{
            "fixture_id": 9, "xpts": 6.0, "xmins": 70.0,
            "expected_goals": 0.3, "expected_assists": 0.2,
            "appearance_probability": 0.92, "sixty_probability": 0.80,
            "appearance_points": 1.8, "goal_points": 1.5, "assist_points": 0.6,
            "clean_sheet_points": 0.4, "save_points": 0.0, "bonus_points": 0.3,
            "defcon_points": 0.2, "discipline_points": -0.1,
            "clean_sheet_probability": 0.3, "minutes_confidence": "high",
            "adjustments_in_xpts": True,
            "p_min_0": 0.08, "p_min_1_59": 0.12, "p_min_60_89": 0.20, "p_min_90": 0.60,
        }],
        "scenarios": [{"minutes": 90, "points": 6.0, "weight": 1.0}],
    }
    row.update(extra)
    return row


class LiveOverlayTests(unittest.TestCase):
    def test_ruled_out_player_is_zeroed_and_bins_sum_to_one(self):
        out = overlay_live_availability(week_row(), {"status": "i", "chance_of_playing_next_round": 0})
        self.assertEqual((out["xpts"], out["xmins"]), (0, 0))
        self.assertEqual(out["p_min_0"], 1.0)
        self.assertAlmostEqual(out["p_min_0"] + out["p_min_1_59"] + out["p_min_60_89"] + out["p_min_90"], 1.0)
        self.assertEqual(out["scenarios"][0]["minutes"], 0)
        self.assertEqual(out["live_availability_overlay"], "ruled_out")
        self.assertTrue(coherent_minute_events({
            "xmins": out["fixtures"][0]["xmins"],
            "appearance_probability": out["fixtures"][0]["appearance_probability"],
            "sixty_probability": out["fixtures"][0]["sixty_probability"],
        }))

    def test_doubtful_chance_scales_minutes_bins_and_xpts(self):
        snap = week_row()
        out = overlay_live_availability(snap, {"status": "d", "chance_of_playing_next_round": 50})
        self.assertEqual(out["live_availability_overlay"], "scaled")
        self.assertLess(out["xmins"], snap["xmins"])
        self.assertLess(out["xpts"], snap["xpts"])
        self.assertAlmostEqual(out["p_min_0"], 0.50)
        self.assertAlmostEqual(out["p_min_0"] + out["p_min_1_59"] + out["p_min_60_89"] + out["p_min_90"], 1.0)
        self.assertAlmostEqual(1.0 - out["p_min_0"], 0.50)
        self.assertTrue(coherent_minute_events({
            "xmins": out["fixtures"][0]["xmins"],
            "appearance_probability": out["fixtures"][0]["appearance_probability"],
            "sixty_probability": out["fixtures"][0]["sixty_probability"],
        }))

    def test_live_chance_does_not_raise_snapshot_availability(self):
        snap = week_row(p_min_0=0.60, p_min_1_59=0.20, p_min_60_89=0.10, p_min_90=0.10,
                        appearance_probability=0.40, xmins=30, xpts=2.0)
        out = overlay_live_availability(snap, {"status": "d", "chance_of_playing_next_round": 75})
        self.assertEqual(out["xpts"], snap["xpts"])
        self.assertNotEqual(out.get("live_availability_overlay"), "scaled")

    def test_project_window_applies_live_overlay_without_changing_later_weeks(self):
        class Edition:
            source_ref = "c" * 40
            calculated_at = "2026-12-25T00:00:00Z"
            stale_diagnostic = stale_diagnostic("c" * 40, age_hours=24)
            scenarios = None
            published_rows = {}
            def project(self, player_id, gw, minutes_override=None):
                return week_row()
            def team_rows(self, team_id, gw):
                return [{"fixture_id": 9, "home": True, "opponent_id": 2, "overall_fdr": 3,
                         "attack_fdr": 3, "defence_fdr": 3, "projected_goals": 1.2,
                         "clean_sheet_probability": 0.3,
                         "odds": {"home_win_probability": 0.4, "draw_probability": 0.3,
                                  "away_win_probability": 0.3}}]
        teams = {1: {"short_name": "AAA"}, 2: {"short_name": "BBB"}}
        injured = project_window(Edition(), 1, 1, 17, 2, teams,
                                 live_player={"status": "s", "chance_of_playing_next_round": 0})
        self.assertEqual(injured["weeks"][0]["xpts"], 0)
        self.assertEqual(injured["weeks"][0]["p_min_0"], 1.0)
        self.assertEqual(injured["weeks"][1]["xpts"], 6.0)
        self.assertEqual(injured["diagnostics"][0]["code"], "STALE_EDITION")
        self.assertFalse(injured["diagnostics"][0]["blocking"])

    def test_price_and_selling_use_live_now_cost(self):
        sale = app.resolve_squad_sale_prices(
            {1: {"price_tenths": 81, "purchase_price_tenths": 75}},
            [1], {}, {1: 75}, False)
        self.assertEqual(sale[0][1], 78)


class StaleDiagnosticTests(unittest.TestCase):
    def test_stale_diagnostic_is_non_blocking_and_reports_age(self):
        note = stale_diagnostic("a" * 40, age_hours=24.2)
        self.assertEqual(note["code"], "STALE_EDITION")
        self.assertFalse(note["blocking"])
        self.assertEqual(note["age_hours"], 24.2)
        self.assertIn("24.2 hours", note["reason"])

    def test_decision_pool_accepts_zeroed_injured_rows(self):
        player = {
            "id": 1,
            "weeks": [{
                "coverage": "complete", "xpts": 0, "xmins": 0, "fixtures": [{
                    "xmins": 0, "appearance_probability": 0.0, "sixty_probability": 0.0
                }],
            }],
        }
        self.assertEqual(decision_pool([player], [0])[0]["id"], 1)


@unittest.skipUnless(os.environ.get("VORTEX_CANDIDATE_FIXTURES"), "requires immutable live-edition fixture")
class StaleEditionSolveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_vortex_math_candidate as fixture
        fixture.CandidateTests.setUpClass()
        cls.fixture = fixture.CandidateTests

    def test_eight_and_twenty_four_hour_editions_still_project(self):
        from vortex_math_bridge import open_candidate
        for hours in (8, 13, 24):
            with self.subTest(hours=hours):
                aged = open_candidate(**{**self.fixture.inputs, "now": self.fixture.inputs["now"] + timedelta(hours=hours)})
                self.assertTrue(aged.stale)
                self.assertEqual(aged.stale_diagnostic["code"], "STALE_EDITION")
                self.assertGreaterEqual(aged.stale_diagnostic["age_hours"], hours - 0.01)
                gw = aged.gameweek
                row = aged.project(1, gw)
                self.assertEqual(row["coverage"], "complete")
                self.assertIsNotNone(row["xpts"])
                self.assertEqual(row["xpts"], self.fixture.edition.project(1, gw)["xpts"])

    def test_delayed_refresh_across_deadline_keeps_verified_forecasts(self):
        from vortex_math_bridge import open_candidate, open_team_edition
        events = self.fixture.inputs["bootstrap"]["events"]
        start = self.fixture.edition.bank.metadata["gameweek"]
        deadline = datetime.fromisoformat(next(e["deadline_time"] for e in events if e["id"] == start))
        now = deadline + timedelta(hours=5)
        delayed = open_candidate(**{**self.fixture.inputs, "now": now})
        self.assertTrue(delayed.stale)
        self.assertEqual(delayed.stale_diagnostic["code"], "STALE_EDITION")
        self.assertEqual(delayed.gameweek, start + 1)
        row = delayed.project(1, start + 1)
        self.assertEqual(row["coverage"], "complete")
        self.assertIsNotNone(row["xpts"])
        team_inputs = {k: v for k, v in self.fixture.inputs.items() if k not in ("archive", "archive_receipt", "now")}
        teams = open_team_edition(**team_inputs, now=now)
        self.assertTrue(teams.stale)
        self.assertEqual(teams.gameweek, start + 1)
        self.assertTrue(teams.team_rows(1, start + 1))

    def test_live_injury_overlay_blocks_recommendation_of_newly_injured_player(self):
        live = {"status": "i", "chance_of_playing_next_round": 0, "news": "Hamstring injury"}
        row = overlay_live_availability(self.fixture.edition.project(1, 16), live)
        self.assertEqual((row["xpts"], row["xmins"]), (0, 0))
        available = next(p for p in self.fixture.inputs["bootstrap"]["elements"]
                         if p.get("status") == "a" and p.get("chance_of_playing_next_round") in (None, 100))
        healthy = overlay_live_availability(self.fixture.edition.project(available["id"], 16), available)
        self.assertEqual(healthy["xpts"], self.fixture.edition.project(available["id"], 16)["xpts"])


class ColdWorkerRecoveryTests(unittest.TestCase):
    def test_reads_and_revalidates_known_good_edition_for_both_consumers(self):
        import vortex_math_bridge as bridge
        from types import SimpleNamespace

        now = datetime(2026, 12, 26, tzinfo=timezone.utc)
        bootstrap = {"events": [{"id": 17, "deadline_time": "2026-12-26T15:00:00Z"}], "elements": []}
        inputs = {"source_ref": bridge.GW17_RECOVERY_REF, "forecast": b"captured"}
        for kind, reader, opener, state_prefix in (
            ("team", bridge.current_team_edition, "open_team_edition", "LAST_GOOD_TEAM"),
            ("candidate", bridge.current_candidate, "open_candidate", "LAST_GOOD_CANDIDATE"),
        ):
            with self.subTest(kind=kind), \
                 patch.object(bridge, state_prefix, None), \
                 patch.object(bridge, state_prefix + "_INPUTS", None), \
                 patch.object(bridge, "load_last_good", return_value=None), \
                 patch.object(bridge, "fetch_inputs", side_effect=bridge.EditionUnavailable("failed current release")), \
                 patch.object(bridge, "fetch_inputs_at", return_value=inputs) as recovery, \
                 patch.object(bridge, opener, return_value=SimpleNamespace(source_ref=inputs["source_ref"])) as verify, \
                 patch.object(bridge, "persist_last_good") as persist, \
                 patch.object(bridge, "_attach_published"):
                edition = reader(bootstrap, [], now=now)
                recovery.assert_called_once_with(inputs["source_ref"], include_archive=kind == "candidate")
                verify.assert_called_once_with(**inputs, bootstrap=bootstrap, fixtures=[], now=now)
                persist.assert_called_once_with(kind, inputs)
                self.assertTrue(edition.stale)
                self.assertEqual(edition.stale_diagnostic["code"], "STALE_EDITION")

    def test_gw17_recovery_has_no_effect_on_a_later_cold_worker(self):
        import vortex_math_bridge as bridge

        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        bootstrap = {"events": [{"id": 18, "deadline_time": "2026-12-29T15:00:00Z"}]}
        with patch.object(bridge, "fetch_inputs_at") as recovery:
            self.assertEqual(list(bridge._recovery_inputs("team", None, bootstrap, now)), [])
            recovery.assert_not_called()


class CompactPlayerForecastTests(unittest.IsolatedAsyncioTestCase):
    async def test_insights_payload_preserves_values_and_omits_model_details(self):
        from unittest.mock import AsyncMock

        week = dict(gw=17, xpts=3.14, xmins=45.0, coverage="complete",
                    fixtures=[dict(opp_short="ARS", home=True, fdr=2.125, model_trace="extra")])
        rows = [dict(id=1, name="Fixture Player", weeks=[week], unrelated_stat=9)]
        with patch.object(app, "build_pool", AsyncMock(return_value=(rows, {}, {}, 17))):
            compact = await app.player_database(8, compact=True)
            full = await app.player_database(8)
        self.assertEqual(compact["players"], [
            dict(id=1, name="Fixture Player", weeks=[dict(
                gw=17, xpts=3.14, xmins=45.0, coverage="complete",
                fixtures=[dict(opp_short="ARS", home=True, fdr=2.125)])]),
        ])
        self.assertEqual(full["players"], rows)


if __name__ == "__main__":
    unittest.main()
