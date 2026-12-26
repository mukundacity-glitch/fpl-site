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
.vxShareButton svg,#vxTopShareBtn svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.8}
.vxShareButton:focus-visible,#vxTopShareBtn:focus-visible{outline:2px solid #61d9f1;outline-offset:2px}
.vxShareCorner{position:absolute;right:5px;top:5px;margin:0}
#vxTopShareBtn{display:inline-flex;align-items:center;gap:5px;min-height:30px;padding:0 10px;border:1px solid #39768b;border-radius:8px;background:#143a4d;color:#7df4cc;font-size:12px;font-weight:750;cursor:pointer;white-space:nowrap}
#vxTopShareBtn:hover{background:#1b4b63;border-color:#5ddce7}
@media(max-width:520px){#vxTopShareBtn span{display:none}#vxTopShareBtn{padding:0 7px}}
#fixtureinsights .vxDashPanelHead .vxShareButton{margin-left:0}
#pitch .vxHomeActions .vxPitchShare{display:inline-flex!important;align-items:center!important;justify-content:center!important;gap:5px!important;width:auto!important;min-width:34px!important;height:32px!important;padding:0 10px!important;margin:0!important;flex:0 0 auto!important;flex-shrink:0!important;font-size:12px!important;font-weight:700!important;letter-spacing:.03em!important;white-space:nowrap!important}
#pitch .homeMatrix .vxMatrixHeading{position:relative;padding-inline:32px!important}
#pitch .homeMatrix .vxMatrixHeading .vxShareButton{position:absolute;right:0;top:0}
#manualplan .mp-week-actions .vxPitchShare{display:inline-flex!important;align-items:center!important;justify-content:center!important;gap:4px!important;width:30px!important;min-width:30px!important;height:30px!important;min-height:30px!important;padding:0!important;margin:0!important;flex:0 0 auto!important;border-radius:8px!important;cursor:pointer!important}
#vxShareStage [data-vx-export-expand]{overflow:visible!important;height:auto!important;max-height:none!important;max-width:none!important;flex:none!important}
#vxShareStage th,#vxShareStage thead,#vxShareStage .vx-fc-topbar{position:relative!important;top:auto!important;left:auto!important}
#vxShareStage table{width:max-content!important;min-width:100%!important;max-width:none!important}
#vxShareDialog{border:1px solid #39768b;border-radius:16px;max-width:min(94vw,560px);width:560px;max-height:92dvh;overflow:auto;padding:16px;background:#0d1f2e;color:#f1f7fb;font-family:inherit;box-shadow:0 16px 48px #000a;z-index:10020}
#vxShareDialog::backdrop{background:#040c16cc;backdrop-filter:blur(4px)}
#vxShareDialog h3{margin:0 32px 6px 0;font-size:18px;font-weight:800;color:#5ddce7;letter-spacing:.02em}
#vxShareDialog p{font-size:12.5px;line-height:1.4;color:#a7bacb;margin:6px 0}
#vxShareDialog .vxShareClose{position:absolute;right:12px;top:10px;border:0;background:transparent;color:#a7bacb;font-size:25px;cursor:pointer;line-height:1}
#vxShareDialog .vxShareClose:hover{color:#fff}
#vxShareDialog .vxShareScopeRow{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:4px 0 8px}
#vxShareDialog .vxShareScopeSeg{display:inline-flex;gap:3px;padding:2px;background:#091723;border:1px solid #294357;border-radius:8px}
#vxShareDialog .vxShareScopeSeg button{min-height:26px;padding:0 10px;border:0;border-radius:6px;background:transparent;color:#94a3b8;font-size:11.5px;font-weight:750;cursor:pointer}
#vxShareDialog .vxShareScopeSeg button.is-on{background:#143a4d;color:#7df4cc}
#vxShareDialog .vxShareActions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px;margin-top:10px}
#vxShareDialog .vxShareSocial{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:7px}
#vxShareDialog .vxShareActions button,#vxShareDialog .vxShareSocial a.vxShareSocLink{display:inline-flex;align-items:center;justify-content:center;text-decoration:none;min-height:38px;padding:6px 8px;border:1px solid #35536a;border-radius:8px;background:#142b3e;color:#f8fafc;font-size:12.5px;font-weight:750;cursor:pointer;transition:background .15s,border-color .15s;box-sizing:border-box}
#vxShareDialog .vxShareActions button:hover:not(:disabled),#vxShareDialog .vxShareSocial a.vxShareSocLink:hover{border-color:#5ddce7;background:#1b3850}
#vxShareDialog .vxShareActions button:disabled,#vxShareDialog .vxShareSocial a.vxShareSocLink[aria-disabled="true"]{opacity:.4;pointer-events:none}
#vxShareDialog .vxShareActions .vxShareDownload{background:#087d60;border-color:#10b981;color:#fff}
#vxShareDialog .vxShareActions .vxShareNative{background:#205fb7;border-color:#60a5fa;color:#fff}
#vxShareDialog .vxShareSocial .is-x{background:#0f172a;border-color:#475569}
#vxShareDialog .vxShareSocial .is-wa{background:#0e6d3b;border-color:#22c55e}
#vxShareDialog .vxShareSocial .is-tg{background:#0f6f99;border-color:#38bdf8}
#vxShareDialog .vxShareSocial .is-rd{background:#b44010;border-color:#f97316}
#vxShareDialog .vxShareSocial .is-fb{background:#1855b5;border-color:#60a5fa}
#vxShareDialog .vxShareSocial .is-li{background:#0a588a;border-color:#38bdf8}
#vxShareDialog .vxShareCapHead{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:10px;margin-bottom:5px;flex-wrap:wrap}
#vxShareDialog .vxShareCapHead label{font-size:12px;font-weight:750;color:#5ddce7;text-transform:uppercase;letter-spacing:.04em}
#vxShareDialog .vxShareMeta{font-size:11.5px;font-weight:700;color:#7df4cc}
#vxShareDialog .vxShareMeta.is-over{color:#fbbf24}
#vxShareDialog .vxShareNextQ{min-height:28px;padding:3px 10px;border:1px solid #35536a;border-radius:7px;background:#142b3e;color:#f8fafc;font-size:11.5px;font-weight:700;cursor:pointer}
#vxShareDialog .vxShareNextQ:hover{border-color:#5ddce7;color:#5ddce7}
#vxShareDialog textarea{width:100%;box-sizing:border-box;resize:vertical;background:#091723;color:#f8fafc;border:1px solid #35536a;border-radius:9px;padding:9px 10px;font:inherit;font-size:13px;line-height:1.42}
#vxShareDialog textarea:focus{outline:2px solid #5ddce7;outline-offset:1px}
#vxShareDialog img{display:block;width:auto;max-width:100%;max-height:40dvh;object-fit:contain;margin:6px auto;border-radius:8px;border:1px solid #294357}
#vxShareDialog .vxShareSubBtns{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:7px}
#vxShareDialog .vxShareSubBtns button{min-height:34px;padding:5px 8px;border:1px solid #294357;border-radius:8px;background:#102333;color:#cbd5e1;font-size:12px;font-weight:700;cursor:pointer}
#vxShareDialog .vxShareSubBtns button:disabled{opacity:.4;cursor:default}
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
let attachTimer=null, rafPending=false, dialog=null, file=null, compatibleFile=null, pngBlob=null, url=null, token=0, renderer=null, caption='', sharing=false, lastShareError='';
const android=/Android/i.test(navigator.userAgent);
let renderQueue=Promise.resolve();
let retrySectionNode=null, retryPageNode=null, retryTrigger=null, shareScope='page';
let captionOptions=[], captionIdx=0;

function normalizeText(s){return String(s||'').replace(/\s+/g,' ').trim()}
function activeGwNum(){
  try{
    const gwTxt=normalizeText(document.querySelector('#pitch #vxDashGw,#manualplan .mp-gw-nav b')?.textContent);
    const m=gwTxt.match(/\d+/);
    if(m)return Number(m[0]);
    if(typeof state!=='undefined'&&Number(state.gw)>0)return Number(state.gw);
  }catch(_){}
  return 0;
}
function enforceSocialCaption(rawText,fallbackGw){
  const gw=Number(fallbackGw)||activeGwNum();
  const raw=String(rawText||'').trim();
  const found=(raw.match(/#[\p{L}\p{N}_]+/gu)||[]);
  const seen=new Set(),tags=[];
  for(const t of found){
    const low=t.toLowerCase();
    if(!seen.has(low)){seen.add(low);tags.push(t);if(tags.length===3)break;}
  }
  const defaults=['#FPL',gw?'#GW'+gw:'#FPLVortex','#FPLVortex','#FantasyPremierLeague','#PremierLeague'];
  for(const d of defaults){
    if(tags.length>=3)break;
    const low=d.toLowerCase();
    if(!seen.has(low)){seen.add(low);tags.push(d);}
  }
  const tagLine=tags.slice(0,3).join(' ');
  let body=raw.replace(/#[\p{L}\p{N}_]+/gu,'').replace(/[ \t]+\n/g,'\n').replace(/\n{3,}/g,'\n\n').replace(/[ \t]{2,}/g,' ').trim();
  const maxBody=Math.max(0,280-tagLine.length-2);
  if(body.length>maxBody){
    if(maxBody>1){
      let cut=body.slice(0,maxBody-1).trimEnd();
      const sp=cut.lastIndexOf(' ');
      if(sp>Math.floor(maxBody*0.55))cut=cut.slice(0,sp).trimEnd();
      body=cut+'…';
    }else{body='';}
  }
  return (body?(body+'\n\n'+tagLine):tagLine).slice(0,280);
}
function pageNodeOf(node){
  if(!node||!(node instanceof Element))return document.querySelector('main.shell > .page.active');
  return node.closest('.page')||document.querySelector('main.shell > .page.active')||node;
}
function activeCaptureNode(){
  const pg=retryPageNode&&retryPageNode.isConnected?retryPageNode:document.querySelector('main.shell > .page.active');
  if(shareScope==='section'&&retrySectionNode&&retrySectionNode.isConnected)return retrySectionNode;
  return pg||retrySectionNode;
}
function getPlanShareCtx(){
  try{
    if(typeof MP==='undefined'||!MP.weeks?.length)return null;
    const w=MP.weeks[MP.wi];if(!w)return null;
    const by=new Map((w.players||[]).map(p=>[+p.id,p]));
    const cap=by.get(+w.cap),vice=by.get(+w.vice);
    const benchOut=(w.bench||[]).map(id=>by.get(+id)).filter(p=>p&&p.position!=='GK');
    const xpOf=p=>p&&typeof mpProjected==='function'?mpProjected(p,w.gw):null;
    benchOut.sort((a,b)=>(xpOf(b)||0)-(xpOf(a)||0));
    const topBench=benchOut[0]||null;
    const fxLabel=p=>{
      if(!p||typeof mpMarketWeek!=='function')return '';
      const wk=mpMarketWeek(p,w.gw),fs=wk?.fixtures||[];
      if(!fs.length)return '';
      return fs.map(f=>f.opp_short+' ('+(f.home?'H':'A')+')').join(' + ');
    };
    const draft=typeof mpActiveDraftName==='function'?mpActiveDraftName():'';
    const moves=(w.moves||[]).map(m=>m.out+' → '+m.in).slice(0,2);
    return {
      gw:w.gw,draft,chip:w.chip||'',
      xp:w.net!=null?Number(w.net).toFixed(1):(w.gross!=null?Number(w.gross).toFixed(1):''),
      ft:w.ft,transfers:w.n||0,hits:w.hits||0,
      bank:typeof money==='function'&&w.bank!=null?money(w.bank):'',
      capName:cap?.name||'',capFx:fxLabel(cap),capXp:xpOf(cap)!=null?xpOf(cap).toFixed(1):'',
      viceName:vice?.name||'',viceFx:fxLabel(vice),
      topBenchName:topBench?.name||'',topBenchXp:xpOf(topBench)!=null?xpOf(topBench).toFixed(1):'',
      moves
    };
  }catch(_){return null}
}
function getHomeShareCtx(node){
  try{
    const root=node.closest('#pitch')||document.getElementById('pitch');
    const gwTxt=normalizeText(root?.querySelector('#vxDashGw')?.textContent);
    const gwM=gwTxt.match(/\d+/);const gw=gwM?Number(gwM[0]):(typeof state!=='undefined'?Number(state.gw||0):0);
    const facts=[...root?.querySelectorAll('.vxHomeTop .scorebar .miniK')||[]].map(n=>({
      label:normalizeText(n.querySelector('span')?.textContent).toUpperCase(),
      value:normalizeText(n.querySelector('b')?.textContent)
    })).filter(x=>x.label&&x.value&&x.value!=='—');
    const find=re=>facts.find(x=>re.test(x.label));
    const pts=find(/^(LIVE NET|NET|LIVE GROSS|LIVE|XPTS|POINTS|PTS|PROJECTED)$/);
    const rank=find(/RANK/),ft=find(/^FT$/),bank=find(/BANK/);
    const capCard=root?.querySelector('.pCard .arm');
    const capName=capCard?.closest('.pCard')?.querySelector('.nm')?.textContent?.trim()||'';
    const viceEl=[...root?.querySelectorAll('.pCard .arm')||[]].find(el=>el.textContent.trim()==='V');
    const viceName=viceEl?.closest('.pCard')?.querySelector('.nm')?.textContent?.trim()||'';
    const benchCards=[...root?.querySelectorAll('.benchRow .pCard')||[]].map(c=>({
      name:normalizeText(c.querySelector('.nm')?.textContent),
      pos:normalizeText(c.querySelector('.benchLabel')?.textContent),
      val:parseFloat(normalizeText(c.querySelector('.stat')?.textContent))||0
    })).filter(b=>b.name&&b.pos!=='GK'&&b.pos!=='GKP').sort((a,b)=>b.val-a.val);
    const nextGw=typeof state!=='undefined'&&gw===Number(state.gw)?gw+1:gw;
    return {
      gw:gw||nextGw,nextGw,ptsVal:pts?.value||'',ptsLabel:pts?.label||'',
      rank:rank?.value||'',ft:ft?.value||'',bank:bank?.value||'',
      capName,viceName,topBenchName:benchCards[0]?.name||''
    };
  }catch(_){return null}
}
function eliteCaptionsOf(node,title){
  const isPlan=node.matches('#manualplan,#manualplan .mp-pitch')||Boolean(node.closest('#manualplan'));
  const isHome=node.matches('#pitch,#pitch .homeSquad')||Boolean(node.closest('#pitch'));
  if(isPlan){
    const c=getPlanShareCtx();
    const gw=c?.gw||activeGwNum()||'';
    const chipNames={WC:'Wildcard',FH:'Free Hit',BB:'Bench Boost',TC:'Triple Captain'};
    const chipTxt=c?.chip?(chipNames[c.chip]||c.chip):'';
    const meta=[];
    if(c?.xp)meta.push(c.xp+' xP');
    if(c?.bank)meta.push(c.bank+' ITB');
    if(c?.ft!=null)meta.push(c.ft+' FT');
    if(c?.hits)meta.push('−'+(4*c.hits)+' hit');
    const line=meta.length?' · '+meta.join(' · '):'';
    const moveStr=c?.moves?.length?c.moves.join(', '):'';
    const head='GW'+gw+(chipTxt?' '+chipTxt:'')+' Plan | FPL VORTEX'+line;
    const qs=[];
    if(moveStr&&c?.capName){
      qs.push(head+'\nMove: '+moveStr+(c.hits?' (−'+(4*c.hits)+' hit)':'')+' & '+c.capName+' (C)'+(c.capFx?' vs '+c.capFx:'')+'. Smart play or pivot?');
    }
    if(c?.capName&&c?.viceName){
      qs.push(head+'\nCaptaincy call for GW'+gw+': '+c.capName+' (C) or '+c.viceName+' (VC)? Who gets your armband?');
    }
    if(c?.topBenchName){
      qs.push(head+'\nBench dilemma: XI locks out '+c.topBenchName+(c.topBenchXp?' ('+c.topBenchXp+' xP)':'')+'. Who would you swap?');
    }
    if(chipTxt){
      qs.push(head+'\nIs GW'+gw+' the right week for '+chipTxt+' or save it for later?');
    }
    qs.push(head+'\nRate this GW'+gw+' XI out of 10! What is the #1 upgrade before deadline?');
    return qs.map(b=>enforceSocialCaption(b,gw));
  }
  if(isHome){
    const c=getHomeShareCtx(node);
    const gw=c?.gw||activeGwNum()||'';
    const nxt=c?.nextGw||gw;
    const stats=[];
    if(c?.ptsVal)stats.push(c.ptsVal+' '+(/XPTS|PROJECTED/.test(c.ptsLabel)?'xPts':c.ptsLabel==='LIVE NET'?'net live pts':c.ptsLabel==='LIVE GROSS'?'gross live pts':'pts'));
    if(c?.rank)stats.push('Rank '+c.rank);
    if(c?.ft)stats.push(c.ft+' FT');
    if(c?.bank)stats.push(c.bank+' ITB');
    const head='GW'+gw+' | FPL VORTEX'+(stats.length?'\n'+stats.join(' · '):'');
    const qs=[];
    if(c?.capName&&c?.viceName){
      qs.push(head+'\nHeading into GW'+nxt+': keep '+c.capName+' (C) or roll armband to '+c.viceName+'? What is your #1 move?');
    }
    if(c?.topBenchName){
      qs.push(head+'\nLeaving '+c.topBenchName+' on the bench — right call or GW'+nxt+' mistake?');
    }
    qs.push(head+'\nRate this full GW'+nxt+' setup out of 10! Roll the transfer or attack with a move?');
    qs.push(head+'\nWith '+((c?.ft&&c.ft!=='—')?c.ft+' FT':'1 FT')+' & '+((c?.bank&&c.bank!=='—')?c.bank:'the bank')+', who are you bringing in?');
    return qs.map(b=>enforceSocialCaption(b,gw));
  }
  const gw=activeGwNum();
  const clean=s=>normalizeText(s).replace(/#[\p{L}\p{N}_]+/gu,'').trim();
  const name=clean(title).replace(/\s*·\s*/g,' | ');
  const note=clean([...node.querySelectorAll('[data-share-caption],figcaption,.matrixNote,.hpNote,.vxHomeNote,.mp-note')].find(n=>n.getClientRects().length)?.textContent);
  return [
    enforceSocialCaption('FPL VORTEX | '+name+'\n'+(note?note:'Live ratings, projected points & fixture edge for GW'+(gw||'next')+'.'),gw),
    enforceSocialCaption('FPL VORTEX | '+name+'\nWhere do you disagree with the numbers this week? Drop your pick below!',gw)
  ];
}
function fileFor(blob,title){const jpeg=blob.type==='image/jpeg';return new File([blob],'FPL-VORTEX-'+title.replace(/[^a-z0-9]+/gi,'-').slice(0,55)+'-'+new Date().toISOString().slice(0,10)+(jpeg?'.jpg':'.png'),{type:jpeg?'image/jpeg':'image/png'})}
function compatibleFor(result,title){return result.jpeg?fileFor(result.jpeg,title):null}
function preferredFile(png,jpg){return (android||png?.size>5*1024*1024)&&nativeSupported(jpg)?jpg:nativeSupported(png)?png:nativeSupported(jpg)?jpg:null}
function enqueuePNG(node,title){
  const work=renderQueue.then(()=>createPNG(node,title));renderQueue=work.catch(()=>{});return work;
}
function titleOf(node){
  if(!node)return 'FPL VORTEX';
  if(node.matches('.page')){
    const pid=node.id||'';
    const map={pitch:'HOME DASHBOARD',fixtureinsights:'FIXTURE DIFFICULTY & PROJECTIONS',manualplan:'TEAM PLANNER',planner:'TRANSFER OPTIMIZER',players:'INSIGHTS & PREDICTIONS',live:'LIVE MATCHDAY',rivals:'RIVAL TRACKER',minileague:'MINI-LEAGUE TRACKER',ownership:'OWNERSHIP & EO',prices:'PRICE WATCH',injuries:'INJURY MONITOR',press:'PRESS ROOM'};
    if(map[pid])return map[pid];
  }
  if(node.matches('.mp-pitch')){
    const gw=normalizeText(node.closest('#manualplan')?.querySelector('.mp-gw-nav b')?.textContent);
    return gw?gw.toUpperCase()+' · PLAN':'MY PLAN';
  }
  if(node.matches('.homeSquad,.tpPitch'))return 'MY PITCH';
  if(node.matches('.homeMatrix'))return 'FIXTURE DIFFICULTY · '+(node.querySelector('.matrixMode.active')?.textContent?.trim()||'FDR');
  return node.querySelector('h2,h3,h4')?.textContent?.trim()||node.closest('.page')?.id?.replaceAll('-',' ').toUpperCase()||'VORTEX GRAPHIC';
}
function ensureTopShareBtn(){
  const bar=document.querySelector('header.top .topActions');
  if(!bar||bar.querySelector('#vxTopShareBtn'))return;
  const b=document.createElement('button');
  b.type='button';b.id='vxTopShareBtn';b.title='Share full-page image to social media';
  b.setAttribute('aria-label','Share full page image');
  b.innerHTML=icon+'<span>Share</span>';
  b.addEventListener('click',e=>{
    e.preventDefault();e.stopPropagation();
    const pg=document.querySelector('main.shell > .page.active');
    if(pg)openShare(pg,b,false,'page');
  });
  bar.prepend(b);
}
function attach(){
  rafPending=false;
  ensureTopShareBtn();
  for(const node of document.querySelectorAll(selector)){
    if(node.closest('#vxShareDialog,#vxShareStage'))continue;
    if(node.matches('.vx-scroll,.mp-tablewrap')&&node.parentElement?.closest('.card,.mp-fixturepanel'))continue;
    if(!node.querySelector('table,canvas,svg,.pitchWrap,.mp-field,.pCard,.mp-chart,.vxProfileKpis,.mp-transferbar,.dbRow,.homeVideoGrid,.vxForecastChart,.mp-statrow,.mp-pointsummary,.vxProfileFixtureTable,.mp-proftabs,.vxHomeTable,.lvRow')&&!node.matches('.homeSquad,.homeMatrix,.tpPitch,.mp-pitch'))continue;
    const home=node.matches('#pitch .homeSquad');
    const plan=node.matches('#manualplan .mp-pitch');
    const pitch=home?(node.dataset.vxDashWeek==='other'?node.querySelector('#vxDashOther .pitchWrap'):node.querySelector(':scope > .pitchWrap')):plan?node.querySelector('.mp-field'):null;
    const homeActions=home?node.closest('#pitch')?.querySelector('.vxHomeTop .vxHomeActions'):null;
    const planSlot=plan?node.closest('#manualplan')?.querySelector('.mp-week-actions .mp-plan-share-slot'):null;
    const mount=homeActions||planSlot||pitch;
    const existing=targets.get(node);
    if(existing?.isConnected){
      if(!home&&!plan)continue;
      if(mount&&pitch){
        if(existing.parentElement!==mount){
          existing.classList.remove('vxShareCorner');
          existing.classList.add('vxPitchShare');
          if((homeActions&&mount===homeActions)||(planSlot&&mount===planSlot))mount.append(existing);
          else mount.prepend(existing);
        }
        continue;
      }
      if(home&&node.dataset.vxDashWeek==='other'||existing.classList.contains('vxPitchShare'))existing.remove();
      else continue;
    }
    if(home&&node.dataset.vxDashWeek==='other'&&!pitch)continue;
    const head=home?(node.dataset.vxDashWeek==='other'?node.querySelector('#vxDashOther .sectionHead'):node.querySelector(':scope > .pitchHead')):node.querySelector('.vxDashPanelHead .vxDashPanelTools,.sectionHead,.hpHead,.mp-sectionbar,.tp90Head,h4,h3');
    const button=document.createElement('button');button.type='button';button.className='vxShareButton';button.innerHTML=icon;button.title='Share full page image';button.setAttribute('aria-label','Share '+titleOf(node)+' image');
    button.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();openShare(node,button,false,'page')});
    if((home||plan)&&mount&&pitch){
      button.classList.add('vxPitchShare');
      if((homeActions&&mount===homeActions)||(planSlot&&mount===planSlot))mount.append(button);
      else mount.prepend(button);
    }
    else if(head&&!head.matches('h3,h4'))head.append(button);else{node.classList.add('vxShareAnchor');button.classList.add('vxShareCorner');node.append(button)}
    targets.set(node,button);
  }
}
function queue(){
  if(rafPending)return;
  clearTimeout(attachTimer);
  attachTimer=setTimeout(()=>{
    if(rafPending)return;
    rafPending=true;
    requestAnimationFrame(attach);
  },150);
}
new MutationObserver(records=>{
  for(const r of records){
    if(r.target instanceof Element&&r.target.closest('#vxShareDialog,#vxShareStage,#vxInsFilterDrawer,#moreMenu'))continue;
    for(const n of r.addedNodes){
      if(n.nodeType===1&&!n.matches('.vxShareButton,#vxTopShareBtn,#vxShareDialog,#vxShareStage,.ds-ripple')&&!n.closest('#vxShareDialog,#vxShareStage')){queue();return;}
    }
  }
}).observe(document.body,{childList:true,subtree:true});
queue();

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

const excluded='.vxShareButton,#vxTopShareBtn,.vxChipClose,.tools,.manualDetails,.idBar,.sourceLine,.vxPager,.mp-profileclose,.vxTeamClose,.mp-profile-actions,.mp-proftabs,.matrixSwipe,.vxPager button,.mp-controls,.mp-infobtn,.mp-quick,.vx-nav-sym-group,.vx-fdr-sym-refresh,.vx-compact-refresh,.vxManagerSaved,#vxInsFilterBackdrop,#vxInsFilterDrawer,script,iframe,video,input,select,textarea';
const expand='.teamTable,.tableWrap,.vxHomeScroll,.mp-tablewrap,.vxProfileFixtureScroll,.mp-weektable,.vx-scroll,.mp-chart,.mp-profilefixtures,.vxDashCalendarScroll,.vx-ins-scroll,.vx-fc-scroll,.vx-compact-wrap';

function lightClone(node){
  const copy=node.cloneNode(true);
  // Strip hidden children and sub-sections cleanly based on live computed visibility only on direct container panels
  const liveNodes=[node,...node.querySelectorAll('*')];
  const copyNodes=[copy,...copy.querySelectorAll('*')];
  for(let i=liveNodes.length-1;i>=0;i--){
    const s=liveNodes[i],d=copyNodes[i];
    if(!d)continue;
    if(s.hidden||(s.style&&s.style.display==='none')){d.remove();continue;}
    if(d instanceof HTMLElement||d instanceof SVGElement){
      if(s.matches(expand)||s.id==='teamMatrix')d.setAttribute('data-vx-export-expand','1');
      if(s.classList?.contains('page')&&s!==node){d.classList.remove('page','active');}
      d.removeAttribute('id');d.removeAttribute('onclick');d.removeAttribute('onload');d.removeAttribute('onerror');d.removeAttribute('tabindex');
      if(s instanceof HTMLImageElement){
        d.dataset.vxSrc=s.currentSrc||s.src;d.removeAttribute('srcset');d.removeAttribute('sizes');d.loading='eager';
      }
      if(s instanceof HTMLCanvasElement){
        try{
          const img=document.createElement('img');
          img.src=s.toDataURL('image/png');
          img.style.width=(s.clientWidth||s.width)+'px';
          img.style.height=(s.clientHeight||s.height)+'px';
          d.replaceWith(img);
        }catch(_){d.remove();}
      }
    }
  }
  copy.querySelectorAll(excluded).forEach(n=>n.remove());
  if(node.matches('#pitch,#pitch .homeSquad,#manualplan,#manualplan .mp-pitch,#planner,#planner .tpPitch')){
    copy.querySelectorAll('.badge,.vxTeamBadge,.mp-pitchbrand').forEach(n=>n.remove());
  }
  if(copy.classList?.contains('page')){
    copy.style.display='block';
    copy.style.width='100%';
    copy.style.padding='0';
    copy.style.margin='0';
  }
  return copy;
}
function blobData(blob){return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(blob)})}
async function embedImage(img,cache){
  const src=img.dataset.vxSrc||img.src;
  if(!src||src.startsWith('data:'))return true;
  if(!cache.has(src))cache.set(src,(async()=>{
    let u=new URL(src,location.href),r;
    if(u.origin===location.origin)r=await fetch(u,{credentials:'same-origin',signal:AbortSignal.timeout(8000)});
    else{try{r=await fetch(u,{mode:'cors',credentials:'omit',signal:AbortSignal.timeout(4500)});if(!r.ok)throw Error()}catch(_){r=await fetch('/api/share-image?url='+encodeURIComponent(u.href),{credentials:'same-origin',signal:AbortSignal.timeout(8000)})}}
    if(!r.ok)throw Error('Image unavailable');return blobData(await r.blob());
  })());
  try{img.src=await cache.get(src);await img.decode();return true}catch(_){img.removeAttribute('src');img.style.visibility='hidden';return false}
}
function copyRootTokens(stage){
  try{
    const cs=getComputedStyle(document.documentElement);
    for(const key of cs){
      if(key.startsWith('--'))stage.style.setProperty(key,cs.getPropertyValue(key));
    }
  }catch(_){}
}
function makeStage(node,title){
  const stage=document.createElement('div');stage.id='vxShareStage';stage.setAttribute('aria-hidden','true');
  const light=document.documentElement.dataset.theme==='light';
  const fullPage=node.matches('.page');
  const pitchOnly=node.matches('#pitch .homeSquad,#manualplan .mp-pitch,#planner .tpPitch');
  const rectW=Math.ceil(node.getBoundingClientRect().width||innerWidth||1024);
  const scrollWidths=fullPage?[]:[...node.querySelectorAll(expand)].map(n=>n.scrollWidth+32);
  const compact=pitchOnly&&rectW<560;
  const pad=compact?10:18;
  const width=fullPage?Math.max(420,Math.min(1240,rectW)):pitchOnly?Math.max(360,Math.min(860,rectW+pad*2)):Math.min(1600,Math.max(760,rectW+32,...scrollWidths));
  copyRootTokens(stage);
  stage.style.cssText+=';position:absolute;left:-100000px;top:0;width:'+width+'px;box-sizing:border-box;background:#071522;color:#f8fafc;padding:'+pad+'px;overflow:visible;pointer-events:none;border-radius:12px';
  const header=document.createElement('div');header.style.cssText='display:flex;align-items:center;gap:'+(compact?8:12)+'px;margin-bottom:'+(compact?8:12)+'px;padding-bottom:'+(compact?7:10)+'px;border-bottom:1px solid #294357';
  const logo=document.createElement('img');logo.src='/logo.png';logo.alt='FPL VORTEX';logo.style.cssText='width:auto;max-width:'+(compact?132:180)+'px;height:'+(compact?40:54)+'px;object-fit:contain;filter:none';header.append(logo);
  const label=document.createElement('div');const brand=document.createElement('strong');brand.textContent='FPL VORTEX';brand.style.cssText='display:block;color:#5ddce7;font-size:'+(compact?16:21)+'px;font-weight:900';const sub=document.createElement('div');sub.textContent=title;sub.style.cssText='color:#cbd5e1;font-size:'+(compact?11.5:14)+'px;font-weight:700';label.append(brand,sub);header.append(label);
  const content=lightClone(node);
  const foot=document.createElement('div');foot.style.cssText='margin-top:'+(compact?8:12)+'px;border-top:1px solid #294357;padding-top:'+(compact?7:10)+'px;display:grid;grid-template-columns:repeat('+(width<560?2:4)+',minmax(0,1fr));gap:'+(width<560?'5px 8px':'8px')+';font-size:'+(width<560?11:12)+'px;font-weight:700;color:#d8dee9;text-align:center;overflow-wrap:anywhere';
  handles.forEach((h,i)=>{let el=document.createElement('span');el.textContent=h;el.style.color=['#ff7b85','#a6adff','#61d9f1','#d8dee9'][i];foot.append(el)});
  stage.append(header,content,foot);document.body.append(stage);
  return {stage,light,pitchOnly};
}
async function createPNG(node,title){
  const {stage,light}=makeStage(node,title);
  try{
    const render=await loadRenderer();
    const images=[...stage.querySelectorAll('img')],cache=new Map();
    const results=new Array(images.length);let next=0;await Promise.all(Array.from({length:Math.min(8,images.length)},async()=>{while(next<images.length){let i=next++;results[i]=await embedImage(images[i],cache)}}));
    if(!results[0])throw Error('VORTEX logo could not load; retry export.');
    const width=Math.ceil(stage.scrollWidth),height=Math.min(10000,Math.ceil(stage.scrollHeight));
    const scale=Math.max(0.75,Math.min(1.8,Math.sqrt(7500000/(Math.max(1,width)*Math.max(1,height))),3200/Math.max(1,width,height)));
    const options={scale,backgroundColor:'#071522',width,height,logging:false,useCORS:true,allowTaint:false,removeContainer:true,windowWidth:Math.max(innerWidth,width),windowHeight:Math.max(innerHeight,height),onclone:(doc)=>{let n=doc.getElementById('vxShareStage');if(n){n.style.left='0';n.style.top='0';if(light)n.style.filter='invert(1) hue-rotate(180deg)';}doc.documentElement.style.filter='none';}};
    let canvas=null,failure=null;
    const modes=android?[false,true]:[false,true];
    for(const foreignObjectRendering of modes){
      try{
        const c=await render(stage,{...options,foreignObjectRendering});
        if(c&&c.width>0&&c.height>0){canvas=c;break;}
      }catch(e){failure=e;canvas=null;}
    }
    if(!canvas)throw Error('Image rendering failed: '+(failure?.name||'CanvasError')+'. Retry.');
    const encode=(type,quality)=>new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Encoding failed')),type,quality));
    const blob=await encode('image/png');
    let jpeg=null;try{for(const q of [.92,.84]){jpeg=await encode('image/jpeg',q);if(jpeg.size<=4.5*1024*1024)break}}catch(_){}
    const result={blob,jpeg,missing:results.filter(x=>!x).length,width:canvas.width,height:canvas.height};
    canvas.width=canvas.height=0;return result;
  }finally{stage.remove()}
}
function release(){if(url)URL.revokeObjectURL(url);url=null;file=null;compatibleFile=null;pngBlob=null;caption='';lastShareError=''}
function buildDialog(){
  if(dialog?.isConnected)return dialog;
  dialog=document.createElement('dialog');dialog.id='vxShareDialog';dialog.setAttribute('aria-labelledby','vxShareTitle');
  dialog.innerHTML='<button class="vxShareClose" type="button" aria-label="Close">×</button><h3 id="vxShareTitle">SHARE FULL PAGE</h3><div class="vxShareScopeRow"><span role="status" id="vxShareStatus" style="margin:0;font-size:12.5px;color:#a7bacb"></span><div class="vxShareScopeSeg" id="vxShareScopeSeg" hidden><button type="button" data-scope="page" class="is-on">Full Page</button><button type="button" data-scope="section">Section</button></div></div><img id="vxSharePreview" alt="Full page PNG preview" hidden><div class="vxShareCapHead"><label for="vxShareCaption">Post caption (max 280 chars · 3 hashtags)</label><span id="vxShareMeta" class="vxShareMeta"></span><button type="button" class="vxShareNextQ" data-action="nextq" hidden>↻ New idea</button></div><textarea id="vxShareCaption" rows="4" maxlength="280"></textarea><div class="vxShareActions"><button type="button" class="vxShareNative" data-action="native">↗ Post Now (Image + Text)</button><button type="button" class="vxShareDownload" data-action="download">↓ Download PNG</button></div><div class="vxShareSocial"><a class="vxShareSocLink is-x" data-social="x" target="_blank" rel="noopener noreferrer" href="#">X / Twitter</a><a class="vxShareSocLink is-wa" data-social="whatsapp" target="_blank" rel="noopener noreferrer" href="#">WhatsApp</a><a class="vxShareSocLink is-tg" data-social="telegram" target="_blank" rel="noopener noreferrer" href="#">Telegram</a><a class="vxShareSocLink is-rd" data-social="reddit" target="_blank" rel="noopener noreferrer" href="#">Reddit</a><a class="vxShareSocLink is-fb" data-social="facebook" target="_blank" rel="noopener noreferrer" href="#">Facebook</a><a class="vxShareSocLink is-li" data-social="linkedin" target="_blank" rel="noopener noreferrer" href="#">LinkedIn</a></div><div class="vxShareSubBtns"><button type="button" data-action="copy">Copy caption &amp; image</button><button type="button" data-action="compatible">Share JPEG</button><button type="button" data-action="retry">Regenerate PNG</button><button type="button" data-action="close">Done</button></div><p>Tap Post Now for direct OS sharing, or pick any social platform to auto-copy your full-page image &amp; 280-char post with 3 hashtags and open the composer.</p>';
  dialog.querySelector('.vxShareClose').onclick=()=>dialog.close();
  const capEl=dialog.querySelector('#vxShareCaption');
  capEl.addEventListener('input',e=>{caption=e.target.value;syncMetaAndLinks();});
  capEl.addEventListener('blur',()=>{caption=enforceSocialCaption(capEl.value);capEl.value=caption;syncMetaAndLinks();});
  dialog.addEventListener('close',()=>{if(!dialog.open){token++;release();}});
  dialog.querySelectorAll('[data-action]').forEach(b=>b.addEventListener('click',()=>shareAction(b.dataset.action)));
  dialog.querySelectorAll('[data-scope]').forEach(b=>b.addEventListener('click',()=>{
    const sc=b.dataset.scope;
    if(!sc||sc===shareScope)return;
    shareScope=sc;
    renderCurrentScope();
  }));
  dialog.querySelectorAll('[data-social]').forEach(a=>a.addEventListener('click',async()=>{
    caption=enforceSocialCaption(dialog.querySelector('#vxShareCaption').value||caption);
    dialog.querySelector('#vxShareCaption').value=caption;
    syncMetaAndLinks();
    const imgCopied=await copyImageAndText(caption);
    if(!imgCopied)download();
    const labels={x:'X',whatsapp:'WhatsApp',telegram:'Telegram',reddit:'Reddit',facebook:'Facebook',linkedin:'LinkedIn'};
    const nm=labels[a.dataset.social]||'your social app';
    dialog.querySelector('#vxShareStatus').textContent=imgCopied?('Image + 280-char caption copied — paste into '+nm+'!'):('Full-page PNG downloaded & caption copied — attach in '+nm+'!');
  }));
  document.body.append(dialog);return dialog;
}
function syncMetaAndLinks(){
  if(!dialog?.isConnected)return;
  const meta=dialog.querySelector('#vxShareMeta');
  const norm=enforceSocialCaption(caption);
  const tagCount=(caption.match(/#[\p{L}\p{N}_]+/gu)||[]).length;
  if(meta){
    meta.textContent=caption.length+' / 280 · '+tagCount+' hashtag'+(tagCount===1?'':'s');
    meta.classList.toggle('is-over',caption.length>280||tagCount!==3);
  }
  const encoded=encodeURIComponent(norm);
  const titleLine=encodeURIComponent((norm.split('\n')[0]||'FPL VORTEX').slice(0,120));
  const shareUrl=encodeURIComponent(location.href);
  const links={
    x:'https://x.com/intent/post?text='+encoded,
    whatsapp:'https://wa.me/?text='+encoded,
    telegram:'https://t.me/share/url?url='+shareUrl+'&text='+encoded,
    reddit:'https://www.reddit.com/submit?title='+titleLine+'&text='+encoded,
    facebook:'https://www.facebook.com/sharer/sharer.php?u='+shareUrl+'&quote='+encoded,
    linkedin:'https://www.linkedin.com/feed/?shareActive=true&text='+encoded
  };
  dialog.querySelectorAll('[data-social]').forEach(a=>{
    const href=links[a.dataset.social];
    if(href)a.setAttribute('href',href);
  });
}
function download(){if(!file||!url)return;const a=document.createElement('a');a.href=url;a.download=file.name;document.body.append(a);a.click();a.remove()}
function nativeSupported(f=file){try{return !!(f&&navigator.share&&(!navigator.canShare||navigator.canShare({files:[f]})))}catch(_){return false}}
function nativeDiagnostic(f){
  return 'Browser: '+(window.isSecureContext?'secure':'insecure')+'; file '+(f?Math.round(f.size/1024)+' KB '+f.type:'unavailable');
}
async function copyCaptionQuiet(text){
  try{if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(text);return true}}catch(_){}
  return false;
}
async function copyImageAndText(text){
  await copyCaptionQuiet(text);
  try{
    if(pngBlob&&typeof ClipboardItem!=='undefined'&&navigator.clipboard?.write){
      await navigator.clipboard.write([new ClipboardItem({'image/png':pngBlob,'text/plain':new Blob([text],{type:'text/plain'})})]);
      return true;
    }
  }catch(_){}
  return false;
}
async function nativeShareNow(current=preferredFile(file,compatibleFile),text=caption){
  if(sharing||!nativeSupported(current))return false;
  const currentToken=token;sharing=true;
  try{
    await navigator.share({files:[current],title:'FPL VORTEX',text:enforceSocialCaption(text)});
    if(currentToken===token&&dialog?.open)dialog.close();return true;
  }catch(e){
    if(currentToken!==token)return true;
    if(e.name==='AbortError'){if(dialog?.open)dialog.close();return true}
    lastShareError=(e.name||'ShareError')+(e.message?': '+e.message:'');
    if(dialog?.open)dialog.querySelector('#vxShareStatus').textContent='Native share unavailable ('+lastShareError+'). Tap any social button below to post.';
    return false;
  }finally{sharing=false}
}
async function shareAction(action){
  if(action==='close'){dialog?.close();return}
  if(action==='retry'){renderCurrentScope();return}
  if(action==='nextq'){
    if(captionOptions.length>1){
      captionIdx=(captionIdx+1)%captionOptions.length;
      caption=enforceSocialCaption(captionOptions[captionIdx]);
      dialog.querySelector('#vxShareCaption').value=caption;
      syncMetaAndLinks();
      dialog.querySelector('#vxShareStatus').textContent='Post caption '+(captionIdx+1)+' of '+captionOptions.length+' loaded.';
    }
    return;
  }
  const field=dialog.querySelector('#vxShareCaption');
  caption=enforceSocialCaption(field.value||caption);
  field.value=caption;
  syncMetaAndLinks();
  if(action==='copy'){
    const imgOk=await copyImageAndText(caption);
    dialog.querySelector('#vxShareStatus').textContent=imgOk?'Full-page PNG image + caption copied to clipboard!':'Caption copied (attach PNG via Download).';
    return;
  }
  if(!file)return;
  if(action==='native'||action==='compatible'){
    const target=action==='compatible'?compatibleFile:preferredFile(file,compatibleFile);
    if(!nativeSupported(target)){
      const imgOk=await copyImageAndText(caption);
      if(!imgOk)download();
      dialog.querySelector('#vxShareStatus').textContent=(imgOk?'Image + caption copied! ':'PNG downloaded & caption copied! ')+'Pick a social app below to post directly.';
      return;
    }
    await nativeShareNow(target,caption);return;
  }
  if(action==='download'){download();return}
}
async function renderCurrentScope(){
  if(!dialog)return;
  const node=activeCaptureNode();if(!node)return;
  const title=titleOf(node);
  const seg=dialog.querySelector('#vxShareScopeSeg');
  if(seg){
    const canToggle=Boolean(retrySectionNode&&retryPageNode&&retrySectionNode!==retryPageNode);
    seg.hidden=!canToggle;
    seg.querySelectorAll('[data-scope]').forEach(b=>b.classList.toggle('is-on',b.dataset.scope===shareScope));
  }
  captionOptions=eliteCaptionsOf(node,title);captionIdx=0;
  release();
  const id=++token;
  caption=enforceSocialCaption(captionOptions[0]||'');
  dialog.querySelector('#vxShareCaption').value=caption;
  syncMetaAndLinks();
  const nextBtn=dialog.querySelector('[data-action=nextq]');if(nextBtn)nextBtn.hidden=captionOptions.length<2;
  dialog.querySelector('#vxShareTitle').textContent=shareScope==='page'?'SHARE FULL PAGE · '+title:title;
  const status=dialog.querySelector('#vxShareStatus'),preview=dialog.querySelector('#vxSharePreview');
  status.textContent='Capturing full-page PNG…';preview.hidden=true;preview.removeAttribute('src');
  dialog.querySelectorAll('[data-action]').forEach(b=>{if(b.dataset.action!=='nextq'&&b.dataset.action!=='copy'&&b.dataset.action!=='close')b.disabled=true});
  dialog.querySelectorAll('[data-social]').forEach(a=>a.setAttribute('aria-disabled','true'));
  try{
    const result=await enqueuePNG(node,title);
    if(id!==token||!dialog.open)return;
    const {blob,missing,width,height}=result;
    pngBlob=blob;
    file=fileFor(blob,title);compatibleFile=compatibleFor(result,title);url=URL.createObjectURL(blob);preview.src=url;preview.hidden=false;
    const target=preferredFile(file,compatibleFile),supported=!!target;
    status.textContent='Full-page PNG ready ('+width+' × '+height+' px). '+(missing?missing+' image asset(s) unavailable. ':'')+'Pick a platform or tap Post Now.';
    dialog.querySelectorAll('[data-action]').forEach(b=>b.disabled=b.dataset.action==='native'?!supported&&!pngBlob:b.dataset.action==='compatible'?!nativeSupported(compatibleFile):false);
    dialog.querySelectorAll('[data-social]').forEach(a=>a.removeAttribute('aria-disabled'));
  }catch(e){
    if(id===token&&dialog.open){
      status.textContent='Capture failed: '+(e.message||e.name||'Unknown error');
      dialog.querySelector('[data-action=retry]').disabled=false;
      dialog.querySelector('[data-action=copy]').disabled=false;
      dialog.querySelector('[data-action=close]').disabled=false;
    }
  }
}
async function openShare(node,trigger,force=false,scope='page'){
  if(sharing)return;
  retrySectionNode=node;
  retryPageNode=pageNodeOf(node);
  retryTrigger=trigger;
  shareScope=scope||'page';
  let d=buildDialog();
  if(!d.open)d.showModal();
  await renderCurrentScope();
}
})();
"""
