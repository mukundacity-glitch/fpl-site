import unittest
from math import isfinite

from decision_optimizer import (
    Policy, expected_autosub_points, minutes_week_scenarios, score_squad,
    select_counted_lineup, selling_price, week_appearance,
)
from vortex_math_site import decision_ready, coherent_minute_events
import FPL_VORTEX_9_1_0 as app
from test_canonical_decision_integrity import pool


def week(gw, xpts, xmins, appear=None, fixtures=None):
    row = {"gw": gw, "coverage": "complete" if xmins or xpts else "blank",
           "xpts": xpts, "xmins": xmins, "fixtures": fixtures or []}
    if appear is not None and not fixtures:
        row["fixtures"] = [{
            "xmins": xmins, "appearance_probability": appear,
            "sixty_probability": min(appear, 0.7 if xmins >= 60 else appear * 0.6),
        }]
    return row


class AutosubAndChipTests(unittest.TestCase):
    def setUp(self):
        self.players, self.mk = pool()
        self.ids = tuple(p["id"] for p in self.players)

    def test_full_minutes_have_zero_autosub_and_match_xi_plus_captain(self):
        for p in self.players:
            for w in p["weeks"]:
                w["xmins"] = 90
        result = score_squad(self.players, 0)
        self.assertEqual(result["autosub_ev"], 0)
        self.assertAlmostEqual(result["score"], result["base_xi"] + result["captain_bonus"])

    def test_doubtful_starter_creates_positive_autosub_ev(self):
        players = [dict(p, weeks=[dict(w) for w in p["weeks"]]) for p in self.players]
        starter = max((p for p in players if p["element_type"] == 4), key=lambda p: p["weeks"][0]["xpts"])
        starter["weeks"][0]["xmins"] = 20
        starter["weeks"][0]["fixtures"] = [{
            "xmins": 20, "appearance_probability": 0.25, "sixty_probability": 0.1,
        }]
        result = score_squad(players, 0)
        self.assertGreater(result["autosub_ev"], 0)
        bb = score_squad(players, 0, chip="BB")
        self.assertEqual(bb["autosub_ev"], 0)
        self.assertAlmostEqual(bb["score"] - result["score"], result["bench_points"] - result["autosub_ev"], places=6)

    def test_bench_boost_gain_is_net_of_expected_autosubs(self):
        appear = {p["id"]: 1.0 for p in self.players}
        pts = {p["id"]: p["weeks"][0]["xpts"] for p in self.players}
        mins = {p["id"]: 90 for p in self.players}
        pos = {p["id"]: p["element_type"] for p in self.players}
        lineup = select_counted_lineup(self.ids, pos, pts, mins, appear=appear)
        self.assertEqual(expected_autosub_points(lineup["starters"], lineup["bench"], pos, pts, appear), 0)

    def test_week_appearance_uses_fixture_probability_then_minutes(self):
        self.assertEqual(week_appearance({"xmins": 90, "fixtures": []}), 1.0)
        self.assertAlmostEqual(week_appearance({
            "xmins": 45, "fixtures": [{"appearance_probability": 0.4, "xmins": 45, "sixty_probability": 0.2}]
        }), 0.4)

    def test_minutes_scenarios_are_deterministic_and_paired(self):
        a, status = minutes_week_scenarios(self.players, 0, samples=16)
        b, _ = minutes_week_scenarios(self.players, 0, samples=16)
        self.assertEqual(a, b)
        self.assertEqual(status, "minutes_derived_scenarios")
        self.assertEqual(len(a), 16)
        self.assertTrue(all(set(draw) == set(self.ids) for draw in a))


