"""Phase 4 Solver-only decision maths. Never generates or adjusts a forecast."""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from itertools import permutations, product
from math import fsum, isfinite
from statistics import median

POLICIES = frozenset(("template_p3", "normal_lead_p3", "normal_chase_p3",
                      "aggressive_p3", "fallback_p3"))


def finite(x):
    return type(x) in (int, float) and isfinite(x)


def probability(x):
    return float(x) if finite(x) and 0 <= x <= 1 else None


def appearance(week):
    """Read canonical GW appearance, not xMins multiplied into xPts again.

    Missing marginal probability is unknown, except a verified blank/zero
    minutes or an exactly 90-minute single fixture. Never infer DGW union from
    an incomplete list or assume that fixture outcomes are independent.
    """
    if week.get("coverage") == "blank" or week.get("xmins") == 0:
        return 0.0
    direct = next((probability(week.get(k)) for k in
                   ("appearance_any_probability", "appearance_probability", "p_appear")
                   if probability(week.get(k)) is not None), None)
    bins = week.get("minutes_bins")
    zero = probability(bins.get("0")) if isinstance(bins, dict) else None
    if zero is not None:
        values = [probability(bins.get(k)) for k in ("0", "1-59", "60-89", "90")]
        if all(v is not None for v in values) and abs(fsum(values)-1) <= 1e-6:
            if direct is not None and abs(direct - (1-zero)) > 1e-6:
                return None
            direct = 1-zero
    fixtures = week.get("fixtures") or []
    if len(fixtures) > 1:
        per = [probability(f.get("appearance_probability", f.get("p_appear"))) for f in fixtures]
        if any(p is None for p in per) or direct is None or not max(per)-1e-6 <= direct <= min(1.,sum(per))+1e-6:
            return None
    if direct is not None:
        m = week.get("xmins")
        if finite(m) and (m > 90 * max(1,len(fixtures)) * direct + 1e-6
                          or (direct == 0 and m > 1e-6)):
            return None
        return direct
    if len(fixtures)==1:
        p=probability(fixtures[0].get("appearance_probability"))
        if p is not None:return p
    if len(fixtures)<=1 and week.get("xmins")==90:
        return 1.0
    return None


def validate_pool(pool, horizon, start, *, require_fixtures=True):
    """Fail closed on missing, duplicate or inconsistent canonical score inputs."""
    ids=set()
    for p in pool:
        pid=p.get("id")
        if type(pid) is not int or pid in ids:
            raise ValueError("DATA NOTE: duplicate or invalid canonical player identity")
        ids.add(pid)
        if type(p.get("price_tenths")) is not int or p["price_tenths"]<0:
            raise ValueError("DATA NOTE: missing player price")
        rows=p.get("weeks") or []
        if len(rows)<horizon:
            raise ValueError("DATA NOTE: incomplete canonical forecast horizon")
        for i,w in enumerate(rows[:horizon]):
            xp,xm=w.get("xpts"),w.get("xmins")
            fs=w.get("fixtures") or []
            if (w.get("gw")!=start+i or w.get("coverage") not in ("complete","blank")
                    or not finite(xp) or not finite(xm) or not 0<=xm<=90*max(1,len(fs))
                    or (xm==0 and abs(xp)>1e-7)):
                raise ValueError("DATA NOTE: incomplete or inconsistent canonical points/minutes")
            if w.get("coverage")=="blank" and (xp!=0 or xm!=0 or fs):
                raise ValueError("DATA NOTE: inconsistent blank gameweek")
            # Production rows carry the verified edition identity. Synthetic
            # replay fixtures have no source_ref; do not confuse them with live.
            if require_fixtures and w.get("coverage")=="complete" and not fs:
                raise ValueError("DATA NOTE: canonical fixture identities unavailable")
            if fs:
                keys=[f.get("fixture_id") for f in fs]
                if any(type(k) is not int for k in keys) or len(keys)!=len(set(keys)):
                    raise ValueError("DATA NOTE: duplicate canonical fixture identity")
                if any(not finite(f.get("xpts")) or not finite(f.get("xmins"))
                       or not 0<=f["xmins"]<=90 for f in fs):
                    raise ValueError("DATA NOTE: incomplete fixture values")
                if abs(fsum(f["xpts"] for f in fs)-xp)>1e-6 or abs(fsum(f["xmins"] for f in fs)-xm)>1e-6:
                    raise ValueError("DATA NOTE: fixture and gameweek forecasts disagree")
    return True


