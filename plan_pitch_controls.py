"""Plan-only workspace: 4K layout, 3 named drafts + comparison, Home Manager ID auto-sync, Save + Save Next Week, and 5-GW FDR table."""


def apply(page):
    old = "if(!MP.subId)return mpProfile(id,'plan');"
    if page.count(old) != 1:
        raise RuntimeError("Plan pitch click anchor changed")
    page = page.replace(old, "if(!MP.subId)return mpPlayer(id,true);", 1)

    def once(old, new):
        nonlocal page
        if page.count(old) != 1:
            raise RuntimeError("Plan range integration anchor changed: " + old[:80])
        page = page.replace(old, new, 1)

    # Extend MP state cleanly for Team filter, Draft Store, Rename & Compare modals.
    once(
        "tab:'players',detail:true,subId:0",
        "tab:'players',team:'ALL',subId:0,store:null,activeDraftId:'d1',renamingId:'',lastSavedAt:0,syncing:false",
    )
    once(
        '<div class="mp-controls"><button class="btn" onclick="MP.detail=!MP.detail;renderManualPlan()">'
        + "$"
        + "{MP.detail?'Hide':'Show'} 10-GW xPts columns</button></div>",
        "",
    )
    once(":'Tap a player on the pitch to replace, swap or assign captaincy.'", ":''")
    once(":'Tap a player to substitute, transfer or select captain.'", ":''")
    once("#manualplan .mp-fixturepanel .matrixSwipe{margin:3px 6px;font-size:10px}", "")
    once('style="${vxPortraitStyle(p)}"', """style="${cls==='mp-photo'?'':vxPortraitStyle(p)}" """.strip())
    once('<b class="mp-xp">${mpFmt(mpXp(p,w.i))}</b>', '<b class="mp-card-xpts">${mpFmt(mpProjected(p,w.gw))}</b>')
    once("${bench===0?'GK':'B'+bench}", "${p.position==='GK'?'GKP':p.position}")
    once(".mp-xp,.mp-arm{", ".mp-arm{")
    once("${mpFixture(p,w.i)}</button>`}", "${mpCardForecasts(p,w)}</button>`}")
    once(
        "function mpBuy(id){let out=MP.out,w=MP.weeks[MP.wi];if(!out)return;let p=MP.data.candidates.find(x=>x.id===id);if(!p)return;if(mpChange(d=>{let s=mpStep(d);s.actions.push({out,in:id});if(s.xi)s.xi=s.xi.map(x=>x===out?id:x);if(s.bench)s.bench=s.bench.map(x=>x===out?id:x);if(s.cap===out)s.cap=id;if(s.vice===out)s.vice=id})){MP.out=0;MP.pos='ALL';MP.page=0;MP.withinBudget=false;renderManualPlan();document.querySelector('#manualplan .mp-pitch')?.scrollIntoView({block:'nearest',behavior:'smooth'});toast('Transfer added to local draft')}}",
        "function mpBuy(id){let out=MP.out,w=MP.weeks[MP.wi];if(!out)return;let p=MP.data.candidates.find(x=>x.id===id);if(!p)return;let prev={out:MP.out,pos:MP.pos,team:MP.team,page:MP.page,withinBudget:MP.withinBudget};MP.out=0;MP.pos='ALL';MP.team='ALL';MP.page=0;MP.withinBudget=false;if(mpChange(d=>{let s=mpStep(d);(s.actions||(s.actions=[])).push({out,in:id});if(s.switches)mpRemapSwitches(s,x=>x===out?id:x);if(s.xi)s.xi=s.xi.map(x=>x===out?id:x);if(s.bench)s.bench=s.bench.map(x=>x===out?id:x);if(s.cap===out)s.cap=id;if(s.vice===out)s.vice=id})){document.querySelector('#manualplan .mp-pitch')?.scrollIntoView({block:'nearest',behavior:'smooth'});toast('Transfer added to '+(mpActiveDraftName()||'draft'))}else{Object.assign(MP,prev);renderManualPlan()}}",
    )
    once(
        "if(w.vice===out)s.vice=inp})){closeModal()}",
        "if(w.vice===out)s.vice=inp;mpRecordSwitch(s,out,inp)})){closeModal()}",
    )
    once(
        "${w.n}/${w.ft}</b><small>Transfers</small>",
        "${w.n}/${w.ft}</b><small title=\"${w.ft} available FT · ${w.n} transfers · ${w.nextFt} next GW\">TRANSFERS</small>",
    )
    once(
        "<small>Hit cost</small>",
        "<small>COSTS</small>",
    )
    once(
        "<small>Bank</small>",
        "<small>BANK</small>",
    )
    once(
        "<small>Net xPts</small>",
        "<small>GW xP</small>",
    )

    # Remove redundant Team ID input; mount the new top Plan workspace bar (Drafts + Compare + Actions).
    start = page.index('<header class="mp-head">', page.index("function renderManualPlan(){"))
    end = page.index("</header>", start) + len("</header>")
    page = page[:start] + "${mpTopWorkspaceBar(w,src)}" + page[end:]

    # Replace left week controls bar with clean < Gameweek X > + Chips + Grid/List toggle.
    once(
        '<div class="mp-controls"><b>GW' + "$" + "{w.gw}</b><div>",
        '<div class="mp-controls mp-week-controls"><div class="mp-gw-nav"><button type="button" class="mp-nav-btn" aria-label="Previous gameweek" onclick="mpWeek(Math.max(0,MP.wi-1))" '
        + "${MP.wi===0?'disabled':''}"
        + '>‹</button><b>Gameweek '
        + "$"
        + '{w.gw}</b><button type="button" class="mp-nav-btn" aria-label="Next gameweek" onclick="mpWeek(Math.min(MP.weeks.length-1,MP.wi+1))" '
        + "${MP.wi>=MP.weeks.length-1?'disabled':''}"
        + '>›</button></div><div class="mp-chip-controls">',
    )
    once(
        '''${['WC','FH','BB','TC'].map(c=>{let unavailable=(locked[c]||[]).some(g=>(g<=19)===(w.gw<=19))||Object.entries(other).some(([g,s])=>+g!==w.gw&&(+g<=19)===(w.gw<=19)&&s.chip===c);return `<button class="btn ${w.chip===c?'primary':''}" ${unavailable?'disabled':''} onclick="mpChip('${c}')" title="${CHIP_NAMES[c]}">${c}</button>`}).join('')}</div><button class="btn" onclick="MP.pitchList=!MP.pitchList;renderManualPlan()" title="Toggle squad list">${MP.pitchList?'▦':'☰'}</button></div>''',
        '''${['WC','FH','BB','TC'].map(c=>{let unavailable=(locked[c]||[]).some(g=>(g<=19)===(w.gw<=19))||Object.entries(other).some(([g,s])=>+g!==w.gw&&(+g<=19)===(w.gw<=19)&&s.chip===c);return `<button class="btn mp-chip-btn ${w.chip===c?'primary':''}" ${unavailable?'disabled':''} onclick="mpChip('${c}')" title="${CHIP_NAMES[c]}">${c}</button>`}).join('')}</div><div class="mp-week-actions"><button type="button" class="btn mp-auto-opt-btn" onclick="mpAutoOptimize()" ${MP.loading?'disabled':''} title="Auto-optimize starting XI, captaincy and bench for GW${w.gw} using VORTEX xPts">⚡ Optimize</button><span class="mp-plan-share-slot"></span><div class="mp-view-seg" role="group" aria-label="Squad view"><button type="button" class="btn ${!MP.pitchList?'primary':''}" onclick="MP.pitchList=false;renderManualPlan()" aria-pressed="${!MP.pitchList}" title="Pitch view">▦</button><button type="button" class="btn ${MP.pitchList?'primary':''}" onclick="MP.pitchList=true;renderManualPlan()" aria-pressed="${MP.pitchList}" title="List view">☰</button></div></div></div>''',
    )

    # Replace strip + source bar with crisp 4K GW strip & status ribbon.
    start = page.index('<div class="mp-strip">', page.index("function renderManualPlan(){"))
    end = page.index('<div class="mp-grid">', start)
    page = page[:start] + "${mpOutlook()}" + page[end:]

    # Remove floating club crests from Plan pitch portraits and match Home pitch markings & bench structure.
    once(
        '<div class="mp-portrait">${imgTag(p,\'mp-photo\')}${badgeTag(p)}',
        '<div class="mp-portrait">${imgTag(p,\'mp-photo\')}',
    )
    once(
        '<div class="mp-pitchbrand"><img src="/logo-icon.png" alt=""> VORTEX <span>GW${w.gw}</span></div>',
        '<div class="mp-pitchbrand"><span class="mp-brand-pill"><img src="/logo-icon.png" alt="VORTEX"> <span>FPL VORTEX</span></span><span class="mp-brand-pill mp-brand-gw">GW${w.gw} · ${esc(mpActiveDraftName())}</span></div>',
    )
    once(
        '<div class="mp-field">${[\'GK\',\'DEF\',\'MID\',\'FWD\'].map(pos=>`<div class="mp-line">${grp(pos).map(p=>mpCard(p,w)).join(\'\')}</div>`).join(\'\')}</div><div class="mp-bench">${w.bench.map((id,i)=>mpCard(by[id],w,i)).join(\'\')}</div>',
        '<div class="mp-field"><div class="centreCircle"></div><div class="boxTop"></div><div class="goalTop"></div><div class="mp-lines">${[\'GK\',\'DEF\',\'MID\',\'FWD\'].map(pos=>`<div class="mp-line">${grp(pos).map(p=>mpCard(p,w)).join(\'\')}</div>`).join(\'\')}</div></div><div class="mp-bench"><h3 class="vxHomeBench">Substitutes</h3><div class="mp-benchrow">${w.bench.map((id,i)=>mpCard(by[id],w,i)).join(\'\')}</div></div>',
    )

    # Preserve reset replay transaction with in-app confirmation dialog.
    once(
        "if(!confirm(later?'Clear this week and every later edit?':'Reset the entire manual plan to your Home squad?'))return;",
        "return mpResetDialog(later);}\nfunction mpApplyReset(later=false){",
    )
    once(
        "MP.out=0;MP.subId=0;MP.pos='ALL';mpChange(d=>{if(later){let gw=MP.weeks[MP.wi].gw;Object.keys(d.steps).filter(k=>+k>=gw).forEach(k=>delete d.steps[k])}else d.steps={}})",
        "MP.out=0;MP.subId=0;MP.pos='ALL';MP.team='ALL';return mpChange(d=>{if(later){let gw=MP.weeks[MP.wi].gw;Object.keys(d.steps).filter(k=>+k>=gw).forEach(k=>delete d.steps[k])}else d.steps={}})",
    )

    # Upgrade right-hand market panel controls (Tabs, Search + Reset, Pos pills + Teams dropdown + Within Budget, Sliders).
    mkt_start = page.index('<div class="mp-controls">${[[\'players\',\'Players\']', page.index("function renderManualPlan(){"))
    mkt_end = page.index('<div class="mp-tablewrap">', mkt_start)
    new_mkt_controls = (
        '<div class="mp-controls mp-market-tabs">${[[\'players\',\'Players\'],[\'market\',\'Price Changes\'],[\'injuries\',\'Injuries\']].map(([k,l])=>`<button type="button" class="mp-tabbtn ${MP.tab===k?\'primary\':\'\'}" onclick="MP.tab=\'${k}\';MP.page=0;renderManualPlan()">${l}</button>`).join(\'\')}</div>'
        '<div class="mp-controls mp-search-row"><input class="input mp-search" placeholder="Search players..." value="${esc(MP.q)}" oninput="mpFilter(\'q\',this.value)"><button type="button" class="btn mp-reset-btn" onclick="mpResetMarketFilters()">Reset</button></div>'
        '<div class="mp-controls mp-filter-bar"><div class="mp-pos-seg">${[\'ALL\',\'GK\',\'DEF\',\'MID\',\'FWD\'].map(p=>`<button type="button" class="btn ${MP.pos===p?\'primary\':\'\'}" ${out&&p!==out.position?\'disabled\':\'\'} onclick="MP.pos=\'${p}\';MP.page=0;renderManualPlan()">${p===\'ALL\'?\'All\':p}</button>`).join(\'\')}</div>${mpTeamSelect()}<label class="mp-budgettoggle ${out?\'is-active\':\'\'}" title="Filter to players affordable with bank + sale value"><input type="checkbox" ${MP.withinBudget?\'checked\':\'\'} ${!out?\'disabled\':\'\'} onchange="mpFilter(\'withinBudget\',this.checked)"> Within budget</label></div>'
        '<div class="mp-filters"><label><span>Max Ownership: <b class="mp-filter-val">${MP.maxOwn}%</b></span><input type="range" min="0" max="100" value="${MP.maxOwn}" oninput="this.previousElementSibling.querySelector(\'b\').textContent=this.value+\'%\';mpFilter(\'maxOwn\',+this.value)"></label><label><span>Max Price: <b class="mp-filter-val">${money(MP.maxPrice)}</b></span><input type="range" min="40" max="165" value="${Math.min(165,MP.maxPrice)}" oninput="this.previousElementSibling.querySelector(\'b\').textContent=money(+this.value);mpFilter(\'maxPrice\',+this.value>=165?200:+this.value)"></label></div>'
        '<p class="mp-notice">${out?`<span>Pick replacement for <b>${esc(out.name)}</b> (${esc(out.position)}) · Budget <b class="${mpAvailable(w,out)<0?\'mp-danger\':\'mp-positive\'}">${money(mpAvailable(w,out))}</b></span>`:MP.tab===\'market\'?\'Live VORTEX price-change watch ranked by transfer velocity.\':MP.tab===\'injuries\'?\'Flagged, doubtful, injured and suspended FPL players.\':\'\'}</p>'
    )
    page = page[:mkt_start] + new_mkt_controls + page[mkt_end:]

    # Extend mpDrawMarket with Teams filter + Price Changes & Injuries filtering while keeping existing base filter chain.
    start = page.index("function mpDrawMarket(){")
    end = page.index("function renderManualPlan(){", start)
    old_market = page[start:end]
    marker = ";let val=p=>"
    if old_market.count(marker) != 1:
        raise RuntimeError("Plan candidate filter anchor changed")
    filter_head = old_market.split(marker)[0]
    filter_head = filter_head.replace(
        "if(MP.tab==='injuries')arr=arr.filter(p=>p.status&&p.status!=='a');",
        "if(MP.team!=='ALL')arr=arr.filter(p=>+p.team_id===+MP.team);if(MP.tab==='injuries')arr=arr.filter(p=>(p.status&&p.status!=='a')||(p.chance!=null&&+p.chance<100)||!!(p.news&&p.news.trim()));",
    )
    page = page[:start] + filter_head + ";mpRenderMarketRows(root,w,out,owned,arr)}\n" + page[end:]

    start = page.index("function mpSort(k){")
    end = page.index("\n", start)
    page = page[:start] + "function mpSort(k){mpMarketSort(k)}" + page[end:]

    start = page.index('<div class="mp-tablewrap"><table class="mp-table"><thead>', page.index("function renderManualPlan(){"))
    end = page.index('<tbody id="mpRows">', start)
    page = (
        page[:start]
        + '<div class="mp-tablewrap mp-market-wrap"><table class="mp-table"><thead id="mpMarketHead">'
        + "${mpMarketHeader(w,out)}</thead>"
        + page[end:]
    )

    # Transfer summary stays with pitch; full-width 5-game FDR panel spans bottom of workspace.
    once("${mpTransferSummary(w)}${mpFixturePanel(w)}", "${mpTransferSummary(w)}")
    once(
        'onclick="mpPage(1)">Next ›</button></div></section></div></div>',
        'onclick="mpPage(1)">Next ›</button></div></section>${mpFixturePanel(w)}</div></div>',
    )

    # Extend Home mode-tab styling to the Plan fixture header only.
    import re
    page = re.sub(
        r"(?m)^(#pitch \.homeMatrix \.matrixModes[^{}]*|#pitch \.homeMatrix \.vxMatrixTab-[a-z]+)(\{)",
        lambda m: m.group(1) + "," + m.group(1).replace("#pitch .homeMatrix", "#manualplan .mp-fixturepanel") + m.group(2),
        page,
    )
    start = page.index("function mpFixturePanel(w){")
    end = page.index("function mpStat(", start)
    page = page[:start] + page[end:]

    page = page.replace("</style></head>", CSS + "\n" + FIXTURE_CSS + "\n" + MARKET_CSS + "\n" + ACTION_CSS + "\n</style></head>", 1)
    return page.replace("</script></body></html>", JS + "\n" + FIXTURE_JS + "\n" + MARKET_JS + "\n" + ACTION_JS + "\n</script></body></html>", 1)


