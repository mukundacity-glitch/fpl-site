"""Forward forecasts agree with the next-week model and fixture endpoints."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import FPL_VORTEX_9_1_0 as app


class ForecastGameweekTests(unittest.TestCase):
    def test_finished_current_week_does_not_anchor_new_forecasts(self):
        boot = {"events": [
            {"id": 15, "is_current": True, "finished": True},
            {"id": 16, "is_next": True, "finished": False},
        ], "elements": [], "teams": []}
        with patch.object(app, "bootstrap", new_callable=AsyncMock, return_value=boot), \
                patch.object(app, "fixtures", new_callable=AsyncMock, return_value=[]), \
                patch.object(app, "fixture_index", return_value={}), \
                patch.object(app.site_projections, "projections", return_value=None):
            pool, _, _, gw = asyncio.run(app.build_pool(1))
            self.assertEqual((pool, gw), ([], 16))
            self.assertEqual(asyncio.run(app.player_database(1))["gw"], 16)
            self.assertEqual(asyncio.run(app.team_matrix(1))["gw"], 16)
            self.assertEqual(asyncio.run(app.build_pool(1, start_gw=15))[3], 15)


if __name__ == "__main__":
    unittest.main()
