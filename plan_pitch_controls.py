"""Plan-only hosted pitch action and transfer summary improvements."""


def apply(page):
    old="if(!MP.subId)return mpProfile(id,'plan');"
    if page.count(old)!=1:
        raise RuntimeError("Plan pitch click anchor changed")
    page=page.replace(old,"if(!MP.subId)return mpPlayer(id,true);",1)
    def once(old, new):
        nonlocal page
        if page.count(old) != 1:
            raise RuntimeError("Plan range integration anchor changed: " + old[:80])
        page = page.replace(old, new, 1)
    # Clean the hosted Plan controls and state; retain existing xPts data.
    once("tab:'players',detail:true,subId:0", "tab:'players',subId:0")
    once('<div class="mp-controls"><button class="btn" onclick="MP.detail=!MP.detail;renderManualPlan()">' + "$" + "{MP.detail?'Hide':'Show'} 10-GW xPts columns</button></div>", "")
    once(":'Tap a player on the pitch to replace, swap or assign captaincy.'", ":''")
    once(":'Tap a player to substitute, transfer or select captain.'", ":''")
    once("#manualplan .mp-fixturepanel .matrixSwipe{margin:3px 6px;font-size:10px}", "")
    once('style="${vxPortraitStyle(p)}"', """style="${cls==='mp-photo'?'':vxPortraitStyle(p)}" """.strip())
    once('<b class="mp-xp">${mpFmt(mpXp(p,w.i))}</b>', '<b class="mp-card-xpts">${mpFmt(mpProjected(p,w.gw))}</b>')
    once("${bench===0?'GK':'B'+bench}", "${p.position==='GK'?'GKP':p.position}")
    once(".mp-xp,.mp-arm{", ".mp-arm{")
    once("${mpFixture(p,w.i)}</button>`}", "${mpCardForecasts(p,w)}</button>`}")
    once("function mpBuy(id){let out=MP.out,w=MP.weeks[MP.wi];if(!out)return;let p=MP.data.candidates.find(x=>x.id===id);if(!p)return;if(mpChange(d=>{let s=mpStep(d);s.actions.push({out,in:id});if(s.xi)s.xi=s.xi.map(x=>x===out?id:x);if(s.bench)s.bench=s.bench.map(x=>x===out?id:x);if(s.cap===out)s.cap=id;if(s.vice===out)s.vice=id})){MP.out=0;MP.pos='ALL';MP.page=0;MP.withinBudget=false;renderManualPlan();document.querySelector('#manualplan .mp-pitch')?.scrollIntoView({block:'nearest',behavior:'smooth'});toast('Transfer added to local draft')}}", "function mpBuy(id){let out=MP.out,w=MP.weeks[MP.wi];if(!out)return;let p=MP.data.candidates.find(x=>x.id===id);if(!p)return;let prev={out:MP.out,pos:MP.pos,page:MP.page,withinBudget:MP.withinBudget};MP.out=0;MP.pos='ALL';MP.page=0;MP.withinBudget=false;if(mpChange(d=>{let s=mpStep(d);(s.actions||(s.actions=[])).push({out,in:id});if(s.switches)mpRemapSwitches(s,x=>x===out?id:x);if(s.xi)s.xi=s.xi.map(x=>x===out?id:x);if(s.bench)s.bench=s.bench.map(x=>x===out?id:x);if(s.cap===out)s.cap=id;if(s.vice===out)s.vice=id})){document.querySelector('#manualplan .mp-pitch')?.scrollIntoView({block:'nearest',behavior:'smooth'});toast('Transfer added to local draft')}else{Object.assign(MP,prev);renderManualPlan()}}")
    once("if(w.vice===out)s.vice=inp})){closeModal()}", "if(w.vice===out)s.vice=inp;mpRecordSwitch(s,out,inp)})){closeModal()}")
    once("${w.n}/${w.ft}</b><small>Transfers</small>", "${w.remainingFt}</b><small title=\"${w.ft} starting FT · ${w.n} moves · ${w.nextFt} next GW\">Free transfers left</small>")
    once("Build your next ten.</h2><p>Manual squad planning · Your decisions, your route.</p>", "Build your next ten.</h2><p>Manual squad planning · Your decisions, your route.</p>${mpPlanIds()}")
    # The global brand remains unchanged on other pages. The Plan-only heading
    # sits between the brand and theme controls; remove the redundant Plan card.
    once('<div class="row topActions">', '<h2 class="mp-top-title">Gameweek Planner</h2><div class="row topActions">')
    start = page.index('<header class="mp-head">', page.index("function renderManualPlan(){"))
    end = page.index('</header>', start) + len('</header>')
    page = page[:start] + "$" + "{mpPlanIds()}" + page[end:]
    once('<div class="mp-controls"><b>GW' + "$" + '{w.gw}</b><div>', '<div class="mp-controls mp-week-controls"><b>GW' + "$" + '{w.gw}</b>' + "$" + '{mpPlanActions()}<div class="mp-chip-controls">')
    start = page.index('<div class="mp-strip">', page.index("function renderManualPlan(){"))
    end = page.index('<div class="mp-source">', start)
    page = page[:start] + "${mpOutlook()}" + page[end:]
    # Preserve the reset replay transaction; replace only its browser-native prompt.
    once("if(!confirm(later?'Clear this week and every later edit?':'Reset the entire manual plan to your Home squad?'))return;", "return mpResetDialog(later);}\nfunction mpApplyReset(later=false){")
    once("MP.out=0;MP.subId=0;MP.pos='ALL';mpChange(d=>{if(later){let gw=MP.weeks[MP.wi].gw;Object.keys(d.steps).filter(k=>+k>=gw).forEach(k=>delete d.steps[k])}else d.steps={}})", "MP.out=0;MP.subId=0;MP.pos='ALL';return mpChange(d=>{if(later){let gw=MP.weeks[MP.wi].gw;Object.keys(d.steps).filter(k=>+k>=gw).forEach(k=>delete d.steps[k])}else d.steps={}})")

    # Retain the original candidate filter, pagination and replay entry points.
    # Replace only the Plan market renderer and its table header.
    start = page.index("function mpDrawMarket(){")
    end = page.index("function renderManualPlan(){", start)
    old_market = page[start:end]
    marker = ";let val=p=>"
    if old_market.count(marker) != 1:
        raise RuntimeError("Plan candidate filter anchor changed")
    page = page[:start] + old_market.split(marker)[0] + ";mpRenderMarketRows(root,w,out,owned,arr)}\n" + page[end:]
    start = page.index("function mpSort(k){")
    end = page.index("\n", start)
    page = page[:start] + "function mpSort(k){mpMarketSort(k)}" + page[end:]
    start = page.index('<div class="mp-tablewrap"><table class="mp-table"><thead>', page.index("function renderManualPlan(){"))
    end = page.index('<tbody id="mpRows">', start)
    page = page[:start] + '<div class="mp-tablewrap mp-market-wrap"><div class="mp-sectionbar mp-market-sharehead"><span>Player table</span></div><table class="mp-table"><thead id="mpMarketHead">' + "$" + '{mpMarketHeader(w,out)}</thead>' + page[end:]
    # The transfer summary stays with the pitch; a single fixture matrix spans both columns.
    once("$" + "{mpTransferSummary(w)}" + "$" + "{mpFixturePanel(w)}", "$" + "{mpTransferSummary(w)}")
    once('onclick="mpPage(1)">Next ›</button></div></section></div></div>', 'onclick="mpPage(1)">Next ›</button></div></section>' + "$" + '{mpFixturePanel(w)}</div></div>')
    # Extend the exact Home mode-tab styling to the Plan fixture header only.
    import re
    page = re.sub(r'(?m)^(#pitch \.homeMatrix \.matrixModes[^{}]*|#pitch \.homeMatrix \.vxMatrixTab-[a-z]+)(\{)', lambda m: m.group(1)+','+m.group(1).replace('#pitch .homeMatrix','#manualplan .mp-fixturepanel')+m.group(2), page)
    start = page.index("function mpFixturePanel(w){")
    end = page.index("function mpStat(", start)
    page = page[:start] + page[end:]
    # Wrap the original pitch button with sibling quick actions, never nest buttons.
    page=page.replace("</style></head>",CSS+"\n"+FIXTURE_CSS+"\n"+MARKET_CSS+"\n"+ACTION_CSS+"\n</style></head>",1)
    return page.replace("</script></body></html>",JS+"\n"+FIXTURE_JS+"\n"+MARKET_JS+"\n"+ACTION_JS+"\n</script></body></html>",1)


