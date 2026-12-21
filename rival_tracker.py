"""Public-only rival tracker for the protected VORTEX web preview."""
import asyncio
import re
import time
from collections import Counter
from pathlib import Path
import json

import FPL_VORTEX_9_1_0 as vx

MAX_ID = 99_999_999


def valid_id(value):
    return bool(re.fullmatch(r"[1-9][0-9]{0,7}", str(value)))


def estimate_ft(history, first_gw, last_gw):
    """2026/27 rules: one new FT per GW, cap five, WC/FH preserve bank.
    Returns start-of-next-GW estimate only, never private remaining balance.
    Missing history or incompatible hit totals make the estimate unavailable.
    """
    if not (isinstance(first_gw, int) and 1 <= first_gw <= last_gw <= 38):
        return None
    rows = {r.get("event"): r for r in history.get("current", [])}
    chips = {r.get("event"): r.get("name") for r in history.get("chips", [])}
    ft = 1
    for gw in range(first_gw, last_gw + 1):
        row = rows.get(gw)
        if not row:
            return None
        if gw == first_gw:
            continue
        n, hit = row.get("event_transfers"), row.get("event_transfers_cost")
        if type(n) is not int or type(hit) is not int or n < 0 or hit < 0:
            return None
        if chips.get(gw) in ("wildcard", "freehit"):
            if hit:
                return None
            continue  # WC/FH preserve the opening allowance.
        else:
            if hit != 4 * max(0, n - ft):
                return None
            ft = max(0, ft - n)
        ft = min(5, ft + 1)
    return ft if last_gw < 38 else None


def rank_movement(current, previous):
    a, b = current.get("overall_rank"), previous.get("overall_rank")
    return b - a if type(a) is int and type(b) is int and a > 0 and b > 0 else None


def published_rank(entry, history, gw):
    rows = [r for r in history.get("current", []) if type(r.get("event")) is int and gw and r["event"] <= gw]
    rank = entry.get("summary_overall_rank")
    valid = lambda n: type(n) is int and n > 0
    latest = max(rows, key=lambda r:r["event"], default={})
    if not valid(rank):
        rank = latest.get("overall_rank")
        anchor = latest
    else:
        anchor = max((r for r in rows if r.get("overall_rank")==rank and r.get("total_points")==entry.get("summary_overall_points")),key=lambda r:r["event"],default={})
    prior = next((r for r in rows if r["event"]==anchor.get("event",0)-1),{})
    current = next((r for r in rows if r["event"]==gw),{})
    return {"official_rank":rank if valid(rank) else None,
            "rank_gw":anchor.get("event"), "rank_change":rank_movement({"overall_rank":rank},prior),
            "gw_rank":current.get("rank") if valid(current.get("rank")) else None}


def season_summary(history):
    if not isinstance(history.get("past"),list):
        return {"season_count":None,"season_avg":None,"season_avg_n":0}
    rows={r["season_name"]:r for r in history["past"] if isinstance(r.get("season_name"),str) and r["season_name"]}
    last=sorted(rows,reverse=True)[:3]
    ranks=[rows[k].get("rank") for k in last]
    return {"season_count":len(rows),"season_avg":round(sum(ranks)/len(ranks)) if ranks and all(type(v) is int and v>0 for v in ranks) else None,"season_avg_n":len(last)}


def finance_summary(entry, eh, pick_gw):
    if pick_gw and entry.get("current_event")==pick_gw and all(type(entry.get(k)) is int for k in ("last_deadline_value","last_deadline_bank")):
        value,bank=entry["last_deadline_value"],entry["last_deadline_bank"]
    else:
        value,bank=eh.get("value"),eh.get("bank")
    if type(value) is not int or type(bank) is not int or not 0<=bank<=value:
        return {"value":None,"bank":None,"squad_value":None}
    return {"value":value,"bank":bank,"squad_value":value-bank}


def player_visual(pid, pmap, tmap):
    """Use season-local element IDs only for identity; stable PL codes for assets."""
    p = pmap.get(pid)
    if not p:
        return None
    t = tmap.get(p.get("team"), {})
    return {"id": pid, "name": p.get("web_name") or "Unavailable",
            "team": t.get("short_name", ""), "team_id": p.get("team"),
            "code": p.get("code"), "photo": p.get("photo"),
            "has_temporary_code": p.get("has_temporary_code"),
            "photo_urls": vx.player_asset_candidates(p),
            "badge_urls": vx.badge_candidates(t)}


async def historical_snapshot(mid, gw):
    """Read only the requested published picks; never fall back to another GW."""
    if not valid_id(mid) or type(gw) is not int or not 1 <= gw <= 38:
        raise ValueError("Invalid manager or gameweek")
    mid = int(mid)
    boot = await vx.bootstrap()
    event = next((e for e in boot.get("events", []) if e.get("id") == gw), None)
    current = vx.live_target_gw(boot)
    if not event or not current or gw > current:
        raise ValueError("Gameweek picks not published")
    entry, picks, live = await asyncio.gather(
        vx.manager_entry(mid), vx.manager_picks(mid, gw), vx.live_event(gw))
    if entry.get("id") != mid or len(picks.get("picks", [])) != 15:
        raise ValueError("Published squad unavailable")
    pmap, tmap = vx.maps(boot)
    points = {p["id"]: p.get("stats", {}).get("total_points") for p in (live or {}).get("elements", [])}
    if not vx.CACHE_META.get(f"event/{gw}/live/", 0):
        points = {}
    players = []
    for pk in sorted(picks["picks"], key=lambda p: p["position"]):
        pid = pk["element"]
        p = player_visual(pid, pmap, tmap) or {"id": pid, "name": "Unavailable"}
        pts, mult = points.get(pid), pk.get("multiplier")
        p.update(type=pmap.get(pid, {}).get("element_type"), position=pk["position"],
                 is_captain=bool(pk.get("is_captain")), is_vice=bool(pk.get("is_vice_captain")),
                 mult=mult, points=pts, contribution=pts*mult if isinstance(pts, int) and isinstance(mult, int) else None)
        players.append(p)
    eh = picks.get("entry_history") or {}
    pts, cost = eh.get("points"), eh.get("event_transfers_cost")
    return {"id": mid, "manager": " ".join(str(entry.get(k) or "").strip() for k in ("player_first_name","player_last_name")).strip(),
            "team": entry.get("name"), "pick_gw": gw, "chip": picks.get("active_chip"), "players": players,
            "live_net": pts-cost if isinstance(pts,int) and isinstance(cost,int) else None,
            "final": bool(event.get("finished"))}


def transfer_summary(transfers, gw, pmap, tmap, points, expected, hits, chip):
    """Raw player GW points, not counterfactual squad points."""
    if not isinstance(transfers, list):
        return {"rows": [], "count": expected, "hits": hits, "delta": None, "complete": False}
    moves = [t for t in transfers if t.get("event") == gw]
    moves.sort(key=lambda t: str(t.get("time", "")))
    def player(pid):
        row = player_visual(pid, pmap, tmap) or {"id": pid, "name": "Unavailable"}
        row.update(type=pmap.get(pid, {}).get("element_type"), points=points.get(pid))
        return row
    rows, pending_out, pending_in = [], [], []
    for move in moves:
        out, incoming = player(move.get("element_out")), player(move.get("element_in"))
        if out["type"] in (1,2,3,4) and out["type"] == incoming["type"]:
            rows.append({"out": out, "in": incoming, "type": out["type"], "matched": True})
        else:
            pending_out.append(out)
            pending_in.append(incoming)
    # Preserve exact published pairs when possible; only compare by position otherwise.
    for pos in (1,2,3,4,None):
        oo = [p for p in pending_out if p["type"] == pos]
        ii = [p for p in pending_in if p["type"] == pos]
        for i in range(max(len(oo),len(ii))):
            rows.append({"out": oo[i] if i < len(oo) else None, "in": ii[i] if i < len(ii) else None,
                         "type": pos, "matched": False})
    rows.sort(key=lambda row: row["type"] or 99)
    complete = type(expected) is int and expected == len(moves)
    all_points = all(type(points.get(t.get(key))) is int for t in moves for key in ("element_out","element_in"))
    delta = None
    if complete and all_points and type(hits) is int:
        delta = sum(points[t["element_in"]]-points[t["element_out"]] for t in moves)-hits
    return {"rows": rows, "count": expected if type(expected) is int else len(moves),
            "hits": hits, "delta": delta, "complete": complete, "chip": chip}


async def transfer_snapshot(mid, gw):
    if not valid_id(mid) or type(gw) is not int or not 1 <= gw <= 38:
        raise ValueError("Invalid manager or gameweek")
    mid = int(mid)
    boot = await vx.bootstrap()
    current = vx.live_target_gw(boot)
    event = next((e for e in boot.get("events",[]) if e.get("id") == gw), None)
    if not event or not current or gw > current:
        raise ValueError("Gameweek transfers not published")
    entry, picks, transfers, live = await asyncio.gather(
        vx.manager_entry(mid), vx.manager_picks(mid,gw), vx.manager_transfers(mid), vx.live_event(gw))
    if entry.get("id") != mid or len(picks.get("picks",[])) != 15:
        raise ValueError("Published gameweek unavailable")
    eh = picks.get("entry_history") or {}
    pmap,tmap = vx.maps(boot)
    points = {p["id"]:p.get("stats",{}).get("total_points") for p in (live or {}).get("elements",[])}
    if not vx.CACHE_META.get(f"event/{gw}/live/",0):
        points = {}
    result = transfer_summary(transfers,gw,pmap,tmap,points,eh.get("event_transfers"),eh.get("event_transfers_cost"),picks.get("active_chip"))
    return {**result,"id":mid,"gw":gw,"manager":" ".join(str(entry.get(k) or "").strip() for k in ("player_first_name","player_last_name")).strip(),
            "final":bool(event.get("finished") and event.get("data_checked")), "source_time":vx.CACHE_META.get(f"event/{gw}/live/")}


# Adapted from MY-FPL-DATA/dashboard.py elite_reports: public standings,
# published picks and real transfer records. Sample across rank bands, not just rank 1.
_COHORT_CACHE = {}
SAMPLE_TARGET = 100
MIN_SAMPLE = 10


