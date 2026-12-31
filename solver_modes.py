"""Solver-only Phase 3 decision policies; canonical forecasts remain immutable.

Observed squad ownership is not projected EO. All observations come from the
existing official FPL adapter, never from client-supplied data or old archives.
"""
from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timezone
import math
import time
import threading

MODES = ("Template", "Normal", "Aggressive")
MODE_POLICIES = {
    "template_p3": dict(max_hits=0, min_xmins=65, gamma=.95, ft_value=2.2, disruption_prob=.18, bank_value=.12),
    "normal_lead_p3": dict(max_hits=0, min_xmins=65, gamma=.95, ft_value=2.5, disruption_prob=.18, bank_value=.15),
    "normal_chase_p3": dict(max_hits=1, min_xmins=65, gamma=.92, ft_value=2.2, disruption_prob=.18, bank_value=.12),
    "aggressive_p3": dict(max_hits=2, min_xmins=55, gamma=.88, ft_value=1.4, disruption_prob=.15, bank_value=.07),
    "fallback_p3": dict(max_hits=0, min_xmins=65, gamma=.95, ft_value=2.2, disruption_prob=.18, bank_value=.12),
}
MAX_AGE = 900
MIN_ELITE_SAMPLE = 20
MIN_ELITE_STRATA = 7
DIFFERENTIAL_LIMIT = .15
# Reuse verified aggregates for five minutes; never store manager identities or
# private pre-deadline data in the aggregate cache.
_ELITE_CACHE = {}
_ELITE_LOCK = threading.Lock()
_NORMAL_CACHE = {}
_NORMAL_LOCK = threading.Lock()
_NORMAL_TTL = 120
_MAX_NORMAL_CACHE = 12


class SourceUnavailable(ValueError):
    pass


def _id(x):
    return type(x) is int and 0 < x <= 99_999_999


def _fraction(value):
    if isinstance(value, bool) or value is None:
        raise SourceUnavailable("Official ownership missing")
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise SourceUnavailable("Invalid official ownership") from None
    if not math.isfinite(value) or not 0 <= value <= 100:
        raise SourceUnavailable("Invalid official ownership")
    return value / 100


def _stamp(vx, key, max_age=MAX_AGE):
    stamp = vx.CACHE_META.get(key)
    if type(stamp) not in (float, int) or not 0 <= time.time() - stamp <= max_age:
        raise SourceUnavailable("Official data is missing or stale")
    return float(stamp)


def _published_gw(boot, planning_gw):
    now = datetime.now(timezone.utc)
    eligible = []
    for e in boot.get("events", []):
        g = e.get("id")
        if not _id(g) or not g < planning_gw:
            continue
        try:
            deadline = datetime.fromisoformat(e["deadline_time"].replace("Z", "+00:00"))
            if deadline <= now and (e.get("is_current") or e.get("finished")):
                eligible.append(g)
        except (TypeError, ValueError, KeyError):
            continue
    if not eligible or max(eligible) != planning_gw - 1:
        raise SourceUnavailable("Last published gameweek is not verified")
    return max(eligible)


def verified_squad(payload, gw, players):
    """Validate public squad identity, positions, formation quotas and club limit."""
    picks = payload.get("picks") if isinstance(payload, dict) else None
    hist = payload.get("entry_history") if isinstance(payload, dict) else None
    if not isinstance(hist, dict) or hist.get("event") != gw or not isinstance(picks, list) or len(picks) != 15:
        raise SourceUnavailable("Published squad is incomplete or has the wrong gameweek")
    if any(not isinstance(p, dict) or type(p.get("position")) is not int for p in picks):
        raise SourceUnavailable("Invalid published pick schema")
    ids = [p.get("element") for p in picks]
    positions = [p.get("position") for p in picks]
    if (any(not _id(i) or i not in players for i in ids) or len(set(ids)) != 15
            or sorted(positions, key=lambda x: x if type(x) is int else 0) != list(range(1, 16))):
        raise SourceUnavailable("Invalid published squad")
    if Counter(players[i]["element_type"] for i in ids) != {1: 2, 2: 5, 3: 5, 4: 3}:
        raise SourceUnavailable("Invalid published positions")
    if max(Counter(players[i]["team"] for i in ids).values()) > 3:
        raise SourceUnavailable("Invalid published club quotas")
    return tuple(ids)


