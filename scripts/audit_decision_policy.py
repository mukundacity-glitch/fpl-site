"""Read-only reproducible, synthetic reference audit. No production workflow calls.
Usage: PYTHONPATH=. python scripts/audit_decision_policy.py /tmp/vortex_old_agent.py
Extract the old source from fpl-site main commit 9274c8c... with git show.
"""
import importlib.util,json,sys
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.sparse import lil_matrix
from decision_optimizer import Policy,QUOTAS

def player(pid,pos,price,xps,app=.95):
    return {"id":pid,"name":f"P{pid}","element_type":pos,"team_id":(pid-1)%20+1,"price_tenths":price,"xmins":85 if app>.5 else 0,"selected_by_percent":15,"horizon_xpts":sum(xps),"weeks":[{"gw":17+j,"coverage":"complete" if xp>0 else "blank","xpts":xp,"xmins":85 if xp>0 else 0,"fixtures":[{"appearance_probability":app,"xpts":xp}] if xp>0 else []} for j,xp in enumerate(xps)]}

def reference_milp(pool,owned,bank,ft,H=8,max_hits=1,roll_first=False):
    """Exact deterministic fixed-price full-horizon MILP, literal points + terminal preferences.
    This reference deliberately excludes chips/dynamic prices; compare the same restricted search.
    """
    n=len(pool);pids=[p["id"] for p in pool];N=5*n+7
    def var(w,t,i=0):return w*N+t*n+i if t<5 else w*N+5*n+(t-5)
    size=H*N;c=np.zeros(size);lo=np.zeros(size);hi=np.ones(size)
    rows=[];lbs=[];ubs=[]
    def constr(terms,l,u):rows.append(terms);lbs.append(l);ubs.append(u)
    inf=np.inf
    for w in range(H):
        for i,p in enumerate(pool):
            xp=p["weeks"][w]["xpts"];c[var(w,1,i)]=-xp;c[var(w,2,i)]=-xp
            constr({var(w,1,i):1,var(w,0,i):-1},-inf,0)
            constr({var(w,2,i):1,var(w,1,i):-1},-inf,0)
            t={var(w,0,i):1,var(w,3,i):-1,var(w,4,i):1}
            if w:t[var(w-1,0,i)]=-1;rhs=0
            else:rhs=int(p["id"] in owned)
            constr(t,rhs,rhs);constr({var(w,3,i):1,var(w,4,i):1},0,1)
            if w>=max(1,H-2) or (w==0 and roll_first):hi[var(w,3,i)]=hi[var(w,4,i)]=0
        for pos,q in QUOTAS.items():constr({var(w,0,i):1 for i,p in enumerate(pool) if p["element_type"]==pos},q,q)
        for club in {p["team_id"] for p in pool}:constr({var(w,0,i):1 for i,p in enumerate(pool) if p["team_id"]==club},0,3)
        constr({var(w,1,i):1 for i in range(n)},11,11)
        for pos,l,u in ((1,1,1),(2,3,5),(3,2,5),(4,1,3)):
            constr({var(w,1,i):1 for i,p in enumerate(pool) if p["element_type"]==pos},l,u)
        constr({var(w,2,i):1 for i in range(n)},1,1)
        # t=5 bank,6 FT before,7 FT after,8 hits,9 hit switch,10 cap switch,11 unused
        B,F,A,J,Z,Y=[var(w,k) for k in range(5,11)]
        hi[B]=2000;hi[F]=hi[A]=5;hi[J]=max_hits;c[J]=4
        t={B:1}
        for i,p in enumerate(pool):t[var(w,3,i)]=p["price_tenths"];t[var(w,4,i)]=-p["price_tenths"]
        if w:t[var(w-1,5)]=-1;rhs=0
        else:rhs=bank
        constr(t,rhs,rhs)
        constr({F:1,var(w-1,7):-1} if w else {F:1},0 if w else ft,0 if w else ft)
        # hits = max(0, total transfers - FT).
        t={J:1,F:1}|{var(w,3,i):-1 for i in range(n)}
        constr(t,0,inf);constr(t|{Z:20},-inf,20);constr({J:1,Z:-20},-inf,0)
        constr({var(w,3,i):1 for i in range(n)},0,20)
        # FT after = min(5, F - transfers + J + 1).
        t={A:1,F:-1,J:-1}|{var(w,3,i):1 for i in range(n)}
        constr(t,-inf,1);constr(t|{Y:20},1,inf);constr({A:1,Y:-20},-15,inf)
        if w==H-1:c[A]=-1.75;c[B]=-.01
    M=lil_matrix((len(rows),size))
    for i,t in enumerate(rows):
        for k,v in t.items():M[i,k]=v
    r=milp(c,integrality=np.ones(size),bounds=Bounds(lo,hi),constraints=LinearConstraint(M.tocsr(),lbs,ubs),
           options={"time_limit":15,"mip_rel_gap":0.0})
    if r.x is None:return {"status":r.message,"optimal":False}
    x=r.x;out=[pids[i] for i in range(n) if x[var(0,4,i)]>.5];ins=[pids[i] for i in range(n) if x[var(0,3,i)]>.5]
    total=-r.fun-1.75*x[var(H-1,7)]-.01*x[var(H-1,5)]
    return {"optimal":r.status==0,"status":r.message,"objective":round(-r.fun,4),"literal_points":round(total,4),
            "first_out":out,"first_in":ins,"gap":getattr(r,"mip_gap",None),"terminal_ft":round(x[var(H-1,7)]),"first_hits":round(x[var(0,8)])}

def audit(old):
    base=[player(i+1,pos,40 if i==1 else 50,[0 if i==1 else 6 if i==12 else 5 if i==0 else 3]*8,0 if i==1 else .95) for i,pos in enumerate([1]*2+[2]*5+[3]*5+[4]*3)]
    cases=[("capped reserve GK",5,0,[player(201,1,40,[4.8]*8)]),("one FT reserve GK",1,0,[player(201,1,40,[4.8]*8)]),("true outfield upgrade",1,0,[player(203,3,50,[7.2]*8)]),("forced hit high gain",0,1,[player(203,3,50,[9.0]*8)]),("future swing",1,0,[player(204,3,50,[2,9,9,9,9,9,9,9])])]
    rows=[];ids=[x["id"] for x in base]
    for name,ft,hits,extra in cases:
        p=base+extra;o=old.plan_multi_gw_transfers(p,ids,10,horizon=8,ft_start=ft,max_hits=hits,beam_width=20,rank_mode="balanced")
        n=Policy(p,8,width=5,max_hits=hits).search(ids,10,ft,{})
        exact=reference_milp(p,set(ids),10,ft,max_hits=hits)
        exact_roll=reference_milp(p,set(ids),10,ft,max_hits=hits,roll_first=True)
        rows.append(dict(case=name,ft=ft,max_hits=hits,pool=p,old_first=o["moves"][0]["moves"],old_total=o["score"],new_first=n["recommended"]["moves"][0]["moves"],new_total=n["recommended"]["score"],roll_total=n["roll"]["score"],new_decision=n["decision"],reference=exact,reference_roll=exact_roll,synthetic=True))
    return {"scope":"synthetic controlled audit; not historical or user's squad","old_commit":"9274c8c92ad5649d9ac77262d1aba0b103e3e354","cases":rows}
if __name__=="__main__":
    spec=importlib.util.spec_from_file_location("old_agent",sys.argv[1]);old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    print(json.dumps(audit(old),indent=2))
