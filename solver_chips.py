"""Mode-aware, bounded chip policy. All scores come from the existing canonical
lineup and transfer engines; this module schedules and compares, not forecasts.
"""
from __future__ import annotations

from collections import Counter
from math import fsum
from time import monotonic

from decision_optimizer import chip_history, half

CHIPS = ("WC", "FH", "BB", "TC")
EXPIRES = {1: 19, 2: 38}
MARGIN = .5  # minimum net improvement over a comparable chip-free route
MAX_SCHEDULES = 4  # additional full transfer searches, excluding the no-chip reference


def history_context(history, start):
    """Distinguish missing history from a confirmed unused pool; no future usage."""
    if history is None:
        return None, None
    marks, last = chip_history(history)
    if isinstance(history, list):
        aliases = {"wildcard":"WC", "freehit":"FH", "bboost":"BB", "3xc":"TC"}
        events = [(aliases[r["name"]], r["event"]) for r in history]
    else:
        events = [(c, g) for c, rounds in history.items() for g in rounds]
    if any(g == 1 and c in ("WC","FH") for c,g in events):
        raise ValueError("Invalid GW1 free-transfer chip history.")
    if any(g > start for _, g in events):
        raise ValueError("Chip history includes a future gameweek; refresh the completed chip records.")
    active = next((c for c, g in events if g == start), None)
    if active in ("WC", "FH"):
        raise ValueError("An active Wildcard/Free Hit needs a verified post-chip squad; refresh before solving.")
    return (marks, last), active


def schedule_map(events):
    """Order-independent wire format; one instance of a chip per half."""
    out = {}
    for gw, code in sorted(events):
        out[code if code not in out else code + "_2"] = gw
    return out


def legal_schedule(raw, gws, history, *, opening_blocked=False, forced_moves=(), active=None):
    if raw is None:
        raw = {}
    if not isinstance(raw, dict) or len(raw) > 8:
        raise ValueError("Invalid chip schedule.")
    if not gws:
        raise ValueError("No verified gameweeks for chip planning.")
    events = []
    for key, value in raw.items():
        code = str(key).upper().removesuffix("_2")
        if str(key).upper() not in CHIPS + tuple(c+"_2" for c in CHIPS):
            raise ValueError("Unknown chip in manual schedule.")
        if type(value) is not int or value not in gws:
            raise ValueError("Selected chip is not available in that gameweek.")
        events.append((value, code))
    if active and (gws[0],active) not in events:
        if any(g == gws[0] for g, _ in events):
            raise ValueError("A different chip is already active this gameweek.")
        events.append((gws[0], active))
    marks, last_fh = history if history is not None else (set(), 0)
    occupied, seen = set(), set()
    fhs = {last_fh} if last_fh else set()
    forced_gws = {m["gw"] for m in forced_moves}
    for gw, code in sorted(events):
        mark = half(gw), code
        # A confirmed active BB/TC is part of the current plan, not another use.
        confirmed = active == code and gw == gws[0]
        if (gw in occupied or mark in seen or (mark in marks and not confirmed)
                or (gw == 1 and code in ("WC", "FH"))
                or (opening_blocked and gw == gws[0] and code in ("WC", "FH"))
                or (code == "FH" and gw in forced_gws)):
            raise ValueError("Selected chip is not available in that gameweek or conflicts with a permanent transfer.")
        if code == "FH":
            if any(abs(gw-old) <= 1 for old in fhs):
                raise ValueError("Free Hit cannot be played in consecutive gameweeks.")
            fhs.add(gw)
        occupied.add(gw)
        seen.add(mark)
    return schedule_map(events)


def _available(code, gw, gws, history, blocked, forced_gws):
    marks, last = history
    return ((half(gw), code) not in marks
            and not (gw == 1 and code in ("WC", "FH"))
            and not (code == "FH" and (last and abs(gw-last) <= 1 or gw in forced_gws))
            and not (blocked and gw == gws[0] and code in ("WC", "FH")))


def _events(cmap):
    return tuple(sorted((gw, k.removesuffix("_2")) for k, gw in cmap.items()))


def _route_rows(result):
    rows = list(result.get("top_plans") or ([] if result.get("error") else [result]))
    for key in ("best_no_hit",):
        r = result.get(key)
        if isinstance(r, dict) and r.get("moves"):
            rows.append(r)
    return rows


def _legal_draft_pool(pool, ids, prices, locked, banned, avoid, future_in=()):
    """Owned players cost their sale value in a liquidation-budget draft.
    Keeping an owned player does not buy it again at today's market price.
    Original canonical forecasts and prices are not modified.
    """
    owned = set(ids)
    return [dict(p, price_tenths=prices[p["id"]]) if p["id"] in owned else p
            for p in pool if (p["id"] in (owned & locked)
                or (p["id"] not in banned and p["team_id"] not in avoid and p["id"] not in future_in))]


