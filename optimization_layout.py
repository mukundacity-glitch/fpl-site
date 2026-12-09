"""Reorder the existing Optimization renderer; no model or solver changes."""
OLD_STRIP = "<div class=\"tpStrip\">${w.map((x,i)=>`<button class=\"${i===t.wi?'active':''}\" onclick=\"tpGoWeek(${i})\"><b>GW${x.gw}</b><span>${(+x.score_net||0).toFixed(1)}</span><small>${x.ft_before} FT</small></button>`).join('')}</div>"
NEW_STRIP = "<section class=\"tpWeekNav\" aria-label=\"Optimization gameweeks\"><div class=\"tpWeekNavHead\"><b>Gameweeks · ${w.length}/10</b><div class=\"tpWeekJump\"><button type=\"button\" aria-label=\"Previous gameweek\" onclick=\"tpGoWeek(${t.wi-1})\" ${busy||t.wi<=0?'disabled':''}>‹</button><span>GW${v.gw}</span><button type=\"button\" aria-label=\"Next gameweek\" onclick=\"tpGoWeek(${t.wi+1})\" ${busy||t.wi>=w.length-1?'disabled':''}>›</button></div></div><div class=\"tpStrip tpWeekGrid\">${w.map((x,i)=>`<button type=\"button\" class=\"${i===t.wi?'active':''}\" aria-pressed=\"${i===t.wi}\" aria-label=\"Gameweek ${x.gw}\" onclick=\"tpGoWeek(${i})\" ${busy?'disabled':''}><b>GW${x.gw}</b><span>${x.score_net==null?'—':(+x.score_net).toFixed(1)}</span><small>${x.ft_before??'—'} FT</small></button>`).join('')}</div></section>"
CSS = r"""
/* Optimization navigation first, pitch below controls. Existing solver unchanged. */
#planner .tp90Head{padding:7px 9px!important;min-height:0;gap:7px!important;flex-wrap:nowrap!important}
#planner .tp90Head>img{width:34px!important;height:34px!important;object-fit:contain}
#planner .tp90Head h2{font-size:18px!important;margin:0}
#planner .tp90Head small,#planner .tp90Head p{font-size:10px!important;line-height:1.25;margin:2px 0}
#planner .tpWeekNav{min-width:0;padding:6px 7px;margin:5px 0;background:var(--panel);border:1px solid var(--line);border-radius:9px}
#planner .tpWeekNavHead{display:flex;align-items:center;justify-content:space-between;gap:5px;font-size:12px;margin-bottom:4px}
#planner .tpWeekJump{display:flex;align-items:center;gap:5px;font-weight:800}
#planner .tpWeekJump button{width:32px;height:30px;display:grid;place-items:center;border:1px solid var(--line);border-radius:6px;background:var(--panel2);color:var(--text);font-size:20px;line-height:1;cursor:pointer}
#planner .tpWeekJump button:disabled{opacity:.35;cursor:default}
#planner .tpStrip.tpWeekGrid{display:grid!important;grid-template-columns:repeat(10,minmax(0,1fr))!important;gap:4px!important;padding:0!important;overflow:visible!important;min-width:0;max-width:100%;width:100%}
#planner .tpStrip.tpWeekGrid>button{min-width:0!important;width:100%!important;min-height:48px!important;padding:4px 1px!important;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;font-variant-numeric:tabular-nums;white-space:nowrap}
#planner .tpWeekGrid>button b{font-size:11px!important;line-height:1.2}
#planner .tpWeekGrid>button span{font-size:13px!important;line-height:1.2}
#planner .tpWeekGrid>button small{font-size:9px!important;line-height:1.1}
#planner .tpWeekGrid>button.active{background:#087d60!important;color:#fff!important;border-color:#57d7b0!important}
#planner .tpWeekGrid>button.active :is(b,span,small){color:#fff!important}
#planner .tpWeekGrid>button:focus-visible,#planner .tpWeekJump button:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#planner .tp90>.tp90Control{margin:6px 0;padding:7px 9px!important;min-width:0;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:5px 8px;align-items:center}
#planner .tp90>.tp90Control>.tp90ControlTitle,#planner .tp90>.tp90Control>.tiny,#planner .tp90>.tp90Control>details,#planner .tp90>.tp90Control>.tpRun,#planner .tp90>.tp90Control>.plannerError{grid-column:1/-1}
#planner .tp90>.tp90Control .tp90ControlTitle{margin:0}
#planner .tp90>.tp90Control .tp90ControlTitle h3{font-size:15px!important;margin:0}
#planner .tp90>.tp90Control .tp90ControlTitle small{font-size:9px}
#planner .tp90>.tp90Control .tp90FT{margin:0;min-width:0;font-size:11px;display:flex;align-items:center;gap:4px;flex-wrap:wrap}
#planner .tp90>.tp90Control .tp90FT select{min-width:38px;max-width:72px;min-height:32px}
#planner .tp90>.tp90Control .tp90Optimize{min-height:38px!important;padding:5px!important;font-size:12px!important}
#planner .tp90>.tp90Control>.tiny{margin:0;font-size:10px}
#planner .tp90>.tp90Control details{font-size:10px}
#planner .tp90Grid{align-items:start}
#planner .tp90 .tpPitchHead h3{font-size:15px!important}
#planner .tp90 .tpPitch .pitchWrap{background:repeating-linear-gradient(180deg,#44ad62 0 12.5%,#389d57 12.5% 25%) padding-box,linear-gradient(140deg,#5ddce7,#1d6b66) border-box!important}
#planner .tp90 .tpPitch .pitchRows{inset:2% 2%!important;display:grid!important;grid-template-rows:repeat(4,minmax(0,1fr))!important}
#planner .tp90 .tpPitch .pitchRow{display:flex!important;align-items:center!important;justify-content:space-evenly!important}
#planner .tp90 .tpPitch .benchBox{background:#64ae6d!important}
@media(max-width:700px){
 #planner .tpStrip.tpWeekGrid{grid-template-columns:repeat(5,minmax(0,1fr))!important}
 #planner .tp90Grid{grid-template-columns:minmax(0,1fr)!important}
 #planner .tp90 .tpPitch .pitchWrap{height:clamp(360px,100vw,440px)!important;min-height:360px!important}
 #planner .tp90 .tpPitch .pitchRows .pCard{height:clamp(76px,21vw,98px)!important;min-height:0!important}
 #planner .tp90 .tpPitch .pitchRows .pCard .photo{max-height:45px!important}
}
"""

def apply(page):
    start = page.index("function renderPlanner(){const root=")
    end = page.index("/* VORTEX manual workspace:", start)
    block = page[start:end]
    if block.count(OLD_STRIP) != 1:
        raise RuntimeError("Optimization week selector anchor changed")
    block = block.replace(OLD_STRIP, NEW_STRIP, 1)
    control_start = block.index('<div class="tp90Control">')
    control_end = block.index("${t.data.paths.length>1?", control_start)
    control = block[control_start:control_end]
    block = block[:control_start] + block[control_end:]
    anchor = '<div class="tp90Grid">'
    if block.count(anchor) != 1:
        raise RuntimeError("Optimization grid anchor changed")
    block = block.replace(anchor, control + anchor, 1)
    page = page[:start] + block + page[end:]
    old = "function tpGoWeek(i){if(state.tpRun)return;"
    if page.count(old) != 1:
        raise RuntimeError("Optimization navigation guard anchor changed")
    page = page.replace(old, "function tpGoWeek(i){if(state.tpRun||!Number.isInteger(i)||i<0||i>=(tpPath()?.weeks?.length||0))return;", 1)
    return page.replace("</style></head>", CSS + "\n</style></head>", 1)