CSS = r'''
#manualplan .mp-pitchslot{position:relative;display:flex;justify-content:center;width:clamp(58px,17.5%,114px);min-width:0}
#manualplan .mp-pitchslot>.mp-person{width:100%;max-width:none}
#manualplan .mp-quick{position:absolute;top:22%;z-index:6;border:1px solid #fff9;border-radius:50%;width:28px;height:28px;display:grid;place-items:center;font-size:19px;line-height:1;font-weight:900;padding:0;cursor:pointer;opacity:0;pointer-events:none;transition:opacity .12s,transform .12s}
#manualplan .mp-quick-out{left:0;background:#e11d48;color:#fff}
#manualplan .mp-quick-switch{right:0;background:#fbbf24;color:#0f172a}
#manualplan .mp-pitchslot:hover .mp-quick,#manualplan .mp-pitchslot:focus-within .mp-quick{opacity:1;pointer-events:auto}
#manualplan .mp-quick:hover{transform:scale(1.08)}
#manualplan .mp-quick:focus-visible{outline:2px solid #fff;outline-offset:2px}
@media(hover:none){#manualplan .mp-quick{display:none}}
@media(max-width:850px){#manualplan .mp-pitchslot{width:18.5%;max-width:110px}}
@media(min-width:1800px){#manualplan .mp-pitchslot{width:18.5%;max-width:132px}}
#mpPopover.mp-pitch-pop{width:min(1160px,calc(100vw - 16px))!important;max-width:calc(100vw - 16px);max-height:calc(100dvh - 16px);overflow-y:auto;overscroll-behavior:contain;padding:clamp(12px,2vw,30px);border-radius:18px;font-size:clamp(17px,1.9vw,28px)}
#mpPopover.mp-pitch-pop .mp-pophead{gap:12px;flex-wrap:wrap;padding-bottom:14px}
#mpPopover.mp-pitch-pop .mp-pophead b{font-size:clamp(22px,2.8vw,42px)!important;min-width:0;overflow-wrap:anywhere}
#mpPopover.mp-pitch-pop .mp-pophead small{font-size:clamp(15px,1.8vw,28px)!important;white-space:normal}
#mpPopover.mp-pitch-pop .mp-pophead .mp-mini{width:clamp(54px,6.5vw,108px);height:clamp(62px,7.5vw,122px);object-fit:contain}
#mpPopover.mp-pitch-pop .mp-close{font-size:clamp(28px,2.8vw,46px);min-width:44px}
#mpPopover.mp-pitch-pop .mp-popstats{font-size:clamp(16px,1.8vw,28px)!important;padding:14px 0;gap:5px}
#mpPopover.mp-pitch-pop .mp-popstats b{font-size:clamp(22px,2.8vw,42px)!important}
#mpPopover.mp-pitch-pop .mp-eight{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;padding:8px 0}
#mpPopover.mp-pitch-pop .mp-eight>div{min-width:0;background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:7px;text-align:center}
#mpPopover.mp-pitch-pop .mp-eight strong{display:block;font-size:clamp(14px,1.5vw,22px);margin-bottom:4px}
#mpPopover.mp-pitch-pop .mp-eight .mp-fx{display:inline-block;font-size:clamp(13px,1.5vw,22px)!important;white-space:normal;padding:5px;max-width:100%}
#mpPopover.mp-pitch-pop .mp-popactions{gap:8px;padding:10px 0;flex-wrap:wrap}
#mpPopover.mp-pitch-pop .mp-popactions button{font-size:clamp(22px,2.6vw,40px);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-width:70px}
#mpPopover.mp-pitch-pop .mp-popactions button small{font-size:clamp(14px,1.5vw,22px)!important}
#mpPopover.mp-pitch-pop .mp-action-icon{height:1.25em;min-width:1.3em;display:grid;place-content:center;line-height:.52}
#mpPopover.mp-pitch-pop .mp-transfer-icon span:first-child{color:#34d399}
#mpPopover.mp-pitch-pop .mp-transfer-icon span:last-child{color:#fb7185}
#mpPopover.mp-pitch-pop .mp-switch-icon{color:#fbbf24}
#mpPopover.mp-pitch-pop .mp-transfer-badge,#mpPopover.mp-pitch-pop .mp-switch-badge{padding:5px 10px;border-radius:6px;font-weight:900}
#mpPopover.mp-pitch-pop .mp-transfer-badge{background:#059669;color:#fff}
#mpPopover.mp-pitch-pop .mp-switch-badge{background:#fbbf24;color:#0f172a}
#mpPopover.mp-pitch-pop .mp-poplink{font-size:clamp(16px,1.8vw,26px)!important;padding:10px 5px}
#manualplan .mp-transfer-summary{height:auto!important;max-height:none!important;overflow:visible!important}
#manualplan .mp-transfer-pills{display:flex;flex-wrap:wrap;gap:8px;padding:5px 0;align-items:flex-start}
#manualplan .mp-transfer-summary .mp-transfer-row{display:flex;flex-wrap:nowrap;align-items:center;justify-content:flex-start;gap:7px;border:1px solid var(--line);background:var(--panel2);border-radius:12px;min-height:42px;padding:6px 10px;max-width:100%;width:max-content;height:auto;box-sizing:border-box}
#manualplan .mp-transfer-row .mp-transfer-out,#manualplan .mp-transfer-row .mp-transfer-in{display:inline-flex;align-items:baseline;gap:4px;white-space:nowrap;flex:0 0 auto}
#manualplan .mp-transfer-row .mp-transfer-price{display:inline;flex:none}
#manualplan .mp-transfer-row>span[aria-hidden],#manualplan .mp-transfer-row .mp-transfer-reset{flex:none}
#manualplan .mp-transfer-pills{container-type:inline-size}
#manualplan .mp-transfer-row.mp-transfer-narrow{width:100%;flex-wrap:wrap;gap:4px 7px}
#manualplan .mp-transfer-row.mp-transfer-narrow .mp-transfer-out,#manualplan .mp-transfer-row.mp-transfer-narrow .mp-transfer-in{max-width:100%;white-space:normal;flex-wrap:wrap;overflow-wrap:anywhere}
#manualplan .mp-transfer-row.mp-transfer-narrow .mp-transfer-reset{margin-left:auto}
#manualplan .mp-transfer-row .mp-transfer-out{color:#fb7185;font-weight:800}
#manualplan .mp-transfer-row .mp-transfer-in{color:#34d399;font-weight:800}
#manualplan .mp-transfer-row .mp-transfer-price{color:var(--muted);font-weight:700;white-space:nowrap}
#manualplan .mp-transfer-row .mp-transfer-reset{background:none;border:0;color:var(--muted);font-size:20px;font-weight:800;min-width:28px;min-height:28px;cursor:pointer}
@media(max-width:600px){#mpPopover.mp-pitch-pop .mp-eight{grid-template-columns:repeat(2,minmax(0,1fr))}#mpPopover.mp-pitch-pop .mp-popactions button{min-width:58px}#manualplan .mp-transfer-summary .mp-transfer-row{border-radius:9px;gap:5px}}
'''