def attach_distribution(pool, edition):
    """Copy optional verified distribution fields only when the unmodified
    canonical means still match. No use after manual/live availability overlay."""
    source=getattr(edition,"published_rows",None) or {}
    for p in pool:
        for w in p["weeks"]:
            row=source.get((p["id"],w["gw"]))
            if (not isinstance(row,dict) or w.get("availability_source")=="manual_override" or w.get("live_availability_overlay")
                    or (finite(w.get("availability_factor")) and w["availability_factor"]<.9999)) :
                continue
            xp=row.get("gameweek_expected_points",row.get("xpts",row.get("analytical_xpts")))
            xm=row.get("expected_minutes",row.get("xmins"))
            if not(all(finite(v) for v in (xp,xm,w.get("xpts"),w.get("xmins")))
                   and abs(xp-w["xpts"])<1e-7 and abs(xm-w["xmins"])<1e-7):
                continue
            sd,hi=row.get("points_std"),row.get("p90_points",row.get("p90"))
            if row.get("distribution_status") in ("model_implied_uncalibrated","calibrated") and finite(sd) and sd>=0 and finite(hi):
                w["solver_distribution"]={"std":sd,"p90":hi,
                    "status":row.get("distribution_status","unverified")}


def utility(player, wi, exposure, policy):
    from solver_modes import utility as mode_utility
    w=player["weeks"][wi]; xp=float(w["xpts"]); share=exposure.get(player["id"],0.)
    d=w.get("solver_distribution") or {}
    if finite(d.get("std")) and d["std"]>=0 and finite(d.get("p90")):
        return mode_utility(xp,d["std"],d["p90"],share,policy)
    # No invented variance or haul metric. Use observed ownership as a bounded
    # decision preference, not a prediction or probability of beating a rival.
    if policy=="aggressive_p3":
        return xp+(.35*(1-share)*min(1.,xp/5) if xp>0 and share<.15 else 0.)
    ap=appearance(w)
    return mode_utility(xp,0. if ap is None else (1-ap),xp,share,policy)


def parameters(spec, strategy, pool, ids, sale_prices, bank, ft, horizon, locked=(), banned=()):
    """Bounded opportunity-derived policy; weights are preferences, not calibrated probabilities."""
    pby={p["id"]:p for p in pool}; current=[pby[i] for i in ids]
    mode=strategy["policy"]; cfg=dict(spec)
    locked=set(locked);banned=set(banned);owned=set(ids)
    avoid={int(x) for x in cfg.get("avoid_team_ids",[]) if str(x).isdigit()}
    opportunities=[]
    window=min(horizon,3)
    clubs=Counter(p["team_id"] for p in current)
    for a in current:
        if a["id"] in locked or a["id"] not in sale_prices:continue
        available=bank+sale_prices[a["id"]]
        base=fsum(w["xpts"] for w in a["weeks"][:window])
        gains=[fsum(w["xpts"] for w in b["weeks"][:window])-base for b in pool
               if b["id"] not in owned and b["id"] not in banned and b["team_id"] not in avoid
               and b["element_type"]==a["element_type"] and b["price_tenths"]<=available
               and clubs[b["team_id"]]-(a["team_id"]==b["team_id"])<3]
        if gains:opportunities.append(max(0.,max(gains)))
    risk=[1-p for a in current for w in a["weeks"][:window]
          if w.get("coverage")!="blank" and (p:=appearance(w)) is not None]
    # Dynamic FT opportunity index: marginal accessible gains over the next
    # three weeks, shrunk to policy default. Avoid counting gain as actual xPts.
    default=float(cfg["ft_value"])
    opportunity=median(opportunities) / max(1,window) if opportunities else None
    factor=1. if opportunity is None else max(.65,min(1.35,.75+.25*opportunity))
    cfg["ft_value"]=round(max(.5,min(3.5,default*factor)),3)
    # Distinct mode discount bounds, tuned to horizon rather than fixed one-GW
    # penalty. Disruption is a sensitivity/recourse weight, not injury frequency.
    cfg["gamma"]=round(max(.80,min(.98,cfg["gamma"]+.01*(1-horizon/10))),3)
    cfg["disruption_prob"]=round(max(.05,min(.35,cfg["disruption_prob"]+(.12*median(risk) if risk else 0))),3)
    # Search each requested deadline; can truncate only if no future transfer
    # is possible (all players locked), and still score the whole horizon.
    depth=horizon
    if horizon>=8 and risk and median(risk)>.30:
        depth=max(6,horizon-2)
    cfg["search_horizon"]=1 if owned<=locked else depth
    cfg["hit_value"]=4.
    cfg["use_calibration"]=False
    strategy["math_status"]={"inputs":"verified_or_labelled_fixture",
        "appearance":"available" if len(risk)==sum(w.get("coverage")!="blank" for a in current for w in a["weeks"][:window]) else "partial",
        "distribution":"available_for_some" if any(w.get("solver_distribution") for p in pool for w in p["weeks"][:horizon]) else "unavailable",
        "fixture_context":"available" if all(w.get("coverage")=="blank" or
            (w.get("fixtures") and all(finite(f.get("fdr")) and 1<=f["fdr"]<=5 for f in w["fixtures"]))
            for a in current for w in a["weeks"][:horizon]) else "partial",
        "policy":"automatic", "calibrated_probability":"unavailable"}
    strategy["math_diagnostics"]={"ft_opportunity_proxy":opportunity,"gamma":cfg["gamma"],
          "ft_value":cfg["ft_value"],"disruption_weight":cfg["disruption_prob"],"search_depth":cfg["search_horizon"],
          "fixed_hit_cost":4}
    return cfg


