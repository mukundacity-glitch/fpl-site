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
 const net=valid&&Number.isInteger(d.net)?d.net:finalHistory&&Number.isInteger(history.live_net)?history.live_net:null;
 // Phase 10B supplies the verified threshold. Never color a net score as safety.
 const source=valid?d:finalHistory?history:null;
 const safety=source?.safety_verified===true&&Number.isInteger(source.safety)&&net!==null?source.safety:null;
 const delta=safety===null?null:net-safety;
 const rank=valid&&Number.isInteger(d.rank)&&d.rank>0?d.rank:null;
 const put=(sel,val)=>{const n=box.querySelector(sel);if(n.textContent!==val)n.textContent=val};
 box.dataset.tone=vxTrackTone(delta);
 put('[data-net]',net===null?'—':String(net));
 put('[data-safety]',safety===null?'—':safety+' ('+(delta>0?'+':'')+delta+')');
 const label='GW'+ctx.gw+' net '+(net===null?'not available':net)+', safety '+(safety===null?'not available':safety+', margin '+delta)+(rank===null?'':', published rank '+rank.toLocaleString('en-US'));
 if(box.getAttribute('aria-label')!==label)box.setAttribute('aria-label',label);
 box.title=label;
}
async function vxTrackTick(now=Date.now()){
 const ctx=vxTrackContext();
 if(!ctx||document.visibilityState==='hidden')return;
 if(vxTrack.key!==ctx.key){vxTrack.key=ctx.key;vxTrack.data=null;vxTrack.next=0}
 vxTrackPaint(ctx,now);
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
