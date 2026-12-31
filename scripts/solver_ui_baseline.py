"""Reproducible P1/P2 replay of the actual planner engine against existing test fixtures.
Only upstream data acquisition is replaced; search, scoring, paths, lineup and
scenarios remain the actual implementation. No live manager data or credentials.
"""
import asyncio, hashlib, json, sys, time
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
import FPL_VORTEX_9_1_0 as app
from test_ev_multiplan import _build_fixture_pool

# Timings are evidence, not mathematical outputs.
TIMINGS={'wall_time_s','solve_ms','elapsed_ms','duration_ms'}
def normalized(value):
    if isinstance(value,dict):return {k:normalized(v) for k,v in value.items() if k not in TIMINGS}
    if isinstance(value,list):return [normalized(x) for x in value]
    return value

def run():
    reports=[]
    for horizon,engine in [(1,'vortex'),(5,'ev'),(10,'vortex')]:
        squad,pool=_build_fixture_pool()
        for p in pool:
            base=p['weeks'].copy()
            p['weeks']=[dict(base[i%5],gw=17+i) for i in range(horizon)]
            p['horizon_xpts']=round(sum(w['xpts'] for w in p['weeks']),2)
        req={'ids':[p['id'] for p in squad],'bank':0,'horizon':horizon,'free_transfers':1,
             'custom_solver':{'solver_mode':engine,'max_hits':0,'min_xmins':55,
                 'search_horizon':min(horizon,5),'rank_mode':'balanced','gamma':0.90,'hit_value':4}}
        begin=time.perf_counter()
        with patch.object(app,'planner_source_pool',new_callable=AsyncMock,return_value=(pool,17,horizon,{})),patch.object(app.vortex_agent,'build_eo_map',return_value={'eo':{},'source':'missing'}):
            result=asyncio.run(app.planner_paths(req))
        elapsed=round(time.perf_counter()-begin,4)
        raw=json.dumps(normalized(result),sort_keys=True,separators=(',',':'),allow_nan=False)
        reports.append({'horizon':horizon,'engine':engine,'input':req,'output_sha256':hashlib.sha256(raw.encode()).hexdigest(),
            'elapsed_seconds':elapsed,'recommended_path_id':result['recommended_path_id'],
            'paths':[{'id':p['id'],'horizon_score':p['horizon_score'],'hits':p['hits'],
                      'total_transfers':p['total_transfers'],'bank_final':p['bank_final'],
                      'weeks':[{'gw':w['gw'],'score_net':w['score_net'],'ft_after':w['ft_after'],
                                'bank':w['bank'],'transfers':w['transfers']} for w in p['weeks']]} for p in result['paths']]})
    return reports

if __name__=='__main__':
    data=run()
    if len(sys.argv)==2:
        baseline=json.loads(Path(sys.argv[1]).read_text())
        assert [r['output_sha256'] for r in data]==[r['output_sha256'] for r in baseline], 'Solver replay outputs differ'
    print(json.dumps(data,indent=2,allow_nan=False))