def _screen(engine, pool, current_ids, bank, sales, reference, gws, history, kwargs):
    """Use the actual chip-free transfer trajectory, not a static held squad.
    WC/FH screening drafts are legal candidates at observed sale-price budgets.
    Final decisions are made only by full paired transfer searches.
    """
    pby = {p["id"]: p for p in pool}
    locked = set(kwargs.get("locked_ids") or ())
    banned = set(kwargs.get("banned_ids") or ())
    avoid = set(kwargs.get("avoid_team_ids") or ())
    forced = kwargs.get("forced_moves") or []
    forced_gws = {m["gw"] for m in forced}
    blocked = kwargs.get("block_opening_free_chip", False)
    cancel = kwargs.get("cancel_check")
    mode, eo = kwargs["rank_mode"], kwargs["eo_map"]
    h = len(gws)
    util = lambda p, w: engine.transfer_utility(p, w, eo, mode)
    def score(sq, wi, chip=""):
        return engine.counted_xi_eval([pby[i] for i in sq], wi, util_fn=util,
                                     chip=chip, canonical_policy=True)
    rows = reference["moves"]
    after = [tuple(r["squad_ids"]) for r in rows]
    base = [score(sq, wi) for wi, sq in enumerate(after)]
    before_ids, before_bank, before_sales = tuple(current_ids), bank, dict(sales)
    options = []
    for wi, gw in enumerate(gws):
        if cancel and cancel():
            raise engine.PlannerCancelledError("Analysis cancelled")
        expired_in_window = EXPIRES[half(gw)] <= gws[-1]
        # Special weeks must be present in the verified canonical fixture rows;
        # an absent/empty fixture list on a nonblank player is never a blank.
        cap = base[wi].get("captain")
        bench = base[wi]["bench"]
        doubles = lambda p: len(p["weeks"][wi].get("fixtures") or []) >= 2
        blank_count = sum(pby[i]["weeks"][wi].get("coverage") == "blank" for i in before_ids)
        def add(code, gain, reason):
            if gain >= MARGIN:
                options.append({"gw":gw, "chip":code, "gain":round(gain,2),
                                "reason":reason, "expires":EXPIRES[half(gw)]})
        for code in ("BB", "TC"):
            if not _available(code,gw,gws,history,blocked,forced_gws):
                continue
            special = (cap is not None and doubles(cap)) if code == "TC" else any(doubles(p) for p in bench)
            # Don't liquidate a future pool just because a short slider ends.
            if not (expired_in_window or special):
                continue
            add(code,score(after[wi],wi,code)["score"]-base[wi]["score"],
                "expiry_window" if expired_in_window else "verified_double_gameweek")
        for code in ("FH", "WC"):
            if not _available(code,gw,gws,history,blocked,forced_gws):
                continue
            if code == "FH" and not (expired_in_window or blank_count > 0 or
                    any(doubles(p) for p in pool)):
                continue
            if code == "WC" and not expired_in_window and wi==h-1:
                continue
            indices = [wi] if code == "FH" else list(range(wi,h))
            reserved_out={m["out_id"] for m in forced if m["gw"]>gw}
            reserved_in={m["in_id"] for m in forced if m["gw"]>gw}
            must_keep=(locked|reserved_out)&set(before_ids)
            draft_pool=_legal_draft_pool(pool,before_ids,before_sales,must_keep,banned,avoid,reserved_in)
            budget=before_bank+sum(before_sales[i] for i in before_ids)
            draft=engine.solve_milp_squad(draft_pool,indices,budget=budget,
                      targets=must_keep or None,min_xmins=max(35,kwargs["min_xmins"]),
                      bench_weight=.02 if code=="FH" else .08,eo_map=eo,rank_mode=mode,
                      time_limit_s=.14, cancel_check=cancel, max_bench_value=kwargs.get("max_bench_value"))
            draft_ids=tuple(p["id"] for p in draft.get("players",[]))
            if (len(draft_ids)!=15 or len(set(draft_ids))!=15 or not must_keep<=set(draft_ids)
                    or Counter(pby[i]["element_type"] for i in draft_ids)!=Counter({1:2,2:5,3:5,4:3})
                    or max(Counter(pby[i]["team_id"] for i in draft_ids).values())>3):
                continue
            out=set(before_ids)-set(draft_ids); into=set(draft_ids)-set(before_ids)
            if (not out or before_bank+sum(before_sales[i] for i in out)-
                    sum(pby[i]["price_tenths"] for i in into)<0):
                continue
            gain=fsum(score(draft_ids,j)["score"]-base[j]["score"] for j in indices)
            # A non-expiring WC needs a meaningful structural upgrade over
            # the already optimized ordinary transfer route, not a 1-week spike.
            if code=="WC" and not expired_in_window and (len(out)<3 or gain<8.0):
                continue
            add(code,gain,"expiry_window" if expired_in_window else
                "verified_fixture_swing" if code=="FH" else "structural_rebuild")
        # Move to the next pre-deadline permanent state along the no-chip route.
        for move in rows[wi]["moves"]:
            before_sales.pop(move["out_id"])
            before_sales[move["in_id"]]=pby[move["in_id"]]["price_tenths"]
        before_ids=after[wi]
        before_bank=rows[wi]["bank"]
    return options


