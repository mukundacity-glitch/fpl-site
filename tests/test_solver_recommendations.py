"""Phase 7 structured recommendation projection tests."""
import unittest

from decision_optimizer import Policy
from solver_recommendations import build_solver_recommendations, build_path_week_rankings
from test_canonical_decision_integrity import pool


class SolverRecommendationTests(unittest.TestCase):
    def setUp(self):
        players, make_player = pool()
        players.append(make_player(16, 4, 12, 90, 50))
        self.players = players
        self.ids = tuple(p["id"] for p in players[:15])
        self.sale_prices = {p["id"]: p["price_tenths"] for p in players[:15]}
        self.engine = Policy(players, 2, width=4, max_hits=1)

    def build(self, used=None, unknown=()):
        result = self.engine.search(self.ids, 0, 1, self.sale_prices, used=used)
        return build_solver_recommendations(
            self.engine, result, self.ids, 0, 1, self.sale_prices,
            used, unknown_sale_ids=unknown,
        )

    def test_buy_and_sell_rankings_are_legal_affordable_and_ordered(self):
        out = self.build()
        buys = out["buy_rankings"]
        sells = out["sell_rankings"]
        self.assertTrue(buys)
        self.assertTrue(sells)
        grouped = {}
        for row in buys:
            self.assertIn(row["sell_id"], self.ids)
            self.assertNotIn(row["buy_id"], self.ids)
            self.assertEqual(
                self.engine.pos[row["sell_id"]],
                self.engine.pos[row["buy_id"]],
            )
            self.assertGreaterEqual(row["bank_after_tenths"], 0)
            self.assertGreaterEqual(row["free_transfers_after"], 0)
            grouped.setdefault(row["sell_id"], []).append(row)
        for rows in grouped.values():
            gains = [r["discounted_counted_xpts_gain"] for r in rows]
            self.assertEqual(gains, sorted(gains, reverse=True))
        ranks = [r["rank"] for r in sells]
        self.assertEqual(ranks, list(range(1, len(sells) + 1)))

    def test_path_week_rankings_use_selected_squad_bank_ft_and_horizon_offset(self):
        week = {
            "wi": 1,
            "gw": 18,
            "bank": 2,
            "ft_before": 1,
            "all_players": [
                {"id": p["id"], "selling_price_tenths": p["price_tenths"]}
                for p in self.players[:15]
            ],
        }
        out = build_path_week_rankings(self.engine, week)
        squad = tuple(sorted(self.ids))
        self.assertEqual(out["week_offset"], 1)
        self.assertEqual(out["gameweek"], 18)
        self.assertEqual(out["squad_ids"], list(squad))
        self.assertEqual(out["bank_tenths"], 2)
        self.assertEqual(out["free_transfers_before"], 1)
        self.assertTrue(out["buy_rankings"])
        for row in out["buy_rankings"]:
            self.assertIn(row["sell_id"], squad)
            self.assertNotIn(row["buy_id"], squad)
            self.assertEqual(
                row["first_week_net_xpts_delta"],
                round(
                    self.engine._score(
                        tuple(sorted(
                            row["buy_id"] if pid == row["sell_id"] else pid
                            for pid in squad
                        )),
                        1,
                        "",
                    ) - self.engine._score(squad, 1, ""),
                    3,
                ),
            )

    def test_path_week_ft_subtracts_transfers_already_in_selected_route(self):
        sold_id = next(i for i in self.ids if self.engine.pos[i] == 4)
        bought = self.players[-1]
        route_ids = (set(self.ids) - {sold_id}) | {bought["id"]}
        week = {
            "wi": 1,
            "gw": 18,
            "bank": 100,
            "ft_before": 1,
            "active_chip": None,
            "transfers": [{"out_id": sold_id, "in_id": bought["id"]}],
            "all_players": [
                {"id": p["id"], "selling_price_tenths": p["price_tenths"]}
                for p in self.players
                if p["id"] in route_ids
            ],
        }
        out = build_path_week_rankings(self.engine, week)
        self.assertEqual(out["free_transfers_before"], 1)
        self.assertEqual(out["path_transfers_already_counted"], 1)
        self.assertEqual(out["free_transfers_available_for_candidate"], 0)
        self.assertTrue(out["buy_rankings"])
        self.assertTrue(all(row["hits"] == 1 for row in out["buy_rankings"]))
        self.assertTrue(all(row["hit_cost_points"] == 4 for row in out["buy_rankings"]))

    def test_unknown_sale_prices_are_excluded_from_sell_candidates(self):
        out = self.build(unknown={13})
        self.assertNotIn(13, {r["sell_id"] for r in out["buy_rankings"]})
        self.assertNotIn(13, {r["sell_id"] for r in out["sell_rankings"]})
        codes = {r["code"] for r in out["explanation"]["factors"]}
        self.assertIn("UNKNOWN_SELLING_PRICES", codes)

    def test_captaincy_is_legal_and_expert_comparison_is_not_fabricated(self):
        result = self.engine.search(self.ids, 0, 1, self.sale_prices, used=None)
        out = build_solver_recommendations(
            self.engine, result, self.ids, 0, 1, self.sale_prices, None,
        )
        cap = out["captaincy"]
        selected_ids = set(result["recommended"]["moves"][0]["squad_ids"])
        self.assertIn(cap["captain"]["id"], selected_ids)
        self.assertIn(cap["vice_captain"]["id"], selected_ids)
        self.assertNotEqual(cap["captain"]["id"], cap["vice_captain"]["id"])
        self.assertEqual(out["expert_comparison"]["status"], "unavailable")
        self.assertIsNone(out["expert_comparison"]["source"])
        self.assertIn("not expert-pick consensus", out["rival_comparison"]["note"])

    def test_captaincy_matches_the_displayed_planner_route(self):
        result = self.engine.search(self.ids, 0, 1, self.sale_prices, used=None)
        displayed_week = {
            "gw": 17,
            "captain_id": 13,
            "vice_id": 8,
            "active_chip": None,
        }
        out = build_solver_recommendations(
            self.engine, result, self.ids, 0, 1, self.sale_prices,
            None, displayed_week=displayed_week,
        )
        self.assertEqual(out["captaincy"]["gameweek"], 17)
        self.assertEqual(out["captaincy"]["captain"]["id"], 13)
        self.assertEqual(out["captaincy"]["vice_captain"]["id"], 8)

    def test_missing_chip_history_withholds_chip_recommendations(self):
        out = self.build(used=None)
        self.assertEqual(out["chip_plan"]["availability"], "unknown")
        self.assertEqual(out["chip_plan"]["history_status"], "history_missing")
        self.assertEqual(out["chip_plan"]["events"], [])
        codes = {r["code"] for r in out["explanation"]["factors"]}
        self.assertIn("CHIP_HISTORY_MISSING", codes)

    def test_supplied_chip_history_is_explicitly_labelled(self):
        history = {"BB": [], "TC": [], "FH": [], "WC": []}
        out = self.build(used=history)
        self.assertEqual(out["chip_plan"]["availability"], "known_from_supplied_history")
        self.assertEqual(out["chip_plan"]["history_status"], "provided_history")
        self.assertEqual(out["chip_plan"]["expiry_gameweeks"], {
            "first_pool": 19, "second_pool": 38,
        })

    def test_action_explanation_keeps_shadow_validation_and_roll_comparator(self):
        out = self.build()
        summary = out["action_summary"]
        self.assertIn(summary["action"], {"ROLL", "TRANSFER", "HIT", "CHIP"})
        self.assertIn("net_ev_vs_optimized_roll", summary)
        self.assertEqual(
            out["explanation"]["validation_status"],
            "not_set",
        )
        self.assertFalse(out["scope"]["global_optimum_claimed"])
        self.assertFalse(out["scope"]["forecast_or_scoring_model_changed"])


if __name__ == "__main__":
    unittest.main()