CSS=r'''
#manualplan .mp-pitchslot{position:relative;display:flex;justify-content:center;width:clamp(53px,17%,110px);min-width:0}
#manualplan .mp-pitchslot>.mp-person{width:100%;max-width:none}
#manualplan .mp-quick{position:absolute;top:24%;z-index:6;border:1px solid #fff9;border-radius:50%;width:30px;height:30px;display:grid;place-items:center;font-size:22px;line-height:1;font-weight:950;padding:0;cursor:pointer;opacity:0;pointer-events:none;transition:opacity .12s}
#manualplan .mp-quick-out{left:0;background:#ad243c;color:white}
#manualplan .mp-quick-switch{right:0;background:#ffcf56;color:#142031}
#manualplan .mp-pitchslot:hover .mp-quick,#manualplan .mp-pitchslot:focus-within .mp-quick{opacity:1;pointer-events:auto}
#manualplan .mp-quick:focus-visible{outline:2px solid #fff;outline-offset:2px}
@media(hover:none){#manualplan .mp-quick{display:none}}
@media(max-width:850px){#manualplan .mp-pitchslot{width:18%;max-width:110px}}
@media(min-width:1800px){#manualplan .mp-pitchslot{width:18%;max-width:130px}}
#mpPopover.mp-pitch-pop{width:min(1160px,calc(100vw - 16px))!important;max-width:calc(100vw - 16px);max-height:calc(100dvh - 16px);overflow-y:auto;overscroll-behavior:contain;padding:clamp(12px,2vw,34px);border-radius:18px;font-size:clamp(18px,2.1vw,32px)}
#mpPopover.mp-pitch-pop .mp-pophead{gap:12px;flex-wrap:wrap;padding-bottom:14px}
#mpPopover.mp-pitch-pop .mp-pophead b{font-size:clamp(24px,3vw,48px)!important;min-width:0;overflow-wrap:anywhere}
#mpPopover.mp-pitch-pop .mp-pophead small{font-size:clamp(17px,2vw,32px)!important;white-space:normal}
#mpPopover.mp-pitch-pop .mp-pophead .mp-mini{width:clamp(56px,7vw,120px);height:clamp(66px,8vw,136px);object-fit:contain}
#mpPopover.mp-pitch-pop .mp-close{font-size:clamp(30px,3vw,52px);min-width:44px}
#mpPopover.mp-pitch-pop .mp-popstats{font-size:clamp(18px,2vw,32px)!important;padding:16px 0;gap:5px}
#mpPopover.mp-pitch-pop .mp-popstats b{font-size:clamp(24px,3vw,48px)!important}
#mpPopover.mp-pitch-pop .mp-eight{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;padding:8px 0}
#mpPopover.mp-pitch-pop .mp-eight>div{min-width:0;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:7px;text-align:center}
#mpPopover.mp-pitch-pop .mp-eight strong{display:block;font-size:clamp(16px,1.8vw,27px);margin-bottom:4px}
#mpPopover.mp-pitch-pop .mp-eight .mp-fx{display:inline-block;font-size:clamp(15px,1.7vw,26px)!important;white-space:normal;padding:5px;max-width:100%}
#mpPopover.mp-pitch-pop .mp-popactions{gap:8px;padding:10px 0;flex-wrap:wrap}
#mpPopover.mp-pitch-pop .mp-popactions button{font-size:clamp(24px,3vw,48px);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-width:70px}
#mpPopover.mp-pitch-pop .mp-popactions button small{font-size:clamp(16px,1.8vw,28px)!important}
#mpPopover.mp-pitch-pop .mp-action-icon{height:1.25em;min-width:1.3em;display:grid;place-content:center;line-height:.52}
#mpPopover.mp-pitch-pop .mp-transfer-icon span:first-child{color:#47e0a3}
#mpPopover.mp-pitch-pop .mp-transfer-icon span:last-child{color:#ff5870}
#mpPopover.mp-pitch-pop .mp-switch-icon{color:#ffcf56}
#mpPopover.mp-pitch-pop .mp-transfer-badge,#mpPopover.mp-pitch-pop .mp-switch-badge{padding:5px 10px;border-radius:6px;font-weight:900}
#mpPopover.mp-pitch-pop .mp-transfer-badge{background:#008f52;color:#fff}
#mpPopover.mp-pitch-pop .mp-switch-badge{background:#ffcf56;color:#17202b}
#mpPopover.mp-pitch-pop .mp-poplink{font-size:clamp(18px,2.2vw,34px)!important;padding:12px 5px}
#manualplan .mp-transfer-summary{height:auto!important;max-height:none!important;overflow:visible!important}
#manualplan .mp-transfer-pills{display:flex;flex-wrap:wrap;gap:8px;padding:5px 0;align-items:flex-start}
#manualplan .mp-transfer-summary .mp-transfer-row{display:flex;flex-wrap:nowrap;align-items:center;justify-content:flex-start;gap:7px;border:1px solid var(--line);background:var(--panel2);border-radius:18px;min-height:48px;padding:8px 10px;max-width:100%;width:max-content;height:auto;box-sizing:border-box}
#manualplan .mp-transfer-row .mp-transfer-out,#manualplan .mp-transfer-row .mp-transfer-in{display:inline-flex;align-items:baseline;gap:4px;white-space:nowrap;flex:0 0 auto}
#manualplan .mp-transfer-row .mp-transfer-price{display:inline;flex:none}
#manualplan .mp-transfer-row>span[aria-hidden],#manualplan .mp-transfer-row .mp-transfer-reset{flex:none}
#manualplan .mp-transfer-pills{container-type:inline-size}
#manualplan .mp-transfer-row.mp-transfer-narrow{width:100%;flex-wrap:wrap;gap:4px 7px}
#manualplan .mp-transfer-row.mp-transfer-narrow .mp-transfer-out,#manualplan .mp-transfer-row.mp-transfer-narrow .mp-transfer-in{max-width:100%;white-space:normal;flex-wrap:wrap;overflow-wrap:anywhere}
#manualplan .mp-transfer-row.mp-transfer-narrow .mp-transfer-reset{margin-left:auto}
#manualplan .mp-transfer-row .mp-transfer-out{color:#ff6577;font-weight:850}
#manualplan .mp-transfer-row .mp-transfer-in{color:#43e4a0;font-weight:850}
#manualplan .mp-transfer-row .mp-transfer-price{color:var(--muted);font-weight:700;white-space:nowrap}
#manualplan .mp-transfer-row .mp-transfer-reset{background:none;border:0;color:var(--muted);font-size:24px;font-weight:800;min-width:32px;min-height:32px;cursor:pointer}
@media(max-width:600px){#mpPopover.mp-pitch-pop .mp-eight{grid-template-columns:repeat(2,minmax(0,1fr))}#mpPopover.mp-pitch-pop .mp-popactions button{min-width:58px}#manualplan .mp-transfer-summary .mp-transfer-row{border-radius:9px;gap:5px}}
'''

