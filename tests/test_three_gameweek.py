import unittest
from FPL_VORTEX_9_1_0 import three_gameweek_board, _planner_player_view


class ThreeGameweekTests(unittest.TestCase):
    def test_labels_existing_moves_without_new_scores(self):
        baseline = {"weeks": [
            {"gw": 20, "score_net": 40, "hits": 0, "transfers": [], "ft_before": 1},
            {"gw": 21, "score_net": 30, "hits": 0, "transfers": [], "ft_before": 2},
            {"gw": 22, "score_net": 20, "hits": 0, "transfers": [], "ft_before": 2},
            {"gw": 23, "score_net": 10, "hits": 0, "transfers": [], "ft_before": 2},
        ]}
        path = {"weeks": [
            {"gw": 20, "score_net": 40, "hits": 0, "transfers": [], "ft_before": 1},
            {"gw": 21, "score_net": 36, "hits": 0, "transfers": [{"out": "A", "in": "B"}], "ft_before": 2},
            {"gw": 22, "score_net": 18, "hits": 1, "transfers": [{"out": "C", "in": "D"}], "ft_before": 1},
            {"gw": 23, "score_net": 99, "hits": 0, "transfers": [], "ft_before": 1},
        ]}
        rows = three_gameweek_board(path, baseline)
        self.assertEqual([r["gw"] for r in rows], [20, 21, 22])
        self.assertEqual([r["action"] for r in rows], ["ROLL", "TRANSFER", "HIT"])
        self.assertEqual(rows[0]["delta_vs_hold"], 0)
        self.assertEqual(rows[1]["delta_vs_hold"], 6)
        self.assertEqual(rows[2]["hit_cost"], 4)
        self.assertEqual(rows[2]["score_net"], 18)
        self.assertIsNone(three_gameweek_board({"weeks": [{"gw": 1}]})[0]["delta_vs_hold"])

    def test_official_season_totals_pass_through_without_replacing_xpts(self):
        view = _planner_player_view({
            "id": 7, "name": "Tester", "expected_goals": "4.20", "expected_assists": "1.10",
            "expected_goal_involvements": "5.30", "defensive_contribution": "12",
            "status": "d", "news": "Knock", "transfers_in_event": 50,
            "weeks": [{"gw": 20, "xpts": 6.5, "fixtures": []}],
        })
        self.assertEqual(view["expected_goals"], "4.20")
        self.assertEqual(view["defensive_contribution"], "12")
        self.assertEqual(view["weeks"][0]["xpts"], 6.5)
        self.assertNotEqual(view["weeks"][0]["xpts"], 4.2)


if __name__ == "__main__":
    unittest.main()
