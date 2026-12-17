"""Isolated Home live score tracker. Never synthesizes a global rank or safety."""
import asyncio
import time
import FPL_VORTEX_9_1_0 as vx
import rival_tracker


async def snapshot(mid):
    if not rival_tracker.valid_id(mid):
        raise ValueError("Invalid manager")
    mid = int(mid)
    boot = await vx.bootstrap()
    gw = vx.live_target_gw(boot)
    if not gw:
        raise ValueError("No published gameweek")
    event = next((e for e in boot.get("events", []) if e.get("id") == gw), {})
    entry, hist, lm = await asyncio.gather(vx.manager_entry(mid), vx.manager_history(mid), vx.live_manager(mid, gw))
    if entry.get("id") != mid or lm.get("gw") != gw:
        raise ValueError("Manager or gameweek mismatch")
    rank = rival_tracker.published_rank(entry, hist, gw)
    summary = lm.get("summary") or {}
    official = lm.get("official") or {}
    players = lm.get("players") or []
    final = bool(event.get("finished") and event.get("data_checked"))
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
    net = official.get("net_points") if final else summary.get("live_points")
    if not ready or type(net) is not int:
        net = None
    published = rank.get("official_rank") if fresh else None
    return {"id":mid,"gw":gw,"net":net,"rank":published,"rank_gw":rank.get("rank_gw") if fresh else None,
            "rank_kind":"published", "live":bool(not final and (lm.get("fixtures") or {}).get("live")),
            "started":bool(final or (lm.get("fixtures") or {}).get("live") or (lm.get("fixtures") or {}).get("finished")),
            "final":final,"fresh":fresh and ready,"source_time":min(stamps) if all(stamps) else None,
            "server_time":now}


def _history_row(history, gw):
    return next((r for r in history.get("current", []) if r.get("event") == gw), {})


def _valid_rank(rank):
    return type(rank) is int and rank > 0


def _transfer_count(history, gw):
    """FPL's overall tie-break: fewer transfers, excluding WC and FH."""
    rows = sorted((r for r in history.get("current", []) if type(r.get("event")) is int and r["event"] <= gw), key=lambda r:r["event"])
    if not rows or [r["event"] for r in rows] != list(range(rows[0]["event"], gw+1)):
        return None
    chips = {c.get("event"):c.get("name") for c in history.get("chips", [])}
    if not isinstance(history.get("chips"), list):
        return None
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
            "source":"Official FPL history","reason":"Historical overall standings cutoff unavailable" if movement is not None else "No previous overall rank"}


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
            "reason":None}


async def _overall_at(position):
    page=(position-1)//50+1
    key=f"leagues-classic/314/standings/?page_standings={page}"
    data=await vx.fpl_get(key,60)
    if time.time()-vx.CACHE_META.get(key,0)>120 or data.get("league",{}).get("id")!=314:
        return None
    table=data.get("standings",{})
    rows=table.get("results",[])
    if table.get("page")!=page:
        return None
    return next((r for r in rows if r.get("rank_sort")==position and _valid_rank(r.get("rank")) and r["rank"]<=position and rival_tracker.valid_id(r.get("entry"))),None)


async def completed_safety(mid,gw):
    """Finalized gameweeks only. Never reuse today's league cutoff for an older week."""
    if not rival_tracker.valid_id(mid) or type(gw) is not int or not 1<=gw<=38:
        raise ValueError("Invalid manager or gameweek")
    mid=int(mid)
    boot,history,entry=await asyncio.gather(vx.bootstrap(),vx.manager_history(mid),vx.manager_entry(mid))
    event=next((e for e in boot.get("events",[]) if e.get("id")==gw),{})
    keys=["bootstrap-static/",f"entry/{mid}/history/",f"entry/{mid}/"]
    if entry.get("id")!=mid or not all(0<=time.time()-vx.CACHE_META.get(k,0)<=180 for k in keys):
        raise ValueError("Fresh official history unavailable")
    if not event.get("finished") or not event.get("data_checked"):
        return {"id":mid,"gw":gw,"final":False,"safety_verified":False}
    result=finalized_rank_result(mid,gw,history)
    # Current league is not an archive. A verified final cutoff is possible
    # only while this is the official current GW and both histories match it.
    if vx.live_target_gw(boot)!=gw or result["rank_change"] is None:
        return result
    if entry.get("summary_overall_rank")!=result["rank"] or entry.get("summary_overall_points")!=_history_row(history,gw).get("total_points"):
        return result
    try:
        target=result["previous_rank"]
        pos=target+int(result["rank"]<=target)
        boundary=await _overall_at(pos)
        if boundary and boundary.get("entry")==mid:
            boundary=await _overall_at(target)
        if not boundary or boundary.get("entry")==mid:
            return result
        other_id=int(boundary["entry"])
        other=await vx.manager_history(other_id)
        if time.time()-vx.CACHE_META.get(f"entry/{other_id}/history/",0)>180:
            return result
        return verified_cutoff(result,history,boundary,other)
    except Exception:
        return result


