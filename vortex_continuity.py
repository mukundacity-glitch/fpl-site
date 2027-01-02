"""One continuity layer for the persistent app and protected Vercel web app.
Receipt discovery never substitutes for the strict canonical mathematical reader.
"""
from __future__ import annotations

import asyncio
import json
import re
import threading
import time

def _preview_log(event, **fields):
    print("[VORTEX CONTINUITY] " + json.dumps({"event":event, **fields}, separators=(",",":")), flush=True)

_PREVIEW_WORKSPACE_JS = r'''
/* VORTEX preview: official workspace and forecast computation have separate lifecycles. */
(function(){
'use strict';
const pendingText='Official squad ready · player forecasts awaiting a verified MY-FPL-DATA edition.';
const isNumber=v=>typeof v==='number'&&Number.isFinite(v);
let planFlight=null, optFlight=null, syncFlight=null;
function currentPlanningGW(){
  const n=Number(state.catalog?.events?.find(e=>e.is_next)?.id||state.teamMatrix?.gw||state.teamStateGW);
  if(Number.isInteger(n)&&n>=1&&n<=38)return n;
  const g=Number(state.gw);
  return Number.isInteger(g)&&g>=1&&g<38?g+1:null;
}
function rosterReady(){
  return Array.isArray(state.squad)&&state.squad.length===15&&new Set(state.squad.map(p=>+p.id)).size===15;
}
function forecastsReady(){
  const gw=currentPlanningGW(),h=gw?Math.min(10,39-gw):10;
  return rosterReady()&&state.squad.every(p=>p.forecast_coverage==='complete'&&isNumber(p.next_xpts)&&Array.isArray(p.weeks)&&p.weeks.length>=h&&p.weeks.slice(0,h).every((w,i)=>+w.gw===gw+i&&isNumber(w.xpts)&&isNumber(w.xmins)));
}
function officialWorkspace(horizon=11){
  if(!rosterReady())throw Error('Load your official 15-player squad on Home.');
  const gw=currentPlanningGW();
  if(!gw)throw Error('Next gameweek is not yet available.');
  horizon=Math.min(horizon,39-gw);
  const teamList=state.catalog?.teams||[], teams=new Map(teamList.map(t=>[+t.id,t]));
  const matrix=new Map((state.teamMatrix?.teams||[]).map(t=>[+t.id,t.weeks||[]]));
  const owned=new Map(state.squad.map(p=>[+p.id,p]));
  const catalog=Array.isArray(state.catalog?.players)?state.catalog.players:[];
  const srcBy=new Map(catalog.map(p=>[+p.id,p]));
  const all=new Set([...srcBy.keys(),...owned.keys()]);
  const dbBy=new Map();
  const ingestDb=arr=>{if(Array.isArray(arr))for(const x of arr)if(x&&x.forecast_coverage==='complete'&&Array.isArray(x.weeks))dbBy.set(+x.id,x);};
  if(typeof vxStats==='object')ingestDb(vxStats?.rows);
  if(typeof window==='object')ingestDb(window._vxCompactDb);
  ingestDb(state.playerDb);
  function row(id){
    const raw=srcBy.get(id)||{}, dbp=dbBy.get(id)||{}, saved=owned.get(id)||{}, p={...raw,...dbp,...saved};
    const tid=+p.team_id,t=teams.get(tid), short=p.team_short||t?.short_name||raw.team||p.team;
    const hasWeek=(src)=>src?.forecast_coverage==='complete'&&Array.isArray(src.weeks)&&src.weeks.some(w=>+w.gw===gw&&isNumber(w.xpts)&&isNumber(w.xmins));
    const vSrc=hasWeek(saved)?saved:hasWeek(dbp)?dbp:null;
    const weeks=Array.from({length:horizon},(_,i)=>{
      const g=gw+i, f=matrix.get(tid)?.find(w=>+w.gw===g);
      const vw=vSrc?.weeks?.find(w=>+w.gw===g);
      const hasV=!!(vw&&isNumber(vw.xpts)&&isNumber(vw.xmins));
      const fxList=Array.isArray(f?.fixtures)&&f.fixtures.length?f.fixtures:(hasV&&Array.isArray(vw.fixtures)?vw.fixtures:[]);
      return {gw:g,wi:i,xpts:hasV?vw.xpts:null,xmins:hasV?vw.xmins:null,coverage:hasV?'complete':'pending',fixtures:fxList};
    });
    const w0=weeks[0], allV=!!vSrc&&weeks.every(w=>w.coverage==='complete');
    const hx=allV?weeks.reduce((a,b)=>a+b.xpts,0):(isNumber(vSrc?.horizon_xpts)&&weeks.length<=(vSrc.weeks?.length||0)?vSrc.horizon_xpts:null);
    return {...p,id,team_id:tid,team:t?.name||p.team,team_short:short,
      selected_by_percent:p.selected_by_percent??p.ownership??null,
      price_tenths: Number.isInteger(+raw.price_tenths)&&+raw.price_tenths>0?+raw.price_tenths:+p.price_tenths,
      next_xpts:w0?.coverage==='complete'?w0.xpts:null,horizon_xpts:hx,
      xmins:w0?.coverage==='complete'?w0.xmins:null,xmins_confidence:w0?.coverage==='complete'?(vSrc.xmins_confidence||'verified'):'pending',
      forecast_coverage:w0?.coverage==='complete'?'complete':'pending',forecast_at:vSrc?.forecast_at||null,source_ref:vSrc?.source_ref||null,weeks};
  }
  const candidates=[...all].map(row);
  const by=new Map(candidates.map(p=>[+p.id,p]));
  const squad=state.squad.map(p=>by.get(+p.id));
  const L=currentLineup(), ids=a=>(a||[]).map(p=>+((typeof p==='object')?p.id:p));
  const star=ids(L.starters),bench=ids(L.bench);
  if(star.length!==11||bench.length!==4||new Set([...star,...bench]).size!==15||
     ![...star,...bench].every(id=>owned.has(id))||!tpLegalXi(star,squad)||!mpLegal(squad))
    throw Error('The Home lineup is incomplete. Set a legal XI and bench before opening the workspace.');
  const cap=+capId(),vice=+viceId();
  const captain=star.includes(cap)?cap:null, viceCaptain=star.includes(vice)&&vice!==captain?vice:null;
  if(captain==null||viceCaptain==null)throw Error('Choose your captain and vice-captain on Home.');
  let ft=Number(plannerWallet().ft);
  if(!Number.isInteger(ft)||ft<0||ft>5)ft=0;
  const bank=Number(state.bank);
  if(!Number.isInteger(bank)||bank<0)throw Error('The squad bank is missing or invalid. Sync Home.');
  const weeks=Array.from({length:horizon},(_,i)=>({gw:gw+i,wi:i,all_players:squad,
      starters:star.map(id=>by.get(id)),bench:bench.map(id=>by.get(id)),
      captain_id:captain,vice_id:viceCaptain,bank,ft_before:Math.min(5,ft+i),
      ft_after:Math.min(5,ft+i+1),score:null,score_net:null,base_xi:null,
      bench_points:null,autosub_ev:null,hits:0,transfers:[],active_chip:''}));
  return {_workspaceOnly:true,gw,horizon,candidates,paths:[{id:'baseline',label:'Official squad · unscored',style:'baseline',
      objective:'Manual workspace only; no forecast or transfer recommendation.',horizon_score:null,gross_score:null,
      total_transfers:0,hits:0,bank_final:bank,weeks}],
      model:{source:{status:state.catalog?.api_status==='live'?'Official roster · forecasts pending':'Saved official roster · forecasts pending',
        fdr_source:state.teamMatrix?.source||'Official fixtures',advanced_count:0,
        shared_matrix:state.teamMatrix||null}},forecast_pending:true};
}
function shortError(e){
  const m=String(e?.message||e||'');
  if(/roster|ROSTER_CHANGED|captured edition/i.test(m))return 'The current roster is not yet present in the verified forecast edition.';
  if(/502|503|504|timeout|timed out|busy|connection/i.test(m))return 'Forecast service is busy or unavailable. Retry when ready.';
  return 'Verified forecasts are unavailable. Your squad and drafts are unchanged.';
}
function banner(){
  const r=document.getElementById('manualplan');
  if(!r)return;
  r.querySelectorAll('.vx-plan-workspace-status').forEach(n=>n.remove());
}
function installPlan(data){
  const key=mpKey(),same=MP.key===key&&MP.data?.gw===data.gw&&MP.draft;
  const prev={data:MP.data,draft:MP.draft,weeks:MP.weeks,key:MP.key,loadedGw:MP.loadedGw};
  MP.key=key;MP.loadedGw=state.gw;MP.data=data;
  try{
    const d=same?MP.draft:mpRestoreDraft(storageJson(key,null));
    MP.weeks=mpRecalc(d);
    MP.draft=d;
    if(!same){MP.undo=[];MP.redo=[];MP.out=0;MP.subId=0;}
    MP.wi=Math.max(0,Math.min(MP.wi||0,MP.weeks.length-1));
    MP.error='';
  }catch(e){
    if(prev.data&&prev.weeks?.length){Object.assign(MP,prev);throw e;}
    // Never overwrite the saved draft on a failed replay; open a clean view.
    MP.draft=mpEmpty();MP.weeks=mpRecalc(MP.draft);
    MP.error='Saved draft needs review. It has not been overwritten.';
  }
  renderManualPlan();banner();
}
async function verifyPlan(){
  if(planFlight)return planFlight;
  if(!MP.data||MP.key!==mpKey())return false;
  const key=MP.key, gw=MP.data.gw, horizon=MP.data.horizon;
  MP.workspaceChecking=true;MP.workspaceMessage='';banner();
  const token=(async()=>{
    let ok=false;
    try{
      const sales=Object.fromEntries(state.squad.map(p=>[p.id,Math.max(1,Math.round(Number(p.selling_price_tenths??p.price_tenths)||0))]));
      const purchases=Object.fromEntries(state.squad.filter(p=>Number.isInteger(+p.purchase_price_tenths)&&+p.purchase_price_tenths>0).map(p=>[p.id,+p.purchase_price_tenths]));
      const d=await api('/api/planner-paths',{method:'POST',headers:{'content-type':'application/json'},
        body:JSON.stringify({ids:state.squad.map(p=>+p.id),bank:Math.max(0,Math.round(Number(state.bank)||0)),
          free_transfers:Math.max(0,Math.min(5,Math.round(Number(plannerWallet().ft??1)))),horizon,
          baseline_only:true,sale_prices:sales,purchase_prices:purchases,
          unverified_sell_ids:state.squad.filter(p=>p.sale_price_status==='unknown').map(p=>p.id),xmins_overrides:state.overrides}),
        timeout:60000,retries:0});
      if(mpKey()!==key||MP.key!==key||MP.data?.gw!==gw)return false;
      const first=d?.paths?.[0]?.weeks?.[0];
      if(!first||+d.gw!==gw||!Array.isArray(d.candidates)||!Array.isArray(first.all_players)||
         first.all_players.length!==15||first.all_players.map(p=>+p.id).sort((a,b)=>a-b).join(',')!==state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(',')||
         !isNumber(first.score))throw Error('Verified baseline not available');
      const shared=d?.model?.source?.shared_matrix;
      if(shared?.teams?.length&&(!state.teamMatrix?.teams?.length||+state.teamMatrix.gw!==+d.gw))state.teamMatrix=shared;
      MP.workspaceChecking=false;
      installPlan(d);
      ok=true;
      return true;
    }catch(e){
      if(MP.key===key){MP.workspaceMessage=shortError(e);if(!MP.data?._workspaceOnly)MP.error=MP.workspaceMessage;}
      return false;
    }finally{
      if(MP.key===key){
        MP.workspaceChecking=false;
        if(!ok||MP.data?._workspaceOnly)renderManualPlan();
        else banner();
      }
    }
  })();
  planFlight=token;
  try{return await token}finally{if(planFlight===token)planFlight=null;}
}
const origRenderPlan=renderManualPlan;
renderManualPlan=function(){const ret=origRenderPlan.apply(this,arguments);banner();return ret;};
const origLoadPlan=mpLoad;
mpLoad=async function(force=false){
  if(!rosterReady())return origLoadPlan.apply(this,arguments);
  const key=mpKey();
  try{
    if(!MP.data||MP.key!==key||MP.loadedGw!==state.gw){
      if(!state.catalog?.players?.length){
        try{state.catalog=await api('/api/catalog',{timeout:12000,retries:0});}catch(e){}
      }
      if(mpKey()!==key)return;
      installPlan(officialWorkspace());
    }else renderManualPlan();
  }catch(e){MP.error=String(e.message||e);MP.loading=false;renderManualPlan();return;}
  if(!force&&!MP.data?._workspaceOnly)return;
  if(force)clearTransientStatusMemo();
  // Do not make an expensive solve a prerequisite to opening a manual draft.
  if(force||forecastsReady()||eligible(statusMemo))void verifyPlan(force);
  else void publicationStatus(force).then(s=>{if(eligible(s)&&MP.data&&(MP.data._workspaceOnly||force)&&!planFlight)void verifyPlan(force);});
};
mpPlanRefresh=async function(){
  if(MP.workspaceChecking)return;
  if(typeof mpCloseActionMenu==='function')mpCloseActionMenu();
  await mpLoad(true);
  if(MP.data)await verifyPlan(true);
};
function verifiedPlanner(){
  const t=state.teamPlanner, base=t?.data?.paths?.[0]?.weeks?.[0];
  return !!(t&&!t._bbInstantPreview&&!t.data?._workspaceOnly&&!state.tpError&&base&&+t.data.gw===currentPlanningGW()&&
    t.draftKey===tpDraftKey()&&
    isNumber(base.score)&&Array.isArray(base.all_players)&&base.all_players.length===15&&
    base.all_players.map(p=>+p.id).sort((a,b)=>a-b).join(',')===state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(','));
}
window.vxPreviewCheckOptimize=async function(){
  if(optFlight)return optFlight;
  const task=(async()=>{
    state.tpError='';state._optEmptyResolved=false;
    try{await tpLoad(true);}catch(e){state.tpError=shortError(e);}
  })();
  optFlight=task;renderPlanner();
  try{await task;}finally{if(optFlight===task)optFlight=null;renderPlanner();}
};
window.vxPreviewSyncOfficial=async function(){
  if(syncFlight)return syncFlight;
  const mid=String(state.managerId||'');
  if(!mid){showTab('pitch');return;}
  const task=syncManager(true,mid);
  syncFlight=task;renderPlanner();
  try{await task;}finally{if(syncFlight===task)syncFlight=null;renderPlanner();}
};
window.vxPreviewRenderOptimize=function(root,host){
  if(!root?.classList.contains('active')||!rosterReady()||verifiedPlanner())return false;
  // The existing planner becomes available only after its verified baseline.
  // Never expose a heuristic replacement for canonical forecasts.
  if(!optFlight&&!recoveryFlight&&!syncFlight&&!state.tpRun&&!state.tpWorkspaceLoading&&!managerSyncPending){
    setTimeout(()=>{if(document.querySelector('#planner.active')&&!verifiedPlanner())void recoveryTick();},0);
  }
  const gw=currentPlanningGW()||Number(state.gw)||1,L=currentLineup(),star=(L.starters||[]),bench=(L.bench||[]);
  const ftRaw=Number(plannerWallet().ft),ft=Number.isInteger(ftRaw)&&ftRaw>=0&&ftRaw<=5?ftRaw:1,bank=Number(state.bank);
  let ws=null,wk=null;
  try{ws=officialWorkspace(6);wk=ws?.paths?.[0]?.weeks?.[0]||null;}catch(_e){}
  if(!wk){
    const cId=typeof capId==='function'?capId():state.captainId,vId=typeof viceId==='function'?viceId():state.viceId;
    wk={gw,wi:0,all_players:state.squad||[],starters:star,bench,captain_id:cId,vice_id:vId,bank,ft_before:ft,ft_after:Math.min(5,ft+1)};
  }
  const pitchView=state.tpOpt?.pitchView==='list'?'list':'pitch';
  const gwCount=Math.max(1,Math.min(6,39-gw));
  const gwStrip=Array.from({length:gwCount},(_,i)=>'<button type="button" role="tab" aria-selected="'+(i===0)+'" class="tp-gw-pill '+(i===0?'active':'')+'" disabled><span class="tp-gw-lbl">GW '+(gw+i)+'</span><span class="tp-gw-xpts">—</span></button>').join('');
  const leftTop='<div class="tp-left-topbox"><div class="tp-gw-topbar is-bb-no-chips"><div class="tp-gw-navwrap">'
    +'<button type="button" class="tp-gw-arrow" disabled aria-label="Previous Gameweek">‹</button>'
    +'<div class="tp-gw-strip" role="tablist" aria-label="Gameweek Preview">'+gwStrip+'</div>'
    +'<button type="button" class="tp-gw-arrow" disabled aria-label="Next Gameweek">›</button>'
    +'</div></div><div class="tp-metrics-bar"><div class="tp-kpis">'
    +'<div class="tp-kpi"><span>GW PTS</span><b>—</b></div><div class="tp-kpi-div" aria-hidden="true"></div>'
    +'<div class="tp-kpi"><span>TOTAL</span><b>—</b></div><div class="tp-kpi-div" aria-hidden="true"></div>'
    +'<div class="tp-kpi"><span>ITB</span><b>'+(Number.isFinite(bank)?money(bank):'—')+'</b></div><div class="tp-kpi-div" aria-hidden="true"></div>'
    +'<div class="tp-kpi"><span>FT</span><b>'+ft+'</b></div>'
    +'</div><div class="tp-left-tools"><div class="tp-seg tp-view-seg">'
    +'<button type="button" class="'+(pitchView==='pitch'?'active':'')+'" onclick="state.tpOpt=state.tpOpt||{};state.tpOpt.pitchView=\'pitch\';renderPlanner()">PITCH</button>'
    +'<button type="button" class="'+(pitchView==='list'?'active':'')+'" onclick="state.tpOpt=state.tpOpt||{};state.tpOpt.pitchView=\'list\';renderPlanner()">LIST</button>'
    +'</div></div></div></div>';
  const fallbackTable=(label,players)=>'<section class="card"><h3>'+label+'</h3><table style="width:100%;border-spacing:0"><thead><tr><th style="text-align:left">Player</th><th>Price</th><th>xPts</th></tr></thead><tbody>'+players.map(p=>{
    const price=Number(p.price_tenths);return '<tr><td style="padding:5px 0"><b>'+esc(p.name)+'</b><small style="display:block">'+esc(p.team_short||p.team||'')+' · '+esc(p.position||'')+(+p.id===+capId()?' · C':+p.id===+viceId()?' · VC':'')+'</small></td><td style="text-align:center">'+(Number.isFinite(price)?money(price):'—')+'</td><td style="text-align:center">—</td></tr>';
  }).join('')+'</tbody></table></section>';
  const leftBody=(pitchView==='list'&&typeof tpListView==='function')?tpListView(wk):
    (typeof tpPitch==='function')?tpPitch(wk):(fallbackTable('Starting XI',star)+fallbackTable('Bench',bench));
  const tab=state.tpTab||'planner',busy=!!(optFlight||recoveryFlight||state.tpWorkspaceLoading||state.tpRun);
  const tabs=[['planner','PLANNER'],['projections','PROJECTIONS'],['solver','SOLVER'],['edit','EDIT']];
  const right=tab==='edit'?'Your official squad, bank and saved free transfers are shared with Home. Sync again or edit the lineup on Home.':
    tab==='solver'?'The solver requires a verified canonical forecast for the active gameweek before optimizing multi-GW transfer paths.':
    tab==='projections'?'Player xPts and expected minutes appear automatically as soon as the verified forecast matches your squad.':
    'Your 15-player squad is ready on the pitch. Loading canonical 10-GW projections and transfer advisor.';
  const prov=state.source==='manager'&&state.managerId?('synced #'+state.managerId):'starter draft';
  host.innerHTML='<div class="tpShell tp90 tp-pro-shell"><div class="tp-pro-grid"><section class="tp-left-pane">'+leftTop+'<div class="tp-pitch-stage">'+leftBody+'</div></section><section class="tp-right-pane"><div class="tp-right-topbar"><nav class="tp-main-tabs" role="tablist" aria-label="Optimize panels">'+tabs.map(([k,l])=>'<button type="button" role="tab" aria-selected="'+(tab===k)+'" class="'+(tab===k?'active':'')+'" onclick="state.tpTab=\''+k+'\';renderPlanner()">'+l+'</button>').join('')+'</nav></div><div class="tp-right-decision-bar"><div class="tp-rdb-items"><span class="tp-rdb-item"><span>GW</span><b>'+esc(gw||'—')+'</b></span><span class="tp-rdb-item"><span>FT</span><b>'+ft+'</b></span><span class="tp-rdb-item"><span>Bank</span><b>'+(Number.isFinite(bank)?money(bank):'—')+'</b></span></div><span class="tp-rdb-prov">'+esc(prov)+'</span></div><div class="tp-right-body"><div class="tp-card"><h3>'+(busy?'Loading 10-GW Forecasts…':'Optimize Workspace Ready')+'</h3><p>'+esc(right)+'</p><p role="status">'+esc(busy?'Verifying canonical forecasts for GW'+gw+'…':state.tpError?shortError(state.tpError):pendingText)+'</p><div class="row"><button type="button" class="btn primary" onclick="vxPreviewCheckOptimize()" '+(busy?'disabled':'')+'>'+(busy?'Loading…':'Check forecasts')+'</button><button type="button" class="btn" onclick="vxPreviewSyncOfficial()" '+(syncFlight?'disabled':'')+'>Sync official squad</button><button type="button" class="btn" onclick="showTab(\'manualplan\')">Open Plan</button><button type="button" class="btn" onclick="showTab(\'pitch\')">Edit on Home</button></div></div></div></section></div></div>';
  return true;
};
/* Official fixtures are independent from forecast publication. Never label an
   unverified fixture feed as a blank or derive forecast numbers from it. */
const officialWeeks=new Map(),fixtureBackoff=new Map();
let fixtureFlight=null, statusFlight=null, statusMemo=null,statusAt=0,enrichFlight=null,recoveryFlight=null;
const oldFxTeam=mpFxTeam,oldMarketWeek=mpMarketWeek,oldFxEnsure=mpFxEnsure,oldCardForecasts=mpCardForecasts;
function officialWeekFor(id,g){
  const rec=officialWeeks.get(+g);
  if(!rec||Date.now()-rec.loadedAt>900000||!rec.teamIds.has(+id))return null;
  return {gw:+g,fixtures:rec.byTeam.get(+id)||[],source:'Official FPL'};
}
mpFxTeam=function(id,gws){
  const base=oldFxTeam.apply(this,arguments);
  if(!MP.data?._workspaceOnly)return base;
  return {weeks:gws.map(g=>officialWeekFor(id,g))};
};
mpMarketWeek=function(p,g){
  if(!MP.data?._workspaceOnly)return oldMarketWeek.apply(this,arguments);
  const canonical=state.teamMatrix?.teams?.length?oldMarketWeek.apply(this,arguments):null;
  if(canonical?.fixtures?.some(f=>f&&f.fdr!=null))return canonical;
  return officialWeekFor(p.team_id,g);
};
mpCardForecasts=function(p,w){
  const result=oldCardForecasts.apply(this,arguments);
  if(!MP.data?._workspaceOnly)return result;
  return result.replace(/title="GW(\d+) · Blank"/g,(match,g)=>officialWeekFor(p.team_id,+g)?match:'title="GW'+g+' · Fixtures pending"');
};
function redrawOfficialFixtures(){
  if(!document.querySelector('#manualplan.active')||!MP.data?._workspaceOnly)return;
  mpRefreshPitchForecasts();mpDrawMarket();
}
function parseOfficialWeek(d,g){
  if(d?.source!=='Official FPL'||d.gameweek!==g||d.stale!==false||
     !Array.isArray(d.fixtures)||!Array.isArray(d.teams))throw Error('Invalid official fixture feed');
  const catalog=state.catalog?.teams;
  if(!Array.isArray(catalog)||catalog.length!==20)throw Error('Official team catalogue pending');
  const positive=n=>Number.isInteger(n)&&n>0;
  const teamIds=new Set(catalog.map(t=>t.id)),teams=new Map(),byTeam=new Map(),seen=new Set();
  if(teamIds.size!==20||!catalog.every(t=>positive(t.id)))throw Error('Invalid official team catalogue');
  for(const t of d.teams){
    if(!positive(t.id)||!teamIds.has(t.id)||teams.has(t.id)||typeof t.short_name!=='string'||!t.short_name.trim())throw Error('Invalid fixture team');
    teams.set(t.id,t.short_name);
  }
  function add(id,opp,home,f){
    const opp_short=teams.get(opp);
    if(!opp_short)throw Error('Missing opponent identity');
    if(!byTeam.has(id))byTeam.set(id,[]);
    byTeam.get(id).push({id:f.id,opp_id:opp,opp_short,home,kickoff_time:f.kickoff_time,fdr:null,xg:null,cs_pct:null});
  }
  for(const f of d.fixtures){
    if(f.event!==g||!positive(f.id)||seen.has(f.id)||!teams.has(f.team_h)||!teams.has(f.team_a)||f.team_h===f.team_a)throw Error('Invalid fixture identity');
    seen.add(f.id);add(f.team_h,f.team_a,true,f);add(f.team_a,f.team_h,false,f);
  }
  return {teamIds,byTeam,loadedAt:Date.now()};
}
async function loadOfficialWeeks(){
  if(fixtureFlight)return fixtureFlight;
  if(!document.querySelector('#manualplan.active')||!MP.data?._workspaceOnly)return;
  const start=Number(MP.weeks[MP.wi]?.gw||MP.data.gw),now=Date.now();
  if(!Number.isInteger(start)||start<1||start>38)return;
  const wanted=Array.from({length:Math.min(5,39-start)},(_,i)=>start+i).filter(g=>now-(officialWeeks.get(g)?.loadedAt||0)>300000&&now>=(fixtureBackoff.get(g)||0));
  if(!wanted.length)return;
  const task=(async()=>{
    await Promise.all(wanted.map(async g=>{
      if(!document.querySelector('#manualplan.active')||!MP.data?._workspaceOnly)return;
      try{
        const d=await api('/api/home-fixtures?gw='+g,{timeout:12000,retries:0});
        officialWeeks.set(g,parseOfficialWeek(d,g));fixtureBackoff.delete(g);
        if(g===wanted[0])redrawOfficialFixtures();
      }catch(e){fixtureBackoff.set(g,Date.now()+60000);}
    }));
  })();
  fixtureFlight=task;
  try{await task}finally{
    if(fixtureFlight===task)fixtureFlight=null;
    redrawOfficialFixtures();
    if(MP.data?._workspaceOnly&&document.querySelector('#manualplan.active')&&Number(MP.weeks[MP.wi]?.gw||MP.data.gw)!==start)void loadOfficialWeeks();
  }
}
mpFxEnsure=async function(){
  if(MP.data?._workspaceOnly){
    if(state.teamMatrix?.teams?.length&&+state.teamMatrix.gw===+(MP.data.gw||0)){redrawOfficialFixtures();return;}
    return loadOfficialWeeks();
  }
  return oldFxEnsure.apply(this,arguments);
};
function showProviderHistoryNotice(status){
  const gw=status?.history_pending_gameweek;
  const notice=document.getElementById('vx-provider-history-notice');
  if((status?.status!=='eligible'&&!(status?.code==='STALE_EDITION'&&status?.stale_usable===true))||!Number.isInteger(gw)||gw<1||gw!==status.gameweek-1){
    notice?.remove();return;
  }
  const shell=document.querySelector('main.shell');
  if(!shell)return;
  const node=notice||document.createElement('p');
  node.id='vx-provider-history-notice';
  node.className='vx-provider-history-notice';
  node.setAttribute('role','status');
  node.textContent='Forecasts updated · GW'+gw+' provider statistics pending. Model uses verified history through GW'+(gw-1)+'.';
  if(!notice)shell.prepend(node);
}
const memoTtl=s=>!s||s.code==='CHECK_IN_PROGRESS'?0:(s.code==='SOURCE_UNAVAILABLE'||s.code==='OFFICIAL_STALE')?10000:120000;
function clearTransientStatusMemo(){if(statusMemo&&!eligible(statusMemo)){statusMemo=null;statusAt=0;}}
async function publicationStatus(force=false){
  if(force)clearTransientStatusMemo();
  if(statusFlight)return statusFlight;
  if(statusMemo&&Date.now()-statusAt<memoTtl(statusMemo)){showProviderHistoryNotice(statusMemo);return statusMemo;}
  const task=(async()=>{
    try{
      const d=await api('/api/preview-forecast-status',{timeout:15000,retries:0});
      if(d&&['pending','eligible'].includes(d.status)&&typeof d.code==='string')return d;
    }catch(e){}
    return {status:'pending',code:'SOURCE_UNAVAILABLE'};
  })();
  statusFlight=task;
  try{
    const res=await task;
    if(res?.code!=='CHECK_IN_PROGRESS'){statusMemo=res;statusAt=Date.now();}
    showProviderHistoryNotice(res);
    return res;
  }finally{if(statusFlight===task)statusFlight=null;}
}
function eligible(s){
  return (s?.status==='eligible'||(s?.code==='STALE_EDITION'&&s?.stale_usable===true))&&s.gameweek===currentPlanningGW()&&
    s.official_players===s.published_players&&Number.isInteger(s.official_players)&&s.official_players>0&&
    typeof s.edition==='string'&&/^[0-9a-f]{64}$/.test(s.edition);
}
function publicationMessage(s){
  if(s?.code==='ROSTER_CHANGED')return 'Forecast publication is updating its official player roster ('+s.published_players+'/'+s.official_players+'). Automatic retry is enabled.';
  if(s?.code==='GAMEWEEK_CHANGED'||s?.code==='STALE_EDITION')return 'Awaiting the current gameweek forecast publication. Automatic retry is enabled.';
  return 'Forecast source not ready. Your squad and manual plan remain available; automatic retry is enabled.';
}
let warmTimer=null;
function scheduleBackgroundPlanWarm(){
  if(warmTimer||!rosterReady()||!forecastsReady()||planFlight||optFlight||managerSyncPending)return;
  if(MP.data&&!MP.data._workspaceOnly&&MP.key===mpKey()&&MP.loadedGw===state.gw)return;
  warmTimer=setTimeout(async()=>{
    warmTimer=null;
    if(document.visibilityState==='hidden'||!rosterReady()||!forecastsReady()||planFlight||optFlight||managerSyncPending)return;
    const key=mpKey();
    if(MP.data&&!MP.data._workspaceOnly&&MP.key===key&&MP.loadedGw===state.gw)return;
    if(!state.catalog?.players?.length)return;
    const s=await publicationStatus();
    if(!eligible(s)||planFlight||optFlight)return;
    if(!MP.data||MP.key!==key||MP.loadedGw!==state.gw){
      try{installPlan(officialWorkspace());}catch(e){return;}
    }
    if(MP.data?._workspaceOnly&&MP.key===key)void verifyPlan();
  },400);
}
const actualEnrich=enrichOfficialRoster,actualVerifyPlan=verifyPlan,actualOptimize=window.vxPreviewCheckOptimize;
enrichOfficialRoster=async function(mid,ticket){
  const status=await publicationStatus();
  if(!eligible(status)||ticket!==managerSyncSeq||String(state.managerId)!==String(mid)||state.source!=='manager'||!rosterReady())return;
  if(enrichFlight)return enrichFlight;
  const task=actualEnrich(mid,ticket);enrichFlight=task;
  try{return await task;}finally{
    if(enrichFlight===task)enrichFlight=null;
    if(MP.data?._workspaceOnly&&MP.key===mpKey()&&forecastsReady()){
      try{installPlan(officialWorkspace());}catch(e){}
    }
    if(document.querySelector('#manualplan.active')&&MP.data?._workspaceOnly&&!planFlight)void verifyPlan();
    else scheduleBackgroundPlanWarm();
  }
};
verifyPlan=async function(force=false){
  if(!MP.data||MP.key!==mpKey())return false;
  const key=MP.key,gw=MP.data.gw,status=await publicationStatus(Boolean(force));
  if(MP.key!==key||MP.data?.gw!==gw||mpKey()!==key)return false;
  if(!eligible(status)){MP.workspaceMessage=publicationMessage(status);banner();return false;}
  return actualVerifyPlan.apply(this,arguments);
};
window.vxPreviewCheckOptimize=async function(){
  const mid=String(state.managerId||''),gw=currentPlanningGW(),status=await publicationStatus();
  if(mid!==String(state.managerId||'')||gw!==currentPlanningGW())return;
  if(!eligible(status)){
    state.tpError=publicationMessage(status);renderPlanner();return;
  }
  return actualOptimize.apply(this,arguments);
};
// Only a visible workspace retries a compatible edition, and all retries are
// bounded. The existing backend remains responsible for strict verification.
const attempts=new Map();
async function recoveryTick(){
  if(recoveryFlight||document.visibilityState==='hidden'||!rosterReady()||managerSyncPending||
     syncFlight||planFlight||optFlight||enrichFlight||state.tpRun||state.tpWorkspaceLoading||MP.workspaceChecking)return;
  const scope=document.querySelector('#manualplan.active')&&MP.data?._workspaceOnly?'plan':
    document.querySelector('#planner.active')&&!verifiedPlanner()?'optimize':
    document.querySelector('#pitch.active')&&state.source==='manager'&&!forecastsReady()?'home':null;
  if(!scope){
    if(forecastsReady()&&(!MP.data||MP.data._workspaceOnly))scheduleBackgroundPlanWarm();
    return;
  }
  if(scope==='plan')void loadOfficialWeeks();
  const mid=String(state.managerId||''),gw=currentPlanningGW(),ids=state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(',');
  const task=(async()=>{
    const status=await publicationStatus();
    if(!eligible(status)||mid!==String(state.managerId||'')||gw!==currentPlanningGW()||
      ids!==state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(','))return;
    const active=scope==='plan'?'#manualplan.active':scope==='optimize'?'#planner.active':'#pitch.active';
    if(!document.querySelector(active))return;
    const key=[scope,mid,gw,ids,status.edition].join('|'),prev=attempts.get(key);
    if(prev&&Date.now()<prev.next)return;
    const failures=(prev?.failures||0)+1;
    attempts.set(key,{failures,next:Date.now()+Math.min(900000,120000*Math.pow(2,failures-1))});
    if(attempts.size>48)attempts.delete(attempts.keys().next().value);
    if(scope==='plan')await verifyPlan();
    else if(scope==='optimize')await window.vxPreviewCheckOptimize();
    else await enrichOfficialRoster(mid,managerSyncSeq);
  })();
  recoveryFlight=task;
  try{await task;}catch(e){}finally{
    if(recoveryFlight===task){
      recoveryFlight=null;
      if(document.querySelector('#planner.active')&&rosterReady()&&!verifiedPlanner()&&!optFlight&&!state.tpRun&&!state.tpWorkspaceLoading&&!managerSyncPending){
        const curKey=[scope,String(state.managerId||''),currentPlanningGW(),state.squad.map(p=>+p.id).sort((a,b)=>a-b).join(','),statusMemo?.edition||''].join('|');
        if(!attempts.has(curKey))setTimeout(()=>{if(document.querySelector('#planner.active')&&rosterReady()&&!verifiedPlanner())void recoveryTick();},50);
      }
    }
  }
}
setTimeout(()=>void recoveryTick(),1500);
setInterval(()=>void recoveryTick(),120000);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')void recoveryTick();});
document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('[data-tab],[data-vx-tab]'))setTimeout(()=>void recoveryTick(),250);},true);

window.vxPreviewOfficialWorkspace=officialWorkspace;
window.vxPreviewForecastsReady=forecastsReady;
})();
'''

