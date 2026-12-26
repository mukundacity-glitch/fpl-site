import asyncio
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

import mini_league
from vortex_web import web_html


class MiniLeagueWorkspaceTests(unittest.TestCase):
    def test_content_creators_is_curated_roster_not_fpl_harry_league(self):
        self.assertEqual(mini_league.PUBLIC_LEAGUES["content_creators"], ("special", 0, "Content Creators"))
        self.assertNotIn("7735", mini_league.PUBLIC_LEAGUES)
        ids = [eid for eid, _ in mini_league.CONTENT_CREATORS_ROSTER]
        self.assertGreaterEqual(len(ids), 60)
        self.assertEqual(len(ids), len(set(ids)))

    def test_content_creators_standings_ranks_and_paginates(self):
        sample = {
            8781: {"id": 8781, "name": "Team A", "player_first_name": "Calle", "player_last_name": "A", "summary_overall_points": 1178, "summary_event_points": 58},
            41: {"id": 41, "name": "LTFPL", "player_first_name": "Andy", "player_last_name": "M", "summary_overall_points": 1108, "summary_event_points": 60},
            53517: {"id": 53517, "name": "Ben FC", "player_first_name": "Ben", "player_last_name": "C", "summary_overall_points": 1108, "summary_event_points": 55},
        }

        async def fake_entry(eid, ttl=60):
            return sample.get(eid, {})

        with patch.object(mini_league.vx, "manager_entry", new=AsyncMock(side_effect=fake_entry)):
            rows, has_next = asyncio.run(mini_league._content_creators_standings(1))
        self.assertFalse(has_next)
        self.assertEqual(len(rows), 3)
        self.assertEqual([r["entry"] for r in rows], [8781, 41, 53517])
        self.assertEqual([r["rank"] for r in rows], [1, 2, 2])
        self.assertEqual(rows[1]["entry_name"], "Andy (Let's Talk FPL)")

    def test_workspace_layout_controls_and_preserved_table_sizes(self):
        html = web_html()
        # Header alignment, Team dropdown, upper-row nav tabs, selected league styling
        self.assertIn("ml-ws-brand", html)
        self.assertIn("ml-ws-back-arrow", html)
        self.assertIn("mlTeamSelect", html)
        self.assertIn("ml-ws-nav-tabs", html)
        self.assertIn("ml-ws-league-select'+(hasTarget?' is-selected':'')", html)
        self.assertIn("Active YouTube & Social Media FPL Creators", html)
        self.assertNotIn("FPL Harry League", html)
        # No column tabs above My Team / Opponent cards
        self.assertNotIn('<div class="ml-col-tabs', html)
        # Table row heights and font sizes must remain preserved
        self.assertIn("height:29px!important;min-height:29px!important", html)
        self.assertIn("font-size:10.8px!important", html)
        self.assertIn("font-size:11px!important", html)

    def test_design_system_excludes_ml_ws_title_from_pill_buttons(self):
        css = Path("ui_upgrade/design-system.css").read_text(encoding="utf-8")
        self.assertIn("#minileague h2:not(.ml-ws-title)", css)
        self.assertIn(".ml-ws-select.ml-ws-league-select.is-selected", css)


if __name__ == "__main__":
    unittest.main()
