"""Home-only premium responsive pitch; presentation, not forecast math."""
RENDER_PAIRS = [
  [
    "let head=`${topSummary()}${idBar}${homePlanBanner()}${chipBar()}`;",
    "let head=`<div class=\"vxHomeTop\"><div class=\"vxHomeHeadline\"><div><small>FPL VORTEX · MY SQUAD</small><h2>Gameweek ${esc(state.gw)}</h2></div></div>${topSummary()}<button class=\"btn vxHomeFuture\" onclick=\"showTab('manualplan')\">Plan weeks ›</button></div>${homePlanBanner()}`;"
  ],
  [
    "<h2>MY PITCH</h2><div class=\"tools\">",
    "<h2>STARTING XI</h2>${state.squad.length?`<div class=\"vxHomeModes\" role=\"group\" aria-label=\"Squad display\"><button type=\"button\" data-home-mode=\"pitch\" aria-pressed=\"${vxHomeMode==='pitch'}\" onclick=\"vxHomeSetMode('pitch')\">Pitch</button><button type=\"button\" data-home-mode=\"list\" aria-pressed=\"${vxHomeMode==='list'}\" onclick=\"vxHomeSetMode('list')\">List</button></div>`:''}<div class=\"tools\">"
  ],
  [
    "${head}<div class=\"homeHero\"><section class=\"homeSquad\">${pitchHead}<div class=\"emptyPitch\">",
    "${head}${idBar}<div class=\"homeHero\"><section class=\"homeSquad\">${pitchHead}<div class=\"emptyPitch\">"
  ],
  [
    "${head}<div class=\"homeHero\"><section class=\"homeSquad\">${pitchHead}${pitch}<div class=\"benchBox\"><div class=\"benchRow\">${bench}</div></div>",
    "${head}<div class=\"homeHero\"><section class=\"homeSquad\" data-home-view=\"${vxHomeMode}\">${pitchHead}${pitch}<div class=\"benchBox\"><h3 class=\"vxHomeBench\">Substitutes</h3><div class=\"benchRow\">${bench}</div></div>"
  ],
  [
    "${homeExtras()}`;setTimeout(()=>{vxFitMatrix();homeAfter()},0);return",
    "${chipBar()}${homeExtras()}`;setTimeout(()=>{vxFitMatrix();homeAfter()},0);return"
  ],
  [
    "${homeExtras()}`;saveSnapshot();",
    "<div class=\"vxHomeAccount\">${idBar}${chipBar()}</div>${homeExtras()}`;saveSnapshot();"
  ]
]
CARD_PAIRS = [
  [
    "let fix=state.liveStarted&&li?`${li.mins}m · BPS ${li.bps}`:`${playerFixture(p)} · ${p.xmins}m`;",
    "let fix=state.liveStarted&&li?esc(`${li.mins}m · BPS ${li.bps}`):sharedFixtureChip(p,p.weeks?.[0]?.gw,'vxHomeFixture');"
  ],
  [
    "${badgeTag(p)}${imgTag(p,'photo')}<div class=\"nm\">${vxName(p,true)}</div><div class=\"fix\">${esc(fix)}</div><div class=\"stat ${li&&state.liveStarted?'liveStat':''}\">${esc(stat)}</div>",
    "<div class=\"vxHomePortrait\">${badgeTag(p)}${imgTag(p,'photo')}<span class=\"stat ${li&&state.liveStarted?'liveStat':''}\" title=\"${esc(stat)}\">${esc(li&&state.liveStarted?String(li.pts+(li.pbonus||0)):(+p.next_xpts||0).toFixed(1))}</span></div><div class=\"nm\">${vxName(p)}</div><div class=\"fix\" title=\"${esc(state.liveStarted&&li?'Live match':'Projected minutes: '+p.xmins)}\">${fix}</div>"
  ]
]
JS = r"""
let vxHomeMode='pitch';
function vxHomeFt(){
 const f=state.homeFt, mid=String(state.managerId||'');
 if(f&&f.manager===mid&&f.gw===Number(state.gw)&&Number.isInteger(f.value)&&f.value>=0&&f.value<=5)
  return {value:f.value,tip:'Estimated opening free transfers for GW'+(f.gw+1)+' from published FPL history; private transfers not visible'};
 if(mid)return {value:'—',tip:'Free transfers unavailable until public history is synchronized'};
 const raw=localStorage.getItem(PLANNER_FT_KEY),n=raw===null?null:Number(raw);
 return Number.isInteger(n)&&n>=0&&n<=5?{value:n,tip:'Saved planner allowance; not an authenticated FPL balance'}:{value:'—',tip:'Set free transfers in the planner'};
}
function vxHomeFtCard(){
 const f=vxHomeFt();
 return '<div class="miniK" title="'+esc(f.tip)+'"><b>'+esc(f.value)+'</b><span>FT</span></div>';
}
function vxHomeSetMode(mode){
 if(!['pitch','list'].includes(mode))return;
 const squad=document.querySelector('#pitch .homeSquad[data-home-view]');
 if(!squad)return;
 vxHomeMode=mode;squad.dataset.homeView=mode;
 squad.querySelectorAll('[data-home-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.homeMode===mode)));
 requestAnimationFrame(()=>{vxFitNames();vxFitMatrix()})
}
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
#pitch .homeSquad .pitchHead{display:flex;flex-wrap:wrap;gap:4px;align-items:center;justify-content:space-between}
#pitch .homeSquad .pitchHead h2{font-size:14px!important;line-height:1.2!important;margin:0}
#pitch .homeSquad .pitchHead .tools{flex:1 0 100%;display:flex;flex-wrap:wrap;gap:4px}
#pitch .homeSquad .pitchHead .tools .iconBtn{font-size:10px!important;min-height:32px;padding:4px 7px!important}
#pitch .vxHomeModes{display:flex;gap:2px;border:1px solid var(--line);background:var(--panel2);border-radius:8px;padding:2px}
#pitch .vxHomeModes button{border:0;background:transparent;color:var(--text);font:inherit;font-size:11px;font-weight:750;min-height:30px;min-width:44px;padding:3px 6px;border-radius:6px;cursor:pointer}
#pitch .vxHomeModes button[aria-pressed=true]{background:#087d60;color:#fff}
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
#pitch .vxHomeAccount{margin:5px 0}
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
@media(max-width:650px){
 body:has(#pitch.active) .shell{padding-inline:5px!important}
 body:has(#pitch.active) .top{display:flex!important;flex-wrap:nowrap!important;align-items:center!important;gap:5px!important;padding:3px 5px!important;min-height:48px!important;height:auto!important}
 body:has(#pitch.active) .top .brand{min-width:0;flex:1;gap:4px}
 body:has(#pitch.active) .top .brandLogo{width:58px!important;max-height:40px;object-fit:contain}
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
@media(max-width:350px){body:has(#pitch.active) .top .brandLogo{width:42px!important}body:has(#pitch.active) .top .wordmark{font-size:10px!important}#pitch .homeSquad .pCard .nm{font-size:9px!important}}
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
    page = page.replace(sync_anchor, "state.history=d.history||state.history;state.homeFt=d.public_picks_available?{manager:String(mid),gw:Number(d.gw),value:d.home_next_ft}:null;state.homeHit=", 1)
    page = _patch(page, "function renderPitchInner(){", RENDER_PAIRS, JS)
    page = _patch(page, "function pcard(p,benchIndex=-1){", CARD_PAIRS)
    if page.count("</style></head>") != 1:
        raise RuntimeError("Home premium style anchor changed")
    return page.replace("</style></head>", CSS + "\n</style></head>", 1)