def apply_shell(page: str) -> str:
    """Add the same workspace, readability and lightweight sync to either host."""
    if "</head>" in page and "/premium-readability.css" not in page:
        page = page.replace("</head>", '<link rel="stylesheet" href="/premium-readability.css?v=4"></head>', 1)
    sync_anchor = "let rosterOnly=state.squad.length!==15;"
    if page.count(sync_anchor) == 1:
        page = page.replace(sync_anchor, "let rosterOnly=true;", 1)
    if "</body>" in page and "VORTEX preview: official workspace" not in page:
        page = page.replace("</body>", "<script>" + _PREVIEW_WORKSPACE_JS + "</script></body>", 1)
    return page

# Lightweight discovery is not forecast validation. The receipt never authorizes
# recommendations; it merely tells the UI when to try the existing strict reader.
_PREVIEW_RECEIPT_LOCK = threading.Lock()
_PREVIEW_RECEIPT_CACHE = {"until": 0.0, "result": None}


def _preview_receipt_hint(receipt, boot, *, now):
    """Return a bounded readiness hint, never player predictions."""
    from datetime import datetime, timezone, timedelta
    import re
    if not isinstance(receipt, dict) or not isinstance(boot, dict):
        raise ValueError("Invalid receipt or bootstrap")
    rows = boot.get("elements")
    events = boot.get("events")
    if not isinstance(rows, list) or not rows or not isinstance(events, list):
        raise ValueError("Invalid official bootstrap")
    ids = [p.get("id") for p in rows]
    if any(type(n) is not int or n <= 0 for n in ids) or len(set(ids)) != len(ids):
        raise ValueError("Invalid official player identities")
    def instant(value):
        if not isinstance(value, str):
            raise ValueError("Invalid publication timestamp")
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("Missing time zone")
        return parsed.astimezone(timezone.utc)
    upcoming = [(instant(e["deadline_time"]), e["id"]) for e in events
                if e.get("deadline_time") and instant(e["deadline_time"]) > now]
    if not upcoming:
        return {"status": "pending", "code": "NO_NEXT_GAMEWEEK"}
    deadline, gw = min(upcoming)
    if type(gw) is not int or not 1 <= gw <= 38:
        raise ValueError("Invalid official gameweek")
    # The FPL season starts in the second half of the calendar year.
    season_start = deadline.year if deadline.month >= 7 else deadline.year - 1
    season = f"{season_start}-{(season_start + 1) % 100:02d}"
    count = (receipt.get("rows") or {}).get("player_horizon")
    digest = receipt.get("forecast_sha256")
    captured = instant(receipt.get("calculated_at"))
    if (receipt.get("schema_version") != 1 or receipt.get("through_gameweek") != 38
            or type(count) is not int or count <= 0
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or type(receipt.get("start_gameweek")) is not int):
        raise ValueError("Invalid publication receipt")
    result = {"status": "pending", "code": "ROSTER_CHANGED", "gameweek": gw,
              "published_players": count, "official_players": len(ids),
              "edition": digest, "calculated_at": captured.isoformat()}
    if receipt.get("season") != season or receipt.get("start_gameweek") != gw or instant(receipt.get("target_deadline")) != deadline:
        result["code"] = "GAMEWEEK_CHANGED"
    elif count != len(ids):
        pass  # Known mismatch: never download/parse the large edition just to rediscover it.
    elif not timedelta(minutes=-5) <= now - captured <= timedelta(hours=8) or captured >= deadline:
        result["code"] = "STALE_EDITION"
        result["stale_usable"] = bool(captured < deadline and captured <= now + timedelta(minutes=5))
    else:
        result.update(status="eligible", code="RECEIPT_MATCH")
    from vortex_math_bridge import provider_history_pending
    pending = provider_history_pending(receipt)
    if pending is not None and (result["status"] == "eligible" or result.get("stale_usable")):
        result["history_pending_gameweek"] = pending["gameweek"]
    return result


