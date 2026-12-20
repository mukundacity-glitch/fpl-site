"""Forward forecasts agree with the next-week model and fixture endpoints."""
import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import FPL_VORTEX_9_1_0 as app
from vortex_math_bridge import EditionUnavailable, deadline_gameweek


class ForecastGameweekTests(unittest.TestCase):
    def test_next_deadline_wins_when_official_flag_lags(self):
        events = [
            {"id": 18, "is_next": True, "deadline_time": "2026-12-26T11:00:00Z"},
            {"id": 19, "deadline_time": "2026-12-28T15:00:00Z"},
        ]
        before = datetime(2026, 12, 26, 10, 59, tzinfo=timezone.utc)
        deadline = datetime(2026, 12, 26, 11, tzinfo=timezone.utc)
        self.assertEqual(deadline_gameweek(events, now=before), 18)
        self.assertEqual(deadline_gameweek(events, now=deadline), 19)
        with patch.object(app, "deadline_gameweek", return_value=19):
            self.assertEqual(app.next_planning_gw({"events": events}), 19)

    def test_finished_current_week_does_not_anchor_new_forecasts(self):
        boot = {"events": [
            {"id": 15, "is_current": True, "finished": True},
            {"id": 16, "is_next": True, "finished": False},
        ], "elements": [], "teams": []}
        with patch.object(app, "bootstrap", new_callable=AsyncMock, return_value=boot), \
                patch.object(app, "fixtures", new_callable=AsyncMock, return_value=[]), \
                patch.object(app, "fixture_index", return_value={}), \
                patch.object(app, "current_candidate", side_effect=AssertionError("Empty fixture must not fetch")):
            pool, _, _, gw = asyncio.run(app.build_pool(1))
            self.assertEqual((pool, gw), ([], 16))
            self.assertEqual(asyncio.run(app.player_database(1))["gw"], 16)
            self.assertEqual(asyncio.run(app.team_matrix(1))["gw"], 16)
            with self.assertRaises(EditionUnavailable):
                asyncio.run(app.build_pool(1,start_gw=15))


if __name__ == "__main__":
    unittest.main()
