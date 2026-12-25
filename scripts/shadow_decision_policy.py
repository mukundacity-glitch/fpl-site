"""Append-only prospective decision evidence; no publish, no account writes.
Only constructed legal squads, never fabricated personal manager state.
Capture:
  python scripts/shadow_decision_policy.py capture PRE_DIR SOURCE_SHA OLD_AGENT OUTPUT
Settle:
  python scripts/shadow_decision_policy.py settle RECEIPT SETTLED_DIR OUTPUT
"""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from hashlib import sha256
from collections import Counter
import gzip,importlib.util,json,random,sys
from vortex_math_bridge import open_candidate
from vortex_math_site import project_window
from decision_optimizer import Policy,QUOTAS,score_squad,score_realized_lineup

def dig(b):return sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,separators=(",",":")).encode()
def write(path,o):
    with Path(path).open("x") as f:json.dump(o,f,indent=2)
def read_root(root):
    root=Path(root);a=(root/"independent_data/archive/latest.json.gz").read_bytes()
    status=json.loads((root/"independent_data/archive/status.json").read_bytes())
    if dig(a)!=status["sha256"]:raise ValueError("Archive hash mismatch")
    return root,a,status,json.loads(gzip.decompress(a))
def capture(root,source,oldfile,out):
    root,a,status,doc=read_root(root)
    f=(root/"exports/metrics_current/current-predictions.json.gz").read_bytes();r=json.loads((root/"exports/metrics_current/receipt.json").read_bytes())
    now=datetime.now(timezone.utc);gw=r["start_gameweek"];deadline=datetime.fromisoformat(r["target_deadline"].replace("Z","+00:00"))
    if now>=deadline or now-datetime.fromisoformat(r["calculated_at"])>timedelta(hours=8):raise ValueError("Not fresh predeadline")
    edition=open_candidate(archive=a,archive_receipt=status,forecast=f,forecast_receipt=r,source_ref=source,bootstrap=doc["bootstrap"],fixtures=doc["fixtures"],now=now)
    h=min(5,39-gw);teams={t["id"]:t for t in doc["bootstrap"]["teams"]}
    pool=[]
    for p in doc["bootstrap"]["elements"]:
        v=project_window(edition,p["id"],p["team"],gw,h,teams)
        if v["forecast_coverage"]=="complete":pool.append(dict(id=p["id"],code=p["code"],name=p["web_name"],element_type=p["element_type"],team_id=p["team"],price_tenths=p["now_cost"],selected_by_percent=p["selected_by_percent"],**v))
    by={p["id"]:p for p in pool};pos={i:p["element_type"] for i,p in by.items()}
    def legal(ids):return len(ids)==15==len(set(ids)) and Counter(pos[i] for i in ids)==Counter(QUOTAS) and max(Counter(by[i]["team_id"] for i in ids).values())<=3
    spec=importlib.util.spec_from_file_location("old",oldfile);old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    cases=[]
    for seed in range(5):
        rng=random.Random(seed);ids=[];clubs=Counter();bank=1000
        for p,n in QUOTAS.items():
            rank=sorted([x for x in pool if x["element_type"]==p and x["xmins"]>30],key=lambda x:-(x["next_xpts"]/max(1,x["price_tenths"])+rng.uniform(0,.05)))
            for x in rank:
                if clubs[x["team_id"]]<3 and bank-x["price_tenths"]>=40*(15-len(ids)-1):
                    ids.append(x["id"]);clubs[x["team_id"]]+=1;bank-=x["price_tenths"]
                    if sum(pos[i]==p for i in ids)==n:break
        if not legal(ids):raise ValueError("Cannot construct feasible audit squad")
        n=Policy(pool,h,width=4,max_hits=1).search(ids,bank,1,{})["recommended"]["moves"][0]
        o=old.plan_multi_gw_transfers(pool,ids,bank,horizon=h,ft_start=1,max_hits=1,beam_width=8,search_horizon=max(1,h-2))["moves"][0]
        def apply(step):
            mv={m["out_id"]:m["in_id"] for m in step["moves"]};return [mv.get(i,i) for i in ids]
        def greedy(ownership=False):
            best=(0,ids)
            for oid in ids:
                for i,p in by.items():
                    if i in ids or pos[i]!=pos[oid] or p["price_tenths"]>bank+by[oid]["price_tenths"]:continue
                    nxt=[i if x==oid else x for x in ids]
                    if not legal(nxt):continue
                    key="selected_by_percent" if ownership else "next_xpts";gain=float(p[key])-float(by[oid][key])
                    if gain>best[0]:best=(gain,nxt)
            return best[1]
        def freeze(sq,step=None,old_line=False):
            if not legal(sq):raise ValueError("Illegal predicted lineup")
            items=[by[i] for i in sq];lu=old.counted_xi_eval(items,0) if old_line else score_squad(items,0)
            return {"gw":gw,"ids":sq,"starters":[p["id"] for p in lu["starters"]],"bench":[p["id"] for p in lu["bench"]],
                    "captain_id":lu["captain"]["id"],"vice_id":lu["vice"]["id"],"hits":step["hits"] if step else 0,
                    "expected_score":lu["score"]-4*(step["hits"] if step else 0),"active_chip":None}
        cases.append({"seed":seed,"initial_ids":ids,"bank":bank,"ft":1,"new":freeze(apply(n),n),"old":freeze(apply(o),o,True),"roll":freeze(ids),"greedy":freeze(greedy()),"ownership_greedy":freeze(greedy(True))})
    if datetime.now(timezone.utc)>=deadline:raise ValueError("Deadline passed during capture")
    receipt={"scope":"prospective constructed-squad policy evidence; not Mike's team","captured_at":datetime.now(timezone.utc).isoformat(),"deadline":deadline.isoformat(),"gw":gw,"season":r["season"],"source_ref":source,"forecast_sha":r["forecast_sha256"],"archive_sha":status["sha256"],"old_code_sha256":dig(Path(oldfile).read_bytes()),"new_code_sha256":dig(Path(__file__).resolve().parents[1].joinpath("decision_optimizer.py").read_bytes()),"player_codes":{str(i):by[i]["code"] for i in by},"positions":{str(i):pos[i] for i in by},"cases":cases}
    receipt["receipt_sha256"]=dig(canonical(receipt));write(out,receipt)
