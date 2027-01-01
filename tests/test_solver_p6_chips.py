"""Phase 6: legal schedules and paired actual-engine replay (synthetic inputs)."""
import asyncio
from pathlib import Path
import subprocess
from copy import deepcopy
import unittest
from unittest.mock import AsyncMock, patch

import FPL_VORTEX_9_1_0 as app
import solver_chips as chips
import solver_math
import vortex_agent as engine
from test_solver_p3_modes import fixture, FakeOfficial

EMPTY={c:[] for c in chips.CHIPS}
MODES=("template_p3","normal_chase_p3","aggressive_p3")


def pool_for(start, horizon):
    squad,pool=fixture()
    for p in pool:
        p["weeks"]=[dict(p["weeks"][0],gw=start+i) for i in range(horizon)]
        p["horizon_xpts"]=sum(w["xpts"] for w in p["weeks"])
    return squad,pool


def mark_double(p,wi):
    w=p["weeks"][wi];xp=w["xpts"]
    w.update(xmins=180,appearance_probability=1.,fixtures=[
        {"fixture_id":1001,"xmins":90,"xpts":xp/2,"appearance_probability":1.},
        {"fixture_id":1002,"xmins":90,"xpts":xp/2,"appearance_probability":1.}])


def mark_blank(p,wi):
    p["weeks"][wi].update(coverage="blank",xpts=0.,xmins=0.,fixtures=[])


def auto(squad,pool,used,mode="template_p3",**kw):
    ids=[p["id"] for p in squad]
    return engine.plan_with_auto_chips(pool,ids,0,horizon=len(pool[0]["weeks"]),
           sale_prices={i:50 for i in ids},ft_start=1,max_hits=0,
           used=used,rank_mode=mode,eo_map={},**kw)


