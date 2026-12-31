"""Phase 4 contract and mathematical regression gates (synthetic inputs)."""
import asyncio
import copy
import itertools
import math
import time
import unittest
from unittest.mock import patch
from pathlib import Path
import json
import subprocess
import sys

import solver_math as sm
import solver_modes as modes
import vortex_agent
from decision_optimizer import score_realized_lineup
from test_solver_p3_modes import fixture,FakeOfficial

class SolverP4Math(unittest.TestCase):
    def test_canonical_forecast_and_no_double_count(self):
        p={"id":7,"price_tenths":50,"weeks":[{"gw":19,"coverage":"complete","xpts":4.,
           "xmins":72.,"appearance_probability":.8,"fixtures":[{"fixture_id":1,"xpts":4.,"xmins":72.,"fdr":4}]}]}
        self.assertTrue(sm.validate_pool([p],1,19))
        before=copy.deepcopy(p)
        self.assertEqual(sm.utility(p,0,{},"fallback_p3"),4.)
        self.assertEqual(p,before)
        p["weeks"][0]["fixtures"].append(dict(p["weeks"][0]["fixtures"][0]))
        with self.assertRaisesRegex(ValueError,"duplicate canonical fixture"):
            sm.validate_pool([p],1,19)
        p=before
        p["weeks"][0]["xpts"]=4.1
        with self.assertRaisesRegex(ValueError,"forecasts disagree"):
            sm.validate_pool([p],1,19)

    def test_probability_semantics_blank_dgw_unknown(self):
        self.assertEqual(sm.appearance({"coverage":"blank","xmins":0}),0.)
        self.assertIsNone(sm.appearance({"coverage":"complete","xmins":55,"fixtures":[]}))
        week={"coverage":"complete","xmins":120,"appearance_probability":.95,
              "fixtures":[{"appearance_probability":.8},{"appearance_probability":.7}]}
        self.assertEqual(sm.appearance(week),.95)
        self.assertIsNone(sm.appearance(dict(week,appearance_probability=.4)))
        self.assertIsNone(sm.appearance(dict(week,appearance_probability=None)))
        self.assertIsNone(sm.appearance({"coverage":"complete","xmins":40,
              "minutes_bins":{"0":.2,"1-59":.6,"60-89":.1,"90":.1},"appearance_probability":.5}))

    def test_legal_bench_captain_exact_against_independent_worlds(self):
        squad,_=fixture()
        # All known marginals, five uncertain appearance events; enumerate the
        # same worlds independently through the official-rule realized scorer.
        uncertain={3:.5,8:.7,10:.8,13:.6,15:.4}
        for p in squad:
            ap=uncertain.get(p["id"],1.)
            p["weeks"][0].update(xmins=90*ap,appearance_probability=ap,
                                  xpts=round((2.+p["id"]/10)*ap,4))
        pos={p["id"]:p["element_type"] for p in squad}
        for chip in ("","BB","TC"):
            lu=sm.lineup(squad,0,chip=chip)
            xi=[p["id"] for p in lu["starters"]];bench=[p["id"] for p in lu["bench"]]
            cap=lu["captain"]["id"];vice=lu["vice"]["id"]
            self.assertEqual(len(set(xi+bench)),15)
            score=0.
            for bits in itertools.product((0,1),repeat=len(uncertain)):
                plays=dict(zip(uncertain,bits));weight=math.prod(uncertain[i] if b else 1-uncertain[i] for i,b in plays.items())
                outcomes={}
                for p in squad:
                    pid=p["id"];ap=uncertain.get(pid,1.)
                    outcomes[pid]=(90,p["weeks"][0]["xpts"]/ap) if plays.get(pid,1) else (0,0.)
                score+=weight*score_realized_lineup(xi,bench,cap,vice,pos,outcomes,chip)
            self.assertAlmostEqual(lu["score"],score,places=2)
            if chip=="BB":self.assertEqual(lu["autosub_ev"],0.)
        # All-certain captaincy should be one extra set of unconditional points.
        for p in squad:p["weeks"][0].update(xmins=90,appearance_probability=1.)
        lu=sm.lineup(squad,0)
        self.assertAlmostEqual(lu["score"],sum(x["weeks"][0]["xpts"] for x in lu["starters"])+lu["captain"]["weeks"][0]["xpts"],places=2)

    def test_distribution_and_scenario_validation(self):
        from types import SimpleNamespace
        squad,_=fixture()
        p=squad[0];w=p["weeks"][0]
        row={"gameweek_expected_points":w["xpts"],"expected_minutes":w["xmins"],
             "points_std":2.,"p90_points":9.,"distribution_status":"model_implied_uncalibrated"}
        sm.attach_distribution([p],SimpleNamespace(published_rows={(p["id"],w["gw"]):row}))
        self.assertEqual(w["solver_distribution"]["std"],2.)
        changed=copy.deepcopy(p);changed["weeks"][0]["solver_distribution"]=None;changed["weeks"][0]["xpts"]+=1
        sm.attach_distribution([changed],SimpleNamespace(published_rows={(p["id"],w["gw"]):row}))
        self.assertIsNone(changed["weeks"][0]["solver_distribution"])
        for p in squad:
            p["weeks"][0]["scenarios"]=[{"scenario_id":"a","weight":.25,"minutes":90,"points":2.},
                 {"scenario_id":"b","weight":.75,"minutes":90,"points":6.}]
        worlds,weights=sm.matched_worlds(squad,0)
        self.assertEqual(weights,[.25,.75]);self.assertEqual(len(worlds),2)
        lu=sm.lineup(squad,0)
        week=dict(gw=17,starters=lu["starters"],bench=lu["bench"],captain_id=lu["captain"]["id"],
                  vice_id=lu["vice"]["id"],hits=0,active_chip="")
        report=sm.scenario_analysis(squad,[{"id":"hold","weeks":[week]},{"id":"action","weeks":[dict(week,hits=1)]}],1)
        self.assertFalse(report["calibrated"])
        self.assertEqual(report["comparisons"][0]["net_scenario_ev"],-4.)
        self.assertIsNone(report["comparisons"][0]["calibrated_probability"])
        squad[0]["weeks"][0]["scenarios"].reverse()
        self.assertIsNone(sm.matched_worlds(squad,0))
        squad[0]["weeks"][0]["scenarios"].reverse()
        squad[0]["weeks"][0]["availability_factor"]=.5
        self.assertIsNone(sm.matched_worlds(squad,0))

    def test_automatic_values_and_sensitivity(self):
        s,p=fixture()
        st={"policy":"normal_chase_p3","status":"active"}
        cfg=modes.auto_spec({"hit_value":8,"gamma":.1},st,1)
        a=sm.parameters(cfg,st,p,[x["id"] for x in s],{x["id"]:50 for x in s},0,1,1)
        b=sm.parameters(cfg,st,p,[x["id"] for x in s],{x["id"]:50 for x in s},0,1,1,locked=[x["id"] for x in s])
        self.assertEqual(a["hit_value"],4.)
        self.assertNotEqual(a["ft_value"],b["ft_value"])
        self.assertFalse(a["use_calibration"])
        self.assertEqual(sm.sensitivity([{"id":"hold","weeks":[{"gw":17,"score_net":40,"ft_after":2}]},
             {"id":"move","weeks":[{"gw":17,"score_net":41,"ft_after":1}]}])["status"],"sensitive")

    def test_normal_cache_scope_and_expiry(self):
        class Counting(FakeOfficial):
            def __init__(self,*args):super().__init__(*args);self.calls=0
            async def manager_entry(self,*a,**kw):self.calls+=1;return await super().manager_entry(*a,**kw)
            async def manager_picks(self,*a,**kw):self.calls+=1;return await super().manager_picks(*a,**kw)
            async def manager_transfers(self,*a,**kw):self.calls+=1;return await super().manager_transfers(*a,**kw)
            async def fpl_get(self,*a,**kw):self.calls+=1;return await super().fpl_get(*a,**kw)
        squad,pool=fixture();vx=Counting(pool,squad)
        modes._NORMAL_CACHE.clear()
        req={"planning_manager_id":99,"planning_league_id":222}
        r=asyncio.run(modes.resolve(vx,"Normal",req,17,pool));self.assertEqual(r["status"],"active",r)
        cold=vx.calls;self.assertGreater(cold,0)
        r2=asyncio.run(modes.resolve(vx,"Normal",req,17,pool));self.assertEqual(r2,r)
        self.assertEqual(vx.calls,cold)
        self.assertEqual(asyncio.run(modes.resolve(vx,"Normal",dict(req,planning_league_id=666),17,pool))["status"],"fallback")
        # Expire aggregate while preserving genuine source freshness.
        for k,(t,v) in list(modes._NORMAL_CACHE.items()):modes._NORMAL_CACHE[k]=(t-121,v)
        vx.missing_picks=True
        self.assertEqual(asyncio.run(modes.resolve(vx,"Normal",req,17,pool))["status"],"fallback")
        print("P4_NORMAL_CACHE_ADAPTER_CALLS cold",cold,"warm",0)
        modes._NORMAL_CACHE.clear()

    def test_all_mode_manual_chips_replay(self):
        import FPL_VORTEX_9_1_0 as app
        squad,pool=fixture()
        ids=[p["id"] for p in squad];sold={i:50 for i in ids}
        eo={p["id"]:float(p["selected_by_percent"])/100 for p in pool}
        for p in pool:p["weeks"]=[dict(p["weeks"][0],gw=g) for g in (17,18,19)]
        for mode in ("template_p3","normal_chase_p3","aggressive_p3"):
            for chip in ("FH","WC","TC","BB"):
                result=vortex_agent.plan_multi_gw_transfers(pool,ids,bank=0,horizon=2,ft_start=2,
                    rank_mode=mode,eo_map=eo,sale_prices=sold,chip_plan={chip:17},ev_mode=True)
                self.assertNotIn("error",result)
                self.assertEqual(result["moves"][0]["active_chip"],chip)
                path=app._planner_path(pool,ids,0,2,sold,result,"chip","audit","audit",2,
                    canonical_policy=True,util_fn=lambda p,i:vortex_agent.transfer_utility(p,i,eo,mode))
                self.assertAlmostEqual(path["horizon_score"],result["score"],places=2)
                if chip in ("FH","WC"):
                    self.assertEqual(path["weeks"][0]["ft_after"],2)
                    self.assertEqual(path["weeks"][0]["hits"],0)
        print("P4_MANUAL_CHIP_REPLAYS 12")

    def test_solver_defers_unrelated_history_and_fdr(self):
        import FPL_VORTEX_9_1_0 as app
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        squad,pool=fixture()
        for p in pool:p.update(source_ref="fixture-edition",forecast_at="fixture")
        vx=FakeOfficial(pool,squad)
        vx.stamp("fixtures/")
        edition=SimpleNamespace(source_ref="fixture-edition",published_rows={},stale_diagnostic=None)
        with patch.object(app,"bootstrap",vx.bootstrap),patch.object(app,"fixtures",new_callable=AsyncMock,return_value=[]), \
             patch.object(app,"CACHE_META",vx.CACHE_META),patch.object(app,"current_candidate",return_value=edition), \
             patch.object(app,"build_pool",new_callable=AsyncMock,return_value=(pool,{}, {},17)) as build, \
             patch.object(app,"team_matrix",new_callable=AsyncMock) as matrix, \
             patch.object(app,"season_player_actuals",new_callable=AsyncMock) as history:
            _,gw,h,info=asyncio.run(app.planner_source_pool(1,{},[p["id"] for p in squad],solver_only=True))
        self.assertEqual((gw,h),(17,1))
        build.assert_awaited_once()
        matrix.assert_not_awaited();history.assert_not_awaited()
        self.assertIsNone(info["shared_matrix"])
        print("P4_SOLVER_DEFERRED_MATRIX_HISTORY 0 0")

    def test_all_mode_horizons_replay(self):
        # Actual solver search, no mocked business logic. Bounded search can
        # select a different valid route under time caps; assert invariants not
        # machine-speed-sensitive exact route signatures.
        root=Path(__file__).resolve().parents[1]
        raw=subprocess.check_output([sys.executable,str(root/'scripts/solver_p4_baseline.py')],cwd=root,timeout=240)
        out=json.loads(raw)
        self.assertEqual({(r["mode"],r["horizon"]) for r in out},
                         set(itertools.product(modes.MODES,range(1,11))))
        self.assertTrue(all(len(r["transfer_weeks"])==r["horizon"] and math.isfinite(r["score"])
            and r["bank"]>=0 and r["hits"]==sum(w["hit"] for w in r["transfer_weeks"]) for r in out))
        self.assertTrue(all(abs(r["score"]-sum(w["score"] for w in r["transfer_weeks"]))<.011 for r in out))
        print("P4_MODE_HORIZON_CASES",len(out))

if __name__=="__main__":unittest.main()
