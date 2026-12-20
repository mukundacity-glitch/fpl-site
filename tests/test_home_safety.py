import unittest
from home_live_tracker import finalized_rank_result, verified_cutoff, _transfer_count, bound_with_histories, coherent_published_live, positional_row, next_sample_positions, nearby_rank_average, published_live_result, live_transfer_count, live_cutoff

def hist(prev, net, prior_rank, rank, transfers=0, chip=None):
    return {"current":[{"event":1,"points":prev,"total_points":prev,"overall_rank":prior_rank,"event_transfers":0,"event_transfers_cost":0},
                       {"event":2,"points":net,"total_points":prev+net,"overall_rank":rank,"event_transfers":transfers,"event_transfers_cost":0}],
            "chips":[{"event":2,"name":chip}] if chip else []}

class SafetyTests(unittest.TestCase):
    def test_final_snapshot_uses_dated_rank_not_mutable_entry(self):
        import asyncio
        import time
        from unittest.mock import AsyncMock, patch
        import home_live_tracker as tracker
        # A later entry summary can differ by a rank from the finalized GW.
        for gw in (2, 15, 28):
            with self.subTest(gw=gw):
                history=hist(885,66,161499,164130)
                history["current"][0]["event"]=gw-1
                history["current"][1]["event"]=gw
                boot={"events":[{"id":gw,"finished":True,"data_checked":True}]}
                stamps={"bootstrap-static/":time.time(),"entry/1/history/":time.time()}
                entry=AsyncMock(return_value={"id":1,"summary_overall_rank":164129})
                live=AsyncMock(side_effect=AssertionError("Final GW must not need live data"))
                with patch.object(tracker.vx,"bootstrap",AsyncMock(return_value=boot)), \
                     patch.object(tracker.vx,"live_target_gw",return_value=gw), \
                     patch.object(tracker.vx,"manager_history",AsyncMock(return_value=history)), \
                     patch.object(tracker.vx,"manager_entry",entry), \
                     patch.object(tracker.vx,"live_manager",live), \
                     patch.object(tracker.vx,"CACHE_META",stamps):
                    data=asyncio.run(tracker.snapshot(1))
                    self.assertEqual((data["net"],data["rank"],data["rank_gw"]),(66,164130,gw))
                    self.assertTrue(data["fresh"] and data["final"])
                    entry.assert_not_awaited()
                    live.assert_not_awaited()

    def test_summary_skips_sampling_and_exact_cache_checks_official_rows(self):
        import asyncio
        import time
        from unittest.mock import AsyncMock, patch
        import home_live_tracker as tracker
        boot={"events":[{"id":1,"deadline_time":"test-season"},
                        {"id":2,"finished":True,"data_checked":True,"average_entry_score":55}]}
        own=hist(100,66,100,110,2)
        entry={"id":1,"summary_overall_rank":110,"summary_overall_points":166}
        metadata={k:time.time() for k in ("bootstrap-static/","entry/1/history/","entry/1/")}
        async def recover(mid,target,current,gw,history,result):
            return bound_with_histories(result,history,[hist(100,67,90,99,2),hist(100,66,105,105,1)])
        sampler=AsyncMock(side_effect=recover)
        tracker._final_cache.clear()
        try:
            with patch.object(tracker.vx,"bootstrap",AsyncMock(return_value=boot)), \
                 patch.object(tracker.vx,"manager_history",AsyncMock(return_value=own)) as history, \
                 patch.object(tracker.vx,"manager_entry",AsyncMock(return_value=entry)), \
                 patch.object(tracker.vx,"CACHE_META",metadata), \
                 patch.object(tracker.vx,"live_target_gw",return_value=3), \
                 patch.object(tracker,"_historical_neighbours",sampler):
                summary=asyncio.run(tracker.completed_safety(1,2,summary_only=True))
                self.assertEqual((summary["net"],summary["safety_lower"],summary["safety_verified"]),(66,67,False))
                sampler.assert_not_awaited()
                full=asyncio.run(tracker.completed_safety(1,2))
                self.assertEqual((full["safety"],full["margin"]),(67,-1))
                cached=asyncio.run(tracker.completed_safety(1,2,summary_only=True))
                self.assertEqual(cached["safety"],67)
                sampler.assert_awaited_once()
                history.return_value=hist(100,66,100,111,2)
                corrected=asyncio.run(tracker.completed_safety(1,2,summary_only=True))
                self.assertFalse(corrected["safety_verified"])
                self.assertEqual(corrected["rank"],111)
        finally:
            tracker._final_cache.clear()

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

    def test_rank_only_proves_bound_not_exact(self):
        red=finalized_rank_result(1,2,hist(100,66,100,101))
        green=finalized_rank_result(1,2,hist(100,66,100,90))
        self.assertEqual((red["safety_lower"],red["safety_upper"]),(67,None))
        self.assertEqual((green["safety_lower"],green["safety_upper"]),(None,66))
        self.assertFalse(red["safety_verified"])
    def test_historical_rank_bracket_recovers_exact_threshold(self):
        own=hist(100,66,100,110,2)
        # Rank 99 has 167 points and 2 transfers: matching it suffices.
        # Rank 105 has 166 points and 1 transfer: matching it cannot suffice.
        a=hist(100,67,90,99,2)
        b=hist(100,66,105,105,1)
        r=bound_with_histories(finalized_rank_result(1,2,own),own,[a,b])
        self.assertEqual((r["safety"],r["margin"],r["safety_verified"]),(67,-1,True))
    def test_bracket_stays_interval_when_not_identified(self):
        own=hist(100,66,100,110,2)
        a=hist(100,70,90,99,2)
        b=hist(100,68,105,105,1)
        r=bound_with_histories(finalized_rank_result(1,2,own),own,[a,b])
        self.assertEqual((r["safety_lower"],r["safety_upper"]),(69,70))
        self.assertIsNone(r["safety"])
    def test_own_rank_removed_before_bracketing(self):
        own=hist(100,72,100,90,2)
        b=hist(100,67,110,101,2)
        r=bound_with_histories(finalized_rank_result(1,2,own),own,[b])
        self.assertEqual(r["safety_upper"],67)

    def test_live_snapshot_must_match_own_standings_and_gw(self):
        own=hist(100,66,100,101,1)
        entry={"id":1,"current_event":2,"summary_overall_rank":101,"summary_overall_points":166}
        row={"entry":1,"rank":101,"total":166,"last_rank":100}
        result=coherent_published_live(1,2,own,entry,row)
        self.assertEqual((result["net"],result["rank_change"],result["final"],result["live"]),(66,-1,False,True))
        for bad in ({**row,"total":165},{**row,"entry":2},{**row,"last_rank":101},{**row,"rank":100}):
            self.assertIsNone(coherent_published_live(1,2,own,entry,bad))
        self.assertIsNone(coherent_published_live(1,2,own,{**entry,"current_event":1},row))

    def test_positional_lookup_without_rank_sort(self):
        rows=[{"rank":51+i,"entry":1000+i,"total":800-i} for i in range(50)]
        page={"league":{"id":314},"standings":{"page":2,"has_next":True,"results":rows}}
        self.assertEqual(positional_row(page,53)["entry"],1002)
        rows[2]["rank_sort"]=54
        self.assertIsNone(positional_row(page,53))
        rows[2].pop("rank_sort")
        rows[2]["total"]=999
        self.assertIsNone(positional_row(page,53))
    def test_adaptive_sample_is_candidate_selection_only(self):
        positions=next_sample_positions([(1000,900),(2000,2100)],1500)
        self.assertIn(1500,positions)
        self.assertTrue(all(p>=1 for p in positions))

    def test_random_population_brackets_never_exclude_true_cutoff(self):
        import random
        rng=random.Random(20261217)
        for _ in range(350):
            # Complete toy populations with ties: compute the rank by counting
            # strictly better score/transfer keys, then independently find the
            # minimum integer score that holds the pre-GW rank.
            size=35
            prior_points=[rng.randrange(30,65) for _ in range(size)]
            counts=[rng.randrange(0,6) for _ in range(size)]
            nets=[rng.randrange(-5,35) for _ in range(size)]
            totals=[a+b for a,b in zip(prior_points,nets)]
            before_keys=[(p,0) for p in prior_points]
            keys=[(p,-c) for p,c in zip(totals,counts)]
            ranks0=[1+sum(b>a for b in before_keys) for a in before_keys]
            ranks1=[1+sum(b>a for b in keys) for a in keys]
            i=rng.randrange(size)
            target=ranks0[i]
            if target>=size:
                continue
            expected=next(n for n in range(-100,150) if 1+sum(keys[j]>(prior_points[i]+n,-counts[i]) for j in range(size) if j!=i)<=target)
            histories=[hist(prior_points[j],nets[j],ranks0[j],ranks1[j],counts[j]) for j in range(size)]
            result=finalized_rank_result(i+1,2,histories[i])
            sample=[histories[j] for j in rng.sample([j for j in range(size) if j!=i],12)]
            got=bound_with_histories(result,histories[i],sample)
            if got["safety_lower"] is not None:
                self.assertLessEqual(got["safety_lower"],expected)
            if got["safety_upper"] is not None:
                self.assertGreaterEqual(got["safety_upper"],expected)
            if got["safety_verified"]:
                self.assertEqual(got["safety"],expected)
            complete=bound_with_histories(result,histories[i],[h for j,h in enumerate(histories) if j!=i])
            self.assertEqual(complete["safety"],expected)

    def test_observed_tied_group_crosses_target(self):
        own=hist(100,60,3,5,2)
        # Three distinct competitors tie for rank 2, spanning positions 2-4.
        peers=[hist(100,67,3,2,1) for _ in range(3)]
        r=bound_with_histories(finalized_rank_result(1,2,own),own,peers)
        self.assertEqual((r["safety"],r["margin"]),(68,-8))

    def test_live_standings_can_lead_history(self):
        own=hist(100,60,100,105,1)
        # Published standings are more recent than the manager history row.
        entry={"id":1,"current_event":2,"summary_overall_rank":101,"summary_overall_points":166}
        row={"entry":1,"rank":101,"total":166,"last_rank":100}
        result=published_live_result(1,2,own,entry,row)
        self.assertEqual((result["net"],result["rank_change"]),(66,-1))
        self.assertIsNone(published_live_result(1,2,own,entry,{**row,"last_rank":99}))
        picks={"entry_history":{"event":2,"event_transfers":1},"active_chip":None}
        count=live_transfer_count(own,2,picks)
        self.assertEqual(count,1)
        boundary={"entry":2,"rank":100,"total":166}
        exact=live_cutoff(result,boundary,count,0)
        self.assertEqual((exact["safety"],exact["margin"]),(67,-1))
        self.assertFalse(live_cutoff(result,boundary,count,None)["safety_verified"])
        self.assertEqual(live_transfer_count(own,2,{**picks,"active_chip":"wildcard"}),0)
    def test_rank_average_is_net_and_local_not_safety(self):
        peers=[hist(100,67,95,100),hist(100,60,105,110),hist(100,99,500,500)]
        out=nearby_rank_average(2,100,peers)
        self.assertEqual((out["near_rank_average"],out["near_rank_sample"]),(63.5,2))
        self.assertNotIn("safety",out)
