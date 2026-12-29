"""Read-only official team-state reconstruction for the existing website Solver."""
from datetime import datetime

CHIP_FREE = {"wildcard", "freehit"}
CHIP_FREE_CODES = {"wc", "wildcard", "fh", "freehit"}

# 2026/27 has NO AFCON top-up and NO special free-transfer reset.
# Keep this dict empty for 2026/27; do not hard-code a GW16 top-up.
SPECIAL_FT_TOPUPS: dict[int, int] = {}


def _whole(value):
    return type(value) is int and value >= 0


def _chip_is_free(chip):
    return str(chip or "").strip().lower() in CHIP_FREE_CODES


def step_ft(ft_before, transfers_made=0, chip="", *, gw=None):
    """Canonical single-GW FT transition shared across preview, planner, and tests.

    2026/27 rules:
      - Start with 1..5 FTs capped at 5.
      - Wildcard (WC) / Free Hit (FH): 0 hits and preserves opening FT into next GW.
      - Normal GW / BB / TC: hits = max(0, n - ft_before), ft_after = min(5, max(0, ft_before - n) + 1).
    """
    ft_b = max(0, min(5, int(ft_before or 0)))
    n = max(0, int(transfers_made or 0))
    free_chip = _chip_is_free(chip)
    if free_chip:
        hits = 0
        remaining_free = ft_b
        ft_a = ft_b
    else:
        hits = max(0, n - ft_b)
        remaining_free = max(0, ft_b - n)
        ft_a = min(5, remaining_free + 1)
    if gw is not None and gw in SPECIAL_FT_TOPUPS:
        ft_a = min(5, max(0, ft_a + int(SPECIAL_FT_TOPUPS[gw])))
    return {
        "ft_before": ft_b,
        "transfers_made": n,
        "hits": hits,
        "hit_cost": hits * 4,
        "remaining_free": remaining_free,
        "ft_after": ft_a,
        "chip_free": free_chip,
    }


def merge_entry_history(history, entry_history=None, pick_gw=None, active_chip=None):
    """Merge live/latest picks entry_history (+ active_chip) into manager history rows."""
    hist = history if isinstance(history, dict) else {}
    rows = list(hist.get("current") or [])
    chips = list(hist.get("chips") or [])
    eh = entry_history if isinstance(entry_history, dict) else {}
    eh_gw = eh.get("event")
    target_pick_gw = eh_gw if pick_gw is None else pick_gw
    if (
        _whole(eh_gw)
        and eh_gw == target_pick_gw
        and _whole(eh.get("event_transfers"))
        and _whole(eh.get("event_transfers_cost"))
    ):
        rows = [r for r in rows if not isinstance(r, dict) or r.get("event") != target_pick_gw] + [eh]
        chips = [c for c in chips if not isinstance(c, dict) or c.get("event") != target_pick_gw]
        if active_chip:
            chips.append({"event": target_pick_gw, "name": str(active_chip).strip().lower()})
    return {"current": rows, "chips": chips}


def free_transfers_at_deadline(history, target, started=1):
    """Reconstruct only the public deadline bank; no private pending moves assumed.
    Verify every settled transfer hit against official records before trusting it.
    """
    if type(target) is not int or not 1 <= started < target <= 38 or not isinstance(history, dict):
        return None
    if not isinstance(history.get("chips"), list) or not isinstance(history.get("current"), list):
        return None
    chips = {}
    rows = {}
    for row in history["chips"]:
        if not isinstance(row, dict):
            return None
        g = row.get("event")
        if not _whole(g) or not 1 <= g <= 38 or g in chips:
            return None
        chips[g] = row.get("name")
    for row in history["current"]:
        if not isinstance(row, dict):
            return None
        g = row.get("event")
        if not _whole(g) or not 1 <= g <= 38 or g in rows:
            return None
        rows[g] = row
    if any(g not in rows for g in range(started, target)):
        return None
    ft = 1
    for g in range(started + 1, target):
        row = rows[g]
        n = row.get("event_transfers")
        cost = row.get("event_transfers_cost")
        if not _whole(n) or not _whole(cost):
            return None
        if chips.get(g) in CHIP_FREE:
            if cost != 0:
                return None
            if g in SPECIAL_FT_TOPUPS:
                ft = min(5, max(0, ft + int(SPECIAL_FT_TOPUPS[g])))
            continue
        if cost != 4 * max(0, n - ft):
            return None
        ft = step_ft(ft, n, chips.get(g), gw=g)["ft_after"]
    return ft


def pending_transfers_count(transfers, target):
    """Count transfers already recorded for the upcoming/target GW."""
    if not _whole(target) or target < 1:
        return 0
    return sum(1 for t in (transfers or []) if isinstance(t, dict) and t.get("event") == target)


