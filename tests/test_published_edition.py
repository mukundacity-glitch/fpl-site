"""Published MY-FPL-DATA tables load without a pinned vortex_math engine."""
from datetime import datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import vortex_math_bridge as bridge
from vortex_math_bridge import EditionUnavailable, overlay_live_availability
from vortex_math_site import coherent_minute_events, project_window
import site_fdr


SHA = "d4bc81d14de0b09de3a63ce01257b75ab47330ac"
NOW = datetime(2026, 12, 25, 15, 30, tzinfo=timezone.utc)
DEADLINE = "2026-12-26T11:00:00Z"
KICKOFF = "2026-12-26T15:00:00Z"


def _receipt(raw, **extra):
    receipt = {
        "schema_version": 1,
        "scope": "verified_live_draft_no_consumer_activation",
        "forecast_sha256": sha256(raw).hexdigest(),
        "season": "2026-27",
        "start_gameweek": 17,
        "through_gameweek": 38,
        "calculated_at": "2026-12-25T14:34:06.926661+00:00",
        "target_deadline": DEADLINE,
        "provider_commit": "7d8f6d2029b9214e6f3009a0c12f40b45f716dac",
        "engine_commit": "a76a415d91d087a77c656cf3ba59ff39dd625295",
        "source_sha256": {"bootstrap-static/": "a" * 64},
        "selected_math": {"player_forecast": "VORTEX-V3"},
        "rows": {},
        "planning_history": False,
    }
    receipt.update(extra)
    return receipt


def _player_week(pid, team, xpts, xmins, **extra):
    row = {
        "player_id": pid, "team_id": team, "gameweek": 17, "coverage": "complete",
        "gameweek_expected_points": xpts, "analytical_xpts": xpts, "expected_minutes": xmins,
        "expected_goals": 0.2, "expected_assists": 0.1,
        "minutes_bins": {"0": 0.05, "1-59": 0.10, "60-89": 0.25, "90": 0.60},
        "p_min_0": 0.05, "p_min_1_59": 0.10, "p_min_60_89": 0.25, "p_min_90": 0.60,
        "appearance_any_probability": 0.95, "sixty_any_probability": 0.85,
    }
    row.update(extra)
    return row


def _player_fixture(pid, team, xpts, xmins):
    return {
        "player_id": pid, "team_id": team, "gameweek": 17, "fixture_id": 163,
        "fixture_expected_points": xpts, "analytical_xpts": xpts, "expected_minutes": xmins,
        "expected_goals": 0.2, "expected_assists": 0.1,
        "appearance_probability": 0.95, "sixty_minute_probability": 0.85,
        "appearance_points": 1.9, "goal_points": 0.8, "assist_points": 0.3,
        "clean_sheet_points": 0.2, "save_points": 0.0, "bonus_points": 0.2,
        "defcon_points": 0.1, "negative_event_deductions": -0.05,
        "player_clean_sheet_probability": 0.27, "minutes_confidence": 0.8,
        "xpts_reconciled": True,
        "minutes_bins": {"0": 0.05, "1-59": 0.10, "60-89": 0.25, "90": 0.60},
        "p_min_0": 0.05, "p_min_1_59": 0.10, "p_min_60_89": 0.25, "p_min_90": 0.60,
    }


def _team_fixture():
    return {
        "fixture_id": 163, "gameweek": 17, "home_team_id": 1, "away_team_id": 2,
        "kickoff_time": KICKOFF,
        "model_lambda_home": 1.4, "model_lambda_away": 1.1,
        "attack_fdr_home": 2.5, "defence_fdr_home": 3.1, "overall_fdr_home": 2.8,
        "attack_fdr_away": 3.4, "defence_fdr_away": 2.7, "overall_fdr_away": 3.05,
        "home_clean_sheet_probability": 0.33, "away_clean_sheet_probability": 0.25,
        "home_win_probability": 0.45, "draw_probability": 0.27, "away_win_probability": 0.28,
    }


