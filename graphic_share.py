"""Opt-in, browser-local graphic sharing for the hosted preview."""
import re
from functools import lru_cache
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def allowed_image(url):
    try:
        u = urlsplit(url)
        if u.scheme != "https" or u.username or u.password or u.port not in (None, 443) or u.query or u.fragment:
            return False
        if u.hostname == "resources.premierleague.com":
            return bool(re.fullmatch(r"/premierleague(?:25|26)?/(?:photos/players/(?:110x140|250x250|500x500)/p?[1-9][0-9]{0,9}|badges/(?:20|50|100|200)/t[1-9][0-9]{0,5})\.png", u.path))
        if u.hostname == "i.ytimg.com":
            return bool(re.fullmatch(r"/vi/[A-Za-z0-9_-]{11}/(?:mqdefault|hqdefault|default)\.jpg", u.path))
        return False
    except (ValueError, TypeError):
        return False

@lru_cache(maxsize=48)
def fetch_image(url):
    if not allowed_image(url):
        raise ValueError("Unsupported image URL")
    opener = build_opener(_NoRedirect())
    with opener.open(Request(url, headers={"User-Agent":"VORTEX graphic export"}), timeout=6) as response:
        mime = response.headers.get_content_type()
        data = response.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024 or not ((mime == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n")) or (mime == "image/jpeg" and data.startswith(b"\xff\xd8\xff"))):
        raise ValueError("Invalid image")
    return data, mime

def apply(page):
    old = "['telegram','TELEGRAM','@FPLVortexDailyBot']"
    if page.count(old) != 1:
        raise RuntimeError("VORTEX community anchor changed")
    page = page.replace(old, old + ",['x','X','@FPLVORTEXM']")
    # Separate constants are kept inside the existing browser script.
    old = "const HOME_CFG={"
    page = page.replace(old, old + "x:'https://x.com/FPLVORTEXM',", 1)
    old = "const SOC_ICONS={"
    page = page.replace(old, old + """x:'<svg viewBox="0 0 24 24"><path d="M18.9 2H22l-6.8 7.8L23.2 22h-6.3l-4.9-7.4L5.5 22H2.4l8-9.2L.8 2h6.5l4.5 6.8L18.9 2zm-1.1 18h1.7L6.4 4H4.6l13.2 16z"/></svg>',""", 1)
    page = page.replace("</style></head>", SHARE_CSS + "\n</style></head>", 1)
    end = "</script></body></html>"
    if page.count(end) != 1:
        raise RuntimeError("VORTEX sharing script anchor changed")
    return page.replace(end, SHARE_JS + "\n" + end, 1)

SHARE_CSS = r"""
#pitch .vxHomeMedia{grid-template-columns:minmax(0,1fr)!important}
#pitch .vxHomeMedia .socGrid{grid-template-columns:repeat(4,minmax(0,1fr))!important;gap:6px}
#pitch .vxHomeMedia .socBtn{display:flex;flex-direction:column;justify-content:center;text-align:center;align-items:center;gap:3px;min-width:0;padding:7px 3px;min-height:65px}
#pitch .vxHomeMedia .socBtn b{font-size:12px}
#pitch .vxHomeMedia .socBtn small{font-size:11px;overflow-wrap:anywhere;line-height:1.2}
#pitch .socBtn.x .socIc{background:#111;color:#fff}
@media(max-width:420px){#pitch .vxHomeMedia .socBtn b{font-size:11px}#pitch .vxHomeMedia .socBtn small{font-size:10px}}
.vxShareAnchor{position:relative}
.vxShareButton{display:inline-flex;align-items:center;justify-content:center;flex:0 0 29px;width:29px;height:29px;padding:5px;background:#143a4d;color:#7df4cc;border:1px solid #39768b;border-radius:8px;cursor:pointer;margin-left:4px;z-index:2}
.vxShareButton svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.8}
.vxShareButton:focus-visible{outline:2px solid #61d9f1;outline-offset:2px}
.vxShareCorner{position:absolute;right:5px;top:5px;margin:0}
#fixtureinsights .vxDashPanelHead .vxShareButton{margin-left:0}
#pitch .vxHomeActions .vxPitchShare{display:inline-flex!important;align-items:center!important;justify-content:center!important;gap:5px!important;width:auto!important;min-width:34px!important;height:32px!important;padding:0 10px!important;margin:0!important;flex:0 0 auto!important;flex-shrink:0!important;font-size:12px!important;font-weight:700!important;letter-spacing:.03em!important;white-space:nowrap!important}
#pitch .homeMatrix .vxMatrixHeading{position:relative;padding-inline:32px!important}
#pitch .homeMatrix .vxMatrixHeading .vxShareButton{position:absolute;right:0;top:0}
#vxShareDialog{border:1px solid #39768b;border-radius:16px;max-width:min(92vw,540px);width:540px;max-height:90dvh;overflow:auto;padding:18px;background:#102434;color:#e9f8ff;font-family:Arial,"Liberation Sans",sans-serif;box-shadow:0 12px 44px #0008;z-index:10020}
#vxShareDialog::backdrop{background:#06101dbb}
#vxShareDialog h3{margin:0 32px 8px 0;font-size:20px;color:#55efab}
#vxShareDialog p{font-size:14px;line-height:1.4}
#vxShareDialog .vxShareClose{position:absolute;right:12px;top:10px;border:0;background:transparent;color:inherit;font-size:25px;cursor:pointer}
#vxShareDialog .vxShareActions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;margin-top:12px}
#vxShareDialog .vxShareActions button{min-height:40px;padding:7px;border:1px solid #39768b;border-radius:8px;background:#183c52;color:#fff;font-weight:750;cursor:pointer}
#vxShareDialog .vxShareActions button:disabled{opacity:.4;cursor:default}
#vxShareDialog .vxShareActions .vxShareDownload{background:#087c59}
#vxShareDialog img{display:block;width:auto;max-width:100%;max-height:44dvh;object-fit:contain;margin:auto;border-radius:6px}
html[data-theme=light] #vxShareDialog{filter:none!important}
html[data-theme=light] #vxShareDialog img{filter:none}
"""
SHARE_JS = r"""
(()=> {
"use strict";
const icon='<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.7 10.5l6.6-4M8.7 13.5l6.6 4"/></svg>';
const handles=['YouTube @fplvortex','Discord discord.gg/b2npa8EgH','Telegram @FPLVortexDailyBot','X @FPLVORTEXM'];
const selector='#pitch .homeSquad,#pitch .homeMatrix,#pitch .vxHomeGrid>section,#pitch .homeVideoPanel,#manualplan .mp-pitch,#manualplan .mp-fixturepanel,#planner .tpPitch,#mpProfile .mp-profsect,#vxTeamDialog .vxTeamDetail,.page:not(#pitch):not(#settings) .card,.page:not(#pitch):not(#settings) .vx-scroll,.page:not(#pitch):not(#settings) .mp-tablewrap';
const targets=new WeakMap();
let pending=false, dialog=null, file=null, compatibleFile=null, url=null, token=0, renderer=null, caption='', sharing=false, lastShareError='';
const android=/Android/i.test(navigator.userAgent);
let prepared=null, preparing=null, prepTimer=null, renderQueue=Promise.resolve();
function normalizeText(s){return String(s||'').replace(/\s+/g,' ').trim()}
function captionOf(node,title){
 const home=node.matches('#pitch .homeSquad'),root=node.closest('#pitch'),gw=home?normalizeText(root?.querySelector('#vxDashGw')?.textContent):'';
 const tags='#FPL #FPLVortex #FantasyPremierLeague';
 const clean=s=>normalizeText(s).replace(/#[\p{L}\p{N}_]+/gu,'').trim();
 let body='';
 if(home){
  const facts=[...root.querySelectorAll('.vxHomeTop .scorebar .miniK')].map(n=>{
   const label=normalizeText(n.querySelector('span')?.textContent).toUpperCase(),v=normalizeText(n.querySelector('b')?.textContent);
   return {label,value:v};
  }).filter(x=>x.label&&x.value&&x.value!=='—');
  const find=re=>facts.find(x=>re.test(x.label));
  const points=find(/^(LIVE NET|NET|LIVE GROSS|LIVE|XPTS|POINTS|PTS|PROJECTED)$/),rank=find(/RANK/),ft=find(/^FT$/),bank=find(/BANK/);
  const stats=[];
  if(points)stats.push(points.value+' '+(/XPTS|PROJECTED/.test(points.label)?'projected pts':points.label==='LIVE NET'?'net live pts':points.label==='LIVE GROSS'?'gross live pts':points.label==='NET'?'net pts':points.label==='LIVE'?'live pts':'pts'));
  else {const raw=normalizeText(root.querySelector('.scorebar')?.textContent);const m=raw.match(/LIVE NET\s+(\d+)/i);if(m)stats.push(m[1]+' net live pts')}
  if(rank)stats.push('Rank '+rank.value);if(ft)stats.push(ft.value+' FT');if(bank)stats.push(bank.value+' bank');
  body=(gw||'Gameweek squad')+' | FPL VORTEX\n'+(stats.length?stats.join(' · ')+'\n':'')+'Starting XI, captaincy and bench in focus. What would you change?';
 }else{
  const name=clean(title).replace(/\s*·\s*/g,' | ');
  const note=clean([...node.querySelectorAll('[data-share-caption],figcaption,.matrixNote,.hpNote,.vxHomeNote,.mp-note')].find(n=>n.getClientRects().length)?.textContent);
  body='FPL VORTEX | '+name+'\n'+(note?note+'\n':'')+'The numbers behind the next FPL decision.';
 }
 return body.replace(/#[\p{L}\p{N}_]+/gu,'').slice(0,280-tags.length-2).trim()+'\n\n'+tags;
}
function snapshotKey(node){
 if(!node?.isConnected||!node.getClientRects().length)return '';
 const home=node.matches('#pitch .homeSquad'),active=home&&node.dataset.vxDashWeek==='other'?node.querySelector('#vxDashOther'):node;
 if(!active)return '';
 const visible=Array.from(active.querySelectorAll('.pitchWrap,.benchBox')).filter(n=>n.getClientRects().length);
 if(home&&!visible.length)return '';
 const top=home?node.closest('#pitch')?.querySelector('.vxHomeMetrics'):null;
 const parts=home?[top,...visible].filter(Boolean):[node];
 return JSON.stringify([document.documentElement.dataset.theme,Math.round(node.getBoundingClientRect().width),home?node.closest('#pitch')?.querySelector('#vxDashGw')?.textContent:'',captionOf(node,titleOf(node)),...parts.map(p=>[normalizeText(p.textContent.replace(/×/g,'')),[...p.querySelectorAll('img')].map(i=>i.currentSrc||i.src),[...p.querySelectorAll('.pCard,.homeChip')].map(i=>i.className),Math.round(p.getBoundingClientRect().height)])]);
}
function canNative(){try{return typeof navigator.share==='function'&&typeof navigator.canShare==='function'&&navigator.canShare({files:[new File(['test'],'vortex.png',{type:'image/png'})]})}catch(_){return false}}
function fileFor(blob,title){const jpeg=blob.type==='image/jpeg';return new File([blob],'FPL-VORTEX-'+title.replace(/[^a-z0-9]+/gi,'-').slice(0,65)+'-'+new Date().toISOString().slice(0,10)+(jpeg?'.jpg':'.png'),{type:jpeg?'image/jpeg':'image/png'})}
function compatibleFor(result,title){return result.jpeg?fileFor(result.jpeg,title):null}
function preferredFile(png,jpg){return (android||png?.size>5*1024*1024)&&nativeSupported(jpg)?jpg:nativeSupported(png)?png:nativeSupported(jpg)?jpg:null}
function enqueuePNG(node,title){
 const work=renderQueue.then(()=>createPNG(node,title));renderQueue=work.catch(()=>{});return work
}
function prepareHome(){
 if(dialog?.open||sharing||!canNative()||document.visibilityState==='hidden')return;
 const node=document.querySelector('#pitch .homeSquad'),key=snapshotKey(node);
 if(!key||prepared?.key===key||preparing)return;
 const title=titleOf(node),text=captionOf(node,title);
 const task={key,promise:null};preparing=task;
 task.promise=enqueuePNG(node,title).then(result=>{
  if(snapshotKey(node)===key&&!result.missing){prepared={key,file:fileFor(result.blob,title),compatibleFile:compatibleFor(result,title),caption:text,...result};node.querySelector('.vxPitchShare')?.setAttribute('data-share-ready','true')}
  return result
 }).catch(()=>null).finally(()=>{if(preparing===task)preparing=null});
}
function schedulePrepare(){clearTimeout(prepTimer);prepTimer=setTimeout(prepareHome,650)}
function titleOf(node){
 if(node.matches('.homeSquad,.tpPitch,.mp-pitch'))return 'MY PITCH';
 if(node.matches('.homeMatrix'))return 'FIXTURE DIFFICULTY RATING TABLE · '+(node.querySelector('.matrixMode.active')?.textContent?.trim()||'FDR');
 return node.querySelector('h2,h3,h4')?.textContent?.trim()||node.closest('.page')?.id?.replaceAll('-',' ').toUpperCase()||'VORTEX GRAPHIC';
}
function attach(){
 pending=false;
 for(const node of document.querySelectorAll(selector)){
   if(node.closest('#vxShareDialog,#vxShareStage'))continue;
   if(node.matches('.vx-scroll,.mp-tablewrap')&&node.parentElement?.closest('.card,.mp-fixturepanel'))continue;
   if(!node.querySelector('table,canvas,svg,.pitchWrap,.mp-field,.pCard,.mp-chart,.vxProfileKpis,.mp-transferbar,.dbRow,.homeVideoGrid,.vxForecastChart,.mp-statrow,.mp-pointsummary,.vxProfileFixtureTable,.mp-proftabs,.vxHomeTable,.lvRow')&&!node.matches('.homeSquad,.homeMatrix,.tpPitch,.mp-pitch'))continue;
   const home=node.matches('#pitch .homeSquad');
   const pitch=home?(node.dataset.vxDashWeek==='other'?node.querySelector('#vxDashOther .pitchWrap'):node.querySelector(':scope > .pitchWrap')):null;
   const homeActions=home?node.closest('#pitch')?.querySelector('.vxHomeTop .vxHomeActions'):null;
   const homeMount=homeActions||pitch;
   const existing=targets.get(node);
   if(existing?.isConnected){
     if(!home)continue;
     if(homeMount&&pitch){
       if(existing.parentElement!==homeMount){
         existing.classList.remove('vxShareCorner');
         existing.classList.add('vxPitchShare');
         if(homeActions&&homeMount===homeActions)homeActions.append(existing);
         else homeMount.prepend(existing);
       }
       continue;
     }
     if(node.dataset.vxDashWeek==='other'||existing.classList.contains('vxPitchShare'))existing.remove();
     else continue;
   }
   if(home&&node.dataset.vxDashWeek==='other'&&!pitch)continue;
   const head=home?(node.dataset.vxDashWeek==='other'?node.querySelector('#vxDashOther .sectionHead'):node.querySelector(':scope > .pitchHead')):node.querySelector('.vxDashPanelHead .vxDashPanelTools,.sectionHead,.hpHead,.mp-sectionbar,.tp90Head,h4,h3');
   const button=document.createElement('button');button.type='button';button.className='vxShareButton';button.innerHTML=icon;button.title='Share as PNG';button.setAttribute('aria-label','Share '+titleOf(node)+' as PNG');
   button.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();openShare(node,button)});
   if(home&&homeMount&&pitch){
     button.classList.add('vxPitchShare');
     if(homeActions&&homeMount===homeActions)homeActions.append(button);
     else homeMount.prepend(button);
   }
   else if(head&&!head.matches('h3,h4'))head.append(button);else{node.classList.add('vxShareAnchor');button.classList.add('vxShareCorner');node.append(button)}
   targets.set(node,button);
 }
 schedulePrepare();
}
function queue(){if(!pending){pending=true;requestAnimationFrame(attach)}}
new MutationObserver(records=>{if(records.some(r=>[...r.addedNodes,...r.removedNodes].some(n=>n.nodeType===1&&!n.matches('.vxShareButton,#vxShareDialog,#vxShareStage')&&!n.closest('#vxShareDialog,#vxShareStage'))))queue()}).observe(document.body,{childList:true,subtree:true});
queue();
window.addEventListener('resize',schedulePrepare,{passive:true});
document.addEventListener('visibilitychange',schedulePrepare);
function loadRenderer(){
 if(typeof window.html2canvas==='function')return Promise.resolve(window.html2canvas);
 if(renderer)return renderer;
 renderer=(async()=>{
  const sources=['https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js','https://unpkg.com/html2canvas@1.4.1/dist/html2canvas.min.js'];
  for(const src of sources){
   try{return await new Promise((resolve,reject)=>{
    const s=document.createElement('script');s.src=src;s.integrity='sha256-6H5VB5QyLldKH9oMFUmjxw2uWpPZETQXpCkBaDjquMs=';s.crossOrigin='anonymous';s.referrerPolicy='no-referrer';
    const fail=()=>{clearTimeout(timer);s.remove();reject(Error('Renderer unavailable'))};
    const timer=setTimeout(fail,10000);s.onload=()=>{clearTimeout(timer);typeof window.html2canvas==='function'?resolve(window.html2canvas):fail()};s.onerror=fail;document.head.append(s);
   })}catch(_){}
  }
  throw Error('Image renderer could not load. Check connection and retry.');
 })().catch(e=>{renderer=null;throw e});
 return renderer;
}
const excluded='.vxShareButton,.vxChipClose,.tools,.manualDetails,.idBar,.sourceLine,.vxPager,.mp-profileclose,.vxTeamClose,.mp-profile-actions,.mp-proftabs,.matrixSwipe,.vxPager button,.mp-controls,.mp-infobtn,script,iframe,video,input,select,textarea';
const expand='.teamTable,.tableWrap,.vxHomeScroll,.mp-tablewrap,.vxProfileFixtureScroll,.mp-weektable,.vx-scroll,.mp-chart,.mp-profilefixtures';
function safeClone(node){
 const copy=node.cloneNode(true),src=[node,...node.querySelectorAll('*')],dst=[copy,...copy.querySelectorAll('*')];
 for(let i=0;i<src.length;i++){
  const s=src[i],d=dst[i],cs=getComputedStyle(s);
  if(d instanceof HTMLElement||d instanceof SVGElement){
   for(const key of cs)d.style.setProperty(key,cs.getPropertyValue(key),'important');
   if(s.matches(expand)||s.id==='teamMatrix')d.setAttribute('data-vx-export-expand','1');d.removeAttribute('id');d.removeAttribute('onclick');d.removeAttribute('onload');d.removeAttribute('onerror');d.removeAttribute('tabindex');
   if(cs.position==='sticky'||cs.position==='fixed'){d.style.setProperty('position','relative','important');d.style.setProperty('top','auto','important');d.style.setProperty('left','auto','important');d.style.setProperty('right','auto','important');d.style.setProperty('bottom','auto','important')}
   if(s instanceof HTMLImageElement){
    d.dataset.vxSrc=s.currentSrc||s.src;d.removeAttribute('srcset');d.removeAttribute('sizes');d.loading='eager';
    if(s.matches('.mp-photo,.vxHomePortrait .photo,.pCard .photo')){
     d.style.setProperty('width','auto','important');
     d.style.setProperty('max-width','100%','important');
     d.style.setProperty('margin-inline','auto','important');
     d.style.setProperty('display','block','important');
    }
   }
   if(s instanceof HTMLCanvasElement){const img=document.createElement('img');img.src=s.toDataURL('image/png');img.style.cssText=d.style.cssText;d.replaceWith(img)}
  }
 }
 copy.querySelectorAll(excluded).forEach(n=>n.remove());
 for(const e of [copy,...copy.querySelectorAll('[data-vx-export-expand]')]){
  for(const [k,v] of Object.entries({overflow:'visible','overflow-x':'visible','overflow-y':'visible',height:'auto','max-height':'none','min-height':'0px','max-width':'none',flex:'none'}))e.style.setProperty(k,v,'important');
 }
 for(const e of copy.querySelectorAll('[data-vx-export-expand],.homeMatrix,.mp-profileinner')){e.style.setProperty('height','auto','important');e.style.setProperty('max-height','none','important');e.style.setProperty('width','100%','important');e.style.setProperty('max-width','none','important')}
 if(node.matches('#pitch .homeSquad,#manualplan .mp-pitch,#planner .tpPitch')){
  for(const e of copy.querySelectorAll('.mp-field,.mp-line,.mp-pitchbrand,.pitchWrap,.benchBox')){e.style.setProperty('width','100%','important');e.style.setProperty('max-width','100%','important');e.style.setProperty('box-sizing','border-box','important')}
  for(const e of copy.querySelectorAll('.mp-bench')){e.style.setProperty('width','auto','important');e.style.setProperty('max-width','none','important');e.style.setProperty('box-sizing','border-box','important')}
  for(const e of copy.querySelectorAll('.mp-portrait')){e.style.setProperty('display','flex','important');e.style.setProperty('justify-content','center','important');e.style.setProperty('align-items','flex-end','important')}
 }
 for(const e of copy.querySelectorAll('table')){e.style.setProperty('width','max-content','important');e.style.setProperty('min-width','100%','important');e.style.setProperty('max-width','none','important')}
 copy.style.setProperty('width','100%','important');copy.style.setProperty('margin','0','important');copy.style.setProperty('box-sizing','border-box','important');
 return copy;
}
function blobData(blob){return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(blob)})}
async function embedImage(img,cache){
 const src=img.dataset.vxSrc||img.src;
 if(!src||src.startsWith('data:'))return true;
 if(!cache.has(src))cache.set(src,(async()=>{
  let u=new URL(src,location.href),r;
  if(u.origin===location.origin)r=await fetch(u,{credentials:'same-origin',signal:AbortSignal.timeout(10000)});
  else{try{r=await fetch(u,{mode:'cors',credentials:'omit',signal:AbortSignal.timeout(6000)});if(!r.ok)throw Error()}catch(_){r=await fetch('/api/share-image?url='+encodeURIComponent(u.href),{credentials:'same-origin',signal:AbortSignal.timeout(12000)})}}
  if(!r.ok)throw Error('Image unavailable');return blobData(await r.blob());
 })());
 try{img.src=await cache.get(src);await img.decode();return true}catch(_){img.removeAttribute('src');img.style.visibility='hidden';return false}
}
function homeExport(node){
 const copy=safeClone(node);
 // Export only the currently visible gameweek, never hidden live/alternate squads.
 [...copy.children].forEach(c=>{if(c.style.getPropertyValue('display')==='none')c.remove()});
 const root=node.closest('#pitch'),top=root?.querySelector('.vxHomeTop'),metrics=top?.querySelector('.vxHomeMetrics')||top?.querySelector('.scorebar');
 const content=document.createElement('div');content.style.cssText='display:flex;flex-direction:column;gap:8px;width:100%;min-width:0;box-sizing:border-box';
 if(top){
  const header=document.createElement('div');header.style.cssText='display:flex;flex-direction:column;gap:5px;padding:6px;box-sizing:border-box;border:1px solid #365d78;border-radius:10px;background:'+getComputedStyle(top).backgroundColor;
  const gw=top.querySelector('#vxDashGw');if(gw){const label=document.createElement('div');label.textContent=gw.textContent;label.style.cssText='font-size:16px;font-weight:800;color:#55efab';header.append(label)}
  if(metrics){
   const m=safeClone(metrics);
   m.style.setProperty('display','grid','important');
   m.style.setProperty('grid-template-columns',metrics.matches('.scorebar')?'repeat(5,minmax(0,1fr))':'minmax(0,1fr)','important');
   m.style.setProperty('grid-template-rows','auto','important');
   m.style.setProperty('grid-template-areas','none','important');
   m.style.setProperty('gap','5px','important');
   for(const c of m.querySelectorAll('.scorebar,.vxHomeChipStrip')){c.style.setProperty('width','100%','important');c.style.setProperty('max-width','none','important');c.style.setProperty('grid-area','auto','important');c.style.setProperty('height','auto','important')}
   for(const c of m.querySelectorAll('.miniK,.homeChip')){c.style.setProperty('width','auto','important');c.style.setProperty('min-width','0','important');c.style.setProperty('max-width','none','important')}
   header.append(m);
  }
  content.append(header);
 }
 content.append(copy);return content;
}
function makeStage(node,title){
 const stage=document.createElement('div');stage.id='vxShareStage';stage.setAttribute('aria-hidden','true');
 const light=document.documentElement.dataset.theme==='light';
 const visibleWidth=Math.ceil(node.getBoundingClientRect().width);
 const scrollWidths=[...node.querySelectorAll(expand)].map(n=>n.scrollWidth+32);
 const home=node.matches('#pitch .homeSquad');
 const pitchCard=node.matches('#pitch .homeSquad,#manualplan .mp-pitch,#planner .tpPitch');
 // Keep pitch graphics proportional to their live pitch width so mobile exports
 // stay full-page portrait instead of stranding a narrow pitch inside 800px.
 const compact=pitchCard&&visibleWidth<560;
 const pad=compact?10:16;
 const width=pitchCard?Math.max(320,visibleWidth+pad*2):Math.min(3000,Math.max(800,visibleWidth+32,...scrollWidths));
 stage.style.cssText='position:absolute;left:-100000px;top:0;width:'+width+'px;box-sizing:border-box;background:'+(light?'#071522':'#071522')+';color:#e6f3fa;padding:'+pad+'px;font:16px Arial,sans-serif;overflow:visible;pointer-events:none';
 const header=document.createElement('div');header.style.cssText='display:flex;align-items:center;gap:'+(compact?8:12)+'px;margin-bottom:'+(compact?8:12)+'px;padding-bottom:'+(compact?7:9)+'px;border-bottom:1px solid #365d78';
 const logo=document.createElement('img');logo.src='/logo.png';logo.alt='FPL VORTEX';logo.style.cssText='width:auto;max-width:'+(compact?132:204)+'px;height:'+(compact?44:68)+'px;object-fit:contain;filter:none';header.append(logo);
 const label=document.createElement('div');const brand=document.createElement('strong');brand.textContent='FPL VORTEX';brand.style.cssText='display:block;color:#55efab;font-size:'+(compact?18:24)+'px;font-weight:900';const sub=document.createElement('div');sub.textContent=title;sub.style.cssText='color:#d8dee9;font-size:'+(compact?13:16)+'px;font-weight:700';label.append(brand,sub);header.append(label);
 const content=home?homeExport(node):safeClone(node);
 const foot=document.createElement('div');foot.style.cssText='margin-top:'+(compact?8:12)+'px;border-top:1px solid #365d78;padding-top:'+(compact?8:10)+'px;display:grid;grid-template-columns:repeat('+(width<560?2:4)+',minmax(0,1fr));gap:'+(width<560?'5px 8px':'8px')+';font-size:'+(width<560?11:13)+'px;font-weight:700;color:#d8dee9;text-align:center;overflow-wrap:anywhere';
 handles.forEach((h,i)=>{let el=document.createElement('span');el.textContent=h;el.style.color=['#ff7b85','#a6adff','#61d9f1','#d8dee9'][i];foot.append(el)});
 stage.append(header,content,foot);document.body.append(stage);
 return {stage,light,home,pitchCard};
}
async function createPNG(node,title){
 // Snapshot the actual selected view synchronously before network/render awaits.
 const {stage,light,home,pitchCard}=makeStage(node,title);
 try{
  const render=await loadRenderer();
  const images=[...stage.querySelectorAll('img')],cache=new Map();
  const results=new Array(images.length);let next=0;await Promise.all(Array.from({length:Math.min(6,images.length)},async()=>{while(next<images.length){let i=next++;results[i]=await embedImage(images[i],cache)}}));
  if(!results[0])throw Error('VORTEX logo could not load; retry export.');
  const width=Math.ceil(stage.scrollWidth),height=Math.ceil(stage.scrollHeight);
  if(width>3200||height>10000)throw Error('Graphic is too large. Choose a smaller section.');
  const scale=pitchCard?Math.min(4,3840/Math.max(width,height)):Math.min(2,Math.sqrt(16000000/(width*height)),4096/Math.max(width,height));
  if(!(scale>0))throw Error('Invalid graphic size.');
  const options={scale,backgroundColor:null,width,height,logging:false,useCORS:true,allowTaint:false,removeContainer:true,windowWidth:Math.max(innerWidth,width),windowHeight:Math.max(innerHeight,height),onclone:(doc)=>{let n=doc.getElementById('vxShareStage');n.style.left='0';n.style.top='0';doc.documentElement.style.filter='none';if(light)n.style.filter='invert(1) hue-rotate(180deg)'}};
  let canvas,approximate=false;
  const validate=c=>{
   if(!c?.width||!c?.height)throw Error('Empty capture');
   const ctx=c.getContext('2d'),px=ctx.getImageData(0,0,Math.min(32,c.width),Math.min(32,c.height)).data;
   if(!px.some((v,i)=>i%4===3&&v))throw Error('Empty capture');
   // Detect a solid background masquerading as a successful render.
   const sample=document.createElement('canvas');sample.width=sample.height=32;const sc=sample.getContext('2d');sc.drawImage(c,0,0,32,32);const colors=sc.getImageData(0,0,32,32).data;let min=255,max=0;
   for(let j=0;j<colors.length;j+=4){const v=(colors[j]+colors[j+1]+colors[j+2])/3;min=Math.min(min,v);max=Math.max(max,v)}
   if(max-min<12)throw Error('Blank capture');return c
  };
  const modes=android?[false,true]:[true,false];
  let failure;
  for(const foreignObjectRendering of modes){
   try{canvas=validate(await render(stage,{...options,backgroundColor:foreignObjectRendering?null:'#071522',foreignObjectRendering}));approximate=light&&!foreignObjectRendering;break}catch(e){failure=e;canvas=null}
  }
  if(!canvas&&pitchCard){
   try{const smaller=validate(await render(stage,{...options,scale:Math.min(2,scale),backgroundColor:'#071522',foreignObjectRendering:false}));canvas=document.createElement('canvas');canvas.width=Math.round(width*scale);canvas.height=Math.round(height*scale);const c=canvas.getContext('2d');c.imageSmoothingEnabled=true;c.imageSmoothingQuality='high';c.drawImage(smaller,0,0,canvas.width,canvas.height);smaller.width=smaller.height=0;approximate=true}catch(e){failure=e;canvas=null}
  }
  if(!canvas)throw Error('Image rendering failed: '+(failure?.name||'CanvasError')+'. Retry or open in Chrome.');
  const encode=(type,quality)=>new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Image encoding failed: '+type)),type,quality));
  const blob=await encode('image/png');
  let jpeg=null;try{for(const q of [.94,.88,.80]){jpeg=await encode('image/jpeg',q);if(jpeg.size<=4.5*1024*1024)break}}catch(_){}
  const result={blob,jpeg,missing:results.filter(x=>!x).length,approximate,width:canvas.width,height:canvas.height};
  canvas.width=canvas.height=0;return result;
 }finally{stage.remove()}
}
function release(){if(url)URL.revokeObjectURL(url);url=null;file=null;compatibleFile=null;caption='';lastShareError=''}
function buildDialog(){
 if(dialog?.isConnected)return dialog;
 dialog=document.createElement('dialog');dialog.id='vxShareDialog';dialog.setAttribute('aria-labelledby','vxShareTitle');
 dialog.innerHTML='<button class="vxShareClose" type="button" aria-label="Close">×</button><h3 id="vxShareTitle">SHARE GRAPHIC</h3><p role="status" id="vxShareStatus"></p><img id="vxSharePreview" alt="PNG preview" hidden><div class="vxShareActions"><button type="button" data-action="native">Share image</button><button type="button" data-action="compatible">Share JPEG</button><button type="button" data-action="copy">Copy caption</button><button type="button" class="vxShareDownload" data-action="download">Download PNG</button><button type="button" data-action="x">X</button><button type="button" data-action="facebook">Facebook</button><button type="button" data-action="messenger">Messenger</button><button type="button" data-action="retry">Retry image</button></div><label for="vxShareCaption">Caption</label><textarea id="vxShareCaption" rows="4" readonly style="width:100%;box-sizing:border-box;resize:vertical"></textarea><p>Native sharing sends the image and caption together. Share JPEG uses the same 4K dimensions with a smaller file. Some apps ignore captions. If native sharing is blocked, open this page in Chrome or download the PNG and copy its caption.</p>';
 dialog.querySelector('.vxShareClose').onclick=()=>dialog.close();
 dialog.addEventListener('close',()=>{if(!dialog.open){token++;release();schedulePrepare()}});
 dialog.querySelectorAll('[data-action]').forEach(b=>b.addEventListener('click',()=>shareAction(b.dataset.action)));
 document.body.append(dialog);return dialog;
}
function download(){if(!file||!url)return;const a=document.createElement('a');a.href=url;a.download=file.name;document.body.append(a);a.click();a.remove()}
function nativeSupported(f=file){try{return !!(f&&navigator.share&&(!navigator.canShare||navigator.canShare({files:[f]})))}catch(_){return false}}
function nativeDiagnostic(f){
 const policy=document.permissionsPolicy||document.featurePolicy;
 return 'Browser: '+(window.isSecureContext?'secure':'insecure')+'; '+(window.top===window.self?'top-level':'embedded')+'; file '+(f?Math.round(f.size/1024)+' KB '+f.type:'unavailable')+(policy?.allowsFeature&&!policy.allowsFeature('web-share')?'; web-share policy blocked':'');
}
async function nativeShareNow(current=preferredFile(file,compatibleFile),text=caption){
 if(sharing||!nativeSupported(current))return false;
 const currentToken=token;sharing=true;
 try{
  await navigator.share({files:[current],text});
  if(currentToken===token&&dialog?.open)dialog.close();return true
 }catch(e){
  if(currentToken!==token)return true;
  if(e.name==='AbortError'){if(dialog?.open)dialog.close();return true}
  lastShareError=(e.name||'ShareError')+(e.message?': '+e.message:'');
  if(dialog?.open)dialog.querySelector('#vxShareStatus').textContent='Image ready. Native share blocked ('+lastShareError+'). '+nativeDiagnostic(current)+'. Try Share JPEG or open this page in Chrome.';
  return false;
 }finally{sharing=false}
}
let retryNode=null,retryTrigger=null;
async function shareAction(action){
 if(action==='retry'){if(retryNode?.isConnected)openShare(retryNode,retryTrigger,true);return}
 if(action==='copy'){
  const field=dialog.querySelector('#vxShareCaption');field.focus();field.select();
  try{if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(caption);else if(!document.execCommand('copy'))throw Error();dialog.querySelector('#vxShareStatus').textContent='Caption copied.'}catch(_){dialog.querySelector('#vxShareStatus').textContent='Caption selected. Copy it using your device.'}return
 }
 if(!file)return;
 if(action==='native'||action==='compatible'){
  const target=action==='compatible'?compatibleFile:preferredFile(file,compatibleFile);
  if(!nativeSupported(target)){dialog.querySelector('#vxShareStatus').textContent='Native file sharing unavailable. '+nativeDiagnostic(target)+'. Open in Chrome or download.';return}
  await nativeShareNow(target,caption);return
 }
 if(action==='download'){download();return}
 download();const links={x:'https://x.com/intent/post?text='+encodeURIComponent(caption),facebook:'https://www.facebook.com/',messenger:'https://www.messenger.com/'};
 if(links[action])window.open(links[action],'_blank','noopener,noreferrer');
 dialog.querySelector('#vxShareStatus').textContent='PNG downloaded. Attach it in '+({x:'X',facebook:'Facebook',messenger:'Messenger'}[action]||'your app')+'.';
}
async function openShare(node,trigger,force=false){
 if(sharing)return;
 retryNode=node;retryTrigger=trigger;
 const title=titleOf(node),key=snapshotKey(node),text=captionOf(node,title);
 const ready=!force&&key&&prepared?.key===key?prepared:null;
 // A ready file is handed off inside the original click, with no intervening await.
 const direct=ready&&preferredFile(ready.file,ready.compatibleFile);
 if(direct){
  if(await nativeShareNow(direct,ready.caption))return;
 }
 const directError=lastShareError;
 let d=buildDialog();release();const id=++token;
 caption=text;d.querySelector('#vxShareCaption').value=caption;
 d.querySelector('#vxShareTitle').textContent=title;const status=d.querySelector('#vxShareStatus'),preview=d.querySelector('#vxSharePreview');
 status.textContent='Preparing branded PNG…';preview.hidden=true;preview.removeAttribute('src');d.querySelectorAll('[data-action]').forEach(b=>b.disabled=true);
 if(!d.open)d.showModal();
 try{
  const result=ready||(!force&&key&&preparing?.key===key?await preparing.promise:null)||await enqueuePNG(node,title);
  if(id!==token||!d.open)return;
  const {blob,missing,approximate,width,height}=result;
  file=result.file||fileFor(blob,title);compatibleFile=result.compatibleFile||compatibleFor(result,title);url=URL.createObjectURL(blob);preview.src=url;preview.hidden=false;
  if(key&&node.matches('#pitch .homeSquad')&&snapshotKey(node)===key&&!missing)prepared={key,file,compatibleFile,caption,...result};
  const target=preferredFile(file,compatibleFile),supported=!!target;
  status.textContent='PNG ready. '+width+' × '+height+' px. '+(missing?missing+' image asset(s) unavailable; check preview. ':'')+(directError?'Native share blocked ('+directError+'). ':'')+(supported?'Tap Share image to open the native share sheet.':'Native file sharing unavailable. '+nativeDiagnostic(file)+'. Open in Chrome or download.');if(approximate)status.textContent+=' Rendering used a compatibility fallback.';
  d.querySelectorAll('[data-action]').forEach(b=>b.disabled=b.dataset.action==='native'?!supported:b.dataset.action==='compatible'?!nativeSupported(compatibleFile):false);
  // Never call native sharing after a cold asynchronous render. Require a fresh tap.
 }catch(e){if(id===token&&d.open){status.textContent='Image preparation failed: '+(e.message||e.name||'Unknown error');d.querySelector('[data-action=retry]').disabled=false;d.querySelector('[data-action=copy]').disabled=false}}
}
})();
"""
