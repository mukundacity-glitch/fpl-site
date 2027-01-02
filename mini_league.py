"""Self-contained public mini-league directory and bounded live standings."""
import asyncio
import time
import FPL_VORTEX_9_1_0 as vx
from rival_tracker import valid_id, player_visual, estimate_ft, in_play_summary

WINDOW = 10
MAX_PAGE = 1_000_000


def number(v):
    return v if type(v) is int else None


def memberships(entry):
    groups = entry.get("leagues") or {}
    result = []
    for kind in ("classic", "h2h"):
        for x in groups.get(kind, []) or []:
            if not valid_id(x.get("id")):
                continue
            rank, last = number(x.get("entry_rank")), number(x.get("entry_last_rank"))
            result.append({
                "id": int(x["id"]), "kind": kind, "name": str(x.get("name") or "League"),
                "type": x.get("league_type"), "rank": rank, "last_rank": last,
                "movement": last-rank if rank and last else None,
                "size": number(x.get("rank_count")), "percentile": x.get("entry_percentile_rank"),
                "start_event": number(x.get("start_event")),
            })
    return result


async def directory(mid):
    if not valid_id(mid):
        raise ValueError("Invalid manager")
    entry = await vx.manager_entry(int(mid))
    if entry.get("id") != int(mid):
        raise ValueError("Manager unavailable")
    return {"id": int(mid), "team": entry.get("name"),
            "manager": " ".join(str(entry.get(k) or "").strip() for k in ("player_first_name","player_last_name")).strip(),
            "leagues": memberships(entry), "source_time": vx.CACHE_META.get(f"entry/{mid}/")}


def league_total(history, start, gw, net):
    """Classic full-season-phase points, including hits exactly once.
    Missing prior/baseline history is not treated as zero."""
    if type(start) is not int or not 1 <= start <= gw or type(net) is not int:
        return None
    rows = {r.get("event"): r for r in history}
    def cumulative(n):
        return 0 if n == 0 else number(rows.get(n,{}).get("total_points"))
    prior, base = cumulative(gw-1), cumulative(start-1)
    if prior is None or base is None:
        return None
    return prior-base+net


def detailed_row(row,picks,hist,pmap,tmap,scores,tfx,gw,event,kind,start,live_ok):
    h = sorted((x for x in hist.get("current",[]) if type(x.get("event")) is int and x["event"]<=gw), key=lambda x:x["event"])
    eh = picks.get("entry_history") or {}
    chip = picks.get("active_chip")
    hits = number(eh.get("event_transfers_cost"))
    result = dict(row)
    result.update(bank=number(eh.get("bank")),value=number(eh.get("value")),hits=hits,
                  transfers=number(eh.get("event_transfers")),chip=chip,
                  recent=[{"gw":x["event"],"points":number(x.get("points"))} for x in h[-5:]],
                  history=[{"gw":x["event"],"rank":number(x.get("overall_rank")),"points":number(x.get("points")),"total":number(x.get("total_points"))} for x in h],
                  chips=[{"name":x.get("name"),"gw":x.get("event")} for x in hist.get("chips",[]) if type(x.get("event")) is int and x["event"]<=gw],
                  next_ft=estimate_ft(hist,h[0]["event"],gw) if h else None)
    valid = picks.get("picks") or []
    if len(valid)!=15 or len({p.get("element") for p in valid})!=15 or sorted(p.get("position",0) for p in valid)!=list(range(1,16)) or any(p.get("element") not in pmap for p in valid):
        return result
    cap = next((p for p in valid if p.get("is_captain")),None)
    result["captain"]=player_visual(cap["element"],pmap,tmap) if cap else None
    if not live_ok or hits is None or any(p["element"] not in scores for p in valid):
        return result
    res=vx.score_team(valid,chip,hits,scores,vx._pinfo(pmap),tfx)
    finished=bool(event.get("finished") and event.get("data_checked"))
    current=next((x for x in h if x["event"]==gw),{})
    prev=next((x for x in h if x["event"]==gw-1),{})
    net=res["net"]
    if finished and type(current.get("total_points")) is int and (gw==1 or type(prev.get("total_points")) is int):
        net=current["total_points"]-(prev.get("total_points") if gw>1 else 0)
    players=[]
    for p in res["rows"]:
        tf=tfx.get(pmap[p["id"]]["team"],{"started":0,"finished":0})
        players.append({**p,"playing_now":p["minutes"]>0 and tf["started"]>tf["finished"]})
    cp=next((p for p in players if p["id"]==res["captain_effective"]),None)
    result.update(live_net=net,bench=res["bench_points"],in_play=in_play_summary(players,chip,True),
                  captain=player_visual(cp["id"],pmap,tmap) if cp else result["captain"],
                  captain_points=cp["contribution"] if cp else None,
                  yet_to_play=sum(p["mult"]>0 and p["status"]=="pending" for p in players),
                  live_total=league_total(h,start,gw,net) if kind=="classic" else None,
                  final=finished)
    return result


