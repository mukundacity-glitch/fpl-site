"""TASK GG2 Phase 1 tests: Free transfers (B1, B2, B3) & 2026/27 rules."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import FPL_VORTEX_9_1_0 as app
import team_state


def _make_history(rows, chips=None):
    return {"current": rows, "chips": chips or []}


class Phase1FreeTransferTests(unittest.TestCase):
    def test_case1_roll(self):
        # GW1: started, GW2: 0 transfers -> 2, GW3: 0 transfers -> 3
        h = _make_history([
            {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
            {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
            {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
        ])
        res = team_state.estimate_free_transfers(h, target=4, started=1)
        self.assertEqual(res["ft"], 3)
        self.assertFalse(res["estimated"])

    def test_case2_cap_5(self):
        rows = [{"event": g, "event_transfers": 0, "event_transfers_cost": 0} for g in range(1, 9)]
        h = _make_history(rows)
        res = team_state.estimate_free_transfers(h, target=9, started=1)
        self.assertEqual(res["ft"], 5)
        self.assertFalse(res["estimated"])

    def test_case3_hit(self):
        # GW1 open 1 -> GW2 3 transfers (-8 cost) -> 0 left + 1 = 1 FT at GW3
        h = _make_history([
            {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
            {"event": 2, "event_transfers": 3, "event_transfers_cost": 8},
        ])
        res = team_state.estimate_free_transfers(h, target=3, started=1)
        self.assertEqual(res["ft"], 1)
        self.assertFalse(res["estimated"])

    def test_case4_wc_preserves_ft_no_plus_one(self):
        # Roll GW2 (1->2), roll GW3 (2->3), WC in GW4 -> stays 3 at GW5
        h = _make_history(
            [
                {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 4, "event_transfers": 6, "event_transfers_cost": 0},
            ],
            chips=[{"event": 4, "name": "wildcard"}],
        )
        res = team_state.estimate_free_transfers(h, target=5, started=1)
        self.assertEqual(res["ft"], 3)
        self.assertFalse(res["estimated"])

    def test_case5_fh_preserves_ft_no_plus_one(self):
        # Roll GW2 (1->2), roll GW3 (2->3), FH in GW4 -> stays 3 at GW5
        h = _make_history(
            [
                {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 4, "event_transfers": 5, "event_transfers_cost": 0},
            ],
            chips=[{"event": 4, "name": "freehit"}],
        )
        res = team_state.estimate_free_transfers(h, target=5, started=1)
        self.assertEqual(res["ft"], 3)
        self.assertFalse(res["estimated"])

    def test_case6_pending_transfers_subtracted(self):
        # Opening deadline bank is 3 FT; 2 transfers already made in target GW4 -> 1 remaining
        h = _make_history([
            {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
            {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
            {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
        ])
        pending = [{"event": 4, "element_in": 10}, {"event": 4, "element_in": 11}, {"event": 3, "element_in": 9}]
        res = team_state.estimate_free_transfers(h, target=4, started=1, transfers=pending)
        self.assertEqual(res["ft_before_pending"], 3)
        self.assertEqual(res["pending_transfers"], 2)
        self.assertEqual(res["ft"], 1)

        # More pending than FT clamps remaining to 0 (hit already incurred for deadline)
        res_hit = team_state.estimate_free_transfers(h, target=4, started=1, transfers=pending + [{"event": 4}, {"event": 4}])
        self.assertEqual(res_hit["ft"], 0)
        self.assertEqual(res_hit["pending_transfers"], 4)

    def test_case7_missing_row_and_cost_mismatch_never_return_none(self):
        # GW2 missing between GW1 and GW3; GW4 valid
        h_missing = _make_history([
            {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
            {"event": 3, "event_transfers": 1, "event_transfers_cost": 0},
            {"event": 4, "event_transfers": 0, "event_transfers_cost": 0},
        ])
        self.assertIsNone(team_state.free_transfers_at_deadline(h_missing, target=5, started=1))
        est_missing = team_state.estimate_free_transfers(h_missing, target=5, started=1)
        self.assertIsInstance(est_missing["ft"], int)
        self.assertEqual(est_missing["ft"], 3)  # GW1:1 -> GW2(miss:+1)->2 -> GW3(1T)->2 -> GW4(0T)->3
        self.assertTrue(est_missing["estimated"])
        self.assertEqual(est_missing["reason"], "missing_history")

        # Cost mismatch in GW2
        h_mismatch = _make_history([
            {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
            {"event": 2, "event_transfers": 3, "event_transfers_cost": 0},
        ])
        self.assertIsNone(team_state.free_transfers_at_deadline(h_mismatch, target=3, started=1))
        est_mismatch = team_state.estimate_free_transfers(h_mismatch, target=3, started=1)
        self.assertEqual(est_mismatch["ft"], 1)
        self.assertTrue(est_mismatch["estimated"])
        self.assertEqual(est_mismatch["reason"], "cost_mismatch")

    def test_case8_entry_history_merge_and_manager_sync(self):
        # Latest GW3 is not in history["current"], only in picks["entry_history"]
        hist = _make_history([
            {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
            {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
        ])
        picks = {
            "active_chip": None,
            "entry_history": {"event": 3, "event_transfers": 0, "event_transfers_cost": 0, "bank": 15},
            "picks": [{"element": i + 1, "position": i + 1, "multiplier": 1 if i < 11 else 0} for i in range(15)],
        }
        transfers = [{"event": 4, "element_in": 99, "element_out": 5}]
        sample_players = [
            {
                "id": i + 1, "name": f"P{i+1}", "team_id": 1, "element_type": 2,
                "price_tenths": 50, "selling_price_tenths": 50, "purchase_price_tenths": 50,
            }
            for i in range(15)
        ]
        boot = {"events": [{"id": 3, "is_current": True}, {"id": 4, "is_next": True}]}

        async def _fake_players_from_picks(*_args, **_kwargs):
            return sample_players, 15, picks["entry_history"]

        with patch.object(app, "bootstrap", new=AsyncMock(return_value=boot)), \
             patch.object(app, "manager_entry", new=AsyncMock(return_value={"id": 42, "started_event": 1})), \
             patch.object(app, "_latest_public_picks", new=AsyncMock(return_value=(picks, 3))), \
             patch.object(app, "manager_history", new=AsyncMock(return_value=hist)), \
             patch.object(app, "manager_transfers", new=AsyncMock(return_value=transfers)), \
             patch.object(app, "_players_from_picks", side_effect=_fake_players_from_picks), \
             patch.object(app, "official_lineup_from_picks", return_value={"starters": [], "bench": []}):
            res = asyncio.run(app.manager_sync(42, horizon=5))

        self.assertEqual(res["planning_gw"], 4)
        self.assertEqual(res["free_transfers_at_deadline"], 3)
        self.assertEqual(res["free_transfers_before_pending"], 3)
        self.assertEqual(res["pending_transfers_count"], 1)
        self.assertEqual(res["free_transfers_remaining"], 2)
        self.assertFalse(res["free_transfers_estimated"])

    def test_case9_special_ft_topups_empty_for_2026_27(self):
        self.assertEqual(team_state.SPECIAL_FT_TOPUPS, {})
        rows = [{"event": g, "event_transfers": 1, "event_transfers_cost": 0} for g in range(1, 16)]
        h = _make_history(rows)
        # No GW16 top-up in 2026/27: continuous 1 transfer/GW stays at 1 FT
        res_2026 = team_state.estimate_free_transfers(h, target=16, started=1)
        self.assertEqual(res_2026["ft"], 1)
        # Opt-in override still works if explicitly passed
        res_override = team_state.estimate_free_transfers(h, target=16, started=1, special_topups={16: 5})
        self.assertEqual(res_override["ft"], 5)


if __name__ == "__main__":
    unittest.main()