def candidate_schedules(options, gws, history, blocked=False, forced_moves=()):
    """Small deterministic schedule beam; test skip, different timing and
    rival chips. Gain only ranks proposals, never acts as final forecast EV.
    """
    by_gw = {g:[r for r in options if r["gw"]==g] for g in gws}
    beam = [(0.,())]
    def valid(events):
        try:
            legal_schedule(schedule_map(events),gws,history,opening_blocked=blocked,forced_moves=forced_moves)
            # schedule_map would overwrite a third use; reject before conversion.
            return len(set((half(g),c) for g,c in events))==len(events)
        except ValueError:
            return False
    for g in gws:
        nxt = list(beam)
        for score, events in beam:
            for item in by_gw[g]:
                ev = events+((g,item["chip"]),)
                if valid(ev):
                    nxt.append((score+item["gain"],ev))
        beam=sorted(nxt,key=lambda x:(-x[0],len(x[1]),x[1]))[:24]
    maps=[]
    def add(events):
        c=schedule_map(events)
        if c and c not in maps and len(maps)<MAX_SCHEDULES:
            maps.append(c)
    if len(gws)==1:
        for r in sorted(options,key=lambda r:(-r["gain"],r["chip"])):
            add(((r["gw"],r["chip"]),))
        return maps
    if beam:
        add(beam[0][1])
        # Explicit compare an opening chip against later-only schedules.
        deferred=next((ev for _,ev in beam if ev and all(g!=gws[0] for g,_ in ev)),())
        add(deferred)
    ranked=sorted(options,key=lambda r:(-r["gain"],r["gw"],r["chip"]))
    for item in ranked:
        add(((item["gw"],item["chip"]),))
    for _,ev in beam[1:]:
        add(ev)
    return maps


