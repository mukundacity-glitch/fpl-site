"""Isolated Home live score tracker. Never synthesizes a global rank or safety."""
import asyncio
import time
from collections import OrderedDict
import threading
import FPL_VORTEX_9_1_0 as vx
import rival_tracker


_live_snap_cache = OrderedDict()
_live_snap_lock = threading.Lock()


async def snapshot(mid):
    if not rival_tracker.valid_id(mid):
        raise ValueError("Invalid manager")
    mid = int(mid)
    with _live_snap_lock:
        hit = _live_snap_cache.get(mid)
        if hit and time.monotonic() - hit[0] < 5.0:
            _live_snap_cache.move_to_end(mid)
            return dict(hit[1])
    boot = await vx.bootstrap(45)
    gw = vx.live_target_gw(boot)
    if not gw:
        raise ValueError("No published gameweek")
    event = next((e for e in boot.get("events", []) if e.get("id") == gw), {})
    final = bool(event.get("finished") and event.get("data_checked"))
    if final:
        # Dated finalized history, not the mutable entry summary, owns rank/net.
        # No live picks or fixture requests are necessary for a completed GW.
        hist = await vx.manager_history(mid, 60)
        result = finalized_rank_result(mid, gw, hist)
        now = time.time()
        stamps = [vx.CACHE_META.get(k,0) for k in ("bootstrap-static/",f"entry/{mid}/history/")]
        fresh = bool(all(s and 0 <= now-s <= 180 for s in stamps) and result["net"] is not None and result["rank"] is not None)
        out = {"id":mid,"gw":gw,"net":result["net"] if fresh else None,
               "rank":result["rank"] if fresh else None,"rank_gw":gw if fresh else None,
               "rank_kind":"published","live":False,"started":True,"final":True,
               "fresh":fresh,"source_time":min(stamps) if all(stamps) else None,"server_time":now}
        with _live_snap_lock:
            _live_snap_cache[mid] = (time.monotonic(), dict(out))
            while len(_live_snap_cache) > 128:
                _live_snap_cache.popitem(last=False)
        return out
    entry, hist, lm = await asyncio.gather(vx.manager_entry(mid, 15), vx.manager_history(mid, 15), vx.live_manager(mid, gw))
    if entry.get("id") != mid or lm.get("gw") != gw:
        raise ValueError("Manager or gameweek mismatch")
    rank = rival_tracker.published_rank(entry, hist, gw)
    summary = lm.get("summary") or {}
    players = lm.get("players") or []
    stamps = [vx.CACHE_META.get(key, 0) for key in (
        "bootstrap-static/", f"entry/{mid}/", f"entry/{mid}/history/",
        f"entry/{mid}/event/{gw}/picks/", f"event/{gw}/live/")]
    now = time.time()
    fresh = all(s and 0 <= now-s <= 180 for s in stamps)
    live, fixtures = await vx._live_inputs(gw)
    live_ids = {p.get("id") for p in live.get("elements", []) if isinstance(p.get("stats", {}).get("total_points"), int)}
    ready = bool(fresh and lm.get("live_available") and len(players)==15
                 and len({p.get("id") for p in players})==15
                 and all(p.get("id") in live_ids for p in players) and fixtures)
    net = summary.get("live_points") if ready else None
    if type(net) is not int:
        net = None
    published = rank.get("official_rank") if fresh else None
    out = {"id":mid,"gw":gw,"net":net,"rank":published,"rank_gw":rank.get("rank_gw") if fresh else None,
           "rank_kind":"published", "live":bool((lm.get("fixtures") or {}).get("live")),
           "started":bool((lm.get("fixtures") or {}).get("live") or (lm.get("fixtures") or {}).get("finished")),
           "final":False,"fresh":fresh and ready,"source_time":min(stamps) if all(stamps) else None,
           "server_time":now}
    with _live_snap_lock:
        _live_snap_cache[mid] = (time.monotonic(), dict(out))
        while len(_live_snap_cache) > 128:
            _live_snap_cache.popitem(last=False)
    return out


def _history_row(history, gw):
    return next((r for r in history.get("current", []) if r.get("event") == gw), {})


def _valid_rank(rank):
    return type(rank) is int and rank > 0


def _transfer_count(history, gw):
    """FPL's overall tie-break: fewer transfers, excluding WC and FH."""
    rows = sorted((r for r in history.get("current", []) if type(r.get("event")) is int and r["event"] <= gw), key=lambda r:r["event"])
    if not rows or [r["event"] for r in rows] != list(range(rows[0]["event"], gw+1)):
        return None
    if not isinstance(history.get("chips"), list):
        return None
    chips = {c.get("event"):c.get("name") for c in history["chips"]}
    counts = [r.get("event_transfers") for r in rows[1:] if chips.get(r["event"]) not in ("wildcard", "freehit")]
    return sum(counts) if all(type(n) is int and n>=0 for n in counts) else None


def finalized_rank_result(mid, gw, history):
    row, prev = _history_row(history, gw), _history_row(history, gw-1)
    pts, hits = row.get("points"), row.get("event_transfers_cost")
    total, before = row.get("total_points"), prev.get("total_points")
    rank, prior = row.get("overall_rank"), prev.get("overall_rank")
    net = pts-hits if type(pts) is int and type(hits) is int and hits>=0 else None
    if type(total) is int and type(before) is int and net != total-before:
        net = None
    movement = prior-rank if _valid_rank(rank) and _valid_rank(prior) else None
    return {"id":mid,"gw":gw,"net":net,"rank":rank if _valid_rank(rank) else None,
            "previous_rank":prior if _valid_rank(prior) else None,"rank_change":movement,
            "final":True,"safety":None,"safety_verified":False,"margin":None,
            "safety_lower":net+1 if net is not None and movement is not None and movement<0 else None,
            "safety_upper":net if net is not None and movement is not None and movement>=0 else None,
            "source":"Official FPL history","reason":"Rank direction proves a bound, not the exact historical cutoff" if movement is not None else "No previous overall rank"}


