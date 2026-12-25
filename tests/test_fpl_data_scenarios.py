import unittest

from decision_optimizer import (
    minutes_week_scenarios, paired_delta, released_scenario_weights,
)
from vortex_math_bridge import load_scenarios, validate_scenarios
from vortex_math_site import project_window


def scenario_doc(weights=(0.7, 0.3)):
    scenarios = []
    for i, weight in enumerate(weights):
        scenarios.append({
            "scenario_id": i,
            "weight": weight,
            "matches": [{"fixture_id": 1, "home_goals": 1, "away_goals": 0, "home_cs": True, "away_cs": False}],
            "players": {
                "1": {"points": 8 if i == 0 else 2, "minutes": 90 if i == 0 else 0},
                "2": {"points": 2 if i == 0 else 6, "minutes": 90},
            },
        })
    return {
        "schema": "fpl_data_scenarios_v1",
        "start_gameweek": 17,
        "scenarios": scenarios,
        "quality": {"probability_sum": sum(weights)},
    }


class ScenarioBridgeTests(unittest.TestCase):
    def test_validate_preserves_exact_weights_and_rejects_bad_mass(self):
        doc = scenario_doc()
        self.assertIs(validate_scenarios(doc), doc)
        self.assertIsNone(validate_scenarios(scenario_doc((0.7, 0.2))))
        self.assertIsNone(validate_scenarios({"schema": "other", "scenarios": []}))
        self.assertIsNone(validate_scenarios({"schema": "fpl_data_scenarios_v1", "status": "unavailable", "scenarios": []}))

    def test_missing_scenarios_file_falls_back(self):
        def fetch(url, limit):
            raise OSError("missing")
        self.assertIsNone(load_scenarios("a" * 40, fetch))

    def test_present_file_is_loaded_from_the_same_commit(self):
        import json
        payload = json.dumps(scenario_doc()).encode()
        seen = []
        def fetch(url, limit):
            seen.append(url)
            return payload
        loaded = load_scenarios("b" * 40, fetch)
        self.assertEqual(loaded["scenarios"][0]["weight"], 0.7)
        self.assertIn("/" + "b" * 40 + "/exports/metrics_current/scenarios.json", seen[0])


class ScenarioScoringTests(unittest.TestCase):
    def _players(self):
        doc = scenario_doc()
        players = []
        for pid in (1, 2):
            players.append({
                "id": pid,
                "weeks": [{
                    "gw": 17, "xpts": 4, "xmins": 80,
                    "scenarios": [
                        {"minutes": row["players"][str(pid)]["minutes"],
                         "points": row["players"][str(pid)]["points"],
                         "weight": row["weight"]}
                        for row in doc["scenarios"]
                    ],
                }],
            })
        return players

    def test_joint_scenarios_keep_published_weights(self):
        players = self._players()
        draws, status = minutes_week_scenarios(players, 0)
        self.assertEqual(status, "fpl_data_joint_scenarios")
        self.assertEqual(len(draws), 2)
        self.assertEqual(released_scenario_weights(players, 0), [0.7, 0.3])
        self.assertEqual(draws[0][1], (90, 8.0))

    def test_missing_player_falls_back_to_condensed_distribution(self):
        players = self._players()
        players[1]["weeks"][0]["scenarios"] = None
        draws, status = minutes_week_scenarios(players, 0, samples=8)
        self.assertEqual(status, "minutes_derived_scenarios")
        self.assertEqual(len(draws), 8)
        self.assertIsNone(released_scenario_weights(players, 0))

    def test_weighted_plan_comparison_uses_published_probabilities(self):
        compared = paired_delta([16.0, 4.0], [4.0, 12.0], [0.7, 0.3])
        self.assertAlmostEqual(compared["net_ev"], 0.7 * 12 + 0.3 * -8)
        self.assertAlmostEqual(compared["probability_beats_roll"], 0.7)


class PublishedFieldOverlayTests(unittest.TestCase):
    def test_project_window_attaches_scenarios_and_bins_without_changing_xpts(self):
        class Edition:
            source_ref = "c" * 40
            calculated_at = "2026-12-25T00:00:00Z"
            scenarios = scenario_doc()
            published_rows = {(1, 17): {"p_min_0": 0.1, "p_min_1_59": 0.1, "p_min_60_89": 0.2, "p_min_90": 0.6,
                                        "congestion_factor": 0.9, "price_change_signal": "STABLE"}}
            def project(self, player_id, gw, minutes_override=None):
                return {"coverage": "complete", "xpts": 5.5, "xmins": 80, "expected_goals": 0.2, "expected_assists": 0.1,
                        "fixtures": [{"fixture_id": 9, "appearance_probability": 0.9, "sixty_probability": 0.8,
                                      "clean_sheet_probability": 0.3,
                                      "xmins": 80, "appearance_points": 2, "goal_points": 1, "assist_points": 1,
                                      "clean_sheet_points": 0, "save_points": 0, "bonus_points": 0, "defcon_points": 0,
                                      "discipline_points": 0, "adjustments_in_xpts": True, "minutes_confidence": "high"}],
                        "diagnostics": []}
            def team_rows(self, team_id, gw):
                return [{"fixture_id": 9, "home": True, "opponent_id": 2, "overall_fdr": 3, "attack_fdr": 3, "defence_fdr": 3,
                         "projected_goals": 1.2, "clean_sheet_probability": 0.3,
                         "odds": {"home_win_probability": 0.4, "draw_probability": 0.3, "away_win_probability": 0.3}}]
        teams = {1: {"short_name": "AAA"}, 2: {"short_name": "BBB"}}
        out = project_window(Edition(), 1, 1, 17, 1, teams)
        week = out["weeks"][0]
        self.assertEqual(week["xpts"], 5.5)
        self.assertEqual(week["p_min_90"], 0.6)
        self.assertEqual(week["price_change_signal"], "STABLE")
        self.assertEqual(week["scenarios"][0]["weight"], 0.7)
        self.assertTrue(week["joint_minute_risk_available"])


if __name__ == "__main__":
    unittest.main()
