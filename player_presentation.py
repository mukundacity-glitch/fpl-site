"""Shared, late-bound presentation for player identities and planner surfaces."""
CSS = r"""
/* VORTEX shared player presentation — no prediction or scoring changes. */
#players,#planner,#manualplan,#pitch{--vx-person-width:clamp(160px,22vw,220px);--vx-person-photo:42px;--vx-person-row:60px;--vx-player-name:13px;--vx-player-meta:11px}
.shell:has(#players.active),.shell:has(#planner.active),.shell:has(#manualplan.active){width:100%;max-width:1760px!important}
#players .vx-panel,#players .vx-toolbar,#planner .tp90Left,#planner .tp90Right,#manualplan .mp-main,#manualplan .mp-market{min-width:0;max-width:100%}
#players .vx-toolbar{padding:8px}
#players .vx-tabs,#players .vx-tools{gap:6px!important}
#players .vx-tabs button,#players .vx-tools button,#players .vx-tools select,#players #vxSearch{min-height:36px;font-size:12px}
#players .vx-scroll{max-width:100%;width:100%;overflow:auto!important;border:1px solid var(--line);border-radius:10px;max-height:68dvh!important}
#players .vx-table{display:table!important;table-layout:auto!important;border-collapse:separate!important;border-spacing:0!important;width:max-content!important;min-width:100%!important}
#players .vx-table thead{display:table-header-group!important}
#players .vx-table tbody{display:table-row-group!important}
#players .vx-table tr{display:table-row!important}
#players .vx-table th,#players .vx-table td{display:table-cell!important;vertical-align:middle;padding:8px 10px!important;min-width:64px!important;white-space:nowrap;text-align:center}
#players .vx-table th{position:sticky!important;top:0;z-index:5;background:var(--panel2)!important}
#players .vx-table th button{font:inherit;white-space:nowrap;min-height:28px}
#players .vx-table td:first-child,#players .vx-table th:first-child{position:sticky!important;left:0;z-index:3;width:var(--vx-person-width);min-width:var(--vx-person-width)!important;max-width:var(--vx-person-width)!important;text-align:left!important;background:var(--panel)!important;box-shadow:2px 0 0 var(--line)}
#players .vx-table th:first-child{z-index:6;background:var(--panel2)!important}
#players .vx-table tbody tr:nth-child(even) td:not(.vx-sorted):not(:first-child){background:color-mix(in srgb,var(--panel2) 35%,var(--panel))}
#players .vx-person,#manualplan .mp-rowname,#pitch .vxPlayer{display:grid!important;grid-template-columns:var(--vx-person-photo) minmax(0,1fr);align-items:center;gap:7px!important;min-width:0;text-align:left}
#players .vx-person{width:100%;min-height:var(--vx-person-row);padding:0}
#players .vx-person>span,#manualplan .mp-rowname>span,#pitch .vxPlayer>div{min-width:0}
#players .vx-person strong,#manualplan .mp-rowname b,#pitch .vxPlayer b{display:block;white-space:normal!important;overflow-wrap:anywhere;line-height:1.24;font-size:var(--vx-player-name)!important;font-weight:750}
#players .vx-person small,#manualplan .mp-rowname small,#pitch .vxPlayer small{display:flex!important;align-items:center;flex-wrap:wrap;gap:3px;white-space:normal!important;font-size:var(--vx-player-meta)!important;line-height:1.3;color:var(--muted)}
#players .vx-photo,#manualplan .mp-rowname .mp-mini,#pitch .vxPlayer .homePortrait{width:var(--vx-person-photo)!important;height:50px!important;max-width:var(--vx-person-photo)!important;object-fit:contain!important;object-position:center bottom;flex:none!important}
#players .vx-person small .badge,#manualplan .mp-rowname small .badge{width:14px!important;height:14px!important;flex:none!important;object-fit:contain}
#players .vx-row-insights{margin:0 0 3px calc(var(--vx-person-photo) + 7px);font-size:11px}
#players .vx-player-insights{max-width:100%;white-space:normal}
#players .vx-fixture-strip{display:flex!important;align-items:stretch;gap:4px!important}
#players .vx-fixtures .matrixCell{min-width:42px!important;min-height:38px!important;display:flex;flex-direction:column;justify-content:center}
#players .vx-fixtures .matrixCell b{font-size:12px!important}
#players .vx-fixtures .matrixCell small{font-size:10px!important}
#players .vx-table td[data-stat]::before{content:none!important}
#players .vx-bottom{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
#players .vx-bottom .vx-btn{min-height:36px}
#players .vx-chart .vx-bar{grid-template-columns:minmax(90px,1fr) minmax(0,2fr) minmax(40px,auto);gap:6px}
#players .vx-chart .vx-bar b{overflow-wrap:anywhere;white-space:normal}
#manualplan .mp-market-wrap{overflow:auto;max-width:100%;overscroll-behavior-x:contain}
#manualplan .mp-market-wrap .mp-table th,#manualplan .mp-market-wrap .mp-table td{vertical-align:middle;white-space:nowrap;padding:7px 6px;font-size:12px}
#manualplan .mp-market-wrap .mp-table td:first-child,#manualplan .mp-market-wrap .mp-table th:first-child{min-width:var(--vx-person-width);width:var(--vx-person-width);text-align:left;background:var(--panel)}
#manualplan .mp-market-wrap .mp-rowname{width:100%;min-height:var(--vx-person-row)}
#manualplan .mp-pitchslot{min-width:0}
#manualplan .mp-pitchslot>.mp-person{width:100%;min-width:0;max-width:none}
#manualplan .mp-person:not(.mp-vacant){display:flex;flex-direction:column;align-items:stretch;gap:2px;min-width:0}
#manualplan .mp-person .mp-portrait{width:100%;height:clamp(42px,7vw,78px);min-height:0;overflow:hidden;position:relative}
#manualplan .mp-person .mp-photo{width:100%;height:100%;object-fit:contain;object-position:center bottom}
#manualplan .mp-person .mp-name{min-height:18px;font-size:clamp(10px,1.05vw,13px)!important;line-height:1.2;padding:3px 1px;white-space:normal;overflow-wrap:anywhere}
#manualplan .mp-person .mp-cardforecasts{min-width:0}
#planner .tp90Grid{grid-template-columns:minmax(0,1.08fr) minmax(0,1fr);gap:14px}
#planner .tp90Head{align-items:center;gap:12px}
#planner .tp90Head>div{min-width:0;flex:1}
#planner .tp90Head p{overflow-wrap:anywhere}
#planner .tpStrip{display:flex;overflow-x:auto;scroll-snap-type:x proximity;gap:5px;padding:5px 0 10px}
#planner .tpStrip button{flex:1 0 78px;min-height:66px;scroll-snap-align:start}
#planner .tpKpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px}
#planner .tpKpis>div{min-width:0;padding:9px 4px;text-align:center}
#planner .tpKpis b{font-size:clamp(13px,1.7vw,23px);font-variant-numeric:tabular-nums}
#planner .tpKpis small{font-size:10px;white-space:normal;line-height:1.2}
#planner .tp90 .tpPitch{min-width:0;width:100%}
#planner .tp90 .tpPitch .pitchWrap{width:100%;height:clamp(410px,41vw,590px)!important;min-height:410px!important;max-height:none!important;border-radius:12px}
#planner .tp90 .tpPitch .pitchRows{inset:2% 2%;grid-template-rows:repeat(4,minmax(0,1fr));gap:4px}
#planner .tp90 .tpPitch .pitchRow{justify-content:center;gap:4px;min-width:0}
#planner .tp90 .tpPitch .pitchRows .pCard{flex:0 1 18.5%;width:18.5%;max-width:116px;min-width:0;height:clamp(87px,9vw,128px)!important}
#planner .tp90 .tpPitch .pCard{display:flex!important;flex-direction:column;align-items:stretch!important;gap:0;min-width:0;overflow:hidden;padding:0;border-radius:8px}
#planner .tp90 .tpPitch .pCard .photo{width:100%!important;height:auto!important;min-height:0;max-height:65px!important;flex:1 1 auto!important;object-fit:contain;object-position:center bottom}
#planner .tp90 .tpPitch .pCard .nm{flex:none;white-space:normal!important;overflow-wrap:anywhere;font-size:clamp(9px,1.1vw,13px)!important;line-height:1.15;min-height:16px;height:auto!important;padding:2px}
#planner .tp90 .tpPitch .pCard .fix{flex:none;font-size:clamp(8px,.9vw,11px)!important;line-height:1.15;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:2px}
#planner .tp90 .tpPitch .pCard .stat{flex:none;font-size:clamp(10px,1vw,13px)!important;line-height:1.2;padding:3px}
#planner .tp90 .tpPitch .benchRow{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px}
#planner .tp90 .tpPitch .benchRow .pCard{width:100%;max-width:none;height:106px!important}
#planner .tp90 .tpPitch .plannerCardTag{order:-1;flex:none;font-size:10px;line-height:1.2}
#planner .tp90Control,#planner .tp90Paths,#planner .tp90Market,#planner .tpRecs,#planner .tpCandidates{min-width:0;max-width:100%}
#planner .tp90Optimize{width:100%;min-height:46px;white-space:normal;font-size:14px}
#planner .tp90Paths button{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:8px;text-align:left;width:100%;min-height:50px}
#planner .tp90Paths button span,#planner .tp90Paths button small{white-space:normal;overflow-wrap:anywhere}
#planner .tp90Paths button b{font-size:17px;white-space:nowrap}
#planner .tpRec{width:100%;display:grid;grid-template-columns:56px minmax(0,1fr);gap:4px 8px}
#planner .tpRec span,#planner .tpRec small{white-space:normal;overflow-wrap:anywhere}
#planner .tpRec small{grid-column:2}
#planner .tpFilters{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr) minmax(0,1fr);gap:5px}
#planner .tpFilters>*{width:100%;min-width:0;min-height:36px}
#planner .tpCand{display:grid!important;grid-template-columns:48px minmax(0,1fr) minmax(48px,auto);align-items:center;gap:8px;padding:9px 6px;border-bottom:1px solid var(--line)}
#planner .tpCand>.playerPic{width:48px!important;height:56px!important;object-fit:contain;object-position:center bottom}
#planner .tpCand .grow{min-width:0;overflow-wrap:anywhere}
#planner .tpCand .grow>b{display:block;font-size:14px;line-height:1.3}
#planner .tpCand .tiny{font-size:11px;line-height:1.4;white-space:normal}
#planner .tpCand .fdrStrip{display:flex;flex-wrap:wrap;gap:3px}
#planner .tpCand>.btn{min-height:36px;font-size:10px;white-space:normal;max-width:86px}
#planner .plannerError{padding:12px;border:1px solid #cf7964;border-radius:10px;white-space:normal;overflow-wrap:anywhere}
#planner .tpRun{min-width:0;text-align:center}
#planner .tpRun progress{width:100%}
@media(max-width:1000px){#planner .tp90Grid{grid-template-columns:minmax(0,1fr)}}
@media(max-width:650px){
 #players,#manualplan,#planner,#pitch{--vx-person-width:156px;--vx-person-photo:34px;--vx-person-row:54px;--vx-player-name:12px;--vx-player-meta:10px}
 .shell:has(#players.active),.shell:has(#planner.active),.shell:has(#manualplan.active){padding-inline:6px!important}
 #players .vx-table td,#players .vx-table th{padding:6px!important;font-size:12px}
 #players .vx-table td:first-child,#players .vx-table th:first-child{min-width:var(--vx-person-width)!important;max-width:var(--vx-person-width)!important}
 #players .vx-photo,#manualplan .mp-rowname .mp-mini,#pitch .vxPlayer .homePortrait{height:42px!important}
 #players .vx-scroll{max-height:64dvh!important}
 #players .vx-tools{display:flex!important;flex-wrap:wrap!important}
 #players #vxSearch{flex:1 1 100%;width:100%!important}
 #players .vx-tools select{flex:1 1 100px}
 #planner .tp90 .tpPitch .pitchWrap{height:clamp(400px,116vw,480px)!important;min-height:400px!important}
 #planner .tp90 .tpPitch .pitchRows .pCard{height:clamp(86px,24vw,105px)!important}
 #planner .tp90 .tpPitch .pCard .photo{max-height:52px!important}
 #planner .tp90 .tpPitch .benchRow .pCard{height:94px!important}
 #planner .tpCand{grid-template-columns:36px minmax(0,1fr) 58px;gap:5px;padding:7px 4px}
 #planner .tpCand>.playerPic{width:36px!important;height:44px!important}
 #planner .tpCand>.btn{padding:4px;max-width:58px}
 #planner .tpKpis small{font-size:9px}
 #manualplan .mp-person .mp-name{font-size:10px!important}
}
@media(prefers-reduced-motion:reduce){#planner .tpRun *,#planner .tp90Optimize{animation:none!important;transition:none!important}}
"""

def apply(page):
    anchor = "</style></head>"
    if page.count(anchor) != 1:
        raise RuntimeError("Shared player presentation anchor changed")
    return page.replace(anchor, CSS + "\n" + anchor, 1)