CSS = r"""
#pitch .homeSquad .pitchWrap>.vxLiveTracker{display:grid!important;position:absolute;top:45px;left:5px;z-index:8;width:78px;box-sizing:border-box;border:1px solid #b8c4c9;border-radius:4px;background:#fff;color:#000;text-align:center;font-variant-numeric:tabular-nums;line-height:1.05;pointer-events:none;overflow:hidden}
#pitch .homeSquad .vxLiveTracker .vxTrackNet{display:grid;gap:1px;padding:4px 2px;background:#fff;color:#000}
#pitch .homeSquad .vxLiveTracker .vxTrackNet b{font-size:20px;font-weight:900;color:#000}
#pitch .homeSquad .vxLiveTracker .vxTrackNet small{font-size:9px;font-weight:800;white-space:nowrap;color:#000}
#pitch .homeSquad .vxLiveTracker .vxTrackSafety{border-top:1px solid #b8c4c9;padding:5px 2px;background:#eef1f3;color:#000;font-size:12px;font-weight:850;white-space:nowrap}
#pitch .homeSquad .vxLiveTracker[data-tone=negative] .vxTrackSafety{background:#d00032;color:#fff}
#pitch .homeSquad .vxLiveTracker[data-tone=positive] .vxTrackSafety{background:#42e878;color:#000}
#pitch .homeSquad:not([data-home-view=list]) .pitchWrap.vxTrackerPitch{height:calc(4 * var(--vx-home-card-height) + 112px)!important}
#pitch .homeSquad:not([data-home-view=list]) .pitchWrap.vxTrackerPitch .pitchRows{inset:108px 4px 8px!important}
#pitch .homeSquad[data-home-view=list] .pitchWrap>.vxLiveTracker{position:relative;top:auto;left:auto;margin:0 0 4px 0}
"""

