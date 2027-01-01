"""Solver-only user constraints and completed-transfer reconciliation.

A completed transfer is an observation (official or user-entered), not a
recommendation. All prices are integer tenths, and public deadline records
are kept distinct from private, unobservable pending actions.
"""
from collections import Counter, defaultdict
from datetime import datetime
import time
from team_state import resolve_free_transfers, apply_selling_values, selling_price


def integer(value, label, lo=1, hi=10000000):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"Invalid {label}.")
    return value


def ids_set(values, label):
    if values is None:
        return set()
    if not isinstance(values, (list, set, tuple)) or len(values)>1000:
        raise ValueError(f"Invalid {label}.")
    return {integer(x,label) for x in values}


def normalize_constraints(pool, ids, locks, bans, spec, weeks):
    pby={p["id"]:p for p in pool}; owned=set(ids)
    sell=ids_set(spec.get("force_sell_ids"),"force sell player")
    buy=ids_set(spec.get("target_buy_ids"),"target buy player")
    avoid=ids_set(spec.get("avoid_team_ids"),"excluded club")
    if not locks<=owned or not sell<=owned:
        raise ValueError("A locked or force-sell player is not in the starting squad. Review constraints.")
    if not bans<=pby.keys() or not buy<=pby.keys() or not avoid<={p["team_id"] for p in pool}:
        raise ValueError("A constraint refers to an unavailable player or club.")
    if locks&sell or buy&sell or buy&bans:
        raise ValueError("Conflicting hold, sell, buy or exclusion constraints.")
    if any(pby[i]["team_id"] in avoid for i in buy-owned):
        raise ValueError("A target buy is from an excluded club.")
    rows=spec.get("forced_moves") or []
    if not isinstance(rows,list) or len(rows)>150:
        raise ValueError("Invalid scheduled transfers.")
    moves=[]; outs=defaultdict(set); ins=defaultdict(set)
    for row in rows:
        if not isinstance(row,dict):raise ValueError("Invalid scheduled transfer.")
        g=integer(row.get("gw"),"scheduled gameweek",1,38)
        o=integer(row.get("out_id"),"outgoing player")
        i=integer(row.get("in_id"),"incoming player")
        if g not in weeks:raise ValueError("Scheduled transfer outside the selected horizon.")
        if o==i or o not in pby or i not in pby or pby[o]["element_type"]!=pby[i]["element_type"]:
            raise ValueError("Scheduled transfer requires two available players in the same position.")
        if o in locks or i in bans or pby[i]["team_id"] in avoid:
            raise ValueError("Scheduled transfer conflicts with a lock or exclusion.")
        if o in outs[g] or i in ins[g] or o in ins[g] or i in outs[g]:
            raise ValueError("Duplicate or chained transfers in the same gameweek. Schedule distinct simultaneous moves.")
        outs[g].add(o);ins[g].add(i);moves.append(dict(gw=g,out_id=o,in_id=i))
    return dict(force_sell_ids=sell,target_buy_ids=buy,avoid_team_ids=avoid,forced_moves=moves)


def _record(row, gw, official=False):
    if not isinstance(row,dict):raise ValueError("Invalid completed transfer.")
    g=integer(row.get("event" if official else "gw"),"completed transfer gameweek",1,38)
    if g!=gw:raise ValueError("Completed transfers must belong to the current planning gameweek.")
    names=("element_out","element_in","element_out_cost","element_in_cost") if official else ("out_id","in_id","sell_tenths","buy_tenths")
    o,i,s,b=(integer(row.get(k),k,1,2000 if n>=2 else 10000000) for n,k in enumerate(names))
    if o==i:raise ValueError("Completed transfer cannot buy the same player.")
    return dict(gw=g,out_id=o,in_id=i,sell_tenths=s,buy_tenths=b,source="official" if official else "user_reported")