def _preview_fetch_receipt():
    from urllib.request import Request, urlopen
    from urllib.parse import urlsplit
    import vortex_math_bridge as vmb
    url = "https://raw.githubusercontent.com/" + vmb.REPOSITORY + "/main/" + vmb.FORECAST_RECEIPT
    request = Request(url, headers={"User-Agent": "Vortex-preview-readiness", "Cache-Control": "no-cache"})
    with urlopen(request, timeout=6) as response:
        final = urlsplit(response.geturl())
        if final.scheme != "https" or final.netloc != "raw.githubusercontent.com":
            raise ValueError("Unexpected forecast receipt redirect")
        raw = response.read(vmb.MAX_RECEIPT_BYTES + 1)
    return vmb._json(raw, vmb.MAX_RECEIPT_BYTES)


def _preview_forecast_status():
    from datetime import datetime, timezone
    now_m = time.monotonic()
    cached = _PREVIEW_RECEIPT_CACHE["result"]
    if cached is not None and now_m < _PREVIEW_RECEIPT_CACHE["until"]:
        return cached
    if not _PREVIEW_RECEIPT_LOCK.acquire(timeout=6.0):
        return {"status": "pending", "code": "CHECK_IN_PROGRESS"}
    try:
        cached = _PREVIEW_RECEIPT_CACHE["result"]
        if cached is not None and time.monotonic() < _PREVIEW_RECEIPT_CACHE["until"]:
            return cached
        try:
            import FPL_VORTEX_9_1_0 as vortex
            boot = asyncio.run(vortex.bootstrap())
            stamp = vortex.CACHE_META.get("bootstrap-static/", 0)
            if not stamp or time.time() - stamp > 1800:
                result = {"status": "pending", "code": "OFFICIAL_STALE"}
            else:
                result = _preview_receipt_hint(_preview_fetch_receipt(), boot, now=datetime.now(timezone.utc))
        except Exception as exc:
            # Do not expose network exception strings, headers, or credentials.
            _preview_log("receipt_check_unavailable", error=type(exc).__name__)
            result = {"status": "pending", "code": "SOURCE_UNAVAILABLE"}
        ttl = 30 if result["code"] in {"SOURCE_UNAVAILABLE", "OFFICIAL_STALE"} else 120
        _PREVIEW_RECEIPT_CACHE.update(until=time.monotonic() + ttl, result=result)
        _preview_log("receipt_check", **{k: result[k] for k in ("status", "code", "gameweek", "published_players", "official_players") if k in result})
        return result
    finally:
        _PREVIEW_RECEIPT_LOCK.release()