def resolve_free_transfers(
    history,
    target,
    started=1,
    *,
    transfers=None,
    entry_history=None,
    pick_gw=None,
    active_chip=None,
    target_chip=None,
):
    """Resolve deadline FT with entry_history merge, incomplete-history estimation, and pending subtraction.

    Never returns None for valid target GWs when history has missing rows or hit mismatches;
    instead sets estimated=True so the UI can display an 'estimated' badge.
    """
    if type(target) is not int or not 1 <= target <= 38:
        return {
            "ft": None,
            "opening_ft": None,
            "pending_transfers": 0,
            "estimated": True,
            "reason": "invalid_target",
        }

    merged = merge_entry_history(history, entry_history, pick_gw, active_chip)
    s = started if (type(started) is int and 1 <= started <= target) else 1
    started_inferred = (type(started) is not int) or (started != s)

    # Parse chips and rows permissively for both target-chip checks and fallback estimation.
    chips = {}
    for c in merged.get("chips") or []:
        if not isinstance(c, dict):
            continue
        g = c.get("event")
        if _whole(g) and 1 <= g <= 38:
            chips[g] = str(c.get("name") or "").strip().lower()

    rows = {}
    for r in merged.get("current") or []:
        if not isinstance(r, dict):
            continue
        g = r.get("event")
        if _whole(g) and 1 <= g <= 38 and g not in rows:
            rows[g] = r

    trans_by_gw = {}
    for t in transfers or []:
        if isinstance(t, dict):
            g = t.get("event")
            if _whole(g) and 1 <= g <= 38:
                trans_by_gw[g] = trans_by_gw.get(g, 0) + 1

    if target == s:
        opening_ft = 1
        estimated = started_inferred
        reason = "started_inferred" if started_inferred else "opening_gw"
    else:
        exact = None if started_inferred else free_transfers_at_deadline(merged, target, s)
        if exact is not None:
            opening_ft = exact
            estimated = False
            reason = "exact"
        elif not rows and not any(g < target for g in trans_by_gw):
            opening_ft = 1
            estimated = True
            reason = "empty_history"
        else:
            ft = 1
            for g in range(s + 1, target):
                chip = chips.get(g, "")
                if g in rows:
                    row = rows[g]
                    n = row.get("event_transfers")
                    cost = row.get("event_transfers_cost")
                    if chip in CHIP_FREE:
                        ft = step_ft(ft, 0, chip, gw=g)["ft_after"]
                    elif _whole(n) and _whole(cost):
                        if cost > 0:
                            # A transfer hit implies the entire free-transfer bank was spent before +1 roll.
                            ft = step_ft(1, max(1, n), "", gw=g)["ft_after"]
                        else:
                            ft = step_ft(ft, n, chip, gw=g)["ft_after"]
                    else:
                        ft = step_ft(ft, trans_by_gw.get(g, 0), chip, gw=g)["ft_after"]
                else:
                    ft = step_ft(ft, trans_by_gw.get(g, 0), chip, gw=g)["ft_after"]
            opening_ft = ft
            estimated = True
            reason = "estimated_incomplete_history"

    pending_made = pending_transfers_count(transfers, target)
    tgt_chip = target_chip or chips.get(target, "")
    if _chip_is_free(tgt_chip):
        remaining_ft = opening_ft
    else:
        remaining_ft = max(0, opening_ft - pending_made)

    return {
        "ft": remaining_ft,
        "opening_ft": opening_ft,
        "pending_transfers": pending_made,
        "estimated": estimated,
        "reason": reason,
    }


def selling_price(purchase, current):
    if not _whole(purchase) or not _whole(current):
        raise ValueError("Invalid FPL price")
    return min(current, purchase + (current - purchase) // 2) if current >= purchase else current


def permanent_purchase(player_id, transfers, history, baseline_gw):
    """Last permanent purchase, excluding every temporary Free Hit transfer.
    Unknown acquisition is deliberately not inferred from market cost.
    """
    if not isinstance(transfers, list) or not isinstance(history, dict) or not isinstance(history.get("chips"), list):
        return None
    fh = {c.get("event") for c in history["chips"] if c.get("name") == "freehit"}
    matches = []
    for t in transfers:
        if t.get("element_in") != player_id and t.get("element_out") != player_id:
            continue
        g = t.get("event")
        if not _whole(g) or not 1 <= g <= baseline_gw or g in fh:
            continue
        try:
            ts = datetime.fromisoformat(t["time"].replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError, AttributeError):
            return None
        if ts.tzinfo is None:
            return None
        matches.append((g, ts, t))
    if not matches:
        return None
    latest = max(matches, key=lambda v: (v[0], v[1]))[2]
    return latest["element_in_cost"] if latest.get("element_in") == player_id and _whole(latest.get("element_in_cost")) else None


def apply_selling_values(players, picks, transfers, history, baseline_gw):
    for p in players:
        pk = picks.get(p["id"], {})
        market = p["price_tenths"]
        buy = pk.get("purchase_price")
        if not _whole(buy):
            buy = permanent_purchase(p["id"], transfers, history, baseline_gw)
        sale = pk.get("selling_price")
        if _whole(buy):
            verified = selling_price(buy, market)
            source = "verified_purchase_price"
        elif _whole(sale) and sale <= market:
            verified = sale
            source = "public_selling_price"
        else:
            verified = None
            source = "unknown"
        p["purchase_price_tenths"] = buy
        p["selling_price_tenths"] = verified
        p["sale_price_status"] = source
    return players


def pending_transfers(transfers, target):
    """Visible pending transfers invalidate a claim that the last published squad is current."""
    return any(t.get("event") == target for t in (transfers or []))