def edition_bytes():
    tables = {
        "player_gameweek": [_player_week(1, 1, 4.2, 82.0), _player_week(2, 2, 3.1, 70.0)],
        "player_fixture": [_player_fixture(1, 1, 4.2, 82.0), _player_fixture(2, 2, 3.1, 70.0)],
        "player_horizon": [{"player_id": 1}, {"player_id": 2}],
        "team_fixture": [_team_fixture()],
    }
    doc = {
        "metadata": {
            "scope": "fresh_draft_forecast_no_model_promotion",
            "season": "2026-27",
            "start_gameweek": 17,
            "through_gameweek": 38,
            "calculated_at": "2026-12-25T14:34:06.926661+00:00",
            "target_deadline": DEADLINE,
            "provider_commit": "7d8f6d2029b9214e6f3009a0c12f40b45f716dac",
            "selected_math": {"player_forecast": "VORTEX-V3"},
            "official_source_sha256": {"bootstrap-static/": "a" * 64},
            "settled_history_gameweeks": list(range(1, 17)),
        },
        "tables": tables,
    }
    raw = json.dumps(doc, separators=(",", ":")).encode()
    receipt = _receipt(raw, rows={k: len(v) for k, v in tables.items()})
    bootstrap = {
        "events": [
            {"id": 1, "deadline_time": "2026-08-15T10:00:00Z"},
            {"id": 17, "deadline_time": DEADLINE, "is_next": True},
        ],
        "teams": [{"id": 1, "code": 3, "short_name": "ARS"}, {"id": 2, "code": 7, "short_name": "AVL"}],
        "elements": [
            {"id": 1, "code": 11, "team": 1, "element_type": 1, "status": "a",
             "chance_of_playing_next_round": 100, "web_name": "Raya"},
            {"id": 2, "code": 22, "team": 2, "element_type": 4, "status": "i",
             "chance_of_playing_next_round": 0, "web_name": "Injured"},
        ],
    }
    fixtures = [{
        "id": 163, "event": 17, "team_h": 1, "team_a": 2, "kickoff_time": KICKOFF,
        "started": False, "finished": False,
    }]
    return gzip.compress(raw), receipt, bootstrap, fixtures, raw


class PublishedEditionTests(unittest.TestCase):
    def setUp(self):
        self.forecast, self.receipt, self.bootstrap, self.fixtures, self.raw = edition_bytes()

    def open(self, **extra):
        inputs = dict(forecast=self.forecast, forecast_receipt=self.receipt, source_ref=SHA,
                      bootstrap=self.bootstrap, fixtures=self.fixtures, now=NOW)
        inputs.update(extra)
        return bridge.open_candidate(**inputs)

    def test_receipt_sha256_mismatch_is_rejected(self):
        with self.assertRaises(EditionUnavailable) as failure:
            self.open(forecast_receipt=dict(self.receipt, forecast_sha256="0" * 64))
        self.assertEqual(failure.exception.code, "RECEIPT_INVALID")

    def test_published_tables_load_without_pinned_engine(self):
        with patch.object(bridge, "_verified_engine", side_effect=EditionUnavailable("Pinned package missing", code="ENGINE_INVALID")):
            edition = self.open()
        row = edition.project(1, 17)
        self.assertEqual(row["coverage"], "complete")
        self.assertEqual(row["xpts"], 4.2)
        self.assertEqual(row["xmins"], 82.0)
        self.assertEqual(row["expected_goals"], 0.2)
        self.assertEqual(row["expected_assists"], 0.1)
        self.assertEqual(len(row["fixtures"]), 1)
        self.assertEqual(row["p_min_90"], 0.60)
        self.assertAlmostEqual(row["p_min_0"] + row["p_min_1_59"] + row["p_min_60_89"] + row["p_min_90"], 1.0)
        teams = edition.team_rows(1, 17)
        self.assertEqual(teams[0]["fixture_id"], 163)
        self.assertEqual(teams[0]["overall_fdr"], 2.8)

    def test_manual_minutes_only_scale_once(self):
        edition = self.open()
        row = edition.project(1, 17, minutes_override=41)
        self.assertAlmostEqual(row["xpts"], 2.1)
        self.assertEqual(row["minutes_bins"]["1-59"], 1)
        self.assertTrue(coherent_minute_events(row["fixtures"][0]))
        self.assertEqual(edition.project(1, 17)["xpts"], 4.2)
        self.assertEqual(edition.project(1, 18, minutes_override=41)["xmins"], 0)

    def test_open_team_edition_uses_published_team_fixture_table(self):
        edition = bridge.open_team_edition(
            forecast=self.forecast, forecast_receipt=self.receipt, source_ref=SHA,
            bootstrap=self.bootstrap, fixtures=self.fixtures, now=NOW)
        self.assertEqual(edition.gameweek, 17)
        row = edition.team_rows(2, 17)[0]
        self.assertEqual(row["opponent_id"], 1)
        self.assertFalse(row["home"])
        self.assertEqual(row["projected_goals"], 1.1)

    def test_live_injury_overlay_zeros_ruled_out_player(self):
        edition = self.open()
        injured = overlay_live_availability(edition.project(2, 17), self.bootstrap["elements"][1])
        self.assertEqual((injured["xpts"], injured["xmins"]), (0, 0))
        self.assertEqual(injured["live_availability_overlay"], "ruled_out")
        self.assertEqual(injured["p_min_0"], 1.0)

    def test_project_window_exposes_non_blank_minutes_bins(self):
        edition = self.open()
        teams = {1: {"short_name": "ARS"}, 2: {"short_name": "AVL"}}
        window = project_window(edition, 1, 1, 17, 1, teams, live_player=self.bootstrap["elements"][0])
        week = window["weeks"][0]
        self.assertEqual(week["xpts"], 4.2)
        self.assertEqual(week["fixtures"][0]["opp_short"], "AVL")
        self.assertTrue(coherent_minute_events(week["fixtures"][0]))

    def test_aged_edition_stays_available_with_stale_diagnostic(self):
        edition = self.open(now=NOW + timedelta(hours=13))
        self.assertTrue(edition.stale)
        self.assertEqual(edition.stale_diagnostic["code"], "STALE_EDITION")
        self.assertFalse(edition.stale_diagnostic["blocking"])
        self.assertEqual(edition.project(1, 17)["xpts"], 4.2)

    def test_sixty_probability_is_clamped_to_appearance(self):
        fixture = _player_fixture(1, 1, 4.2, 82.0)
        fixture["appearance_probability"] = 0.31634774355611195
        fixture["sixty_minute_probability"] = 0.316347743556112
        mapped = bridge._map_player_fixture(fixture)
        self.assertLessEqual(mapped["sixty_probability"], mapped["appearance_probability"])