JS = r"""
const vxTrack={data:null,key:'',busy:false,next:0,received:0};
const vxFinalSafety=new Map(),vxFinalPending=new Set(),vxFinalRetry=new Map();
async function vxTrackFinal(ctx){
 if(vxFinalPending.has(ctx.key)||Date.now()<(vxFinalRetry.get(ctx.key)||0))return;
 vxFinalPending.add(ctx.key);
 try{
  const d=await api('/api/home-safety/'+encodeURIComponent(ctx.mid)+'/'+ctx.gw,{timeout:25000,retries:0});
  if(String(d.id)!==ctx.mid||Number(d.gw)!==ctx.gw)throw Error('Safety identity mismatch');
  if(d.final===true){vxFinalSafety.set(ctx.key,d);vxFinalRetry.set(ctx.key,Date.now()+(d.safety_verified===true?3600000:300000))}
  else vxFinalRetry.set(ctx.key,Date.now()+60000)
 }catch(_){vxFinalRetry.set(ctx.key,Date.now()+30000)}
 finally{vxFinalPending.delete(ctx.key);const current=vxTrackContext();if(current)vxTrackPaint(current)}
}
function vxTrackContext(){
 const home=document.querySelector('#pitch.active .homeSquad'),g=vxDashSelected(),current=Number(state.gw);
 if(!home||!state.managerId||!Number.isInteger(g)||g<1||g>Math.min(38,current+1))return null;
 const pitch=g===current?home.querySelector(':scope > .pitchWrap'):home.querySelector('#vxDashOther .pitchWrap');
 const share=pitch?.querySelector(':scope > .vxPitchShare');
 if(!pitch||!share)return null;
 return {pitch,share,key:String(state.managerId)+':'+g,mid:String(state.managerId),gw:g,historical:g<current}
}
function vxTrackTone(margin){return typeof margin==='number'&&Number.isFinite(margin)?margin<0?'negative':'positive':'unknown'}
function vxTrackPaint(ctx,now=Date.now()){
 let box=ctx.pitch.querySelector(':scope > .vxLiveTracker');
 if(!box){
  box=document.createElement('div');box.className='vxLiveTracker';box.setAttribute('role','group');box.innerHTML='<div class="vxTrackNet"><b data-net>—</b><small>GW NET</small></div><div class="vxTrackSafety" data-safety aria-label="Safety score and margin">—</div>';
  ctx.share.after(box);ctx.pitch.classList.add('vxTrackerPitch')
 }
 const d=vxTrack.key===ctx.key?vxTrack.data:null;
 const age=d&&Number.isFinite(d.source_time)&&Number.isFinite(d.server_time)?Math.max(0,Math.floor((now-vxTrack.received)/1000+(d.server_time-d.source_time))):null;
 const valid=d&&String(d.id)===ctx.mid&&Number(d.gw)===ctx.gw&&d.fresh===true&&age!==null&&age<=180&&(d.started===true||d.live===true||d.final===true);
 const history=ctx.historical?vxDashHistory.get(ctx.key):null;
 const finalHistory=history?.final===true&&String(history.id)===ctx.mid&&Number(history.pick_gw)===ctx.gw;
 const finished=vxFinalSafety.get(ctx.key);
 const published=finished?.final===true&&String(finished.id)===ctx.mid&&Number(finished.gw)===ctx.gw?finished:null;
 const net=Number.isInteger(published?.net)?published.net:valid&&Number.isInteger(d.net)?d.net:finalHistory&&Number.isInteger(history.live_net)?history.live_net:null;
 const source=published||(valid?d:finalHistory?history:null);
 const safety=source?.safety_verified===true&&Number.isInteger(source.safety)&&net!==null?source.safety:null;
 const delta=safety===null?null:net-safety;
 const movement=Number.isInteger(published?.rank_change)?published.rank_change:null;
 const rank=Number.isInteger(published?.rank)?published.rank:valid&&Number.isInteger(d.rank)&&d.rank>0?d.rank:null;
 const put=(sel,val)=>{const n=box.querySelector(sel);if(n.textContent!==val)n.textContent=val};
 box.dataset.tone=vxTrackTone(delta===null?movement:delta);
 put('[data-net]',net===null?'—':String(net));
 // If only rank movement is known, show the actual arrow, not a fake point delta.
 put('[data-safety]',safety===null?(movement===null?'—':movement>0?'— ↑':movement<0?'— ↓':'— ↔'):safety+' ('+(delta>0?'+':'')+delta+')');
 const label='GW'+ctx.gw+' net '+(net===null?'not available':net)+', safety '+(safety===null?'not available':safety+', margin '+delta)+(rank===null?'':', published rank '+rank.toLocaleString('en-US'))+(movement===null?'':', rank movement '+(movement>0?'+':'')+movement.toLocaleString('en-US'))+(published?.reason?', '+published.reason:'');
 if(box.getAttribute('aria-label')!==label)box.setAttribute('aria-label',label);
 box.title=label;
}
async function vxTrackTick(now=Date.now()){
 const ctx=vxTrackContext();
 if(!ctx||document.visibilityState==='hidden')return;
 if(vxTrack.key!==ctx.key){vxTrack.key=ctx.key;vxTrack.data=null;vxTrack.next=0}
 vxTrackPaint(ctx,now);
 if(ctx.historical||vxTrack.data?.final===true)vxTrackFinal(ctx);
 if(ctx.historical||vxTrack.busy||now<vxTrack.next)return;
 vxTrack.busy=true;vxTrack.next=now+15000;
 try{
  const d=await api('/api/home-live-tracker/'+encodeURIComponent(ctx.mid),{timeout:12000,retries:0});
  if(vxTrack.key!==ctx.key||String(d.id)!==ctx.mid||d.rank_kind!=='published')return;
  // Next-GW placeholder polls the official current GW, but never shows prior-GW data.
  if(Number(d.gw)!==ctx.gw){vxTrack.data=null;vxTrack.next=Date.now()+60000;return}
  vxTrack.data=d;vxTrack.received=Date.now();vxTrack.next=vxTrack.received+(d.live?15000:60000)
 }catch(_){vxTrack.next=Date.now()+15000}
 finally{vxTrack.busy=false;const current=vxTrackContext();if(current)vxTrackPaint(current)}
}
setInterval(vxTrackTick,1000);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')vxTrackTick()});
"""

def apply(page):
    for anchor, value in (("</style></head>", CSS), ("</script></body></html>", JS)):
        if page.count(anchor)!=1:
            raise RuntimeError("Live tracker integration anchor changed")
        page=page.replace(anchor,value+"\n"+anchor,1)
    return page