JS = r'''
// Reuse original Plan pitch, imagery and swap/transfer logic.
const mpOriginalCard=mpCard,mpOriginalPlayer=mpPlayer;
mpCard=function(p,w,bench=-1){
 const card=mpOriginalCard(p,w,bench);
 if(MP.out===p.id||MP.subId)return card;
 return '<div class="mp-pitchslot">'+card+
 '<button type="button" class="mp-quick mp-quick-out" aria-label="Transfer out '+esc(p.name)+'" onclick="event.stopPropagation();mpReplace('+p.id+')">×</button>'+
 '<button type="button" class="mp-quick mp-quick-switch" aria-label="Switch '+esc(p.name)+'" onclick="event.stopPropagation();mpSwapMenu('+p.id+')">⇄</button></div>'
};
mpPlayer=function(id,pitch=false){
 mpOriginalPlayer(id);
 if(!pitch)return;
 const box=$('#mpPopover'),w=MP.weeks[MP.wi],p=w?.players.find(x=>x.id===id);
 if(!box||!p)return;
 box.classList.add('mp-pitch-pop');
 const fixtures=box.querySelector('.mp-fixtures');
 if(fixtures){
   const grid=document.createElement('div');grid.className='mp-eight';
   for(let i=0;i<8&&w.gw+i<=38;i++){
     const gw=w.gw+i,week=sharedFixtureWeek(p,gw),available=!!week;
     grid.insertAdjacentHTML('beforeend','<div><strong>GW'+gw+'</strong>'+(available?sharedFixtureChip(p,gw):'<span class="mp-fx blank">—</span>')+'</div>')
   }
   fixtures.replaceWith(grid)
 }
 const actions=box.querySelector('.mp-popactions');
 if(actions){
   const swap=actions.querySelector('button[onclick*="mpSwapMenu"]'),transfer=actions.querySelector('button[onclick*="mpReplace"]');
   if(transfer){transfer.classList.remove('mp-danger');transfer.innerHTML='<span class="mp-action-icon mp-transfer-icon" aria-hidden="true"><span>←</span><span>→</span></span><small class="mp-transfer-badge">TRANSFER</small>';actions.insertBefore(transfer,swap||null)}
   if(swap)swap.innerHTML='<span class="mp-action-icon mp-switch-icon" aria-hidden="true">⟳</span><small class="mp-switch-badge">SWITCH</small>'
 }
 box.style.left=Math.max(8,(innerWidth-box.offsetWidth)/2)+'px';
 box.style.top=Math.max(8,(innerHeight-box.offsetHeight)/2)+'px';
 box.querySelector('.mp-close')?.focus({preventScroll:true});
};
function mpTransferChains(w){
 const chains=[];
 for(const [index,m] of w.moves.entries()){
   const prior=chains.find(x=>x.in_id===m.out_id);
   if(prior){prior.in=m.in;prior.in_id=m.in_id;prior.in_price=m.in_price;prior.indices.push(index)}
   else chains.push({...m,indices:[index]})
 }
 return chains
}
function mpUndoTransfer(outId){
 const w=MP.weeks[MP.wi],chain=mpTransferChains(w).find(c=>c.out_id===outId);
 if(!chain)return;
 const ids=new Set(w.moves.filter((m,i)=>chain.indices.includes(i)).map(m=>m.in_id));
 const removed=new Set(chain.indices);
 if(mpChange(d=>{
    const s=d.steps[w.gw];if(!s)throw Error('Transfer no longer exists');
    s.actions=(s.actions||[]).filter((_,i)=>!removed.has(i));
    for(const [g,step] of Object.entries(d.steps)){
      if(+g<w.gw)continue;
      for(const a of step.actions||[]){
        if(ids.has(a.out)||ids.has(a.in))throw Error('GW'+g+': undo the dependent transfer first')
      }
      const replace=x=>ids.has(x)?outId:x;
      if(step.xi)step.xi=step.xi.map(replace);
      if(step.bench)step.bench=step.bench.map(replace);
      if(step.cap!=null)step.cap=replace(step.cap);
      if(step.vice!=null)step.vice=replace(step.vice);
      if(step.switches)mpRemapSwitches(step,replace);
      if(step.sales)for(const id of ids)delete step.sales[id]
    }
 })){
   MP.out=0;MP.subId=0;MP.pos='ALL';MP.team='ALL';MP.page=0;MP.withinBudget=false;renderManualPlan();toast('Transfer reset')
 }
}
function mpFitTransferRows(){
 const root=document.querySelector('#manualplan.active .mp-transfer-pills');if(!root)return;
 for(const row of root.querySelectorAll('.mp-transfer-row')){
   row.classList.remove('mp-transfer-narrow');
   if(row.scrollWidth>row.clientWidth+1)row.classList.add('mp-transfer-narrow')
 }
}
const mpRenderBeforeFit=renderManualPlan;
renderManualPlan=function(){mpRenderBeforeFit();mpFitTransferRows()};
window.addEventListener('resize',mpFitTransferRows);
function mpRecordSwitch(step,out,inp){
 const rows=step.switches||(step.switches=[]),i=rows.findLastIndex(m=>[m.out,m.in].some(id=>id===out||id===inp));
 if(i>=0&&rows[i].out===inp&&rows[i].in===out)rows.splice(i,1);
 else rows.push({out,in:inp})
}
function mpRemapSwitches(step,replace){
 step.switches=step.switches.map(m=>({out:replace(m.out),in:replace(m.in)})).filter(m=>m.out!==m.in)
}
function mpUndoSwitch(i){
 const w=MP.weeks[MP.wi],rows=MP.draft.steps[w.gw]?.switches||[],m=rows[i];
 if(!m)return;
 if(rows.slice(i+1).some(x=>[x.out,x.in].some(id=>id===m.out||id===m.in)))return toast('Undo the dependent switch first');
 if(!w.star.includes(m.in)||!w.bench.includes(m.out)||!mpLegalSwap(m.in,m.out,w))return toast('Undo dependent lineup changes first');
 mpSwap(m.in,m.out)
}
function mpMoveRow(m,kind,index){
 const transfer=kind==='transfer',label=transfer?'Undo transfer ':'Undo switch ';
 return '<div class="mp-transfer-row" data-mp-move="'+kind+'"><span class="mp-transfer-out">'+esc(m.out)+(transfer?' <span class="mp-transfer-price">'+money(m.out_price)+'</span>':'')+'</span><span aria-hidden="true">→</span><span class="mp-transfer-in">'+esc(m.in)+(transfer?' <span class="mp-transfer-price">'+money(m.in_price)+'</span>':'')+'</span><button type="button" class="mp-transfer-reset" aria-label="'+label+esc(m.out)+' to '+esc(m.in)+'" onclick="'+(transfer?'mpUndoTransfer('+m.out_id+')':'mpUndoSwitch('+index+')')+'">×</button></div>'
}
mpTransferSummary=function(w){
 const chains=mpTransferChains(w),step=MP.draft.steps[w.gw]||{},by=Object.fromEntries(w.players.map(p=>[p.id,p])),switches=(step.switches||[]).map((m,i)=>by[m.out]&&by[m.in]?mpMoveRow({out:by[m.out].name,in:by[m.in].name},'switch',i):'').join(''),changes=[step.xi&&!switches?'Lineup updated':'',step.cap!=null||step.vice!=null?'Captaincy updated':'',w.chip?CHIP_NAMES[w.chip]:''].filter(Boolean);
 const rows=chains.map(m=>mpMoveRow(m,'transfer')).join('')+switches;
 return '<section class="mp-moves mp-transfer-summary" aria-live="polite"><div class="mp-transfer-heading"><b>GW'+w.gw+' TRANSFERS &amp; SWITCHES</b><span class="'+(w.hits?'mp-hit':'mp-positive')+'">'+w.remainingFt+' FT left · '+w.nextFt+' next GW'+(w.hits?' · −'+4*w.hits+' pts':'')+'</span></div>'+
 (rows?'<div class="mp-transfer-pills">'+rows+'</div>':'<div class="mp-roll">'+(MP.out?'Replacement pending':w.chip==='WC'||w.chip==='FH'?'No transfers yet · chip active':'No transfers / roll')+'</div>')+
 (changes.length?'<small class="mp-plan-changes">'+esc(changes.join(' · '))+'</small>':'')+(w.chip==='FH'?'<small>Free Hit squad reverts next week.</small>':'')+'</section>'
};
document.addEventListener('click',e=>{
 if(!(e.target instanceof Element)||e.target.closest('.mp-infobtn'))return;
 const row=e.target.closest('#manualplan.active #mpRows tr[data-mp-buy]');
 if(!row||!MP.out)return;
 e.preventDefault();e.stopImmediatePropagation();
 const id=Number(row.dataset.mpBuy);
 if(Number.isSafeInteger(id)&&id>0)mpBuy(id)
},true);
'''


FIXTURE_CSS = r'''
#manualplan .mp-horizon-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:2px 0 8px;padding:8px 12px;border-radius:12px;background:var(--panel);border:1px solid var(--line)}
#manualplan .mp-horizon{display:flex;align-items:center;gap:12px;flex-wrap:wrap;color:var(--muted);font-size:13px;font-weight:600}
#manualplan .mp-horizon b{color:var(--text);font-weight:800}
#manualplan .mp-horizon strong{font-size:17px;color:var(--green,#10b981);font-weight:800}
#manualplan .mp-source-pill{font-size:12px;color:var(--muted);font-weight:600}
#manualplan .mp-shell .mp-strip{display:flex;gap:8px;padding:4px 2px 10px;scrollbar-width:thin;overflow-x:auto}
#manualplan .mp-shell .mp-strip button{flex:1 0 112px;min-width:108px;padding:10px 10px 9px;gap:5px;text-align:center;border-radius:12px;border:1px solid var(--line);background:var(--panel);color:var(--text);font-variant-numeric:tabular-nums;cursor:pointer;transition:transform .12s,border-color .15s,box-shadow .15s}
#manualplan .mp-shell .mp-strip button:hover{transform:translateY(-1px);border-color:var(--cyan,#38bdf8)}
#manualplan .mp-shell .mp-strip .mp-strip-top{display:flex;align-items:center;justify-content:center;gap:5px;font-size:13px;font-weight:800}
#manualplan .mp-shell .mp-strip .mp-strip-sub{display:flex;align-items:center;justify-content:center;gap:5px;font-size:13px;font-weight:700;color:var(--muted)}
#manualplan .mp-shell .mp-strip .mp-strip-xp{color:var(--green,#10b981);font-weight:850}
#manualplan .mp-shell .mp-strip .mp-strip-chip{padding:1px 5px;border-radius:5px;font-size:10px;font-weight:900;background:#10b98126;color:#10b981;border:1px solid #10b98166}
#manualplan .mp-shell .mp-strip .mp-strip-dot{width:7px;height:7px;border-radius:50%;background:#10b981;display:inline-block}
#manualplan .mp-shell .mp-strip .mp-strip-dot.has-hit{background:#ef4444}
#manualplan .mp-shell .mp-strip .mp-strip-dot.has-move{background:#38bdf8}
#manualplan .mp-shell .mp-strip button.on{border:2px solid #10b981;box-shadow:0 0 0 1px #10b98144,0 6px 18px #10b98122;background:linear-gradient(180deg,color-mix(in srgb,#10b981 14%,var(--panel)),var(--panel))}
#manualplan .mp-shell .mp-strip button.on .mp-strip-top{color:#10b981}
#manualplan .mp-meter{display:block;height:3px;border-radius:4px;background:var(--line);overflow:hidden}
#manualplan .mp-meter i{display:block;height:100%;background:#10b981;border-radius:inherit}
#manualplan .mp-person{container-type:inline-size}
#manualplan .mp-person .mp-name{white-space:normal;overflow-wrap:anywhere;line-height:1.14;display:grid;place-items:center;min-height:1.7em;font-size:clamp(11px,13.5cqi,14px);font-weight:800;border-radius:6px 6px 0 0}
#manualplan .mp-cardweek{display:flex;overflow:hidden;border-radius:0 0 6px 6px;border-top:1px solid #0002}
#manualplan .mp-cardweek .mp-fx{flex:1;min-width:0;border-radius:0;padding:3px 2px;line-height:1.15;font-size:clamp(10px,12.5cqi,13px);font-weight:800;background:#e2e8f0;color:#0f172a}
#manualplan .mp-cardweek .easy{background:#10b981;color:#fff}
#manualplan .mp-cardweek .neutral{background:#e2e8f0;color:#0f172a}
#manualplan .mp-cardweek .hard{background:#e11d48;color:#fff}
#manualplan .mp-cardweek.multi .mp-fx{font-size:clamp(8.5px,10cqi,11px);white-space:normal}
#manualplan .mp-grid>.mp-fixturepanel{grid-column:1/-1;min-width:0;width:100%;margin:0;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-sizing:border-box;overflow:hidden}
#manualplan .mp-fixturepanel .mp-sectionbar{display:flex;align-items:center;justify-content:flex-start;flex-wrap:wrap;gap:10px;padding:10px 14px;border-bottom:1px solid var(--line)}
#manualplan .mp-fixturepanel .mp-sectionbar h3{flex:none;white-space:nowrap;margin:0;font-size:16px;font-weight:800}
#manualplan .mp-fixturepanel .mp-fx-sub{font-size:12px;color:var(--muted);font-weight:600}
#manualplan .mp-fixturepanel .matrixModes{margin:0!important;flex:0 1 auto}
#manualplan .mp-fixturepanel .mp-sectionbar>.vxShareButton{margin-left:auto}
#manualplan .mp-range{display:flex;align-items:center;flex-wrap:wrap;gap:8px;padding:8px 14px;border-bottom:1px solid var(--line)}
#manualplan .mp-range label{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:750;color:var(--text)!important;background:var(--panel2);border:1px solid var(--line);padding:4px 8px;border-radius:8px}
#manualplan .mp-range select{width:auto;min-height:32px;font-size:13px;font-weight:700;padding:2px 6px}
#manualplan .mp-range-status{padding:6px 14px;color:var(--muted);font-size:12px}
#manualplan .mp-fixturewrap{width:100%;max-width:100%;max-height:none!important;overflow-x:auto!important;overflow-y:visible!important;touch-action:auto;padding:4px 8px 8px;box-sizing:border-box}
#manualplan .mp-fixturewrap table{width:100%!important;min-width:calc(140px + var(--mp-fx-weeks,5)*90px)!important;max-width:none;table-layout:fixed!important;border-spacing:0 2px!important}
#manualplan .mp-fixturewrap col.mp-fx-name{width:104px}
#manualplan .mp-fixturewrap col.mp-fx-avg{width:68px}
#manualplan .mp-fixturewrap th,#manualplan .mp-fixturewrap td{box-sizing:border-box;position:static!important;white-space:normal;min-width:0!important;max-width:none!important;overflow-wrap:anywhere;padding:2px 3px!important}
#manualplan .mp-fixturewrap th:first-child,#manualplan .mp-fixturewrap td:first-child{width:104px;min-width:104px!important;text-align:left;box-shadow:none}
#manualplan .mp-fixturewrap .matrixCell{box-sizing:border-box;min-width:0!important;max-width:100%;min-height:34px!important;padding:3px 4px!important;gap:1px!important;white-space:nowrap!important;overflow:visible!important;display:flex;flex-direction:column;justify-content:center;align-items:center;border-radius:6px!important}
#manualplan .mp-fixturewrap .matrixCell b{font-size:13px!important;line-height:1.1!important;font-weight:850!important}
#manualplan .mp-fixturewrap .matrixCell small{font-size:10px!important;line-height:1.1!important;white-space:nowrap!important;font-weight:750!important}
#manualplan .mp-fixturewrap .mp-clubname{display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:800}
#manualplan .mp-fixturewrap .mp-clubname img{width:18px;height:18px;object-fit:contain;flex:none}
#manualplan .mp-fixturewrap th button{display:inline-flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:4px;min-height:28px;min-width:24px;padding:2px 4px;white-space:normal;line-height:1.2;font-weight:800;font-size:12px}
#manualplan .mp-fixturewrap th button:focus-visible,#manualplan .mp-range select:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#manualplan .mp-fixturewrap th[aria-sort=ascending],#manualplan .mp-fixturewrap th[aria-sort=descending]{color:var(--cyan)}
#manualplan .mp-fixturewrap .mp-fx-average{font-size:14px;font-weight:850;font-variant-numeric:tabular-nums}
@media(max-width:850px){#manualplan .mp-fixturepanel .mp-sectionbar{gap:6px}#manualplan .mp-fixturepanel .matrixModes .matrixMode{font-size:11px}#manualplan .mp-market .mp-tablewrap{max-height:65dvh}}
@media(min-width:851px){#manualplan .mp-market .mp-tablewrap{max-height:var(--mp-market-height,72vh);overflow:auto}}
'''

