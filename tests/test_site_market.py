from datetime import datetime, timezone
import json
import unittest
from unittest.mock import patch

import site_market


class MarketBoardTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 19, 20, tzinfo=timezone.utc)
        self.boot = {
            "events": [{"id": 1, "deadline_time": "2026-08-14T12:00:00Z"},
                       {"id": 17, "deadline_time": "2026-12-26T11:00:00Z", "is_next": True}],
            "teams": [{"id": 1}, {"id": 2}],
        }
        kickoff = "2026-12-26T15:00:00Z"
        self.fixtures = [{"id": 161, "event": 17, "started": False, "finished": False,
                          "team_h": 1, "team_a": 2, "kickoff_time": kickoff}]
        self.edition = {
            "gameweek": 17, "season": "2026-27", "published_at": "2026-12-19T16:59:02Z",
            "comparison_gameweek": 15,
            "rows": [{"team": 1, "goals": "2.26", "goals_band": "green", "cs": "41%", "cs_band": "green", "delta": "+1.74"},
                     {"team": 2, "goals": "0.90", "goals_band": "grey", "cs": "10%", "cs_band": "red", "delta": "+0.45"}],
            "matches": [{"id": 161, "home": 1, "away": 2, "kickoff": kickoff, "score": [2, 0]}],
        }

    def test_matching_snapshot_preserves_the_published_numbers_and_order(self):
        with patch.dict("os.environ", VORTEX_HOME_MARKET_EDITION=json.dumps(self.edition)), \
             patch.object(site_market.site_fdr, "_remote_payload") as remote:
            board = site_market.board_for_week(17, self.boot, self.fixtures, self.now)
        self.assertEqual(board, {**self.edition, "source": "FPL FDR"})
        remote.assert_not_called()

    def test_snapshot_cannot_bleed_into_a_different_gameweek_or_changed_fixture(self):
        with patch.dict("os.environ", VORTEX_HOME_MARKET_EDITION=json.dumps(self.edition)), \
             patch.object(site_market.site_fdr, "_remote_payload", return_value={"execution_mode": "live", "stale": False}):
            with self.assertRaises(ValueError):
                site_market.board_for_week(16, self.boot, self.fixtures, self.now)
            changed = [dict(self.fixtures[0], kickoff_time="2026-12-26T18:00:00Z")]
            with self.assertRaises(KeyError):
                site_market.board_for_week(17, self.boot, changed, self.now)

    def test_live_fdr_market_report_is_used_when_available(self):
        stamp = "2026-12-19T19:45:00Z"
        feed = {
            "execution_mode": "live", "stale": False, "season": "2026-27",
            "rows": [{"gameweek": 17, "fixture_id": 161, "kickoff": self.fixtures[0]["kickoff_time"]}],
            "market_intelligence": {
                "gameweek": 17, "as_of_utc": stamp, "quote_as_of": stamp, "covered": 1,
                "rows": [{"team_id": 1, "fixtures": 1, "covered": 1, "goals": 2.26, "cs": 0.41},
                         {"team_id": 2, "fixtures": 1, "covered": 1, "goals": 0.90, "cs": 0.1}],
                "matches": [{"fixture_id": 161, "home": 1, "away": 2, "estimate": {"score": [2, 0]}}],
            },
        }
        with patch.dict("os.environ", VORTEX_HOME_MARKET_EDITION=""), \
             patch.object(site_market.site_fdr, "_remote_payload", return_value=feed):
            board = site_market.board_for_week(17, self.boot, self.fixtures, self.now)
        self.assertEqual(board["matches"], self.edition["matches"])
        self.assertEqual(board["rows"][0], {**self.edition["rows"][0], "delta": None})
        self.assertIsNone(board["comparison_gameweek"])