async def standings(mid,kind,lid,page,window):
    if not valid_id(mid) or not valid_id(lid) or kind not in ("classic","h2h") or not 1<=page<=MAX_PAGE or not 0<=window<5:
        raise ValueError("Invalid league request")
    mid,lid=int(mid),int(lid)
    entry=await vx.manager_entry(mid)
    membership=next((x for x in memberships(entry) if x["id"]==lid and x["kind"]==kind),None)
    if entry.get("id")!=mid or not membership:
        raise ValueError("League not found in manager's memberships")
    boot=await vx.bootstrap()
    gw=vx.live_target_gw(boot)
    key=f"leagues-{kind}/{lid}/standings/?page_standings={page}"
    data=await vx.fpl_get(key,60)
    league=data.get("league") or {}
    if league.get("id")!=lid:
        raise ValueError("League response mismatch")
    block=data.get("standings") or {}
    if not isinstance(block.get("results"),list):
        raise ValueError("Standings unavailable")
    raw=block["results"]
    start=number(league.get("start_event")) or membership.get("start_event")
    rows=[]
    for x in raw:
        if not valid_id(x.get("entry")):
            continue
        rank,last=number(x.get("rank")),number(x.get("last_rank"))
        rows.append({"id":int(x["entry"]),"rank":rank,"last_rank":last,"movement":last-rank if rank and last else None,
                     "team":x.get("entry_name"),"manager":x.get("player_name"),"total":number(x.get("total")),
                     "event_total":number(x.get("event_total")),"won":number(x.get("matches_won")),
                     "drawn":number(x.get("matches_drawn")),"lost":number(x.get("matches_lost")),
                     "h2h_points":number(x.get("points_total")),"points_for":number(x.get("points_for"))})
    event=next((x for x in boot.get("events",[]) if x.get("id")==gw),{})
    live_ok=False
    stamp=None
    # A full official page is at most 50. Live picks are extra requests, so
    # detail is capped, but every official row stays on the page.
    enrich_cap=20
    enrich_ids=[]
    for row in rows:
        if row["id"]==mid and row["id"] not in enrich_ids:
            enrich_ids.append(row["id"])
    for row in rows:
        if len(enrich_ids)>=enrich_cap:
            break
        if row["id"] not in enrich_ids:
            enrich_ids.append(row["id"])
    enrich_ids=set(enrich_ids)
    if gw:
        live,fx=await vx._live_inputs(gw)
        stamp=vx.CACHE_META.get(f"event/{gw}/live/")
        live_ok=bool(live.get("elements") and fx and stamp and time.time()-stamp<180)
        scores=vx.live_player_scores(live,fx) if live_ok else {}
        tfx=vx.team_fixture_status(fx)
        pmap,tmap=vx.maps(boot)
        sem=asyncio.Semaphore(4)
        async def enrich(row):
            if row["id"] not in enrich_ids:
                return row
            async with sem:
                try:
                    picks,hist=await asyncio.gather(vx.manager_picks(row["id"],gw),vx.manager_history(row["id"]))
                    if not isinstance(hist,dict) or not isinstance(picks,dict) or time.time()-vx.CACHE_META.get(f"entry/{row['id']}/event/{gw}/picks/",0)>180 or time.time()-vx.CACHE_META.get(f"entry/{row['id']}/history/",0)>300:
                        return row
                    return detailed_row(row,picks,hist,pmap,tmap,scores,tfx,gw,event,kind,start,live_ok)
                except Exception:
                    return row
        rows=await asyncio.gather(*(enrich(x) for x in rows))
    # Only a complete league can receive a whole-league provisional ranking.
    ranked=kind=="classic" and page==1 and not block.get("has_next") and len(raw)==len(rows) and bool(rows) and all(type(x.get("live_total")) is int for x in rows)
    if ranked:
        for x in rows:
            x["live_rank"]=1+sum(y["live_total"]>x["live_total"] for y in rows)
    matches=None
    if kind=="h2h" and gw:
        try:
            match_key=f"leagues-h2h-matches/league/{lid}/?event={gw}&page={page}"
            m=await vx.fpl_get(match_key,60)
            if isinstance(m.get("results"),list) and time.time()-vx.CACHE_META.get(match_key,0)<180:
                matches=[{"home":x.get("entry_1_name"),"away":x.get("entry_2_name"),"home_points":number(x.get("entry_1_points")),"away_points":number(x.get("entry_2_points")),"finished":x.get("finished")} for x in m["results"] if x.get("event")==gw]
        except Exception:
            pass
    return {"matches":matches,"league":{**membership,"name":league.get("name") or membership["name"],"start_event":start},
            "gw":gw,"page":page,"window":window,"page_count":len(raw),"has_next":bool(block.get("has_next")),
            "rows":rows,"live_rank_complete":ranked,"live_available":live_ok,"live_source_time":stamp,
            "live_detail_cap":enrich_cap,"standings_source_time":vx.CACHE_META.get(key),"final":bool(event.get("finished") and event.get("data_checked"))}


def apply(page):
    anchors={
        '<section id="rivals" class="page"></section>':'<section id="rivals" class="page"></section><section id="minileague" class="page"></section>',
        "if(id==='rivals')rvOpen();":"if(id==='rivals')rvOpen();if(id==='minileague')mlOpen();",
        '<h2>TEAM RIVAL</h2>':'<div class="ml-launch"><h2>TEAM RIVAL</h2><button class="ml-launch-btn" onclick="mlEnter()">MINI LEAGUE</button></div>',
        "</style></head>":CSS+"\n</style></head>",
        "</script></body></html>":JS+"\n</script></body></html>",
    }
    for old,new in anchors.items():
        if page.count(old)!=1:
            raise RuntimeError("Mini League anchor changed: "+old)
        page=page.replace(old,new,1)
    # Keep the existing social SVGs and URLs, but render a single shared strip.
    marker = "'+homeSocial()+'"
    if page.count(marker) != 1:
        raise RuntimeError("Home community insertion changed")
    page = page.replace(marker, "", 1)
    start = page.index("function homeSocial(){")
    end = page.index("\n", start)
    page = page[:start] + SOCIAL_JS + page[end:]
    anchor = '</main>\n<nav class="footer">'
    if page.count(anchor) != 1:
        raise RuntimeError("Shared community insertion changed")
    page = page.replace(anchor, '<nav id="vxCommunityStrip" aria-label="VORTEX COMMUNITY"></nav>'+anchor, 1)
    # Presentation-only cleanup after all existing page templates are applied.
    notes = {
        "Actual official FPL statistics. AVG = earlier played gameweeks; — = no appearance or missing data.": "",
        " *Current GW may still change.": "",
        "Official FPL gameweek transfer totals.": "",
        "Official FPL injury, doubt and suspension statuses only. News dates are supplied by FPL; older active injuries remain visible. Loans and departed players excluded.": "",
        " · current price and ownership. Click any column to sort.": "",
        "Official FPL price-change predictor · scheduled 00:00 UK daily · estimates are not guarantees. Dashboard refreshes every 30 minutes.": "Price forecasts · estimates",
        "Published overall rank, logarithmic scale, best rank at top. Current page only; not historic mini-league rank.": "Overall rank · log scale · displayed managers",
        "*FT is next-GW opening allowance reconstructed from published history. Data is enriched in batches of 10; unavailable data stays blank.": "*FT = reconstructed next-GW allowance. Official rank and points are shown for every manager on the page.",
    }
    for old,new in notes.items():
        page=page.replace(old,new)
    return page.replace("</script></body></html>", CHIP_DISPLAY_JS+"\n</script></body></html>",1)


SOCIAL_JS = r"""HOME_CFG.tiktok='https://www.tiktok.com/@fpl_vortex';SOC_ICONS.tiktok='<svg viewBox="0 0 24 24"><path d="M16.6 2c.4 2.8 2 4.5 4.8 4.7v3.5a9 9 0 0 1-4.8-1.5v7.1a6.2 6.2 0 1 1-6.2-6.2c.4 0 .8 0 1.2.1v3.6a2.8 2.8 0 1 0 1.5 2.5V2z"/></svg>';function homeSocial(){const labels={youtube:'YouTube',discord:'Discord',telegram:'Telegram',x:'X',tiktok:'TikTok'};return Object.keys(labels).map(k=>'<a class="socBtn '+k+'" href="'+esc(HOME_CFG[k])+'" target="_blank" rel="noopener noreferrer" aria-label="'+labels[k]+'" title="'+labels[k]+'"><span class="socIc" aria-hidden="true">'+SOC_ICONS[k]+'</span></a>').join('')}
document.getElementById('vxCommunityStrip').innerHTML=homeSocial();"""