class BundledFdrFallbackTests(unittest.TestCase):
    def test_allow_stale_keeps_verified_rows(self):
        now = datetime.now(timezone.utc)
        stamp = (now - timedelta(hours=20)).isoformat()
        kickoff = (now + timedelta(days=1)).isoformat()
        teams = {1: {"id": 1, "code": 11, "short_name": "AAA"}, 2: {"id": 2, "code": 22, "short_name": "BBB"}}
        fixtures = [{"id": 99, "event": 12, "team_h": 1, "team_a": 2, "kickoff_time": kickoff,
                     "finished": False, "started": False}]
        payload = {
            "execution_mode": "live", "stale": False,
            "as_of_utc": stamp, "prediction_as_of_utc": stamp, "generated_at_utc": stamp,
            "teams": list(teams.values()),
            "rows": [
                {"fixture_id": 99, "gameweek": 12, "team_id": 1, "opponent_id": 2, "venue": "H",
                 "kickoff": kickoff, "status": "current research forecast", "finished": False, "started": False,
                 "attack_fdr": 2, "defence_fdr": 4, "overall_fdr": 3, "projected_goals": 1.7, "cs_probability": 0.3,
                 "win_probability": 0.48, "draw_probability": 0.27, "loss_probability": 0.25},
                {"fixture_id": 99, "gameweek": 12, "team_id": 2, "opponent_id": 1, "venue": "A",
                 "kickoff": kickoff, "status": "current research forecast", "finished": False, "started": False,
                 "attack_fdr": 4, "defence_fdr": 2, "overall_fdr": 3, "projected_goals": 1.1, "cs_probability": 0.22,
                 "win_probability": 0.25, "draw_probability": 0.27, "loss_probability": 0.48},
            ],
        }
        with self.assertRaises(ValueError):
            site_fdr.validated_rows(payload, fixtures, teams, now)
        rows = site_fdr.validated_rows(payload, fixtures, teams, now, allow_stale=True)
        self.assertEqual(rows[(99, 1)]["fdr"], 3)


if __name__ == "__main__":
    unittest.main()
