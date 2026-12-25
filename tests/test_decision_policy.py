import unittest
from decision_optimizer import Policy,State,chip_history,selling_price,paired_delta,score_realized_lineup,score_squad,select_counted_lineup,information_option_value,calibrated_move_gate,compare_locked_plans,resolve_sale_price,sensitivity_search
import FPL_VORTEX_9_1_0 as app
import random,copy,asyncio
from unittest.mock import AsyncMock,patch
from test_canonical_decision_integrity import pool

class DecisionPolicyTests(unittest.TestCase):
    def setUp(self):
        self.players,self.mk=pool();self.ids=tuple(p["id"] for p in self.players)
        self.prices={p["id"]:p["price_tenths"] for p in self.players}
    def policy(self,extra=(),h=2,depth=None):
        return Policy(self.players+list(extra),h,depth=depth,width=3)
    def test_keeper_bench_points_do_not_count(self):
        p=self.policy([self.mk(16,1,2)]);r=p.search(self.ids,0,1,self.prices)
        self.assertEqual(r["decision"]["verdict"],"ROLL")
        self.assertEqual(r["decision"]["net_ev"],0)
        self.assertIsNotNone(r["decision"]["probability_beats_roll"])
        self.assertIsNotNone(r["decision"]["interval80"])
    def test_real_upgrade_and_hit_cost(self):
        p=self.policy([self.mk(16,4,12)],h=1)
        r=p.search(self.ids,0,0,self.prices)
        self.assertEqual(r["decision"]["verdict"],"HIT")
        self.assertEqual(r["recommended"]["moves"][0]["hits"],1)
        self.assertGreater(r["decision"]["net_ev"],1.5)
    def test_roll_now_and_reoptimize_not_static_hold(self):
        extra=self.mk(16,4,3);extra["weeks"][1]["xpts"]=15
        p=self.policy([extra],depth=2)
        r=p.search(self.ids,0,1,self.prices)
        self.assertEqual(r["decision"]["verdict"],"ROLL")
        self.assertEqual(r["roll"]["moves"][0]["moves"],[])
        self.assertTrue(r["roll"]["moves"][1]["moves"])
    def test_two_chip_pools_and_expiry_freehit(self):
        hist,last=chip_history({"BB":[16],"TC":[],"WC":[],"FH":[19]})
        self.assertIn((1,"BB"),hist);self.assertNotIn((2,"BB"),hist);self.assertEqual(last,19)
        with self.assertRaises(ValueError):chip_history({"BB":[15,16],"TC":[],"WC":[],"FH":[]})
        with self.assertRaises(ValueError):chip_history({"BB":[15],"TC":[15],"WC":[],"FH":[]})
        with self.assertRaises(ValueError):chip_history({"BB":[],"TC":[],"WC":[],"FH":[19,20]})
        for row in self.players:
            for idx,w in enumerate(row["weeks"]):w["gw"]=19+idx
        fresh=self.mk(16,1,8)
        for idx,w in enumerate(fresh["weeks"]):w["gw"]=19+idx
        p=self.policy([fresh])
        state=State(self.ids,0,3,tuple(sorted(self.prices.items())),frozenset(),0)
        f=p._transition(state,0,((1,16),),"FH")
        self.assertEqual((f.ids,f.bank,f.ft),(state.ids,0,3))
        self.assertEqual(f.moves[0]["squad_ids"],tuple(sorted(set(self.ids)-{1}|{16})))
        self.assertIsNone(p._transition(f,1,(),"FH"))
        wc=p._transition(state,0,((1,16),),"WC")
        self.assertIn(16,wc.ids);self.assertEqual(wc.ft,3)
    def test_ft_cap_selling_price_and_sensitivity(self):
        self.assertEqual(selling_price(75,78),76);self.assertEqual(selling_price(75,72),72)
        p=self.policy();r=p.search(self.ids,0,5,self.prices)
        self.assertEqual(r["recommended"]["ft"],5)
        self.assertEqual(r["decision"]["terminal_ft_sensitivity"],2)
    def test_sale_proceeds_not_market_value(self):
        self.assertEqual(resolve_sale_price(78,75),76)
        self.assertEqual(resolve_sale_price(74,75),74)
        self.assertIsNone(resolve_sale_price(78))
        self.assertEqual(resolve_sale_price(78,75,76),76)
        with self.assertRaises(ValueError):resolve_sale_price(75,official=78)
        self.players[12]["price_tenths"]=78
        prices=dict(self.prices);prices[13]=resolve_sale_price(78,75)
        incoming=self.mk(16,4,15,90,78)
        p=self.policy([incoming],h=1)
        s=State(self.ids,0,1,tuple(sorted(prices.items())),frozenset(),0)
        self.assertIsNone(p._transition(s,0,((13,16),)))
        funded=p._transition(State(self.ids,2,1,s.prices,s.used,0),0,((13,16),))
        self.assertEqual(funded.bank,0)
        self.assertEqual(dict(funded.prices)[16],78)
    def test_sensitivity_real_search_rolls_close_call(self):
        p=self.policy([self.mk(16,4,4)],h=1)
        r=sensitivity_search(p,self.ids,0,1,self.prices)
        self.assertEqual(r["decision"]["verdict"],"ROLL")
        self.assertEqual(r["decision"]["sensitivity"]["status"],"close_call_roll")
        self.assertEqual(len(r["decision"]["sensitivity"]["trials"]),6)
        self.assertEqual({t["verdict"] for t in r["decision"]["sensitivity"]["trials"]},{"ROLL","TRANSFER"})
        self.assertEqual(r["recommended"],r["roll"])
        strong=self.policy([self.mk(16,4,15)],h=1)
        s=sensitivity_search(strong,self.ids,0,1,self.prices)
        self.assertEqual(s["decision"]["verdict"],"TRANSFER")
        self.assertEqual(s["decision"]["sensitivity"]["status"],"stable_verdict")
    def test_keeper_floor_blocks_sideways_not_injury_or_material_upgrade(self):
        p=self.policy([self.mk(16,1,5.5),self.mk(17,1,9)],h=1)
        state=State(self.ids,0,5,tuple(sorted(self.prices.items())),frozenset(),0)
        self.assertIsNone(p._transition(state,0,((1,16),)))
        self.assertIsNotNone(p._transition(state,0,((1,17),)))
        self.players[0]["weeks"][0]["xmins"]=40
        p=self.policy([self.mk(16,1,5.5)],h=1)
        self.assertIsNotNone(p._transition(state,0,((1,16),)))
        # Chip-specific decisions retain the legal option.
        self.assertIsNotNone(p._transition(state,0,((1,16),),"WC"))
    def test_search_and_ui_scorer_agree_for_100_seeded_squads(self):
        rng=random.Random(73)
        for _ in range(100):
            players=copy.deepcopy(self.players)
            for p in players:
                for w in p["weeks"]:
                    w["xpts"]=round(rng.uniform(-.5,12),2);w["xmins"]=rng.randrange(20,91)
            engine=Policy(players,2,width=1)
            ui=app.lineup_for_week(players,1)
            same=select_counted_lineup(self.ids,engine.pos,{i:engine.x[i][1] for i in self.ids},{i:engine.m[i][1] for i in self.ids})
            self.assertAlmostEqual(engine._score(self.ids,1),ui["score"],delta=.006)
            self.assertEqual([p["id"] for p in ui["starters"]],same["starters"])
            self.assertEqual(ui["captain"]["id"],same["captain"])
            self.assertTrue(app._planner_valid_xi(ui["starters"]))
            self.assertIn(ui["captain"],ui["starters"])
    def test_shared_scenario_scoring_everyone_plays_and_backups(self):
        # All players play; actual scenario mean exactly matches deterministic XI.
        outcome={p["id"]:(90,p["weeks"][0]["xpts"]) for p in self.players}
        played=[dict(p, weeks=[dict(w, xmins=90) for w in p["weeks"]]) for p in self.players]
        outcome={p["id"]:(90,p["weeks"][0]["xpts"]) for p in played}
        det=score_squad(played,0);same=score_squad(played,0,scenarios=[outcome])
        self.assertAlmostEqual(same["score"],det["score"])
        self.assertEqual(same["autosub_ev"],0)
        # Same-team correlation is expressed in the supplied joint outcomes.
        # A missed starter and fit reserve can only count via the GK slot.
        absent=dict(outcome);absent[1]=(0,0);absent[2]=(90,1)
        active=score_squad(played,0,scenarios=[outcome,absent])
        self.assertGreater(active["autosub_ev"],0)
        bb=score_squad(played,0,scenarios=[outcome,absent],chip="BB")
        self.assertEqual(bb["autosub_ev"],0)
        self.assertAlmostEqual(bb["score"]-active["score"],active["bench_points"]-active["autosub_ev"])
    def test_planner_route_preserves_response_contract_and_selects_verdict(self):
        players=copy.deepcopy(self.players)
        for p in players:p.update(source_ref="a"*40,forecast_at="2026-12-24T23:00:00Z",next_xpts=p["weeks"][0]["xpts"])
        with patch.object(app,"planner_source_pool",new_callable=AsyncMock,return_value=(players,17,2,{})),patch.object(app,"bootstrap",new_callable=AsyncMock,return_value={"events":[{"id":19,"deadline_time":"2027-01-01T18:30:00Z"}]}):
            data=asyncio.run(app.planner_paths({"ids":list(self.ids),"bank":0,"free_transfers":1,"horizon":2,"used":None,"sale_prices":self.prices}))
        self.assertEqual(data["decision"]["verdict"],"ROLL")
        rec=next(p for p in data["paths"] if p["id"]==data["recommended_path_id"])
        self.assertIn(rec["label"], ("VORTEX recommended", "VORTEX research ROLL"))
        self.assertIn("active_chip",rec["weeks"][0]);self.assertEqual(rec["weeks"][0]["ft_before"],1)
        self.assertEqual(data["decision"]["validation_status"],"research_only_shadow_pending")
    def test_waiting_for_verified_information_and_calibrated_gate(self):
        self.assertEqual(information_option_value([[8,0],[0,8]],[.5,.5]),4)
        self.assertEqual(information_option_value([[8,0],[8,0]],[.5,.5]),0)
        q=paired_delta([3,4,5],[1,2,3])
        self.assertIsNone(calibrated_move_gate(q,calibrated=False))
        self.assertTrue(calibrated_move_gate(q,hit=True,calibrated=True))
        self.assertFalse(calibrated_move_gate(paired_delta([3,5,1],[1,2,3]),calibrated=True))
    def test_sample_idea_common_path_vectors_exact_negative_and_chip_accounting(self):
        st=[1,3,4,5,8,9,10,11,13,14,15];bn=[2,12,6,7]
        positions={p["id"]:p["element_type"] for p in self.players}
        draw1={i:(90,3) for i in self.ids}
        draw2=dict(draw1);draw2[13]=(90,-2);draw2[1]=(0,0)
        roll=[{"gw":17,"starters":st,"bench":bn,"captain_id":13,"vice_id":8,"hits":0}]
        hit=[dict(roll[0],hits=1)]
        same=compare_locked_plans(roll,roll,positions,[{17:draw1},{17:draw2}])
        self.assertEqual(same["interval80"],[0,0])
        self.assertEqual(same["net_ev"],0)
        pay=compare_locked_plans(hit,roll,positions,[{17:draw1},{17:draw2}])
        self.assertEqual(pay["net_ev"],-4)
        self.assertIsNone(pay["passes_move_gate"])
        chip=[dict(roll[0],active_chip="TC")]
        gain=compare_locked_plans(chip,roll,positions,[{17:draw1},{17:draw2}])
        self.assertEqual(gain["net_ev"],.5)
    def test_paired_scenario_and_real_scoring(self):
        x=paired_delta([30,40,20],[28,35,23])
        self.assertAlmostEqual(x["probability_beats_roll"],2/3)
        self.assertEqual(x["interval80"],[-3,5])
        # 3-4-3 with goalkeeper and two defenders DNP; bench order MID first,
        # DEF second and third. Only the DEF substitutes preserve the formation.
        xi=[1,3,4,5,8,9,10,11,13,14,15];bench=[2,12,6,7]
        pos={p["id"]:p["element_type"] for p in self.players}
        outcomes={i:(90,3) for i in self.ids}
        for i in (1,3,4,13):outcomes[i]=(0,0)
        outcomes[2]=(90,5);outcomes[6]=(90,4);outcomes[7]=(90,-1);outcomes[12]=(90,2)
        normal=score_realized_lineup(xi,bench,13,8,pos,outcomes)
        self.assertEqual(normal,7*3+5+4-1+2+3)
        self.assertEqual(score_realized_lineup(xi,bench,13,8,pos,outcomes,"TC"),normal+3)
        self.assertEqual(score_realized_lineup(xi,bench,13,8,pos,outcomes,"BB"),sum(p for m,p in outcomes.values())+3)

if __name__=="__main__":unittest.main()