FIXTURE_JS = r'''
const mpFxView={scope:"all",key:null,from:0,to:0,mode:'FDR',sort:null,dir:'easy',data:null,pending:false,error:'',observer:null};

function mpOutlook(){
 const weeks=MP.weeks, total=weeks.some(w=>w.net==null)?null:weeks.reduce((sum,w)=>sum+w.net,0);
 const hits=weeks.reduce((sum,w)=>sum+4*w.hits,0);
 const totalMoves=weeks.reduce((sum,w)=>sum+(w.n||0),0);
 const peak=Math.max(1,...weeks.map(w=>w.net||0));
 const src=MP.data?.model?.source||{};
 return `<div class="mp-horizon-bar"><div class="mp-horizon"><b>GW${weeks[0].gw}–${weeks.at(-1).gw} Outlook</b>
 <span><strong>${mpFmt(total)}</strong> net xP</span><span>${totalMoves} move${totalMoves===1?'':'s'}</span><span>${hits?'−'+hits+' pts hits':'0 hit pts'}</span></div>
 <div class="mp-source-pill">${esc(src.fdr_source||'VORTEX canonical FDR')} · ${weeks.length} GWs synced</div></div>
 <div class="mp-strip">${weeks.map((x,i)=>{
   const dotCls=x.hits?'has-hit':x.n?'has-move':'';
   return `<button type="button" class="${i===MP.wi?'on':''}" aria-pressed="${i===MP.wi}" onclick="mpWeek(${i})">
   <span class="mp-strip-top"><b>GW ${x.gw}</b><span class="mp-strip-dot ${dotCls}" aria-hidden="true"></span>${x.chip?'<span class="mp-strip-chip">'+esc(x.chip)+'</span>':''}</span>
   <span class="mp-strip-sub"><span>${x.remainingFt} FT</span><span aria-hidden="true">|</span><span class="mp-strip-xp">${mpFmt(x.net)} xP</span></span>
   <span class="mp-meter" aria-hidden="true"><i style="width:${100*Math.max(0,x.net||0)/peak}%"></i></span>
   </button>`;
 }).join('')}</div>`
}
function mpCompactVenue(markup){return markup.replaceAll(' (H)','[H]').replaceAll(' (A)','[A]')}
function mpCardForecasts(p,w){
 const week=mpMarketWeek(p,w.gw), fixtures=week?.fixtures||[];
 const chips=fixtures.map(f=>{
   const rating=mpNum(f.fdr);
   const tone=rating==null?'':rating<3?'easy':rating>3?'hard':'neutral';
   return '<span class="mp-fx '+tone+'" title="GW'+w.gw+' · FDR '+(rating==null?'—':rating.toFixed(1))+'">'+esc(f.opp_short)+' <span>('+(f.home?'H':'A')+')</span></span>'
 }).join('');
 return '<div class="mp-cardforecasts"><div class="mp-cardweek'+(fixtures.length>1?' multi':'')+'" title="GW'+w.gw+'">'+
   (chips||'<span class="mp-fx blank">'+(week?'Blank':'—')+'</span>')+'</div></div>'
}
function mpRefreshPitchForecasts(){
 const w=MP.weeks[MP.wi];if(!w)return;
 for(const el of document.querySelectorAll('#manualplan.active .mp-pitch [data-mpid] .mp-cardforecasts')){
   const p=w.players.find(x=>+x.id===+el.closest('[data-mpid]').dataset.mpid);
   if(p)el.outerHTML=mpCardForecasts(p,w)
 }
}

// Default to Next 5 Games (first .. first + 4), adjustable via FROM / THROUGH.
function mpFxStart(){return Math.max(1,Math.min(38,Number(MP.data?.gw)||Number(MP.weeks[0]?.gw)||1))}
function mpFxReset(){
 const first=mpFxStart(),key=String(first);
 if(mpFxView.key===key)return;
 Object.assign(mpFxView,{key,from:first,to:Math.min(38,first+4),sort:null,dir:'easy',data:null,pending:false,error:''})
}
function mpFxTeam(id,gws){
 const full=mpFxView.data?.teams?.find(t=>+t.id===+id);
 const shared=state.teamMatrix?.teams?.find(t=>+t.id===+id);
 return {weeks:gws.map(g=>(full||shared)?.weeks?.find(x=>+x.gw===g)||null)}
}
function mpFxAvg(t){
 if(t.weeks.some(w=>!w))return null;
 const valid=t.weeks.flatMap(w=>w.fixtures||[]);
 if(!valid.length||valid.some(f=>mpNum(f.fdr)===null||+f.fdr<1||+f.fdr>5))return null;
 return modeAvg(t,'FDR')
}
function mpFxModeAvg(t,mode){
 if(mode==='FDR')return mpFxAvg(t);
 if(t.weeks.some(w=>!w))return null;
 const fs=t.weeks.flatMap(w=>w.fixtures||[]),field=mode==='XG'?'xg':'cs_pct';
 if(!fs.length||fs.some(f=>mpNum(f[field])===null))return null;
 return modeAvg(t,mode)
}
function mpFxValue(t,sort){
 const mode=mpFxView.mode;
 if(sort==='avg')return mpFxModeAvg(t,mode);
 const week=t.weeks.find(w=>w&&+w.gw===+sort),field=mode==='FDR'?'fdr':mode==='XG'?'xg':'cs_pct';
 if(!week?.fixtures?.length||week.fixtures.some(f=>mpNum(f[field])===null))return null;
 return matrixWeekValue({weeks:[week]},mode,sort)
}
function mpFxSetMode(mode){
 if(!['FDR','XG','CS'].includes(mode))return;
 mpFxView.mode=mode;mpFxView.sort=null;mpFxView.dir='easy';mpFxRedraw('mode:'+mode)
}
function mpFxCompare(a,b,sort,dir){
 const av=mpFxValue(a.team,sort),bv=mpFxValue(b.team,sort);
 if(av===null||!Number.isFinite(av))return bv===null||!Number.isFinite(bv)?a.index-b.index:1;
 if(bv===null||!Number.isFinite(bv))return -1;
 const cmp=mpFxView.mode==='FDR'?av-bv:bv-av;
 return (dir==='hard'?-cmp:cmp)||a.index-b.index
}
function mpFxSetRange(key,val){
 const n=Number(val),first=mpFxStart();
 if(!Number.isInteger(n)||n<first||n>38)return;
 if(key==='from'){mpFxView.from=n;mpFxView.to=Math.max(n,mpFxView.to)}
 else if(key==='to'){mpFxView.to=n;mpFxView.from=Math.min(n,mpFxView.from)}
 else return;
 if(mpFxView.sort!=='avg'&&(mpFxView.sort<mpFxView.from||mpFxView.sort>mpFxView.to))mpFxView.sort=null;
 mpFxRedraw(key)
}
function mpFxSort(key){
 if(key!=='avg'&&(!Number.isInteger(key)||key<mpFxView.from||key>mpFxView.to))return;
 if(mpFxView.sort===key)mpFxView.dir=mpFxView.dir==='easy'?'hard':'easy';
 else {mpFxView.sort=key;mpFxView.dir='easy'}
 mpFxRedraw(String(key))
}
function mpFxHeader(key,label,w){
 const active=mpFxView.sort===key,dir=mpFxView.dir,asc=(dir==='easy')===(mpFxView.mode==='FDR'),aria=active?(asc?'ascending':'descending'):'none';
 return '<th scope="col" aria-sort="'+aria+'" class="'+(key===w.gw?'mp-current':'')+'"><button type="button" data-mp-fx-key="'+key+'" onclick="mpFxSort('+(key==='avg'?"'avg'":key)+')">'+label+' <span aria-hidden="true">'+(active?(asc?'↑':'↓'):'↕')+'</span></button></th>'
}
function mpFixturePanel(w){
 mpFxReset();
 const first=mpFxStart(),gws=Array.from({length:mpFxView.to-mpFxView.from+1},(_,i)=>mpFxView.from+i),mode=mpFxView.mode;
 const clubs=mpFxView.data?.teams||state.teamMatrix?.teams||state.catalog?.teams||[];
 const squad=new Set(w.players.map(p=>+p.team_id));
 const badgeMap=new Map((MP.data?.candidates||[]).map(p=>[+p.team_id,p.badge_urls||[]]));
 const scopes=[['all','All clubs'],['squad','My squad'],['other','Outside squad']];
 const filter='<select aria-label="Filter clubs" class="input" data-mp-fx-key="scope" onchange="mpFxView.scope=this.value;mpFxRedraw(this.dataset.mpFxKey)">'+scopes.map(([value,label])=>'<option value="'+value+'" '+(mpFxView.scope===value?'selected':'')+'>'+label+'</option>').join('')+'</select>';
 let rows=clubs.filter(c=>mpFxView.scope==='all'||squad.has(+c.id)===(mpFxView.scope==='squad')).map((club,index)=>({club,index,team:mpFxTeam(club.id,gws)}));
 if(mpFxView.sort!==null)rows.sort((a,b)=>mpFxCompare(a,b,mpFxView.sort,mpFxView.dir));
 else if(mode!=='FDR')rows.sort((a,b)=>mpFxCompare(a,b,'avg','easy'));
 const opts=(selected)=>Array.from({length:39-first},(_,i)=>first+i).map(g=>'<option value="'+g+'" '+(g===selected?'selected':'')+'>GW'+g+'</option>').join('');
 const modes='<div class="matrixModes" role="group" aria-label="Fixture metric">'+[['FDR','FDR'],['XG','Projected Goals'],['CS','Clean Sheet %']].map(([m,label])=>'<button type="button" class="matrixMode vxMatrixTab-'+m.toLowerCase()+(mode===m?' active':'')+'" data-mp-fx-key="mode:'+m+'" aria-pressed="'+(mode===m)+'" onclick="mpFxSetMode(\''+m+'\')">'+label+'</button>').join('')+'</div>';
 const table='<div class="mp-tablewrap mp-fixturewrap teamTable" tabindex="0" aria-label="Fixture difficulty table" style="--mp-fx-weeks:'+gws.length+'"><table class="mp-table" aria-label="Club fixtures GW'+gws[0]+' to GW'+gws.at(-1)+'"><colgroup><col class="mp-fx-name">'+gws.map(()=>'<col>').join('')+'<col class="mp-fx-avg"></colgroup><thead><tr><th scope="col">CLUB</th>'+gws.map(g=>mpFxHeader(g,'GW'+g,w)).join('')+mpFxHeader('avg','AVG',w)+'</tr></thead><tbody>'+rows.map(({club,team})=>{
   const avg=mpFxModeAvg(team,mode);
   const badgeUrl=(badgeMap.get(+club.id)||[])[0]||'';
   const badgeImg=badgeUrl?'<img src="'+esc(badgeUrl)+'" alt="" width="18" height="18" loading="lazy">':'';
   return '<tr data-mp-fx-team="'+club.id+'"><td><span class="mp-clubname" title="'+esc(club.name||club.short_name||'')+'">'+badgeImg+'<span>'+esc(club.short_name||club.name||'—')+'</span></span></td>'+team.weeks.map(week=>'<td>'+(week?mpCompactVenue(matrixCell(week,mode)):'<div class="matrixCell blank" title="Canonical fixture data unavailable">—</div>')+'</td>').join('')+'<td class="mp-fx-average">'+(avg===null?'—':avgText(team,mode))+'</td></tr>'
 }).join('')+'</tbody></table></div>';
 const status=mpFxView.pending?'Loading season fixtures…':mpFxView.error?esc(mpFxView.error)+' <button type="button" class="btn" onclick="mpFxEnsure(true)">Retry fixtures</button>':'';
 return '<section class="mp-fixturepanel"><div class="mp-sectionbar"><h3>Fixture Table · Next '+gws.length+' Games</h3><span class="mp-fx-sub">GW'+gws[0]+'–GW'+gws.at(-1)+'</span>'+modes+'</div><div class="mp-range"><label>FROM <select class="input" data-mp-fx-key="from" onchange="mpFxSetRange(\'from\',this.value)">'+opts(mpFxView.from)+'</select></label><label>THROUGH <select class="input" data-mp-fx-key="to" onchange="mpFxSetRange(\'to\',this.value)">'+opts(mpFxView.to)+'</select></label>'+filter+'</div>'+(status?'<div class="mp-range-status" role="status">'+status+'</div>':'')+table+'</section>'
}
function mpFxRedraw(focusKey){
 const old=document.querySelector('#manualplan .mp-fixturepanel'),w=MP.weeks[MP.wi];if(!old||!w)return;
 const scroll=old.querySelector('.mp-fixturewrap')?.scrollLeft||0;
 old.outerHTML=mpFixturePanel(w);
 const wrap=document.querySelector('#manualplan .mp-fixturewrap');if(wrap)wrap.scrollLeft=scroll;
 if(focusKey!=null)document.querySelector('#manualplan .mp-fixturepanel [data-mp-fx-key="'+focusKey+'"]')?.focus({preventScroll:true});
}
async function mpFxEnsure(force=false){
 if(!MP.data||!MP.weeks.length||!document.querySelector('#manualplan.active'))return;
 mpFxReset();if(mpFxView.pending||(!force&&(mpFxView.data||mpFxView.error)))return;
 const key=mpFxView.key;mpFxView.pending=true;mpFxView.error='';mpFxRedraw();
 try{
   const data=await api('/api/plan-fixture-matrix',{timeout:45000,retries:0});
   if(mpFxView.key!==key)return;
   if(!Array.isArray(data.teams)||!data.teams.length||+data.gw!==+key||data.source!=='VORTEX canonical FDR')throw Error('Fixture source or gameweek changed; refresh Plan.');
   mpFxView.data=data
 }catch(e){if(mpFxView.key===key)mpFxView.error='Season fixtures unavailable; loaded Home data retained.'}
 finally{if(mpFxView.key===key){mpFxView.pending=false;mpFxRedraw();mpRefreshPitchForecasts();mpDrawMarket()}}
}
function mpAlignMarket(){
 const market=document.querySelector('#manualplan.active .mp-market'),mainCol=document.querySelector('#manualplan.active .mp-main'),wrap=market?.querySelector('.mp-tablewrap'),footer=wrap?.nextElementSibling;
 if(!wrap)return;
 if(innerWidth<=850||!mainCol||!footer){market.style.removeProperty('--mp-market-height');return}
 const available=mainCol.getBoundingClientRect().bottom-wrap.getBoundingClientRect().top-footer.getBoundingClientRect().height-8;
 market.style.setProperty('--mp-market-height',Math.max(380,Math.floor(available))+'px')
}
const mpRenderBeforeRange=renderManualPlan;
renderManualPlan=function(){
 mpRenderBeforeRange();mpAlignMarket();
 const mainCol=document.querySelector('#manualplan.active .mp-main');
 if(mpFxView.observer)mpFxView.observer.disconnect();
 if(mainCol&&typeof ResizeObserver!=='undefined'){mpFxView.observer=new ResizeObserver(mpAlignMarket);mpFxView.observer.observe(mainCol)}
 mpFxEnsure()
};
const mpLoadBeforeRange=mpLoad;
mpLoad=async function(){mpFxView.data=null;mpFxView.error='';await mpLoadBeforeRange();mpFxEnsure()};
window.addEventListener('resize',()=>{if(document.querySelector('#manualplan.active'))mpAlignMarket()});
'''


