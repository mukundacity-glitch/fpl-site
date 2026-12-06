import unittest
import asyncio
from unittest.mock import AsyncMock, patch
from mini_league import memberships, league_total, standings, detailed_row
from vortex_web import web_html
import test_vortex_web

class MiniLeagueTests(unittest.TestCase):
    def test_directory_classic_and_h2h(self):
        rows=memberships({"leagues":{"classic":[{"id":7,"name":"Mini","entry_rank":3,"entry_last_rank":5,"rank_count":20}],"h2h":[{"id":9,"name":"H2H","entry_rank":1}]}})
        self.assertEqual([x["kind"] for x in rows],["classic","h2h"])
        self.assertEqual(rows[0]["movement"],2)
        self.assertEqual(rows[0]["size"],20)
        self.assertIsNone(rows[1]["size"])

    def test_phase_total_requires_real_baseline(self):
        h=[{"event":1,"total_points":60},{"event":2,"total_points":100}]
        self.assertEqual(league_total(h,1,3,45),145)
        self.assertEqual(league_total(h,2,3,45),85)
        self.assertIsNone(league_total(h,1,4,45))
        self.assertIsNone(league_total(h,None,3,45))
        self.assertIsNone(league_total(h,1,3,None))

    def test_live_uses_canonical_score_and_deductions(self):
        types=[1,2,2,2,3,3,3,3,3,4,4,1,2,2,4]
        pmap={i+1:{"team":1,"element_type":t,"web_name":f"P{i+1}"} for i,t in enumerate(types)}
        picks={"picks":[{"element":i,"position":i,"is_captain":i==5,"is_vice_captain":i==6} for i in range(1,16)],"entry_history":{"event_transfers_cost":4,"value":1000,"bank":10}}
        scores={i:{"minutes":90,"points":2} for i in pmap}
        hist={"current":[{"event":1,"total_points":50,"points":50},{"event":2,"total_points":100,"points":50}],"chips":[]}
        row=detailed_row({"id":1},picks,hist,pmap,{},scores,{1:{"total":1,"started":1,"finished":0}},3,{},"classic",1,True)
        self.assertEqual(row["live_net"],20)
        self.assertEqual(row["live_total"],120)
        self.assertEqual(row["captain_points"],4)
        self.assertEqual(row["in_play"]["count"],11)
        self.assertNotIn("live_net",detailed_row({"id":1},picks,hist,pmap,{},scores,{},3,{},"classic",1,False))

    def test_unjoined_league_rejected(self):
        with patch("mini_league.vx.manager_entry",new=AsyncMock(return_value={"id":1,"leagues":{"classic":[]}})):
            with self.assertRaises(ValueError):
                asyncio.run(standings(1,"classic",7,1,0))

    def test_route_auth_and_html(self):
        page=web_html()
        for x in ('id="minileague"','MINI LEAGUE','function mlStandings','function mlHistory','ml-launch-btn'):
            self.assertIn(x,page)
        req=test_vortex_web.PreviewTests().request
        self.assertEqual(req("/api/mini-leagues/123",authenticated=False)["status"],401)
        self.assertEqual(req("/api/mini-leagues/invalid")["status"],400)
        self.assertEqual(req("/api/mini-leagues/123/foo/7/1/0")["status"],400)
