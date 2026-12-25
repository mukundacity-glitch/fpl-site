"""Bounded whole-squad decision search on canonical FPL Data xPts.

Autosub value uses released joint scenarios when present, otherwise coherent
minutes-derived appearance scenarios. No second predictive model is introduced.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import combinations
from math import fsum, isfinite

QUOTAS={1:2,2:5,3:5,4:3}
CHIPS=("BB","TC","FH","WC")
FT_BENCHMARK=1.75
FT_SENSITIVITY=2.0
SENSITIVITY_FT_VALUES=(0.0,1.75,2.5)
SENSITIVITY_DECAYS=(0.80,0.95)
KEEPER_FLOOR_POINTS=2.0
KEEPER_SECURE_MINUTES=80.0
FREE_MARGIN=.5
HIT_MARGIN=1.5

def half(gw): return 1 if gw<=19 else 2

def selling_price(purchase,current):
    if any(type(n) is not int or n<0 for n in (purchase,current)): raise ValueError("Invalid player prices")
    return min(current,purchase+(current-purchase)//2) if current>=purchase else current

def resolve_sale_price(current,purchase=None,official=None):
    """Use official selling value first; calculate from known acquisition price otherwise.
    Unknown acquisition and selling prices remain unknown, not a fabricated market value.
    Prices are integer tenths of a million.
    """
    if type(current) is not int or current<0:raise ValueError("Invalid current price")
    if official is not None:
        if type(official) is not int or not 0<=official<=current:raise ValueError("Invalid or stale official selling price")
        return official
    return selling_price(purchase,current) if purchase is not None else None

def chip_history(used):
    """None = unavailable, not all chips unused. Two separate pools."""
    if used is None: return None
    if isinstance(used,list):
        lookup={"bboost":"BB","3xc":"TC","freehit":"FH","wildcard":"WC"}
        result={c:[] for c in CHIPS}
        for row in used:
            if not isinstance(row,dict) or row.get("name") not in lookup: raise ValueError("Unknown official chip record")
            result[lookup[row["name"]]].append(row.get("event"))
        used=result
    if not isinstance(used,dict) or set(used)!=set(CHIPS): raise ValueError("Provide complete chip usage history")
    marks=set();events=set()
    for code,rounds in used.items():
        for gw in rounds:
            if type(gw) is not int or not 1<=gw<=38: raise ValueError("Invalid chip gameweek")
            mark=(half(gw),code)
            if mark in marks: raise ValueError("Chip used twice in one half")
            if gw in events:raise ValueError("Multiple chips in one gameweek")
            events.add(gw);marks.add(mark)
    if any(b-a==1 for a,b in zip(sorted(used["FH"]),sorted(used["FH"])[1:])):raise ValueError("Consecutive Free Hits")
    return frozenset(marks),max(used["FH"],default=0)

def information_option_value(conditional_scores,weights):
    """Expected value of learning a verified future signal before acting.
    Rows are signal states, columns feasible actions, in common net FPL points.
    Never infer signal probabilities from unavailable data.
    """
    if not conditional_scores or len(conditional_scores)!=len(weights) or any(not isfinite(w) or w<0 for w in weights) or abs(fsum(weights)-1)>1e-9:
        raise ValueError("Invalid signal probabilities")
    n=len(conditional_scores[0])
    if not n or any(len(row)!=n or any(not isfinite(x) for x in row) for row in conditional_scores):raise ValueError("Incomplete signal-action matrix")
    wait=fsum(w*max(row) for w,row in zip(weights,conditional_scores))
    act=max(fsum(w*row[j] for w,row in zip(weights,conditional_scores)) for j in range(n))
    return max(0.0,wait-act)

def calibrated_move_gate(comparison,hit=False,calibrated=False):
    """Strict gate for a future admitted joint-scenario edition; unavailable today."""
    if not calibrated:return None
    interval=comparison["interval80"]
    return (comparison["net_ev"]>(HIT_MARGIN if hit else FREE_MARGIN) and interval[0]>0
            and comparison["probability_beats_roll"]>=(.60 if hit else .55))

@dataclass(frozen=True)
class State:
    ids:tuple
    bank:int
    ft:int
    prices:tuple
    used:frozenset
    last_fh:int
    score:float=0.0
    discounted:float=0.0
    moves:tuple=()
    root:str=""

def paired_delta(action,roll,weights=None):
    """For admitted matched scenarios only. No runtime use of research forecasts."""
    if not action or len(action)!=len(roll): raise ValueError("Matched scenarios required")
    w=[1/len(action)]*len(action) if weights is None else list(weights)
    if len(w)!=len(action) or any(not isfinite(x) or x<0 for x in w) or abs(fsum(w)-1)>1e-8: raise ValueError("Invalid scenario weights")
    values=[a-b for a,b in zip(action,roll)]
    if any(not isfinite(x) for x in values): raise ValueError("Invalid outcome")
    def q(p):
        mass=0
        for v,m in sorted(zip(values,w)):
            mass+=m
            if mass>=p-1e-12:return v
        return max(values)
    return {"net_ev":fsum(x*m for x,m in zip(values,w)),"probability_beats_roll":fsum(m for x,m in zip(values,w) if x>0),
            "interval80":[q(.1),q(.9)],"scenario_count":len(values)}

def _prob(value):
    if type(value) in (int, float) and isfinite(value):
        return min(1.0, max(0.0, float(value)))
    return None

def read_minutes_bins(row):
    """Read FPL Data 4-bin minutes when present. Older snapshots return None."""
    if not isinstance(row, dict):
        return None
    bins = row.get("minutes_bins")
    values = {}
    if isinstance(bins, dict):
        values = {
            "0": bins.get("0", bins.get(0)),
            "1-59": bins.get("1-59", bins.get("1_59")),
            "60-89": bins.get("60-89", bins.get("60_89")),
            "90": bins.get("90", bins.get(90)),
        }
    values = {
        "0": values.get("0", row.get("p_min_0")),
        "1-59": values.get("1-59", row.get("p_min_1_59")),
        "60-89": values.get("60-89", row.get("p_min_60_89")),
        "90": values.get("90", row.get("p_min_90")),
    }
    parsed = {key: _prob(val) for key, val in values.items()}
    if any(val is None for val in parsed.values()):
        return None
    total = sum(parsed.values())
    if total <= 0:
        return None
    if abs(total - 1.0) > 0.02:
        parsed = {key: val / total for key, val in parsed.items()}
    return parsed

def _week_bins(week):
    direct = read_minutes_bins(week)
    if direct:
        return direct
    fixtures = week.get("fixtures") or []
    rows = [read_minutes_bins(fixture) for fixture in fixtures]
    rows = [row for row in rows if row]
    if not rows:
        return None
    if len(rows) == 1:
        return rows[0]
    # Double gameweek: independent fixture bins, appearance if any fixture is played.
    zero = 1.0
    for row in rows:
        zero *= row["0"]
    appear = 1.0 - zero
    sixty = 1.0
    for row in rows:
        sixty *= 1.0 - (row["60-89"] + row["90"])
    sixty = 1.0 - sixty
    return {"0": zero, "1-59": max(0.0, appear - sixty), "60-89": sixty, "90": 0.0}

def week_appearance(week):
    """Appearance probability from FPL Data bins, else p_appear / appearance_probability."""
    bins = _week_bins(week)
    if bins:
        return 1.0 - bins["0"]
    fixtures=week.get("fixtures") or []
    miss=1.0; seen=False
    for fixture in fixtures:
        p=fixture.get("appearance_probability", fixture.get("p_appear", fixture.get("appearance_any_probability")))
        parsed=_prob(p)
        if parsed is not None:
            miss*=1-parsed; seen=True
    if seen: return 1-miss
    parsed=_prob(week.get("appearance_probability", week.get("p_appear")))
    if parsed is not None:
        return parsed
    xmins=week.get("xmins")
    if type(xmins) not in (int,float) or not isfinite(xmins) or xmins<=0: return 0.0
    if xmins>=89: return 1.0
    return min(1.0, float(xmins)/60.0)

def week_zero_prob(week):
    """P(M==0) from FPL Data 4-bin minutes, else 1-appearance."""
    bins=_week_bins(week)
    if bins:
        return bins["0"]
    dist=week.get("minutes_distribution") or week.get("minutes_pmf")
    if isinstance(dist, dict):
        for key in (0, "0", "m0", "zero"):
            if key in dist and type(dist[key]) in (int, float) and isfinite(dist[key]):
                return min(1.0, max(0.0, float(dist[key])))
        zero=dist.get("p_zero", dist.get("zero_probability"))
        if type(zero) in (int, float) and isfinite(zero):
            return min(1.0, max(0.0, float(zero)))
    if isinstance(dist, (list, tuple)) and dist and type(dist[0]) in (int, float):
        return min(1.0, max(0.0, float(dist[0])))
    return 1.0-week_appearance(week)

def week_sixty_prob(week):
    """P(M>=60) from FPL Data 4-bin minutes, else p_60+ / sixty_probability."""
    bins=_week_bins(week)
    if bins:
        return min(1.0, bins["60-89"] + bins["90"])
    fixtures=week.get("fixtures") or []
    miss=1.0; seen=False
    for fixture in fixtures:
        p=fixture.get("sixty_probability", fixture.get("sixty_minute_probability", fixture.get("p_60", fixture.get("p_60+"))))
        parsed=_prob(p)
        if parsed is not None:
            miss*=1-parsed; seen=True
    if seen: return 1-miss
    parsed=_prob(week.get("sixty_probability", week.get("p_60")))
    if parsed is not None:
        return parsed
    xmins=week.get("xmins")
    if type(xmins) not in (int, float) or not isfinite(xmins) or xmins<=0: return 0.0
    if xmins>=80: return min(1.0, 0.55+0.45*(float(xmins)-80)/10)
    return min(1.0, max(0.0, float(xmins)/90.0))

def bench_gk_expected_points(starter_zero, starter_sixty, bench_xpts):
    """Bench GK EV is starter non-appearance times bench expected points."""
    ev=max(0.0, starter_zero)*bench_xpts
    if starter_sixty>0.85:
        ev*=max(0.0, (1.0-starter_sixty)/0.15)
    return ev

def _conditional_points(points, appear):
    return 0.0 if appear<=1e-12 else points/appear

def _legal_partial(counts):
    d,m,f=counts[2],counts[3],counts[4]
    return 0<=d<=5 and 0<=m<=5 and 0<=f<=3 and d+m+f<=10

def _legal_final(counts):
    d,m,f=counts[2],counts[3],counts[4]
    return 3<=d<=5 and 2<=m<=5 and 1<=f<=3 and d+m+f==10

def expected_autosub_points(starters, bench, position, points, appear, zero=None, sixty=None):
    """Expected autosub points from independent appearance and bench order."""
    p={i:min(1.0,max(0.0,appear.get(i,1.0))) for i in list(starters)+list(bench)}
    gk=next(i for i in starters if position[i]==1)
    bench_gk=bench[0]
    p0=(zero or {}).get(gk, 1-p[gk])
    p60=(sixty or {}).get(gk, 0.0)
    ev=bench_gk_expected_points(p0, p60, points[bench_gk])
    out_starters=[i for i in starters if position[i]!=1]
    out_bench=list(bench[1:])
    dist={(0,0,0):1.0}
    for i in out_starters:
        nxt={}; pdnp=1-p[i]; pos=position[i]
        for key,prob in dist.items():
            nxt[key]=nxt.get(key,0.0)+prob*p[i]
            dnp=(key[0]+(pos==2), key[1]+(pos==3), key[2]+(pos==4))
            nxt[dnp]=nxt.get(dnp,0.0)+prob*pdnp
        dist=nxt
    start_counts=Counter(position[i] for i in starters)
    n=len(out_bench)
    for (dd,md,fd),prob in dist.items():
        if prob<=1e-15: continue
        remain={2:start_counts[2]-dd, 3:start_counts[3]-md, 4:start_counts[4]-fd}
        for mask in range(1<<n):
            bp=1.0; gained=0.0; counts=dict(remain)
            for k,b in enumerate(out_bench):
                plays=bool(mask&(1<<k))
                bp*=p[b] if plays else (1-p[b])
                if not plays or bp<=1e-15: continue
                trial=dict(counts); trial[position[b]]=trial.get(position[b],0)+1
                if _legal_partial(trial) and sum(trial[x] for x in (2,3,4))<=10:
                    # Accept the substitute only when a legal final XI remains reachable.
                    holes=10-sum(trial[x] for x in (2,3,4))
                    if holes>=0 and trial[2]<=5 and trial[3]<=5 and trial[4]<=3:
                        counts=trial
                        gained+=_conditional_points(points[b], p[b])
            if bp>1e-15: ev+=prob*bp*gained
    return ev

def captain_bonus_ev(captain, vice, points, appear, chip=""):
    mult=2 if chip=="TC" else 1
    pc=min(1.0,max(0.0,appear.get(captain,1.0)))
    return (points[captain]+(1-pc)*points[vice])*mult

def select_counted_lineup(ids, position, points, minutes, chip="", manual=None, appear=None, zero=None, sixty=None):
    """One legal XI/captain/bench rule for the search and UI, with autosub EV."""
    appear=appear or {i:1.0 if minutes[i]>=89 else (0.0 if minutes[i]<=0 else min(1.0, minutes[i]/60.0)) for i in ids}
    zero=zero or {i:1.0-appear[i] for i in ids}
    sixty=sixty or {i:0.0 if minutes[i]<60 else min(1.0, minutes[i]/90.0) for i in ids}
    groups={p:sorted((i for i in ids if position[i]==p),key=lambda i:(-points[i],-minutes[i],i)) for p in QUOTAS}
    if Counter(position[i] for i in ids)!=Counter(QUOTAS) or len(set(ids))!=15:raise ValueError("Invalid squad")
    def candidate(xi):
        ranked=sorted(xi,key=lambda i:(-points[i],-minutes[i],i))
        cap,vice=ranked[:2]
        bench=[i for i in groups[1] if i not in xi]+sorted((i for i in ids if i not in xi and position[i]!=1),key=lambda i:(-points[i],-minutes[i],i))
        base=fsum(points[i] for i in xi)
        bench_points=fsum(points[i] for i in bench)
        captain_bonus=captain_bonus_ev(cap,vice,points,appear,chip)
        autosub=0.0 if chip=="BB" else expected_autosub_points(xi,bench,position,points,appear,zero,sixty)
        bb=bench_points if chip=="BB" else 0.0
        return {"starters":xi,"bench":bench,"captain":cap,"vice":vice,"base_xi":base,"bench_points":bench_points,
                "captain_bonus":captain_bonus,"autosub_ev":autosub,"bench_boost_points":bb,
                "score":(fsum(points[i] for i in ids) if chip=="BB" else base+autosub)+captain_bonus}
    if manual is not None:
        x=list(manual);c=Counter(position[i] for i in x)
        if len(x)!=11 or len(set(x))!=11 or not set(x)<=set(ids) or c[1]!=1 or not 3<=c[2]<=5 or not 2<=c[3]<=5 or not 1<=c[4]<=3:raise ValueError("Invalid manual XI")
        return candidate(x)
    best=None
    for d in range(3,6):
        for m in range(2,6):
            f=10-d-m
            if not 1<=f<=3:continue
            x=groups[1][:1]+groups[2][:d]+groups[3][:m]+groups[4][:f]
            row=candidate(x)
            val=row["score"]
            if best is None or val>best[0]+1e-10:best=(val,x)
    return candidate(best[1])

def _released_week_scenarios(players, wi):
    rows=[]
    lengths=set()
    for p in players:
        week=p["weeks"][wi]
        scen=week.get("scenarios") or week.get("joint_scenarios")
        if not scen: return None
        lengths.add(len(scen)); rows.append((p["id"], scen))
    if len(lengths)!=1: return None
    n=lengths.pop()
    out=[]
    for k in range(n):
        draw={}
        for pid, scen in rows:
            item=scen[k]
            if isinstance(item, dict):
                minutes, pts = item.get("minutes", item.get("mins")), item.get("points", item.get("pts"))
            else:
                minutes, pts = item[0], item[1]
            if minutes is None or pts is None:
                return None
            draw[pid]=(int(minutes), float(pts))
        out.append(draw)
    return out

def released_scenario_weights(players, wi):
    """Exact FPL Data scenario probabilities when every player carries the same weights."""
    weights=None
    for p in players:
        scen=(p.get("weeks") or [{}])[wi].get("scenarios") or (p.get("weeks") or [{}])[wi].get("joint_scenarios")
        if not scen:
            return None
        current=[]
        for item in scen:
            if not isinstance(item, dict) or type(item.get("weight")) not in (int, float) or not isfinite(item["weight"]) or item["weight"]<0:
                return None
            current.append(float(item["weight"]))
        if weights is None:
            weights=current
        elif len(weights)!=len(current) or any(abs(a-b)>1e-12 for a,b in zip(weights, current)):
            return None
    if not weights or abs(fsum(weights)-1)>1e-6:
        return None
    return weights

def _unit(seed, sample, pid, gw):
    x=((seed+1)*1000003 + sample*9176 + pid*131 + gw*17) & 0xFFFFFFFF
    x ^= x >> 16; x = (x * 2246822519) & 0xFFFFFFFF
    x ^= x >> 13; x = (x * 3266489917) & 0xFFFFFFFF
    x ^= x >> 16
    return (x % 1000000) / 1000000.0

def minutes_week_scenarios(players, wi, samples=48, seed=17):
    """Deterministic minutes-derived appearance scenarios for one gameweek."""
    released=_released_week_scenarios(players, wi)
    if released: return released, "fpl_data_joint_scenarios"
    gw=players[0]["weeks"][wi]["gw"]
    draws=[]
    for s in range(samples):
        draw={}
        for p in players:
            week=p["weeks"][wi]
            appear=week_appearance(week)
            bins=_week_bins(week)
            draw_u=_unit(seed, s, p["id"], gw)
            if bins:
                if draw_u < bins["0"]:
                    draw[p["id"]]=(0, 0.0)
                    continue
                if draw_u < bins["0"] + bins["1-59"]:
                    mins=30
                elif draw_u < bins["0"] + bins["1-59"] + bins["60-89"]:
                    mins=75
                else:
                    mins=90
                cond=_conditional_points(week["xpts"], appear if appear>1e-12 else 1.0)
                draw[p["id"]]=(mins, cond)
                continue
            plays=draw_u < appear
            if plays:
                cond=_conditional_points(week["xpts"], appear if appear>1e-12 else 1.0)
                mins=max(1, int(round(week["xmins"] or 1)))
                draw[p["id"]]=(mins, cond)
            else:
                draw[p["id"]]=(0, 0.0)
        draws.append(draw)
    return draws, "minutes_derived_scenarios"

def score_squad(squad,wi,scenarios=None,chip="",manual=None,noise=None):
    """Single scoring interface. Use released joint scenarios only when supplied.
    On today's canonical draft, count deterministic XI + captain; autosub and
    joint-risk metrics remain null rather than guessing player availability.
    """
    players={p["id"]:p for p in squad};ids=tuple(sorted(players))
    if len(players)!=len(squad) or len(players)!=15 or max(Counter(p["team_id"] for p in squad).values())>3:raise ValueError("Invalid squad")
    pos={i:players[i]["element_type"] for i in ids}
    pts={i:players[i]["weeks"][wi]["xpts"]*(noise or {}).get(i,1) for i in ids}
    mins={i:players[i]["weeks"][wi]["xmins"] for i in ids}
    appear={i:week_appearance(players[i]["weeks"][wi]) for i in ids}
    zero={i:week_zero_prob(players[i]["weeks"][wi]) for i in ids}
    sixty={i:week_sixty_prob(players[i]["weeks"][wi]) for i in ids}
    if any(not isfinite(pts[i]) or not isfinite(mins[i]) for i in ids):raise ValueError("Invalid canonical score")
    released=_released_week_scenarios(squad, wi)
    if scenarios is None and released is None:
        result=select_counted_lineup(ids,pos,pts,mins,chip,manual,appear,zero,sixty)
    else:
        result=optimize_scenario_lineup(ids,pos,scenarios or released,chip,manual)
    return result | {"starters":[players[i] for i in result["starters"]],"bench":[players[i] for i in result["bench"]],
                     "captain":players[result["captain"]],"vice":players[result["vice"]]}

class Policy:
    def __init__(self,pool,horizon,depth=None,gamma=.9,width=8,max_hits=1,ft_value=FT_BENCHMARK,keeper_floor=KEEPER_FLOOR_POINTS,locked=(),min_xmins=0,banned=(),avoid_teams=()):
        self.p={int(p["id"]):p for p in pool}
        if len(self.p)!=len(pool):raise ValueError("Duplicate player ID")
        self.h=horizon
        self.gws=tuple(pool[0]["weeks"][i]["gw"] for i in range(horizon))
        if any(g!=self.gws[0]+i for i,g in enumerate(self.gws)):raise ValueError("Wrong gameweek alignment")
        self.x={};self.m={};self.a={};self.z={};self.s60={};self.pos={};self.club={};self.cost={};self.own={}
        for pid,p in self.p.items():
            rows=p["weeks"][:horizon]
            if len(rows)!=horizon or any(w["gw"]!=self.gws[i] or w.get("coverage") not in ("complete","blank") or not isfinite(w["xpts"]) or not isfinite(w["xmins"]) for i,w in enumerate(rows)):raise ValueError("Incomplete projection")
            self.x[pid]=tuple(w["xpts"] for w in rows);self.m[pid]=tuple(w["xmins"] for w in rows)
            self.a[pid]=tuple(week_appearance(w) for w in rows)
            self.z[pid]=tuple(week_zero_prob(w) for w in rows)
            self.s60[pid]=tuple(week_sixty_prob(w) for w in rows)
            self.pos[pid]=p["element_type"];self.club[pid]=p["team_id"];self.cost[pid]=p["price_tenths"]
            own=p.get("selected_by_percent")
            self.own[pid]=float(own) if type(own) in (int,float) and isfinite(own) else 0.0
        self.depth=min(horizon,max(1,horizon-2)) if depth is None else min(horizon,max(1,depth))
        if not 0<gamma<=1 or not isfinite(ft_value) or ft_value<0 or not isfinite(keeper_floor) or keeper_floor<0:raise ValueError("Invalid policy parameters")
        self.gamma=gamma;self.width=width;self.max_hits=max_hits
        self.ft_value=ft_value;self.keeper_floor=keeper_floor
        self.locked=frozenset(locked);self.min_xmins=min_xmins;self.banned=frozenset(banned);self.avoid_teams=frozenset(avoid_teams)
        self._score=lru_cache(maxsize=65536)(self._score_uncached)
        self._look=lru_cache(maxsize=32768)(self._look_uncached)
        self._targets=lru_cache(maxsize=4096)(self._target_uncached)
        self._draft=lru_cache(maxsize=512)(self._draft_uncached)
        self._pools={}
        baseline=self._cheap_baseline()
        for wi in range(horizon):
            for pos in QUOTAS:
                elig=[i for i in self.p if self.pos[i]==pos and i not in self.banned and self.club[i] not in self.avoid_teams and self.m[i][wi]>=self.min_xmins and any(m>0 for m in self.m[i][wi:])]
                val=lambda i:fsum((gamma**k)*x for k,x in enumerate(self.x[i][wi:]))
                marg=lambda i:self._marginal_gain(baseline,i,wi) if baseline else val(i)
                top=sorted(elig,key=lambda i:(-marg(i),-val(i),self.cost[i],i))[:12]
                cheap=sorted(elig,key=lambda i:(self.cost[i],-marg(i),i))[:5]
                # Also keep the best two at every price, so a tight budget still sees mid-priced upgrades.
                tiers={}
                for i in sorted(elig,key=lambda i:(-marg(i),-val(i),i)):
                    tier=tiers.setdefault(self.cost[i]//5,[])
                    if len(tier)<2:tier.append(i)
                self._pools[wi,pos]=tuple(dict.fromkeys(top+cheap+[i for t in tiers.values() for i in t]))
    def _cheap_baseline(self):
        chosen=[]; clubs=Counter()
        for pos,n in QUOTAS.items():
            ranked=sorted((i for i in self.p if self.pos[i]==pos), key=lambda i:(self.cost[i], i))
            for i in ranked:
                if clubs[self.club[i]]<3:
                    chosen.append(i); clubs[self.club[i]]+=1
                    if sum(self.pos[x]==pos for x in chosen)==n: break
        ids=tuple(sorted(chosen))
        return ids if self.legal(ids) else None
    def _marginal_gain(self, baseline, incoming, wi):
        """Counted-squad gain from inserting a candidate into a legal baseline."""
        if incoming in baseline: return 0.0
        same=[i for i in baseline if self.pos[i]==self.pos[incoming]]
        worst=min(same, key=lambda i:(fsum(self.x[i][wi:]), self.m[i][wi], i))
        nxt=tuple(sorted(incoming if a==worst else a for a in baseline))
        if not self.legal(nxt):
            for out in sorted(same, key=lambda i:(fsum(self.x[i][wi:]), i)):
                trial=tuple(sorted(incoming if a==out else a for a in baseline))
                if self.legal(trial):
                    nxt=trial; break
            else:
                return fsum(self.x[incoming][wi:])
        return self._look(nxt, wi)-self._look(baseline, wi)
    def legal(self,ids):
        return len(ids)==15==len(set(ids)) and Counter(self.pos[i] for i in ids)==Counter(QUOTAS) and max(Counter(self.club[i] for i in ids).values())<=3
    def _score_uncached(self,ids,wi,chip=""):
        pts={i:self.x[i][wi] for i in ids}
        mins={i:self.m[i][wi] for i in ids}
        appear={i:self.a[i][wi] for i in ids}
        zero={i:self.z[i][wi] for i in ids}
        sixty={i:self.s60[i][wi] for i in ids}
        return select_counted_lineup(ids,self.pos,pts,mins,chip,appear=appear,zero=zero,sixty=sixty)["score"]
    def _look_uncached(self,ids,wi):
        return fsum(self.gamma**(j-wi)*self._score(ids,j,"") for j in range(wi,self.h))
    def _target_uncached(self,ids,wi):
        """Whole counted-XI gain, not raw incoming-player points."""
        prev=self._look(ids,wi)
        # Candidate changes need not be individually affordable/legal; paired final legality is checked later.
        out=[]
        owned=set(ids)
        for o in ids:
            if o in self.locked:continue
            for i in self._pools[wi,self.pos[o]]:
                if i in owned:continue
                nxt=tuple(sorted(i if a==o else a for a in ids))
                gain=self._look(nxt,wi)-prev
                out.append((gain,o,i,nxt))
        return tuple(sorted(out,key=lambda r:(-r[0],r[1],r[2])))
    def _keeper_floor_passes(self,ids,wi,subs):
        """Avoid low-value standalone sales of a secure incumbent starting keeper.
        The floor is an explicit decision preference (points, not a start probability).
        Injury/low minutes, a blank, a multi-player restructuring, and chips are
        deliberately not hard-blocked; they still undergo whole-plan comparison.
        """
        if len(subs)!=1:return True
        o,i=subs[0]
        if self.pos[o]!=1:return True
        gks=[x for x in ids if self.pos[x]==1]
        near=range(wi,min(wi+2,self.h))
        secure=all(self.m[o][j]>=KEEPER_SECURE_MINUTES and o==min(gks,key=lambda x:(-self.x[x][j],-self.m[x][j],x)) for j in near)
        if not secure:return True
        nxt=tuple(sorted(i if a==o else a for a in ids))
        gain=fsum(self._score(nxt,j)-self._score(ids,j) for j in range(wi,self.h))
        return gain+1e-8>=self.keeper_floor
    def _bench_gk_budget_passes(self,ids,wi,subs):
        """Block expensive bench-GK upgrades when the starter is nailed."""
        if len(subs)!=1: return True
        out,incoming=subs[0]
        if self.pos[out]!=1: return True
        lineup=select_counted_lineup(ids,self.pos,{i:self.x[i][wi] for i in ids},{i:self.m[i][wi] for i in ids},
                                     appear={i:self.a[i][wi] for i in ids},
                                     zero={i:self.z[i][wi] for i in ids},
                                     sixty={i:self.s60[i][wi] for i in ids})
        starter=lineup["starters"][0] if self.pos[lineup["starters"][0]]==1 else next(i for i in lineup["starters"] if self.pos[i]==1)
        bench=lineup["bench"][0]
        if out!=bench: return True
        if self.cost[incoming]<=45 and self.cost[incoming]<=self.cost[out]+5: return True
        if self.cost[incoming]<=40: return True
        near=range(wi, min(wi+2, self.h))
        starter_absent=any(self.m[starter][j]<60 or self.a[starter][j]<0.7 or self.x[starter][j]==0 for j in near)
        blank_or_double=any(self.x[starter][j]==0 or self.m[starter][j]==0 for j in near)
        if starter_absent or blank_or_double: return True
        if self.s60[starter][wi]>0.85:
            nxt=tuple(sorted(incoming if a==out else a for a in ids))
            gain=self._score(nxt,wi)-self._score(ids,wi)
            freed=self.cost[out]-self.cost[incoming]
            # Require a clear counted EV edge after the extra bench spend.
            return gain>=1.5 and freed>=0
        return True
    def bench_gk_move_flag(self, ids, wi, out, incoming):
        lineup=select_counted_lineup(ids,self.pos,{i:self.x[i][wi] for i in ids},{i:self.m[i][wi] for i in ids},
                                     appear={i:self.a[i][wi] for i in ids},
                                     zero={i:self.z[i][wi] for i in ids},
                                     sixty={i:self.s60[i][wi] for i in ids})
        if self.pos[out]!=1 or out!=lineup["bench"][0] or self.cost[incoming]<=45:
            return None
        starter=next(i for i in lineup["starters"] if self.pos[i]==1)
        ev=bench_gk_expected_points(self.z[starter][wi], self.s60[starter][wi], self.x[incoming][wi])
        return {"out_id":out,"in_id":incoming,"bench_gk_ev":round(ev,3),
                "freed_budget_tenths":self.cost[out]-self.cost[incoming],
                "starter_sixty":round(self.s60[starter][wi],3),
                "note":"Non-cheap bench goalkeeper move; value is starter non-appearance EV, not horizon xPts."}
    def _transition(self,s,wi,subs,chip=""):
        outs=[o for o,i in subs];ins=[i for o,i in subs]
        if len(set(outs))!=len(outs) or len(set(ins))!=len(ins) or any(o not in s.ids or o in self.locked or i in s.ids or i in self.banned or self.club[i] in self.avoid_teams or self.pos[o]!=self.pos[i] or self.m[i][wi]<self.min_xmins for o,i in subs):return None
        if len(subs)>20 and chip not in ("FH","WC"):return None
        if chip:
            mark=(half(self.gws[wi]),chip)
            if mark in s.used or (self.gws[wi]==1 and chip in ("FH","WC")) or (chip=="FH" and self.gws[wi]==s.last_fh+1):return None
        sale=dict(s.prices)
        bank=s.bank+sum(sale[o] for o in outs)-sum(self.cost[i] for i in ins)
        ids=tuple(sorted((set(s.ids)-set(outs))|set(ins)))
        if bank<0 or not self.legal(ids):return None
        if not chip and not self._keeper_floor_passes(s.ids,wi,subs):return None
        if not chip and not self._bench_gk_budget_passes(s.ids,wi,subs):return None
        for o,i in subs:sale.pop(o);sale[i]=self.cost[i]
        hits=0 if chip in ("FH","WC") else max(0,len(subs)-s.ft)
        if hits>self.max_hits:return None
        ft=s.ft if chip in ("FH","WC") else min(5,max(0,s.ft-len(subs))+1)
        pts=self._score(ids,wi,chip)-4*hits
        row={"gw_offset":wi,"gw":self.gws[wi],"moves":[{"out_id":o,"out":self.p[o]["name"],"in_id":i,"in":self.p[i]["name"]} for o,i in subs],
            "active_chip":chip or None,"hits":hits,"score":pts,"bank":bank,"ft_before":s.ft,"ft_after":ft,"squad_ids":ids}
        used=s.used|({(half(self.gws[wi]),chip)} if chip else set())
        return State(s.ids if chip=="FH" else ids,s.bank if chip=="FH" else bank,ft,s.prices if chip=="FH" else tuple(sorted(sale.items())),frozenset(used),self.gws[wi] if chip=="FH" else s.last_fh,s.score+pts,s.discounted+self.gamma**wi*pts,s.moves+(row,),s.root or ("chip" if chip else "hit" if hits else "transfer" if subs else "roll"))
    def _ordinary(self,s,wi):
        yield ()
        if wi>=self.depth:return
        sale=dict(s.prices)
        candidates=self._targets(s.ids,wi)
        singles=[];funders=[]
        for gain,o,i,ids in candidates:
            delta=sale[o]-self.cost[i]
            if delta+s.bank>=0 and self.legal(ids):
                singles.append((gain,o,i))
                if delta>0:funders.append((delta,gain,o,i))
        # Root shortlist prioritizes counted whole-team value; reserve funding routes.
        top=singles[:12]
        for _,o,i in top:
            if self._keeper_floor_passes(s.ids,wi,((o,i),)):yield ((o,i),)
        if s.ft+self.max_hits<2:return
        mix=list(dict.fromkeys([(o,i) for _,o,i in top[:8]]+[(o,i) for _,_,o,i in sorted(funders,reverse=True)[:5]]+[(o,i) for _,o,i,_ in candidates[:8]]))
        for a,b in combinations(mix,2):
            if a[0]!=b[0] and a[1]!=b[1]:yield (a,b)
        if s.ft+self.max_hits>=3 and wi==0:
            for picks in combinations(mix[:8],3):
                if len({o for o,i in picks})==len({i for o,i in picks})==3:yield picks
    def _draft_uncached(self,ids,bank,prices,wi,chip):
        # Use current squad and own selling prices; incoming at buy price.
        sale=dict(prices);budget=bank+sum(sale.values())
        values={i:(self.x[i][wi] if chip=="FH" else fsum(self.gamma**(j-wi)*self.x[i][j] for j in range(wi,self.h))) for i in self.p}
        costs={i:sale.get(i,self.cost[i]) for i in self.p}
        best=ids;bestval=self._score(ids,wi,"") if chip=="FH" else self._look(ids,wi)
        for lam in (0,.04,.1,.2,.4,1.0):
            chosen=[];clubs=Counter()
            for pos,n in QUOTAS.items():
                ranked=sorted((i for i in self.p if self.pos[i]==pos),key=lambda i:(-(values[i]-lam*costs[i]),costs[i],i))
                for i in ranked:
                    if clubs[self.club[i]]<3:
                        chosen.append(i);clubs[self.club[i]]+=1
                        if sum(self.pos[x]==pos for x in chosen)==n:break
            cand=tuple(sorted(chosen))
            if not self.legal(cand) or (set(ids)&self.locked)-set(cand) or any(i in self.banned or self.club[i] in self.avoid_teams or self.m[i][wi]<self.min_xmins for i in set(cand)-set(ids)) or sum(costs[i] for i in cand)>budget:continue
            val=self._score(cand,wi,"") if chip=="FH" else self._look(cand,wi)
            if val>bestval:best,bestval=cand,val
        # The price-weighted greedy can leave money or points unused: improve it by swaps.
        score=lambda x:self._score(x,wi,"") if chip=="FH" else self._look(x,wi)
        while True:
            move=None;spent=sum(costs[i] for i in best)
            for o in best:
                if o in self.locked:continue
                for i in self._pools[wi,self.pos[o]]:
                    if i in best or spent-costs[o]+costs[i]>budget:continue
                    cand=tuple(sorted(i if a==o else a for a in best))
                    if not self.legal(cand) or i in self.banned or self.club[i] in self.avoid_teams or self.m[i][wi]<self.min_xmins:continue
                    val=score(cand)
                    if val>bestval+1e-8:move,bestval=cand,val
            if move is None:break
            best=move
        subs=[]
        for pos in QUOTAS:
            subs+=list(zip(sorted(i for i in set(ids)-set(best) if self.pos[i]==pos),sorted(i for i in set(best)-set(ids) if self.pos[i]==pos)))
        return tuple(subs)
    def search(self,ids,bank,ft,sale_prices,used=None,progress=None):
        if not self.legal(tuple(ids)) or type(bank) is not int or bank<0 or type(ft) is not int or not 0<=ft<=5:raise ValueError("Invalid squad or bank/FT")
        if any(type(sale_prices.get(i,self.cost[i])) is not int or not 0<=sale_prices.get(i,self.cost[i])<=self.cost[i] for i in ids):raise ValueError("Invalid selling price")
        hist=chip_history(used);marks,last=hist if hist else (frozenset(),0)
        initial=State(tuple(sorted(ids)),bank,ft,tuple(sorted((i,sale_prices.get(i,self.cost[i])) for i in ids)),marks,last)
        groups={("",False): [initial]}
        for wi in range(self.h):
            nxt={}
            for states in groups.values():
                for s in states:
                    ordinary=list(self._ordinary(s,wi))
                    options=[(sub,"") for sub in ordinary]
                    if hist is not None:
                        for chip in CHIPS:
                            if (half(self.gws[wi]),chip) in s.used:continue
                            if chip in ("BB","TC"):
                                # Compare chip with no move and bounded feasible transfer alternatives.
                                options.extend((sub,chip) for sub in ordinary[:7])
                            else:
                                options.append((self._draft(s.ids,s.bank,s.prices,wi,chip),chip))
                    for subs,chip in options:
                        child=self._transition(s,wi,subs,chip)
                        if child is None:continue
                        root=child.root
                        has_hit=any(row["hits"] for row in child.moves)
                        key=(child.ids,child.bank,child.ft,child.prices,child.used,child.last_fh)
                        bucket=nxt.setdefault((root,has_hit),{})
                        old=bucket.get(key)
                        if old is None or child.discounted>old.discounted+1e-8:bucket[key]=child
                        # Paired deterministic counterfactual: identical root roll,
                        # but without the additional transfer it banks. Never select it.
                        if wi==0 and root=="roll" and ft<5:
                            child2=replace(child,root="roll_no_bonus",ft=child.ft-1)
                            key2=(child2.ids,child2.bank,child2.ft,child2.prices,child2.used,child2.last_fh)
                            nxt.setdefault(("roll_no_bonus",False),{})[key2]=child2
            groups={}
            for root,states in nxt.items():
                def rank(s):
                    rem=(self.gamma**(wi+1))*self._look(s.ids,wi+1) if wi+1<self.h else 0
                    return (s.discounted+rem+(self.gamma**self.h)*self.ft_value*s.ft,s.score,-sum(len(r["moves"]) for r in s.moves))
                groups[root]=sorted(states.values(),key=rank,reverse=True)[:self.width]
            if progress:progress(wi+1)
        if not any(k[0]=="roll" for k in groups):raise ValueError("No feasible roll counterfactual")
        # Common literal points comparison, plus explicit terminal flexibility. Chip gains never include this artificial value.
        def value(s):return s.score+self.ft_value*s.ft+0.1*(s.bank/10)
        finalists={key:max(states,key=lambda s:((s.score if key[0]=="chip" else value(s)),s.score,-sum(len(r["moves"]) for r in s.moves))) for key,states in groups.items()}
        # Always retain no-hit and roll-now roots as distinct alternatives.
        # Compare literal points for chip choices; bank and FT value are search settings.
        no_hit=max((s for (root,hit),s in finalists.items() if not hit and root!="roll_no_bonus"),key=value)
        admissible={}
        for (root,hit),c in finalists.items():
            if root=="roll_no_bonus":continue
            if hit and (c.score-no_hit.score<HIT_MARGIN or value(c)<=value(no_hit)):continue
            old=admissible.get(root)
            if old is None or (c.score>old.score if root=="chip" else value(c)>value(old)):admissible[root]=c
        roll=admissible.get("roll") or finalists["roll",False]
        chosen=roll;choice="roll"
        no_bonus_candidates=[s for (root,hit),s in finalists.items() if root=="roll_no_bonus"]
        no_bonus=max(no_bonus_candidates,key=value) if no_bonus_candidates else None
        dynamic_ft=0.0 if ft==5 else (round(value(roll)-value(no_bonus),2) if no_bonus else None)
        for root,c in admissible.items():
            if root=="roll":continue
            margin=HIT_MARGIN if any(w["hits"] for w in c.moves) else FREE_MARGIN
            if c.score-roll.score>=margin and (c.score>chosen.score+1e-8 if root=="chip" else value(c)>value(chosen)+1e-8):
                chosen=c;choice=root
        best=admissible | {"no_hit":no_hit}
        scenario=self._scenario_comparison(chosen, roll)
        if choice!="roll" and scenario["probability_beats_roll"] is not None:
            hit=any(w["hits"] for w in chosen.moves)
            if scenario["probability_beats_roll"] < (.60 if hit else .55) or scenario["interval80"][0] <= 0:
                chosen=roll; choice="roll"
                scenario=self._scenario_comparison(chosen, roll)
        def view(s):
            return {"score":round(s.score,2),"bank":s.bank,"ft":s.ft,"moves":list(s.moves),"final_ids":list(s.ids)}
        decision={"verdict":choice.upper(),"net_ev":round(chosen.score-roll.score,2),
                  "roll_counterfactual":round(roll.score,2),"no_hit_counterfactual":round(no_hit.score,2),"bank_value_benchmark_per_million":0.1,"ft_opportunity_value":dynamic_ft,
                  "terminal_ft_delta":round(self.ft_value*(roll.ft-chosen.ft),2),
                  "information_value":None,"information_note":"Future news value is not quantifiable without admitted scenario data; the roll continuation retains the decision option.",
                  "probability_beats_roll":None if scenario["probability_beats_roll"] is None else round(scenario["probability_beats_roll"],4),
                  "interval80":None if scenario["interval80"] is None else [round(scenario["interval80"][0],2), round(scenario["interval80"][1],2)],
                  "rank_eo_delta":round(scenario.get("rank_eo_delta") or 0.0, 2),
                  "eo_source":"official_fpl_ownership",
                  "risk_data_status":scenario["risk_data_status"],
                  "terminal_ft_benchmark":self.ft_value,"terminal_ft_sensitivity":FT_SENSITIVITY,
                  "sensitivity_net_value":round(chosen.score-roll.score+FT_SENSITIVITY*(chosen.ft-roll.ft),2),
                  "chip_usage_status":"verified_input" if hist is not None else "unknown_chips_withheld",
                  "chip_expiry_gw":{"first":19,"second":38},"search_depth":self.depth,
                  "future_chip_note":"Future chip suggestions are provisional; no chip committed outside the verified expiry horizon.",
                  "keeper_floor_points":self.keeper_floor,"keeper_secure_minute_threshold":KEEPER_SECURE_MINUTES,
                  "method":"bounded whole-squad rollout; autosub-aware counted EV; scenario roll comparison; terminal FT benchmark",
                  "explanation":"Roll has the highest defensible current action value." if choice=="roll" else "Action clears the predeclared margin against the optimized roll continuation."}
        return {"recommended":view(chosen),"roll":view(roll),"alternatives":{k:view(v) for k,v in best.items()},"decision":decision}

    def _locked_plan(self, state):
        plan=[]
        for row in state.moves:
            ids=tuple(row["squad_ids"]); wi=row["gw_offset"]
            lineup=select_counted_lineup(ids,self.pos,{i:self.x[i][wi] for i in ids},{i:self.m[i][wi] for i in ids},
                                         row.get("active_chip") or "", appear={i:self.a[i][wi] for i in ids},
                                         zero={i:self.z[i][wi] for i in ids}, sixty={i:self.s60[i][wi] for i in ids})
            plan.append({"gw":row["gw"],"starters":lineup["starters"],"bench":lineup["bench"],
                         "captain_id":lineup["captain"],"vice_id":lineup["vice"],
                         "hits":row["hits"],"active_chip":row.get("active_chip")})
        return plan

    def _scenario_comparison(self, action, roll):
        players=list(self.p.values())
        status="minutes_derived_scenarios"
        paths=[]
        try:
            squad=[{"id":p["id"],"weeks":p["weeks"]} for p in players]
            weights=released_scenario_weights(squad, 0)
            joint_draws=_released_week_scenarios(squad, 0) if weights else None
            if joint_draws and len(joint_draws)==len(weights):
                status="fpl_data_joint_scenarios"
                gws=list(self.gws)
                joint=[]
                for draw in joint_draws:
                    path={gws[0]: draw}
                    for wi in range(1, self.h):
                        path[gws[wi]]={p["id"]: (int(round(p["weeks"][wi]["xmins"] or 0)), float(p["weeks"][wi]["xpts"] or 0)) for p in players}
                    joint.append(path)
                n=len(joint)
            else:
                weights=None
                for wi in range(self.h):
                    draws, status_wi = minutes_week_scenarios(squad, wi)
                    if status_wi=="fpl_data_joint_scenarios": status=status_wi
                    paths.append(draws)
                n=min(len(p) for p in paths)
                joint=[]
                gws=list(self.gws)
                for k in range(n):
                    joint.append({gws[wi]: paths[wi][k] for wi in range(self.h)})
            compared=compare_locked_plans(self._locked_plan(action), self._locked_plan(roll), self.pos, joint,
                                          calibrated=status=="fpl_data_joint_scenarios", weights=weights)
            eo=0.0
            if action.moves and roll.moves:
                a0=set(action.moves[0]["squad_ids"]); r0=set(roll.moves[0]["squad_ids"])
                eo=fsum(self.own[i] for i in a0-r0)-fsum(self.own[i] for i in r0-a0)
            compared["rank_eo_delta"]=eo
            compared["risk_data_status"]=status
            compared["scenario_weights"]=weights
            return compared
        except (ValueError, KeyError, IndexError):
            return {"probability_beats_roll":None,"interval80":None,"rank_eo_delta":0.0,
                    "risk_data_status":"scenario comparison unavailable"}


def sensitivity_search(engine,ids,bank,ft,sale_prices,used=None,progress=None,previous_plan=None,rank_posture="balanced",rivals=None,user_points=None,news=None):
    """Independent full searches over FT values × time decay. Never treat
    sensitivity as calibrated probability. If the headline verdict flips,
    choose the baseline engine's optimized roll continuation, not static hold.
    """
    total=1+len(SENSITIVITY_FT_VALUES)*len(SENSITIVITY_DECAYS)
    def tick(run,n):
        if progress:progress(run*engine.h+n,total*engine.h)
    base=engine.search(ids,bank,ft,sale_prices,used=used,progress=lambda n:tick(0,n))
    baseline=base["decision"]["verdict"]
    trials=[];run=1
    for decay in SENSITIVITY_DECAYS:
        alt=Policy(list(engine.p.values()),engine.h,engine.depth,decay,engine.width,engine.max_hits,keeper_floor=engine.keeper_floor,locked=engine.locked,min_xmins=engine.min_xmins,banned=engine.banned,avoid_teams=engine.avoid_teams)
        for value in SENSITIVITY_FT_VALUES:
            alt.ft_value=value
            result=alt.search(ids,bank,ft,sale_prices,used=used,progress=lambda n:tick(run,n))
            d=result["decision"]
            first=result["recommended"]["moves"][0]
            trials.append({"ft_value":value,"decay":decay,"verdict":d["verdict"],"net_ev":d["net_ev"],
                           "moves":first["moves"],"chip":first["active_chip"]})
            run+=1
        for cache in (alt._score,alt._look,alt._targets,alt._draft):cache.cache_clear()
        del alt
    flips=any(t["verdict"]!=baseline for t in trials)
    d=base["decision"]
    d["sensitivity"]={"status":"close_call_roll" if flips else "stable_verdict","baseline_verdict":baseline,
                      "trials":trials,"calibrated":False}
    if flips:
        base["alternatives"]["before_sensitivity"]=base["recommended"]
        base["recommended"]=base["roll"]
        d.update(verdict="ROLL",net_ev=0.0,terminal_ft_delta=0.0,sensitivity_net_value=0.0,
                 explanation="Close call: the recommendation changes under reasonable FT values or time decay. Roll now and re-optimize next deadline.")
    from decision_hybrid import apply_policy_overlays
    return apply_policy_overlays(base, engine, ids, previous_plan, rank_posture, rivals, user_points, news)


def score_realized_lineup(starters,bench,captain,vice,positions,outcomes,chip=None):
    """Score one actual/joint scenario with exact legal substitutions and captain fallback.
    All player outcomes must be supplied, including negative FPL points and zero-minute DNP.
    """
    ids=list(starters)+list(bench)
    if len(starters)!=11 or len(bench)!=4 or len(set(ids))!=15 or captain not in starters or vice not in starters or captain==vice:
        raise ValueError("Invalid scenario squad/captain")
    if Counter(positions[i] for i in ids)!=Counter(QUOTAS):raise ValueError("Invalid squad positions")
    def legal_xi(x):
        c=Counter(positions[i] for i in x)
        return c[1]==1 and 3<=c[2]<=5 and 2<=c[3]<=5 and 1<=c[4]<=3
    if not legal_xi(starters) or positions[bench[0]]!=1:raise ValueError("Invalid formation or bench order")
    if any(i not in outcomes or type(outcomes[i][0]) is not int or outcomes[i][0]<0 or not isfinite(outcomes[i][1]) or (not outcomes[i][0] and outcomes[i][1]!=0) for i in ids):
        raise ValueError("Missing or invalid scenario outcome")
    def played(i):return outcomes[i][0]>0
    if chip=="BB":
        counted=ids
    else:
        # Keep nominal slots for DNPs. Reserve goalkeeper can only occupy a GK slot.
        nominal=list(starters)
        gk=next(i for i in starters if positions[i]==1)
        if not played(gk) and played(bench[0]):nominal[nominal.index(gk)]=bench[0]
        # Find lexicographically highest-priority legal bench combination, then
        # maximize the number of available substitutes when assignments tie.
        def fill(k,xi,masks):
            if k==len(bench):return (tuple(masks),xi)
            b=bench[k]
            best=fill(k+1,xi,masks+[0])
            if played(b):
                for j,o in enumerate(xi):
                    if positions[o]==1 or played(o):continue
                    nx=xi[:];nx[j]=b
                    if legal_xi(nx):
                        opt=fill(k+1,nx,masks+[1])
                        if opt[0]>best[0]:best=opt
            return best
        _,nominal=fill(1,nominal,[])
        counted=[i for i in nominal if played(i)]
    cap=captain if played(captain) else vice if played(vice) else None
    return fsum(outcomes[i][1] for i in counted)+(outcomes[cap][1]*(2 if chip=="TC" else 1) if cap is not None else 0)

def optimize_scenario_lineup(ids,positions,scenarios,chip="",manual=None):
    """Exact enumeration for supplied joint outcomes; not callable on unreleased data.
    Optimizes bench order and captain pair on the same scenarios. The caller must
    validate released scenario identity/calibration before supplying outcomes.
    """
    from itertools import permutations,product
    if not scenarios:raise ValueError("No verified scenarios")
    # Equal weight draws; shared player score paths preserve correlations.
    for o in scenarios:
        if not all(i in o for i in ids):raise ValueError("Incomplete joint scenario")
    n=len(scenarios)
    g={p:[i for i in ids if positions[i]==p] for p in QUOTAS}
    means={i:fsum(o[i][1] for o in scenarios)/n for i in ids}
    cap_ev={(c,v):fsum(o[c][1] if o[c][0]>0 else o[v][1] if o[v][0]>0 else 0 for o in scenarios)/n*(2 if chip=="TC" else 1) for c in ids for v in ids if c!=v}
    if manual is None:
        xis=(list(a+b+c+d) for nd in range(3,6) for nm in range(2,6) if 1<=10-nd-nm<=3
             for a,b,c,d in product(combinations(g[1],1),combinations(g[2],nd),combinations(g[3],nm),combinations(g[4],10-nd-nm)))
    else:xis=[list(manual)]
    best=None
    for xi in xis:
        c,v=max(((c,v) for c in xi for v in xi if c!=v),key=lambda z:(cap_ev[z],means[z[0]],-z[0],-z[1]))
        reserve=[i for i in g[1] if i not in xi]
        out=[i for i in ids if i not in xi and positions[i]!=1]
        orders=permutations(out) if chip!="BB" else [tuple(out)]
        base=fsum(means[i] for i in xi);bench_pts=fsum(means[i] for i in ids if i not in xi)
        for order in orders:
            bench=reserve+list(order)
            sc=fsum(score_realized_lineup(xi,bench,c,v,positions,o,chip) for o in scenarios)/n
            if best is None or sc>best["score"]+1e-10:
                best={"starters":xi,"bench":bench,"captain":c,"vice":v,"score":sc,"base_xi":base,"bench_points":bench_pts,
                      "captain_bonus":cap_ev[c,v],"autosub_ev":0.0 if chip=="BB" else sc-base-cap_ev[c,v],
                      "bench_boost_points":bench_pts if chip=="BB" else 0.0}
    if best is None:raise ValueError("No legal XI for scenario")
    return best


def score_plan_scenarios(locked_plan,positions,joint_paths):
    """Sample-vector evaluation for one locked plan on common predeadline paths.
    All week-level XIs/captains must already be chosen ex ante. Never choose
    actions after seeing individual outcomes; dynamic reoptimization requires
    previously defined information states. These are not production forecasts.
    """
    if not locked_plan or not joint_paths:raise ValueError("Missing locked plan or paths")
    gws=[w["gw"] for w in locked_plan]
    if any(gws[i]!=gws[i-1]+1 for i in range(1,len(gws))):raise ValueError("Noncontiguous plan")
    vectors=[]
    for path in joint_paths:
        if set(path)!=set(gws):raise ValueError("Mismatched shared gameweeks")
        total=0.0
        for w in locked_plan:
            hits=w["hits"];chip=w.get("active_chip")
            if type(hits) is not int or hits<0 or (chip in ("WC","FH") and hits):raise ValueError("Illegal hit accounting")
            total+=score_realized_lineup(w["starters"],w["bench"],w["captain_id"],w["vice_id"],positions,path[w["gw"]],chip)-4*hits
        vectors.append(total)
    return vectors

def compare_locked_plans(action,roll,positions,joint_paths,calibrated=False,weights=None):
    """Paired variance across joint outcomes; 80% outcome interval, not a CI on mean."""
    if [w["gw"] for w in action]!=[w["gw"] for w in roll]:raise ValueError("Plan horizons differ")
    a=score_plan_scenarios(action,positions,joint_paths)
    b=score_plan_scenarios(roll,positions,joint_paths)
    result=paired_delta(a,b,weights)
    if weights:
        result["action_mean"]=fsum(x*m for x,m in zip(a,weights)); result["roll_mean"]=fsum(x*m for x,m in zip(b,weights))
    else:
        result["action_mean"]=fsum(a)/len(a);result["roll_mean"]=fsum(b)/len(b)
    result["calibrated"]=bool(calibrated)
    result["passes_move_gate"]=calibrated_move_gate(result,hit=any(w["hits"] for w in action),calibrated=calibrated)
    return result
