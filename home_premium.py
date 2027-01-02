"""Home-only premium responsive pitch; presentation, not forecast math."""
import json

from vortex_math_bridge import SOURCE_NAME


CHIP_IMAGE_NAMES = ("WC", "BB", "TC", "FH")


def home_chip_images():
    """Stable same-origin URLs for lightweight web chip artwork."""
    return {code: "/assets/chips/" + code + "-144.png" for code in CHIP_IMAGE_NAMES}

RENDER_PAIRS = [
  [
    "let idBar=`<div class=\"idBar\"><input id=\"pitchManager\" class=\"input\" inputmode=\"numeric\" autocomplete=\"off\" value=\"${esc(state.managerId)}\" placeholder=\"Enter your FPL Manager ID\" onkeydown=\"if(event.key==='Enter')syncManagerFromPitch()\"><button class=\"btn primary\" onclick=\"syncManagerFromPitch()\">${state.managerId?'SYNC ID':'CONNECT'}</button></div>`;",
    "let idBar=`<div class=\"vxHomeManager${vxHomeManagerSaved()?' is-saved':''}\"><input id=\"pitchManager\" class=\"input\" inputmode=\"numeric\" enterkeyhint=\"go\" autocomplete=\"off\" aria-label=\"FPL Manager ID\" title=\"Enter your FPL Manager ID and press Enter to load your team\" value=\"${esc(state.managerId)}\" placeholder=\"Manager ID\" onchange=\"vxHomeSaveManager(this,false)\" onkeydown=\"if(event.key==='Enter'){event.preventDefault();vxHomeSubmitManager()}\"><button type=\"button\" class=\"vxManagerEnterBtn\" aria-label=\"Load team for Manager ID\" title=\"Load team (Enter)\" onmousedown=\"event.preventDefault()\" onclick=\"vxHomeSubmitManager()\"><svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.35\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><polyline points=\"9 10 4 15 9 20\"/><path d=\"M20 4v7a4 4 0 0 1-4 4H4\"/></svg></button></div>`;"
  ],
  [
    "let head=`${topSummary()}${idBar}${homePlanBanner()}${chipBar()}`;",
    "let head=`<aside class=\"vxStudioLeft\"><div class=\"vxHomeTop\"><div class=\"vxHomeHeadline\"><small>MY TEAM</small><div class=\"vxDashNav\"><button type=\"button\" data-vx-gw-step=\"-1\" aria-label=\"Previous gameweek\" onclick=\"vxDashStep(-1)\">‹</button><h2 id=\"vxDashGw\">GW ${esc(state.gw)}</h2><button type=\"button\" data-vx-gw-step=\"1\" aria-label=\"Next gameweek\" onclick=\"vxDashStep(1)\">›</button></div></div><div class=\"vxHomeActions\"></div><div class=\"vxHomeMetrics\">${topSummary()}${vxHomeChipBar(vxDashSelected())}</div></div>${homePlanBanner()}<section class=\"card vxSpotlightCard\" id=\"vxHomeSpotlight\" aria-label=\"Player spotlight\"></section></aside>`;"
  ],
  [
    "<h2>MY PITCH</h2><div class=\"tools\"><button class=\"iconBtn loadBtn\" id=\"loadBtn\" onclick=\"loadAndRefresh()\">↻ LOAD</button><button class=\"iconBtn manualBtn\" onclick=\"openManualLineup()\">✎ MANUAL</button><button class=\"iconBtn swapBtn\" onclick=\"showTab('players')\">⇄ INSIGHTS</button>${hasUndo?'<button class=\"iconBtn\" onclick=\"undoLastTransfer()\">↺ UNDO</button>':''}${state.managerId?'<button class=\"iconBtn\" onclick=\"resetToOfficialSquad()\">⟲ RESET TO OFFICIAL</button>':''}</div></div>",
    "<div class=\"vxHomeIdentity\"><h2>Starting XI</h2>${idBar}${vxHomeToolbar()}</div><div class=\"tools vxHomeResetTools\">${vxHomeLineupTools(hasUndo)}${state.managerId?'<button type=\"button\" class=\"iconBtn vxHomeReset\" onclick=\"resetToOfficialSquad()\">Reset</button>':''}</div></div>"
  ],
  [
    "${head}<div class=\"homeHero\"><section class=\"homeSquad\">${pitchHead}<div class=\"emptyPitch\"><div class=\"emptyBall\">⚽</div><h3>GW${state.gw} team not loaded</h3><p>For GW1 / pre-deadline, public FPL cannot expose your private picks. Add the XI + bench manually.</p><button class=\"btn primary\" onclick=\"openManualLineup()\">ADD MANUAL XI + BENCH</button></div></section>",
    "<div class=\"homeHero vxStudioShell\" data-mobile-stage=\"${vxStudioMobileTab}\">${head}<section class=\"homeSquad\" data-home-view=\"pitch\">${pitchHead}${vxDowntimePitchMarkup()}</section>"
  ],
  [
    "${head}<div class=\"homeHero\"><section class=\"homeSquad\">${pitchHead}${pitch}<div class=\"benchBox\"><div class=\"benchRow\">${bench}</div></div>",
    "<div class=\"homeHero vxStudioShell\" data-mobile-stage=\"${vxStudioMobileTab}\">${head}<section class=\"homeSquad\" data-home-view=\"${vxHomeMode}\">${pitchHead}${pitch}<div class=\"benchBox\"><h3 class=\"vxHomeBench\">Substitutes</h3><div class=\"benchRow\">${bench}</div></div>"
  ],
  [
    "${homeExtras()}`;setTimeout(()=>{vxFitMatrix();homeAfter()},0);return",
    "`;setTimeout(()=>{vxFitMatrix();homeAfter()},0);return"
  ],
  [
    "<details class=\"manualDetails\"><summary>Manual GW${state.gw} XI / bench / captain</summary><button class=\"btn primary\" onclick=\"openManualLineup()\">EDIT 11 STARTERS + 4 BENCH</button></details>",
    ""
  ],
  [
    "${homeExtras()}`;saveSnapshot();",
    "${homeExtras()}`;saveSnapshot();"
  ]
]
CARD_PAIRS = [
  [
    "let fix=state.liveStarted&&li?`${li.mins}m · BPS ${li.bps}`:`${playerFixture(p)} · ${p.xmins}m`;",
    "let fix=state.liveStarted&&li?esc(`${li.mins}m · BPS ${li.bps}`):sharedFixtureChip(p,p.weeks?.[0]?.gw,'vxHomeFixture');"
  ],
  [
    "${badgeTag(p)}${vxStatusIcon(p,'is-card')}${imgTag(p,'photo')}<div class=\"nm\">${vxName(p,true)}</div><div class=\"fix\">${esc(fix)}</div><div class=\"stat ${li&&state.liveStarted?'liveStat':''}\">${esc(stat)}</div>",
    "<div class=\"vxHomePortrait\">${badgeTag(p)}${vxStatusIcon(p,'is-card')}${imgTag(p,'photo')}<span class=\"stat ${li&&state.liveStarted?'liveStat':''}\" title=\"${esc(stat)}\">${esc(li&&state.liveStarted?String(li.pts+(li.pbonus||0)):(p.next_xpts==null?'—':Number(p.next_xpts).toFixed(1)))}</span></div><div class=\"nm\">${vxName(p)}</div><div class=\"fix\" title=\"${esc(state.liveStarted&&li?'Live match':'Projected minutes: '+p.xmins)}\">${fix}</div>"
  ]
]
JS = r"""
let vxHomeMode='pitch';
try{const _u=new URL(location.href);if(_u.searchParams.has('_vxr')){_u.searchParams.delete('_vxr');history.replaceState(null,'',_u.pathname+_u.search+_u.hash)}}catch(_){}

// Count down to official fantasy deadlines, independent of fixture kickoffs.
let vxDeadlineEvents=[],vxDeadlineFetched=0,vxDeadlineBusy=false;
function vxDeadlineNext(events,now=Date.now()){
 return events.map(e=>({id:Number(e.id),at:Date.parse(e.deadline_time)})).filter(e=>Number.isInteger(e.id)&&e.id>=1&&e.id<=38&&Number.isFinite(e.at)&&e.at>now).sort((a,b)=>a.at-b.at)[0]||null
}
function vxDeadlineTick(now=Date.now()){
 const root=document.getElementById('vxDeadline'),label=document.getElementById('vxDeadlineTitle'),clock=document.getElementById('vxDeadlineClock');
 const next=now-vxDeadlineFetched<1800000?vxDeadlineNext(vxDeadlineEvents,now):null;
 if(root&&label&&clock){
  if(!next){label.textContent='FPL DEADLINE';clock.textContent=vxDeadlineFetched?'UNAVAILABLE':'—';root.removeAttribute('title')}
  else{const s=Math.max(0,Math.ceil((next.at-now)/1000)),fmt=n=>String(n).padStart(2,'0');label.textContent='GW '+next.id+' DEADLINE';clock.textContent=fmt(Math.floor(s/3600))+':'+fmt(Math.floor(s/60)%60)+':'+fmt(s%60);root.title='Official fantasy deadline: '+new Date(next.at).toLocaleString();root.dataset.gw=String(next.id)}
 }
 if(typeof vxRenderStudioDeadline==='function')vxRenderStudioDeadline(now);
}
async function vxDeadlineRefresh(){
 if(vxDeadlineBusy)return;vxDeadlineBusy=true;
 try{const d=await api('/api/fantasy-deadlines',{timeout:15000,retries:0});if(d.source!=='Official FPL'||!Array.isArray(d.events)||!Number.isFinite(+d.fetched_at))throw Error('Deadline unavailable');vxDeadlineEvents=d.events;vxDeadlineFetched=Number(d.fetched_at)*1000}
 catch(_){}finally{vxDeadlineBusy=false;vxDeadlineTick()}
}
setInterval(()=>vxDeadlineTick(),1000);
setInterval(()=>vxDeadlineRefresh(),120000);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'){vxDeadlineTick();vxDeadlineRefresh()}});
setTimeout(vxDeadlineRefresh,0);

let vxManualSaving=false,vxManualCommitting=false;
function vxManualClose(){if(vxManualSaving)return;closeModal();document.querySelector('#pitch .pitchHead .manualBtn')?.focus({preventScroll:true})}
async function vxManualSave(){
 if(vxManualSaving)return;
 vxManualSaving=true;
 const buttons=[...document.querySelectorAll('#modal .vxManualTools button,#modal button[onclick="vxManualSave()"],#modal button[onclick="closeModal()"]')];
 buttons.forEach(b=>b.disabled=true);
 try{await saveManualLineup()}finally{vxManualSaving=false;vxManualCommitting=false;buttons.forEach(b=>b.disabled=false);if(!document.querySelector('#modal.show'))document.querySelector('#pitch .pitchHead .manualBtn')?.focus({preventScroll:true})}
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&document.querySelector('#modal.show .vxManualHead')){e.preventDefault();vxManualClose()}});


// The existing manager sync owns persistence and automatic retries. Only a
// deliberate, valid input change can replace the saved manager ID.
function vxReadManager(){
 let id;
 try{id=localStorage.getItem('vortex_manager')}catch(_){}
 if(/^[1-9]\d*$/.test(id||''))return id;
 try{id=sessionStorage.getItem('vortex_manager')}catch(_){}
 if(/^[1-9]\d*$/.test(id||''))return id;
 return document.cookie.match(/(?:^|;\s*)vortex_manager=([1-9]\d*)(?:;|$)/)?.[1]||'';
}
function vxStoreManager(id){
 const s=String(id||'').trim();
 if(!/^[1-9]\d*$/.test(s))return;
 try{localStorage.setItem('vortex_manager',s)}catch(_){}
 try{sessionStorage.setItem('vortex_manager',s)}catch(_){}
 try{document.cookie='vortex_manager='+s+'; Path=/; Max-Age=31536000; '+(location.protocol==='https:'?'SameSite=None; Secure':'SameSite=Lax')}catch(_){}
}
function vxHomeManagerSaved(id=state.managerId){
 return !!id&&vxReadManager()===String(id)
}
let vxSyncFlight=null;
window._vxAwaitSync=async function(ms=4000){if(vxSyncFlight?.promise){await Promise.race([vxSyncFlight.promise.catch(()=>false),new Promise(r=>setTimeout(r,ms))]);}};
const vxTabSyncAttempted=new Map();
function vxInputManagerId(){
 for(const sel of ['#pitchManager','#manager','#lvMid','#mlMid','#mpMid']){
  const v=document.querySelector(sel)?.value?.trim()||'';
  if(/^[1-9]\d*$/.test(v))return v;
 }
 return '';
}
function vxActiveManagerId(){
 const raw=state.managerId||vxReadManager()||vxInputManagerId()||'';
 const s=String(raw).trim();
 return /^[1-9]\d*$/.test(s)?s:'';
}
function vxEnsureTabSynced(tab){
 const mid=vxActiveManagerId();
 if(!mid)return false;
 if(!state.managerId){state.managerId=mid;vxStoreManager(mid);}
 if(state.squad.length===15&&String(state.entry?.id||'')===mid)return false;
 if(managerSyncPending||vxTabSyncAttempted.get(tab)!==mid){
  vxTabSyncAttempted.set(tab,mid);
  void syncManager(true,mid);
  return true;
 }
 return false;
}
function vxRefreshActiveTabAfterSync(){
 const mid=vxActiveManagerId();
 if(mid&&!state.managerId){state.managerId=mid;vxStoreManager(mid);}
 for(const sel of ['#pitchManager','#manager','#lvMid','#mlMid','#mpMid']){
  const el=document.querySelector(sel);
  if(el&&mid&&el!==document.activeElement)el.value=mid;
 }
 if(typeof MP!=='undefined'&&state.squad.length===15&&!MP.data&&!MP.loading&&typeof mpLoad==='function'){
  if(!document.querySelector('#manualplan.active'))void mpLoad();
 }
 if(document.querySelector('#manualplan.active')&&typeof mpOpen==='function'&&!MP.syncing&&!MP.loading)mpOpen();
 if(document.querySelector('#planner.active')){
  if(state.tp90Entered&&!state.teamPlanner&&!state.tpRun&&state.squad.length===15&&typeof tp90Start==='function')tp90Start(false);
  else if(typeof renderPlanner==='function')renderPlanner();
 }
 if(document.querySelector('#rivals.active')&&typeof rvOpen==='function')rvOpen();
 else if(typeof window.rvBackgroundPopulate==='function')void window.rvBackgroundPopulate(false);
 if(document.querySelector('#minileague.active')&&typeof mlOpen==='function')mlOpen();
 if(document.querySelector('#chips.active')&&typeof renderChips==='function')renderChips();
 if(document.querySelector('#players.active')&&typeof renderPlayers==='function')renderPlayers();
 if(document.querySelector('#ownership.active')&&typeof renderOwnership==='function')renderOwnership();
 if(document.querySelector('#prices.active')&&typeof renderPrices==='function')renderPrices();
 if(document.querySelector('#injuries.active')&&typeof renderInjuries==='function')renderInjuries();
 if(document.querySelector('#solver.active')&&typeof renderSolver==='function')renderSolver();
 if(document.querySelector('#settings.active')&&typeof renderSettings==='function')renderSettings();
 if(document.querySelector('#fixtureinsights.active')&&typeof vxInsightsFdr==='function')vxInsightsFdr();
}
let vxHomeManagerSubmitAt=0;
function vxHomeSaveManager(input,forceLoad=false){
 if(!input)return false;
 if(!forceLoad&&Date.now()-vxHomeManagerSubmitAt<450)return false;
 const raw=input.value.trim(),mid=Number(raw);
 if(!/^\d+$/.test(raw)||!Number.isSafeInteger(mid)||mid<=0){input.value=String(state.managerId||'');toast('Enter a valid Manager ID');return false}
 const id=String(mid);input.value=id;
 const sameId=id===String(state.managerId||'');
 if(!forceLoad&&sameId&&(managerSyncPending||(state.squad.length===15&&String(state.entry?.id||'')===id&&vxHomeManagerSaved(id)))){
  try{if(typeof window.rvSyncForManager==='function')window.rvSyncForManager(id,false)}catch(_){}
  return true;
 }
 vxStoreManager(id);
 if(!sameId){
  vxTabSyncAttempted.clear();
  if(typeof MP!=='undefined'){MP.data=null;MP.weeks=[];MP.key='';MP.syncAttemptedFor='';MP.syncError='';}
  if(typeof ML!=='undefined'){ML.owner=null;ML.dir=null;ML.league=null;ML.data=null;}
 }
 try{if(typeof window.rvSyncForManager==='function')window.rvSyncForManager(id,forceLoad||!sameId)}catch(_){}
 void syncManager(false,id);
 return true;
}
function vxHomeSubmitManager(){
 const input=document.getElementById('pitchManager');
 if(!input)return;
 vxHomeManagerSubmitAt=Date.now();
 const ok=vxHomeSaveManager(input,true);
 if(ok&&document.activeElement===input)input.blur();
}
function vxHomeMountManager(account,squad,view,other,focused){
 if(!account)return;
 let target=squad.querySelector(':scope > .pitchHead .vxHomeIdentity');
 if(other){
  let heading=view.querySelector('.sectionHead');
  if(!heading){heading=document.createElement('div');heading.className='sectionHead pitchHead';heading.innerHTML='<h2>Starting XI</h2>';view.prepend(heading)}
  target=heading.querySelector('.vxHomeIdentity');
  if(!target){const title=heading.querySelector('h2');if(!title)return;target=document.createElement('div');target.className='vxHomeIdentity';title.before(target);target.append(title)}
 }
 if(target&&account.parentElement!==target){target.append(account);if(focused){const input=account.querySelector('input');input.focus({preventScroll:true})}}
 const modes=squad.querySelector('.vxHomeModes');
 if(target&&modes&&modes.parentElement!==target){target.append(modes)}
 const refBtn=squad.querySelector('.vxHomeRefreshBtn');
 if(target&&modes&&refBtn&&modes.nextElementSibling!==refBtn){modes.after(refBtn)}
}
// Current squad controls stay in the Starting XI heading; future previews
// retain separate Optimize/Reset actions so current picks are not edited.
function vxHomeLineupTools(hasUndo){
 const tool=(cls,id,action,icon,label,description)=>'<button type="button" class="iconBtn vxHomeLineupTool '+cls+'"'+(id?' id="'+id+'"':'')+' onclick="'+action+'" aria-label="'+esc(description)+'" title="'+esc(description)+'"><span aria-hidden="true" class="vxHomeToolIcon">'+icon+'</span><span class="vxHomeToolLabel">'+label+'</span></button>';
 return tool('manualBtn','','openManualLineup()','✎','Edit XI','Manual GW'+state.gw+' XI / bench / captain — edit 11 starters and 4 bench')+tool('swapBtn','','showTab(&quot;players&quot;)','⇄','INSIGHTS','INSIGHTS')+(hasUndo?tool('vxHomeUndo','','undoLastTransfer()','↺','Undo','Undo last transfer'):'')
}

let vxHardRefreshing=false;
function vxHomeRefreshButton(){
 return '<button type="button" class="iconBtn vxHomeRefreshBtn" onclick="vxHomeHardRefresh(this)" aria-label="Refresh" title="Refresh"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg><span class="vxHomeRefreshLabel">Refresh</span></button>'
}
async function vxHomeHardRefresh(btn){
 if(vxHardRefreshing)return;
 vxHardRefreshing=true;
 const b=btn||document.querySelector('#pitch .vxHomeRefreshBtn');
 if(b){b.classList.add('is-refreshing');b.setAttribute('aria-busy','true');b.disabled=true}
 try{if(typeof window.rvAbortBackground==='function')window.rvAbortBackground(true)}catch(_){}
 try{
  if(typeof localStorage!=='undefined'){
   const drop=[];
   for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k&&(k==='vortex_v8_catalog'||k.startsWith('vortex_cache_')||k.startsWith('vx_cache_')))drop.push(k)}
   drop.forEach(k=>{try{localStorage.removeItem(k)}catch(_){}});
  }
 }catch(_){}
 try{if(typeof sessionStorage!=='undefined')sessionStorage.removeItem('vortex_v8_catalog')}catch(_){}
 const clearCaches=(async()=>{
  try{if('caches' in window){const ks=await caches.keys();await Promise.all(ks.map(k=>caches.delete(k).catch(()=>false)))}}catch(_){}
  try{if('serviceWorker' in navigator){const regs=await navigator.serviceWorker.getRegistrations();await Promise.all(regs.map(r=>r.update().catch(()=>{})))}}catch(_){}
 })();
 const bustServer=(async()=>{
  const ctrl='AbortController' in window?new AbortController():null;
  const t=ctrl?setTimeout(()=>{try{ctrl.abort()}catch(_){}},3200):0;
  try{await fetch('/api/refresh?refresh=1&t='+Date.now(),{method:'GET',cache:'no-store',credentials:'same-origin',signal:ctrl?ctrl.signal:undefined})}
  catch(_){}finally{if(t)clearTimeout(t)}
 })();
 await Promise.allSettled([clearCaches,bustServer]);
 try{const u=new URL(location.href);u.searchParams.set('_vxr',String(Date.now()));location.replace(u.toString())}
 catch(_){location.reload()}
}
window.vxHomeHardRefresh=vxHomeHardRefresh;

function vxHomeToolbar(){
 const disabled=state.squad.length?'':' disabled';
 const control=(mode,label)=>'<button type="button" data-home-mode="'+mode+'" aria-label="'+label+'" title="'+label+' view" aria-pressed="'+String(vxHomeMode===mode)+'" onclick="vxHomeSetMode(&quot;'+mode+'&quot;)"'+disabled+'><span class="vx-mode-icon vx-mode-'+mode+'" aria-hidden="true"></span></button>';
 return '<div class="vxHomeModes" role="group" aria-label="Squad display">'+control('pitch','Pitch')+'<span class="vxModeDivider" aria-hidden="true"></span>'+control('list','List')+'</div>'+vxHomeRefreshButton()
}
function vxHomeChipCode(name){
 const n=String(name||'').toLowerCase();
 if(n==='wc'||n.includes('wild'))return 'WC';
 if(n==='bb'||n.includes('bboost')||n.includes('bench'))return 'BB';
 if(n==='tc'||n.includes('3xc')||n.includes('triple'))return 'TC';
 if(n==='fh'||n.includes('freehit')||n.includes('free'))return 'FH';
 return '';
}
function vxHomeChipEvent(code,g){
 const source=state.homeChipHistory,mid=String(state.managerId||''),gw=Number(g);
 if(!mid||!source||source.manager!==mid||!Array.isArray(source.chips)||!Number.isInteger(gw)||gw<1||gw>38)return null;
 const sameHalf=e=>Number.isInteger(e)&&e>=1&&e<=gw&&(e<=19)===(gw<=19);
 const events=source.chips.filter(c=>vxHomeChipCode(c.name||c.chip)===code).map(c=>Number(c.event||c.gw)).filter(sameHalf);
 if(vxHomeChipCode(source.active)===code&&sameHalf(Number(source.gw)))events.push(Number(source.gw));
 return Math.max(0,...events);
}
function vxHomeChipStatus(code,g){
 const event=vxHomeChipEvent(code,g);
 return event===null?'unknown':event?'used':'unused';
}
function vxHomeChipCutoff(g){
 // Keep played chips accessible while reviewing earlier weeks of the same half.
 const gw=Number(g);
 return Math.max(gw,Math.min(Number(state.gw)||0,gw<=19?19:38));
}
function vxHomeChipTarget(code,g){
 const event=vxHomeChipEvent(code,vxHomeChipCutoff(g)),[lo,hi]=vxDashBounds();
 return event&&event>=lo&&event<=hi&&event<=Number(state.gw)?event:0;
}
function vxHomeChipJump(code){
 const event=vxHomeChipTarget(code,vxDashSelected());
 if(!event)return;
 vxDashChipView={manager:String(state.managerId||''),gw:event,code};
 vxDashWeek=event===Number(state.gw)?null:event;
 vxDashPaint();
}
function vxHomeChipClose(){
 const code=vxDashChipView?.code;
 vxDashChipView=null;vxDashWeek=null;vxDashPaint();
 if(code)document.querySelector('#pitch .vxHomeChipStrip [data-chip="'+code+'"]:not(:disabled)')?.focus({preventScroll:true});
}
function vxHomeChipCloseControl(squad,view,g,current){
 squad.querySelectorAll('.vxChipClose').forEach(b=>b.remove());
 if(!vxDashChipView)return;
 if(vxDashChipView.manager!==String(state.managerId||'')||vxDashChipView.gw!==g){vxDashChipView=null;return}
 const pitch=g===current?squad.querySelector(':scope > .pitchWrap'):view.querySelector('.pitchWrap');
 const target=pitch||(g===current?squad:view);
 const close=document.createElement('button');
 close.type='button';close.className='vxChipClose';close.textContent='×';close.title='Return to current gameweek';
 close.setAttribute('aria-label','Close chip view and return to current gameweek');
 close.addEventListener('click',vxHomeChipClose);
 target.prepend(close);
}
function vxHomeChipBar(g){
 const labels={used:'Used',unused:'Not used',unknown:'Unknown'},cutoff=vxHomeChipCutoff(g);
 return '<div class="chipbar homeChipbar vxHomeChipStrip" role="group" aria-label="Chip history for gameweek '+Number(g)+'">'+['WC','BB','FH','TC'].map(c=>{
  const status=vxHomeChipStatus(c,cutoff),url=VX_CHIP_IMAGES[c],label=labels[status],event=vxHomeChipTarget(c,g),shortStat=status==='used'?(event?'GW'+event:'Used'):status==='unused'?'✓':'—',tip=c+' · '+(status==='used'?'Used':status==='unused'?'Available':'Unknown')+(event?' · View GW'+event:'');
  return '<button type="button" class="homeChip '+status+'" data-chip="'+c+'" data-chip-status="'+status+'" title="'+tip+'" aria-label="'+tip+'"'+(event?' data-chip-gw="'+event+'" onclick="vxHomeChipJump(this.dataset.chip)"':' disabled')+'><img class="vxHomeChipImage" src="'+url+'" alt="" width="144" height="144" decoding="async"><b class="vxHomeChipCode">'+c+'</b><small data-full="'+label+'">'+(status==='used'&&event?label+' GW'+event:label)+'</small></button>'
 }).join('')+'</div>';
}

function vxHomeFt(targetGw=vxDashSelected()){
 const f=state.homeFt, mid=String(state.managerId||''), g=Number(targetGw)||Number(state.gw)||1;
 if(f&&f.manager===mid){
  if(g===f.gw&&Number.isInteger(f.current)&&f.current>=0&&f.current<=5)
   return {value:f.current,tip:'Opening free transfers for GW'+f.gw+' from published FPL history'};
  if(g===f.gw+1&&Number.isInteger(f.next)&&f.next>=0&&f.next<=5)
   return {value:f.next,tip:'Estimated opening free transfers for GW'+(f.gw+1)+' from published FPL history; private transfers not visible'};
  if(g===f.gw&&Number.isInteger(f.value)&&f.value>=0&&f.value<=5)
   return {value:f.value,tip:'Opening free transfers for GW'+f.gw+' from published FPL history'};
 }
 if(mid)return {value:'—',tip:'Free transfers unavailable until public history is synchronized'};
 const raw=localStorage.getItem(PLANNER_FT_KEY),n=raw===null?null:Number(raw);
 return Number.isInteger(n)&&n>=0&&n<=5?{value:n,tip:'Saved planner allowance; not an authenticated FPL balance'}:{value:'—',tip:'Set free transfers in the planner'};
}
function vxHomeFtCard(targetGw){
 const f=vxHomeFt(targetGw);
 return '<div class="miniK" title="'+esc(f.tip)+'"><b>'+esc(f.value)+'</b><span>FT</span></div>';
}
function vxIsDowntimeState(){
 return (state.squad||[]).length!==15;
}
function vxDowntimePitchMarkup(){
 const status=state.picksStatus||'';
 const pending=!!state.managerId&&(typeof managerSyncPending!=='undefined'&&managerSyncPending||typeof vxInitSettled!=='undefined'&&!vxInitSettled)&&!['temporarily_unavailable','access_denied','pending'].includes(status);
 const title=pending?'Official Premier League data is loading':!state.managerId?'Enter your FPL Manager ID':status==='access_denied'?'FPL squad request denied — retry when access is restored':status==='pending'?'Public picks not yet published':'Official squad could not be loaded';
 const action=pending?'<div class="vxDowntimeBars" aria-hidden="true"><span></span><span></span><span></span></div>':state.managerId?'<button type="button" class="btn primary" onclick="syncManager(false,state.managerId)">Retry squad sync</button>':'';
 return '<div class="pitchWrap vxPitchDowntime"><div class="centreCircle"></div><div class="boxTop"></div><div class="boxBottom"></div><div class="goalTop"></div><div class="goalBottom"></div><div class="vxDowntimeOverlay" role="status" aria-live="polite"><div class="vxDowntimeEmblem" aria-hidden="true"><span class="vxDowntimeRing"></span><span class="vxDowntimeRing vxDowntimeRing2"></span><span class="vxDowntimeBall">⚽</span></div><p class="vxDowntimeTitle">'+esc(title)+'</p>'+action+'</div></div><div class="benchBox vxBenchBlank"><h3 class="vxHomeBench">Substitutes</h3><div class="benchRow"></div></div><div class="sourceLine"><span><i class="pulse"></i>'+(pending?'FPL API UPDATING':state.managerId?'SQUAD SYNC REQUIRED':'OFFICIAL PREMIER LEAGUE')+' · GW'+esc(state.gw)+'</span><span>'+(state.managerId?'ID '+esc(state.managerId):'STANDBY')+'</span></div>';
}
function vxHomeSetMode(mode){
 if(!['pitch','list'].includes(mode))return;
 const squad=document.querySelector('#pitch .homeSquad[data-home-view]');
 if(!squad)return;
 vxHomeMode=mode;squad.dataset.homeView=mode;
 document.querySelectorAll('#pitch .vxHomeModes [data-home-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.homeMode===mode)));
 requestAnimationFrame(()=>{vxFitNames();vxFitMatrix()})
}
"""
DASH_JS = r"""

let vxDashChipView=null;
let vxDashWeek=null;
let vxStudioMobileTab='pitch';
let vxStudioRightTab=localStorage.getItem('vortex_studio_rtab')||'next5';
let vxHomeMarketTab='teams';
let vxSpotPlayerId=0;
const vxDashHistory=new Map(),vxDashPending=new Set();
const vxDashFixtureCache=new Map(),vxDashFixturePending=new Set();
const vxHomeMarketCache=new Map(),vxHomeMarketPending=new Set();
function vxDashSelected(){return vxDashWeek??(Number(state.gw)||1)}
function vxDashBounds(){return [1,38]}
function vxDashStep(n){vxDashChipView=null;const [lo,hi]=vxDashBounds(),g=Math.max(lo,Math.min(hi,vxDashSelected()+n));vxDashWeek=g===Number(state.gw)?null:g;vxDashPaint()}
function vxDashMetric(v,l,tip=''){return '<div class="miniK" title="'+esc(tip)+'"><b>'+esc(v??'—')+'</b><span>'+esc(l)+'</span></div>'}
function vxDashLoadHistory(g){
 const mid=String(state.managerId||''),key=mid+':'+g;if(!vxDashCanLoadHistory(mid,g)||vxDashHistory.has(key)||vxDashPending.has(key))return;
 vxDashPending.add(key);api('/api/rivals/'+mid+'/gw/'+g,{timeout:20000,retries:0}).then(d=>vxDashHistory.set(key,String(d.id)===mid&&Number(d.pick_gw)===g&&d.players?.length===15?d:null)).catch(()=>vxDashHistory.set(key,null)).finally(()=>{vxDashPending.delete(key);if(vxDashSelected()===g&&String(state.managerId)===mid)vxDashPaint()})
}
function vxDashCanLoadHistory(mid,g){
 const start=String(state.entry?.id||'')===mid?Number(state.entry?.started_event)||1:1;
 return /^[1-9][0-9]{0,7}$/.test(mid)&&g>=start
}
function vxDashRetry(){vxDashHistory.delete(String(state.managerId||'')+':'+vxDashSelected());vxDashPaint()}
function vxDashFixtureKey(){return vxDashWeek??(state.squad.length&&state.gw?Number(state.gw):'current')}
function vxDashLoadMatches(force=false){
 const key=vxDashFixtureKey(),hit=vxDashFixtureCache.get(key);
 const ttlFor=entry=>(entry?.data?.fixtures?.some(f=>f.started&&!f.finished)||(state.liveStarted&&(key==='current'||Number(key)===Number(state.gw))))?12000:45000;
 if(!force&&typeof key==='number'){
  const cur=vxDashFixtureCache.get('current');
  if(cur&&!cur.error&&cur.data?.gameweek===key&&Date.now()-cur.at<ttlFor(cur)){
   vxDashFixtureCache.set(key,cur);vxDashDrawMatches();return;
  }
 }
 if(vxDashFixturePending.has(key)||(!force&&hit&&Date.now()-hit.at<ttlFor(hit)))return;
 vxDashFixturePending.add(key);vxDashDrawMatches();
 const nextKnown=[...vxDashFixtureCache.values()].some(entry=>entry.data?.next_gameweek===key&&Date.now()-entry.at<120000);
 if(nextKnown)vxLoadHomeMarket(key,force);
 const suffix=key==='current'?(force?'?refresh=1':''):('?gw='+key+(force?'&refresh=1':''));
 api('/api/home-fixtures'+suffix,{timeout:18000,retries:1,cache:force?'reload':'no-store'}).then(d=>{
   if(d.source!=='Official FPL'||!Number.isInteger(d.gameweek)||(key!=='current'&&key!==d.gameweek)||
      !Array.isArray(d.fixtures)||!Array.isArray(d.teams)||d.fixtures.some(f=>f.event!==d.gameweek))throw Error('Invalid fixtures');
   const entry={data:d,at:Date.now(),error:false};
   vxDashFixtureCache.set(key,entry);
   if(key==='current')vxDashFixtureCache.set(d.gameweek,entry);
   if(!state.squad.length&&d.gameweek>Number(state.gw)){state.gw=d.gameweek;const gwEl=document.getElementById('vxDashGw');if(gwEl&&vxDashWeek==null)gwEl.textContent='GW '+state.gw;}
 }).catch(()=>vxDashFixtureCache.set(key,{data:hit?.data,at:Date.now(),error:true})).finally(()=>{
   vxDashFixturePending.delete(key);
   if(vxDashFixtureKey()===key){
     const data=vxDashFixtureCache.get(key)?.data;
     if(data&&data.gameweek===data.next_gameweek)vxLoadHomeMarket(data.gameweek,force&&!nextKnown);
     vxDashDrawMatches();
   }
 });
}
function vxDashClub(id,teams,compact=false){
 const t=teams.find(x=>+x.id===+id),name=t?.name||t?.short_name||'Club '+id,code=Number(t?.code),url=code?'https://resources.premierleague.com/premierleague/badges/t'+code+'.png':'';
 return '<span class="vxDashClub" title="'+esc(name)+'">'+(url?'<img src="'+esc(url)+'" alt="" decoding="async" onerror="this.hidden=true">':'')+'<span>'+esc(compact?t?.short_name||name:name)+'</span></span>'
}
function vxLoadHomeMarket(g,force=false){
 const hit=vxHomeMarketCache.get(g);
 if(vxHomeMarketPending.has(g)||(!force&&hit&&Date.now()-hit.at<120000))return;
 vxHomeMarketPending.add(g);
 vxDashDrawMatches();
 api('/api/home-rotation-fdr?view=market&gw='+g+(force?'&refresh=1':''),{timeout:12000,retries:0,cache:force?'no-store':'default'}).then(result=>{
   if(result.gameweek!==g||result.source!=='FPL FDR'||!Array.isArray(result.rows)||!Array.isArray(result.matches))throw Error('Invalid market board');
   vxHomeMarketCache.set(g,{at:Date.now(),data:result});
 }).catch(()=>vxHomeMarketCache.set(g,{at:Date.now()})).finally(()=>{
   vxHomeMarketPending.delete(g);
   if(vxDashFixtureCache.get(vxDashFixtureKey())?.data?.gameweek===g)vxDashDrawMatches()
 });
}

const VX_REFRESH_SYM_SVG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>';
const vxDashFdrCache=new Map(),vxDashFdrPending=new Set();
let vxFdrStart=null,vxFdrCount=6,vxFdrMode='rolling',vxFdrPrevCount=6,vxFdrCustomCount=false;
function vxDashFdrLoad(start,count,key,force=false,mode='rolling'){
 const hit=vxDashFdrCache.get(key);
 if(vxDashFdrPending.has(key)||(!force&&hit&&Date.now()-hit.at<120000))return;
 if(force)vxDashFdrCache.delete(key);
 vxDashFdrPending.add(key);
 const rf=force?'&refresh=1':'';
 const url=mode==='allcomp'
   ?('/api/home-competition-fdr?gw='+start+'&weeks='+count+'&interactive=1'+rf)
   :(mode==='summary'
     ?('/api/home-rotation-fdr?view=average&gw='+start+'&weeks='+count+rf)
     :('/api/home-rotation-fdr?view=rolling&gw='+start+'&weeks='+count+rf));
 api(url,{timeout:45000,retries:0,cache:force?'no-store':'default'}).then(d=>{
   if(!Array.isArray(d.weeks)||typeof d.html!=='string'||d.source!==VX_ROTATION_SOURCE)throw Error('Invalid canonical rotation table');
   vxDashFdrCache.set(key,{data:d,at:Date.now()});
   if(force&&typeof toast==='function')toast('Fixture projections refreshed');
 }).catch(error=>vxDashFdrCache.set(key,{data:null,at:Date.now(),
   error:error?.httpStatus===503?String(error.message).replace(/^HTTP 503: /,''):'Fixture projections unavailable. Refresh to retry.'})).finally(()=>{
   vxDashFdrPending.delete(key);vxInsightsFdr()
 });
}
const vxDashFdrSort=new Map();
const vxDashFdrView=new Map();
function vxDashSortFdr(root,g,key,toggle=true){
 const table=root.querySelector('.rolling-grid, .date-grid, .avg-fdr-grid');if(!table||!table.tBodies.length)return;
 const prev=vxDashFdrSort.get(g)||{key:'fdr',dir:1};
 const defDir=key==='name'||key.startsWith('fdr')||/^c\d+$/.test(key)?1:-1;
 const sort=toggle?{key,dir:prev.key===key?-prev.dir:defDir}:prev;
 vxDashFdrSort.set(g,sort);
 const value=(row,k)=>{
   if(k==='name')return String(row.dataset.name||'');
   const raw=row.getAttribute('data-'+k);
   return raw==null||raw===''||!Number.isFinite(Number(raw))?null:Number(raw);
 };
 const rows=[...table.tBodies[0].rows];
 rows.sort((a,b)=>{
   if(sort.key==='name'){
     const cmp=String(value(a,'name')).localeCompare(String(value(b,'name')));
     if(cmp!==0)return sort.dir*cmp;
   }else{
     const av=value(a,sort.key),bv=value(b,sort.key);
     if(av==null||bv==null){if(av!==bv)return av==null?1:-1}else if(av!==bv)return sort.dir*(av-bv);
   }
   const af=value(a,'fdr'),bf=value(b,'fdr');
   return (af==null?99:af)-(bf==null?99:bf)||String(a.dataset.name).localeCompare(String(b.dataset.name))||Number(a.dataset.team)-Number(b.dataset.team);
 });
 table.tBodies[0].append(...rows);
 table.querySelectorAll('th[aria-sort]').forEach(th=>th.removeAttribute('aria-sort'));
 for(const b of table.querySelectorAll('button[data-sort]')){
   const on=b.dataset.sort===sort.key;
   b.dataset.direction=on?(sort.dir===1?'asc':'desc'):'';
   if(on)b.closest('th')?.setAttribute('aria-sort',sort.dir===1?'ascending':'descending');
 }
}
function vxDashShowFdrGroup(root,g,group){
 const region=root.querySelector('.vxDashCalendarScroll');
 if(!region)return;
 const all=group==='rolling'||group==='allcomp'||group==='summary';
 region.dataset.layout=all?'all':'focus';
 region.tabIndex=0;
 region.scrollLeft=0;
 for(const cell of region.querySelectorAll('[data-rotation-group]')){
   cell.hidden=!all&&cell.dataset.rotationGroup!==group&&cell.dataset.rotationGroup!=='summary';
 }
 const key=group==='summary'?'easy':(all?'fdr':'fdr'+group);
 const defDir=group==='summary'?-1:1;
 const sort=vxDashFdrSort.get(g);
 const active=sort&&region.querySelector('button[data-sort="'+sort.key+'"]')?.closest('th');
 if(!active||active.hidden||!all&&sort?.key==='fdr')vxDashFdrSort.set(g,{key,dir:defDir});
 vxDashSortFdr(root,g,key,false);
}
function vxSyncTopFdrTitle(mainText,subText){
 const header=document.querySelector('header.top');
 if(!header)return;
 let el=document.getElementById('vxTopFdrTitle');
 if(!el){
   el=document.createElement('div');
   el.id='vxTopFdrTitle';
   el.className='vx-top-fdr-title';
   el.setAttribute('role','heading');
   el.setAttribute('aria-level','2');
   const ws=document.getElementById('vxWorkspaceTitle');
   const actions=header.querySelector('.topActions');
   if(ws)ws.insertAdjacentElement('afterend',el);
   else if(actions)header.insertBefore(el,actions);
   else header.appendChild(el);
 }
 const active=document.getElementById('fixtureinsights')?.classList.contains('active');
 if(el.hidden!==!active)el.hidden=!active;
 if(!active)return;
 const sig=mainText+'|'+subText;
 if(el.dataset.vxSig!==sig){
   el.dataset.vxSig=sig;
   el.innerHTML='<span class="vx-top-fdr-main">'+esc(mainText)+'</span>'+(subText?'<span class="vx-top-fdr-sub">'+esc(subText)+'</span>':'');
 }
}
function vxFitFdrRows(root){
 const active=document.getElementById('fixtureinsights')?.classList.contains('active');
 if(!root||!active)return;
 const tbody=root.querySelector('.vxDashCalendarScroll table tbody');
 if(!tbody||!tbody.rows.length||window.innerWidth<1024){
   root.style.removeProperty('--vx-fdr-row-min');
   return;
 }
 const count=tbody.rows.length;
 const top=tbody.getBoundingClientRect().top;
 if(top<=0||top>=window.innerHeight-80)return;
 const avail=Math.floor(window.innerHeight-top-(count+1)*1.5-8);
 const rowMin=Math.max(20,Math.min(42,Math.floor(avail/count)));
 const next=rowMin+'px';
 if(root.style.getPropertyValue('--vx-fdr-row-min')!==next){
   root.style.setProperty('--vx-fdr-row-min',next);
 }
}
function vxDashDrawFdr(root,first){
 const start=Math.max(first,vxFdrStart??first),count=Math.min(vxFdrCount,39-start),last=start+count-1;
 const mode=vxFdrMode;
 const key=mode+':'+start+':'+count,hit=vxDashFdrCache.get(key),d=hit?.data;
 const overview=start===last?String(start):start+'–'+last;
 const subTitle=mode==='allcomp'?'ALL COMPETITIONS':mode==='summary'?'EASY FIXTURES':'DETAILED GRID';
 vxSyncTopFdrTitle('FIXTURE DIFFICULTY · GW '+overview,subTitle);
 root.dataset.mode='fdr';
 const chooseStart=Array.from({length:39-first},(_,i)=>first+i).map(w=>'<option value="'+w+'" '+(w===start?'selected':'')+'>GW '+w+'</option>').join('');
 const chooseCount=Array.from({length:Math.min(10,39-start)},(_,i)=>i+1).map(n=>'<option value="'+n+'" '+(n===count?'selected':'')+'>'+n+'</option>').join('');
 const savedView=vxDashFdrView.get(key);
 const defaultGroup=mode==='allcomp'?'allcomp':mode==='summary'?'summary':(savedView==='rolling'||savedView==='allcomp'||savedView==='summary'?savedView:'rolling');
 const view='<div><label for="vxRotationView">View</label><select id="vxRotationView"><option value="rolling">FDR · Detailed Grid</option><option value="allcomp">FDR · All Competitions</option><option value="summary">Easy Fixtures</option></select></div>';
 const legend='<div class="vx-fdr-legend" aria-label="Fixture difficulty scale"><span>Easier fixture</span><i class="vx-fdr-sw green"></i><i class="vx-fdr-sw cyan"></i><i class="vx-fdr-sw grey"></i><i class="vx-fdr-sw red"></i><span>Harder</span></div>';
 const refreshBtn='<button type="button" class="vx-sym-btn vx-fdr-sym-refresh" data-vx-rotation-refresh title="Refresh fixture projections" aria-label="Refresh fixture projections">'+VX_REFRESH_SYM_SVG+'</button>';
 const controls='<div class="vxDashFdrControls"><div><label for="vxRotationStart">Start gameweek</label><select id="vxRotationStart">'+chooseStart+'</select></div><div><label for="vxRotationCount">Number of weeks</label><select id="vxRotationCount">'+chooseCount+'</select></div>'+view+legend+refreshBtn+'</div>';
 const body=d?'<div class="vxDashCalendarScroll" data-fdr-mode="'+mode+'" style="--vx-board-columns:'+count+'" data-week-count="'+count+'" role="region" tabindex="0" aria-label="Premier League fixture projections">'+d.html+'</div>':'<p class="vxDashNotice" role="status">'+(hit&&!vxDashFdrPending.has(key)?esc(hit.error):'Loading fixture projections…')+'</p>';
 const markup=controls+body;
 const group=defaultGroup;
 if(root._vxMarkup!==markup){
   const focused=document.activeElement;
   const selectors=['#vxRotationStart','#vxRotationCount','#vxRotationView','[data-vx-rotation-refresh]'];
   const focusSelector=root.contains(focused)?selectors.find(x=>focused.matches(x)):null;
   const scrollTop=root.querySelector('.vxDashCalendarScroll')?.scrollTop??0;
   root.innerHTML=markup;root._vxMarkup=markup;
   root.querySelector('[data-vx-rotation-refresh]').addEventListener('click',async e=>{
     const btn=e.currentTarget;
     btn.classList.add('is-refreshing');
     btn.disabled=true;
     try{await vxDashFdrLoad(start,count,key,true,mode)}
     finally{if(btn.isConnected){btn.classList.remove('is-refreshing');btn.disabled=false}}
   });
   root.querySelector('#vxRotationStart').addEventListener('change',e=>{vxFdrStart=Number(e.currentTarget.value);vxInsightsFdr()});
   root.querySelector('#vxRotationCount').addEventListener('change',e=>{vxFdrCount=Number(e.currentTarget.value);vxFdrCustomCount=true;vxInsightsFdr()});
   const select=root.querySelector('#vxRotationView');
   if(select){
     select.value=group;
     if(d){
       vxDashShowFdrGroup(root,key,select.value);
       root.querySelector('.vxDashCalendarScroll').scrollTop=scrollTop;
       root.querySelectorAll('button[data-sort]').forEach(b=>b.addEventListener('click',()=>vxDashSortFdr(root,key,b.dataset.sort)));
     }
     select.addEventListener('change',()=>{
       const val=select.value;
       if(val==='allcomp'||val==='summary'){
         if(val==='summary'&&vxFdrMode!=='summary'){
           vxFdrPrevCount=vxFdrCount;
           vxFdrCount=5;
           vxFdrCustomCount=false;
         }else if(val!=='summary'&&vxFdrMode==='summary'&&!vxFdrCustomCount){
           vxFdrCount=vxFdrPrevCount||6;
         }
         vxFdrMode=val;
         vxInsightsFdr();
       }else if(vxFdrMode!=='rolling'){
         if(vxFdrMode==='summary'&&!vxFdrCustomCount)vxFdrCount=vxFdrPrevCount||6;
         vxFdrCustomCount=false;
         vxFdrMode='rolling';
         vxDashFdrView.set('rolling:'+start+':'+count,val);
         vxInsightsFdr();
       }else{
         vxDashFdrView.set(key,val);
         vxDashFdrSort.delete(key);
         vxDashShowFdrGroup(root,key,val);
       }
     });
   }
   if(focusSelector)root.querySelector(focusSelector)?.focus({preventScroll:true});
 }else{
   const select=root.querySelector('#vxRotationView');
   if(select&&select.value!==group){
     vxDashFdrSort.delete(key);
     select.value=group;
     vxDashShowFdrGroup(root,key,group);
   }
 }
 requestAnimationFrame(()=>vxFitFdrRows(root));
 vxDashFdrLoad(start,count,key,false,mode)
}
function vxInsightsWeek(){
 const matrix=state.teamMatrix;
 const officialNext=vxDashFixtureCache.get(vxDashFixtureKey())?.data?.next_gameweek;
 const week=Number(HOME.data?.events?.find(e=>e.is_next)?.id??officialNext??(matrix?.source===VX_ROTATION_SOURCE?matrix.gw:null));
 return Number.isInteger(week)&&week>=1&&week<=38?week:null;
}
function vxInsightsFdr(){
 const root=document.querySelector('#fixtureinsights.active #vxInsightsFdr');
 if(!root){
   const topTitle=document.getElementById('vxTopFdrTitle');
   if(topTitle)topTitle.hidden=true;
   return;
 }
 const week=vxInsightsWeek();
 if(week==null){
   vxSyncTopFdrTitle('FIXTURE DIFFICULTY','');
   if(HOME.err){
     const markup='<div class="vxDashFdrControls"><button type="button" class="vx-sym-btn vx-fdr-sym-refresh" onclick="homeFetch(true)" title="Refresh" aria-label="Refresh">'+VX_REFRESH_SYM_SVG+'</button></div><p class="vxDashNotice" role="status">Upcoming gameweek unavailable.</p>';
     if(root._vxMarkup!==markup){root.innerHTML=markup;root._vxMarkup=markup}
   }
   return;
 }
 vxDashDrawFdr(root,week)
}
function vxInsightsOpen(){
 if(state.teamMatrix&&document.getElementById('teamMatrix'))renderTeamMatrix();
 homeRender();homeFetch(false)
}
let _vxInsightsResizeRaf=0;window.addEventListener('resize',()=>{if(_vxInsightsResizeRaf)return;_vxInsightsResizeRaf=requestAnimationFrame(()=>{_vxInsightsResizeRaf=0;vxInsightsFdr();});},{passive:true});
function vxOpenFixtureBoard(){
 showTab('fixtureinsights');
 requestAnimationFrame(()=>document.getElementById('vxInsightsFdr')?.scrollIntoView({block:'start'}))
}
function vxInsightPlayer(p,teams,detail){
 const team=teams.get(p.team),position=({1:'GK',2:'DEF',3:'MID',4:'FWD'})[p.element_type]||'';
 return '<div class="vxInsightIdentity">'+imgTag(p,'homePortrait')+'<div><b>'+(typeof vxStatusIcon==='function'?vxStatusIcon(p):'')+esc(p.web_name)+'</b><span>'+
   (team?teamBadge(team):'')+esc(position)+(detail?' · '+esc(detail):'')+'</span></div></div>';
}
function vxMetricSyncArrows(track){
 if(!track||!track.clientWidth)return;
 const wrap=track.closest('.vxMetricCarousel');
 if(!wrap)return;
 const maxScroll=Math.max(0,track.scrollWidth-track.clientWidth);
 const canLeft=track.scrollLeft>2;
 const canRight=track.scrollLeft<maxScroll-2;
 wrap.dataset.canLeft=canLeft?'1':'0';
 wrap.dataset.canRight=canRight?'1':'0';
 const prev=wrap.querySelector('.vxMetricArrow-prev'),next=wrap.querySelector('.vxMetricArrow-next');
 if(prev){prev.disabled=!canLeft;prev.setAttribute('aria-disabled',String(!canLeft))}
 if(next){next.disabled=!canRight;next.setAttribute('aria-disabled',String(!canRight))}
}
function vxMetricScroll(btn,dir){
 const track=btn?.closest('.vxMetricCarousel')?.querySelector('.vxInsightMetricTabs');
 if(!track)return;
 const step=Math.max(120,Math.round(track.clientWidth*0.72));
 const target=Math.max(0,Math.min(track.scrollWidth-track.clientWidth,track.scrollLeft+dir*step));
 HOME.metricScrollLeft=target;
 track.scrollTo({left:target,behavior:'smooth'});
 setTimeout(()=>vxMetricSyncArrows(track),180);
 setTimeout(()=>vxMetricSyncArrows(track),380);
}
function vxMetricRestore(){
 const track=document.querySelector('#fixtureinsights #homeTop .vxInsightMetricTabs');
 if(!track)return;
 if(!track.dataset.vxScrollBound){
  track.dataset.vxScrollBound='1';
  track.addEventListener('scroll',()=>{HOME.metricScrollLeft=track.scrollLeft;vxMetricSyncArrows(track)},{passive:true});
  if(typeof ResizeObserver!=='undefined'){
   const ro=new ResizeObserver(()=>vxMetricSyncArrows(track));
   ro.observe(track);
  }
 }
 if(Number.isFinite(HOME.metricScrollLeft)){
  track.scrollLeft=Math.max(0,Math.min(track.scrollWidth-track.clientWidth,HOME.metricScrollLeft));
 }
 const active=track.querySelector('button[aria-pressed="true"]');
 if(active){
  const tRect=track.getBoundingClientRect(),aRect=active.getBoundingClientRect();
  if(aRect.left<tRect.left+6)track.scrollLeft-=tRect.left+6-aRect.left;
  else if(aRect.right>tRect.right-6)track.scrollLeft+=aRect.right-(tRect.right-6);
  HOME.metricScrollLeft=track.scrollLeft;
 }
 vxMetricSyncArrows(track);
 if(!window.__vxMetricResizeBound){
  window.__vxMetricResizeBound=true;
  window.addEventListener('resize',()=>{
   const el=document.querySelector('#fixtureinsights #homeTop .vxInsightMetricTabs');
   if(el)vxMetricSyncArrows(el);
  },{passive:true});
 }
}
function vxInsightTopMode(key,value){
 const prevTrack=document.querySelector('#fixtureinsights #homeTop .vxInsightMetricTabs');
 if(prevTrack)HOME.metricScrollLeft=prevTrack.scrollLeft;
 if(key==='scope'&&['gw','season'].includes(value))HOME.insightScope=value;
 if(key==='metric'&&HOME_STATS.some(m=>m[0]===value))HOME.insightMetric=value;
 homeRender();
 requestAnimationFrame(vxMetricRestore);
}
function vxInsightSelectCard(button){
 const card=button.dataset.cardView,root=button.closest('#fixtureinsights');
 if(!root||!['homePrice','homeTop','homeTr'].includes(card))return;
 root.querySelector('.vxInsightCards').dataset.mobileView=card;
 for(const control of root.querySelectorAll('[data-card-view]')){
   control.setAttribute('aria-pressed',String(control.dataset.cardView===card));
 }
}
function vxInsightRanked(rows,maximum,identity,value,secondary=()=>'',empty='No data available.'){
 if(!rows.length)return '<p class="vxInsightEmpty" role="status">'+esc(empty)+'</p>';
 return '<ol class="vxInsightRanked">'+rows.map((r,i)=>{
   const width=Math.max(0,Math.min(100,100*r.value/maximum));
   return '<li><span class="vxInsightRank">'+(i+1)+'</span>'+identity(r)+
     '<div class="vxInsightValue"><b>'+esc(value(r))+'</b><span>'+esc(secondary(r))+'</span></div>'+
     '<div class="vxInsightBar" aria-hidden="true"><i style="width:'+width+'%"></i></div></li>';
 }).join('')+'</ol>';
}
function vxInsightStatCard(target,id,title,columns,rows,teams,detail,values,barKey,size=10){
 const page=vxHomeSlice(id,rows,size);
 const scale=rows.reduce((max,row)=>Math.max(max,Math.abs(row[barKey]??0)),1);
 const body=page.rows.map((row,i)=>{
   const width=100*Math.abs(row[barKey]??0)/scale;
   return '<tr><td><div class="vxTransferPlayer"><span class="vxInsightRank">'+(vxHomePages[id]*size+i+1)+'</span>'+
     vxInsightPlayer(row.p,teams,detail(row))+'</div><div class="vxInsightBar" aria-hidden="true"><i style="width:'+width+'%"></i></div></td>'+
     values(row)+'</tr>';
 }).join('');
 vxHomePut($('#'+target),'<div class="hp vxInsightCard"><div class="vxInsightHead"><h3>'+esc(title)+'</h3></div>'+
   '<table class="vxInsightStatTable">'+vxHomeHead(id,columns)+'<tbody>'+
   (body||'<tr><td colspan="'+columns.length+'" class="vxInsightEmpty">No published data.</td></tr>')+
   '</tbody></table>'+page.foot+'</div>');
}
function vxRenderInsightCards(players,teams,events){
 const rowLimit=10;
 const week=events.find(e=>e.is_next)?.id??events.find(e=>e.is_current)?.id;
 const scope=HOME.insightScope||'season',isGW=scope==='gw',stats=HOME.gs?.stats||{};
 const metric=HOME_STATS.find(row=>row[0]===HOME.insightMetric)??HOME_STATS[0];
 const [key,,unit,field]=metric;
 const stat=(p,k)=>mpNum(isGW?stats[p.id]?.[k]:p[k]);
 const valid=players.filter(p=>!p.removed);
 const rank=(rows)=>rows.sort((a,b)=>b.value-a.value||String(a.p.web_name).localeCompare(String(b.p.web_name))||a.p.id-b.p.id);
 const scopeButtons=[['gw',HOME.gwLive?'GW '+HOME.gwLive:'Gameweek'],['season','Season']].map(([id,label])=>
   '<button type="button" data-vx-focus="scope-'+id+'" aria-pressed="'+(scope===id)+'" onclick="vxInsightTopMode(\'scope\',\''+id+'\')">'+esc(label)+'</button>').join('');
 const metricButtons=HOME_STATS.map(([id,label])=>
   '<button type="button" data-vx-focus="metric-'+id+'" aria-pressed="'+(id===key)+'" onclick="vxInsightTopMode(\'metric\',\''+id+'\')">'+esc(label)+'</button>').join('');
 const topRows=rank(valid.map(p=>({p,value:key==='own'?mpNum(p.selected_by_percent):key==='defcon'?vxDefconValue(p,stats,isGW):stat(p,field)})).filter(row=>row.value!=null&&row.value>0)).slice(0,rowLimit);
 const fmt=r=>key==='own'?r.value.toFixed(1)+'%':vxHomeNum(r.value)+(unit?' '+unit:'');
 const per90=r=>{const minutes=stat(r.p,'minutes');return key==='points'&&minutes>0?(r.value*90/minutes).toFixed(2)+' / 90':''};
 const ownership=p=>mpNum(p.selected_by_percent)==null?'':Number(p.selected_by_percent).toFixed(1)+'%';
 vxHomePut($('#homeTop'),'<div class="hp vxInsightCard"><div class="vxInsightHead"><h3>Top Performers</h3><div class="vxInsightTabs">'+scopeButtons+'</div></div>'+
   '<div class="vxMetricCarousel" data-can-left="0" data-can-right="1">'+
   '<button type="button" class="vxMetricArrow vxMetricArrow-prev" aria-label="Scroll metrics left" title="Previous stats" onclick="vxMetricScroll(this,-1)"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg></button>'+
   '<div class="vxInsightTabs vxInsightMetricTabs" role="group" aria-label="Performance metric">'+metricButtons+'</div>'+
   '<button type="button" class="vxMetricArrow vxMetricArrow-next" aria-label="Scroll metrics right" title="More stats" onclick="vxMetricScroll(this,1)"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg></button>'+
   '</div>'+
   vxInsightRanked(topRows,topRows[0]?.value||1,r=>vxInsightPlayer(r.p,teams,ownership(r.p)),fmt,per90,
     isGW&&!HOME.gs?'Gameweek stats are loading.':'No published values for this metric.')+
   '<div class="vxInsightFoot"><button type="button" class="vxInsightLink" onclick="showTab(&quot;players&quot;)">INSIGHTS →</button></div></div>');
 requestAnimationFrame(vxMetricRestore);

 const priceRows=valid.map(p=>{
   const q=vxOfficialPrice(p);
   return {...q,p,player:p.web_name,current:mpNum(p.now_cost),change:mpNum(p.cost_change_event)};
 }).filter(r=>r.progress!=null||r.pred!=null||r.status==='LOCKED'||r.status==='CALIBRATING');
 const pricePage=vxHomeSlice('price',priceRows,rowLimit);
 const priceBody=pricePage.rows.map((r,i)=>{
   const statusLabel=r.status.replace('VERY LIKELY TO ','LIKELY ').replace(' INDICATED','');
   const statusClass=r.signal<0?'fall':r.signal>0?'':'flat';
   return '<tr><td><div class="vxTransferPlayer"><span class="vxInsightRank">'+(vxHomePages.price*rowLimit+i+1)+'</span>'+
     vxInsightPlayer(r.p,teams,'')+'</div></td>'+
     '<td><span class="vxStatus '+statusClass+'">'+esc(statusLabel)+'</span></td>'+
     '<td class="'+((r.progress||0)<0?'vxNeg':'vxPos')+'">'+vxPriceBar(r.progress)+'</td>'+
     '<td class="'+((r.pred||0)<0?'vxNeg':'vxPos')+'">'+vxPriceBar(r.pred)+'</td>'+
     '<td>'+vxHomeMoney(r.current)+'</td></tr>';
 }).join('');
 const priceClock='<div class="vxClock"><small>NEXT PRICE CHANGE</small><b id="vxPriceCountdown">--:--:--</b></div>';
 vxHomePut($('#homePrice'),'<div class="hp vxInsightCard"><div class="vxInsightHead"><h3>Price Change Watch</h3>'+priceClock+'</div>'+
   '<table class="vxInsightStatTable vxTable-price">'+vxHomeHead('price',[['player','PLAYER'],['status','STATUS'],['progress','NOW'],['pred','PRED.'],['current','PRICE']])+'<tbody>'+
   (priceBody||'<tr><td colspan="5" class="vxInsightEmpty">No price-change projections available.</td></tr>')+
   '</tbody></table>'+pricePage.foot+'</div>');
 vxPriceClock();

 const signClass=v=>v<0?'vxNeg':v>0?'vxPos':'';
 const transfers=valid.map(p=>{const inCount=mpNum(p.transfers_in_event),outCount=mpNum(p.transfers_out_event);
   return {p,player:p.web_name,in:inCount,out:outCount,net:inCount==null||outCount==null?null:inCount-outCount}});
 const count=v=>v==null?'—':vxCompact(v),title=week?'GW '+week+' Transfers':'Gameweek Transfers';
 vxInsightStatCard('homeTr','trans',title,[['player','Player'],['in','In'],['out','Out'],['net','Net']],
   transfers,teams,r=>vxHomeMoney(mpNum(r.p.now_cost)),
   r=>'<td class="vx-mkt-in"><b>'+count(r.in)+'</b></td><td class="vx-mkt-out">'+count(r.out)+'</td><td class="'+signClass(r.net)+'">'+
      (r.net>0?'+':r.net<0?'−':'')+count(r.net==null?null:Math.abs(r.net))+'</td>',
   vxHomeSortState.trans.k==='player'?'in':vxHomeSortState.trans.k,rowLimit);
}
async function vxFetchInsights(force){
 if(HOME.busy||(!force&&!document.querySelector('#fixtureinsights.active')))return;
 const hasCards=!!(document.getElementById('homeTop')||document.getElementById('homeTr')||document.getElementById('homePrice')||document.getElementById('homeHistory')||document.getElementById('homeInjuries'));
 const liveNow=!!(state.liveStarted||Object.values(state.liveFixtures||{}).some(f=>f&&f.started&&!f.finished));
 const bootTtl=liveNow?180000:1800000;
 const gsTtl=liveNow?15000:120000;
 const now=Date.now();
 const needBoot=!!force||!HOME.data||!HOME.tm||(now-(HOME.at||0)>=bootTtl);
 const needGs=hasCards&&(!!force||!HOME.gs||(now-(HOME.gsAt||0)>=gsTtl));
 if(!needBoot&&!needGs)return;
 HOME.busy=true;
 const matrix=needBoot?ensureTeamMatrix(!!force).then(data=>{
   HOME.tm=data;if(document.getElementById('teamMatrix'))renderTeamMatrix();homeRender();
 }).catch(error=>{HOME.err=error.message}):Promise.resolve();
 try{
   if(needBoot){
     const boot=await api('/api/home-bootstrap?compact=1'+(force?'&refresh=1':''),{timeout:15000,retries:1,cache:force?'reload':'no-store'});
     if(!Array.isArray(boot.elements)||!Array.isArray(boot.teams)||!Array.isArray(boot.events))throw Error('Official FPL data unavailable.');
     HOME.data=boot;
     const event=boot.events.find(e=>e.is_current)??[...boot.events].reverse().find(e=>e.finished);
     HOME.gwLive=event?.id??0;
     HOME.at=Date.now();
     homeRender();
   }
   if(HOME.gwLive&&needGs){
     const stats=await api('/api/gw-stats?gw='+HOME.gwLive+(force?'&refresh=1':''),{timeout:15000,retries:1,cache:force?'reload':'no-store'});
     if(stats?.stats){HOME.gs=stats;HOME.gsAt=Date.now();homeRender()}
   }
   await matrix;
   if(HOME.tm&&(!hasCards||HOME.gs)){HOME.err=''}
 }catch(error){HOME.err=error.message||'Official FPL data unavailable.'}
 finally{HOME.busy=false;homeRender();if(needBoot&&document.getElementById('homeHistory'))void vxFetchHistory(force)}
}
window.addEventListener('vortex:live-updated',()=>{
 if(document.visibilityState==='visible'&&document.querySelector('#fixtureinsights.active'))void vxFetchInsights(false);
});

function vxHomeMarketBoard(g,teams){
 const board=vxHomeMarketCache.get(g)?.data;
 if(!board){
   const status=vxHomeMarketPending.has(g)?'Loading market odds…':'No verified market odds for this gameweek.';
   return {html:'<p class="vxHomeMarketNote" role="status">'+status+'</p>',edition:'',stampTitle:''};
 }
 const code=id=>esc(teams.find(t=>t.id===id)?.short_name??'—');
 const opponents=new Map();
 for(const match of board.matches){
   for(const [id,opp,venue] of [[match.home,match.away,'H'],[match.away,match.home,'A']]){
     const list=opponents.get(id)??[];
     list.push(code(opp)+' ('+venue+')');opponents.set(id,list);
   }
 }
 const hasDelta=!!board.comparison_gameweek;
 const rows=board.rows.map((r,i)=>{
   const matchup=opponents.get(r.team)??[];
   const opponent=matchup.length?'vs '+matchup.join(' · '):'—';
   const deltaClass=r.delta?.startsWith('+')?'above':r.delta?.startsWith('−')?'below':'';
   return '<tr><td class="vxMarketRank">'+String(i+1).padStart(2,'0')+'</td><th scope="row"><div class="vxMarketClub">'+vxDashClub(r.team,teams,true)+
     '<span class="vxMarketOpponent" title="'+matchup.join(', ')+'">'+opponent+'</span></div></th>'+
     '<td class="'+esc(r.goals_band)+'">'+esc(r.goals)+'</td><td class="'+esc(r.cs_band)+'">'+esc(r.cs)+'</td>'+
     (hasDelta?'<td class="vxMarketDelta '+deltaClass+'">'+esc(r.delta??'—')+'</td>':'')+'</tr>';
 }).join('');
 const scores=board.matches.map(m=>'<tr><th scope="row">'+vxDashClub(m.home,teams,true)+'</th><td>'+m.score.map(esc).join('–')+'</td><td>'+vxDashClub(m.away,teams,true)+'</td></tr>').join('');
 const stamp=new Date(board.published_at);
 const editionDate=Number.isNaN(+stamp)?'':stamp.toLocaleDateString(undefined,{month:'short',day:'numeric'});
 const edition=editionDate?'GW'+g+' · '+editionDate+' edition':'GW'+g+' edition';
 const html='<div class="vxHomeMarket"><table class="vxMarketTeams" data-comparison="'+hasDelta+'"><caption>'+board.rows.length+' clubs / attack rank</caption><thead><tr>'+
   '<th scope="col">#</th><th scope="col">Club</th><th scope="col">xG</th><th scope="col">CS%</th>'+
   (hasDelta?'<th scope="col">Δ</th>':'')+
   '</tr></thead><tbody>'+rows+'</tbody></table><table class="vxMarketScores"><caption>Projected scorelines</caption>'+
   '<thead><tr><th scope="col">Home</th><th scope="col">Score</th><th scope="col">Away</th></tr></thead><tbody>'+scores+'</tbody></table>'+
   '</div>';
 return {html,edition,stampTitle:Number.isNaN(+stamp)?'':stamp.toLocaleString()};
}
function vxHomeSetMarketTab(tab){
 if(!['teams','scores'].includes(tab))return;
 vxHomeMarketTab=tab;
 const el=document.querySelector('#vxDashMatches .vxHomeMarket');
 if(el){
  el.dataset.mktTab=tab;
  el.querySelectorAll('[data-vx-mt]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.vxMt===tab)));
 }
}
const VX_YT_HIGHLIGHT_SVG='<svg viewBox="0 0 24 18" aria-hidden="true"><rect width="24" height="17" y=".5" rx="4.2" fill="#FF0033"/><path d="M9.7 5.1 16.3 9l-6.6 3.9V5.1z" fill="#fff"/></svg>';
function vxDashYoutubeHighlight(f,teams,g){
 const h=teams.find(x=>+x.id===+f.team_h)?.name||'Home',a=teams.find(x=>+x.id===+f.team_a)?.name||'Away';
 const q=encodeURIComponent(h+' vs '+a+' GW'+g+' highlights Premier League goals');
 const label='Watch '+h+' vs '+a+' goal highlights on YouTube';
 return '<a class="vxDashYt" href="https://www.youtube.com/results?search_query='+q+'" target="_blank" rel="noopener noreferrer" aria-label="'+esc(label)+'" title="'+esc(label)+'">'+VX_YT_HIGHLIGHT_SVG+'</a>';
}
function vxFormatMarketDeadline(g,data,board){
 const iso=board?.deadline_time||data?.deadline_time||HOME.data?.events?.find(e=>+e.id===+g)?.deadline_time||vxDeadlineEvents.find(e=>+e.id===+g)?.deadline_time;
 if(iso){
   const dt=new Date(iso);
   if(!Number.isNaN(+dt)){
     const d=dt.toLocaleDateString(undefined,{month:'short',day:'numeric'});
     const t=dt.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit',hour12:false});
     return {label:'GW'+g+' Deadline '+d+', '+t,title:dt.toLocaleString()};
   }
 }
 const pub=board?.published_at?new Date(board.published_at):null;
 const pubDate=pub&&!Number.isNaN(+pub)?pub.toLocaleDateString(undefined,{month:'short',day:'numeric'}):'';
 return {label:pubDate?'GW'+g+' Deadline '+pubDate:'GW'+g+' Deadline',title:pub&&!Number.isNaN(+pub)?pub.toLocaleString():''};
}
function vxDashDrawMatches(){
 const root=document.getElementById('vxDashMatches');if(!root)return;
 const key=vxDashFixtureKey(),hit=vxDashFixtureCache.get(key),data=hit?.data;
 const g=data?.gameweek??(key==='current'?null:key),teams=data?.teams??[];
 const rows=(data?.fixtures??[]).slice().sort((a,b)=>String(a.kickoff_time||'9999').localeCompare(String(b.kickoff_time||'9999')));
 const next=!!data&&g===data.next_gameweek,current=!!data&&g===data.current_gameweek;
 const isPast=!!data&&Number.isInteger(g)&&Number.isInteger(data.current_gameweek)&&g<data.current_gameweek;
 const begun=f=>f.started===true||f.finished===true||f.finished_provisional===true;
 const groups=current?[
   ['Results',rows.filter(begun)],
   ['Still to Play',rows.filter(f=>!begun(f))]
 ]:[['',rows]];
 let day='',html='',editionLabel='',editionTitle='';
 if(next){
   const board=vxHomeMarketBoard(g,teams);
   html=board.html;
   const dl=vxFormatMarketDeadline(g,data,vxHomeMarketCache.get(g)?.data);
   editionLabel=dl.label;
   editionTitle=dl.title||board.stampTitle;
 }
 else for(const [label,fixtures] of groups){
  if(!fixtures.length)continue;
  day='';
  if(label)html+='<h4 class="vxDashFixtureGroup">'+label+'</h4>';
  for(const f of fixtures){const k=f.kickoff_time?new Date(f.kickoff_time):null,ok=k&&!Number.isNaN(+k),date=ok?k.toLocaleDateString(undefined,{weekday:'long',day:'numeric',month:'long'}):'Kickoff to be confirmed';
  if(day!==date){html+='<div class="vxDashDay">'+esc(date)+'</div>';day=date}
   const score=begun(f)&&f.team_h_score!=null&&f.team_a_score!=null?f.team_h_score+' – '+f.team_a_score:ok?k.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'}):'TBC',status=f.finished||f.finished_provisional?'FT':f.started?'LIVE':'';
   const kickoff=!status&&ok?'<time datetime="'+esc(f.kickoff_time)+'">'+esc(score)+'</time>':esc(score);
   const hasScore=f.team_h_score!=null&&f.team_a_score!=null;
   const showYt=(current&&begun(f))||(isPast&&(begun(f)||hasScore));
   const ytCell=showYt?vxDashYoutubeHighlight(f,teams,g):(current?'<span class="vxDashYtSpacer" aria-hidden="true"></span>':'');
   html+='<div class="vxDashMatch'+(ytCell?' has-yt':'')+'"><div class="vxDashMatchLine">'+ytCell+vxDashClub(f.team_h,teams)+'<span class="vxDashScore"><b>'+kickoff+'</b>'+(status?' <small>'+status+'</small>':'')+'</span>'+vxDashClub(f.team_a,teams)+'</div></div>';
  }
 }
 const heading=next?'Market Odds':g==null?'Premier League Fixtures':'GW '+g+' Fixtures';
 const editionHtml=(next&&editionLabel)?'<div class="vxDashEdition" title="'+esc(editionTitle)+'">'+esc(editionLabel)+'</div>':'';
 const blankDuringUpdate=(state.apiDowntime||state.apiUpdating||!!hit?.error||(!data&&vxDashFixturePending.has(key)))&&!(state.squad.length===15&&data?.fixtures?.length);
 const notice=blankDuringUpdate?'':(hit?.error&&!vxDashFixturePending.has(key)?'Fixtures unavailable. Refresh to retry.':data?'No published fixtures.':'');
 const stale=(!blankDuringUpdate&&data&&(data.stale||hit.error))?'<p class="vxDashNotice" role="status">Last available fixtures · live update delayed</p>':'';
 const bodyHtml=blankDuringUpdate?'<div class="vxDashMatchBlank" aria-label="Fixtures table loading"></div>':(html||'<p class="vxDashNotice" role="status">'+notice+'</p>');
 const markup='<div class="vxDashPanelHead"><div class="vxDashHeadStack"><h3>'+heading+'</h3>'+editionHtml+'</div><div class="vxDashPanelTools"><button type="button" class="btn" onclick="vxOpenFixtureBoard()" aria-label="Open fixture difficulty ratings">FDR</button><button type="button" class="btn" onclick="vxDashLoadMatches(true)">Refresh</button></div></div><div class="vxDashMatchList">'+stale+bodyHtml+'</div>';
 if(root._vxMarkup!==markup){root.innerHTML=markup;root._vxMarkup=markup}
 window.vxRenderTestBb?.();
}
let vxHomeVideoObserver=null;
function vxObserveHomeVideo(){
 const node=document.getElementById('homeVideo');
 vxHomeVideoObserver?.disconnect();
 if(!node)return;
 if(typeof IntersectionObserver==='undefined'){homeVideoFetch(false);return}
 vxHomeVideoObserver=new IntersectionObserver(entries=>{
   if(entries.some(e=>e.isIntersecting)){vxHomeVideoObserver.disconnect();homeVideoFetch(false)}
 },{rootMargin:'120px'});
 vxHomeVideoObserver.observe(node);
}
setInterval(()=>{
 if(document.visibilityState==='visible'&&document.querySelector('#pitch.active'))vxDashLoadMatches()
},15000);
window.addEventListener('vortex:live-updated',()=>{
 if(document.visibilityState==='visible'&&document.querySelector('#pitch.active'))vxDashLoadMatches()
});
function vxHomeOpenProfile(id,trigger){
 const g=vxDashSelected(),current=Number(state.gw);
 let player;
 if(g>current)player=vxDashFuture(g).ps.find(p=>+p.id===+id);
 else if(g<current){
  const row=vxDashHistory.get(String(state.managerId||'')+':'+g)?.players?.find(p=>+p.id===+id);
  if(row){const existing=mpProfilePlayer(id,'home');player=existing?{...existing,name:row.name||existing.name}:{...row,position:({1:'GK',2:'DEF',3:'MID',4:'FWD'})[row.type]||'?',team_short:row.team}}
 }else player=state.squad.find(p=>+p.id===+id);
 mpProfile(id,'home',{gw:g,player,trigger})
}
function vxDashCard(p,g,past,bench,cap,vice){
 const arm=+p.id===+cap?'C':+p.id===+vice?'V':'',v=past?p.points:mpProjected(p,g),pts=v==null?'—':past?String(v):Number(v).toFixed(1),fix=past?esc(p.team||'—'):sharedFixtureChip(p,g,'vxHomeFixture');
 const stHtml=typeof vxStatusIcon==='function'?vxStatusIcon(p,'is-card'):'';
 return '<button type="button" class="pCard" onclick="vxHomeOpenProfile('+Number(p.id)+',this)" aria-label="View player profile: '+esc(p.name||'Unavailable')+'">'+(arm?'<span class="arm">'+arm+'</span>':'')+'<div class="vxHomePortrait">'+badgeTag(p)+stHtml+imgTag(p,'photo')+'<span class="stat">'+esc(pts)+'</span></div><div class="nm">'+esc(p.name||'Unavailable')+'</div><div class="fix">'+fix+'</div>'+(bench?'<div class="benchLabel">'+esc(p.position)+'</div>':'')+'</button>'
}
// Home preview only: no mutation of official squad, planner draft or stored picks.
const vxDashOptimized=new Set();
function vxDashProjection(p,g){
 if(!p||p._fallback)return null;
 const value=mpProjected(p,g);
 return value!=null&&Number.isFinite(value)?value:null
}
function vxDashTotal(ps,star,bench,cap,chip,g){
 const by=new Map(ps.map(p=>[+p.id,p]));
 if(!tpLegalXi(star,ps)||bench.length!==4||new Set([...star,...bench].map(Number)).size!==15||[...star,...bench].some(id=>!by.has(+id))||!star.some(id=>+id===+cap))return null;
 const ids=[...star,cap,...(chip==='TC'?[cap]:[]),...(chip==='BB'?bench:[])];
 const vals=ids.map(id=>vxDashProjection(by.get(+id),g));
 return vals.some(v=>v==null)?null:vals.reduce((a,b)=>a+b,0)
}
function vxDashOptimizeXi(ps,g,chip=''){
 const by=new Map(ps.map(p=>[+p.id,p])),values=new Map(ps.map(p=>[+p.id,vxDashProjection(p,g)]));
 if(ps.length!==15||by.size!==15||[...values.values()].some(v=>v==null))return null;
 const order=(a,b)=>values.get(+b)-values.get(+a)||+a-+b;
 const groups=Object.fromEntries(['GK','DEF','MID','FWD'].map(pos=>[pos,ps.filter(p=>p.position===pos).map(p=>+p.id).sort(order)]));
 if(groups.GK.length!==2||groups.DEF.length!==5||groups.MID.length!==5||groups.FWD.length!==3)return null;
 let best=null;
 for(let d=3;d<=5;d++)for(let m=2;m<=5;m++){
  const f=10-d-m;if(f<1||f>3)continue;
  const star=[groups.GK[0],...groups.DEF.slice(0,d),...groups.MID.slice(0,m),...groups.FWD.slice(0,f)];
  const ranked=[...star].sort(order),cap=ranked[0],vice=ranked[1],chosen=new Set(star);
  const bench=[groups.GK[1],...ps.filter(p=>p.position!=='GK'&&!chosen.has(+p.id)).map(p=>+p.id).sort(order)];
  const score=vxDashTotal(ps,star,bench,cap,chip,g),xi=star.reduce((sum,id)=>sum+values.get(id),0);
  if(score==null)continue;
  if(!best||score>best.score+1e-9||(Math.abs(score-best.score)<=1e-9&&xi>best.xi+1e-9))best={star,bench,cap,vice,score,xi};
 }
 return best
}
function vxDashFuture(g){
 const plan=typeof MP!=='undefined'&&MP.key===mpKey()&&MP.loadedGw===state.gw?(MP.weeks||[]).find(w=>+w.gw===g&&w.valid):null,line=currentLineup(),ps=plan?.players||state.squad;
 const star=(plan?.star||(line.starters||[]).map(p=>p.id)).map(Number),bench=(plan?.bench||(line.bench||[]).map(p=>p.id)).map(Number),cap=Number(plan?.cap||capId()),vice=Number(plan?.vice||viceId()),chip=plan?.chip||'';
 const key=JSON.stringify([String(state.managerId||''),Number(state.gw),g,ps.map(p=>+p.id).sort((a,b)=>a-b),star,bench,cap,vice,chip]);
 return {plan,ps,star,bench,cap,vice,chip,key}
}
function vxDashOptimize(reset=false){
 const g=vxDashSelected();if(g<=Number(state.gw))return;
 const base=vxDashFuture(g);
 if(reset)vxDashOptimized.delete(base.key);
 else{
  if(!vxDashOptimizeXi(base.ps,g,base.chip)){toast('Complete gameweek projections required to optimize');return}
  if(vxDashOptimized.size>=76)vxDashOptimized.clear();
  vxDashOptimized.add(base.key)
 }
 vxDashPaint();
 document.querySelector('#vxDashOther '+(reset?'.vxFutureReset':'.vxFutureOptimize'))?.focus({preventScroll:true})
}
function vxDashPitch(ps,star,bench,g,past,cap,vice,note,future=null){
 const by=new Map(ps.map(p=>[+p.id,p])),cards=(ids,b)=>ids.map(id=>by.get(+id)).filter(Boolean).map(p=>vxDashCard(p,g,past,b,cap,vice)).join('');
 const header=future?'<div class="sectionHead pitchHead vxFutureHeading"><h2>Starting XI</h2><div class="tools vxHomeResetTools"><button type="button" class="iconBtn vxHomeReset vxFutureOptimize" onclick="vxDashOptimize()" '+(future.available?'':'disabled')+' aria-pressed="'+future.optimized+'">Optimize</button><button type="button" class="iconBtn vxHomeReset vxFutureReset" onclick="vxDashOptimize(true)">Reset</button></div></div><div class="tiny vxFutureNote" role="status">'+esc(note)+'</div>':'<div class="sectionHead"><h2>GW'+g+' Squad</h2><span class="tiny">'+esc(note)+'</span></div>';
 const badge=future?'<div class="vxFuturePoints" aria-label="Total projected points" title="'+esc('GW'+g+' projection including captaincy'+(future.chip?' · '+future.chip:'')+'; before transfer hits')+'"><small>TOTAL xPts</small><b>'+esc(mpFmt(future.score))+'</b></div>':'';
 return header+'<div class="pitchWrap">'+badge+'<div class="centreCircle"></div><div class="boxTop"></div><div class="boxBottom"></div><div class="goalTop"></div><div class="goalBottom"></div><div class="pitchRows">'+['GK','DEF','MID','FWD'].map(pos=>'<div class="pitchRow">'+cards(star.filter(id=>by.get(+id)?.position===pos),false)+'</div>').join('')+'</div></div><div class="benchBox"><h3 class="vxHomeBench">Substitutes</h3><div class="benchRow">'+cards(bench,true)+'</div></div>'
}
function vxStudioSetMobile(tab){
 if(!['pitch','next5','fixtures'].includes(tab))return;
 vxStudioMobileTab=tab;
 const shell=document.querySelector('#pitch .vxStudioShell');
 if(shell)shell.dataset.mobileStage=tab;
 document.querySelectorAll('#pitch [data-vx-mtab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.vxMtab===tab)));
 if(tab==='next5')vxRenderNextFive();
 if(tab==='fixtures')window.vxRenderTestBb?.();
 requestAnimationFrame(()=>{if(typeof vxFitNames==='function')vxFitNames()});
}
function vxStudioSetRight(tab){
 if(!['next5','fixtures'].includes(tab))return;
 vxStudioRightTab=tab;
 try{localStorage.setItem('vortex_studio_rtab',tab)}catch(_){}
 const panel=document.querySelector('#pitch .vxRightPanel');
 if(panel)panel.dataset.rightTab=tab;
 document.querySelectorAll('#pitch [data-vx-rtab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.vxRtab===tab)));
 if(tab==='next5')vxRenderNextFive();
 if(tab==='fixtures')window.vxRenderTestBb?.();
}
function vxStudioActiveLineup(){
 const g=vxDashSelected(),current=Number(state.gw)||1;
 if(g>current){
  const f=vxDashFuture(g),by=new Map(f.ps.map(p=>[+p.id,p]));
  const opt=vxDashOptimizeXi(f.ps,g,f.chip),optimized=!!opt&&vxDashOptimized.has(f.key);
  const star=(optimized?opt.star:f.star).map(id=>by.get(+id)).filter(Boolean);
  const bench=(optimized?opt.bench:f.bench).map(id=>by.get(+id)).filter(Boolean);
  return {starters:star,bench,cap:optimized?opt.cap:f.cap,vice:optimized?opt.vice:f.vice,gw:g,past:false};
 }
 if(g<current){
  const d=vxDashHistory.get(String(state.managerId||'')+':'+g);
  if(d?.players?.length){
   const ps=d.players.map(p=>{const existing=mpProfilePlayer(p.id,'home');return {...(existing||{}),...p,position:({1:'GK',2:'DEF',3:'MID',4:'FWD'})[p.type]||existing?.position||'?',team_short:p.team||existing?.team_short}});
   return {starters:ps.filter(p=>+p.position<=11||ps.indexOf(p)<11).slice(0,11),bench:ps.slice(11),cap:ps.find(p=>p.is_captain)?.id||0,vice:ps.find(p=>p.is_vice)?.id||0,gw:g,past:true};
  }
 }
 const L=currentLineup();
 return {starters:L.starters||[],bench:L.bench||[],cap:capId(),vice:viceId(),gw:current,past:false};
}
function vxStudioStepSpot(dir){
 const {starters,bench}=vxStudioActiveLineup();
 const all=[...starters,...bench];if(!all.length)return;
 const idx=all.findIndex(p=>+p.id===+vxSpotPlayerId);
 const next=all[((idx>=0?idx:0)+dir+all.length)%all.length];
 if(next){vxSpotPlayerId=+next.id;vxRenderSpotlight();}
}
function vxRenderStudioDeadline(now=Date.now()){
 const box=document.getElementById('vxStudioDeadline');if(!box)return;
 let next=now-vxDeadlineFetched<1800000?vxDeadlineNext(vxDeadlineEvents,now):null;
 if(!next&&Array.isArray(HOME.data?.events)){next=vxDeadlineNext(HOME.data.events,now)}
 if(!next){
  const g=vxInsightsWeek()||Number(state.gw)||1;
  box.innerHTML='<span class="vxDlWhen">GW '+esc(g)+' DEADLINE</span><span class="vxDlClock">—</span>';
  return;
 }
 const dt=new Date(next.at);
 const day=dt.toLocaleDateString(undefined,{weekday:'short',day:'numeric',month:'short'}).toUpperCase();
 const hm=dt.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit',hour12:false}).toUpperCase();
 const diff=Math.max(0,Math.ceil((next.at-now)/1000)),days=Math.floor(diff/86400),hrs=Math.floor((diff%86400)/3600),mins=Math.floor((diff%3600)/60),secs=diff%60;
 const fmt=n=>String(n).padStart(2,'0');
 const clock=days>0?(days+'D '+fmt(hrs)+'H'):(fmt(hrs)+':'+fmt(mins)+':'+fmt(secs));
 const markup='<span class="vxDlWhen">GW '+next.id+' · '+esc(day)+' · '+esc(hm)+'</span><span class="vxDlClock">'+esc(clock)+'</span>';
 if(box._vxMarkup!==markup){box.innerHTML=markup;box._vxMarkup=markup}
}
function vxRenderSpotlight(){
 const root=document.getElementById('vxHomeSpotlight');if(!root)return;
 const {starters,bench,cap,vice,gw,past}=vxStudioActiveLineup();
 const all=[...starters,...bench];
 if(!all.length){const empty='<div class="vxSpotEmpty">Sync Manager ID to inspect players</div>';if(root._vxMarkup!==empty){root.innerHTML=empty;root._vxMarkup=empty}return}
 const p=all.find(x=>+x.id===+vxSpotPlayerId)||all.find(x=>+x.id===+cap)||starters[0]||all[0];
 vxSpotPlayerId=+p.id;
 const role=+p.id===+cap?'C':+p.id===+vice?'V':'';
 const fx=sharedFixtureWeek(p,gw)?.fixtures?.[0];
 let fxLabel=fx?fx.opp_short+' ('+(fx.home?'H':'A')+')':(playerFixture(p)||'—');
 let fxHtml=esc(fxLabel);
 if(window.VX_HOME_FIX_3){
  let oppShort='';
  if(fx&&fx.opp_short){
   oppShort=String(fx.opp_short).trim().toUpperCase();
   fxLabel=oppShort+'['+(fx.home?'H':'A')+']';
  }else if(fxLabel&&fxLabel!=='—'){
   const m=String(fxLabel).trim().match(/^([A-Za-z]{2,4})\s*\(?([HAha])\)?$/);
   if(m){oppShort=m[1].toUpperCase();fxLabel=oppShort+'['+m[2].toUpperCase()+']';}
  }
  let fxLogo='';
  if(oppShort){
   const ct=(state.catalog?.teams||[]).find(x=>String(x.short_name||'').toUpperCase()===oppShort);
   const bt=(Array.isArray(HOME.data?.teams)?HOME.data.teams.find(x=>String(x.short_name||'').toUpperCase()===oppShort):null);
   const urls=(ct?.badge_urls?.length?[...ct.badge_urls]:[]);
   if(bt?.code)urls.push('/crest/'+encodeURIComponent(bt.code)+'.png');
   if(urls.length){
    const chain=urls.map(u=>"'"+String(u).replaceAll("'","%27")+"'").join(',');
    fxLogo='<img class="vxSpotFxLogo" src="'+esc(urls[0])+'" alt="'+esc(oppShort)+' logo" onerror="imgFallback(this,['+chain+'],\''+esc(oppShort)+'\',1)">';
   }
  }
  fxHtml=fxLogo+'<span>'+esc(fxLabel)+'</span>';
 }
 const ownVal=p.selected_by_percent!=null&&p.selected_by_percent!==''?Number(p.selected_by_percent).toFixed(1)+'%':'—';
 const li=!past&&gw===Number(state.gw)?liveInfo(p):null;
 const ptsLbl=past||li&&state.liveStarted?'Pts':'xPts';
 const ptsVal=past?(p.points??'—'):li&&state.liveStarted?String(li.pts+(li.pbonus||0)):((mpProjected(p,gw)??p.next_xpts)!=null?Number(mpProjected(p,gw)??p.next_xpts).toFixed(1):'—');
 const stInline=typeof vxStatusIcon==='function'?vxStatusIcon(p):'';
 let extraStats='';
 if(window.VX_HOME_REDESIGN){
  const bootEl=(Array.isArray(HOME.data?.elements)?HOME.data.elements.find(e=>+e.id===+p.id):null)||p;
  const posKey=String(p.position||'').toUpperCase();
  const fmtDec=v=>{const n=Number(v);return v!=null&&v!==''&&Number.isFinite(n)?n.toFixed(2):'—'};
  const fmtInt=v=>{const n=Number(v);return v!=null&&v!==''&&Number.isFinite(n)?String(Math.round(n)):'—'};
  if(posKey==='GK'||Number(bootEl.element_type)===1){
   extraStats='<div class="vxSpotExtra"><small>Saves</small><b>'+esc(fmtInt(bootEl.saves))+'</b></div><div class="vxSpotExtra"><small>CS</small><b>'+esc(fmtInt(bootEl.clean_sheets))+'</b></div>';
  }else if(posKey==='DEF'||Number(bootEl.element_type)===2){
   extraStats='<div class="vxSpotExtra"><small>DEFCON</small><b>'+esc(fmtInt(bootEl.defensive_contribution))+'</b></div><div class="vxSpotExtra"><small>CS</small><b>'+esc(fmtInt(bootEl.clean_sheets))+'</b></div>';
  }else{
   const per90=(direct,total)=>{
    const d=Number(direct);
    if(direct!=null&&direct!==''&&Number.isFinite(d))return d;
    if(!window.VX_HOME_FIX_1)return null;
    const t=Number(total),m=Number(bootEl.minutes);
    return total!=null&&total!==''&&Number.isFinite(t)&&Number.isFinite(m)&&m>0?(t*90/m):null;
   };
   const xg90=per90(bootEl.expected_goals_per_90,bootEl.expected_goals);
   const xa90=per90(bootEl.expected_assists_per_90,bootEl.expected_assists);
   extraStats='<div class="vxSpotExtra"><small>xG/90</small><b>'+esc(fmtDec(xg90))+'</b></div><div class="vxSpotExtra"><small>xA/90</small><b>'+esc(fmtDec(xa90))+'</b></div>';
  }
 }
 const markup='<div class="vxSpotStage"><div class="vxSpotNav"><button type="button" class="vxSpotStep" onclick="vxStudioStepSpot(-1)" aria-label="Previous player">‹</button><button type="button" class="vxSpotStep" onclick="vxStudioStepSpot(1)" aria-label="Next player">›</button></div><span class="vxSpotPos">'+esc(p.position||'MID')+'</span><button type="button" class="vxSpotImgBtn" onclick="vxHomeOpenProfile('+Number(p.id)+',this)" aria-label="Open player profile">'+imgTag(p,'vxSpotPhoto')+'</button><span class="vxSpotBadge">'+badgeTag(p)+'</span></div><div class="vxSpotBody"><button type="button" class="vxSpotName" onclick="vxHomeOpenProfile('+Number(p.id)+',this)"><span>'+stInline+esc(p.name||'Player')+'</span>'+(role?'<b class="vxSpotRole">'+role+'</b>':'')+'</button><div class="vxSpotStats"><div><small>Fixture</small><b'+(window.VX_HOME_FIX_3?' class="vxSpotFx"':'')+'>'+fxHtml+'</b></div><div><small>Price</small><b>'+esc(p.price_tenths?money(p.price_tenths):'—')+'</b></div><div><small>Picked</small><b>'+esc(ownVal)+'</b></div><div><small>'+ptsLbl+'</small><b>'+esc(ptsVal)+'</b></div>'+extraStats+'</div></div>';
 if(root._vxMarkup!==markup){
  const activeEl=document.activeElement;
  const fSel=root.contains(activeEl)?(activeEl.classList.contains('vxSpotName')?'.vxSpotName':activeEl.classList.contains('vxSpotImgBtn')?'.vxSpotImgBtn':''):'';
  root.innerHTML=markup;root._vxMarkup=markup;
  if(fSel)root.querySelector(fSel)?.focus({preventScroll:true});
 }
}
let vxStudioMatrixWait=false;
function vxRenderNextFive(){
 const root=document.getElementById('vxHomeNextFive');if(!root)return;
 const {starters,bench}=vxStudioActiveLineup();
 const matrix=state.teamMatrix||HOME.tm;
 if(!matrix&&!vxStudioMatrixWait){
  vxStudioMatrixWait=true;
  ensureTeamMatrix(false).then(d=>{if(d){state.teamMatrix=d;HOME.tm=d;vxRenderNextFive()}}).catch(()=>{}).finally(()=>{vxStudioMatrixWait=false});
 }
 const sampleWeeks=(matrix?.teams?.[0]?.weeks||starters[0]?.weeks||[]).slice(0,5);
 let gws=sampleWeeks.map(w=>Number(w.gw)).filter(n=>Number.isInteger(n));
 if(!gws.length){
  const base=Math.max(1,Math.min(34,Number(state.gw)||17));
  gws=[0,1,2,3,4].map(i=>base+i);
 }
 if(!starters.length){
  root.innerHTML='<div class="vxN5Head"><span>Player · £</span><div class="vxN5Gws">'+gws.map(g=>'<span>'+g+'</span>').join('')+'</div></div><div class="vxN5List vxN5Blank" aria-label="Squad fixtures table"></div>';
  return;
 }
 const posOrder={GK:1,DEF:2,MID:3,FWD:4};
 const xi=[...starters].sort((a,b)=>(posOrder[a.position]||9)-(posOrder[b.position]||9));
 const cell=(p,gw)=>{
  const w=sharedFixtureWeek(p,gw),fs=w?.fixtures||[];
  if(!fs.length)return '<span class="vxN5Cell blank">—</span>';
  const f=fs[0],v=vortexMetricRound(f.fdr,1);
  const band=v===null?'unknown':v<=2.6?'green':v<=3.5?'cyan':v<=4?'grey':'red';
  const extra=fs.length>1?'+':'';
  return '<span class="vxN5Cell '+band+'" title="GW'+gw+' FDR '+(v??'—')+'"><b>'+esc(f.opp_short)+extra+'</b><small>'+(f.home?'(H)':'(A)')+'</small></span>';
 };
 const row=(p,idx)=>{
  const pos=String(p.position||'MID').toUpperCase();
  const posCls='is-'+pos.toLowerCase();
  const priceStr=p.price_tenths!=null?'£'+(Number(p.price_tenths)/10).toFixed(1)+'m':'—';
  const stHtml=typeof vxStatusIcon==='function'?vxStatusIcon(p):'';
  const zebraCls=idx%2===0?' is-even':'';
  return '<button type="button" class="vxN5Row'+zebraCls+'" onclick="vxHomeOpenProfile('+Number(p.id)+',this)"><span class="vxN5Player"><span class="vxN5Pmeta"><span class="vxN5Pname">'+stHtml+'<b>'+esc(p.name)+'</b></span><span class="vxN5Psub"><span class="vx-pos-tag '+posCls+'">'+esc(pos)+'</span><span> · '+esc(priceStr)+'</span></span></span>'+badgeTag(p)+'</span>'+gws.map(gw=>cell(p,gw)).join('')+'</button>';
 };
 root.innerHTML='<div class="vxN5Head"><span>Player · £</span><div class="vxN5Gws">'+gws.map(g=>'<span>'+g+'</span>').join('')+'</div></div><div class="vxN5List">'+xi.map((p,i)=>row(p,i)).join('')+'<div class="vxN5Divider"><span>Bench</span></div>'+bench.map((p,i)=>row(p,i)).join('')+'</div>';
}
function vxRenderStudio(){
 const shell=document.querySelector('#pitch .vxStudioShell');
 const effRight=vxStudioRightTab;
 if(shell){
  shell.dataset.mobileStage=vxStudioMobileTab;
  shell.querySelectorAll('[data-vx-mtab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.vxMtab===vxStudioMobileTab)));
  const rpanel=shell.querySelector('.vxRightPanel');
  if(rpanel){
   rpanel.dataset.rightTab=effRight;
   rpanel.querySelectorAll('[data-vx-rtab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.vxRtab===effRight)));
  }
 }
 vxRenderStudioDeadline();
 vxRenderSpotlight();
 vxRenderNextFive();
}
function vxDashPaint(){
 const root=document.getElementById('pitch'),title=document.getElementById('vxDashGw'),summary=root?.querySelector('.vxHomeTop .scorebar'),squad=root?.querySelector('.homeSquad'),view=document.getElementById('vxDashOther');if(!title||!summary||!squad||!view)return;
 const current=Number(state.gw)||1,[lo,hi]=vxDashBounds(),g=Math.max(lo,Math.min(hi,vxDashSelected())),was=squad.dataset.vxDashWeek;
 vxDashWeek=g===current?null:g;title.textContent='GW '+g;
 const chips=root.querySelector('.vxHomeChipStrip');if(chips){const focused=chips.contains(document.activeElement)?document.activeElement.dataset.chip:null;chips.outerHTML=vxHomeChipBar(g);if(focused)root.querySelector('.vxHomeChipStrip [data-chip="'+focused+'"]:not(:disabled)')?.focus({preventScroll:true})}
 for(const b of root.querySelectorAll('[data-vx-gw-step]'))b.disabled=+b.dataset.vxGwStep<0?g<=lo:g>=hi;
 const account=squad.querySelector('.vxHomeManager'),accountFocused=!!account?.contains(document.activeElement);
 squad.dataset.vxDashWeek=g===current?'current':'other';
 if(g===current){view._vxHistoryKey=null;if(was==='other'){const tmp=document.createElement('template');tmp.innerHTML=topSummary();summary.innerHTML=tmp.content.querySelector('.scorebar').innerHTML}view.innerHTML=''}
 else if(g<current){
  const mid=String(state.managerId||''),key=mid+':'+g,d=vxDashHistory.get(key),row=String(state.entry?.id||'')===mid?state.history?.current?.find(x=>+x.event===g):null;
  summary.innerHTML=vxDashMetric(d?.live_net,'NET PTS','Published GW net points')+vxDashMetric(row?.total_points,'TOTAL')+vxDashMetric(row?.bank==null?null:money(row.bank),'BANK')+vxDashMetric(row?.overall_rank?'#'+Number(row.overall_rank).toLocaleString():null,'RANK')+vxDashMetric(null,'FT','Historical private balance unavailable');
  if(d){const star=d.players.filter(p=>+p.position<=11).map(p=>p.id),bench=d.players.filter(p=>+p.position>11).map(p=>p.id),ps=d.players.map(p=>({...p,position:({1:'GK',2:'DEF',3:'MID',4:'FWD'})[p.type]||'?',team_short:p.team}));const markup=vxDashPitch(ps,star,bench,g,true,ps.find(p=>p.is_captain)?.id,ps.find(p=>p.is_vice)?.id,(vxHomeChipCode(d.chip)?vxHomeChipCode(d.chip)+' · ':'')+'Published picks · read-only');if(view._vxHistoryKey!==key||view._vxHistoryMarkup!==markup||!view.querySelector('.pitchWrap')){view.innerHTML=markup;view._vxHistoryKey=key;view._vxHistoryMarkup=markup}}
  else{
   const notice=!mid?'Enter your Manager ID to see past squads.':!vxDashCanLoadHistory(mid,g)?'No published squad for this gameweek.':
     vxDashHistory.has(key)?'Published squad unavailable. <button class="btn" onclick="vxDashRetry()">Retry</button>':'Loading published squad…';
   view.innerHTML='<p class="tiny vxDashNotice" role="status">'+notice+'</p>';vxDashLoadHistory(g)
  }
 }else{
  view._vxHistoryKey=null;
  const base=vxDashFuture(g),{plan,ps,chip}=base,opt=vxDashOptimizeXi(ps,g,chip),optimized=!!opt&&vxDashOptimized.has(base.key),{star,bench,cap,vice}=optimized?opt:base;
  const score=vxDashTotal(ps,star,bench,cap,chip,g),hits=plan?Math.max(0,Number(plan.hits)||0)*4:0,net=score==null?null:score-hits;
  summary.innerHTML=vxDashMetric(net==null?null:mpFmt(net),hits?'xPTS NET':'xPTS','Projected points including captain'+(hits?' less '+hits+' transfer-hit points':''))+vxDashMetric(null,'TOTAL')+vxDashMetric(money(plan?plan.bank:state.bank),'BANK','Projected bank')+vxDashMetric(null,'RANK')+vxDashMetric(plan?.remainingFt??(g===current+1?vxHomeFt(g).value:null),'FT','Estimated or saved allowance');
  const note=optimized?'Optimized XI · preview only':(plan?'Saved plan · projected':'Current squad carried forward · projected')+(opt?'':' · incomplete projections');
  view.innerHTML=ps.length===15?vxDashPitch(ps,star,bench,g,false,cap,vice,note,{score,chip,available:!!opt,optimized}):'<p class="tiny vxDashNotice">Connect a full squad to view projections.</p>'
 }
 vxHomeMountManager(account,squad,view,g!==current,accountFocused);
 vxHomeChipCloseControl(squad,view,g,current);
 if(typeof vxTrackContext==='function'&&typeof vxTrackPaint==='function'){const ctx=vxTrackContext();if(ctx)vxTrackPaint(ctx)}
 vxDashDrawMatches();vxDashLoadMatches();vxRenderStudio();
}
document.addEventListener('pointerenter',e=>{
 const card=e.target?.closest?.('#pitch .homeSquad .pCard');if(!card||window.innerWidth<1120)return;
 const m=(card.getAttribute('onclick')||'').match(/(\d+)/);if(!m)return;
 const id=Number(m[1]);if(id&&id!==vxSpotPlayerId){vxSpotPlayerId=id;vxRenderSpotlight()}
},true);

"""
DASH_CSS = r"""

body:has(#fixtureinsights.active) .shell{max-width:1600px!important}
#fixtureinsights{--vx-insight-type:clamp(13px,1vw,16px);--vx-insight-accent:var(--vx-accent,#5ddce7);min-width:0;font-family:var(--vx-font,Inter,system-ui,sans-serif);font-size:var(--vx-insight-type);font-variant-numeric:tabular-nums}
#fixtureinsights #vxInsightsTitle{margin:12px 0 8px;font-size:clamp(20px,2.3vw,28px);line-height:1.2}
#fixtureinsights .vxInsightCards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:0 0 16px;align-items:stretch}
#fixtureinsights .vxInsightCardPicker{display:none}
#fixtureinsights .vxInsightCards>section{min-width:0;display:flex}
#fixtureinsights .vxInsightCards .hp{background:var(--panel);border:1px solid var(--line);border-radius:13px;overflow:hidden;display:flex;flex-direction:column;width:100%;min-width:0;margin:0}
#fixtureinsights .vxInsightHead,#fixtureinsights .vxInsightCards .hpHead{display:flex;align-items:center;justify-content:space-between;gap:6px;min-height:58px;padding:10px 12px;background:var(--panel);border-bottom:1px solid var(--line)}
#fixtureinsights .vxInsightCards h3{margin:0;color:var(--text);font:800 clamp(16px,1.3vw,20px)/1.22 var(--vx-font,Inter,system-ui,sans-serif);letter-spacing:0;text-transform:none}
#fixtureinsights .vxInsightCards :is(button,b,small,td,th){font-family:inherit}
#fixtureinsights .vxInsightTabs{display:flex;gap:4px;align-items:center;min-width:0}
#fixtureinsights .vxInsightTabs button{border:1px solid var(--line);background:var(--panel);color:var(--text);flex:none;border-radius:999px;padding:5px 8px;min-height:32px;white-space:nowrap;font-size:var(--vx-insight-type);font-weight:750}
#fixtureinsights .vxInsightTabs button[aria-pressed=true]{background:#087d82;border-color:#087d82;color:#fff}
#fixtureinsights .vxInsightMetricTabs{overflow-x:auto;padding:6px 10px;border-bottom:1px solid var(--line);scrollbar-width:thin}
#fixtureinsights .vxInsightRanked{list-style:none;margin:0;padding:0}
#fixtureinsights .vxInsightRanked li{display:grid;grid-template-columns:1.7em minmax(0,1fr) auto;column-gap:6px;row-gap:4px;align-items:center;min-height:58px;padding:6px 10px;border-bottom:1px solid var(--line)}
#fixtureinsights .vxInsightRank{color:var(--muted);text-align:center;font-weight:750}
#fixtureinsights .vxInsightIdentity{display:flex;align-items:center;gap:7px;min-width:0;text-align:left}
#fixtureinsights .vxInsightIdentity>img{width:34px;height:38px;flex:none;border-radius:9px;background:var(--panel2);object-fit:cover}
#fixtureinsights .vxInsightIdentity>div{min-width:0}
#fixtureinsights .vxInsightIdentity b{display:block;overflow-wrap:anywhere;color:var(--vx-insight-accent);font-size:var(--vx-insight-type);line-height:1.2}
#fixtureinsights .vxInsightIdentity span{display:flex;align-items:center;gap:4px;color:var(--muted);font-size:var(--vx-insight-type);line-height:1.2}
#fixtureinsights .vxInsightIdentity span img{width:14px;height:14px;object-fit:contain}
#fixtureinsights .vxInsightValue{text-align:right;white-space:nowrap;color:var(--text);line-height:1.2}
#fixtureinsights .vxInsightValue span{display:block;color:var(--muted)}
#fixtureinsights .vxInsightBar{grid-column:2/-1;height:4px;border-radius:99px;background:var(--panel2);overflow:hidden}
#fixtureinsights .vxInsightBar i{display:block;height:100%;border-radius:inherit;background:#3885f5}
#fixtureinsights #homePrice .vxInsightBar i{background:#20a57b}
#fixtureinsights .vxInsightFoot{margin-top:auto;padding:10px 12px}
#fixtureinsights .vxInsightLink{border:0;background:none;padding:0;min-height:32px;color:var(--vx-insight-accent);font-size:var(--vx-insight-type);font-weight:750;text-align:left}
#fixtureinsights .vxInsightEmpty{padding:14px 12px;color:var(--muted)}
#fixtureinsights .vxInsightCards .vxHomeScroll{max-height:none;overflow:visible}
#fixtureinsights .vxInsightStatTable{width:100%;min-width:0;table-layout:auto;border-collapse:collapse;font-size:var(--vx-insight-type)}
#fixtureinsights .vxInsightStatTable :is(th,td){width:1%;padding:4px 5px;border-bottom:1px solid var(--line);font-size:var(--vx-insight-type);text-align:right;white-space:nowrap}
#fixtureinsights .vxInsightStatTable :is(th,td):first-child{width:auto;text-align:left;padding-left:8px;padding-right:6px}
#fixtureinsights .vxInsightStatTable td:first-child .vxInsightBar{margin:4px 0 0 1.8em}
#fixtureinsights .vxInsightStatTable th button{padding:0;border:0;background:transparent;color:var(--text);font-size:var(--vx-insight-type);font-weight:750;min-height:29px}
#fixtureinsights .vxTransferPlayer{display:flex;align-items:center;gap:4px}
#fixtureinsights .vxTransferPlayer>.vxInsightRank{flex:0 0 1.5em}
#fixtureinsights .vxInsightCards .vxPager{margin-top:auto}
#fixtureinsights #vxInsightsFdr{display:flex;flex-direction:column;min-width:0;padding:0;overflow:hidden;margin:0;scroll-margin-top:86px}
#fixtureinsights .vxDashPanelHead{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;padding:6px 12px;min-height:44px}
#fixtureinsights .vxDashPanelHead h3{margin:0;text-align:center;text-transform:uppercase;font-size:clamp(18px,2.1vw,25px);font-weight:900;letter-spacing:.06em;line-height:1.1;background:linear-gradient(92deg,#38bdf8 0%,#a78bfa 50%,#34d399 100%);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
#fixtureinsights .vxDashPanelTools{display:flex;align-items:center;justify-content:flex-end;gap:6px;justify-self:end}
#fixtureinsights .vxDashPanelHead .btn,#fixtureinsights .vxDashFdrControls select{min-height:32px;font-size:13px}
#fixtureinsights .vxDashFdrControls{display:flex;align-items:center;gap:10px;padding:6px 12px;background:var(--panel);border-bottom:1px solid var(--line);font-size:13px;font-weight:700}
#fixtureinsights .vxDashFdrControls select{min-width:0;max-width:100%;padding:4px 26px 4px 8px;color:var(--text);background:var(--panel2);border:1px solid var(--line);border-radius:8px;font-family:inherit}
#fixtureinsights .vxDashCalendarScroll{min-width:0;overflow-x:auto;overscroll-behavior-x:contain;background:#0B101D;color:#F8FAFC}
#fixtureinsights .vxDashCalendarScroll:focus-visible,#fixtureinsights :is(button,select,summary):focus-visible{outline:2px solid #70dbe8;outline-offset:-2px}
#fixtureinsights :is(.rolling-grid,.date-grid){width:100%;min-width:0;border-collapse:separate;border-spacing:3px;text-align:center;font:600 14px/1.15 var(--vx-font,system-ui,sans-serif);font-variant-numeric:tabular-nums;counter-reset:club-rank;table-layout:fixed}
#fixtureinsights :is(.rolling-grid,.date-grid) [hidden]{display:none!important}
#fixtureinsights :is(.rolling-grid,.date-grid) thead{position:sticky;top:0;z-index:3;background:#0B101D}
#fixtureinsights :is(.rolling-grid,.date-grid) th{padding:4px 3px;background:#0D1322;color:#94A3B8;border-radius:6px}
#fixtureinsights :is(.rolling-grid,.date-grid) th.avg{background:#0D1322;color:#F5C451}
#fixtureinsights :is(.rolling-grid,.date-grid) th button[data-sort]{display:block;width:100%;min-height:28px;padding:2px;color:inherit;background:none;border:0;font:600 12px/1.15 var(--vx-font,system-ui,sans-serif);cursor:pointer;text-transform:none}
#fixtureinsights :is(.rolling-grid,.date-grid) button[data-direction=asc]::after{content:' ↑';color:#F5C451}
#fixtureinsights :is(.rolling-grid,.date-grid) button[data-direction=desc]::after{content:' ↓';color:#F5C451}
#fixtureinsights :is(.rolling-grid,.date-grid) tbody tr{counter-increment:club-rank;height:var(--vx-fdr-row-min,34px)}
#fixtureinsights :is(.rolling-grid,.date-grid) .team{position:sticky;left:0;z-index:2;padding:3px 8px;text-align:left;background:#0E1525;color:#F8FAFC;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border-radius:6px}
#fixtureinsights :is(.rolling-grid,.date-grid) tbody tr:nth-child(even) .team{background:#141D30}
#fixtureinsights :is(.rolling-grid,.date-grid) .team img{width:20px;height:20px;object-fit:contain;vertical-align:middle;margin:0 6px 0 2px}
#fixtureinsights :is(.rolling-grid,.date-grid) .rank{color:#94A3B8;margin-right:5px;font-size:11.5px}
#fixtureinsights :is(.rolling-grid,.date-grid) .rank::before{content:counter(club-rank,decimal-leading-zero)}
#fixtureinsights :is(.rolling-grid,.date-grid) td{padding:0;vertical-align:middle}
#fixtureinsights :is(.rolling-grid,.date-grid) :is(.avg,.blank){font-weight:700;border-radius:6px}
#fixtureinsights :is(.rolling-grid,.date-grid) .blank{background:#141D30;color:#64748B}
#fixtureinsights :is(.rolling-grid,.date-grid) :is(.fixture,.number){display:flex;align-items:center;justify-content:center;box-sizing:border-box;width:100%;min-height:var(--vx-fdr-row-min,34px);padding:2px 4px;border:0;border-radius:6px;font:700 13.5px/1.1 var(--vx-font,system-ui,sans-serif);font-variant-numeric:tabular-nums}
#fixtureinsights :is(.rolling-grid,.date-grid) .fixture{flex-direction:column;white-space:nowrap;gap:1px}
#fixtureinsights :is(.rolling-grid,.date-grid) .fixture b{font-size:11.5px}
#fixtureinsights :is(.rolling-grid,.date-grid) .fixture:focus-visible{outline:3px solid #111827;outline-offset:-3px;box-shadow:inset 0 0 0 5px #fff}
#fixtureinsights :is(.rolling-grid,.date-grid) .fixture+.fixture,#fixtureinsights :is(.rolling-grid,.date-grid) .number+.number{margin-top:2px}
/* Reference-matched 4-tier FDR palette. */
:is(#fixtureinsights .rolling-grid,#fixtureinsights .date-grid,#pitch .vxFdrBands) .green{background:#20C967;color:#06130C}
:is(#fixtureinsights .rolling-grid,#fixtureinsights .date-grid,#pitch .vxFdrBands) .cyan{background:#35BFF2;color:#061320}
:is(#fixtureinsights .rolling-grid,#fixtureinsights .date-grid,#pitch .vxFdrBands) .grey{background:#2D3C56;color:#F8FAFC}
:is(#fixtureinsights .rolling-grid,#fixtureinsights .date-grid,#pitch .vxFdrBands) .red{background:#DA2C49;color:#FFFFFF}
:is(#fixtureinsights .rolling-grid,#fixtureinsights .date-grid,#pitch .vxFdrBands) .unknown{background:#1A2438;color:#94A3B8}
#fixtureinsights .vxSubSortBar{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1px}
#fixtureinsights .vxSubSortBar button{min-height:22px!important;font-size:10px!important;padding:1px!important}
#fixtureinsights .vxFxCard{display:flex;flex-direction:column;gap:1px;border-radius:4px;overflow:hidden}
#fixtureinsights .vxFxCard+.vxFxCard{margin-top:2px}
#fixtureinsights .vxFxTop{display:flex;align-items:center;justify-content:space-between;gap:4px;padding:3px 5px;font-weight:800;line-height:1.1}
#fixtureinsights .vxFxTop b{font-size:11.5px;white-space:nowrap}
#fixtureinsights .vxFxTop .vxFxFdr{font-size:14px;font-weight:900}
#fixtureinsights .vxFxSub{display:grid;grid-template-columns:1fr 1fr;gap:1px}
#fixtureinsights .vxFxSub span{padding:2px 1px;font-size:12px;font-weight:800;line-height:1.1}
#fixtureinsights .vxBoardBlank{display:flex;align-items:center;justify-content:center;min-height:36px;background:#172e44;color:#c0d2e1;border-radius:3px}
#fixtureinsights .vxDashFdrControls{flex-wrap:wrap}
#fixtureinsights .vxDashFdrControls>div{display:flex;align-items:center;flex-wrap:wrap;gap:5px}
#fixtureinsights .vxHomeGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:12px;margin:0}
#fixtureinsights .vxHomeGrid>section{min-width:0}
#fixtureinsights #homeHistory{grid-column:1/-1}
#fixtureinsights :is(.vxHomeScroll,.teamTable){max-width:100%;overflow:auto}
#fixtureinsights .vxInsightsMatrix summary{font-size:15px;font-weight:750;min-height:44px;padding:12px 4px;cursor:pointer}
@media(max-width:960px){
 #fixtureinsights .vxInsightCardPicker{display:flex;gap:4px;flex-wrap:wrap;margin:0 0 8px}
 #fixtureinsights .vxInsightCardPicker button{flex:1;min-width:max-content;min-height:40px}
 #fixtureinsights .vxInsightCards{grid-template-columns:1fr}
 #fixtureinsights .vxInsightCards>section{display:none}
 #fixtureinsights .vxInsightCards[data-mobile-view=homePrice]>#homePrice,
 #fixtureinsights .vxInsightCards[data-mobile-view=homeTop]>#homeTop,
 #fixtureinsights .vxInsightCards[data-mobile-view=homeTr]>#homeTr{display:flex}
}
.footer #tabsBottom{grid-template-columns:repeat(7,minmax(0,1fr))}
.footer #tabsBottom .tab[data-tab=fixtureinsights]{--nav-accent:#79eac0}
@media(max-width:560px){
 .footer #tabsBottom{grid-template-columns:1fr 1.15fr .8fr 1fr 1fr 1.2fr .85fr;gap:2px}
 .footer #tabsBottom button.tab{padding-inline:0;white-space:normal}
 .footer #tabsBottom .tab span{max-width:100%;overflow-wrap:anywhere}
}
@media(max-width:380px){.footer #tabsBottom button.tab{font-size:8px!important;letter-spacing:0}}
@media(max-width:400px){
 #fixtureinsights .rolling-grid .team img{display:none}
 #fixtureinsights .rolling-grid .team{font-size:13px}
 #fixtureinsights .rolling-grid th button[data-sort]{font-size:12px}
}

#pitch .vxDashNav{display:flex;align-items:center;gap:3px}
#pitch .vxDashNav button{border:1px solid var(--line);background:var(--panel2);color:var(--text);border-radius:6px;min-width:32px;height:32px;font-size:22px;line-height:1;padding:0;cursor:pointer}
#pitch .vxDashNav button:disabled{opacity:.35}
#pitch .vxDashNav button:focus-visible{outline:2px solid var(--vx-accent)}
#pitch .vxHomeTop .scorebar .miniK b{font-size:clamp(10px,1.4vw,19px)}
#pitch .homeSquad[data-vx-dash-week=other]>:not(#vxDashOther){display:none!important}
#pitch #vxDashOther:empty{display:none}
#mpProfile .mp-profileclose{position:fixed!important;top:max(8px,env(safe-area-inset-top));right:max(8px,env(safe-area-inset-right));width:40px;height:40px;z-index:10005;display:grid;place-items:center;box-shadow:0 2px 12px #0005}
#mpProfile .mp-profileclose:focus-visible{outline:3px solid #47df81;outline-offset:2px}
#mpProfile .mp-profhero{padding-right:46px}

#pitch #vxDashOther .vxFutureHeading h2{color:#47df81!important}
#pitch #vxDashOther .vxFutureHeading .vxFutureOptimize{background:#087d60;color:#fff;border-color:#49ba92}
#pitch #vxDashOther .vxFutureHeading .vxFutureOptimize:disabled{opacity:.5;cursor:default}
#pitch #vxDashOther .vxFutureNote{min-height:14px;padding:2px 2px 4px;line-height:1.2}
#pitch #vxDashOther .pitchWrap>.vxFuturePoints{position:absolute;top:5px;right:5px;z-index:7;display:grid!important;gap:2px;align-content:center;text-align:center;box-sizing:border-box;min-width:65px;max-width:80px;min-height:36px;padding:3px 5px;border:1px solid #c7e6c9;border-radius:7px;background:#182c35;color:#fff;box-shadow:0 1px 4px #0004}
#pitch #vxDashOther .vxFuturePoints small{font-size:8px;font-weight:800;color:#b8ebcf;white-space:nowrap}
#pitch #vxDashOther .vxFuturePoints b{font-size:16px;line-height:1;font-variant-numeric:tabular-nums}
#pitch .homeSquad[data-home-view=list] #vxDashOther .pitchWrap>.vxFuturePoints{position:relative;top:auto;right:auto;margin:0 0 4px auto;width:max-content}

#pitch .homeSquad .vxChipClose{display:grid!important;place-items:center;position:relative;z-index:9;margin:3px 3px 3px auto;box-sizing:border-box;width:36px;height:36px;padding:0;border:1px solid #ffffff99;border-radius:8px;background:#182c35;color:#fff;font:600 25px/1 system-ui;cursor:pointer;box-shadow:0 1px 4px #0004}
#pitch .homeSquad .pitchWrap>.vxChipClose{position:absolute;top:5px;right:5px;margin:0}
#pitch .homeSquad[data-home-view=list] .pitchWrap>.vxChipClose{position:relative;top:auto;right:auto;margin:0 0 4px auto}
#pitch .homeSquad .vxChipClose:focus-visible{outline:2px solid #ffe39b;outline-offset:2px}
#pitch .vxDashNotice{padding:14px 9px;text-align:center}
#pitch .homeHero{gap:9px;align-items:stretch!important}
#pitch .homeSquad .pitchWrap{background:repeating-linear-gradient(180deg,#55ad58 0 12.5%,#469e4e 12.5% 25%)!important;border:3px solid #49b9b3!important}
#pitch .homeSquad .benchBox{background:#539f62!important;border-color:#49b9b3!important}
#pitch .homeSquad .pCard .vxHomePortrait .stat{background:#36013a!important;color:#fff!important}
#pitch .homeSquad[data-home-view=list] .pitchWrap{background:var(--panel)!important}
#pitch .vxDashMatches{--vx-fixture-type:clamp(14px,1.1vw,16px);margin:0;min-width:0;padding:0;overflow:hidden;align-self:start;display:flex;flex-direction:column}
#pitch .vxDashPanelHead{display:flex;align-items:center;justify-content:space-between;padding:8px 10px;border-bottom:1px solid var(--line)}
#pitch .vxDashPanelHead h3{font-size:14px;margin:0;color:var(--text)}
#pitch .vxDashPanelHead .btn{font-size:11px;min-height:28px;padding:4px 8px}
#pitch .vxDashMatchList{overflow:visible}
#pitch .vxDashDay{padding:3px 10px;background:var(--panel2);color:var(--text);text-align:left;font:750 12px/1.25 var(--vx-font,system-ui,sans-serif)}
#pitch .vxDashFixtureGroup{margin:0;padding:5px 10px;font-size:13px;line-height:1.2}
#pitch .vxDashMatch{padding:3px 8px;border-bottom:1px solid var(--line)}
#pitch .vxDashMatch:last-child{border-bottom:0}
#pitch .vxDashMatchLine{display:grid;grid-template-columns:minmax(0,1fr) minmax(64px,18%) minmax(0,1fr);gap:5px;align-items:center}
#pitch .vxDashClub{display:flex;align-items:center;gap:5px;min-width:0;font-size:var(--vx-fixture-type);font-weight:750;line-height:1.25}
#pitch .vxDashClub:first-child{flex-direction:row-reverse;text-align:right}
#pitch .vxDashClub img{width:21px;height:21px;object-fit:contain;flex:none}
#pitch .vxDashClub span{overflow-wrap:anywhere}
#pitch .vxDashScore{display:flex;justify-content:center;align-items:center;gap:3px;background:var(--panel2);border-radius:5px;padding:3px 2px;text-align:center;font-variant-numeric:tabular-nums}
#pitch .vxDashScore b{font-size:var(--vx-fixture-type);line-height:1.2;white-space:nowrap}
#pitch .vxDashScore small{color:var(--muted);font-size:10px}
#pitch .vxDashMatches .vxDashPanelHead h3{font-size:15px}
#pitch .vxDashMatches .vxDashPanelTools{display:flex;align-items:center;gap:4px}
#pitch .vxDashMatches .vxDashPanelHead .btn{min-height:24px;font-size:12px}
#pitch .vxDashMatches .vxDashPanelHead h3{white-space:nowrap}
#pitch .vxHomeMarket{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,3fr);gap:4px;padding:1px 4px 2px;background:#0b131e;container-type:inline-size}
#pitch .vxHomeMarket table{width:100%;min-width:0;table-layout:fixed;border-collapse:separate;border-spacing:0;text-align:center;color:#f3f8ff;font:750 clamp(10.5px,.86vw,12.5px)/1.04 var(--vx-font,system-ui,sans-serif);font-variant-numeric:tabular-nums}
#pitch .vxHomeMarket caption{height:16px;padding:0 4px;color:#81edf4;background:#111d2b;text-align:left;font-size:10px;line-height:16px;white-space:nowrap}
#pitch .vxHomeMarket thead th{height:20px;padding:1px;background:#213c54;color:#eff7ff;font-size:9.5px;line-height:1.02}
#pitch .vxHomeMarket tbody :is(th,td){padding:0 2px;background:#111d2b;white-space:nowrap;font-size:inherit;text-align:center}
#pitch .vxHomeMarket tbody tr:nth-child(even) :is(th,td){background:#14283b}
#pitch .vxMarketTeams thead th:nth-child(1){width:8%}
#pitch .vxMarketTeams thead th:nth-child(2){width:49%}
#pitch .vxMarketTeams[data-comparison=true] thead th:nth-child(2){width:43%}
#pitch .vxMarketTeams .vxMarketRank{font-size:.83em;color:#afc3d5}
#pitch .vxMarketClub{display:flex;flex-wrap:nowrap;align-items:center;gap:3px;justify-content:flex-start;padding-inline:2px;min-width:0;overflow:hidden;white-space:nowrap;text-align:left}
#pitch .vxMarketClub .vxDashClub{flex:none;flex-direction:row;font:inherit;gap:3px}
#pitch .vxMarketClub .vxDashClub img{width:13px;height:13px}
#pitch .vxMarketOpponent{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#c4d6e8;font-size:.84em}
#pitch .vxHomeMarket tbody td.green{background:#20C967;color:#06130C}
#pitch .vxHomeMarket tbody td.cyan{background:#35BFF2;color:#061320}
#pitch .vxHomeMarket tbody td.grey{background:#2D3C56;color:#F8FAFC}
#pitch .vxHomeMarket tbody td.red{background:#DA2C49;color:#FFFFFF}
#pitch .vxHomeMarket tbody td.unknown{background:#1A2438;color:#94A3B8}
#pitch .vxHomeMarket tbody td.vxMarketDelta.above{background:#123024;color:#a1f4bc}
#pitch .vxHomeMarket tbody td.vxMarketDelta.below{background:#351926;color:#ffb0bd}
#pitch .vxMarketScores tbody td:nth-child(2){color:#ffda87}
#pitch .vxHomeMarketNote{margin:0;padding:5px 8px;color:var(--muted);font-size:11px;font-weight:650}
@media(max-width:410px){
 #pitch .vxMarketClub{gap:2px;padding-inline:1px}
 #pitch .vxMarketClub .vxDashClub img{width:12px;height:12px}
 #pitch .vxMarketScores caption{white-space:normal}
}
@media(max-width:350px){#pitch .vxMarketClub .vxDashClub img{display:none}}
#pitch .homeMatrix{height:auto!important;max-height:none!important;margin:10px 0}
#pitch .homeMatrix #teamMatrix{height:auto!important}
#pitch .homeMatrix #teamMatrix .teamTable{max-height:580px!important}
#pitch .vxHomeGrid{gap:9px!important;margin-top:8px}
#pitch .vxHomeGrid .hpHead{min-height:38px!important;padding:7px 8px!important}
#pitch .vxHomeGrid .hpHead h3{font-size:13px!important;letter-spacing:0!important;text-transform:none!important;color:var(--text)!important;filter:none!important}
#pitch .vxHomeGrid .hpChip,#pitch .vxHomeGrid .hpSeg button{font-size:11px!important;padding:4px 6px!important;min-height:26px!important}
#pitch .vxHomeGrid .vxHomeTable th,#pitch .vxHomeGrid .vxHomeTable td{font-size:12px!important;padding:5px 3px!important}
#pitch .vxHomeGrid .vxHomeTable th{font-size:10px!important}
#pitch .vxHomeGrid .vxHomeTable .vxPlayer img{width:31px!important;height:36px!important;flex-basis:31px!important}
#pitch .vxHomeGrid .vxHomeTable .vxPlayer b{font-size:12px!important}
#pitch .vxHomeGrid .vxHomeTable .vxPlayer small{font-size:10px!important}
#pitch .vxHomeGrid .vxHomeTable td>b,#pitch .vxHomeGrid .vxHomeTable .vxClub b{font-size:12px!important}
#pitch .vxHomeGrid #homeHistory{grid-column:1/-1}
@media(min-width:850px){#pitch .homeHero{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
@media(min-width:1100px){#pitch .vxHomeGrid{grid-template-columns:repeat(3,minmax(0,1fr))!important}}
@media(max-width:849px){#pitch .homeHero{grid-template-columns:minmax(0,1fr)}}
@media(max-width:639px){#pitch .vxDashNav h2{font-size:clamp(15px,3.8vw,20px);white-space:nowrap}#pitch .vxHomeFuture{font-size:10px}}

"""
CSS = r"""
/* Home: compact original Vortex styling; existing metrics and fixture bands retained. */
#pitch .vxHomeTop{background:linear-gradient(135deg,var(--panel),var(--panel2));border:1px solid var(--line);border-radius:14px;padding:5px 8px;margin:3px 0 4px}
#pitch .vxHomeTop{display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"heading action" "metrics metrics";align-items:center;gap:3px 8px}
#pitch .vxHomeHeadline{grid-area:heading;min-width:0;margin:0}
#pitch .vxHomeTop .scorebar{grid-area:metrics;min-width:0;grid-template-columns:repeat(5,minmax(0,1fr))}
#pitch .vxHomeFuture{grid-area:action;justify-self:end}
@media(min-width:640px){
 #pitch .vxHomeTop{grid-template-columns:auto minmax(0,1fr) auto;grid-template-areas:"heading metrics action"}
 #pitch .vxHomeHeadline h2{white-space:nowrap}
}
#pitch .vxHomeHeadline small{display:block;font-size:9px;font-weight:800;letter-spacing:.1em;color:var(--muted)}
#pitch .vxHomeHeadline h2{margin:1px 0;font-size:clamp(19px,2vw,27px);line-height:1.15;letter-spacing:-.02em}
#pitch .vxHomeFuture{min-height:34px;white-space:nowrap;font-size:12px;padding:5px 8px}
#pitch .vxHomeTop .scorebar{margin:0;gap:0;background:var(--panel);border:1px solid var(--line);border-radius:9px;overflow:hidden;min-height:36px}
#pitch .vxHomeTop .scorebar .miniK{border:0;border-radius:0;background:transparent;padding:4px 2px;min-width:0;box-shadow:none}
#pitch .vxHomeTop .scorebar .miniK+.miniK{border-left:1px solid var(--line)}
#pitch .vxHomeTop .scorebar .miniK b{font-size:clamp(11px,1.6vw,20px);line-height:1.2;overflow-wrap:anywhere}
#pitch .vxHomeTop .scorebar .miniK span{font-size:9px;letter-spacing:0;line-height:1.2}
#pitch .homeHero{gap:10px;margin:6px 0 9px}
#pitch .homeSquad{gap:5px;padding:5px;min-width:0;border:1px solid var(--line);border-radius:13px;background:var(--panel)}
#pitch .homeSquad .pitchHead{display:flex;flex-wrap:nowrap;gap:6px;align-items:center;justify-content:space-between;min-width:0}
#pitch .homeSquad .pitchHead h2{font-size:clamp(12px,3.4vw,15px)!important;line-height:1.2!important;margin:0;letter-spacing:.35px;white-space:nowrap;flex:1 1 auto}
#pitch .homeSquad .pitchHead .vxHomeResetTools{flex:0 0 auto;display:flex;align-items:center;gap:4px;margin-left:auto}
#pitch .homeSquad .pitchHead .vxHomeReset{font-size:11px!important;min-height:32px;padding:4px 11px!important;white-space:nowrap;text-transform:none;line-height:1.15}
#pitch .homeSquad .pitchHead .vxHomeReset:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
#pitch .homeSquad .pitchHead .vxHomeLineupTool{display:inline-flex;align-items:center;justify-content:center;gap:3px;min-width:30px;min-height:32px;padding:3px 5px!important;font-size:11px!important;line-height:1.1;white-space:nowrap}
#pitch .homeSquad .pitchHead .vxHomeToolIcon{font-size:14px;line-height:1}
#modal .vxManualHead{position:sticky;top:0;z-index:5;display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 0;background:var(--panel,#081725)}
#modal .vxManualHead h2{font-size:clamp(12px,3.4vw,17px);margin:0}
#modal .vxManualTools{display:flex;align-items:center;gap:6px;flex:none}
#modal .vxManualTools button{display:grid;place-items:center;width:38px;height:38px;padding:0!important;flex:none}
#modal .vxManualClose{font-size:24px;line-height:1}
#pitch .homeSquad .pitchHead .vxHomeLineupTool:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
@media(max-width:520px){#pitch .homeSquad .pitchHead{gap:3px}#pitch .homeSquad .pitchHead .vxHomeResetTools{gap:3px}#pitch .homeSquad .pitchHead .vxHomeLineupTool{padding:3px 4px!important}#pitch .homeSquad .pitchHead .vxHomeToolLabel{display:none}#pitch .homeSquad .pitchHead .vxHomeReset{padding:4px 7px!important}}
@media(min-width:850px) and (max-width:1200px){#pitch .homeSquad .pitchHead .vxHomeToolLabel{display:none}}
#pitch .vxHomeModes{display:flex;gap:2px;border:1px solid var(--line);background:var(--panel2);border-radius:8px;padding:2px}
#pitch .vxHomeModes button{border:0;background:transparent;color:var(--text);font:inherit;font-size:11px;font-weight:750;min-height:30px;min-width:44px;padding:3px 6px;border-radius:6px;cursor:pointer}
#pitch .vxHomeModes button[aria-pressed=true]{background:#087d60;color:#fff}
#pitch .vxHomeRefreshBtn{display:inline-flex;align-items:center;justify-content:center;gap:0;min-width:32px;min-height:32px;height:32px;padding:0 8px;border:1px solid var(--line);border-radius:8px;background:var(--panel2);color:var(--text);font:600 11px/1 inherit;cursor:pointer;overflow:hidden;flex:none}
#pitch .vxHomeRefreshBtn svg{width:15px;height:15px;flex:none;display:block}
#pitch .vxHomeRefreshBtn .vxHomeRefreshLabel{display:inline-block;max-width:0;opacity:0;margin-left:0;overflow:hidden;white-space:nowrap;transition:max-width .18s ease,opacity .14s ease,margin-left .18s ease}
#pitch .vxHomeRefreshBtn:is(:hover,:focus-visible) .vxHomeRefreshLabel,#pitch .vxHomeRefreshBtn.is-refreshing .vxHomeRefreshLabel{max-width:64px;opacity:1;margin-left:5px}
#pitch .vxHomeRefreshBtn.is-refreshing svg{animation:vxSpin .7s linear infinite}
#pitch .homeSquad{--vx-home-card-width:clamp(48px,12vw,104px);--vx-home-card-height:clamp(78px,17vw,114px)}
#pitch .homeSquad .pitchWrap{height:calc(4 * var(--vx-home-card-height) + 34px)!important;min-height:0!important;max-height:none!important;border:2px solid #4d9d8c!important;border-radius:12px!important;background:repeating-linear-gradient(180deg,#207951 0 12.5%,#186748 12.5% 25%)!important;box-shadow:inset 0 0 18px #0c392844!important;overflow:hidden}
#pitch .homeSquad .pitchRows{position:absolute;inset:8px 4px!important;display:grid!important;grid-template-rows:repeat(4,minmax(0,1fr))!important;gap:3px!important;align-items:center}
#pitch .homeSquad .pitchRow{display:flex!important;justify-content:space-evenly!important;align-items:center!important;gap:3px!important;padding:0!important;min-width:0}
#pitch .homeSquad .pitchRows .pCard,#pitch .homeSquad .benchRow .pCard{position:relative;display:flex!important;flex-direction:column!important;align-items:stretch!important;justify-content:flex-end!important;flex:0 1 var(--vx-home-card-width);width:var(--vx-home-card-width);max-width:calc((100% - 12px)/5);height:var(--vx-home-card-height)!important;min-height:0!important;min-width:0;gap:0!important;padding:0!important;border:1px solid #c5f4d960!important;border-radius:7px!important;background:#ffffff12!important;box-shadow:none!important;overflow:hidden}
#pitch .homeSquad .pCard.risk{border-color:#ffcc66!important}
#pitch .homeSquad .pCard.out{border-color:#f05b71!important}
#pitch .homeSquad .pCard .vxHomePortrait{position:relative;min-height:0;flex:1 1 auto;width:100%;overflow:hidden;display:flex;align-items:flex-end;justify-content:center}
#pitch .homeSquad .pCard .vxHomePortrait .photo{flex:1 1 auto!important;width:100%!important;height:100%!important;max-height:none!important;min-height:0;object-fit:contain!important;object-position:center bottom!important;border-radius:5px 5px 0 0!important;filter:none!important}
#pitch .homeSquad .pCard .vxHomePortrait .badge{position:absolute!important;top:2px;left:2px;right:auto;width:clamp(11px,3vw,18px)!important;height:clamp(11px,3vw,18px)!important;z-index:2;object-fit:contain}
#pitch .homeSquad .pCard .vxHomePortrait .stat{position:absolute!important;right:2px;bottom:2px;width:auto!important;height:auto!important;min-width:22px;max-width:100%;padding:2px 4px!important;line-height:1.15!important;border:1px solid #e7d69a99;border-radius:12px!important;background:#172735!important;color:#fff!important;font-size:clamp(10px,1vw,13px)!important;font-variant-numeric:tabular-nums;z-index:3}
#pitch .homeSquad .pCard .arm{z-index:5;top:2px;right:2px;background:#172735!important;border-color:#f1d99a!important}
#pitch .homeSquad .pCard .nm{flex:0 0 auto!important;width:100%;height:auto!important;min-height:15px;padding:2px 1px!important;font-size:clamp(9px,1vw,12px)!important;line-height:1.15!important;background:#f5f9f7!important;color:#102b2e!important}
#pitch .homeSquad .pCard .fix{display:flex!important;flex:0 0 auto!important;justify-content:center;align-items:center;gap:1px;padding:0!important;width:100%;height:auto!important;min-height:14px;font-size:clamp(8px,.9vw,11px)!important;line-height:1.15!important;background:#dceee4!important;color:#122d2a!important;white-space:nowrap;overflow-x:auto;scrollbar-width:none}
#pitch .homeSquad .pCard .fix>.vxHomeFixture{display:block;flex:1 0 auto;white-space:nowrap;padding:2px 1px;font-size:inherit;font-weight:800;border-radius:0}
#pitch .homeSquad .benchBox{background:#1b6249!important;border:1px solid #4d9d8c!important;border-radius:10px!important;filter:none!important;padding:5px!important;margin:0!important}
#pitch .vxHomeBench{margin:0 0 4px;color:#e7f6ee;font-size:11px;text-transform:uppercase;letter-spacing:.07em;text-align:center}
#pitch .homeSquad .benchRow{display:flex!important;justify-content:space-evenly!important;gap:4px!important;align-items:stretch}
#pitch .homeSquad .benchRow .pCard{height:calc(var(--vx-home-card-height) + 10px)!important;max-width:calc((100% - 12px)/4)}
#pitch .homeSquad .benchLabel{order:-1;flex:none;font-size:9px!important;line-height:1.2;padding:1px 0;background:#dceee4!important;color:#193b32!important}
#pitch .homeSquad .sourceLine{font-size:10px;gap:3px;flex-wrap:wrap}
#pitch .homeSquad .manualDetails{margin:0}
#pitch .homeSquad .pitchHead{flex-wrap:wrap}
#pitch .homeSquad .vxHomeIdentity{display:flex;flex:0 1 auto;align-items:center;gap:6px;min-width:0}
#pitch .homeSquad .vxHomeIdentity h2{flex:none;white-space:nowrap}
#pitch .homeSquad .vxHomeManager{display:inline-flex;flex:0 1 auto;align-items:center;gap:2px;min-width:0;padding:2px 2px 2px 6px;border-radius:999px;border:1px solid rgba(235,204,132,.55);background:linear-gradient(135deg,rgba(16,42,58,.92) 0%,rgba(11,29,44,.95) 100%);box-shadow:0 2px 10px rgba(2,10,20,.28),inset 0 1px 0 rgba(255,255,255,.08);position:relative;transition:border-color .15s ease,box-shadow .15s ease}
#pitch .homeSquad .vxHomeManager:focus-within{border-color:#f3d284;box-shadow:0 0 0 2px rgba(243,210,132,.22),0 4px 14px rgba(2,10,20,.36)}
#pitch .homeSquad .vxHomeManager #pitchManager{width:clamp(74px,8.2vw,100px)!important;max-width:100%;min-width:0!important;margin:0!important;min-height:28px!important;height:28px!important;padding:2px 4px!important;border:0!important;background:transparent!important;color:#f8fafc!important;font-size:13px!important;font-weight:700!important;line-height:1.2;box-sizing:border-box;font-variant-numeric:tabular-nums;box-shadow:none!important}
#pitch .homeSquad .vxHomeManager #pitchManager::placeholder{color:#9fb4c8!important;font-weight:600}
#pitch .homeSquad .vxHomeManager #pitchManager:focus-visible{outline:none}
#pitch .homeSquad .vxManagerEnterBtn{appearance:none;display:inline-grid;place-items:center;flex:none;width:28px;height:28px;min-width:28px;min-height:28px;padding:0;border:0;border-radius:999px;background:linear-gradient(135deg,#f4d68c 0%,#d7a748 100%);color:#071724;cursor:pointer;box-shadow:0 1px 4px rgba(0,0,0,.3);transition:transform .12s ease,filter .15s ease,box-shadow .15s ease}
#pitch .homeSquad .vxManagerEnterBtn svg{width:14px;height:14px;display:block}
#pitch .homeSquad .vxManagerEnterBtn:hover{filter:brightness(1.07);transform:scale(1.04);box-shadow:0 2px 8px rgba(244,214,140,.42)}
#pitch .homeSquad .vxManagerEnterBtn:active{transform:scale(.96)}
#pitch .homeSquad .vxManagerEnterBtn:focus-visible{outline:2px solid #7ee3f2;outline-offset:2px}
#pitch .homeSquad #vxDashOther .sectionHead{flex-wrap:wrap}
@media(max-width:350px){#pitch #vxDashOther .vxFutureHeading .vxHomeIdentity{gap:3px}#pitch #vxDashOther .vxFutureHeading .vxHomeManager #pitchManager{width:68px!important;padding-inline:3px!important}#pitch #vxDashOther .vxFutureHeading .vxHomeReset{padding:3px 4px!important;font-size:10px!important;min-width:0!important}#pitch #vxDashOther .vxFutureHeading .vxHomeResetTools{gap:2px!important}}
@media(max-width:520px){#pitch .homeSquad .vxHomeIdentity{gap:4px}#pitch .homeSquad .vxHomeManager #pitchManager{font-size:16px!important;width:78px!important}}
#pitch .homeSquad[data-home-view=list] .pitchWrap{height:auto!important;background:var(--panel)!important;padding:4px!important;border:1px solid var(--line)!important}
#pitch .homeSquad[data-home-view=list] .pitchWrap:before,#pitch .homeSquad[data-home-view=list] .pitchWrap:after,#pitch .homeSquad[data-home-view=list] .pitchWrap>:not(.pitchRows){display:none}
#pitch .homeSquad[data-home-view=list] .pitchRows{position:relative;inset:auto!important;display:flex!important;flex-direction:column;align-items:stretch;gap:3px}
#pitch .homeSquad[data-home-view=list] .pitchRow,#pitch .homeSquad[data-home-view=list] .benchRow{display:flex!important;flex-direction:column;align-items:stretch!important;gap:3px!important}
#pitch .homeSquad[data-home-view=list] .pCard{display:grid!important;grid-template-columns:56px minmax(0,1fr) minmax(52px,.6fr);width:100%!important;max-width:none!important;flex:none!important;height:48px!important;align-items:center!important;gap:5px!important;background:var(--panel2)!important;border-color:var(--line)!important}
#pitch .homeSquad[data-home-view=list] .pCard .vxHomePortrait{height:46px}
#pitch .homeSquad[data-home-view=list] .pCard .nm{background:transparent!important;color:var(--text)!important;text-align:left;font-size:12px!important}
#pitch .homeSquad[data-home-view=list] .pCard .fix{border-radius:5px;margin-right:3px;width:auto}
#pitch .homeSquad[data-home-view=list] .pCard .benchLabel{position:absolute;top:1px;left:1px;z-index:4}
#pitch .homeSquad[data-home-view=list] .pCard .arm{left:40px;right:auto}
#pitch .homeSquad:not([data-home-view=list]) .pitchWrap{border-color:#3d8d6f!important;background:radial-gradient(ellipse 88% 60% at 50% 6%,#1c4e43 0%,#0f2936 58%,#081724 100%)!important;box-shadow:none!important}
#pitch .homeSquad:not([data-home-view=list]) .pitchWrap::before{inset:0;border:0;clip-path:polygon(14% 5%,86% 5%,100% 78%,100% 100%,0 100%,0 78%);background:linear-gradient(transparent 79%,#fffd 79% 79.4%,transparent 79.4%),repeating-linear-gradient(#5db867 0 10%,#53ac5d 10% 20%)}
#pitch .homeSquad:not([data-home-view=list]) .pitchWrap::after,#pitch .homeSquad:not([data-home-view=list]) .centreCircle{display:none}
#pitch .homeSquad:not([data-home-view=list]) :is(.boxTop,.boxBottom,.goalTop,.goalBottom){border-color:#fffd}
#pitch .homeSquad:not([data-home-view=list]) .boxTop{top:15%;left:32%;right:32%;height:9%;border:0;border-bottom:2px solid #fffd}
#pitch .homeSquad:not([data-home-view=list]) .goalTop{top:8%;left:42%;right:42%;height:9%;border:2px solid #fffc;background:repeating-linear-gradient(45deg,#fff6 0 1px,transparent 1px 7px),repeating-linear-gradient(-45deg,#fff6 0 1px,transparent 1px 7px)}
#pitch .homeSquad:not([data-home-view=list]) .boxBottom{top:79%;bottom:auto;height:18%;left:39%;right:39%;border:2px solid #fffd}
#pitch .homeSquad:not([data-home-view=list]) .goalBottom{display:none}
#pitch .homeSquad:not([data-home-view=list]) .pCard:not(.risk,.out){border-color:transparent!important;background:transparent!important}
#pitch .homeSquad:not([data-home-view=list]) .vxHomePortrait::before{content:'';position:absolute;inset:35% 0 0;border:1px solid #ffffff66;border-radius:7px 7px 0 0;background:#ffffff24}
#pitch .homeSquad:not([data-home-view=list]) .vxHomePortrait .photo{position:relative}
#pitch .homeSquad:not([data-home-view=list]) .vxHomePortrait .badge{display:none}
#pitch .homeSquad:not([data-home-view=list]) .pCard :is(.stat,.arm){background:#37003c!important;color:#fff!important;border-color:#fff!important}
#pitch .homeSquad .pCard .nm{text-shadow:none!important}
#pitch .homeSquad:not([data-home-view=list]) .pCard .nm{background:#fff!important;color:#000!important}
#pitch .homeSquad:not([data-home-view=list]) .benchBox{background:#74b27d!important;border-color:#53ac5d!important;padding:3px!important}
#pitch .homeSquad:not([data-home-view=list]) :is(.benchLabel,.vxHomeBench){background:none!important;color:#37003c!important}
@media(min-width:850px){
 #pitch .homeSquad{--vx-home-card-height:clamp(64px,calc((100dvh - 330px)/5),104px)}
 #pitch .homeSquad .pitchWrap{height:calc(4 * var(--vx-home-card-height) + 24px)!important}
 #pitch .homeSquad .benchRow .pCard{height:var(--vx-home-card-height)!important}
}
@media(max-width:650px){
 body:has(#pitch.active) .shell{padding-inline:5px!important}
 body:has(#pitch.active) .top:not(:has(.vxBrand)){display:flex!important;flex-wrap:nowrap!important;align-items:center!important;gap:5px!important;padding:3px 5px!important;min-height:48px!important;height:auto!important}
 body:has(#pitch.active) .top:not(:has(.vxBrand)) .brand{min-width:0;flex:1;gap:4px}
 body:has(#pitch.active) .top:not(:has(.vxBrand)) .brandLogo{width:58px!important;max-height:40px;object-fit:contain}
 body:has(#pitch.active) .top .wordmark{font-size:12px!important;letter-spacing:0!important;white-space:nowrap}
 body:has(#pitch.active) .top .brandText small{display:none!important}
 body:has(#pitch.active) .top .topActions{flex-wrap:nowrap!important;gap:3px!important;flex:none}
 body:has(#pitch.active) .top .themeSw{padding:2px!important;gap:1px!important}
 body:has(#pitch.active) .top .themeSw button{width:26px!important;min-width:26px!important;height:28px!important}
 body:has(#pitch.active) .top .livepill{font-size:8px!important;padding:3px 4px!important}
 body:has(#pitch.active) .footer #tabsBottom .tab{min-height:44px!important;font-size:clamp(8px,2.25vw,11px)!important;letter-spacing:0;text-transform:none}
 #pitch .homeSquad{--vx-home-card-width:clamp(50px,17vw,84px);--vx-home-card-height:clamp(76px,22vw,101px);padding:3px}
 #pitch .homeSquad .pitchRows{inset:5px 2px!important;gap:2px!important}
 #pitch .homeSquad .pitchWrap{height:calc(4 * var(--vx-home-card-height) + 20px)!important}
 #pitch .vxHomeTop{padding:6px}
 #pitch .homeSquad .pCard .nm{font-size:10px!important}
}
@media(max-width:350px){body:has(#pitch.active) .top:not(:has(.vxBrand)) .brandLogo{width:42px!important}body:has(#pitch.active) .top .wordmark{font-size:10px!important}#pitch .homeSquad .pCard .nm{font-size:9px!important}}
#pitch .homeSquad .pitchWrap.vxPitchDowntime{position:relative;display:grid;place-items:center}
#pitch .homeSquad .vxDowntimeOverlay{position:relative;z-index:4;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;padding:24px 20px;max-width:390px;margin:auto;text-align:center;border-radius:16px;background:rgba(7,20,34,.74);border:1px solid rgba(103,244,192,.35);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);box-shadow:0 16px 40px rgba(0,0,0,.38)}
#pitch .homeSquad .vxDowntimeEmblem{position:relative;width:72px;height:72px;display:grid;place-items:center}
#pitch .homeSquad .vxDowntimeRing{position:absolute;inset:0;border-radius:50%;border:2px solid transparent;border-top-color:#67f4c0;border-right-color:#f5c451;animation:vxSpin 2.6s linear infinite}
#pitch .homeSquad .vxDowntimeRing2{inset:9px;border-top-color:#35bff2;border-left-color:#67f4c0;border-right-color:transparent;animation:vxSpinReverse 1.9s linear infinite}
#pitch .homeSquad .vxDowntimeBall{font-size:26px;line-height:1;filter:drop-shadow(0 0 10px rgba(103,244,192,.55));animation:vxFloat 2.4s ease-in-out infinite}
#pitch .homeSquad .vxDowntimeTitle{margin:0;color:#f8fafc;font:700 clamp(14px,1.5vw,17px)/1.45 var(--vx-font,Inter,system-ui,sans-serif);letter-spacing:-.01em;text-shadow:0 2px 10px rgba(0,0,0,.5)}
#pitch .homeSquad .vxDowntimeBars{display:flex;align-items:center;gap:7px;height:14px}
#pitch .homeSquad .vxDowntimeBars span{width:6px;height:10px;border-radius:999px;background:#67f4c0;animation:vxBars 1.2s ease-in-out infinite}
#pitch .homeSquad .vxDowntimeBars span:nth-child(2){background:#f5c451;animation-delay:.18s}
#pitch .homeSquad .vxDowntimeBars span:nth-child(3){background:#35bff2;animation-delay:.36s}
#pitch .homeSquad .benchBox.vxBenchBlank{min-height:92px}
#pitch .vxN5List.vxN5Blank,#pitch .vxDashMatchList .vxDashMatchBlank{min-height:380px}
@keyframes vxSpin{to{transform:rotate(360deg)}}
@keyframes vxSpinReverse{to{transform:rotate(-360deg)}}
@keyframes vxFloat{0%,100%{transform:translateY(0) scale(1)}50%{transform:translateY(-4px) scale(1.06)}}
@keyframes vxBars{0%,100%{transform:scaleY(.65);opacity:.55}50%{transform:scaleY(1.35);opacity:1}}
@media(prefers-reduced-motion:reduce){#pitch .homeSquad :is(.vxDowntimeRing,.vxDowntimeRing2,.vxDowntimeBall,.vxDowntimeBars span){animation:none}}
"""