def _handle_preview_forecast_status(environ, start_response):
    payload = json.dumps(_preview_forecast_status(), separators=(",", ":")).encode("utf-8")
    start_response("200 OK", [("Content-Type", "application/json; charset=utf-8"),
                              ("Cache-Control", "no-store"),
                              ("X-Content-Type-Options", "nosniff"),
                              ("Content-Length", str(len(payload)))])
    return [b"" if environ.get("REQUEST_METHOD") == "HEAD" else payload]

def _preview_lazy_asset(path, raw):
    """Keep the official workspace available without hidden forecast jobs."""
    edits = {
        "/enhancements.js": [
            (b"    scheduleBackgroundPrefetch();",
             b"    /* Preview: load analytics only when their views are opened. */"),
        ],
        "/optimize_tab.js": [
            (b"  async function optEnsureSquadAndStart() {",
             b"  async function optEnsureSquadAndStart() {\n    if (!document.querySelector('#planner.active')) return;"),
            (b"    const host = ensureWorkspaceHost(root);",
             b"    const host = ensureWorkspaceHost(root);\n    if (typeof window.vxPreviewRenderOptimize === 'function' && window.vxPreviewRenderOptimize(root, host)) return;"),
        ],
        "/fix-bb-optimize.js": [
            (b"  window.vxBbEnsureInstantPlanner = function () {",
             b"  window.vxBbEnsureInstantPlanner = function () {\n    if (typeof window.vxPreviewForecastsReady === 'function') return false;"),
        ],
    }
    for before, after in edits.get(path, ()):
        if raw.count(before) != 1:
            _preview_log("asset_guard_unmatched", route=path)
            continue
        raw = raw.replace(before, after, 1)
        _preview_log("asset_guard_applied", route=path)
    return raw
