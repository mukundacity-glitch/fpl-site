import unittest

from decision_hybrid import (
    apply_policy_overlays, continuity_penalty, mip_backend, normalize_posture,
    predict_rival, rival_interaction,
)
from decision_optimizer import (
    Policy, bench_gk_expected_points, minutes_week_scenarios, week_appearance,
    week_sixty_prob, week_zero_prob,
)
from test_canonical_decision_integrity import pool


def gk_week(xpts, mins, appear, sixty, dist=None, gw=17):
    row = {"gw": gw, "coverage": "complete", "xpts": xpts, "xmins": mins,
           "fixtures": [{"xmins": mins, "appearance_probability": appear, "sixty_probability": sixty}]}
    if dist is not None:
        row["minutes_distribution"] = dist
    return row


class KeeperBudgetTests(unittest.TestCase):
    def test_bench_gk_ev_uses_starter_zero_minutes_and_collapses_when_nailed(self):
        self.assertAlmostEqual(bench_gk_expected_points(0.04, 0.92, 3.5), 0.04 * 3.5 * ((1 - 0.92) / 0.15))
        self.assertLess(bench_gk_expected_points(0.03, 0.93, 4.0), 0.08)
        week = gk_week(5.2, 90, 0.97, 0.93, {"0": 0.03})
        self.assertEqual(week_zero_prob(week), 0.03)
        self.assertGreater(week_sixty_prob(week), 0.85)
        bins = {"minutes_bins": {"0": 0.04, "1-59": 0.06, "60-89": 0.10, "90": 0.80},
                "xmins": 82, "xpts": 5.0, "fixtures": []}
        self.assertAlmostEqual(week_zero_prob(bins), 0.04)
        self.assertAlmostEqual(week_appearance(bins), 0.96)
        self.assertAlmostEqual(week_sixty_prob(bins), 0.90)
        older = {"xmins": 80, "fixtures": [{"appearance_probability": 0.91, "sixty_probability": 0.77, "xmins": 80}]}
        self.assertAlmostEqual(week_appearance(older), 0.91)
        self.assertAlmostEqual(week_sixty_prob(older), 0.77)
        draws, status = minutes_week_scenarios(
            [{"id": 1, "weeks": [dict(bins, gw=17)]}], 0, samples=24)
        self.assertEqual(status, "minutes_derived_scenarios")
        self.assertTrue(all(draw[1][0] in (0, 30, 75, 90) for draw in draws))

    def test_nailed_raya_does_not_upgrade_cheap_bench_keeper(self):
        items, mk = pool()
        # Premium nailed starter, £4.0m bench GK, £4.5m+ rotating alternative.
        items[0] = dict(items[0], name="Raya", price_tenths=55, weeks=[gk_week(5.4, 90, 0.97, 0.93, {"0": 0.03}, 17),
                                                                      gk_week(5.1, 90, 0.97, 0.92, {"0": 0.03}, 18)])
        items[1] = dict(items[1], name="Bentley", price_tenths=40, weeks=[gk_week(1.1, 10, 0.12, 0.04, {"0": 0.88}, 17),
                                                                        gk_week(1.0, 10, 0.12, 0.04, {"0": 0.88}, 18)])
        tzolakis = mk(16, 1, 3.8, 70, 50)
        tzolakis["name"] = "Tzolakis"
        tzolakis["weeks"] = [gk_week(3.8, 70, 0.78, 0.62, {"0": 0.22}, 17),
                             gk_week(3.6, 68, 0.76, 0.60, {"0": 0.24}, 18)]
        engine = Policy(items + [tzolakis], 2, width=4)
        ids = tuple(p["id"] for p in items)
        prices = {p["id"]: p["price_tenths"] for p in items}
        self.assertFalse(engine._bench_gk_budget_passes(ids, 0, ((2, 16),)))
        result = engine.search(ids, 5, 1, prices)
        first = result["recommended"]["moves"][0]["moves"]
        self.assertFalse(any(m["out_id"] == 2 and m["in_id"] == 16 for m in first))
        flag = engine.bench_gk_move_flag(ids, 0, 2, 16)
        self.assertIsNotNone(flag)
        self.assertIn("bench_gk_ev", flag)
        self.assertLess(flag["bench_gk_ev"], 0.2)