TOOLBAR_CSS = r"""

/* Home compact gameweek toolbar and chip summary. */
#pitch .vxHomeTop{grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"heading action" "metrics metrics";column-gap:4px;row-gap:3px;padding-block:4px}
#pitch .vxHomeHeadline{min-width:0}
#pitch .vxHomeHeadline small{font-size:8px;line-height:1.15;letter-spacing:.045em}
#pitch .vxDashNav{gap:3px;white-space:nowrap}
#pitch .vxDashNav h2{font-size:clamp(14px,2vw,24px);line-height:1.1;margin:0;white-space:nowrap}
#pitch .vxHomeActions{grid-area:action;display:flex;align-items:center;gap:4px;min-width:0;justify-self:end;white-space:nowrap}
#pitch .vxHomeActions .vxHomeFuture{min-height:29px;height:29px;font-size:11px;padding:2px 6px;line-height:1.1}
#pitch .vxHomeActions .vxHomeModes{display:flex;flex:none;align-items:center;gap:3px;padding:0;border:0;border-radius:0;background:transparent}
#pitch .vxHomeActions .vxHomeModes button{box-sizing:border-box;display:grid;place-items:center;min-width:30px;width:30px;min-height:29px;height:29px;padding:3px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--muted)}
#pitch .vxHomeActions .vxHomeModes button[aria-pressed=true]{background:#087d60;color:#fff;border-color:#49ba92}
#pitch .vxHomeActions .vxHomeModes button:disabled{opacity:.5;cursor:default}
#pitch .vxHomeActions .vxHomeModes button:focus-visible{outline:2px solid var(--vx-accent);outline-offset:1px}
#pitch .vxModeDivider{display:block;flex:none;width:1px;height:18px;background:#cda751}
#pitch .vx-mode-icon{display:block;position:relative;box-sizing:border-box;width:21px;height:15px}
#pitch .vx-mode-pitch{color:white;border:1px solid currentColor;border-radius:2px;background:#16854c;box-shadow:0 0 0 1px #16854c}
#pitch .vx-mode-pitch:before{content:"";position:absolute;left:50%;top:0;bottom:0;width:1px;background:currentColor}
#pitch .vx-mode-pitch:after{content:"";position:absolute;width:6px;height:6px;border:1px solid currentColor;border-radius:50%;left:50%;top:50%;transform:translate(-50%,-50%)}
html[data-theme=light] #pitch .vx-mode-pitch{background:#087d46;box-shadow:0 0 0 1px #087d46}
#pitch .vx-mode-list:before{content:"";position:absolute;left:6px;right:1px;top:2px;height:2px;border-radius:1px;background:currentColor;box-shadow:0 5px currentColor,0 10px currentColor}
#pitch .vx-mode-list:after{content:"";position:absolute;left:0;top:2px;width:2px;height:2px;border-radius:50%;background:currentColor;box-shadow:0 5px currentColor,0 10px currentColor}
#pitch .vxHomeMetrics{grid-area:metrics;display:grid;grid-template-columns:minmax(0,1fr) clamp(100px,32%,240px);gap:5px;align-items:stretch;min-width:0}
#pitch .vxHomeMetrics .scorebar{grid-area:auto;width:100%;max-width:700px;grid-template-columns:repeat(5,minmax(0,1fr));height:auto;min-height:36px;align-self:stretch}
#pitch .vxHomeMetrics .scorebar .miniK{padding:3px 2px;min-width:0}
#pitch .vxHomeMetrics .scorebar .miniK b{font-size:clamp(10px,1.25vw,17px);line-height:1.15}
#pitch .vxHomeMetrics .scorebar .miniK span{font-size:clamp(7px,.8vw,10px);line-height:1.05;letter-spacing:0}
#pitch .vxHomeChipStrip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:3px;margin:0;min-width:0;align-self:stretch}
#pitch .vxHomeChipStrip .homeChip{box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:1px;min-width:0;min-height:36px;margin:0;padding:2px 1px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--text);text-align:center}
#pitch .vxHomeChipStrip button.homeChip{appearance:none;font:inherit;cursor:pointer}
#pitch .vxHomeChipStrip button.homeChip:disabled{opacity:1;cursor:default}
#pitch .vxHomeChipStrip button.homeChip:focus-visible{outline:2px solid #d9ad58;outline-offset:2px}
#pitch .vxHomeChipStrip .homeChip.used{border-color:#d75668}
#pitch .vxHomeChipStrip .homeChip.unused{border-color:#36b480}
#pitch .vxHomeChipStrip .homeChip.unknown{border-color:var(--line)}
#pitch .vxHomeChipStrip .vxHomeChipImage{display:block;object-fit:contain;width:min(100%,46px);height:clamp(24px,3.5vw,46px);max-width:100%;background:transparent;filter:none;opacity:1;flex:none}
#pitch .vxHomeChipStrip .homeChip small{white-space:nowrap}
#pitch .vxHomeChipStrip .homeChip{background:var(--panel);box-shadow:none}
html[data-theme=light] #pitch .vxHomeChipStrip .homeChip{background:var(--panel)}
#pitch .vxHomeChipStrip .homeChip small{font-size:clamp(7px,.8vw,10px);font-weight:750;line-height:1.1;margin:0;color:var(--muted)}
@media(max-width:420px){
 #pitch .vxHomeTop{padding-inline:4px;column-gap:3px}
 #pitch .vxDashNav{gap:2px}
 #pitch .vxDashNav button{min-width:24px;width:24px;height:27px}
 #pitch .vxDashNav h2{font-size:clamp(12px,3.5vw,15px)}
 #pitch .vxHomeActions{gap:3px}
 #pitch .vxHomeActions .vxHomeModes{gap:2px}
 #pitch .vxHomeActions .vxHomeModes button{min-width:26px;width:26px;height:27px;min-height:27px;padding:2px}
 #pitch .vxHomeActions .vxHomeFuture{height:27px;min-height:27px;font-size:10px;padding:2px 4px}
 #pitch .vxHomeMetrics{grid-template-columns:minmax(0,1fr) clamp(100px,35%,140px);gap:3px}
 #pitch .vxHomeChipStrip{gap:2px}
 #pitch .vxHomeMetrics .scorebar .miniK b{font-size:clamp(9px,2.5vw,12px)}
 #pitch .vxHomeChipStrip .homeChip small{font-size:7px;letter-spacing:-.1px}
}
"""