class IntelligentChipTests(unittest.TestCase):
    def test_manual_both_pools_order_and_conflicts(self):
        hist,_=chips.history_context({"WC":[5],"FH":[8],"BB":[],"TC":[]},19)
        self.assertEqual(chips.legal_schedule({"TC_2":20,"TC":19},[19,20],hist),{"TC":19,"TC_2":20})
        for raw,gws,pattern in [
            ({"FH_2":20,"FH":19},[19,20],"consecutive|not available"),
            ({"TC":19,"BB":19},[19,20],"not available"),
            ({"WC":19},[19,20],"not available"),
            ({"TC":21},[19,20],"not available"),
            ({"TC":20,"TC_2":21},[19,20,21],"not available"),
            ({"X":20},[19,20],"Unknown"),
            ({"TC":True},[19,20],"not available")]:
            with self.subTest(raw=raw),self.assertRaisesRegex(ValueError,pattern):
                chips.legal_schedule(raw,gws,hist)
        self.assertEqual(chips.legal_schedule({"WC":20},[19,20],hist),{"WC":20})
        prev,_=chips.history_context({"WC":[],"FH":[19],"BB":[],"TC":[]},20)
        with self.assertRaisesRegex(ValueError,"consecutive"):
            chips.legal_schedule({"FH":20},[20,21],prev)
        self.assertEqual(chips.legal_schedule({"FH":21},[20,21],prev),{"FH":21})
        with self.assertRaisesRegex(ValueError,"permanent transfer"):
            chips.legal_schedule({"FH":21},[20,21],prev,forced_moves=[{"gw":21}])
        with self.assertRaisesRegex(ValueError,"not available"):
            chips.legal_schedule({"WC":20},[20,21],prev,opening_blocked=True)

    def test_history_active_and_unknown(self):
        self.assertEqual(chips.history_context(None,19),(None,None))
        history,active=chips.history_context([{"name":"3xc","event":19}],19)
        self.assertEqual(active,"TC")
        self.assertEqual(chips.legal_schedule({},[19,20],history,active=active),{"TC":19})
        with self.assertRaisesRegex(ValueError,"already active"):
            chips.legal_schedule({"BB":19},[19,20],history,active=active)
        with self.assertRaisesRegex(ValueError,"future"):
            chips.history_context({"WC":[20],"FH":[],"BB":[],"TC":[]},19)
        with self.assertRaisesRegex(ValueError,"post-chip"):
            chips.history_context([{"name":"freehit","event":19}],19)

    def assert_route_legal(self,squad,pool,result,used,mode):
        self.assertNotIn("error",result,result)
        ids=[p["id"] for p in squad];pby={p["id"]:p for p in pool};gws=[w["gw"] for w in pool[0]["weeks"]]
        history,_=chips.history_context(used,gws[0])
        for route in result["top_plans"]:
            cmap=route["chip_plan"]
            self.assertEqual(chips.legal_schedule(cmap,gws,history),cmap)
            path=app._planner_path(pool,ids,0,1,{i:50 for i in ids},route,"audit","fixture","audit",len(gws),
                                  chip_plan=cmap,canonical_policy=True,
                                  util_fn=lambda p,j:engine.transfer_utility(p,j,{},mode))
            self.assertAlmostEqual(route["score"],path["horizon_score"],places=2)
            opening=set(ids);ft=1
            for w in path["weeks"]:
                self.assertTrue(app.valid_squad([pby[p["id"]] for p in w["all_players"]]))
                self.assertGreaterEqual(w["bank"],0)
                self.assertEqual(w["ft_before"],ft)
                self.assertAlmostEqual(w["score_net"],w["score"]-4*w["hits"],places=2)
                if w["active_chip"] in ("FH","WC"):
                    self.assertEqual(w["hits"],0)
                    self.assertEqual(w["ft_after"],ft)
                if w["active_chip"]!="FH":
                    opening={p["id"] for p in w["all_players"]}
                ft=w["ft_after"]
            self.assertEqual(set(path["final_ids"]),opening)

    def test_expiry_compares_chips_and_reserves_new_pool_all_modes(self):
        for mode in MODES:
            s,p=pool_for(19,2)
            out=auto(s,p,deepcopy(EMPTY),mode)
            self.assert_route_legal(s,p,out,EMPTY,mode)
            self.assertTrue(out["chip_plan"],out["chip_analysis"])
            self.assertEqual(set(out["chip_plan"].values()),{19})
            self.assertGreater(out["score"],out["best_no_chip"]["score"])
            self.assertTrue(all(w["status"]=="reserved" for w in out["chip_analysis"]["windows"] if w["half"]==2))
            self.assertIn({},out["auto_chip_candidates"])

    def test_all_modes_and_horizons_with_expiry(self):
        used={"WC":[16],"FH":[17],"BB":[],"TC":[]}
        for mode in MODES:
            for h in range(1,11):
                with self.subTest(mode=mode,horizon=h):
                    s,p=pool_for(19,h)
                    # Fixed 15-player pool isolates chip timing from wall-clock search.
                    result=auto(s,s,used,mode)
                    self.assert_route_legal(s,s,result,used,mode)
                    self.assertEqual(len(result["moves"]),h)
                    self.assertEqual(list(result["chip_plan"].values()),[19])
                    self.assertGreater(result["score"],result["best_no_chip"]["score"])

    def test_unknown_history_and_short_horizon_do_not_spend(self):
        for used in (None,deepcopy(EMPTY)):
            s,p=pool_for(23,2)
            for q in p:
                if q["id"]>=16:
                    for w in q["weeks"]:w["xpts"]=7.
            out=auto(s,p,used)
            self.assertNotIn("error",out,out)
            self.assertFalse(out["chip_plan"])
            self.assertEqual(out["auto_chip_candidates"],[{}])
            self.assertEqual(out["chip_analysis"]["status"],"history_missing" if used is None else "bounded_comparison")

    def test_verified_double_tc_within_nonexpiring_pool(self):
        s,p=pool_for(23,2)
        for q in p:
            if q["id"]==9:
                q["weeks"][1]["xpts"]=22.
                mark_double(q,1)
        used={"WC":[20],"FH":[21],"BB":[22],"TC":[]}
        out=auto(s,p,used)
        self.assert_route_legal(s,p,out,used,"template_p3")
        self.assertEqual(out["chip_plan"],{"TC":24})
        self.assertGreater(out["score"],out["best_no_chip"]["score"])
        self.assertEqual(out["moves"][1]["active_chip"],"TC")

    def test_fh_on_verified_blank_reverts_and_maintains_ft(self):
        s,p=pool_for(23,2)
        # Three starting midfielders blank; three replacement mids are affordable,
        # but only one ordinary free transfer is available.
        for q in s:
            if q["id"] in (8,9,10,11,12):mark_blank(q,0)
        for q in p:
            if q["id"]>=16:
                q["weeks"][0]["xpts"]=15.
                q["weeks"][1]["xpts"]=0.;q["weeks"][1]["xmins"]=0.
        used={"WC":[20],"FH":[],"BB":[21],"TC":[22]}
        out=auto(s,p,used)
        self.assert_route_legal(s,p,out,used,"template_p3")
        self.assertEqual(out["chip_plan"],{"FH":23},out["chip_analysis"])
        first,next_week=out["moves"]
        self.assertEqual(first["ft_before"],first["ft_after"])
        self.assertGreater(len(first["moves"]),1)
        self.assertTrue(set(first["squad_ids"])-set(next_week["squad_ids"]))
        self.assertEqual(next_week["ft_before"],first["ft_after"])

    def test_wc_structural_rebuild_permanent_and_no_hit(self):
        s,p=pool_for(23,3)
        for q in s:
            if q["id"] in (8,9,10): 
                for w in q["weeks"]: w["xpts"]=1.
        for q in p:
            if q["id"]>=16:
                for w in q["weeks"]:w["xpts"]=20.
        used={"WC":[],"FH":[20],"BB":[21],"TC":[22]}
        out=auto(s,p,used)
        self.assert_route_legal(s,p,out,used,"template_p3")
        self.assertEqual(out["chip_plan"],{"WC":23},out["chip_analysis"])
        first=out["moves"][0]
        self.assertGreaterEqual(len(first["moves"]),3)
        self.assertGreaterEqual(out["score"]-out["best_no_chip"]["score"],8.)
        self.assertTrue(set(first["squad_ids"])<=set(out["final_ids"]))

    def test_no_auto_free_chip_after_completed_and_manual_permanent_constraint(self):
        s,p=pool_for(19,1)
        out=auto(s,p,EMPTY,block_opening_free_chip=True)
        self.assertTrue(all(not any(k in ("FH","WC") for k in plan)
                            for plan in out["auto_chip_candidates"]))
        r=engine.plan_multi_gw_transfers(p,[q["id"] for q in s],0,horizon=1,
                 ft_start=1,rank_mode="template_p3",ev_mode=True,
                 chip_plan={"FH":19},forced_moves=[dict(gw=19,out_id=8,in_id=16)])
        self.assertIn("permanent",r["error"])

    def test_screening_schedule_beam_never_duplicates_or_plays_consecutive_fh(self):
        hist,_=chips.history_context(EMPTY,18)
        rows=[dict(gw=g,chip=c,gain=10 if c=="FH" else 5)
              for g in (18,19,20,21) for c in chips.CHIPS]
        plans=chips.candidate_schedules(rows,[18,19,20,21],hist)
        self.assertLessEqual(len(plans),chips.MAX_SCHEDULES)
        for plan in plans:
            self.assertEqual(chips.legal_schedule(plan,[18,19,20,21],hist),plan)

    def test_retained_or_missing_strategy_is_labelled_and_no_auto_chip(self):
        s,p=pool_for(19,1)
        for q in p:
            w=q["weeks"][0];w["fixtures"]=[dict(fixture_id=q["team_id"],xpts=w["xpts"],xmins=w["xmins"],appearance_probability=1.,sixty_probability=1.)]
        req={"ids":[q["id"] for q in s],"bank":0,"horizon":1,"planning_mode":"Aggressive",
             "used":deepcopy(EMPTY),"custom_solver":{"solver_mode":"ev","auto_chips":True}}
        with patch.object(app,"planner_source_pool",new_callable=AsyncMock,return_value=(p,19,1,{"solver_math_source_status":"retained"})):
            solver_math.validate_pool(p,1,19)
            out=asyncio.run(app.planner_paths(req))
        self.assertEqual(out["decision"]["chip_status"],"strategy_unavailable")
        self.assertEqual(out["decision"]["chip_events"],[])

    def test_active_tc_and_paired_pool_history(self):
        s,p=pool_for(19,2)
        for q in p:
            for w in q["weeks"]:
                w["fixtures"]=[dict(fixture_id=q["team_id"],xpts=w["xpts"],xmins=w["xmins"],appearance_probability=1.,sixty_probability=1.)]
        req={"ids":[q["id"] for q in s],"bank":0,"horizon":2,"planning_mode":"Aggressive",
             "used":[{"name":"3xc","event":19}],"custom_solver":{"solver_mode":"ev","auto_chips":True}}
        with patch.object(app,"planner_source_pool",new_callable=AsyncMock,return_value=(p,19,2,{"solver_math_source_status":"retained"})):
            out=asyncio.run(app.planner_paths(req))
        self.assertEqual(out["decision"]["chip_status"],"confirmed_active")
        self.assertEqual(out["decision"]["chip_events"],[{"chip":"TC","gw":19}])

    def test_solver_ui_chip_payload(self):
        subprocess.run(["node",str(Path(__file__).with_name("test_solver_p6_ui.js"))],check=True,timeout=60)

    def test_draft_sale_value_preserves_canonical_price(self):
        s,p=pool_for(23,2)
        ids=[q["id"] for q in s]
        sales={i:45 for i in ids}
        draft=chips._legal_draft_pool(p,ids,sales,{1},set(),set())
        self.assertEqual(next(q for q in draft if q["id"]==1)["price_tenths"],45)
        self.assertEqual(next(q for q in p if q["id"]==1)["price_tenths"],50)
        self.assertEqual(next(q for q in draft if q["id"]==16)["price_tenths"],50)
        hist,_=chips.history_context(EMPTY,19)
        with self.assertRaisesRegex(ValueError,"consecutive"):
            chips.legal_schedule({"FH_2":20,"FH":19},[19,20],hist)

if __name__=="__main__":
    unittest.main()