@lru_cache(maxsize=8192)
def _chosen_subs(formation, missing, bench_pos, mask):
    """Exact lexicographic legal substitution selection for a DNP pattern."""
    def rec(k, counts, misses, accepted):
        if k==3:return accepted
        best=rec(k+1,counts,misses,accepted+(0,))
        if not mask & (1<<k):return best
        b=bench_pos[k]
        for j,n in enumerate(misses):
            if not n:continue
            c=list(counts);c[j]-=1;c[b]+=1
            if not (3<=c[0]<=5 and 2<=c[1]<=5 and 1<=c[2]<=3):continue
            m=list(misses);m[j]-=1
            candidate=rec(k+1,tuple(c),tuple(m),accepted+(1,))
            if candidate>best:best=candidate
        return best
    return rec(0,formation,missing,())


def _miss_dist(values):
    dist=[1.]
    for p in values:
        nxt=[0.]*(len(dist)+1)
        for i,v in enumerate(dist):nxt[i]+=v*p;nxt[i+1]+=v*(1-p)
        dist=nxt
    return [(i,v) for i,v in enumerate(dist) if v>1e-13]


@lru_cache(maxsize=4096)
def _bench_coefficients(starter_probs, bench_probs, bench_pos):
    """Expected conditional contribution coefficients per bench slot."""
    gk=1-starter_probs[0][0]
    dist=[_miss_dist(starter_probs[k]) for k in (1,2,3)]
    form=tuple(len(starter_probs[k]) for k in (1,2,3))
    coeff=[gk,0.,0.,0.]
    if all(len(d)==1 and d[0][0]==0 for d in dist):return tuple(coeff)
    probs=bench_probs[1:]
    masks=[]
    for mask in range(8):
        weight=1.
        for k,p in enumerate(probs):weight*=p if mask&(1<<k) else 1-p
        if weight>1e-13:masks.append((mask,weight))
    for combo in product(*dist):
        miss=tuple(x[0] for x in combo)
        if not any(miss):continue
        mass=combo[0][1]*combo[1][1]*combo[2][1]
        for mask,weight in masks:
            selected=_chosen_subs(form,miss,bench_pos,mask)
            for k,used in enumerate(selected):
                if used and probs[k]>0:coeff[k+1]+=mass*weight/probs[k]
    return tuple(coeff)


def _bench_ev(xi, bench, pos, pp, vals):
    """Exact legal substitutions under independent marginal appearances.
    Unconditional xPts divided only for conditional contribution, never twice.
    """
    if any(pp[i] is None for i in xi+bench):return 0.
    probs=tuple(tuple(sorted(pp[i] for i in xi if pos[i]==k)) for k in (1,2,3,4))
    coeff=_bench_coefficients(probs,tuple(pp[i] for i in bench),tuple(pos[i]-2 for i in bench[1:]))
    return fsum(c*vals[i] for c,i in zip(coeff,bench))