MARKET_CSS = r'''
#manualplan .mp-market-wrap{overflow:auto;scrollbar-width:thin}
#manualplan .mp-market-wrap table{border-spacing:0;width:100%;min-width:100%;table-layout:auto}
#manualplan .mp-market-wrap th,#manualplan .mp-market-wrap td{padding:7px 8px;vertical-align:middle}
#manualplan .mp-market-wrap th{font-size:12px;font-weight:750;letter-spacing:.03em;text-transform:none}
#manualplan .mp-market-wrap th button{padding:3px 2px;display:inline-flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;min-height:26px;font-weight:750;white-space:nowrap}
#manualplan .mp-market-wrap th button small{display:block;font-size:10px;color:var(--muted);font-weight:600}
#manualplan .mp-market-wrap th[aria-sort=ascending] button,#manualplan .mp-market-wrap th[aria-sort=descending] button{color:var(--cyan)}
#manualplan .mp-market-wrap th button:focus-visible{outline:2px solid var(--cyan);outline-offset:-2px}
#manualplan .mp-market-wrap td:first-child{min-width:155px;max-width:210px}
#manualplan .mp-market-wrap .mp-rowname{width:100%;min-width:0;gap:8px;text-align:left;align-items:center}
#manualplan .mp-market-wrap .mp-rowname>span{min-width:0;flex:1}
#manualplan .mp-market-wrap .mp-rowname b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:14px;font-weight:800;line-height:1.25}
#manualplan .mp-market-wrap .mp-rowname small{display:flex;align-items:center;flex-wrap:wrap;gap:4px;white-space:nowrap;font-size:11.5px;color:var(--muted)}
#manualplan .mp-market-wrap .mp-rowname .badge{width:15px;height:15px;object-fit:contain;flex:none}
#manualplan .mp-market-wrap .mp-mini{width:34px;height:38px;border-radius:8px;object-fit:contain;flex:none;background:var(--panel2)}
#manualplan .mp-market-fxstrip{display:inline-flex;align-items:center;gap:3px;flex-wrap:nowrap}
#manualplan .mp-market-fxpill{display:inline-flex;align-items:center;justify-content:center;min-width:34px;height:22px;padding:0 5px;border-radius:5px;font-size:11px;font-weight:800;line-height:1;letter-spacing:.01em;white-space:nowrap}
#manualplan .mp-market-xp{font-size:15px;font-weight:850;font-variant-numeric:tabular-nums;color:var(--text)}
#manualplan .mp-market-pts{font-size:14px;font-weight:750;font-variant-numeric:tabular-nums;color:var(--muted)}
#manualplan .mp-market-price{font-size:14px;font-weight:750;font-variant-numeric:tabular-nums}
#manualplan .mp-market-own{font-size:13.5px;font-weight:650;font-variant-numeric:tabular-nums;color:var(--muted)}
#manualplan .mp-injury-pill{display:inline-flex;align-items:center;padding:1px 6px;border-radius:5px;font-size:10px;font-weight:800;background:#e11d4822;color:#fb7185;border:1px solid #e11d4855}
#manualplan .mp-injury-pill.doubt{background:#f59e0b22;color:#f59e0b;border-color:#f59e0b55}
#manualplan .mp-injury-news{max-width:210px;white-space:normal!important;line-height:1.3;font-size:12.5px;color:var(--text)}
#manualplan .mp-price-fixture{display:inline-block;margin-top:2px}
#manualplan .mp-price-fixture .mp-fx{padding:1px 5px;font-size:10.5px;border-radius:4px}
#manualplan .mp-price-in,#manualplan .mp-market-wrap .mp-price-out{font-size:13px;font-variant-numeric:tabular-nums;font-weight:700}
#manualplan .mp-pressure-cell{min-width:130px;text-align:left!important}
#manualplan .mp-pressure-top{display:flex;align-items:center;justify-content:space-between;gap:6px;font-size:12px;font-weight:800;margin-bottom:4px}
#manualplan .mp-pressure-bar{width:100%;height:7px;border-radius:999px;background:var(--line);overflow:hidden}
#manualplan .mp-pressure-bar i{display:block;height:100%;border-radius:999px}
#manualplan .mp-pressure-top.rise{color:#10b981}
#manualplan .mp-pressure-top.fall{color:#ef4444}
#manualplan .mp-pressure-bar.rise i{background:linear-gradient(90deg,#10b981,#34d399)}
#manualplan .mp-pressure-bar.fall i{background:linear-gradient(90deg,#ef4444,#fb7185)}
#manualplan .mp-pressure-bar.flat i{background:var(--muted)}
#manualplan .mp-cost-delta{display:inline-block;margin-left:4px;padding:1px 5px;border-radius:4px;font-size:10.5px;font-weight:800}
#manualplan .mp-cost-delta.rise{background:#10b98126;color:#10b981}
#manualplan .mp-cost-delta.fall{background:#ef444426;color:#ef4444}
'''

MARKET_JS = r'''
const mpMarketView={key:null,dir:-1,tab:null};
function mpMarketGws(w){return MP.weeks.slice(w.i,w.i+3).map(x=>x.gw)}
function mpMarket5Gws(w){return MP.weeks.slice(w.i,w.i+5).map(x=>x.gw)}
function mpMarketWeek(p,gw){
 const canonical=mpFxTeam(p.team_id,[gw]).weeks[0];
 return canonical||sharedFixtureWeek(p,gw)||null
}
function mpMarketXp(p,gw){return mpProjected(p,gw)}
function mpMarket5Total(p,w){
 const gws=mpMarket5Gws(w);
 const vals=gws.map(g=>mpMarketXp(p,g));
 return vals.every(v=>v!=null)?vals.reduce((a,b)=>a+b,0):null;
}
function mpMarketAverages(p,gws){
 const fdr=mpFxAvg({weeks:gws.map(g=>mpMarketWeek(p,g))});
 const weeks=gws.map(g=>p.weeks?.find(x=>+x.gw===+g));
 const total=weeks.every(Boolean)?mpTotal({...p,weeks}):null;
 return {fdr,xp:total==null||!gws.length?null:total/gws.length}
}
function mpTeamSelect(){
 const map=new Map();
 for(const p of (MP.data?.candidates||[])){
   if(p.team_id&&!map.has(+p.team_id))map.set(+p.team_id,{id:+p.team_id,short:p.team_short||p.team||String(p.team_id),name:p.team||p.team_short||String(p.team_id)});
 }
 const teams=[...map.values()].sort((a,b)=>a.name.localeCompare(b.name));
 return '<select class="input mp-team-select" aria-label="Filter by club" onchange="MP.team=this.value;MP.page=0;mpDrawMarket()"><option value="ALL" '+(MP.team==='ALL'?'selected':'')+'>All Teams</option>'+teams.map(t=>'<option value="'+t.id+'" '+(String(MP.team)===String(t.id)?'selected':'')+'>'+esc(t.name)+' ('+esc(t.short)+')</option>').join('')+'</select>'
}
function mpResetMarketFilters(){
 const out=MP.weeks[MP.wi]?.players.find(p=>p.id===MP.out);
 MP.q='';MP.pos=out?out.position:'ALL';MP.team='ALL';MP.maxPrice=200;MP.maxOwn=100;MP.withinBudget=false;MP.page=0;
 renderManualPlan();
}
function mpMarketDefault(w){
 if(MP.tab==='market')return 'pressure';
 if(MP.tab==='injuries')return 'gw:'+w.gw;
 return 'gw:'+w.gw
}
function mpMarketKeys(w){
 if(MP.tab==='market')return ['name','price','in','out','pressure','gw:'+w.gw];
 if(MP.tab==='injuries')return ['name','news','price','own','gw:'+w.gw];
 return ['name','price','own','gw:'+w.gw,'pts','five']
}
function mpMarketEnsureSort(w){
 const valid=mpMarketKeys(w);
 if(mpMarketView.gw!==w.gw||mpMarketView.tab!==MP.tab||!valid.includes(mpMarketView.key)){
   mpMarketView.gw=w.gw;mpMarketView.tab=MP.tab;mpMarketView.key=mpMarketDefault(w);mpMarketView.dir=-1
 }
}
function mpMarketSort(key){
 const w=MP.weeks[MP.wi];if(!w||!mpMarketKeys(w).includes(key))return;
 mpMarketEnsureSort(w);
 if(mpMarketView.key===key)mpMarketView.dir*=-1;
 else {mpMarketView.key=key;mpMarketView.dir=key==='name'||key==='news'?1:-1}
 MP.page=0;mpDrawMarket();
 document.querySelector('#mpMarketHead [data-mp-sort="'+key+'"]')?.focus({preventScroll:true})
}
function mpMarketTh(key,label,sub=''){
 const active=mpMarketView.key===key,dir=mpMarketView.dir;
 return '<th scope="col" aria-sort="'+(active?(dir<0?'descending':'ascending'):'none')+'"><button type="button" data-mp-sort="'+key+'" onclick="mpSort(\''+key+'\')">'+label+' '+(active?(dir<0?'▾':'▴'):'⇅')+(sub?'<small>'+sub+'</small>':'')+'</button></th>'
}
function mpMarketHeader(w,out){
 mpMarketEnsureSort(w);
 const gws=mpMarketGws(w),fxSub=gws.length?'GW '+gws[0]+'–'+gws.at(-1):'';
 if(MP.tab==='market'){
   return '<tr>'+mpMarketTh('name','Name')+mpMarketTh('price','Price')+mpMarketTh('in','IN')+mpMarketTh('out','OUT')+mpMarketTh('pressure','Price Pressure')+mpMarketTh('gw:'+w.gw,'xP','GW '+w.gw)+'</tr>';
 }
 if(MP.tab==='injuries'){
   return '<tr>'+mpMarketTh('name','Name')+mpMarketTh('news','Status / News')+'<th>Fixtures<small>'+esc(fxSub)+'</small></th>'+mpMarketTh('own','Own%')+mpMarketTh('gw:'+w.gw,'xP','GW '+w.gw)+'</tr>';
 }
 return '<tr>'+mpMarketTh('name','Name')+'<th>Fixtures<small>'+esc(fxSub)+'</small></th>'+mpMarketTh('price','Price')+mpMarketTh('own','Own%')+mpMarketTh('gw:'+w.gw,'xP','GW '+w.gw)+mpMarketTh('pts','Pts')+mpMarketTh('five','5GW','xP')+'</tr>';
}
function mpMarketValue(p,w,key){
 if(key.startsWith('gw:'))return mpMarketXp(p,+key.slice(3));
 if(key==='five')return mpMarket5Total(p,w);
 if(key==='pts')return mpNum(p.total_points);
 if(key==='price')return mpNum(p.price_tenths);
 if(key==='own')return mpNum(p.selected_by_percent);
 if(key==='in')return mpNum(p.transfers_in_event);
 if(key==='out')return mpNum(p.transfers_out_event);
 if(key==='pressure'){
   const s=mpNum(p.price_pressure?.score);
   if(s!=null)return Math.abs(s);
   const net=(mpNum(p.transfers_in_event)||0)-(mpNum(p.transfers_out_event)||0);
   return Math.abs(net);
 }
 if(key==='news')return String(p.news||p.status||'');
 return String(p.name||'')
}
function mpMarketFixtureStrip(p,w){
 const gws=mpMarketGws(w);
 return '<div class="mp-market-fxstrip">'+gws.map(gw=>{
   const week=mpMarketWeek(p,gw),fs=week?.fixtures||[];
   if(!fs.length)return '<span class="mp-market-fxpill blank">—</span>';
   return fs.map(f=>{
     const r=vortexMetricRound(f.fdr,1);
     const label=f.home?String(f.opp_short||'').toUpperCase():String(f.opp_short||'').toLowerCase();
     return '<span class="mp-market-fxpill vortex-fdr '+fdrClassVal(r)+'" title="GW'+gw+' · '+esc(f.opp_short)+' ('+(f.home?'H':'A')+') · FDR '+(r==null?'—':r.toFixed(1))+'">'+esc(label)+'</span>';
   }).join('');
 }).join('')+'</div>';
}
function mpMarketIdentity(p,w,out){
 const isFlag=p.status&&p.status!=='a';
 const badgeUrl=(p.badge_urls||[])[0]||'';
 const badgeImg=badgeUrl?'<img class="badge" src="'+esc(badgeUrl)+'" alt="" loading="lazy">':'';
 const flagBadge=isFlag?'<span class="mp-injury-pill '+(p.chance!=null&&+p.chance>=50?'doubt':'')+'" title="'+esc(p.news||'Flagged')+'">'+(p.chance!=null&&+p.chance<100?esc(p.chance)+'%':p.status==='i'?'INJ':p.status==='s'?'SUSP':'FLAG')+'</span>':'';
 const select=out?'':' onclick="event.stopPropagation();mpProfile('+p.id+',\'plan\')"';
 const fixture=MP.tab==='market'?'<span class="mp-price-fixture">'+sharedFixtureChip(p,w.gw)+'</span>':'';
 return '<td><button type="button" class="mp-rowname mp-profilelink"'+select+'>'+imgTag(p,'mp-mini')+'<span><b>'+esc(p.name)+'</b><small>'+badgeImg+esc(p.team_short)+' · '+esc(p.position)+(flagBadge?' '+flagBadge:'')+'</small>'+fixture+'</span></button>'+
 (out?'<button type="button" class="mp-infobtn" aria-label="View '+esc(p.name)+' profile" onclick="event.stopPropagation();mpProfile('+p.id+')">ⓘ</button>':'')+'</td>'
}
function mpPriceCells(p,w){
 const ins=mpNum(p.transfers_in_event),outs=mpNum(p.transfers_out_event);
 const pp=p.price_pressure||{};
 const rawScore=mpNum(pp.score);
 const score=rawScore!=null?rawScore:((ins!=null&&outs!=null)?Math.max(-150,Math.min(150,100*(ins-outs)/Math.max(2200,Math.max(0.1,mpNum(p.selected_by_percent)||0.1)*1250))):0);
 const delta=mpNum(pp.cost_change_event);
 const tone=score>=10?'rise':score<=-10?'fall':'flat';
 const pct=Math.min(100,Math.round(Math.abs(score)));
 const label=pp.label||(score>=90?'HOT RISE':score>=40?'RISE WATCH':score<=-90?'HOT FALL':score<=-40?'FALL WATCH':'STABLE');
 const dBadge=delta!=null&&delta!==0?'<span class="mp-cost-delta '+(delta>0?'rise':'fall')+'">'+(delta>0?'+':'−')+'£'+Math.abs(delta).toFixed(1)+'m</span>':'';
 return '<td class="mp-market-price">'+money(p.price_tenths)+dBadge+'</td>'+
 '<td class="mp-price-in">'+(ins==null?'—':homeK(ins))+'</td>'+
 '<td class="mp-price-out">'+(outs==null?'—':homeK(outs))+'</td>'+
 '<td class="mp-pressure-cell"><div class="mp-pressure-top '+tone+'"><span>'+esc(label)+'</span><span>'+(score>=0?'+':'')+score.toFixed(0)+'%</span></div><div class="mp-pressure-bar '+tone+'"><i style="width:'+pct+'%"></i></div></td>'+
 '<td class="mp-market-xp">'+mpFmt(mpMarketXp(p,w.gw))+'</td>'
}
function mpRenderMarketRows(root,w,out,owned,arr){
 mpMarketEnsureSort(w);const key=mpMarketView.key,dir=mpMarketView.dir;
 const vals=new Map(arr.map(p=>[p.id,mpMarketValue(p,w,key)]));
 arr.sort((a,b)=>{const x=vals.get(a.id),y=vals.get(b.id);if(x==null)return y==null?0:1;if(y==null)return -1;return dir*(typeof x==='string'?x.localeCompare(y):x-y)});
 const pageSize=40,pages=Math.max(1,Math.ceil(arr.length/pageSize));MP.page=Math.min(MP.page,pages-1);
 const head=$('#mpMarketHead');if(head)head.innerHTML=mpMarketHeader(w,out);
 const ncols=MP.tab==='market'?6:MP.tab==='injuries'?5:7;
 root.innerHTML=arr.slice(MP.page*pageSize,MP.page*pageSize+pageSize).map(p=>{
   const row='<tr data-mp-market-id="'+p.id+'" '+(out?'data-mp-buy="'+p.id+'"':'')+' class="'+(out&&p.price_tenths>mpAvailable(w,out)?'mp-overprice':'')+(owned.has(p.id)?' mp-owned-row':'')+'">'+mpMarketIdentity(p,w,out);
   if(MP.tab==='market')return row+mpPriceCells(p,w)+'</tr>';
   if(MP.tab==='injuries')return row+'<td class="mp-injury-news">'+esc(p.news||p.status||'Flagged')+'</td><td>'+mpMarketFixtureStrip(p,w)+'</td><td class="mp-market-own">'+esc(p.selected_by_percent??'—')+'%</td><td class="mp-market-xp">'+mpFmt(mpMarketXp(p,w.gw))+'</td></tr>';
   return row+'<td>'+mpMarketFixtureStrip(p,w)+'</td><td class="mp-market-price">'+money(p.price_tenths)+'</td><td class="mp-market-own">'+esc(p.selected_by_percent??'—')+'%</td><td class="mp-market-xp">'+mpFmt(mpMarketXp(p,w.gw))+'</td><td class="mp-market-pts">'+(mpNum(p.total_points)??'—')+'</td><td class="mp-market-pts">'+mpFmt(mpMarket5Total(p,w))+'</td></tr>';
 }).join('')||'<tr><td colspan="'+ncols+'">No matching players. Reset filters or broaden your search.</td></tr>';
 $('#mpCount').textContent=arr.length+' players · Page '+(MP.page+1)+' of '+pages;
 $('#mpPrev').disabled=MP.page===0;$('#mpNext').disabled=MP.page>=pages-1
}
'''


