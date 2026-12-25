"""Read-only official team-state reconstruction for the existing website Solver."""
from datetime import datetime

CHIP_FREE={"wildcard","freehit"}

def _whole(value):
    return type(value) is int and value>=0

def free_transfers_at_deadline(history, target, started=1):
    """Reconstruct only the public deadline bank; no private pending moves assumed.
    Verify every settled transfer hit against official records before trusting it.
    """
    if type(target) is not int or not 1<=started<target<=38 or not isinstance(history,dict):
        return None
    if not isinstance(history.get("chips"),list) or not isinstance(history.get("current"),list):return None
    chips={};rows={}
    for row in history["chips"]:
        g=row.get("event")
        if not _whole(g) or not 1<=g<=38 or g in chips:return None
        chips[g]=row.get("name")
    for row in history["current"]:
        g=row.get("event")
        if not _whole(g) or not 1<=g<=38 or g in rows:return None
        rows[g]=row
    if any(g not in rows for g in range(started,target)):return None
    ft=1
    for g in range(started+1,target):
        row=rows[g];n=row.get("event_transfers");cost=row.get("event_transfers_cost")
        if not _whole(n) or not _whole(cost):return None
        if chips.get(g) in CHIP_FREE:
            if cost!=0:return None
            continue
        if cost!=4*max(0,n-ft):return None
        ft=min(5,max(0,ft-n)+1)
    return ft

def selling_price(purchase,current):
    if not _whole(purchase) or not _whole(current):raise ValueError("Invalid FPL price")
    return min(current,purchase+(current-purchase)//2) if current>=purchase else current

def permanent_purchase(player_id,transfers,history,baseline_gw):
    """Last permanent purchase, excluding every temporary Free Hit transfer.
    Unknown acquisition is deliberately not inferred from market cost.
    """
    if not isinstance(transfers,list) or not isinstance(history,dict) or not isinstance(history.get("chips"),list):return None
    fh={c.get("event") for c in history["chips"] if c.get("name")=="freehit"}
    matches=[]
    for t in transfers:
        if t.get("element_in")!=player_id and t.get("element_out")!=player_id:continue
        g=t.get("event")
        if not _whole(g) or not 1<=g<=baseline_gw or g in fh:continue
        try:ts=datetime.fromisoformat(t["time"].replace("Z","+00:00"))
        except (KeyError,TypeError,ValueError,AttributeError):return None
        if ts.tzinfo is None:return None
        matches.append((g,ts,t))
    if not matches:return None
    latest=max(matches,key=lambda v:(v[0],v[1]))[2]
    return latest["element_in_cost"] if latest.get("element_in")==player_id and _whole(latest.get("element_in_cost")) else None

def apply_selling_values(players,picks,transfers,history,baseline_gw):
    for p in players:
        pk=picks.get(p["id"],{})
        market=p["price_tenths"];buy=pk.get("purchase_price")
        if not _whole(buy):buy=permanent_purchase(p["id"],transfers,history,baseline_gw)
        sale=pk.get("selling_price")
        if _whole(buy):
            verified=selling_price(buy,market);source="verified_purchase_price"
        elif _whole(sale) and sale<=market:
            verified=sale;source="public_selling_price"
        else:
            verified=None;source="unknown"
        p["purchase_price_tenths"]=buy
        p["selling_price_tenths"]=verified
        p["sale_price_status"]=source
    return players

def pending_transfers(transfers,target):
    """Visible pending transfers invalidate a claim that the last published squad is current."""
    return any(t.get("event")==target for t in (transfers or []))
