"""Public-only rival tracker for the protected VORTEX web preview."""
import asyncio
import re
import time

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
        else:
            if hit != 4 * max(0, n - ft):
                return None
            ft = max(0, ft - n)
        ft = min(5, ft + 1)
    return ft if last_gw < 38 else None


def rank_movement(current, previous):
    a, b = current.get("overall_rank"), previous.get("overall_rank")
    return b - a if type(a) is int and type(b) is int and a > 0 and b > 0 else None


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
            "mult": score.get("mult"), "points": score.get("points"),
            "contribution": score.get("contribution"), "sub": score.get("sub"),
            "code": p.get("code"), "photo": p.get("photo"),
            "has_temporary_code": p.get("has_temporary_code"),
            "photo_urls": vx.player_asset_candidates(p),
            "price_tenths": p.get("now_cost"),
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
           "out": pmap.get(r.get("element_out"), {}).get("web_name") or "Unavailable"} for r in tr[:30]]
    chips = [{"name": r.get("name"), "gw": r.get("event")} for r in hist.get("chips", [])
             if pick_gw and isinstance(r.get("event"), int) and r["event"] <= pick_gw]
    first = entry.get("started_event")
    ft = estimate_ft(hist, first, pick_gw) if pick_gw else None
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
    official = (live or {}).get("official")
    summary = (live or {}).get("summary") or {}
    return {
        "id": mid, "manager": " ".join(str(entry.get(k) or "").strip() for k in ("player_first_name", "player_last_name")).strip(),
        "team": entry.get("name"), "region": entry.get("player_region_name"), "region_short": region,
        "flag": flag if re.fullmatch(r"[A-Z]{3}", flag) else None,
        "gw": gw, "pick_gw": pick_gw, "next_gw": vx.next_planning_gw(boot),
        "players": players, "chip": (picks or {}).get("active_chip"),
        "bank": eh.get("bank"), "value": eh.get("value"), "hits": eh.get("event_transfers_cost"),
        "next_ft": ft, "official_rank": current.get("overall_rank"), "rank_change": rank_movement(current, previous),
        "official_total": current.get("total_points"), "gw_rank": current.get("rank"),
        "live_net": official.get("net_points") if official else summary.get("live_points") if live_stamp else None,
        "live_total": official.get("total_points") if official else summary.get("projected_total") if live_stamp else None,
        "final": bool(official), "transfers": tr, "chips": chips,
        "past": [{"season": r.get("season_name"), "rank": r.get("rank"), "points": r.get("total_points")}
                 for r in hist.get("past", [])],
        "fresh": fresh, "oldest_source": min(stamps) if stamps and all(stamps) else None,
        "live_age": time.time() - live_stamp if live_stamp else None,
    }


