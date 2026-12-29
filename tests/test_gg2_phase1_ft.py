"""Phase 1 (GG2) Free Transfers verification: 10 cases with explicit input -> output tracing."""
import asyncio
import json
import subprocess
import unittest
from unittest.mock import AsyncMock, patch

import FPL_VORTEX_9_1_0 as app
import team_state
import vortex_web


class GG2Phase1FreeTransfersTest(unittest.TestCase):
    def _record(self, case_name, inp, out):
        print(f"CASE {case_name}: {inp} -> {out}")

    def test_01_roll(self):
        hist = {
            "current": [
                {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
            ],
            "chips": [],
        }
        step_out = team_state.step_ft(2, 0, "")
        res = team_state.resolve_free_transfers(hist, target=4, started=1)
        self._record(
            "roll",
            "started=1, gw1..3:0T; step_ft(ft=2, n=0)",
            f"step={step_out['ft_before']}->{step_out['ft_after']} (hits={step_out['hits']}), deadline_ft={res['ft']}, est={res['estimated']}",
        )
        self.assertEqual(step_out["ft_after"], 3)
        self.assertEqual(step_out["hits"], 0)
        self.assertEqual(res["ft"], 3)
        self.assertFalse(res["estimated"])

    def test_02_hit(self):
        step_out = team_state.step_ft(2, 4, "")
        hist = {
            "current": [
                {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 3, "event_transfers": 4, "event_transfers_cost": 8},
            ],
            "chips": [],
        }
        res = team_state.resolve_free_transfers(hist, target=4, started=1)
        self._record(
            "hit",
            "ft_before=2, transfers=4 (gw3 cost=8)",
            f"hits={step_out['hits']} (cost=-{step_out['hit_cost']}), remaining={step_out['remaining_free']}, ft_after={step_out['ft_after']}, deadline_ft={res['ft']}",
        )
        self.assertEqual(step_out["hits"], 2)
        self.assertEqual(step_out["hit_cost"], 8)
        self.assertEqual(step_out["remaining_free"], 0)
        self.assertEqual(step_out["ft_after"], 1)
        self.assertEqual(res["ft"], 1)
        self.assertFalse(res["estimated"])

    def test_03_wc_preserves_ft(self):
        step_out = team_state.step_ft(3, 6, "wc")
        hist = {
            "current": [
                {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 4, "event_transfers": 7, "event_transfers_cost": 0},
            ],
            "chips": [{"event": 4, "name": "wildcard"}],
        }
        res = team_state.resolve_free_transfers(hist, target=5, started=1)
        self._record(
            "WC",
            "ft_before=3, gw4 wildcard 7T (cost=0)",
            f"step={step_out['ft_before']}->{step_out['ft_after']} (hits={step_out['hits']}, free={step_out['chip_free']}), deadline_ft={res['ft']}",
        )
        self.assertTrue(step_out["chip_free"])
        self.assertEqual(step_out["hits"], 0)
        self.assertEqual(step_out["ft_after"], 3)
        self.assertEqual(res["ft"], 3)
        self.assertFalse(res["estimated"])

    def test_04_fh_preserves_ft(self):
        step_out = team_state.step_ft(4, 11, "freehit")
        hist = {
            "current": [
                {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 4, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 5, "event_transfers": 11, "event_transfers_cost": 0},
            ],
            "chips": [{"event": 5, "name": "freehit"}],
        }
        res = team_state.resolve_free_transfers(hist, target=6, started=1)
        self._record(
            "FH",
            "ft_before=4, gw5 freehit 11T (cost=0)",
            f"step={step_out['ft_before']}->{step_out['ft_after']} (hits={step_out['hits']}, free={step_out['chip_free']}), deadline_ft={res['ft']}",
        )
        self.assertTrue(step_out["chip_free"])
        self.assertEqual(step_out["hits"], 0)
        self.assertEqual(step_out["ft_after"], 4)
        self.assertEqual(res["ft"], 4)
        self.assertFalse(res["estimated"])

    def test_05_cap_5(self):
        step_out = team_state.step_ft(5, 0, "")
        hist = {
            "current": [{"event": g, "event_transfers": 0, "event_transfers_cost": 0} for g in range(1, 9)],
            "chips": [],
        }
        res = team_state.resolve_free_transfers(hist, target=9, started=1)
        self._record(
            "cap 5",
            "ft_before=5, 0T over gw1..8",
            f"step_after={step_out['ft_after']}, gw9_deadline_ft={res['ft']}",
        )
        self.assertEqual(step_out["ft_after"], 5)
        self.assertEqual(res["ft"], 5)
        self.assertFalse(res["estimated"])

    def test_06_pending_transfers_subtracted(self):
        hist = {
            "current": [
                {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 4, "event_transfers": 0, "event_transfers_cost": 0},
            ],
            "chips": [],
        }
        pending = [{"event": 5}, {"event": 5}, {"event": 3}]
        res = team_state.resolve_free_transfers(hist, target=5, started=1, transfers=pending)
        res_clamped = team_state.resolve_free_transfers(
            hist,
            target=5,
            started=1,
            transfers=[{"event": 5} for _ in range(6)],
        )
        self._record(
            "pending transfers",
            "opening_ft=4 for GW5, 2 pending transfers in GW5 (and 6 pending clamp test)",
            f"ft={res['ft']} (opening={res['opening_ft']}, pending={res['pending_transfers']}); clamped_6T={res_clamped['ft']}",
        )
        self.assertEqual(res["opening_ft"], 4)
        self.assertEqual(res["pending_transfers"], 2)
        self.assertEqual(res["ft"], 2)
        self.assertEqual(res_clamped["ft"], 0)
        self.assertFalse(res["estimated"])

    def test_07_missing_row_estimates_not_none(self):
        # GW4 is missing from history.current
        incomplete = {
            "current": [
                {"event": 1, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 2, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 3, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 5, "event_transfers": 1, "event_transfers_cost": 0},
            ],
            "chips": [],
        }
        strict_val = team_state.free_transfers_at_deadline(incomplete, 6, started=1)
        est_res = team_state.resolve_free_transfers(incomplete, 6, started=1)
        empty_res = team_state.resolve_free_transfers({"current": [], "chips": []}, 10, started=1)
        self._record(
            "missing row",
            "gw1..3,gw5 present (gw4 missing), target=GW6; + empty history target=GW10",
            f"strict={strict_val}, estimated_ft={est_res['ft']} (estimated={est_res['estimated']}, reason={est_res['reason']}); empty={empty_res['ft']} (est={empty_res['estimated']})",
        )
        self.assertIsNone(strict_val)
        self.assertIsNotNone(est_res["ft"])
        self.assertEqual(est_res["ft"], 4)
        self.assertTrue(est_res["estimated"])
        self.assertEqual(empty_res["ft"], 1)
        self.assertTrue(empty_res["estimated"])

    def test_08_preview_vs_planner_and_entry_history_merge(self):
        # GW16 is not yet in history["current"], only in picks.entry_history (+ active wildcard on GW16)
        hist_without_16 = {
            "current": [{"event": g, "event_transfers": 0, "event_transfers_cost": 0} for g in range(1, 16)],
            "chips": [],
        }
        eh_16 = {"event": 16, "event_transfers": 4, "event_transfers_cost": 0, "bank": 12}
        transfers = [{"event": 17, "element_in": 10, "element_out": 20, "element_in_cost": 60, "time": "2026-12-27T12:00:00Z"}]
        fake_boot = {"events": [{"id": 16, "is_current": True, "finished": False}, {"id": 17, "is_next": True}]}
        sample_players = [
            {
                "id": i + 1,
                "name": f"P{i+1}",
                "team_id": i + 1,
                "team_short": f"T{i+1}",
                "element_type": ([1] * 2 + [2] * 5 + [3] * 5 + [4] * 3)[i],
                "price_tenths": 50,
                "pick_position": i + 1,
                "multiplier": 1 if i < 11 else 0,
                "is_captain": i == 0,
                "is_vice": i == 1,
            }
            for i in range(15)
        ]
        picks_payload = {"active_chip": "wildcard", "entry_history": eh_16, "picks": [{"element": p["id"], "position": p["pick_position"], "multiplier": p["multiplier"], "is_captain": p["is_captain"], "is_vice": p["is_vice"], "purchase_price": 50, "selling_price": 50} for p in sample_players]}
        entry_payload = {"id": 12345, "started_event": 12}  # started GW12 -> opening before GW16 WC: GW13(2),GW14(3),GW15(4), WC GW16 holds 4, GW17 pending -1 => 3

        with (
            patch.object(app, "bootstrap", new=AsyncMock(return_value=fake_boot)),
            patch.object(app, "manager_entry", new=AsyncMock(return_value=entry_payload)),
            patch.object(app, "_latest_public_picks", new=AsyncMock(return_value=(picks_payload, 16))),
            patch.object(app, "manager_history", new=AsyncMock(return_value=hist_without_16)),
            patch.object(app, "manager_transfers", new=AsyncMock(return_value=transfers)),
            patch.object(app, "_players_from_picks", new=AsyncMock(return_value=(sample_players, 12, eh_16))),
            patch.object(app, "official_lineup_from_picks", return_value={}),
        ):
            sync_data = asyncio.run(app.manager_sync(12345, horizon=10))
            planner_data = asyncio.run(app.manager_planner(12345, horizon=10))

        preview_next_ft = vortex_web.home_next_ft(sync_data)
        preview_curr_ft = vortex_web.home_current_ft(sync_data)
        self._record(
            "preview vs planner",
            "started=12, GW16 WC in entry_history only, 1 pending transfer for GW17",
            f"home_current_ft={preview_curr_ft}, preview.home_next_ft={preview_next_ft}, sync.ft={sync_data['free_transfers_at_deadline']}, planner.ft={planner_data['free_transfers_at_deadline']}",
        )
        self.assertEqual(preview_next_ft, 3)
        self.assertEqual(sync_data["home_next_ft"], 3)
        self.assertEqual(sync_data["free_transfers_at_deadline"], 3)
        self.assertEqual(planner_data["free_transfers_at_deadline"], 3)
        self.assertFalse(sync_data["free_transfers_estimated"])
        self.assertFalse(planner_data["free_transfers_estimated"])

    def test_09_no_2026_27_afcon_topup(self):
        hist_gw16 = {
            "current": [
                {"event": g, "event_transfers": 1 if g == 16 else 0, "event_transfers_cost": 0}
                for g in range(1, 17)
            ],
            "chips": [],
        }
        # Only 1 FT entering GW16? Suppose started GW15, spent 1 FT in GW16 -> normal rule gives 1 FT entering GW17 (NOT 5)
        hist_started_15 = {
            "current": [
                {"event": 15, "event_transfers": 0, "event_transfers_cost": 0},
                {"event": 16, "event_transfers": 1, "event_transfers_cost": 0},
            ],
            "chips": [],
        }
        res = team_state.resolve_free_transfers(hist_started_15, target=17, started=15)
        self._record(
            "no GW16 AFCON top-up",
            f"SPECIAL_FT_TOPUPS={team_state.SPECIAL_FT_TOPUPS}, started=15, gw16 1T",
            f"gw17_ft={res['ft']} (expected 1, not 5)",
        )
        self.assertEqual(team_state.SPECIAL_FT_TOPUPS, {})
        self.assertEqual(res["ft"], 1)

    def test_10_web_html_and_js_step_ft_unification(self):
        html = vortex_web.web_html()
        self.assertIn("state.home_next_ft=d.home_next_ft??null", html)
        self.assertIn("window.tpStepFT=tpStepFT", html)
        self.assertIn("window.VX_UI_GG2=true", html)

        # Evaluate JS tpStepFT cleanly inside Node to verify parity with Python team_state.step_ft
        js_probe = r"""
const fs = require('fs');
const vm = require('vm');
const optCode = fs.readFileSync('ui_upgrade/optimize_tab.js', 'utf8');
const bbCode = fs.readFileSync('ui_upgrade/fix-bb-optimize.js', 'utf8');
const storage = {};
const ctx = {
  window: {},
  state: { managerId: '123', gw: 17, teamStateGW: 18, home_next_ft: 2, ftEstimated: true },
  document: {
    addEventListener: () => {},
    getElementById: () => null,
    querySelector: () => null,
  },
  localStorage: {
    getItem: (k) => (k in storage ? storage[k] : null),
    setItem: (k, v) => { storage[k] = String(v); },
    removeItem: (k) => { delete storage[k]; },
  },
  console,
};
ctx.window = ctx;
vm.runInNewContext(optCode, ctx);
const out = {
  roll: ctx.tpStepFT(2, 0, ''),
  hit: ctx.tpStepFT(2, 4, ''),
  wc: ctx.tpStepFT(3, 6, 'WC'),
  fh: ctx.tpStepFT(4, 9, 'FH'),
  cap5: ctx.tpStepFT(5, 0, ''),
};
console.log(JSON.stringify(out));
"""
        proc = subprocess.run(["node", "-e", js_probe], capture_output=True, text=True, check=True)
        js_out = json.loads(proc.stdout.strip())
        self._record(
            "JS step_ft parity + HTML integration",
            "web_html() + node VM run of optimize_tab.js",
            f"roll={js_out['roll']['ftAfter']}, hit={js_out['hit']['hits']}/{js_out['hit']['ftAfter']}, wc={js_out['wc']['ftAfter']}, fh={js_out['fh']['ftAfter']}, cap5={js_out['cap5']['ftAfter']}",
        )
        self.assertEqual(js_out["roll"]["ftAfter"], 3)
        self.assertEqual(js_out["hit"]["hits"], 2)
        self.assertEqual(js_out["hit"]["ftAfter"], 1)
        self.assertEqual(js_out["wc"]["ftAfter"], 3)
        self.assertEqual(js_out["fh"]["ftAfter"], 4)
        self.assertEqual(js_out["cap5"]["ftAfter"], 5)


if __name__ == "__main__":
    unittest.main()