CSS=r'''
#rivals .ml-launch,#minileague .ml-heading{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
#rivals .ml-launch-btn{background:#08a34f;color:white;border:1px solid #8cfac3;border-radius:10px;font-size:clamp(17px,2vw,30px);font-weight:950;padding:8px 18px;cursor:pointer;letter-spacing:.035em}
html[data-theme=light] #rivals .ml-launch-btn{background:#087d46;color:#fff;border-color:#065f34}
#minileague{font-size:16px;min-width:0;--ml-blue:#83caff;--ml-green:#67f4c0;--ml-gold:#ffcf69}
#minileague .ml-panel{background:linear-gradient(145deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:15px;padding:clamp(8px,1.1vw,16px);margin:8px 0;min-width:0}
#minileague h2{font-size:clamp(29px,3.5vw,43px);color:var(--ml-green);font-weight:950;margin:0;line-height:1.15}
#minileague h3{font-size:clamp(20px,2vw,28px);color:var(--ml-gold);text-transform:uppercase;margin:5px 0;overflow-wrap:anywhere}
#minileague .ml-sub{color:var(--muted);font-size:14px;line-height:1.4;margin:5px 0}
#minileague .ml-tools{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:8px 0}
#minileague .ml-tools input,#minileague .ml-tools select{min-width:0;max-width:100%;background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px;font:inherit}
#minileague .ml-tools input{flex:1 1 160px}
#minileague .btn{min-height:38px;font-weight:850;padding:6px 9px;white-space:normal}
#minileague .ml-active{background:#1c6549;border-color:#67f4c0;color:#fff}
#minileague .ml-directory,#minileague .ml-table{table-layout:fixed;width:100%;min-width:0!important;border-collapse:collapse;font-variant-numeric:tabular-nums}
#minileague th,#minileague td{padding:5px 4px!important;font-size:clamp(14px,1.2vw,19px)!important;line-height:1.2;font-weight:800!important;white-space:normal!important;overflow-wrap:anywhere;vertical-align:middle;border-bottom:1px solid var(--line)}
#minileague thead th{background:#183b55;color:#e6f4ff;font-size:13px!important;text-transform:uppercase}
#minileague tbody tr:nth-child(even){background:var(--panel2)}
#minileague .ml-directory th:first-child{width:49%}
#minileague .ml-table th:first-child{width:6%}
#minileague .ml-table th:nth-child(2){width:25%}
#minileague .ml-link{background:none;border:0;font:inherit;color:var(--cyan);font-weight:900;text-align:left;padding:0;cursor:pointer;max-width:100%;overflow-wrap:anywhere}
#minileague .ml-name small{display:block;color:var(--muted);font-size:13px;margin-top:2px}
#minileague .ml-live{background:#183c61!important;color:#c4e7ff!important}
#minileague .ml-own td{box-shadow:inset 0 -2px #67f4c0}
#minileague .ml-pos{color:var(--ml-green)}#minileague .ml-neg{color:var(--red)}
#minileague .ml-cap{display:flex;align-items:center;gap:4px;min-width:0}
#minileague .ml-cap img{width:40px;height:48px;object-fit:contain;flex:0 0 40px}
#minileague .ml-form{display:flex;gap:3px;flex-wrap:wrap}
#minileague .ml-form b{padding:3px 4px;border-radius:5px;background:var(--panel2);font-size:13px;border:1px solid var(--line)}
#minileague .ml-summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:6px}
#minileague .ml-kpi{padding:9px;border-radius:9px;border:1px solid var(--line);border-top:3px solid var(--ml-green);background:var(--panel2)}
#minileague .ml-kpi b{display:block;color:var(--ml-green);font-size:clamp(22px,2vw,32px)}
#minileague .ml-columns{display:flex;flex-wrap:wrap;gap:8px;padding:6px 0}
#minileague .ml-columns label{font-size:14px;font-weight:800}
#minileague .ml-chart{width:100%;height:auto;display:block;background:var(--panel);border:1px solid var(--line);border-radius:10px}
#minileague .ml-legend{display:flex;flex-wrap:wrap;gap:10px;font-size:14px;margin-top:6px}
#minileague button:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#minileague .ml-match{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:8px;padding:7px;background:var(--panel2);border-bottom:1px solid var(--line);overflow-wrap:anywhere}#minileague .ml-match strong{color:var(--ml-green)}#minileague .ml-match b:last-child{text-align:right}
#minileague .ml-chip{display:inline-block;border:1px solid #a78bfa;background:#503477;color:#fff;border-radius:6px;padding:3px 5px;font-size:13px;font-weight:850;cursor:pointer}

@media(max-width:550px){#minileague .ml-directory td,#minileague .ml-directory th{font-size:13px!important}#minileague .ml-directory th:first-child{width:46%}#minileague .ml-summary{grid-template-columns:repeat(2,minmax(0,1fr))}}

/* Shared, logo-only community strip. Existing artwork, links and accessible names. */
#vxCommunityStrip{display:flex;justify-content:center;align-items:center;gap:8px;margin:3px 0 6px;padding:3px 6px;background:var(--panel);border:1px solid var(--line);border-radius:10px;min-width:0}
#vxCommunityStrip .socBtn{padding:0!important;min-height:0!important;border:0;background:none;display:grid;place-items:center;flex:0 0 42px;width:42px;height:42px;border-radius:12px}
#vxCommunityStrip .socIc{width:42px;height:42px;border-radius:11px;box-shadow:none}
#vxCommunityStrip .socIc svg{width:24px;height:24px}
#vxCommunityStrip .socBtn.x .socIc,#vxCommunityStrip .socBtn.tiktok .socIc{background:#111}
#vxCommunityStrip .socBtn:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#pitch .vxHomeMedia{grid-template-columns:minmax(0,1fr)!important}
/* Mini League: distribute space according to content, not equal column widths. */
.shell:has(#minileague.active){width:100%;max-width:1680px!important;min-width:0;box-sizing:border-box}
#minileague,#minileague .ml-panel{min-width:0;max-width:100%;box-sizing:border-box}
#minileague .ml-table{table-layout:auto;width:100%;border-collapse:separate;border-spacing:0;min-width:0!important}
#minileague .ml-table th,#minileague .ml-table td{padding:3px 6px!important;vertical-align:middle}
#minileague .ml-table thead th{position:sticky;top:0;text-align:center;line-height:1.15;padding-block:7px!important}
#minileague .ml-table th:first-child,#minileague .ml-table th:nth-child(2){width:auto}
#minileague .ml-standings .ml-c-position{width:1%;min-width:46px;text-align:center;white-space:nowrap!important}
#minileague .ml-standings .ml-c-name{width:auto;min-width:132px;text-align:left}
#minileague .ml-standings .ml-c-captain{width:1%;text-align:left}
#minileague .ml-standings th:not(.ml-c-name):not(.ml-c-captain):not(.ml-c-position),#minileague .ml-standings td:not(.ml-c-name):not(.ml-c-captain):not(.ml-c-position){width:1%;min-width:58px;text-align:center}
#minileague .ml-standings td:not(.ml-c-name):not(.ml-c-captain){white-space:nowrap!important;font-variant-numeric:tabular-nums}
#minileague .ml-standings .ml-c-form{min-width:108px!important}
#minileague .ml-standings .ml-c-transfers,#minileague .ml-standings .ml-c-rank{min-width:96px!important}
#minileague .ml-standings .ml-c-value,#minileague .ml-standings .ml-c-bank{min-width:89px!important}
#minileague .ml-cap{display:flex;align-items:center;gap:6px;width:max-content;max-width:none!important;white-space:nowrap!important;overflow-wrap:normal!important}
#minileague .ml-cap img{width:40px!important;height:48px!important;max-height:none!important;flex:0 0 40px}
#minileague .ml-cap-info{display:flex;flex-direction:column;gap:1px;white-space:nowrap!important;overflow-wrap:normal!important}
#minileague .ml-cap-name{display:block;white-space:nowrap!important;overflow-wrap:normal!important;word-break:normal!important}
#minileague .ml-cap-points{color:var(--ml-green);font-weight:900}
#minileague .ml-c-total{color:var(--ml-gold)}
#minileague .ml-c-rank{color:var(--ml-green)}
#minileague .ml-c-play{color:var(--ml-blue)}
#minileague .ml-c-value{color:#c8b2ff}
#minileague .ml-standings tbody tr:hover td{background-color:#17384b}
#minileague .ml-own td{box-shadow:inset 0 -2px #67f4c0;background-color:#143747}
#minileague .ml-columns{gap:4px 7px;padding:3px 0}
#minileague .ml-tools{margin:5px 0}
#minileague .ml-table.ml-reflow,#minileague .ml-table.ml-reflow tbody{display:block;width:100%;min-width:0}
#minileague .ml-table.ml-reflow thead{display:none}
#minileague .ml-table.ml-reflow tr{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:3px;padding:5px 0;border-bottom:1px solid var(--line)}
#minileague .ml-table.ml-reflow td{display:block;min-width:0!important;width:auto!important;max-width:100%;background:var(--panel2);border:0;border-radius:5px;text-align:left!important;white-space:normal!important}
#minileague .ml-table.ml-reflow td:before{display:block;content:attr(data-label);font-size:11px;color:var(--muted);font-weight:900;margin-bottom:2px}
#minileague .ml-table.ml-reflow td.ml-name{grid-column:span 3}
#minileague .ml-table.ml-reflow td.ml-c-captain{grid-column:1/-1}
#minileague .ml-table.ml-reflow td.ml-c-form{grid-column:span 2}
#minileague .ml-table.ml-reflow .ml-form{min-width:0}#minileague .ml-table.ml-reflow td{overflow-wrap:anywhere}
#minileague .ml-standings.ml-reflow td:not(.ml-c-name):not(.ml-c-captain){white-space:normal!important;overflow-wrap:anywhere!important}
@media(max-width:550px){#minileague .ml-table.ml-reflow tr{grid-template-columns:repeat(3,minmax(0,1fr))}#minileague .ml-table.ml-reflow td.ml-name{grid-column:span 2}#minileague .ml-table.ml-reflow td.ml-c-captain{grid-column:1/-1}#minileague .ml-table.ml-reflow td.ml-c-form{grid-column:1/-1}}

@media(max-width:360px){#minileague .ml-table.ml-reflow tr{grid-template-columns:repeat(2,minmax(0,1fr));max-width:100%;min-width:0}#minileague .ml-table.ml-reflow td.ml-name{grid-column:1/-1}#minileague .ml-table.ml-reflow td.ml-c-position{grid-column:1/-1}#minileague .ml-table.ml-reflow td{min-width:0!important;max-width:100%;box-sizing:border-box}}

/* Shared chip marks based on the existing VORTEX glyph set. */
.vx-chip-mark{display:inline-flex;align-items:center;justify-content:center;vertical-align:middle;width:1.6em;height:1.6em;min-width:1.6em;border-radius:7px;background:#37003c;color:#fff;line-height:1;font-size:1em;font-weight:950;margin-inline-end:.3em;border:1px solid #d9a5e0;box-sizing:border-box}
.vx-chip-mark[data-chip="BB"]{background:#14795e;border-color:#80e8c6}
.vx-chip-mark[data-chip="TC"]{background:#613c86;border-color:#d4b6ff}
.vx-chip-mark[data-chip="FH"]{background:#235ca1;border-color:#9bd1ff}
.vx-chip-mark[data-chip="WC"]{background:#87511d;border-color:#ffc981}
.chipGlyph .vx-chip-mark{margin:0}

/* Identity columns stay readable. Official pages scroll sideways instead of
   clipping the rank or league name under the page edge. */
#minileague .ml-scroll{overflow-x:auto;max-width:100%;min-width:0;contain:inline-size;-webkit-overflow-scrolling:touch;border:1px solid var(--line);border-radius:10px}
#minileague .ml-directory{table-layout:auto}
#minileague .ml-directory th:first-child,#minileague .ml-directory td:first-child{width:auto;min-width:168px;text-align:left;color:var(--text)!important;background:var(--panel);position:sticky;left:0;z-index:2}
#minileague .ml-directory thead th:first-child{z-index:3;background:#183b55;color:#f8fafc!important}
#minileague .ml-directory tbody tr:nth-child(even) td:first-child{background:var(--panel2)}
#minileague .ml-link{color:var(--text)!important;font-size:15px!important;font-weight:850;line-height:1.35!important;text-decoration:underline;text-underline-offset:2px;background:transparent!important;white-space:normal!important;overflow:visible!important}
#minileague .ml-standings .ml-c-position{position:sticky;left:0;z-index:2;min-width:76px;width:76px;background:var(--panel);color:var(--text)!important;box-shadow:2px 0 0 var(--line);text-align:center;white-space:nowrap!important;font-variant-numeric:tabular-nums;font-size:15px!important}
#minileague .ml-standings .ml-c-name{position:sticky;left:76px;z-index:2;min-width:180px;background:var(--panel);color:var(--text)!important;box-shadow:2px 0 0 var(--line);text-align:left}
#minileague .ml-standings thead .ml-c-position,#minileague .ml-standings thead .ml-c-name{z-index:4;background:#183b55;color:#f8fafc!important}
#minileague .ml-standings tbody tr:nth-child(even) .ml-c-position,#minileague .ml-standings tbody tr:nth-child(even) .ml-c-name{background:var(--panel2)}
#minileague .ml-standings tr.ml-own .ml-c-position,#minileague .ml-standings tr.ml-own .ml-c-name{background:#143747;color:#f8fafc!important}
html[data-theme=light] #minileague .ml-link,html[data-theme=light] #minileague .ml-directory td:first-child,html[data-theme=light] #minileague .ml-standings .ml-c-position,html[data-theme=light] #minileague .ml-standings .ml-c-name{color:#0f172a!important}
html[data-theme=light] #minileague thead th,html[data-theme=light] #minileague .ml-standings thead .ml-c-position,html[data-theme=light] #minileague .ml-standings thead .ml-c-name,html[data-theme=light] #minileague .ml-directory thead th:first-child{background:#0f3a4a!important;color:#f8fafc!important}
html[data-theme=light] #minileague .ml-standings tr.ml-own .ml-c-position,html[data-theme=light] #minileague .ml-standings tr.ml-own .ml-c-name{background:#d9f5ea!important;color:#064e3b!important}
#minileague .ml-table.ml-reflow td.ml-c-position,#minileague .ml-table.ml-reflow td.ml-name,#minileague .ml-table.ml-reflow td.ml-c-name{grid-column:1/-1;position:static;left:auto;min-width:0!important;width:auto!important;box-shadow:none;font-size:16px!important;color:var(--text)!important;background:transparent!important;text-align:left!important}
html[data-theme=light] #minileague .ml-table.ml-reflow td.ml-c-position,html[data-theme=light] #minileague .ml-table.ml-reflow td.ml-c-name{color:#0f172a!important}
html body #minileague table.ml-directory td .ml-link:not(#teamMatrix *):not(.matrixCell):not(.vortex-fdr):not(.fdrStrip *):not(#pitch .iconBtn){font-size:15px!important;line-height:1.35!important;color:var(--text)!important;-webkit-text-fill-color:var(--text)!important}
html[data-theme=light] body #minileague table.ml-directory td .ml-link:not(#teamMatrix *):not(.fdrStrip *){color:#0f172a!important;-webkit-text-fill-color:#0f172a!important}
html body #minileague .ml-standings .ml-c-position:not(#teamMatrix *){font-size:15px!important;color:var(--text)!important;-webkit-text-fill-color:var(--text)!important}
html[data-theme=light] body #minileague .ml-standings .ml-c-position:not(#teamMatrix *),html[data-theme=light] body #minileague .ml-standings .ml-c-name:not(#teamMatrix *){color:#0f172a!important;-webkit-text-fill-color:#0f172a!important}
html body #minileague table.ml-table.ml-reflow td.ml-c-position:not(#teamMatrix *):not(#pitch *){grid-column:1/-1;position:static;left:auto;min-width:0!important;width:auto!important;box-shadow:none;font-size:18px!important;font-weight:950!important;line-height:1.2!important;text-align:left!important;background:#143747!important;color:#f8fafc!important;-webkit-text-fill-color:#f8fafc!important}
html body #minileague table.ml-table.ml-reflow td.ml-c-name:not(#teamMatrix *):not(#pitch *){grid-column:1/-1;position:static;left:auto;min-width:0!important;width:auto!important;box-shadow:none;font-size:16px!important;font-weight:900!important;line-height:1.3!important;text-align:left!important;background:#102333!important;color:#f8fafc!important;-webkit-text-fill-color:#f8fafc!important}
html[data-theme=light] body #minileague table.ml-table.ml-reflow td.ml-c-position:not(#teamMatrix *):not(#pitch *){background:#0f3a4a!important;color:#f8fafc!important;-webkit-text-fill-color:#f8fafc!important}
html[data-theme=light] body #minileague table.ml-table.ml-reflow td.ml-c-name:not(#teamMatrix *):not(#pitch *){background:#e7eef6!important;color:#0f172a!important;-webkit-text-fill-color:#0f172a!important}
html body #minileague table.ml-directory.ml-reflow td:first-child:not(#teamMatrix *):not(#pitch *){grid-column:1/-1;position:static;left:auto;min-width:0!important;width:auto!important;font-size:16px!important;font-weight:900!important}

'''

