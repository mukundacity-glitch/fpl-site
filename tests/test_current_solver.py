"""Production adapter verification: official inputs, source checks, same scorer and UI contract."""
import asyncio,copy,gzip,json,os,unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch,AsyncMock
from team_state import free_transfers_at_deadline,apply_selling_values,pending_transfers,selling_price
from decision_optimizer import Policy,State,sensitivity_search,score_squad
import vortex_math_bridge as bridge
import FPL_VORTEX_9_1_0 as app

def fixture():
    positions=[1]*2+[2]*5+[3]*5+[4]*3
    def mk(i,pos,points=3,price=50):
        return dict(id=i,name=str(i),team_id=(i-1)//3+1,element_type=pos,price_tenths=price,xmins=90,next_xpts=points,horizon_xpts=points*2,
                    source_ref="a"*40,forecast_at="2026-12-24T23:00:00Z",
                    weeks=[dict(gw=17+k,coverage="complete",xpts=points,xmins=90,fixtures=[]) for k in range(2)])
    players=[mk(i+1,pos) for i,pos in enumerate(positions)]
    players[0]=mk(1,1,5);players[1]=mk(2,1,1);players[12]=mk(13,4,8)
    return players,mk

class CurrentSolver(unittest.TestCase):
    def test_official_ft_and_chip_retention(self):
        transfers=[0,0,0,2,1,0,0,1,2,0,1,1,2,2,0,2]
        h={"current":[dict(event=i+1,event_transfers=n,event_transfers_cost=4 if i==13 else 0) for i,n in enumerate(transfers)],"chips":[dict(event=i,name=c) for i,c in [(1,"bboost"),(3,"freehit"),(4,"3xc"),(7,"wildcard")]]}
        self.assertEqual(free_transfers_at_deadline(h,17),1)
        self.assertIsNone(free_transfers_at_deadline(h,18))
        h["current"][13]["event_transfers_cost"]=0
        self.assertIsNone(free_transfers_at_deadline(h,17))
    def test_sale_values_and_freehit_not_permanent(self):
        h={"chips":[{"name":"freehit","event":3}]}
        ts=[dict(event=3,element_in=1,element_out=8,element_in_cost=77,time="2026-09-01T00:00:00Z"),
            dict(event=2,element_in=1,element_out=9,element_in_cost=75,time="2026-08-24T00:00:00Z")]
        p=[{"id":1,"price_tenths":78},{"id":2,"price_tenths":50}]
        apply_selling_values(p,{},ts,h,16)
        self.assertEqual(p[0]["selling_price_tenths"],76)
        self.assertIsNone(p[1]["selling_price_tenths"])
        self.assertTrue(pending_transfers([{"event":17}],17))
        self.assertEqual(selling_price(75,72),72)
    def test_policy_constraints_survive_sensitivity(self):
        items,mk=fixture();extra=mk(16,4,15)
        p=Policy(items+[extra],1,width=2,locked=[13,14,15])
        r=sensitivity_search(p,[i["id"] for i in items],0,1,{})
        self.assertEqual(r["decision"]["verdict"],"ROLL")
        self.assertEqual(len(r["decision"]["sensitivity"]["trials"]),6)
        p=Policy(items+[extra],1,width=2,banned=[16])
        self.assertEqual(sensitivity_search(p,[i["id"] for i in items],0,1,{})["decision"]["verdict"],"ROLL")
    def test_close_call_and_reserve_keeper_floor(self):
        items,mk=fixture()
        p=Policy(items+[mk(16,4,4.4)],1,width=3)
        res=sensitivity_search(p,[x["id"] for x in items],0,1,{})
        self.assertEqual(res["decision"]["verdict"],"ROLL")
        q=Policy(items+[mk(16,1,5.5)],1,width=3)
        st=State(tuple(x["id"] for x in items),0,5,tuple((x["id"],x["price_tenths"]) for x in items),frozenset(),0)
        self.assertIsNone(q._transition(st,0,((2,16),)))
    def test_current_api_selects_research_path_and_preserves_zero_ft(self):
        items,mk=fixture()
        with patch.object(app,"planner_source_pool",new_callable=AsyncMock,return_value=(items,17,2,{})),patch.object(app.vortex_agent,"build_eo_map",return_value={"eo":{},"source":"missing"}):
            result=asyncio.run(app.planner_paths({"ids":[p["id"] for p in items],"bank":0,"horizon":2,"free_transfers":0,"custom_solver":{"max_hits":0,"min_xmins":55,"search_horizon":2},"used":None}))
        self.assertEqual(result["recommended_path_id"],"custom-solver")
        self.assertEqual(result["decision"]["verdict"],"ROLL")
        self.assertEqual(result["paths"][1]["weeks"][0]["ft_before"],0)
        self.assertIsNone(result["paths"][1]["mc_gw1"])
        self.assertAlmostEqual(result["paths"][1]["weeks"][0]["score"],app.lineup_for_week(items,0)["score"],delta=.006)
    def test_atomic_replay_and_keeper_bench(self):
        items,mk=fixture();a=mk(16,2,5,60);b=mk(17,3,5,40);a["team_id"]=3;b["team_id"]=2;items[7]["team_id"]=3
        plan={"moves":[{"gw_offset":0,"moves":[{"out_id":4,"in_id":16},{"out_id":8,"in_id":17}]}]}
        r=app._planner_path(items+[a,b],[p["id"] for p in items],0,2,{},plan,"Test","test","balanced",1,counted_policy=True)
        self.assertEqual(r["weeks"][0]["bank"],0);self.assertEqual(len(r["weeks"][0]["transfers"]),2)
    def test_hosted_html_adapter_keeps_current_solver_overlay(self):
        import vortex_web
        html=vortex_web.web_html()
        self.assertIn("/api/planner-paths",html)
        self.assertIn("decision_engine:'vortex-counted-v2'",html)
        self.assertIn("data.recommended_path_id",html)
        self.assertGreater(len(html),500000)
    def test_published_tables_do_not_require_engine_pin(self):
        from datetime import datetime, timezone
        import gzip, hashlib, json
        deadline = "2026-12-26T11:00:00Z"
        tables = {
            "player_gameweek": [{"player_id": 1, "team_id": 1, "gameweek": 17, "coverage": "complete",
                                 "gameweek_expected_points": 4.2, "expected_minutes": 82.0,
                                 "expected_goals": 0.2, "expected_assists": 0.1,
                                 "p_min_0": 0.05, "p_min_1_59": 0.10, "p_min_60_89": 0.25, "p_min_90": 0.60}],
            "player_fixture": [{"player_id": 1, "team_id": 1, "gameweek": 17, "fixture_id": 163,
                                "fixture_expected_points": 4.2, "expected_minutes": 82.0,
                                "expected_goals": 0.2, "expected_assists": 0.1,
                                "appearance_probability": 0.95, "sixty_minute_probability": 0.85,
                                "appearance_points": 1.9, "goal_points": 0.8, "assist_points": 0.3,
                                "clean_sheet_points": 0.2, "save_points": 0.0, "bonus_points": 0.2,
                                "defcon_points": 0.1, "negative_event_deductions": -0.05,
                                "player_clean_sheet_probability": 0.27}],
            "team_fixture": [{"fixture_id": 163, "gameweek": 17, "home_team_id": 1, "away_team_id": 2,
                              "kickoff_time": "2026-12-26T15:00:00Z",
                              "model_lambda_home": 1.4, "model_lambda_away": 1.1,
                              "attack_fdr_home": 2.5, "defence_fdr_home": 3.1, "overall_fdr_home": 2.8,
                              "attack_fdr_away": 3.4, "defence_fdr_away": 2.7, "overall_fdr_away": 3.05,
                              "home_clean_sheet_probability": 0.33, "away_clean_sheet_probability": 0.25,
                              "home_win_probability": 0.45, "draw_probability": 0.27, "away_win_probability": 0.28}],
        }
        doc = {"metadata": {"scope": "fresh_draft_forecast_no_model_promotion", "season": "2026-27",
                            "start_gameweek": 17, "through_gameweek": 38,
                            "calculated_at": "2026-12-25T14:34:06.926661+00:00", "target_deadline": deadline,
                            "provider_commit": "7d8f6d2029b9214e6f3009a0c12f40b45f716dac",
                            "selected_math": {"player_forecast": "VORTEX-V3"},
                            "official_source_sha256": {"bootstrap-static/": "a"*64},
                            "settled_history_gameweeks": list(range(1, 17))},
               "tables": tables}
        raw = json.dumps(doc, separators=(",", ":")).encode()
        receipt = {"schema_version": 1, "scope": "verified_live_draft_no_consumer_activation",
                   "forecast_sha256": hashlib.sha256(raw).hexdigest(), "season": "2026-27",
                   "start_gameweek": 17, "through_gameweek": 38,
                   "calculated_at": doc["metadata"]["calculated_at"], "target_deadline": deadline,
                   "provider_commit": doc["metadata"]["provider_commit"],
                   "engine_commit": "a76a415d91d087a77c656cf3ba59ff39dd625295",
                   "source_sha256": doc["metadata"]["official_source_sha256"],
                   "selected_math": doc["metadata"]["selected_math"],
                   "rows": {k: len(v) for k, v in tables.items()}}
        bootstrap = {"events": [{"id": 1, "deadline_time": "2026-08-15T10:00:00Z"},
                                {"id": 17, "deadline_time": deadline}],
                     "teams": [{"id": 1, "code": 3}, {"id": 2, "code": 7}],
                     "elements": [{"id": 1, "code": 11, "team": 1, "element_type": 1, "status": "a"}]}
        fixtures = [{"id": 163, "event": 17, "team_h": 1, "team_a": 2,
                     "kickoff_time": "2026-12-26T15:00:00Z", "started": False, "finished": False}]
        edition = bridge.open_candidate(forecast=gzip.compress(raw), forecast_receipt=receipt,
                                        source_ref="d"*40, bootstrap=bootstrap, fixtures=fixtures,
                                        now=datetime(2026, 12, 25, 15, 30, tzinfo=timezone.utc))
        row = edition.project(1, 17)
        self.assertIsNotNone(row["xpts"])
        self.assertEqual(row["coverage"], "complete")
    @unittest.skipUnless(os.environ.get("VORTEX_TEST_FIXTURES"),"fixture not provided")
    def test_real_pinned_edition(self):
        root=Path(os.environ["VORTEX_TEST_FIXTURES"])
        raw=(root/"independent_data/archive/latest.json.gz").read_bytes()
        doc=json.loads(gzip.decompress(raw));receipt=json.loads((root/"exports/metrics_current/receipt.json").read_text())
        clock=max(datetime.fromisoformat(doc["source_snapshot_at"]),datetime.fromisoformat(receipt["calculated_at"]))
        edition=bridge.open_candidate(archive=raw,archive_receipt=json.loads((root/"independent_data/archive/status.json").read_text()),forecast=(root/"exports/metrics_current/current-predictions.json.gz").read_bytes(),forecast_receipt=receipt,source_ref="1f1b4d1d93526e71b0f4cff01a5e242b2757afc5",bootstrap=doc["bootstrap"],fixtures=doc["fixtures"],now=clock)
        self.assertEqual(edition.gameweek,receipt["start_gameweek"])
        self.assertTrue(any(edition.project(p["id"],edition.gameweek)["coverage"]=="complete" for p in doc["bootstrap"]["elements"]))

if __name__=="__main__":unittest.main()