def verified_cutoff(result, history, boundary, boundary_history):
    """Compare against the Rth OTHER entrant, including the official transfer tie-break."""
    gw = result["gw"]
    other = _history_row(boundary_history, gw)
    before = _history_row(history, gw-1).get("total_points")
    total = boundary.get("total")
    own_count, other_count = _transfer_count(history,gw),_transfer_count(boundary_history,gw)
    if (boundary.get("entry")==result["id"] or type(before) is not int or type(total) is not int
        or other.get("total_points")!=total or other.get("overall_rank")!=boundary.get("rank")
        or own_count is None or other_count is None or result["net"] is None or result["rank_change"] is None):
        return result
    safety=total-before+int(own_count>other_count)
    margin=result["net"]-safety
    if (margin>=0)!=(result["rank_change"]>=0):
        return result
    return {**result,"safety":safety,"safety_verified":True,"margin":margin,
            "source":"Official FPL overall standings and manager histories",
            "cutoff_total":total,"previous_total":before,"tie_break_extra":int(own_count>other_count),
            "safety_lower":safety,"safety_upper":safety,"reason":None}


def nearby_rank_average(gw, target, neighbours):
    """Descriptive mean of actual net scores from sampled pre-GW rank peers."""
    if not _valid_rank(target):
        return {}
    band=max(100,round(target*.10))
    peers=[]
    for other in neighbours:
        prev,row=_history_row(other,gw-1),_history_row(other,gw)
        rank=prev.get("overall_rank")
        if not _valid_rank(rank) or abs(rank-target)>band:
            continue
        pts,hits=row.get("points"),row.get("event_transfers_cost")
        before,total=prev.get("total_points"),row.get("total_points")
        if type(pts) is int and type(hits) is int and hits>=0 and type(before) is int and type(total) is int and pts-hits==total-before:
            peers.append((abs(rank-target),pts-hits))
    peers=sorted(peers)[:16]
    if not peers:
        return {}
    return {"near_rank_average":round(sum(p[1] for p in peers)/len(peers),2),
            "near_rank_sample":len(peers),"near_rank_band":band}


def bound_with_histories(result, history, neighbours):
    """Use only published historical ranks, not current ranks as historical proxies.
    A rank is 1 + the number of entries with a strictly better (points,-transfers)
    key. Remove the subject before comparing. For any other known key above the
    target, matching it suffices; below the target, strictly beating it is necessary.
    This gives rigorous integer bounds even with a sparse nonrandom sample.
    """
    gw=result["gw"]
    prior=result.get("previous_rank")
    current=result.get("rank")
    before=_history_row(history,gw-1).get("total_points")
    own_total=_history_row(history,gw).get("total_points")
    net=result.get("net")
    if not _valid_rank(prior) or not _valid_rank(current) or type(before) is not int or type(own_total) is not int or type(net) is not int:
        return result
    own_count=_transfer_count(history,gw)
    lo,hi=result.get("safety_lower"),result.get("safety_upper")
    used=0
    # Caller supplies distinct entrants, excluding the subject. Observed tied
    # groups can prove the cutoff even when no rank equals the target exactly.
    groups={}
    for other in neighbours:
        row=_history_row(other,gw)
        rank,total=row.get("overall_rank"),row.get("total_points")
        if not _valid_rank(rank) or type(total) is not int:
            continue
        # Reject snapshots that conflict with the official score/rank ordering.
        if (rank<current and total<own_total) or (rank>current and total>own_total) or (rank==current and total!=own_total):
            continue
        count=_transfer_count(other,gw)
        if own_count is not None and count is not None and total==own_total:
            if (rank<current and count>=own_count) or (rank>current and count<=own_count) or (rank==current and count!=own_count):
                continue
        adjusted=rank-int(current<rank)
        if count is not None and own_count is not None:
            group=(adjusted,total,count)
            groups[group]=groups.get(group,0)+1
        if adjusted<=prior:
            candidate=total-before+(int(own_count>count) if own_count is not None and count is not None else 1)
            hi=candidate if hi is None else min(hi,candidate)
        else:
            candidate=total-before+(int(own_count>=count) if own_count is not None and count is not None else 0)
            lo=candidate if lo is None else max(lo,candidate)
        used+=1
    if lo is not None and hi is not None and lo>hi:
        return result
    proven={total-before+int(own_count>count)
            for (adjusted,total,count),n in groups.items()
            if adjusted<=prior<=adjusted+n-1}
    if len(proven)==1:
        value=next(iter(proven))
        if (lo is None or lo<=value) and (hi is None or value<=hi):
            lo=hi=value
    out={**result,"safety_lower":lo,"safety_upper":hi,"sample_count":used,
         **nearby_rank_average(gw,prior,neighbours)}
    if used:
        out["source"]="Official FPL historical manager ranks and scores"
    if lo is not None and lo==hi:
        out.update(safety=lo,safety_verified=True,margin=net-lo,reason=None)
    return out


