import unittest
from home_live_tracker import finalized_rank_result, verified_cutoff, _transfer_count

def hist(prev, net, prior_rank, rank, transfers=0, chip=None):
    return {"current":[{"event":1,"points":prev,"total_points":prev,"overall_rank":prior_rank,"event_transfers":0,"event_transfers_cost":0},
                       {"event":2,"points":net,"total_points":prev+net,"overall_rank":rank,"event_transfers":transfers,"event_transfers_cost":0}],
            "chips":[{"event":2,"name":chip}] if chip else []}

class SafetyTests(unittest.TestCase):
    def test_history_does_not_invent_cutoff(self):
        r=finalized_rank_result(1,2,hist(100,66,100,101))
        self.assertEqual((r["net"],r["rank_change"],r["safety"]),(66,-1,None))
        self.assertFalse(r["safety_verified"])
    def test_verified_cutoff_and_tie(self):
        own=hist(100,66,100,101,1)
        other=hist(100,66,101,100,0)
        row={"entry":2,"rank":100,"total":166}
        r=verified_cutoff(finalized_rank_result(1,2,own),own,row,other)
        self.assertEqual((r["safety"],r["margin"],r["tie_break_extra"]),(67,-1,1))
        self.assertTrue(r["safety_verified"])
    def test_green_and_wildcard(self):
        own=hist(100,72,100,90,10,"wildcard")
        other=hist(100,67,110,101,2)
        r=verified_cutoff(finalized_rank_result(1,2,own),own,{"entry":2,"rank":101,"total":167},other)
        self.assertEqual((r["safety"],r["margin"]),(67,5))
        self.assertEqual(_transfer_count(own,2),0)
    def test_mismatched_boundary_rejected(self):
        own=hist(100,66,100,101)
        other=hist(100,67,101,100)
        r=verified_cutoff(finalized_rank_result(1,2,own),own,{"entry":2,"rank":100,"total":168},other)
        self.assertFalse(r["safety_verified"])
    def test_first_gw_has_no_previous_rank(self):
        r=finalized_rank_result(1,1,hist(100,66,100,101))
        self.assertIsNone(r["rank_change"])
        self.assertIsNone(r["safety"])
