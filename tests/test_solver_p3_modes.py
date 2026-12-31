"""Phase 3: real search against labelled synthetic official observations.
Only the acquisition adapters are mocked. No manager identities or live claims.
"""
import asyncio
from datetime import datetime, timedelta, timezone
import time
import os
import unittest
from unittest.mock import AsyncMock, patch

import FPL_VORTEX_9_1_0 as app
import solver_modes as modes
import vortex_agent
from test_ev_multiplan import _build_fixture_pool


def fixture():
    squad, pool = _build_fixture_pool()
    # Three mutually exclusive midfield choices with close projections. Distinct
    # cohort/league exposures and overall ownership make the policy consequential.
    from copy import deepcopy
    squad = deepcopy(squad); pool = squad[:]
    for p in squad:
        p["price_tenths"] = 50
        p["xmins"] = 90
        p["selected_by_percent"] = "60.0"
        xp = 1.0 if p["id"] == 8 else 7.0
        p["weeks"] = [{"gw": 17, "coverage":"complete", "xpts":xp, "xmins":90, "fixtures":[]}]
        p["next_xpts"] = p["horizon_xpts"] = xp
    for pid, xp, own, team in [(16,11.0,"65.0",14),(17,11.05,"40.0",15),(18,10.95,"4.0",16)]:
        p=deepcopy(squad[7]);p.update(id=pid,name=f"Fixture target {pid}",team_id=team,team=f"Team {team}",selected_by_percent=own)
        p["weeks"][0]["xpts"]=xp;p["next_xpts"]=p["horizon_xpts"]=xp
        pool.append(p)
    return squad,pool


class FakeOfficial:
    def __init__(self, pool, squad):
        self.CACHE_META={}
        self.base=[p["id"] for p in squad]
        self.players={p["id"]:{"id":p["id"],"element_type":p["element_type"],"team":p["team_id"],
                     "selected_by_percent":p["selected_by_percent"]} for p in pool}
        self.own_rank=2
        self.stale=False
        self.bad_picks=False
        self.invalid_ownership=False
        self.missing_picks=False
        self.now=datetime.now(timezone.utc)
        self.boot={"events":[{"id":16,"deadline_time":(self.now-timedelta(days=2)).isoformat(),"is_current":True},
                            {"id":17,"deadline_time":(self.now+timedelta(days=2)).isoformat(),"is_next":True}],
                   "elements":list(self.players.values())}

    def stamp(self,key):
        self.CACHE_META[key]=time.time()-(3600 if self.stale else 0)

    async def bootstrap(self):
        self.stamp("bootstrap-static/")
        return self.boot

    def maps(self,boot):
        return self.players,{}

    async def fpl_get(self,key,ttl=300):
        self.stamp(key)
        lid=int(key.split("/")[1])
        page=int(key.rsplit("=",1)[1])
        if lid==314:
            rows=[dict(entry=1000+50*(page-1)+i,rank=50*(page-1)+i+1,total=100) for i in range(50)]
        else:
            rows=[dict(entry=101,rank=1,total=120),dict(entry=99,rank=self.own_rank,total=100),
                  dict(entry=102,rank=3,total=95)]
        return {"league":{"id":lid},"standings":{"results":rows}}

    async def manager_entry(self,mid):
        self.stamp(f"entry/{mid}/")
        return {"id":mid,"leagues":{"classic":[{"id":222,"name":"Fixture league","entry_rank":self.own_rank}]}}

    async def manager_picks(self,mid,gw,ttl=300):
        self.stamp(f"entry/{mid}/event/{gw}/picks/")
        if self.missing_picks: raise OSError("unavailable")
        # Top 10K selected target 16; leading league rivals own 16 too.
        # Normal chase should favour a non-owned, higher-EV #17.
        squad=[16 if x==8 else x for x in self.base]
        if self.bad_picks: squad[0]=squad[1]
        return {"entry_history":{"event":gw},"picks":[{"element":pid,"position":i+1} for i,pid in enumerate(squad)]}

    async def manager_transfers(self,mid):
        self.stamp(f"entry/{mid}/transfers/")
        return [{"event":16,"element_in":16,"element_out":8}]