ACTION_CSS = r'''
#manualplan .mp-topbar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;padding:10px 14px;margin-bottom:10px;border-radius:14px;background:var(--panel);border:1px solid var(--line)}
#manualplan .mp-topbar-left{display:flex;align-items:center;flex-wrap:wrap;gap:8px;min-width:0}
#manualplan .mp-topbar-right{display:flex;align-items:center;flex-wrap:wrap;gap:6px}
#manualplan .mp-crumb{display:inline-flex;align-items:center;gap:6px;font-size:15px;font-weight:800;color:var(--text)}
#manualplan .mp-crumb .mp-home-back{min-height:34px;padding:5px 10px;font-size:13px;font-weight:750}
#manualplan .mp-mgr-pill{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:750;background:var(--panel2);border:1px solid var(--line);color:var(--muted)}
#manualplan .mp-mgr-pill b{color:var(--text)}
#manualplan .mp-draft-tabs{display:inline-flex;align-items:center;flex-wrap:wrap;gap:5px;padding:3px;border-radius:10px;background:var(--panel2);border:1px solid var(--line)}
#manualplan .mp-draft-pill{display:inline-flex;align-items:center;gap:3px;border-radius:8px;padding:2px;transition:background .15s}
#manualplan .mp-draft-pill.active{background:var(--panel);box-shadow:0 1px 4px #0002;border:1px solid #38bdf866}
#manualplan .mp-draft-btn{background:transparent;border:0;color:var(--muted);font-size:13px;font-weight:750;padding:5px 9px;border-radius:6px;cursor:pointer;white-space:nowrap}
#manualplan .mp-draft-pill.active .mp-draft-btn{color:var(--text);font-weight:850}
#manualplan .mp-draft-edit{background:transparent;border:0;color:var(--muted);font-size:12px;padding:4px 5px;border-radius:5px;cursor:pointer;line-height:1}
#manualplan .mp-draft-edit:hover{color:var(--cyan)}
#manualplan .mp-draft-rename-form{display:inline-flex;align-items:center;gap:4px;padding:2px 4px}
#manualplan .mp-draft-rename-input{width:130px;min-height:28px;padding:2px 7px;font-size:13px;font-weight:750;border-radius:6px;border:1px solid var(--cyan);background:var(--panel);color:var(--text)}
#manualplan .mp-saved-tag{font-size:11.5px;color:#10b981;font-weight:750;padding:0 4px;white-space:nowrap}
#manualplan .mp-save-next{background:#0284c7!important;color:#fff!important;border:1px solid #38bdf8!important}
#manualplan .mp-compare-btn{font-weight:800!important}
#manualplan .mp-week-controls{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:10px 14px;border-bottom:1px solid var(--line)}
#manualplan .mp-gw-nav{display:inline-flex;align-items:center;gap:8px}
#manualplan .mp-gw-nav b{font-size:17px;font-weight:850;color:var(--text);white-space:nowrap}
#manualplan .mp-nav-btn{width:30px;height:30px;border-radius:8px;border:1px solid var(--line);background:var(--panel2);color:var(--text);font-size:18px;font-weight:800;line-height:1;display:grid;place-items:center;cursor:pointer}
#manualplan .mp-nav-btn:disabled{opacity:.35;cursor:not-allowed}
#manualplan .mp-chip-controls{display:inline-flex;align-items:center;gap:5px;flex-wrap:wrap}
#manualplan .mp-chip-btn{min-height:32px;padding:4px 10px;font-size:12.5px;font-weight:800}
#manualplan .mp-view-seg{display:inline-flex;align-items:center;gap:3px;padding:3px;border-radius:9px;background:var(--panel2);border:1px solid var(--line)}
#manualplan .mp-view-seg .btn{min-height:28px;padding:4px 9px;font-size:12.5px;border:0}
#manualplan .mp-plan-actions .mp-history{background:#1d4ed8!important;color:#fff!important;border:1px solid #60a5fa!important;border-radius:8px}
#manualplan .mp-plan-actions .mp-history:disabled{opacity:.4;cursor:not-allowed}
#manualplan .mp-plan-actions .mp-history svg{width:16px;height:16px;flex:none;fill:none;stroke:currentColor;stroke-width:2.3;stroke-linecap:round;stroke-linejoin:round}
#manualplan .mp-main{overflow:visible}
#manualplan .mp-more{position:relative}
#manualplan .mp-more summary{cursor:pointer;border:1px solid var(--line);border-radius:8px;min-width:34px;min-height:34px;display:inline-grid;place-items:center;font-size:20px;line-height:1;list-style:none}
#manualplan .mp-more summary::-webkit-details-marker{display:none}
#manualplan .mp-more .mp-action-menu{position:absolute;z-index:45;top:calc(100% + 6px);right:0;left:auto;min-width:210px;width:max-content;max-width:calc(100vw - 24px);padding:8px;gap:6px;display:grid;background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:0 12px 30px #0006}
#manualplan .mp-more:not([open]) .mp-action-menu{display:none}
#manualplan .mp-action-menu label{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:5px 6px;font-size:13px;font-weight:700}
#manualplan .mp-action-menu .btn{width:100%;justify-content:flex-start}
#mpResetDialog,#mpCompareDialog{width:min(440px,calc(100vw - 24px));max-width:calc(100vw - 24px);box-sizing:border-box;background:var(--panel,#0f172a);color:var(--text,#f1f5f9);border:1px solid var(--line,#334155);border-radius:16px;padding:20px;box-shadow:0 18px 50px #000a;font-family:inherit}
#mpCompareDialog{width:min(1120px,calc(100vw - 24px));max-height:90dvh;overflow:auto;padding:20px 22px}
#mpResetDialog::backdrop,#mpCompareDialog::backdrop{background:#020617b8;backdrop-filter:blur(4px)}
#mpResetDialog h3{font-size:19px;margin:0 0 8px}
#mpResetDialog p{font-size:14px;line-height:1.45;margin:0 0 18px}
#mpResetDialog .mp-dialog-actions{display:flex;justify-content:flex-end;gap:10px}
#mpResetDialog button{min-height:40px;min-width:92px;padding:8px 16px;font-weight:800;border:0;border-radius:8px;cursor:pointer}
#mpResetDialog .mp-reset-cancel{background:#be123c!important;color:#fff!important}
#mpResetDialog .mp-reset-ok{background:#10b981!important;color:#fff!important}
.mp-cmp-head{display:flex;align-items:center;justify-content:space-between;gap:12px;padding-bottom:12px;border-bottom:1px solid var(--line);margin-bottom:14px}
.mp-cmp-head h3{margin:0;font-size:21px;font-weight:850}
.mp-cmp-sub{font-size:13px;color:var(--muted)}
.mp-cmp-cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:16px}
.mp-cmp-card{padding:14px;border-radius:14px;border:1px solid var(--line);background:var(--panel2);display:grid;gap:8px;align-content:start}
.mp-cmp-card.is-best{border-color:#10b981;box-shadow:0 0 0 1px #10b98144}
.mp-cmp-card.is-active{border-color:#38bdf8}
.mp-cmp-cardhead{display:flex;align-items:center;justify-content:space-between;gap:6px}
.mp-cmp-cardhead strong{font-size:16px;font-weight:850}
.mp-cmp-badges{display:flex;gap:4px;flex-wrap:wrap}
.mp-cmp-badge{padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:850;text-transform:uppercase}
.mp-cmp-badge.best{background:#10b98126;color:#10b981;border:1px solid #10b98166}
.mp-cmp-badge.active{background:#0ea5e926;color:#38bdf8;border:1px solid #0ea5e966}
.mp-cmp-big{font-size:28px;font-weight:900;font-variant-numeric:tabular-nums;line-height:1.1}
.mp-cmp-delta{font-size:13px;font-weight:750}
.mp-cmp-delta.up{color:#10b981}.mp-cmp-delta.dn{color:#ef4444}
.mp-cmp-meta{display:grid;grid-template-columns:1fr 1fr;gap:6px;font-size:12.5px;color:var(--muted)}
.mp-cmp-meta b{color:var(--text)}
.mp-cmp-diff{padding-top:8px;border-top:1px solid var(--line);font-size:12px;display:grid;gap:4px}
.mp-cmp-diff .out{color:#fb7185;font-weight:700}.mp-cmp-diff .in{color:#34d399;font-weight:700}
.mp-cmp-tablewrap{overflow:auto;border:1px solid var(--line);border-radius:12px}
.mp-cmp-table{width:100%;border-collapse:collapse;font-size:13px}
.mp-cmp-table th,.mp-cmp-table td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.mp-cmp-table th{background:var(--panel2);font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);position:sticky;top:0}
.mp-cmp-cell-xp{font-size:15px;font-weight:850;font-variant-numeric:tabular-nums}
.mp-cmp-cell-sub{font-size:11.5px;color:var(--muted);margin-top:2px}
@media(max-width:850px){.mp-cmp-cards{grid-template-columns:1fr}}
'''