def cohort_pages(limit):
    if limit not in (10000, 100000):
        raise ValueError("Unsupported rank cohort")
    return [1 + ((2*i+1)*(limit//50))//20 for i in range(10)]


def neighbour_ids(rows, mid, rank):
    """Strictly above/below published rank. Tied ranks aren't mislabelled."""
    unique = {int(x["entry"]): x for x in rows if valid_id(x.get("entry")) and type(x.get("rank")) is int and x["rank"]>0}
    if mid not in unique or unique[mid]["rank"] != rank:
        return [], []
    above = sorted((x for x in unique.values() if x["rank"]<rank), key=lambda x:(-x["rank"],x["entry"]))[:50]
    below = sorted((x for x in unique.values() if x["rank"]>rank), key=lambda x:(x["rank"],x["entry"]))[:50]
    return [x["entry"] for x in above], [x["entry"] for x in below]


async def standings_page(n, sem):
    key=f"leagues-classic/314/standings/?page_standings={n}"
    async with sem:
        try:
            d=await vx.fpl_get(key,600)
            if time.time()-vx.CACHE_META.get(key,0)>900:
                return []
            return d["standings"]["results"]
        except Exception:
            return []


async def cohort_members(gw, limit, pmap, mid, rank):
    key=(gw,limit,mid,rank)
    cached=_COHORT_CACHE.get(key)
    if cached and time.time()-cached[0]<600:
        return cached[1]
    sem=asyncio.Semaphore(6)
    pages=cohort_pages(limit)
    batches=await asyncio.gather(*(standings_page(n,sem) for n in pages))
    elite=list(dict.fromkeys(int(rows[i]["entry"]) for rows in batches for i in range(2,50,5)
              if len(rows)>i and 1<=rows[i].get("rank",0)<=limit and valid_id(rows[i].get("entry")) and int(rows[i]["entry"])!=mid))
    above,below=[],[]
    if type(rank) is int and rank>0:
        centre=(rank-1)//50+1
        nearby=await asyncio.gather(*(standings_page(n,sem) for n in range(max(1,centre-3),centre+4)))
        above,below=neighbour_ids([x for batch in nearby for x in batch],mid,rank)
    ids=list(dict.fromkeys(elite+above+below))
    async def member(e):
        async with sem:
            try:
                d=await vx.manager_picks(e,gw)
                picks=d["picks"]
                if len(picks)!=15 or len({p["element"] for p in picks})!=15 or any(p["element"] not in pmap for p in picks) or sorted(p["position"] for p in picks)!=list(range(1,16)):
                    return None
                if time.time()-vx.CACHE_META.get(f"entry/{e}/event/{gw}/picks/",0)>900:
                    return None
                result={"picks":picks,"chip":d.get("active_chip"),"moves":None,"history":None}
                if e in elite:
                    try:
                        transfers=await vx.manager_transfers(e)
                        if isinstance(transfers,list) and time.time()-vx.CACHE_META.get(f"entry/{e}/transfers/",0)<=900:
                            history=[t for t in transfers if type(t.get("event")) is int and 1<=t["event"]<=gw]
                            if all(t.get("element_out") in pmap and t.get("element_in") in pmap for t in history):
                                result["history"]=history
                                result["moves"]=[t for t in history if t["event"]==gw]
                    except Exception:
                        pass
                return result
            except Exception:
                return None
    # Bounded collection: retain successful records; never claim target coverage.
    tasks={asyncio.create_task(member(e)):e for e in ids}
    done,pending=await asyncio.wait(tasks,timeout=125) if tasks else (set(),set())
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending,return_exceptions=True)
    found={tasks[t]:t.result() for t in done if not t.cancelled() and t.result() is not None}
    result={"elite":[found[e] for e in elite if e in found],
            "above":[found[e] for e in above if e in found],
            "below":[found[e] for e in below if e in found],
            "rank":rank}
    if len(result["elite"])>=MIN_SAMPLE:
        _COHORT_CACHE[key]=(time.time(),result)
        for k in list(_COHORT_CACHE):
            if k[0]!=gw or time.time()-_COHORT_CACHE[k][0]>600:
                _COHORT_CACHE.pop(k,None)
    return result


def aggregate_cohort(members,scores,pmap,tfx):
    eo=Counter()
    for m in members:
        res=vx.score_team(m["picks"],m["chip"],0,scores,vx._pinfo(pmap),tfx)
        for row in res["rows"]:
            eo[row["id"]]+=row["mult"]
    return eo


def rank_insights(members, own_rows, scores, pmap, tmap, tfx, neighbours=None):
    """Original collector's unique per-manager IN/OUT counts, extended with
    actual pairs and separately measured near-rank effective multipliers."""
    neighbours=neighbours or []
    pairs,eo=Counter(),aggregate_cohort(members,scores,pmap,tfx)
    near=aggregate_cohort(neighbours,scores,pmap,tfx)
    historical={}
    transfer_n=0
    for m in members:
        if m["moves"] is not None:
            transfer_n+=1
            pairs.update({(t["element_out"],t["element_in"]) for t in m["moves"]})
        if m.get("history") is not None:
            by_gw={}
            for t in m["history"]:
                by_gw.setdefault(t["event"],set()).add(t["element_in"])
            for gw,ids in by_gw.items():
                historical.setdefault(gw,Counter()).update(ids)
    hist_n=sum(m.get("history") is not None for m in members)
    owned={p["id"] for p in own_rows}
    def visual(pid):
        p=player_visual(pid,pmap,tmap)
        p["points"]=scores.get(pid,{}).get("points")
        return p
    transfers=[]
    if transfer_n>=MIN_SAMPLE:
        for (out,inc),count in sorted(pairs.items(),key=lambda x:(-x[1],x[0]))[:10]:
            a,b=visual(out),visual(inc)
            transfers.append({"out":a,"in":b,"percent":100*count/transfer_n,
                              "delta":b["points"]-a["points"] if a["points"] is not None and b["points"] is not None else None})
    incoming={}
    if hist_n>=MIN_SAMPLE:
        for gw,counts in historical.items():
            incoming[str(gw)]=[{"player":player_visual(pid,pmap,tmap),"count":n,"percent":100*n/hist_n}
                 for pid,n in sorted(counts.items(),key=lambda x:(-x[1],x[0]))[:15]]
    threats=[]
    if len(owned)==15:
        for pid in sorted(set(eo)|set(near)):
            if pid in owned:
                continue
            p=visual(pid)
            if p["points"] is None:
                continue
            elite_eo=100*eo[pid]/len(members) if len(members)>=MIN_SAMPLE else None
            near_eo=100*near[pid]/len(neighbours) if len(neighbours)>=MIN_SAMPLE else None
            elite_loss=p["points"]*elite_eo/100 if elite_eo is not None else None
            near_loss=p["points"]*near_eo/100 if near_eo is not None else None
            if not any(x is not None and x>0 for x in (elite_loss,near_loss)):
                continue
            raw=pmap[pid];tf=tfx.get(raw.get("team"),{"total":0,"started":0,"finished":0})
            mins=scores.get(pid,{}).get("minutes",0)
            status="playing" if tf["started"]>tf["finished"] and mins>0 else "played" if mins>0 else "to play" if tf["finished"]<tf["total"] else "didn't play"
            price=raw.get("now_cost");change=raw.get("cost_change_event")
            threats.append({"player":p,"elite_eo":elite_eo,"near_eo":near_eo,"elite_loss":elite_loss,"lost":near_loss,
                            "price_tenths":price if type(price) is int else None,"price_change_tenths":change if type(change) is int else None,"status":status})
        threats.sort(key=lambda p:(-(p["lost"] if p["lost"] is not None else p["elite_loss"] or 0),p["player"]["id"]))
    return {"sample":len(members),"transfer_sample":transfer_n,"transfers":transfers,"threats":threats,
            "near_sample":len(neighbours),"incoming_history":incoming,"history_sample":hist_n}


def archived_elite(boot,pmap,tmap):
    """Exact local GW12 aggregate; never infer transfer pairs or new cohorts."""
    try:
        data=json.loads((Path(__file__).resolve().parent/"data/rank_insights/elite_cache_gw12.json").read_text())
        event=next(e for e in boot.get("events",[]) if e.get("id")==data["gw"])
        if not str(event.get("deadline_time","")).startswith("2026-") or data["sample"]!=100 or data["gw"]!=12:
            return None
        return {"gw":data["gw"],"date":data["date"],"sample":data["sample"],
                "incoming":[{"player":player_visual(int(pid),pmap,tmap),"count":n,"percent":100*n/data["sample"]}
                            for pid,n in sorted(data["in"].items(),key=lambda x:(-x[1],int(x[0])))[:15] if int(pid) in pmap]}
    except (OSError,ValueError,KeyError,StopIteration,TypeError):
        return None


async def rank_snapshot(mid, limit):
    if not valid_id(mid) or limit not in (10000,100000):
        raise ValueError("Invalid rank insights request")
    mid=int(mid)
    boot=await vx.bootstrap()
    gw=vx.live_target_gw(boot)
    if not gw:
        raise ValueError("No published gameweek")
    pmap,tmap=vx.maps(boot)
    own,entry=await asyncio.gather(vx.live_manager(mid,gw),vx.manager_entry(mid))
    if not own.get("live_available") or own.get("gw")!=gw:
        raise ValueError("Published squad unavailable")
    rank=entry.get("summary_overall_rank")
    league=next((x for x in (entry.get("leagues") or {}).get("classic",[]) if x.get("id")==314),None)
    if league and type(league.get("entry_rank")) is int:
        rank=league["entry_rank"]
    groups=await cohort_members(gw,limit,pmap,mid,rank)
    # Re-read live feed after the slower standings collection.
    live,fx=await vx._live_inputs(gw)
    stamp=vx.CACHE_META.get(f"event/{gw}/live/")
    if not live.get("elements") or not fx or not stamp or time.time()-stamp>180:
        raise ValueError("Current live feed unavailable")
    result=rank_insights(groups["elite"],own.get("players",[]),vx.live_player_scores(live,fx),pmap,tmap,vx.team_fixture_status(fx),groups["above"]+groups["below"])
    return {**result,"gw":gw,"limit":limit,"source_time":stamp,"target":SAMPLE_TARGET,
            "above_sample":len(groups["above"]),"below_sample":len(groups["below"]),"anchor_rank":rank,
            "archive":archived_elite(boot,pmap,tmap)}


async def market_snapshot():
    """Official FPL event transfer counts, independent of model availability."""
    boot = await vx.bootstrap()
    pmap, tmap = vx.maps(boot)
    rows = []
    for pid, p in pmap.items():
        row = player_visual(pid, pmap, tmap)
        row.update(element_type=p.get("element_type"), price_tenths=p.get("now_cost"),
                   transfers_in_event=p.get("transfers_in_event"), transfers_out_event=p.get("transfers_out_event"),
                   status=p.get("status"), selected_by_percent=p.get("selected_by_percent"))
        rows.append(row)
    return {"players": rows, "gw": vx.current_or_next_gw(boot), "next_gw": vx.next_planning_gw(boot),
            "source_time": vx.CACHE_META.get("bootstrap-static/"), "source": "Official FPL event transfer counters"}


def in_play_summary(players, chip, available):
    """Count effective scoring players in ongoing fixtures using the shared live scorer."""
    denominator = 15 if chip == "bboost" else 11
    if not available or len(players) != 15 or any(
        type(p.get("mult")) is not int or type(p.get("playing_now")) is not bool
        for p in players
    ):
        return {"count": None, "denominator": denominator, "player_ids": []}
    ids = [p["id"] for p in players if p["mult"] > 0 and p["playing_now"]]
    return {"count": len(ids), "denominator": denominator, "player_ids": ids}


async def manager_snapshot(mid):
    if not valid_id(mid):
        raise ValueError("Invalid FPL manager ID")
    mid = int(mid)
    boot = await vx.bootstrap()
    gw = vx.live_target_gw(boot)
    entry, hist, transfers = await asyncio.gather(
        vx.manager_entry(mid), vx.manager_history(mid), vx.manager_transfers(mid))
    if not isinstance(entry, dict) or entry.get("id") != mid:
        raise ValueError("Manager unavailable")
    rows = sorted((r for r in hist.get("current", []) if isinstance(r.get("event"), int)), key=lambda r: r["event"])
    picks = None
    live = None
    pick_gw = None
    # Only compare a published GW; never relabel a prior squad as current.
    if gw:
        for candidate in dict.fromkeys([gw, max(1, gw - 1)]):
            try:
                p = await vx.manager_picks(mid, candidate)
            except Exception:
                continue
            if isinstance(p, dict) and len(p.get("picks", [])) == 15:
                picks, pick_gw = p, candidate
                break
        if pick_gw:
            live = await vx.live_manager(mid, pick_gw)
    pmap, tmap = vx.maps(boot)
    players = []
    live_rows = {p["id"]: p for p in (live or {}).get("players", [])}
    for pick in sorted((picks or {}).get("picks", []), key=lambda p: p["position"]):
        pid = pick["element"]
        p = pmap.get(pid, {})
        t = tmap.get(p.get("team"), {})
        score = live_rows.get(pid, {})
        players.append({
            "id": pid, "name": p.get("web_name") or "Unavailable",
            "team": t.get("short_name", ""), "team_id": p.get("team"),
            "type": p.get("element_type"), "position": pick["position"],
            "is_captain": bool(pick.get("is_captain")),
            "is_vice": bool(pick.get("is_vice_captain")),
            "mult": score.get("mult"), "sample_eo": (score.get("eo") or {}).get("eo"), "points": score.get("points"),
            "contribution": score.get("contribution"), "sub": score.get("sub"),
            "playing_now": score.get("playing_now"), "minutes": score.get("minutes"),
            "code": p.get("code"), "photo": p.get("photo"),
            "has_temporary_code": p.get("has_temporary_code"),
            "photo_urls": vx.player_asset_candidates(p),
            "badge_urls": vx.badge_candidates(t),
            "price_tenths": p.get("now_cost"),
            "selected_by_percent": p.get("selected_by_percent"),
            "selling_price_tenths": pick.get("selling_price"),
            "status": p.get("status"), "news": p.get("news"),
        })
    # History and transfers must belong to the same public GW as the pitch.
    hrows = [r for r in rows if pick_gw and r["event"] <= pick_gw]
    current = next((r for r in hrows if r["event"] == pick_gw), {})
    previous = next((r for r in hrows if r["event"] == pick_gw - 1), {}) if pick_gw else {}
    eh = (picks or {}).get("entry_history") or {}
    tr = [r for r in transfers if pick_gw and isinstance(r.get("event"), int) and r["event"] <= pick_gw]
    tr = sorted(tr, key=lambda r: (r["event"], str(r.get("time", ""))), reverse=True)
    tr = [{"gw": r["event"], "time": r.get("time"),
           "in": pmap.get(r.get("element_in"), {}).get("web_name") or "Unavailable",
           "out": pmap.get(r.get("element_out"), {}).get("web_name") or "Unavailable",
           "in_player": player_visual(r.get("element_in"), pmap, tmap),
           "out_player": player_visual(r.get("element_out"), pmap, tmap)} for r in tr[:30]]
    chips = [{"name": r.get("name"), "gw": r.get("event")} for r in hist.get("chips", [])
             if pick_gw and isinstance(r.get("event"), int) and r["event"] <= pick_gw]
    first = entry.get("started_event")
    ft_history = {"current":list(hist.get("current",[])), "chips":list(hist.get("chips",[]))}
    if pick_gw and eh.get("event")==pick_gw and type(eh.get("event_transfers")) is int and type(eh.get("event_transfers_cost")) is int:
        ft_history["current"]=[r for r in ft_history["current"] if r.get("event")!=pick_gw]+[eh]
        ft_history["chips"]=[r for r in ft_history["chips"] if r.get("event")!=pick_gw]
        if picks.get("active_chip"):
            ft_history["chips"].append({"event":pick_gw,"name":picks["active_chip"]})
    ft = estimate_ft(ft_history, first, pick_gw) if pick_gw else None
    # Suppress player score placeholders if the official live feed was unavailable.
    if pick_gw and not vx.CACHE_META.get(f"event/{pick_gw}/live/", 0):
        for p in players:
            p.update(points=None, contribution=None, mult=None, sub=None)
    region = str(entry.get("player_region_iso_code_short") or "")
    # FPL's flag assets use the three-letter short code when provided.
    flag = str(entry.get("player_region_iso_code_long") or "")
    keys = ["bootstrap-static/", f"entry/{mid}/", f"entry/{mid}/history/", f"entry/{mid}/transfers/"]
    if pick_gw:
        keys += [f"entry/{mid}/event/{pick_gw}/picks/", f"event/{pick_gw}/live/"]
    stamps = [vx.CACHE_META.get(k, 0) for k in keys]
    fresh = bool(stamps and all(stamps) and time.time() - min(stamps) <= 180)
    # No live score from the scorer when its live data is missing.
    live_stamp = vx.CACHE_META.get(f"event/{pick_gw}/live/", 0) if pick_gw else 0
    play_ready = bool(live_stamp and time.time() - live_stamp <= 180 and (live or {}).get("live_available") and (live or {}).get("fixtures", {}).get("total", 0))
    in_play = in_play_summary(players, (picks or {}).get("active_chip"), play_ready)
    summary = (live or {}).get("summary") or {}
    event = next((e for e in boot.get("events",[]) if e.get("id")==pick_gw),{})
    finalized = bool(event.get("finished") and event.get("data_checked") and type(current.get("points")) is int and type(current.get("total_points")) is int)
    hits = current.get("event_transfers_cost") if finalized else eh.get("event_transfers_cost")
    gross = current.get("points") if finalized else summary.get("gross") if play_ready else None
    net = gross-hits if type(gross) is int and type(hits) is int else None
    baseline = 0 if first==pick_gw else previous.get("total_points")
    calculated = baseline+net if type(baseline) is int and type(net) is int else None
    total = current.get("total_points") if finalized else calculated if calculated is not None else entry.get("summary_overall_points")
    if not play_ready and not finalized:
        for p in players:
            p.update(points=None, contribution=None, mult=None, sub=None)
    rank = published_rank(entry,hist,gw)
    finance = finance_summary(entry,eh,pick_gw)
    estimate = None
    st = vx.RANK_SAMPLES.get(gw)
    if play_ready and not finalized and pick_gw==gw and st and st.get("ok",0)>=100 and type(calculated) is int and boot.get("total_players"):
        try:
            ld,fx = await vx._live_inputs(gw)
            if ld.get("elements") and fx:
                estimate = vx.estimate_rank(calculated,list(st["rows"]),vx.live_player_scores(ld,fx),vx._pinfo(pmap),vx.team_fixture_status(fx),int(boot["total_players"]))
        except Exception:
            estimate = None
    return {
        "id": mid, "manager": " ".join(str(entry.get(k) or "").strip() for k in ("player_first_name", "player_last_name")).strip(),
        "team": entry.get("name"), "region": entry.get("player_region_name"), "region_short": region,
        "flag": flag if re.fullmatch(r"[A-Z]{3}", flag) else None,
        "gw": gw, "pick_gw": pick_gw, "next_gw": vx.next_planning_gw(boot),
        "players": players, "chip": (picks or {}).get("active_chip"), "in_play": in_play,
        **finance, **rank, **season_summary(hist), "hits": hits,
        "next_ft": ft, "ft_gw":pick_gw+1 if ft is not None else None,
        "official_total": entry.get("summary_overall_points"), "rank_estimate":estimate,
        "live_gross":gross,"live_net":net,"live_total":total,
        "final":finalized,"total_published":not finalized and calculated is None,"transfers": tr, "chips": chips,
        "past": [{"season": r.get("season_name"), "rank": r.get("rank"), "points": r.get("total_points")}
                 for r in hist.get("past", [])],
        "fresh": fresh, "oldest_source": min(stamps) if stamps and all(stamps) else None,
        "live_age": time.time() - live_stamp if live_stamp else None,
    }


def apply(page):
    anchors = {
        "['ownership','Ownership']": "['rivals','Rival Tracker'],['ownership','Ownership']",
        "const PRIMARY_TABS=['pitch','manualplan','players','planner'];": "const PRIMARY_TABS=['pitch','manualplan','rivals','players','planner'];",
        'const VX_NAV_ICONS={': 'const VX_NAV_ICONS={"rivals":"<circle cx=\'8\' cy=\'7\' r=\'3\'/><circle cx=\'17\' cy=\'7\' r=\'3\'/><path d=\'M2 19v-2a6 6 0 0 1 12 0v2M15 12a5 5 0 0 1 7 5v2M10 21h4\'/>",',
        '<section id="ownership" class="page"></section>': '<section id="rivals" class="page"></section><section id="ownership" class="page"></section>',
        "if(id==='ownership')renderOwnership();": "if(id==='rivals')rvOpen();if(id==='ownership')renderOwnership();",
        "</style></head>": CSS + "\n</style></head>",
        "</script></body></html>": JS + "\n</script></body></html>",
    }
    for old, new in anchors.items():
        if page.count(old) != 1:
            raise RuntimeError("Rival Tracker integration anchor changed: " + old)
        page = page.replace(old, new, 1)
    return page


CSS = r'''
/* Rival Tracker: scoped, inherits VORTEX light/dark tokens. */
#rivals .rv-panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px;margin:10px 0;min-width:0}
#rivals h2,#rivals h3{margin:0 0 9px;overflow-wrap:anywhere}
#rivals .rv-sub{color:var(--muted);font-size:12px;line-height:1.55}
#rivals .rv-controls{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:10px 0}
#rivals .rv-controls input{flex:1;min-width:140px;max-width:240px}
#rivals button:focus-visible,#rivals input:focus-visible,#rivals a:focus-visible{outline:2px solid var(--cyan);outline-offset:3px}
#rivals .rv-scroll{overflow:auto;max-width:100%;scrollbar-width:thin}
#rivals table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:12px}
#rivals th,#rivals td{padding:10px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
#rivals th{color:var(--muted);background:var(--panel2)}
#rivals a{color:var(--cyan)}
#rivals .rv-flag{width:23px;height:15px;object-fit:contain;vertical-align:middle;margin-right:6px}
#rivals .rv-positive{color:var(--green)}#rivals .rv-negative{color:var(--red)}
#rivals .rv-pitches{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
#rivals .rv-pitch{position:relative;background:repeating-linear-gradient(180deg,var(--pitch1) 0 50px,var(--pitch2) 50px 100px);border:1px solid #ffffff66;border-radius:12px;padding:10px 3px;overflow:hidden}
#rivals .rv-pitch:before{content:'';position:absolute;inset:8px;border:1px solid #ffffff66;border-radius:3px;pointer-events:none}
#rivals .rv-pitch:after{content:'';position:absolute;left:8px;right:8px;top:50%;border-top:1px solid #ffffff66;pointer-events:none}
#rivals .rv-row{display:flex;justify-content:center;gap:4px;position:relative;z-index:1;min-height:82px;margin:3px 0}
#rivals .rv-player{flex:0 1 74px;min-width:0;text-align:center;position:relative;color:white;font-size:11px}
#rivals .rv-player .rv-photo{display:block;width:100%;height:56px;object-fit:contain;object-position:bottom}
#rivals .rv-name,#rivals .rv-score{display:block;background:#36013a;color:white;border-radius:3px;padding:3px 1px;overflow-wrap:anywhere;line-height:1.2}
#rivals .rv-score{background:#e6ffe8;color:#14271a;font-weight:800;margin-top:2px}
#rivals .rv-arm{position:absolute;right:0;top:0;color:#36013a;background:#fff;border-radius:50%;font-weight:900;padding:3px 5px}
#rivals .rv-diff .rv-name{background:#0c3159;box-shadow:inset 0 -2px #38d9ff}
#rivals .rv-bench{display:flex;gap:4px;justify-content:center;background:var(--panel2);padding:8px 3px;border-radius:8px;margin-top:6px}
#rivals .rv-bench .rv-player{color:var(--text)}
#rivals .rv-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px}
#rivals .rv-metric{padding:9px;background:var(--panel2);border:1px solid var(--line);border-radius:9px}
#rivals .rv-metric strong{font-size:20px;display:block}
#rivals .rv-error{color:var(--red);overflow-wrap:anywhere}
#rivals .rv-advice{line-height:1.55;margin:10px 0;padding:10px;border:1px solid var(--line);border-radius:8px}
@media(max-width:600px){#rivals .rv-pitches{grid-template-columns:1fr}#rivals .rv-row{min-height:89px}}
@media(prefers-reduced-motion:reduce){#rivals *{animation:none!important;transition:none!important}}

/* Premium VORTEX rival graphics; no styles outside this tab. */
#rivals{--rv-gold:#ffcf69;--rv-mint:#67f4c0;--rv-blue:#83caff;--rv-violet:#c8b2ff;--rv-ink:#eaf5ff;--rv-muted:#b8cfe1;font-size:16px;line-height:1.5}
html[data-theme=light] #rivals{--rv-gold:#805400;--rv-mint:#086944;--rv-blue:#145e99;--rv-violet:#6240a0;--rv-ink:var(--text);--rv-muted:var(--muted)}
#rivals .rv-panel{padding:clamp(12px,1.5vw,24px);border-radius:18px;background:linear-gradient(145deg,var(--panel2),var(--panel));box-shadow:0 8px 24px #0002;margin:15px 0}
#rivals h2{font-size:clamp(29px,4vw,48px);font-weight:950;letter-spacing:.045em;line-height:1.15;color:var(--rv-mint);margin:0 0 10px;text-transform:uppercase}
@supports(background-clip:text){#rivals h2{background:linear-gradient(100deg,var(--rv-gold),var(--rv-mint) 45%,var(--rv-blue) 85%);background-clip:text;color:transparent}}
#rivals h3{font-size:clamp(19px,2.1vw,26px);font-weight:900;line-height:1.25;color:var(--rv-blue);letter-spacing:.035em;text-transform:uppercase;margin:0 0 12px}
#rivals h3.rv-history-heading{color:var(--rv-gold);border-bottom:2px solid var(--rv-gold);padding-bottom:12px}
#rivals h3.rv-subheading{font-size:clamp(18px,1.6vw,23px);margin:22px 0 10px;color:var(--rv-mint)}
#rivals .rv-sub,#rivals p{font-size:15px;line-height:1.6;color:var(--rv-muted)}
#rivals .rv-controls{gap:10px;margin:15px 0}
#rivals .rv-controls input,#rivals .btn{min-height:44px;font-size:13px;font-weight:850;letter-spacing:.02em}
#rivals .btn{background:linear-gradient(135deg,#14504b,#17394e);border:1px solid #55cbb4;color:#eafff9;border-radius:10px;padding:9px 13px}
#rivals .btn:disabled{opacity:.6}
#rivals .rv-scroll{border:1px solid var(--line);border-radius:12px;margin:8px 0 12px}
#rivals table{font-size:15px;border-collapse:separate;border-spacing:0}
#rivals th{font-size:13px;text-transform:uppercase;letter-spacing:.04em;font-weight:900;background:#183b55;color:#e6f4ff}
#rivals td,#rivals th{padding:12px 13px;text-align:left}
#rivals tbody tr:nth-child(odd) td{background:var(--panel)}
#rivals tbody tr:nth-child(even) td{background:var(--panel2)}
#rivals tbody tr:hover td{box-shadow:inset 0 -1px var(--rv-blue)}
#rivals td{font-weight:650}
#rivals td small{font-size:13px;color:var(--rv-muted)}
#rivals td.rv-positive{color:var(--rv-mint);font-weight:900}
#rivals td.rv-negative{color:var(--red);font-weight:900}
#rivals .rv-metrics{grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:10px}
#rivals .rv-metric{background:var(--panel2);border:1px solid var(--line);border-top:3px solid var(--rv-blue);padding:14px;border-radius:12px;font-size:14px;font-weight:800}
#rivals .rv-metric strong{font-size:clamp(24px,3vw,32px);line-height:1.2;color:var(--rv-blue);margin-top:7px}
#rivals .rv-wallet .rv-metric:nth-child(1){border-top-color:var(--rv-mint)}
#rivals .rv-wallet .rv-metric:nth-child(1) strong{color:var(--rv-mint)}
#rivals .rv-wallet .rv-metric:nth-child(2){border-top-color:var(--rv-gold)}
#rivals .rv-wallet .rv-metric:nth-child(2) strong{color:var(--rv-gold)}
#rivals .rv-wallet .rv-metric:nth-child(3){border-top-color:var(--rv-violet)}
#rivals .rv-wallet .rv-metric:nth-child(3) strong{color:var(--rv-violet)}
#rivals .rv-ft-note{border-left:4px solid var(--rv-gold);padding:12px 14px;background:var(--panel2);border-radius:8px;margin:14px 0;color:var(--rv-gold);font-size:14px}
#rivals .rv-ft-note p{margin:3px 0 0}
#rivals .rv-chips{display:flex;flex-wrap:wrap;gap:8px}
#rivals .rv-chip{display:flex;align-items:center;gap:12px;border-radius:9px;padding:9px 12px;background:#173954;color:#effaff;font-size:14px;border:1px solid #6a99bf}
#rivals .rv-chip b{text-transform:uppercase}
#rivals .rv-chip small{font-size:13px;font-weight:800;white-space:nowrap;background:#0003;padding:2px 6px;border-radius:4px}
#rivals .rv-chip-bb{background:#165348;border-color:#54ddac}
#rivals .rv-chip-fh{background:#20487e;border-color:#80b9ff}
#rivals .rv-chip-tc{background:#67431a;border-color:#e9ba64}
#rivals .rv-chip-wc{background:#513779;border-color:#c3a2ff}
#rivals .rv-transfer-table{min-width:0;table-layout:fixed}
#rivals .rv-transfer-table th:first-child{width:62px}
#rivals .rv-transfer-table th:nth-child(2){background:#742f3c;color:#fff}
#rivals .rv-transfer-table th:nth-child(3){background:#155c43;color:#fff}
#rivals .rv-transfer-table td{white-space:normal;vertical-align:middle;padding:8px}
#rivals .rv-transfer-table .rv-out{background:linear-gradient(90deg,#c7455620,transparent),var(--panel)}
#rivals .rv-transfer-table .rv-in{background:linear-gradient(90deg,#29bc7920,transparent),var(--panel)}
#rivals .rv-gw{display:inline-block;border-radius:7px;background:#1d4565;color:#f1faff;font-weight:900;padding:5px 9px}
#rivals .rv-identity{display:flex;align-items:center;gap:9px;min-width:0}
#rivals .rv-identity-text{display:flex;flex-direction:column;min-width:0;overflow-wrap:anywhere}
#rivals .rv-avatar{width:46px;height:54px;flex:0 0 46px;background:var(--panel2);border:1px solid var(--line);border-radius:9px;overflow:hidden}
#rivals .rv-history-photo{width:100%;height:100%;object-fit:contain;object-position:bottom;display:block}
#rivals .rv-clubline{display:flex;align-items:center;gap:5px;font-size:12px;color:var(--rv-muted);font-weight:750;margin-top:3px}
#rivals .rv-club{width:19px;height:19px;object-fit:contain}
#rivals .rv-club[hidden],#rivals .rv-pitch-club[hidden]{display:none}
#rivals .rv-pitch{background:repeating-linear-gradient(180deg,#16824b 0 53px,#116e40 53px 106px);padding:12px 6px}
#rivals .rv-player{font-size:13px;flex-basis:90px;line-height:1.25}
#rivals .rv-player .rv-photo{height:clamp(55px,5.8vw,86px)}
#rivals .rv-row{min-height:108px}
#rivals .rv-name,#rivals .rv-score{font-weight:850;padding:4px 2px}
#rivals .rv-pitch-club{position:absolute;top:2px;left:1px;width:19px;height:19px;object-fit:contain;filter:drop-shadow(0 1px 2px #0008)}
#rivals .rv-arm{font-size:12px}
#rivals .rv-bench{padding:12px 5px;gap:6px}
#rivals .rv-advice{padding:15px;background:var(--panel2);border-left:3px solid var(--rv-mint);font-size:15px}
#rivals .rv-season-table td:nth-child(2){color:var(--rv-gold);font-weight:900}
#rivals .rv-season-table td:nth-child(3){color:var(--rv-mint);font-weight:900}
@media(max-width:600px){#rivals .rv-panel{padding:11px}#rivals table{font-size:14px}#rivals th{font-size:12px}#rivals .rv-transfer-table th:first-child{width:42px}#rivals .rv-transfer-table th,#rivals .rv-transfer-table td{padding:7px 5px}#rivals .rv-transfer-table .rv-identity{gap:5px}#rivals .rv-transfer-table .rv-avatar{width:32px;height:42px;flex-basis:32px}#rivals .rv-transfer-table .rv-identity-text{font-size:13px}#rivals .rv-gw{padding:4px 6px}#rivals .rv-player{font-size:11px}#rivals .rv-row{min-height:94px}#rivals .rv-pitch-club{width:15px;height:15px}}


/* Bottom navigation only: six stable destinations with distinct accents. */
.footer{background:linear-gradient(180deg,#071421f7,#07111dfc);border-top:1px solid #345a72;box-shadow:0 -5px 25px #0005;backdrop-filter:blur(16px)}
.footer #tabsBottom{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));max-width:1080px;gap:7px;padding:5px 3px;overflow:visible}
.footer #tabsBottom .tab{--nav-accent:#83caff;display:flex;flex-direction:row;justify-content:center;align-items:center;min-width:0;min-height:53px;gap:7px;padding:8px 5px;background:linear-gradient(145deg,#183449,#102338);border:1px solid #36536d;border-radius:12px;font-size:clamp(11px,1.25vw,15px)!important;font-weight:900;color:#e1f0fa;line-height:1.18;letter-spacing:.015em;box-shadow:0 2px 6px #0003}
.footer #tabsBottom .tab span{min-width:0;overflow-wrap:normal;text-align:center}
.footer #tabsBottom .tab .vxNavIcon{color:var(--nav-accent);width:22px;height:22px;flex-basis:22px}
.footer #tabsBottom .tab[data-tab=pitch]{--nav-accent:#ffd06c}
.footer #tabsBottom .tab[data-tab=manualplan]{--nav-accent:#67edc2}
.footer #tabsBottom .tab[data-tab=rivals]{--nav-accent:#ff9caa}
.footer #tabsBottom .tab[data-tab=players]{--nav-accent:#80cbff}
.footer #tabsBottom .tab[data-tab=planner]{--nav-accent:#c8aeff}
.footer #tabsBottom #moreBtn{--nav-accent:#a9bfce}
.footer #tabsBottom .tab.active{border-color:var(--nav-accent);box-shadow:inset 0 -3px var(--nav-accent),0 0 12px #5eb5c822;background:linear-gradient(145deg,#28485a,#102738);color:#fff}
.footer #tabsBottom .tab[data-tab=pitch].active{border-color:var(--nav-accent);color:#fff;background:linear-gradient(145deg,#4b3c24,#172b3a)}
.footer #tabsBottom .tab:focus-visible{outline:2px solid var(--nav-accent);outline-offset:2px}
.footer .moreItem{min-height:44px;border-radius:10px;font-weight:850}
@media(max-width:850px){.footer #tabsBottom{gap:4px}.footer #tabsBottom .tab{flex-direction:column;gap:3px;min-height:59px;padding:5px 2px;font-size:clamp(9px,1.7vw,12px)!important;letter-spacing:0}.footer #tabsBottom .tab .vxNavIcon{width:20px;height:20px;flex-basis:20px}.footer #tabsBottom .tab span{overflow-wrap:normal;word-break:normal;hyphens:none}.footer #tabsBottom .vxNavCaret{display:none}}
@media(max-width:380px){.footer #tabsBottom{gap:3px;padding-inline:0}.footer #tabsBottom .tab{font-size:9px!important;border-radius:8px;min-height:61px}.footer #tabsBottom .tab .vxNavIcon{width:18px;height:18px;flex-basis:18px}}
@media(prefers-reduced-motion:reduce){.footer #tabsBottom .tab{transition:none}}


/* Compact comparison: preserve portrait sizes; fit tables without horizontal panning. */
#rivals .rv-panel{padding:clamp(9px,1.1vw,16px);margin:8px 0;border-radius:14px}
#rivals h2{font-size:clamp(30px,4vw,48px);margin-bottom:5px}
#rivals h3{font-size:clamp(21px,2.2vw,28px);margin-bottom:7px}
#rivals h4{font-size:17px;font-weight:900;color:var(--rv-blue);text-transform:uppercase;line-height:1.2;margin:5px 0 8px;overflow-wrap:anywhere}
#rivals .rv-sub,#rivals p{font-size:16px;line-height:1.38;margin-block:5px}
#rivals .rv-controls{margin:8px 0;gap:6px}
#rivals .rv-metrics{gap:6px}
#rivals .rv-scoreboard{grid-template-columns:repeat(4,minmax(0,1fr))}
#rivals .rv-scoreboard .rv-metric{padding:9px 7px;text-align:center;border-top:3px solid var(--rv-blue);background:linear-gradient(145deg,var(--panel2),var(--panel))}
#rivals .rv-scoreboard .rv-sub{font-size:13px;font-weight:900;line-height:1.2;display:block;margin:0}
#rivals .rv-scoreboard strong{font-size:clamp(26px,3.5vw,39px);line-height:1.05;margin-top:4px}
#rivals .rv-kpi-loss{border-top-color:var(--red)!important}#rivals .rv-kpi-loss strong{color:var(--red)}
#rivals .rv-kpi-win{border-top-color:var(--rv-mint)!important}#rivals .rv-kpi-win strong{color:var(--rv-mint)}
#rivals .rv-kpi-shared{border-top-color:var(--rv-violet)!important}#rivals .rv-kpi-shared strong{color:var(--rv-violet)}
#rivals .rv-kpi-diff{border-top-color:var(--rv-gold)!important}#rivals .rv-kpi-diff strong{color:var(--rv-gold)}
#rivals .rv-watch{width:100%;min-width:0;border:1px solid var(--line);border-radius:10px}
#rivals .rv-watch-table,#rivals .rv-fit-table{width:100%;table-layout:fixed;font-size:16px}
#rivals .rv-watch-table th,#rivals .rv-watch-table td,#rivals .rv-fit-table th,#rivals .rv-fit-table td{padding:6px 4px;white-space:normal;overflow-wrap:anywhere;line-height:1.22;vertical-align:middle}
#rivals .rv-watch-table th,#rivals .rv-fit-table thead th{font-size:13px;font-weight:900}
#rivals .rv-watch-table th:first-child{width:4%}
#rivals .rv-watch-table th:nth-child(2){width:23%}
#rivals .rv-watch-table th:nth-child(9){width:15%}
#rivals .rv-watch-table .rv-watch-identity{font-size:16px}
#rivals .rv-watch-table .rv-watch-action .btn{min-height:33px;padding:4px 5px;font-size:11px;margin:2px 0}
#rivals .rv-watch-table .rv-watch-action .btn:first-child{width:100%}
#rivals .rv-watch-table .rv-watch-action .btn:last-child{min-width:30px}
#rivals .rv-comparison-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:12px}
#rivals .rv-h2h th:first-child{width:36%}
#rivals .rv-h2h tbody th{color:var(--rv-muted);background:var(--panel2);font-size:15px;font-weight:750;text-transform:none;letter-spacing:0}
#rivals .rv-h2h td{font-weight:850}
#rivals .rv-diff-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
#rivals .rv-diff-column{min-width:0}
#rivals .rv-diff-column h4{font-size:16px;color:var(--rv-gold)}
#rivals .rv-diff-item{display:flex;align-items:center;justify-content:space-between;gap:4px;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:3px 5px;margin:3px 0;min-width:0}
#rivals .rv-diff-item .rv-identity{flex:1;font-size:15px;gap:5px}
#rivals .rv-diff-pts{font-size:19px;color:var(--rv-mint);text-align:center;flex:0 0 auto}
#rivals .rv-diff-pts small{display:block;font-size:10px;color:var(--rv-muted)}
#rivals .rv-row{margin:1px 0;gap:3px;min-height:0}
#rivals .rv-pitches{gap:6px}
#rivals .rv-player .rv-name,#rivals .rv-player .rv-score{font-size:13px;padding:3px 1px}
#rivals .rv-pitch{padding:7px 4px}
#rivals .rv-bench{padding:6px 3px;gap:4px}
#rivals .rv-transfer-table td,#rivals .rv-transfer-table th{padding:4px 7px}
#rivals .rv-transfer-table .rv-identity-text{font-size:16px}
#rivals .rv-season-compare td,#rivals .rv-season-compare tbody th{font-size:17px;font-weight:850;padding:5px 4px}
#rivals .rv-season-compare thead th{font-size:14px}
#rivals .rv-season-compare tbody th{background:var(--panel2);color:var(--rv-blue)}
#rivals .rv-season-compare td:nth-child(2),#rivals .rv-season-compare td:nth-child(4){color:var(--rv-gold)}
#rivals .rv-season-compare td:nth-child(3),#rivals .rv-season-compare td:nth-child(5){color:var(--rv-mint)}
#rivals .rv-target-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-bottom:3px}
#rivals .rv-target-pair>div{min-width:0}
#rivals .rv-target-pair>div>small{font-weight:900;color:var(--rv-muted)}
#rivals .rv-target-pair>div:nth-child(2)>small,#rivals .rv-target-gain{color:var(--rv-mint)}
#rivals .rv-advice{padding:7px;margin:4px 0;font-size:16px}
@media(max-width:1000px){#rivals .rv-comparison-grid{grid-template-columns:1fr}}
@media(max-width:850px){#rivals .rv-watch-table,#rivals .rv-watch-table tbody{display:block;width:100%}#rivals .rv-watch-table thead{display:none}#rivals .rv-watch-table tr{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3px;padding:6px;border-bottom:1px solid var(--line)}#rivals .rv-watch-table td{display:block;border:0;padding:3px 5px;background:var(--panel2)!important;border-radius:4px;font-size:16px}#rivals .rv-watch-table td:before{content:attr(data-label);display:block;font-size:11px;color:var(--rv-muted);font-weight:900}#rivals .rv-watch-table td.rv-watch-identity{grid-column:span 2}#rivals .rv-watch-table td.rv-watch-action{grid-column:span 2;display:flex;align-items:center;gap:5px}#rivals .rv-watch-table td.rv-watch-action .btn:first-child{width:auto}#rivals .rv-watch-table td.rv-watch-action:before{display:none}}
@media(max-width:600px){#rivals .rv-scoreboard{grid-template-columns:repeat(2,minmax(0,1fr))}#rivals .rv-diff-grid{gap:4px}#rivals .rv-diff-item .rv-identity{font-size:14px;gap:3px}#rivals .rv-diff-item .rv-avatar{flex-basis:46px;width:46px;height:54px}#rivals .rv-diff-item{flex-wrap:wrap}#rivals .rv-diff-pts{font-size:15px}#rivals .rv-season-compare td,#rivals .rv-season-compare tbody th{font-size:14px;padding:4px 2px}#rivals .rv-season-compare thead th{font-size:12px}#rivals .rv-transfer-table .rv-identity-text{font-size:14px}#rivals .rv-player .rv-name,#rivals .rv-player .rv-score{font-size:12px}}


/* Guard against inherited table/row minimum widths. */
.shell:has(#rivals.active){width:100%;max-width:1440px!important;min-width:0;box-sizing:border-box}
#rivals,#rivals .rv-watch,#rivals .rv-watch-table,#rivals .rv-watch-table tbody,#rivals .rv-watch-table tr,#rivals .rv-watch-table td,#rivals .rv-fit-table{min-width:0!important;max-width:100%;box-sizing:border-box}
#rivals .rv-watch-table td .btn{min-width:0!important;max-width:100%;white-space:normal;overflow-wrap:anywhere;flex-shrink:1}
@media(max-width:850px){#rivals .rv-watch-table,#rivals .rv-watch-table tbody,#rivals .rv-watch-table tr{width:100%!important;min-width:0!important;max-width:100%!important}#rivals .rv-watch-table td{width:auto!important;min-width:0!important;max-width:none!important}#rivals .rv-watch-table .rv-watch-action{flex-wrap:wrap;min-width:0!important}#rivals .rv-watch-table .rv-watch-action .btn:first-child{flex:1 1 80px;width:auto!important}#rivals .rv-watch-table .rv-watch-action .btn:last-child{flex:0 0 32px}}
@media(max-width:380px){#rivals .rv-diff-grid{grid-template-columns:1fr}#rivals .rv-diff-item{flex-wrap:nowrap}}


/* Scoped typography overrides the shared site table rules. */
#rivals .rv-watch-table thead th{font-size:clamp(14px,1.15vw,19px)!important;letter-spacing:.025em;padding:7px 5px!important}
#rivals .rv-watch-table tbody td{font-size:clamp(17px,1.5vw,24px)!important;font-weight:850!important;line-height:1.18!important;padding:6px 5px!important;font-variant-numeric:tabular-nums}
#rivals .rv-watch-table td[data-label="STATUS"]{font-size:clamp(15px,1.25vw,19px)!important}
#rivals .rv-watch-table .rv-watch-identity{font-size:clamp(17px,1.5vw,24px)!important}
#rivals .rv-watch-table td small{font-size:15px!important}
#rivals .rv-watch-table th:first-child{width:3%}
#rivals .rv-watch-table th:nth-child(2){width:24%}
#rivals .rv-watch-table th:nth-child(3),#rivals .rv-watch-table th:nth-child(4){width:8%}
#rivals .rv-watch-table th:nth-child(5){width:12%}
#rivals .rv-watch-table th:nth-child(6){width:10%}
#rivals .rv-watch-table th:nth-child(7){width:6%}
#rivals .rv-watch-table th:nth-child(8){width:13%}
#rivals .rv-watch-table th:nth-child(9){width:16%}
#rivals .rv-action-pair{display:flex;align-items:center;gap:4px;width:100%;min-width:0}
#rivals .rv-watch-table .rv-action-pair .btn{margin:0!important;min-height:38px;font-size:clamp(11px,1.05vw,16px)!important;line-height:1.15;padding:5px 6px!important}
#rivals .rv-watch-table .rv-action-pair .rv-compare-btn{flex:1 1 auto;width:auto!important;background:#254778;border-color:#8ccaff;color:#f2f8ff}
#rivals .rv-watch-table .rv-action-pair .rv-selected{background:#1d634a;border-color:#77f1bd;color:#f0fff7}
#rivals .rv-watch-table .rv-action-pair .rv-remove-btn{flex:0 0 34px;width:34px!important;background:#632b42;border-color:#ec91a7;color:#fff;font-size:20px!important}
#rivals .rv-comparison h3,#rivals .rv-market h3{color:var(--rv-gold);border-bottom:2px solid var(--rv-gold);padding-bottom:5px}
#rivals .rv-h2h thead th{font-size:clamp(16px,1.4vw,21px)!important;color:#eef6ff;text-transform:uppercase}
#rivals .rv-h2h tbody td{font-size:clamp(16px,1.5vw,23px)!important;text-transform:uppercase;font-weight:900;padding:3px!important}
#rivals .rv-h2h tbody th{padding:3px!important}
#rivals .rv-metric-label,#rivals .rv-metric-value{display:block;border:1px solid var(--line);border-radius:8px;padding:6px 5px;min-width:0;font-size:clamp(14px,1.15vw,18px);font-weight:900;line-height:1.2;text-transform:uppercase;background:var(--panel2);color:var(--rv-blue)}
#rivals .rv-metric-value{background:var(--panel);color:var(--rv-mint);font-size:clamp(16px,1.4vw,22px);text-align:center}
#rivals .rv-h2h tbody tr:nth-child(-n+4) .rv-metric-label{color:var(--rv-violet)}
#rivals .rv-h2h tbody tr:nth-child(n+7) .rv-metric-label{color:var(--rv-gold)}
#rivals .rv-chip-gw{background:#513779;color:#fff;border:1px solid #c8b2ff;border-radius:6px;padding:3px 7px;font-size:inherit;font-weight:850;cursor:pointer;min-height:30px}
#rivals .rv-diff-column h4{font-size:clamp(18px,1.6vw,24px)!important}
#rivals .rv-diff-item,#rivals .rv-diff-table-head{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(0,.85fr) minmax(0,.75fr) minmax(0,.55fr);gap:5px;align-items:center;min-width:0}
#rivals .rv-diff-table-head{font-size:13px;font-weight:900;color:var(--rv-muted);padding:3px 5px}
#rivals .rv-diff-item .rv-identity{font-size:clamp(15px,1.2vw,19px)!important;min-width:0}
#rivals .rv-diff-stat{font-size:clamp(15px,1.3vw,20px);font-weight:900;overflow-wrap:anywhere;color:var(--rv-gold)}
#rivals .rv-diff-pts{font-size:clamp(17px,1.6vw,23px)}
#rivals button.rv-identity,.rv-history-dialog button.rv-player{background:none;border:0;color:inherit;font:inherit;text-align:left;padding:0;cursor:pointer}
#rivals button.rv-player{background:none;border:0;color:inherit;font:inherit;text-align:center;padding:0;cursor:pointer}
#rivals button.rv-identity:focus-visible,#rivals .rv-chip:focus-visible,.rv-history-dialog button:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#rivals .rv-market-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;padding:6px;margin:5px 0;background:var(--panel2);border:1px solid var(--line);border-radius:10px}
#rivals .rv-market-pair>div{min-width:0;display:flex;flex-direction:column;gap:3px}
#rivals .rv-market-pair small{font-size:14px;font-weight:900;color:var(--rv-muted)}
#rivals .rv-market-pair .rv-identity{font-size:18px;font-weight:800}
#rivals .rv-market-in,#rivals .rv-market-out{font-size:20px;color:var(--rv-mint)}
#rivals .rv-market-out{color:var(--red)}
#rivals .rv-market-pair>div>span{font-size:15px;font-weight:750}
#rivals .rv-market-pair p{grid-column:1/-1;margin:0;font-size:14px}
#rivals .rv-chip{cursor:pointer;font-size:16px}
#rivals .rv-chip:hover,#rivals .rv-chip-gw:hover{outline:1px solid var(--rv-blue)}
/* The existing Home sun mode uses a document-wide inversion. Keep the same
   pre-inversion tokens; cancel inversion only for green pitches and their photos. */
html[data-theme=light] #rivals{--rv-gold:#ffcf69;--rv-mint:#67f4c0;--rv-blue:#83caff;--rv-violet:#c8b2ff;--rv-ink:#eaf5ff;--rv-muted:#b8cfe1}
html[data-theme=light] #rivals .rv-pitch,html[data-theme=light] .rv-history-dialog .rv-pitch{filter:hue-rotate(180deg) invert(1)}
html[data-theme=light] #rivals .rv-pitch img,html[data-theme=light] .rv-history-dialog .rv-pitch img{filter:none}
.rv-history-dialog{width:min(92vw,760px);max-height:90vh;overflow:auto;border:1px solid var(--line);border-radius:16px;background:var(--panel);color:var(--text);padding:12px}
.rv-history-dialog::backdrop{background:#020913be}
.rv-history-dialog header{display:flex;align-items:center;gap:12px;justify-content:space-between}
.rv-history-dialog h2{font-size:23px;text-transform:uppercase;color:var(--cyan);margin:0;overflow-wrap:anywhere}
.rv-dialog-close{min-width:44px;height:44px;font-size:26px;background:#632b42;color:#fff;border:1px solid #ec91a7;border-radius:8px;cursor:pointer}
.rv-history-dialog .rv-panel{padding:6px}
.rv-history-dialog .rv-pitch{background:repeating-linear-gradient(180deg,#16824b 0 53px,#116e40 53px 106px);border-radius:12px;padding:10px 4px}
.rv-history-dialog .rv-row,.rv-history-dialog .rv-bench{display:flex;justify-content:center;gap:5px;margin:4px 0}
.rv-history-dialog .rv-bench{background:var(--panel2);padding:6px;border-radius:8px}
.rv-history-dialog .rv-player{position:relative;flex:0 1 90px;min-width:0;text-align:center!important;color:#fff;font-size:13px;overflow-wrap:anywhere}
.rv-history-dialog .rv-photo{width:100%;height:clamp(55px,10vw,86px);object-fit:contain;object-position:bottom}
.rv-history-dialog .rv-pitch-club{position:absolute;top:2px;left:0;width:18px;height:18px;object-fit:contain}
.rv-history-dialog .rv-arm{position:absolute;right:0;top:0;background:white;color:#36013a;padding:3px 5px;border-radius:100%;font-weight:900}
.rv-history-dialog .rv-name,.rv-history-dialog .rv-score{display:block;background:#36013a;color:#fff;padding:3px;border-radius:4px;font-weight:850}
.rv-history-dialog .rv-score{background:#e6ffe8;color:#14271a}
@media(max-width:1100px){#rivals .rv-comparison-grid{grid-template-columns:1fr}#rivals .rv-diff-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:650px){#rivals .rv-diff-grid{grid-template-columns:1fr}#rivals .rv-diff-item .rv-identity{font-size:15px!important}#rivals .rv-diff-table-head{font-size:12px}#rivals .rv-watch-table tbody td{font-size:18px!important}#rivals .rv-h2h thead th{font-size:15px!important}#rivals .rv-watch-table .rv-action-pair .btn{font-size:13px!important}#rivals .rv-market-pair .rv-identity{font-size:15px}}


/* Compact GW transfer comparison, matching position groups and existing VORTEX theme. */
#rivals .rv-position-grid{display:block}
#rivals .rv-position-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;align-items:stretch}
#rivals .rv-position-pair>*{min-width:0}
#rivals .rv-position-label{font-size:14px;font-weight:900;color:var(--rv-blue);background:var(--panel2);border-left:3px solid var(--rv-blue);padding:3px 6px;margin:5px 0 1px}
#rivals .rv-empty-slot{display:flex;justify-content:center;color:var(--rv-muted)}
#rivals .rv-diff-table-head{font-size:12px;overflow-wrap:anywhere}
#rivals .rv-transfer-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px}
#rivals .rv-transfer-head h3{flex:1 1 230px;margin:0;color:var(--rv-gold)}
#rivals .rv-transfer-head label{font-weight:900;font-size:14px;display:flex;gap:5px;align-items:center}
#rivals .rv-transfer-head input{width:76px;border:1px solid var(--line);border-radius:7px;background:var(--panel2);color:var(--text);font:inherit;padding:7px}
#rivals .rv-gw-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
#rivals .rv-gw-card{min-width:0;border:1px solid var(--line);border-radius:10px;background:var(--panel2);padding:6px}
#rivals .rv-gw-card h4{font-size:clamp(17px,1.6vw,24px);margin:2px 0 4px}
#rivals .rv-transfer-summary{display:flex;align-items:center;justify-content:space-between;padding:3px 5px;color:var(--rv-blue);font-size:17px;font-weight:900}
#rivals .rv-gw-transfers{table-layout:fixed;width:100%;border-spacing:0}
#rivals .rv-gw-transfers th:nth-child(1),#rivals .rv-gw-transfers th:nth-child(3){width:39%}
#rivals .rv-gw-transfers th:nth-child(2),#rivals .rv-gw-transfers th:nth-child(4){width:11%;text-align:center}
#rivals .rv-gw-transfers th{font-size:14px!important;padding:4px 3px!important}
#rivals .rv-gw-transfers td{padding:3px 4px!important;position:relative;font-size:16px!important;overflow-wrap:anywhere}
#rivals .rv-gw-transfers .rv-out{background:#9e29451e;color:var(--text)}
#rivals .rv-gw-transfers .rv-in{background:#168f5622;color:var(--text)}
#rivals .rv-gw-transfers .rv-identity{gap:5px;font-size:clamp(14px,1.15vw,18px)!important;width:100%}
#rivals .rv-gw-transfers .rv-avatar{width:46px;height:54px;flex:0 0 46px}
#rivals .rv-gw-transfers .rv-clubline{display:none}
#rivals .rv-gw-transfers .rv-raw-points{font-size:clamp(16px,1.5vw,23px)!important;text-align:center;font-weight:900}
#rivals .rv-pos-tag{font-size:10px!important;color:var(--rv-muted);position:absolute;right:3px;bottom:1px}
#rivals .rv-transfer-total{display:grid;grid-template-columns:1fr auto;gap:4px;padding:7px 5px;border-top:1px solid var(--line);font-size:clamp(15px,1.25vw,19px);font-weight:900}
#rivals .rv-transfer-total strong{font-size:20px;text-align:right}
#rivals .rv-hit{color:var(--red)}
#rivals .rv-transfer-foot{display:block;font-size:12px;color:var(--rv-muted);margin:3px 0}
@media(max-width:850px){#rivals .rv-gw-grid{grid-template-columns:1fr}}
@media(max-width:650px){#rivals .rv-position-pair{gap:3px}#rivals .rv-position-pair .rv-diff-item{grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,.7fr)}#rivals .rv-position-pair .rv-diff-item .rv-identity{grid-column:1/-1}#rivals .rv-position-pair .rv-diff-table-head{grid-template-columns:repeat(3,minmax(0,1fr))}#rivals .rv-position-pair .rv-diff-table-head span:first-child{grid-column:1/-1}#rivals .rv-position-pair .rv-empty-slot{display:flex}#rivals .rv-gw-transfers .rv-identity{font-size:14px!important}}


/* Compact live watchlist: fixed width table, responsive cards, no horizontal scroll. */
#rivals .rv-watch-table{table-layout:fixed;width:100%;border-collapse:collapse}
#rivals .rv-watch-table th:nth-child(1){width:3%}
#rivals .rv-watch-table th:nth-child(2){width:21%}
#rivals .rv-watch-table th:nth-child(3){width:8%}
#rivals .rv-watch-table th:nth-child(4){width:9%}
#rivals .rv-watch-table th:nth-child(5){width:8%}
#rivals .rv-watch-table th:nth-child(6){width:10%}
#rivals .rv-watch-table th:nth-child(7){width:9%}
#rivals .rv-watch-table th:nth-child(8){width:5%}
#rivals .rv-watch-table th:nth-child(9){width:11%}
#rivals .rv-watch-table th:nth-child(10){width:16%}
#rivals .rv-watch-table th.rv-live-col,#rivals .rv-watch-table td.rv-live-col{background:#183c61!important;color:#c4e7ff!important;text-align:center}
#rivals .rv-watch-table th.rv-playing-col,#rivals .rv-watch-table td.rv-playing-col{background:#183e36!important;color:#baf5dc!important;text-align:center}
#rivals .rv-live-col strong,#rivals .rv-live-col small{display:block;line-height:1.15}
#rivals .rv-live-col small{font-size:clamp(11px,1vw,14px)!important;letter-spacing:.03em;margin-top:2px}
#rivals .rv-playing-btn{background:#254b45;color:#e1fff1;border:1px solid #5f9d8c;border-radius:7px;padding:5px 3px;width:100%;font-size:inherit;font-weight:900;cursor:pointer;white-space:nowrap;min-height:34px}
#rivals .rv-playing-active{background:#1c6749;border-color:#76f0b0}
#rivals .rv-playing-btn:focus-visible,.rv-playing-close:focus-visible{outline:2px solid #79d5ff;outline-offset:2px}
#rivals .rv-playing-unknown{color:var(--rv-muted)}
.rv-playing-dialog{width:min(520px,calc(100vw - 24px));max-height:80vh;overflow:auto;background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:14px;padding:14px}
.rv-playing-dialog::backdrop{background:#0009}
.rv-playing-top{display:flex;align-items:center;justify-content:space-between;gap:8px}
.rv-playing-top h3{font-size:18px;margin:0}
.rv-playing-close{background:#632b42;color:#fff;border:1px solid #ec91a7;border-radius:8px;font-size:22px;cursor:pointer;padding:4px 12px}
.rv-playing-list{display:grid;gap:4px;margin:10px 0}
.rv-playing-row{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:9px;align-items:center;border-bottom:1px solid var(--line);padding:4px;font-weight:800}
.rv-playing-dialog .rv-identity{display:flex;align-items:center;gap:5px;background:none;border:0;color:inherit;text-align:left;min-width:0;font:inherit;cursor:pointer}
.rv-playing-dialog .rv-avatar{width:44px;height:50px;flex:0 0 44px}
.rv-playing-dialog .rv-history-photo{width:100%;height:100%;object-fit:contain}
.rv-playing-dialog .rv-clubline{display:none}
.rv-playing-dialog .rv-identity-text{overflow-wrap:anywhere}
.rv-playing-dialog small{color:var(--muted);font-size:12px}
@media(max-width:1050px) and (min-width:851px){#rivals .rv-watch-table tbody td{font-size:16px!important}#rivals .rv-watch-table thead th{font-size:12px!important}#rivals .rv-watch-table .rv-action-pair .btn{font-size:11px!important}#rivals .rv-watch-table .rv-action-pair .rv-remove-btn{flex-basis:25px;width:25px!important}}
@media(max-width:850px){#rivals .rv-watch-table td.rv-watch-action{grid-column:span 2}#rivals .rv-watch-table td.rv-live-col,#rivals .rv-watch-table td.rv-playing-col{text-align:left}#rivals .rv-playing-btn{width:auto;min-width:65px}#rivals .rv-live-col strong,#rivals .rv-live-col small{display:inline-block;margin-right:5px}}


#rivals .rv-rank-tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:7px}
#rivals .rv-rank-tools h3{flex:1 1 180px;margin:0;color:var(--rv-gold)}
#rivals .rv-rank-tools label{font-size:14px;font-weight:850}
#rivals .rv-rank-tools select{background:var(--panel2);color:var(--text);font:inherit;border:1px solid var(--line);border-radius:7px;padding:6px}
#rivals .rv-rank-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
#rivals .rv-rank-card{min-width:0;background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:7px}
#rivals .rv-rank-card h4{font-size:clamp(18px,1.7vw,24px);color:var(--rv-blue);margin:2px 0 5px}
#rivals .rv-rank-meta{font-size:13px;color:var(--rv-muted);line-height:1.3}
#rivals .rv-pop-row,#rivals .rv-pop-head{display:grid;grid-template-columns:minmax(0,.65fr) minmax(0,1.6fr) minmax(0,.43fr) minmax(0,1.6fr) minmax(0,.43fr) minmax(0,.5fr);gap:4px;align-items:center}
#rivals .rv-threat-row,#rivals .rv-threat-head{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,.85fr) minmax(0,.5fr) minmax(0,.65fr) minmax(0,.8fr);gap:4px;align-items:center}
#rivals .rv-pop-head,#rivals .rv-threat-head{background:#193d57;color:#eaf5ff;font-size:12px;font-weight:900;padding:6px 3px;overflow-wrap:anywhere}
#rivals .rv-pop-row,#rivals .rv-threat-row{border-bottom:1px solid var(--line);padding:4px 3px;font-size:clamp(15px,1.3vw,19px);font-weight:850;overflow-wrap:anywhere}
#rivals .rv-rank-card .rv-identity{min-width:0;font-size:inherit;gap:4px}
#rivals .rv-rank-card .rv-avatar{width:46px;height:54px;flex:0 0 46px}
#rivals .rv-rank-card .rv-clubline{display:none}
#rivals .rv-rank-filters{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0}
#rivals .rv-rank-filters .btn{min-height:30px;padding:4px 6px;font-size:11px}
#rivals .rv-rank-filters .rv-filter-active{background:#155c43;border-color:#67f4c0}
#rivals .rv-rank-card .rv-positive{color:var(--rv-mint)}
#rivals .rv-rank-card .rv-negative{color:var(--red)}
@media(max-width:1100px){#rivals .rv-rank-grid{grid-template-columns:1fr}}
@media(max-width:500px){#rivals .rv-pop-row,#rivals .rv-threat-row{font-size:14px}#rivals .rv-rank-card .rv-identity{flex-wrap:wrap;justify-content:center;text-align:center}#rivals .rv-pop-head,#rivals .rv-threat-head{font-size:10px}#rivals .rv-rank-card{padding:4px}}


#rivals .rv-rank-card select{background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:7px;padding:5px;font-size:14px;font-weight:800;max-width:100%}
#rivals .rv-in-row,#rivals .rv-in-head{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(0,.7fr) minmax(0,.6fr);gap:5px;align-items:center;padding:4px 3px;font-size:17px;font-weight:850;border-bottom:1px solid var(--line)}
#rivals .rv-in-head{background:#193d57;color:#eaf5ff;font-size:13px}
#rivals .rv-threat-row,#rivals .rv-threat-head{grid-template-columns:minmax(0,1.6fr) minmax(0,.7fr) minmax(0,.6fr) minmax(0,.65fr) minmax(0,.65fr) minmax(0,.75fr);gap:3px}
#rivals .rv-loss-cell{min-width:0;display:flex;flex-direction:column;gap:1px}
#rivals .rv-loss-cell small{font-size:11px;color:var(--rv-muted);line-height:1.15}
@media(max-width:500px){#rivals .rv-threat-row{font-size:12px}#rivals .rv-threat-head{font-size:10px}#rivals .rv-loss-cell small{font-size:10px}}


/* Native dialog top-layer is outside the root filter compositing group.
   Do not apply the document's portrait counter-filter again inside it. */
html[data-theme=light] .rv-playing-dialog img,
html[data-theme=light] .rv-history-dialog img,
html[data-theme=light] .rv-history-dialog .rv-pitch{filter:none!important}
html[data-theme=light] .rv-playing-dialog,
html[data-theme=light] .rv-history-dialog{color:#142c3e;background:#f4f8fc;border-color:#b6cddd;--panel:#fff;--panel2:#e8f0f7;--text:#142c3e;--muted:#435d70;--line:#c6d7e4;--cyan:#12618d}
html[data-theme=light] #rivals img{filter:none!important}
html[data-theme=light] #rivals .rv-pitch img{filter:none!important}


.rv-history-dialog .ml-team-transfer{display:grid;grid-template-columns:minmax(0,1fr) auto auto minmax(0,1fr) auto;gap:5px;align-items:center;padding:4px;border-bottom:1px solid var(--line);font-weight:800}
.rv-history-dialog .ml-team-transfers .rv-identity{display:flex;gap:4px;align-items:center;background:none;border:0;color:inherit;font:inherit;text-align:left;padding:0;min-width:0;cursor:pointer}
.rv-history-dialog .ml-team-transfers .rv-avatar{width:40px;height:48px;flex:0 0 40px}
.rv-history-dialog .ml-team-transfers .rv-history-photo{width:100%;height:100%;object-fit:contain}
.rv-history-dialog .ml-team-transfers .rv-clubline{display:none}
.rv-history-dialog .ml-team-transfers .rv-identity-text{overflow-wrap:anywhere}


/* Compact single-line 6-track CSS Grid watchlist (40px rows). */
#rivals .rv-watch{overflow-x:auto;-webkit-overflow-scrolling:touch}
#rivals .rv-watch-table{display:block;width:100%;min-width:600px;border-collapse:collapse}
#rivals .rv-watch-table thead,#rivals .rv-watch-table tbody{display:block;width:100%}
#rivals .rv-watch-table thead tr,#rivals .rv-watch-table tbody tr{display:grid!important;grid-template-columns:minmax(140px,1.4fr) repeat(5,minmax(56px,auto));align-items:center;gap:8px;height:40px!important;min-height:40px!important;max-height:40px!important;padding:0 10px;border-bottom:1px solid var(--line)}
#rivals .rv-watch-table tbody tr{cursor:pointer;transition:background-color 180ms cubic-bezier(0.2,0.8,0.2,1)}
#rivals .rv-watch-table tbody tr.rv-row-selected{background:rgba(56,189,248,0.12)}
#rivals .rv-watch-table thead th,#rivals .rv-watch-table tbody td{display:flex;align-items:center;min-width:0;height:100%;padding:0!important;border:0!important;background:transparent!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#rivals .rv-watch-table thead th:not(:first-child),#rivals .rv-watch-table tbody td:not(.rv-watch-identity){justify-content:flex-end;text-align:right;font-variant-numeric:tabular-nums}
#rivals .rv-watch-table td.rv-watch-identity{gap:6px;justify-content:space-between}
#rivals .rv-watch-name{display:flex;align-items:center;gap:6px;min-width:0;flex:1 1 auto;overflow:hidden}
#rivals .rv-watch-name a{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600;color:inherit;text-decoration:none}
#rivals .rv-watch-name a:hover{text-decoration:underline}
#rivals .rv-watch-idx{font-size:11px;font-weight:600;color:var(--rv-muted);flex-shrink:0}
#rivals .rv-you-tag{font-size:10px;font-weight:700;padding:1px 6px;border-radius:4px;background:rgba(52,211,153,0.16);color:#34D399;flex-shrink:0}
#rivals .rv-inline-actions{display:inline-flex;align-items:center;gap:4px;flex-shrink:0}
#rivals .rv-inline-actions .btn{min-height:24px!important;height:24px!important;padding:0 7px!important;font-size:11px!important;line-height:1!important}
#rivals .rv-inline-actions .rv-remove-btn{width:24px!important;min-width:24px!important;padding:0!important}
#rivals .rv-chip-list{display:inline-flex;align-items:center;gap:3px;min-width:0}
#rivals .rv-chip-mini{border:1px solid rgba(148,163,184,0.28);border-radius:4px;padding:1px 5px;font-size:11px;font-weight:700;line-height:1.2;background:rgba(148,163,184,0.1);color:inherit;cursor:pointer}
#rivals .rv-chip-mini.rv-chip-active{border-color:#34D399;color:#34D399;background:rgba(52,211,153,0.14)}
#rivals .rv-cap-cell{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px}
#rivals .rv-rank-up{color:var(--rv-mint)}
#rivals .rv-rank-down{color:var(--red)}
#rivals .rv-season-link{color:#38bdf8!important;font-weight:700}

'''

JS = r'''
const RV_KEY='vortex_rivals_v1';
const RV_VALID=v=>/^[1-9][0-9]{0,7}$/.test(String(v));
const RV={ids:[],data:new Map(),errors:new Map(),selected:null,busy:false,forecast:null,modelBusy:false,updated:null,seq:0};
function rvLoadIds(){const d=storageJson(RV_KEY,[]);RV.ids=Array.isArray(d)?[...new Set(d.map(String).filter(RV_VALID))].filter(x=>x!==String(state.managerId)).slice(0,10):[]}
function rvSave(){try{localStorage.setItem(RV_KEY,JSON.stringify(RV.ids))}catch(e){toast('Browser storage unavailable; IDs will not persist.')}}
function rvOwn(){return RV_VALID(state.managerId)?String(state.managerId):null}
function rvNum(v){return v==null||!Number.isFinite(+v)?'—':Number(v).toLocaleString()}
function rvMoney(v){return v==null||!Number.isFinite(+v)?'—':'£'+(+v/10).toFixed(1)+'m'}
function rvDiff(v){return v==null?'—':(v>0?'+':'')+rvNum(v)}
function rvGap(a,b){return a==null||b==null?null:a-b}
function rvOpen(){rvLoadIds();if(!RV.ids.includes(RV.selected))RV.selected=RV.ids[0]||null;rvDraw();rvRefresh()}
function rvAdd(){const input=$('#rvId'),id=(input?.value||'').trim();if(!RV_VALID(id))return toast('Enter a valid FPL manager ID');if(id===rvOwn()||RV.ids.includes(id))return toast('Manager already tracked');if(RV.ids.length>=10)return toast('Maximum 10 rivals');RV.ids.push(id);RV.selected=id;rvSave();rvDraw();rvRefresh()}
function rvRemove(id){RV.ids=RV.ids.filter(x=>x!==id);RV.data.delete(id);RV.errors.delete(id);if(RV.selected===id)RV.selected=RV.ids[0]||null;rvSave();rvDraw()}
function rvSelect(id){if(!RV.ids.includes(id))return;RV.selected=id;rvDraw();rvTransferLoad()}
async function rvRefresh(){
 if(RV.busy||!$('#rivals')?.classList.contains('active'))return;
 const ids=[...new Set([rvOwn(),...RV.ids].filter(Boolean))], own=rvOwn();
 if(!ids.length)return;
 RV.busy=true;rvDraw();
 try{
  // Two at most; the hosted adapter shares a two-slot semaphore with other tabs.
  for(let i=0;i<ids.length;i+=2){
   if(!$('#rivals')?.classList.contains('active'))break;
   await Promise.all(ids.slice(i,i+2).map(async id=>{
    try{const d=await api('/api/rivals/'+id,{timeout:45000,retries:0});if(String(d.id)!==id)throw Error('Manager ID mismatch');if(RV.ids.includes(id)||id===rvOwn()){RV.data.set(id,d);RV.errors.delete(id)}}
    catch(e){if(RV.ids.includes(id)||id===rvOwn())RV.errors.set(id,'Refresh failed · '+(e.message||'retry'))}
   }));rvDraw();
  }
  RV.updated=Date.now();
 }finally{RV.busy=false;rvDraw();rvTransferLoad();rvMarketLoad();rvRankLoad()}
}
function rvChipName(name){return ({bboost:'Bench Boost',freehit:'Free Hit','3xc':'Triple Captain',wildcard:'Wildcard',manager:'Assistant Manager'})[name]||name||'No active chip'}
function rvClub(p,cls='rv-club'){
 const urls=(p?.badge_urls||[]).filter(u=>typeof u==='string'&&/^https:\/\/resources\.premierleague\.com\//.test(u));
 if(!urls.length)return '';
 return '<img class="'+cls+'" src="'+esc(urls[0])+'" data-rv-urls="'+esc(JSON.stringify(urls))+'" data-rv-index="0" alt="'+esc((p.team_short||p.team||'Club')+' crest')+'" decoding="async" onerror="rvClubNext(this)">';
}
function rvClubNext(img){let u=[];try{u=JSON.parse(img.dataset.rvUrls||'[]')}catch(_){}const i=+img.dataset.rvIndex+1;if(i<u.length){img.dataset.rvIndex=i;img.src=u[i]}else img.hidden=true}
function rvIdentity(p,name){
 const id=Number(p?.id),ok=Number.isSafeInteger(id)&&id>0;
 return '<'+(ok?'button type="button" onclick="rvProfile('+id+')"':'span')+' class="rv-identity">'+(p?'<span class="rv-avatar">'+imgTag(p,'rv-history-photo')+'</span>':'')+'<span class="rv-identity-text"><b>'+esc(p?.name||name||'Unavailable')+'</b>'+(p?.team?'<span class="rv-clubline">'+rvClub(p)+esc(p.team_short||p.team)+'</span>':'')+'</span></'+(ok?'button':'span')+'>'
}
async function rvProfile(id){
 if(!Number.isSafeInteger(id)||id<=0)return;
 const dlg=$('#rvHistorical');if(dlg?.open)dlg.close();const playing=$('#rvPlayingDialog');if(playing?.open)playing.close();
 if(!mpProfilePlayer(id,'rival')){try{state.catalog=await api('/api/catalog');}catch(_){}}
 mpProfile(id,'rival');
}
async function rvChipOpen(mid,gw,mode='chip'){
 if(!RV_VALID(mid)||!Number.isInteger(gw)||gw<1||gw>38)return;
 let dlg=$('#rvHistorical');if(!dlg){dlg=document.createElement('dialog');dlg.id='rvHistorical';dlg.className='rv-history-dialog';dlg.setAttribute('aria-labelledby','rvHistoricalTitle');document.body.append(dlg)}
 const token=(RV.historyToken||0)+1;RV.historyToken=token;
 dlg.innerHTML='<header><h2 id="rvHistoricalTitle">GW '+gw+' · '+(mode==='league'?'TEAM VIEW':'CHIP SQUAD')+'</h2><button type="button" class="rv-dialog-close" aria-label="Close historical squad" onclick="this.closest(\'dialog\').close()">×</button></header><div class="rv-history-content" role="status">Loading published squad…</div>';
 if(!dlg.open)dlg.showModal();
 try{
  let d=mode==='league'?await api('/api/rivals/'+mid,{timeout:45000,retries:0}):null;
  if(!d||d.pick_gw!==gw)d=await api('/api/rivals/'+mid+'/gw/'+gw,{timeout:45000,retries:0});
  if(RV.historyToken!==token||!dlg.open)return;
  if(+d.id!==+mid||d.pick_gw!==gw||d.players?.length!==15)throw Error('Requested historical squad unavailable');
  dlg.querySelector('#rvHistoricalTitle').textContent=(d.manager||d.team)+' · '+rvChipName(d.chip)+' · GW '+gw;
  dlg.querySelector('.rv-history-content').innerHTML='<p>'+(mode==='league'?'Published team · live points when available.':'Published picks and historical GW points.')+' Current official player photos and club crests.</p><div id="rvHistoricalPitch">'+rvPitch(d,null)+'</div>'+(mode==='league'?'<div class="ml-team-transfers" role="status">Loading transfers…</div>':'');
  if(mode==='league'){try{const tr=await api('/api/rivals/'+mid+'/transfers/'+gw,{timeout:45000,retries:0});if(RV.historyToken===token&&dlg.open&&tr.gw===gw&&+tr.id===+mid)dlg.querySelector('.ml-team-transfers').innerHTML='<h3>GW '+gw+' TRANSFERS · '+rvNum(tr.count)+' ('+(tr.hits==null?'—':rvDiff(-tr.hits))+')</h3>'+((tr.rows||[]).map(row=>'<div class="ml-team-transfer">'+(row.out?rvIdentity(row.out,row.out.name):'—')+'<b>'+rvNum(row.out?.points)+'</b><span>→</span>'+(row.in?rvIdentity(row.in,row.in.name):'—')+'<b>'+rvNum(row.in?.points)+'</b></div>').join('')||'<p>'+(tr.complete?'NO TRANSFERS':'Transfer records unavailable')+'</p>')+'<p>RAW POINTS DIFFERENCE AFTER HITS: <b>'+rvDiff(tr.delta)+'</b></p>'}catch(_){if(RV.historyToken===token&&dlg.open)dlg.querySelector('.ml-team-transfers').textContent='Transfer records unavailable.'}}
 }catch(e){if(RV.historyToken===token&&dlg.open)dlg.querySelector('.rv-history-content').textContent=e.message||'Historical squad unavailable.'}
}
function rvTrackedEO(p,gw){
 // Same-GW published effective multipliers from the existing VORTEX live scorer.
 const ids=[...new Set([rvOwn(),...RV.ids].filter(Boolean))];
 const teams=ids.map(id=>RV.data.get(id));
 if(!ids.length||teams.some((d,i)=>!d||RV.errors.has(ids[i])||d.pick_gw!==gw||d.players?.length!==15||d.players.some(x=>!Number.isFinite(x.mult))))return null;
 return 100*teams.reduce((n,d)=>n+(d.players.find(x=>x.id===p.id)?.mult??0),0)/teams.length;
}
function rvPercent(v){return v==null||!Number.isFinite(+v)?'—':(+v).toFixed(1)+'%'}

function rvPlayer(p,other,bench=false){
 const distinct=!other.has(p.id),cap=p.is_captain?'C':p.is_vice?'V':'';
 return '<button type="button" onclick="rvProfile('+Number(p.id)+')" class="rv-player '+(distinct?'rv-diff':'')+'">'+(bench?'<div>'+esc(p.type===1?'GK':p.position-12===1?'1st':p.position-12===2?'2nd':'3rd')+'</div>':'')+imgTag(p,'rv-photo')+rvClub(p,'rv-pitch-club')+(cap?'<span class="rv-arm">'+cap+'</span>':'')+'<span class="rv-name">'+esc(p.name)+'</span><span class="rv-score">'+rvNum(p.contribution)+' pts'+(p.sub?' · '+esc(p.sub):'')+'</span></button>'
}
function rvPitch(d,other){
 const p=d?.players||[],otherIds=new Set((other?.players||[]).map(x=>x.id)),name=d?.team||'No team loaded';
 return '<div class="rv-panel"><h3>'+esc(name)+'</h3><div class="rv-sub">GW '+rvNum(d?.pick_gw)+' · '+rvNum(d?.live_net)+' net points · '+esc(rvChipName(d?.chip))+'</div>'+
 (p.length?'<div class="rv-pitch">'+[1,2,3,4].map(t=>'<div class="rv-row">'+p.filter(x=>x.position<=11&&x.type===t).map(x=>rvPlayer(x,otherIds)).join('')+'</div>').join('')+'</div><div class="rv-bench">'+p.filter(x=>x.position>11).sort((a,b)=>a.position-b.position).map(x=>rvPlayer(x,otherIds,true)).join('')+'</div>':'<p class="rv-sub">Published squad unavailable.</p>')+'</div>'
}
function rvVs(a,b){
 if(!a||!b)return '';
 const card=d=>{const ch=Number(d.rank_change),m=(k,v)=>'<div><small>'+k+'</small><strong>'+v+'</strong></div>';
  return '<div class="rv-vs-card"><div class="rv-vs-head"><div><strong>'+esc(d.manager||'—')+'</strong><span>'+esc(d.team||'—')+'</span></div><b>RANK '+rvNum(d.official_rank)+'</b></div><div class="rv-vs-grid">'+m('TOTAL',rvNum(d.live_total))+m('CHANGE',Number.isFinite(ch)&&d.rank_change!==null?(ch>0?'▲ ':ch<0?'▼ ':'')+Math.abs(ch):'—')+m('LIVE GW',rvNum(d.live_net))+m('NEXT FT',rvNum(d.next_ft))+m('TEAM VALUE',rvMoney(d.value))+'</div></div>';};
 return '<section class="rv-vs">'+card(a)+'<i class="rv-vs-badge">VS</i>'+card(b)+'</section>';
}
function rvCompare(a,b){
 if(!a||!b||!a.pick_gw||a.pick_gw!==b.pick_gw||!a.players.length||!b.players.length)return '<div class="rv-panel rv-sub">Select a rival and load your own manager on Home. Comparison requires squads from the same published gameweek.</div>';
 const am=new Set(a.players.map(p=>p.id)),bm=new Set(b.players.map(p=>p.id)),common=a.players.filter(p=>bm.has(p.id)).length;
 const metric=(n,v,kind='')=>'<div class="rv-metric '+kind+'"><span class="rv-sub">'+n+'</span><strong>'+v+'</strong></div>';
 const gap=(x)=>x==null?'':x<0?'rv-kpi-loss':x>0?'rv-kpi-win':'';
 const gwGap=rvGap(a.live_net,b.live_net),seasonGap=rvGap(a.live_total,b.live_total);
 const different=(d,other)=>d.players.filter(p=>!other.has(p.id)).sort((x,y)=>(y.contribution??-Infinity)-(x.contribution??-Infinity)||x.position-y.position);
 const diffCell=(p,d)=>p?'<div class="rv-diff-item">'+rvIdentity(p,p.name)+'<span class="rv-diff-stat">'+rvMoney(p.price_tenths)+'</span><span class="rv-diff-stat">'+rvPercent(rvTrackedEO(p,d.pick_gw))+'</span><strong class="rv-diff-pts">'+rvNum(p.contribution)+'</strong></div>':'<div class="rv-diff-item rv-empty-slot">—</div>';
 const diffHead='<div class="rv-diff-table-head"><span>PLAYER</span><span>PRICE</span><span title="Effective ownership among tracked managers">TRACKED EO%</span><span>PTS</span></div>';
 const diffRows=[1,2,3,4].map(pos=>{
   const x=different(a,bm).filter(p=>p.type===pos),y=different(b,am).filter(p=>p.type===pos);
   if(!x.length&&!y.length)return '';
   return '<div class="rv-position-label">'+['','GOALKEEPERS','DEFENDERS','MIDFIELDERS','FORWARDS'][pos]+'</div>'+Array.from({length:Math.max(x.length,y.length)},(_,i)=>'<div class="rv-position-pair">'+diffCell(x[i],a)+diffCell(y[i],b)+'</div>').join('');
 }).join('');
 const unknownA=different(a,bm).filter(p=>![1,2,3,4].includes(p.type)),unknownB=different(b,am).filter(p=>![1,2,3,4].includes(p.type));
 const unknownRows=unknownA.length||unknownB.length?'<div class="rv-position-label">POSITION UNAVAILABLE</div>'+Array.from({length:Math.max(unknownA.length,unknownB.length)},(_,i)=>'<div class="rv-position-pair">'+diffCell(unknownA[i],a)+diffCell(unknownB[i],b)+'</div>').join(''):'';
 const differential='<div class="rv-position-pair"><h4>'+esc(a.manager||a.team)+'</h4><h4>'+esc(b.manager||b.team)+'</h4></div><div class="rv-position-pair">'+diffHead+diffHead+'</div>'+(diffRows+unknownRows||'<p class="rv-sub">No unique players.</p>');
 const line=(label,left,right)=>'<tr><th scope="row"><span class="rv-metric-label">'+label+'</span></th><td><span class="rv-metric-value">'+left+'</span></td><td><span class="rv-metric-value">'+right+'</span></td></tr>';
 const chip=(d,n)=>(d.chips||[]).filter(c=>c.name===n).map(c=>'<button type="button" class="rv-chip-gw" onclick="rvChipOpen('+Number(d.id)+','+Number(c.gw)+')">GW '+rvNum(c.gw)+'</button>').join(' ')||'NOT USED';
 return '<div class="rv-metrics rv-scoreboard">'+metric('GW NET GAP',rvDiff(gwGap),gap(gwGap))+metric('SEASON POINTS GAP',rvDiff(seasonGap),gap(seasonGap))+metric('SHARED SQUAD',common+'/15','rv-kpi-shared')+metric('YOUR DIFFERENTIALS',15-common,'rv-kpi-diff')+'</div><div class="rv-pitches">'+rvPitch(a,b)+rvPitch(b,a)+'</div><section class="rv-panel rv-comparison"><h3>HEAD-TO-HEAD INTELLIGENCE</h3><div class="rv-comparison-grid"><div><h4>CHIPS, TRANSFERS &amp; FINANCE</h4><table class="rv-fit-table rv-h2h"><thead><tr><th>METRIC</th><th>'+esc(a.manager||a.team)+'</th><th>'+esc(b.manager||b.team)+'</th></tr></thead><tbody>'+line('Bench Boost',chip(a,'bboost'),chip(b,'bboost'))+line('Free Hit',chip(a,'freehit'),chip(b,'freehit'))+line('Triple Captain',chip(a,'3xc'),chip(b,'3xc'))+line('Wildcard',chip(a,'wildcard'),chip(b,'wildcard'))+line('Free transfers*',rvNum(a.next_ft),rvNum(b.next_ft))+line('GW hit points',rvNum(a.hits),rvNum(b.hits))+line('Team value',rvMoney(a.value),rvMoney(b.value))+line('In the bank',rvMoney(a.bank),rvMoney(b.bank))+'</tbody></table></div><div><h4>BIGGEST DIFFERENTIALS</h4><div class="rv-diff-grid rv-position-grid">'+differential+'</div></div></div></section>'
}
function rvSeasonCompare(a,b){
 if(!a||!b)return '';
 const am=new Map((a.past||[]).map(x=>[x.season,x])),bm=new Map((b.past||[]).map(x=>[x.season,x]));
 const seasons=[...new Set([...am.keys(),...bm.keys()])].sort((x,y)=>String(y).localeCompare(String(x)));
 return '<section class="rv-panel"><h3>SEASON HISTORY COMPARISON</h3><table class="rv-fit-table rv-season-table rv-season-compare"><thead><tr><th rowspan="2">SEASON</th><th colspan="2">'+esc(a.manager||a.team)+'</th><th colspan="2">'+esc(b.manager||b.team)+'</th></tr><tr><th>RANK</th><th>PTS</th><th>RANK</th><th>PTS</th></tr></thead><tbody>'+(seasons.length?seasons.map(season=>{const x=am.get(season),y=bm.get(season);return '<tr><th scope="row">'+esc(season)+'</th><td>'+rvNum(x?.rank)+'</td><td>'+rvNum(x?.points)+'</td><td>'+rvNum(y?.rank)+'</td><td>'+rvNum(y?.points)+'</td></tr>'}).join(''):'<tr><td colspan="5">No published previous seasons.</td></tr>')+'</tbody></table></section>'
}
function rvHistory(d){
 if(!d)return '';
 const chips=d.chips||[],chipClass={bboost:'bb',freehit:'fh','3xc':'tc',wildcard:'wc',manager:'am'};
 const chipHtml=chips.map(c=>'<button type="button" onclick="rvChipOpen('+Number(d.id)+','+Number(c.gw)+')" class="rv-chip rv-chip-'+(chipClass[c.name]||'other')+'"><b>'+esc(rvChipName(c.name))+'</b><small>GW '+rvNum(c.gw)+'</small></button>').join('');
 return '<section class="rv-panel rv-history"><h3 class="rv-history-heading">'+esc(d.manager)+' · PUBLIC HISTORY</h3><div class="rv-metrics rv-wallet"><div class="rv-metric"><span class="rv-sub">LAST PUBLIC BANK</span><strong>'+rvMoney(d.bank)+'</strong></div><div class="rv-metric"><span class="rv-sub">NEXT GW FREE TRANSFERS*</span><strong>'+rvNum(d.next_ft)+'</strong></div><div class="rv-metric"><span class="rv-sub">SQUAD VALUE</span><strong>'+rvMoney(d.squad_value)+'</strong></div></div><h3 class="rv-subheading">CHIPS USED</h3><div class="rv-chips">'+(chipHtml||'<p class="rv-sub">No chips published.</p>')+'</div></section>'
}
function rvTransferGW(a,b){return RV.transferGW||Math.max(a?.gw||a?.pick_gw||0,b?.gw||b?.pick_gw||0)}
function rvTransferSelect(value){
 const gw=Number(value),a=RV.data.get(rvOwn()),b=RV.data.get(RV.selected),max=Math.max(a?.gw||a?.pick_gw||0,b?.gw||b?.pick_gw||0);
 if(!Number.isInteger(gw)||gw<1||gw>max)return toast('Choose a published gameweek from 1 to '+max);
 RV.transferGW=gw===max?null:gw;rvDraw();rvTransferLoad(true)
}
async function rvTransferLoad(force=false){
 const a=RV.data.get(rvOwn()),b=RV.data.get(RV.selected);if(!a||!b||!$('#rivals')?.classList.contains('active'))return;
 const gw=rvTransferGW(a,b),key=[a.id,b.id,gw].join(':');
 if(!gw||RV.transferBusy===key||(!force&&RV.transferResult?.key===key&&Date.now()-RV.transferResult.at<55000))return;
 const token=(RV.transferToken||0)+1;RV.transferToken=token;RV.transferBusy=key;rvDraw();
 const results=await Promise.all([a,b].map(async d=>{
  try{const x=await api('/api/rivals/'+d.id+'/transfers/'+gw,{timeout:45000,retries:0});if(+x.id!==+d.id||x.gw!==gw)throw Error('Gameweek mismatch');return x}
  catch(e){return {id:d.id,gw,error:e.message||'Transfers unavailable'}}
 }));
 if(token!==RV.transferToken)return;
 RV.transferResult={key,at:Date.now(),results};RV.transferBusy=null;rvDraw()
}
function rvTransferCompare(a,b){
 if(!a||!b)return '';
 const max=Math.max(a.gw||a.pick_gw||0,b.gw||b.pick_gw||0),gw=rvTransferGW(a,b),key=[a.id,b.id,gw].join(':'),data=RV.transferResult?.key===key?RV.transferResult.results:[];
 const names=['','GK','DEF','MID','FWD'];
 const player=p=>p?rvIdentity(p,p.name):'<span>—</span>';
 const points=p=>p?rvNum(p.points):'—';
 const card=(d,x)=>{
  let body='';
  if(!x)body='<p class="rv-sub">Loading published transfers…</p>';
  else if(x.error)body='<p class="rv-sub">Published transfers unavailable.</p>';
  else{
   const rows=x.rows||[];
   body='<div class="rv-transfer-summary"><b>'+rvNum(x.count)+' TRANSFERS</b><strong class="rv-hit">'+(x.hits==null?'—':x.hits===0?'0':rvDiff(-x.hits))+' PTS</strong></div>'+
    '<table class="rv-fit-table rv-gw-transfers"><thead><tr><th>OUT</th><th>PTS</th><th>IN</th><th>PTS</th></tr></thead><tbody>'+
    (rows.length?rows.map(r=>'<tr data-position="'+(r.type||0)+'"><td class="rv-out">'+player(r.out)+(r.type?'<small class="rv-pos-tag">'+names[r.type]+'</small>':'')+'</td><td class="rv-out rv-raw-points">'+points(r.out)+'</td><td class="rv-in">'+player(r.in)+'</td><td class="rv-in rv-raw-points">'+points(r.in)+'</td></tr>').join(''):'<tr><td colspan="4">'+(x.complete?'NO TRANSFERS':'TRANSFER RECORD UNAVAILABLE')+'</td></tr>')+'</tbody></table>'+
    '<div class="rv-transfer-total"><b>TRANSFER COST</b><strong class="rv-hit">'+(x.hits==null?'—':x.hits===0?'0':rvDiff(-x.hits))+'</strong><b>NET POINTS DIFFERENCE</b><strong class="'+(x.delta>0?'rv-positive':x.delta<0?'rv-negative':'')+'">'+rvDiff(x.delta)+'</strong></div>'+
    (x.chip?'<small class="rv-transfer-foot">'+esc(rvChipName(x.chip))+'</small>':'')+
    (!x.complete?'<small class="rv-transfer-foot">Published records incomplete.</small>':'')+
    (rows.some(r=>!r.matched)?'<small class="rv-transfer-foot">Position-grouped comparison.</small>':'')+
    (!x.final?'<small class="rv-transfer-foot">Provisional GW points.</small>':'');
  }
  return '<div class="rv-gw-card"><h4>'+esc(d.manager||d.team)+'</h4>'+body+'</div>'
 };
 return '<section class="rv-panel rv-transfer-comparison"><div class="rv-transfer-head"><h3>TRANSFER COMPARISON · GW '+rvNum(gw)+'</h3><label>GAMEWEEK <input type="number" min="1" max="'+max+'" list="rvGWs" value="'+gw+'" aria-label="Transfer gameweek" onchange="rvTransferSelect(this.value)"><datalist id="rvGWs">'+Array.from({length:max},(_,i)=>'<option value="'+(max-i)+'">GW '+(max-i)+'</option>').join('')+'</datalist></label><button class="btn" onclick="rvTransferSelect('+max+')">CURRENT GW</button></div><div class="rv-gw-grid">'+card(a,data[0])+card(b,data[1])+'</div><small class="rv-transfer-foot" title="Incoming raw GW points minus outgoing raw GW points minus transfer hits; excludes captaincy, bench and counterfactual lineup effects.">Raw player GW points − hits</small></section>'
}
async function rvMarketLoad(){
 if(RV.marketBusy||!$('#rivals')?.classList.contains('active')||Date.now()-(RV.marketAttempt||0)<60000)return;
 RV.marketBusy=true;RV.marketAttempt=Date.now();
 try{const d=await api('/api/rivals-market',{timeout:30000,retries:0});if(!Array.isArray(d.players)||!d.source_time)throw Error('Official market data unavailable');RV.market=d;RV.marketError=''}
 catch(e){RV.marketError=e.message||'Market unavailable'}finally{RV.marketBusy=false;rvDraw()}
}
function rvMarketPairs(d,market){
 if(!d?.players||d.players.length!==15||d.chip==='freehit'||!market?.players)return [];
 const pool=market.players,by=new Map(pool.map(p=>[p.id,p])),owned=new Set(d.players.map(p=>p.id)),counts=new Map();
 d.players.forEach(p=>counts.set(p.team_id,(counts.get(p.team_id)||0)+1));
 const outs=d.players.map(p=>({p,live:by.get(p.id)})).filter(x=>Number.isInteger(x.live?.transfers_out_event)&&x.live.transfers_out_event>0).sort((a,b)=>b.live.transfers_out_event-a.live.transfers_out_event);
 const used=new Set(),options=[];
 for(const x of outs){
  const candidates=pool.filter(p=>!owned.has(p.id)&&!used.has(p.id)&&p.element_type===x.p.type&&p.status==='a'&&Number.isInteger(p.transfers_in_event)&&p.transfers_in_event>0&&p.price_tenths!=null&&(counts.get(p.team_id)||0)-(p.team_id===x.p.team_id?1:0)<3).sort((a,b)=>b.transfers_in_event-a.transfers_in_event);
  const incoming=candidates.find(p=>d.bank==null||x.p.selling_price_tenths==null||p.price_tenths<=d.bank+x.p.selling_price_tenths);
  if(!incoming)continue;
  options.push({out:x.live,in:incoming,requiredSale:d.bank==null?null:Math.max(0,incoming.price_tenths-d.bank),conditional:d.bank==null||x.p.selling_price_tenths==null});
  used.add(incoming.id);if(options.length>=5)break;
 }
 return options;
}
function rvMarketSection(d){
 const m=RV.market,rows=rvMarketPairs(d,m);
 const count=(p,key)=>rvNum(p[key]);
 return '<section class="rv-panel rv-market"><h3>POSSIBLE RIVAL MOVES · '+esc(d.manager||d.team)+'</h3><p class="rv-sub">Official FPL event transfer-in/out counters · position-matched, club-limit checked, independent possibilities, not confirmed rival moves. '+(m?.source_time?'Source fetched '+new Date(m.source_time*1000).toLocaleTimeString():'Loading data…')+(RV.marketError?' · Refresh failed: '+esc(RV.marketError):'')+'</p>'+
 (rows.length?rows.map(x=>'<div class="rv-market-pair"><div><small>TRANSFER OUT</small>'+rvIdentity(x.out,x.out.name)+'<b class="rv-market-out">'+count(x.out,'transfers_out_event')+' OUT</b><span>'+rvMoney(x.out.price_tenths)+' · '+rvPercent(x.out.selected_by_percent)+' OWN</span></div><div><small>TRANSFER IN</small>'+rvIdentity(x.in,x.in.name)+'<b class="rv-market-in">'+count(x.in,'transfers_in_event')+' IN</b><span>'+rvMoney(x.in.price_tenths)+' · '+rvPercent(x.in.selected_by_percent)+' OWN</span></div><p>'+(['','GK','DEF','MID','FWD'][x.in.element_type]||'POSITION')+' · '+(x.conditional?(x.requiredSale==null?'Budget unavailable; verify affordability':'Actual sale price needed: '+rvMoney(x.requiredSale)):'Fits last public selling value and bank')+'</p></div>').join(''):'<p class="rv-sub">'+(RV.marketBusy?'Loading official transfer counters…':'No position-matched options with available public data.')+'</p>')+'</section>';
}
function rvAnalyzePlan(){showTab('manualplan')}
function rvRankChange(v){const n=Number(v);if(![10000,100000].includes(n))return;RV.rankLimit=n;RV.rankHistory='current';RV.rankResult=null;rvDraw();rvRankLoad(true)}
function rvThreatFilter(v){RV.threatFilter=v;rvDraw()}
async function rvRankLoad(force=false){
 const a=RV.data.get(rvOwn()),limit=RV.rankLimit||10000;
 if(!a?.pick_gw||!$('#rivals')?.classList.contains('active'))return;
 const key=[a.id,a.pick_gw,limit].join(':');
 if(RV.rankBusy||(!force&&RV.rankAttempt?.key===key&&Date.now()-RV.rankAttempt.at<600000))return;
 RV.rankAttempt={key,at:Date.now()};RV.rankBusy=key;
 const token=(RV.rankToken||0)+1;RV.rankToken=token;
 rvDraw();
 try{
   const d=await api('/api/rivals/'+a.id+'/rank-insights/'+limit,{timeout:240000,retries:0});
   if(d.gw!==a.pick_gw||d.limit!==limit||!Array.isArray(d.transfers)||!Array.isArray(d.threats))throw Error('Rank data mismatch');
   if(token===RV.rankToken){RV.rankResult={key,d};RV.rankError=''}
 }catch(e){if(token===RV.rankToken){RV.rankResult=null;RV.rankError=e.message||'Rank data unavailable'}}
 finally{if(token===RV.rankToken){RV.rankBusy=null;rvDraw();if((RV.rankLimit||10000)!==limit)rvRankLoad(true)}}
}
function rvRankPanels(a){
 const limit=RV.rankLimit||10000,key=[a?.id,a?.pick_gw,limit].join(':'),d=RV.rankResult?.key===key?RV.rankResult.d:null;
 const fmt=v=>v==null?'—':Number(v).toFixed(1),signed=v=>v==null?'—':(v>0?'+':'')+fmt(v),cls=v=>v>0?'rv-positive':v<0?'rv-negative':'';
 const wait=RV.rankBusy===key?'Collecting published manager samples…':RV.rankError?esc(RV.rankError):'Rank sample unavailable';
 const status=RV.threatFilter||'all',filters=[['all','ALL'],['played','PLAYED'],['playing','PLAYING'],['to play','TO PLAY'],["didn't play","DID NOT PLAY"]];
 const threats=(d?.threats||[]).filter(x=>status==='all'||x.status===status).slice(0,20);
 const selected=RV.rankHistory||'current',incoming=selected==='archive'?d?.archive?.incoming:d?.incoming_history?.[selected];
 const historyOptions=(d?Array.from({length:d.gw},(_,i)=>d.gw-i).map(g=>'<option value="'+g+'" '+(String(g)===selected?'selected':'')+'>GW '+g+' · IN</option>').join(''):'')+(d?.archive?'<option value="archive" '+(selected==='archive'?'selected':'')+'>ARCHIVE · TOP 100 · GW '+d.archive.gw+'</option>':'');
 const transferRows=selected==='current'?'<div class="rv-pop-head"><span>%</span><span>OUT</span><span>PTS</span><span>IN</span><span>PTS</span><span>Δ</span></div>'+
 (d?.transfers.length?d.transfers.map(x=>'<div class="rv-pop-row"><b class="rv-positive">'+fmt(x.percent)+'%</b>'+rvIdentity(x.out,x.out.name)+'<b>'+rvNum(x.out.points)+'</b>'+rvIdentity(x.in,x.in.name)+'<b>'+rvNum(x.in.points)+'</b><b class="'+cls(x.delta)+'">'+rvDiff(x.delta)+'</b></div>').join(''):'<p class="rv-sub">'+(d&&d.transfer_sample>=10?'No recorded transfers in sample.':d?'Insufficient transfer sample.':wait)+'</p>'):
 '<div class="rv-in-head"><span>PLAYER</span><span>MANAGERS</span><span>IN %</span></div>'+
 (incoming?.length?incoming.map(x=>'<div class="rv-in-row">'+rvIdentity(x.player,x.player.name)+'<b>'+rvNum(x.count)+'</b><b class="rv-positive">'+fmt(x.percent)+'%</b></div>').join(''):'<p class="rv-sub">No verified incoming records for this selection.</p>');
 const historyMeta=selected==='archive'&&d?.archive?'Original Top 100 · GW '+d.archive.gw+' · '+esc(d.archive.date)+' · n='+d.archive.sample:selected==='current'?'GW '+d?.gw+' · '+d?.transfer_sample+'/'+d?.target+' transfer records':'GW '+selected+' · retrospective current cohort · n='+rvNum(d?.history_sample);
 return '<section class="rv-panel rv-rank-insights"><div class="rv-rank-tools"><h3>RANK INTELLIGENCE</h3><label>RANK GROUP <select aria-label="Rank group" onchange="rvRankChange(this.value)"><option value="10000" '+(limit===10000?'selected':'')+'>TOP 10K</option><option value="100000" '+(limit===100000?'selected':'')+'>TOP 100K</option></select></label><button class="btn" onclick="rvAnalyzePlan()">ANALYZE MY NEXT MOVE</button></div><div class="rv-rank-grid"><div class="rv-rank-card"><h4>'+(selected==='archive'?'ORIGINAL TOP 100 TRANSFERS':'POPULAR TRANSFERS · TOP '+(limit/1000)+'K SAMPLE')+'</h4><label>GAMEWEEK <select aria-label="Rank transfer gameweek" onchange="RV.rankHistory=this.value;rvDraw()"><option value="current" '+(selected==='current'?'selected':'')+'>CURRENT GW · PAIRS</option>'+historyOptions+'</select></label><p class="rv-rank-meta">'+(d?historyMeta:wait)+'</p>'+transferRows+
 '</div><div class="rv-rank-card"><h4>MAIN THREATS TO YOUR RANK</h4><p class="rv-rank-meta">'+(d?'GW '+d.gw+' · RANK '+rvNum(d.anchor_rank)+' · '+rvNum(d.above_sample)+'/50 ABOVE · '+rvNum(d.below_sample)+'/50 BELOW · ELITE '+d.sample+'/'+d.target:wait)+'</p><div class="rv-rank-filters">'+filters.map(([v,n])=>'<button class="btn '+(status===v?'rv-filter-active':'')+'" onclick="rvThreatFilter('+esc(JSON.stringify(v))+')">'+n+'</button>').join('')+'</div>'+
 '<div class="rv-threat-head"><span>PLAYER</span><span>PRICE</span><span>CHANGE</span><span>NEAR EO</span><span>ELITE EO</span><span>LOSS</span></div>'+
 (threats.length?threats.map(x=>'<div class="rv-threat-row">'+rvIdentity(x.player,x.player.name)+'<b>'+rvMoney(x.price_tenths)+'</b><b class="'+cls(x.price_change_tenths)+'">'+(x.price_change_tenths==null?'—':signed(x.price_change_tenths/10))+'</b><b>'+fmt(x.near_eo)+(x.near_eo==null?'':'%')+'</b><b>'+fmt(x.elite_eo)+(x.elite_eo==null?'':'%')+'</b><div class="rv-loss-cell"><b class="'+cls(-x.lost)+'">'+fmt(x.lost)+'</b><small>ELITE '+fmt(x.elite_loss)+'</small><small>'+rvNum(x.player.points)+' PTS</small></div></div>').join(''):'<p class="rv-sub">'+(d?'No verified unowned threats for this filter.':wait)+'</p>')+
 '<small class="rv-rank-meta">LOSS = live player points × sample effective ownership; near-rank loss first, elite loss below. Price change is confirmed GW change (£m).</small></div></div></section>'
}
function rvPlayingButton(id,d,err){
 const p=d?.in_play,valid=!err&&Number.isInteger(p?.count)&&Number.isInteger(p?.denominator);
 if(!valid)return '<span class="rv-playing-unknown">—</span>';
 return '<button type="button" class="rv-playing-btn '+(p.count>0?'rv-playing-active':'')+'" onclick="rvOpenPlaying(\''+id+'\')" aria-label="View players in play for '+esc(d.manager||d.team)+'" title="Scoring players with minutes in an ongoing fixture">'+p.count+'/'+p.denominator+'</button>';
}
function rvOpenPlaying(id){
 const d=RV.data.get(String(id)),p=d?.in_play;
 if(!d||!p||!Number.isInteger(p.count)||RV.errors.has(String(id)))return;
 let dlg=$('#rvPlayingDialog');
 if(!dlg){dlg=document.createElement('dialog');dlg.id='rvPlayingDialog';dlg.className='rv-playing-dialog';dlg.setAttribute('aria-labelledby','rvPlayingTitle');document.body.appendChild(dlg)}
 const players=(d.players||[]).filter(x=>(p.player_ids||[]).includes(x.id));
 dlg.innerHTML='<div class="rv-playing-top"><h3 id="rvPlayingTitle">'+esc(d.manager||d.team)+' · GW '+rvNum(d.pick_gw)+' · IN PLAY '+p.count+'/'+p.denominator+'</h3><button class="rv-playing-close" type="button" aria-label="Close in play" onclick="this.closest(\'dialog\').close()">×</button></div>'+
 (players.length?'<div class="rv-playing-list">'+players.map(x=>'<div class="rv-playing-row">'+rvIdentity(x,x.name)+'<span>'+rvNum(x.minutes)+' MIN</span><strong>'+rvNum(x.points)+' PTS</strong></div>').join('')+'</div>':'<p>No scoring players in ongoing fixtures.</p>')+
 '<small>Uses FPL live minutes and ongoing fixture status; does not confirm a player is still physically on the pitch.'+(d.chip==='bboost'?' Bench Boost includes all 15 players.':'')+'</small>';
 if(!dlg.open)dlg.showModal();
}
function rvRankChangeCell(v,number=true){const valid=Number.isInteger(v),cl=v>0?'rv-rank-up':v<0?'rv-rank-down':'',arrow=v>0?'▲':v<0?'▼':'';return '<span class="'+cl+'">'+arrow+(number?' '+rvDiff(valid?v:null):'')+'</span>'}
function rvRankCell(d,err){
 const e=d?.rank_estimate;
 return '<strong>'+rvNum(d?.official_rank)+' '+rvRankChangeCell(d?.rank_change,false)+'</strong><small>GW: '+rvNum(d?.gw_rank)+'</small><small>'+(err||d&&!d.fresh?'CACHED · ':'')+'Published'+(d?.rank_gw?' GW '+d.rank_gw:'')+'</small>'+(e&&!err&&d.fresh?'<small title="Sample estimate, not exact global rank. '+rvNum(e.sample_n)+' managers">Est. '+rvNum(e.estimated_rank)+'</small>':'')
}
function rvChipsCell(id,d){
 const codes={bboost:'BB',freehit:'FH','3xc':'TC',wildcard:'WC',manager:'AM'};
 const chips=Array.isArray(d?.chips)?d.chips:[];
 const active=d?.chip;
 if(!chips.length&&!active)return '—';
 const seen=new Set();
 const list=[];
 if(active)list.push({name:active,gw:d.pick_gw,active:true});
 for(const c of chips){if(c?.name&&!seen.has(c.name+':'+c.gw)){seen.add(c.name+':'+c.gw);list.push({name:c.name,gw:c.gw,active:c.name===active&&Number(c.gw)===Number(d?.pick_gw)})}}
 return '<span class="rv-chip-list">'+list.slice(0,3).map(c=>'<button type="button" class="rv-chip-mini '+(c.active?'rv-chip-active':'')+'" onclick="event.stopPropagation();rvChipOpen('+Number(id)+','+Number(c.gw)+')" title="'+esc(rvChipName(c.name))+' · GW '+rvNum(c.gw)+'">'+esc(codes[c.name]||c.name.slice(0,2).toUpperCase())+'</button>').join('')+(list.length>3?'<span class="rv-chip-mini">+'+(list.length-3)+'</span>':'')+'</span>';
}
function rvCaptainCell(d){
 const cap=(d?.players||[]).find(p=>p.is_captain);
 if(!cap)return '—';
 const pts=cap.contribution!=null?' <b>'+rvNum(cap.contribution)+'</b>':'';
 return '<span class="rv-cap-cell" title="'+esc(cap.name)+(cap.contribution!=null?' · '+rvNum(cap.contribution)+' pts':'')+'">'+esc(cap.name)+pts+'</span>';
}
function rvDraw(){
 const root=$('#rivals');if(!root?.classList.contains('active'))return;
 const input=$('#rvId'),typed=input?.value||'',focused=input===document.activeElement;
 const own=rvOwn(),a=RV.data.get(own),b=RV.data.get(RV.selected);
 const records=[...(own?[own]:[]),...RV.ids].map(id=>({id,d:RV.data.get(id),err:RV.errors.get(id),own:id===own}));
 records.sort((x,y)=>(y.d?.live_total??-1)-(x.d?.live_total??-1));
 const nextMarkup=document.createElement('template');nextMarkup.innerHTML='<div class="rv-panel"><h2>TEAM RIVAL</h2><div class="rv-sub">Official FPL public data · '+RV.ids.length+'/10 rivals · '+(RV.busy?'Refreshing…':RV.updated?'Last refresh attempt '+new Date(RV.updated).toLocaleTimeString():'Ready')+'</div><div class="rv-controls"><input class="input" id="rvId" aria-label="Rival FPL manager ID" inputmode="numeric" placeholder="Enter FPL manager ID" onkeydown="if(event.key===\'Enter\')rvAdd()"><button class="btn" onclick="rvAdd()">ADD MANAGER</button><button class="btn" onclick="rvRefresh()" '+(RV.busy?'disabled':'')+'>REFRESH</button></div><div class="rv-watch"><table class="rv-watch-table"><thead><tr><th>MANAGER</th><th>GW</th><th>TOTAL</th><th>RANK Δ</th><th>CHIPS</th><th>CAPTAIN</th></tr></thead><tbody>'+records.map((r,i)=>{
 const d=r.d,flag=d?.flag&&/^[A-Z]{3}$/.test(d.flag)?'<img class="rv-flag" alt="'+esc(d.region||'')+'" src="https://fantasy.premierleague.com/img/flags/'+d.flag+'.svg" onerror="this.hidden=true">':'';
 const teamNote=d?.team?' · '+d.team:'';
 const gwTitle=d?'GW '+rvNum(d.pick_gw)+': '+rvNum(d.live_gross)+' − '+rvNum(d.hits)+' hits · Live Rank '+rvNum(d.official_rank):'';
 const inPlay=d?.in_play?.count>0?' <small title="In play" style="color:#34D399;font-size:10px">('+d.in_play.count+')</small>':'';
 return '<tr data-rv-manager="'+r.id+'" class="'+(RV.selected===r.id?'rv-row-selected':'')+'" onclick="if(!event.target.closest(\'a,button\'))'+(!r.own?'rvSelect(\''+r.id+'\')':'void 0')+'"><td class="rv-watch-identity" data-label="MANAGER"><span class="rv-watch-name"><span class="rv-watch-idx">'+(i+1)+'</span>'+flag+'<a target="_blank" rel="noopener noreferrer" href="https://fantasy.premierleague.com/entry/'+r.id+(Number.isInteger(d?.pick_gw)&&d.pick_gw>=1&&d.pick_gw<=38?'/event/'+d.pick_gw:'')+'" title="'+esc((d?.manager||'ID '+r.id)+teamNote)+'">'+esc(d?.manager||'ID '+r.id)+'</a></span>'+(r.own?'<span class="rv-you-tag">YOU</span>':'<span class="rv-inline-actions"><button type="button" class="btn rv-compare-btn '+(RV.selected===r.id?'rv-selected':'')+'" onclick="rvSelect(\''+r.id+'\')">'+(RV.selected===r.id?'ACTIVE':'VS')+'</button><button type="button" class="btn rv-remove-btn" aria-label="Remove manager '+r.id+'" onclick="rvRemove(\''+r.id+'\')">×</button></span>')+'</td><td class="rv-live-col" data-label="GW" title="'+esc(gwTitle)+'"><strong>'+rvNum(d?.live_net)+'</strong>'+inPlay+'</td><td data-label="TOTAL"><strong>'+rvNum(d?.live_total)+'</strong></td><td data-label="RANK Δ" title="Rank: '+esc(rvNum(d?.official_rank))+'">'+rvRankChangeCell(d?.rank_change)+'</td><td data-label="CHIPS">'+rvChipsCell(r.id,d)+'</td><td data-label="CAPTAIN">'+rvCaptainCell(d)+'</td></tr>'
 }).join('')+'</tbody></table></div>'+records.filter(r=>r.err).map(r=>'<p class="rv-error">'+esc(r.id+': '+r.err)+'</p>').join('')+'<p class="rv-sub">*Select any rival row to open head-to-head comparison, transfer tracking, and rank intelligence.</p></div>'+rvVs(a,b)+rvCompare(a,b)+rvTransferCompare(a,b)+rvHistory(b)+rvSeasonCompare(a,b)+(b?rvMarketSection(b):'')+rvRankPanels(a);
 // Preserve each unchanged watchlist cell across refreshes.
 const oldRows=new Map([...root.querySelectorAll('.rv-watch-table tbody tr')].map(tr=>[tr.dataset.rvManager,tr]));
 for(const tr of nextMarkup.content.querySelectorAll('.rv-watch-table tbody tr')){
   const old=oldRows.get(tr.dataset.rvManager);
   if(old&&old.cells.length===tr.cells.length){
     [...tr.cells].forEach((cell,i)=>{if(old.cells[i].innerHTML!==cell.innerHTML)old.cells[i].innerHTML=cell.innerHTML});
     old.className=tr.className;
     tr.replaceWith(old);
   }
 }
 root.replaceChildren(nextMarkup.content);
 const next=$('#rvId');if(next){next.value=typed;if(focused)next.focus()}
}
setInterval(()=>{if(document.visibilityState==='visible'&&$('#rivals')?.classList.contains('active'))rvRefresh()},60000);
'''