class HybridAndRivalTests(unittest.TestCase):
    def setUp(self):
        self.players, self.mk = pool()
        self.ids = tuple(p["id"] for p in self.players)
        self.prices = {p["id"]: p["price_tenths"] for p in self.players}
        self.engine = Policy(self.players, 2, width=3)

    def test_mip_backend_is_optional_and_python_fallback_works(self):
        backend = mip_backend()
        self.assertTrue(backend in (None, "scipy.optimize.milp", "highspy"))
        result = self.engine.search(self.ids, 0, 1, self.prices)
        from decision_hybrid import apply_policy_overlays
        out = apply_policy_overlays(result, self.engine, self.ids)
        self.assertIn(out["decision"]["mip"]["backend"], ("pure-python-enumeration", "scipy.optimize.milp", "highspy"))
        self.assertEqual(len(out["decision"]["top_plans"]) >= 1, True)

    def test_continuity_penalises_reversing_prior_buy(self):
        previous = {"moves": [{"moves": [{"out_id": 13, "in_id": 16}]}]}
        plan = {"moves": [{"moves": [{"out_id": 16, "in_id": 13}]}]}
        penalty, reversed_ids = continuity_penalty(plan, previous)
        self.assertGreaterEqual(penalty, 2.0)
        self.assertIn(16, reversed_ids)
        waived, _ = continuity_penalty(plan, previous, news={16: {"injury": True}})
        self.assertEqual(waived, 0.0)

    def test_leading_and_chasing_change_rival_weights(self):
        self.assertEqual(normalize_posture("Leading"), "protective")
        self.assertEqual(normalize_posture("safe"), "protective")
        self.assertEqual(normalize_posture("Chasing"), "aggressive")
        pool_by_id = {p["id"]: dict(p, selected_by_percent=20 if p["id"] < 8 else 4) for p in self.players}
        rival = {"id": 9, "name": "Leader", "squad": list(self.ids), "ft": 1, "bank": 0,
                 "points": 100, "tendencies": {"template": 0.8, "hit_frequency": 0.1}}
        pred = predict_rival(rival, pool_by_id, "protective")
        self.assertEqual(pred["status"], "predicted")
        self.assertTrue(pred["captain_distribution"])
        leading = rival_interaction(self.ids, 13, [pred], pool_by_id)
        chasing_plan = list(self.ids)
        chasing_plan[12] = 13  # still legal ids for overlap math only
        chasing = rival_interaction(self.ids, 8, [pred], pool_by_id)
        self.assertEqual(leading["status"], "rivals_loaded")
        self.assertIn("expected_swing_vs_leader", leading)
        self.assertIn("probability_gain_on_leader", chasing)
        result = self.engine.search(self.ids, 0, 1, self.prices)
        import copy
        lead = apply_policy_overlays(copy.deepcopy(result), self.engine, self.ids, posture="protective",
                                     rivals=[rival], user_points=90)
        chase = apply_policy_overlays(copy.deepcopy(result), self.engine, self.ids, posture="aggressive",
                                      rivals=[rival], user_points=140)
        self.assertEqual(lead["decision"]["rank_posture"], "protective")
        self.assertEqual(chase["decision"]["rank_posture"], "aggressive")
        self.assertEqual(lead["decision"]["rival_model"]["status"], "rivals_loaded")
        fallback = apply_policy_overlays(dict(result), self.engine, self.ids, posture="balanced", rivals=[])
        self.assertEqual(fallback["decision"]["rival_model"]["status"], "rank_tier_eo_fallback")
        self.assertNotEqual(lead["decision"]["top_plans"][0]["score"], None)


if __name__ == "__main__":
    unittest.main()