def apply(page):
    anchors = {
        "['ownership','Ownership']": "['rivals','Rival Tracker'],['ownership','Ownership']",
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
function rvSelect(id){if(!RV.ids.includes(id))return;RV.selected=id;rvDraw()}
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
 }finally{RV.busy=false;rvDraw()}
}
function rvPlayer(p,other,bench=false){
 const distinct=!other.has(p.id),cap=p.is_captain?'C':p.is_vice?'V':'';
 return '<div class="rv-player '+(distinct?'rv-diff':'')+'">'+(bench?'<div>'+esc(p.type===1?'GK':p.position-12===1?'1st':p.position-12===2?'2nd':'3rd')+'</div>':'')+imgTag(p,'rv-photo')+(cap?'<span class="rv-arm">'+cap+'</span>':'')+'<span class="rv-name">'+esc(p.name)+'</span><span class="rv-score">'+rvNum(p.contribution)+' pts'+(p.sub?' · '+esc(p.sub):'')+'</span></div>'
}
function rvPitch(d,other){
 const p=d?.players||[],otherIds=new Set((other?.players||[]).map(x=>x.id)),name=d?.team||'No team loaded';
 return '<div class="rv-panel"><h3>'+esc(name)+'</h3><div class="rv-sub">GW '+rvNum(d?.pick_gw)+' · '+rvNum(d?.live_net)+' net points · '+esc(d?.chip||'No active chip')+'</div>'+
 (p.length?'<div class="rv-pitch">'+[1,2,3,4].map(t=>'<div class="rv-row">'+p.filter(x=>x.position<=11&&x.type===t).map(x=>rvPlayer(x,otherIds)).join('')+'</div>').join('')+'</div><div class="rv-bench">'+p.filter(x=>x.position>11).sort((a,b)=>a.position-b.position).map(x=>rvPlayer(x,otherIds,true)).join('')+'</div>':'<p class="rv-sub">Published squad unavailable.</p>')+'</div>'
}
function rvCompare(a,b){
 if(!a||!b||!a.pick_gw||a.pick_gw!==b.pick_gw||!a.players.length||!b.players.length)return '<div class="rv-panel rv-sub">Select a rival and load your own manager on Home. Comparison requires squads from the same published gameweek.</div>';
 const am=new Map(a.players.map(x=>[x.id,x])),bm=new Map(b.players.map(x=>[x.id,x]));
 const ids=[...new Set([...am.keys(),...bm.keys()])];
 const rows=ids.map(id=>{const x=am.get(id),y=bm.get(id);const px=x?x.contribution:0,py=y?y.contribution:0;return {p:x||y,x,y,px,py,g:rvGap(px,py)}}).sort((x,y)=>Math.abs(y.g??0)-Math.abs(x.g??0));
 const common=a.players.filter(p=>bm.has(p.id)).length;
 const metric=(n,v)=>'<div class="rv-metric"><span class="rv-sub">'+n+'</span><strong>'+v+'</strong></div>';
 return '<div class="rv-metrics">'+metric('GW net gap',rvDiff(rvGap(a.live_net,b.live_net)))+metric('Season points gap',rvDiff(rvGap(a.live_total,b.live_total)))+metric('Shared squad',common+'/15')+metric('Your differentials',15-common)+'</div><div class="rv-pitches">'+rvPitch(a,b)+rvPitch(b,a)+'</div><div class="rv-panel"><h3>Player differential ledger</h3><p class="rv-sub">Published XI and bench order; points include effective captain and auto-sub multipliers from the existing live scorer. Transfer hits are separate. Blue names mark players absent from the other squad.</p><div class="rv-scroll"><table><thead><tr><th>Player</th><th>My position / pts</th><th>Rival position / pts</th><th>Net swing</th></tr></thead><tbody>'+rows.map(r=>'<tr><td>'+esc(r.p.name)+' · '+esc(r.p.team)+'</td><td>'+(r.x?rvNum(r.x.position)+' / '+rvNum(r.px):'—')+'</td><td>'+(r.y?rvNum(r.y.position)+' / '+rvNum(r.py):'—')+'</td><td class="'+(r.g>0?'rv-positive':r.g<0?'rv-negative':'')+'">'+rvDiff(r.g)+'</td></tr>').join('')+'<tr><td>Transfer deductions</td><td>'+rvNum(a.hits)+'</td><td>'+rvNum(b.hits)+'</td><td>'+rvDiff(rvGap(b.hits,a.hits))+'</td></tr></tbody></table></div></div>'
}
function rvHistory(d){
 if(!d)return '';
 const ts=d.transfers||[],past=d.past||[],chips=d.chips||[];
 return '<div class="rv-panel"><h3>'+esc(d.manager)+' · public history</h3><div class="rv-metrics"><div class="rv-metric">Last public bank<strong>'+rvMoney(d.bank)+'</strong></div><div class="rv-metric">Est. next GW FT<strong>'+rvNum(d.next_ft)+'</strong></div><div class="rv-metric">Last published squad value<strong>'+rvMoney(d.value)+'</strong></div></div><p class="rv-sub">Free transfers are reconstructed using 2026/27 rules, not private balances. Chips: '+esc(chips.map(c=>c.name+' GW'+c.gw).join(' · ')||'None published')+'</p><div class="rv-scroll"><table><thead><tr><th>GW</th><th>Out</th><th>In</th></tr></thead><tbody>'+ts.map(t=>'<tr><td>'+rvNum(t.gw)+'</td><td>'+esc(t.out)+'</td><td>'+esc(t.in)+'</td></tr>').join('')+'</tbody></table></div><h3 style="margin-top:14px">Official season finishes</h3><div class="rv-scroll"><table><thead><tr><th>Season</th><th>Overall rank</th><th>Points</th></tr></thead><tbody>'+past.slice().reverse().map(t=>'<tr><td>'+esc(t.season)+'</td><td>'+rvNum(t.rank)+'</td><td>'+rvNum(t.points)+'</td></tr>').join('')+'</tbody></table></div></div>'
}
async function rvModel(){
 const a=RV.data.get(rvOwn()),b=RV.data.get(RV.selected);
 if(RV.modelBusy||!a||!b||!a.pick_gw||a.pick_gw!==b.pick_gw||a.next_gw<=a.pick_gw)return;
 RV.modelBusy=true;RV.forecast=null;rvDraw();
 try{const f=await api('/api/players?horizon=3&start_gw='+a.next_gw,{timeout:120000,retries:0});if(+f.gw!==+a.next_gw||!Array.isArray(f.players))throw Error('Forecast gameweek mismatch');RV.forecast=f}
 catch(e){toast('VORTEX forecast unavailable: '+e.message)}
 finally{RV.modelBusy=false;rvDraw()}
}
function rvSuggestions(d,f){
 if(!d?.players||d.players.length!==15||d.chip==='freehit'||d.pick_gw+1!==f.gw)return [];
 const pool=new Map(f.players.map(p=>[p.id,p])),owned=new Set(d.players.map(p=>p.id)),teamCounts=new Map();
 d.players.forEach(p=>teamCounts.set(p.team_id,(teamCounts.get(p.team_id)||0)+1));
 const options=[];
 for(const out of d.players){
  const old=pool.get(out.id);if(!old||old.horizon_xpts==null||!Number.isFinite(+old.horizon_xpts)||d.bank==null)continue;
  const sale=out.selling_price_tenths, ceiling=sale??out.price_tenths;
  if(ceiling==null)continue;
  for(const p of f.players){
   if(owned.has(p.id)||p.element_type!==out.type||p.status!=='a'||p.xmins<55||p.price_tenths==null||p.price_tenths>ceiling+d.bank)continue;
   if((teamCounts.get(p.team_id)||0)-(p.team_id===out.team_id?1:0)>=3)continue;
   const gain=+p.horizon_xpts- +old.horizon_xpts;if(Number.isFinite(gain)&&gain>0)options.push({out:old,in:p,gain,conditional:sale==null,requiredSale:Math.max(0,p.price_tenths-d.bank)});
  }
 }
 return options.sort((x,y)=>y.gain-x.gain).slice(0,4);
}
function rvAdvice(a,b){
 if(!a||!b||!a.pick_gw||a.pick_gw!==b.pick_gw)return '';
 const f=RV.forecast,ready=f&&+f.gw===+a.next_gw&&a.next_gw>a.pick_gw;
 let html='<div class="rv-panel"><h3>VORTEX rival intelligence</h3><p class="rv-sub">Read-only hypotheses, not revealed transfers. Evaluate three future GWs with the existing VORTEX xPTS, xMins and FDR model. No paid AI. Conditional options use a market-price ceiling and show the required actual sale value.</p><button class="btn" onclick="rvModel()" '+(RV.modelBusy||a.next_gw<=a.pick_gw?'disabled':'')+'>'+(RV.modelBusy?'Calculating…':'ANALYZE NEXT MOVES')+'</button>';
 if(!ready)return html+'</div>';
 const explain=(d,own)=>{
  const choices=rvSuggestions(d,f),pool=new Map(f.players.map(p=>[p.id,p])),enemy=new Set((own?b:a).players.map(p=>p.id));
  const cap=d.chip==='freehit'?null:d.players.filter(p=>p.position<=11).map(p=>pool.get(p.id)).filter(p=>p&&p.xmins>=55).sort((x,y)=>y.next_xpts-x.next_xpts)[0];
  const options=choices.map(x=>'<div class="rv-advice"><b>'+esc(x.out.name)+' → '+esc(x.in.name)+'</b><br>+'+x.gain.toFixed(2)+' squad xPTS across 3 GWs · '+rvMoney(x.in.price_tenths)+' · '+rvNum(x.in.xmins)+' xMins'+(x.conditional?' · needs actual sale value ≥ '+rvMoney(x.requiredSale):' · affordable on last public values')+(enemy.has(x.in.id)?' · reduces differential':' · differential target')+'</div>').join('');
  return '<h3 style="margin-top:14px">'+(own?'Your options':'Possible rival moves')+'</h3>'+(options||'<p class="rv-sub">No plausible improvement found with the available public data. Free Hit squads require a restored baseline. Conditional options require actual selling prices to be checked.</p>')+(cap?'<p>Captain candidate: <b>'+esc(cap.name)+'</b> · '+(+cap.next_xpts).toFixed(2)+' next-GW xPTS (before multiplier; assumes same XI).</p>':'')
 };
 const gap=rvGap(a.live_total,b.live_total);
 return html+'<p class="rv-sub">GW '+rvNum(f.gw)+' · '+esc(f.model||'VORTEX')+' · estimates from last public squad. Alternatives are independent one-transfer scenarios, not a combined plan. Squad xPTS gain is not guaranteed starting-XI gain.</p>'+explain(b,false)+explain(a,true)+'<p class="rv-sub">'+(gap==null?'Points gap unavailable.':gap<0?'Chasing '+rvNum(-gap)+' points: favor high projected-points differentials over copying every rival pick.':gap>0?'Leading by '+rvNum(gap)+' points: preserve strong shared assets and avoid unnecessary hits.':'Level on points: prioritize projected points and captaincy.')+' Verify actual available transfers and sale prices in FPL before acting. Use the existing Optimization and Chips tabs for legal multi-transfer paths and chip strategy.</p></div>'
}
function rvDraw(){
 const root=$('#rivals');if(!root?.classList.contains('active'))return;
 const input=$('#rvId'),typed=input?.value||'',focused=input===document.activeElement;
 const own=rvOwn(),a=RV.data.get(own),b=RV.data.get(RV.selected);
 const records=[...(own?[own]:[]),...RV.ids].map(id=>({id,d:RV.data.get(id),err:RV.errors.get(id),own:id===own}));
 records.sort((x,y)=>(y.d?.live_total??-1)-(x.d?.live_total??-1));
 root.innerHTML='<div class="rv-panel"><h2>RIVAL TRACKER</h2><div class="rv-sub">Official FPL public data · '+RV.ids.length+'/10 rivals · '+(RV.busy?'Refreshing…':RV.updated?'Last refresh attempt '+new Date(RV.updated).toLocaleTimeString():'Ready')+'</div><div class="rv-controls"><input class="input" id="rvId" aria-label="Rival FPL manager ID" inputmode="numeric" placeholder="Enter FPL manager ID" onkeydown="if(event.key===\'Enter\')rvAdd()"><button class="btn" onclick="rvAdd()">ADD MANAGER</button><button class="btn" onclick="rvRefresh()" '+(RV.busy?'disabled':'')+'>REFRESH</button></div><p class="rv-sub">Your own manager: '+(own?esc(own):'not set — add your ID on Home')+'. IDs saved only in this browser. Private changes appear after the deadline. Live points are provisional until FPL finalizes them.</p><div class="rv-scroll"><table><thead><tr><th>Watchlist #</th><th>Manager / country</th><th>Team</th><th>Live total</th><th>GW net</th><th>Official OR</th><th>OR change</th><th>Est. next FT</th><th>GW / status</th><th>Actions</th></tr></thead><tbody>'+records.map((r,i)=>{
 const d=r.d,flag=d?.flag&&/^[A-Z]{3}$/.test(d.flag)?'<img class="rv-flag" alt="'+esc(d.region||'')+'" src="https://fantasy.premierleague.com/img/flags/'+d.flag+'.svg" onerror="this.hidden=true">':'';
 return '<tr><td>'+(i+1)+'</td><td>'+flag+'<a target="_blank" rel="noopener noreferrer" href="https://fantasy.premierleague.com/entry/'+r.id+'/history">'+esc(d?.manager||'ID '+r.id)+'</a>'+(r.own?' · You':'')+'<br><small>'+esc(d?.region||'')+'</small></td><td>'+esc(d?.team||'—')+'</td><td>'+rvNum(d?.live_total)+'</td><td>'+rvNum(d?.live_net)+'</td><td>'+rvNum(d?.official_rank)+'</td><td>'+rvDiff(d?.rank_change)+'</td><td>'+rvNum(d?.next_ft)+'</td><td>GW '+rvNum(d?.pick_gw)+' · '+(r.err?'Stale/error':d?.fresh?'Fresh':d?'Cached / incomplete':'Pending')+'</td><td>'+(r.own?'Home':'<button class="btn" onclick="rvSelect(\''+r.id+'\')">'+(RV.selected===r.id?'SELECTED':'COMPARE')+'</button> <button class="btn" aria-label="Remove manager '+r.id+'" onclick="rvRemove(\''+r.id+'\')">×</button>')+'</td></tr>'
 }).join('')+'</tbody></table></div>'+records.filter(r=>r.err).map(r=>'<p class="rv-error">'+esc(r.id+': '+r.err)+'</p>').join('')+'<p class="rv-sub">Watchlist ordering is by available season points; it is not an all-time global ranking. Historical finishes are shown below. Official FPL does not publish verified X handles or cross-manager 3–7-year all-time rankings.</p></div>'+rvCompare(a,b)+rvAdvice(a,b)+rvHistory(b);
 const next=$('#rvId');if(next){next.value=typed;if(focused)next.focus()}
}
setInterval(()=>{if(document.visibilityState==='visible'&&$('#rivals')?.classList.contains('active'))rvRefresh()},90000);
'''
