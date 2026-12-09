"""Home-only Vortex pitch and list presentation. Existing model and actions stay intact."""
PAIRS = [
  [
    "let head=`${topSummary()}${idBar}${homePlanBanner()}${chipBar()}`;",
    "let head=`<div class=\"vxHomeOverview\"><div class=\"vxHomeTitle\"><div><span class=\"vxHomeEyebrow\">SQUAD OVERVIEW</span><h2>Gameweek ${esc(state.gw)}</h2></div><button type=\"button\" class=\"iconBtn vxHomePlanLink\" onclick=\"showTab('manualplan')\">Plan future weeks <span aria-hidden=\"true\">›</span></button></div>${topSummary()}</div>${homePlanBanner()}`;"
  ],
  [
    "<h2>MY PITCH</h2><div class=\"tools\">",
    "<h2>MY SQUAD</h2>${state.squad.length?`<div class=\"vxHomeViewSwitch\" role=\"group\" aria-label=\"Squad display\"><button type=\"button\" data-vx-view=\"pitch\" aria-pressed=\"${vxHomeStudioView==='pitch'}\" onclick=\"vxHomeStudioSet('pitch')\">Pitch</button><button type=\"button\" data-vx-view=\"list\" aria-pressed=\"${vxHomeStudioView==='list'}\" onclick=\"vxHomeStudioSet('list')\">List</button></div>`:''}</div><div class=\"tools vxHomeSquadTools\">"
  ],
  [
    "</div></div>`;if(!state.squad.length)",
    "</div>`;if(!state.squad.length)"
  ],
  [
    "${head}<div class=\"homeHero\"><section class=\"homeSquad\">${pitchHead}<div class=\"emptyPitch\">",
    "${head}${idBar}<div class=\"homeHero\"><section class=\"homeSquad\">${pitchHead}<div class=\"emptyPitch\">"
  ],
  [
    "${head}<div class=\"homeHero\"><section class=\"homeSquad\">${pitchHead}${pitch}<div class=\"benchBox\"><div class=\"benchRow\">${bench}</div></div>",
    "${head}<div class=\"homeHero\"><section class=\"homeSquad\" data-vx-home-view=\"${vxHomeStudioView}\">${pitchHead}${pitch}<div class=\"benchBox\"><h3 class=\"vxHomeBenchTitle\">Substitutes</h3><div class=\"benchRow\">${bench}</div></div>"
  ],
  [
    "${homeExtras()}`;setTimeout(()=>{vxFitMatrix();homeAfter()},0);return",
    "${chipBar()}${homeExtras()}`;setTimeout(()=>{vxFitMatrix();homeAfter()},0);return"
  ],
  [
    "${homeExtras()}`;saveSnapshot();",
    "${idBar}${chipBar()}${homeExtras()}`;saveSnapshot();"
  ]
]
JS = r"""let vxHomeStudioView='pitch';
function vxHomeStudioSet(view){
 if(view!=='pitch'&&view!=='list')return;
 const squad=document.querySelector('#pitch .homeSquad[data-vx-home-view]');
 if(!squad)return;
 vxHomeStudioView=view;
 squad.dataset.vxHomeView=view;
 squad.querySelectorAll('[data-vx-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.vxView===view)));
 requestAnimationFrame(()=>{vxFitMatrix();if(typeof vxFitNames==='function')vxFitNames()});
}
"""
CSS = r"""
/* Home Studio: original Vortex identity, pitch-first hierarchy. No data rules. */
#pitch .vxHomeOverview{padding:12px;margin:8px 0 5px;border:1px solid var(--line);border-radius:16px;background:linear-gradient(125deg,var(--panel),var(--panel2));box-shadow:0 4px 18px #0002}
#pitch .vxHomeTitle{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:9px}
#pitch .vxHomeEyebrow{font-size:10px;letter-spacing:.14em;font-weight:800;color:var(--muted)}
#pitch .vxHomeTitle h2{margin:2px 0 0;font-size:clamp(20px,2.2vw,30px);line-height:1.1;letter-spacing:-.035em;color:var(--text)}
#pitch .vxHomePlanLink{min-height:40px;padding:8px 10px;font-size:12px;white-space:normal;text-align:right}
#pitch .vxHomeOverview .scorebar{gap:0;margin:0;min-height:55px;border:1px solid var(--line);border-radius:12px;background:var(--panel);overflow:hidden}
#pitch .vxHomeOverview .scorebar .miniK{border:0;border-radius:0;background:transparent;padding:9px 3px;box-shadow:none;display:flex;flex-direction:column;justify-content:center}
#pitch .vxHomeOverview .scorebar .miniK+.miniK{border-left:1px solid var(--line)}
#pitch .vxHomeOverview .scorebar .miniK b{font-size:clamp(12px,2.9vw,23px)}
#pitch .vxHomeOverview .scorebar .miniK span{font-size:clamp(8px,2vw,11px);letter-spacing:0}
#pitch .homeHero{margin-top:7px;gap:12px}
#pitch .homeSquad{padding:9px;gap:8px;border:1px solid var(--line);border-radius:16px}
#pitch .homeSquad .pitchHead{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px}
#pitch .homeSquad .pitchHead h2{font-size:clamp(14px,2vw,19px)!important;letter-spacing:.02em}
#pitch .vxHomeViewSwitch{display:inline-flex;align-items:center;border:1px solid var(--line);border-radius:10px;padding:3px;background:var(--vx-control);gap:3px}
#pitch .vxHomeViewSwitch button{border:0;border-radius:7px;background:transparent;color:var(--text);font:inherit;font-size:12px;font-weight:750;min-width:48px;min-height:34px;padding:5px 9px;cursor:pointer}
#pitch .vxHomeViewSwitch button[aria-pressed=true]{background:#08766d;color:#fff}
#pitch .vxHomeSquadTools{display:flex;align-items:center;flex-wrap:wrap;gap:4px}
#pitch .vxHomeSquadTools .iconBtn{min-height:34px;font-size:10px;padding:5px 8px}
#pitch .homeSquad .pitchWrap{border-width:2px!important;border-radius:13px!important;background:repeating-linear-gradient(180deg,#44ad62 0 12.5%,#389d57 12.5% 25%) padding-box,linear-gradient(140deg,#5ddce7,#1d6b66) border-box!important;box-shadow:inset 0 0 35px #163f2533!important}
#pitch .homeSquad .pitchRows .pCard,#pitch .homeSquad .benchRow .pCard{border-color:#ffffff33!important;background:#ffffff12!important;box-shadow:none!important;border-radius:7px;padding:0}
#pitch .homeSquad .pCard.risk{border-color:#ffcc66!important}
#pitch .homeSquad .pCard.out{border-color:#da395b!important}
#pitch .homeSquad .pCard .nm{font-size:clamp(9px,1.2vw,13px)!important;line-height:1.25;flex:none;padding:2px 1px;height:auto!important;min-height:15px}
#pitch .homeSquad .pCard .fix{font-size:clamp(8px,1vw,11px)!important;line-height:1.2;flex:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:2px 1px}
#pitch .homeSquad .pCard .stat{font-size:clamp(9px,1vw,12px)!important;line-height:1.2;flex:none;padding:3px 1px;border-radius:0 0 5px 5px}
#pitch .homeSquad .pCard .arm{z-index:4}
#pitch .homeSquad .benchBox{padding:6px!important;margin:0!important;border-radius:11px!important}
#pitch .vxHomeBenchTitle{margin:0 0 5px;color:#123d2b;font-size:11px;letter-spacing:.08em;text-transform:uppercase;text-align:center}
#pitch .homeSquad .benchRow{gap:5px;grid-template-columns:repeat(4,minmax(0,1fr))}
#pitch .homeSquad .benchLabel{order:-1;flex:none;font-size:9px}
#pitch .homeSquad .sourceLine{font-size:10px;gap:6px;flex-wrap:wrap}
#pitch .homeSquad .manualDetails{margin:0}
#pitch .homeSquad[data-vx-home-view=list] .pitchWrap{height:auto!important;min-height:0!important;max-height:none!important;background:var(--panel)!important;border:1px solid var(--line)!important;box-shadow:none!important;padding:5px}
#pitch .homeSquad[data-vx-home-view=list] .pitchWrap:before,#pitch .homeSquad[data-vx-home-view=list] .pitchWrap:after,#pitch .homeSquad[data-vx-home-view=list] .pitchWrap>:not(.pitchRows){display:none}
#pitch .homeSquad[data-vx-home-view=list] .pitchRows{position:relative;inset:auto;display:flex;flex-direction:column;gap:5px;align-items:stretch}
#pitch .homeSquad[data-vx-home-view=list] .pitchRow,#pitch .homeSquad[data-vx-home-view=list] .benchRow{display:flex;flex-direction:column;align-items:stretch;gap:3px;padding:0}
#pitch .homeSquad[data-vx-home-view=list] .pitchRow:empty{display:none}
#pitch .homeSquad[data-vx-home-view=list] .pCard{display:grid!important;grid-template-columns:40px minmax(0,1fr) minmax(0,1fr) 58px;align-items:center!important;gap:4px;width:100%!important;max-width:none!important;height:52px!important;text-align:left;border:1px solid var(--line)!important;background:var(--panel2)!important;min-width:0}
#pitch .homeSquad[data-vx-home-view=list] .pCard .photo{width:40px!important;height:46px!important;max-height:46px!important;margin:0!important;grid-column:1;grid-row:1}
#pitch .homeSquad[data-vx-home-view=list] .pCard .nm{grid-column:2;grid-row:1;white-space:normal;background:transparent!important;color:var(--text)!important}
#pitch .homeSquad[data-vx-home-view=list] .pCard .fix{grid-column:3;grid-row:1;background:transparent!important;color:var(--muted)!important;white-space:normal;overflow-wrap:anywhere}
#pitch .homeSquad[data-vx-home-view=list] .pCard .stat{grid-column:4;grid-row:1;text-align:center;margin-right:4px;border-radius:5px}
#pitch .homeSquad[data-vx-home-view=list] .pCard .badge{width:12px;height:12px;left:1px;right:auto;top:1px}
#pitch .homeSquad[data-vx-home-view=list] .pCard .arm{left:25px;top:1px;width:14px;height:14px}
#pitch .homeSquad[data-vx-home-view=list] .pCard .benchLabel{position:absolute;left:2px;bottom:1px;font-size:8px}
#pitch .homeSquad[data-vx-home-view=list] .benchBox{background:var(--panel)!important;border-color:var(--line)!important;filter:none!important}
#pitch .homeSquad[data-vx-home-view=list] .vxHomeBenchTitle{color:var(--muted)}
#pitch .homeSquad[data-vx-home-view=list] .pCard.risk{border-color:#ffcc66!important}
#pitch .homeSquad[data-vx-home-view=list] .pCard.out{border-color:#da395b!important}
@media(max-width:650px){
 .shell:has(#pitch.active){padding-inline:7px!important}
 #pitch .vxHomeOverview{padding:9px}
 #pitch .homeSquad{padding:5px;gap:5px}
 #pitch .homeSquad .pitchWrap{height:clamp(400px,115vw,490px)!important;min-height:400px!important}
 #pitch .homeSquad .pitchRows .pCard{height:clamp(86px,25vw,109px)!important;width:clamp(53px,17vw,90px);max-width:calc((100% - 12px)/5)}
 #pitch .homeSquad .pitchRows .pCard .photo{max-height:55px!important}
 #pitch .homeSquad .benchRow .pCard{height:96px!important}
 #pitch .homeSquad .benchRow .pCard .photo{max-height:44px!important}
 #pitch .homeSquad .pitchRow{gap:3px}
 #pitch .vxHomeSquadTools .iconBtn{min-height:34px}
 body:has(#pitch.active) .footer #tabsBottom .tab{border-color:transparent;background:transparent;box-shadow:none;text-transform:none;letter-spacing:0}
 body:has(#pitch.active) .footer #tabsBottom .tab.active{background:#176f70;color:white;border-color:#57c5ca}
}
"""

def apply(page):
    start = "function renderPitchInner(){"
    if page.count(start) != 1:
        raise RuntimeError("Home Studio render anchor changed")
    pos = page.index(start)
    end = page.index("\n", pos)
    render = page[pos:end]
    for old, new in PAIRS:
        if render.count(old) != 1:
            raise RuntimeError("Home Studio layout anchor changed: " + old[:80])
        render = render.replace(old, new, 1)
    page = page[:pos] + JS + render + page[end:]
    anchor = "</style></head>"
    if page.count(anchor) != 1:
        raise RuntimeError("Home Studio style anchor changed")
    return page.replace(anchor, CSS + "\n" + anchor, 1)
