"""Regression checks for mathematical decisions only; no network/publishing."""
import unittest
from unittest.mock import patch
from vortex_math_site import decision_ready,decision_pool,coherent_minute_events
from vortex_math_bridge import EditionUnavailable
import FPL_VORTEX_9_1_0 as app

def pool():
    positions=[1]*2+[2]*5+[3]*5+[4]*3
    def player(pid,pos,xpts=3,mins=90,price=50):
        return dict(id=pid,name=str(pid),team_id=(pid-1)//3+1,element_type=pos,
                    xmins=mins,horizon_xpts=xpts*2,price_tenths=price,
                    weeks=[dict(gw=17+k,coverage="complete",xpts=xpts,xmins=mins,fixtures=[]) for k in range(2)])
    items=[player(i+1,pos) for i,pos in enumerate(positions)]
    items[1]=player(2,1,1)
    items[0]=player(1,1,5)
    items[12]=player(13,4,8,50)
    items[7]=player(8,3,7,90)
    return items,player

class DecisionIntegrity(unittest.TestCase):
    def test_captain_uses_unconditional_expected_points_and_week_minutes_only_for_ties(self):
        items,_=pool()
        for wi in range(2):
            result=app.lineup_for_week(items,wi)
            self.assertEqual(result["captain"]["id"],13)
            self.assertEqual(result["vice"]["id"],8)
            self.assertAlmostEqual(result["score"],app._portable_week_score(items,wi),places=2)
        items[12]["weeks"][1]["xpts"]=7
        self.assertEqual(app.lineup_for_week(items,1)["captain"]["id"],8)
    def test_no_value_bench_transfer_rolls_instead_of_spending_ft(self):
        items,player=pool()
        new=player(16,1,2)
        from decision_optimizer import Policy
        engine=Policy(items+[new],2,width=3)
        prices={p["id"]:p["price_tenths"] for p in items+[new]}
        out=engine.search([p["id"] for p in items],0,1,prices)
        self.assertEqual([s["moves"] for s in out["recommended"]["moves"]],[[],[]])
        self.assertEqual(out["recommended"]["ft"],3)
    def test_small_hit_cannot_beat_roll(self):
        items,player=pool()
        new=player(16,4,4)
        from decision_optimizer import Policy
        engine=Policy(items+[new],1,width=3,max_hits=1)
        prices={p["id"]:p["price_tenths"] for p in items+[new]}
        out=engine.search([p["id"] for p in items],0,0,prices)
        self.assertEqual(out["recommended"]["moves"][0]["moves"],[])
    def test_duplicates_and_unknown_coverage_refused(self):
        items,_=pool()
        self.assertFalse(app.valid_squad([items[0]]+items[:-1]))
        with self.assertRaises(EditionUnavailable):
            decision_pool(items+[items[0]],[0])
        self.assertFalse(decision_ready({"weeks":[{"xpts":3,"xmins":90}]},[0]))
        self.assertFalse(decision_ready({"weeks":[{"coverage":"blank","xpts":1,"xmins":0}]},[0]))
        self.assertTrue(decision_ready({"weeks":[{"coverage":"blank","xpts":0,"xmins":0}]},[0]))
    def test_incoherent_upstream_event_marginals_are_not_used_as_start_odds(self):
        invalid=dict(xmins=90,appearance_probability=.995,sixty_probability=.995)
        valid=dict(xmins=45,appearance_probability=.75,sixty_probability=.5)
        self.assertFalse(coherent_minute_events(invalid))
        self.assertTrue(coherent_minute_events(valid))
        self.assertIsNone(app._strategy_start_prob({"weeks":[{"fixtures":[invalid]}]}))
        self.assertEqual(app._strategy_start_prob({"weeks":[{"fixtures":[valid]}]}),.75)

    def test_sensitivity_not_calibrated_and_repeatable(self):
        items,_=pool()
        a=app.robustness(items,2,[0],1000,set(),set(),0)
        b=app.robustness(items,2,[0],1000,set(),set(),0)
        self.assertEqual(a,b)
        self.assertFalse(a.get("calibrated", False))
    def test_atomic_budget_and_club_swap(self):
        items,player=pool()
        # Both replacements are legal in combination, even if a first standalone
        # move exceeds the club limit or bank. Replay must not skip either.
        a=player(16,2,5,90,60); a["team_id"]=3
        b=player(17,3,5,90,40); b["team_id"]=2
        items[7]["team_id"]=3
        initial=[p["id"] for p in items]
        plan={"moves":[{"gw_offset":0,"moves":[{"out_id":4,"in_id":16},{"out_id":8,"in_id":17}]}]}
        r=app._planner_path(items+[a,b],initial,0,2,{},plan,"test","test","balanced",1)
        w=r["weeks"][0]
        self.assertEqual(len(w["transfers"]),2)
        self.assertEqual(w["bank"],0)
        self.assertEqual(w["hits"],0)
        self.assertEqual(w["ft_after"],1)

if __name__=="__main__":
    unittest.main()