def merge_completed(official, manual, gw):
    """Reconcile exact reported matches, not just IDs; preserve chronology.

    Official rows for the pending GW are chronological. A user may enter the
    same action, in which case it is consumed once. Conflicting reported prices
    on a matching pair are rejected rather than interpreted as a new transfer.
    """
    if not isinstance(manual,list) or len(manual)>100:
        raise ValueError("Invalid completed transfer list.")
    pending=[]
    for r in official:
        if not isinstance(r,dict) or r.get("event")!=gw:continue
        try:
            ts=datetime.fromisoformat(r["time"].replace("Z","+00:00"))
            if ts.tzinfo is None:raise ValueError()
        except (KeyError,TypeError,ValueError,AttributeError):
            raise ValueError("Official pending transfer timestamp is unavailable; refresh the team.")
        pending.append((ts,_record(r,gw,True)))
    pending.sort(key=lambda r:r[0])
    records=[]; seen=set()
    for ts,r in pending:
        key=(ts,r["out_id"],r["in_id"],r["sell_tenths"],r["buy_tenths"])
        if key in seen:continue
        seen.add(key); records.append({**r,"batch":ts.isoformat()})
    sig=lambda r: (r["out_id"],r["in_id"],r["sell_tenths"],r["buy_tenths"])
    observed=Counter(map(sig,records)); pairs={(r["out_id"],r["in_id"]) for r in records}
    for raw in manual:
        r=_record(raw,gw)
        key=sig(r)
        if observed[key]:
            observed[key]-=1
        elif (r["out_id"],r["in_id"]) in pairs:
            raise ValueError("Reported transfer conflicts with the official completed transfer or duplicates it.")
        else:
            if any(sig(x)==key for x in records):
                raise ValueError("Duplicate user-reported completed transfer.")
            records.append(r)
    return records


def apply_completed(pool, ids, bank, opening_ft, sales, unknown, records, gw, *, remaining_override=None):
    pby={p["id"]:p for p in pool}; ids=list(ids); sales=dict(sales); unknown=set(unknown)
    bank=integer(bank,"opening bank",0,2000); opening_ft=integer(opening_ft,"opening free transfers",0,5)
    if len(set(ids))!=15 or not set(ids)<=pby.keys():raise ValueError("Completed transfer baseline is not a valid squad.")
    def legal(roster):
        return Counter(pby[i]["element_type"] for i in roster)=={1:2,2:5,3:5,4:3} and max(Counter(pby[i]["team_id"] for i in roster).values(),default=0)<=3
    if not legal(ids):raise ValueError("Completed transfer baseline is not a legal squad.")
    # Actual transaction prices are user/official observations, not today's
    # market forecast. A price change since a transaction is legitimate.
    groups=[]
    for r in records:
        if r.get("batch") and groups and groups[-1][0].get("batch")==r["batch"]:
            groups[-1].append(r)
        elif (r["source"]=="user_reported" and groups and groups[-1][0]["source"]=="user_reported"
              and not {r["out_id"],r["in_id"]}&{i for x in groups[-1] for i in (x["out_id"],x["in_id"])}):
            # Disjoint user-reported transfers can be confirmed as one batch.
            # A chained action begins a new batch, retaining chronological order.
            groups[-1].append(r)
        else:groups.append([r])
    for batch in groups:
        outs=[r["out_id"] for r in batch];ins=[r["in_id"] for r in batch]
        if (len(set(outs))!=len(outs) or len(set(ins))!=len(ins) or set(outs)&set(ins)
                or not set(outs)<=set(ids) or set(ins)&set(ids) or not set(ins)<=pby.keys()
                or any(pby[o]["element_type"]!=pby[i]["element_type"] for o,i in zip(outs,ins))):
            raise ValueError("Completed transfer conflicts with the opening squad; refresh or remove the duplicate.")
        bank+=sum(r["sell_tenths"]-r["buy_tenths"] for r in batch)
        replacements=dict(zip(outs,ins));new=[replacements.get(x,x) for x in ids]
        if bank<0 or not legal(new):
            raise ValueError("Completed transfer ledger has an illegal squad or a negative bank; enter transfers in actual order.")
        ids=new
        for r in batch:
            o,i,b=r["out_id"],r["in_id"],r["buy_tenths"]
            sales.pop(o,None);unknown.discard(o)
            sales[i]=selling_price(b,pby[i]["price_tenths"])
    remaining=max(0,opening_ft-len(records))
    if remaining_override is not None:
        remaining=integer(remaining_override,"reported remaining free transfers",0,5)
    return ids,bank,remaining,sales,unknown,dict(
        gw=gw,completed_count=len(records),official_count=sum(r["source"]=="official" for r in records),
        reported_count=sum(r["source"]=="user_reported" for r in records),
        opening_ft=opening_ft,remaining_ft=remaining,bank=bank,completed_hits=max(0,len(records)-opening_ft),
        remaining_ft_user_reported=remaining_override is not None,completed_moves=records)


