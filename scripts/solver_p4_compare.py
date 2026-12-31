"""Decompose each recorded changed route into scoring and path selection effects."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from solver_p4_baseline import app,modes,fixture,FakeOfficial
import vortex_agent

def compare(before,after):
    results=[]
    for b,a in zip(before,after,strict=True):
        h=b['horizon'];mode=b['mode']
        assert (mode,h)==(a['mode'],a['horizon'])
        squad,pool=fixture()
        for p in pool:
            p['weeks']=[dict(p['weeks'][0],gw=17+i) for i in range(h)]
            p['horizon_xpts']=round(sum(w['xpts'] for w in p['weeks']),2)
        modes._ELITE_CACHE.clear();modes._NORMAL_CACHE.clear()
        strategy=asyncio.run(modes.resolve(FakeOfficial(pool,squad),mode,
            {'planning_manager_id':99,'planning_league_id':222},17,pool))
        ids=[p['id'] for p in squad]
        plan={'moves':[{'gw_offset':i,'moves':[{'out_id':o,'in_id':v} for o,v in w['moves']]}
                       for i,w in enumerate(b['transfer_weeks'])]}
        util=lambda p,wi:vortex_agent.transfer_utility(p,wi,strategy['exposure'],strategy['policy'])
        same=app._planner_path(pool,ids,0,1,{i:50 for i in ids},plan,'Old transfers',
            'Phase 4 scoring only','audit',h,util_fn=util,canonical_policy=True)
        same_score=same['horizon_score']
        scoring=round(same_score-b['score'],2); route=round(a['score']-same_score,2)
        delta=round(a['score']-b['score'],2)
        assert abs(scoring+route-delta)<.011
        results.append(dict(mode=mode,horizon=h,baseline_score=b['score'],post_score=a['score'],
            baseline_route_with_new_lineup=same_score,score_delta=delta,
            lineup_and_appearance_effect=scoring,transfer_route_effect=route,
            baseline_hits=b['hits'],post_hits=a['hits'],route_changed=any(x['moves']!=y['moves'] for x,y in zip(b['transfer_weeks'],a['transfer_weeks'])),
            baseline_seconds=b['elapsed_seconds'],post_seconds=a['elapsed_seconds'],
            baseline_timed_out=b['timed_out'],post_timed_out=a['timed_out'],
            baseline_output_sha256=b['output_sha256'],post=a))
    return results
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('baseline',type=Path);parser.add_argument('post',type=Path);args=parser.parse_args()
    print(json.dumps(compare(json.loads(args.baseline.read_text()),json.loads(args.post.read_text())),indent=2,allow_nan=False))
