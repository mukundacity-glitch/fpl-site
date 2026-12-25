"""Point-in-time archived-source replay, with explicitly constructed squads.
No live calls or publication. Pass verified source and settled archive directories.
"""
import importlib.util,json,gzip,sys,random,time
from pathlib import Path
from collections import Counter
from datetime import datetime
from vortex_math_bridge import open_candidate
from vortex_math_site import project_window
from decision_optimizer import Policy,score_squad,score_realized_lineup,QUOTAS
def run(pre,settled,oldfile):
    root=Path(pre);data=json.load(gzip.open(root/'independent_data/archive/latest.json.gz','rt'))
    rec=json.loads((root/'exports/metrics_current/receipt.json').read_text());gw=rec['start_gameweek']
    now=max(datetime.fromisoformat(rec['calculated_at']),datetime.fromisoformat(data['source_snapshot_at']))
    # This exact predeadline source was part of the existing canonical parity CI.
    e=open_candidate(archive=(root/'independent_data/archive/latest.json.gz').read_bytes(),archive_receipt=json.loads((root/'independent_data/archive/status.json').read_text()),forecast=(root/'exports/metrics_current/current-predictions.json.gz').read_bytes(),forecast_receipt=rec,source_ref='1f1b4d1d93526e71b0f4cff01a5e242b2757afc5',bootstrap=data['bootstrap'],fixtures=data['fixtures'],now=now)
    settledroot=Path(settled);actual=json.load(gzip.open(settledroot/'independent_data/archive/latest.json.gz','rt'))
    status=json.loads((settledroot/'independent_data/archive/status.json').read_text())
    event=next(x for x in actual['bootstrap']['events'] if x['id']==gw)
    if not status['review_complete'] or not event.get('finished') or not event.get('data_checked'):raise ValueError("Actuals not settled")
    a_codes={p['id']:p['code'] for p in actual['bootstrap']['elements']}
    outcomes={r['id']:(r['stats']['minutes'],r['stats']['total_points']) for r in actual['live'][str(gw)]['elements']}
    teams={t['id']:t for t in data['bootstrap']['teams']}
    pool=[]
    for p in data['bootstrap']['elements']:
        if a_codes.get(p['id'])!=p['code'] or p['id'] not in outcomes:continue
        v=project_window(e,p['id'],p['team'],gw,5,teams)
        if v['forecast_coverage']=='complete':
            pool.append(dict(id=p['id'],name=p['web_name'],team_id=p['team'],element_type=p['element_type'],price_tenths=p['now_cost'],selected_by_percent=p['selected_by_percent'],**v))
    P={p['id']:p for p in pool};pos={i:p['element_type'] for i,p in P.items()}
    def legal(ids):return len(ids)==15==len(set(ids)) and Counter(pos[i] for i in ids)==Counter(QUOTAS) and max(Counter(P[i]['team_id'] for i in ids).values())<=3
    def score(ids,lineup,hits):
        st=[p['id'] for p in lineup['starters']];b=[p['id'] for p in lineup['bench']];c=lineup['captain']['id'];v=lineup['vice']['id']
        return {"points":score_realized_lineup(st,b,c,v,pos,outcomes)-4*hits,"captain_regret":max(outcomes[i][1] for i in st)-(outcomes[c][1] if outcomes[c][0] else outcomes[v][1]),"hits":hits}
    oldspec=importlib.util.spec_from_file_location("old",oldfile);old=importlib.util.module_from_spec(oldspec);oldspec.loader.exec_module(old)
    rows=[]
    for seed in range(5):
        rng=random.Random(seed);ids=[];clubs=Counter();bank=1000
        for p,n in QUOTAS.items():
            cand=[x for x in pool if x['element_type']==p and x['xmins']>30]
            rank=sorted(cand,key=lambda x:-(x['next_xpts']/max(x['price_tenths'],1)+rng.uniform(0,.05)))
            for x in rank:
                if clubs[x['team_id']]<3 and bank-x['price_tenths']>=40*(15-len(ids)-1):
                    ids.append(x['id']);clubs[x['team_id']]+=1;bank-=x['price_tenths']
                    if sum(pos[i]==p for i in ids)==n:break
        if not legal(ids):raise ValueError("Invalid synthetic squad")
        new=Policy(pool,5,width=4,max_hits=1).search(ids,bank,1,{})['recommended']['moves'][0]
        prev=old.plan_multi_gw_transfers(pool,ids,bank,horizon=5,ft_start=1,max_hits=1,beam_width=8,search_horizon=3)['moves'][0]
        def apply(step):
            mv={m['out_id']:m['in_id'] for m in step['moves']}
            return [mv.get(i,i) for i in ids]
        ni=apply(new);oi=apply(prev)
        def greedy(ownership=False):
            best=(0,ids)
            for o in ids:
                for i,p in P.items():
                    if i in ids or pos[i]!=pos[o] or p['price_tenths']>bank+P[o]['price_tenths']:continue
                    nxt=[i if a==o else a for a in ids]
                    if not legal(nxt):continue
                    k='selected_by_percent' if ownership else 'next_xpts'
                    gain=float(p[k])-float(P[o][k])
                    if gain>best[0]:best=(gain,nxt)
            return best[1]
        gi=greedy();ti=greedy(True)
        line=lambda sq:score_squad([P[i] for i in sq],0)
        rows.append({'seed':seed,'constructed_ids':ids,'bank':bank,'new':score(ni,line(ni),new['hits']),'old':score(oi,old.counted_xi_eval([P[i] for i in oi],0),prev['hits']),'roll':score(ids,line(ids),0),'greedy':score(gi,line(gi),0),'ownership_greedy':score(ti,line(ti),0),'new_moves':new['moves'],'old_moves':prev['moves']})
        print(f"replayed synthetic squad {seed}",file=sys.stderr,flush=True)
    return {'scope':'one settled GW with five constructed squads; correlated outcomes and no independent statistical claim','gw':gw,'forecast_at':rec['calculated_at'],'settled_source':status['sha256'],'sample':len(rows),'totals':{k:sum(r[k]['points'] for r in rows) for k in ('new','old','roll','greedy','ownership_greedy')},'rows':rows}
if __name__=="__main__":print(json.dumps(run(*sys.argv[1:]),indent=2))