class SolverModesTests(unittest.TestCase):
    def setUp(self):
        self.squad,self.pool=fixture()
        self.vx=FakeOfficial(self.pool,self.squad)
        modes._ELITE_CACHE.clear()
        modes._NORMAL_CACHE.clear()

    def test_ownership_validation_and_freshness(self):
        req={}
        result=asyncio.run(modes.resolve(self.vx,"Template",req,17,self.pool))
        self.assertEqual(result["status"],"active",result)
        self.assertEqual(result["sample"],30)
        self.assertEqual(result["strata"],10)
        self.assertEqual(result["exposure"][16],1)
        self.assertEqual(sum(result["exposure"].values()),15)
        self.assertEqual(result["exposure"][18],0)
        modes._ELITE_CACHE.clear()
        self.vx.bad_picks=True
        self.assertEqual(asyncio.run(modes.resolve(self.vx,"Template",req,17,self.pool))["status"],"fallback")
        self.vx.bad_picks=False;self.vx.stale=True
        self.assertEqual(asyncio.run(modes.resolve(self.vx,"Template",req,17,self.pool))["status"],"fallback")

    def test_normal_membership_and_transfer_validation(self):
        r=asyncio.run(modes.resolve(self.vx,"Normal",{"planning_manager_id":99,"planning_league_id":222},17,self.pool))
        self.assertEqual(r["status"],"active",r)
        self.assertEqual(r["leader_gap"],20)
        self.assertEqual(r["sample"],2)
        self.assertEqual(r["recent_transfers"],2)
        self.assertEqual(r["policy"],"normal_chase_p3")
        self.assertEqual(asyncio.run(modes.resolve(self.vx,"Normal",{"planning_manager_id":99,"planning_league_id":666},17,self.pool))["status"],"fallback")
        self.vx.missing_picks=True
        modes._NORMAL_CACHE.clear() # simulate verified aggregate expiry
        self.assertEqual(asyncio.run(modes.resolve(self.vx,"Normal",{"planning_manager_id":99,"planning_league_id":222},17,self.pool))["status"],"fallback")

    def test_aggressive_verified_differential(self):
        r=asyncio.run(modes.resolve(self.vx,"Aggressive",{},17,self.pool))
        self.assertEqual(r["status"],"active",r)
        self.assertEqual(r["exposure"][18],.04)
        self.assertGreater(modes.utility(8,3,12,.04,"aggressive_p3"),8)
        for own in (.15,.4,1):
            self.assertEqual(modes.utility(8,3,12,own,"aggressive_p3"),8)
        self.assertEqual(modes.utility(0,3,12,.04,"aggressive_p3"),0)
        self.vx.players[18]["selected_by_percent"]=None
        self.assertEqual(asyncio.run(modes.resolve(self.vx,"Aggressive",{},17,self.pool))["status"],"fallback")

    def test_real_search_modes_distinct_and_unchanged_ev(self):
        req={"ids":[p["id"] for p in self.squad],"bank":0,"horizon":1,"free_transfers":1,
             "planning_manager_id":99,"planning_league_id":222,
             "custom_solver":{"solver_mode":"ev","max_hits":3,"min_xmins":0,"hit_value":2,"auto_chips":False}}
        out={}
        with patch.object(app,'planner_source_pool',new_callable=AsyncMock,return_value=(self.pool,17,1,{})), \
             patch.object(app,'bootstrap',self.vx.bootstrap), patch.object(app,'maps',self.vx.maps), \
             patch.object(app,'fpl_get',self.vx.fpl_get),patch.object(app,'manager_entry',self.vx.manager_entry), \
             patch.object(app,'manager_picks',self.vx.manager_picks),patch.object(app,'manager_transfers',self.vx.manager_transfers), \
             patch.object(app,'CACHE_META',self.vx.CACHE_META):
            for mode in modes.MODES:
                result=asyncio.run(app.planner_paths(dict(req,planning_mode=mode)))
                strategy=result["strategy"]
                self.assertEqual(strategy["status"],"active",strategy)
                self.assertEqual(strategy["mode"],mode)
                best=next(p for p in result["paths"] if p["id"]==result["recommended_path_id"])
                self.assertTrue(best["weeks"][0]["transfers"],result["decision"])
                self.assertEqual(best["hits"],0)
                self.assertEqual(best["horizon_score"],sum(w["score_net"] for w in best["weeks"]))
                self.assertEqual(result["eo_map"],{})
                out[mode]=best["weeks"][0]["transfers"][0]["in_id"]
                print("SOLVER_MODE_FIXTURE", mode, out[mode], best["horizon_score"])
        self.assertEqual(out,{"Template":16,"Normal":17,"Aggressive":18})

    def test_fallback_no_false_data(self):
        self.vx.stale=True
        r=asyncio.run(modes.resolve(self.vx,"Aggressive",{},17,self.pool))
        self.assertEqual(r["status"],"fallback")
        cfg=modes.auto_spec({"auto_chips":True,"forced_moves":[{"gw":17,"out_id":8,"in_id":18}],"hit_value":2},r,1)
        self.assertFalse(cfg["auto_chips"]);self.assertEqual(cfg["max_hits"],0)
        self.assertEqual(cfg["hit_value"],4);self.assertIn("forced_moves",cfg)

    def test_hit_chip_gates(self):
        def p(score,utility,hits=0,chip=""):
            return {"score":score,"decayed_objective":utility,"moves":[{"hits":hits,"active_chip":chip}]}
        zero=p(40,40);bad=p(40.5,99,1);good=p(42,45,1);bad_chip=p(40.2,99,0,"TC")
        strategy={}
        plans=modes.plan_gates({"top_plans":[bad,bad_chip,good,zero]},strategy)
        self.assertEqual(plans,[good,zero])
        self.assertEqual(strategy["comparison"]["no_hit_net_xpts"],40)
        with self.assertRaises(ValueError):
            modes.plan_gates({"top_plans":[bad]}, {})
        self.assertEqual(modes.plan_gates({"top_plans":[bad]}, {},forced_moves=True),[bad])

    @unittest.skipUnless(os.getenv("GITHUB_ACTIONS")=="true" and os.getenv("GITHUB_EVENT_NAME")=="pull_request",
                         "Live read-only official source probe runs on the PR runner")
    def test_official_source_smoke(self):
        """Read only official public aggregate observations. No personal IDs or
        picks printed. Network unavailability must yield a labelled fallback."""
        async def probe():
            try:
                boot=await app.bootstrap()
                modes._stamp(app,"bootstrap-static/",1800)
            except Exception as exc:
                print("P3_LIVE_SOURCE_UNAVAILABLE",type(exc).__name__)
                return
            gw=app.next_planning_gw(boot)
            pool=[{"id":p["id"],"selected_by_percent":p.get("selected_by_percent")} for p in boot.get("elements",[]) if type(p.get("id")) is int]
            self.assertTrue(pool)
            for mode in ("Template","Aggressive"):
                r=await modes.resolve(app,mode,{},gw,pool)
                self.assertIn(r["status"],("active","fallback"))
                if r["status"]=="active":
                    self.assertTrue(all(0<=v<=1 for v in r["exposure"].values()))
                    if mode=="Template":
                        self.assertGreaterEqual(r["sample"],modes.MIN_ELITE_SAMPLE)
                        self.assertGreaterEqual(r["strata"],modes.MIN_ELITE_STRATA)
                        self.assertAlmostEqual(sum(r["exposure"].values()),15)
                    print("P3_LIVE_SOURCE",mode,r["status"],"GW",gw,"sample",r["sample"],"strata",r.get("strata"),"published",r.get("published_gw"))
                else:
                    self.assertFalse(r["exposure"])
                    self.assertTrue(r["note"])
                    print("P3_LIVE_SOURCE",mode,"fallback",r["note"])
        asyncio.run(probe())


if __name__=="__main__":unittest.main()
