"""Screenshot-driven compact view; presentation only, existing data and actions retained."""
PLAYER_PAIRS = [
  [
    "<div class=\"vx-heading\"><div><h2><span class=\"vx-mark\"></span> Player Statistics</h2><div class=\"vx-subtitle\">VORTEX player intelligence</div>${vxForecastHeader(v)}</div>${btn('↻ Refresh','renderPlayers(false,true)')}</div>",
    "<div class=\"vx-heading vx-density-heading\"><h2>Player Statistics</h2><button type=\"button\" class=\"vx-refresh-icon\" aria-label=\"Refresh player statistics\" title=\"Refresh player statistics\" onclick=\"renderPlayers(false,true)\"><svg viewBox=\"0 0 24 24\" width=\"20\" height=\"20\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M20 7v5h-5M4 17v-5h5\"/><path d=\"M6 8a7 7 0 0 1 12-2l2 6M4 12l2 6a7 7 0 0 0 12-2\"/></svg></button></div>"
  ],
  [
    "<details class=\"vx-coverage\"><summary>Data coverage</summary><div class=\"vx-kpi\"><div><small>Players loaded</small><b>${v.rows.length}</b></div><div><small>Original forecasts</small><b>${v.rows.filter(p=>p.original_xpts!=null).length}</b></div><div><small>With recent history</small><b>${v.rows.filter(p=>p.recent_history?.length).length}</b></div></div></details>",
    ""
  ],
  [
    "let shown=arr.slice(v.page*v.size,(v.page+1)*v.size),",
    "let shown=arr,"
  ],
  [
    "<div class=\"vx-swipe-hint\">Swipe across for more stats · Tap a heading to sort</div>",
    ""
  ],
  [
    "<div class=\"vx-bottom\"><label>Rows per page <select onchange=\"vxChange('size',+this.value)\">${opt([25,50,100].map(x=>[x,x]),v.size)}</select></label><span>${arr.length} players</span><span class=\"vx-space\"></span><span>Page ${v.page+1} of ${pages}</span><button class=\"vx-btn\" ${v.page===0?'disabled':''} onclick=\"vxStats.page--;drawPlayerDb()\">‹ Prev</button><button class=\"vx-btn\" ${v.page>=pages-1?'disabled':''} onclick=\"vxStats.page++;drawPlayerDb()\">Next ›</button></div><div class=\"vx-note\">Actuals: FPL. Forecasts are estimates. Tap an insight for its evidence. Five-GW xPts uses portable v5; FDR matches Home. Apps (starts) counts match appearances and starts. DC total counts defensive actions; DC Hits counts matches reaching the position threshold. 0 means a reported zero; N/A means not applicable; — means data not verified. Model details are in Settings → Diagnostics.</div></div>",
    "</div>"
  ],
  [
    "${imgTag(p,'vx-photo')}",
    "${imgTag(p,'vx-photo').replace('<img ','<img loading=\"lazy\" ')}"
  ],
  [
    "<summary>Insights</summary>",
    "<summary aria-label=\"Player insights\" title=\"Player insights\">ⓘ</summary>"
  ]
]
CANDIDATE_PAIRS = [
  [
    "<div class=\"tpCand\">${imgTag(p)}<div class=\"grow\">",
    "<div class=\"tpCand\"><div class=\"vxCandIdentity\">${imgTag(p)}${badgeTag(p)}</div><div class=\"grow\">"
  ],
  [
    "<div class=\"fdrStrip\">${tpFdr(p)}</div></div><button class=\"btn ${legal?",
    "</div><div class=\"fdrStrip vxCandFixtures\" tabindex=\"0\" aria-label=\"Upcoming fixtures\">${tpFdr(p)}</div><button class=\"btn ${legal?"
  ]
]
CSS = r"""
/* Compact mobile data views: explicitly place every grid child. */
#players .vx-density-heading{display:flex!important;align-items:center!important;justify-content:space-between!important;flex-wrap:nowrap!important;padding:5px 8px!important;gap:6px;min-height:40px}
#players .vx-density-heading h2{margin:0;font-size:17px!important;line-height:1.1}
#players .vx-refresh-icon{flex:0 0 38px;width:38px;height:34px;display:grid;place-items:center;border:1px solid #087d60;border-radius:7px;background:#087d60;color:white;cursor:pointer}
#players .vx-refresh-icon:focus-visible{outline:2px solid var(--vx-accent);outline-offset:2px}
#players .vx-toolbar{padding:3px 5px!important;gap:3px!important}
#players .vx-tabs{display:flex!important;flex-wrap:nowrap!important;overflow-x:auto!important;padding:1px 0!important;gap:3px!important;scrollbar-width:thin}
#players .vx-tabs .vx-btn{flex:none}
#players .vx-tabs .vx-btn,#players .vx-tools .vx-btn,#players .vx-tools input:not([type=checkbox]),#players .vx-tools select{min-height:28px!important;padding:3px 6px!important;font-size:11px!important}
#players .vx-tools .vx-seg{flex:none;padding:1px!important;gap:1px}
#players .vx-tools .vx-space{display:none!important}
#players .vx-notice{font-size:11px;padding:4px 7px;margin:2px 0}
#players .vx-scroll{max-height:none!important;overflow:auto!important;max-width:100%;overscroll-behavior-x:contain;border-radius:7px}
#players .vx-table th,#players .vx-table td{padding:3px 5px!important;font-size:12px!important;line-height:1.12!important}
#players .vx-table th button{min-height:22px!important;padding:1px 3px!important}
#players .vx-table td.vx-player{position:sticky!important;left:0}
#players .vx-person{grid-template-columns:30px minmax(0,1fr)!important;gap:4px!important;min-height:34px!important}
#players .vx-person .vx-photo{width:30px!important;height:34px!important;max-width:30px!important}
#players .vx-person strong{font-size:12px!important;line-height:1.1!important}
#players .vx-person small{font-size:9px!important;line-height:1.1!important;gap:2px!important}
#players .vx-person small .badge{width:10px!important;height:10px!important}
#players .vx-row-insights{margin:0!important;font-size:11px;line-height:1}
#players .vx-row-insights:not([open]){position:absolute;right:3px;top:3px}
#players .vx-row-insights summary{list-style:none;cursor:pointer;padding:2px;color:var(--muted)}
#players .vx-row-insights summary::-webkit-details-marker{display:none}
#players .vx-player .vx-person>span{padding-right:9px}
#players .vx-fixtures .matrixCell{min-height:25px!important;min-width:34px!important;padding:2px!important}
#players .vx-fixtures .matrixCell b{font-size:10px!important}
#players .vx-fixtures .matrixCell small{font-size:8px!important}
#planner .tpCandList{max-height:65dvh;overflow-y:auto;overflow-x:hidden}
#planner .tpCand{grid-template-columns:44px minmax(0,1fr) 66px!important;grid-template-rows:auto auto;grid-template-areas:"portrait stats action" "fixtures fixtures fixtures";gap:4px 7px!important;padding:7px 5px!important;align-items:center!important;min-height:0!important;height:auto!important}
#planner .tpCand>.vxCandIdentity{grid-area:portrait;position:relative;width:44px;min-width:0;display:grid;place-items:center}
#planner .tpCand>.vxCandIdentity>.playerPic{width:40px!important;height:47px!important;object-fit:contain;object-position:center bottom}
#planner .tpCand>.vxCandIdentity>:is(.badge,.vxInlineCrest){position:absolute!important;right:-2px;bottom:0;top:auto!important;left:auto!important;width:14px!important;height:14px!important;object-fit:contain}
#planner .tpCand>.grow{grid-area:stats;width:auto!important;min-width:0!important;max-width:none!important;overflow:hidden}
#planner .tpCand>.grow>b{font-size:13px!important;line-height:1.2!important}
#planner .tpCand>.grow>.tiny{font-size:10px!important;line-height:1.25!important;white-space:normal!important;overflow-wrap:break-word!important}
#planner .tpCand>.btn{grid-area:action;justify-self:stretch;width:100%!important;max-width:none!important;min-height:32px;font-size:10px!important;padding:4px!important}
#planner .tpCand>.vxCandFixtures{grid-area:fixtures;display:flex!important;flex-wrap:nowrap!important;align-items:center;gap:3px!important;min-width:0!important;max-width:100%!important;overflow-x:auto!important;overflow-y:hidden;scrollbar-width:thin;padding:2px 0 3px;margin:0!important}
#planner .tpCand>.vxCandFixtures>*{flex:0 0 auto!important;white-space:nowrap!important}
#rivals .rv-pop-row,#rivals .rv-pop-head{grid-template-columns:clamp(34px,8vw,56px) minmax(0,1fr) 25px minmax(0,1fr) 25px 34px!important;gap:4px!important;align-items:center!important;text-align:center;min-width:0}
#rivals .rv-pop-row>.rv-identity{display:grid!important;grid-template-columns:30px minmax(0,1fr);align-items:center!important;justify-content:start!important;gap:4px!important;width:100%;min-width:0;text-align:left!important;flex-wrap:nowrap!important}
#rivals .rv-pop-row .rv-avatar{width:30px!important;height:35px!important;min-width:0!important}
#rivals .rv-pop-row .rv-avatar img{width:100%!important;height:100%!important;object-fit:contain}
#rivals .rv-pop-row .rv-identity-text{min-width:0;display:block!important;font-size:12px!important;line-height:1.15;overflow-wrap:anywhere}
#rivals .rv-pop-row .rv-identity-text b{font-size:inherit!important}
#rivals .rv-pop-row>b{font-variant-numeric:tabular-nums;font-size:12px!important;white-space:nowrap;align-self:center}
@media(max-width:650px){
 body:has(:is(#players,#planner,#rivals).active) .top{height:46px!important;min-height:46px!important;max-height:none!important;display:flex!important;flex-wrap:nowrap!important;align-items:center!important;gap:4px!important;padding:2px 3px!important}
 body:has(:is(#players,#planner,#rivals).active) .top .brand{min-width:0;flex:1;gap:4px}
 body:has(:is(#players,#planner,#rivals).active) .top .brandLogo{width:58px!important;max-height:40px;object-fit:contain}
 body:has(:is(#players,#planner,#rivals).active) .top .wordmark{font-size:11px!important;letter-spacing:.03em!important;white-space:nowrap}
 body:has(:is(#players,#planner,#rivals).active) .top .brandText small{display:none!important}
 body:has(:is(#players,#planner,#rivals).active) .topActions{flex-wrap:nowrap!important;gap:3px!important;flex:none}
 body:has(:is(#players,#planner,#rivals).active) .themeSw{padding:2px!important;gap:1px!important}
 body:has(:is(#players,#planner,#rivals).active) .themeSw button{min-width:24px!important;width:24px!important;height:26px!important}
 body:has(:is(#players,#planner,#rivals).active) .themeSw button svg{width:16px;height:16px}
 body:has(:is(#players,#planner,#rivals).active) .livepill{font-size:8px!important;padding:3px 4px!important}
 body:has(:is(#players,#planner,#rivals).active) .installBtn{max-width:40px;padding:3px!important;font-size:8px}
 #players{--vx-person-width:142px}
 #players .vx-tools:not(.vx-extra){flex-wrap:nowrap!important;overflow-x:auto!important;padding:1px 0 3px;gap:3px!important;scrollbar-width:thin}
 #players .vx-tools:not(.vx-extra)>*{flex:0 0 auto!important;width:auto!important}
 #players .vx-tools:not(.vx-extra)>#vxSearch{width:120px!important;flex:0 0 120px!important}
 #players .vx-tools:not(.vx-extra)>select{max-width:105px}
 #players .vx-table td:first-child,#players .vx-table th:first-child{width:142px!important;min-width:142px!important;max-width:142px!important}
 #players .vx-table td:not(:first-child),#players .vx-table th:not(:first-child){min-width:48px!important}
 #players .vx-scroll{max-height:calc(100dvh - 180px)!important;min-height:160px}
 #rivals .rv-pop-row,#rivals .rv-pop-head{grid-template-columns:36px minmax(0,1fr) 20px minmax(0,1fr) 20px 28px!important;gap:3px!important}
 #rivals .rv-pop-row>.rv-identity{grid-template-columns:minmax(0,1fr)!important;justify-items:center;text-align:center!important;gap:2px!important}
 #rivals .rv-pop-row .rv-avatar{width:30px!important;height:34px!important}
 #rivals .rv-pop-row .rv-identity-text{font-size:10px!important;line-height:1.15;max-width:100%;overflow-wrap:anywhere}
 #rivals .rv-pop-row>b{font-size:11px!important}
 #rivals .rv-pop-row{padding:4px 1px!important}
 #planner .tpCand{grid-template-columns:36px minmax(0,1fr) 55px!important;gap:3px 5px!important}
 #planner .tpCand>.vxCandIdentity{width:36px}
 #planner .tpCand>.vxCandIdentity>.playerPic{width:32px!important;height:39px!important}
 .footer #tabsBottom .tab[data-tab=planner]{overflow-wrap:normal;word-break:normal;font-size:clamp(8px,2.05vw,11px)!important;letter-spacing:-.25px}
}
"""

def _patch_function(page, marker, pairs):
    if page.count(marker) != 1:
        raise RuntimeError("Compact layout anchor changed: " + marker)
    start = page.index(marker)
    end = page.index("\n", start)
    line = page[start:end]
    for old, new in pairs:
        if line.count(old) != 1:
            raise RuntimeError("Compact layout anchor changed: " + old[:70])
        line = line.replace(old, new, 1)
    return page[:start] + line + page[end:]

def apply(page):
    page = _patch_function(page, "function drawPlayerDb(){", PLAYER_PAIRS)
    page = _patch_function(page, "function tpCandidateRows(){", CANDIDATE_PAIRS)
    anchor = "</style></head>"
    if page.count(anchor) != 1:
        raise RuntimeError("Compact style anchor changed")
    return page.replace(anchor, CSS + "\n" + anchor, 1)
