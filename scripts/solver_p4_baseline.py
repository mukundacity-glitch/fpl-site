"""Replay 30 mode/horizon cases using the original Phase 3 synthetic data.
Only data acquisition is mocked; the real optimizer and replay execute.
"""
import asyncio, hashlib, json, sys, time
from pathlib import Path
from unittest.mock import AsyncMock, patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
import FPL_VORTEX_9_1_0 as app
import solver_modes as modes
from test_solver_p3_modes import fixture, FakeOfficial

def normalized(v):
    if isinstance(v,dict):
        return {k:normalized(x) for k,x in v.items() if k not in {
            'wall_time_s','elapsed_seconds','observed_at','solve_ms','duration_ms','elapsed_ms'}}
    if isinstance(v,list):return [normalized(x) for x in v]
    return v

def run():
    result=[]
    for h in range(1,11):
        for mode in modes.MODES:
            squad,pool=fixture()
            for p in pool:
                row=p['weeks'][0]
                p['weeks']=[dict(row,gw=17+i) for i in range(h)]
                p['horizon_xpts']=round(sum(w['xpts'] for w in p['weeks']),2)
            vx=FakeOfficial(pool,squad)
            modes._ELITE_CACHE.clear()
            req=dict(ids=[p['id'] for p in squad],bank=0,horizon=h,free_transfers=1,
                     planning_manager_id=99,planning_league_id=222,planning_mode=mode,
                     custom_solver={'solver_mode':'ev','auto_chips':False})
            start=time.perf_counter()
            with patch.object(app,'planner_source_pool',new_callable=AsyncMock,return_value=(pool,17,h,{})), \
                 patch.object(app,'bootstrap',vx.bootstrap),patch.object(app,'maps',vx.maps), \
                 patch.object(app,'fpl_get',vx.fpl_get),patch.object(app,'manager_entry',vx.manager_entry), \
                 patch.object(app,'manager_picks',vx.manager_picks),patch.object(app,'manager_transfers',vx.manager_transfers), \
                 patch.object(app,'CACHE_META',vx.CACHE_META):
                out=asyncio.run(app.planner_paths(req))
            path=next(p for p in out['paths'] if p['id']==out['recommended_path_id'])
            assert len(path['weeks'])==h and out['strategy']['status']=='active'
            for w in path['weeks']:
                assert len(w['starters'])==11 and len(w['bench'])==4
                assert len({p['id'] for p in w['starters']+w['bench']})==15
                assert app.valid_squad([next(p for p in pool if p['id']==v['id']) for v in w['all_players']])
                assert w['bank']>=0 and abs(w['score_net']-(w['score']-4*w['hits']))<.011
                assert w['ft_after']==app.step_ft(w['ft_before'],len(w['transfers']),w['active_chip'],gw=w['gw'])['ft_after']
            summary=dict(mode=mode,horizon=h,score=path['horizon_score'],hits=path['hits'],
                         transfers=path['total_transfers'],bank=path['bank_final'],
                         transfer_weeks=[dict(gw=w['gw'],moves=[(m['out_id'],m['in_id']) for m in w['transfers']],
                                               hit=w['hits'],score=w['score_net'],captain=w.get('captain_id'),
                                               xi=[p['id'] for p in w['starters']],bench=[p['id'] for p in w['bench']])
                                         for w in path['weeks']],
                         roll_delta=out['decision'].get('net_points_vs_roll'),
                         timed_out=out['decision'].get('timed_out'),elapsed_seconds=round(time.perf_counter()-start,4),
                         output_sha256=hashlib.sha256(json.dumps(normalized(out),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest())
            result.append(summary)
            print(mode,h,summary['score'],summary['elapsed_seconds'],file=sys.stderr,flush=True)
    return result
if __name__=='__main__':
    print(json.dumps(run(),indent=2,allow_nan=False))