def next_sample_positions(observations, target):
    """Suggest current standings positions using historical rank observations.
    The interpolation only selects candidates; it never estimates safety."""
    above=[(p,r) for p,r in observations if r<=target]
    below=[(p,r) for p,r in observations if r>target]
    out=[]
    if above and below:
        p1,r1=max(above,key=lambda x:x[1])
        p2,r2=min(below,key=lambda x:x[1])
        p=round(p1+(p2-p1)*(target-r1)/(r2-r1))
        span=max(50,abs(p2-p1)//8)
        out.extend([p,p-span,p+span])
    else:
        near=sorted(observations,key=lambda x:abs(x[1]-target))[:3]
        for p,r in near:
            if r>0:
                out.append(round(p*target/r))
    return sorted({max(1,p) for p in out})


async def _historical_neighbours(mid, target, current_rank, gw, history, result):
    """Bounded adaptive recovery. Only actual historical rows prove a cutoff."""
    if not _valid_rank(target):
        return result
    center=current_rank if _valid_rank(current_rank) else target
    positions={max(1,int(r)) for r in (target*.65,target,target*1.35,center*.75,center,center*1.25)}
    sem=asyncio.Semaphore(8)
    seen_pages,seen_ids,observations,peers=set(),{mid},[],[]
    deadline=time.monotonic()+14
    for _ in range(3):
        if time.monotonic()>=deadline:
            break
        pages=sorted({(r-1)//50+1 for r in positions}-seen_pages)[:6]
        if not pages or len(seen_ids)>=37:
            break
        seen_pages.update(pages)
        try:
            batches=await asyncio.wait_for(asyncio.gather(*(rival_tracker.standings_page(p,sem) for p in pages)),timeout=max(.1,deadline-time.monotonic()))
        except asyncio.TimeoutError:
            break
        ids=[]
        for page,rows in zip(pages,batches):
            for i in (0,len(rows)//2,len(rows)-1):
                if rows and rival_tracker.valid_id(rows[i].get("entry")):
                    e=int(rows[i]["entry"])
                    if e not in seen_ids and len(seen_ids)<37:
                        seen_ids.add(e);ids.append((e,(page-1)*50+i+1))
        async def read(e,pos):
            async with sem:
                try:
                    h=await vx.manager_history(e)
                    if 0<=time.time()-vx.CACHE_META.get(f"entry/{e}/history/",0)<=300 and isinstance(h,dict):
                        return pos,h
                except Exception:
                    pass
        tasks=[asyncio.create_task(read(e,pos)) for e,pos in ids]
        done,pending=await asyncio.wait(tasks,timeout=max(.1,deadline-time.monotonic())) if tasks else (set(),set())
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending,return_exceptions=True)
        samples=[task.result() for task in done if not task.cancelled()]
        for sample in samples:
            if sample is None:
                continue
            pos,h=sample
            r=_history_row(h,gw).get("overall_rank")
            if _valid_rank(r):
                observations.append((pos,r));peers.append(h)
        improved=bound_with_histories(result,history,peers)
        if improved["safety_verified"]:
            return improved
        positions=next_sample_positions(observations,target)
        if not positions:
            break
    return bound_with_histories(result,history,peers)


def positional_row(data, position):
    """Validate a 50-row official overall standings page and positional identity.
    Older responses omit rank_sort; the documented page order is sufficient
    only when all visible ranks and totals agree with that order."""
    page=(position-1)//50+1
    if data.get("league",{}).get("id")!=314:
        return None
    table=data.get("standings",{})
    rows=table.get("results",[])
    if table.get("page")!=page or not isinstance(rows,list) or len(rows)>50:
        return None
    if table.get("has_next") is True and len(rows)!=50:
        return None
    if not rows or (position-1)%50>=len(rows):
        return None
    for i,row in enumerate(rows):
        expected=(page-1)*50+i+1
        rank,total=row.get("rank"),row.get("total")
        if not _valid_rank(rank) or rank>expected or type(total) is not int or not rival_tracker.valid_id(row.get("entry")):
            return None
        if row.get("rank_sort") is not None and row["rank_sort"]!=expected:
            return None
        if i and (rank<rows[i-1]["rank"] or total>rows[i-1]["total"]):
            return None
    if len({r["entry"] for r in rows})!=len(rows):
        return None
    return rows[(position-1)%50]


async def _overall_at(position):
    page=(position-1)//50+1
    key=f"leagues-classic/314/standings/?page_standings={page}"
    data=await vx.fpl_get(key,5)
    if not 0<=time.time()-vx.CACHE_META.get(key,0)<=60:
        return None
    return positional_row(data,position)


def coherent_published_live(mid, gw, history, entry, league_row):
    """Only accept a published live rank/total from the same gameweek and own row."""
    result=finalized_rank_result(mid,gw,history)
    row,prev=_history_row(history,gw),_history_row(history,gw-1)
    if (entry.get("id")!=mid or entry.get("current_event")!=gw or not _valid_rank(result["rank"])
        or result["rank_change"] is None or result["net"] is None
        or entry.get("summary_overall_rank")!=result["rank"]
        or entry.get("summary_overall_points")!=row.get("total_points")
        or league_row.get("entry")!=mid or league_row.get("rank")!=result["rank"]
        or league_row.get("total")!=row.get("total_points")
        or league_row.get("last_rank")!=prev.get("overall_rank")):
        return None
    return {**result,"final":False,"live":True}


async def _current_cutoff(mid,gw,result,history):
    """Remove the manager from the sorted population before selecting the Rth rival.
    Rank_sort is positional; rank itself may contain ties. Check both candidate
    positions instead of assuming the manager is ahead in a tied block."""
    target=result["previous_rank"]
    pos=target+int(result["rank"]<=target)
    boundary=await _overall_at(pos)
    if boundary and boundary.get("entry")==mid:
        boundary=await _overall_at(target)
    if not boundary or boundary.get("entry")==mid:
        return result
    other_id=int(boundary["entry"])
    other=await vx.manager_history(other_id)
    if not 0<=time.time()-vx.CACHE_META.get(f"entry/{other_id}/history/",0)<=180:
        return result
    return verified_cutoff(result,history,boundary,other)


def published_live_result(mid,gw,history,entry,own):
    """Use coherent official standings/entry totals. Current GW history may lag."""
    prev=_history_row(history,gw-1)
    prior,before=prev.get("overall_rank"),prev.get("total_points")
    rank,total=entry.get("summary_overall_rank"),entry.get("summary_overall_points")
    if (entry.get("id")!=mid or entry.get("current_event")!=gw or not _valid_rank(prior)
        or not _valid_rank(rank) or type(before) is not int or type(total) is not int
        or own.get("entry")!=mid or own.get("rank")!=rank or own.get("total")!=total
        or own.get("last_rank")!=prior):
        return None
    net=total-before
    movement=prior-rank
    return {"id":mid,"gw":gw,"net":net,"rank":rank,"previous_rank":prior,
            "previous_total":before,"rank_change":movement,"final":False,"live":True,
            "safety":None,"safety_verified":False,"margin":None,
            "safety_lower":net+1 if movement<0 else None,
            "safety_upper":net if movement>=0 else None,
            "source":"Official FPL live overall standings",
            "reason":"Published rank bound; cutoff verification pending"}


def live_transfer_count(history,gw,picks):
    """Count transfers through current GW using the public, deadline-locked picks."""
    before=_transfer_count(history,gw-1)
    row=picks.get("entry_history") or {}
    transfers=row.get("event_transfers")
    if before is None or row.get("event")!=gw or type(transfers) is not int or transfers<0:
        return None
    return before+(0 if picks.get("active_chip") in ("wildcard","freehit") else transfers)


def live_cutoff(result,boundary,own_count,other_count):
    if boundary.get("entry")==result["id"] or type(boundary.get("total")) is not int or own_count is None or other_count is None:
        return result
    extra=int(own_count>other_count)
    safety=boundary["total"]-result["previous_total"]+extra
    margin=result["net"]-safety
    if (margin>=0)!=(result["rank_change"]>=0):
        return result
    return {**result,"safety":safety,"safety_verified":True,"margin":margin,
            "safety_lower":safety,"safety_upper":safety,"cutoff_total":boundary["total"],
            "tie_break_extra":extra,"reason":None}


_live_safety_cache = OrderedDict()
_live_safety_lock = threading.Lock()


def _overall_league_phase(entry):
    overall = next((lg for lg in ((entry.get("leagues") or {}).get("classic") or []) if lg.get("id") == 314), None)
    if not isinstance(overall, dict):
        return None, None
    phase1 = next((ph for ph in (overall.get("active_phases") or []) if ph.get("phase") == 1), None)
    return overall, (phase1 if isinstance(phase1, dict) else None)


async def _find_own_standings_row(mid, rank, entry):
    """Locate own row in overall standings, jumping straight to rank_sort page inside large tie blocks."""
    candidates = []
    overall, phase1 = _overall_league_phase(entry)
    rank_sort = (phase1 or {}).get("rank_sort")
    if type(rank_sort) is int and rank_sort > 0:
        rs_page = (rank_sort - 1) // 50 + 1
        candidates.append(rs_page)
    base_page = (rank - 1) // 50 + 1
    for n in range(base_page, base_page + 3):
        if n not in candidates:
            candidates.append(n)
    # Fast path: fetch the exact rank_sort page first (1 request instead of 3).
    if type(rank_sort) is int and rank_sort > 0:
        rs_page = (rank_sort - 1) // 50 + 1
        key = f"leagues-classic/314/standings/?page_standings={rs_page}"
        data = await vx.fpl_get(key, 10)
        stamp = vx.CACHE_META.get(key, 0)
        if 0 <= time.time() - stamp <= 60 and positional_row(data, (rs_page - 1) * 50 + 1) is not None:
            rows = data["standings"]["results"]
            own = next((r for r in rows if r.get("entry") == mid), None)
            if own is not None:
                return own, stamp
    # Fallback: scan up to 3 pages from rank start (plus neighbor around rank_sort if shifted).
    scan_pages = [n for n in candidates if not (type(rank_sort) is int and rank_sort > 0 and n == (rank_sort - 1) // 50 + 1)][:3]
    if scan_pages:
        page_keys = [f"leagues-classic/314/standings/?page_standings={n}" for n in scan_pages]
        page_datas = await asyncio.gather(*(vx.fpl_get(k, 10) for k in page_keys))
        for n, key, data in zip(scan_pages, page_keys, page_datas):
            stamp = vx.CACHE_META.get(key, 0)
            if not 0 <= time.time() - stamp <= 60 or positional_row(data, (n - 1) * 50 + 1) is None:
                continue
            rows = data["standings"]["results"]
            own = next((r for r in rows if r.get("entry") == mid), None)
            if own is not None:
                return own, stamp
    # Tie-block fallback: verify coherence via Overall league summary (id=314) + standings page total.
    if (overall and phase1
        and overall.get("entry_rank") == rank
        and phase1.get("rank") == rank
        and phase1.get("total") == entry.get("summary_overall_points")
        and _valid_rank(overall.get("entry_last_rank"))
        and phase1.get("last_rank") == overall.get("entry_last_rank")):
        key = f"leagues-classic/314/standings/?page_standings={base_page}"
        data = await vx.fpl_get(key, 10)
        stamp = vx.CACHE_META.get(key, 0)
        if 0 <= time.time() - stamp <= 60 and positional_row(data, (base_page - 1) * 50 + 1) is not None:
            rows = data["standings"]["results"]
            match = next((r for r in rows if r.get("rank") == rank and r.get("total") == entry.get("summary_overall_points")), None)
            if match is not None:
                synthetic_own = {
                    "entry": mid,
                    "rank": rank,
                    "total": entry["summary_overall_points"],
                    "last_rank": overall["entry_last_rank"],
                }
                return synthetic_own, stamp
    return None, 0


async def _live_safety(mid,gw,history,entry):
    """Use verified live standings plus deadline-locked transfer information."""
    unavailable={"id":mid,"gw":gw,"final":False,"safety_verified":False}
    try:
        rank=entry.get("summary_overall_rank")
        if entry.get("current_event")!=gw or not _valid_rank(rank):
            return unavailable
        own,own_stamp=await _find_own_standings_row(mid,rank,entry)
        if own is None:
            return unavailable
        stamps=[own_stamp]
        result=published_live_result(mid,gw,history,entry,own)
        if result is None:
            return unavailable
        target=result["previous_rank"]
        pos=target+int(result["rank"]<=target)
        boundary=await _overall_at(pos)
        if boundary and boundary.get("entry")==mid:
            pos=target;boundary=await _overall_at(pos)
        if boundary and boundary.get("entry")!=mid:
            other_id=int(boundary["entry"])
            other,own_picks,other_picks=await asyncio.gather(vx.manager_history(other_id,15),vx.manager_picks(mid,gw,15),vx.manager_picks(other_id,gw,15))
            # The boundary must be in the same GW, and its previous rank must
            # match its published last_rank; its current history may still lag.
            other_prev=_history_row(other,gw-1)
            other_row=_history_row(other,gw)
            if (_valid_rank(other_prev.get("overall_rank")) and boundary.get("last_rank")==other_prev["overall_rank"]
                and (not other_row or other_row.get("total_points")==boundary.get("total") or other_row.get("overall_rank")!=boundary.get("rank"))):
                own_count=live_transfer_count(history,gw,own_picks)
                other_count=live_transfer_count(other,gw,other_picks)
                boundary_key=f"leagues-classic/314/standings/?page_standings={(pos-1)//50+1}"
                stamps.extend(vx.CACHE_META.get(k,0) for k in (boundary_key,f"entry/{other_id}/history/",f"entry/{mid}/event/{gw}/picks/",f"entry/{other_id}/event/{gw}/picks/"))
                if all(0<=time.time()-stamp<=180 for stamp in stamps):
                    result=live_cutoff(result,boundary,own_count,other_count)
        stamps.extend(vx.CACHE_META.get(k,0) for k in (f"entry/{mid}/",f"entry/{mid}/history/"))
        return {**result,"source_time":min(stamps),"server_time":time.time()}
    except Exception:
        return unavailable


_final_cache = OrderedDict()
_final_exact_index = OrderedDict()
_final_cache_lock = threading.Lock()


async def completed_safety(mid,gw, *, summary_only=False):
    """Official active or finalized gameweek safety; historical bounds use dated records."""
    if not rival_tracker.valid_id(mid) or type(gw) is not int or not 1<=gw<=38:
        raise ValueError("Invalid manager or gameweek")
    mid=int(mid)
    boot,history,entry=await asyncio.gather(vx.bootstrap(45),vx.manager_history(mid,30),vx.manager_entry(mid,30))
    event=next((e for e in boot.get("events",[]) if e.get("id")==gw),{})
    keys=["bootstrap-static/",f"entry/{mid}/history/",f"entry/{mid}/"]
    if entry.get("id")!=mid or not all(0<=time.time()-vx.CACHE_META.get(k,0)<=180 for k in keys):
        raise ValueError("Fresh official history unavailable")
    if not event.get("finished") or not event.get("data_checked"):
        if vx.live_target_gw(boot)==gw:
            avg=event.get("average_entry_score")
            avg_val=avg if type(avg) is int else None
            live_key=(mid,gw)
            with _live_safety_lock:
                hit=_live_safety_cache.get(live_key)
                if hit and time.monotonic()-hit[0]<30.0:
                    _live_safety_cache.move_to_end(live_key)
                    return {**hit[1],"official_average":avg_val}
            result=await _live_safety(mid,gw,history,entry)
            result["official_average"]=avg_val
            if result.get("live") is True:
                with _live_safety_lock:
                    _live_safety_cache[live_key]=(time.monotonic(),dict(result))
                    while len(_live_safety_cache)>256:
                        _live_safety_cache.popitem(last=False)
            return result
        return {"id":mid,"gw":gw,"final":False,"safety_verified":False}
    result=finalized_rank_result(mid,gw,history)
    result["season_key"]=next((e.get("deadline_time") for e in boot.get("events",[]) if e.get("id")==1),None)
    result["previous_total"]=_history_row(history,gw-1).get("total_points")
    avg=event.get("average_entry_score")
    result["official_average"]=avg if type(avg) is int else None
    if result["rank_change"] is None or result["net"] is None:
        return result
    # Reuse only a recent exact or finalized bounded result matching fresh official rows.
    # No live or estimated scores are cached; a correction invalidates this key.
    key=(result["season_key"],mid,gw,result["net"],result["rank"],result["previous_rank"],
         result["previous_total"],_history_row(history,gw).get("total_points"),_transfer_count(history,gw))
    with _final_cache_lock:
        cached=_final_cache.get(key)
        if cached:
            ttl = 3600 if cached[1].get("safety_verified") is True else 300
            if time.monotonic()-cached[0]<ttl:
                _final_cache.move_to_end(key)
                return {**cached[1],"official_average":result["official_average"]}
        if summary_only:
            idx_hit=_final_exact_index.get((result["season_key"],mid,gw))
            if idx_hit and time.monotonic()-idx_hit[0]<3600:
                c=idx_hit[1]
                if (c.get("net")==result["net"] and c.get("rank")==result["rank"]
                    and c.get("previous_rank")==result["previous_rank"]
                    and c.get("previous_total")==result["previous_total"]):
                    return {**c,"official_average":result["official_average"]}
    if summary_only:
        return result
    def remember(final_res):
        if final_res.get("final") is True and key[0] and key[-1] is not None:
            now_mono=time.monotonic()
            snap=dict(final_res)
            with _final_cache_lock:
                _final_cache[key]=(now_mono,snap)
                _final_cache.move_to_end(key)
                while len(_final_cache)>512:
                    _final_cache.popitem(last=False)
                if snap.get("safety_verified") is True:
                    _final_exact_index[(key[0],mid,gw)]=(now_mono,snap)
                    _final_exact_index.move_to_end((key[0],mid,gw))
                    while len(_final_exact_index)>512:
                        _final_exact_index.popitem(last=False)
        return final_res
    # An exact positional lookup is valid only for the finalized current GW.
    # Validate the current manager and boundary against the same GW history.
    if (vx.live_target_gw(boot)==gw and entry.get("summary_overall_rank")==result["rank"]
        and entry.get("summary_overall_points")==_history_row(history,gw).get("total_points")):
        try:
            exact=await _current_cutoff(mid,gw,result,history)
            if exact["safety_verified"]:
                return remember(exact)
        except Exception:
            pass
    # Earlier GWs can still be bounded from participants' official history,
    # with an exact recovery only if both integer bounds meet.
    try:
        return remember(await asyncio.wait_for(_historical_neighbours(mid,result["previous_rank"],entry.get("summary_overall_rank"),gw,history,result),timeout=16))
    except Exception:
        return remember(result)


CSS = r"""
#pitch .homeSquad .pitchWrap>.vxLiveTracker{display:grid!important;position:absolute;top:6px;left:6px;z-index:8;width:82px;min-width:0;max-width:calc(100% - 12px);box-sizing:border-box;border:1px solid #b8c4c9;border-radius:6px;background:#fff;color:#000;text-align:center;font-variant-numeric:tabular-nums;line-height:1.05;pointer-events:none;overflow:hidden}
#pitch .homeSquad .vxLiveTracker .vxTrackNet{display:grid;gap:1px;padding:4px 3px;background:#fff;color:#000;min-width:0}
#pitch .homeSquad .vxLiveTracker .vxTrackNet b{font-size:20px;font-weight:900;color:#000}
#pitch .homeSquad .vxLiveTracker .vxTrackNet small{font-size:9px;font-weight:800;white-space:nowrap;color:#000}
#pitch .homeSquad .vxLiveTracker .vxTrackSafety{border-top:1px solid #b8c4c9;padding:5px 4px;background:#eef1f3;color:#000;font-size:12px;font-weight:850;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
#pitch .homeSquad .vxLiveTracker button.vxTrackSafety{pointer-events:auto;cursor:pointer;display:block;width:100%;min-width:0;min-height:24px;border:0;border-top:1px solid #b8c4c9;border-radius:0;margin:0;box-sizing:border-box}
#pitch .homeSquad .vxLiveTracker button.vxTrackSafety:focus-visible{outline:2px solid #17253d;outline-offset:-3px}
.vxSafetyCalc{width:min(420px,calc(100vw - 24px));max-height:85vh;overflow:auto;background:#102333;color:#fff;border:1px solid #7bb4ac;border-radius:12px;padding:14px;font:inherit;box-sizing:border-box}
.vxSafetyCalc::backdrop{background:#0009}
.vxSafetyCalcHead{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}
.vxSafetyCalcHead button{color:#fff;background:#263b48;border:1px solid #9aaab1;border-radius:5px;font-size:24px;width:38px;height:38px}
.vxSafetyCalcRow{display:flex;justify-content:space-between;align-items:start;gap:12px;padding:8px 0;border-top:1px solid #365061;font-size:12px}
.vxSafetyCalcRow b{text-align:right;max-width:60%;overflow-wrap:anywhere}
#pitch .homeSquad .vxLiveTracker[data-bounded=true] .vxTrackSafety{font-size:10px;letter-spacing:-.2px}
#pitch .homeSquad .vxLiveTracker[data-tone=negative] .vxTrackSafety{background:#d00032;color:#fff}
#pitch .homeSquad .vxLiveTracker[data-tone=positive] .vxTrackSafety{background:#42e878;color:#000}
#pitch .homeSquad[data-home-view=list] .pitchWrap>.vxLiveTracker{position:relative;top:auto;left:auto;margin:0 0 4px 0}
"""

JS = r"""
const vxTrack={data:null,key:'',busy:false,next:0,received:0};
const vxFinalSafety=new Map(),vxLiveSafety=new Map(),vxFinalPending=new Set(),vxFinalRetry=new Map();
function vxSafetyArchiveKey(ctx){
 const season=typeof vxDeadlineEvents!=='undefined'?vxDeadlineEvents.find(e=>Number(e.id)===1)?.deadline_time:null;
 return typeof season==='string'&&season?'vortex_safety_v2:'+season+':'+ctx.key:null
}
function vxSafetyRankConsistent(d){
 if(!d||!Number.isInteger(d.net)||!Number.isInteger(d.rank)||d.rank<1||!Number.isInteger(d.previous_rank)||d.previous_rank<1||d.rank_change!==d.previous_rank-d.rank)return false;
 const red=d.rank_change<0,lo=d.safety_lower,hi=d.safety_upper;
 if(Number.isInteger(lo)&&Number.isInteger(hi)&&lo>hi)return false;
 if(Number.isInteger(lo)&&!red&&lo>d.net)return false;
 if(Number.isInteger(hi)&&red&&hi<=d.net)return false;
 if(d.safety_verified===true){
  return Number.isInteger(d.safety)&&d.margin===d.net-d.safety&&(d.margin<0)===red&&
   (!Number.isInteger(lo)||d.safety>=lo)&&(!Number.isInteger(hi)||d.safety<=hi);
 }
 return true;
}
function vxSafetyReconcile(d,cached){
 if(!vxSafetyRankConsistent(d)){
  const rankOK=Number.isInteger(d?.rank)&&d.rank>0&&Number.isInteger(d?.previous_rank)&&d.previous_rank>0;
  const movement=rankOK?d.previous_rank-d.rank:null,net=d?.net;
  return {...d,rank_change:movement,safety:null,safety_verified:false,margin:null,
   safety_lower:Number.isInteger(net)&&movement!==null&&movement<0?net+1:null,
   safety_upper:Number.isInteger(net)&&movement!==null&&movement>=0?net:null,
   cutoff_total:null,tie_break_extra:null,reason:'Exact cutoff rejected: inconsistent official rank or score'};
 }
 if(d.safety_verified===true)return d;
 if(cached?.final===true&&cached.safety_verified===true&&vxSafetyRankConsistent(cached)&&
    String(cached.id)===String(d.id)&&cached.gw===d.gw&&cached.season_key===d.season_key&&
    cached.net===d.net&&cached.rank===d.rank&&cached.previous_rank===d.previous_rank&&
    Number.isInteger(d.previous_total)&&cached.previous_total===d.previous_total&&
    (!Number.isInteger(d.safety_lower)||cached.safety>=d.safety_lower)&&
    (!Number.isInteger(d.safety_upper)||cached.safety<=d.safety_upper)){
  return {...d,safety:cached.safety,safety_verified:true,margin:cached.margin,safety_lower:cached.safety,safety_upper:cached.safety,
   cutoff_total:cached.cutoff_total,tie_break_extra:cached.tie_break_extra,source:cached.source,reason:null};
 }
 return d;
}
function vxSafetyArchiveRead(ctx){
 const key=vxSafetyArchiveKey(ctx);if(!key)return null;
 try{
  const d=JSON.parse(localStorage.getItem(key)||'null');
  return d?.final===true&&d.safety_verified===true&&String(d.id)===ctx.mid&&Number(d.gw)===ctx.gw&&vxSafetyRankConsistent(d)?d:null
 }catch(_){return null}
}
function vxSafetyArchiveWrite(ctx,d){
 const key=vxSafetyArchiveKey(ctx);
 if(!key||d.final!==true||d.safety_verified!==true||d.season_key!==vxDeadlineEvents.find(e=>Number(e.id)===1)?.deadline_time||!vxSafetyRankConsistent(d))return;
 try{localStorage.setItem(key,JSON.stringify(d))}catch(_){}
}
function vxSafetyDetails(box){
 const old=document.getElementById('vxSafetyCalc');if(old){old.close();old.remove()}
 const d=box._vxSafetyDetails||{};
 const dlg=document.createElement('dialog');dlg.id='vxSafetyCalc';dlg.className='vxSafetyCalc';dlg.setAttribute('aria-label','Safety calculation');
 const header=document.createElement('div');header.className='vxSafetyCalcHead';
 const title=document.createElement('strong');title.textContent='GW '+d.gw+' SAFETY CALCULATION';
 const close=document.createElement('button');close.type='button';close.setAttribute('aria-label','Close safety calculation');close.textContent='×';close.onclick=()=>dlg.close();
 header.append(title,close);dlg.append(header);
 const add=(name,value)=>{const row=document.createElement('div');row.className='vxSafetyCalcRow';const l=document.createElement('span'),v=document.createElement('b');l.textContent=name;v.textContent=value;row.append(l,v);dlg.append(row)};
 const fmt=x=>Number.isInteger(x)?x.toLocaleString('en-US'):'—';
 add('GW net points',fmt(d.net));
 if(Number.isInteger(d.standings_net)&&d.standings_net!==d.net)add('Standings GW net points',fmt(d.standings_net));
 add('Previous overall rank',fmt(d.previous_rank));add('Published overall rank',fmt(d.rank));
 add('Previous total points',fmt(d.previous_total));add('Cutoff cumulative points',fmt(d.cutoff_total));
 add('Official GW average',fmt(d.official_average));
 add('Nearby rank sample average',Number.isFinite(d.near_rank_average)?d.near_rank_average.toFixed(2)+' ('+d.near_rank_sample+' teams)':'—');
 add('Transfer tie-break adjustment',fmt(d.tie_break_extra));
 add('Safety score',Number.isInteger(d.safety)?fmt(d.safety):Number.isInteger(d.lo)&&Number.isInteger(d.hi)?d.lo+'–'+d.hi:Number.isInteger(d.lo)?'≥ '+d.lo:Number.isInteger(d.hi)?'≤ '+d.hi:'—');
 const signed=n=>(n>0?'+':'')+n;
 add('Safety margin',Number.isInteger(d.delta)?signed(d.delta):Number.isInteger(d.net)&&Number.isInteger(d.lo)&&Number.isInteger(d.hi)?signed(d.net-d.hi)+' to '+signed(d.net-d.lo):d.bottom||'—');
 add('Source',d.source||'Official FPL');
 add('Verification',d.verified?'Verified exact cutoff':d.reason||'Awaiting coherent data');
 dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close()});
 dlg.addEventListener('close',()=>{dlg.remove();box.querySelector('[data-safety]')?.focus({preventScroll:true})},{once:true});
 document.body.append(dlg);dlg.showModal();close.focus()
}
function vxSafetyBroadcast(ctx,data){
 try{window.dispatchEvent(new CustomEvent('vx:safety-updated',{detail:{key:ctx.key,mid:ctx.mid,gw:ctx.gw,data}}))}catch(_){}
 try{window.vxRenderTestBb?.()}catch(_){}
}
async function vxTrackFinal(ctx){
 if(vxFinalPending.has(ctx.key)||Date.now()<(vxFinalRetry.get(ctx.key)||0))return;
 vxFinalPending.add(ctx.key);
 try{
  const path='/api/home-safety/'+encodeURIComponent(ctx.mid)+'/'+ctx.gw;
  const get=async url=>{const d=await api(url,{timeout:25000,retries:0});if(String(d.id)!==ctx.mid||Number(d.gw)!==ctx.gw)throw Error('Safety identity mismatch');return d};
  const d=await get(path+'?summary=1');
  if(d.final===true){
   const accept=row=>{
    const previous=vxFinalSafety.get(ctx.key)||vxSafetyArchiveRead(ctx);
    // An incomplete refresh is not a correction to a previously coherent finalized row.
    if(previous?.final===true&&vxSafetyRankConsistent(previous)&&!vxSafetyRankConsistent(row)){
     if(!Number.isInteger(row.net)||!Number.isInteger(row.rank)||!Number.isInteger(row.previous_rank))return previous
    }
    const checked=vxSafetyReconcile(row,previous);
    vxFinalSafety.set(ctx.key,checked);
    vxSafetyArchiveWrite(ctx,checked);vxLiveSafety.delete(ctx.key);
    const current=vxTrackContext();if(current?.key===ctx.key)vxTrackPaint(current);
    vxSafetyBroadcast(ctx,checked);
    return checked
   };
   let checked=accept(d);
   // Paint the guaranteed bound immediately, then recover the exact cutoff.
   // Only a matching fresh official history may restore a verified archive.
   if(!checked.safety_verified&&Number.isInteger(checked.rank_change)&&Number.isInteger(checked.net)){
    const exact=await get(path);
    if(exact.final===true)checked=accept(exact)
   }
   vxFinalRetry.set(ctx.key,Date.now()+(checked.safety_verified?300000:60000))
  }
  else if(d.live===true){
   const liveRow=vxSafetyReconcile(d,null);
   vxLiveSafety.set(ctx.key,{data:liveRow,received:Date.now()});
   vxFinalRetry.set(ctx.key,Date.now()+12000);
   vxSafetyBroadcast(ctx,liveRow);
  }
  else{vxLiveSafety.delete(ctx.key);vxFinalRetry.set(ctx.key,Date.now()+12000)}
 }catch(_){vxFinalRetry.set(ctx.key,Date.now()+6000)}
 finally{vxFinalPending.delete(ctx.key);const current=vxTrackContext();if(current)vxTrackPaint(current)}
}
function vxTrackContext(){
 const home=document.querySelector('#pitch.active .homeSquad'),g=vxDashSelected(),current=Number(state.gw);
 if(!home||!state.managerId||!Number.isInteger(g)||g<1||g>Math.min(38,current+1))return null;
 const pitch=g===current?home.querySelector(':scope > .pitchWrap'):home.querySelector('#vxDashOther .pitchWrap');
 if(!pitch)return null;
 const share=pitch.querySelector(':scope > .vxPitchShare');
 return {pitch,share,key:String(state.managerId)+':'+g,mid:String(state.managerId),gw:g,historical:g<current}
}
function vxTrackTone(margin){return typeof margin==='number'&&Number.isFinite(margin)?margin<0?'negative':'positive':'unknown'}
let vxTrackQueued=false;
function vxTrackSchedule(){
 if(vxTrackQueued||document.visibilityState==='hidden')return;
 vxTrackQueued=true;
 setTimeout(()=>{vxTrackQueued=false;vxTrackTick()},0);
}
function vxTrackPaint(ctx,now=Date.now(),fromTick=false){
 let box=ctx.pitch.querySelector(':scope > .vxLiveTracker');
 if(!box){
  box=document.createElement('div');box.className='vxLiveTracker';box.setAttribute('role','group');box.innerHTML='<div class="vxTrackNet"><b data-net>—</b><small>GW NET</small></div><button type="button" class="vxTrackSafety" data-safety aria-label="Open safety calculation">—</button>';box.querySelector('[data-safety]').addEventListener('click',()=>vxSafetyDetails(box));
  ctx.pitch.prepend(box)
 }
 const isFinal=vxFinalSafety.get(ctx.key)?.final===true;
 const needsTick=!fromTick&&document.visibilityState!=='hidden'&&(
  vxTrack.key!==ctx.key||(!ctx.historical&&!isFinal&&!vxTrack.data&&!vxTrack.busy&&now>=vxTrack.next)
 );
 if(needsTick)vxTrackSchedule();
 const d=vxTrack.key===ctx.key?vxTrack.data:null;
 const age=d&&Number.isFinite(d.source_time)&&Number.isFinite(d.server_time)?Math.max(0,Math.floor((now-vxTrack.received)/1000+(d.server_time-d.source_time))):null;
 const valid=d&&String(d.id)===ctx.mid&&Number(d.gw)===ctx.gw&&d.fresh===true&&age!==null&&age<=180&&(d.started===true||d.live===true||d.final===true);
 const history=ctx.historical?vxDashHistory.get(ctx.key):null;
 const finalHistory=history?.final===true&&String(history.id)===ctx.mid&&Number(history.pick_gw)===ctx.gw;
 const finished=vxFinalSafety.get(ctx.key);
 // Never paint a browser archive before the fresh official history response.
 // A finalized safety response is the coherent, dated source for both rank and net.
 // An independently refreshed live/entry snapshot must never invalidate it or reset backoff.
 const published=finished?.final===true&&String(finished.id)===ctx.mid&&Number(finished.gw)===ctx.gw?finished:null;
 const liveHit=vxLiveSafety.get(ctx.key),ls=liveHit?.data;
 const liveAge=ls&&Number.isFinite(ls.source_time)&&Number.isFinite(ls.server_time)?Math.max(0,(now-liveHit.received)/1000+ls.server_time-ls.source_time):Infinity;
 const liveSafety=(!d||!d.final)&&ls?.live===true&&String(ls.id)===ctx.mid&&Number(ls.gw)===ctx.gw&&liveAge<=120?ls:null;
 const net=Number.isInteger(published?.net)?published.net:valid&&Number.isInteger(d.net)?d.net:liveSafety&&Number.isInteger(liveSafety.net)?liveSafety.net:finalHistory&&Number.isInteger(history.live_net)?history.live_net:null;
 const source=published||liveSafety||(valid?d:finalHistory?history:null);
 const safety=source?.safety_verified===true&&vxSafetyRankConsistent(source)?source.safety:null;
 const delta=safety===null?null:(source.net===net?net-safety:(Number.isInteger(source.margin)?source.margin:net-safety));
 const movement=Number.isInteger(source?.rank)&&source.rank>0&&Number.isInteger(source?.previous_rank)&&source.previous_rank>0?source.previous_rank-source.rank:null;
 const rank=Number.isInteger(published?.rank)?published.rank:liveSafety&&Number.isInteger(liveSafety.rank)&&liveSafety.rank>0?liveSafety.rank:valid&&Number.isInteger(d.rank)&&d.rank>0?d.rank:null;
 const put=(sel,val)=>{const n=box.querySelector(sel);if(n.textContent!==val)n.textContent=val};
 box.dataset.tone=vxTrackTone(delta===null?movement:delta);
 put('[data-net]',net===null?'—':String(net));
 const lo=movement!==null&&source?.net!=null&&movement<0?Math.max(source.net+1,Number.isInteger(source?.safety_lower)?source.safety_lower:source.net+1):Number.isInteger(source?.safety_lower)?source.safety_lower:null,hi=movement!==null&&source?.net!=null&&movement>=0?Math.min(source.net,Number.isInteger(source?.safety_upper)?source.safety_upper:source.net):Number.isInteger(source?.safety_upper)?source.safety_upper:null;
 const signed=x=>(x>0?'+':'')+x;
 let bottom='—',detail='not available',bounded=false;
 if(safety!==null){bottom=safety+' ('+signed(delta)+')';detail=safety+', margin '+signed(delta)}
 else if(Number.isInteger(source?.net)&&movement!==null){
  // Guaranteed one-sided numeric bounds. Never silently turn them into exact points.
  const refNet=source.net;
  const limit=movement<0?(lo??refNet+1):(hi??refNet),sym=movement<0?'≥':'≤',opposite=movement<0?'≤':'≥';
  if(Number.isInteger(limit)){
   bottom=sym+limit+' ('+opposite+signed(refNet-limit)+')';bounded=true;
   detail='bounded, '+sym+limit+', margin '+opposite+signed(refNet-limit)+(lo!==null&&hi!==null?', full threshold range '+lo+'–'+hi:'')
  }
 }
 if(box.dataset.bounded!==String(bounded))box.dataset.bounded=String(bounded);
 put('[data-safety]',bottom);
 const label='GW'+ctx.gw+' net '+(net===null?'not available':net)+', safety '+detail+(rank===null?'':', published rank '+rank.toLocaleString('en-US'))+(movement===null?'':', rank movement '+(movement>0?'+':'')+movement.toLocaleString('en-US'))+(source?.reason?', '+source.reason:'');
 if(box.getAttribute('aria-label')!==label)box.setAttribute('aria-label',label);
 box.title=label;
 box._vxSafetyDetails={gw:ctx.gw,net,standings_net:source?.net,rank,previous_rank:source?.previous_rank,previous_total:source?.previous_total,cutoff_total:source?.cutoff_total,tie_break_extra:source?.tie_break_extra,safety,delta,lo,hi,bottom,verified:safety!==null,source:source?.source,reason:source?.reason,official_average:source?.official_average,near_rank_average:source?.near_rank_average,near_rank_sample:source?.near_rank_sample};
 window.vxRenderTestBb?.();
}
async function vxTrackTick(now=Date.now()){
 const ctx=vxTrackContext();
 if(!ctx||document.visibilityState==='hidden')return;
 if(vxTrack.key!==ctx.key){vxTrack.key=ctx.key;vxTrack.data=null;vxTrack.next=0;vxFinalRetry.delete(ctx.key)}
 vxTrackPaint(ctx,now,true);
 if(ctx.gw<=Number(state.gw)||(vxTrack.data?.gw===ctx.gw&&(vxTrack.data.final===true||vxTrack.data.started===true||vxTrack.data.live===true)))vxTrackFinal(ctx);
 if(ctx.historical||vxFinalSafety.get(ctx.key)?.final===true){vxTrack.next=Math.max(vxTrack.next,now+15000);return}
 if(vxTrack.busy||now<vxTrack.next)return;
 vxTrack.busy=true;vxTrack.next=now+6000;
 try{
  const d=await api('/api/home-live-tracker/'+encodeURIComponent(ctx.mid),{timeout:12000,retries:0});
  if(vxTrack.key!==ctx.key||String(d.id)!==ctx.mid||d.rank_kind!=='published')return;
  // Next-GW placeholder polls the official current GW, but never shows prior-GW data.
  if(Number(d.gw)!==ctx.gw){vxTrack.data=null;vxTrack.next=Date.now()+15000;return}
  vxTrack.data=d;vxTrack.received=Date.now();vxTrack.next=vxTrack.received+(d.live?10000:d.started&&!d.final?15000:30000)
 }catch(_){vxTrack.next=Date.now()+10000}
 finally{vxTrack.busy=false;const current=vxTrackContext();if(current)vxTrackPaint(current,Date.now(),true)}
}
setTimeout(vxTrackTick,0);setInterval(vxTrackTick,5000);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')vxTrackTick()});
"""

def apply(page):
    for anchor, value in (("</style></head>", CSS), ("</script></body></html>", JS)):
        if page.count(anchor)!=1:
            raise RuntimeError("Live tracker integration anchor changed")
        page=page.replace(anchor,value+"\n"+anchor,1)
    return page
