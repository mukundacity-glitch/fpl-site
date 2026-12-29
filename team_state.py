"""Read-only official team-state reconstruction for the existing website Solver."""
from datetime import datetime

CHIP_FREE = {"wildcard", "freehit"}
# 2026/27 has NO AFCON top-up and NO special free-transfer reset; keep empty.
SPECIAL_FT_TOPUPS: dict[int, int] = {}


def _whole(value):
    return type(value) is int and value >= 0


def count_pending_transfers(transfers, target):
    """Return count of transfers already made for the upcoming target GW."""
    if not isinstance(transfers, list) or type(target) is not int:
        return 0
    return sum(1 for t in transfers if isinstance(t, dict) and t.get("event") == target)


def merge_entry_history(history, entry_history=None, pick_gw=None, active_chip=None):
    """Merge live picks.entry_history (and active_chip) into a shallow history copy, matching vortex_web.py."""
    base = history if isinstance(history, dict) else {}
    rows = list(base.get("current") or [])
    chips = list(base.get("chips") or [])
    eh = entry_history if isinstance(entry_history, dict) else {}
    ev = eh.get("event")
    target_ev = pick_gw if type(pick_gw) is int else (ev if type(ev) is int else None)
    if (
        type(target_ev) is int
        and ev == target_ev
        and _whole(eh.get("event_transfers"))
        and _whole(eh.get("event_transfers_cost"))
    ):
        rows = [r for r in rows if not (isinstance(r, dict) and r.get("event") == target_ev)] + [eh]
        chips = [c for c in chips if not (isinstance(c, dict) and c.get("event") == target_ev)]
        if active_chip:
            chips.append({"event": target_ev, "name": active_chip})
    return {"current": rows, "chips": chips}


def free_transfers_at_deadline(history, target, started=1, special_topups=None):
    """Reconstruct only the public deadline bank; no private pending moves assumed.
    Verify every settled transfer hit against official records before trusting it.
    """
    if type(target) is not int or not 1 <= started < target <= 38 or not isinstance(history, dict):
        return None
    if not isinstance(history.get("chips"), list) or not isinstance(history.get("current"), list):
        return None
    topups = SPECIAL_FT_TOPUPS if special_topups is None else special_topups
    chips = {}
    rows = {}
    for row in history["chips"]:
        g = row.get("event")
        if not _whole(g) or not 1 <= g <= 38 or g in chips:
            return None
        chips[g] = row.get("name")
    for row in history["current"]:
        g = row.get("event")
        if not _whole(g) or not 1 <= g <= 38 or g in rows:
            return None
        rows[g] = row
    if any(g not in rows for g in range(started, target)):
        return None
    ft = 1
    for g in range(started + 1, target):
        if g in topups:
            ft = min(5, max(ft, int(topups[g])))
        row = rows[g]
        n = row.get("event_transfers")
        cost = row.get("event_transfers_cost")
        if not _whole(n) or not _whole(cost):
            return None
        if chips.get(g) in CHIP_FREE:
            if cost != 0:
                return None
            continue
        if cost != 4 * max(0, n - ft):
            return None
        ft = min(5, max(0, ft - n) + 1)
    if target in topups:
        ft = min(5, max(ft, int(topups[target])))
    return ft


def estimate_free_transfers(
    history,
    target,
    started=1,
    *,
    transfers=None,
    entry_history=None,
    active_chip=None,
    pick_gw=None,
    special_topups=None,
):
    """Resilient FT calculation that never returns None on missing/inconsistent history.

    - Merges entry_history like vortex_web.py when supplied.
    - Continues estimating across missing/corrupt rows and flags estimated=True.
    - Subtracts pending transfers already made for target GW from opening FT.
    - Respects special_topups (empty SPECIAL_FT_TOPUPS for 2026/27).
    """
    topups = SPECIAL_FT_TOPUPS if special_topups is None else special_topups
    pending = count_pending_transfers(transfers, target)
    if type(target) is not int or not 1 <= target <= 38:
        return {
            "ft": max(0, 1 - pending),
            "ft_before_pending": 1,
            "pending_transfers": pending,
            "estimated": True,
            "reason": "invalid_target",
        }
    estimated = False
    reason = None
    if type(started) is not int or not 1 <= started <= target:
        started = 1
        estimated = True
        reason = "invalid_started"
    if not isinstance(history, dict) or not isinstance(history.get("current"), list) or not isinstance(history.get("chips"), list):
        estimated = True
        reason = reason or "missing_history"

    merged = merge_entry_history(history, entry_history=entry_history, pick_gw=pick_gw, active_chip=active_chip)
    chips = {}
    rows = {}
    for row in merged["chips"]:
        if not isinstance(row, dict):
            estimated = True
            reason = reason or "invalid_chips"
            continue
        g = row.get("event")
        if not _whole(g) or not 1 <= g <= 38:
            continue
        chips[g] = row.get("name")
    for row in merged["current"]:
        if not isinstance(row, dict):
            estimated = True
            reason = reason or "invalid_history"
            continue
        g = row.get("event")
        if not _whole(g) or not 1 <= g <= 38:
            continue
        rows[g] = row

    if target > started and started not in rows:
        estimated = True
        reason = reason or "missing_history"

    ft = 1
    for g in range(started + 1, target):
        if g in topups:
            ft = min(5, max(ft, int(topups[g])))
        row = rows.get(g)
        if row is None:
            estimated = True
            reason = reason or "missing_history"
            if chips.get(g) in CHIP_FREE:
                continue
            ft = min(5, ft + 1)
            continue
        n = row.get("event_transfers")
        cost = row.get("event_transfers_cost")
        if not _whole(n) or not _whole(cost):
            estimated = True
            reason = reason or "missing_history"
            if chips.get(g) in CHIP_FREE:
                continue
            ft = min(5, ft + 1)
            continue
        if chips.get(g) in CHIP_FREE:
            if cost != 0:
                estimated = True
                reason = reason or "cost_mismatch"
            continue
        if cost != 4 * max(0, n - ft):
            estimated = True
            reason = reason or "cost_mismatch"
        ft = min(5, max(0, ft - n) + 1)

    if target in topups:
        ft = min(5, max(ft, int(topups[target])))
    if chips.get(target) in CHIP_FREE:
        ft_remaining = ft
    else:
        ft_remaining = max(0, ft - pending)
    return {
        "ft": ft_remaining,
        "ft_before_pending": ft,
        "pending_transfers": pending,
        "estimated": estimated,
        "reason": reason,
    }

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
