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
.vxShareButton{display:inline-flex;align-items:center;justify-content:center;flex:0 0 24px;width:24px;min-width:24px;height:24px;min-height:24px;padding:0;background:transparent;color:rgba(226,232,240,.86);border:1px solid rgba(255,255,255,.16);border-radius:6px;cursor:pointer;margin-left:4px;z-index:2;box-shadow:none}
.vxShareButton svg,#vxTopShareBtn svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:1.7}
.vxShareButton:focus-visible,#vxTopShareBtn:focus-visible{outline:2px solid rgba(226,232,240,.55);outline-offset:2px}
.vxShareCorner{position:absolute;right:5px;top:5px;margin:0}
#vxTopShareBtn{display:inline-flex;align-items:center;justify-content:center;width:25px;min-width:25px;height:25px;min-height:25px;padding:0;border:1px solid rgba(255,255,255,.16);border-radius:6px;background:transparent;color:rgba(226,232,240,.88);cursor:pointer;white-space:nowrap;box-shadow:none}
#vxTopShareBtn:hover,.vxShareButton:hover{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.34);color:#fff}
#vxTopShareBtn span,.vxShareButton .vxShareText{display:none!important}
#fixtureinsights .vxDashPanelHead .vxShareButton{margin-left:0}
#pitch .vxHomeActions .vxPitchShare{display:inline-flex!important;align-items:center!important;justify-content:center!important;width:25px!important;min-width:25px!important;height:25px!important;min-height:25px!important;padding:0!important;margin:0!important;flex:0 0 auto!important;flex-shrink:0!important;white-space:nowrap!important}
#pitch .homeMatrix .vxMatrixHeading{position:relative;padding-inline:30px!important}
#pitch .homeMatrix .vxMatrixHeading .vxShareButton{position:absolute;right:0;top:0}
#manualplan .mp-week-actions .vxPitchShare{display:inline-flex!important;align-items:center!important;justify-content:center!important;width:25px!important;min-width:25px!important;height:25px!important;min-height:25px!important;padding:0!important;margin:0!important;flex:0 0 auto!important;border-radius:6px!important;cursor:pointer!important}
#vxShareStage [data-vx-export-expand]{overflow:visible!important;height:auto!important;max-height:none!important;max-width:none!important;width:auto!important;flex:none!important}
#vxShareStage th,#vxShareStage thead,#vxShareStage .stickyTeam,#vxShareStage .team,#vxShareStage .vx-fc-topbar,#vxShareStage .vx-ins-table thead tr.vx-ins-subrow th{position:static!important;top:auto!important;left:auto!important}
#vxShareStage table{max-width:none!important}
#vxShareStage .vxShareSelectVal{display:inline-flex;align-items:center;padding:3px 9px;border-radius:7px;font-size:12px;font-weight:700;letter-spacing:.02em;white-space:nowrap}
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
html[data-theme=light] .vxShareButton,html[data-theme=light] #vxTopShareBtn{color:#0F1B3D;border-color:#7A89B4;background:#F4F6FC}
html[data-theme=light] #vxTopShareBtn:hover,html[data-theme=light] .vxShareButton:hover{background:#E8ECFC;border-color:#1E2FD6;color:#1E2FD6}
html[data-theme=light] #vxShareDialog{background:#FFFFFF;color:#0F1B3D;border-color:#D5DCF0;box-shadow:0 18px 44px rgba(15,27,61,.16)}
html[data-theme=light] #vxShareDialog::backdrop{background:rgba(15,27,61,.45)}
html[data-theme=light] #vxShareDialog h3{color:#0F1B3D}
html[data-theme=light] #vxShareDialog p{color:#475579}
html[data-theme=light] #vxShareDialog .vxShareClose{color:#475579}
html[data-theme=light] #vxShareDialog .vxShareClose:hover{color:#0F1B3D}
html[data-theme=light] #vxShareDialog .vxShareScopeSeg{background:#F4F6FC;border-color:#D5DCF0}
html[data-theme=light] #vxShareDialog .vxShareScopeSeg button{color:#475579}
html[data-theme=light] #vxShareDialog .vxShareScopeSeg button.is-on{background:#1E2FD6;color:#FFFFFF}
html[data-theme=light] #vxShareDialog .vxShareActions button,html[data-theme=light] #vxShareDialog .vxShareNextQ,html[data-theme=light] #vxShareDialog .vxShareSubBtns button{background:#F4F6FC;color:#0F1B3D;border-color:#7A89B4}
html[data-theme=light] #vxShareDialog .vxShareActions button:hover:not(:disabled),html[data-theme=light] #vxShareDialog .vxShareNextQ:hover{border-color:#1E2FD6;color:#1E2FD6;background:#E8ECFC}
html[data-theme=light] #vxShareDialog .vxShareActions .vxShareDownload{background:#096B2B;border-color:#096B2B;color:#FFFFFF}
html[data-theme=light] #vxShareDialog .vxShareActions .vxShareNative{background:#1E2FD6;border-color:#1E2FD6;color:#FFFFFF}
html[data-theme=light] #vxShareDialog .vxShareCapHead label{color:#0F1B3D}
html[data-theme=light] #vxShareDialog .vxShareMeta{color:#096B2B}
html[data-theme=light] #vxShareDialog .vxShareMeta.is-over{color:#8A4B00}
html[data-theme=light] #vxShareDialog textarea{background:#F4F6FC;color:#0F1B3D;border-color:#7A89B4}
html[data-theme=light] #vxShareDialog textarea:focus{outline:2px solid #1E2FD6}
html[data-theme=light] #vxShareDialog img{border-color:#D5DCF0}
#vxShareDialog[data-vx-home-pitch="1"] #vxSharePreview{max-height:54dvh}
#vxShareDialog .vxShareMeta.is-ok{color:#096B2B}
#vxShareDialog .vxShareCapTools{display:inline-flex;align-items:center;gap:6px}
#vxShareDialog .vxShareSocial{grid-template-columns:repeat(4,minmax(0,1fr))}
#vxShareDialog .vxShareSocial a.vxShareSocLink{gap:6px;padding:6px 7px}
#vxShareDialog .vxShareSocial a.vxShareSocLink svg{width:15px;height:15px;flex:0 0 auto;display:block;fill:currentColor}
#vxShareDialog .vxShareSocial .is-ms{background:#006aff;border-color:#60a5fa;color:#fff}
#pitch #vxStudioDeadline .vxDeadlineShareBtn{display:inline-flex!important;align-items:center!important;justify-content:center!important;flex:0 0 auto!important;width:26px!important;min-width:26px!important;height:26px!important;min-height:26px!important;padding:0!important;margin:0!important;border-radius:7px!important;border:1px solid rgba(255,255,255,.26)!important;background:rgba(255,255,255,.10)!important;color:#F8FAFC!important;-webkit-text-fill-color:#F8FAFC!important;cursor:pointer!important;box-shadow:none!important;transition:background-color .15s ease,border-color .15s ease,color .15s ease!important}
#pitch #vxStudioDeadline .vxDeadlineShareBtn:hover{background:rgba(255,255,255,.2)!important;border-color:#5ddce7!important;color:#5ddce7!important;-webkit-text-fill-color:#5ddce7!important}
html[data-theme=light] #pitch #vxStudioDeadline .vxDeadlineShareBtn{background:#F4F6FC!important;border-color:#7A89B4!important;color:#0F1B3D!important;-webkit-text-fill-color:#0F1B3D!important}
html[data-theme=light] #pitch #vxStudioDeadline .vxDeadlineShareBtn:hover{background:#E8ECFC!important;border-color:#1E2FD6!important;color:#1E2FD6!important;-webkit-text-fill-color:#1E2FD6!important}
#pitch #vxStudioDeadline .vxDeadlineShareBtn svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:1.8;display:block}
#vxShareStage.vxHomeStudioOnly,#vxShareStage.vxHomeStudioOnly *{box-sizing:border-box}
#vxShareStage.vxHomeStudioOnly #pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch{display:block!important;width:100%!important;height:auto!important;min-height:0!important;max-height:none!important;padding:0!important;margin:0!important;overflow:visible!important;background:transparent!important}
#vxShareStage.vxHomeStudioOnly #pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch .vxStudioShell{display:grid!important;grid-template-columns:276px minmax(0,1fr)!important;gap:14px!important;align-items:start!important;width:100%!important;height:auto!important;min-height:0!important;max-height:none!important;overflow:visible!important;margin:0!important}
#vxShareStage.vxHomeStudioOnly #pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch .vxStudioLeft{grid-column:1!important;grid-row:1!important;display:flex!important;flex-direction:column!important;gap:12px!important;width:100%!important;min-width:0!important;height:auto!important;max-height:none!important;overflow:visible!important;padding-right:0!important}
#vxShareStage.vxHomeStudioOnly #pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch .homeSquad{grid-column:2!important;grid-row:1!important;width:100%!important;min-width:0!important;height:auto!important;max-height:none!important;overflow:visible!important;display:flex!important;flex-direction:column!important}
#vxShareStage.vxHomeStudioOnly #pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch .homeSquad .vxHomeManager{min-width:110px!important;max-width:155px!important}
#vxShareStage.vxHomeStudioOnly #pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch#pitch .homeSquad .pitchHead .vxHomeToolLabel{display:inline!important}
#vxShareStage.vxHomeStudioOnly .vxShareInputVal{display:inline-flex!important;align-items:center!important;flex:1 1 auto!important;min-width:56px!important;max-width:108px!important;height:28px!important;padding:0 6px!important;font-family:inherit!important;font-size:13px!important;font-weight:600!important;font-variant-numeric:tabular-nums!important;color:var(--hm-text,inherit)!important;-webkit-text-fill-color:var(--hm-text,inherit)!important;white-space:nowrap!important;overflow:hidden!important}
#vxShareStage.vxHomeRankOnly,#vxShareStage.vxHomeRankOnly *{box-sizing:border-box}
#vxShareStage.vxHomeRankOnly #vxTestBbCard{width:401px!important;min-height:544px!important;margin:0!important;container-type:normal!important}
#vxShareStage.vxHomePitchOnly .vxHomePitchBar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;padding:0 2px 8px;border-bottom:1px solid rgba(255,255,255,.12)}
html[data-theme=light] #vxShareStage.vxHomePitchOnly .vxHomePitchBar{border-bottom-color:rgba(15,27,61,.14)}
#vxShareStage.vxHomePitchOnly .vxHomePitchBar img{display:block;width:auto;max-width:190px;height:48px;object-fit:contain;filter:none}
#vxShareStage.vxHomePitchOnly .vxHomePitchBar .vxHomePitchGw{font-size:16px;font-weight:900;letter-spacing:.04em;white-space:nowrap}
#vxShareStage.vxHomePitchOnly .homeSquad{display:block!important;width:100%!important;margin:0!important;padding:0!important;border:0!important;background:transparent!important;box-shadow:none!important}
#vxShareStage.vxHomePitchOnly .homeSquad>.pitchWrap{position:relative!important;width:100%!important;margin:0!important;box-sizing:border-box!important}
#vxShareStage.vxHomePitchOnly .homeSquad>.benchBox{width:100%!important;margin:8px 0 0!important;box-sizing:border-box!important}
#vxShareStage.vxHomePitchOnly .vxLiveTracker{display:grid!important;position:absolute!important;top:6px!important;left:6px!important;z-index:8!important}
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
const mobileShare=/Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
let renderQueue=Promise.resolve();
let retrySectionNode=null, retryPageNode=null, retryTrigger=null, shareScope='page';
let captionOptions=[], captionIdx=0;
function isFix100(){return Boolean(window.VX_UI_FIX_100);}
function isStrict277(){return shareScope==='homePitch'||shareScope==='homeStudio'||shareScope==='homeRank'||(isFix100()&&shareScope==='planShare');}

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
  if((shareScope==='section'||shareScope==='homePitch'||shareScope==='homeStudio'||shareScope==='homeRank'||shareScope==='planShare')&&retrySectionNode&&retrySectionNode.isConnected)return retrySectionNode;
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
function fmtCompactRank(n){
  if(!Number.isInteger(n)||n<1)return '';
  if(n>=1000000)return (n/1000000).toFixed(n>=10000000?1:2).replace(/\.0+$/,'')+'M';
  if(n>=10000)return Math.round(n/1000)+'K';
  return n.toLocaleString('en-US');
}
function getHomeShareCtx(node){
  try{
    const root=node.closest('#pitch')||document.getElementById('pitch');
    const squad=root?.querySelector('.homeSquad');
    const other=squad?.dataset?.vxDashWeek==='other';
    const scopeRoot=other?squad?.querySelector('#vxDashOther'):squad;
    const gwTxt=normalizeText(root?.querySelector('#vxDashGw')?.textContent);
    const gwM=gwTxt.match(/\d+/);const gw=gwM?Number(gwM[0]):(typeof state!=='undefined'?Number(state.gw||0):0);
    const tracker=scopeRoot?.querySelector('.pitchWrap > .vxLiveTracker')||root?.querySelector('.vxLiveTracker');
    const sd=tracker?._vxSafetyDetails||null;
    const facts=[...root?.querySelectorAll('.vxHomeTop .scorebar .miniK')||[]].map(n=>({
      label:normalizeText(n.querySelector('span')?.textContent).toUpperCase(),
      value:normalizeText(n.querySelector('b')?.textContent)
    })).filter(x=>x.label&&x.value&&x.value!=='—');
    const find=re=>facts.find(x=>re.test(x.label));
    const pts=find(/^(LIVE NET|NET|LIVE GROSS|LIVE|XPTS|POINTS|PTS|PROJECTED)$/);
    const rankEl=find(/RANK/),ft=find(/^FT$/),bank=find(/BANK/);
    const netNum=Number.isInteger(sd?.net)?sd.net:(()=>{const v=parseInt(String(pts?.value||'').replace(/[^\d-]/g,''),10);return Number.isFinite(v)?v:null;})();
    const safetyNum=Number.isInteger(sd?.safety)?sd.safety:null;
    const deltaNum=Number.isInteger(sd?.delta)?sd.delta:(netNum!==null&&safetyNum!==null?netNum-safetyNum:null);
    const rankNum=Number.isInteger(sd?.rank)&&sd.rank>0?sd.rank:(()=>{const raw=String(rankEl?.value||'').replace(/,/g,'').trim();const m=raw.match(/^([\d.]+)\s*([kKmM]?)$/);if(!m)return null;const mult=m[2].toLowerCase()==='m'?1e6:m[2].toLowerCase()==='k'?1e3:1;const val=Math.round(parseFloat(m[1])*mult);return Number.isFinite(val)&&val>0?val:null;})();
    const prevRankNum=Number.isInteger(sd?.previous_rank)&&sd.previous_rank>0?sd.previous_rank:null;
    const rankCompact=rankNum?fmtCompactRank(rankNum):(rankEl?.value||'');
    let arrow='neutral';
    if(deltaNum!==null)arrow=deltaNum<0?'red':deltaNum>0?'green':'neutral';
    else if(rankNum&&prevRankNum)arrow=rankNum>prevRankNum?'red':rankNum<prevRankNum?'green':'neutral';
    else if(tracker?.dataset?.tone==='negative')arrow='red';
    else if(tracker?.dataset?.tone==='positive')arrow='green';
    const capCard=(scopeRoot||root)?.querySelector('.pitchRows .pCard .arm');
    const capName=capCard?.closest('.pCard')?.querySelector('.nm')?.textContent?.trim()||'';
    const capPts=normalizeText(capCard?.closest('.pCard')?.querySelector('.stat')?.textContent).replace(/[^\d.-]/g,'');
    const viceEl=[...(scopeRoot||root)?.querySelectorAll('.pitchRows .pCard .arm')||[]].find(el=>el.textContent.trim()==='V');
    const viceName=viceEl?.closest('.pCard')?.querySelector('.nm')?.textContent?.trim()||'';
    const benchCards=[...(scopeRoot||root)?.querySelectorAll('.benchRow .pCard')||[]].map(c=>({
      name:normalizeText(c.querySelector('.nm')?.textContent),
      pos:normalizeText(c.querySelector('.benchLabel')?.textContent),
      val:parseFloat(normalizeText(c.querySelector('.stat')?.textContent))||0
    })).filter(b=>b.name&&b.pos!=='GK'&&b.pos!=='GKP').sort((a,b)=>b.val-a.val);
    const nextGw=typeof state!=='undefined'&&gw===Number(state.gw)?gw+1:gw;
    return {
      gw:(Number.isInteger(sd?.gw)&&sd.gw>0?sd.gw:gw)||nextGw,nextGw,
      netNum,safetyNum,deltaNum,
      safetyLo:Number.isInteger(sd?.lo)?sd.lo:null,
      safetyHi:Number.isInteger(sd?.hi)?sd.hi:null,
      ptsVal:pts?.value||'',ptsLabel:pts?.label||'',
      rank:rankCompact,rankNum,prevRankNum,arrow,
      ft:ft?.value||'',bank:bank?.value||'',
      capName,capPts,viceName,
      topBenchName:benchCards[0]?.name||'',
      topBenchPts:benchCards[0]?.val||0
    };
  }catch(_){return null}
}
function fitCaption277to280(hook,body,closing,tagLine){
  const join=(h,b,c,t)=>h+'\n\n'+b+'\n\n'+c+'\n\n'+t;
  const min=277,max=280;
  let b=String(body||'').trim().replace(/\s+/g,' ');
  if(!/[.!?]$/.test(b))b+='.';
  let full=join(hook,b,closing,tagLine);
  if(full.length>=min&&full.length<=max)return full;
  // Natural complete sentences of varying lengths so we always hit 277–280 cleanly with zero cut words.
  const sentences=[
    ' Margins are tight.',
    ' Brutal variance.',
    ' Fine margins hurt.',
    ' Long season ahead.',
    ' Tough week overall.',
    ' Trusting the plan.',
    ' Onto the next one.',
    ' Eyes on the next GW.',
    ' Ready for the bounce.',
    ' Plans already moving.',
    ' Time to lock back in.',
    ' No panic, just focus.',
    ' Trusting the process.',
    ' Big call ahead now.',
    ' Fresh start awaits.',
    ' Lessons taken cleanly.',
    ' Onwards and upwards.',
    ' Still plenty to play.',
    ' Sharp focus from here.',
    ' Back stronger next GW.',
    ' All eyes on deadline.',
    ' Keeping the faith now.',
    ' Let the chase begin.',
    ' Back to the grind now.',
    ' Keeping heads up here.',
    ' Plenty of weeks left.',
    ' Better luck next week.',
    ' Huge GW coming right up.',
    ' On to the next deadline.',
    ' Key moves lined up next.',
    ' Focus shifts to next GW.',
    ' Margins remain razor thin.',
    ' Big swing coming next GW.',
    ' Staying patient right now.',
    ' Still time to climb high.',
    ' Time to plan the response.',
    ' Let the bounce-back begin.',
    ' Time to hunt green arrows.',
    ' Staying sharp for next GW.',
    ' Ready to attack next week.',
    ' Every point matters right now.',
    ' Plenty of green arrows ahead.',
    ' Tough breaks across the board.',
    ' Big decisions before deadline.',
    ' Staying calm, trusting the data.',
    ' Still a long season left ahead.',
    ' Focusing on the next move now.',
    ' Time to trust the process again.',
    ' Big swings still left this year.',
    ' Still plenty of season to climb.'
  ];
  const shortEnds=[
    ' Onward.',
    ' Reset.',
    ' Focus.',
    ' Next!',
    ' Soon.',
    ' Up!',
    ' Go.'
  ];
  // If too long, drop whole trailing sentences (never cut mid-word) until it fits <= max.
  if(full.length>max){
    const parts=b.match(/[^.!?]+[.!?]+/g)||[b];
    while(parts.length>1&&join(hook,parts.join('').trim(),closing,tagLine).length>max){
      parts.pop();
    }
    b=parts.join('').trim();
    full=join(hook,b,closing,tagLine);
  }
  // If STILL too long (e.g. very long player names in a single sentence), cut on clean clause/word boundary before a period.
  if(full.length>max){
    const overhead=hook.length+closing.length+tagLine.length+6;
    const budget=Math.max(15,max-overhead-1);
    let cut=b.slice(0,budget).trimEnd();
    const sp=cut.lastIndexOf(' ');
    if(sp>Math.floor(budget*0.5))cut=cut.slice(0,sp).trimEnd();
    b=cut.replace(/[,;:\s]+$/,'')+'.';
    full=join(hook,b,closing,tagLine);
  }
  // Build up to [277..280] using whole natural sentences.
  const used=new Set();
  for(let round=0;round<6&&full.length<min;round++){
    const need=min-full.length,room=max-full.length;
    const exact=sentences.find(s=>!used.has(s)&&s.length>=need&&s.length<=room&&!b.includes(s.trim()));
    if(exact){b+=exact;used.add(exact);full=join(hook,b,closing,tagLine);break;}
    // Pick a sentence that leaves enough room (ideally >= 14 or 0..3) so we can land cleanly in 277..280.
    const cands=sentences.filter(s=>!used.has(s)&&s.length<=room-14&&!b.includes(s.trim()));
    if(cands.length){
      const pick=cands[Math.floor(cands.length/2)];
      b+=pick;used.add(pick);full=join(hook,b,closing,tagLine);
      continue;
    }
    const fitAny=sentences.filter(s=>!used.has(s)&&s.length<=room&&!b.includes(s.trim())).sort((a,c)=>c.length-a.length)[0];
    if(fitAny){b+=fitAny;used.add(fitAny);full=join(hook,b,closing,tagLine);continue;}
    break;
  }
  // Exact 1..13 char clean bridge if still slightly under 277
  for(let tries=0;tries<4&&full.length<min;tries++){
    const need=min-full.length,room=max-full.length;
    const exact=shortEnds.find(s=>s.length>=need&&s.length<=room&&!b.includes(s.trim()));
    if(exact){b+=exact;full=join(hook,b,closing,tagLine);break;}
    // Try replacing trailing period with " — onwards!" etc.
    const swaps=[
      ' again',
      ' now',
      ' here',
      ' soon',
      ' too',
      ' yet',
      ' all',
      ' on'
    ];
    let hit=false;
    if(/\.$/.test(b)){
      for(const w of swaps){
        if(w.length>=need&&w.length<=room){
          b=b.slice(0,-1)+w+'.';
          full=join(hook,b,closing,tagLine);
          hit=true;break;
        }
      }
    }
    if(hit)break;
    const fitShort=shortEnds.filter(s=>s.length<=room).sort((a,c)=>c.length-a.length)[0];
    if(fitShort){b+=fitShort;full=join(hook,b,closing,tagLine);}
    else break;
  }
  return full;
}
function homePitchCaptionsOf(node){
  const c=getHomeShareCtx(node);
  const gw=c?.gw||activeGwNum()||'';
  const tags='#FPL #FPLCommunity '+(gw?'#GW'+gw:'#FPLVortex');
  const hasNet=c?.netNum!==null&&c?.netNum!==undefined;
  const ptsTxt=hasNet?(c.netNum+' points'):(c?.ptsVal?(c.ptsVal+' points'):'This GW in the books');
  let safetyTxt='';
  if(c?.deltaNum!==null&&c?.deltaNum!==undefined){
    safetyTxt=c.deltaNum<0?(Math.abs(c.deltaNum)+' below the safety score'):c.deltaNum>0?(c.deltaNum+' above the safety score'):'right on the safety score';
  }else if(c?.safetyLo!==null){
    safetyTxt='just below the safety score';
  }else if(c?.safetyHi!==null){
    safetyTxt='above the safety score';
  }
  const rankTxt=c?.rank?((c.arrow==='red'?'down to ':c.arrow==='green'?'up to ':'at ')+c.rank+' overall'):'';
  const statLead=[ptsTxt,safetyTxt,rankTxt].filter(Boolean).join(', ')+'.';
  const isRed=c?.arrow==='red',isGreen=c?.arrow==='green';
  const capBit=c?.capName?(' '+c.capName+' (C)'+(c.capPts?' ('+c.capPts+' pts)':'')+' led the XI.'):'';
  const benchBit=c?.topBenchName?(' '+c.topBenchName+(c.topBenchPts?' ('+c.topBenchPts+' pts)':'')+' sat on the bench.'):'';
  const hooks=isRed?[
    'Another brutal GW, another red arrow. 🔴',
    'Tough GW'+(gw?' '+gw:'')+' to take, red arrow hurts. 🔴'
  ]:isGreen?[
    'Green arrow locked in for GW'+(gw||'')+'. 🟢',
    'Strong GW'+(gw?' '+gw:'')+', climbing the ranks. 🟢'
  ]:[
    'GW'+(gw||'')+' wrapped — checking the score. ⚽',
    'Another wild FPL gameweek done. ⚽'
  ];
  const closings=isRed?[
    'Time to reassess, regroup and bounce back. 👊',
    'Reset, sharpen the squad and go again. 👊'
  ]:isGreen?[
    'Stay hungry, trust the plan and push on. 🔥',
    'Keep the momentum rolling next week. 💪'
  ]:[
    'Time to reassess, regroup and go again. 👊',
    'Sharp calls ahead — ready for next GW. 👊'
  ];
  const bodies=isRed?[
    statLead+' Key calls went against the squad this week. A painful lesson, no time to dwell on it.',
    statLead+capBit+benchBit,
    statLead+' Missing big swings proved costly this week. Staying disciplined for the next move.'
  ]:isGreen?[
    statLead+' The picks delivered when it mattered most. Staying humble and focused on the climb.',
    statLead+capBit+benchBit,
    statLead+' Building strong momentum before the next deadline. Eyes fixed on another green arrow.'
  ]:[
    statLead+' Every point counts in this tight stretch. Studying fixtures closely for next GW.',
    statLead+capBit+benchBit
  ];
  const out=[];
  for(let i=0;i<bodies.length;i++){
    out.push(fitCaption277to280(hooks[i%hooks.length],bodies[i],closings[i%closings.length],tags));
  }
  return out;
}
function homeRankCaptionsOf(card){
  const rankCard=card?.matches?.('#vxTestBbCard')?card:(card?.querySelector?.('#vxTestBbCard')||document.getElementById('vxTestBbCard'));
  if(!rankCard)return homePitchCaptionsOf(card||document.getElementById('pitch'));
  const gwTxt=normalizeText(rankCard.querySelector('.vxBbRankKicker')?.textContent);
  const gw=(gwTxt.match(/\d+/)||[])[0]||activeGwNum()||'';
  const tags='#FPL #FPLCommunity '+(gw?'#GW'+gw:'#FPLVortex');
  const headline=normalizeText(rankCard.querySelector('.vxBbHeadline')?.textContent);
  const rankVal=normalizeText(rankCard.querySelector('.vxBbRankNum')?.textContent);
  const deltaVal=normalizeText(rankCard.querySelector('.vxBbRankDelta')?.textContent);
  const kpis=[...rankCard.querySelectorAll('.vxBbKpiCell')].map(c=>({
    lbl:normalizeText(c.querySelector('.vxBbKpiLabel')?.textContent).toUpperCase(),
    val:normalizeText(c.querySelector('.vxBbKpiVal')?.textContent)
  }));
  const gwPts=kpis.find(k=>k.lbl.includes('GW PTS'))?.val||'';
  const safetyPts=kpis.find(k=>k.lbl.includes('SAFETY'))?.val||'';
  const tplPct=kpis.find(k=>k.lbl.includes('TEMPLATE'))?.val||'';
  const capName=normalizeText(rankCard.querySelector('.vxBbCapName')?.textContent);
  const capPts=normalizeText(rankCard.querySelector('.vxBbCapPts span')?.textContent);
  const isRed=rankCard.classList.contains('is-red');
  const isGreen=rankCard.classList.contains('is-green');
  const leadParts=[];
  if(gwPts&&gwPts!=='—')leadParts.push(gwPts+' GW pts');
  if(safetyPts&&safetyPts!=='—')leadParts.push('safety at '+safetyPts);
  if(rankVal&&rankVal!=='—')leadParts.push('live rank '+rankVal+(deltaVal&&!deltaVal.includes('Awaiting')?' ('+deltaVal.replace(/\s*·\s*/,' ')+')':''));
  const lead=(leadParts.length?leadParts.join(', '):'Tracking the live GW'+(gw?' '+gw:'')+' rank swing')+'.';
  const tplBit=tplPct&&tplPct!=='—'?(' Template rating sits at '+tplPct+' vs Top 10K.'):'';
  const capBit=capName&&capPts&&!capPts.includes('—')?(' Captain '+capName+' posted '+capPts+'.'):'';
  const hooks=isRed?[
    (headline||'Chasing the green arrow')+' in GW'+(gw||'')+'. 🔴',
    'Red arrow battle on in GW'+(gw||'')+'. 🔴'
  ]:isGreen?[
    (headline||'Climbing above safety')+' in GW'+(gw||'')+'. 🟢',
    'Green arrow locked for GW'+(gw||'')+'. 🟢'
  ]:[
    'Live GW'+(gw||'')+' rank tracker update. ⚽',
    'Checking the GW'+(gw||'')+' live rank curve. 📊'
  ];
  const closings=isRed?[
    'Margins are thin — one big swing flips the week. 👊',
    'Staying patient until the final bonus settles. 💪'
  ]:isGreen?[
    'Momentum is flowing — keep hunting those green arrows. 🔥',
    'Trusting the armband call and riding the climb. 💪'
  ]:[
    'Tracking every point until full-time bonus drops. ⚡',
    'Sharp focus on the rank ladder from here. 👊'
  ];
  const bodies=[
    lead+tplBit+capBit,
    lead+capBit+' Watching live safety margins closely.',
    lead+tplBit+' Fine margins across every rank tier.'
  ];
  return bodies.map((b,i)=>fitCaption277to280(hooks[i%hooks.length],b,closings[i%closings.length],tags));
}
function planShareCaptionsOf(){
  const c=getPlanShareCtx();
  const gw=c?.gw||activeGwNum()||'';
  const tags='#FPL #FPLCommunity '+(gw?'#GW'+gw:'#FPLVortex');
  const chipNames={WC:'Wildcard',FH:'Free Hit',BB:'Bench Boost',TC:'Triple Captain'};
  const chipTxt=c?.chip?(chipNames[c.chip]||c.chip):'';
  const meta=[];
  if(c?.transfers!=null&&c?.ft!=null)meta.push(c.transfers+'/'+c.ft+' FT');
  if(c?.hits)meta.push('−'+(4*c.hits)+' hit');
  if(c?.bank)meta.push(c.bank+' ITB');
  if(c?.xp)meta.push(c.xp+' GW xP');
  const statLead=(gw?'GW'+gw:'Next GW')+(chipTxt?' '+chipTxt:'')+' draft locked'+(meta.length?': '+meta.join(', '):'')+'.';
  const moveStr=c?.moves?.length?(' Transfers: '+c.moves.join(', ')+'.'):'';
  const capBit=c?.capName?(' Armband on '+c.capName+(c.capFx?' vs '+c.capFx:'')+(c.capXp?' ('+c.capXp+' xP)':'')+'.'):'';
  const viceBit=c?.viceName?(' VC: '+c.viceName+'.'):'';
  const benchBit=c?.topBenchName?(' First bench call: '+c.topBenchName+(c.topBenchXp?' ('+c.topBenchXp+' xP)':'')+'.'):'';
  const hooks=[
    'GW'+(gw||'')+' masterplan is locked in. ♟️',
    'Deadline prep dialed for GW'+(gw||'')+'. 🔥',
    'Rate this GW'+(gw||'')+' draft before lock. ⚽'
  ];
  const closings=[
    'Trust the data, back your call and climb. 👊',
    'Smart move now or hold the transfer? Drop yours. 💪',
    'One sharp call separates the green arrows. 🚀'
  ];
  const bodies=[
    statLead+moveStr+capBit,
    statLead+capBit+viceBit+benchBit,
    statLead+' Squad structure built for fixtures and upside.'+moveStr
  ];
  return bodies.map((b,i)=>fitCaption277to280(hooks[i%hooks.length],b,closings[i%closings.length],tags));
}
function eliteCaptionsOf(node,title){
  const isPlan=node.matches('#manualplan,#manualplan .mp-pitch')||Boolean(node.closest('#manualplan'));
  const isHome=node.matches('#pitch,#pitch .homeSquad')||Boolean(node.closest('#pitch'));
  if(isPlan){
    if(isFix100())return planShareCaptionsOf();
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
    return homePitchCaptionsOf(node);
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
function fileFor(blob,title,gwNum){
  const jpeg=blob.type==='image/jpeg';
  if(isFix100()&&shareScope==='planShare'){
    const gw=Number(gwNum)||activeGwNum()||'next';
    return new File([blob],'fplvortex-GW'+gw+(jpeg?'.jpg':'.png'),{type:jpeg?'image/jpeg':'image/png'});
  }
  return new File([blob],'FPL-VORTEX-'+title.replace(/[^a-z0-9]+/gi,'-').slice(0,55)+'-'+new Date().toISOString().slice(0,10)+(jpeg?'.jpg':'.png'),{type:jpeg?'image/jpeg':'image/png'});
}
function compatibleFor(result,title,gwNum){return result.jpeg?fileFor(result.jpeg,title,gwNum):null}
function preferredFile(png,jpg){return (android||png?.size>5*1024*1024)&&nativeSupported(jpg)?jpg:nativeSupported(png)?png:nativeSupported(jpg)?jpg:null}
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
  if(!bar)return;
  let b=bar.querySelector('#vxTopShareBtn');
  if(!b){
    b=document.createElement('button');
    b.type='button';b.id='vxTopShareBtn';b.title='Share full-page image to social media';
    b.setAttribute('aria-label','Share full page image');
    b.innerHTML=icon;
    b.addEventListener('click',e=>{
      e.preventDefault();e.stopPropagation();
      const pg=document.querySelector('main.shell > .page.active');
      if(!pg)return;
      if(pg.id==='pitch'){
        openShare(pg,b,false,'homeStudio');
        return;
      }
      if(isFix100()&&pg.id==='manualplan'){
        const mp=pg.querySelector('.mp-pitch')||pg;
        openShare(mp,b,false,'planShare');
        return;
      }
      openShare(pg,b,false,'page');
    });
  }
  const themeSw=bar.querySelector('#themeSw');
  if(themeSw){
    if(b.nextElementSibling!==themeSw)bar.insertBefore(b,themeSw);
  }else if(b.parentElement!==bar){
    bar.prepend(b);
  }
}
function ensureDeadlineShareBtn(){
  const dl=document.querySelector('#pitch #vxStudioDeadline');
  if(!dl)return;
  const clock=dl.querySelector('.vxDlClock');
  if(!clock)return;
  let b=dl.querySelector('#vxDeadlineShareBtn');
  if(!b){
    b=document.createElement('button');
    b.type='button';b.id='vxDeadlineShareBtn';b.className='vxDeadlineShareBtn';
    b.title='Share live gameweek rank card PNG';
    b.setAttribute('aria-label','Share live gameweek rank card');
    b.innerHTML=icon;
    b.addEventListener('click',async e=>{
      e.preventDefault();e.stopPropagation();
      try{window.vxRenderTestBb?.();}catch(_){}
      let card=document.querySelector('#pitch #vxTestBbCard');
      if(!card&&typeof vxDashLoadMatches==='function'){
        try{await vxDashLoadMatches();window.vxRenderTestBb?.();}catch(_){}
        card=document.querySelector('#pitch #vxTestBbCard');
      }
      const target=card||document.getElementById('vxDashMatches')||document.getElementById('pitch');
      openShare(target,b,false,'homeRank');
    });
  }
  if(b.nextElementSibling!==clock)dl.insertBefore(b,clock);
}
function attach(){
  rafPending=false;
  ensureTopShareBtn();
  ensureDeadlineShareBtn();
  for(const node of document.querySelectorAll(selector)){
    if(node.closest('#vxShareDialog,#vxShareStage'))continue;
    if(isFix100()&&node.closest('#pitch'))continue;
    if(isFix100()&&node.closest('#manualplan')&&!node.matches('#manualplan .mp-pitch'))continue;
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
    button.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();openShare(node,button,false,home?'homePitch':(plan&&isFix100()?'planShare':'page'))});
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
    if(r.target instanceof Element&&r.target.id==='vxStudioDeadline'){ensureDeadlineShareBtn();}
    for(const n of r.addedNodes){
      if(n.nodeType===1&&!n.matches('.vxShareButton,#vxTopShareBtn,#vxDeadlineShareBtn,#vxShareDialog,#vxShareStage,.ds-ripple')&&!n.closest('#vxShareDialog,#vxShareStage')){queue();return;}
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

const excluded='.vxShareButton,#vxTopShareBtn,#vxDeadlineShareBtn,.vxChipClose,.tools,.manualDetails,.idBar,.sourceLine,.vxPager,.mp-profileclose,.vxTeamClose,.mp-profile-actions,.mp-proftabs,.matrixSwipe,.vxPager button,.mp-controls,.mp-infobtn,.mp-quick,.vx-nav-sym-group,.vx-fdr-sym-refresh,.vx-compact-refresh,.vxManagerSaved,#vxInsFilterBackdrop,#vxInsFilterDrawer,#vxInsFilterBtn,#vxInsRefreshBtn,script,iframe,video,textarea';
const expand='.teamTable,.tableWrap,.vxHomeScroll,.mp-tablewrap,.vxProfileFixtureScroll,.mp-weektable,.vx-scroll,.mp-chart,.mp-profilefixtures,.vxDashCalendarScroll,.vx-ins-scroll,.vx-fc-scroll,.vx-compact-wrap';

function lightClone(node,light,opts={}){
  const copy=node.cloneNode(true);
  const liveNodes=[node,...node.querySelectorAll('*')];
  const copyNodes=[copy,...copy.querySelectorAll('*')];
  const selectStyle=light
    ?'background:#FFFFFF;color:#0F172A;border:1px solid #CBD5E1;'
    :'background:#151F33;color:#F8FAFC;border:1px solid rgba(255,255,255,0.16);';
  for(let i=liveNodes.length-1;i>=0;i--){
    const s=liveNodes[i],d=copyNodes[i];
    if(!d)continue;
    if(s.hidden||(s.style&&s.style.display==='none')){d.remove();continue;}
    if(d instanceof HTMLElement||d instanceof SVGElement){
      if(s.id)d.setAttribute('data-vx-orig-id',s.id);
      if(s.matches(expand)||s.id==='teamMatrix')d.setAttribute('data-vx-export-expand','1');
      if(s.classList?.contains('page')&&s!==node){d.classList.remove('page','active');}
      d.removeAttribute('id');d.removeAttribute('onclick');d.removeAttribute('onload');d.removeAttribute('onerror');d.removeAttribute('tabindex');
      if(s instanceof SVGElement){
        try{
          const r=s.getBoundingClientRect();
          if(r.width>0&&r.height>0){
            const w=Math.ceil(r.width),h=Math.ceil(r.height);
            d.setAttribute('width',String(w));d.setAttribute('height',String(h));
            d.style.width=w+'px';d.style.height=h+'px';
            d.style.maxWidth=w+'px';d.style.maxHeight=h+'px';
            d.style.flexShrink='0';
          }
        }catch(_){}
      }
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
        continue;
      }
      if(s instanceof HTMLSelectElement){
        const span=document.createElement('span');
        span.className='vxShareSelectVal';
        span.style.cssText=selectStyle;
        span.textContent=(s.options[s.selectedIndex]?.textContent||s.value||'').trim();
        d.replaceWith(span);
        continue;
      }
      if(s instanceof HTMLInputElement){
        if(opts.keepInputs){
          const span=document.createElement('span');
          span.className='vxShareInputVal';
          span.textContent=(s.value||s.placeholder||'').trim();
          d.replaceWith(span);
          continue;
        }
        const box=d.closest('.vx-ins-searchbox');
        if(box){
          const q=(s.value||'').trim();
          if(q){
            const pill=document.createElement('span');
            pill.className='vxShareSelectVal';
            pill.style.cssText=selectStyle;
            pill.textContent='Search: '+q;
            box.replaceWith(pill);
          }else{
            box.remove();
          }
        }else{
          d.remove();
        }
        continue;
      }
    }
  }
  const exSel=opts.keepSourceLine?excluded.replace('.sourceLine,',''):excluded;
  copy.querySelectorAll(exSel).forEach(n=>{
    if(opts.keepPitchShare&&n.classList?.contains('vxPitchShare'))return;
    n.remove();
  });
  if(!opts.keepBadges&&node.matches('#pitch,#pitch .homeSquad,#manualplan,#manualplan .mp-pitch,#planner,#planner .tpPitch')){
    copy.querySelectorAll('.badge,.vxTeamBadge,.mp-pitchbrand').forEach(n=>n.remove());
  }
  if(copy.classList?.contains('page')){
    copy.style.display='block';
    copy.style.width='100%';
    copy.style.padding='0';
    copy.style.margin='0';
  }
  if(!opts.noWrap&&!node.classList?.contains('page')){
    const ancPage=node.closest('.page');
    if(ancPage){
      const wrap=document.createElement(ancPage.tagName.toLowerCase());
      wrap.className='page active';
      wrap.style.cssText='display:block;width:100%;padding:0;margin:0';
      if(ancPage.id)wrap.setAttribute('data-vx-orig-id',ancPage.id);
      wrap.append(copy);
      return wrap;
    }
  }
  return copy;
}
function blobData(blob){return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(blob)})}
async function waitImgReady(img){
  if(typeof img.decode==='function'){
    try{await img.decode();return true;}catch(_){}
  }
  if(img.complete&&img.naturalWidth>0)return true;
  return new Promise(resolve=>{
    let done=false;
    const finish=ok=>{if(!done){done=true;resolve(ok);}};
    const t=setTimeout(()=>finish(img.complete&&img.naturalWidth>0),2500);
    img.addEventListener('load',()=>{clearTimeout(t);finish(true);},{once:true});
    img.addEventListener('error',()=>{clearTimeout(t);finish(false);},{once:true});
  });
}
async function embedImage(img,cache){
  img.loading='eager';
  img.decoding='sync';
  const src=img.dataset.vxSrc||img.src;
  if(!src)return true;
  if(src.startsWith('data:'))return waitImgReady(img);
  if(!cache.has(src))cache.set(src,(async()=>{
    let u=new URL(src,location.href),r;
    if(u.origin===location.origin)r=await fetch(u,{credentials:'same-origin',signal:AbortSignal.timeout(8000)});
    else{try{r=await fetch(u,{mode:'cors',credentials:'omit',signal:AbortSignal.timeout(4500)});if(!r.ok)throw Error()}catch(_){r=await fetch('/api/share-image?url='+encodeURIComponent(u.href),{credentials:'same-origin',signal:AbortSignal.timeout(8000)})}}
    if(!r.ok)throw Error('Image unavailable');return blobData(await r.blob());
  })());
  try{
    img.src=await cache.get(src);
    return await waitImgReady(img);
  }catch(_){
    img.removeAttribute('src');
    img.style.visibility='hidden';
    return false;
  }
}
function copyRootTokens(stage){
  try{
    const cs=getComputedStyle(document.documentElement);
    for(const key of cs){
      if(key.startsWith('--'))stage.style.setProperty(key,cs.getPropertyValue(key));
    }
  }catch(_){}
}
function stageToggleIds(stage,restore){
  stage.querySelectorAll('[data-vx-orig-id]').forEach(el=>{
    if(restore){
      const oid=el.getAttribute('data-vx-orig-id');
      if(oid)el.id=oid;
    }else{
      el.removeAttribute('id');
    }
  });
}
function cloneHomePitchOnly(node,light){
  const pitchRoot=node.closest('#pitch')||document.getElementById('pitch');
  const squad=node.matches?.('.homeSquad')?node:pitchRoot?.querySelector('.homeSquad');
  const other=squad?.dataset?.vxDashWeek==='other';
  const liveContainer=other?squad?.querySelector('#vxDashOther'):squad;
  const wrap=document.createElement('section');
  wrap.className='page active';
  wrap.setAttribute('data-vx-orig-id','pitch');
  wrap.style.cssText='display:block;width:100%;padding:0;margin:0;background:transparent';
  const sqWrap=document.createElement('section');
  sqWrap.className='homeSquad';
  sqWrap.setAttribute('data-home-view','pitch');
  sqWrap.style.cssText='display:block;width:100%;margin:0;padding:0;border:0;background:transparent;box-shadow:none';
  const livePitch=liveContainer?.querySelector(':scope > .pitchWrap')||liveContainer?.querySelector('.pitchWrap');
  const liveBench=liveContainer?.querySelector(':scope > .benchBox')||liveContainer?.querySelector('.benchBox');
  if(livePitch)sqWrap.append(lightClone(livePitch,light));
  if(liveBench)sqWrap.append(lightClone(liveBench,light));
  // Unwrap single-element page wrappers added by lightClone
  [...sqWrap.children].forEach(ch=>{
    if(ch.getAttribute&&ch.getAttribute('data-vx-orig-id')==='pitch'&&ch.firstElementChild){
      ch.replaceWith(ch.firstElementChild);
    }
  });
  wrap.append(sqWrap);
  return wrap;
}
function cloneHomeStudio(node,light){
  const pitchRoot=node.closest('#pitch')||document.getElementById('pitch');
  const liveShell=pitchRoot?.querySelector('.vxStudioShell');
  const liveLeft=liveShell?.querySelector('.vxStudioLeft');
  const liveSquad=liveShell?.querySelector('.homeSquad');
  const opts={keepInputs:true,keepSourceLine:true,keepBadges:true,keepPitchShare:true,noWrap:true};
  const wrap=document.createElement('section');
  wrap.className='page active';
  wrap.setAttribute('data-vx-orig-id','pitch');
  const shell=document.createElement('div');
  shell.className='vxStudioShell';
  if(liveLeft)shell.append(lightClone(liveLeft,light,opts));
  if(liveSquad)shell.append(lightClone(liveSquad,light,opts));
  wrap.append(shell);
  return wrap;
}
function cloneHomeRankCard(node,light){
  const liveCard=node?.matches?.('#vxTestBbCard')?node:(node?.querySelector?.('#vxTestBbCard')||document.querySelector('#pitch #vxTestBbCard'));
  if(!liveCard)return null;
  const copy=lightClone(liveCard,light,{keepBadges:true,noWrap:true});
  copy.querySelectorAll('.vxBbChartTip').forEach(n=>n.remove());
  return copy;
}
function buildFix100Header(headingText){
  const bar=document.createElement('div');
  bar.className='vxFix100Bar';
  const logoWrap=document.createElement('div');
  logoWrap.className='vxFix100LogoWrap';
  const logo=document.createElement('img');
  logo.src='/logo.png';
  logo.alt='FPL VORTEX';
  logoWrap.append(logo);
  const h=document.createElement('h1');
  h.className='vxFix100Heading';
  h.textContent=headingText;
  bar.append(logoWrap,h);
  return bar;
}
function unwrapLightClone(el,origId){
  if(el&&el.getAttribute&&el.getAttribute('data-vx-orig-id')===origId&&el.firstElementChild)return el.firstElementChild;
  return el;
}
function toShareUpper(s){
  return String(s||'').trim().replace(/\u00df/g,'\uE000').toUpperCase().replace(/\uE000/g,'\u00df');
}
function buildHomeShareCard(srcCard,benchLabelText){
  const card=document.createElement('div');
  card.className='vxhs-card'+(benchLabelText?' is-bench':'');
  if(!srcCard){
    card.classList.add('is-empty');
    card.textContent='\u2014';
    return card;
  }
  if(srcCard.classList.contains('risk'))card.classList.add('is-risk');
  if(srcCard.classList.contains('out'))card.classList.add('is-out');
  if(benchLabelText){
    const lbl=document.createElement('div');
    lbl.className='vxhs-bench-slot';
    lbl.textContent=toShareUpper(benchLabelText);
    card.append(lbl);
  }
  const srcPortrait=srcCard.querySelector('.vxHomePortrait')||srcCard;
  const portrait=document.createElement('div');
  portrait.className='vxhs-portrait';
  const rawBg=srcPortrait.style?.background||srcPortrait.style?.backgroundImage||getComputedStyle(srcPortrait).background||'';
  if(rawBg&&rawBg!=='none'&&!/^rgba?\(\s*0,\s*0,\s*0,\s*0\s*\)/i.test(rawBg.trim())){
    portrait.style.setProperty('background',rawBg,'important');
  }else{
    portrait.style.setProperty('background','linear-gradient(180deg, #1E293B 0%, #243146 100%)','important');
  }
  const srcWm=srcPortrait.querySelector('.vx-pitch-wm');
  const srcBadge=srcCard.querySelector('.badge');
  const wmSrc=srcWm&&srcWm.style.display!=='none'?(srcWm.currentSrc||srcWm.src):(srcBadge?(srcBadge.currentSrc||srcBadge.src):'');
  if(wmSrc){
    const wm=document.createElement('img');
    wm.className='vx-pitch-wm';
    wm.alt='';
    wm.setAttribute('aria-hidden','true');
    wm.loading='eager';
    wm.decoding='sync';
    wm.crossOrigin='anonymous';
    wm.dataset.vxSrc=wmSrc;
    wm.src=wmSrc;
    portrait.append(wm);
  }
  if(srcBadge&&(srcBadge.currentSrc||srcBadge.src)){
    const bSrc=srcBadge.currentSrc||srcBadge.src;
    const badge=document.createElement('img');
    badge.className='vxhs-badge';
    badge.alt='';
    badge.setAttribute('aria-hidden','true');
    badge.loading='eager';
    badge.decoding='sync';
    badge.crossOrigin='anonymous';
    badge.dataset.vxSrc=bSrc;
    badge.src=bSrc;
    portrait.append(badge);
  }
  const srcSt=srcCard.querySelector('.vx-st-wrap');
  if(srcSt){
    const st=srcSt.cloneNode(true);
    st.querySelectorAll('[id]').forEach(x=>x.removeAttribute('id'));
    if(!srcBadge)st.classList.add('is-top-left');
    portrait.append(st);
  }
  const srcArm=srcCard.querySelector('.arm');
  if(srcArm){
    const role=toShareUpper(srcArm.textContent||'');
    if(role){
      const arm=document.createElement('span');
      arm.className='vxhs-arm '+(role==='C'?'is-cap':'is-vice');
      arm.textContent=role;
      portrait.append(arm);
    }
  }
  const srcPhoto=srcCard.querySelector('img.photo');
  if(srcPhoto&&(srcPhoto.currentSrc||srcPhoto.src)){
    const ph=document.createElement('img');
    ph.className='vxhs-photo';
    ph.alt=srcPhoto.alt||'';
    ph.loading='eager';
    ph.decoding='sync';
    ph.crossOrigin='anonymous';
    const pSrc=srcPhoto.currentSrc||srcPhoto.src;
    ph.dataset.vxSrc=pSrc;
    ph.src=pSrc;
    portrait.append(ph);
  }
  const srcStat=srcCard.querySelector('.stat');
  if(srcStat){
    const stEl=document.createElement('span');
    stEl.className='vxhs-stat'+(srcStat.classList.contains('liveStat')?' is-live':'');
    stEl.textContent=(srcStat.textContent||'').trim();
    portrait.append(stEl);
  }
  card.append(portrait);
  const srcNm=srcCard.querySelector('.nm');
  if(srcNm){
    const nm=document.createElement('div');
    const txt=toShareUpper(srcNm.textContent||'');
    nm.className='vxhs-name'+(txt.length>=13?' is-long':'');
    nm.textContent=txt;
    card.append(nm);
  }
  const srcFix=srcCard.querySelector('.fix');
  if(srcFix){
    const fixWrap=document.createElement('div');
    fixWrap.className='vxhs-fix';
    const fxChips=[...srcFix.querySelectorAll('.vxHomeFixture')];
    if(fxChips.length){
      fxChips.forEach(fc=>{
        const pill=document.createElement('span');
        const cls=[...fc.classList].filter(c=>c!=='vxHomeFixture').join(' ');
        pill.className='vxhs-fx '+cls;
        pill.textContent=toShareUpper(fc.textContent||'').replace(/\s+\(([HA])\)/g,'($1)');
        fixWrap.append(pill);
      });
    }else{
      const pill=document.createElement('span');
      pill.className='vxhs-fx is-plain';
      pill.textContent=toShareUpper(srcFix.textContent||'');
      fixWrap.append(pill);
    }
    card.append(fixWrap);
  }
  return card;
}
function cloneFix100Home(node){
  const pitchRoot=node.closest('#pitch')||document.getElementById('pitch');
  const squad=node.matches?.('.homeSquad')?node:pitchRoot?.querySelector('.homeSquad');
  const other=squad?.dataset?.vxDashWeek==='other';
  const liveContainer=other?squad?.querySelector('#vxDashOther'):squad;
  const livePitch=liveContainer?.querySelector(':scope > .pitchWrap')||liveContainer?.querySelector('.pitchWrap');
  const liveBench=liveContainer?.querySelector(':scope > .benchBox')||liveContainer?.querySelector('.benchBox');
  const ctx=getHomeShareCtx(node);
  const gwText=normalizeText(pitchRoot?.querySelector('#vxDashGw')?.textContent)||(ctx?.gw?'GW '+ctx.gw:(activeGwNum()?'GW '+activeGwNum():'GW'));

  const wrap=document.createElement('div');
  wrap.className='vxhs-root';

  // 1. Header: Top-left dark navy logo pill (/logo.png exact aspect) + SQUAD & MATCHDAY + thin full-width divider
  const header=document.createElement('div');
  header.className='vxhs-header';
  const logoPill=document.createElement('div');
  logoPill.className='vxhs-logo-pill';
  const logo=document.createElement('img');
  logo.className='vxhs-logo';
  logo.src='/logo.png';
  logo.dataset.vxSrc='/logo.png';
  logo.alt='FPL VORTEX';
  logo.loading='eager';
  logo.decoding='sync';
  logoPill.append(logo);
  const h1=document.createElement('h1');
  h1.className='vxhs-title';
  h1.textContent='SQUAD & MATCHDAY';
  header.append(logoPill,h1);
  wrap.append(header);

  // 2. Main 2-column body (Left Stats Panel + Right Pitch & Substitutes)
  const grid=document.createElement('div');
  grid.className='vxhs-grid';

  // Left Stats Panel
  const left=document.createElement('aside');
  left.className='vxhs-left';

  const gwPill=document.createElement('div');
  gwPill.className='vxhs-gw-pill';
  const teamLbl=document.createElement('span');
  teamLbl.className='vxhs-team-lbl';
  teamLbl.textContent='MY TEAM';
  const gwVal=document.createElement('strong');
  gwVal.className='vxhs-gw-val';
  gwVal.textContent=gwText.toUpperCase();
  gwPill.append(teamLbl,gwVal);
  left.append(gwPill);

  const statsGrid=document.createElement('div');
  statsGrid.className='vxhs-stats';
  const liveKpis=[...(pitchRoot?.querySelectorAll('.vxHomeTop .scorebar .miniK')||[])].map(el=>({
    val:(el.querySelector('b')?.textContent||'\u2014').trim(),
    lbl:(el.querySelector('span')?.textContent||'').trim().toUpperCase(),
    trend:el.getAttribute('data-rank-trend')||''
  })).filter(x=>x.lbl&&x.lbl!=='GW');

  const pickKpi=(re,defVal,defLbl)=>{
    const found=liveKpis.find(x=>re.test(x.lbl));
    return found||{val:defVal,lbl:defLbl,trend:''};
  };
  const primaryKpi=liveKpis.find(x=>/(XPTS|LIVE|NET|PTS|PROJECTED)/i.test(x.lbl)&&x.lbl!=='TOTAL')||{val:ctx?.ptsVal||'\u2014',lbl:ctx?.ptsLabel||'XPTS',trend:''};
  const totalKpi=pickKpi(/^TOTAL$/,'\u2014','TOTAL');
  const bankKpi=pickKpi(/^BANK$/,ctx?.bank||'\u2014','BANK');
  const rankKpi=pickKpi(/^(RANK|SQUAD)$/,ctx?.rank||'\u2014','RANK');
  const ftKpi=pickKpi(/^FT$/,ctx?.ft||'\u2014','FT');

  [primaryKpi,totalKpi,bankKpi,rankKpi,{...ftKpi,full:true}].forEach(k=>{
    const card=document.createElement('div');
    card.className='vxhs-stat-card'+(k.full?' is-full':'');
    if(k.trend)card.setAttribute('data-rank-trend',k.trend);
    const b=document.createElement('b');
    b.textContent=k.val||'\u2014';
    const small=document.createElement('small');
    small.textContent=k.lbl;
    card.append(b,small);
    statsGrid.append(card);
  });
  left.append(statsGrid);

  const chipsGrid=document.createElement('div');
  chipsGrid.className='vxhs-chips';
  const liveChips=[...(pitchRoot?.querySelectorAll('.vxHomeTop .vxHomeChipStrip .homeChip')||[])];
  liveChips.slice(0,4).forEach(ch=>{
    const card=document.createElement('div');
    const st=ch.classList.contains('used')?'used':ch.classList.contains('unused')?'unused':'unknown';
    card.className='vxhs-chip '+st;
    const srcImg=ch.querySelector('img.vxHomeChipImage');
    if(srcImg&&(srcImg.currentSrc||srcImg.src)){
      const img=document.createElement('img');
      img.className='vxhs-chip-img';
      img.alt='';
      img.setAttribute('aria-hidden','true');
      img.loading='eager';
      img.decoding='sync';
      img.crossOrigin='anonymous';
      const cSrc=srcImg.currentSrc||srcImg.src;
      img.dataset.vxSrc=cSrc;
      img.src=cSrc;
      card.append(img);
    }
    const code=document.createElement('b');
    code.className='vxhs-chip-code';
    code.textContent=(ch.querySelector('.vxHomeChipCode')?.textContent||ch.dataset.chip||'').trim().toUpperCase();
    const small=document.createElement('small');
    small.className='vxhs-chip-stat';
    const rawSub=(ch.querySelector('small')?.textContent||'').trim();
    small.textContent=rawSub==='\u2713'?'Avail':(rawSub||'\u2014');
    card.append(code,small);
    chipsGrid.append(card);
  });
  if(chipsGrid.children.length)left.append(chipsGrid);

  // Right Column: Emerald Pitch + Substitutes
  const right=document.createElement('div');
  right.className='vxhs-right';

  const pitch=document.createElement('div');
  pitch.className='vxhs-pitch';
  const markings=document.createElement('div');
  markings.className='vxhs-markings';
  markings.setAttribute('aria-hidden','true');
  markings.innerHTML='<div class="vxhs-pen-top"></div><div class="vxhs-goal-top"></div><div class="vxhs-halfway"></div><div class="vxhs-circle"></div><div class="vxhs-spot"></div><div class="vxhs-pen-bot"></div><div class="vxhs-goal-bot"></div>';
  pitch.append(markings);

  const liveTracker=livePitch?.querySelector(':scope > .vxLiveTracker');
  const futurePts=livePitch?.querySelector(':scope > .vxFuturePoints');
  if(liveTracker){
    const tr=document.createElement('div');
    tr.className='vxhs-tracker';
    tr.dataset.tone=liveTracker.dataset.tone||'unknown';
    const netVal=document.createElement('b');
    netVal.textContent=(liveTracker.querySelector('[data-net]')?.textContent||'\u2014').trim();
    const netLbl=document.createElement('small');
    netLbl.textContent=(liveTracker.querySelector('.vxTrackNet small')?.textContent||'GW NET').trim().toUpperCase();
    const pill=document.createElement('span');
    pill.className='vxhs-tracker-pill';
    pill.textContent=(liveTracker.querySelector('[data-safety]')?.textContent||'\u2014').trim();
    tr.append(netVal,netLbl,pill);
    pitch.append(tr);
  }else if(futurePts){
    const tr=document.createElement('div');
    tr.className='vxhs-tracker';
    tr.dataset.tone='unknown';
    const netVal=document.createElement('b');
    netVal.textContent=(futurePts.querySelector('b')?.textContent||'\u2014').trim();
    const netLbl=document.createElement('small');
    netLbl.textContent=(futurePts.querySelector('small')?.textContent||'TOTAL XPTS').trim().toUpperCase();
    const pill=document.createElement('span');
    pill.className='vxhs-tracker-pill';
    pill.textContent=gwText.toUpperCase();
    tr.append(netVal,netLbl,pill);
    pitch.append(tr);
  }

  const lines=document.createElement('div');
  lines.className='vxhs-lines';
  const liveRows=[...(livePitch?.querySelectorAll('.pitchRows .pitchRow')||[])];
  if(liveRows.length){
    liveRows.forEach(srcRow=>{
      const row=document.createElement('div');
      row.className='vxhs-line';
      const cards=[...srcRow.querySelectorAll(':scope > .pCard')];
      cards.forEach(c=>row.append(buildHomeShareCard(c,'')));
      lines.append(row);
    });
  }else{
    const empty=document.createElement('div');
    empty.className='vxhs-empty';
    empty.textContent='Squad lineup not loaded yet';
    lines.append(empty);
  }
  pitch.append(lines);
  right.append(pitch);

  const benchWrap=document.createElement('div');
  benchWrap.className='vxhs-bench';
  const benchTitle=document.createElement('h2');
  benchTitle.className='vxhs-bench-title';
  benchTitle.textContent='SUBSTITUTES';
  benchWrap.append(benchTitle);
  const benchRow=document.createElement('div');
  benchRow.className='vxhs-bench-row';
  const liveBenchCards=[...(liveBench?.querySelectorAll('.benchRow .pCard')||[])].slice(0,4);
  liveBenchCards.forEach((c,idx)=>{
    const rawLbl=(c.querySelector('.benchLabel')?.textContent||'').trim();
    const slotLbl=(rawLbl==='GK'||rawLbl==='GKP'||/^B[123]$/i.test(rawLbl))?rawLbl:(idx===0?'GK':'B'+idx);
    benchRow.append(buildHomeShareCard(c,slotLbl));
  });
  benchWrap.append(benchRow);
  right.append(benchWrap);

  grid.append(left,right);
  wrap.append(grid);
  return wrap;
}
function buildPlanShareCard(srcSlot){
  const srcPerson=srcSlot?.matches?.('.mp-person')?srcSlot:srcSlot?.querySelector?.('.mp-person');
  const card=document.createElement('div');
  if(!srcPerson){
    card.className='vxps-card is-vacant';
    card.textContent='—';
    return card;
  }
  if(srcPerson.classList.contains('mp-vacant')){
    card.className='vxps-card is-vacant';
    const smallEl=document.createElement('small');
    smallEl.textContent=srcPerson.querySelector('small')?.textContent||'';
    const plusEl=document.createElement('strong');
    plusEl.textContent='＋';
    const spanEl=document.createElement('span');
    spanEl.textContent=srcPerson.querySelector('span')?.textContent||'Empty Slot';
    card.append(smallEl,plusEl,spanEl);
    return card;
  }
  card.className='vxps-card';
  const srcPortrait=srcPerson.querySelector('.mp-portrait');
  const portrait=document.createElement('div');
  portrait.className='vxps-portrait';
  if(srcPortrait){
    const bg=srcPortrait.style?.background||srcPortrait.style?.backgroundImage||getComputedStyle(srcPortrait).background;
    if(bg&&bg!=='none')portrait.style.setProperty('background',bg,'important');
    const srcWm=srcPortrait.querySelector('.vx-pitch-wm');
    const srcBadge=srcPortrait.querySelector('.badge');
    const wmSrc=srcWm?(srcWm.currentSrc||srcWm.src):(srcBadge?(srcBadge.currentSrc||srcBadge.src):'');
    if(wmSrc){
      const wm=document.createElement('img');
      wm.className='vx-pitch-wm';
      wm.alt='';
      wm.setAttribute('aria-hidden','true');
      wm.loading='eager';
      wm.decoding='sync';
      wm.crossOrigin='anonymous';
      wm.dataset.vxSrc=wmSrc;
      wm.src=wmSrc;
      portrait.append(wm);
    }
    const srcSt=srcPortrait.querySelector('.vx-st-wrap');
    if(srcSt){
      const st=srcSt.cloneNode(true);
      st.querySelectorAll('[id]').forEach(x=>x.removeAttribute('id'));
      portrait.append(st);
    }
    const srcArm=srcPortrait.querySelector('.mp-arm');
    if(srcArm){
      const arm=document.createElement('span');
      arm.className=srcArm.className;
      arm.textContent=srcArm.textContent.trim();
      portrait.append(arm);
    }
    const srcPhoto=srcPortrait.querySelector('.mp-photo');
    if(srcPhoto){
      const ph=document.createElement('img');
      ph.className='vxps-photo';
      ph.alt=srcPhoto.alt||'';
      ph.loading='eager';
      ph.decoding='sync';
      ph.crossOrigin='anonymous';
      const pSrc=srcPhoto.currentSrc||srcPhoto.src;
      if(pSrc){ph.dataset.vxSrc=pSrc;ph.src=pSrc;}
      portrait.append(ph);
    }
  }
  card.append(portrait);
  const srcName=srcPerson.querySelector('.mp-name');
  if(srcName){
    const nm=document.createElement('div');
    nm.className='vxps-name';
    nm.textContent=(srcName.textContent||'').trim();
    card.append(nm);
  }
  const srcFc=srcPerson.querySelector('.mp-cardforecasts');
  if(srcFc){
    const fc=srcFc.cloneNode(true);
    fc.querySelectorAll('[id]').forEach(x=>x.removeAttribute('id'));
    card.append(fc);
  }
  return card;
}
function cloneFix100Plan(node){
  const planRoot=node.closest('#manualplan')||document.getElementById('manualplan');
  const c=getPlanShareCtx();
  const gw=c?.gw||activeGwNum()||'';
  const wrap=document.createElement('div');
  wrap.className='vxps-root';

  // 1. Logo centered at top
  const logoRow=document.createElement('div');
  logoRow.className='vxps-logo-row';
  const logoPill=document.createElement('div');
  logoPill.className='vxps-logo-pill';
  const logo=document.createElement('img');
  logo.className='vxps-logo';
  logo.src='/logo.png';
  logo.dataset.vxSrc='/logo.png';
  logo.alt='FPL VORTEX';
  logo.loading='eager';
  logo.decoding='sync';
  logoPill.append(logo);
  logoRow.append(logoPill);
  wrap.append(logoRow);

  // 2. Heading: FPL VORTEX - TEAM PLANNER + GW badge
  const headRow=document.createElement('div');
  headRow.className='vxps-heading-row';
  const h1=document.createElement('h1');
  h1.className='vxps-title';
  h1.textContent='FPL VORTEX - TEAM PLANNER';
  headRow.append(h1);
  if(gw){
    const pill=document.createElement('span');
    pill.className='vxps-gw-badge';
    pill.textContent='GW '+gw;
    headRow.append(pill);
  }
  wrap.append(headRow);

  // 3. Stats row: Transfers, Costs, Bank, GW xP
  const statsRow=document.createElement('div');
  statsRow.className='vxps-stats';
  const liveKpis=[...(planRoot?.querySelectorAll('.mp-kpis > div')||[])];
  const labelNorm=['TRANSFERS','COSTS','BANK','GW XP'];
  if(liveKpis.length>=4){
    liveKpis.slice(0,4).forEach((box,idx)=>{
      const stat=document.createElement('div');
      stat.className='vxps-stat';
      const valEl=document.createElement('b');
      const liveB=box.querySelector('b');
      valEl.textContent=(liveB?.textContent||'—').trim();
      if(liveB?.classList?.contains('mp-danger'))valEl.classList.add('is-danger');
      const lblEl=document.createElement('small');
      lblEl.textContent=labelNorm[idx]||(box.querySelector('small')?.textContent||'').trim().toUpperCase();
      stat.append(valEl,lblEl);
      statsRow.append(stat);
    });
  }else{
    const fallbackVals=[
      c?((c.transfers??0)+'/'+(c.ft??1)):'0/1',
      c&&c.hits?String(-4*c.hits):'0',
      c?.bank||'£0.0m',
      c?.xp||'—'
    ];
    fallbackVals.forEach((v,idx)=>{
      const stat=document.createElement('div');
      stat.className='vxps-stat';
      const valEl=document.createElement('b');
      valEl.textContent=v;
      const lblEl=document.createElement('small');
      lblEl.textContent=labelNorm[idx];
      stat.append(valEl,lblEl);
      statsRow.append(stat);
    });
  }
  wrap.append(statsRow);

  // 4. Locked-ratio football pitch with complete internal markings & position rows
  const livePitch=node.matches?.('.mp-pitch')?node:planRoot?.querySelector('.mp-pitch');
  const pitch=document.createElement('div');
  pitch.className='vxps-pitch';
  const markings=document.createElement('div');
  markings.className='vxps-markings';
  markings.setAttribute('aria-hidden','true');
  markings.innerHTML='<div class="vxps-pen-top"></div><div class="vxps-goal-top"></div><div class="vxps-halfway"></div><div class="vxps-circle"></div><div class="vxps-spot"></div><div class="vxps-pen-bot"></div><div class="vxps-goal-bot"></div>';
  pitch.append(markings);

  const lines=document.createElement('div');
  lines.className='vxps-lines';
  const liveLines=[...(livePitch?.querySelectorAll('.mp-field .mp-line')||[])];
  liveLines.forEach(srcLine=>{
    const row=document.createElement('div');
    row.className='vxps-line';
    const slots=[...srcLine.children];
    slots.forEach(slot=>row.append(buildPlanShareCard(slot)));
    lines.append(row);
  });
  pitch.append(lines);
  wrap.append(pitch);

  // 5. Bench container directly below pitch (separate card, GKP / 1 / 2 / 3)
  const benchWrap=document.createElement('div');
  benchWrap.className='vxps-bench-wrap';
  const benchTitle=document.createElement('div');
  benchTitle.className='vxps-bench-title';
  benchTitle.textContent='BENCH';
  benchWrap.append(benchTitle);
  const benchRow=document.createElement('div');
  benchRow.className='vxps-bench-row';
  const liveBenchSlots=[...(livePitch?.querySelectorAll('.mp-bench .mp-benchrow > *, .mp-bench > .mp-pitchslot, .mp-bench > .mp-person')||[])];
  liveBenchSlots.slice(0,4).forEach((slot,idx)=>{
    const item=document.createElement('div');
    item.className='vxps-bench-slot';
    const lbl=document.createElement('div');
    lbl.className='vxps-bench-lbl';
    const liveLbl=slot.querySelector?.('.mp-slot')?.textContent?.trim();
    lbl.textContent=liveLbl||(idx===0?'GKP':String(idx));
    item.append(lbl,buildPlanShareCard(slot));
    benchRow.append(item);
  });
  benchWrap.append(benchRow);
  wrap.append(benchWrap);
  return wrap;
}
function makeStage(node,title,mode){
  const stage=document.createElement('div');stage.id='vxShareStage';stage.setAttribute('aria-hidden','true');
  const fix100Home=isFix100()&&mode==='homePitch';
  const fix100Plan=isFix100()&&mode==='planShare';
  const light=(fix100Home||fix100Plan)?true:(document.documentElement.dataset.theme==='light'||(!document.documentElement.dataset.theme&&window.matchMedia?.('(prefers-color-scheme: light)').matches));
  const homeStudioMode=mode==='homeStudio';
  const homeRankMode=mode==='homeRank';
  const homePitchMode=mode==='homePitch';
  const fullPage=!homeStudioMode&&!homeRankMode&&!homePitchMode&&!fix100Plan&&node.matches('.page');
  const pitchOnly=!homeStudioMode&&!homeRankMode&&(homePitchMode||fix100Plan||node.matches('#pitch .homeSquad,#manualplan .mp-pitch,#planner .tpPitch'));
  const rectW=Math.ceil(node.getBoundingClientRect().width||innerWidth||1200);
  const compact=!homeStudioMode&&!homeRankMode&&!homePitchMode&&!fix100Plan&&pitchOnly&&rectW<560;
  const pad=fix100Plan?40:fix100Home?20:homeStudioMode?8:homeRankMode?0:homePitchMode?14:compact?10:18;
  const studioBg=light?'#FAF9FA':'#0B1020';
  const stageBg=(fix100Home||fix100Plan)?'#F4F6FC':(homeStudioMode||homeRankMode)?studioBg:(light?'#EEF1FA':'#0B101D');
  const stageFg=light?'#0F1B3D':'#F8FAFC';
  const ruleCol=light?'rgba(15,27,61,0.14)':'rgba(255,255,255,0.12)';
  const brandCol=light?'#1E2FD6':'#38BDF8';
  const subCol=light?'#475579':'#CBD5E1';
  const footCols=light?['#B51445','#1E2FD6','#0369A1','#0F1B3D']:['#ff7b85','#a6adff','#61d9f1','#d8dee9'];
  if(!(fix100Home||fix100Plan))copyRootTokens(stage);
  if(homeStudioMode){
    stage.className='vxHomeStudioOnly';
    stage.style.cssText='position:absolute;left:-100000px;top:0;width:994px;box-sizing:border-box;background:'+stageBg+';color:'+stageFg+';padding:8px;overflow:visible;pointer-events:none';
    stage.append(cloneHomeStudio(node,light));
    document.body.append(stage);
    return {stage,light,pitchOnly:false,fullPage:false,pad:8,stageBg,homePitchMode:false,fixedW:994,fixedH:0,forceLight:false,planExact:false,homeExact:false,homeStudioExact:true,homeRankExact:false};
  }
  if(homeRankMode){
    const clonedCard=cloneHomeRankCard(node,light);
    if(!clonedCard)throw Error('Live Gameweek Rank Tracker is only available on the current Gameweek.');
    stage.className='vxHomeRankOnly';
    stage.style.cssText='position:absolute;left:-100000px;top:0;width:401px;box-sizing:border-box;background:'+stageBg+';color:'+stageFg+';padding:0;overflow:visible;pointer-events:none;border-radius:14px';
    stage.append(clonedCard);
    document.body.append(stage);
    return {stage,light,pitchOnly:false,fullPage:false,pad:0,stageBg,homePitchMode:false,fixedW:401,fixedH:0,forceLight:false,planExact:false,homeExact:false,homeStudioExact:false,homeRankExact:true};
  }
  if(fix100Home){
    stage.className='vxFix100Home';
    stage.setAttribute('data-theme','light');
    stage.style.cssText='position:absolute;left:-100000px;top:0;width:1200px;height:1600px;box-sizing:border-box;background:#F4F6FC;color:#0F1B3D;padding:28px;overflow:visible;pointer-events:none;border-radius:20px';
    stage.append(cloneFix100Home(node));
    document.body.append(stage);
    return {stage,light:true,pitchOnly:false,fullPage:false,pad:28,stageBg:'#F4F6FC',homePitchMode:true,fixedW:1200,fixedH:1600,forceLight:true,planExact:false,homeExact:true};
  }
  if(fix100Plan){
    stage.className='vxFix100Plan';
    stage.setAttribute('data-theme','light');
    stage.style.cssText='position:absolute;left:-100000px;top:0;width:1080px;box-sizing:border-box;background:#F4F6FC;color:#0F1B3D;padding:36px 40px 40px;overflow:visible;pointer-events:none;border-radius:20px';
    stage.append(cloneFix100Plan(node));
    document.body.append(stage);
    return {stage,light:true,pitchOnly:false,fullPage:false,pad:40,stageBg:'#F4F6FC',homePitchMode:false,fixedW:1080,forceLight:true,planExact:true};
  }
  if(homePitchMode){
    stage.className='vxHomePitchOnly';
    const ctx=getHomeShareCtx(node);
    const gwNum=ctx?.gw||activeGwNum()||'';
    const initW=Math.max(520,Math.min(820,rectW+pad*2));
    stage.style.cssText+=';position:absolute;left:-100000px;top:0;width:'+initW+'px;box-sizing:border-box;background:'+stageBg+';color:'+stageFg+';padding:'+pad+'px;overflow:visible;pointer-events:none;border-radius:14px';
    const header=document.createElement('div');
    header.className='vxHomePitchBar';
    const logo=document.createElement('img');
    logo.src='/logo.png';
    logo.alt='FPL VORTEX';
    if(light)logo.style.cssText='background:#0F1B3D;border-radius:8px;padding:3px 8px;';
    header.append(logo);
    if(gwNum){
      const gwEl=document.createElement('span');
      gwEl.className='vxHomePitchGw';
      gwEl.style.color=brandCol;
      gwEl.textContent='GW '+gwNum;
      header.append(gwEl);
    }
    const content=cloneHomePitchOnly(node,light);
    stage.append(header,content);
    document.body.append(stage);
    return {stage,light,pitchOnly:true,fullPage:false,pad,stageBg,homePitchMode:true,fixedW:0,forceLight:false};
  }
  const initW=pitchOnly?Math.max(360,Math.min(860,rectW+pad*2)):Math.max(1080,Math.min(1600,rectW+pad*2));
  stage.style.cssText+=';position:absolute;left:-100000px;top:0;width:'+initW+'px;box-sizing:border-box;background:'+stageBg+';color:'+stageFg+';padding:'+pad+'px;overflow:visible;pointer-events:none;border-radius:12px';
  const header=document.createElement('div');header.style.cssText='display:flex;align-items:center;gap:'+(compact?8:12)+'px;margin-bottom:'+(compact?8:12)+'px;padding-bottom:'+(compact?7:10)+'px;border-bottom:1px solid '+ruleCol;
  const logo=document.createElement('img');logo.src='/logo.png';logo.alt='FPL VORTEX';logo.style.cssText='width:auto;max-width:'+(compact?132:180)+'px;height:'+(compact?40:54)+'px;object-fit:contain;filter:none'+(light?';background:#0F1B3D;border-radius:8px;padding:3px 8px':'');header.append(logo);
  const label=document.createElement('div');const brand=document.createElement('strong');brand.textContent='FPL VORTEX';brand.style.cssText='display:block;color:'+brandCol+';font-size:'+(compact?16:21)+'px;font-weight:900';const sub=document.createElement('div');sub.textContent=title;sub.style.cssText='color:'+subCol+';font-size:'+(compact?11.5:14)+'px;font-weight:700';label.append(brand,sub);header.append(label);
  const content=lightClone(node,light);
  const foot=document.createElement('div');foot.style.cssText='margin-top:'+(compact?8:12)+'px;border-top:1px solid '+ruleCol+';padding-top:'+(compact?7:10)+'px;display:grid;grid-template-columns:repeat('+(initW<560?2:4)+',minmax(0,1fr));gap:'+(initW<560?'5px 8px':'8px')+';font-size:'+(initW<560?11:12)+'px;font-weight:700;color:'+subCol+';text-align:center;overflow-wrap:anywhere';
  handles.forEach((h,i)=>{let el=document.createElement('span');el.textContent=h;el.style.color=footCols[i];foot.append(el)});
  stage.append(header,content,foot);document.body.append(stage);
  return {stage,light,pitchOnly,fullPage,pad,stageBg,homePitchMode:false,fixedW:0,forceLight:false};
}
function measureStageLayout(stage,pad,pitchOnly,rectW){
  stageToggleIds(stage,true);
  try{
    const hasWideTable=Boolean(stage.querySelector('.vx-ins-table,.rolling-grid,.date-grid,.vx-fc-table,.vx-mp-table,.tpTable,.rv-table,.ml-table,#teamMatrix table'));
    let targetW=pitchOnly
      ?Math.max(360,Math.min(860,rectW+pad*2))
      :Math.max(rectW+pad*2,hasWideTable?1180:980);
    targetW=Math.min(1850,targetW);
    stage.style.width=targetW+'px';
    void stage.offsetHeight;
    let extra=0;
    stage.querySelectorAll('table,[data-vx-export-expand]').forEach(el=>{
      const sw=Math.ceil(el.scrollWidth||0);
      const cw=Math.ceil(el.clientWidth||0);
      if(sw>cw+2)extra=Math.max(extra,sw-cw);
    });
    if(extra>0){
      targetW=Math.min(2000,targetW+extra+12);
      stage.style.width=targetW+'px';
      void stage.offsetHeight;
    }
    const width=Math.ceil(Math.max(targetW,stage.scrollWidth,stage.getBoundingClientRect().width));
    const height=Math.ceil(Math.max(stage.scrollHeight,stage.getBoundingClientRect().height));
    return {width,height,hasWideTable};
  }finally{
    stageToggleIds(stage,false);
  }
}
function enqueuePNG(node,title,mode){
  const work=renderQueue.then(()=>createPNG(node,title,mode));renderQueue=work.catch(()=>{});return work;
}
async function createPNG(node,title,mode){
  const rectW=Math.ceil(node.getBoundingClientRect().width||innerWidth||1200);
  const {stage,light,pitchOnly,pad,stageBg,homePitchMode,fixedW,fixedH,forceLight,planExact,homeExact,homeStudioExact,homeRankExact}=makeStage(node,title,mode);
  try{
    const render=await loadRenderer();
    const images=[...stage.querySelectorAll('img')],cache=new Map();
    const results=new Array(images.length);let next=0;await Promise.all(Array.from({length:Math.min(8,images.length)},async()=>{while(next<images.length){let i=next++;results[i]=await embedImage(images[i],cache)}}));
    const logoIdx=images.findIndex(img=>String(img.dataset.vxSrc||img.getAttribute('src')||'').includes('/logo.png'));
    if(logoIdx>=0&&!results[logoIdx])throw Error('VORTEX logo could not load; retry export.');
    if(document.fonts?.ready){try{await document.fonts.ready;}catch(_){}}
    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
    let width,height,hasWideTable=false;
    if(fixedW>0){
      stageToggleIds(stage,true);
      try{
        stage.style.width=fixedW+'px';
        if(fixedH>0)stage.style.height=fixedH+'px';
        void stage.offsetHeight;
        stage.querySelectorAll('svg').forEach(svg=>{
          if(svg.getAttribute('width')&&svg.getAttribute('height'))return;
          const r=svg.getBoundingClientRect();
          if(r.width>0&&r.height>0){
            svg.setAttribute('width',String(Math.ceil(r.width)));
            svg.setAttribute('height',String(Math.ceil(r.height)));
          }
        });
        width=fixedW;
        height=fixedH>0?fixedH:Math.ceil(Math.max(stage.scrollHeight,stage.getBoundingClientRect().height));
      }finally{stageToggleIds(stage,false);}
    }else{
      ({width,height,hasWideTable}=measureStageLayout(stage,pad,pitchOnly,rectW));
    }
    const maxDim=Math.max(1,width,height);
    const scale=(planExact||homeStudioExact||homeRankExact)?2:homeExact?1.5:Math.max(0.55,Math.min(forceLight?2:1.6,Math.sqrt(7500000/(Math.max(1,width)*Math.max(1,height))),3800/maxDim));
    const options={
      scale,
      backgroundColor:stageBg,
      width,
      height,
      x:0,
      y:0,
      scrollX:0,
      scrollY:0,
      logging:false,
      useCORS:true,
      allowTaint:false,
      removeContainer:true,
      windowWidth:planExact?1080:homeExact?1200:(homeStudioExact||homeRankExact)?1440:Math.max(innerWidth,width,hasWideTable?1240:0),
      windowHeight:(homeStudioExact||homeRankExact)?Math.max(920,height):Math.max(innerHeight,height),
      onclone:(doc)=>{
        if(forceLight)doc.documentElement.setAttribute('data-theme','light');
        doc.documentElement.style.filter='none';
        doc.body.style.cssText+=';padding:0!important;margin:0!important;background:'+stageBg+'!important;';
        doc.querySelectorAll('body > :not(#vxShareStage)').forEach(el=>{
          el.querySelectorAll('[id]').forEach(x=>x.removeAttribute('id'));
          if(el.id)el.removeAttribute('id');
          el.style.setProperty('display','none','important');
        });
        const n=doc.getElementById('vxShareStage');
        if(n){
          stageToggleIds(n,true);
          n.style.position='absolute';
          n.style.left='0';
          n.style.top='0';
          n.style.margin='0';
          n.style.width=width+'px';
          n.style.filter='none';
        }
      }
    };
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
  const socSvg={
    x:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18.9 2H22l-6.8 7.8L23.2 22h-6.3l-4.9-7.4L5.5 22H2.4l8-9.2L.8 2h6.5l4.5 6.8L18.9 2zm-1.1 18h1.7L6.4 4H4.6l13.2 16z"/></svg>',
    messenger:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2C6.48 2 2 6.14 2 11.25c0 2.9 1.45 5.49 3.72 7.18V22l3.4-1.87c.91.25 1.88.39 2.88.39 5.52 0 10-4.14 10-9.27C22 6.14 17.52 2 12 2zm1 12.46-2.55-2.72-4.97 2.72 5.47-5.8 2.61 2.72 4.91-2.72-5.47 5.8z"/></svg>',
    whatsapp:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a10 10 0 0 0-8.66 15l-1.3 4.74 4.86-1.27A10 10 0 1 0 12 2zm5.7 14.12c-.24.67-1.4 1.28-1.93 1.36-.49.07-1.12.1-1.81-.12-.42-.13-.96-.31-1.65-.61-2.9-1.26-4.79-4.18-4.94-4.37-.14-.2-1.18-1.57-1.18-3 0-1.43.75-2.13 1.01-2.42.26-.29.58-.36.77-.36h.56c.18 0 .42-.07.66.5.24.59.82 2.02.9 2.17.07.14.12.31.02.5-.1.2-.14.31-.29.48-.14.17-.3.38-.43.51-.14.14-.29.3-.12.59.17.29.75 1.24 1.61 2.01 1.11.99 2.04 1.3 2.33 1.44.29.14.46.12.63-.07.17-.2.72-.84.91-1.13.19-.29.39-.24.65-.14.26.1 1.68.79 1.97.94.29.14.48.22.55.34.07.12.07.7-.17 1.37z"/></svg>',
    telegram:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21.94 4.66a1.1 1.1 0 0 0-1.16-.17L2.88 11.75a1 1 0 0 0 .06 1.88l4.46 1.49 1.72 5.38a.9.9 0 0 0 1.48.38l2.58-2.48 4.46 3.29a1.1 1.1 0 0 0 1.72-.67l2.9-14.95a1.1 1.1 0 0 0-.32-1.41zM9.2 14.5l7.9-5.05-6.24 6.13-.35 2.95-1.31-4.03z"/></svg>',
    reddit:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M22 12a2.2 2.2 0 0 0-3.7-1.6 10.6 10.6 0 0 0-5.4-1.7l1.1-4.7 3.3.7a1.6 1.6 0 1 0 .2-1.1l-4-.9a.6.6 0 0 0-.7.5l-1.3 5.5a10.7 10.7 0 0 0-5.5 1.7A2.2 2.2 0 1 0 3.7 13.7a3.6 3.6 0 0 0 0 .9c0 3.4 3.7 6.2 8.3 6.2s8.3-2.8 8.3-6.2a3.6 3.6 0 0 0 0-.9A2.2 2.2 0 0 0 22 12zM8.5 14a1.4 1.4 0 1 1 1.4-1.4A1.4 1.4 0 0 1 8.5 14zm6.4 3.2a4.7 4.7 0 0 1-5.8 0 .6.6 0 0 1 .8-.9 3.6 3.6 0 0 0 4.2 0 .6.6 0 0 1 .8.9zm-.4-3.2a1.4 1.4 0 1 1 1.4-1.4 1.4 1.4 0 0 1-1.4 1.4z"/></svg>',
    facebook:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M13.5 22v-8h2.7l.4-3h-3.1V9.1c0-.9.3-1.5 1.6-1.5h1.6V4.9c-.3 0-1.3-.1-2.4-.1-2.4 0-4 1.4-4 4.1V11H7.6v3h2.7v8h3.2z"/></svg>',
    linkedin:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14m-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.28 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.75M6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77z"/></svg>'
  };
  dialog=document.createElement('dialog');dialog.id='vxShareDialog';dialog.setAttribute('aria-labelledby','vxShareTitle');
  dialog.innerHTML='<button class="vxShareClose" type="button" aria-label="Close">×</button><h3 id="vxShareTitle">Share Full Page</h3><div class="vxShareScopeRow"><span role="status" id="vxShareStatus" style="margin:0;font-size:12.5px;color:#a7bacb"></span><div class="vxShareScopeSeg" id="vxShareScopeSeg" hidden><button type="button" data-scope="page" class="is-on">Full Page</button><button type="button" data-scope="section">Section</button></div></div><img id="vxSharePreview" alt="Full page PNG preview" hidden><div class="vxShareCapHead"><label for="vxShareCaption">Post caption (max 280 chars · 3 hashtags)</label><span id="vxShareMeta" class="vxShareMeta"></span><span class="vxShareCapTools"><button type="button" class="vxShareNextQ" data-action="copytext">Copy text</button><button type="button" class="vxShareNextQ" data-action="nextq" hidden>↻ New idea</button></span></div><textarea id="vxShareCaption" rows="4" maxlength="280"></textarea><div class="vxShareActions"><button type="button" class="vxShareNative" data-action="native">↗ Post Now (Image + Text)</button><button type="button" class="vxShareDownload" data-action="download">↓ Download PNG</button></div><div class="vxShareSocial"><a class="vxShareSocLink is-x" data-social="x" target="_blank" rel="noopener noreferrer" href="#">'+socSvg.x+'<span>X</span></a><a class="vxShareSocLink is-ms" data-social="messenger" target="_blank" rel="noopener noreferrer" href="#">'+socSvg.messenger+'<span>Messenger</span></a><a class="vxShareSocLink is-wa" data-social="whatsapp" target="_blank" rel="noopener noreferrer" href="#">'+socSvg.whatsapp+'<span>WhatsApp</span></a><a class="vxShareSocLink is-tg" data-social="telegram" target="_blank" rel="noopener noreferrer" href="#">'+socSvg.telegram+'<span>Telegram</span></a><a class="vxShareSocLink is-rd" data-social="reddit" target="_blank" rel="noopener noreferrer" href="#">'+socSvg.reddit+'<span>Reddit</span></a><a class="vxShareSocLink is-fb" data-social="facebook" target="_blank" rel="noopener noreferrer" href="#">'+socSvg.facebook+'<span>Facebook</span></a><a class="vxShareSocLink is-li" data-social="linkedin" target="_blank" rel="noopener noreferrer" href="#">'+socSvg.linkedin+'<span>LinkedIn</span></a></div><div class="vxShareSubBtns"><button type="button" data-action="copy">Copy caption &amp; image</button><button type="button" data-action="compatible">Share JPEG</button><button type="button" data-action="retry">Regenerate PNG</button><button type="button" data-action="close">Done</button></div><p>Tap Post Now or pick any social logo to copy/attach both your PNG image and text and open the composer.</p>';
  dialog.querySelector('.vxShareClose').onclick=()=>dialog.close();
  const capEl=dialog.querySelector('#vxShareCaption');
  capEl.addEventListener('input',e=>{caption=e.target.value;syncMetaAndLinks();});
  capEl.addEventListener('blur',()=>{
    if(isStrict277()){caption=capEl.value.slice(0,280);capEl.value=caption;syncMetaAndLinks();return;}
    caption=enforceSocialCaption(capEl.value);capEl.value=caption;syncMetaAndLinks();
  });
  dialog.addEventListener('close',()=>{if(!dialog.open){token++;release();}});
  dialog.querySelectorAll('[data-action]').forEach(b=>b.addEventListener('click',()=>shareAction(b.dataset.action)));
  dialog.querySelectorAll('[data-scope]').forEach(b=>b.addEventListener('click',()=>{
    const sc=b.dataset.scope;
    if(!sc||sc===shareScope)return;
    shareScope=sc;
    renderCurrentScope();
  }));
  dialog.querySelectorAll('[data-social]').forEach(a=>a.addEventListener('click',async e=>{
    e.preventDefault();
    if(a.getAttribute('aria-disabled')==='true')return;
    const rawCap=dialog.querySelector('#vxShareCaption').value||caption;
    caption=isStrict277()?rawCap.slice(0,280):enforceSocialCaption(rawCap);
    dialog.querySelector('#vxShareCaption').value=caption;
    syncMetaAndLinks();
    const target=preferredFile(file,compatibleFile);
    if(mobileShare&&nativeSupported(target)){
      const ok=await nativeShareNow(target,caption);
      if(ok)return;
    }
    const imgCopied=await copyImageAndText(caption);
    if(!imgCopied)download();
    const labels={x:'X',messenger:'Messenger',whatsapp:'WhatsApp',telegram:'Telegram',reddit:'Reddit',facebook:'Facebook',linkedin:'LinkedIn'};
    const nm=labels[a.dataset.social]||'your social app';
    dialog.querySelector('#vxShareStatus').textContent=imgCopied?('Image + '+caption.length+'-char caption copied — paste into '+nm+'!'):('PNG downloaded & caption copied — attach in '+nm+'!');
    const href=a.getAttribute('href');
    if(href&&href!=='#'){
      const launch=document.createElement('a');
      launch.href=href;launch.target='_blank';launch.rel='noopener noreferrer';
      document.body.append(launch);launch.click();launch.remove();
    }
  }));
  document.body.append(dialog);return dialog;
}
function syncMetaAndLinks(){
  if(!dialog?.isConnected)return;
  const meta=dialog.querySelector('#vxShareMeta');
  const isStrict=isStrict277();
  const norm=isStrict?String(caption||'').slice(0,280):enforceSocialCaption(caption);
  const tagCount=(caption.match(/#[\p{L}\p{N}_]+/gu)||[]).length;
  if(meta){
    if(isStrict){
      const inRange=caption.length>=277&&caption.length<=280;
      meta.textContent=caption.length+' / 280'+(inRange?' ✓':' (target 277–280)')+' · '+tagCount+' hashtag'+(tagCount===1?'':'s');
      meta.classList.toggle('is-ok',inRange);
      meta.classList.toggle('is-over',!inRange||tagCount!==3);
    }else{
      meta.textContent=caption.length+' / 280 · '+tagCount+' hashtag'+(tagCount===1?'':'s');
      meta.classList.remove('is-ok');
      meta.classList.toggle('is-over',caption.length>280||tagCount!==3);
    }
  }
  const encoded=encodeURIComponent(norm);
  const titleLine=encodeURIComponent((norm.split('\n')[0]||'FPL VORTEX').slice(0,120));
  const shareUrl=encodeURIComponent(location.href);
  const mobile=/Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
  const links={
    x:'https://x.com/intent/post?text='+encoded,
    messenger:mobile?('fb-messenger://share/?link='+shareUrl):'https://www.messenger.com/',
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
  try{
    if(pngBlob&&typeof ClipboardItem!=='undefined'&&navigator.clipboard?.write){
      await navigator.clipboard.write([new ClipboardItem({'image/png':pngBlob})]);
      return true;
    }
  }catch(_){}
  return false;
}
async function nativeShareNow(current=preferredFile(file,compatibleFile),text=caption){
  if(sharing||!nativeSupported(current))return false;
  const currentToken=token;sharing=true;
  try{
    await navigator.share({files:[current],title:'FPL VORTEX',text:isStrict277()?String(text||'').slice(0,280):enforceSocialCaption(text)});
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
      const nextCap=captionOptions[captionIdx];
      caption=isStrict277()?nextCap:enforceSocialCaption(nextCap);
      dialog.querySelector('#vxShareCaption').value=caption;
      syncMetaAndLinks();
      dialog.querySelector('#vxShareStatus').textContent='Post caption '+(captionIdx+1)+' of '+captionOptions.length+' ('+caption.length+' chars) loaded.';
    }
    return;
  }
  const field=dialog.querySelector('#vxShareCaption');
  const rawVal=field.value||caption;
  caption=isStrict277()?rawVal.slice(0,280):enforceSocialCaption(rawVal);
  field.value=caption;
  syncMetaAndLinks();
  if(action==='copytext'){
    const txtOk=await copyCaptionQuiet(caption);
    dialog.querySelector('#vxShareStatus').textContent=txtOk?'Caption text copied to clipboard!':'Select and copy the caption text above.';
    return;
  }
  if(action==='copy'){
    const imgOk=await copyImageAndText(caption);
    dialog.querySelector('#vxShareStatus').textContent=imgOk?'PNG image + caption copied to clipboard!':'Caption copied (attach PNG via Download).';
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
  const isHs=shareScope==='homeStudio';
  const isHr=shareScope==='homeRank';
  const isHp=shareScope==='homePitch';
  const isPs=isFix100()&&shareScope==='planShare';
  const isStrict=isHs||isHr||isHp||isPs;
  const title=isHs?'MY TEAM & STARTING XI':isHr?'LIVE GAMEWEEK RANK TRACKER':isHp?(isFix100()?'SQUAD & MATCHDAY':'MY PITCH'):isPs?('PLAN · GW'+(getPlanShareCtx()?.gw||activeGwNum()||'')):titleOf(node);
  dialog.dataset.vxHomePitch=isStrict?'1':'0';
  dialog.classList.toggle('vxFix100Dialog',isFix100()&&(isHp||isPs));
  const seg=dialog.querySelector('#vxShareScopeSeg');
  if(seg){
    const canToggle=!isStrict&&Boolean(retrySectionNode&&retryPageNode&&retrySectionNode!==retryPageNode);
    seg.hidden=!canToggle;
    seg.querySelectorAll('[data-scope]').forEach(b=>b.classList.toggle('is-on',b.dataset.scope===shareScope));
  }
  captionOptions=isHr?homeRankCaptionsOf(node):(isHs||isHp)?homePitchCaptionsOf(node):isPs?planShareCaptionsOf():eliteCaptionsOf(node,title);captionIdx=0;
  release();
  const id=++token;
  caption=isStrict?(captionOptions[0]||''):enforceSocialCaption(captionOptions[0]||'');
  dialog.querySelector('#vxShareCaption').value=caption;
  syncMetaAndLinks();
  const nextBtn=dialog.querySelector('[data-action=nextq]');if(nextBtn)nextBtn.hidden=captionOptions.length<2;
  const capLabel=dialog.querySelector('label[for="vxShareCaption"]');
  if(capLabel)capLabel.textContent=isStrict?'Post caption (277–280 chars · 3 hashtags)':'Post caption (max 280 chars · 3 hashtags)';
  dialog.querySelector('#vxShareTitle').textContent=isHs?'Share My Team & Pitch':isHr?'Share Live Rank Tracker':isHp?(isFix100()?'Share Squad & Matchday':'Share My Pitch'):isPs?('Share '+title):(shareScope==='page'?'Share Full Page · '+title:title);
  const status=dialog.querySelector('#vxShareStatus'),preview=dialog.querySelector('#vxSharePreview');
  status.textContent=isStrict?'Capturing PNG…':'Capturing full-page PNG…';preview.hidden=true;preview.removeAttribute('src');
  dialog.querySelectorAll('[data-action]').forEach(b=>{if(b.dataset.action!=='nextq'&&b.dataset.action!=='copy'&&b.dataset.action!=='copytext'&&b.dataset.action!=='close')b.disabled=true});
  dialog.querySelectorAll('[data-social]').forEach(a=>a.setAttribute('aria-disabled','true'));
  try{
    const gwNum=isPs?(getPlanShareCtx()?.gw||activeGwNum()||''):0;
    const captureMode=isHs?'homeStudio':isHr?'homeRank':isHp?'homePitch':isPs?'planShare':'page';
    const result=await enqueuePNG(node,title,captureMode);
    if(id!==token||!dialog.open)return;
    const {blob,missing,width,height}=result;
    pngBlob=blob;
    file=fileFor(blob,title,gwNum);compatibleFile=compatibleFor(result,title,gwNum);url=URL.createObjectURL(blob);preview.src=url;preview.hidden=false;
    const target=preferredFile(file,compatibleFile),supported=!!target;
    status.textContent=(isStrict?'Share PNG ready':'Full-page PNG ready')+' ('+width+' × '+height+' px). '+(missing?missing+' image asset(s) unavailable. ':'')+'Pick any social logo below to attach image & text, or download PNG.';
    dialog.querySelectorAll('[data-action]').forEach(b=>b.disabled=b.dataset.action==='native'?!supported&&!pngBlob:b.dataset.action==='compatible'?!nativeSupported(compatibleFile):false);
    dialog.querySelectorAll('[data-social]').forEach(a=>a.removeAttribute('aria-disabled'));
  }catch(e){
    if(id===token&&dialog.open){
      status.textContent='Capture failed: '+(e.message||e.name||'Unknown error');
      dialog.querySelector('[data-action=retry]').disabled=false;
      dialog.querySelector('[data-action=copy]').disabled=false;
      dialog.querySelector('[data-action=copytext]').disabled=false;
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