JS=r'''
// Reuse original Plan pitch, imagery and swap/transfer logic.
const mpOriginalCard=mpCard,mpOriginalPlayer=mpPlayer;
mpCard=function(p,w,bench=-1){
 const card=mpOriginalCard(p,w,bench);
 if(MP.out===p.id||MP.subId)return card;
 return '<div class="mp-pitchslot">'+card+
 '<button type="button" class="mp-quick mp-quick-out" aria-label="Transfer out '+esc(p.name)+'" onclick="event.stopPropagation();mpReplace('+p.id+')">×</button>'+
 '<button type="button" class="mp-quick mp-quick-switch" aria-label="Switch '+esc(p.name)+'" onclick="event.stopPropagation();mpSwapMenu('+p.id+')">⟳</button></div>'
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
 // Center enlarged popup and keep it within the visible viewport.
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
 // Re-map references to the original player; replay validates every future GW.
 // A conflicting later transfer is rejected transactionally rather than deleted.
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
   MP.out=0;MP.subId=0;MP.pos='ALL';MP.page=0;MP.withinBudget=false;renderManualPlan();toast('Transfer reset')
 }
}
function mpFitTransferRows(){
 const root=document.querySelector('#manualplan.active .mp-transfer-pills');if(!root)return;
 for(const row of root.querySelectorAll('.mp-transfer-row')){
   row.classList.remove('mp-transfer-narrow');
   // Keep every transfer atomic. Fall back to two lines only when its full
   // content physically cannot fit, rather than overlap or shrink fonts.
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


# Plan-only half-page club fixture matrix; retain the canonical palette.
FIXTURE_CSS=r'''