def _rows(raw, lid):
    if not isinstance(raw, dict) or raw.get("league", {}).get("id") != lid:
        raise SourceUnavailable("Official standings identity mismatch")
    rows = raw.get("standings", {}).get("results")
    if not isinstance(rows, list) or not rows:
        raise SourceUnavailable("Official standings unavailable")
    return rows


async def _page(vx, lid, page):
    key = f"leagues-classic/{lid}/standings/?page_standings={page}"
    raw = await vx.fpl_get(key, 300)
    return _rows(raw, lid), _stamp(vx, key)


async def _picks(vx, mid, gw, players, sem):
    async with sem:
        payload = await vx.manager_picks(mid, gw, ttl=300)
        stamp = _stamp(vx, f"entry/{mid}/event/{gw}/picks/")
        return verified_squad(payload, gw, players), stamp


def aggregate_ownership(squads, ids):
    if not squads:
        raise SourceUnavailable("Empty ownership sample")
    counts = Counter(pid for squad in squads for pid in squad)
    return {pid: counts[pid] / len(squads) for pid in ids}


async def template_observation(vx, boot, gw, pool):
    from rival_tracker import cohort_pages

    players, _ = vx.maps(boot)
    pgw = _published_gw(boot, gw)
    ids = tuple(sorted(p["id"] for p in pool))
    # Deadline identifies the season as well as gameweek. Cache only the aggregate.
    season_key = next((e.get("deadline_time") for e in boot["events"] if e.get("id") == pgw), None)
    key = (season_key, pgw, ids)
    with _ELITE_LOCK:
        cached = _ELITE_CACHE.get(key)
    if cached and 0 <= time.time() - cached["observed_at"] <= 300:
        return cached
    sem = asyncio.Semaphore(6)

    async def read_page(page):
        async with sem:
            return await _page(vx, 314, page)

    pages = cohort_pages(10000)
    batches = await asyncio.gather(*(read_page(p) for p in pages), return_exceptions=True)
    selected = {}
    stamps = [ _stamp(vx, "bootstrap-static/", 1800) ]
    # Three deterministic entries across each stratum, not a top-30 sample.
    for page, result in zip(pages, batches):
        if isinstance(result, BaseException):
            continue
        rows, stamp = result
        stamps.append(stamp)
        for offset in (5, 20, 35):
            if offset >= len(rows):
                continue
            row = rows[offset]
            mid, rank = row.get("entry"), row.get("rank")
            if _id(mid) and type(rank) is int and 1 <= rank <= 10000:
                selected.setdefault(mid, page)
    results = await asyncio.gather(*(_picks(vx, mid, pgw, players, sem) for mid in selected), return_exceptions=True)
    squads, strata = [], set()
    for page, result in zip(selected.values(), results):
        if isinstance(result, BaseException):
            continue
        squad, stamp = result
        squads.append(squad); strata.add(page); stamps.append(stamp)
    if len(squads) < MIN_ELITE_SAMPLE or len(strata) < MIN_ELITE_STRATA:
        raise SourceUnavailable(f"Top 10K sample incomplete: {len(squads)} valid squads across {len(strata)} strata; require {MIN_ELITE_SAMPLE} and {MIN_ELITE_STRATA}")
    observed = min(stamps)
    if time.time() - observed > MAX_AGE:
        raise SourceUnavailable("Top 10K observations expired")
    exposure = aggregate_ownership(squads, ids)
    result = dict(source="official_fpl_top10k_sample", sample=len(squads), strata=len(strata),
                  observed_at=observed, published_gw=pgw, exposure=exposure,
                  note="Sampled published squad ownership among current Top 10K managers; not effective ownership or future rank probability.")
    with _ELITE_LOCK:
        _ELITE_CACHE.clear()
        _ELITE_CACHE[key] = result
    return result