def plan(engine,pool,current_ids,bank,*,horizon,used,sale_prices,top_k=3,on_week=None,**kwargs):
    """Full chip-free reference and bounded legal chip schedule counterfactuals."""
    start=monotonic()
    gws=[w["gw"] for w in pool[0]["weeks"][:horizon]]
    history,active=history_context(used,gws[0])
    if active:
        raise ValueError("A chip is already active; use the confirmed chip schedule.")
    sales={i:int((sale_prices or {}).get(i,(sale_prices or {}).get(str(i),next(p["price_tenths"] for p in pool if p["id"]==i)))) for i in current_ids}
    # Keep the same search configuration for all paired comparisons.
    shared=dict(kwargs, horizon=horizon, sale_prices=sales, beam_width=32, ev_mode=True,
                top_k=max(3,top_k))
    no_chip_result=engine.plan_multi_gw_transfers(pool,current_ids,bank,on_week=on_week,**shared)
    if no_chip_result.get("error"):
        return no_chip_result
    reference_rows=[dict(p,chip_plan={}) for p in _route_rows(no_chip_result)]
    ref=max(reference_rows,key=lambda p:(p["score"],p["decayed_objective"]))
    candidates=list(reference_rows)
    results=[{"schedule":{}, "status":"evaluated","net_xpts":ref["score"]}]
    evaluations=[no_chip_result]
    options=[]
    if history is not None:
        options=_screen(engine,pool,current_ids,bank,sales,ref,gws,history,kwargs)
    maps=candidate_schedules(options,gws,history,kwargs.get("block_opening_free_chip",False),
                             kwargs.get("forced_moves") or []) if options else []
    scored_options={(r["gw"],r["chip"]):r for r in options}
    for cmap in maps:
        res=engine.plan_multi_gw_transfers(pool,current_ids,bank,chip_plan=cmap,**shared)
        evaluations.append(res)
        accepted=[]
        for row in _route_rows(res):
            route_events=tuple((w["gw"],w["active_chip"]) for w in row["moves"] if w.get("active_chip"))
            if route_events!=_events(cmap) or row["score"]<ref["score"]+MARGIN:
                continue
            # No automatic free-transfer chip with no actual restructuring, nor
            # bundled scoring chips which individually add no literal points.
            valid=True; direct_chip_gain=0.; wc_rows=[]
            pby={p["id"]:p for p in pool}
            util=lambda p,j:engine.transfer_utility(p,j,kwargs["eo_map"],kwargs["rank_mode"])
            for w in row["moves"]:
                c=w.get("active_chip"); wi=w["gw_offset"]
                if c in ("WC","FH") and not w["moves"]:
                    valid=False;break
                if c in ("BB","TC"):
                    sq=[pby[i] for i in w["squad_ids"]]
                    lu=engine.counted_xi_eval(sq,wi,util_fn=util,canonical_policy=True)
                    ch=engine.counted_xi_eval(sq,wi,util_fn=util,chip=c,canonical_policy=True)
                    delta=ch["score"]-lu["score"]
                    if delta<MARGIN:
                        valid=False;break
                    if scored_options[(w["gw"],c)]["reason"]=="verified_double_gameweek":
                        participants=ch["bench"] if c=="BB" else [ch["captain"]]
                        if not any(len(p["weeks"][wi].get("fixtures") or [])>=2 for p in participants):
                            valid=False;break
                    direct_chip_gain+=delta
                if c=="FH":
                    # A permanent-transfer comparator for this deadline is
                    # stricter than merely outperforming the held squad.
                    delta=w["score"]-ref["moves"][wi]["score"]
                    if delta<MARGIN:
                        valid=False;break
                    direct_chip_gain+=delta
                if c=="WC":
                    wc_rows.append(w)
                    if scored_options[(w["gw"],c)]["reason"]=="structural_rebuild" and len(w["moves"])<3:
                        valid=False;break
            # Reserve non-expiring WC unless the *real* route still clears the
            # structural threshold after removing the direct scoring-chip gains.
            # This conservative screen deliberately does not label individual
            # WC gains from a bundled route as causal counterfactuals.
            if any(scored_options[(w["gw"],"WC")]["reason"]=="structural_rebuild" for w in wc_rows):
                if row["score"]-ref["score"]-direct_chip_gain<8.0:
                    valid=False
            if valid:
                accepted.append(dict(row,chip_plan=dict(cmap)))
        candidates.extend(accepted)
        results.append({"schedule":cmap,"status":"evaluated" if accepted else "no_defensible_gain",
                        "net_xpts":max((r["score"] for r in accepted),default=None)})
    # Discard dominated chip supersets if a evaluated subset matches or beats
    # their literal net points. This explicitly protects unused chip inventory.
    candidates=[p for p in candidates if not p["chip_plan"] or not any(
        set(_events(q["chip_plan"]))<set(_events(p["chip_plan"])) and q["score"]>=p["score"]-MARGIN
        for q in candidates)]
    ranked=engine.rank_transfer_plans(candidates)
    no_hit=max((p for p in candidates if not any(w["hits"] for w in p["moves"])),
               key=lambda p:(p["score"],p["decayed_objective"]),default=None)
    windows=[]
    for h in (1,2):
        if EXPIRES[h]<gws[0]:continue
        for code in CHIPS:
            mark=(h,code)
            status=("history_missing" if history is None else "used" if mark in history[0] else
                    "compared" if any(half(g)==h and c==code for m in maps for g,c in _events(m)) else
                    "screened_not_compared" if any(half(r["gw"])==h and r["chip"]==code for r in options) else
                    "reserved" if EXPIRES[h]>gws[-1] else "no_verified_edge")
            windows.append({"chip":code,"half":h,"expires_gw":EXPIRES[h],"status":status})
    any_timeout=any(r.get("timed_out") for r in evaluations)
    best=dict(ranked[0])
    best.update(top_plans=ranked,best_no_chip=ref,best_no_hit=no_hit,
                auto_chip_candidates=[{}]+maps,
                chip_analysis={"status":"bounded_comparison" if history is not None else "history_missing",
                    "windows":windows,"schedules":results,"scope_end_gw":gws[-1],
                    "beyond_horizon":"Uncompared future chips are reserved unless supported by a verified fixture swing or structural Wildcard opportunity."},
                paths_evaluated=sum(int(r.get("paths_evaluated") or 0) for r in evaluations),
                timed_out=any_timeout, wall_time_s=round(monotonic()-start,3),
                bounded_search=True,search_label="bounded chip and transfer comparison",
                optimality_status="TIME_BOUNDED" if any_timeout else "BEAM_BOUNDED")
    return best