class SearchAndPriceTests(unittest.TestCase):
    def setUp(self):
        self.players, self.mk = pool()
        self.ids = tuple(p["id"] for p in self.players)
        self.prices = {p["id"]: p["price_tenths"] for p in self.players}

    def test_search_emits_real_scenario_risk_fields(self):
        engine = Policy(self.players, 2, width=3)
        result = engine.search(self.ids, 0, 1, self.prices)
        decision = result["decision"]
        self.assertIsNotNone(decision["probability_beats_roll"])
        self.assertIsNotNone(decision["interval80"])
        self.assertEqual(len(decision["interval80"]), 2)
        self.assertIn(decision["risk_data_status"], ("minutes_derived_scenarios", "fpl_data_joint_scenarios"))
        self.assertTrue(isfinite(decision["rank_eo_delta"]))

    def test_half_rise_selling_price_blocks_market_value_spend(self):
        self.assertEqual(selling_price(75, 78), 76)
        sale, status, unknown = app.resolve_squad_sale_prices(
            {p["id"]: dict(p, purchase_price_tenths=75, price_tenths=78) for p in self.players},
            list(self.ids), {}, {i: 75 for i in self.ids}, False)
        self.assertEqual(sale[self.ids[0]], 76)
        self.assertEqual(unknown, [])
        self.assertIn(status, ("verified_input", "partial_verified"))

    def test_unknown_selling_price_is_flagged_not_silently_verified(self):
        sale, status, unknown = app.resolve_squad_sale_prices(
            {p["id"]: p for p in self.players}, list(self.ids), {}, {}, False)
        self.assertEqual(status, "selling_price_unverified")
        self.assertEqual(len(unknown), 15)

    def test_shortlist_keeps_mid_price_and_downgrades_idle_keepers(self):
        items, mk = pool()
        idle = mk(80, 1, 9, 5, 40)
        starter = mk(81, 1, 4, 90, 45)
        mid = mk(82, 3, 5, 80, 70)
        extra = [mk(100 + i, 3, 8, 90, 100) for i in range(8)]
        kept = app.shortlist(items + [idle, starter, mid] + extra, [0, 1], per_pos=6)
        ids = {p["id"] for p in kept}
        self.assertIn(82, ids)
        gk = [p for p in kept if p["element_type"] == 1]
        self.assertTrue(any(p["id"] == 81 for p in gk) or starter["id"] in ids)

    def test_chip_lab_reports_joint_transfer_chip_gains(self):
        used = {"BB": [], "TC": [], "FH": [], "WC": []}
        prices = {p["id"]: p["price_tenths"] for p in self.players}
        out = app.chip_lab(self.players, list(self.ids), 0, horizon=2, used=used, ft_start=1, sale_prices=prices)
        self.assertNotIn("error", out)
        self.assertTrue(out["bb"])
        self.assertTrue(all(row.get("joint") for row in out["bb"] + out["tc"]))
        self.assertEqual(out["chip_pools"]["first"], [1, 19])
        self.assertEqual(out["chip_pools"]["second"], [20, 38])


class IntegrityTests(unittest.TestCase):
    def test_incoherent_minutes_block_decision_ready(self):
        bad = {"weeks": [{"coverage": "complete", "xpts": 4, "xmins": 90, "fixtures": [
            {"xmins": 90, "appearance_probability": 0.995, "sixty_probability": 0.995}
        ]}]}
        good = {"weeks": [{"coverage": "complete", "xpts": 4, "xmins": 45, "fixtures": [
            {"xmins": 45, "appearance_probability": 0.75, "sixty_probability": 0.5}
        ]}]}
        self.assertFalse(coherent_minute_events(bad["weeks"][0]["fixtures"][0]))
        self.assertFalse(decision_ready(bad, [0]))
        self.assertTrue(decision_ready(good, [0]))
        self.assertTrue(decision_ready({"weeks": [{"coverage": "blank", "xpts": 0, "xmins": 0, "fixtures": []}]}, [0]))

    def test_price_pressure_uses_official_percent_when_present(self):
        official = app.price_pressure({"transfers_in_event": 10, "transfers_out_event": 2,
                                       "price_change_percent": 80, "cost_change_event": 0})
        self.assertTrue(official["calibrated"])
        self.assertEqual(official["label"], "RISE WATCH")
        missing = app.price_pressure({"transfers_in_event": 10, "transfers_out_event": 2, "cost_change_event": 0})
        self.assertTrue(missing["calibrated"])
        self.assertEqual(missing["label"], "STABLE")
        self.assertEqual(missing["source"], "Official FPL cost_change_event")
        flow = app.price_pressure({"transfers_in_event": 10, "transfers_out_event": 2})
        self.assertFalse(flow["calibrated"])
        self.assertEqual(flow["label"], "RISE WATCH")
        self.assertEqual(flow["source"], "Official FPL transfers_in_event/transfers_out_event")
        signal = app.price_pressure({"transfers_in_event": 10, "transfers_out_event": 2,
                                     "price_change_percent": -80, "price_change_signal": "RISE",
                                     "cost_change_event": 0})
        self.assertEqual(signal["label"], "FALL WATCH")
        self.assertEqual(signal["source"], "Official FPL price_change_percent")
        live = app.price_pressure({"transfers_in_event": 40, "transfers_out_event": 3,
                                   "cost_change_event": 1, "now_cost": 76})
        self.assertEqual(live["in"], 40)
        self.assertEqual(live["out"], 3)
        self.assertEqual(live["cost_change_event"], 0.1)
        self.assertEqual(live["label"], "RISE")

    def test_fallback_player_db_does_not_invent_forecasts(self):
        self.assertIn("FPL Data forecasts unavailable", app.HTML)
        self.assertNotIn("base=Math.max(1.5,+p.ep_next", app.HTML)

    def test_light_mode_has_no_invert_filter(self):
        self.assertNotIn("filter:invert(1) hue-rotate(180deg)", app.HTML)
        from vortex_web import web_html
        hosted = web_html()
        self.assertNotIn("hue-rotate(180deg) invert(1)", hosted)
        self.assertNotIn("VORTEX xPts v5", hosted)
        self.assertNotIn("portable v5", hosted)
        from pathlib import Path
        css = Path("ui_upgrade/design-system.css").read_text(encoding="utf-8")
        self.assertNotIn("background-clip: text", css)
        self.assertIn("--ds-bg: #091723", css)
        self.assertIn('html[data-theme="light"]', css)


if __name__ == "__main__":
    unittest.main()