html[data-theme=light] #manualplan .mp-pitch{filter:hue-rotate(180deg) invert(1)}
html[data-theme=light] #manualplan .mp-pitch img{filter:none}
#manualplan .mp-pitch .mp-pitchbrand{padding-right:48px}
#manualplan .mp-pitch .mp-name .vxOneName{white-space:normal;overflow-wrap:anywhere;overflow:visible;font-size:clamp(9px,13cqi,15px)}
#manualplan .mp-field .mp-line:first-child{position:relative}
#manualplan .mp-field .mp-line:first-child:before{content:'';position:absolute;inset:8% 42% 55%;border:2px solid #fffc;background:repeating-linear-gradient(45deg,#fff6 0 1px,transparent 1px 7px),repeating-linear-gradient(-45deg,#fff6 0 1px,transparent 1px 7px)}
#manualplan .mp-field .mp-line:first-child:after{content:'';position:absolute;inset:44% 17% auto;border-top:2px solid #fffd;z-index:-1}
#manualplan .mp-pitch{background:linear-gradient(120deg,#08f0ff,#6479ff 68%,#904cff)}
#manualplan .mp-field{gap:clamp(9px,1.3vw,24px);padding:4px 2px 12px;border:0;background:none}
#manualplan .mp-field:before{inset:0 -4px -4px;clip-path:polygon(14% 5%,86% 5%,100% 78%,100% 100%,0 100%,0 78%);border:0;background:linear-gradient(transparent 79%,#fffd 79% 79.4%,transparent 79.4%),repeating-linear-gradient(#5db867 0 10%,#53ac5d 10% 20%)}
#manualplan .mp-field:after{top:79%;width:22%;aspect-ratio:1.65;border-color:#fffd}
#manualplan .mp-pitch .mp-bench{background:#439b4f;margin:0 -4px -4px;padding:9px 0;border-radius:0;box-shadow:inset 0 90px #ffffff36}
#manualplan .mp-pitch .mp-slot{color:#37003c;font-size:12px;font-weight:850}
#manualplan .mp-person{container-type:inline-size}
#manualplan .mp-pitch .mp-portrait{height:clamp(43px,74cqi,100px)}
#manualplan .mp-portrait:before{content:'';position:absolute;inset:35% 0 0;border:1px solid #ffffff66;border-radius:7px 7px 0 0;background:#ffffff24}
#manualplan .mp-portrait .mp-photo{position:relative;object-position:bottom;filter:none}
#manualplan .mp-pitch .mp-portrait .badge{display:none}
#manualplan .mp-portrait .mp-arm,#manualplan .mp-portrait .mp-card-xpts{position:absolute;z-index:2;left:auto;right:0;background:#37003c;color:white;border-radius:99px;font-weight:800;font-size:clamp(10px,14cqi,16px);line-height:1.2;padding:1px 4px}
#manualplan .mp-portrait .mp-arm{top:0;bottom:auto;border:2px solid white}
#manualplan .mp-portrait .mp-card-xpts{bottom:2px;top:auto}
#manualplan .mp-pitch .mp-person .mp-name{background:white;color:black;min-height:1.65em;padding:2px 1px;border-radius:6px 6px 0 0;font-weight:750}
#manualplan .mp-cardweek{display:flex;overflow:hidden;border-radius:0 0 6px 6px;border-top:1px solid #0002}
#manualplan .mp-cardweek .mp-fx{flex:1;min-width:0;border-radius:0;padding:3px 0;line-height:1.15;font-size:clamp(10px,14cqi,16px);font-weight:750;background:#e7e7e7;color:black}
#manualplan .mp-cardweek .easy{background:#09fc7a}
#manualplan .mp-cardweek .hard{background:#ff1651;color:white}
#manualplan .mp-cardweek.multi .mp-fx{font-size:clamp(8px,10cqi,12px);white-space:normal}
@container(max-width:85px){#manualplan .mp-cardweek.multi .mp-fx span{display:block}}
#manualplan .mp-plan-ids{display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:10px 14px;margin-bottom:5px;border:1px solid var(--line);border-radius:12px;background:var(--panel)}
#manualplan .mp-plan-ids label{display:grid;gap:3px;min-width:0;flex:0 1 auto;color:var(--text);font-size:15px}
#manualplan .mp-plan-ids .mp-id-title{font-size:18px;font-weight:850;line-height:1.2;color:var(--vx-accent,#5ddce7)}
#manualplan .mp-plan-ids .mp-id-help{font-size:13px;line-height:1.35;color:var(--muted)}
#manualplan .mp-plan-ids #mpTeamId{flex:1 1 220px;max-width:360px;min-width:0;width:100%;font-size:16px;font-weight:750;min-height:44px;padding:8px 12px;border:1px solid var(--vx-control-edge,#35536a);border-radius:9px;box-sizing:border-box;font-variant-numeric:tabular-nums}
#manualplan .mp-plan-ids #mpTeamId:focus-visible{outline:2px solid var(--vx-accent,#5ddce7);outline-offset:2px}
@media(max-width:480px){#manualplan .mp-plan-ids{gap:8px;padding:10px}#manualplan .mp-plan-ids label{flex:1 0 100%}#manualplan .mp-plan-ids #mpTeamId{max-width:none}}

#manualplan .mp-instruction:empty,#manualplan .mp-notice:empty{display:none}
#manualplan .mp-grid>.mp-fixturepanel{grid-column:1/-1;min-width:0;width:100%;margin:0;background:var(--panel);border:1px solid var(--line);border-radius:9px;box-sizing:border-box;overflow:hidden}
#manualplan .mp-fixturepanel .mp-sectionbar{justify-content:flex-start;flex-wrap:wrap;gap:8px;padding:5px 8px}
#manualplan .mp-fixturepanel .mp-sectionbar h3{flex:none;white-space:nowrap}
#manualplan .mp-fixturepanel .matrixModes{margin:0!important;flex:0 1 auto}
#manualplan .mp-fixturepanel .mp-sectionbar>.vxShareButton{margin-left:auto}
#manualplan .mp-range label{color:#fff!important;background:#b82038;padding:2px 7px;border-radius:5px;font-weight:850}
#manualplan .mp-range label select{background:var(--panel2);color:var(--text)}
#manualplan .mp-range{display:flex;align-items:center;flex-wrap:wrap;gap:8px;padding:6px 9px}
#manualplan .mp-range label{display:flex;align-items:center;gap:5px;font-size:12px;color:var(--muted)}
#manualplan .mp-range select{width:auto;min-height:40px;font-size:13px}
@media(max-width:600px){
 #manualplan .mp-shell .mp-plan-ids{display:grid;grid-template-columns:1fr 40%;padding:6px 10px;gap:6px}
 #manualplan .mp-shell .mp-plan-ids .mp-id-title{font-size:14px}
 #manualplan .mp-shell .mp-plan-ids .mp-id-help{font-size:11px}
 body:has(#manualplan.active) .top .brand{min-width:0;flex:1 1 0;gap:5px}
 body:has(#manualplan.active) .top .brandLogo{width:38px;height:38px;object-fit:contain}
 body:has(#manualplan.active) .top .brandText small{display:none}
 body:has(#manualplan.active) .top .wordmark{font-size:13px}
}
#manualplan .mp-horizon{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:6px 0 9px;color:var(--muted);font-size:12px}
#manualplan .mp-horizon b{color:var(--text)}
#manualplan .mp-horizon strong{font-size:17px;color:var(--cyan)}
#manualplan .mp-shell .mp-strip{gap:7px;padding:3px;scrollbar-width:thin}
#manualplan .mp-shell .mp-strip button{flex:1 0 92px;min-width:0;padding:9px;gap:5px;text-align:left;border-radius:12px;font-variant-numeric:tabular-nums}
#manualplan .mp-shell .mp-strip strong{font-size:20px;line-height:1.1}
#manualplan .mp-shell .mp-strip .on{background:linear-gradient(135deg,#154c60,#102333);color:white}
#manualplan .mp-strip .on small{color:#dbfaff}
#manualplan .mp-meter{height:3px;border-radius:4px;background:var(--line)}
#manualplan .mp-meter i{display:block;height:100%;background:var(--cyan);border-radius:inherit}
#manualplan .mp-person .mp-name{white-space:normal;overflow-wrap:anywhere;line-height:1.12;display:grid;place-items:center;min-height:2.4em;font-size:clamp(10px,14cqi,14px)}
#manualplan .mp-source{color:var(--muted);font-size:12px;padding:7px 3px 12px}

#manualplan .mp-range-status{padding:0 9px 7px;color:var(--muted);font-size:11px}
#manualplan .mp-fixturewrap{width:100%;max-width:100%;max-height:none!important;overflow-x:auto!important;overflow-y:visible!important;touch-action:auto;padding:0 4px 5px;box-sizing:border-box}
#manualplan .mp-fixturewrap table{width:100%!important;min-width:calc(114px + var(--mp-fx-weeks,1)*47px)!important;max-width:none;table-layout:fixed!important;border-spacing:0 1px!important}
#manualplan .mp-fixturewrap col.mp-fx-name{width:66px}
#manualplan .mp-fixturewrap col.mp-fx-avg{width:48px}
#manualplan .mp-fixturewrap th,#manualplan .mp-fixturewrap td{box-sizing:border-box;position:static!important;white-space:normal;min-width:0!important;max-width:none!important;overflow-wrap:anywhere}
#manualplan .mp-fixturewrap th:first-child,#manualplan .mp-fixturewrap td:first-child{width:66px;min-width:0!important;box-shadow:none}
#manualplan .mp-fixturewrap .matrixCell{box-sizing:border-box;min-width:0!important;max-width:100%;min-height:29px!important;padding:2px 1px!important;gap:0!important;white-space:nowrap!important;overflow:visible!important;display:flex;flex-direction:column;justify-content:center;align-items:center}
#manualplan .mp-fixturewrap .matrixCell b{font-size:12px!important;line-height:1.05!important}
#manualplan .mp-fixturewrap .matrixCell small{font-size:10px!important;line-height:1.1!important;white-space:nowrap!important}
#manualplan .mp-fixturewrap th,#manualplan .mp-fixturewrap td{padding:1px 2px!important}
#manualplan .mp-fixturewrap .mp-clubname{font-size:11px;font-weight:800;overflow-wrap:anywhere}
#manualplan .mp-fixturewrap th button{display:inline-flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:3px;min-height:28px;min-width:24px;padding:2px;white-space:normal;line-height:1.2;font-weight:inherit}
#manualplan .mp-fixturewrap th button:focus-visible,#manualplan .mp-range select:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
#manualplan .mp-fixturewrap th[aria-sort=ascending],#manualplan .mp-fixturewrap th[aria-sort=descending]{color:var(--cyan)}
#manualplan .mp-fixturewrap .mp-fx-average{font-size:14px;font-weight:800;font-variant-numeric:tabular-nums}
#manualplan .mp-fixturewrap th button{scroll-margin-block:80px 12px}
#manualplan .mp-fixturewrap .matrixCell small{white-space:nowrap!important;word-break:normal!important;overflow-wrap:normal!important}
@media(max-width:850px){#manualplan .mp-fixturepanel .mp-sectionbar{gap:5px}#manualplan .mp-fixturepanel .matrixModes .matrixMode{font-size:10px}}
@media(min-width:851px){#manualplan .mp-market .mp-tablewrap{max-height:var(--mp-market-height,70vh);overflow:auto}}
@media(max-width:850px){#manualplan .mp-market .mp-tablewrap{max-height:65dvh}}
'''

FIXTURE_JS=r'''
// The fixture range is a read-only view of the existing canonical matrix.
// The ten-GW projection and transfer replay engines are deliberately untouched.
const mpFxView={scope:"all",key:null,from:0,to:0,mode:'FDR',sort:null,dir:'easy',data:null,pending:false,error:'',observer:null};

function mpOutlook(){
 const weeks=MP.weeks, total=weeks.some(w=>w.net==null)?null:weeks.reduce((sum,w)=>sum+w.net,0);
 const hits=weeks.reduce((sum,w)=>sum+4*w.hits,0);
 const peak=Math.max(1,...weeks.map(w=>w.net||0));
 return `<div class="mp-horizon"><b>GW${weeks[0].gw}–${weeks.at(-1).gw}</b>
 <span><strong>${mpFmt(total)}</strong> net xPts</span><span>${hits?'−'+hits+' pts in hits':'No hits'}</span></div>
 <div class="mp-strip">${weeks.map((x,i)=>`<button class="${i===MP.wi?'on':''}" aria-pressed="${i===MP.wi}" onclick="mpWeek(${i})">
 <b>GW${x.gw}${x.chip?' · '+x.chip:''}</b><strong>${mpFmt(x.net)}</strong>
 <span class="mp-meter" aria-hidden="true"><i style="width:${100*Math.max(0,x.net||0)/peak}%"></i></span>
 <small>${x.valid?x.remainingFt+' FT left'+(x.hits?' · −'+4*x.hits:''):'Over budget'}</small></button>`).join('')}</div>`
}
function mpCompactVenue(markup){return markup.replaceAll(' (H)','[H]').replaceAll(' (A)','[A]')}
function mpCardForecasts(p,w){
 const week=mpMarketWeek(p,w.gw), fixtures=week?.fixtures||[];
 const chips=fixtures.map(f=>{
   const rating=mpNum(f.fdr);
   const tone=rating==null?'':rating<3?'easy':rating>3?'hard':'neutral';
   return '<span class="mp-fx '+tone+'">'+esc(f.opp_short)+' <span>('+(f.home?'H':'A')+')</span></span>'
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
function mpPlanIds(){
 return '<div class="mp-plan-ids"><label for="mpTeamId"><span class="mp-id-title">Team ID</span><span class="mp-id-help" id="mpTeamHelp">Your FPL manager ID · saved automatically on this browser</span></label><input id="mpTeamId" class="input" inputmode="numeric" autocomplete="off" aria-describedby="mpTeamHelp" value="'+esc(state.managerId||'')+'" placeholder="Enter your FPL manager ID" onchange="mpSavePlanId(this.value)" onkeydown="if(event.key===\'Enter\')this.blur()"></div>'
}
async function mpSavePlanId(raw){
 const id=String(raw).trim();
 if(!RV_VALID(id))return toast('Enter a valid FPL manager ID');
 if(id===String(state.managerId))return;
 if(managerSyncPending)return toast('Current team sync is active. Re-enter the ID after it finishes.');
 const ok=await syncManager(true,id);
 if(!document.querySelector('#manualplan.active'))return;
 MP.data=null;MP.weeks=[];MP.wi=0;MP.out=0;MP.subId=0;MP.key='';
 if(ok)mpOpen();else{MP.error='Team ID saved; public squad sync unavailable. Use Home to retry.';renderManualPlan()}
}

function mpFxStart(){return Math.max(1,Math.min(38,Number(MP.data?.gw)||Number(MP.weeks[0]?.gw)||1))}
function mpFxReset(){
 const first=mpFxStart(),key=String(first);
 if(mpFxView.key===key)return;
 Object.assign(mpFxView,{key,from:first,to:Math.min(38,first+9),sort:null,dir:'easy',data:null,pending:false,error:''})
}
function mpFxTeam(id,gws){
 const full=mpFxView.data?.teams?.find(t=>+t.id===+id);
 const shared=state.teamMatrix?.teams?.find(t=>+t.id===+id);
 return {weeks:gws.map(g=>(full||shared)?.weeks?.find(x=>+x.gw===g)||null)}
}
function mpFxAvg(t){
 // Canonical Home modeAvg weights every fixture equally; a blank GW contributes none.
 // Do not show a misleading partial average when a selected GW is unavailable.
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
 return '<th scope="col" aria-sort="'+aria+'" class="'+(key===w.gw?'mp-current':'')+'"><button type="button" data-mp-fx-key="'+key+'" onclick="mpFxSort('+(key==='avg'?"'avg'":key)+')" aria-label="Sort '+label+' '+(mpFxView.mode==='FDR'?'fixture difficulty':mpFxView.mode==='XG'?'projected goals':'clean sheet probability')+' '+(active&&dir==='easy'?'reverse order':'best first')+'">'+label+' <span aria-hidden="true">'+(active?(asc?'↑':'↓'):'↕')+'</span></button></th>'
}
function mpFixturePanel(w){
 mpFxReset();
 const first=mpFxStart(),gws=Array.from({length:mpFxView.to-mpFxView.from+1},(_,i)=>mpFxView.from+i),mode=mpFxView.mode;
 const clubs=mpFxView.data?.teams||state.teamMatrix?.teams||state.catalog?.teams||[];
 const squad=new Set(w.players.map(p=>+p.team_id));
 const scopes=[['all','All clubs'],['squad','My squad'],['other','Outside squad']];
 const filter='<select aria-label="Filter clubs" class="input" data-mp-fx-key="scope" onchange="mpFxView.scope=this.value;mpFxRedraw(this.dataset.mpFxKey)">'+scopes.map(([value,label])=>'<option value="'+value+'" '+(mpFxView.scope===value?'selected':'')+'>'+label+'</option>').join('')+'</select>';
 let rows=clubs.filter(c=>mpFxView.scope==='all'||squad.has(+c.id)===(mpFxView.scope==='squad')).map((club,index)=>({club,index,team:mpFxTeam(club.id,gws)}));
 if(mpFxView.sort!==null)rows.sort((a,b)=>mpFxCompare(a,b,mpFxView.sort,mpFxView.dir));
 else if(mode!=='FDR')rows.sort((a,b)=>mpFxCompare(a,b,'avg','easy'));
 const opts=(selected)=>Array.from({length:39-first},(_,i)=>first+i).map(g=>'<option value="'+g+'" '+(g===selected?'selected':'')+'>GW'+g+'</option>').join('');
 const modes='<div class="matrixModes" role="group" aria-label="Fixture metric">'+[['FDR','FDR'],['XG','Projected Goals'],['CS','Clean Sheet %']].map(([m,label])=>'<button type="button" class="matrixMode vxMatrixTab-'+m.toLowerCase()+(mode===m?' active':'')+'" data-mp-fx-key="mode:'+m+'" aria-pressed="'+(mode===m)+'" onclick="mpFxSetMode(\''+m+'\')">'+label+'</button>').join('')+'</div>';
 const table='<div class="mp-tablewrap mp-fixturewrap teamTable" tabindex="0" aria-label="Fixture table" style="--mp-fx-weeks:'+gws.length+'"><table class="mp-table" aria-label="Club fixtures GW'+gws[0]+' to GW'+gws.at(-1)+'"><colgroup><col class="mp-fx-name">'+gws.map(()=>'<col>').join('')+'<col class="mp-fx-avg"></colgroup><thead><tr><th scope="col">TEAM</th>'+gws.map(g=>mpFxHeader(g,'GW'+g,w)).join('')+mpFxHeader('avg','AVG',w)+'</tr></thead><tbody>'+rows.map(({club,team})=>{
   const avg=mpFxModeAvg(team,mode);
   return '<tr data-mp-fx-team="'+club.id+'"><td><span class="mp-clubname" title="'+esc(club.name||club.short_name||'')+'">'+esc(club.short_name||club.name||'—')+'</span></td>'+team.weeks.map(week=>'<td>'+(week?mpCompactVenue(matrixCell(week,mode)):'<div class="matrixCell blank" title="Canonical fixture data unavailable">—</div>')+'</td>').join('')+'<td class="mp-fx-average">'+(avg===null?'—':avgText(team,mode))+'</td></tr>'
 }).join('')+'</tbody></table></div>';
 const status=mpFxView.pending?'Loading season fixtures…':mpFxView.error?esc(mpFxView.error)+' <button type="button" class="btn" onclick="mpFxEnsure(true)">Retry fixtures</button>':mpFxView.data?'':'Using loaded Home fixtures until season data is available.';
 return '<section class="mp-fixturepanel"><div class="mp-sectionbar"><h3>Fixture Table</h3>'+modes+'</div><div class="mp-range"><label>FROM <select class="input" data-mp-fx-key="from" onchange="mpFxSetRange(\'from\',this.value)">'+opts(mpFxView.from)+'</select></label><label>THROUGH <select class="input" data-mp-fx-key="to" onchange="mpFxSetRange(\'to\',this.value)">'+opts(mpFxView.to)+'</select></label>'+filter+'</div>'+(status?'<div class="mp-range-status" role="status">'+status+'</div>':'')+table+'</section>'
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
 const market=document.querySelector('#manualplan.active .mp-market'),pitch=document.querySelector('#manualplan.active .mp-pitch'),wrap=market?.querySelector('.mp-tablewrap'),footer=wrap?.nextElementSibling;
 if(!wrap)return;
 if(innerWidth<=850||!pitch||!footer){market.style.removeProperty('--mp-market-height');return}
 const available=pitch.getBoundingClientRect().bottom-wrap.getBoundingClientRect().top-footer.getBoundingClientRect().height-2;
 // Preserve row height, photos and fonts; use vertical scrolling when necessary.
 market.style.setProperty('--mp-market-height',Math.max(76,Math.floor(available))+'px')
}
const mpRenderBeforeRange=renderManualPlan;
renderManualPlan=function(){
 mpRenderBeforeRange();mpAlignMarket();
 const pitch=document.querySelector('#manualplan.active .mp-pitch');
 if(mpFxView.observer)mpFxView.observer.disconnect();
 if(pitch&&typeof ResizeObserver!=='undefined'){mpFxView.observer=new ResizeObserver(mpAlignMarket);mpFxView.observer.observe(pitch)}
 mpFxEnsure()
};
const mpLoadBeforeRange=mpLoad;
mpLoad=async function(){mpFxView.data=null;mpFxView.error='';await mpLoadBeforeRange();mpFxEnsure()};
window.addEventListener('resize',()=>{if(document.querySelector('#manualplan.active'))mpAlignMarket()});
'''


# Plan market only. Reuse shared fixture, image, badge, number and pressure styles.
MARKET_CSS=r'''
#manualplan .mp-fixturepanel .mp-sectionbar{padding:5px 8px}
#manualplan .mp-fixturepanel .mp-range{padding:2px 8px 4px}
#manualplan .mp-fixturepanel .mp-range-status{padding-bottom:4px}
#manualplan .mp-market-wrap{overflow:auto}
#manualplan .mp-market-sharehead{display:flex;align-items:center;justify-content:space-between;padding:2px 4px;min-height:31px;font-size:10px;color:var(--muted)}
#manualplan .mp-market-wrap th button{scroll-margin-block:80px 12px}
#manualplan .mp-market-wrap table{border-spacing:0;width:100%;min-width:100%;table-layout:auto}
#manualplan .mp-market-wrap th,#manualplan .mp-market-wrap td{padding:2px 3px;vertical-align:middle}
#manualplan .mp-market-wrap th{font-size:10px}
#manualplan .mp-market-wrap th button{padding:3px 1px;display:block;margin:auto;min-height:24px;font-weight:800;white-space:nowrap}
#manualplan .mp-market-wrap th button small{display:block;font-size:9px;color:var(--muted);font-weight:600}
#manualplan .mp-market-wrap th[aria-sort=ascending] button,#manualplan .mp-market-wrap th[aria-sort=descending] button{color:var(--cyan)}
#manualplan .mp-market-wrap th button:focus-visible{outline:2px solid var(--cyan);outline-offset:-2px}
#manualplan .mp-market-wrap td:first-child{min-width:115px;max-width:180px}
#manualplan .mp-market-wrap .mp-rowname{width:100%;min-width:0;gap:4px;text-align:left}
#manualplan .mp-market-wrap .mp-rowname>span{min-width:0}
#manualplan .mp-market-wrap .mp-rowname b{display:block;white-space:normal;overflow-wrap:anywhere;font-size:12px}
#manualplan .mp-market-wrap .mp-rowname small{display:flex;align-items:center;flex-wrap:wrap;gap:2px;white-space:normal}
#manualplan .mp-market-wrap .mp-rowname .badge{width:14px;height:14px;object-fit:contain;flex:none}
#manualplan .mp-market-wrap .mp-mini{flex:none}
#manualplan .mp-market-wrap .mp-gwcell{min-width:47px;padding:2px}
#manualplan .mp-market-wrap .matrixCell{min-width:0!important;min-height:24px!important;max-width:100%;padding:2px 1px!important;gap:0!important;white-space:nowrap;display:flex;flex-direction:column;justify-content:center;align-items:center}
#manualplan .mp-market-wrap .matrixCell b{font-size:11px!important;line-height:1.05}
#manualplan .mp-market-wrap .matrixCell small{font-size:9px!important;line-height:1.1}
#manualplan .mp-market-wrap .mp-inline-xpts{display:block;color:var(--text);font-size:12px;font-weight:800;line-height:1.2;padding-top:2px;font-variant-numeric:tabular-nums}
#manualplan .mp-market-wrap .mp-avg-fdr{font-weight:800;font-size:12px;padding:3px 1px;border-radius:3px}
#manualplan .mp-market-wrap .mp-injury{color:#ff7b88;margin-right:2px}
#manualplan .mp-market-wrap .mp-price-fixture{display:block;margin-top:2px}
#manualplan .mp-market-wrap .mp-price-fixture .mp-fx{padding:1px 3px;font-size:10px}
#manualplan .mp-market-wrap .mp-price-in,#manualplan .mp-market-wrap .mp-price-out,#manualplan .mp-market-wrap .mp-price-move{font-size:11px;font-variant-numeric:tabular-nums}
#manualplan .mp-market-wrap .mp-price-in{color:var(--text);font-weight:900}
#manualplan .mp-market-wrap .mp-price-out{color:var(--muted)}
#manualplan .mp-market-wrap .mp-price-move{font-weight:700;color:var(--muted)}
#manualplan .mp-market-wrap .mp-price-move.rise{color:#30f2a2}
#manualplan .mp-market-wrap .mp-price-move.fall{color:#ff7b88}
#manualplan .mp-market-wrap .mp-price-move small{display:block;white-space:normal;font-size:9px;font-weight:600}
#manualplan .mp-market-wrap .mp-price-note{font-size:10px;color:var(--muted)}
'''

MARKET_JS=r'''
// Only presentation and sorting of already-computed values. No new forecast engine.
const mpMarketView={key:null,dir:-1,tab:null};
function mpMarketGws(w){return MP.weeks.slice(w.i,w.i+8).map(x=>x.gw)}
function mpMarketWeek(p,gw){
 const canonical=mpFxTeam(p.team_id,[gw]).weeks[0];
 return canonical||sharedFixtureWeek(p,gw)||null
}
function mpMarketXp(p,gw){return mpProjected(p,gw)}
function mpMarketAverages(p,gws){
 const fdr=mpFxAvg({weeks:gws.map(g=>mpMarketWeek(p,g))});
 const weeks=gws.map(g=>p.weeks?.find(x=>+x.gw===+g));
 // Use the existing total helper on the displayed projection slice.
 const total=weeks.every(Boolean)?mpTotal({...p,weeks}):null;
 return {fdr,xp:total==null||!gws.length?null:total/gws.length}
}
function mpMarketDefault(w){
 if(MP.tab==='market')return 'in';
 if(MP.tab==='injuries')return 'name';
 return 'gw:'+w.gw
}
function mpMarketKeys(w){
 return MP.tab==='market'?['name','price','in','out','change']:
 MP.tab==='injuries'?['name','price','own','news',...mpMarketGws(w).map(g=>'gw:'+g),'avg']:
 ['name','price','own',...mpMarketGws(w).map(g=>'gw:'+g),'avg']
}
function mpMarketEnsureSort(w){
 if(mpMarketView.gw!==w.gw||mpMarketView.tab!==MP.tab||!mpMarketKeys(w).includes(mpMarketView.key)){
   mpMarketView.gw=w.gw;mpMarketView.tab=MP.tab;mpMarketView.key=mpMarketDefault(w);mpMarketView.dir=MP.tab==='injuries'?1:-1
 }
}
function mpMarketSort(key){
 const w=MP.weeks[MP.wi];if(!w||!mpMarketKeys(w).includes(key))return;
 mpMarketEnsureSort(w);
 if(mpMarketView.key===key)mpMarketView.dir*=-1;
 else {mpMarketView.key=key;mpMarketView.dir=key==='name'||key==='price'||key==='news'?1:-1}
 MP.page=0;mpDrawMarket();
 document.querySelector('#mpMarketHead [data-mp-sort="'+key+'"]')?.focus({preventScroll:true})
}
function mpMarketTh(key,label,sub=''){
 const active=mpMarketView.key===key,dir=mpMarketView.dir;
 return '<th scope="col" aria-sort="'+(active?(dir<0?'descending':'ascending'):'none')+'"><button type="button" data-mp-sort="'+key+'" onclick="mpSort(\''+key+'\')">'+label+' '+(active?(dir<0?'▾':'▴'):'⇅')+(sub?'<small>'+sub+'</small>':'')+'</button></th>'
}
function mpMarketHeader(w,out){
 mpMarketEnsureSort(w);
 const player=mpMarketTh('price','Player / £','Price');
 if(MP.tab==='market')return '<tr>'+player+mpMarketTh('in','IN')+mpMarketTh('out','OUT')+mpMarketTh('change','PRICE Δ','Actual GW')+'</tr>';
 return '<tr>'+player+mpMarketTh('own','OWN%')+(MP.tab==='injuries'?mpMarketTh('news','NEWS'):'')+
 mpMarketGws(w).map(g=>mpMarketTh('gw:'+g,'GW'+g,'FDR / xPts')).join('')+mpMarketTh('avg','AVG','FDR / xPts')+'</tr>'
}
function mpMarketValue(p,w,key){
 if(key.startsWith('gw:'))return mpMarketXp(p,+key.slice(3));
 if(key==='avg')return mpMarketAverages(p,mpMarketGws(w)).xp;
 if(key==='price')return mpNum(p.price_tenths);
 if(key==='own')return mpNum(p.selected_by_percent);
 if(key==='in')return mpNum(p.transfers_in_event);
 if(key==='out')return mpNum(p.transfers_out_event);
 if(key==='change')return mpNum(p.price_pressure?.cost_change_event);
 if(key==='news')return String(p.news||p.status||'');
 return String(p.name||'')
}
function mpMarketIdentity(p,w,out){
 const flag=p.status&&p.status!=='a'?'<span class="mp-injury" title="'+esc(p.news||'Flagged by official FPL status')+'" aria-label="Flagged player">⚠ </span>':'';
 const select=out?'':' onclick="event.stopPropagation();mpProfile('+p.id+',\'plan\')"';
 const fixture=MP.tab==='market'?'<span class="mp-price-fixture">'+sharedFixtureChip(p,w.gw)+'</span>':'';
 return '<td><button type="button" class="mp-rowname mp-profilelink"'+select+'>'+imgTag(p,'mp-mini')+'<span><b>'+flag+esc(p.name)+'</b><small>'+badgeTag(p)+' '+esc(p.position)+' · '+money(p.price_tenths)+'</small>'+fixture+'</span></button>'+
 (out?'<button type="button" class="mp-infobtn" aria-label="View '+esc(p.name)+' profile" onclick="event.stopPropagation();mpProfile('+p.id+')">ⓘ</button>':'')+'</td>'
}
function mpMarketCell(p,gw){
 const week=mpMarketWeek(p,gw);
 return '<td class="mp-gwcell">'+(week?mpCompactVenue(matrixCell(week,'FDR')):'<div class="matrixCell blank">—</div>')+
 '<b class="mp-inline-xpts">'+mpFmt(mpMarketXp(p,gw))+'</b></td>'
}
function mpMarketAvgCell(p,gws){
 const a=mpMarketAverages(p,gws);
 return '<td class="mp-gwcell"><div class="mp-avg-fdr vortex-fdr '+fdrClassVal(a.fdr)+'">'+(a.fdr==null?'—':a.fdr.toFixed(1))+'</div><b class="mp-inline-xpts">'+mpFmt(a.xp)+'</b></td>'
}
function mpPriceCells(p){
 const ins=mpNum(p.transfers_in_event),outs=mpNum(p.transfers_out_event),delta=mpNum(p.price_pressure?.cost_change_event),label=p.price_pressure?.label;
 const cl=delta==null||delta===0?'':delta>0?'rise':'fall';
 const change=delta==null?'—':(delta>0?'+':delta<0?'−':'')+'£'+Math.abs(delta).toFixed(1)+'m';
 return '<td class="mp-price-in">'+(ins==null?'—':homeK(ins))+'</td><td class="mp-price-out">'+(outs==null?'—':homeK(outs))+'</td><td class="mp-price-move '+cl+'">'+change+(label?'<small title="Existing VORTEX transfer-pressure estimate, not a guaranteed price prediction">'+esc(label)+'</small>':'')+'</td>'
}
function mpRenderMarketRows(root,w,out,owned,arr){
 mpMarketEnsureSort(w);const gws=mpMarketGws(w),key=mpMarketView.key,dir=mpMarketView.dir;
 const vals=new Map(arr.map(p=>[p.id,mpMarketValue(p,w,key)]));
 arr.sort((a,b)=>{const x=vals.get(a.id),y=vals.get(b.id);if(x==null)return y==null?0:1;if(y==null)return -1;return dir*(typeof x==='string'?x.localeCompare(y):x-y)});
 const pages=Math.max(1,Math.ceil(arr.length/40));MP.page=Math.min(MP.page,pages-1);
 const head=$('#mpMarketHead');if(head)head.innerHTML=mpMarketHeader(w,out);
 const ncols=MP.tab==='market'?4:3+gws.length+(MP.tab==='injuries'?1:0);
 root.innerHTML=arr.slice(MP.page*40,MP.page*40+40).map(p=>{
   const row='<tr data-mp-market-id="'+p.id+'" '+(out?'data-mp-buy="'+p.id+'"':'')+' class="'+(out&&p.price_tenths>mpAvailable(w,out)?'mp-overprice':'')+'">'+mpMarketIdentity(p,w,out);
   if(MP.tab==='market')return row+mpPriceCells(p)+'</tr>';
   return row+'<td>'+esc(p.selected_by_percent??'—')+'%</td>'+(MP.tab==='injuries'?'<td>'+esc(p.news||p.status||'—')+'</td>':'')+gws.map(g=>mpMarketCell(p,g)).join('')+mpMarketAvgCell(p,gws)+'</tr>'
 }).join('')||'<tr><td colspan="'+ncols+'">No matching players. Change your filters.</td></tr>';
 $('#mpCount').textContent=arr.length+' players · '+(MP.page+1)+'/'+pages+(MP.tab==='players'?' · GW headers sort by xPts':MP.tab==='market'?' · Actual price Δ; outlook is an estimate':'');
 $('#mpPrev').disabled=MP.page===0;$('#mpNext').disabled=MP.page>=pages-1
}
'''


# Compact Plan actions and the in-app confirmation. No shared navigation or
# replay engine changes.
ACTION_CSS=r'''
.mp-top-title{display:none}
body:has(#manualplan.active) .mp-top-title{display:block;flex:1 1 auto;min-width:0;margin:0;text-align:center;font-size:clamp(17px,2.3vw,31px);font-weight:950;font-style:italic;line-height:1.15;letter-spacing:.025em;color:var(--cyan,#49d6ee);text-shadow:0 2px 12px #23c6dd35}
#manualplan .mp-week-controls{gap:5px;position:relative;padding:5px 8px}
#manualplan .mp-week-controls>b{flex:none;font-size:15px;white-space:nowrap}
#manualplan .mp-week-controls .mp-plan-actions,#manualplan .mp-week-controls .mp-chip-controls{display:flex;align-items:center;flex-wrap:wrap;gap:4px;min-width:0}
#manualplan .mp-week-controls .mp-chip-controls{margin-left:auto}
#manualplan .mp-week-controls .mp-plan-actions .btn,#manualplan .mp-week-controls .mp-more summary{display:inline-flex;justify-content:center;align-items:center;gap:3px;min-height:36px;padding:5px 7px;font-size:13px;font-weight:800;white-space:nowrap}
#manualplan .mp-plan-actions .mp-history{background:#195eb9!important;color:white!important;border:1px solid #69a9ff!important;border-radius:7px}
#manualplan .mp-plan-actions .mp-history:disabled{opacity:.45;cursor:not-allowed}
#manualplan .mp-plan-actions .mp-history svg{width:18px;height:18px;flex:none;fill:none;stroke:currentColor;stroke-width:2.3;stroke-linecap:round;stroke-linejoin:round}
#manualplan .mp-main{overflow:visible}
#manualplan .mp-plan-actions .mp-more{position:relative}
#manualplan .mp-plan-actions .mp-more summary{cursor:pointer;border:1px solid var(--line);border-radius:6px;min-width:34px;font-size:22px;line-height:1;list-style:none}
#manualplan .mp-plan-actions .mp-more summary::-webkit-details-marker{display:none}
#manualplan .mp-plan-actions .mp-more .mp-action-menu{position:absolute;z-index:39;top:calc(100% + 4px);right:0;left:auto;min-width:180px;width:max-content;max-width:calc(100vw - 24px);padding:7px;gap:5px;display:grid;box-shadow:0 8px 26px #0007}
#manualplan .mp-plan-actions .mp-more:not([open]) .mp-action-menu{display:none}
#manualplan .mp-action-menu label{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:4px;font-size:13px}
#manualplan .mp-action-menu .btn{width:100%;justify-content:flex-start}
#manualplan .mp-plan-actions button:focus-visible,#manualplan .mp-more summary:focus-visible{outline:2px solid #79c9ff;outline-offset:2px}
#manualplan .mp-plan-ids{margin-top:0;margin-bottom:4px}
#mpResetDialog{width:min(420px,calc(100vw - 32px));max-width:calc(100vw - 32px);box-sizing:border-box;background:var(--panel,#102434);color:var(--text,#e6f3fa);border:1px solid var(--line,#45697a);border-radius:13px;padding:18px;box-shadow:0 14px 45px #0009;font-family:inherit}
#mpResetDialog::backdrop{background:#050c17b0}
#mpResetDialog h3{font-size:19px;margin:0 0 8px}
#mpResetDialog p{font-size:14px;line-height:1.45;margin:0 0 18px}
#mpResetDialog .mp-dialog-actions{display:flex;justify-content:flex-end;gap:10px}
#mpResetDialog button{min-height:42px;min-width:94px;padding:8px 16px;font-weight:900;border:0;border-radius:8px;cursor:pointer}
#mpResetDialog .mp-reset-cancel{background:var(--vx-danger,#be2340)!important;color:#fff!important;border:1px solid #e05a72}
#mpResetDialog .mp-reset-ok{background:var(--vx-confirm,#43df8c)!important;color:#000!important;border:1px solid var(--vx-confirm,#43df8c)}
#mpResetDialog button:focus-visible{outline:2px solid #72caff;outline-offset:3px}
html[data-theme=light] #mpResetDialog{filter:none}
@media(max-width:700px){body:has(#manualplan.active) .mp-top-title{flex:1 1 120px;font-size:17px}#manualplan .mp-week-controls .mp-chip-controls{margin-left:0}}
@media(max-width:420px){body:has(#manualplan.active) .top{row-gap:4px}body:has(#manualplan.active) .mp-top-title{order:1;flex:1 0 100%;font-size:18px}#manualplan .mp-week-controls .mp-plan-actions .btn{font-size:12px}}
'''

ACTION_JS=r'''
function mpPlanActions(){
 const icon=(redo=false)=>'<svg aria-hidden="true" viewBox="0 0 24 24">'+(redo?'<path d="M15 3l6 6-6 6M21 9H9a5 5 0 0 0 0 10"/>':'<path d="M9 3L3 9l6 6M3 9h12a5 5 0 0 1 0 10"/>')+'</svg>';
 const busy=MP.loading?' disabled':'';
 return '<div class="mp-plan-actions"><button type="button" class="btn mp-history" aria-label="Undo" title="Undo last edit" onclick="mpHistory()"'+(!MP.undo.length||MP.loading?' disabled':'')+'>'+icon()+'<span>Undo</span></button><button type="button" class="btn mp-history" aria-label="Redo" title="Redo last edit" onclick="mpHistory(true)"'+(!MP.redo.length||MP.loading?' disabled':'')+'>'+icon(true)+'<span>Redo</span></button><button type="button" class="btn primary" onclick="mpConfirmSave()"'+busy+'>✓ Save</button><details class="mp-more"><summary aria-label="Plan actions" title="Plan actions">⋯</summary><div class="mp-action-menu"><button type="button" class="btn" onclick="mpPlanRefresh()"'+busy+'>'+(MP.loading?'Refreshing…':'Refresh data')+'</button><button type="button" class="btn" onclick="mpReset()"'+busy+'>Reset plan</button><button type="button" class="btn" onclick="mpReset(true)"'+busy+'>Clear this and later</button><label>Initial FT <select class="input" aria-label="Initial free transfers" onchange="mpSetInitialFt(this.value)"'+busy+'>'+[0,1,2,3,4,5].map(n=>'<option value="'+n+'" '+(n===MP.draft.ft?'selected':'')+'>'+n+'</option>').join('')+'</select></label></div></details></div>'
}
function mpCloseActionMenu(){const menu=document.querySelector('#manualplan .mp-more[open]');if(menu)menu.open=false}
async function mpPlanRefresh(){
 if(MP.loading)return;
 mpCloseActionMenu();
 if(state.squad.length!==15)return toast('Load your Home squad before refreshing');
 toast('Refreshing Plan forecasts…');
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
 dialog.innerHTML='<form method="dialog"><h3 id="mpResetTitle">'+(later?'Clear this and later':'Reset Plan')+'</h3><p id="mpResetMessage">'+(later?'Clear all edits for this gameweek and later gameweeks?':'Reset all Plan edits to your Home squad?')+'</p><div class="mp-dialog-actions"><button type="submit" value="cancel" class="mp-reset-cancel" autofocus>Cancel</button><button type="submit" value="ok" class="mp-reset-ok">OK</button></div></form>';
 dialog.returnValue='cancel';
 dialog.querySelector('form').onsubmit=event=>{
   event.preventDefault();
   const confirmed=event.submitter?.value==='ok';
   dialog.close(confirmed?'ok':'cancel');
   if(confirmed&&mpApplyReset(later))toast(later?'Later Plan edits cleared':'Plan reset')
 };
 dialog.onclose=()=>{document.querySelector('#manualplan .mp-more summary')?.focus({preventScroll:true})};
 dialog.showModal()
}
document.addEventListener('click',e=>{const menu=document.querySelector('#manualplan .mp-more[open]');if(menu&&!menu.contains(e.target))menu.open=false});
document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;const d=document.querySelector('#mpResetDialog[open]');if(d){e.preventDefault();e.stopImmediatePropagation();d.close('cancel');return}const menu=document.querySelector('#manualplan .mp-more[open]');if(menu){e.preventDefault();e.stopImmediatePropagation();menu.open=false;menu.querySelector('summary')?.focus()}},true);
'''