def _patch(page, marker, pairs, prefix=""):
    if page.count(marker) != 1:
        raise RuntimeError("Home premium anchor changed: " + marker)
    start = page.index(marker)
    end = page.index("\n", start)
    line = page[start:end]
    for old, new in pairs:
        if line.count(old) != 1:
            raise RuntimeError("Home premium markup changed: " + old[:80])
        line = line.replace(old, new, 1)
    return page[:start] + prefix + line + page[end:]

def apply(page):
    # The heading already displays the active gameweek. Remove its duplicate
    # at the source so initial rendering and incremental KPI refresh agree.
    duplicate_gw = '<div class="miniK"><b>GW${state.gw}</b><span>GW</span></div>'
    if page.count(duplicate_gw) != 1:
        raise RuntimeError("Home gameweek summary anchor changed")
    page = page.replace(duplicate_gw, "", 1)
    ft_anchor = """<span>${rank?'RANK':'SQUAD'}</span></div></div>"""
    if page.count(ft_anchor) != 1:
        raise RuntimeError("Home FT anchor changed")
    page = page.replace(ft_anchor, """<span>${rank?'RANK':'SQUAD'}</span></div>${vxHomeFtCard()}</div>""", 1)
    sync_anchor = "state.history=d.history||state.history;state.homeHit="
    if page.count(sync_anchor) != 1:
        raise RuntimeError("Home FT sync anchor changed")
    page = page.replace(sync_anchor, "state.history=d.history||state.history;state.homeFt=(d.entry||d.public_picks_available)?{manager:String(mid),gw:Number(d.gw),current:d.home_current_ft,next:d.home_next_ft}:null;state.homeChipHistory=Array.isArray(d.history?.chips)?{manager:String(mid),chips:d.history.chips,active:d.active_chip||'',gw:Number(d.gw)}:null;state.homeHit=", 1)
    home_constants = ("const VX_CHIP_IMAGES=" + json.dumps(home_chip_images()) + ";\n"
                      "const VX_ROTATION_SOURCE=" + json.dumps(SOURCE_NAME) + ";\n")
    page = _patch(page, "function renderPitchInner(){", RENDER_PAIRS, home_constants + JS + DASH_JS)
    page = _patch(page, "function pcard(p,benchIndex=-1){", CARD_PAIRS)
    # Manual editor: retain its existing validation and save handler.
    editor_pairs = [
        ('<div class="sectionHead"><h2>Manual GW${state.gw} XI + Bench</h2><span class="tiny">First 11 start · last 4 bench order</span></div>',
         '<div class="sectionHead vxManualHead"><div><h2>Manual GW${state.gw} XI + Bench</h2><span class="tiny">First 11 start · last 4 bench order</span></div><div class="vxManualTools"><button type="button" class="btn primary vxManualSave" aria-label="Save manual team" title="Save manual team" onclick="vxManualSave()"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h12l4 4v12a2 2 0 0 1-2 2Z"/><path d="M7 3v6h10V3M7 21v-8h10v8"/></svg></button><button type="button" class="btn vxManualClose" aria-label="Close manual editor" title="Close without saving" onclick="vxManualClose()">×</button></div></div>'),
        ('onclick="saveManualLineup()">SAVE MANUAL TEAM', 'onclick="vxManualSave()">SAVE MANUAL TEAM'),
        ("function closeModal(){$('#modal').classList.remove('show')}", "function closeModal(){if(vxManualSaving&&!vxManualCommitting)return;$('#modal').classList.remove('show')}"),
        ("closeModal();saveSnapshot();await refreshLive(false);toast('Manual XI + bench saved')", "vxManualCommitting=true;closeModal();vxManualCommitting=false;saveSnapshot();await refreshLive(false);toast('Manual XI + bench saved')"),
    ]
    for old, new in editor_pairs:
        if page.count(old) != 1:
            raise RuntimeError("Manual editor anchor changed: " + old[:80])
        page = page.replace(old, new, 1)
    # Explicit Reset must restore official picks, not silently replay a stored plan.
    reset_pairs = [
        ("async function syncManager(silent=false,idOverride){", "async function syncManager(silent=false,idOverride,officialOnly=false){"),
        ("renderPitch();await applyDuePlannerPlan().catch(()=>{});if(ticket!==managerSyncSeq)", "renderPitch();if(!officialOnly)await applyDuePlannerPlan().catch(()=>{});if(ticket!==managerSyncSeq)"),
        ("Current GW picks are not public yet.');return true}", "Current GW picks are not public yet.');vxOk=!officialOnly;vxRefreshActiveTabAfterSync();return vxOk}"),
        ("async function resetToOfficialSquad(){if(!state.managerId)return toast('Add your FPL Manager ID in Settings first');toast('Restoring from official FPL picks…');state.preTransferSnapshot=null;localStorage.removeItem('vortex_pre_transfer_snapshot');try{await syncManager(false)}catch(e){alert(e.message)}}",
         "async function resetToOfficialSquad(){if(!state.managerId)return toast('Add your FPL Manager ID in Settings first');if(managerSyncPending)return toast('FPL sync in progress');const mid=String(state.managerId);toast('Restoring from official FPL picks…');try{const ok=await syncManager(false,mid,true);if(ok&&String(state.managerId)===mid){state.preTransferSnapshot=null;localStorage.removeItem('vortex_pre_transfer_snapshot');saveSnapshot();renderPitch()}else toast('Official lineup unavailable; existing squad retained')}catch(e){alert(e.message)}}"),
    ]
    for old, new in reset_pairs:
        if page.count(old) != 1:
            raise RuntimeError("Home reset anchor changed: " + old[:80])
        page = page.replace(old, new, 1)
    page = _patch(page, "async function syncManager(silent=", [
        ("if(!silent)toast('Syncing FPL ID…');",
         "if(!silent)toast(vxHomeManagerSaved()?'Manager ID saved. Syncing your squad…':'Browser storage unavailable. Syncing for this visit…');"),
        ("if(silent&&managerSyncPending)return false;let prevMid=String(state.managerId||'');let ticket=++managerSyncSeq;managerSyncPending=true;managerRestoreNeeded=true;",
         "if(vxSyncFlight&&vxSyncFlight.mid===String(mid)){if(!silent)toast('Syncing FPL ID…');return await vxSyncFlight.promise}if(silent&&managerSyncPending&&vxSyncFlight)return await vxSyncFlight.promise;let prevMid=String(state.managerId||'');let ticket=++managerSyncSeq;managerSyncPending=true;managerRestoreNeeded=true;let vxDone,vxOk=false;const vxPromise=new Promise(r=>{vxDone=r});vxSyncFlight={mid:String(mid),promise:vxPromise};"),
        ("try{localStorage.setItem('vortex_manager',String(mid))}catch(_){}", "vxStoreManager(mid);"),
        ("state.bank=d.bank||0;",
         "state.bank=Math.max(0,Math.round(Number(d.bank)||0));"),
        ("if(!silent)showTab('pitch');",
         "vxOk=true;if(!silent&&($('#pitch')?.classList.contains('active')||$('#settings')?.classList.contains('active')))showTab('pitch');vxRefreshActiveTabAfterSync();"),
        ("if(!silent)toast('ID saved. Sync failed; retrying automatically.');renderPitch()}return false}finally{if(ticket===managerSyncSeq)managerSyncPending=false}}",
         "if(!silent)toast(vxHomeManagerSaved()?'ID saved. Squad sync will retry automatically.':'Squad sync will retry. This browser could not save the ID.');renderPitch();vxRefreshActiveTabAfterSync()}return false}finally{if(ticket===managerSyncSeq){managerSyncPending=false;if(vxSyncFlight?.promise===vxPromise)vxSyncFlight=null}vxDone(vxOk);}}"),
    ])
    if page.count("</style></head>") != 1:
        raise RuntimeError("Home premium style anchor changed")

    import re
    pattern = r'(</section>)(<section class="card matrixCard homeMatrix">.*?<div id="teamMatrix"></div></section>)(</div>)'
    matrices = re.findall(pattern, page)
    right_panel_html = (
        '<aside class="vxStudioRight">'
        '<div class="vxStudioDeadlineBar" id="vxStudioDeadline" aria-live="polite"></div>'
        '<div class="vxStudioMobileTabs" role="tablist" aria-label="Home view switcher">'
        '<button type="button" role="tab" data-vx-mtab="pitch" aria-selected="true" onclick="vxStudioSetMobile(\'pitch\')">Pitch</button>'
        '<button type="button" role="tab" data-vx-mtab="next5" aria-selected="false" onclick="vxStudioSetMobile(\'next5\')">Next 5</button>'
        '<button type="button" role="tab" data-vx-mtab="fixtures" aria-selected="false" onclick="vxStudioSetMobile(\'fixtures\')">Fixtures</button>'
        '</div>'
        '<section class="card vxRightPanel" data-right-tab="next5">'
        '<div class="vxStudioRightHead"><div class="vxStudioRightTabs" role="tablist" aria-label="Fixtures or Next 5">'
        '<button type="button" role="tab" data-vx-rtab="next5" aria-selected="true" onclick="vxStudioSetRight(\'next5\')">Next 5</button>'
        '<button type="button" role="tab" data-vx-rtab="fixtures" aria-selected="false" onclick="vxStudioSetRight(\'fixtures\')">Fixtures</button>'
        '</div></div>'
        '<div class="vxDashMatches" id="vxDashMatches"></div>'
        '<div class="vxHomeNextFive" id="vxHomeNextFive"></div>'
        '</section></aside>'
    )
    page, count = re.subn(pattern, lambda m: m[1] + right_panel_html + m[3], page)
    if count != 2:
        raise RuntimeError("Home matches anchor changed")
    if matrices[0][1] != matrices[1][1]:
        raise RuntimeError("Home matrix markup differs between squad states")
    page, count = re.subn(r'(<section class="homeSquad"[^>]*>)', r'\1<div id="vxDashOther" aria-live="polite"></div>', page)
    if count != 2:
        raise RuntimeError("Home alternate squad anchor changed")
    page = _patch(page, "function homeExtras(){", [(
        '<div class="vxHomeGrid"><section id="homeProj"></section><section id="homeTop"></section><section id="homeTr"></section><section id="homeHistory"></section><section id="homePrice"></section><section id="homeInjuries"></section></div>',
        '',
    )])
    fixture_page = (
        '<section id="fixtureinsights" class="page" aria-label="Fixture Difficulty">'
        '<section class="card" id="vxInsightsFdr"><p class="vxDashNotice" role="status">Loading fixture projections…</p></section>'
        '</section>'
    )
    anchors = {
        "managerId:localStorage.getItem('vortex_manager')||''": "managerId:vxReadManager()",
        "try{localStorage.setItem('vortex_manager',String(v))}catch(_){}": "vxStoreManager(v);",
        '<section id="pitch" class="page active"></section>':
            '<section id="pitch" class="page active"></section>' + fixture_page,
        "const TABS=[['pitch','Home'],": "const TABS=[['pitch','Home'],['fixtureinsights','Fixtures'],",
        "const PRIMARY_TABS=['pitch',": "const PRIMARY_TABS=['pitch','fixtureinsights',",
        "['planner','Optimization']": "['planner','Optimize']",
        "const VX_NAV_ICONS={": 'const VX_NAV_ICONS={"fixtureinsights":"<rect x=\'3\' y=\'4\' width=\'18\' height=\'16\' rx=\'3\'/><path d=\'M3 9h18M8 13h2m4 0h2m-8 3h2m4 0h2\'/>",',
        "if(id==='manualplan')mpOpen();": "if(id==='fixtureinsights')vxInsightsOpen();if(id==='manualplan')mpOpen();",
        "loadSnapshot();renderPitch();let restore=": "loadSnapshot();renderPitch();vxDashLoadMatches();let restore=",
        "await Promise.allSettled([refreshLive(false),ensureTeamMatrix(),ensurePlayerDb()]);":
            "await refreshLive(false).catch(()=>{});void ensureTeamMatrix(false).catch(()=>{});",
        "fetch(url,{...fetchOpt,cache:'no-store',signal:c.signal})":
            "fetch(url,{cache:'no-store',...fetchOpt,signal:c.signal})",
    }
    for old, new in anchors.items():
        if page.count(old) != 1:
            raise RuntimeError("Fixtures tab anchor changed: " + old)
        page = page.replace(old, new, 1)
    refresh = "old.forEach((n,i)=>{let v=vals[i];if(v&&n.innerHTML!==v.innerHTML)n.innerHTML=v.innerHTML});"
    if page.count(refresh) != 1:
        raise RuntimeError("Home live refresh anchor changed")
    page = page.replace(refresh, "if(vxDashSelected()===Number(state.gw)){"+refresh+"}", 1)
    page = _patch(page, "function homeAfter(){", [(
        "renderTeamMatrix();homeRender();homeFetch(false);homeVideoFetch(false)",
        "vxDashPaint();vxObserveHomeVideo()",
    )])
    home_fetch = page.index("async function homeFetch(force){")
    line_end = page.index("\n", home_fetch)
    page = page[:home_fetch] + "function homeFetch(force){return vxFetchInsights(force)}" + page[line_end:]
    page = page.replace("function homeRender(){", "function homeRender(){vxInsightsFdr();if(!document.getElementById('homeTop')&&!document.getElementById('homeTr')&&!document.getElementById('homePrice')&&!document.getElementById('homeHistory')&&!document.getElementById('homeInjuries'))return;", 1)
    start = page.index("let A=$('#homeProj'),B=$('#homeTop')", page.index("function homeRender(){"))
    end = page.index("  vxPriceClock();vxRenderHistory(players,tmap);", start)
    page = page[:start] + """const d=HOME.data;
  if(!d){
    for(const [id,title] of [['homeTop','Top Performers'],['homeTr','Transfers'],['homePrice','Price Change Watch'],['homeHistory','Stats per Gameweek'],['homeInjuries','Injuries & Suspensions']]){
      vxHomePut(document.getElementById(id),'<div class="hp"><div class="hpHead"><h3>'+title+'</h3></div><div class="hpEmpty">'+esc(HOME.err||'Loading official FPL data…')+'</div><button class="btn" onclick="homeFetch(true)">Retry</button></div>');
    }
    return;
  }
  const players=d.elements||[],tmap=new Map((d.teams||[]).map(t=>[t.id,t]));
  vxRenderInsightCards(players,tmap,d.events||[]);
""" + page[end:]
    page = page.replace("$('#pitch')?.classList.contains('active')&&vxHistoryMetric==='xpts'",
                        "$('#fixtureinsights')?.classList.contains('active')&&vxHistoryMetric==='xpts'", 1)
    page = page.replace("$('#pitch')?.classList.contains('active'))void vxForecastRefresh()",
                        "$('#fixtureinsights')?.classList.contains('active'))void vxForecastRefresh()", 1)

    cross_tab_js = r"""
(function(){
 if(typeof rvOwn==='function'){
  const rvOwnOrig=rvOwn;
  rvOwn=function(){
   const m=vxActiveManagerId();
   if(m&&!state.managerId){state.managerId=m;vxStoreManager(m);}
   return rvOwnOrig();
  };
 }
 if(typeof liveSetMid==='function'){
  const liveSetMidOrig=liveSetMid;
  liveSetMid=function(){
   const res=liveSetMidOrig();
   const m=vxActiveManagerId();
   if(m){vxStoreManager(m);void syncManager(true,m);}
   return res;
  };
 }
 if(typeof showTab==='function'){
  const showTabOrig=showTab;
  showTab=function(id){
   const typed=vxInputManagerId();
   if(typed&&(typed!==String(state.managerId||'')||!vxHomeManagerSaved(typed))){
    vxTabSyncAttempted.clear();
    if(typeof MP!=='undefined'){MP.data=null;MP.weeks=[];MP.key='';MP.syncAttemptedFor='';MP.syncError='';}
    if(typeof ML!=='undefined'){ML.owner=null;ML.dir=null;ML.league=null;ML.data=null;}
    vxStoreManager(typed);
    state.managerId=typed;
    void syncManager(true,typed);
   }else{
    const mid=vxActiveManagerId();
    if(mid&&!state.managerId){state.managerId=mid;vxStoreManager(mid);}
   }
   const out=showTabOrig(id);
   if(['planner','chips','prices','players','ownership','injuries','solver'].includes(id)){
    vxEnsureTabSynced(id);
   }
   return out;
  };
 }
 if(typeof tp90Landing==='function'){
  const tpLandingOrig=tp90Landing;
  tp90Landing=function(){
   const html=tpLandingOrig();
   const mid=vxActiveManagerId();
   if(mid&&(state.squad||[]).length!==15){
    const syncing=managerSyncPending||vxEnsureTabSynced('planner');
    if(syncing){
     return html
      .replace('Load a 15-player squad on Home to start.','Auto-syncing your FPL squad for Manager ID #'+esc(mid)+'…')
      .replace('Load a legal 15-player squad on Home first.','Auto-syncing your FPL squad for Manager ID #'+esc(mid)+'…')
      .replace('Open Home →','Syncing…');
    }
    return html
     .replace('Load a legal 15-player squad on Home first.','Squad sync for Manager ID #'+esc(mid)+' needs retry.')
     .replace('showTab(\'pitch\')',"vxTabSyncAttempted.delete('planner');vxEnsureTabSynced('planner');renderPlanner()")
     .replace('Open Home →','Retry sync →');
   }
   return html;
  };
 }
 if(typeof tpLoad==='function'){
  const tpLoadOrig=tpLoad;
  tpLoad=async function(baselineOnly=false){
   const mid=vxActiveManagerId();
   if(vxSyncFlight?.promise)await window._vxAwaitSync(4000);
   if(mid&&((state.squad||[]).length!==15||String(state.entry?.id||'')!==mid)&&vxTabSyncAttempted.get('planner_tp')!==mid){
    vxTabSyncAttempted.set('planner_tp',mid);
    await syncManager(true,mid);
   }
   return await tpLoadOrig(baselineOnly);
  };
 }
 if(typeof renderChips==='function'){
  const renderChipsOrig=renderChips;
  renderChips=function(){
   renderChipsOrig();
   const mid=vxActiveManagerId();
   if(mid&&(state.squad||[]).length!==15){
    vxEnsureTabSynced('chips');
    const el=document.querySelector('#chips .card');
    if(el&&!el.querySelector('.vxAutoSyncBanner')){
     const note=document.createElement('p');
     note.className='tiny vxAutoSyncBanner';
     note.textContent=managerSyncPending?('Auto-syncing your FPL squad for Manager ID #'+mid+'…'):('Using Home Manager ID #'+mid+'. Tap sync on Home if picks updated.');
     el.append(note);
    }
   }
  };
 }
})();
"""
    styles = page.index("</style></head>")
    css = page[:styles] + CSS + DASH_CSS + TOOLBAR_CSS
    for selector in (".vxHomeGrid", ".homeMatrix", "#homeHistory", ".vxHomeTable", ".hpCard"):
        css = css.replace("#pitch " + selector, ":is(#pitch,#fixtureinsights) " + selector)
    out = css + "\n" + page[styles:]
    end_marker = "</script></body></html>"
    if out.count(end_marker) != 1:
        raise RuntimeError("Home premium end script anchor changed")
    return out.replace(end_marker, cross_tab_js + "\n" + end_marker, 1)

# Manager squad recovery: explicit settled error state and retry.