def lineup(squad, wi, util_fn=None, raw_fn=None, chip=""):
    """Bounded legal formation shortlist, optimize captain pair and bench order.
    Exact expected legal autosubs under independent marginal appearances for
    the shortlisted formations; do not hallucinate risk if marginals missing.
    """
    players={p["id"]:p for p in squad}; ids=sorted(players)
    pos={i:players[i]["element_type"] for i in ids}
    if Counter(pos.values())!=Counter({1:2,2:5,3:5,4:3}):raise ValueError("Invalid squad")
    raw={i:float(raw_fn(players[i],wi) if raw_fn else players[i]["weeks"][wi]["xpts"]) for i in ids}
    u={i:float(util_fn(players[i],wi) if util_fn else raw[i]) for i in ids}
    pp={i:appearance(players[i]["weeks"][wi]) for i in ids}
    mins={i:players[i]["weeks"][wi]["xmins"] for i in ids}
    groups={k:sorted((i for i in ids if pos[i]==k),key=lambda i:(-u[i],-raw[i],-mins[i],i)) for k in (1,2,3,4)}
    cm=2 if chip=="TC" else 1
    def cap_ev(cap,vice,vals):
        return cm*(vals[cap]+(1-pp[cap])*vals[vice] if pp[cap] is not None else vals[cap])
    cand=[]
    for g in groups[1]:
        for nd in range(3,6):
            for nm in range(2,6):
                nf=10-nd-nm
                if not 1<=nf<=3:continue
                xi=[g]+groups[2][:nd]+groups[3][:nm]+groups[4][:nf]
                bench=[i for i in groups[1] if i!=g]+sorted((i for i in ids if i not in xi and pos[i]!=1),key=lambda i:(-u[i],-raw[i],i))
                # For a fixed captain, the best vice is the highest utility
                # remaining player (nonnegative miss probability).
                vice_order=sorted(xi,key=lambda i:(-u[i],-raw[i],i))
                cap,vice=max(((c,vice_order[0] if c!=vice_order[0] else vice_order[1]) for c in xi),
                    key=lambda pair:(cap_ev(*pair,u),cap_ev(*pair,raw),mins[pair[0]],raw[pair[1]],-pair[0],-pair[1]))
                base=fsum(u[i] for i in (ids if chip=="BB" else xi))+cap_ev(cap,vice,u)
                # Rank shortlist using conservative bench proxy, never included twice.
                proxy=0. if chip=="BB" or any(pp[i] is None for i in ids) else (
                    (1-pp[g])*u[bench[0]]+min(1.,sum(1-pp[i] for i in xi[1:]))*max(0.,u[bench[1]]))
                cand.append((base+proxy,xi,bench,cap,vice))
    # Only two best positional formations are evaluated with exact bench-order EV.
    # This is a bounded heuristic, not a global all-subsets optimizer.
    best=None
    for _,xi,bench,cap,vice in sorted(cand,key=lambda x:x[0],reverse=True)[:2]:
        for order in ([bench] if chip=="BB" or any(pp[i] is None for i in ids) or all(pp[i]==1 for i in xi)
                      else ([bench[0],*b] for b in permutations(bench[1:]))):
            ar=0. if chip=="BB" else _bench_ev(xi,order,pos,pp,raw)
            au=0. if chip=="BB" else _bench_ev(xi,order,pos,pp,u)
            br=fsum(raw[i] for i in (ids if chip=="BB" else xi))
            bu=fsum(u[i] for i in (ids if chip=="BB" else xi))
            sr=br+cap_ev(cap,vice,raw)+ar
            su=bu+cap_ev(cap,vice,u)+au
            if best is None or (su,sr)>(best[0],best[1]):best=(su,sr,xi,order,cap,vice,ar)
    su,sr,xi,bench,cap,vice,ar=best
    return dict(score=round(sr,2),util_score=su,base_xi=round(fsum(raw[i] for i in xi),2),
                autosub_ev=round(ar,2),bench_points=round(fsum(raw[i] for i in bench),2),
                starters=[players[i] for i in xi],bench=[players[i] for i in bench],
                captain=players[cap],vice=players[vice],
                formation="-".join(str(sum(pos[i]==k for i in xi)) for k in (2,3,4)),
                risk_status="independent_marginals" if all(pp[i] is not None for i in ids) else "appearance_unavailable")