async def _normal_observation_uncached(vx, boot, gw, pool, mid, lid):
    from mini_league import memberships

    if not _id(mid) or not _id(lid) or lid == 314:
        raise SourceUnavailable("Select a classic mini-league and sync your FPL manager")
    entry = await vx.manager_entry(mid)
    stamps = [_stamp(vx, f"entry/{mid}/"), _stamp(vx, "bootstrap-static/", 1800)]
    membership = next((l for l in memberships(entry) if l["id"] == lid and l["kind"] == "classic"), None)
    if entry.get("id") != mid or not membership:
        raise SourceUnavailable("Selected classic mini-league is not a verified membership")
    pgw = _published_gw(boot, gw)
    rows, stamp = await _page(vx, lid, 1)
    stamps.append(stamp)
    own = next((r for r in rows if r.get("entry") == mid), None)
    if own is None:
        rank = membership.get("rank")
        if type(rank) is not int or rank < 1:
            raise SourceUnavailable("Your mini-league standing unavailable")
        own_rows, stamp = await _page(vx, lid, (rank - 1) // 50 + 1)
        stamps.append(stamp)
        own = next((r for r in own_rows if r.get("entry") == mid), None)
    if not own or type(own.get("total")) is not int or type(own.get("rank")) is not int:
        raise SourceUnavailable("Your mini-league points unavailable")
    rivals = []
    seen = {mid}
    for row in rows:
        eid = row.get("entry")
        if (_id(eid) and eid not in seen and type(row.get("total")) is int
                and type(row.get("rank")) is int and row["rank"] > 0):
            rivals.append(row); seen.add(eid)
        if len(rivals) >= 3:
            break
    if not rivals:
        raise SourceUnavailable("No comparable published league rivals")
    players, _ = vx.maps(boot)
    pool_ids = {p["id"] for p in pool}
    sem = asyncio.Semaphore(4)

    async def rival(row):
        eid = row["entry"]
        # Both are read-only published observations; independent requests may
        # run together, with existing per-key upstream locks and bounded fanout.
        (squad, stamp), observed = await asyncio.gather(
            _picks(vx,eid,pgw,players,sem),vx.manager_transfers(eid))
        if not set(squad) <= pool_ids:
            raise SourceUnavailable("Rival squad projections incomplete")
        # Only observed, published transfers. No guesses about private next moves.
        move_stamp = _stamp(vx, f"entry/{eid}/transfers/")
        if not isinstance(observed, list):
            raise SourceUnavailable("Rival transfer history unavailable")
        cutoff = max(1, pgw - 2)
        if any(not isinstance(m, dict) or type(m.get("event")) is not int for m in observed):
            raise SourceUnavailable("Invalid published transfer history")
        recent = [m for m in observed if cutoff <= m["event"] <= pgw]
        if any(not _id(m.get("element_in")) or not _id(m.get("element_out"))
               or m["element_in"] not in players or m["element_out"] not in players for m in recent):
            raise SourceUnavailable("Rival transfer identity mismatch")
        return dict(squad=squad, rank=row["rank"], gap=row["total"] - own["total"],
                    transfers=len(recent), latest_buys=tuple(m["element_in"] for m in recent),
                    latest_sells=tuple(m["element_out"] for m in recent), stamp=min(stamp, move_stamp))

    results = await asyncio.gather(*(rival(r) for r in rivals), return_exceptions=True)
    if any(isinstance(r, BaseException) for r in results):
        raise SourceUnavailable("Fresh published rival squads or recent transfer history incomplete")
    stamps.extend(r["stamp"] for r in results)
    exposure = aggregate_ownership([r["squad"] for r in results], pool_ids)
    max_gap = max(r["gap"] for r in results)
    return dict(source="official_fpl_classic_league", sample=len(results), observed_at=min(stamps),
                published_gw=pgw, league_id=lid, league_name=membership["name"], own_rank=own["rank"],
                leader_gap=max_gap, exposure=exposure, rivals=results,
                recent_transfers=sum(r["transfers"] for r in results),
                note="Compared with the leading published rivals; their last three gameweeks of transfers are observed, not predicted.")


async def normal_observation(vx, boot, gw, pool, mid, lid):
    """Cache only successfully verified public league evidence, in-memory.
    Scope includes manager, league, season/deadline, published GW and exact pool.
    Never persist, never share across manager or league, never cache failures.
    """
    from hashlib import sha256
    if not _id(mid) or not _id(lid):
        raise SourceUnavailable("Select a classic mini-league and sync your FPL manager")
    pgw=_published_gw(boot,gw)
    deadline=next((e.get("deadline_time") for e in boot["events"] if e.get("id")==pgw),None)
    key=sha256(repr((id(vx),mid,lid,deadline,pgw,tuple(sorted(p["id"] for p in pool)))).encode()).hexdigest()
    now=time.time()
    with _NORMAL_LOCK:
        for k,(inserted,row) in list(_NORMAL_CACHE.items()):
            if not 0<=now-inserted<=_NORMAL_TTL or not 0<=now-row["observed_at"]<=MAX_AGE:
                del _NORMAL_CACHE[k]
        cached=_NORMAL_CACHE.get(key)
    if cached:
        return cached[1]
    result=await _normal_observation_uncached(vx,boot,gw,pool,mid,lid)
    with _NORMAL_LOCK:
        if len(_NORMAL_CACHE)>=_MAX_NORMAL_CACHE:
            _NORMAL_CACHE.pop(min(_NORMAL_CACHE,key=lambda k:_NORMAL_CACHE[k][0]),None)
        _NORMAL_CACHE[key]=(time.time(),result)
    return result

def aggressive_observation(vx, boot, gw, pool):
    players, _ = vx.maps(boot)
    exposure = {}
    for p in pool:
        pid = p["id"]
        if pid not in players:
            raise SourceUnavailable("Official ownership player identity missing")
        own = _fraction(players[pid].get("selected_by_percent"))
        if abs(own - _fraction(p.get("selected_by_percent"))) > 1e-8:
            raise SourceUnavailable("Official ownership changed during projection load")
        exposure[pid] = own
    return dict(source="official_fpl_overall_ownership", sample=len(exposure),
                observed_at=_stamp(vx, "bootstrap-static/", 1800), exposure=exposure,
                note="Differential ownership below 15% overall; ceiling is a bounded heuristic, not calibrated haul or rank probability.")


async def resolve(vx, mode, data, gw, pool):
    if mode not in MODES:
        raise ValueError("Unknown Solver planning mode")
    try:
        boot = await vx.bootstrap()
        _stamp(vx, "bootstrap-static/", 1800)
        if mode == "Template":
            evidence = await asyncio.wait_for(template_observation(vx, boot, gw, pool), timeout=35)
            policy = "template_p3"
        elif mode == "Normal":
            evidence = await asyncio.wait_for(normal_observation(vx, boot, gw, pool,
                data.get("planning_manager_id"), data.get("planning_league_id")), timeout=25)
            policy = "normal_chase_p3" if evidence["leader_gap"] > 0 else "normal_lead_p3"
        else:
            evidence = aggressive_observation(vx, boot, gw, pool)
            policy = "aggressive_p3"
        return dict(mode=mode, status="active", policy=policy, **evidence)
    except SourceUnavailable as exc:
        reason = str(exc)
    except (TimeoutError, OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
        reason = "Required official observations unavailable or timed out"
    return dict(mode=mode, status="fallback", policy="fallback_p3", exposure={},
                source="unavailable", sample=0, note=reason + ". Conservative points-only plan; no unverified differential or rival claims.")


def auto_spec(spec, strategy, horizon):
    """Server-side settings override only strategy parameters; retain user constraints."""
    out = dict(spec)
    out.update(MODE_POLICIES[strategy["policy"]])
    out.update(solver_mode="ev", rank_mode=strategy["policy"], hit_value=4.0,
               search_horizon=horizon, use_calibration=False)
    # A missing strategy source must not manufacture a chip/risk signal.
    if strategy["status"] == "fallback":
        out["auto_chips"] = False
    return out


def utility(xp, std, ceiling, ownership, mode):
    """Independent objectives in utility points, not modifications to xPts."""
    share = max(0., min(1., float(ownership)))
    spread = max(0., float(std))
    if mode == "fallback_p3":
        return xp
    if mode == "template_p3":
        return xp + .65 * share - .08 * spread * (1 - share)
    if mode == "normal_lead_p3":
        return xp + .30 * share - .18 * spread * (1 - share)
    if mode == "normal_chase_p3":
        return xp + .25 * (1 - share) - .035 * spread * (1 - share)
    if mode == "aggressive_p3":
        # No differential reward for non-differentials or nonpositive EV.
        return xp + (min(1.25, .35 * max(0., ceiling - xp) * (1 - share))
                     if xp > 0 and share < DIFFERENTIAL_LIMIT else 0.)
    raise ValueError("Unknown strategy objective")


def plan_gates(result, strategy, manual_chips=False, forced_moves=False):
    """Rank only defensible bounded candidates. Actual -4 hit cost is unchanged."""
    candidates = list(result.get("top_plans") or [result])
    for key in ("best_no_hit", "best_no_chip"):
        p = result.get(key)
        if isinstance(p, dict) and p.get("moves") and p not in candidates:
            candidates.append(p)
    def hits(p):
        return sum(w.get("hits", 0) for w in p["moves"])
    def chips(p):
        return any(w.get("active_chip") for w in p["moves"])
    # Compare every automatic chip route against the best returned no-chip route.
    no_chip = [p for p in candidates if not chips(p)]
    best_chip_ref = max((p["score"] for p in no_chip), default=None)
    candidates = [p for p in candidates if manual_chips or not chips(p) or
                  (best_chip_ref is not None and p["score"] >= best_chip_ref + .5)]
    no_hit = [p for p in candidates if not hits(p)]
    best_hit_ref = max((p["score"] for p in no_hit), default=None)
    if not forced_moves:
        candidates = [p for p in candidates if not hits(p) or
                      (best_hit_ref is not None and p["score"] >= best_hit_ref + hits(p))]
    # Forced constraints may make a comparison infeasible; label rather than
    # assert a hit is justified. No automatic hit without a counterfactual.
    if not candidates:
        raise ValueError("No defensible strategy plan under current constraints; adjust player or chip constraints.")
    strategy["comparison"] = dict(no_hit_net_xpts=best_hit_ref, no_chip_net_xpts=best_chip_ref,
                                  manual_constraints=bool(forced_moves), search="bounded eligible alternatives")
    unique = {}
    for p in sorted(candidates, key=lambda p: (p["decayed_objective"], p["score"]), reverse=True):
        signature = tuple((w.get("gw_offset"), w.get("active_chip"), w.get("hits",0),
                           tuple(sorted((m["out_id"],m["in_id"]) for m in w.get("moves",[]))))
                          for w in p["moves"])
        # Same transfer/chip schedule is the same alternative, regardless of metadata.
        unique.setdefault(signature, p)
    return list(unique.values())


def public_strategy(strategy, path, pool, horizon, lineup_fn):
    public = {k: v for k, v in strategy.items() if k not in ("exposure", "rivals", "policy")}
    exposure = strategy["exposure"]
    pby = {p["id"]: p for p in pool}
    transfers = [m for w in path["weeks"] for m in w.get("transfers", [])]
    public["incoming"] = [
        dict(id=m["in_id"], name=m["in"], ownership_percent=round(100 * exposure[m["in_id"]], 1),
             differential=(strategy["mode"] == "Aggressive" and exposure[m["in_id"]] < DIFFERENTIAL_LIMIT))
        for m in transfers if m.get("in_id") in exposure
    ]
    if strategy.get("rivals"):
        public["rivals"] = []
        for r in strategy["rivals"]:
            # Fixed previously published squad, best legal XI; no predicted transfers/chips.
            squad = [pby[i] for i in r["squad"]]
            projected = sum(lineup_fn(squad, wi)["score"] for wi in range(horizon))
            public["rivals"].append(dict(rank=r["rank"], current_gap=r["gap"],
                observed_recent_transfers=r["transfers"], fixed_squad_xpts=round(projected, 2),
                expected_swing=round(path["horizon_score"] - projected, 2),
                recent_buys=list(dict.fromkeys(pby[i]["name"] for i in r["latest_buys"] if i in pby))[:5],
                recent_sells=list(dict.fromkeys(pby[i]["name"] for i in r["latest_sells"] if i in pby))[:5]))
    objectives = {"template_p3": "Top 10K sample coverage and strong projected points.",
                  "normal_lead_p3": "Protect mini-league lead with high minutes and sustainable expected points.",
                  "normal_chase_p3": "Close the observed league gap with controlled upside and sustainable transfers.",
                  "aggressive_p3": "Prefer verified low-owned players with strong projected points and published ceiling evidence where available; require hits/chips to clear net-point comparisons.",
                  "fallback_p3": "Conservative expected points and transfer preservation."}
    public["objective"] = objectives[strategy["policy"]]
    refs = strategy.get("comparison") or {}
    public["recommendation"] = {
        "hits": path.get("hits",0),
        "net_vs_no_hit": round(path["horizon_score"]-refs["no_hit_net_xpts"],2) if refs.get("no_hit_net_xpts") is not None else None,
        "net_vs_no_chip": round(path["horizon_score"]-refs["no_chip_net_xpts"],2) if refs.get("no_chip_net_xpts") is not None else None,
        "chips": bool(any(w.get("active_chip") for w in path["weeks"])),
        "manual_constraints": bool(refs.get("manual_constraints")),
    }
    return public
