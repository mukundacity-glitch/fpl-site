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
    for x in raw[window*WINDOW:(window+1)*WINDOW]:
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
    if gw:
        live,fx=await vx._live_inputs(gw)
        stamp=vx.CACHE_META.get(f"event/{gw}/live/")
        live_ok=bool(live.get("elements") and fx and stamp and time.time()-stamp<180)
        scores=vx.live_player_scores(live,fx) if live_ok else {}
        tfx=vx.team_fixture_status(fx)
        pmap,tmap=vx.maps(boot)
        sem=asyncio.Semaphore(4)
        async def enrich(row):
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
    ranked=kind=="classic" and page==1 and window==0 and not block.get("has_next") and len(raw)==len(rows) and bool(rows) and all(type(x.get("live_total")) is int for x in rows)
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
            "standings_source_time":vx.CACHE_META.get(key),"final":bool(event.get("finished") and event.get("data_checked"))}


def apply(page):
    anchors={
        '<section id="rivals" class="page"></section>':'<section id="rivals" class="page"></section><section id="minileague" class="page"></section>',
        "if(id==='rivals')rvOpen();":"if(id==='rivals')rvOpen();if(id==='minileague')mlOpen();",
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
    page = page.replace(anchor, '<nav id="vxCommunityStrip" aria-label="VORTEX COMMUNITY"></nav><div class="vx-soc-note" role="note"><p>FPL VORTEX | Independent, data-driven Fantasy Premier League analytics. Official FPL data and independent VORTEX mathematical projections.</p><p>Forecasts are estimates, not guarantees. Not affiliated with or endorsed by the Premier League. Third-party imagery and trademarks belong to their respective rights holders.</p></div>'+anchor, 1)
    # Presentation-only cleanup after all existing page templates are applied.
    notes = {
        "Actual official FPL statistics. AVG = earlier played gameweeks; — = no appearance or missing data.": "",
        " *Current GW may still change.": "",
        "Official FPL gameweek transfer totals.": "",
        "Official FPL injury, doubt and suspension statuses only. News dates are supplied by FPL; older active injuries remain visible. Loans and departed players excluded.": "",
        " · current price and ownership. Click any column to sort.": "",
        "Official FPL price-change predictor · scheduled 00:00 UK daily · estimates are not guarantees. Dashboard refreshes every 30 minutes.": "Price forecasts · estimates",
        "Published overall rank, logarithmic scale, best rank at top. Current page only; not historic mini-league rank.": "Overall rank · log scale · displayed managers",
        "*FT is next-GW opening allowance reconstructed from published history. Data is enriched in batches of 10; unavailable data stays blank.": "*FT = reconstructed next-GW allowance.",
    }
    for old,new in notes.items():
        page=page.replace(old,new)
    return page.replace("</script></body></html>", CHIP_DISPLAY_JS+"\n</script></body></html>",1)


SOCIAL_JS = r"""HOME_CFG.tiktok='https://www.tiktok.com/@fpl_vortex';SOC_ICONS.tiktok='<svg viewBox="0 0 24 24"><path d="M16.6 2c.4 2.8 2 4.5 4.8 4.7v3.5a9 9 0 0 1-4.8-1.5v7.1a6.2 6.2 0 1 1-6.2-6.2c.4 0 .8 0 1.2.1v3.6a2.8 2.8 0 1 0 1.5 2.5V2z"/></svg>';function homeSocial(){const labels={youtube:'YouTube',discord:'Discord',telegram:'Telegram',x:'X',tiktok:'TikTok'};return Object.keys(labels).map(k=>'<a class="socBtn '+k+'" href="'+esc(HOME_CFG[k])+'" target="_blank" rel="noopener noreferrer" aria-label="'+labels[k]+'" title="'+labels[k]+'"><span class="socIc" aria-hidden="true">'+SOC_ICONS[k]+'</span></a>').join('')}
document.getElementById('vxCommunityStrip').innerHTML=homeSocial();"""


CSS=r'''
#rivals .ml-launch{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
#rivals .ml-launch-btn{background:#08a34f;color:white;border:1px solid #8cfac3;border-radius:10px;font-size:clamp(17px,2vw,30px);font-weight:950;padding:8px 18px;cursor:pointer;letter-spacing:.035em}
html[data-theme=light] #rivals .ml-launch-btn{background:#047857;color:#ffffff;border-color:#065f46;filter:none}
#minileague{font-size:16px;min-width:0}
#minileague#minileague .ml-panel{background:var(--vx-surface,var(--panel));border:1px solid var(--vx-border,var(--line));border-radius:16px;padding:clamp(14px,1.8vw,24px);margin:8px 0;min-width:0;box-shadow:0 12px 32px rgba(2,6,23,.22)}
html[data-theme=light] #minileague#minileague .ml-panel{box-shadow:0 8px 24px rgba(15,23,42,.06)}
#minileague#minileague .ml-welcome-row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:14px 18px;margin:0 0 18px;border-radius:12px;border:1px solid color-mix(in srgb,var(--vx-border,var(--line)) 78%,#10b981 22%);background:linear-gradient(135deg,color-mix(in srgb,#10b981 9%,var(--vx-surface-alt,var(--panel2))) 0%,var(--vx-surface-alt,var(--panel2)) 65%);color:var(--vx-text,var(--text));font-size:clamp(16px,1.55vw,21px);font-weight:700;letter-spacing:-.015em;line-height:1.3}
html[data-theme=light] #minileague#minileague .ml-welcome-row{border-color:rgba(4,120,87,.2);background:linear-gradient(135deg,#ecfdf5 0%,#ffffff 62%)}
#minileague#minileague .ml-welcome-row strong{color:#34d399;font-weight:850}
html[data-theme=light] #minileague#minileague .ml-welcome-row strong{color:#047857}
#minileague#minileague .ml-columns-layout{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:clamp(12px,1.6vw,20px);align-items:stretch;min-width:0;width:100%}
#minileague#minileague .ml-col{min-width:0;display:flex;flex-direction:column;gap:clamp(14px,1.5vw,18px);padding:clamp(12px,1.5vw,18px);border-radius:14px;border:1px solid var(--vx-border,var(--line));background:var(--vx-surface-alt,var(--panel2));box-sizing:border-box}
html[data-theme=light] #minileague#minileague .ml-col{background:#f8fafc;border-color:rgba(15,23,42,.1)}
#minileague#minileague .ml-group{display:flex;flex-direction:column;gap:8px;min-width:0}
#minileague#minileague .ml-group .ml-subheading{display:block!important;width:100%!important;box-sizing:border-box!important;margin:2px 0 2px!important;padding:0 0 0 14px!important;font-family:var(--vx-font-sans,inherit)!important;font-size:clamp(12px,1.1vw,14px)!important;font-weight:850!important;letter-spacing:.05em!important;line-height:1.25!important;text-transform:uppercase!important;color:#34d399!important;-webkit-text-fill-color:currentColor!important}
#minileague#minileague .ml-group .ml-subheading[data-ml-group="your"]{color:#34d399!important}
#minileague#minileague .ml-group .ml-subheading[data-ml-group="special"]{color:#f5c451!important}
#minileague#minileague .ml-group .ml-subheading[data-ml-group="general"]{color:#38bdf8!important}
html[data-theme=light] #minileague#minileague .ml-group .ml-subheading[data-ml-group="your"]{color:#047857!important}
html[data-theme=light] #minileague#minileague .ml-group .ml-subheading[data-ml-group="special"]{color:#b45309!important}
html[data-theme=light] #minileague#minileague .ml-group .ml-subheading[data-ml-group="general"]{color:#0369a1!important}
#minileague#minileague .ml-list{display:flex;flex-direction:column;gap:7px;min-width:0}
#minileague#minileague .ml-item{appearance:none;display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;min-width:0;min-height:44px;padding:10px 13px;border-radius:10px;border:1px solid var(--vx-border,var(--line));background:var(--vx-surface,var(--panel));color:var(--vx-text,var(--text));font:inherit;font-size:clamp(12.5px,1.12vw,15px);font-weight:700;line-height:1.28;text-align:left;cursor:pointer;box-sizing:border-box;overflow-wrap:anywhere;box-shadow:0 1px 2px rgba(2,6,23,.14);transition:border-color .15s ease,background-color .15s ease,transform .14s ease,box-shadow .15s ease}
html[data-theme=light] #minileague#minileague .ml-item{background:#ffffff;border-color:rgba(15,23,42,.1);box-shadow:0 1px 3px rgba(15,23,42,.05)}
#minileague#minileague .ml-item:hover{border-color:#34d399;background:color-mix(in srgb,var(--vx-surface,var(--panel)) 88%,#34d399 12%);transform:translateY(-1px);box-shadow:0 4px 12px rgba(2,6,23,.2)}
html[data-theme=light] #minileague#minileague .ml-item:hover{border-color:#059669;background:#f0fdf4;box-shadow:0 4px 12px rgba(5,150,105,.1)}
#minileague#minileague .ml-item.is-selected,#minileague#minileague .ml-item[aria-pressed="true"]{border-color:#34d399;background:color-mix(in srgb,var(--vx-surface,var(--panel)) 82%,#34d399 18%);box-shadow:0 0 0 1px rgba(52,211,153,.35)}
html[data-theme=light] #minileague#minileague .ml-item.is-selected,html[data-theme=light] #minileague#minileague .ml-item[aria-pressed="true"]{border-color:#047857;background:#ecfdf5;box-shadow:0 0 0 1px rgba(4,120,87,.25);color:#064e3b}
#minileague#minileague .ml-item:focus-visible{outline:2px solid var(--vx-accent-gold,#f5c451);outline-offset:2px}
#minileague#minileague .ml-item-label{min-width:0;overflow-wrap:anywhere}
#minileague#minileague .ml-item-arrow{flex:0 0 auto;font-size:15px;font-weight:750;opacity:.65;transition:transform .14s ease,opacity .14s ease,color .14s ease}
#minileague#minileague .ml-item:hover .ml-item-arrow,#minileague#minileague .ml-item.is-selected .ml-item-arrow{opacity:1;color:#34d399;transform:translateX(2px)}
html[data-theme=light] #minileague#minileague .ml-item:hover .ml-item-arrow,html[data-theme=light] #minileague#minileague .ml-item.is-selected .ml-item-arrow{color:#047857}
#minileague#minileague .ml-empty-note{margin:0;padding:10px 12px;border-radius:9px;border:1px dashed var(--vx-border,var(--line));color:var(--vx-text-secondary,var(--muted));font-size:clamp(11px,1vw,13px);line-height:1.4}
#minileague#minileague .ml-connect-row{display:flex;flex-direction:column;gap:7px;min-width:0}
#minileague#minileague .ml-connect-row input{width:100%;min-width:0;box-sizing:border-box;padding:9px 11px;border-radius:9px;border:1px solid var(--vx-border,var(--line));background:var(--vx-surface,var(--panel));color:var(--vx-text,var(--text));font:inherit;font-size:13px}
#minileague#minileague .ml-connect-btn{appearance:none;width:100%;min-height:40px;padding:8px 12px;border-radius:9px;border:1px solid #2cac8a;background:#087d60;color:#fff;font:inherit;font-size:13px;font-weight:800;cursor:pointer}
@media(max-width:650px){
 #minileague#minileague .ml-panel{padding:10px}
 #minileague#minileague .ml-welcome-row{padding:11px 12px;margin-bottom:12px;font-size:14.5px}
 #minileague#minileague .ml-columns-layout{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
 #minileague#minileague .ml-col{padding:9px 8px;gap:11px}
 #minileague#minileague .ml-group{gap:6px}
 #minileague#minileague .ml-group .ml-subheading{padding-left:10px!important;font-size:11px!important}
 #minileague#minileague .ml-list{gap:6px}
 #minileague#minileague .ml-item{min-height:40px;padding:8px 9px;font-size:12px;border-radius:8px}
}
@media(prefers-reduced-motion:reduce){#minileague#minileague .ml-item,#minileague#minileague .ml-item-arrow{transition:none;transform:none}}

/* Shared, logo-only community strip. Existing artwork, links and accessible names. */
#vxCommunityStrip{display:flex;justify-content:center;align-items:center;gap:8px;margin:3px 0 6px;padding:3px 6px;background:var(--panel);border:1px solid var(--line);border-radius:10px;min-width:0}
#vxCommunityStrip .socBtn{padding:0!important;min-height:0!important;border:0;background:none;display:grid;place-items:center;flex:0 0 42px;width:42px;height:42px;border-radius:12px}
#vxCommunityStrip .socIc{width:42px;height:42px;border-radius:11px;box-shadow:none}
#vxCommunityStrip .socIc svg{width:24px;height:24px}
#vxCommunityStrip .socBtn.x .socIc,#vxCommunityStrip .socBtn.tiktok .socIc{background:#111}
#vxCommunityStrip .socBtn:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#pitch .vxHomeMedia{grid-template-columns:minmax(0,1fr)!important}
.shell:has(#minileague.active){width:100%;max-width:1680px!important;min-width:0;box-sizing:border-box}
#minileague,#minileague .ml-panel{min-width:0;max-width:100%;box-sizing:border-box}

/* Shared chip marks based on the existing VORTEX glyph set. */
.vx-chip-mark{display:inline-flex;align-items:center;justify-content:center;vertical-align:middle;width:1.6em;height:1.6em;min-width:1.6em;border-radius:7px;background:#37003c;color:#fff;line-height:1;font-size:1em;font-weight:950;margin-inline-end:.3em;border:1px solid #d9a5e0;box-sizing:border-box}
.vx-chip-mark[data-chip="BB"]{background:#14795e;border-color:#80e8c6}
.vx-chip-mark[data-chip="TC"]{background:#613c86;border-color:#d4b6ff}
.vx-chip-mark[data-chip="FH"]{background:#235ca1;border-color:#9bd1ff}
.vx-chip-mark[data-chip="WC"]{background:#87511d;border-color:#ffc981}
.chipGlyph .vx-chip-mark{margin:0}
html[data-theme=light] .vx-chip-mark{filter:none}
html[data-theme=light] dialog .vx-chip-mark{filter:none}

'''

JS=r'''
const ML={owner:null,dir:null,league:null,data:null,busy:false,seq:0,error:'',selectedKey:'',selectedLeagueName:''};
const ML_RIGHT_ITEMS=[
 ['your_team_vs_overall','Your Team vs Overall'],
 ['top_1000','Top 1,000'],
 ['top_10000','Top 10,000'],
 ['top_100000','Top 100,000'],
 ['top_500000','Top 500,000'],
 ['top_1000000','Top 1,000,000'],
 ['top_3000000','Top 3,000,000'],
 ['all_teams','All Teams']
];
function mlEnter(){showTab('minileague')}
function mlOpen(){
 const own=rvOwn();
 if(String(ML.owner)!==String(own)){ML.seq++;ML.owner=own;ML.dir=null;ML.league=null;ML.data=null;ML.busy=false;ML.error='';ML.selectedKey='';ML.selectedLeagueName=''}
 mlDraw();
 if(own&&!ML.dir&&!ML.busy)mlDirectory();
}
async function mlDirectory(force=false){
 const owner=rvOwn();if(!owner||ML.busy)return;
 const token=++ML.seq;ML.busy=true;ML.error='';mlDraw();
 try{
  const d=await api('/api/mini-leagues/'+owner+(force?'?refresh=1':''),{timeout:30000,retries:1,cache:force?'no-store':'default'});
  if(String(d.id)!==String(owner)||!Array.isArray(d.leagues))throw Error('League directory mismatch');
  if(token===ML.seq){ML.dir=d;if(force&&typeof toast==='function')toast('Mini-leagues refreshed')}
 }catch(e){
  if(token===ML.seq)ML.error=e.message||'League directory unavailable';
 }finally{
  if(token===ML.seq){ML.busy=false;mlDraw()}
 }
}
function mlJoinedLeagues(){
 return (ML.dir?.leagues||[]).filter(x=>x.type==='x'||x.kind==='h2h');
}
function mlSelectItem(btn){
 const category=btn?.dataset?.mlCategory||'',key=btn?.dataset?.mlKey||'',label=btn?.dataset?.mlLabel||'',leagueId=btn?.dataset?.mlLeagueId||'',leagueKind=btn?.dataset?.mlLeagueKind||'';
 const k=category+':'+key;
 ML.selectedKey=k;
 if(category==='league'||category==='special'||category==='general'){
  ML.selectedLeagueName=label;
  if(category==='league')ML.league=(ML.dir?.leagues||[]).find(x=>String(x.id)===String(leagueId)&&x.kind===leagueKind)||null;
 }
 mlDraw();
 try{window.dispatchEvent(new CustomEvent('vx:ml-select',{detail:{category,key,label,leagueId:leagueId||null,leagueKind:leagueKind||null,owner:ML.owner||null}}))}catch(_){}
 if(typeof toast==='function')toast('Selected '+label);
}
function mlConnectManager(){
 const raw=(document.querySelector('#mlMid')?.value||'').trim();
 const mid=Number(raw);
 if(!/^\d+$/.test(raw)||!Number.isSafeInteger(mid)||mid<=0){if(typeof toast==='function')toast('Enter a valid FPL Manager ID');return}
 const id=String(mid);
 if(typeof vxStoreManager==='function')vxStoreManager(id);
 else try{localStorage.setItem('vortex_manager',id)}catch(_){}
 state.managerId=id;
 mlOpen();
 if(typeof syncManager==='function')void syncManager(true,id);
}
function mlItemBtn(category,key,label,leagueId='',leagueKind=''){
 const fullKey=category+':'+key,sel=ML.selectedKey===fullKey;
 return '<button type="button" class="ml-item'+(sel?' is-selected':'')+'" data-ml-category="'+esc(category)+'" data-ml-key="'+esc(key)+'" data-ml-label="'+esc(label)+'" data-ml-league-id="'+esc(leagueId)+'" data-ml-league-kind="'+esc(leagueKind)+'" aria-pressed="'+(sel?'true':'false')+'" onclick="mlSelectItem(this)"><span class="ml-item-label">'+esc(label)+'</span><span class="ml-item-arrow" aria-hidden="true">›</span></button>';
}
function mlDraw(){
 const root=$('#minileague');if(!root?.classList.contains('active'))return;
 const joined=mlJoinedLeagues();
 const welcomeName=ML.selectedLeagueName||joined[0]?.name||ML.dir?.team||'My League';
 let yourLeaguesHtml='';
 if(!ML.owner){
  yourLeaguesHtml='<div class="ml-connect-row"><p class="ml-empty-note">Connect your FPL Manager ID to list your joined leagues.</p><input id="mlMid" class="input" inputmode="numeric" placeholder="FPL Manager ID" aria-label="FPL Manager ID" onkeydown="if(event.key===\'Enter\')mlConnectManager()"><button type="button" class="ml-connect-btn" onclick="mlConnectManager()">Connect ID</button></div>';
 }else if(ML.busy&&!ML.dir){
  yourLeaguesHtml='<p class="ml-empty-note" role="status">Loading your leagues…</p>';
 }else if(ML.error&&!ML.dir){
  yourLeaguesHtml='<div class="ml-connect-row"><p class="ml-empty-note" role="alert">'+esc(ML.error)+'</p><button type="button" class="ml-item" onclick="mlDirectory(true)"><span class="ml-item-label">Retry loading leagues</span><span class="ml-item-arrow" aria-hidden="true">↻</span></button></div>';
 }else if(joined.length){
  yourLeaguesHtml='<div class="ml-list">'+joined.map(x=>mlItemBtn('league',x.kind+'_'+x.id,x.name,x.id,x.kind)).join('')+'</div>';
 }else{
  yourLeaguesHtml='<p class="ml-empty-note">No joined mini-leagues found for this Manager ID.</p>';
 }
 const leftCol='<div class="ml-col ml-col-left">'+
  '<div class="ml-group"><h3 class="ml-subheading" data-ml-group="your">Your Leagues</h3>'+yourLeaguesHtml+'</div>'+
  '<div class="ml-group"><h3 class="ml-subheading" data-ml-group="special">Special Leagues</h3><div class="ml-list">'+mlItemBtn('special','content_creators','Content Creators')+'</div></div>'+
  '<div class="ml-group"><h3 class="ml-subheading" data-ml-group="general">General Leagues</h3><div class="ml-list">'+mlItemBtn('general','overall','Overall')+mlItemBtn('general','usa','USA')+'</div></div>'+
 '</div>';
 const rightCol='<div class="ml-col ml-col-right"><div class="ml-list">'+ML_RIGHT_ITEMS.map(([k,label])=>mlItemBtn('tier',k,label)).join('')+'</div></div>';
 root.innerHTML='<div class="ml-panel"><div class="ml-welcome-row"><span>Welcome <strong>'+esc(welcomeName)+'</strong></span></div><div class="ml-columns-layout">'+leftCol+rightCol+'</div></div>';
}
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
const vxChipQueue=new Set();let vxChipRaf=0;
function vxFlushChips(){
 vxChipRaf=0;
 for(const el of [...vxChipQueue]){
  vxChipQueue.delete(el);
  if(el.isConnected&&!el.closest('#vxShareDialog,#vxShareStage,.vx-chip-mark'))vxDecorateChipLabels(el);
 }
}
const vxChipObserver=new MutationObserver(records=>{
 for(const record of records){
  const tgt=record.target?.nodeType===1?record.target:record.target?.parentElement;
  if(!tgt||tgt.closest('#vxShareDialog,#vxShareStage,.vx-chip-mark,#vxInsightsStatsPanel,#vxForecastPanel,#players,#ownership,#prices,#injuries,#press,#videos,#fixtureinsights,#insights,#settings,#teamMatrix')||!tgt.closest('#chips,#manualplan,#planner,#rivals,#minileague,#modalBody,#rvHistorical,#pitch'))continue;
  for(const n of record.addedNodes){
   if(!n||n.nodeType!==1)continue;
   if(!n.closest('.vx-chip-mark,#vxShareDialog,#vxShareStage,#teamMatrix'))vxChipQueue.add(n);
  }
 }
 if(vxChipQueue.size&&!vxChipRaf)vxChipRaf=requestAnimationFrame(vxFlushChips);
});
vxDecorateChipLabels(document.body);
const vxChipRoot=document.querySelector('main.shell')||document.body;
vxChipObserver.observe(vxChipRoot,{childList:true,subtree:true});
'''