JS=r'''
const ML={owner:null,dir:null,league:null,page:1,window:0,view:'standings',query:'',group:'all',data:null,busy:false,seq:0,updated:0,columns:['total','live','rank','captain','play','bench','transfers','value'],showCols:false};
const ML_COLS=[['total','OFFICIAL TOTAL'],['live','LIVE GW'],['rank','LIVE TOTAL / RANK'],['captain','CAPTAIN'],['play','IN PLAY'],['bench','BENCH'],['transfers','TRANSFERS / HITS'],['value','SQUAD VALUE'],['form','LAST 5 GW'],['bank','BANK'],['ft','NEXT FT*']];
function mlEnter(){showTab('minileague')}
function mlOpen(){
 const own=rvOwn();
 if(String(ML.owner)!==String(own)){ML.seq++;ML.owner=own;ML.dir=null;ML.league=null;ML.data=null;ML.busy=false}
 mlDraw();if(own&&!ML.dir&&!ML.busy)mlDirectory();else if(ML.league&&!ML.busy)mlLoad()
}
function mlBack(){if(ML.league){ML.seq++;ML.league=null;ML.data=null;ML.busy=false;ML.query='';mlDraw()}else showTab('rivals')}
async function mlDirectory(){
 const owner=rvOwn();if(!owner||ML.busy)return;
 const token=++ML.seq;ML.busy=true;ML.error='';mlDraw();
 try{const d=await api('/api/mini-leagues/'+owner,{timeout:30000,retries:0});if(String(d.id)!==String(owner)||!Array.isArray(d.leagues))throw Error('League directory mismatch');if(token===ML.seq)ML.dir=d}
 catch(e){if(token===ML.seq)ML.error=e.message||'League directory unavailable'}
 finally{if(token===ML.seq){ML.busy=false;mlDraw()}}
}
function mlSelect(id,kind){
 const d=ML.dir?.leagues.find(x=>x.id===id&&x.kind===kind);if(!d)return;
 ML.seq++;ML.busy=false;ML.league=d;ML.page=1;ML.window=0;ML.query='';ML.view='standings';ML.data=null;ML.error='';mlLoad()
}
function mlStep(n){
 if(ML.busy||!ML.data)return;
 if(n<0){if(ML.page<=1)return;ML.page--}
 else{if(!ML.data.has_next)return;ML.page++}
 ML.window=0;ML.data=null;mlLoad()
}
function mlJump(v){const n=Number(v);if(ML.busy||!Number.isInteger(n)||n<1||n>1000000)return;ML.page=n;ML.window=0;ML.data=null;mlLoad()}
async function mlLoad(){
 if(ML.busy||!ML.league||!rvOwn())return;
 const token=++ML.seq,league=ML.league,owner=rvOwn(),page=ML.page,window=ML.window;
 ML.busy=true;ML.error='';mlDraw();
 try{
  const d=await api('/api/mini-leagues/'+owner+'/'+league.kind+'/'+league.id+'/'+page+'/'+window,{timeout:100000,retries:0});
  if(d.league?.id!==league.id||d.page!==page||d.window!==window||!Array.isArray(d.rows))throw Error('League standings mismatch');
  if(token===ML.seq){ML.data=d;ML.updated=Date.now()}
 }catch(e){if(token===ML.seq)ML.error=e.message||'Standings unavailable'}
 finally{if(token===ML.seq){ML.busy=false;mlDraw()}}
}
function mlToggleColumn(k){if(!ML_COLS.some(x=>x[0]===k))return;ML.columns=ML.columns.includes(k)?ML.columns.filter(x=>x!==k):[...ML.columns,k];try{localStorage.setItem('vortex_ml_columns',JSON.stringify(ML.columns))}catch(_){}mlDraw()}
function mlView(v){ML.view=v;mlDraw()}
function mlSearch(v){ML.query=v;mlDraw()}
function mlGroup(v){ML.group=v;mlDraw()}
function mlChange(n){return '<span class="'+(n>0?'ml-pos':n<0?'ml-neg':'')+'">'+rvDiff(n)+'</span>'}
function mlCell(label,html,cls=''){return '<td class="'+cls+'" data-label="'+esc(label)+'">'+html+'</td>'}
function mlDirectoryTable(){
 const q=ML.query.toLowerCase();
 const items=(ML.dir?.leagues||[]).filter(x=>(ML.group==='all'||ML.group===x.kind||(ML.group==='private'&&x.type==='x'))&&x.name.toLowerCase().includes(q));
 const order=x=>x.type==='x'?0:x.kind==='h2h'?1:2;
 items.sort((a,b)=>order(a)-order(b)||String(a.name).localeCompare(String(b.name)));
 return '<div class="ml-tools"><input aria-label="Search leagues" placeholder="SEARCH LEAGUES" value="'+esc(ML.query)+'" oninput="mlSearch(this.value)"><select aria-label="League type" onchange="mlGroup(this.value)">'+[['all','ALL LEAGUES'],['private','PRIVATE LEAGUES'],['classic','CLASSIC'],['h2h','HEAD-TO-HEAD']].map(([v,n])=>'<option value="'+v+'" '+(ML.group===v?'selected':'')+'>'+n+'</option>').join('')+'</select></div><div class="ml-scroll"><table class="ml-directory"><thead><tr><th>LEAGUE</th><th>TYPE</th><th>RANK</th><th>SIZE</th></tr></thead><tbody>'+items.map(x=>'<tr><td><button class="ml-link" onclick="mlSelect('+x.id+',\''+x.kind+'\')">'+esc(x.name)+'</button></td><td>'+(x.kind==='h2h'?'H2H':x.type==='x'?'PRIVATE':'PUBLIC')+'</td><td>'+rvNum(x.rank)+' <small>'+mlChange(x.movement)+'</small></td><td>'+rvNum(x.size)+'</td></tr>').join('')+'</tbody></table></div>'+(items.length?'':'<p class="ml-sub">No leagues match that search.</p>');
}
function mlManager(r){
 const d=ML.data,g=d?.gw;
 return '<button class="ml-link" onclick="mlTeam('+r.id+','+(g||0)+')">'+esc(r.team||r.manager||'Manager')+'</button><small>'+esc(r.manager||'')+(String(r.id)===String(ML.owner)?' · YOU':'')+'</small>';
}
function mlTeam(id,gw){if(gw>0)rvChipOpen(id,gw,'league');else GenMLNoTeam(id)}
function GenMLNoTeam(id){window.open('https://fantasy.premierleague.com/entry/'+id+'/','_blank','noopener,noreferrer')}
function mlCap(r){return r.captain?'<button class="ml-link ml-cap" onclick="rvProfile('+Number(r.captain.id)+')">'+imgTag(r.captain,'ml-photo')+'<span class="ml-cap-info"><span class="ml-cap-name">'+esc(r.captain.name)+'</span><strong class="ml-cap-points">'+rvNum(r.captain_points)+' PTS</strong></span></button>':'—'}
function mlForm(r){return '<div class="ml-form">'+(r.recent||[]).map(x=>'<b title="GW '+x.gw+'">'+rvNum(x.points)+'</b>').join('')+'</div>'}
function mlColumn(r,k){
 const map={record:[r.won,r.drawn,r.lost].map(rvNum).join(' / '),total:rvNum(ML.league.kind==='h2h'?r.h2h_points:r.total),live:rvNum(r.live_net),rank:rvNum(r.live_total)+(r.live_rank==null?'':' · #'+rvNum(r.live_rank)),captain:mlCap(r),play:r.in_play?.count==null?'—':r.in_play.count+'/'+r.in_play.denominator,bench:rvNum(r.bench),transfers:rvNum(r.transfers)+' / '+(r.hits==null?'—':rvDiff(-r.hits)),value:rvMoney(r.value),form:mlForm(r),bank:rvMoney(r.bank),ft:rvNum(r.next_ft)};
 return map[k]??'—'
}
const ML_LABELS={total:'TOTAL',live:'LIVE GW',rank:'LIVE TOTAL / RANK',captain:'CAPTAIN',play:'IN PLAY',bench:'BENCH',transfers:'TRANSFERS / HITS',value:'VALUE',form:'LAST 5 GW',bank:'BANK',ft:'NEXT FT*',record:'W / D / L'};
function mlColClass(k){return 'ml-c-'+k+(k==='live'?' ml-live':'')}
function mlFitTables(){
 const root=$('#minileague');if(!root?.classList.contains('active'))return;
 root.querySelectorAll('.ml-table').forEach(t=>{
   t.classList.remove('ml-reflow');
   const scroller=t.closest('.ml-scroll')||t.parentElement;
   const style=getComputedStyle(scroller);
   const available=scroller.clientWidth-parseFloat(style.paddingLeft||0)-parseFloat(style.paddingRight||0);
   // Keep a real table only when every selected column fits. Otherwise use the
   // existing card layout so rank and names stay inside the page.
   if(!(available>0)||available<1080||t.scrollWidth>available+1||t.getBoundingClientRect().width>available+1)t.classList.add('ml-reflow');
 })
}
function mlStandings(rows){
 const h2h=ML.league.kind==='h2h',cols=ML_COLS.filter(([k])=>ML.columns.includes(k)&&!(h2h&&k==='rank'));if(h2h)cols.splice(1,0,['record','W / D / L']);
 return '<div class="ml-scroll"><table class="ml-table ml-standings"><thead><tr><th class="ml-c-position">RANK</th><th class="ml-c-name">TEAM / MANAGER</th>'+cols.map(([k,n])=>'<th class="'+mlColClass(k)+'" title="'+esc(n)+'">'+(k==='total'&&h2h?'H2H PTS':ML_LABELS[k]||n)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr class="'+(String(r.id)===String(ML.owner)?'ml-own':'')+'">'+mlCell('RANK',rvNum(r.rank)+'<br><small>'+mlChange(r.movement)+'</small>','ml-c-position')+mlCell('TEAM / MANAGER',mlManager(r),'ml-name ml-c-name')+cols.map(([k,n])=>mlCell(k==='total'&&h2h?'H2H PTS':n,mlColumn(r,k),mlColClass(k))).join('')+'</tr>').join('')+'</tbody></table></div>'
}
function mlStats(rows){
 const chips=['bboost','freehit','3xc','wildcard'];
 if(ML.view==='gw'){
  const m=ML.data?.matches,matchHtml=ML.league.kind==='h2h'?'<h3>HEAD-TO-HEAD MATCHES</h3>'+(Array.isArray(m)?m.map(x=>'<div class="ml-match"><b>'+esc(x.home||'—')+'</b><strong>'+rvNum(x.home_points)+' : '+rvNum(x.away_points)+'</strong><b>'+esc(x.away||'—')+'</b></div>').join('')||'<p class="ml-sub">No matches published for this page.</p>':'<p class="ml-sub">Official H2H match feed unavailable.</p>'):'';
  return matchHtml+'<h3>GAMEWEEK '+rvNum(ML.data?.gw)+' · CURRENT PAGE</h3><table class="ml-table"><thead><tr><th>RANK</th><th>TEAM</th><th>LIVE GW</th><th>CAPTAIN</th><th>YET TO PLAY</th><th>BENCH</th><th>CHIP</th></tr></thead><tbody>'+[...rows].sort((a,b)=>(b.live_net??-Infinity)-(a.live_net??-Infinity)).map(r=>'<tr>'+mlCell('RANK',rvNum(r.rank))+mlCell('TEAM',mlManager(r),'ml-name')+mlCell('LIVE GW',rvNum(r.live_net),'ml-live')+mlCell('CAPTAIN',mlCap(r),'ml-c-captain')+mlCell('YET TO PLAY',rvNum(r.yet_to_play))+mlCell('BENCH',rvNum(r.bench))+mlCell('CHIP',esc(rvChipName(r.chip)))+'</tr>').join('')+'</tbody></table>'
 }
 const available=rows.filter(r=>Array.isArray(r.chips)),counts=chips.map(n=>({n,count:available.filter(r=>r.chips.some(x=>x.name===n)).length}));
 return '<h3>CHIP USAGE · CURRENT PAGE</h3><p class="ml-sub">'+available.length+'/'+rows.length+' managers with published history.</p><div class="ml-summary">'+counts.map(x=>'<div class="ml-kpi">'+esc(rvChipName(x.n))+'<b>'+x.count+'/'+available.length+'</b></div>').join('')+'</div><table class="ml-table"><thead><tr><th>RANK</th><th>TEAM</th><th>CHIPS PLAYED</th><th>LAST 5 GW</th><th>VALUE</th></tr></thead><tbody>'+rows.map(r=>'<tr>'+mlCell('RANK',rvNum(r.rank))+mlCell('TEAM',mlManager(r),'ml-name')+mlCell('CHIPS',(r.chips||[]).map(x=>'<button class="ml-chip" onclick="rvChipOpen('+r.id+','+Number(x.gw)+')">'+esc(rvChipName(x.name))+' GW '+rvNum(x.gw)+'</button>').join(' ')||'—')+mlCell('LAST 5 GW',mlForm(r))+mlCell('VALUE',rvMoney(r.value))+'</tr>').join('')+'</tbody></table>'
}
function mlHistory(rows){
 const colors=['#67f4c0','#83caff','#ffcf69','#d3a9ff','#ff94a6','#e5e7eb','#54dbdb','#ffa96d','#a9e078','#8798ff'];
 const series=rows.filter(r=>r.history?.some(h=>h.rank>0)).slice(0,10);
 const all=series.flatMap(r=>r.history.filter(h=>h.rank>0&&h.gw>0));
 if(!all.length)return '<p class="ml-sub">No published overall-rank history for these managers.</p>';
 const maxGW=Math.max(...all.map(x=>x.gw),2),min=Math.min(...all.map(x=>Math.log10(x.rank))),max=Math.max(...all.map(x=>Math.log10(x.rank))),span=Math.max(max-min,.1);
 const X=g=>56+(g-1)/(maxGW-1)*710,Y=r=>20+(Math.log10(r)-min)/span*210;
 const ticks=Array.from({length:5},(_,i)=>({r:Math.round(10**(min+span*i/4)),y:20+210*i/4}));
 const paths=series.map((r,i)=>{let prior=null,parts=[];for(const h of r.history){if(!(h.rank>0)){prior=null;continue}parts.push((prior===h.gw-1?'L':'M')+X(h.gw).toFixed(1)+' '+Y(h.rank).toFixed(1));prior=h.gw}return '<path d="'+parts.join(' ')+'" fill="none" stroke="'+colors[i]+'" stroke-width="2.8" stroke-linejoin="round"/>'}).join('');
 return '<h3>OVERALL RANK HISTORY</h3><p class="ml-sub">Published overall rank, logarithmic scale, best rank at top. Current page only; not historic mini-league rank.</p><svg class="ml-chart" viewBox="0 0 780 260" role="img" aria-label="Overall rank history">'+ticks.map(t=>'<path d="M56 '+t.y+'H766" stroke="var(--line)"/><text x="51" y="'+(t.y+4)+'" fill="var(--muted)" font-size="11" text-anchor="end">'+rvNum(t.r)+'</text>').join('')+paths+Array.from({length:maxGW},(_,i)=>i%Math.max(1,Math.ceil(maxGW/10))===0||i===maxGW-1?'<text x="'+X(i+1)+'" y="250" text-anchor="middle" fill="var(--muted)" font-size="11">GW'+(i+1)+'</text>':'').join('')+'</svg><div class="ml-legend">'+series.map((r,i)=>'<span style="color:'+colors[i]+'">'+esc(r.team||r.manager)+'</span>').join('')+'</div>'
}
function mlDraw(){
 const root=$('#minileague');if(!root?.classList.contains('active'))return;
 const active=document.activeElement,focus=active?.getAttribute('aria-label'),start=active?.selectionStart,end=active?.selectionEnd;
 const d=ML.data,league=ML.league,q=ML.query.toLowerCase(),rows=(d?.rows||[]).filter(r=>(String(r.team||'')+' '+String(r.manager||'')).toLowerCase().includes(q));
 const err=ML.error?'<p role="alert" class="ml-sub">'+esc(ML.error)+'</p>':'';
 let body='';
 if(!ML.owner)body='<p>Set your manager ID in Home first.</p>';
 else if(!league){
  const all=ML.dir?.leagues||[],priv=all.filter(x=>x.type==='x').length,h2h=all.filter(x=>x.kind==='h2h').length;
  body='<div class="ml-tools"><button class="btn" onclick="mlDirectory()" '+(ML.busy?'disabled':'')+'>REFRESH LEAGUES</button></div><h3>'+esc(ML.dir?.team||'YOUR LEAGUES')+'</h3><p class="ml-sub">'+(ML.dir?rvNum(all.length)+' leagues on your official FPL entry · '+rvNum(priv)+' private · '+rvNum(h2h)+' head-to-head · private leagues first':'')+'</p>'+ (ML.dir?mlDirectoryTable():'');
 }
 else{
  const official='https://fantasy.premierleague.com/leagues/'+league.id+'/standings/'+(league.kind==='h2h'?'h':'c');
  body='<h3>'+esc(league.name)+'</h3><div class="ml-summary"><div class="ml-kpi">YOUR OFFICIAL RANK<b>'+rvNum(league.rank)+'</b></div><div class="ml-kpi">MEMBERS<b>'+rvNum(league.size)+'</b></div><div class="ml-kpi">GAMEWEEK<b>'+rvNum(d?.gw)+'</b></div></div><div class="ml-tools">'+[['standings','STANDINGS'],['gw','GW STATS'],['season','SEASON STATS'],['history','HISTORY']].map(([v,n])=>'<button class="btn '+(ML.view===v?'ml-active':'')+'" onclick="mlView(\''+v+'\')">'+n+'</button>').join('')+'<a href="'+official+'" target="_blank" rel="noopener noreferrer">OFFICIAL FPL</a></div>'+
   '<div class="ml-tools"><input aria-label="Search displayed managers" placeholder="SEARCH DISPLAYED MANAGERS" value="'+esc(ML.query)+'" oninput="mlSearch(this.value)"><button class="btn" onclick="ML.showCols=!ML.showCols;mlDraw()">COLUMNS</button><button class="btn" '+(ML.busy?'disabled':'')+' onclick="mlLoad()">REFRESH</button></div>'+
   (ML.showCols?'<div class="ml-columns">'+ML_COLS.map(([k,n])=>'<label><input type="checkbox" '+(ML.columns.includes(k)?'checked':'')+' onchange="mlToggleColumn(\''+k+'\')"> '+n+'</label>').join('')+'</div>':'')+
   '<p class="ml-sub">'+(d?(d.rows.length+' managers on this official page'+(d.has_next?' · more pages follow':''))+' · '+(d.live_available?(d.final?'Final gameweek data':'Provisional live GW points'):'Live feed unavailable; official standings retained')+' · '+(d.live_rank_complete?'Full league live ranks':'Official ranks shown for every manager'+(d.live_detail_cap&&d.rows.length>d.live_detail_cap?'; live squad detail for '+d.live_detail_cap+' including you':'')):'')+'</p>'+
   (d?(ML.view==='standings'?mlStandings(rows):ML.view==='history'?mlHistory(rows):mlStats(rows)):'')+
   '<div class="ml-tools"><button class="btn" '+(ML.busy||!d||ML.page<=1?'disabled':'')+' onclick="mlStep(-1)">PREVIOUS</button><span>PAGE '+ML.page+' · '+rvNum(d?.rows?.length)+' MANAGERS</span><button class="btn" '+(ML.busy||!d?.has_next?'disabled':'')+' onclick="mlStep(1)">NEXT</button><label>PAGE <input aria-label="Jump to league page" type="number" min="1" max="1000000" value="'+ML.page+'" onchange="mlJump(this.value)" style="width:85px"></label>'+(league.rank?'<button class="btn" onclick="mlJump('+Math.ceil(league.rank/50)+')">MY RANK PAGE</button>':'')+'</div>'+
   '<p class="ml-sub">*FT is next-GW opening allowance reconstructed from published history. Official rank and points are shown for every manager on the page. Live squad detail is limited so one slow feed cannot hide the table.</p>';
 }
 root.innerHTML='<div class="ml-panel"><div class="ml-heading"><h2>MINI LEAGUE INTELLIGENCE</h2><button class="btn" onclick="mlBack()">'+(league?'ALL LEAGUES':'RIVAL TRACKER')+'</button></div>'+err+(ML.busy?'<p class="ml-sub" role="status">Loading official FPL data…</p>':'')+body+'</div>';
 mlFitTables();
 if(focus){const el=[...root.querySelectorAll('[aria-label]')].find(x=>x.getAttribute('aria-label')===focus);if(el){el.focus();if(typeof start==='number'&&typeof el.setSelectionRange==='function'&&el.type==='text')el.setSelectionRange(start,end)}}
}
window.addEventListener('resize',mlFitTables);
try{const saved=JSON.parse(localStorage.getItem('vortex_ml_columns')||'null');if(Array.isArray(saved))ML.columns=saved.filter(x=>ML_COLS.some(c=>c[0]===x))}catch(_){}
setInterval(()=>{if(document.visibilityState==='visible'&&$('#minileague')?.classList.contains('active')&&ML.league&&!ML.busy&&Date.now()-ML.updated>55000)mlLoad()},60000);
'''

