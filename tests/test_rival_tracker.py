import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from rival_tracker import estimate_ft, valid_id, rank_movement, manager_snapshot, player_visual
from vortex_web import web_html
import test_vortex_web


def history(*counts, chips=()):
    return {"current": [{"event": i+1, "event_transfers": n, "event_transfers_cost": h}
                        for i, (n,h) in enumerate(counts)],
            "chips": [{"event": g, "name": name} for g, name in chips]}


class RivalTrackerTests(unittest.TestCase):
    def test_valid_ids(self):
        self.assertTrue(valid_id("179777"))
        for x in ("", "0", "-1", "123/4", "1e3", "999999999", "01", "abc"):
            self.assertFalse(valid_id(x))

    def test_transfer_rollover_and_chips(self):
        self.assertEqual(estimate_ft(history((0,0)),1,1),1)
        self.assertEqual(estimate_ft(history(*[(0,0)]*8),1,8),5)
        self.assertEqual(estimate_ft(history((0,0),(0,0),(3,4)),1,3),1)
        self.assertEqual(estimate_ft(history((0,0),(0,0),(12,0),chips=((3,"wildcard"),)),1,3),3)
        self.assertEqual(estimate_ft(history((0,0),(0,0),(12,0),chips=((3,"freehit"),)),1,3),3)
        self.assertIsNone(estimate_ft(history((0,0),(2,0)),1,2))
        self.assertIsNone(estimate_ft(history((0,0)),1,3))

    def test_player_visual_identity(self):
        players = {7: {"web_name": "Example", "team": 3, "code": 9876}}
        teams = {3: {"short_name": "TST", "code": 44}}
        row = player_visual(7, players, teams)
        self.assertEqual(row["id"], 7)
        self.assertEqual(row["team"], "TST")
        self.assertTrue(any("9876" in url for url in row["photo_urls"]))
        self.assertTrue(any("44" in url for url in row["badge_urls"]))
        self.assertIsNone(player_visual(999, players, teams))

    def test_rank_movement(self):
        self.assertEqual(rank_movement({"overall_rank": 40},{"overall_rank": 100}),60)
        self.assertIsNone(rank_movement({},{"overall_rank": 100}))

    def test_hosted_tab_and_routes(self):
        page=web_html()
        for item in ("['rivals','Rival Tracker']", 'id="rivals"', "vortex_rivals_v1",
                     "function rvCompare(", "function rvSuggestions(", "imgTag(p,'rv-photo')"):
            self.assertIn(item,page)
        req=test_vortex_web.PreviewTests().request
        self.assertEqual(req("/api/rivals/not-an-id")["status"],400)
        self.assertEqual(req("/api/rivals/179777",authenticated=False)["status"],401)

    def test_unpublished_squad_not_fabricated(self):
        boot={"events":[{"id":2,"is_current":True},{"id":3,"is_next":True}],"elements":[],"teams":[]}
        with patch("rival_tracker.vx.bootstrap",new=AsyncMock(return_value=boot)), \
             patch("rival_tracker.vx.manager_entry",new=AsyncMock(return_value={"id":179777,"started_event":1})), \
             patch("rival_tracker.vx.manager_history",new=AsyncMock(return_value=history())), \
             patch("rival_tracker.vx.manager_transfers",new=AsyncMock(return_value=[])), \
             patch("rival_tracker.vx.manager_picks",new=AsyncMock(side_effect=RuntimeError("private"))):
            d=asyncio.run(manager_snapshot(179777))
        self.assertIsNone(d["pick_gw"])
        self.assertEqual(d["players"],[])
        self.assertIsNone(d["live_net"])
        self.assertIsNone(d["next_ft"])
