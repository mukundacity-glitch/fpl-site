"""Deterministic, bounded whole-squad decision search on canonical xPts.

No predictive model, fabricated probability, or second availability adjustment.
The canonical producer does not yet release validated joint outcome paths;
decision risk is explicitly unavailable until such an edition is admitted.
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
# Explicit no-calibration noise floor: no routine free move for less than two
# actual expected net points versus the fully reoptimized roll.
UNCALIBRATED_FREE_MARGIN=2.0
UNCALIBRATED_HIT_MARGIN=2.5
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

def select_counted_lineup(ids, position, points, minutes, chip="", manual=None):
    """One deterministic legal XI/captain/bench rule for the search and UI."""
    groups={p:sorted((i for i in ids if position[i]==p),key=lambda i:(-points[i],-minutes[i],i)) for p in QUOTAS}
    if Counter(position[i] for i in ids)!=Counter(QUOTAS) or len(set(ids))!=15:raise ValueError("Invalid squad")
    def candidate(xi):
        ranked=sorted(xi,key=lambda i:(-points[i],-minutes[i],i))
        cap,vice=ranked[:2]
        bench=[i for i in groups[1] if i not in xi]+sorted((i for i in ids if i not in xi and position[i]!=1),key=lambda i:(-points[i],-minutes[i],i))
        base=fsum(points[i] for i in xi)
        bench_points=fsum(points[i] for i in bench)
        captain_bonus=points[cap]*(2 if chip=="TC" else 1)
        bb=bench_points if chip=="BB" else 0.0
        return {"starters":xi,"bench":bench,"captain":cap,"vice":vice,"base_xi":base,"bench_points":bench_points,
                "captain_bonus":captain_bonus,"autosub_ev":None,"bench_boost_points":bb,"score":base+captain_bonus+bb}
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
            # compare scores without computing full breakdown on every formation
            val=fsum(points[i] for i in (ids if chip=="BB" else x))+max(points[i] for i in x)*(2 if chip=="TC" else 1)
            if best is None or val>best[0]+1e-10:best=(val,x)
    return candidate(best[1])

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
    if any(not isfinite(pts[i]) or not isfinite(mins[i]) for i in ids):raise ValueError("Invalid canonical score")
    if scenarios is None:
        result=select_counted_lineup(ids,pos,pts,mins,chip,manual)
    else:
        result=optimize_scenario_lineup(ids,pos,scenarios,chip,manual)
    return result | {"starters":[players[i] for i in result["starters"]],"bench":[players[i] for i in result["bench"]],
                     "captain":players[result["captain"]],"vice":players[result["vice"]]}

class Policy:
    def __init__(self,pool,horizon,depth=None,gamma=.9,width=8,max_hits=1,ft_value=FT_BENCHMARK,keeper_floor=KEEPER_FLOOR_POINTS,locked=(),min_xmins=0,banned=(),avoid_teams=()):
        self.p={int(p["id"]):p for p in pool}
        if len(self.p)!=len(pool):raise ValueError("Duplicate player ID")
        self.h=horizon
        self.gws=tuple(pool[0]["weeks"][i]["gw"] for i in range(horizon))
        if any(g!=self.gws[0]+i for i,g in enumerate(self.gws)):raise ValueError("Wrong gameweek alignment")
        self.x={};self.m={};self.pos={};self.club={};self.cost={}
        for pid,p in self.p.items():
            rows=p["weeks"][:horizon]
            if len(rows)!=horizon or any(w["gw"]!=self.gws[i] or w.get("coverage") not in ("complete","blank") or not isfinite(w["xpts"]) or not isfinite(w["xmins"]) for i,w in enumerate(rows)):raise ValueError("Incomplete projection")
            self.x[pid]=tuple(w["xpts"] for w in rows);self.m[pid]=tuple(w["xmins"] for w in rows)
            self.pos[pid]=p["element_type"];self.club[pid]=p["team_id"];self.cost[pid]=p["price_tenths"]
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
        for wi in range(horizon):
            for pos in QUOTAS:
                elig=[i for i in self.p if self.pos[i]==pos and i not in self.banned and self.club[i] not in self.avoid_teams and self.m[i][wi]>=self.min_xmins and any(m>0 for m in self.m[i][wi:])]
                val=lambda i:fsum((gamma**k)*x for k,x in enumerate(self.x[i][wi:]))
                top=sorted(elig,key=lambda i:(-val(i),self.cost[i],i))[:12]
                cheap=sorted(elig,key=lambda i:(self.cost[i],-val(i),i))[:5]
                self._pools[wi,pos]=tuple(dict.fromkeys(top+cheap))
    def legal(self,ids):
        return len(ids)==15==len(set(ids)) and Counter(self.pos[i] for i in ids)==Counter(QUOTAS) and max(Counter(self.club[i] for i in ids).values())<=3
    def _score_uncached(self,ids,wi,chip=""):
        pts={i:self.x[i][wi] for i in ids}
        mins={i:self.m[i][wi] for i in ids}
        return select_counted_lineup(ids,self.pos,pts,mins,chip)["score"]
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
        # Protect both the secure first-choice keeper and his cheap backup.
        # If neither keeper is secure this floor is not applied (injury cover).
        secure=all(self.m[min(gks,key=lambda x:(-self.x[x][j],-self.m[x][j],x))][j]>=KEEPER_SECURE_MINUTES for j in near)
        if not secure:return True
        nxt=tuple(sorted(i if a==o else a for a in ids))
        gain=fsum(self._score(nxt,j)-self._score(ids,j) for j in range(wi,self.h))
        return gain+1e-8>=self.keeper_floor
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
            if hit and (c.score-no_hit.score<UNCALIBRATED_HIT_MARGIN or value(c)<=value(no_hit)):continue
            old=admissible.get(root)
            if old is None or (c.score>old.score if root=="chip" else value(c)>value(old)):admissible[root]=c
        roll=admissible.get("roll") or finalists["roll",False]
        chosen=roll;choice="roll"
        no_bonus_candidates=[s for (root,hit),s in finalists.items() if root=="roll_no_bonus"]
        no_bonus=max(no_bonus_candidates,key=value) if no_bonus_candidates else None
        dynamic_ft=0.0 if ft==5 else (round(value(roll)-value(no_bonus),2) if no_bonus else None)
        for root,c in admissible.items():
            if root=="roll":continue
            margin=UNCALIBRATED_HIT_MARGIN if any(w["hits"] for w in c.moves) else UNCALIBRATED_FREE_MARGIN
            if root=="chip" and (19 if half(self.gws[0])==1 else 38)>self.gws[-1]:continue
            if c.score-roll.score>=margin and (c.score>chosen.score+1e-8 if root=="chip" else value(c)>value(chosen)+1e-8):
                chosen=c;choice=root
        best=admissible | {"no_hit":no_hit}
        def view(s):
            return {"score":round(s.score,2),"bank":s.bank,"ft":s.ft,"moves":list(s.moves),"final_ids":list(s.ids)}
        decision={"verdict":choice.upper(),"net_ev":round(chosen.score-roll.score,2),
                  "roll_counterfactual":round(roll.score,2),"no_hit_counterfactual":round(no_hit.score,2),"bank_value_benchmark_per_million":0.1,"ft_opportunity_value":dynamic_ft,
                  "terminal_ft_delta":round(self.ft_value*(roll.ft-chosen.ft),2),
                  "information_value":None,"information_note":"Future news value is not quantifiable without admitted scenario data; the roll continuation retains the decision option.", "probability_beats_roll":None,"interval80":None,
                  "risk_data_status":"No approved joint outcome or rank cohort; deterministic counted-XI only.",
                  "terminal_ft_benchmark":self.ft_value,"terminal_ft_sensitivity":FT_SENSITIVITY,
                  "sensitivity_net_value":round(chosen.score-roll.score+FT_SENSITIVITY*(chosen.ft-roll.ft),2),
                  "chip_usage_status":"verified_input" if hist is not None else "unknown_chips_withheld",
                  "chip_expiry_gw":{"first":19,"second":38},"search_depth":self.depth,
                  "future_chip_note":"Future chip suggestions are provisional; no chip committed outside the verified expiry horizon.",
                  "free_move_margin_points":UNCALIBRATED_FREE_MARGIN,"hit_margin_points":UNCALIBRATED_HIT_MARGIN,
                  "keeper_floor_points":self.keeper_floor,"keeper_secure_minute_threshold":KEEPER_SECURE_MINUTES,
                  "method":"bounded whole-squad rollout; common literal EV; terminal FT benchmark",
                  "explanation":"Roll has the highest defensible current action value." if choice=="roll" else "Action clears the predeclared margin against the optimized roll continuation."}
        return {"recommended":view(chosen),"roll":view(roll),"alternatives":{k:view(v) for k,v in best.items()},"decision":decision}


def sensitivity_search(engine,ids,bank,ft,sale_prices,used=None,progress=None):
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
    return base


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

def compare_locked_plans(action,roll,positions,joint_paths,calibrated=False):
    """Paired variance across joint outcomes; 80% outcome interval, not a CI on mean."""
    if [w["gw"] for w in action]!=[w["gw"] for w in roll]:raise ValueError("Plan horizons differ")
    a=score_plan_scenarios(action,positions,joint_paths)
    b=score_plan_scenarios(roll,positions,joint_paths)
    result=paired_delta(a,b)
    result["action_mean"]=fsum(a)/len(a);result["roll_mean"]=fsum(b)/len(b)
    result["calibrated"]=bool(calibrated)
    result["passes_move_gate"]=calibrated_move_gate(result,hit=any(w["hits"] for w in action),calibrated=calibrated)
    return result