ACTION_JS = r'''
// Multi-draft store (3 named drafts: Draft 1, Draft 2, Draft 3) synced to active MP.key for Home compatibility.
function mpStoreKey(){
 return 'vortex_manual_drafts_v2:'+String(state.managerId||'manual')+':'+state.squad.map(p=>p.id).sort((a,b)=>a-b).join('-');
}
function mpDefaultDraftObj(id,name,baseDraft){
 return {id,name,gw:MP.data.gw,steps:baseDraft?.steps||{},ft:baseDraft?.ft??plannerWallet().ft,bank:state.bank,savedAt:baseDraft?.savedAt||0};
}
function mpEnsureStore(forceReload=false){
 const sk=mpStoreKey();
 if(!forceReload&&MP.store&&MP.storeKey===sk)return MP.store;
 let raw=storageJson(sk,null);
 const legacy=storageJson(mpKey(),null);
 const defaults={d1:'Draft 1',d2:'Draft 2',d3:'Draft 3'};
 if(!raw||!raw.drafts){
   const d1Base=legacy&&legacy.gw===MP.data.gw?legacy:null;
   raw={
     activeId:'d1',
     drafts:{
       d1:mpDefaultDraftObj('d1',defaults.d1,d1Base),
       d2:mpDefaultDraftObj('d2',defaults.d2,null),
       d3:mpDefaultDraftObj('d3',defaults.d3,null),
     }
   };
 }else{
   for(const [id,label] of Object.entries(defaults)){
     const cur=raw.drafts[id];
     if(!cur||cur.gw!==MP.data.gw){
       raw.drafts[id]=mpDefaultDraftObj(id,cur?.name||label,null);
     }else{
       raw.drafts[id]={...cur,id,name:cur.name||label,bank:state.bank};
     }
   }
   if(!raw.drafts[raw.activeId])raw.activeId='d1';
 }
 MP.store=raw;MP.storeKey=sk;MP.activeDraftId=raw.activeId;
 try{localStorage.setItem(sk,JSON.stringify(raw))}catch(_){}
 return raw;
}
function mpActiveDraftName(){
 return MP.store?.drafts?.[MP.activeDraftId]?.name||'Draft 1';
}

mpSave=function(){
 try{
   if(MP.data){
     const store=mpEnsureStore();
     const id=MP.activeDraftId||store.activeId||'d1';
     const prevName=store.drafts[id]?.name||('Draft '+id.slice(1));
     MP.lastSavedAt=Date.now();
     store.activeId=id;
     store.drafts[id]={...tpClone(MP.draft),id,name:prevName,gw:MP.data.gw,bank:state.bank,savedAt:MP.lastSavedAt};
     localStorage.setItem(MP.storeKey,JSON.stringify(store));
   }
   localStorage.setItem(MP.key,JSON.stringify(MP.draft));
   return true;
 }catch(e){toast('Draft could not be saved: browser storage full');return false}
};

mpRestoreDraft=function(saved){
 const store=mpEnsureStore();
 const id=store.activeId||'d1';
 MP.activeDraftId=id;
 const chosen=store.drafts[id];
 MP.lastSavedAt=chosen?.savedAt||0;
 if(chosen&&chosen.gw===MP.data.gw)return {...tpClone(chosen),bank:state.bank};
 if(saved?.gw===MP.data.gw)return {...saved,bank:state.bank};
 return mpEmpty();
};

function mpSelectDraft(id){
 if(MP.loading||!MP.data)return;
 const store=mpEnsureStore();
 if(!store.drafts[id]||id===MP.activeDraftId)return;
 mpSave();
 MP.activeDraftId=id;
 store.activeId=id;
 const next=tpClone(store.drafts[id]);
 try{
   const weeks=mpRecalc(next);
   MP.draft=next;MP.weeks=weeks;MP.undo=[];MP.redo=[];MP.out=0;MP.subId=0;MP.pos='ALL';MP.team='ALL';MP.page=0;
   MP.lastSavedAt=next.savedAt||0;
   MP.wi=Math.min(MP.wi,MP.weeks.length-1);
   mpSave();
   renderManualPlan();
   toast('Switched to '+(next.name||id));
 }catch(e){
   const reset=mpDefaultDraftObj(id,store.drafts[id].name,null);
   MP.draft=reset;MP.weeks=mpRecalc(reset);MP.undo=[];MP.redo=[];MP.out=0;MP.subId=0;
   mpSave();renderManualPlan();
 }
}
function mpStartRename(id){
 MP.renamingId=id;renderManualPlan();
 requestAnimationFrame(()=>{
   const inp=document.querySelector('#manualplan .mp-draft-rename-input');
   if(inp){inp.focus();inp.select()}
 });
}
function mpCommitRename(id,raw){
 const store=mpEnsureStore();
 const clean=String(raw||'').trim().slice(0,24);
 MP.renamingId='';
 if(clean&&store.drafts[id]){
   store.drafts[id].name=clean;
   if(id===MP.activeDraftId)MP.draft.name=clean;
   try{localStorage.setItem(MP.storeKey,JSON.stringify(store))}catch(_){}
   toast('Renamed to "'+clean+'"');
 }
 renderManualPlan();
}
function mpCancelRename(){MP.renamingId='';renderManualPlan()}

function mpDraftSummary(id){
 const store=mpEnsureStore(),d=store.drafts[id];
 if(!d)return null;
 let weeks=null,err='';
 try{weeks=mpRecalc(d)}catch(e){err=e.message}
 if(!weeks)return {id,name:d.name,err,totalNet:null};
 const totalNet=weeks.every(w=>w.net!=null)?weeks.reduce((s,w)=>s+w.net,0):null;
 const hits=weeks.reduce((s,w)=>s+4*(w.hits||0),0);
 const moves=weeks.reduce((s,w)=>s+(w.n||0),0);
 const chips=weeks.filter(w=>w.chip).map(w=>w.chip+' (GW'+w.gw+')');
 const startIds=new Set((MP.data.paths[0]?.weeks?.[0]?.all_players||[]).map(p=>p.id));
 const endPlayers=weeks.at(-1)?.players||[];
 const endIds=new Set(endPlayers.map(p=>p.id));
 const baseBy=Object.fromEntries((MP.data.paths[0]?.weeks?.[0]?.all_players||[]).map(p=>[p.id,p]));
 const outNames=[...startIds].filter(x=>!endIds.has(x)).map(x=>baseBy[x]?.name||('#'+x));
 const inNames=endPlayers.filter(p=>!startIds.has(p.id)).map(p=>p.name);
 return {
   id,name:d.name,weeks,totalNet,hits,moves,chips,
   endBank:weeks.at(-1)?.bank??0,endFt:weeks.at(-1)?.nextFt??1,
   valid:weeks.every(w=>w.valid),outNames,inNames,savedAt:d.savedAt||0
 };
}

function mpOpenCompare(){
 if(!MP.data||!MP.weeks.length)return toast('Load your squad plan before comparing drafts');
 mpSave();
 let dialog=document.querySelector('#mpCompareDialog');
 if(!dialog){
   dialog=document.createElement('dialog');dialog.id='mpCompareDialog';dialog.setAttribute('aria-labelledby','mpCompareTitle');
   document.body.append(dialog);
 }
 const ids=['d1','d2','d3'];
 const summaries=ids.map(mpDraftSummary).filter(Boolean);
 const baseWeeks=mpRecalc(mpEmpty());
 const holdTotal=baseWeeks.every(w=>w.net!=null)?baseWeeks.reduce((s,w)=>s+w.net,0):null;
 const bestNet=Math.max(...summaries.map(s=>s.totalNet??-Infinity));
 const gws=MP.weeks.map(w=>w.gw);
 dialog.innerHTML=`<div class="mp-cmp-head"><div><h3 id="mpCompareTitle">Compare Drafts (GW${gws[0]}–GW${gws.at(-1)})</h3><div class="mp-cmp-sub">Side-by-side VORTEX horizon forecast · Hold baseline: ${mpFmt(holdTotal)} xP</div></div><button type="button" class="btn" onclick="document.getElementById('mpCompareDialog')?.close()">✕ Close</button></div>
 <div class="mp-cmp-cards">${summaries.map(s=>{
   const isBest=s.totalNet!=null&&s.totalNet===bestNet&&summaries.some(x=>x.totalNet!==s.totalNet);
   const isActive=s.id===MP.activeDraftId;
   const delta=s.totalNet!=null&&holdTotal!=null?s.totalNet-holdTotal:null;
   return `<div class="mp-cmp-card ${isBest?'is-best':''} ${isActive?'is-active':''}">
     <div class="mp-cmp-cardhead"><strong>${esc(s.name)}</strong><div class="mp-cmp-badges">${isBest?'<span class="mp-cmp-badge best">Best xP</span>':''}${isActive?'<span class="mp-cmp-badge active">Active</span>':''}</div></div>
     <div class="mp-cmp-big">${mpFmt(s.totalNet)} <small style="font-size:14px;font-weight:700;color:var(--muted)">xP</small></div>
     <div class="mp-cmp-delta ${delta==null?'':delta>=0?'up':'dn'}">${delta==null?'—':(delta>=0?'+':'')+delta.toFixed(1)+' xP vs Hold'}</div>
     <div class="mp-cmp-meta"><div>Moves: <b>${s.moves}</b></div><div>Hits: <b>${s.hits?'-'+s.hits+' pts':'0 pts'}</b></div><div>End Bank: <b>${money(s.endBank)}</b></div><div>End FT: <b>${s.endFt} FT</b></div></div>
     <div style="font-size:12px;color:var(--muted)">Chips: <b style="color:var(--text)">${s.chips.length?esc(s.chips.join(', ')):'None'}</b></div>
     <div class="mp-cmp-diff">
       <div class="out">OUT: ${s.outNames.length?esc(s.outNames.join(', ')):'No changes vs Home'}</div>
       <div class="in">IN: ${s.inNames.length?esc(s.inNames.join(', ')):'Current squad'}</div>
     </div>
     ${isActive?'<span class="btn primary" style="text-align:center;opacity:.85">Currently Loaded</span>':'<button type="button" class="btn primary" onclick="document.getElementById(\'mpCompareDialog\')?.close();mpSelectDraft(\''+s.id+'\')">Load '+esc(s.name)+'</button>'}
   </div>`;
 }).join('')}</div>
 <div class="mp-cmp-tablewrap"><table class="mp-cmp-table"><thead><tr><th>GW</th>${summaries.map(s=>'<th>'+esc(s.name)+'</th>').join('')}</tr></thead><tbody>
 ${gws.map((gw,idx)=>`<tr><td><b>GW ${gw}</b></td>${summaries.map(s=>{
   const wk=s.weeks?.[idx];
   if(!wk)return '<td>—</td>';
   const cap=wk.players.find(p=>p.id===wk.cap)?.name||'—';
   const moves=wk.moves.length?wk.moves.map(m=>esc(m.out)+' → '+esc(m.in)).join('; '):'Roll';
   return `<td><div class="mp-cmp-cell-xp">${mpFmt(wk.net)} xP ${wk.chip?'<span class="mp-cmp-badge best">'+esc(wk.chip)+'</span>':''}</div><div class="mp-cmp-cell-sub">C: ${esc(cap)} · ${money(wk.bank)} · ${wk.remainingFt} FT${wk.hits?' · −'+4*wk.hits+' hit':''}</div><div class="mp-cmp-cell-sub">${moves}</div></td>`;
 }).join('')}</tr>`).join('')}
 </tbody></table></div>`;
 dialog.showModal();
}

mpConfirmSave=function(){
 if(MP.subId)return toast('Finish or cancel the substitution first');
 if(MP.out)return toast('Choose a replacement or cancel the pending removal first');
 if(MP.weeks.some(w=>!w.valid))return toast('Draft saved locally — fix negative bank before deadline');
 if(mpSave()){
   renderManualPlan();
   toast('Saved "'+mpActiveDraftName()+'" on this device');
 }
};

function mpSaveNextWeek(){
 if(MP.subId)return toast('Finish or cancel the substitution first');
 if(MP.out)return toast('Choose a replacement or cancel the pending removal first');
 if(!MP.weeks.length)return;
 const w=MP.weeks[MP.wi];
 if(!w.valid)return toast('Fix negative bank in GW'+w.gw+' before saving next week');
 if(!mpSave())return;
 // If targeting a future GW beyond Home's active GW, also store upcoming planner snapshot cleanly.
 try{
   if(+w.gw>+state.gw){
     const baseWeek=MP.weeks[MP.wi-1]||MP.weeks[0];
     const plan={
       manager_id:String(state.managerId||''),
       current_gw:+state.gw,
       target_gw:+w.gw,
       baseline_gw:+baseWeek.gw,
       baseline_ids:(baseWeek.players||[]).map(p=>p.id),
       final_ids:(w.players||[]).map(p=>p.id),
       bank_start:+baseWeek.bank||0,
       bank_end:Math.max(0,Math.round(+w.bank||0)),
       next_bank_tenths:w.chip==='FH'?(+baseWeek.bank||0):Math.max(0,Math.round(+w.bank||0)),
       ft_start:+w.ft||1,
       move_count:+w.n||0,
       ft_used:+w.n||0,
       ft_remaining:+w.remainingFt||0,
       ft_next:+w.nextFt||1,
       chip:w.chip||'',
       next_ids:w.chip==='FH'?(baseWeek.players||[]).map(p=>p.id):(w.players||[]).map(p=>p.id),
       transfers:(w.moves||[]).map(m=>({out:m.out,in:m.in,out_id:m.out_id,in_id:m.in_id})),
       starter_ids:[...(w.star||[])],
       bench_ids:[...(w.bench||[])],
       captain_id:+w.cap||0,
       vice_id:+w.vice||0,
       saved_at:Date.now()
     };
     localStorage.setItem(PLANNER_PLAN_KEY,JSON.stringify(plan));
   }
 }catch(_){}
 if(MP.wi<MP.weeks.length-1){
   mpWeek(MP.wi+1);
   toast('Saved GW'+w.gw+' · Advanced to GW'+MP.weeks[MP.wi].gw);
 }else{
   renderManualPlan();
   toast('Saved "'+mpActiveDraftName()+'" through GW'+w.gw);
 }
}

function mpTopWorkspaceBar(w,src){
 const store=mpEnsureStore();
 const drafts=['d1','d2','d3'].map(id=>store.drafts[id]);
 const icon=(redo=false)=>'<svg aria-hidden="true" viewBox="0 0 24 24">'+(redo?'<path d="M15 3l6 6-6 6M21 9H9a5 5 0 0 0 0 10"/>':'<path d="M9 3L3 9l6 6M3 9h12a5 5 0 0 1 0 10"/>')+'</svg>';
 const busy=MP.loading?' disabled':'';
 const teamName=state.entry?.name||'';
 const mgrBadge=state.managerId?'<span class="mp-mgr-pill" title="Auto-synced from Home Manager ID">ID <b>#'+esc(state.managerId)+'</b>'+(teamName?' · '+esc(teamName):'')+'</span>':'';
 const draftPills='<div class="mp-draft-tabs" role="tablist" aria-label="Squad drafts">'+drafts.map(d=>{
   const active=d.id===MP.activeDraftId;
   if(MP.renamingId===d.id){
     return '<form class="mp-draft-rename-form" onsubmit="event.preventDefault();mpCommitRename(\''+d.id+'\',this.querySelector(\'input\').value)"><input class="mp-draft-rename-input" value="'+esc(d.name)+'" maxlength="24" onkeydown="if(event.key===\'Escape\'){event.preventDefault();mpCancelRename()}" onblur="mpCommitRename(\''+d.id+'\',this.value)"></form>';
   }
   return '<div class="mp-draft-pill '+(active?'active':'')+'"><button type="button" role="tab" aria-selected="'+active+'" class="mp-draft-btn" onclick="mpSelectDraft(\''+d.id+'\')" ondblclick="mpStartRename(\''+d.id+'\')" title="Double-click to rename">'+esc(d.name)+'</button></div>';
 }).join('')+'</div>';
 return '<header class="mp-topbar"><div class="mp-topbar-left"><div class="mp-crumb"><button type="button" class="btn mp-home-back" onclick="showTab(\'pitch\')">← Home</button><span>Plan</span></div>'+draftPills+'<button type="button" class="btn mp-compare-btn" onclick="mpOpenCompare()"'+busy+'>⇄ Compare</button>'+mgrBadge+'</div><div class="mp-topbar-right mp-plan-actions"><button type="button" class="btn mp-history" aria-label="Undo" title="Undo last edit" onclick="mpHistory()"'+(!MP.undo.length||MP.loading?' disabled':'')+'>'+icon()+'<span>Undo</span></button><button type="button" class="btn mp-history" aria-label="Redo" title="Redo last edit" onclick="mpHistory(true)"'+(!MP.redo.length||MP.loading?' disabled':'')+'>'+icon(true)+'<span>Redo</span></button><details class="mp-more"><summary aria-label="Plan options" title="Plan options">⋯</summary><div class="mp-action-menu"><button type="button" class="btn" onclick="mpReset()"'+busy+'>Reset '+esc(mpActiveDraftName())+'</button><button type="button" class="btn" onclick="mpReset(true)"'+busy+'>Clear GW'+w.gw+' &amp; later</button><label>Initial FT <select class="input" aria-label="Initial free transfers" onchange="mpSetInitialFt(this.value)"'+busy+'>'+[0,1,2,3,4,5].map(n=>'<option value="'+n+'" '+(n===MP.draft.ft?'selected':'')+'>'+n+'</option>').join('')+'</select></label></div></details></div></header>';
}

// Auto-optimize starting XI, captaincy, vice-captaincy and bench order for the active GW in Plan.
function mpAutoOptimize(){
 if(MP.loading||!MP.weeks.length)return;
 const w=MP.weeks[MP.wi];
 if(!w||!Array.isArray(w.players)||w.players.length!==15){toast('Load a full 15-player squad first');return}
 const valMap=new Map();
 for(const p of w.players){
   const v=mpProjected(p,w.gw);
   if(v==null||!Number.isFinite(v)){toast('Complete GW'+w.gw+' xPts required to auto-optimize');return}
   valMap.set(+p.id,v);
 }
 const by=new Map(w.players.map(p=>[+p.id,p]));
 const order=(a,b)=>(valMap.get(+b)-valMap.get(+a))||(+a-+b);
 const groups={GK:[],DEF:[],MID:[],FWD:[]};
 for(const p of w.players){
   if(groups[p.position])groups[p.position].push(+p.id);
 }
 Object.values(groups).forEach(arr=>arr.sort(order));
 if(groups.GK.length!==2||groups.DEF.length!==5||groups.MID.length!==5||groups.FWD.length!==3){
   toast('Squad formation invalid for auto-optimization');return;
 }
 const chip=w.chip||'';
 let best=null;
 for(let d=3;d<=5;d++)for(let m=2;m<=5;m++){
   const f=10-d-m;if(f<1||f>3)continue;
   const star=[groups.GK[0],...groups.DEF.slice(0,d),...groups.MID.slice(0,m),...groups.FWD.slice(0,f)];
   const ranked=[...star].sort(order);
   const cap=ranked[0],vice=ranked[1],chosen=new Set(star);
   const bench=[groups.GK[1],...w.players.filter(p=>p.position!=='GK'&&!chosen.has(+p.id)).map(p=>+p.id).sort(order)];
   const xi=star.reduce((sum,id)=>sum+valMap.get(id),0);
   const benchSum=bench.reduce((sum,id)=>sum+valMap.get(id),0);
   const score=xi+valMap.get(cap)*(chip==='TC'?2:1)+(chip==='BB'?benchSum:0);
   if(!best||score>best.score+1e-9||(Math.abs(score-best.score)<=1e-9&&xi>best.xi+1e-9)){
     best={star,bench,cap,vice,score,xi};
   }
 }
 if(!best){toast('No legal XI found for GW'+w.gw);return}
 const before=Number(w.net??w.gross??0);
 const ok=mpChange(d=>{
   const s=mpStep(d);
   s.xi=best.star;
   s.bench=best.bench;
   s.cap=best.cap;
   s.vice=best.vice;
   s.switches=[];
 });
 if(ok){
   const afterW=MP.weeks[MP.wi];
   const after=Number(afterW?.net??best.score);
   const delta=after-before;
   const capName=by.get(best.cap)?.name||'Captain';
   toast('Auto-optimized GW'+w.gw+' XI · C: '+capName+' · '+mpFmt(after)+' xP'+(Math.abs(delta)>=0.05?' ('+(delta>0?'+':'')+delta.toFixed(1)+')':''));
 }
}

// Auto-sync saved Home Manager ID when opening Plan; never prompt user to re-enter ID on Plan.
function mpActiveMid(){
 const raw=state.managerId||(typeof vxReadManager==='function'?vxReadManager():'')||document.querySelector('#pitchManager')?.value||document.querySelector('#manager')?.value||'';
 const s=String(raw||'').trim();
 return /^[1-9]\d*$/.test(s)?s:'';
}

async function mpAutoSyncAndLoad(){
 const mid=mpActiveMid();
 if(mid&&!state.managerId){state.managerId=mid;if(typeof vxStoreManager==='function')vxStoreManager(mid);}
 if(mid&&(state.squad.length!==15||String(state.entry?.id||'')!==String(mid))){
   if(MP.syncing)return;
   MP.syncing=true;MP.error='';MP.syncError='';MP.syncAttemptedFor=mid;
   renderManualPlan();
   let ok=false;
   try{
     ok=await syncManager(true,mid);
   }finally{
     MP.syncing=false;
   }
   if(state.squad.length!==15){
     if(ok&&String(state.syncNote||'').includes('MANUAL PICKS')){
       MP.syncError='Current GW picks for Manager ID #'+mid+' are private before the deadline. Set Manual XI + Bench on Home to plan.';
     }else if(!ok){
       MP.syncError='Could not sync FPL squad for Manager ID #'+mid+'. Tap Retry squad sync below.';
     }
   }
 }
 if(!MP.data&&!MP.loading&&state.squad.length===15)await mpLoad();
 else renderManualPlan();
}

mpOpen=function(){
 const mid=mpActiveMid();
 if(mid&&!state.managerId){state.managerId=mid;if(typeof vxStoreManager==='function')vxStoreManager(mid);}
 if(MP.syncAttemptedFor&&MP.syncAttemptedFor!==mid){MP.syncAttemptedFor='';MP.syncError='';}
 const curBank=Math.max(0,Math.round(Number(state.bank)||0));
 if(MP.key!==mpKey()||MP.loadedGw!==state.gw||(MP.draft&&Number(MP.draft.bank)!==curBank)){
   MP.data=null;MP.weeks=[];MP.wi=0;MP.error='';MP.out=0;MP.subId=0;MP.store=null;
 }
 if(!state.teamMatrix)ensureTeamMatrix().then(()=>{if(document.querySelector('#manualplan.active'))renderManualPlan()}).catch(()=>{});
 if(mid&&(state.squad.length!==15||String(state.entry?.id||'')!==String(mid))){
   if(managerSyncPending||MP.syncAttemptedFor!==mid){
     void mpAutoSyncAndLoad();
     return;
   }
 }
 renderManualPlan();
 if(!MP.data&&!MP.loading&&state.squad.length===15)mpLoad();
};

function mpConnectManager(inputEl){
 const raw=(inputEl?.value||document.querySelector('#mpMid')?.value||'').trim();
 const mid=Number(raw);
 if(!/^\d+$/.test(raw)||!Number.isSafeInteger(mid)||mid<=0){toast('Enter a valid FPL Manager ID');return}
 const id=String(mid);
 if(typeof vxStoreManager==='function')vxStoreManager(id);
 else try{localStorage.setItem('vortex_manager',id)}catch(_){}
 state.managerId=id;
 MP.syncAttemptedFor='';MP.syncError='';MP.error='';
 void mpAutoSyncAndLoad();
}

const mpRenderBeforeIntroSync=renderManualPlan;
renderManualPlan=function(){
 mpRenderBeforeIntroSync();
 const root=document.querySelector('#manualplan');
 const intro=root?.querySelector('.mp-intro');
 if(!intro)return;
 const mid=mpActiveMid();
 if(MP.syncing||managerSyncPending){
  intro.innerHTML='<p id="mpProgress" role="status" style="font-weight:700;margin:12px 0">Loading your squad'+(mid?' (#'+esc(mid)+')':'')+'…</p>';
  return;
 }
 if(MP.loading){
  intro.innerHTML='<p id="mpProgress" role="status" style="font-weight:700;margin:12px 0">Loading your GW Plan…</p>';
  return;
 }
 if(state.squad.length===15&&MP.error){
  intro.innerHTML='<p id="mpProgress" class="plannerError" role="alert">'+esc(MP.error)+'</p><button class="btn primary" onclick="mpLoad()">Retry plan</button>';
  return;
 }
 if(mid&&state.squad.length!==15){
  const msg=MP.syncError||MP.error||('Loading squad for Manager #'+mid+'…');
  intro.innerHTML='<p id="mpProgress">'+esc(msg)+'</p><button class="btn primary" onclick="MP.syncAttemptedFor=\'\';mpAutoSyncAndLoad()">Retry squad sync</button>';
  return;
 }
 if(!mid&&state.squad.length!==15){
  intro.innerHTML='<p id="mpProgress">Enter your FPL Manager ID once to load your squad across all pages.</p><div class="row" style="justify-content:center;gap:8px;margin-top:8px"><input id="mpMid" class="input" inputmode="numeric" placeholder="FPL Manager ID" style="max-width:190px" onkeydown="if(event.key===\'Enter\')mpConnectManager(this)"><button class="btn primary" onclick="mpConnectManager()">Load my team</button></div>';
 }
 if(typeof vxFitNames==='function')requestAnimationFrame(vxFitNames);
};

function mpCloseActionMenu(){const menu=document.querySelector('#manualplan .mp-more[open]');if(menu)menu.open=false}
async function mpPlanRefresh(){
 if(MP.loading)return;
 mpCloseActionMenu();
 if(state.squad.length!==15)return toast('Connect your squad on Home before refreshing');
 toast('Refreshing VORTEX Plan forecasts…');
 await mpLoad();
 if(!MP.error&&MP.data)toast('Plan forecasts refreshed');
 else if(MP.error)toast(MP.error);
}
function mpSetInitialFt(value){
 const n=Number(value);
 if(MP.loading||!Number.isInteger(n)||n<0||n>5)return;
 mpCloseActionMenu();if(mpChange(d=>d.ft=n))toast('Initial free transfers updated')
}
function mpResetDialog(later=false){
 if(MP.loading||!MP.weeks.length)return;
 mpCloseActionMenu();
 let dialog=document.querySelector('#mpResetDialog');
 if(dialog?.open)return;
 if(!dialog){
   dialog=document.createElement('dialog');dialog.id='mpResetDialog';dialog.setAttribute('aria-labelledby','mpResetTitle');dialog.setAttribute('aria-describedby','mpResetMessage');
   document.body.append(dialog)
 }
 dialog.innerHTML='<form method="dialog"><h3 id="mpResetTitle">'+(later?'Clear GW'+MP.weeks[MP.wi].gw+' & Later':'Reset '+esc(mpActiveDraftName()))+'</h3><p id="mpResetMessage">'+(later?'Clear all edits in '+esc(mpActiveDraftName())+' for GW'+MP.weeks[MP.wi].gw+' and later gameweeks?':'Reset '+esc(mpActiveDraftName())+' back to your Home squad?')+'</p><div class="mp-dialog-actions"><button type="submit" value="cancel" class="mp-reset-cancel" autofocus>Cancel</button><button type="submit" value="ok" class="mp-reset-ok">Reset</button></div></form>';
 dialog.returnValue='cancel';
 dialog.querySelector('form').onsubmit=event=>{
   event.preventDefault();
   const confirmed=event.submitter?.value==='ok';
   dialog.close(confirmed?'ok':'cancel');
   if(confirmed&&mpApplyReset(later))toast(later?'Later edits cleared':'Draft reset')
 };
 dialog.onclose=()=>{document.querySelector('#manualplan .mp-more summary')?.focus({preventScroll:true})};
 dialog.showModal()
}
document.addEventListener('click',e=>{const menu=document.querySelector('#manualplan .mp-more[open]');if(menu&&!menu.contains(e.target))menu.open=false});
document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;const c=document.querySelector('#mpCompareDialog[open]');if(c){e.preventDefault();e.stopImmediatePropagation();c.close();return}const d=document.querySelector('#mpResetDialog[open]');if(d){e.preventDefault();e.stopImmediatePropagation();d.close('cancel');return}const menu=document.querySelector('#manualplan .mp-more[open]');if(menu){e.preventDefault();e.stopImmediatePropagation();menu.open=false;menu.querySelector('summary')?.focus()}},true);
'''