def settle(receipt,root,out):
    data=json.loads(Path(receipt).read_bytes());digest=data.pop("receipt_sha256")
    if dig(canonical(data))!=digest or datetime.fromisoformat(data["captured_at"])>=datetime.fromisoformat(data["deadline"]):raise ValueError("Invalid receipt")
    _,_,status,actual=read_root(root);gw=data["gw"]
    ev=next(e for e in actual["bootstrap"]["events"] if e["id"]==gw)
    if not ev.get("finished") or not ev.get("data_checked") or not status["review_complete"]:raise ValueError("Not officially settled")
    codes={p["id"]:p["code"] for p in actual["bootstrap"]["elements"]};pos={int(i):v for i,v in data["positions"].items()}
    points={p["id"]:(p["stats"]["minutes"],p["stats"]["total_points"]) for p in actual["live"][str(gw)]["elements"]}
    rows=[]
    names=("new","old","roll","greedy","ownership_greedy")
    for case in data["cases"]:
        row={"seed":case["seed"]}
        for name in names:
            w=case[name]
            if any(codes.get(i)!=data["player_codes"].get(str(i)) or i not in points for i in w["ids"]):raise ValueError("Player identity or outcome unavailable")
            score=score_realized_lineup(w["starters"],w["bench"],w["captain_id"],w["vice_id"],pos,points)-4*w["hits"]
            row[name]={"net_points":score,"expected_score":w["expected_score"],"hits":w["hits"]}
        rows.append(row)
    write(out,{"scope":data["scope"],"gw":gw,"receipt_sha256":digest,"settled_archive_sha":status["sha256"],"rows":rows,"totals":{k:sum(r[k]["net_points"] for r in rows) for k in names}})
if __name__=="__main__":
    if sys.argv[1]=="capture":capture(*sys.argv[2:])
    elif sys.argv[1]=="settle":settle(*sys.argv[2:])
    else:raise ValueError("Use capture/settle")