# Use the existing site glyphs consistently. Official FPL image URLs could not
# be verified; these are local VORTEX marks, not claimed official artwork.
CHIP_DISPLAY_JS = r'''
function vxChipMark(code){
 const glyph={BB:'▥',TC:'3×',FH:'⚡',WC:'↻'},s=document.createElement('span');
 s.className='vx-chip-mark';s.dataset.chip=code;s.setAttribute('aria-hidden','true');s.textContent=glyph[code];return s
}
function vxDecorateChipLabels(root){
 if(!root||root.nodeType!==1||root.closest('.vx-chip-mark,script,style,select,textarea,input,[contenteditable]'))return;
 const names={'bench boost':'BB','benchboost':'BB','triple captain':'TC','free hit':'FH','wildcard':'WC','wild card':'WC'};
 const direct='button,b,strong,span,small,th,td,h2,h3,h4,label,.ml-kpi';
 const nodes=[...(root.matches(direct)?[root]:[]),...root.querySelectorAll(direct)];
 for(const el of nodes){
  if(el.closest('.vx-chip-mark,script,style,select,textarea,input,[contenteditable]')||el.querySelector('.vx-chip-mark'))continue;
  if(el.classList.contains('chipGlyph')){
   const c=({ '▥':'BB','3×':'TC','⚡':'FH','↻':'WC'})[el.textContent.trim()];
   if(c)el.replaceChildren(vxChipMark(c));continue
  }
  // Exact visible labels or chip usage labels; don't rewrite player/team names.
  if(el.closest('.ml-name,.rv-watch-identity,.rv-identity,.vxPlayer,.pCard,.mp-profile'))continue;
  if(el.closest('.homeChip,.plannerChip'))continue;
  if(!el.closest('#chips,#manualplan,#planner,#rivals,#minileague,#modalBody,#rvHistorical,#pitch'))continue;
  const t=[...el.childNodes].find(n=>n.nodeType===3&&n.textContent.trim());
  if(!t)continue;
  const raw=t.textContent.trim(),match=raw.match(/^(bench boost|benchboost|triple captain|free hit|wildcard|wild card)(?=$|\s*[·:–-]|\s+GW\s*\d)/i);
  const short=el.matches('button')&&/\bmpChip\(/.test(el.getAttribute('onclick')||'')&&/^(BB|TC|FH|WC)$/.test(raw)?raw:null;
  const code=short||(match?names[match[1].toLowerCase()]:null);
  if(code)el.insertBefore(vxChipMark(code),t);
 }
}
const vxChipObserver=new MutationObserver(records=>{
 for(const record of records)for(const n of record.addedNodes){
  if(n.nodeType===1)vxDecorateChipLabels(n);
  else if(n.nodeType===3)vxDecorateChipLabels(n.parentElement);
 }
});
vxDecorateChipLabels(document.body);
vxChipObserver.observe(document.body,{childList:true,subtree:true});
'''