def matched_worlds(players, wi):
    """Validate identity, weights and shared scenario alignment. No fabricated draws."""
    weights=None; ids=None; worlds=None
    for p in players:
        week=p["weeks"][wi]
        if week.get("availability_source")=="manual_override" or week.get("live_availability_overlay") or (finite(week.get("availability_factor")) and week["availability_factor"]<.9999):
            return None
        rows=week.get("scenarios")
        if not isinstance(rows,list) or not rows:return None
        current=[]; sw=[]; values=[]
        for r in rows:
            if not isinstance(r,dict):return None
            sid,w,m,x=r.get("scenario_id"),r.get("weight"),r.get("minutes"),r.get("points")
            if type(sid) not in (str,int) or not finite(w) or not 0<=w<=1 or type(m) is not int or m<0 or not finite(x) or (m==0 and x!=0):return None
            current.append(sid);sw.append(w);values.append((m,float(x)))
        if len(set(current))!=len(current) or abs(fsum(sw)-1)>1e-8:return None
        if ids is None:
            ids=current;weights=sw;worlds=[{} for _ in rows]
        elif current!=ids or len(sw)!=len(weights) or any(abs(a-b)>1e-12 for a,b in zip(sw,weights)):return None
        for world,v in zip(worlds,values):world[p["id"]]=v
    return worlds,weights


def scenario_analysis(pool, paths, horizon):
    """Only same canonical joint draw IDs/weights, only covered gameweeks.
    Current source is model-implied/uncalibrated; never present a win probability.
    """
    from decision_optimizer import score_realized_lineup, paired_delta
    pby={p["id"]:p for p in pool}
    result={"status":"unavailable","covered_gameweeks":[],"calibrated":False,"comparisons":[]}
    for wi in range(horizon):
        rows=[p["weeks"][wi] for p in paths]
        used={x["id"] for w in rows for x in w["starters"]+w["bench"]}
        found=matched_worlds([pby[i] for i in sorted(used)],wi)
        if found is None:continue
        worlds,weights=found
        pos={i:pby[i]["element_type"] for i in used}
        scores=[]
        for w in rows:
            scores.append([score_realized_lineup([p["id"] for p in w["starters"]],
               [p["id"] for p in w["bench"]],w["captain_id"],w["vice_id"],pos,world,w.get("active_chip"))-4*w["hits"] for world in worlds])
        roll=next((i for i,p in enumerate(paths) if p.get("is_roll")),None)
        for i,p in enumerate(paths[1:],1):
            ref=scores[roll] if roll is not None else scores[0]
            d=paired_delta(scores[i],ref,weights)
            result["comparisons"].append(dict(path_id=p["id"],gw=rows[i]["gw"],reference="roll" if roll is not None else "hold",
                 net_scenario_ev=d["net_ev"],interval80=d["interval80"],sample=d["scenario_count"],
                 model_implied_win_share=d["probability_beats_roll"],calibrated_probability=None))
        result["covered_gameweeks"].append(rows[0]["gw"])
    if result["covered_gameweeks"]:result["status"]="published_joint_uncalibrated"
    return result


def sensitivity(paths, gamma_values=(.80,.95), ft_values=(0.,1.75,2.5), recommended=None):
    """Fixed legal alternative comparison; scenarios are parameter stresses,
    not probabilistic forecasts. FT credited once at terminal boundary."""
    from vortex_agent import saved_ft_value
    if len(paths)<2:
        return dict(status="insufficient_alternatives",tests=[],method="fixed legal alternatives; no calibrated probabilities")
    rows=[]
    for gamma,ft in product(gamma_values,ft_values):
        def objective(p):
            weeks=p["weeks"]
            terminal=0 if weeks[-1]["gw"]>=38 else gamma**len(weeks)*saved_ft_value(weeks[-1]["ft_after"],ft)
            return fsum(gamma**i*w["score_net"] for i,w in enumerate(weeks))+terminal
        ordered=sorted(paths,key=objective,reverse=True)
        rows.append(dict(gamma=gamma,ft_value=ft,winner=ordered[0]["id"],
                         margin=round(objective(ordered[0])-objective(ordered[1]),3) if len(ordered)>1 else None))
    winners={r["winner"] for r in rows}
    status="stable" if len(winners)==1 and (recommended is None or recommended in winners) else "sensitive"
    return dict(status=status,tests=rows,method="fixed legal alternatives; no calibrated probabilities")