def reconcile_constraints(spec, records, ids, gw):
    """A verified completed current-GW move is not a second planned transfer."""
    pairs={(r["out_id"],r["in_id"]) for r in records}
    done_sells={o for o,_ in pairs}-set(ids)
    remaining=[]; fulfilled=0
    scheduled=spec.get("forced_moves") or []
    if not isinstance(scheduled,list) or len(scheduled)>150:
        raise ValueError("Invalid scheduled transfers.")
    for r in scheduled:
        if isinstance(r,dict) and all(type(r.get(k)) is int for k in ("gw","out_id","in_id")) and r["gw"]==gw and (r["out_id"],r["in_id"]) in pairs:
            fulfilled+=1
        else:remaining.append(r)
    sells=ids_set(spec.get("force_sell_ids"),"force sell player")
    return {**spec,"forced_moves":remaining,"force_sell_ids":sorted(sells-done_sells)},fulfilled,len(sells&done_sells)


async def official_snapshot(app, manager_id, expected_gw):
    """Raw official deadline snapshot; no forecast or private login required."""
    import asyncio
    mid=integer(manager_id,"manager ID",1,99999999)
    boot=await app.bootstrap(); target=app.next_planning_gw(boot)
    if expected_gw!=target:raise ValueError("Gameweek changed. Refresh the squad and completed transfers before solving.")
    entry,picks_result,hist,trans=await asyncio.gather(
        app.manager_entry(mid),app._latest_public_picks(mid,app.current_or_next_gw(boot)),
        app.manager_history(mid),app.manager_transfers(mid))
    picks,pick_gw=picks_result
    if not isinstance(picks,dict) or type(pick_gw) is not int or pick_gw!=target-1:
        raise ValueError("The immediately preceding official deadline squad is required; refresh after picks are published.")
    last_picks=picks; last_gw=pick_gw
    if str(picks.get("active_chip") or "").lower()=="freehit":
        if pick_gw<=1:raise ValueError("Cannot restore the permanent squad after Free Hit.")
        last_gw=pick_gw-1;last_picks=await app.manager_picks(mid,last_gw)
    if not isinstance(last_picks,dict) or not isinstance(trans,list) or not isinstance(hist,dict):
        raise ValueError("Official squad or transfer history is unavailable.")
    keys=["bootstrap-static/",f"entry/{mid}/",f"entry/{mid}/history/",f"entry/{mid}/transfers/",f"entry/{mid}/event/{pick_gw}/picks/",f"entry/{mid}/event/{last_gw}/picks/"]
    stamps=getattr(app,"CACHE_META",{})
    if any(not 0<=time.time()-stamps.get(k,0)<=120 for k in keys):
        raise ValueError("Official team-state data is stale or unavailable; refresh and retry.")
    if (last_picks.get("entry_history") or {}).get("event")!=last_gw:
        raise ValueError("Official picks do not match the published deadline.")
    if not isinstance(entry,dict) or not isinstance(hist.get("chips",[]),list):
        raise ValueError("Official manager history is unavailable.")
    pick_rows=last_picks.get("picks") or []
    ids=[integer(p.get("element"),"official squad player") for p in pick_rows]
    if len(ids)!=15 or len(set(ids))!=15:raise ValueError("Official squad is incomplete.")
    bank=integer((last_picks.get("entry_history") or {}).get("bank"),"official bank",0,2000)
    if any(isinstance(c,dict) and c.get("event")==target and c.get("name") in ("wildcard","freehit") for c in hist.get("chips",[])):
        raise ValueError("An active free-transfer chip requires a fresh post-chip squad; ordinary completed-transfer reconciliation is not applicable.")
    ft=resolve_free_transfers(hist,target,entry.get("started_event",1),transfers=trans,
        entry_history=picks.get("entry_history"),pick_gw=pick_gw,active_chip=picks.get("active_chip"))
    return dict(ids=ids,bank=bank,opening_ft=ft["opening_ft"],estimated=ft["estimated"],history=hist,
        transfers=trans,picks={p["element"]:p for p in pick_rows},baseline_gw=last_gw)


def snapshot_sales(pool, snapshot):
    """Do not mutate canonical forecast objects."""
    pby={p["id"]:p for p in pool}
    players=[dict(pby[i]) for i in snapshot["ids"]]
    apply_selling_values(players,snapshot["picks"],snapshot["transfers"],snapshot["history"],snapshot["baseline_gw"])
    return ({p["id"]:p["selling_price_tenths"] if p["selling_price_tenths"] is not None else p["price_tenths"] for p in players},
            {p["id"] for p in players if p["sale_price_status"]=="unknown"})
