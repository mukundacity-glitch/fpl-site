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
    if anchor:
        prior = next((r for r in rows if r["event"] == anchor.get("event", 0) - 1), {})
    else:
        anchor_gw = gw if entry.get("current_event") == gw else latest.get("event", 0)
        prior = next((r for r in rows if r["event"] == anchor_gw - 1), {})
    current = next((r for r in rows if r["event"]==gw),{})
    return {"official_rank":rank if valid(rank) else None,
            "rank_gw":anchor.get("event") or (gw if entry.get("current_event")==gw else latest.get("event")),
            "rank_change":rank_movement({"overall_rank":rank},prior),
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
                 mult=mult, points=pts, contribution=pts*mult if isinstance(pts, int) and isinstance(mult, int) else None,
                 price_tenths=pmap.get(pid, {}).get("now_cost"),
                 selected_by_percent=pmap.get(pid, {}).get("selected_by_percent"))
        players.append(p)
    eh = picks.get("entry_history") or {}
    pts, cost = eh.get("points"), eh.get("event_transfers_cost")
    return {"id": mid, "manager": " ".join(str(entry.get(k) or "").strip() for k in ("player_first_name","player_last_name")).strip(),
            "team": entry.get("name"), "pick_gw": gw, "chip": picks.get("active_chip"), "players": players,
            "bank": eh.get("bank"), "value": eh.get("value"),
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
    is_chip_overhaul = chip in ("wildcard", "freehit")
    complete = (len(moves) > 0) if is_chip_overhaul else (type(expected) is int and expected == len(moves))
    all_points = all(type(points.get(t.get(key))) is int for t in moves for key in ("element_out","element_in"))
    delta = None
    eff_hits = hits if type(hits) is int else 0
    if complete and all_points:
        delta = sum(points[t["element_in"]]-points[t["element_out"]] for t in moves) - eff_hits
    elif is_chip_overhaul and rows:
        in_sum = sum((r["in"].get("points") or 0) for r in rows if r.get("in"))
        out_sum = sum((r["out"].get("points") or 0) for r in rows if r.get("out"))
        delta = in_sum - out_sum - eff_hits
    return {"rows": rows, "count": len(moves) if (is_chip_overhaul and moves) else (expected if type(expected) is int else len(moves)),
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
    chip = picks.get("active_chip")
    eff_transfers = list(transfers) if isinstance(transfers, list) else []
    if chip in ("wildcard", "freehit") and gw > 1 and not any(t.get("event") == gw for t in eff_transfers):
        try:
            prev_picks = await vx.manager_picks(mid, gw - 1)
            prev_list = [pk.get("element") for pk in (prev_picks or {}).get("picks", []) if pk.get("element")]
            cur_list = [pk.get("element") for pk in picks.get("picks", []) if pk.get("element")]
            out_ids = [pid for pid in prev_list if pid not in set(cur_list)]
            in_ids = [pid for pid in cur_list if pid not in set(prev_list)]
            for o_pid, i_pid in zip(out_ids, in_ids):
                eff_transfers.append({"event": gw, "element_out": o_pid, "element_in": i_pid, "time": ""})
        except Exception:
            pass
    result = transfer_summary(eff_transfers,gw,pmap,tmap,points,eh.get("event_transfers"),eh.get("event_transfers_cost"),chip)
    return {**result,"id":mid,"gw":gw,"manager":" ".join(str(entry.get(k) or "").strip() for k in ("player_first_name","player_last_name")).strip(),
            "final":bool(event.get("finished") and event.get("data_checked")), "source_time":vx.CACHE_META.get(f"event/{gw}/live/")}


# Adapted from MY-FPL-DATA/dashboard.py elite_reports: public standings,
# published picks and real transfer records. Sample across rank bands, not just rank 1.
_COHORT_CACHE = {}
SAMPLE_TARGET = 100
MIN_SAMPLE = 10


SUPPORTED_COHORT_LIMITS = (100, 1000, 10000, 50000, 100000)


def cohort_pages(limit):
    if limit not in SUPPORTED_COHORT_LIMITS:
        raise ValueError("Unsupported rank cohort")
    if limit == 100:
        return [1, 2]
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
    if not valid_id(mid) or limit not in SUPPORTED_COHORT_LIMITS:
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
    """Count effective scoring players in ongoing fixtures and yet-to-start slots."""
    denominator = 15 if chip == "bboost" else 11
    if not available or len(players) != 15 or any(
        type(p.get("mult")) is not int or type(p.get("playing_now")) is not bool
        for p in players
    ):
        return {
            "count": None, "denominator": denominator, "player_ids": [],
            "to_start_count": None, "to_start_ids": [],
            "started_count": None, "started_ids": [], "dnp_count": None,
        }
    ids = [p["id"] for p in players if p["mult"] > 0 and p["playing_now"]]
    to_start_ids = [p["id"] for p in players if p["mult"] > 0 and p.get("live_status") == "pending"]
    started_ids = [p["id"] for p in players if p["mult"] > 0 and p.get("live_status") == "played"]
    dnp_count = sum(1 for p in players if p["mult"] > 0 and p.get("live_status") == "dnp")
    return {
        "count": len(ids), "denominator": denominator, "player_ids": ids,
        "to_start_count": len(to_start_ids), "to_start_ids": to_start_ids,
        "started_count": len(started_ids), "started_ids": started_ids,
        "dnp_count": dnp_count,
    }


async def manager_snapshot(mid):
    if not valid_id(mid):
        raise ValueError("Invalid FPL manager ID")
    mid = int(mid)
    boot = await vx.bootstrap()
    gw = vx.live_target_gw(boot)
    async def _try_picks(g):
        if not g:
            return None
        try:
            p = await vx.manager_picks(mid, g)
            return p if isinstance(p, dict) and len(p.get("picks", [])) == 15 else None
        except Exception:
            return None
    entry, hist, transfers, gw_picks = await asyncio.gather(
        vx.manager_entry(mid), vx.manager_history(mid), vx.manager_transfers(mid), _try_picks(gw))
    if not isinstance(entry, dict) or entry.get("id") != mid:
        raise ValueError("Manager unavailable")
    rows = sorted((r for r in hist.get("current", []) if isinstance(r.get("event"), int)), key=lambda r: r["event"])
    picks = None
    live = None
    pick_gw = None
    # Only compare a published GW; never relabel a prior squad as current.
    if gw:
        if gw_picks is not None:
            picks, pick_gw = gw_picks, gw
        elif gw > 1:
            prev_picks = await _try_picks(gw - 1)
            if prev_picks is not None:
                picks, pick_gw = prev_picks, gw - 1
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
            "armband": bool(score.get("armband")),
            "mult": score.get("mult"), "sample_eo": (score.get("eo") or {}).get("eo"), "points": score.get("points"),
            "contribution": score.get("contribution"), "sub": score.get("sub"),
            "playing_now": score.get("playing_now"), "minutes": score.get("minutes"),
            "live_status": score.get("status"),
            "fixtures": score.get("fixtures") or [],
            "bonus": score.get("bonus"), "bonus_provisional": score.get("bonus_provisional"),
            "bps": score.get("bps"), "tokens": score.get("tokens") or [],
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
    tr_formatted = [{"gw": r["event"], "time": r.get("time"),
           "in": pmap.get(r.get("element_in"), {}).get("web_name") or "Unavailable",
           "out": pmap.get(r.get("element_out"), {}).get("web_name") or "Unavailable",
           "in_id": r.get("element_in"), "out_id": r.get("element_out"),
           "in_player": player_visual(r.get("element_in"), pmap, tmap),
           "out_player": player_visual(r.get("element_out"), pmap, tmap)} for r in tr]
    gw_tr = [x for x in tr_formatted if x["gw"] == pick_gw]
    tr_out = gw_tr + [x for x in tr_formatted if x["gw"] != pick_gw][:max(0, 40 - len(gw_tr))]
    max_chip_gw = max(gw or 0, pick_gw or 0)
    chips = [{"name": r.get("name"), "gw": r.get("event")} for r in hist.get("chips", [])
             if max_chip_gw and isinstance(r.get("event"), int) and r["event"] <= max_chip_gw]
    chip_states = chip_states_summary(boot, hist, picks, gw, pick_gw)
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
    event_avg = {e.get("id"): e.get("average_entry_score") for e in boot.get("events", []) if isinstance(e.get("id"), int)}
    chip_by_gw = {c["gw"]: c["name"] for c in chips if isinstance(c.get("gw"), int)}
    if pick_gw and (picks or {}).get("active_chip"):
        chip_by_gw[pick_gw] = picks["active_chip"]
    history_current = []
    for r in hrows:
        g = r.get("event")
        pts, cost = r.get("points"), r.get("event_transfers_cost")
        net_g = pts - cost if type(pts) is int and type(cost) is int else pts
        history_current.append({
            "gw": g, "points": pts, "cost": cost, "net": net_g,
            "total_points": r.get("total_points"),
            "overall_rank": r.get("overall_rank"),
            "gw_rank": r.get("rank"),
            "transfers": r.get("event_transfers"),
            "value": r.get("value"), "bank": r.get("bank"),
            "avg": event_avg.get(g) if type(event_avg.get(g)) is int and event_avg.get(g) > 0 else None,
            "chip": chip_by_gw.get(g),
        })
    if pick_gw and not any(x["gw"] == pick_gw for x in history_current) and calculated is not None:
        history_current.append({
            "gw": pick_gw, "points": gross, "cost": hits, "net": net,
            "total_points": total, "overall_rank": rank.get("official_rank"),
            "gw_rank": rank.get("gw_rank"), "transfers": eh.get("event_transfers"),
            "value": finance.get("value"), "bank": finance.get("bank"),
            "avg": event_avg.get(pick_gw) if type(event_avg.get(pick_gw)) is int and event_avg.get(pick_gw) > 0 else None,
            "chip": chip_by_gw.get(pick_gw),
        })
    past_list = [r for r in hist.get("past", []) if isinstance(r.get("rank"), int) and r["rank"] > 0]
    sorted_ranks = sorted(r["rank"] for r in past_list)
    best_past = min(past_list, key=lambda r: r["rank"], default=None)
    median_rank = sorted_ranks[len(sorted_ranks) // 2] if sorted_ranks else None
    total_players = boot.get("total_players") if isinstance(boot.get("total_players"), int) and boot.get("total_players") > 0 else None
    off_rank = rank.get("official_rank")
    career = {
        "seasons": len(past_list),
        "best_rank": best_past["rank"] if best_past else None,
        "best_season": best_past.get("season_name") if best_past else None,
        "median_rank": median_rank,
        "median_top_pct": round(100 * median_rank / total_players, 1) if median_rank and total_players else None,
        "top_100k": sum(1 for x in sorted_ranks if x <= 100_000),
        "top_500k": sum(1 for x in sorted_ranks if x <= 500_000),
        "top_1m": sum(1 for x in sorted_ranks if x <= 1_000_000),
        "total_players": total_players,
        "top_pct": round(100 * off_rank / total_players, 2) if off_rank and total_players else None,
    }
    return {
        "id": mid, "manager": " ".join(str(entry.get(k) or "").strip() for k in ("player_first_name", "player_last_name")).strip(),
        "team": entry.get("name"), "region": entry.get("player_region_name"), "region_short": region,
        "flag": flag if re.fullmatch(r"[A-Z]{3}", flag) else None,
        "gw": gw, "pick_gw": pick_gw, "next_gw": vx.next_planning_gw(boot), "started_event": first,
        "players": players, "chip": (picks or {}).get("active_chip"), "in_play": in_play,
        **finance, **rank, **season_summary(hist), "hits": hits,
        "next_ft": ft, "ft_gw":pick_gw+1 if ft is not None else None,
        "official_total": entry.get("summary_overall_points"), "rank_estimate":estimate,
        "live_gross":gross,"live_net":net,"live_total":total,
        "final":finalized,"total_published":not finalized and calculated is None,"transfers": tr_out, "chips": chips, "chip_states": chip_states,
        "history_current": history_current, "career": career,
        "past": [{"season": r.get("season_name"), "rank": r.get("rank"), "points": r.get("total_points")}
                 for r in hist.get("past", [])],
        "fresh": fresh, "oldest_source": min(stamps) if stamps and all(stamps) else None,
        "live_age": time.time() - live_stamp if live_stamp else None,
    }


_CHIP_CODE_BY_NAME = {
    "wildcard": "WC",
    "bboost": "BB",
    "freehit": "FH",
    "3xc": "TC",
}


def chip_states_summary(boot, hist, picks, gw, pick_gw):
    """Derive exact per-chip played/available state for this manager ID from official FPL chip windows."""
    ref_gw = gw or pick_gw or 1
    max_gw = max(gw or 0, pick_gw or 0, ref_gw)
    played_events = {"WC": [], "BB": [], "FH": [], "TC": []}
    for r in (hist or {}).get("chips", []):
        code = _CHIP_CODE_BY_NAME.get(str(r.get("name") or "").lower())
        ev = r.get("event")
        if code and isinstance(ev, int) and 1 <= ev <= max_gw:
            played_events[code].append(ev)
    active_code = _CHIP_CODE_BY_NAME.get(str((picks or {}).get("active_chip") or "").lower())
    if active_code and isinstance(pick_gw, int) and 1 <= pick_gw <= max_gw:
        if pick_gw not in played_events[active_code]:
            played_events[active_code].append(pick_gw)

    windows_by_code = {"WC": [], "BB": [], "FH": [], "TC": []}
    for c in (boot or {}).get("chips") or []:
        code = _CHIP_CODE_BY_NAME.get(str(c.get("name") or "").lower())
        s_ev, e_ev = c.get("start_event"), c.get("stop_event")
        if code and isinstance(s_ev, int) and isinstance(e_ev, int):
            windows_by_code[code].append((s_ev, e_ev))
    for code in windows_by_code:
        windows_by_code[code].sort()

    out = []
    for code in ("WC", "BB", "FH", "TC"):
        wins = windows_by_code[code]
        evs = sorted(played_events[code])
        if wins:
            active_win = next((w for w in wins if w[0] <= ref_gw <= w[1]), None)
            if active_win is not None:
                s_ev, e_ev = active_win
                used_gw = next((g for g in reversed(evs) if s_ev <= g <= e_ev), None)
                if used_gw is not None:
                    out.append({"code": code, "played": True, "available": False, "state": "used", "used_gw": used_gw, "target_gw": used_gw, "window": [s_ev, e_ev]})
                else:
                    out.append({"code": code, "played": False, "available": True, "state": "available", "used_gw": None, "target_gw": pick_gw or ref_gw, "window": [s_ev, e_ev]})
            else:
                past_wins = [w for w in wins if w[1] < ref_gw]
                used_gw = next((g for g in reversed(evs) if any(w[0] <= g <= w[1] for w in past_wins)), None)
                if used_gw is not None:
                    out.append({"code": code, "played": True, "available": False, "state": "used", "used_gw": used_gw, "target_gw": used_gw, "window": None})
                else:
                    next_win = next((w for w in wins if w[0] > ref_gw), None)
                    out.append({"code": code, "played": False, "available": False, "state": "locked" if next_win else "expired", "used_gw": None, "target_gw": pick_gw or ref_gw, "window": list(next_win) if next_win else None})
        else:
            used_gw = next((g for g in reversed(evs) if (g <= 19) == (ref_gw <= 19)), None)
            if used_gw is not None:
                out.append({"code": code, "played": True, "available": False, "state": "used", "used_gw": used_gw, "target_gw": used_gw, "window": None})
            else:
                out.append({"code": code, "played": False, "available": True, "state": "available", "used_gw": None, "target_gw": pick_gw or ref_gw, "window": None})
    return out


_LADDER_CACHE = {}
_SEASON_INSIGHTS_CACHE = {}
_TEMPLATE_TEAM_CACHE = {}
RANK_LADDER_TIERS = (
    ("No. 1", 1),
    ("Top 100", 100),
    ("Top 1k", 1000),
    ("Top 10k", 10000),
    ("Top 50k", 50000),
    ("Top 100k", 100000),
    ("Top 500k", 500000),
    ("Top 1M", 1000000),
    ("Top 2M", 2000000),
    ("Top 5M", 5000000),
)


async def rank_ladder_snapshot(force=False):
    """Official FPL overall standings cutoffs for the Rank Ladder table."""
    cached = _LADDER_CACHE.get("data")
    has_entries = bool(cached and cached.get("tiers") and any(t.get("entry") for t in cached["tiers"]))
    if not force and cached and has_entries and time.time() - cached.get("updated_at", 0) < 300:
        return cached
    boot = await vx.bootstrap()
    gw = vx.live_target_gw(boot)
    total_players = boot.get("total_players")
    sem = asyncio.Semaphore(5)

    async def fetch_tier(label, pos):
        page = (pos - 1) // 50 + 1
        idx = (pos - 1) % 50
        rows = await standings_page(page, sem)
        if not rows or idx >= len(rows):
            return {"label": label, "rank": pos, "entry": None, "manager": None, "team": None, "points": None, "gw_points": None}
        row = rows[idx]
        pts = row.get("total")
        if pos == 1:
            gw_pts = row.get("event_total")
        else:
            ev_totals = sorted(r["event_total"] for r in rows if type(r.get("event_total")) is int)
            gw_pts = ev_totals[len(ev_totals) // 2] if ev_totals else row.get("event_total")
        entry_id = row.get("entry")
        return {
            "label": label,
            "rank": pos,
            "entry": int(entry_id) if valid_id(entry_id) else None,
            "manager": row.get("player_name") or None,
            "team": row.get("entry_name") or None,
            "points": pts if type(pts) is int else None,
            "gw_points": gw_pts if type(gw_pts) is int else None,
        }

    tiers = await asyncio.gather(*(fetch_tier(label, pos) for label, pos in RANK_LADDER_TIERS))
    out = {
        "gw": gw,
        "total_players": total_players,
        "updated_at": time.time(),
        "tiers": tiers,
    }
    if any(t["points"] is not None for t in tiers):
        _LADDER_CACHE["data"] = out
    return out


_TEMPLATE_LABELS = {
    100: "Top 100",
    1000: "Top 1k",
    10000: "Top 10k",
    50000: "Top 50k",
    100000: "Top 100k",
}


async def template_team_snapshot(limit, force=False):
    """Build a legal 15-player Template XI & recent moves from an official FPL rank band."""
    if limit not in SUPPORTED_COHORT_LIMITS:
        raise ValueError("Unsupported rank cohort")
    boot = await vx.bootstrap()
    gw = vx.live_target_gw(boot)
    if not gw:
        raise ValueError("No published gameweek")
    cache_key = (gw, limit)
    cached = _TEMPLATE_TEAM_CACHE.get(cache_key)
    if not force and cached and time.time() - cached.get("updated_at", 0) < 600:
        return cached

    pmap, tmap = vx.maps(boot)
    sem = asyncio.Semaphore(10)
    pages = cohort_pages(limit)
    batches = await asyncio.gather(*(standings_page(n, sem) for n in pages))

    sample_entries = []
    seen_ids = set()
    sample_indices = (0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44) if limit == 100 else (4, 24, 42)
    for rows in batches:
        for idx in sample_indices:
            if idx >= len(rows):
                continue
            r = rows[idx]
            eid = r.get("entry")
            rk = r.get("rank", 0)
            if valid_id(eid) and 1 <= rk <= limit and int(eid) not in seen_ids:
                eid_i = int(eid)
                seen_ids.add(eid_i)
                sample_entries.append({
                    "entry": eid_i,
                    "event_total": r.get("event_total"),
                    "total": r.get("total"),
                })
    if not sample_entries:
        raise ValueError("Standings sample unavailable")

    async def load_member(meta):
        eid = meta["entry"]
        async with sem:
            try:
                picks_res, tr_res = await asyncio.gather(
                    vx.manager_picks(eid, gw),
                    vx.manager_transfers(eid),
                    return_exceptions=True,
                )
                if isinstance(picks_res, Exception) or not isinstance(picks_res, dict):
                    return None
                picks = picks_res.get("picks") or []
                if len(picks) != 15 or any(pk.get("element") not in pmap for pk in picks):
                    return None
                moves = []
                if isinstance(tr_res, list):
                    moves = [
                        t for t in tr_res
                        if t.get("event") == gw and t.get("element_out") in pmap and t.get("element_in") in pmap
                    ]
                return {"meta": meta, "picks": picks, "chip": picks_res.get("active_chip"), "moves": moves}
            except Exception:
                return None

    tasks = [asyncio.create_task(load_member(m)) for m in sample_entries]
    done, pending = await asyncio.wait(tasks, timeout=35)
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)
    members = [t.result() for t in done if not t.cancelled() and t.result() is not None]
    if len(members) < 5:
        raise ValueError("Insufficient cohort picks available")

    try:
        live, fx = await vx._live_inputs(gw)
        scores = vx.live_player_scores(live, fx) if live.get("elements") and fx else {}
    except Exception:
        scores = {}

    own_counts = Counter()
    start_counts = Counter()
    eo_counts = Counter()
    cap_counts = Counter()
    vice_counts = Counter()
    pair_counts = Counter()
    in_counts = Counter()
    out_counts = Counter()

    for m in members:
        for pk in m["picks"]:
            pid = pk["element"]
            own_counts[pid] += 1
            if pk.get("position", 99) <= 11:
                start_counts[pid] += 1
            mult = pk.get("multiplier") or (1 if pk.get("position", 99) <= 11 else 0)
            eo_counts[pid] += mult
            if pk.get("is_captain"):
                cap_counts[pid] += 1
            if pk.get("is_vice_captain"):
                vice_counts[pid] += 1
        seen_pairs = {(t["element_out"], t["element_in"]) for t in m["moves"]}
        pair_counts.update(seen_pairs)
        in_counts.update({t["element_in"] for t in m["moves"]})
        out_counts.update({t["element_out"] for t in m["moves"]})

    n_mem = len(members)
    quotas = {1: 2, 2: 5, 3: 5, 4: 3}
    ranked_pids = sorted(
        own_counts.keys(),
        key=lambda pid: (-own_counts[pid], -start_counts[pid], -eo_counts[pid], -(pmap[pid].get("total_points") or 0), pid),
    )

    selected = []
    pos_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    club_counts = Counter()
    selected_set = set()
    for pid in ranked_pids:
        et = pmap[pid].get("element_type")
        tid = pmap[pid].get("team")
        if et not in quotas or pos_counts[et] >= quotas[et] or club_counts[tid] >= 3:
            continue
        selected.append(pid)
        selected_set.add(pid)
        pos_counts[et] += 1
        club_counts[tid] += 1
        if len(selected) == 15:
            break

    if len(selected) < 15:
        fallback_pids = sorted(
            pmap.keys(),
            key=lambda pid: (-own_counts[pid], -(pmap[pid].get("selected_by_percent") and float(pmap[pid]["selected_by_percent"]) or 0), pid),
        )
        for pid in fallback_pids:
            if pid in selected_set:
                continue
            et = pmap[pid].get("element_type")
            tid = pmap[pid].get("team")
            if et not in quotas or pos_counts[et] >= quotas[et] or club_counts[tid] >= 3:
                continue
            selected.append(pid)
            selected_set.add(pid)
            pos_counts[et] += 1
            club_counts[tid] += 1
            if len(selected) == 15:
                break

    # Build optimal legal Starting XI (1 GK, >=3 DEF, >=2 MID, >=1 FWD) ordered by cohort starts + EO
    def start_rank(pid):
        return (start_counts[pid], eo_counts[pid], own_counts[pid], (scores.get(pid, {}).get("points") or 0), -pid)

    by_pos = {et: sorted([pid for pid in selected if pmap[pid].get("element_type") == et], key=start_rank, reverse=True) for et in (1, 2, 3, 4)}
    starters = [by_pos[1][0]] + by_pos[2][:3] + by_pos[3][:2] + by_pos[4][:1]
    starter_set = set(starters)
    outfield_rem = sorted([pid for pid in selected if pmap[pid].get("element_type") != 1 and pid not in starter_set], key=start_rank, reverse=True)
    for pid in outfield_rem[:4]:
        starters.append(pid)
        starter_set.add(pid)
    starters_ordered = (
        [pid for pid in by_pos[1] if pid in starter_set]
        + [pid for pid in by_pos[2] if pid in starter_set]
        + [pid for pid in by_pos[3] if pid in starter_set]
        + [pid for pid in by_pos[4] if pid in starter_set]
    )
    bench_gk = [pid for pid in by_pos[1] if pid not in starter_set]
    bench_out = sorted([pid for pid in selected if pmap[pid].get("element_type") != 1 and pid not in starter_set], key=start_rank, reverse=True)
    bench_ordered = bench_gk + bench_out
    ordered_15 = starters_ordered + bench_ordered

    cap_candidates = sorted(starters_ordered, key=lambda pid: (cap_counts[pid], eo_counts[pid], start_counts[pid]), reverse=True)
    cap_id = cap_candidates[0] if cap_candidates else None
    vice_id = cap_candidates[1] if len(cap_candidates) > 1 else None

    players = []
    tpl_xi_pts = 0
    for idx, pid in enumerate(ordered_15, start=1):
        p = player_visual(pid, pmap, tmap) or {"id": pid, "name": "Unavailable"}
        raw = pmap[pid]
        pts = scores.get(pid, {}).get("points")
        is_cap = pid == cap_id
        is_vice = pid == vice_id
        is_starter = idx <= 11
        mult = (2 if is_cap else 1) if is_starter else 0
        contrib = pts * mult if isinstance(pts, int) else None
        if isinstance(contrib, int) and is_starter:
            tpl_xi_pts += contrib
        p.update(
            type=raw.get("element_type"),
            position=idx,
            is_captain=is_cap,
            is_vice=is_vice,
            mult=mult,
            points=pts,
            contribution=contrib,
            price_tenths=raw.get("now_cost"),
            selected_by_percent=raw.get("selected_by_percent"),
            template_own_pct=round(100 * own_counts[pid] / n_mem, 1),
            template_start_pct=round(100 * start_counts[pid] / n_mem, 1),
            template_eo_pct=round(100 * eo_counts[pid] / n_mem, 1),
            template_cap_pct=round(100 * cap_counts[pid] / n_mem, 1),
        )
        players.append(p)

    gw_scores = [m["meta"]["event_total"] for m in members if isinstance(m["meta"].get("event_total"), int)]
    tot_scores = [m["meta"]["total"] for m in members if isinstance(m["meta"].get("total"), int)]
    cap_scores = []
    if scores:
        for m in members:
            picks_m = m["picks"]
            cap_pk = next((pk for pk in picks_m if pk.get("is_captain") and (pk.get("multiplier") or 0) >= 2), None)
            if not cap_pk:
                cap_pk = next((pk for pk in picks_m if pk.get("is_vice_captain") and (pk.get("multiplier") or 0) >= 2), None)
            if not cap_pk:
                cap_pk = next((pk for pk in picks_m if pk.get("is_captain")), None)
            if cap_pk:
                c_pts = scores.get(cap_pk["element"], {}).get("points")
                if isinstance(c_pts, int):
                    mult = cap_pk.get("multiplier") if cap_pk.get("multiplier") in (2, 3) else (3 if m.get("chip") == "3xc" else 2)
                    cap_scores.append(c_pts * mult)
    top_transfers = []
    for (out_id, in_id), cnt in sorted(pair_counts.items(), key=lambda x: (-x[1], x[0]))[:10]:
        o_vis = player_visual(out_id, pmap, tmap) or {"id": out_id, "name": "Unknown"}
        i_vis = player_visual(in_id, pmap, tmap) or {"id": in_id, "name": "Unknown"}
        o_pts = scores.get(out_id, {}).get("points")
        i_pts = scores.get(in_id, {}).get("points")
        top_transfers.append({
            "gw": gw,
            "out": o_vis["name"],
            "in": i_vis["name"],
            "out_id": out_id,
            "in_id": in_id,
            "out_player": o_vis,
            "in_player": i_vis,
            "count": cnt,
            "percent": round(100 * cnt / n_mem, 1),
            "delta": (i_pts - o_pts) if isinstance(i_pts, int) and isinstance(o_pts, int) else None,
        })

    out = {
        "limit": limit,
        "label": _TEMPLATE_LABELS.get(limit, f"Top {limit}"),
        "gw": gw,
        "pick_gw": gw,
        "sample": n_mem,
        "updated_at": time.time(),
        "avg_gw_points": round(sum(gw_scores) / len(gw_scores), 1) if gw_scores else None,
        "avg_total_points": round(sum(tot_scores) / len(tot_scores)) if tot_scores else None,
        "avg_captain_points": round(sum(cap_scores) / len(cap_scores), 1) if cap_scores else None,
        "template_xi_points": tpl_xi_pts if scores else None,
        "players": players,
        "top_transfers": top_transfers,
        "top_in": [{"player": player_visual(pid, pmap, tmap), "count": cnt, "percent": round(100 * cnt / n_mem, 1)} for pid, cnt in in_counts.most_common(6) if pid in pmap],
        "top_out": [{"player": player_visual(pid, pmap, tmap), "count": cnt, "percent": round(100 * cnt / n_mem, 1)} for pid, cnt in out_counts.most_common(6) if pid in pmap],
    }
    _TEMPLATE_TEAM_CACHE[cache_key] = out
    return out


async def season_insights_snapshot(mid):
    """Season-long Captaincy and Transfer Success aggregates from published GW picks."""
    if not valid_id(mid):
        raise ValueError("Invalid FPL manager ID")
    mid = int(mid)
    boot = await vx.bootstrap()
    gw = vx.live_target_gw(boot)
    if not gw:
        raise ValueError("No published gameweek")
    cache_key = (mid, gw)
    cached = _SEASON_INSIGHTS_CACHE.get(cache_key)
    if cached and time.time() - cached.get("updated_at", 0) < 600:
        return cached
    entry, hist, transfers = await asyncio.gather(
        vx.manager_entry(mid), vx.manager_history(mid), vx.manager_transfers(mid)
    )
    if not isinstance(entry, dict) or entry.get("id") != mid:
        raise ValueError("Manager unavailable")
    first = entry.get("started_event") or 1
    gws = [g for g in range(first, gw + 1) if 1 <= g <= 38]
    sem = asyncio.Semaphore(8)

    async def load_gw(g):
        async with sem:
            try:
                p_res, l_res = await asyncio.gather(vx.manager_picks(mid, g), vx.live_event(g))
                return g, p_res, l_res
            except Exception:
                return g, None, None

    loaded = await asyncio.gather(*(load_gw(g) for g in gws))
    pmap, _ = vx.maps(boot)
    cap_pts = 0
    missed_pts = 0
    best_picks = 0
    gw_count = 0
    live_pts_by_gw = {}
    for g, picks, live in loaded:
        if not isinstance(picks, dict) or len(picks.get("picks", [])) != 15 or not isinstance(live, dict):
            continue
        pts_map = {el["id"]: (el.get("stats") or {}).get("total_points", 0) for el in live.get("elements", [])}
        live_pts_by_gw[g] = pts_map
        gw_count += 1
        starters = [pk for pk in picks["picks"] if pk.get("position", 99) <= 11]
        cap = next((pk for pk in picks["picks"] if pk.get("is_captain")), None)
        vice = next((pk for pk in picks["picks"] if pk.get("is_vice_captain")), None)
        if not cap:
            continue
        cap_id = cap["element"]
        cap_mult = cap.get("multiplier") or 2
        if cap_mult == 0 and vice and (vice.get("multiplier") or 0) > 0:
            cap_id = vice["element"]
            cap_mult = vice.get("multiplier") or 2
        chosen_raw = int(pts_map.get(cap_id, 0) or 0)
        eff_mult = cap_mult if cap_mult >= 2 else 2
        cap_contrib = chosen_raw * eff_mult
        cap_pts += cap_contrib
        best_raw = max((int(pts_map.get(pk["element"], 0) or 0) for pk in starters), default=chosen_raw)
        if chosen_raw >= best_raw:
            best_picks += 1
        else:
            missed_pts += (best_raw - chosen_raw) * eff_mult

    rows_by_gw = {r.get("event"): r for r in hist.get("current", []) if isinstance(r.get("event"), int)}
    total_transfers = sum(int(r.get("event_transfers") or 0) for r in rows_by_gw.values() if r["event"] <= gw)
    total_hits = sum(int(r.get("event_transfers_cost") or 0) for r in rows_by_gw.values() if r["event"] <= gw)
    extra_transfers = total_hits // 4
    moves_by_gw = {}
    for t in (transfers if isinstance(transfers, list) else []):
        ev = t.get("event")
        if isinstance(ev, int) and first <= ev <= gw:
            moves_by_gw.setdefault(ev, []).append(t)
    net_transfer_pts = 0
    paid_off = 0
    transfer_weeks = 0
    for g, moves in moves_by_gw.items():
        pts_map = live_pts_by_gw.get(g)
        if not pts_map:
            continue
        hit_g = int((rows_by_gw.get(g) or {}).get("event_transfers_cost") or 0)
        delta_g = sum(int(pts_map.get(m.get("element_in"), 0) or 0) - int(pts_map.get(m.get("element_out"), 0) or 0) for m in moves) - hit_g
        net_transfer_pts += delta_g
        transfer_weeks += 1
        if delta_g > 0:
            paid_off += 1

    out = {
        "id": mid,
        "gw": gw,
        "updated_at": time.time(),
        "captaincy": {
            "captain_points": cap_pts if gw_count else None,
            "per_gw": round(cap_pts / gw_count, 1) if gw_count else None,
            "accuracy_pct": round(100 * best_picks / gw_count) if gw_count else None,
            "best_picks": best_picks,
            "gw_count": gw_count,
            "missed_points": missed_pts if gw_count else None,
            "perfect_captaincy": (cap_pts + missed_pts) if gw_count else None,
        },
        "transfers": {
            "total": total_transfers,
            "hits": total_hits,
            "extra_transfers": extra_transfers,
            "net_points": net_transfer_pts if transfer_weeks else 0,
            "success_rate": round(100 * paid_off / transfer_weeks) if transfer_weeks else None,
            "paid_off": paid_off,
            "transfer_weeks": transfer_weeks,
        },
    }
    _SEASON_INSIGHTS_CACHE[cache_key] = out
    return out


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
/* Rival Tracker v2: tight 10-col watchlist + 1-page drill-down + Dark/Clear theme parity. */
#rivals{--rv-surface:var(--ds-surface,var(--panel));--rv-elev:var(--ds-surface-elevated,var(--panel2));--rv-hover:var(--ds-surface-hover,rgba(56,189,248,.1));--rv-border:var(--ds-border,var(--line));--rv-border-ctl:var(--ds-border-control,var(--line));--rv-text:var(--ds-text,var(--text));--rv-muted:var(--ds-text-muted,var(--muted));--rv-cyan:var(--ds-cyan,#38bdf8);--rv-mint:var(--ds-mint,#34d399);--rv-gold:var(--ds-amber,#fbbf24);--rv-red:var(--ds-danger,#f87171);--rv-violet:#a78bfa;font-size:13px;line-height:1.4;color:var(--rv-text)}
html[data-theme=light] #rivals{--rv-mint:#096B2B;--rv-cyan:#1E2FD6;--rv-gold:#8A4B00;--rv-red:#B51445;--rv-violet:#5B21B6}
#rivals .rv-panel{background:var(--rv-surface);border:1px solid var(--rv-border);border-radius:14px;padding:12px 14px;margin:0 0 12px;min-width:0;box-shadow:var(--shadow-sm,none)}
#rivals .rv-watchlist-panel{margin-top:0;padding:10px 12px}
#rivals .rv-controls{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:0 0 8px}
#rivals .rv-controls input{flex:1 1 155px;max-width:210px;height:36px;min-height:36px;padding:0 10px;border-radius:9px;border:1px solid var(--rv-border-ctl);background:var(--rv-elev);color:var(--rv-text);font-size:13px;font-weight:600}
#rivals .rv-controls input::placeholder{color:var(--rv-muted)}
#rivals .rv-myid-box{display:inline-flex;align-items:center;gap:6px;flex:0 1 auto}
#rivals .rv-myid-box input{flex:0 1 165px;width:165px;max-width:190px;border-color:rgba(16,185,129,.45)}
#rivals .rv-myid-save{height:36px;min-height:36px;padding:0 12px;border-radius:9px;font-size:12px;font-weight:800;background:#10b981!important;border:1px solid #059669!important;color:#fff!important;cursor:pointer;white-space:nowrap}
#rivals .rv-myid-save:hover{background:#059669!important}
#rivals .rv-myid-cancel{height:36px;min-height:36px;padding:0 9px;border-radius:9px;font-size:12px;font-weight:800;cursor:pointer}
#rivals .rv-myid-saved{display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 10px;border-radius:9px;border:1px solid rgba(16,185,129,.42);background:rgba(16,185,129,.12);color:var(--rv-text);font-size:12.5px;font-weight:750;white-space:nowrap}
#rivals .rv-myid-saved .rv-myid-lbl{font-size:10.5px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;color:var(--rv-mint)}
#rivals .rv-myid-edit{width:22px;height:22px;min-width:22px;min-height:22px;padding:0;border-radius:6px;border:1px solid var(--rv-border-ctl);background:var(--rv-elev);color:var(--rv-muted);font-size:12px;line-height:1;display:inline-grid;place-items:center;cursor:pointer}
#rivals .rv-myid-edit:hover{color:var(--rv-cyan);border-color:var(--rv-cyan)}
#rivals .rv-add-btn{height:36px;min-height:36px;padding:0 14px;border-radius:9px;font-size:12px;font-weight:800;letter-spacing:.03em;cursor:pointer}
#rivals .rv-refresh-sym{display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;min-width:36px;min-height:36px;padding:0;border-radius:9px;border:1px solid var(--rv-border-ctl);background:var(--rv-elev);color:var(--rv-cyan);cursor:pointer;transition:transform 140ms ease,border-color 140ms ease,background-color 140ms ease}
#rivals .rv-refresh-sym svg{width:17px;height:17px;display:block}
#rivals .rv-refresh-sym:hover:not(:disabled){border-color:var(--rv-cyan);background:var(--rv-hover)}
#rivals .rv-refresh-sym.is-busy svg{animation:vx-spin 700ms linear infinite}
#rivals .rv-meta-right{margin-left:auto;display:inline-flex;align-items:center;gap:8px;flex-wrap:wrap}
#rivals .rv-count-pill{font-size:11.5px;font-weight:700;color:var(--rv-muted)}
#rivals .rv-compare-launch{height:34px;min-height:34px;padding:0 12px;border-radius:9px;font-size:12px;font-weight:800;background:var(--ds-cta-bg,#0ea5e9)!important;color:var(--ds-cta-fg,#fff)!important;border:1px solid transparent!important;cursor:pointer}
#rivals .rv-compare-clear{height:34px;min-height:34px;padding:0 10px;border-radius:9px;font-size:11.5px;font-weight:700;cursor:pointer}
#rivals button:focus-visible,#rivals input:focus-visible,#rivals a:focus-visible{outline:2px solid var(--rv-cyan);outline-offset:2px}

/* Watchlist Table: Exact 10 Columns */
#rivals .rv-watch{width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch;border:1px solid var(--rv-border);border-radius:11px;background:var(--rv-surface)}
#rivals .rv-watch-table{width:100%;border-collapse:collapse;table-layout:fixed;font-variant-numeric:tabular-nums;min-width:960px}
#rivals .rv-watch-table thead th{background:var(--rv-elev);color:var(--rv-muted);font-size:10.5px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;padding:8px 6px;border-bottom:1px solid var(--rv-border);text-align:center;white-space:nowrap}
#rivals .rv-watch-table thead th:first-child{text-align:left;padding-left:10px;width:16%}
#rivals .rv-watch-table thead th:nth-child(2){width:12.5%}
#rivals .rv-watch-table thead th:nth-child(3){width:5.5%}
#rivals .rv-watch-table thead th:nth-child(4){width:9.5%}
#rivals .rv-watch-table thead th:nth-child(5){width:7%}
#rivals .rv-watch-table thead th:nth-child(6){width:6%}
#rivals .rv-watch-table thead th:nth-child(7){width:20%;text-align:left}
#rivals .rv-watch-table thead th:nth-child(8){width:9.5%;text-align:left}
#rivals .rv-watch-table thead th:nth-child(9){width:8.5%}
#rivals .rv-watch-table thead th:nth-child(10){width:5.5%}
#rivals .rv-watch-table tbody tr{border-bottom:1px solid var(--rv-border);min-height:50px;transition:background-color 140ms ease}
#rivals .rv-watch-table tbody tr:last-child{border-bottom:0}
#rivals .rv-watch-table tbody tr:hover{background:var(--rv-hover)}
#rivals .rv-watch-table tbody tr.rv-row-selected{background:rgba(56,189,248,.11);box-shadow:inset 3px 0 0 var(--rv-cyan)}
#rivals .rv-watch-table tbody td{padding:8px 6px;font-size:12.5px;font-weight:600;color:var(--rv-text);text-align:center;vertical-align:middle;border-bottom:1px solid var(--rv-border)}
#rivals .rv-watch-table tbody td:first-child{text-align:left;padding-left:10px}
#rivals .rv-watch-table tbody td:nth-child(7),#rivals .rv-watch-table tbody td:nth-child(8){text-align:left}
#rivals .rv-mgr-cell{display:flex;align-items:center;justify-content:space-between;gap:5px;min-width:0}
#rivals .rv-mgr-stack{display:flex;flex-direction:column;align-items:flex-start;gap:2px;min-width:0;flex:1 1 auto}
#rivals .rv-mgr-top{display:flex;align-items:center;gap:5px;min-width:0}
#rivals .rv-flag{width:18px;height:12px;object-fit:cover;border-radius:2px;box-shadow:0 0 0 1px rgba(148,163,184,.25);flex-shrink:0}
#rivals .rv-mgr-btn{background:none;border:0;padding:0;margin:0;color:var(--rv-text);font:inherit;font-size:12.5px;font-weight:750;text-align:left;cursor:pointer;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;display:block}
#rivals .rv-mgr-btn:hover{color:var(--rv-cyan);text-decoration:underline}
#rivals .rv-you-tag{font-size:9px;font-weight:800;letter-spacing:.05em;padding:1px 5px;border-radius:4px;background:rgba(52,211,153,.18);color:var(--rv-mint);border:1px solid rgba(52,211,153,.35)}
#rivals .rv-remove-btn{width:20px;height:20px;min-width:20px;min-height:20px;padding:0;border-radius:5px;border:1px solid transparent;background:transparent;color:var(--rv-muted);font-size:14px;line-height:1;cursor:pointer;flex-shrink:0;display:inline-grid;place-items:center;opacity:.7}
#rivals .rv-remove-btn:hover{opacity:1;color:var(--rv-red);border-color:rgba(248,113,113,.35);background:rgba(248,113,113,.1)}

/* Chips Column: Crisp PNG logos in full color + USED label below (auto-resets after GW19) */
#rivals .rv-chip-pills{display:inline-flex;align-items:center;justify-content:center;gap:3px;flex-wrap:nowrap}
#rivals .rv-chip-pill{display:inline-flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;border-radius:6px;padding:2px 3px;min-width:28px;height:30px;cursor:pointer;line-height:1;opacity:1;filter:none;transition:transform 120ms ease,box-shadow 120ms ease;background:var(--rv-elev);border:1px solid var(--rv-border-ctl)}
#rivals .rv-chip-img{width:17px;height:17px;object-fit:contain;display:block;flex:none}
#rivals .rv-chip-sub{font-size:6.5px;font-weight:900;letter-spacing:.02em;line-height:1;text-transform:uppercase;color:#f87171;white-space:nowrap}
html[data-theme=light] #rivals .rv-chip-sub{color:#B51445}
#rivals .rv-chip-pill.rv-chip-avail{background:rgba(16,185,129,.16);border:1px solid rgba(52,211,153,.65);box-shadow:0 0 8px rgba(52,211,153,.3)}
#rivals .rv-chip-pill.rv-chip-avail[data-code="WC"]{background:rgba(167,139,250,.18);border-color:rgba(167,139,250,.7);box-shadow:0 0 8px rgba(167,139,250,.3)}
#rivals .rv-chip-pill.rv-chip-avail[data-code="FH"]{background:rgba(56,189,248,.16);border-color:rgba(56,189,248,.7);box-shadow:0 0 8px rgba(56,189,248,.3)}
#rivals .rv-chip-pill.rv-chip-avail[data-code="TC"]{background:rgba(251,191,36,.16);border-color:rgba(251,191,36,.7);box-shadow:0 0 8px rgba(251,191,36,.28)}
html[data-theme=light] #rivals .rv-chip-pill.rv-chip-avail{background:#E3F6E8;border-color:rgba(9,107,43,.45);box-shadow:0 0 6px rgba(9,107,43,.16)}
html[data-theme=light] #rivals .rv-chip-pill.rv-chip-avail[data-code="WC"]{background:#EFEAFF;border-color:rgba(91,33,182,.42);box-shadow:0 0 6px rgba(91,33,182,.14)}
html[data-theme=light] #rivals .rv-chip-pill.rv-chip-avail[data-code="FH"]{background:#E8ECFC;border-color:rgba(30,47,214,.42);box-shadow:0 0 6px rgba(30,47,214,.14)}
html[data-theme=light] #rivals .rv-chip-pill.rv-chip-avail[data-code="TC"]{background:#FDF3E1;border-color:rgba(138,75,0,.42);box-shadow:0 0 6px rgba(138,75,0,.14)}
#rivals .rv-chip-pill.rv-chip-used,#rivals .rv-chip-pill.rv-chip-locked{background:rgba(148,163,184,.09);border:1px solid rgba(148,163,184,.34);opacity:1;filter:none}
html[data-theme=light] #rivals .rv-chip-pill.rv-chip-used,html[data-theme=light] #rivals .rv-chip-pill.rv-chip-locked{background:#F4F6FC;border-color:#BCC7E6}
#rivals .rv-watch-table .rv-chip-pills{gap:2px}
#rivals .rv-watch-table td:nth-child(2){padding-left:3px;padding-right:3px}
#rivals .rv-watch-table .rv-chip-pill{width:25px;min-width:25px;height:28px;padding:1px}
#rivals .rv-watch-table .rv-chip-img{width:16px;height:16px}
#rivals .rv-chip-pill:hover{transform:translateY(-1px)}

/* Rank, Total, vs Me, Transfer, Captain, In Play, Compare */
#rivals .rv-rank-cell{display:flex;flex-direction:column;align-items:center;line-height:1.2}
#rivals .rv-rank-main{font-weight:750;font-size:12px}
#rivals .rv-rank-delta{font-size:10.5px;font-weight:750}
#rivals .rv-up,#rivals .rv-kpi-card strong.rv-up,#rivals .rv-kpi-card small.rv-up{color:#22c55e!important}
#rivals .rv-down,#rivals .rv-kpi-card strong.rv-down,#rivals .rv-kpi-card small.rv-down{color:#f87171!important}
html[data-theme=light] #rivals .rv-up,html[data-theme=light] #rivals .rv-kpi-card strong.rv-up,html[data-theme=light] #rivals .rv-kpi-card small.rv-up{color:#096B2B!important}
html[data-theme=light] #rivals .rv-down,html[data-theme=light] #rivals .rv-kpi-card strong.rv-down,html[data-theme=light] #rivals .rv-kpi-card small.rv-down{color:#B51445!important}
#rivals .rv-flat{color:var(--rv-muted)}
#rivals .rv-total-cell{display:inline-flex;align-items:center;justify-content:center;gap:4px;font-weight:800;font-size:12.5px}
#rivals .rv-diff-cell{font-weight:800;font-size:12px}
#rivals .rv-tr-list{display:flex;flex-direction:column;gap:3px;font-size:12px;line-height:1.32;min-width:0}
#rivals .rv-tr-item{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px;white-space:normal;word-break:keep-all}
#rivals .rv-tr-out{color:#f87171;font-weight:700}
html[data-theme=light] #rivals .rv-tr-out{color:#B51445}
#rivals .rv-tr-arr{color:var(--rv-muted);font-size:11px;font-weight:700}
#rivals .rv-tr-in{color:#22c55e;font-weight:750}
html[data-theme=light] #rivals .rv-tr-in{color:#096B2B}
#rivals .rv-tr-none{color:var(--rv-muted);font-size:11.5px;font-weight:650}
#rivals .rv-tr-more{background:none;border:0;padding:0;margin:0;color:var(--rv-cyan);font:inherit;font-size:11px;font-weight:750;text-align:left;cursor:pointer}
#rivals .rv-tr-more:hover{text-decoration:underline}
#rivals .rv-cap-cell{font-weight:700;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%;display:block}
#rivals .rv-cap-cell small{color:var(--rv-cyan);font-weight:800;margin-left:3px}
#rivals .rv-ip-wrap{display:inline-flex;align-items:center;justify-content:center;gap:1px;background:var(--rv-elev);border:1px solid var(--rv-border-ctl);border-radius:7px;padding:2px 5px;font-weight:800;font-size:11.5px;white-space:nowrap}
#rivals .rv-ip-btn{background:none;border:0;padding:1px 3px;margin:0;font:inherit;font-weight:850;cursor:pointer;border-radius:4px;line-height:1.15}
#rivals .rv-ip-tostart{color:var(--rv-gold)}
#rivals .rv-ip-playing{color:var(--rv-mint)}
#rivals .rv-ip-btn:hover{background:var(--rv-hover);text-decoration:underline}
#rivals .rv-ip-sep,#rivals .rv-ip-den{color:var(--rv-muted);font-size:10.5px;font-weight:700}
#rivals .rv-cmp-label{display:inline-flex;align-items:center;justify-content:center;cursor:pointer;padding:4px}
#rivals .rv-cmp-check{width:16px;height:16px;accent-color:var(--rv-cyan);cursor:pointer;margin:0}
#rivals .rv-error{color:var(--rv-red);font-size:11.5px;margin:6px 0 0}

/* Modals (In-Play, Chip Pitch, Compare Split Pitches, Transfers/History) */
.rv-dialog{width:min(95vw,640px);max-width:95vw;max-height:90vh;margin:auto;overflow-x:hidden;overflow-y:auto;border:1px solid var(--ds-border-control,var(--line));border-radius:14px;background:var(--ds-surface,var(--panel));color:var(--ds-text,var(--text));padding:12px 14px;box-shadow:0 20px 50px rgba(0,0,0,.45);box-sizing:border-box}
.rv-dialog.rv-dialog-compact{width:min(95vw,490px)}
.rv-dialog.rv-dialog-wide{width:min(96vw,1120px)}
.rv-dialog::backdrop{background:rgba(2,8,18,.72);backdrop-filter:blur(4px)}
.rv-dialog-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;padding-bottom:8px;border-bottom:1px solid var(--ds-border,var(--line))}
.rv-dialog-head h3{margin:0;font-size:14px;font-weight:800;letter-spacing:.01em;color:var(--ds-text,var(--text));min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rv-dialog-close{width:28px;height:28px;min-width:28px;min-height:28px;border-radius:8px;border:1px solid rgba(248,113,113,.45);background:rgba(248,113,113,.14);color:var(--ds-text,var(--text));font-size:18px;line-height:1;display:inline-grid;place-items:center;cursor:pointer;flex:none}
.rv-dialog-close:hover{background:#dc2626;color:#fff;border-color:#dc2626}
.rv-modal-table{width:100%!important;min-width:0!important;max-width:100%!important;table-layout:fixed!important;border-collapse:collapse;font-size:12px;font-variant-numeric:tabular-nums}
.rv-modal-table th{position:static!important;background:var(--ds-surface-elevated,var(--panel2));color:var(--ds-text-muted,var(--muted));font-size:10px;font-weight:750;text-transform:uppercase;letter-spacing:.04em;padding:6px 4px;text-align:left;border-bottom:1px solid var(--ds-border,var(--line));white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rv-modal-table td{padding:5px 4px;border-bottom:1px solid var(--ds-border,var(--line));vertical-align:middle;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rv-modal-table td:last-child,.rv-modal-table th:last-child{text-align:right;font-size:11px}
.rv-modal-player{display:flex;align-items:center;gap:5px;width:100%;min-width:0;overflow:hidden;background:none;border:0;color:inherit;font:inherit;padding:0;cursor:pointer;text-align:left}
.rv-modal-player img{width:24px;height:28px;object-fit:contain;object-position:bottom;flex-shrink:0}
.rv-modal-player span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rv-modal-team{display:inline-flex;align-items:center;gap:4px;min-width:0;max-width:100%;white-space:nowrap}
.rv-modal-team img{width:15px;height:15px;object-fit:contain;flex-shrink:0}
.rv-modal-fx{display:inline-block;padding:2px 6px;border-radius:5px;font-size:10.5px;font-weight:800;line-height:1.15;white-space:nowrap}
.rv-badge-live{display:inline-block;padding:2px 5px;border-radius:4px;background:rgba(52,211,153,.18);color:#34d399;font-size:10px;font-weight:800}
.rv-badge-ft{display:inline-block;padding:2px 5px;border-radius:4px;background:rgba(148,163,184,.16);color:var(--ds-text-muted,var(--muted));font-size:10px;font-weight:750}
.rv-compare-split{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.rv-compare-headbar{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-bottom:12px}
.rv-compare-kpi{background:var(--ds-surface-elevated,var(--panel2));border:1px solid var(--ds-border,var(--line));border-radius:10px;padding:8px 10px;text-align:center}
.rv-compare-kpi span{display:block;font-size:10px;font-weight:700;text-transform:uppercase;color:var(--ds-text-muted,var(--muted))}
.rv-compare-kpi b{display:block;font-size:18px;font-weight:850;margin-top:2px;color:var(--ds-text,var(--text))}
.rv-cmp-fc{margin-top:8px;padding:7px 10px;border-radius:10px;border:1px solid var(--ds-border,var(--line));background:var(--ds-surface-elevated,var(--panel2));display:flex;flex-direction:column;gap:5px}
.rv-cmp-fc-stats{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px 10px;font-size:11px;font-variant-numeric:tabular-nums}
.rv-cmp-fc-gw{font-size:10px;font-weight:850;text-transform:uppercase;letter-spacing:.04em;padding:2px 6px;border-radius:6px;background:rgba(56,189,248,.16);color:#38bdf8}
html[data-theme=light] .rv-cmp-fc-gw{background:#E8ECFC;color:#1E2FD6}
.rv-cmp-fc-meta{display:inline-flex;flex-wrap:wrap;align-items:center;gap:8px;color:var(--ds-text-muted,var(--muted));font-weight:650}
.rv-cmp-fc-meta b{color:var(--ds-text,var(--text));font-weight:850}
.rv-cmp-fc-moves{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding-top:4px;border-top:1px solid var(--ds-border,var(--line));font-size:11.5px;font-weight:750}
.rv-cmp-fc-lbl{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.04em;color:var(--ds-text-muted,var(--muted));white-space:nowrap}
.rv-cmp-mv{display:inline-flex;align-items:center;gap:5px;padding:2px 7px;border-radius:6px;background:var(--ds-surface,var(--panel));border:1px solid var(--ds-border,var(--line));white-space:nowrap}
.rv-cmp-mv .rv-down{color:#F87171;font-weight:800}
.rv-cmp-mv .rv-up{color:#34D399;font-weight:800}
html[data-theme=light] .rv-cmp-mv .rv-down{color:#B51445}
html[data-theme=light] .rv-cmp-mv .rv-up{color:#096B2B}
.rv-cmp-mv-arr{color:var(--ds-text-muted,var(--muted));font-weight:900}

/* Home-Matched Soccer Pitch Layout (used in Drill-Down, Template XI, Chip Modal, Compare Modal) */
.rv-pitch-shell{display:flex;flex-direction:column;gap:8px}
.rv-site-pitch{position:relative;border-radius:14px;border:2px solid #3d8d6f;background:radial-gradient(ellipse 88% 60% at 50% 6%,#1c4e43 0%,#0f2936 58%,#081724 100%);padding:12px 8px 10px;display:flex;flex-direction:column;justify-content:space-between;gap:8px;overflow:hidden;min-height:400px}
.rv-site-pitch::before{content:'';position:absolute;inset:0;border:0;clip-path:polygon(14% 5%,86% 5%,100% 78%,100% 100%,0 100%,0 78%);background:linear-gradient(transparent 79%,#fffd 79% 79.4%,transparent 79.4%),repeating-linear-gradient(#5db867 0 10%,#53ac5d 10% 20%);pointer-events:none;z-index:0}
.rv-site-pitch::after{display:none}
.rv-goalTop{position:absolute;top:8%;left:42%;right:42%;height:9%;border:2px solid #fffc;background:repeating-linear-gradient(45deg,#fff6 0 1px,transparent 1px 7px),repeating-linear-gradient(-45deg,#fff6 0 1px,transparent 1px 7px);pointer-events:none;z-index:0}
.rv-boxTop{position:absolute;top:15%;left:32%;right:32%;height:9%;border:0;border-bottom:2px solid #fffd;pointer-events:none;z-index:0}
.rv-boxBottom{position:absolute;top:79%;left:39%;right:39%;height:18%;border:2px solid #fffd;border-bottom:0;pointer-events:none;z-index:0}
.rv-pitch-row{display:flex;justify-content:space-evenly;align-items:stretch;gap:6px;position:relative;z-index:1}
.rv-pcard{position:relative;flex:0 1 86px;min-width:0;background:transparent;border:0;padding:0;display:flex;flex-direction:column;align-items:center;text-align:center;cursor:pointer;color:#fff}
.rv-pcard-top{position:relative;width:100%;height:62px;display:flex;align-items:flex-end;justify-content:center;overflow:hidden}
.rv-pcard-top::before{content:'';position:absolute;inset:34% 0 0;border:1px solid #ffffff66;border-radius:7px 7px 0 0;background:#ffffff24;pointer-events:none}
.rv-pcard-photo{position:relative;height:58px;width:auto;max-width:100%;object-fit:contain;object-position:bottom;display:block;filter:drop-shadow(0 2px 3px rgba(0,0,0,.35))}
.rv-pcard-crest{display:none}
.rv-pcard-arm{position:absolute;right:2px;top:2px;width:17px;height:17px;border-radius:50%;background:#37003c;color:#fff;border:1px solid #fff;font-size:10px;font-weight:900;display:grid;place-items:center;z-index:2}
.rv-pcard-pts{position:absolute;left:2px;bottom:2px;background:#37003c;color:#fff;border:1px solid #fff;border-radius:4px;padding:1px 4px;font-size:9.5px;font-weight:850;line-height:1.15;z-index:2}
.rv-pcard-nm{width:100%;background:#fff;color:#000;font-size:10.5px;font-weight:800;padding:2px 3px;border-radius:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.25;text-shadow:none}
.rv-pcard.rv-diff .rv-pcard-nm{background:#0b3b66;color:#fff;box-shadow:inset 0 -2px #38bdf8}
.rv-pcard-fx{width:100%;font-size:9.5px;font-weight:800;padding:2px 2px;border-radius:0 0 4px 4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.2;background:#e2e8f0;color:#0f172a}
.rv-pcard-fx.vortex-fdr{border-radius:0 0 4px 4px}
.rv-pitch-bench{background:#74b27d;border:1px solid #53ac5d;border-radius:11px;padding:4px 6px 7px}
.rv-bench-title{margin:0 0 4px;text-align:center;font-size:11px;font-weight:850;letter-spacing:.03em;color:#37003c}
.rv-bench-row{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.rv-pitch-bench .rv-pcard{flex:1 1 auto;max-width:none}
.rv-bench-lbl{font-size:9.5px;font-weight:850;color:#37003c;text-transform:uppercase;margin-bottom:2px;letter-spacing:.04em}

/* Second Page / Drill-Down View (1-Page Fit) */
#rivals .rv-drill{background:var(--rv-surface);border:1px solid var(--rv-border);border-radius:14px;padding:12px 14px;margin:0;min-width:0;box-shadow:var(--shadow-sm,none)}
#rivals .rv-drill-bar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;padding-bottom:8px;margin-bottom:10px;border-bottom:1px solid var(--rv-border)}
#rivals .rv-drill-who{display:flex;align-items:center;flex-wrap:wrap;gap:8px;min-width:0}
#rivals .rv-drill-who strong{font-size:15px;font-weight:850;color:var(--rv-text)}
#rivals .rv-drill-who span{font-size:12px;color:var(--rv-muted);font-weight:600}
#rivals .rv-drill-actions{display:flex;align-items:center;flex-wrap:wrap;gap:6px}
#rivals .rv-mini-btn{height:28px;min-height:28px;padding:0 10px;border-radius:7px;border:1px solid var(--rv-border-ctl);background:var(--rv-elev);color:var(--rv-text);font-size:11.5px;font-weight:750;cursor:pointer}
#rivals .rv-mini-btn:hover{border-color:var(--rv-cyan);color:var(--rv-cyan)}
#rivals .rv-mini-btn.on{background:var(--ds-cta-bg,#0284c7);border-color:transparent;color:#fff}
#rivals .rv-career-strip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;background:var(--rv-elev);border:1px solid var(--rv-border);border-radius:10px;padding:8px 12px;margin-bottom:10px}
#rivals .rv-career-col small{display:block;font-size:10.5px;font-weight:700;color:var(--rv-muted);margin-bottom:2px}
#rivals .rv-career-vals{display:flex;flex-wrap:wrap;align-items:baseline;gap:10px;font-variant-numeric:tabular-nums}
#rivals .rv-career-vals b{font-size:14px;font-weight:850;color:var(--rv-text)}
#rivals .rv-career-vals b.rv-mint-txt{color:var(--rv-mint)}
#rivals .rv-career-vals span{font-size:11px;color:var(--rv-muted);font-weight:600}
#rivals .rv-drill-grid{display:grid;grid-template-columns:minmax(0,.96fr) minmax(0,1.08fr);gap:12px;align-items:start}
#rivals .rv-drill-left,#rivals .rv-drill-right{min-width:0;display:flex;flex-direction:column;gap:10px}
#rivals .rv-gw-bar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px;background:var(--rv-elev);border:1px solid var(--rv-border);border-radius:10px;padding:7px 10px}
#rivals .rv-gw-step{display:inline-flex;align-items:center;gap:6px}
#rivals .rv-gw-step button{width:26px;height:26px;min-width:26px;min-height:26px;border-radius:6px;border:1px solid var(--rv-border-ctl);background:var(--rv-surface);color:var(--rv-text);font-weight:850;cursor:pointer;display:grid;place-items:center}
#rivals .rv-gw-step button:disabled{opacity:.35;cursor:default}
#rivals .rv-gw-step strong{font-size:13.5px;font-weight:800;color:var(--rv-text)}
#rivals .rv-drill-kpis-3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;background:var(--rv-elev);border:1px solid var(--rv-border);border-radius:10px;padding:7px 10px;text-align:center}
#rivals .rv-drill-kpis-3 b{display:block;font-size:16px;font-weight:850;color:var(--rv-text);font-variant-numeric:tabular-nums}
#rivals .rv-drill-kpis-3 span{display:block;font-size:10.5px;font-weight:650;color:var(--rv-muted)}
#rivals .rv-drill-kpis-4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
#rivals .rv-kpi-card{background:var(--rv-elev);border:1px solid var(--rv-border);border-radius:10px;padding:8px 10px;min-width:0}
#rivals .rv-kpi-card .rv-kpi-title{font-size:10.5px;font-weight:700;color:var(--rv-muted);margin-bottom:3px;display:block}
#rivals .rv-kpi-card strong{display:block;font-size:17px;font-weight:850;color:var(--rv-text);font-variant-numeric:tabular-nums;line-height:1.2}
#rivals .rv-kpi-card small{display:block;font-size:10.5px;color:var(--rv-muted);margin-top:2px;font-weight:600}
#rivals .rv-kpi-split{display:flex;align-items:baseline;gap:12px}
#rivals .rv-card-box{background:var(--rv-elev);border:1px solid var(--rv-border);border-radius:11px;padding:10px 12px;min-width:0;max-width:100%}
#rivals .rv-subhead-row{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:8px}
#rivals .rv-subhead-btn{background:none;border:0;padding:0;margin:0;color:var(--rv-text);font:inherit;font-size:13px;font-weight:800;letter-spacing:.02em;cursor:pointer;display:inline-flex;align-items:center;gap:5px;text-align:left}
#rivals .rv-subhead-btn:hover{color:var(--rv-cyan)}
#rivals .rv-subhead-btn small{font-size:10.5px;color:var(--rv-cyan);font-weight:700}
#rivals .rv-seg{display:inline-flex;background:var(--rv-surface);border:1px solid var(--rv-border-ctl);border-radius:7px;padding:2px;gap:2px}
#rivals .rv-seg button{border:0;background:transparent;color:var(--rv-muted);font-size:11px;font-weight:750;padding:3px 9px;border-radius:5px;cursor:pointer;min-height:24px}
#rivals .rv-seg button.on{background:var(--ds-cta-bg,#0ea5e9);color:var(--ds-cta-fg,#fff)}
#rivals .rv-chart-wrap{position:relative;width:100%}
#rivals .rv-journey-svg{width:100%;height:175px;display:block;overflow:visible;touch-action:pan-y}
#rivals .rv-chart-hit{cursor:pointer;outline:none}
#rivals .rv-chart-tip{position:absolute;top:4px;z-index:8;min-width:162px;max-width:225px;padding:7px 9px;border-radius:9px;background:rgba(15,23,42,.96);border:1px solid var(--rv-cyan);color:#f8fafc;box-shadow:0 12px 26px rgba(0,0,0,.45);font-size:11.5px;line-height:1.35;pointer-events:none;font-variant-numeric:tabular-nums}
html[data-theme=light] #rivals .rv-chart-tip{background:#FFFFFF;border-color:#1E2FD6;color:#0F1B3D;box-shadow:0 10px 24px rgba(15,27,61,.14)}
#rivals .rv-chart-tip-head{display:flex;align-items:center;justify-content:space-between;gap:6px;font-weight:800;margin-bottom:3px;padding-bottom:3px;border-bottom:1px solid rgba(148,163,184,.25)}
#rivals .rv-chart-tip-chip{font-size:9.5px;padding:1px 5px;border-radius:4px;background:rgba(56,189,248,.18);color:var(--rv-cyan);font-weight:800}
#rivals .rv-chart-tip-row{display:flex;align-items:center;justify-content:space-between;gap:10px}
#rivals .rv-chart-tip-row span{color:#94a3b8;font-size:10.5px;font-weight:650}
html[data-theme=light] #rivals .rv-chart-tip-row span{color:#475579}
#rivals .rv-chart-tip-row b{font-weight:800}
#rivals .rv-mini-grid-4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
#rivals .rv-mini-stat{background:var(--rv-surface);border:1px solid var(--rv-border);border-radius:8px;padding:7px 8px;min-width:0}
#rivals .rv-mini-stat.clickable{cursor:pointer}
#rivals .rv-mini-stat.clickable:hover{border-color:var(--rv-cyan)}
#rivals .rv-mini-stat span{display:block;font-size:10px;font-weight:700;color:var(--rv-muted);margin-bottom:2px}
#rivals .rv-mini-stat b{display:block;font-size:13.5px;font-weight:850;color:var(--rv-text);font-variant-numeric:tabular-nums;line-height:1.2}
#rivals .rv-mini-stat small{display:block;font-size:10px;color:var(--rv-muted);margin-top:2px;font-weight:600}

/* Concise Next-GW Move Analysis */
#rivals .rv-analysis{background:var(--rv-elev);border:1px solid var(--rv-border);border-left:3px solid var(--rv-mint);border-radius:10px;padding:9px 11px}
#rivals .rv-analysis-bullets{margin:4px 0 6px;padding-left:16px;font-size:12px;line-height:1.45;color:var(--rv-text)}
#rivals .rv-analysis-moves{display:grid;gap:5px}
#rivals .rv-analysis-move{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px;background:var(--rv-surface);border:1px solid var(--rv-border);border-radius:7px;padding:5px 8px;font-size:11.5px;font-weight:700}

/* Rank Ladder + Template Teams + Recent Moves + Squad Data Table */
#rivals .rv-ladder{margin-top:12px;background:var(--rv-elev);border:1px solid var(--rv-border);border-radius:11px;padding:10px 12px}
#rivals .rv-tpl-bar{display:inline-flex;align-items:center;flex-wrap:wrap;gap:5px}
#rivals .rv-tpl-lbl{font-size:11px;font-weight:750;color:var(--rv-muted);margin-right:2px}
#rivals .rv-tpl-btn{height:27px;min-height:27px;padding:0 9px;border-radius:7px;border:1px solid var(--rv-border-ctl);background:var(--rv-surface);color:var(--rv-text);font-size:11.5px;font-weight:750;cursor:pointer}
#rivals .rv-tpl-btn:hover{border-color:var(--rv-cyan);color:var(--rv-cyan)}
#rivals .rv-tpl-btn.on{background:var(--ds-cta-bg,#0284c7);border-color:transparent;color:#fff}
#rivals .rv-ladder-table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
#rivals .rv-ladder-table th{font-size:11px;font-weight:750;color:var(--rv-muted);padding:6px 8px;border-bottom:1px solid var(--rv-border);text-align:right;background:transparent}
#rivals .rv-ladder-table th:first-child{text-align:left}
#rivals .rv-ladder-table td{font-size:12.5px;font-weight:650;padding:6px 8px;border-bottom:1px solid var(--rv-border);text-align:right;color:var(--rv-text)}
#rivals .rv-ladder-table td:first-child{text-align:left;color:var(--rv-muted);font-weight:700}
#rivals .rv-ladder-table td:nth-child(2){font-weight:850}
#rivals .rv-ladder-table tr.rv-ladder-you{background:rgba(56,189,248,.13)}
#rivals .rv-ladder-table tr.rv-ladder-you td:first-child,#rivals .rv-ladder-table tr.rv-ladder-you td:nth-child(2){color:var(--rv-cyan);font-weight:850}
#rivals .rv-ladder-table tr.rv-ladder-active{background:rgba(16,185,129,.12);box-shadow:inset 3px 0 0 #22c55e}
#rivals .rv-ladder-rowbtn{background:none;border:0;padding:2px 0;margin:0;color:var(--rv-text);font:inherit;font-weight:800;cursor:pointer;display:inline-flex;align-items:baseline;gap:6px;text-align:left}
#rivals .rv-ladder-rowbtn:hover{color:var(--rv-cyan);text-decoration:underline}
#rivals .rv-ladder-sub{font-size:11px;font-weight:600;color:var(--rv-muted)}
#rivals .rv-ladder-tplmini{margin-left:6px;height:22px;padding:0 7px;border-radius:5px;border:1px solid var(--rv-border-ctl);background:var(--rv-surface);color:var(--rv-cyan);font-size:10.5px;font-weight:750;cursor:pointer}
#rivals .rv-ladder-tplmini:hover{border-color:var(--rv-cyan);background:var(--rv-hover)}
#rivals .rv-ladder-foot{margin:6px 0 0;font-size:11px;color:var(--rv-muted)}
#rivals .rv-squad-wrap{overflow-x:auto;max-width:100%;border:1px solid var(--rv-border);border-radius:9px;background:var(--rv-surface)}
#rivals .rv-squad-table{width:100%;border-collapse:collapse;font-size:11.5px;font-variant-numeric:tabular-nums}
#rivals .rv-squad-table th{background:var(--rv-elev);color:var(--rv-muted);font-size:9.5px;font-weight:800;letter-spacing:.03em;text-transform:uppercase;padding:6px 5px;border-bottom:1px solid var(--rv-border);text-align:right;white-space:nowrap}
#rivals .rv-squad-table th:first-child,#rivals .rv-squad-table th:nth-child(2){text-align:left}
#rivals .rv-squad-table td{padding:5px 5px;border-bottom:1px solid var(--rv-border);text-align:right;color:var(--rv-text);font-weight:600;white-space:nowrap}
#rivals .rv-squad-table td:first-child,#rivals .rv-squad-table td:nth-child(2){text-align:left}
#rivals .rv-squad-table tr:last-child td{border-bottom:0}
#rivals .rv-squad-table tr.is-bench td{opacity:.82;background:rgba(148,163,184,.05)}
#rivals .rv-sq-pbtn{background:none;border:0;padding:0;margin:0;color:var(--rv-text);font:inherit;font-weight:800;cursor:pointer;display:inline-flex;align-items:center;gap:4px;max-width:128px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#rivals .rv-sq-pbtn:hover{color:var(--rv-cyan);text-decoration:underline}
#rivals .rv-sq-role{display:inline-block;padding:0 4px;border-radius:4px;background:#37003c;color:#fff;font-size:9.5px;font-weight:850}
#rivals .rv-recent-moves{background:var(--rv-elev);border:1px solid var(--rv-border);border-radius:10px;padding:8px 11px}
#rivals .rv-recent-move-list{display:grid;gap:5px}
#rivals .rv-recent-move-row{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px;padding:5px 8px;border-radius:7px;background:var(--rv-surface);border:1px solid var(--rv-border);font-size:12px}

@media(max-width:980px){
  #rivals .rv-career-strip{grid-template-columns:repeat(2,minmax(0,1fr))}
  #rivals .rv-drill-grid{grid-template-columns:1fr}
  #rivals .rv-drill-kpis-4,#rivals .rv-mini-grid-4{grid-template-columns:repeat(2,minmax(0,1fr))}
  .rv-compare-split{grid-template-columns:1fr}
  .rv-compare-headbar{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:600px){
  #rivals .rv-panel,#rivals .rv-drill{padding:9px 10px}
  #rivals .rv-career-strip{grid-template-columns:1fr}
  .rv-site-pitch{min-height:310px}
  .rv-pcard-top{height:48px}
  .rv-pcard-photo{height:46px}
}
@media(prefers-reduced-motion:reduce){#rivals *{animation:none!important;transition:none!important}}
'''

JS = r'''
const RV_KEY='vortex_rivals_v1';
const RV_VALID=v=>/^[1-9][0-9]{0,7}$/.test(String(v));
const RV_REFRESH_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>';
const RV={ids:[],ladderIds:new Set(),ladderMeta:new Map(),data:new Map(),errors:new Map(),gwCache:new Map(),seasonCache:new Map(),seasonBusy:new Set(),drillId:null,drillGw:null,viewMode:'manager',templateLimit:null,templateCache:new Map(),templateBusy:false,templateError:'',journeyMode:'rank',squadSort:{key:'slot',dir:1},compareIds:[],ladder:null,ladderBusy:false,market:null,marketBusy:false,marketError:'',busy:false,bgBusy:false,bgOwn:null,bgPromise:null,updated:null,editingOwn:false,abortCtrl:null,bgAbortCtrl:null};
function rvIsActive(){return Boolean($('#rivals')?.classList.contains('active'))}
function rvAbortBackground(includeBg=false){try{RV.abortCtrl?.abort()}catch(_){}RV.abortCtrl=null;RV.busy=false;RV.marketBusy=false;RV.ladderBusy=false;RV.seasonBusy.clear();if(includeBg){try{RV.bgAbortCtrl?.abort()}catch(_){}RV.bgAbortCtrl=null;RV.bgBusy=false;RV.bgPromise=null}}
window.rvAbortBackground=rvAbortBackground;
function rvSignal(){if(!RV.abortCtrl||RV.abortCtrl.signal.aborted)RV.abortCtrl=new AbortController();return RV.abortCtrl.signal}
function rvBgSignal(){if(!RV.bgAbortCtrl||RV.bgAbortCtrl.signal.aborted)RV.bgAbortCtrl=new AbortController();return RV.bgAbortCtrl.signal}

const RV_BY_MGR_KEY='vortex_rivals_by_mgr_v1';
const RV_ALL_KEY='vortex_rivals_all_v1';
const RV_CACHE_KEY='vortex_rivals_cache_v1';
function rvFxC(){return Boolean(window.VX_RIVALS_FIX_C)}
function rvSaveCache(){
 try{
  const own=rvOwn();
  const keepIds=new Set([own,...(RV.ids||[])].filter(RV_VALID));
  const dataObj={};
  RV.data.forEach((v,k)=>{if(keepIds.has(k)&&v&&typeof v==='object')dataObj[k]=v});
  const seasonObj={};
  RV.seasonCache.forEach((v,k)=>{if(keepIds.has(k)&&v&&typeof v==='object')seasonObj[k]=v});
  const payload={own:own||null,updated:RV.updated||Date.now(),data:dataObj,market:RV.market||null,season:seasonObj};
  try{localStorage.setItem(RV_CACHE_KEY,JSON.stringify(payload))}
  catch(_){
   const compact={own:own||null,updated:RV.updated||Date.now(),data:own&&dataObj[own]?{[own]:dataObj[own]}:{},market:null,season:own&&seasonObj[own]?{[own]:seasonObj[own]}:{}};
   try{localStorage.setItem(RV_CACHE_KEY,JSON.stringify(compact))}catch(__){}
  }
 }catch(_){}
}
function rvLoadCache(){
 try{
  const raw=localStorage.getItem(RV_CACHE_KEY);
  if(!raw)return;
  const cached=JSON.parse(raw);
  if(!cached||typeof cached!=='object')return;
  const own=rvOwn();
  const validSet=new Set([own,...(RV.ids||[])].filter(RV_VALID));
  if(cached.data&&typeof cached.data==='object'){
   Object.entries(cached.data).forEach(([k,v])=>{
    const sk=String(k||'');
    if(RV_VALID(sk)&&validSet.has(sk)&&v&&typeof v==='object'&&!RV.data.has(sk)){
     RV.data.set(sk,v);
    }
   });
  }
  if(cached.season&&typeof cached.season==='object'){
   Object.entries(cached.season).forEach(([k,v])=>{
    const sk=String(k||'');
    if(RV_VALID(sk)&&validSet.has(sk)&&v&&typeof v==='object'&&!RV.seasonCache.has(sk)){
     RV.seasonCache.set(sk,v);
    }
   });
  }
  if(!RV.market&&cached.market&&Array.isArray(cached.market.players)){
   RV.market=cached.market;
  }
  if(!RV.updated&&Number.isFinite(cached.updated)){
   RV.updated=cached.updated;
  }
 }catch(_){}
}
function rvReadCookieList(name){
 try{
  const m=document.cookie.match(new RegExp('(?:^|;\\s*)'+name+'=([^;]+)'));
  if(!m)return [];
  const parsed=JSON.parse(decodeURIComponent(m[1]));
  return Array.isArray(parsed)?parsed.map(String).filter(RV_VALID):[];
 }catch(_){return []}
}
function rvWriteCookieRaw(name,rawStr){
 try{
  const val=encodeURIComponent(rawStr);
  if(val.length<3500){
   const attrs=location.protocol==='https:'?'SameSite=None; Secure':'SameSite=Lax';
   document.cookie=name+'='+val+'; Path=/; Max-Age=31536000; '+attrs;
   if(location.protocol==='https:'&&window.top!==window.self){
    try{document.cookie=name+'='+val+'; Path=/; Max-Age=31536000; SameSite=None; Secure; Partitioned'}catch(_){}
   }
  }
 }catch(_){}
}
function rvWriteCookieList(name,list){
 rvWriteCookieRaw(name,JSON.stringify((list||[]).slice(0,20)));
}
function rvReadStoreList(key){
 const out=[];
 try{const a=storageJson(key,[]);if(Array.isArray(a))out.push(...a)}catch(_){}
 try{const s=JSON.parse(sessionStorage.getItem(key)||'[]');if(Array.isArray(s))out.push(...s)}catch(_){}
 out.push(...rvReadCookieList(key));
 return [...new Set(out.map(String).filter(RV_VALID))].slice(0,20);
}
function rvReadMgrMap(){
 let obj={};
 try{const a=JSON.parse(localStorage.getItem(RV_BY_MGR_KEY)||'{}');if(a&&typeof a==='object')obj=Object.assign(obj,a)}catch(_){}
 try{const s=JSON.parse(sessionStorage.getItem(RV_BY_MGR_KEY)||'{}');if(s&&typeof s==='object')Object.entries(s).forEach(([k,v])=>{if(!Array.isArray(obj[k])||!obj[k].length)obj[k]=v})}catch(_){}
 try{
  const m=document.cookie.match(new RegExp('(?:^|;\\s*)'+RV_BY_MGR_KEY+'=([^;]+)'));
  if(m){const c=JSON.parse(decodeURIComponent(m[1]));if(c&&typeof c==='object')Object.entries(c).forEach(([k,v])=>{if((!Array.isArray(obj[k])||!obj[k].length)&&Array.isArray(v))obj[k]=v})}
 }catch(_){}
 return obj;
}
function rvWriteMgrMap(obj){
 const json=JSON.stringify(obj);
 try{localStorage.setItem(RV_BY_MGR_KEY,json)}catch(_){}
 try{sessionStorage.setItem(RV_BY_MGR_KEY,json)}catch(_){}
 rvWriteCookieRaw(RV_BY_MGR_KEY,json);
}
function rvPersistAll(list,ownId,replaceAll=false){
 const clean=[...new Set((list||[]).map(String).filter(RV_VALID))].filter(x=>x!==ownId).slice(0,20);
 try{localStorage.setItem(RV_KEY,JSON.stringify(clean))}catch(_){toast('Browser storage unavailable; IDs will not persist.')}
 try{sessionStorage.setItem(RV_KEY,JSON.stringify(clean))}catch(_){}
 rvWriteCookieList(RV_KEY,clean);
 const prevAll=replaceAll?[]:rvReadStoreList(RV_ALL_KEY);
 const mergedAll=[...new Set([...clean,...prevAll])].slice(0,20);
 try{localStorage.setItem(RV_ALL_KEY,JSON.stringify(mergedAll))}catch(_){}
 try{sessionStorage.setItem(RV_ALL_KEY,JSON.stringify(mergedAll))}catch(_){}
 rvWriteCookieList(RV_ALL_KEY,mergedAll);
 if(ownId&&RV_VALID(ownId)){
  const map=rvReadMgrMap();
  map[ownId]=clean;
  rvWriteMgrMap(map);
 }
}
function rvLoadIds(){
 const own=rvOwn();
 const map=rvReadMgrMap();
 const mgrSaved=own&&Array.isArray(map[own])?map[own].map(String).filter(RV_VALID):[];
 const globalSaved=rvReadStoreList(RV_KEY);
 const allSaved=rvReadStoreList(RV_ALL_KEY);
 const combined=[...new Set([...mgrSaved,...globalSaved,...allSaved,...(RV.ids||[])])].filter(x=>RV_VALID(x)&&x!==own).slice(0,20);
 RV.ids=combined;
 if(combined.length||own)rvPersistAll(combined,own,false);
}
function rvSave(){
 rvPersistAll(RV.ids,rvOwn(),false);
}
function rvInstallHomeIdHook(){
 if(typeof window.vxStoreManager!=='function'||window.vxStoreManager._rvFcWrapped)return;
 const orig=window.vxStoreManager;
 const wrapped=function(id){
  const prevOwn=rvOwn();
  const prevList=[...new Set([...(RV.ids||[]),...rvReadStoreList(RV_KEY),...rvReadStoreList(RV_ALL_KEY)])].filter(RV_VALID);
  const res=orig.apply(this,arguments);
  const nextOwn=String(id||'').trim();
  if(RV_VALID(nextOwn)){
   const map=rvReadMgrMap();
   if(prevOwn&&RV_VALID(prevOwn)&&prevOwn!==nextOwn){
    map[prevOwn]=[...new Set([...(Array.isArray(map[prevOwn])?map[prevOwn]:[]),...prevList])].filter(x=>x!==prevOwn).slice(0,20);
   }
   const nextExisting=Array.isArray(map[nextOwn])?map[nextOwn].map(String).filter(RV_VALID):[];
   const merged=[...new Set([...nextExisting,...prevList])].filter(x=>x!==nextOwn).slice(0,20);
   map[nextOwn]=merged;
   rvWriteMgrMap(map);
   RV.ids=merged;
   rvPersistAll(merged,nextOwn,false);
   const ownChanged=prevOwn!==nextOwn;
   if(ownChanged||!RV.drillId||(!RV.ids.includes(RV.drillId)&&!RV.ladderIds.has(RV.drillId))){RV.drillId=nextOwn;RV.drillGw=null;RV.viewMode='manager';}
   rvLoadCache();
   if(rvIsActive())rvDraw();
   void rvSyncForManager(nextOwn,ownChanged);
  }
  return res;
 };
 wrapped._rvFcWrapped=true;
 window.vxStoreManager=wrapped;
}
try{rvInstallHomeIdHook()}catch(_){}
try{rvLoadIds();rvLoadCache()}catch(_){}
setTimeout(()=>{rvInstallHomeIdHook();rvLoadIds();rvLoadCache();if(rvOwn())void rvBackgroundPopulate(false)},60);
window.addEventListener('DOMContentLoaded',()=>{rvInstallHomeIdHook();rvLoadIds();rvLoadCache();if(rvOwn())void rvBackgroundPopulate(false)});
window.addEventListener('storage',e=>{
 if(e.key==='vortex_manager'||e.key===RV_KEY||e.key===RV_BY_MGR_KEY||e.key===RV_ALL_KEY||e.key===RV_CACHE_KEY){
  rvLoadIds();
  rvLoadCache();
  if(rvOwn())void rvBackgroundPopulate(false);
  if(rvIsActive())rvDraw();
 }
});
function rvOwn(){
 const stored=(typeof vxReadManager==='function'?vxReadManager():(()=>{try{return localStorage.getItem('vortex_manager')||''}catch(_){return ''}})())||'';
 const raw=RV_VALID(String(stored).trim())?stored:(state.managerId||'');
 const id=String(raw||'').trim();
 return RV_VALID(id)?id:null;
}
function rvSaveOwn(){
 const input=$('#rvMyId'),id=(input?.value||'').trim();
 if(!RV_VALID(id))return toast('Enter a valid FPL manager ID');
 if(typeof vxStoreManager==='function')vxStoreManager(id);
 else{
  try{localStorage.setItem('vortex_manager',id)}catch(_){}
  try{sessionStorage.setItem('vortex_manager',id)}catch(_){}
  try{document.cookie='vortex_manager='+id+'; Path=/; Max-Age=31536000; '+(location.protocol==='https:'?'SameSite=None; Secure':'SameSite=Lax')}catch(_){}
 }
 state.managerId=id;
 RV.editingOwn=false;
 RV.ids=RV.ids.filter(x=>x!==id);
 RV.compareIds=RV.compareIds.filter(x=>RV.ids.includes(x)||x===id);
 RV.drillId=id;
 RV.drillGw=null;
 rvSave();
 rvDraw();
 rvRefresh(true);
 if(typeof syncManager==='function')void syncManager(true,id);
 toast('Manager ID #'+id+' saved');
}
function rvStartEditOwn(){
 RV.editingOwn=true;
 rvDraw();
 requestAnimationFrame(()=>{const el=$('#rvMyId');if(el){el.focus();el.select()}});
}
function rvCancelEditOwn(){
 RV.editingOwn=false;
 rvDraw();
}
function rvNum(v){return v==null||!Number.isFinite(+v)?'—':Number(v).toLocaleString()}
function rvShortRank(v){
 if(v==null||!Number.isFinite(+v))return '—';
 const n=+v;
 if(n>=1000000)return (n/1000000).toFixed(n>=10000000?1:2).replace(/\.0+$/,'')+'M';
 if(n>=10000)return Math.round(n/1000)+'k';
 if(n>=1000)return (n/1000).toFixed(1).replace(/\.0$/,'')+'k';
 return n.toLocaleString();
}
function rvMoney(v){return v==null||!Number.isFinite(+v)?'—':'£'+(+v/10).toFixed(1)+'m'}
function rvShortMoney(v){return v==null||!Number.isFinite(+v)?'—':'£'+(+v/10).toFixed(1)}
function rvDiff(v){return v==null||!Number.isFinite(+v)?'—':(v>0?'+':'')+rvNum(v)}
function rvGap(a,b){return a==null||b==null?null:a-b}
function rvActiveDrillId(){
 const own=rvOwn();
 if(RV.drillId&&(RV.ids.includes(RV.drillId)||RV.drillId===own||RV.ladderIds.has(RV.drillId)))return RV.drillId;
 return own||RV.ids[0]||null;
}

function rvEnsurePlayersAndMatrix(){
 if(typeof ensureTeamMatrix==='function'&&!state.teamMatrix){
  ensureTeamMatrix().then(()=>{if(rvIsActive())rvDraw()}).catch(()=>{});
 }
 const shared=(window.vxStats?.rows?.length?window.vxStats.rows:null)||(window._vxCompactDb?.length?window._vxCompactDb:null)||(state.playerDb?.length?state.playerDb:null);
 if(shared&&(!Array.isArray(state.players)||!state.players.length)){
  state.players=shared;
  return;
 }
 if((!Array.isArray(state.players)||!state.players.length)&&!RV.playersLoading){
  RV.playersLoading=true;
  const loader=typeof ensurePlayerDb==='function'?ensurePlayerDb(false):api('/api/players?horizon=6',{timeout:25000,retries:0,signal:rvSignal()}).then(d=>d?.players||[]);
  Promise.resolve(loader).then(list=>{
   const rows=Array.isArray(list)?list:(Array.isArray(list?.players)?list.players:null);
   if(rows?.length){state.players=rows;if(rvIsActive())rvDraw()}
  }).catch(()=>{}).finally(()=>{RV.playersLoading=false});
 }
}

function rvOpen(){
 const own=rvOwn();
 if(own&&!state.managerId)state.managerId=own;
 rvLoadIds();
 rvLoadCache();
 RV.compareIds=RV.compareIds.filter(x=>RV.ids.includes(x)||x===own);
 RV.drillId=rvActiveDrillId();
 rvEnsurePlayersAndMatrix();
 rvDraw();
 if(!rvFxC())rvLadderLoad(false);
 rvRefresh(false);
}
function rvAdd(){
 const input=$('#rvId'),id=(input?.value||'').trim();
 if(!RV_VALID(id))return toast('Enter a valid FPL manager ID');
 if(id===rvOwn()||RV.ids.includes(id))return toast('Manager already tracked');
 if(RV.ids.length>=20)return toast('Maximum 20 rivals');
 RV.ids.push(id);
 if(input)input.value='';
 rvSave();rvDraw();rvRefresh(false);
}
function rvAddTracked(id){
 const s=String(id||'');
 if(!RV_VALID(s)||s===rvOwn()||RV.ids.includes(s))return;
 if(RV.ids.length>=20)return toast('Maximum 20 rivals');
 RV.ids.push(s);
 rvSave();rvDraw();
 toast('Added manager to watchlist');
}
function rvRemove(id){
 RV.ids=RV.ids.filter(x=>x!==id);
 if(rvFxC()){
  const prune=list=>list.filter(x=>x!==id);
  const nextAll=prune(rvReadStoreList(RV_ALL_KEY));
  try{localStorage.setItem(RV_ALL_KEY,JSON.stringify(nextAll))}catch(_){}
  try{sessionStorage.setItem(RV_ALL_KEY,JSON.stringify(nextAll))}catch(_){}
  rvWriteCookieList(RV_ALL_KEY,nextAll);
  const own=rvOwn();
  if(own){const map=rvReadMgrMap();if(Array.isArray(map[own])){map[own]=prune(map[own].map(String));rvWriteMgrMap(map)}}
 }
 if(!RV.ladderIds.has(id)){RV.data.delete(id);RV.errors.delete(id);}
 RV.compareIds=RV.compareIds.filter(x=>x!==id);
 if(RV.drillId===id){RV.drillId=rvOwn()||RV.ids[0]||null;RV.drillGw=null}
 rvSave();rvSaveCache();rvDraw();
}
function rvDrillSelect(id,scroll=true){
 const s=String(id||'');
 if(!s)return;
 RV.viewMode='manager';
 RV.drillId=s;
 RV.drillGw=null;
 rvDraw();
 rvLoadSeasonInsights(s);
 rvMarketLoad();
 rvLadderLoad();
 if(scroll){
  requestAnimationFrame(()=>document.getElementById('rvDrilldown')?.scrollIntoView({behavior:'smooth',block:'start'}));
 }
}
async function rvSelectLadderEntry(entryId,label='',rank=null){
 const s=String(entryId||'');
 if(!RV_VALID(s))return toast('Official manager entry unavailable for this tier');
 RV.viewMode='manager';
 RV.ladderIds.add(s);
 RV.ladderMeta.set(s,{label:label||('Rank #'+rank),rank});
 RV.drillId=s;
 RV.drillGw=null;
 rvDraw();
 requestAnimationFrame(()=>document.getElementById('rvDrilldown')?.scrollIntoView({behavior:'smooth',block:'start'}));
 if(!RV.data.has(s)){
  try{
   const d=await api('/api/rivals/'+s,{timeout:45000,retries:0});
   if(String(d?.id)===s){RV.data.set(s,d);RV.errors.delete(s)}
  }catch(e){RV.errors.set(s,e.message||'Failed to load Rank Leader squad')}
  rvDraw();
 }
 rvLoadSeasonInsights(s);
 rvMarketLoad();
}
async function rvLoadTemplateTeam(limit,force=false){
 const n=Number(limit);
 if(![100,1000,10000,50000,100000].includes(n))return;
 RV.viewMode='template';
 RV.templateLimit=n;
 RV.templateError='';
 if(!force&&RV.templateCache.has(n)){
  rvDraw();
  requestAnimationFrame(()=>document.getElementById('rvDrilldown')?.scrollIntoView({behavior:'smooth',block:'start'}));
  return;
 }
 RV.templateBusy=true;
 rvDraw();
 requestAnimationFrame(()=>document.getElementById('rvDrilldown')?.scrollIntoView({behavior:'smooth',block:'start'}));
 try{
  const d=await api('/api/rivals/template-team/'+n+(force?'?refresh=1':''),{timeout:60000,retries:0});
  if(d?.players?.length===15)RV.templateCache.set(n,d);
  else throw Error('Template squad unavailable');
 }catch(e){
  RV.templateError=e.message||'Could not load template team.';
 }finally{
  RV.templateBusy=false;
  rvDraw();
 }
}
function rvExitTemplateMode(){
 RV.viewMode='manager';
 RV.drillId=rvActiveDrillId();
 rvDraw();
}
function rvDrillResetToOwn(){
 const own=rvOwn();
 if(!own)return;
 RV.viewMode='manager';
 RV.drillId=own;RV.drillGw=null;rvDraw();rvLoadSeasonInsights(own);
}

function rvSyncForManager(idOverride=null,force=false){
 const nextId=String(idOverride||'').trim();
 if(RV_VALID(nextId)){
  if(!state.managerId)state.managerId=nextId;
  if(RV.drillId!==nextId&&!RV.ids.includes(RV.drillId)&&!RV.ladderIds.has(RV.drillId)){RV.drillId=nextId;RV.drillGw=null;RV.viewMode='manager';}
  if(!RV.drillId){RV.drillId=nextId;RV.drillGw=null;RV.viewMode='manager';}
 }
 rvLoadIds();
 rvLoadCache();
 return rvBackgroundPopulate(force,RV_VALID(nextId)?nextId:null);
}
window.rvSyncForManager=rvSyncForManager;

async function rvBackgroundPopulate(force=false,idOverride=null){
 rvLoadIds();
 rvLoadCache();
 const own=RV_VALID(idOverride)?String(idOverride).trim():rvOwn();
 const ids=[...new Set([own,...RV.ids].filter(Boolean))];
 if(!ids.length)return;
 if(!RV.drillId||(!RV.ids.includes(RV.drillId)&&RV.drillId!==own&&!RV.ladderIds.has(RV.drillId))){RV.drillId=own||RV.ids[0]||null;}
 if(RV.bgBusy){
  if(RV.bgOwn===own&&RV.bgPromise&&(!force||(Date.now()-(RV.bgStartedAt||0)<800)))return RV.bgPromise;
  try{RV.bgAbortCtrl?.abort()}catch(_){}
  RV.bgAbortCtrl=null;
 }
 const targets=force?ids:ids.filter(id=>!RV.data.has(id)||!RV.updated||(Date.now()-RV.updated)>90000);
 const needMarket=force||!RV.market||Date.now()-(RV.marketAttempt||0)>90000;
 const activeDrill=rvActiveDrillId();
 const needSeason=RV_VALID(activeDrill)&&(force||!RV.seasonCache.has(activeDrill));
 if(!targets.length&&!needMarket&&!needSeason){
  if(rvIsActive())rvDraw();
  return;
 }
 const sig=rvBgSignal();
 RV.bgBusy=true;RV.bgOwn=own;RV.bgStartedAt=Date.now();
 const task=(async()=>{
  try{
   for(let i=0;i<targets.length;i+=2){
    if(sig.aborted)break;
    await Promise.all(targets.slice(i,i+2).map(async id=>{
     try{
      const d=await api('/api/rivals/'+id+(force?'?refresh=1':''),{timeout:45000,retries:0,cache:force?'no-store':'default',signal:sig});
      if(sig.aborted)return;
      if(String(d.id)!==id)throw Error('Manager ID mismatch');
      if(RV.ids.includes(id)||id===rvOwn()){RV.data.set(id,d);RV.errors.delete(id);}
     }catch(_){}
    }));
    if(!sig.aborted){rvSaveCache();if(rvIsActive())rvDraw();}
   }
   if(!sig.aborted&&targets.length)RV.updated=Date.now();
   if(!sig.aborted&&needMarket&&!RV.marketBusy){
    RV.marketAttempt=Date.now();
    try{
     const m=await api('/api/rivals-market'+(force?'?refresh=1':''),{timeout:30000,retries:0,cache:force?'no-store':'default',signal:sig});
     if(!sig.aborted&&Array.isArray(m?.players)){RV.market=m;RV.marketError='';}
    }catch(_){}
   }
   const drill=rvActiveDrillId();
   if(!sig.aborted&&RV_VALID(drill)&&(force||!RV.seasonCache.has(drill))&&!RV.seasonBusy.has(drill)){
    try{
     const s=await api('/api/rivals/'+drill+'/season-insights'+(force?'?refresh=1':''),{timeout:45000,retries:0,cache:force?'no-store':'default',signal:sig});
     if(!sig.aborted&&String(s?.id)===drill)RV.seasonCache.set(drill,s);
    }catch(_){}
   }
   if(!sig.aborted){rvSaveCache();if(rvIsActive())rvDraw();}
  }finally{
   if(RV.bgPromise===task){RV.bgBusy=false;RV.bgPromise=null;}
  }
 })();
 RV.bgPromise=task;
 return task;
}
window.rvBackgroundPopulate=rvBackgroundPopulate;

async function rvRefresh(force=false){
 if(RV.busy||!rvIsActive())return;
 const ids=[...new Set([rvOwn(),...RV.ids].filter(Boolean))];
 if(!ids.length){rvLadderLoad(force);return}
 if(!force&&RV.bgBusy&&RV.bgPromise){try{await RV.bgPromise}catch(_){}}
 if(!rvIsActive())return;
 const targets=force?ids:ids.filter(id=>!RV.data.has(id)||!RV.updated||(Date.now()-RV.updated)>90000);
 if(!targets.length){
  const activeId=rvActiveDrillId();
  if(activeId)rvLoadSeasonInsights(activeId,false);
  rvMarketLoad(false);
  rvLadderLoad(false);
  return;
 }
 const sig=rvSignal();
 RV.busy=true;rvDraw();
 try{
  for(let i=0;i<targets.length;i+=2){
   if(!rvIsActive()||sig.aborted)break;
   await Promise.all(targets.slice(i,i+2).map(async id=>{
    try{
     const d=await api('/api/rivals/'+id+(force?'?refresh=1':''),{timeout:45000,retries:0,cache:force?'no-store':'default',signal:sig});
     if(sig.aborted)return;
     if(String(d.id)!==id)throw Error('Manager ID mismatch');
     if(RV.ids.includes(id)||id===rvOwn()){RV.data.set(id,d);RV.errors.delete(id)}
    }catch(e){
     if(sig.aborted||!rvIsActive())return;
     if(RV.ids.includes(id)||id===rvOwn())RV.errors.set(id,'Refresh failed · '+(e.message||'retry'));
    }
   }));
   if(rvIsActive()&&!sig.aborted){rvSaveCache();rvDraw();}
  }
  if(!sig.aborted){
   RV.updated=Date.now();
   rvSaveCache();
   if(force&&typeof toast==='function')toast('Rival Tracker refreshed');
  }
 }finally{
  RV.busy=false;
  if(rvIsActive()&&!sig.aborted){
   const activeId=rvActiveDrillId();
   if(activeId)rvLoadSeasonInsights(activeId,force);
   rvMarketLoad(force);
   rvLadderLoad(force);
   rvDraw();
  }
 }
}

async function rvMarketLoad(force=false){
 if(RV.marketBusy||!rvIsActive()||(!force&&RV.market&&Date.now()-(RV.marketAttempt||0)<90000)||(!force&&!RV.market&&Date.now()-(RV.marketAttempt||0)<15000))return;
 const sig=rvSignal();
 RV.marketBusy=true;RV.marketAttempt=Date.now();
 try{
  const d=await api('/api/rivals-market'+(force?'?refresh=1':''),{timeout:30000,retries:0,cache:force?'no-store':'default',signal:sig});
  if(!sig.aborted&&Array.isArray(d?.players)){RV.market=d;RV.marketError='';rvSaveCache();}
 }catch(e){if(!sig.aborted&&rvIsActive())RV.marketError=e.message||'Market unavailable'}
 finally{RV.marketBusy=false;if(rvIsActive()&&!sig.aborted){rvDraw();if(document.getElementById('rvCompareDlg')?.open)rvOpenCompare()}}
}

async function rvLadderLoad(force=false){
 if(rvFxC()||RV.ladderBusy||!rvIsActive())return;
 if(!force&&RV.ladder&&Date.now()-(RV.ladderFetchedAt||0)<180000)return;
 const sig=rvSignal();
 RV.ladderBusy=true;rvDraw();
 try{
  const d=await api('/api/rivals/rank-ladder'+(force?'?refresh=1':''),{timeout:35000,retries:0,cache:force?'no-store':'default',signal:sig});
  if(!sig.aborted&&Array.isArray(d?.tiers)){RV.ladder=d;RV.ladderFetchedAt=Date.now()}
 }catch(_){}
 finally{RV.ladderBusy=false;if(rvIsActive()&&!sig.aborted)rvDraw()}
}

async function rvLoadSeasonInsights(id,force=false){
 const s=String(id||'');
 if(!RV_VALID(s)||!rvIsActive()||(!force&&RV.seasonCache.has(s))||RV.seasonBusy.has(s))return;
 const sig=rvSignal();
 RV.seasonBusy.add(s);rvDraw();
 try{
  const d=await api('/api/rivals/'+s+'/season-insights'+(force?'?refresh=1':''),{timeout:45000,retries:0,cache:force?'no-store':'default',signal:sig});
  if(!sig.aborted&&String(d?.id)===s){RV.seasonCache.set(s,d);rvSaveCache();}
 }catch(_){}
 finally{RV.seasonBusy.delete(s);if(rvIsActive()&&!sig.aborted)rvDraw()}
}

async function rvLoadDrillGw(id,gw){
 const key=id+':'+gw;
 if(RV.gwCache.has(key)||RV.gwBusyKey===key)return;
 RV.gwBusyKey=key;rvDraw();
 try{
  const d=await api('/api/rivals/'+id+'/gw/'+gw,{timeout:45000,retries:0});
  if(String(d?.id)===String(id)&&d.players?.length===15)RV.gwCache.set(key,d);
 }catch(_){}
 finally{if(RV.gwBusyKey===key)RV.gwBusyKey=null;rvDraw()}
}

function rvChipName(name){return ({bboost:'Bench Boost',freehit:'Free Hit','3xc':'Triple Captain',wildcard:'Wildcard',manager:'Assistant Manager'})[name]||name||'No active chip'}
function rvChipCode(name){const n=String(name||'').toLowerCase();if(n.includes('wild')||n==='wc')return 'WC';if(n.includes('bench')||n==='bb')return 'BB';if(n.includes('free')||n==='fh')return 'FH';if(n.includes('3xc')||n.includes('triple')||n==='tc')return 'TC';return ''}
function rvChipStateList(d){
 const pickGw=Number(d?.pick_gw||d?.gw||1);
 if(Array.isArray(d?.chip_states)&&d.chip_states.length){
  return d.chip_states.map(c=>({
   code:c.code,
   usedGw:c.used_gw||null,
   played:!!c.played,
   available:!!c.available,
   state:c.state||(c.played?'used':(c.available?'available':'locked')),
   window:Array.isArray(c.window)?c.window:null,
   targetGw:Number(c.target_gw||c.used_gw||pickGw),
  }));
 }
 const refGw=Number(d?.gw||pickGw);
 const maxGw=Math.max(refGw,pickGw);
 const used=new Map();
 const sameHalf=g=>Number.isInteger(g)&&g>=1&&g<=maxGw&&(g<=19)===(refGw<=19);
 for(const c of (d?.chips||[])){
  const code=rvChipCode(c?.name),g=Number(c?.gw);
  if(code&&sameHalf(g))used.set(code,g);
 }
 const activeCode=rvChipCode(d?.chip);
 if(activeCode&&sameHalf(pickGw))used.set(activeCode,pickGw);
 return ['WC','BB','FH','TC'].map(code=>{
  const played=used.has(code);
  const startMin=(code==='WC'||code==='FH')?2:1;
  const available=!played&&refGw>=startMin;
  return {code,usedGw:used.get(code)||null,played,available,state:played?'used':(available?'available':'locked'),window:null,targetGw:used.get(code)||pickGw};
 });
}
function rvChipTip(c){
 if(c.played)return c.code+' played in GW '+c.usedGw+' · click to view GW '+c.usedGw+' squad';
 if(c.available)return c.code+' available'+(c.window?' (GW '+c.window[0]+'–'+c.window[1]+')':'')+' · click to view current squad';
 return c.code+(c.state==='locked'&&c.window?' opens GW '+c.window[0]:' not available this week');
}
function rvChipButtonsHtml(d,managerId,stopProp=false){
 return rvChipStateList(d).map(c=>{
  const played=!!c.played;
  const cls='rv-chip-pill '+(c.available?'rv-chip-avail':(played?'rv-chip-used':'rv-chip-locked'));
  const sub=c.code+' '+(played?'Used':((Array.isArray(d?.chip_states)&&d.chip_states.length)||Array.isArray(d?.chips)?'Not used':'Unknown'));
  return '<button type="button" class="'+cls+'" data-code="'+c.code+'" onclick="'+(stopProp?'event.stopPropagation();':'')+'rvChipOpen('+Number(managerId)+','+Number(c.targetGw)+',\''+c.code+'\','+c.played+')" title="'+esc(rvChipTip(c))+'" aria-label="'+esc(rvChipTip(c))+'"><img class="rv-chip-img" src="/assets/chips/'+c.code+'.png" alt="'+c.code+'" loading="lazy">'+(sub?'<span class="rv-chip-sub">'+esc(sub)+'</span>':'')+'</button>';
 }).join('');
}

function rvClub(p,cls='rv-club'){
 const urls=(p?.badge_urls||[]).filter(u=>typeof u==='string'&&/^https:\/\/resources\.premierleague\.com\//.test(u));
 if(!urls.length)return '';
 return '<img class="'+cls+'" src="'+esc(urls[0])+'" data-rv-urls="'+esc(JSON.stringify(urls))+'" data-rv-index="0" alt="'+esc((p.team_short||p.team||'Club')+' crest')+'" decoding="async" onerror="rvClubNext(this)">';
}
function rvClubNext(img){let u=[];try{u=JSON.parse(img.dataset.rvUrls||'[]')}catch(_){}const i=+img.dataset.rvIndex+1;if(i<u.length){img.dataset.rvIndex=i;img.src=u[i]}else img.hidden=true}

async function rvProfile(id){
 if(!Number.isSafeInteger(id)||id<=0)return;
 ['rvPitchDlg','rvInPlayDlg','rvCompareDlg','rvInfoDlg'].forEach(did=>{const el=document.getElementById(did);if(el?.open)el.close()});
 if(!mpProfilePlayer(id,'rival')){try{state.catalog=await api('/api/catalog')}catch(_){}}
 mpProfile(id,'rival');
}

function rvEnsureDialog(id,wide=false,compact=false){
 let dlg=document.getElementById(id);
 if(!dlg){
  dlg=document.createElement('dialog');
  dlg.id=id;
  document.body.appendChild(dlg);
 }
 dlg.className='rv-dialog'+(wide?' rv-dialog-wide':compact?' rv-dialog-compact':'');
 return dlg;
}

function rvPlayerFxHtml(p,gw){
 if(typeof sharedFixtureChip==='function'&&p.team_id&&state.teamMatrix){
  const html=sharedFixtureChip({team_id:p.team_id,weeks:[]},gw,'rv-pcard-fx');
  if(html&&!html.includes('blank'))return html;
 }
 const fx=Array.isArray(p.fixtures)?p.fixtures:[];
 if(fx.length){
  const txt=fx.map(f=>f.opp+' ('+(f.home?'H':'A')+')').join(', ');
  return '<span class="rv-pcard-fx">'+esc(txt)+'</span>';
 }
 return '<span class="rv-pcard-fx">'+(p.team?esc(p.team):'—')+'</span>';
}

function rvModalFxCellHtml(x,gw){
 const fx=Array.isArray(x.fixtures)&&x.fixtures[0]?x.fixtures[0]:null;
 let fdr=null;
 if(typeof sharedFixtureWeek==='function'&&x.team_id&&state.teamMatrix){
  const w=sharedFixtureWeek({team_id:x.team_id,weeks:[]},gw);
  const mf=(w?.fixtures||[])[0];
  if(mf&&mf.fdr!=null)fdr=mf.fdr;
 }
 const fCls=(typeof fdrClassVal==='function'&&fdr!=null)?fdrClassVal(fdr):'vfdrGrey';
 if(!fx){
  if(typeof sharedFixtureChip==='function'&&x.team_id&&state.teamMatrix){
   const ch=sharedFixtureChip({team_id:x.team_id,weeks:[]},gw,'rv-modal-fx');
   if(ch&&!ch.includes('blank'))return ch.replace(/\s+\(([HA])\)/g,'($1)');
  }
  return '<span class="rv-modal-fx vfdrUnknown">—</span>';
 }
 const lbl=fx.opp+'('+(fx.home?'H':'A')+')';
 return '<span class="rv-modal-fx vortex-fdr '+fCls+'">'+esc(lbl)+'</span>';
}

function rvPitchHtml(d,otherPlayers=null,gwOverride=null){
 const players=d?.players||[];
 if(!players.length)return '<p class="rv-sub">Published squad unavailable.</p>';
 const gw=gwOverride||d?.pick_gw||d?.gw||1;
 const otherSet=otherPlayers?new Set(otherPlayers.map(x=>x.id)):null;
 const card=(p,benchIdx=-1)=>{
  const diff=otherSet&&!otherSet.has(p.id);
  const arm=p.is_captain?'C':p.is_vice?'V':'';
  const ptsTxt=p.contribution!=null?rvNum(p.contribution)+' pts':(p.points!=null?rvNum(p.points)+' pts':'—');
  const benchLbl=benchIdx===0?'GKP':benchIdx===1?'1st':benchIdx===2?'2nd':benchIdx===3?'3rd':'';
  return '<button type="button" class="rv-pcard'+(diff?' rv-diff':'')+'" onclick="rvProfile('+Number(p.id)+')">'+
   (benchIdx>=0?'<span class="rv-bench-lbl">'+benchLbl+'</span>':'')+
   '<div class="rv-pcard-top">'+rvClub(p,'rv-pcard-crest')+imgTag(p,'rv-pcard-photo')+
   (arm?'<span class="rv-pcard-arm">'+arm+'</span>':'')+
   '<span class="rv-pcard-pts">'+esc(ptsTxt)+'</span></div>'+
   '<div class="rv-pcard-nm">'+esc(p.name||'Player')+'</div>'+
   rvPlayerFxHtml(p,gw)+
  '</button>';
 };
 const starters=players.filter(x=>x.position<=11);
 const bench=players.filter(x=>x.position>11).sort((a,b)=>a.position-b.position);
 return '<div class="rv-pitch-shell"><div class="rv-site-pitch"><div class="rv-goalTop"></div><div class="rv-boxTop"></div><div class="rv-boxBottom"></div>'+
  [1,2,3,4].map(t=>'<div class="rv-pitch-row">'+starters.filter(x=>x.type===t).map(x=>card(x)).join('')+'</div>').join('')+
  '</div><div class="rv-pitch-bench"><h3 class="rv-bench-title">Substitutes</h3><div class="rv-bench-row">'+bench.map((x,i)=>card(x,i)).join('')+'</div></div></div>';
}

async function rvChipOpen(mid,gw,code='',played=true){
 if(!RV_VALID(mid)||!Number.isInteger(gw)||gw<1||gw>38)return;
 const dlg=rvEnsureDialog('rvPitchDlg',false);
 const token=(RV.chipToken||0)+1;RV.chipToken=token;
 const label=code?(played?code+' Played · GW '+gw:code+' Available · Current GW '+gw):'GW '+gw;
 dlg.innerHTML='<div class="rv-dialog-head"><h3 id="rvPitchDlgTitle">'+esc(label)+'</h3><button type="button" class="rv-dialog-close" aria-label="Close squad pitch" onclick="this.closest(\'dialog\').close()">×</button></div><div class="rv-pitch-body" role="status">Loading squad pitch…</div>';
 if(!dlg.open)dlg.showModal();
 try{
  const cached=RV.data.get(String(mid));
  let d=(cached&&Number(cached.pick_gw)===gw&&cached.players?.length===15)?cached:RV.gwCache.get(mid+':'+gw);
  if(!d){
   d=await api('/api/rivals/'+mid+'/gw/'+gw,{timeout:45000,retries:0});
   if(d?.players?.length===15)RV.gwCache.set(mid+':'+gw,d);
  }
  if(RV.chipToken!==token||!dlg.open)return;
  if(+d.id!==+mid||d.players?.length!==15)throw Error('Published squad unavailable');
  dlg.querySelector('#rvPitchDlgTitle').textContent=(d.manager||d.team)+' · '+label+' · '+rvNum(d.live_net)+' pts';
  dlg.querySelector('.rv-pitch-body').innerHTML=rvPitchHtml(d,null,gw);
 }catch(e){
  if(RV.chipToken===token&&dlg.open)dlg.querySelector('.rv-pitch-body').innerHTML='<p class="rv-error">'+esc(e.message||'Squad unavailable.')+'</p>';
 }
}

function rvOpenInPlay(id,kind){
 const d=RV.data.get(String(id)),p=d?.in_play;
 if(!d||!p)return;
 const dlg=rvEnsureDialog('rvInPlayDlg',false,true);
 const isStart=kind==='tostart';
 const ids=isStart?(p.to_start_ids||[]):(p.started_ids||p.player_ids||[]);
 const players=(d.players||[]).filter(x=>ids.includes(x.id));
 if(!isStart){
  players.sort((a,b)=>(b.playing_now?1:0)-(a.playing_now?1:0)||(b.contribution??0)-(a.contribution??0));
 }
 const gw=d.pick_gw||d.gw||1;
 const title=(d.manager||d.team)+' · GW '+rvNum(gw)+' · '+(isStart?'Yet to Start ('+players.length+')':'Playing / Played ('+players.length+')');
 const colgroup=isStart
  ?'<colgroup><col style="width:35%"><col style="width:18%"><col style="width:23%"><col style="width:24%"></colgroup>'
  :'<colgroup><col style="width:39%"><col style="width:19%"><col style="width:24%"><col style="width:18%"></colgroup>';
 const body=players.length
  ?'<table class="rv-modal-table">'+colgroup+'<thead><tr><th>Player</th><th>Team</th><th>'+(isStart?'Fixture':'Status')+'</th><th>'+(isStart?'Kickoff':'Pts')+'</th></tr></thead><tbody>'+
   players.map(x=>{
    const fx=Array.isArray(x.fixtures)&&x.fixtures[0]?x.fixtures[0]:null;
    const ko=fx?.kickoff?new Date(fx.kickoff).toLocaleString([],{weekday:'short',hour:'2-digit',minute:'2-digit',hour12:false}):'Sched.';
    const st=x.playing_now?'<span class="rv-badge-live">LIVE '+rvNum(x.minutes)+'\'</span>':'<span class="rv-badge-ft">FT '+rvNum(x.minutes)+'\'</span>';
    const pts=x.contribution!=null?rvNum(x.contribution)+' pts':rvNum(x.points)+' pts';
    const teamCell='<span class="rv-modal-team">'+rvClub(x,'rv-club')+'<span>'+esc(x.team||'—')+'</span></span>';
    return '<tr><td><button type="button" class="rv-modal-player" onclick="rvProfile('+Number(x.id)+')" title="'+esc(x.name)+'">'+imgTag(x,'')+ '<span>'+esc(x.name)+'</span></button></td><td>'+teamCell+'</td><td>'+(isStart?rvModalFxCellHtml(x,gw):st)+'</td><td><strong>'+(isStart?esc(ko):esc(pts))+'</strong></td></tr>';
   }).join('')+'</tbody></table>'
  :'<p class="rv-sub">'+(isStart?'No players left to start this gameweek.':'No players have started or played yet this gameweek.')+'</p>';
 dlg.innerHTML='<div class="rv-dialog-head"><h3>'+esc(title)+'</h3><button type="button" class="rv-dialog-close" aria-label="Close" onclick="this.closest(\'dialog\').close()">×</button></div>'+body;
 if(!dlg.open)dlg.showModal();
}

function rvToggleCompare(id,checked){
 const s=String(id);
 if(checked){
  if(RV.compareIds.includes(s))return;
  if(RV.compareIds.length>=2){toast('Select up to 2 managers to compare');rvDraw();return}
  RV.compareIds.push(s);
 }else{
  RV.compareIds=RV.compareIds.filter(x=>x!==s);
 }
 rvDraw();
}
function rvClearCompare(){RV.compareIds=[];rvDraw()}

function rvComputeProbableMoves(d){
 const byId=new Map((Array.isArray(state.playerDb)&&state.playerDb.length?state.playerDb:(Array.isArray(state.players)?state.players:[])).map(p=>[Number(p.id),p]));
 const pool=RV.market?.players?.length?RV.market.players:[...byId.values()].map(p=>({id:p.id,name:p.name,element_type:p.element_type,team_id:p.team_id,status:p.status||'a',price_tenths:p.price_tenths,transfers_in_event:p.transfers_in_event||0,transfers_out_event:p.transfers_out_event||0}));
 const marketById=new Map(pool.map(p=>[Number(p.id),p]));
 const owned=new Set((d?.players||[]).map(p=>Number(p.id)));
 const clubCount=new Map();
 (d?.players||[]).forEach(p=>clubCount.set(p.team_id,(clubCount.get(p.team_id)||0)+1));
 const candidatesOut=[...(d?.players||[])].map(p=>{
  const mk=marketById.get(Number(p.id)),vx=byId.get(Number(p.id));
  const outCnt=Number(mk?.transfers_out_event||0);
  const xp=vx?.next_xpts!=null?Number(vx.next_xpts):0;
  const flagPen=p.status==='i'||p.status==='u'||p.status==='s'?300000:(p.status==='d'?120000:0);
  const lowXpPen=xp<2.4?Math.round((2.6-xp)*25000):0;
  return {p,mk,vx,outCnt,xp,score:outCnt+flagPen+lowXpPen};
 }).sort((a,b)=>b.score-a.score);
 const suggested=[],usedIn=new Set();
 for(const item of candidatesOut){
  if(suggested.length>=2)break;
  const sale=(item.p.selling_price_tenths??item.p.price_tenths);
  const budget=(d.bank!=null&&sale!=null)?(d.bank+sale):null;
  const itemType=item.p.type||item.vx?.element_type;
  const ins=pool.filter(m=>{
   const mid=Number(m.id);
   if(owned.has(mid)||usedIn.has(mid))return false;
   if((m.element_type||m.type)!==itemType)return false;
   if(m.status&&m.status!=='a')return false;
   if((clubCount.get(m.team_id)||0)-(m.team_id===item.p.team_id?1:0)>=3)return false;
   if(budget!=null&&m.price_tenths!=null&&m.price_tenths>budget)return false;
   return (m.transfers_in_event||0)>0||((byId.get(mid)?.next_xpts||0)>item.xp+0.8);
  }).sort((a,b)=>{
   const xa=byId.get(Number(a.id))?.next_xpts??0,xb=byId.get(Number(b.id))?.next_xpts??0;
   return ((b.transfers_in_event||0)+(xb*8000))-((a.transfers_in_event||0)+(xa*8000));
  });
  if(ins.length){
   usedIn.add(Number(ins[0].id));
   suggested.push({out:item.p,in:ins[0],inVx:byId.get(Number(ins[0].id)),outVx:item.vx});
  }
 }
 // Estimate Next-GW projected XI xPts & predicted captain
 const squad=(d?.players||[]).map(p=>{
  const vx=byId.get(Number(p.id));
  const xp=vx?.next_xpts!=null?Number(vx.next_xpts):(p.status&&p.status!=='a'?0:2.2);
  return {...p,xp};
 });
 const starters=squad.filter(p=>p.position<=11);
 const sortedStarters=[...starters].sort((a,b)=>b.xp-a.xp);
 const projCap=sortedStarters[0]||squad.find(p=>p.is_captain)||null;
 const curCap=squad.find(p=>p.is_captain)||projCap;
 const baseNextXp=starters.reduce((s,p)=>s+p.xp,0)+(projCap?projCap.xp:0);
 const ftCap=Math.max(1,Math.min(2,Number(d?.next_ft||1)));
 return {suggested,ftCap,nextXp:byId.size?baseNextXp:null,projCap,curCap,byId};
}

function rvCompareForecastHtml(d){
 const nextGw=d?.next_gw||(Number(d?.pick_gw||1)+1);
 const {suggested,ftCap,nextXp,projCap,curCap}=rvComputeProbableMoves(d);
 const showMoves=suggested.slice(0,ftCap);
 const capName=projCap?.name||curCap?.name||'—';
 const capNote=projCap&&curCap&&projCap.id!==curCap.id?capName:capName;
 const xpTxt=nextXp!=null?nextXp.toFixed(1)+' xPts':'—';
 const movesHtml=showMoves.length
  ?showMoves.map(m=>'<span class="rv-cmp-mv"><span class="rv-down">'+esc(m.out.name)+'</span><span class="rv-cmp-mv-arr">→</span><span class="rv-up">'+esc(m.in.name)+'</span></span>').join('')
  :'<span class="rv-tr-none">Hold FT (Roll)</span>';
 return '<div class="rv-cmp-fc">'+
  '<div class="rv-cmp-fc-stats">'+
   '<span class="rv-cmp-fc-gw">GW'+rvNum(nextGw)+' Forecast</span>'+
   '<span class="rv-cmp-fc-meta"><span>Proj <b>'+esc(xpTxt)+'</b></span><span>Cap <b>'+esc(capNote)+'</b></span><span>Bank <b>'+rvMoney(d.bank)+'</b></span><span><b>'+(d.next_ft!=null?d.next_ft+' FT':'FT —')+'</b></span></span>'+
  '</div>'+
  '<div class="rv-cmp-fc-moves"><span class="rv-cmp-fc-lbl">Probable Move</span>'+movesHtml+'</div>'+
 '</div>';
}

function rvOpenCompare(){
 if(RV.compareIds.length!==2)return toast('Select 2 managers to compare');
 const a=RV.data.get(RV.compareIds[0]),b=RV.data.get(RV.compareIds[1]);
 if(!a||!b)return toast('Wait for both managers to finish loading');
 if(!RV.market&&!RV.marketBusy)rvMarketLoad();
 const dlg=rvEnsureDialog('rvCompareDlg',true);
 const am=new Set((a.players||[]).map(x=>x.id)),bm=new Set((b.players||[]).map(x=>x.id));
 const common=(a.players||[]).filter(x=>bm.has(x.id)).length;
 const gwGap=rvGap(a.live_net,b.live_net),totGap=rvGap(a.live_total,b.live_total);
 dlg.innerHTML='<div class="rv-dialog-head"><h3>Compare · '+esc(a.manager||a.team)+' vs '+esc(b.manager||b.team)+'</h3><button type="button" class="rv-dialog-close" aria-label="Close comparison" onclick="this.closest(\'dialog\').close()">×</button></div>'+
  '<div class="rv-compare-headbar">'+
   '<div class="rv-compare-kpi"><span>GW '+rvNum(a.pick_gw)+' Score</span><b>'+rvNum(a.live_net)+' vs '+rvNum(b.live_net)+'</b></div>'+
   '<div class="rv-compare-kpi"><span>Total Score</span><b>'+rvNum(a.live_total)+' vs '+rvNum(b.live_total)+'</b></div>'+
   '<div class="rv-compare-kpi"><span>GW / Total Diff</span><b>'+rvDiff(gwGap)+' / '+rvDiff(totGap)+'</b></div>'+
   '<div class="rv-compare-kpi"><span>Shared / Diffs</span><b>'+common+'/15 · '+(15-common)+'</b></div>'+
  '</div>'+
  '<div class="rv-compare-split">'+
   '<div><div class="rv-sub" style="margin:0 0 6px;font-weight:750">'+esc(a.manager||a.team)+' ('+esc(a.team||'')+') · Rank '+rvNum(a.official_rank)+'</div>'+rvPitchHtml(a,b.players||[],a.pick_gw)+rvCompareForecastHtml(a)+'</div>'+
   '<div><div class="rv-sub" style="margin:0 0 6px;font-weight:750">'+esc(b.manager||b.team)+' ('+esc(b.team||'')+') · Rank '+rvNum(b.official_rank)+'</div>'+rvPitchHtml(b,a.players||[],b.pick_gw)+rvCompareForecastHtml(b)+'</div>'+
  '</div>';
 if(!dlg.open)dlg.showModal();
}

function rvOpenInfoModal(title,html){
 const dlg=rvEnsureDialog('rvInfoDlg',false);
 dlg.innerHTML='<div class="rv-dialog-head"><h3>'+esc(title)+'</h3><button type="button" class="rv-dialog-close" aria-label="Close" onclick="this.closest(\'dialog\').close()">×</button></div>'+html;
 if(!dlg.open)dlg.showModal();
}

function rvOpenTransfersModal(d){
 const rows=Array.isArray(d?.transfers)?d.transfers:[];
 if(!rvFxC()){
  const html=rows.length
   ?'<table class="rv-modal-table"><thead><tr><th>GW</th><th>Out</th><th>In</th></tr></thead><tbody>'+
    rows.map(r=>'<tr><td>GW '+rvNum(r.gw)+'</td><td class="rv-down">'+esc(r.out)+'</td><td class="rv-up">'+esc(r.in)+'</td></tr>').join('')+
    '</tbody></table>'
   :'<p class="rv-sub">No transfers recorded this season.</p>';
  rvOpenInfoModal((d?.manager||d?.team)+' · Season Transfers',html);
  return;
 }
 let dlg=document.getElementById('rvTrDlg');
 if(!dlg){
  dlg=document.createElement('dialog');
  dlg.id='rvTrDlg';
  dlg.className='rv-dialog';
  dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close()});
  document.body.appendChild(dlg);
 }else if(!dlg.classList.contains('rv-dialog')){
  dlg.classList.add('rv-dialog');
 }
 const curGw=d?.pick_gw;
 const mgr=d?.manager||d?.team||('ID '+d?.id);
 const count=rows.length;
 const gwMoves=curGw?rows.filter(r=>r.gw===curGw).length:0;
 const subTxt=count+' transfer'+(count===1?'':'s')+(curGw?' · '+gwMoves+' in GW '+rvNum(curGw):'')+' · Season History';
 const rowsHtml=count
  ?'<table class="rv-tr-dlg-tbl"><colgroup><col style="width:18%"><col style="width:41%"><col style="width:41%"></colgroup><thead><tr><th>GW</th><th>Out</th><th>In</th></tr></thead><tbody>'+
    rows.map(r=>'<tr'+(curGw&&r.gw===curGw?' class="is-cur-gw"':'')+'><td>GW '+rvNum(r.gw)+'</td><td class="rv-tr-dlg-out">'+esc(r.out||'—')+'</td><td class="rv-tr-dlg-in">'+esc(r.in||'—')+'</td></tr>').join('')+
    '</tbody></table>'
  :'<p class="rv-tr-dlg-empty">No transfers recorded this season.</p>';
 dlg.innerHTML='<div class="rv-tr-dlg-head">'+
   '<div class="rv-tr-dlg-head-txt"><strong>'+esc(mgr)+'</strong><small>'+esc(subTxt)+'</small></div>'+
   '<button type="button" class="rv-tr-dlg-close" aria-label="Close transfers" onclick="this.closest(\'dialog\').close()">×</button>'+
  '</div>'+
  '<div class="rv-tr-dlg-body">'+rowsHtml+'</div>';
 if(!dlg.open)dlg.showModal();
}

function rvRankArrowHtml(v,withDelta=false){
 if(!Number.isInteger(v)||v===0)return '<span class="rv-flat">—</span>';
 const up=v>0;
 return '<span class="rv-rank-delta '+(up?'rv-up':'rv-down')+'">'+(up?'▲':'▼')+(withDelta?' '+rvShortRank(Math.abs(v)):'')+'</span>';
}

function rvTransfersCompactHtml(d){
 const gw=d?.pick_gw;
 const moves=(d?.transfers||[]).filter(t=>t.gw===gw);
 if(!moves.length){
  const chip=rvChipCode(d?.chip);
  return chip==='WC'||chip==='FH'?'<span class="rv-tr-none">'+chip+'</span>':'<span class="rv-tr-none">—</span>';
 }
 if(rvFxC()){
  return '<button type="button" class="rv-tr-more rv-tr-click-btn" onclick="event.stopPropagation();rvOpenTransfersModal(RV.data.get(\''+Number(d.id)+'\'))" title="'+esc(moves.length+' transfer'+(moves.length===1?'':'s')+' in GW'+gw+' — click to view all')+'">+Click</button>';
 }
 const shown=moves.slice(0,3).map(m=>'<div class="rv-tr-item" title="'+esc(m.out+' → '+m.in)+'"><span class="rv-tr-out">'+esc(m.out)+'</span><span class="rv-tr-arr">→</span><span class="rv-tr-in">'+esc(m.in)+'</span></div>').join('');
 const more=moves.length>3?'<button type="button" class="rv-tr-more" onclick="rvOpenTransfersModal(RV.data.get(\''+Number(d.id)+'\'))" title="View all transfers">+'+(moves.length-3)+' more</button>':'';
 return '<div class="rv-tr-list">'+shown+more+'</div>';
}

function rvInPlayHtml(id,d,err){
 const ip=d?.in_play;
 const hasSplit=!err&&Number.isInteger(ip?.to_start_count)&&Number.isInteger(ip?.started_count)&&Number.isInteger(ip?.denominator);
 if(!hasSplit){
  const cnt=ip?.count,den=ip?.denominator;
  if(!err&&Number.isInteger(cnt)&&Number.isInteger(den))return '<span class="rv-ip-wrap"><button type="button" class="rv-ip-btn rv-ip-playing" onclick="rvOpenInPlay(\''+id+'\',\'playing\')">'+cnt+'</button><span class="rv-ip-den">/'+den+'</span></span>';
  return '<span class="rv-flat">—</span>';
 }
 return '<span class="rv-ip-wrap" title="Click left number for yet to start ('+ip.to_start_count+'), right number for playing/played ('+ip.started_count+')">'+
  '<button type="button" class="rv-ip-btn rv-ip-tostart" onclick="rvOpenInPlay(\''+id+'\',\'tostart\')" aria-label="Yet to start: '+ip.to_start_count+'">'+ip.to_start_count+'</button>'+
  '<span class="rv-ip-sep">-</span>'+
  '<button type="button" class="rv-ip-btn rv-ip-playing" onclick="rvOpenInPlay(\''+id+'\',\'playing\')" aria-label="Playing or played: '+ip.started_count+'">'+ip.started_count+'</button>'+
  '<span class="rv-ip-den">/'+ip.denominator+'</span></span>';
}

function rvMoveAnalysisHtml(d){
 if(!d||d.players?.length!==15)return '';
 const nextGw=d.next_gw||(Number(d.pick_gw||1)+1);
 const ftText=d.next_ft!=null?d.next_ft+' FT':'FT n/a';
 const bankText=rvMoney(d.bank);
 const flagged=(d.players||[]).filter(p=>p.status&&p.status!=='a');
 const {suggested}=rvComputeProbableMoves(d);
 const availChips=rvChipStateList(d).filter(c=>!c.played).map(c=>c.code);
 const bullets=[];
 bullets.push('GW'+nextGw+' setup: '+ftText+' available with '+bankText+' ITB'+(availChips.length?' · Unused chips: '+availChips.join(', '):' · No chips left in this half')+'.');
 if(flagged.length){
  bullets.push('Squad flags: '+flagged.slice(0,3).map(f=>f.name+' ('+(f.status==='d'?'Doubt':'Out/Flag')+')').join(', ')+'.');
 }else{
  bullets.push('All 15 squad slots currently carry clean availability going into GW'+nextGw+'.');
 }
 if(suggested.length){
  const top=suggested[0];
  const dxp=(top.inVx?.next_xpts!=null&&top.outVx?.next_xpts!=null)?' ('+(Number(top.inVx.next_xpts)-Number(top.outVx.next_xpts)>=0?'+':'')+(Number(top.inVx.next_xpts)-Number(top.outVx.next_xpts)).toFixed(1)+' xPts)':'';
  bullets.push('Primary projected route: '+top.out.name+' → '+top.in.name+dxp+' within club & budget constraints.');
 }
 if(window.VX_RIVALS_FIX_8){
  const fitCount=(d.players||[]).length-flagged.length;
  const chipTxt=availChips.length?availChips.join(', ')+' left':'No chips left';
  const chipsHtml='<div class="rv-analysis-chips">'+
   '<span class="rv-analysis-chip is-info">'+esc(ftText)+'</span>'+
   '<span class="rv-analysis-chip">'+esc(bankText)+' ITB</span>'+
   '<span class="rv-analysis-chip '+(flagged.length?'is-warn':'is-good')+'">'+(flagged.length?(flagged.length+' flag'+(flagged.length>1?'s':'')):(fitCount+'/15 fit'))+'</span>'+
   '<span class="rv-analysis-chip">'+esc(chipTxt)+'</span>'+
  '</div>';
  return '<div class="rv-analysis"><div class="rv-subhead-row" style="margin-bottom:4px"><button type="button" class="rv-subhead-btn" onclick="rvMarketLoad()">Next-GW Move Analysis <small>GW'+rvNum(nextGw)+'</small></button></div>'+
   chipsHtml+
   (suggested.length?'<div class="rv-analysis-moves">'+suggested.map(m=>'<div class="rv-analysis-move"><span><span class="rv-down">'+esc(m.out.name)+'</span> <span class="rv-tr-arr">→</span> <span class="rv-up">'+esc(m.in.name)+'</span></span><span>'+rvMoney(m.in.price_tenths)+' · '+rvNum(m.in.transfers_in_event)+' in</span></div>').join('')+'</div>':'')+
  '</div>';
 }
 return '<div class="rv-analysis"><div class="rv-subhead-row" style="margin-bottom:4px"><button type="button" class="rv-subhead-btn" onclick="rvMarketLoad()">Next-GW Move Analysis <small>GW'+rvNum(nextGw)+'</small></button></div>'+
  '<ul class="rv-analysis-bullets">'+bullets.map(b=>'<li>'+esc(b)+'</li>').join('')+'</ul>'+
  (suggested.length?'<div class="rv-analysis-moves">'+suggested.map(m=>'<div class="rv-analysis-move"><span><span class="rv-down">'+esc(m.out.name)+'</span> <span class="rv-tr-arr">→</span> <span class="rv-up">'+esc(m.in.name)+'</span></span><span>'+rvMoney(m.in.price_tenths)+' · '+rvNum(m.in.transfers_in_event)+' in</span></div>').join('')+'</div>':'')+
 '</div>';
}

function rvChartShow(hit,wrap){
 const svg=wrap?.querySelector('.rv-journey-svg'),tip=wrap?.querySelector('.rv-chart-tip');
 if(!svg||!tip||!hit)return;
 const x=+hit.dataset.x,y=+hit.dataset.y,gw=+hit.dataset.gw;
 const xl=svg.querySelector('.rv-chart-xline'),dot=svg.querySelector('.rv-chart-active-dot');
 if(xl){xl.setAttribute('x1',x);xl.setAttribute('x2',x);xl.removeAttribute('hidden')}
 if(dot){dot.setAttribute('cx',x);dot.setAttribute('cy',y);dot.removeAttribute('hidden')}
 const chip=hit.dataset.chip||'',rank=hit.dataset.rank||'—',delta=hit.dataset.delta||'';
 const dcls=hit.dataset.dcls||'rv-flat',net=hit.dataset.net||'—',cost=+hit.dataset.cost||0;
 const avg=hit.dataset.avg||'',tot=hit.dataset.tot||'—';
 const vsAvg=(avg&&hit.dataset.netnum!=='')?(Number(hit.dataset.netnum)-Number(avg)):null;
 tip.innerHTML='<div class="rv-chart-tip-head"><span>'+(rvFxC()?'GW ':'Gameweek ')+gw+'</span>'+(chip?'<span class="rv-chart-tip-chip">'+esc(chip)+'</span>':'')+'</div>'+
  '<div class="rv-chart-tip-row"><span>Overall Rank</span><b>'+esc(rank)+(delta?' <em class="'+dcls+'" style="font-style:normal">'+esc(delta)+'</em>':'')+'</b></div>'+
  '<div class="rv-chart-tip-row"><span>GW Points</span><b>'+esc(net)+' pts'+(cost>0?' (-'+cost+')':'')+'</b></div>'+
  (vsAvg!=null?'<div class="rv-chart-tip-row"><span>vs GW Avg ('+esc(avg)+')</span><b class="'+(vsAvg>=0?'rv-up':'rv-down')+'">'+rvDiff(vsAvg)+'</b></div>':'')+
  '<div class="rv-chart-tip-row"><span>Total Points</span><b>'+esc(tot)+'</b></div>';
 tip.hidden=false;
 const rect=svg.getBoundingClientRect();
 const pct=Math.max(0,Math.min(1,x/540));
 const tipW=tip.offsetWidth||172;
 const leftPx=Math.max(4,Math.min((rect.width||300)-tipW-4,pct*(rect.width||300)-tipW/2));
 const topPx=(y/165)*(rect.height||175)>85?6:Math.max(6,(y/165)*(rect.height||175)+10);
 tip.style.left=leftPx.toFixed(0)+'px';
 tip.style.top=topPx.toFixed(0)+'px';
}
function rvChartMove(e,wrap){
 const svg=wrap?.querySelector('.rv-journey-svg');if(!svg)return;
 const hits=[...svg.querySelectorAll('.rv-chart-hit')];if(!hits.length)return;
 const r=svg.getBoundingClientRect();if(!r.width)return;
 const ptX=((e.clientX-r.left)/r.width)*540;
 let best=hits[0],bd=Math.abs(+hits[0].dataset.x-ptX);
 for(const h of hits){const d=Math.abs(+h.dataset.x-ptX);if(d<bd){bd=d;best=h}}
 rvChartShow(best,wrap);
}
function rvChartTouch(e,wrap){
 const t=e.touches?.[0];if(t)rvChartMove(t,wrap);
}
function rvChartLeave(wrap){
 const svg=wrap?.querySelector('.rv-journey-svg'),tip=wrap?.querySelector('.rv-chart-tip');
 svg?.querySelector('.rv-chart-xline')?.setAttribute('hidden','');
 svg?.querySelector('.rv-chart-active-dot')?.setAttribute('hidden','');
 if(tip)tip.hidden=true;
}
function rvDrillJumpGw(gw){
 const id=rvActiveDrillId(),d=RV.data.get(id);
 if(!d||!Number.isInteger(gw))return;
 const minGw=Number(d.started_event||1),maxGw=Number(d.gw||d.pick_gw||38);
 const next=Math.max(minGw,Math.min(maxGw,gw));
 RV.drillGw=next===Number(d.pick_gw)?null:next;
 if(RV.drillGw&&!RV.gwCache.has(id+':'+next))rvLoadDrillGw(id,next);
 rvDraw();
}

function rvRankJourneySvg(d){
 const rows=(d?.history_current||[]).filter(r=>Number.isInteger(r.gw));
 if(!rows.length)return '<p class="rv-sub">Gameweek journey unavailable.</p>';
 const mode=RV.journeyMode==='points'?'points':'rank';
 const fx8=Boolean(window.VX_RIVALS_FIX_8);
 const fxC=rvFxC();
 const W=540,H=165,PL=fx8?50:38,PR=fx8?32:28,PT=fx8?18:22,PB=fx8?28:28,PW=W-PL-PR,PH=H-PT-PB;
 const xAt=i=>rows.length===1?PL+PW/2:PL+(i/(rows.length-1))*PW;
 let yAt,yTicks=[];
 if(mode==='rank'){
  const ranks=rows.map(r=>r.overall_rank).filter(x=>Number.isFinite(x)&&x>0);
  if(!ranks.length)return '<p class="rv-sub">Rank history unavailable.</p>';
  const minR=Math.max(1,Math.min(...ranks)*0.65),maxR=Math.max(...ranks)*1.25;
  const lo=Math.log10(minR),hi=Math.log10(maxR);
  yAt=r=>PT+((Math.log10(Math.max(1,r.overall_rank||maxR))-lo)/Math.max(.1,hi-lo))*PH;
  [minR,Math.sqrt(minR*maxR),maxR].forEach(val=>{
   const py=PT+((Math.log10(val)-lo)/Math.max(.1,hi-lo))*PH;
   yTicks.push({y:py,label:rvShortRank(Math.round(val))});
  });
 }else{
  const pts=rows.map(r=>r.net??r.points??0);
  const lo=Math.min(0,...pts),hi=Math.max(20,...pts)*1.1;
  yAt=r=>PT+PH-((Number(r.net??r.points??0)-lo)/Math.max(1,hi-lo))*PH;
  [hi,Math.round((hi+lo)/2),lo].forEach(val=>{
   const py=PT+PH-((val-lo)/Math.max(1,hi-lo))*PH;
   yTicks.push({y:py,label:String(Math.round(val))});
  });
 }
 const dirOf=(prev,cur)=>{
  if(!prev)return 'eq';
  if(mode==='rank'){
   if(prev.overall_rank&&cur.overall_rank){
    return cur.overall_rank<prev.overall_rank?'up':cur.overall_rank>prev.overall_rank?'dn':'eq';
   }
   return 'eq';
  }
  const a=Number(prev.net??prev.points??0),b=Number(cur.net??cur.points??0);
  return b>a?'up':b<a?'dn':'eq';
 };
 const colorOf=dir=>fxC?(dir==='up'?'var(--rv-chart-up)':dir==='dn'?'var(--rv-chart-dn)':'var(--rv-chart-eq)'):(dir==='up'?'var(--rv-mint)':dir==='dn'?'var(--rv-red)':'var(--rv-muted)');
 const coords=rows.map((r,i)=>({r,x:xAt(i),y:yAt(r),prev:i>0?rows[i-1]:null,dir:i>0?dirOf(rows[i-1],r):'eq'}));
 const path=coords.map((c,i)=>(i?'L':'M')+c.x.toFixed(1)+','+c.y.toFixed(1)).join(' ');
 const area=path+' L'+coords[coords.length-1].x.toFixed(1)+','+(PT+PH)+' L'+coords[0].x.toFixed(1)+','+(PT+PH)+' Z';
 const segsHtml=fxC
  ?coords.slice(1).map((c,idx)=>{
    const p0=coords[idx];
    const strokeCol=colorOf(c.dir);
    return '<line class="rv-chart-seg is-'+c.dir+'" x1="'+p0.x.toFixed(1)+'" y1="'+p0.y.toFixed(1)+'" x2="'+c.x.toFixed(1)+'" y2="'+c.y.toFixed(1)+'" stroke="'+strokeCol+'" stroke-width="2.6" stroke-linecap="round"/>';
   }).join('')
  :'<path class="'+(fx8?'rv-chart-line':'')+'" d="'+path+'" fill="none" stroke="var(--rv-cyan)" stroke-width="'+(fx8?'2.4':'2.2')+'" stroke-linejoin="round"/>';
 const last=coords[coords.length-1];
 const chipLabels={bboost:'BB',freehit:'FH','3xc':'TC',wildcard:'WC'};
 const markers=coords.filter(c=>c.r.chip&&chipLabels[c.r.chip]).map(c=>
  '<line x1="'+c.x.toFixed(1)+'" y1="'+PT+'" x2="'+c.x.toFixed(1)+'" y2="'+(PT+PH)+'" stroke="var(--rv-border-ctl)" stroke-dasharray="3 3"/>'+
  '<text class="'+(fx8?'rv-chart-axis-lbl':'')+'" x="'+c.x.toFixed(1)+'" y="'+(fx8?12:13)+'" text-anchor="middle" fill="var(--rv-muted)" font-size="9.5" font-weight="800">'+chipLabels[c.r.chip]+'</text>'
 ).join('');
 const grid=yTicks.map(t=>
  '<line class="'+(fx8?'rv-chart-gridline':'')+'" x1="'+PL+'" y1="'+t.y.toFixed(1)+'" x2="'+(W-PR)+'" y2="'+t.y.toFixed(1)+'" stroke="'+(fx8?'rgba(148,163,184,0.28)':'var(--rv-border)')+'" stroke-opacity="'+(fx8?'1':'.55')+'"/>'+
  '<text class="'+(fx8?'rv-chart-axis-lbl':'')+'" x="'+(PL-(fx8?7:5))+'" y="'+(t.y+3.5).toFixed(1)+'" text-anchor="end" fill="var(--rv-muted)" font-size="'+(fx8?'10':'9.5')+'" font-weight="700">'+esc(t.label)+'</text>'
 ).join('');
 const sliceW=coords.length>1?PW/(coords.length-1):PW;
 const dots=coords.map((c,i)=>{
  const arrow=c.dir;
  const col=colorOf(arrow);
  const rankArrow=c.prev&&c.prev.overall_rank&&c.r.overall_rank?(c.r.overall_rank<c.prev.overall_rank?'up':c.r.overall_rank>c.prev.overall_rank?'dn':'eq'):'eq';
  const dcls=rankArrow==='up'?'rv-up':rankArrow==='dn'?'rv-down':'rv-flat';
  const rDiff=(c.prev&&c.prev.overall_rank&&c.r.overall_rank)?(c.prev.overall_rank-c.r.overall_rank):0;
  const deltaTxt=rDiff>0?('▲ '+rvShortRank(rDiff)):rDiff<0?('▼ '+rvShortRank(Math.abs(rDiff))):'';
  const tri=arrow==='up'?'▲':arrow==='dn'?'▼':'●';
  const showLbl=rows.length<=12||i%2===0||i===rows.length-1;
  const chipCode=chipLabels[c.r.chip]||'';
  const rx=Math.max(PL,c.x-sliceW/2),rw=Math.min(W-PR,c.x+sliceW/2)-rx;
  const dotStroke=fxC?col:'var(--rv-cyan)';
  const dotFill=fxC?col:'var(--rv-surface)';
  return '<g>'+
   '<circle cx="'+c.x.toFixed(1)+'" cy="'+c.y.toFixed(1)+'" r="'+(fxC?'3.9':fx8?'3.6':'3.4')+'" fill="'+dotFill+'" stroke="'+(fxC?'var(--rv-surface)':dotStroke)+'" stroke-width="'+(fxC?'1.5':'2')+'"/>'+
   (showLbl?'<text class="'+(fx8?'rv-chart-axis-lbl':'')+'" x="'+c.x.toFixed(1)+'" y="'+(H-(fx8?14:12))+'" text-anchor="middle" fill="var(--rv-muted)" font-size="'+(fx8?'9':'8.8')+'" font-weight="700">'+c.r.gw+'</text>':'')+
   '<text x="'+c.x.toFixed(1)+'" y="'+(H-(fx8?3.5:2))+'" text-anchor="middle" fill="'+col+'" font-size="'+(arrow==='eq'?'7':'8')+'" font-weight="900">'+tri+'</text>'+
   '<rect class="rv-chart-hit" tabindex="0" x="'+rx.toFixed(1)+'" y="'+PT+'" width="'+Math.max(12,rw).toFixed(1)+'" height="'+(PH+18)+'" fill="transparent" '+
   'data-x="'+c.x.toFixed(1)+'" data-y="'+c.y.toFixed(1)+'" data-gw="'+c.r.gw+'" data-chip="'+esc(chipCode)+'" '+
   'data-rank="'+esc(rvNum(c.r.overall_rank))+'" data-delta="'+esc(deltaTxt)+'" data-dcls="'+dcls+'" '+
   'data-net="'+esc(rvNum(c.r.net))+'" data-netnum="'+(c.r.net??'')+'" data-cost="'+(c.r.cost||0)+'" '+
   'data-avg="'+(c.r.avg??'')+'" data-tot="'+esc(rvNum(c.r.total_points))+'" '+
   'aria-label="GW '+c.r.gw+' Rank '+rvNum(c.r.overall_rank)+' Points '+rvNum(c.r.net)+'" '+
   'onfocus="rvChartShow(this,this.closest(\'.rv-chart-wrap\'))" onblur="rvChartLeave(this.closest(\'.rv-chart-wrap\'))" onclick="rvDrillJumpGw('+c.r.gw+')"/></g>';
 }).join('');
 const endLbl=mode==='rank'?rvShortRank(last.r.overall_rank):rvNum(last.r.net??last.r.points);
 const plotBg=fx8?'<rect class="rv-chart-plotbg" x="'+PL+'" y="'+PT+'" width="'+PW+'" height="'+PH+'" rx="4"/>':'';
 const endX=fx8?Math.min(W-16,Math.max(PL+12,last.x)):Math.min(W-4,last.x);
 return '<div class="rv-chart-wrap" onmouseleave="rvChartLeave(this)" onmousemove="rvChartMove(event,this)" ontouchstart="rvChartTouch(event,this)" ontouchmove="rvChartTouch(event,this)">'+
  '<div class="rv-chart-tip" hidden></div>'+
  '<svg class="rv-journey-svg" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Rank and points journey">'+
  '<defs><linearGradient id="rvAreaGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="var(--rv-cyan)" stop-opacity="'+(fxC?'.14':fx8?'.26':'.22')+'"/><stop offset="100%" stop-color="var(--rv-cyan)" stop-opacity="0"/></linearGradient></defs>'+
  plotBg+grid+markers+'<line class="rv-chart-xline" x1="0" y1="'+PT+'" x2="0" y2="'+(PT+PH)+'" stroke="var(--rv-cyan)" stroke-width="1.2" stroke-dasharray="3 3" hidden/>'+
  '<path d="'+area+'" fill="url(#rvAreaGrad)"/>'+segsHtml+dots+
  '<circle class="rv-chart-active-dot" cx="0" cy="0" r="5.5" fill="var(--rv-cyan)" stroke="#fff" stroke-width="2" hidden/>'+
  '<text class="'+(fx8?'rv-chart-end-lbl':'')+'" x="'+endX.toFixed(1)+'" y="'+Math.max(12,last.y-8).toFixed(1)+'" text-anchor="middle" fill="var(--rv-text)" font-size="10.5" font-weight="850">'+esc(endLbl)+'</text></svg></div>';
}

function rvDrillStep(delta){
 const id=rvActiveDrillId(),d=RV.data.get(id);
 if(!d)return;
 const minGw=Number(d.started_event||1),maxGw=Number(d.gw||d.pick_gw||38);
 const cur=Number(RV.drillGw||d.pick_gw||maxGw);
 const next=Math.max(minGw,Math.min(maxGw,cur+delta));
 if(next===cur)return;
 RV.drillGw=next===Number(d.pick_gw)?null:next;
 if(RV.drillGw&&!RV.gwCache.has(id+':'+next))rvLoadDrillGw(id,next);
 rvDraw();
}

function rvRecentGwMovesHtml(d,gwView){
 const allTr=Array.isArray(d?.transfers)?d.transfers:[];
 const gwMoves=allTr.filter(t=>+t.gw===+gwView);
 const prevGw=Math.max(1,Number(gwView)-1);
 const shownMoves=gwMoves.length?gwMoves:allTr.slice(0,4);
 const chip=rvChipCode(d?.chip);
 const headLabel=gwMoves.length?('GW'+gwView+' Moves (from GW'+prevGw+')'):(shownMoves.length?('Recent Move (GW'+shownMoves[0].gw+')'):('GW'+gwView+' Moves (from GW'+prevGw+')'));
 return '<div class="rv-recent-moves"><div class="rv-subhead-row" style="margin-bottom:6px"><button type="button" class="rv-subhead-btn" onclick="rvOpenTransfersModal(RV.data.get(\''+Number(d.id)+'\'))">'+esc(headLabel)+' <small>Log ›</small></button>'+(chip?'<span class="rv-chart-tip-chip">'+esc(chip)+'</span>':'')+'</div>'+
  (shownMoves.length
   ?'<div class="rv-recent-move-list">'+shownMoves.map(m=>'<div class="rv-recent-move-row"><span><span class="rv-down">'+esc(m.out)+'</span> <span class="rv-tr-arr">→</span> <span class="rv-up">'+esc(m.in)+'</span></span><span class="rv-ladder-sub">GW'+rvNum(m.gw)+'</span></div>').join('')+'</div>'
   :'<p class="rv-tr-none" style="margin:0">'+(chip==='WC'||chip==='FH'?esc(rvChipName(d.chip))+' active':'No transfers made (Rolled FT)')+'</p>')+
 '</div>';
}

function rvSortSquad(key){
 const cur=RV.squadSort||{key:'slot',dir:1};
 if(cur.key===key)RV.squadSort={key,dir:cur.dir*-1};
 else RV.squadSort={key,dir:(key==='slot'||key==='player')?1:-1};
 rvDraw();
}

function rvSquadTableHtml(d,isTemplate=false,gwView=null){
 const players=[...(d?.players||[])].sort((a,b)=>(a.position||99)-(b.position||99));
 if(!players.length)return '';
 const posName={1:'GK',2:'DEF',3:'MID',4:'FWD'};
 const vxPool=(Array.isArray(state.players)&&state.players.length?state.players:null)||(Array.isArray(window.vxStats?.rows)&&window.vxStats.rows.length?window.vxStats.rows:null)||(Array.isArray(state.playerDb)&&state.playerDb.length?state.playerDb:[]);
 const vxById=new Map(vxPool.map(p=>[Number(p.id),p]));
 const gw=gwView||d?.pick_gw||d?.gw||1;
 if(rvFxC()){
  const rows=players.map((p,i)=>{
   const vx=vxById.get(Number(p.id));
   const slotIdx=Number(p.position)||(i+1);
   const slotLbl=slotIdx<=11?('XI '+slotIdx):('B'+(slotIdx-11));
   const price=p.price_tenths??vx?.price_tenths;
   const ownRaw=isTemplate?p.template_own_pct:(p.selected_by_percent??vx?.selected_by_percent);
   const ownVal=ownRaw!=null&&Number.isFinite(Number(ownRaw))?Number(ownRaw):null;
   const xpVal=vx?.next_xpts!=null&&Number.isFinite(Number(vx.next_xpts))?Number(vx.next_xpts):null;
   return {p,slotIdx,slotLbl,isBench:slotIdx>11,price,ownVal,xpVal};
  });
  const sort=RV.squadSort||{key:'slot',dir:1};
  const mult=sort.dir>=0?1:-1;
  const sorted=[...rows].sort((a,b)=>{
   if(sort.key==='player'){
    const cmp=String(a.p.name||'').localeCompare(String(b.p.name||''));
    return cmp!==0?cmp*mult:(a.slotIdx-b.slotIdx);
   }
   if(sort.key==='price'){
    const av=a.price??-1,bv=b.price??-1;
    return av!==bv?(av-bv)*mult:(a.slotIdx-b.slotIdx);
   }
   if(sort.key==='own'){
    const av=a.ownVal??-1,bv=b.ownVal??-1;
    return av!==bv?(av-bv)*mult:(a.slotIdx-b.slotIdx);
   }
   if(sort.key==='xpts'){
    const av=a.xpVal??-1,bv=b.xpVal??-1;
    return av!==bv?(av-bv)*mult:(a.slotIdx-b.slotIdx);
   }
   return (a.slotIdx-b.slotIdx)*mult;
  });
  const thBtn=(key,lbl)=>{
   const act=sort.key===key;
   const arr=act?(sort.dir>=0?' ▲':' ▼'):'';
   return '<th><button type="button" class="rv-sq-sort'+(act?' is-active':'')+'" onclick="rvSortSquad(\''+key+'\')" aria-label="Sort by '+esc(lbl)+'">'+esc(lbl)+(arr?'<span class="rv-sq-arr">'+arr+'</span>':'')+'</button></th>';
  };
  return '<div class="rv-card-box rv-squad-card"><div class="rv-subhead-row"><span class="rv-subhead-btn" style="cursor:default">'+(isTemplate?esc(d.label||'Template')+' Squad Data Table':'Squad Data Table')+' <small>GW'+rvNum(gw)+'</small></span></div>'+
   '<div class="rv-squad-wrap"><table class="rv-squad-table"><thead><tr>'+
   thBtn('slot','Slot')+thBtn('player','Player')+thBtn('price','Price')+thBtn('own',isTemplate?'Top%':'Own%')+thBtn('xpts','xPts')+
   '</tr></thead><tbody>'+sorted.map(row=>{
    const p=row.p;
    const role=p.is_captain?'C':p.is_vice?'V':'';
    return '<tr class="'+(row.isBench?'is-bench':'')+'">'+
     '<td class="rv-sq-c">'+row.slotLbl+'</td>'+
     '<td><button type="button" class="rv-sq-pbtn" onclick="rvProfile('+Number(p.id)+')">'+esc(p.name||'Player')+(role?' <span class="rv-sq-role">'+role+'</span>':'')+'</button></td>'+
     '<td class="rv-sq-c">'+rvMoney(row.price)+'</td>'+
     '<td class="rv-sq-c">'+(row.ownVal!=null?row.ownVal.toFixed(1)+'%':'—')+'</td>'+
     '<td class="rv-sq-c">'+(row.xpVal!=null?row.xpVal.toFixed(1):'—')+'</td>'+
    '</tr>';
   }).join('')+'</tbody></table></div></div>';
 }
 return '<div class="rv-card-box"><div class="rv-subhead-row"><span class="rv-subhead-btn" style="cursor:default">'+(isTemplate?esc(d.label||'Template')+' Squad Data Table':'Squad Data Table')+' <small>GW'+rvNum(gw)+'</small></span></div>'+
  '<div class="rv-squad-wrap"><table class="rv-squad-table"><thead><tr>'+
  '<th>Slot</th><th>Player</th><th>Pos</th><th>Club</th><th>Price</th><th>Pts</th><th>'+(isTemplate?'Top%':'Own%')+'</th><th>xPts</th>'+
  '</tr></thead><tbody>'+players.map((p,i)=>{
   const vx=vxById.get(Number(p.id));
   const role=p.is_captain?'C':p.is_vice?'V':'';
   const slotLbl=i<11?('XI '+(i+1)):('B'+(i-10));
   const price=p.price_tenths??vx?.price_tenths;
   const own=isTemplate?p.template_own_pct:(p.selected_by_percent??vx?.selected_by_percent);
   const pts=p.contribution!=null?rvNum(p.contribution):(p.points!=null?rvNum(p.points):'—');
   const xp=vx?.next_xpts!=null?Number(vx.next_xpts).toFixed(1):'—';
   return '<tr class="'+(i>=11?'is-bench':'')+'">'+
    '<td>'+slotLbl+'</td>'+
    '<td><button type="button" class="rv-sq-pbtn" onclick="rvProfile('+Number(p.id)+')">'+esc(p.name||'Player')+(role?' <span class="rv-sq-role">'+role+'</span>':'')+'</button></td>'+
    '<td>'+esc(posName[p.type]||'—')+'</td>'+
    '<td>'+esc(p.team||'—')+'</td>'+
    '<td>'+rvMoney(price)+'</td>'+
    '<td><strong>'+esc(pts)+'</strong></td>'+
    '<td>'+(own!=null?Number(own).toFixed(1)+'%':'—')+'</td>'+
    '<td>'+esc(xp)+'</td>'+
   '</tr>';
  }).join('')+'</tbody></table></div></div>';
}

function rvRankLadderHtml(activeMgr){
 const lad=RV.ladder;
 const tiers=lad?.tiers||[];
 const mgrTotal=activeMgr?.live_total;
 const mgrLabel=activeMgr?(String(activeMgr.id)===rvOwn()?'You':(activeMgr.manager||activeMgr.team)):'You';
 const tplCohorts=[{limit:100,label:'Top 100'},{limit:1000,label:'1k'},{limit:10000,label:'10k'},{limit:50000,label:'Top 50k'},{limit:100000,label:'100k'}];
 const tplSet=new Set([100,1000,10000,50000,100000]);
 let rowsHtml='';
 if(!tiers.length){
  rowsHtml='<tr><td colspan="4" style="text-align:center">'+(RV.ladderBusy?'Loading official rank ladder…':'Rank ladder unavailable')+'</td></tr>';
 }else{
  const list=tiers.map(t=>({label:t.label,rank:t.rank,entry:t.entry,manager:t.manager,team:t.team,points:t.points,gw_points:t.gw_points,isYou:false}));
  if(Number.isFinite(+mgrTotal)){
   const youIdx=list.findIndex(t=>t.points!=null&&+mgrTotal>=t.points);
   const youRow={label:mgrLabel,rank:activeMgr?.official_rank||null,entry:null,points:+mgrTotal,gw_points:activeMgr?.live_net,isYou:true};
   if(youIdx===-1)list.push(youRow);else list.splice(youIdx,0,youRow);
  }
  rowsHtml=list.map(r=>{
   const gapVal=(!r.isYou&&r.points!=null&&Number.isFinite(+mgrTotal))?(+mgrTotal-r.points):null;
   const gap=gapVal!=null?rvDiff(gapVal):'';
   const gapCls=gapVal>0?'rv-up':gapVal<0?'rv-down':'rv-flat';
   const gwNumVal=Number(r.gw_points);
   const delta=r.gw_points!=null?(gwNumVal>=0?'+':'')+rvNum(gwNumVal):'';
   const deltaCls=gwNumVal>0?'rv-up':gwNumVal<0?'rv-down':'rv-flat';
   const isSelected=!r.isYou&&r.entry&&RV.viewMode!=='template'&&String(RV.drillId)===String(r.entry);
   const nameSub=r.manager?' <span class="rv-ladder-sub">'+esc(r.manager)+'</span>':'';
   const labelCell=(!r.isYou&&r.entry)
    ?'<button type="button" class="rv-ladder-rowbtn" onclick="rvSelectLadderEntry('+Number(r.entry)+',\''+esc(r.label)+'\','+Number(r.rank)+')" title="Inspect '+esc(r.label)+' squad & moves"><span>'+esc(r.label)+'</span>'+nameSub+'</button>'+(tplSet.has(r.rank)?'<button type="button" class="rv-ladder-tplmini" onclick="rvLoadTemplateTeam('+Number(r.rank)+')" title="Open '+esc(r.label)+' Template XI">Template</button>':'')
    :esc(r.label);
   return '<tr class="'+(r.isYou?'rv-ladder-you':(isSelected?'rv-ladder-active':''))+'"><td>'+labelCell+'</td><td>'+rvNum(r.points)+'</td><td class="'+(r.isYou?'':deltaCls)+'">'+(r.isYou?'':esc(delta))+'</td><td class="'+gapCls+'">'+esc(gap)+'</td></tr>';
  }).join('');
 }
 const upd=lad?.updated_at?'Updated '+new Date(lad.updated_at*1000).toLocaleDateString([],{day:'numeric',month:'short'}):'';
 const tplBar='<div class="rv-tpl-bar" role="group" aria-label="Template teams"><span class="rv-tpl-lbl">Template Team:</span>'+
  tplCohorts.map(c=>'<button type="button" class="rv-tpl-btn '+(RV.viewMode==='template'&&RV.templateLimit===c.limit?'on':'')+'" onclick="rvLoadTemplateTeam('+c.limit+')">'+esc(c.label)+'</button>').join('')+
 '</div>';
 return '<div class="rv-ladder"><div class="rv-subhead-row"><button type="button" class="rv-subhead-btn" onclick="rvLadderLoad(true)" title="Refresh rank ladder">Rank Ladder <small>↻ '+esc(upd)+'</small></button>'+tplBar+'</div>'+
  '<table class="rv-ladder-table"><thead><tr><th>Rank</th><th>Points</th><th>GW +/-</th><th>Gap</th></tr></thead><tbody>'+rowsHtml+'</tbody></table>'+
  '<p class="rv-ladder-foot">Click any Rank Leader entry (e.g. No. 1) to open their squad, recent moves &amp; data table, or pick a Template Team band above.</p></div>';
}

function rvTemplateDrillHtml(){
 const lim=RV.templateLimit;
 const td=RV.templateCache.get(lim);
 const own=rvOwn();
 const tplCohorts=[{limit:100,label:'Top 100'},{limit:1000,label:'1k'},{limit:10000,label:'10k'},{limit:50000,label:'Top 50k'},{limit:100000,label:'100k'}];
 const switcher=tplCohorts.map(c=>'<button type="button" class="rv-mini-btn '+(lim===c.limit?'on':'')+'" onclick="rvLoadTemplateTeam('+c.limit+')">'+esc(c.label)+'</button>').join('');
 if(RV.templateBusy&&!td){
  return '<section id="rvDrilldown" class="rv-drill"><div class="rv-drill-bar"><div class="rv-drill-who"><strong>Loading '+esc(_TEMPLATE_LABELS_JS[lim]||('Top '+lim))+' Template Team…</strong></div><div class="rv-drill-actions">'+switcher+'<button type="button" class="rv-mini-btn" onclick="rvExitTemplateMode()">Back to Squad</button></div></div><p class="rv-sub">Sampling official managers and building legal Template XI…</p>'+(window.VX_RIVALS_FIX_A||rvFxC()?'':rvRankLadderHtml(own?RV.data.get(own):null))+'</section>';
 }
 if(!td){
  return '<section id="rvDrilldown" class="rv-drill"><div class="rv-drill-bar"><div class="rv-drill-who"><strong>Template Team</strong><span>'+esc(RV.templateError||'Unavailable')+'</span></div><div class="rv-drill-actions">'+switcher+'<button type="button" class="rv-mini-btn" onclick="rvExitTemplateMode()">Back to Squad</button></div></div>'+(window.VX_RIVALS_FIX_A||rvFxC()?'':rvRankLadderHtml(own?RV.data.get(own):null))+'</section>';
 }
 const cap=(td.players||[]).find(p=>p.is_captain);
 const topTr=Array.isArray(td.top_transfers)?td.top_transfers:[];
 const recentCohortMovesHtml='<div class="rv-recent-moves"><div class="rv-subhead-row" style="margin-bottom:6px"><span class="rv-subhead-btn" style="cursor:default">GW'+rvNum(td.gw)+' Top Cohort Moves <small>'+rvNum(td.sample)+' managers</small></span></div>'+
  (topTr.length
   ?'<div class="rv-recent-move-list">'+topTr.slice(0,5).map(m=>'<div class="rv-recent-move-row"><span><span class="rv-down">'+esc(m.out)+'</span> <span class="rv-tr-arr">→</span> <span class="rv-up">'+esc(m.in)+'</span></span><span class="rv-ladder-sub">'+m.percent+'%'+(m.delta!=null?' ('+(m.delta>=0?'+':'')+m.delta+' pts)':'')+'</span></div>').join('')+'</div>'
   :'<p class="rv-tr-none" style="margin:0">No dominant cohort transfers recorded this gameweek.</p>')+
 '</div>';

 return '<section id="rvDrilldown" class="rv-drill">'+
  '<div class="rv-drill-bar">'+
   '<div class="rv-drill-who"><strong>'+esc(td.label)+' Template XI</strong><span>GW'+rvNum(td.gw)+' · Sampled '+rvNum(td.sample)+' managers</span></div>'+
   '<div class="rv-drill-actions">'+switcher+'<button type="button" class="rv-mini-btn" onclick="rvExitTemplateMode()">Back to Squad</button></div>'+
  '</div>'+
  '<div class="rv-drill-grid">'+
   '<div class="rv-drill-left">'+
    '<div class="rv-drill-kpis-3">'+
     '<div><b>'+rvNum(td.avg_gw_points)+'</b><span>Cohort Avg GW</span></div>'+
     '<div><b>'+rvNum(td.template_xi_points)+'</b><span>Template XI Pts</span></div>'+
     '<div><b>'+rvNum(td.avg_total_points)+'</b><span>Avg Total Pts</span></div>'+
    '</div>'+
    rvPitchHtml(td,null,td.gw)+
    recentCohortMovesHtml+
   '</div>'+
   '<div class="rv-drill-right">'+
    '<div class="rv-drill-kpis-4">'+
     '<div class="rv-kpi-card"><span class="rv-kpi-title">Band</span><strong>'+esc(td.label)+'</strong><small>Official standings</small></div>'+
     '<div class="rv-kpi-card"><span class="rv-kpi-title">Top Captain</span><strong>'+esc(cap?.name||'—')+'</strong><small>'+(cap?.template_cap_pct!=null?cap.template_cap_pct+'% cap':'Cohort #1')+'</small></div>'+
     '<div class="rv-kpi-card"><span class="rv-kpi-title">Top Bought</span><strong class="rv-up">'+esc(td.top_in?.[0]?.player?.name||'—')+'</strong><small>'+(td.top_in?.[0]?.percent!=null?td.top_in[0].percent+'% in':'GW'+td.gw)+'</small></div>'+
     '<div class="rv-kpi-card"><span class="rv-kpi-title">Top Sold</span><strong class="rv-down">'+esc(td.top_out?.[0]?.player?.name||'—')+'</strong><small>'+(td.top_out?.[0]?.percent!=null?td.top_out[0].percent+'% out':'GW'+td.gw)+'</small></div>'+
    '</div>'+
    rvSquadTableHtml(td,true,td.gw)+
   '</div>'+
  '</div>'+
  (window.VX_RIVALS_FIX_A||rvFxC()?'':rvRankLadderHtml(own?RV.data.get(own):null))+
 '</section>';
}

const _TEMPLATE_LABELS_JS={100:'Top 100',1000:'Top 1k',10000:'Top 10k',50000:'Top 50k',100000:'Top 100k'};

function rvDrilldownHtml(){
 if(RV.viewMode==='template'&&RV.templateLimit)return rvTemplateDrillHtml();
 const id=rvActiveDrillId();
 const d=id?RV.data.get(id):null;
 const fxA=Boolean(window.VX_RIVALS_FIX_A);
 const fxC=rvFxC();
 const hideLad=fxA||fxC;
 if(!id){
  return '<section id="rvDrilldown" class="rv-drill"><p class="rv-sub">'+(hideLad?'Save your FPL Manager ID above once to track your squad automatically, or add a rival ID.':'Save your FPL Manager ID above once to track your squad automatically, add a rival ID, or click any Rank Leader / Template Team below.')+'</p>'+(hideLad?'':rvRankLadderHtml(null))+'</section>';
 }
 if(!d){
  const lmeta=RV.ladderMeta.get(id);
  const err=RV.errors.get(id);
  return '<section id="rvDrilldown" class="rv-drill"><p class="rv-sub">'+(err?esc(err):(lmeta?'Loading '+esc(lmeta.label)+' squad &amp; recent moves…':(RV.busy?'Loading squad &amp; career data…':'Click Refresh or wait for manager data.')))+'</p>'+(hideLad?'':rvRankLadderHtml(null))+'</section>';
 }
 const own=rvOwn(),isOwn=id===own,isWatch=RV.ids.includes(id),lmeta=RV.ladderMeta.get(id);
 const gwView=Number(RV.drillGw||d.pick_gw||d.gw||1);
 const gwObj=(gwView===Number(d.pick_gw))?d:RV.gwCache.get(id+':'+gwView);
 if(gwView!==Number(d.pick_gw)&&!gwObj&&!RV.gwBusyKey)rvLoadDrillGw(id,gwView);
 const pitchData=gwObj||d;
 const car=d.career||{};
 const h=Array.isArray(d.history_current)?d.history_current:[];
 let greenArrows=0,redArrows=0,aboveAvg=0,belowAvg=0;
 let bestGw=null,worstGw=null,bigRise=null,bigFall=null;
 h.forEach((row,idx)=>{
  if(idx>0&&row.overall_rank&&h[idx-1].overall_rank){
   const diff=h[idx-1].overall_rank-row.overall_rank;
   if(diff>0){greenArrows++;if(!bigRise||diff>bigRise.diff)bigRise={gw:row.gw,from:h[idx-1].overall_rank,to:row.overall_rank,diff}}
   else if(diff<0){redArrows++;if(!bigFall||diff<bigFall.diff)bigFall={gw:row.gw,from:h[idx-1].overall_rank,to:row.overall_rank,diff}}
  }
  const score=row.net??row.points;
  if(score!=null&&row.avg!=null){if(score>=row.avg)aboveAvg++;else belowAvg++}
  if(score!=null){
   if(!bestGw||score>bestGw.score)bestGw={gw:row.gw,score,diff:row.avg!=null?score-row.avg:null};
   if(!worstGw||score<worstGw.score)worstGw={gw:row.gw,score,diff:row.avg!=null?score-row.avg:null};
  }
 });
 const bestEver=h.filter(x=>x.overall_rank).sort((a,b)=>a.overall_rank-b.overall_rank)[0]||null;
 const avgPerGw=h.length&&d.live_total!=null?(d.live_total/h.length).toFixed(1):'—';
 const si=RV.seasonCache.get(id),capSi=si?.captaincy,trSi=si?.transfers;
 const gwCap=(d.players||[]).find(p=>p.is_captain);
 const chipPills=rvChipButtonsHtml(d,d.id,false);
 const minGw=Number(d.started_event||1),maxGw=Number(d.gw||d.pick_gw||38);
 const leftKpi1=(gwObj?.live_net!=null)?rvNum(gwObj.live_net):'—';
 const leftBank=gwObj?.bank!=null?rvMoney(gwObj.bank):rvMoney(d.bank);
 const roleBadge=isOwn?' · You':(lmeta?' · Rank Leader ('+esc(lmeta.label)+')':' · Rival');

 const upperHtml=fxC
  ?'<div class="rv-fc-upper-row">'+
    '<div class="rv-fc-box"><span class="rv-fc-box-title">Career · '+rvNum(car.seasons||0)+' seasons</span><div class="rv-fc-pair-row"><div class="rv-fc-mini"><b class="rv-mint-txt">'+rvNum(car.best_rank)+'</b><span>Best ('+esc(car.best_season||'—')+')</span></div><div class="rv-fc-mini"><b>'+rvNum(car.median_rank)+'</b><span>Median</span></div></div></div>'+
    '<div class="rv-fc-box"><span class="rv-fc-box-title">Finishes</span><div class="rv-fc-pair-row is-3"><div class="rv-fc-mini"><b>'+rvNum(car.top_100k)+'×</b><span>Top 100k</span></div><div class="rv-fc-mini"><b>'+rvNum(car.top_500k)+'×</b><span>Top 500k</span></div><div class="rv-fc-mini"><b>'+rvNum(car.top_1m)+'×</b><span>Top 1M</span></div></div></div>'+
    '<div class="rv-fc-box is-kpi"><span class="rv-fc-box-title">Season Rank</span><strong>#'+rvNum(d.official_rank)+'</strong><small>'+(car.top_pct!=null?'Top '+car.top_pct+'%':'—')+'</small></div>'+
    '<div class="rv-fc-box is-kpi"><span class="rv-fc-box-title">Overall Rank</span><strong>'+rvNum(d.official_rank)+'</strong><small>'+(bestEver?'Best '+rvShortRank(bestEver.overall_rank)+' in GW '+bestEver.gw:'—')+'</small></div>'+
    '<div class="rv-fc-box"><span class="rv-fc-box-title">Rank Arrows</span><div class="rv-kpi-split"><div><strong class="rv-up">'+greenArrows+'</strong><small class="rv-up">Green</small></div><div><strong class="rv-down">'+redArrows+'</strong><small class="rv-down">Red</small></div></div></div>'+
    '<div class="rv-fc-box"><span class="rv-fc-box-title">vs GW Avg</span><div class="rv-kpi-split"><div><strong class="rv-up">'+aboveAvg+'</strong><small class="rv-up">Above</small></div><div><strong class="rv-down">'+belowAvg+'</strong><small class="rv-down">Below</small></div></div></div>'+
   '</div>'
  :fxA
  ?'<div class="rv-fa-upper-row">'+
    '<div class="rv-fa-box"><span class="rv-fa-box-title">Career · '+rvNum(car.seasons||0)+' seasons</span><div class="rv-fa-pair-row"><div class="rv-fa-mini"><b class="rv-mint-txt">'+rvNum(car.best_rank)+'</b><span>Best ('+esc(car.best_season||'—')+')</span></div><div class="rv-fa-mini"><b>'+rvNum(car.median_rank)+'</b><span>Median</span></div></div></div>'+
    '<div class="rv-fa-box"><span class="rv-fa-box-title">Finishes</span><div class="rv-fa-pair-row is-3"><div class="rv-fa-mini"><b>'+rvNum(car.top_100k)+'×</b><span>Top 100k</span></div><div class="rv-fa-mini"><b>'+rvNum(car.top_500k)+'×</b><span>Top 500k</span></div><div class="rv-fa-mini"><b>'+rvNum(car.top_1m)+'×</b><span>Top 1M</span></div></div></div>'+
    '<div class="rv-fa-box is-kpi"><span class="rv-fa-box-title">Season Rank</span><strong>#'+rvNum(d.official_rank)+'</strong><small>'+(car.top_pct!=null?'Top '+car.top_pct+'%':'—')+'</small></div>'+
    '<div class="rv-fa-box"><span class="rv-fa-box-title">Squad Value</span><div class="rv-fa-pair-row"><div class="rv-fa-mini"><b>'+rvMoney(d.value)+'</b><span>Total</span></div><div class="rv-fa-mini"><b>'+rvMoney(d.bank)+'</b><span>Bank</span></div></div></div>'+
    '<div class="rv-fa-box is-kpi"><span class="rv-fa-box-title">Overall Rank</span><strong>'+rvNum(d.official_rank)+'</strong><small>'+(bestEver?'Best '+rvShortRank(bestEver.overall_rank)+' in GW '+bestEver.gw:'—')+'</small></div>'+
    '<div class="rv-fa-box is-kpi"><span class="rv-fa-box-title">Total Points</span><strong>'+rvNum(d.live_total)+'</strong><small>'+esc(avgPerGw)+' a gameweek</small></div>'+
    '<div class="rv-fa-box"><span class="rv-fa-box-title">Rank Arrows</span><div class="rv-kpi-split"><div><strong class="rv-up">'+greenArrows+'</strong><small class="rv-up">Green</small></div><div><strong class="rv-down">'+redArrows+'</strong><small class="rv-down">Red</small></div></div></div>'+
    '<div class="rv-fa-box"><span class="rv-fa-box-title">vs GW Avg</span><div class="rv-kpi-split"><div><strong class="rv-up">'+aboveAvg+'</strong><small class="rv-up">Above</small></div><div><strong class="rv-down">'+belowAvg+'</strong><small class="rv-down">Below</small></div></div></div>'+
   '</div>'
  :'<div class="rv-career-strip">'+
    '<div class="rv-career-col"><small>Career · '+rvNum(car.seasons||0)+' seasons</small><div class="rv-career-vals"><b class="rv-mint-txt">'+rvNum(car.best_rank)+'</b><span>Best ('+esc(car.best_season||'—')+')</span><b>'+rvNum(car.median_rank)+'</b><span>Median</span></div></div>'+
    '<div class="rv-career-col"><small>Finishes</small><div class="rv-career-vals"><b>'+rvNum(car.top_100k)+'×</b><span>Top 100k</span><b>'+rvNum(car.top_500k)+'×</b><span>Top 500k</span><b>'+rvNum(car.top_1m)+'×</b><span>Top 1M</span></div></div>'+
    '<div class="rv-career-col"><small>Season Rank</small><div class="rv-career-vals"><b>#'+rvNum(d.official_rank)+'</b><span>'+(car.top_pct!=null?'Top '+car.top_pct+'%':'—')+'</span></div></div>'+
    '<div class="rv-career-col"><small>Squad Value</small><div class="rv-career-vals"><b>'+rvMoney(d.value)+'</b><span>Total</span><b>'+rvMoney(d.bank)+'</b><span>Bank</span></div></div>'+
   '</div>';

 const leftGwHtml=fxC
  ?'<div class="rv-fc-gw-combo">'+
    '<div class="rv-gw-step"><button type="button" onclick="rvDrillStep(-1)" '+(gwView<=minGw?'disabled':'')+' aria-label="Previous gameweek">‹</button><strong>GW '+gwView+'</strong><button type="button" onclick="rvDrillStep(1)" '+(gwView>=maxGw?'disabled':'')+' aria-label="Next gameweek">›</button></div>'+
    '<div class="rv-chip-pills">'+chipPills+'</div>'+
    '<div class="rv-fc-gw-stats">'+
     '<div><b>'+leftKpi1+'</b><span>GW '+gwView+' Points</span></div>'+
     '<div><b>'+leftBank+'</b><span>Bank</span></div>'+
     '<div><b>'+rvNum(d.next_ft)+'</b><span>Free Transfers</span></div>'+
    '</div>'+
   '</div>'
  :fxA
  ?'<div class="rv-fa-gw-combo">'+
    '<div class="rv-gw-step"><button type="button" onclick="rvDrillStep(-1)" '+(gwView<=minGw?'disabled':'')+' aria-label="Previous gameweek">‹</button><strong>GW '+gwView+'</strong><button type="button" onclick="rvDrillStep(1)" '+(gwView>=maxGw?'disabled':'')+' aria-label="Next gameweek">›</button></div>'+
    '<div class="rv-fa-gw-stats">'+
     '<div><b>'+leftKpi1+'</b><span>GW '+gwView+' Points</span></div>'+
     '<div><b>'+leftBank+'</b><span>Bank</span></div>'+
     '<div><b>'+rvNum(d.next_ft)+'</b><span>Free Transfers</span></div>'+
    '</div>'+
    '<div class="rv-chip-pills">'+chipPills+'</div>'+
   '</div>'
  :'<div class="rv-gw-bar">'+
    '<div class="rv-gw-step"><button type="button" onclick="rvDrillStep(-1)" '+(gwView<=minGw?'disabled':'')+' aria-label="Previous gameweek">‹</button><strong>Gameweek '+gwView+'</strong><button type="button" onclick="rvDrillStep(1)" '+(gwView>=maxGw?'disabled':'')+' aria-label="Next gameweek">›</button></div>'+
    '<div class="rv-chip-pills">'+chipPills+'</div>'+
   '</div>'+
   '<div class="rv-drill-kpis-3">'+
    '<div><b>'+leftKpi1+'</b><span>GW '+gwView+' Points</span></div>'+
    '<div><b>'+leftBank+'</b><span>Bank</span></div>'+
    '<div><b>'+rvNum(d.next_ft)+'</b><span>Free Transfers</span></div>'+
   '</div>';

 const rightTopKpis=hideLad
  ?''
  :'<div class="rv-drill-kpis-4">'+
    '<div class="rv-kpi-card"><span class="rv-kpi-title">Overall Rank</span><strong>'+rvNum(d.official_rank)+'</strong><small>'+(bestEver?'Best '+rvShortRank(bestEver.overall_rank)+' in GW '+bestEver.gw:'—')+'</small></div>'+
    '<div class="rv-kpi-card"><span class="rv-kpi-title">Total Points</span><strong>'+rvNum(d.live_total)+'</strong><small>'+esc(avgPerGw)+' a gameweek</small></div>'+
    '<div class="rv-kpi-card"><span class="rv-kpi-title">Rank Arrows</span><div class="rv-kpi-split"><div><strong class="rv-up">'+greenArrows+'</strong><small class="rv-up">Green</small></div><div><strong class="rv-down">'+redArrows+'</strong><small class="rv-down">Red</small></div></div></div>'+
    '<div class="rv-kpi-card"><span class="rv-kpi-title">vs GW Avg</span><div class="rv-kpi-split"><div><strong class="rv-up">'+aboveAvg+'</strong><small class="rv-up">Above</small></div><div><strong class="rv-down">'+belowAvg+'</strong><small class="rv-down">Below</small></div></div></div>'+
   '</div>';

 return '<section id="rvDrilldown" class="rv-drill">'+
  '<div class="rv-drill-bar">'+
   '<div class="rv-drill-who"><strong>'+esc(d.manager||('ID '+d.id))+'</strong><span>'+esc(d.team||'')+roleBadge+'</span></div>'+
   '<div class="rv-drill-actions">'+
    (!isOwn&&!isWatch?'<button type="button" class="rv-mini-btn" onclick="rvAddTracked(\''+esc(id)+'\')">+ Track Rival</button>':'')+
    (!isOwn&&own?'<button type="button" class="rv-mini-btn" onclick="rvDrillResetToOwn()">My Squad</button>':'')+
    '<button type="button" class="rv-mini-btn" onclick="document.getElementById(\'rivals\')?.scrollIntoView({behavior:\'smooth\',block:\'start\'})">↑ Watchlist</button>'+
   '</div>'+
  '</div>'+
  upperHtml+
  '<div class="rv-drill-grid">'+
   '<div class="rv-drill-left">'+
    leftGwHtml+
    (gwObj?rvPitchHtml(gwObj,null,gwView):'<p class="rv-sub">Loading '+(hideLad?'GW ':'Gameweek ')+gwView+' squad…</p>')+
    (fxC?'':rvRecentGwMovesHtml(d,gwView)+rvMoveAnalysisHtml(d))+
   '</div>'+
   '<div class="rv-drill-right">'+
    rightTopKpis+
    '<div class="rv-card-box rv-journey-card">'+
     '<div class="rv-subhead-row"><button type="button" class="rv-subhead-btn" onclick="RV.journeyMode=(RV.journeyMode===\'rank\'?\'points\':\'rank\');rvDraw()">Rank Journey</button><div class="rv-seg" role="group" aria-label="Chart mode"><button type="button" class="'+(RV.journeyMode!=='points'?'on':'')+'" onclick="RV.journeyMode=\'rank\';rvDraw()">Rank</button><button type="button" class="'+(RV.journeyMode==='points'?'on':'')+'" onclick="RV.journeyMode=\'points\';rvDraw()">Points</button></div></div>'+
     rvRankJourneySvg(d)+
    '</div>'+
    (fxC
     ?'<div class="rv-fc-mid-split">'+rvSquadTableHtml(pitchData,false,gwView)+'<div class="rv-fc-moves-col">'+rvRecentGwMovesHtml(d,gwView)+rvMoveAnalysisHtml(d)+'</div></div>'
     :rvSquadTableHtml(pitchData,false,gwView))+
    (window.VX_RIVALS_FIX_8?'<div class="rv-hct-grid">':'')+
    '<div class="rv-card-box">'+
     '<div class="rv-subhead-row"><button type="button" class="rv-subhead-btn" onclick="if('+Number(bestGw?.gw||0)+')rvChipOpen('+Number(d.id)+','+Number(bestGw?.gw)+')">Highlights <small>Click to view GW</small></button></div>'+
     '<div class="rv-mini-grid-4">'+
      '<div class="rv-mini-stat clickable" onclick="if('+Number(bestGw?.gw||0)+')rvChipOpen('+Number(d.id)+','+Number(bestGw?.gw)+')"><span>Best GW</span><b>'+(bestGw?'GW '+bestGw.gw+' · '+bestGw.score+' pts':'—')+'</b><small class="'+(bestGw?.diff>=0?'rv-up':'rv-down')+'">'+(bestGw?.diff!=null?rvDiff(bestGw.diff)+' vs avg':'—')+'</small></div>'+
      '<div class="rv-mini-stat clickable" onclick="if('+Number(worstGw?.gw||0)+')rvChipOpen('+Number(d.id)+','+Number(worstGw?.gw)+')"><span>Worst GW</span><b>'+(worstGw?'GW '+worstGw.gw+' · '+worstGw.score+' pts':'—')+'</b><small class="'+(worstGw?.diff>=0?'rv-up':'rv-down')+'">'+(worstGw?.diff!=null?rvDiff(worstGw.diff)+' vs avg':'—')+'</small></div>'+
      '<div class="rv-mini-stat clickable" onclick="if('+Number(bigRise?.gw||0)+')rvChipOpen('+Number(d.id)+','+Number(bigRise?.gw)+')"><span>Biggest Rise</span><b>'+(bigRise?rvShortRank(bigRise.from)+' → '+rvShortRank(bigRise.to):'—')+'</b><small>'+(bigRise?'GW '+bigRise.gw:'—')+'</small></div>'+
      '<div class="rv-mini-stat clickable" onclick="if('+Number(bigFall?.gw||0)+')rvChipOpen('+Number(d.id)+','+Number(bigFall?.gw)+')"><span>Biggest Fall</span><b>'+(bigFall?rvShortRank(bigFall.from)+' → '+rvShortRank(bigFall.to):'—')+'</b><small>'+(bigFall?'GW '+bigFall.gw:'—')+'</small></div>'+
     '</div>'+
    '</div>'+
    '<div class="rv-card-box">'+
     '<div class="rv-subhead-row"><button type="button" class="rv-subhead-btn" onclick="if('+Number(gwCap?.id||0)+')rvProfile('+Number(gwCap?.id)+')">Captaincy <small>'+(gwCap?esc(gwCap.name)+' (GW'+d.pick_gw+')':'')+'</small></button></div>'+
     '<div class="rv-mini-grid-4">'+
      '<div class="rv-mini-stat"><span>Captain Points</span><b>'+(capSi?rvNum(capSi.captain_points):'…')+'</b><small>'+(capSi?capSi.per_gw+' a gameweek':'Calculating…')+'</small></div>'+
      '<div class="rv-mini-stat"><span>Captain Accuracy</span><b>'+(capSi&&capSi.accuracy_pct!=null?capSi.accuracy_pct+'%':'…')+'</b><small>'+(capSi?capSi.best_picks+' of '+capSi.gw_count+' best':'Official picks')+'</small></div>'+
      '<div class="rv-mini-stat"><span>Missed Points</span><b class="rv-down">'+(capSi?rvNum(capSi.missed_points):'…')+'</b><small>vs best starter</small></div>'+
      '<div class="rv-mini-stat"><span>Perfect Captaincy</span><b class="rv-up">'+(capSi?rvNum(capSi.perfect_captaincy):'…')+'</b><small>with hindsight</small></div>'+
     '</div>'+
    '</div>'+
    '<div class="rv-card-box">'+
     '<div class="rv-subhead-row"><button type="button" class="rv-subhead-btn" onclick="rvOpenTransfersModal(RV.data.get(\''+id+'\'))">Transfers <small>View log ›</small></button></div>'+
     '<div class="rv-mini-grid-4">'+
      '<div class="rv-mini-stat clickable" onclick="rvOpenTransfersModal(RV.data.get(\''+id+'\'))"><span>Transfers</span><b>'+(trSi?rvNum(trSi.total):rvNum((d.transfers||[]).length))+'</b><small>this season</small></div>'+
      '<div class="rv-mini-stat"><span>Hits</span><b class="'+(trSi?.hits>0?'rv-down':'')+'">'+(trSi?(trSi.hits>0?'-'+trSi.hits+' pts':'0 pts'):'…')+'</b><small>'+(trSi?trSi.extra_transfers+' extra':'Official cost')+'</small></div>'+
      '<div class="rv-mini-stat"><span>Net Points</span><b class="'+(trSi?.net_points>0?'rv-up':trSi?.net_points<0?'rv-down':'')+'">'+(trSi?rvDiff(trSi.net_points)+' pts':'…')+'</b><small>1-GW in vs out</small></div>'+
      '<div class="rv-mini-stat"><span>Success Rate</span><b>'+(trSi&&trSi.success_rate!=null?trSi.success_rate+'%':'…')+'</b><small>'+(trSi?trSi.paid_off+' of '+trSi.transfer_weeks+' weeks':'Net positive')+'</small></div>'+
     '</div>'+
    '</div>'+
    (window.VX_RIVALS_FIX_8?'</div>':'')+
   '</div>'+
  '</div>'+
  (hideLad?'':rvRankLadderHtml(d))+
 '</section>';
}

function rvOpenSeasonModal(id){
 if(!rvFxC())return;
 const s=String(id||'');
 const d=RV.data.get(s);
 if(!d)return toast('Wait for manager data to finish loading');
 let dlg=document.getElementById('rvSeasonDlg');
 if(!dlg){
  dlg=document.createElement('dialog');
  dlg.id='rvSeasonDlg';
  dlg.className='rv-dialog';
  dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close()});
  document.body.appendChild(dlg);
 }else if(!dlg.classList.contains('rv-dialog')){
  dlg.classList.add('rv-dialog');
 }
 const past=Array.isArray(d.past)?[...d.past].reverse():[];
 const count=past.length;
 const mgr=d.manager||('ID '+d.id);
 const rowsHtml=count
  ?'<table class="rv-season-tbl"><colgroup><col style="width:34%"><col style="width:33%"><col style="width:33%"></colgroup><thead><tr><th>Season</th><th>Total Points</th><th>Rank</th></tr></thead><tbody>'+
    past.map(r=>'<tr><td>'+esc(r.season||r.season_name||'—')+'</td><td>'+rvNum(r.points??r.total_points)+'</td><td>'+rvNum(r.rank)+'</td></tr>').join('')+
    '</tbody></table>'
  :'<p class="rv-season-empty">No previous completed seasons recorded.</p>';
 dlg.innerHTML='<div class="rv-season-head">'+
   '<div class="rv-season-head-txt"><strong>'+esc(mgr)+'</strong><small>'+count+' completed season'+(count===1?'':'s')+' · Season History</small></div>'+
   '<button type="button" class="rv-season-close" aria-label="Close season history" onclick="this.closest(\'dialog\').close()">×</button>'+
  '</div>'+
  '<div class="rv-season-body">'+rowsHtml+'</div>';
 if(!dlg.open)dlg.showModal();
}
function rvSocialFooterHtml(){
 return '';
}

function rvDraw(){
 const root=$('#rivals');if(!root?.classList.contains('active'))return;
 rvInstallHomeIdHook();
 const fxC=rvFxC();
 const input=$('#rvId'),typed=input?.value||'',focused=input===document.activeElement;
 const myInput=$('#rvMyId'),myTyped=myInput?.value,myFocused=myInput===document.activeElement;
 const own=rvOwn(),ownData=own?RV.data.get(own):null;
 const activeDrill=rvActiveDrillId();
 const records=[...(own?[own]:[]),...RV.ids].map(id=>({id,d:RV.data.get(id),err:RV.errors.get(id),own:id===own}));
 records.sort((x,y)=>(y.d?.live_total??-1)-(x.d?.live_total??-1));
 const gwNum=records.find(r=>r.d?.pick_gw)?.d?.pick_gw||state.gw||'';
 const nextGwNum=records.find(r=>r.d?.next_gw)?.d?.next_gw||(Number(gwNum)?Number(gwNum)+1:'');
 const cmpReady=RV.compareIds.length===2;

 const tableHtml='<div class="rv-watch"><table class="rv-watch-table"><thead><tr>'+
  '<th>Manager</th>'+(fxC?'<th>Season</th>':'')+'<th>Chips</th><th>GW'+esc(gwNum)+'</th><th>Rank</th><th>Total</th><th>vs Me</th>'+(fxC?'<th>FT#'+esc(nextGwNum)+'</th><th>ITB</th>':'')+'<th>Transfer</th><th>Captain</th><th>In Play</th><th>Compare</th>'+
  '</tr></thead><tbody>'+records.map(r=>{
   const d=r.d;
   const flag=d?.flag&&/^[A-Z]{3}$/.test(d.flag)?'<img class="rv-flag" alt="'+esc(d.region||'')+'" src="https://fantasy.premierleague.com/img/flags/'+d.flag+'.svg" onerror="this.hidden=true">':'';
   const chipPills=d?rvChipButtonsHtml(d,r.id,true):'<span class="rv-flat">—</span>';
   const diff=(r.own)?'<span class="rv-you-tag">YOU</span>':(ownData?.live_total!=null&&d?.live_total!=null)?(()=>{const g=d.live_total-ownData.live_total;return '<span class="'+(g>0?'rv-down':g<0?'rv-up':'rv-flat')+'" title="'+esc(g>0?Math.abs(g)+' pts ahead of you':g<0?Math.abs(g)+' pts behind you':'Level on points')+'">'+rvDiff(g)+'</span>'})():'<span class="rv-flat">—</span>';
   const cap=(d?.players||[]).find(p=>p.is_captain);
   const capHtml=cap?'<span class="rv-cap-cell" title="'+esc(cap.name)+(cap.contribution!=null?' · '+cap.contribution+' pts':'')+'">'+esc(cap.name)+(cap.contribution!=null?'<small>'+cap.contribution+'</small>':'')+'</span>':'<span class="rv-flat">—</span>';
   const checked=RV.compareIds.includes(r.id);
   const seasonCnt=d?(Number.isInteger(d.career?.seasons)?d.career.seasons:(Array.isArray(d.past)?d.past.length:null)):null;
   const seasonCell=fxC
    ?'<td class="rv-season-cell">'+(seasonCnt!=null?'<button type="button" class="rv-season-btn" onclick="event.stopPropagation();rvOpenSeasonModal(\''+esc(r.id)+'\')" title="View season history for '+esc(d?.manager||('ID '+r.id))+'">'+rvNum(seasonCnt)+'</button>':'<span class="rv-flat">—</span>')+'</td>'
    :'';
   const gwTone=d?.rank_change>0?'is-up':d?.rank_change<0?'is-down':'is-flat';
   const gwCell=fxC
    ?'<td class="rv-gw-cell"><span class="rv-gw-box '+gwTone+'" title="'+esc(d?.rank_change>0?'Rank gain (+'+rvNum(d.rank_change)+')':d?.rank_change<0?'Rank loss ('+rvNum(d.rank_change)+')':'GW score')+'">'+rvNum(d?.live_net)+'</span></td>'
    :'<td><strong>'+rvNum(d?.live_net)+'</strong></td>';
   const ftCell=fxC
    ?'<td class="rv-ft-cell">'+(d?.next_ft!=null?'<strong>'+rvNum(d.next_ft)+'</strong>':'<span class="rv-flat">—</span>')+'</td>'
    :'';
   const itbCell=fxC
    ?'<td class="rv-itb-cell">'+(d?'<span class="rv-itb-line" title="Squad Value '+esc(rvMoney(d.value))+' · Bank '+esc(rvMoney(d.bank))+'"><b>'+esc(rvShortMoney(d.value))+'</b> <span class="rv-itb-lbl">Squad</span> <span class="rv-itb-sep">-</span> <b>'+esc(rvShortMoney(d.bank))+'</b> <span class="rv-itb-lbl">Bank</span></span>':'<span class="rv-flat">—</span>')+'</td>'
    :'';
   return '<tr data-rv-manager="'+r.id+'" class="'+(activeDrill===r.id?'rv-row-selected':'')+'">'+
    '<td><div class="rv-mgr-cell"><div class="rv-mgr-stack"><div class="rv-mgr-top">'+flag+(r.own?'<span class="rv-you-tag">YOU</span>':'')+'</div><div class="rv-mgr-namewrap"><button type="button" class="rv-mgr-btn" onclick="rvDrillSelect(\''+r.id+'\')" title="'+esc((d?.manager||'ID '+r.id)+(d?.team?' · '+d.team:''))+'">'+esc(d?.manager||'ID '+r.id)+'</button>'+(!r.own?'<small class="rv-mgr-id">ID'+esc(r.id)+'</small>':'')+'</div></div>'+(!r.own?'<button type="button" class="rv-remove-btn" aria-label="Remove '+r.id+'" onclick="rvRemove(\''+r.id+'\')">×</button>':'')+'</div></td>'+
    seasonCell+
    '<td><span class="rv-chip-pills">'+chipPills+'</span></td>'+
    gwCell+
    '<td><div class="rv-rank-cell"><span class="rv-rank-main" title="'+esc(rvNum(d?.official_rank))+'">'+rvShortRank(d?.official_rank)+'</span>'+rvRankArrowHtml(d?.rank_change,true)+'</div></td>'+
    '<td><span class="rv-total-cell">'+rvNum(d?.live_total)+rvRankArrowHtml(d?.rank_change,false)+'</span></td>'+
    '<td class="rv-diff-cell">'+diff+'</td>'+
    ftCell+
    itbCell+
    '<td>'+(d?rvTransfersCompactHtml(d):'<span class="rv-flat">—</span>')+'</td>'+
    '<td>'+capHtml+'</td>'+
    '<td>'+rvInPlayHtml(r.id,d,r.err)+'</td>'+
    '<td><label class="rv-cmp-label" aria-label="Select '+esc(d?.manager||r.id)+' to compare"><input type="checkbox" class="rv-cmp-check" '+(checked?'checked':'')+' onchange="rvToggleCompare(\''+r.id+'\',this.checked)"></label></td>'+
   '</tr>';
  }).join('')+'</tbody></table></div>';

 const nextMarkup=document.createElement('template');
 nextMarkup.innerHTML='<div class="rv-panel rv-watchlist-panel">'+
  '<div class="rv-controls">'+
   '<input class="input" id="rvId" aria-label="Rival FPL manager ID" inputmode="numeric" placeholder="Add Rival ID" onkeydown="if(event.key===\'Enter\')rvAdd()">'+
   '<button type="button" class="btn primary rv-add-btn" onclick="rvAdd()">Add</button>'+
   '<button type="button" class="rv-refresh-sym '+(RV.busy?'is-busy':'')+'" onclick="rvRefresh(true)" '+(RV.busy?'disabled':'')+' title="Refresh rivals" aria-label="Refresh rivals">'+RV_REFRESH_SVG+'</button>'+
   '<div class="rv-meta-right">'+
    (cmpReady?'<button type="button" class="rv-compare-launch" onclick="rvOpenCompare()">Compare (2)</button><button type="button" class="btn rv-compare-clear" onclick="rvClearCompare()">Clear</button>':(RV.compareIds.length===1?'<span class="rv-count-pill">Select 1 more to compare</span>':''))+
    '<span class="rv-count-pill">'+RV.ids.length+'/20 rivals'+(RV.updated?' · '+new Date(RV.updated).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):'')+'</span>'+
   '</div>'+
  '</div>'+
  tableHtml+
  records.filter(r=>r.err).map(r=>'<p class="rv-error">'+esc(r.id+': '+r.err)+'</p>').join('')+
 '</div>'+rvDrilldownHtml()+rvSocialFooterHtml();

 root.replaceChildren(nextMarkup.content);
 const nextMy=$('#rvMyId');if(nextMy){if(myTyped!==undefined)nextMy.value=myTyped;if(myFocused)nextMy.focus()}
 const next=$('#rvId');if(next){next.value=typed;if(focused)next.focus()}
}

setInterval(()=>{if(document.visibilityState==='visible'&&rvIsActive())rvRefresh(false)},60000);
'''

