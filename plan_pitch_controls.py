"""Plan-only hosted pitch action and transfer summary improvements."""


def apply(page):
    old="if(!MP.subId)return mpProfile(id,'plan');"
    if page.count(old)!=1:
        raise RuntimeError("Plan pitch click anchor changed")
    page=page.replace(old,"if(!MP.subId)return mpPlayer(id,true);",1)
    # Wrap the original pitch button with sibling quick actions, never nest buttons.
    page=page.replace("</style></head>",CSS+"\n</style></head>",1)
    return page.replace("</script></body></html>",JS+"\n</script></body></html>",1)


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
mpTransferSummary=function(w){
 const chains=mpTransferChains(w),step=MP.draft.steps[w.gw]||{},changes=[step.xi?'Lineup updated':'',step.cap!=null||step.vice!=null?'Captaincy updated':'',w.chip?CHIP_NAMES[w.chip]:''].filter(Boolean);
 return '<section class="mp-moves mp-transfer-summary" aria-live="polite"><div class="mp-transfer-heading"><b>GW'+w.gw+' TRANSFERS</b><span class="'+(w.hits?'mp-hit':'mp-positive')+'">'+(w.hits?'−'+4*w.hits+' pts':w.n?'0 pts hit':w.nextFt+' FT next GW')+'</span></div>'+
 (chains.length?'<div class="mp-transfer-pills">'+chains.map(m=>'<div class="mp-transfer-row"><span class="mp-transfer-out">'+esc(m.out)+' <span class="mp-transfer-price">'+money(m.out_price)+'</span></span><span aria-hidden="true">→</span><span class="mp-transfer-in">'+esc(m.in)+' <span class="mp-transfer-price">'+money(m.in_price)+'</span></span><button type="button" class="mp-transfer-reset" aria-label="Undo transfer '+esc(m.out)+' to '+esc(m.in)+'" onclick="mpUndoTransfer('+m.out_id+')">×</button></div>').join('')+'</div>':'<div class="mp-roll">'+(MP.out?'Replacement pending':w.chip==='WC'||w.chip==='FH'?'No transfers yet · chip active':'No transfers / roll')+'</div>')+
 (changes.length?'<small class="mp-plan-changes">'+esc(changes.join(' · '))+'</small>':'')+(w.chip==='FH'?'<small>Free Hit squad reverts next week.</small>':'')+'</section>'
};
'''
