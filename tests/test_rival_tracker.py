import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from rival_tracker import estimate_ft, valid_id, rank_movement, manager_snapshot, player_visual, historical_snapshot, market_snapshot, transfer_summary, in_play_summary, cohort_pages, rank_insights, neighbour_ids, archived_elite, published_rank, season_summary, finance_summary
from vortex_web import web_html
import test_vortex_web


def history(*counts, chips=()):
    return {"current": [{"event": i+1, "event_transfers": n, "event_transfers_cost": h}
                        for i, (n,h) in enumerate(counts)],
            "chips": [{"event": g, "name": name} for g, name in chips]}


class RivalTrackerTests(unittest.TestCase):
    def test_in_play_effective_scoring_players(self):
        players = [{"id": i, "mult": 2 if i == 1 else (1 if i <= 11 else 0),
                    "playing_now": i in (1, 12)} for i in range(1,16)]
        self.assertEqual(in_play_summary(players,None,True),{"count":1,"denominator":11,"player_ids":[1]})
        players[11]["mult"] = 1
        players[1]["mult"] = 0
        self.assertEqual(in_play_summary(players,None,True)["player_ids"],[1,12])
        for p in players:
            p["mult"] = 1
        self.assertEqual(in_play_summary(players,"bboost",True),{"count":2,"denominator":15,"player_ids":[1,12]})
        self.assertIsNone(in_play_summary(players,None,False)["count"])
        players[0]["playing_now"] = None
        self.assertIsNone(in_play_summary(players,None,True)["count"])

    def test_rank_cohort_stratification(self):
        self.assertEqual(cohort_pages(10000), [11,31,51,71,91,111,131,151,171,191])
        self.assertEqual(cohort_pages(100000), [101,301,501,701,901,1101,1301,1501,1701,1901])
        with self.assertRaises(ValueError):
            cohort_pages(100)

    def test_rank_insights_actual_pairs_and_effective_exposure(self):
        types=[1,2,2,2,3,3,3,3,3,4,4,1,2,2,4,3]
        pmap={i+1:{"team":1,"element_type":t,"web_name":f"P{i+1}"} for i,t in enumerate(types)}
        picks=[{"element":i,"position":i,"is_captain":i==5,"is_vice_captain":i==6} for i in range(1,16)]
        scores={i:{"minutes":90,"points":i} for i in pmap}
        tfx={1:{"total":1,"started":1,"finished":1}}
        members=[{"picks":picks,"chip":None,"moves":[{"element_out":16,"element_in":5}]} for _ in range(10)]
        members[0]["moves"].append({"element_out":16,"element_in":5})
        members[1]["moves"]=None
        own=[{"id":i,"mult":1 if i<=11 and i!=5 else 0} for i in range(1,16)]
        result=rank_insights(members,own,scores,pmap,{},tfx)
        self.assertEqual(result["sample"],10)
        self.assertEqual(result["transfer_sample"],9)
        self.assertEqual(result["transfers"],[])
        members[1]["moves"]=[]
        result=rank_insights(members,own,scores,pmap,{},tfx)
        self.assertEqual(result["transfers"][0]["percent"],90)
        self.assertEqual(result["transfers"][0]["delta"],-11)
        self.assertFalse(any(x["player"]["id"]==5 for x in result["threats"]))
        # Player 5 is unowned; player 16 takes his place in the user's 15.
        own=[{"id":16 if i==5 else i,"mult":1} for i in range(1,16)]
        pmap[5].update(now_cost=95,cost_change_event=-1)
        result=rank_insights(members,own,scores,pmap,{},tfx,members)
        threat=next(x for x in result["threats"] if x["player"]["id"]==5)
        self.assertEqual(threat["near_eo"],200)
        self.assertEqual(threat["elite_eo"],200)
        self.assertEqual(threat["lost"],10)
        self.assertEqual(threat["price_tenths"],95)
        self.assertEqual(threat["price_change_tenths"],-1)
        members[0]["history"]=[{"event":12,"element_in":5},{"event":12,"element_in":5}]
        for m in members[1:]: m["history"]=[]
        result=rank_insights(members,own,scores,pmap,{},tfx,members)
        self.assertEqual(result["incoming_history"]["12"][0]["count"],1)
        self.assertEqual(result["incoming_history"]["12"][0]["percent"],10)

    def test_neighbours_exact_rank_exclude_ties(self):
        rows=[{"entry":i,"rank":i} for i in range(1,202)]
        rows.append({"entry":500,"rank":101})
        a,b=neighbour_ids(rows,101,101)
        self.assertEqual(a,list(range(100,50,-1)))
        self.assertEqual(b,list(range(102,152)))
        self.assertEqual(neighbour_ids(rows,999,101),([],[]))
        self.assertEqual(neighbour_ids(rows,101,102),([],[]))

    def test_copied_archive_is_not_top10k(self):
        import hashlib
        from pathlib import Path
        p=Path(__file__).resolve().parents[1]/"data/rank_insights/elite_cache_gw12.json"
        raw=p.read_bytes()
        self.assertEqual(hashlib.sha1(b"blob "+str(len(raw)).encode()+bytes([0])+raw).hexdigest(),"5786ad9c2876b6355904c1045554821ad286e7b4")
        boot={"events":[{"id":12,"deadline_time":"2026-11-21T12:00:00Z"}]}
        a=archived_elite(boot,{366:{"web_name":"P","team":1}}, {})
        self.assertEqual(a["sample"],100)
        self.assertEqual(a["incoming"][0]["count"],34)
        self.assertEqual(a["gw"],12)

    def test_rank_route_validation(self):
        req=test_vortex_web.PreviewTests().request
        self.assertEqual(req("/api/rivals/179777/rank-insights/100")["status"],400)
        self.assertEqual(req("/api/rivals/179777/rank-insights/10000",authenticated=False)["status"],401)

    def test_valid_ids(self):
        self.assertTrue(valid_id("179777"))
        for x in ("", "0", "-1", "123/4", "1e3", "999999999", "01", "abc"):
            self.assertFalse(valid_id(x))

    def test_transfer_rollover_and_chips(self):
        self.assertEqual(estimate_ft(history((0,0)),1,1),1)
        self.assertEqual(estimate_ft(history(*[(0,0)]*8),1,8),5)
        self.assertEqual(estimate_ft(history((0,0),(0,0),(3,4)),1,3),1)
        self.assertEqual(estimate_ft(history((0,0),(0,0),(12,0),chips=((3,"wildcard"),)),1,3),2)
        self.assertEqual(estimate_ft(history((0,0),(0,0),(12,0),chips=((3,"freehit"),)),1,3),2)
        self.assertIsNone(estimate_ft(history((0,0),(2,0)),1,2))
        self.assertIsNone(estimate_ft(history((0,0)),1,3))

    def test_published_rank_and_finance(self):
        h={"current":[{"event":13,"overall_rank":180000,"total_points":800},{"event":14,"overall_rank":160242,"rank":397581,"total_points":868}]}
        d=published_rank({"summary_overall_rank":160242,"summary_overall_points":868},h,14)
        self.assertEqual(d,{"official_rank":160242,"rank_gw":14,"rank_change":19758,"gw_rank":397581})
        d=published_rank({"summary_overall_rank":190000,"summary_overall_points":870},h,14)
        self.assertEqual(d["official_rank"],190000)
        self.assertIsNone(d["rank_change"])
        self.assertEqual(finance_summary({},{"value":1042,"bank":4},14),{"value":1042,"bank":4,"squad_value":1038})
        self.assertIsNone(finance_summary({},{"value":3,"bank":4},14)["value"])
        h={"past":[{"season_name":"2023/24","rank":100},{"season_name":"2025/26","rank":300},{"season_name":"2024/25","rank":200},{"season_name":"2022/23","rank":999}]}
        self.assertEqual(season_summary(h),{"season_count":4,"season_avg":200,"season_avg_n":3})
        self.assertEqual(estimate_ft(history((0,0),(0,0),(12,0),(9,0),(3,4),chips=((3,"wildcard"),(4,"freehit"))),1,5),1)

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
                     "function rvCompare(", "function rvRankPanels(", "imgTag(p,'rv-photo')"):
            self.assertIn(item,page)
        req=test_vortex_web.PreviewTests().request
        self.assertEqual(req("/api/rivals/not-an-id")["status"],400)
        self.assertEqual(req("/api/rivals/179777",authenticated=False)["status"],401)

    def test_historical_squad_uses_requested_gw(self):
        boot = {"events": [{"id": 4, "finished": True}, {"id": 14, "is_current": True}],
                "elements": [{"id": i, "element_type": 3, "team": 1, "web_name": f"P{i}"} for i in range(1,16)],
                "teams": [{"id": 1, "code": 1, "short_name": "TST"}]}
        picks = {"picks": [{"element": i, "position": i, "multiplier": 2 if i == 1 else 1} for i in range(1,16)],
                 "active_chip": "bboost", "entry_history": {"points": 75, "event_transfers_cost": 4}}
        live = {"elements": [{"id": i, "stats": {"total_points": 5}} for i in range(1,16)]}
        with patch("rival_tracker.vx.bootstrap", new=AsyncMock(return_value=boot)), \
             patch("rival_tracker.vx.manager_entry", new=AsyncMock(return_value={"id": 179777, "name": "Rival"})), \
             patch("rival_tracker.vx.manager_picks", new=AsyncMock(return_value=picks)) as fetch, \
             patch("rival_tracker.vx.live_event", new=AsyncMock(return_value=live)), \
             patch.dict("rival_tracker.vx.CACHE_META", {"event/4/live/": 1}):
            d = asyncio.run(historical_snapshot(179777, 4))
            fetch.assert_awaited_once_with(179777, 4)
            self.assertEqual(d["pick_gw"], 4)
            self.assertEqual(d["players"][0]["contribution"], 10)
            self.assertEqual(d["live_net"], 71)
            self.assertEqual(len(d["players"]), 15)
            with self.assertRaises(ValueError):
                asyncio.run(historical_snapshot(179777, 15))

    def test_market_counters_are_not_invented(self):
        boot = {"events": [{"id": 14,"is_current": True}],
                "elements": [{"id": 7, "team": 1, "element_type": 3, "now_cost": 59, "transfers_in_event": 12345, "selected_by_percent": "3.5"}],
                "teams": [{"id": 1, "code": 1, "short_name": "TST"}]}
        with patch("rival_tracker.vx.bootstrap", new=AsyncMock(return_value=boot)):
            p = asyncio.run(market_snapshot())["players"][0]
        self.assertEqual(p["transfers_in_event"], 12345)
        self.assertIsNone(p["transfers_out_event"])
        self.assertEqual(p["price_tenths"], 59)

    def test_transfer_summary_raw_points_and_hits(self):
        pmap = {i: {"web_name": f"P{i}", "element_type": 3 if i <= 4 else 2} for i in range(1,7)}
        moves = [{"event":14,"element_out":1,"element_in":2},{"event":14,"element_out":3,"element_in":4},
                 {"event":13,"element_out":5,"element_in":6}]
        points = {1:3,2:16,3:5,4:1}
        d = transfer_summary(moves,14,pmap,{},points,2,4,None)
        self.assertEqual(d["delta"],5)
        self.assertEqual(len(d["rows"]),2)
        self.assertTrue(d["complete"])
        self.assertIsNone(transfer_summary(moves,14,pmap,{},points,3,4,None)["delta"])
        self.assertIsNone(transfer_summary(moves,14,pmap,{}, {1:3},2,4,None)["delta"])
        self.assertEqual(transfer_summary([],14,pmap,{}, {},0,0,None)["delta"],0)

    def test_transfer_summary_matches_positions(self):
        pmap = {1:{"element_type":2},2:{"element_type":3},3:{"element_type":3},4:{"element_type":2}}
        moves = [{"event":7,"element_out":1,"element_in":2},{"event":7,"element_out":3,"element_in":4}]
        rows = transfer_summary(moves,7,pmap,{}, {},2,0,"wildcard")["rows"]
        self.assertEqual([(r["out"]["type"],r["in"]["type"]) for r in rows],[(2,2),(3,3)])
        self.assertTrue(all(not r["matched"] for r in rows))

    def test_historical_route_validation(self):
        req = test_vortex_web.PreviewTests().request
        self.assertEqual(req("/api/rivals/179777/gw/39")["status"], 400)
        self.assertEqual(req("/api/rivals/179777/gw/4", authenticated=False)["status"], 401)
        self.assertEqual(req("/api/rivals-market", authenticated=False)["status"], 401)
        self.assertEqual(req("/api/rivals/179777/transfers/39")["status"], 400)
        self.assertEqual(req("/api/rivals/179777/transfers/14", authenticated=False)["status"], 401)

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
