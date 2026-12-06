"""Home-only presentation patch. Preserve the original 9.1.0 model."""
import json
from pathlib import Path

PATCH = json.loads(Path(__file__).with_name("home_pitch_matrix.json").read_text(encoding="utf-8"))

def apply(page):
    pairs = [(PATCH["old"], PATCH["new"]), *PATCH.get("replacements", [])]
    for old, new in pairs:
        if page.count(old) != 1:
            raise RuntimeError("Home layout anchor changed: " + old[:80])
        page = page.replace(old, new, 1)
    if page.count("</style></head>") != 1:
        raise RuntimeError("Home style anchor changed")
    page = compact_matrix_header(page)
    page = readable_profile(page)
    page = forecast_history_view(page)
    page = home_net_points_view(page)
    return page.replace("</style></head>", PATCH["css"] + COMPACT_CSS + PROFILE_CSS + FORECAST_CSS + "\n</style></head>", 1)

def compact_matrix_header(page):
    """Update only the hosted Home matrix header and profile history typography."""
    old_heading = '<div class="sectionHead"><h3>20-TEAM FIXTURE MATRIX</h3><span class="tiny">NEXT 10</span></div>'
    heading = '<div class="sectionHead vxMatrixHeading"><h3 aria-label="Fixture Difficulty Rating Table"><span>FIXTURE DIFFICULTY</span> <span>RATING TABLE</span></h3></div>'
    if page.count(old_heading) != 2:
        raise RuntimeError("Home fixture heading anchor changed")
    page = page.replace(old_heading, heading)
    start = page.index("function renderTeamMatrix(){")
    end = page.index("\n", start)
    matrix = page[start:end]
    redundant = '<span class="tiny" style="margin-left:auto;align-self:center">GW${first}–GW${last}</span></div><div class="matrixSwipe">↔ SWIPE LEFT / RIGHT TO VIEW ALL GAMEWEEKS</div>'
    if matrix.count(redundant) != 1:
        raise RuntimeError("Home matrix toolbar anchor changed")
    matrix = matrix.replace(redundant, '</div>')
    for mode in ("FDR", "XG", "CS"):
        condition = "${mode==='" + mode + "'?'active':''}"
        old_button = 'class="matrixMode ' + condition + '" onclick="setMatrixMode(\'' + mode + '\')"'
        new_button = 'class="matrixMode vxMatrixTab-' + mode.lower() + ' ' + condition + '" aria-pressed="${mode===\'' + mode + '\'}" onclick="setMatrixMode(\'' + mode + '\')"'
        if matrix.count(old_button) != 1:
            raise RuntimeError("Home mode button anchor changed")
        matrix = matrix.replace(old_button, new_button)
    return page[:start] + matrix + page[end:]


COMPACT_CSS = """
#pitch .homeMatrix{padding-top:6px}
#pitch .homeMatrix .vxMatrixHeading{display:block;text-align:center;margin:0 0 3px!important;padding:0}
#pitch .homeMatrix .vxMatrixHeading h3{margin:0!important;padding:0;font-size:clamp(14px,1.35vw,19px)!important;font-weight:900;line-height:1.2;letter-spacing:.035em}
#pitch .homeMatrix .vxMatrixHeading h3 span:first-child{color:#168b63}
#pitch .homeMatrix .vxMatrixHeading h3 span:last-child{color:#236db6}
html[data-theme=dark] #pitch .homeMatrix .vxMatrixHeading h3 span:first-child{color:#55efab}
html[data-theme=dark] #pitch .homeMatrix .vxMatrixHeading h3 span:last-child{color:#64b5ff}
#pitch .homeMatrix .matrixModes{display:flex;justify-content:center;align-items:center;flex-wrap:nowrap;gap:5px;margin:0 0 4px!important;padding:0}
#pitch .homeMatrix .matrixModes .matrixMode{flex:1 1 auto;min-width:0;white-space:normal;min-height:28px;padding:4px 5px!important;line-height:1.15;border-radius:7px;border:1px solid var(--vx-tab-edge);background:var(--vx-tab-bg)!important;color:var(--vx-tab-ink)!important;box-shadow:none}
#pitch .homeMatrix .vxMatrixTab-fdr{--vx-tab-edge:#22b88b;--vx-tab-bg:#d5f8e9;--vx-tab-ink:#07533e;--vx-tab-active:#087c59}
#pitch .homeMatrix .vxMatrixTab-xg{--vx-tab-edge:#478ee0;--vx-tab-bg:#dcecff;--vx-tab-ink:#124d90;--vx-tab-active:#235db3}
#pitch .homeMatrix .vxMatrixTab-cs{--vx-tab-edge:#b38ae8;--vx-tab-bg:#f1e5ff;--vx-tab-ink:#61319c;--vx-tab-active:#7540b3}
#pitch .homeMatrix .matrixModes .matrixMode.active{background:var(--vx-tab-active)!important;color:#fff!important;box-shadow:0 2px 5px #0003}
#pitch .homeMatrix .matrixModes .matrixMode:focus-visible{outline:2px solid var(--vx-tab-edge);outline-offset:2px}
.mp-profile .mp-table{font-size:15px!important;font-variant-numeric:tabular-nums}
.mp-profile .mp-table th,.mp-profile .mp-table td{font-size:15px!important;padding:8px 7px;line-height:1.35}
.mp-profile .mp-table th{font-weight:800}
.mp-profile .mp-table td:first-child,.mp-profile .mp-table th:first-child{text-align:left}
.mp-profile #mpProfileDetail h3{font-size:20px;line-height:1.2;margin:14px 0 9px}
.mp-profile .mp-tablewrap{overflow-x:auto;max-width:100%}
"""

def readable_profile(page):
    """Profile-only fixture and typography presentation."""
    start = page.index("function mpRenderProfile(){")
    end = page.index("\n", start)
    render = page[start:end]
    fixture = '<div class="mp-weektable">${p.weeks.map((x,i)=>`<div><small>GW${x.gw}</small>${mpFixture(p,i)}<b>${mpFmt(mpNum(x.xpts))}</b></div>`).join(\'\')}</div>'
    if render.count(fixture) != 1:
        raise RuntimeError("Profile fixture strip anchor changed")
    render = render.replace(fixture, '${vxProfileFixtureTable(p)}')
    render = render.replace('${badgeTag(p)} ${vxTeamText(p.team_id??p.team_short,p.team)}', '${vxProfileClub(p.team_id??p.team_short,p.team)}')
    page = page[:start] + render + page[end:]
    start = page.index("function mpProfileBody(p,d,w){")
    end = page.index("\n", start)
    body = page[start:end]
    body = body.replace('${esc(r.opponent)}', '${vxProfileClub(r.opponent,r.opponent)}')
    body = body.replace("esc(f.opp_short)+' ('", "vxProfileClub(f.opp_short,f.opp_short)+' ('")
    body = body.replace('${mpFixture(p,i)}', '${vxProfileFixtureCell(p,x.gw)}')
    page = page[:start] + PROFILE_JS + "\n" + body + page[end:]
    start = page.index("function vxProfileSummary(p,d,w){")
    end = page.index("\n", start)
    summary = page[start:end]
    summary = summary.replace("(team?teamBadge(team):'')+vxTeamText(o,o)", "vxProfileClub(o,o)")
    return page[:start] + summary + page[end:]


PROFILE_JS = r"""
function vxProfileClub(key,label){let team=vxFindTeam(key);return '<span class="vxProfileClub">'+vxTeamText(key,label)+(team?teamBadge(team):'')+'</span>'}
function vxProfileFixtureCell(p,gw){let week=mpHomeWeek(p,gw);if(!week)return '<div class="matrixCell blank">—</div>';let html=matrixCell(week,'FDR');for(let f of week.fixtures||[]){let name=vxTeamText(f.opp_short,f.opp_short);html=html.replace(name,vxProfileClub(f.opp_short,f.opp_short))}return html}
function vxProfileFixtureTable(p){let weeks=p.weeks||[];if(!weeks.length)return '<p class="tiny">Fixture data unavailable.</p>';return '<div class="vxProfileFixtureScroll" tabindex="0" aria-label="Upcoming fixture difficulty"><table class="vxProfileFixtureTable"><thead><tr><th>GAMEWEEK</th>'+weeks.map(w=>'<th scope="col">GW'+esc(w.gw)+'</th>').join('')+'</tr></thead><tbody><tr><th scope="row">FDR</th>'+weeks.map(w=>'<td>'+vxProfileFixtureCell(p,w.gw)+'</td>').join('')+'</tr><tr><th scope="row">xPts</th>'+weeks.map(w=>'<td><b>'+mpFmt(mpNum(w.xpts))+'</b></td>').join('')+'</tr></tbody></table></div>'}
"""

PROFILE_CSS = """
/* Player profile only. Preserve the canonical FDR cells and model. */
.mp-profile .mp-profsect h4,.mp-profile #mpProfileDetail h3{color:#55efab!important;font-size:18px!important;font-weight:850;line-height:1.3;letter-spacing:.025em}
html[data-theme=light] .mp-profile .mp-profsect h4,html[data-theme=light] .mp-profile #mpProfileDetail h3{color:#087b34!important;filter:hue-rotate(180deg) invert(1)}
.mp-profile .mp-profsect h4 span{font-size:16px!important}
.mp-profile .mp-transfernums{font-size:16px!important}
.mp-profile .mp-chart>div{min-height:115px;flex:1 0 32px}
.mp-profile .mp-chart span,.mp-profile .mp-chart small{font-size:14px!important;font-weight:750;line-height:1.4}
.mp-profile .mp-profsect .tiny,.mp-profile .mp-statrow,.mp-profile .mp-pointsummary small,.mp-profile .vxProfileKpis small,.mp-profile .vxProfileForm small,.mp-profile .vxProfileForm span,.mp-profile .mp-profilefixtures>div{font-size:15px!important;line-height:1.4}
.mp-profile .vxProfileKpis b,.mp-profile .vxProfileForm b{font-size:18px!important}
.mp-profile .mp-statrow b{font-size:16px!important}
.mp-profile .vxProfileClub{display:inline-flex!important;align-items:center;gap:4px;white-space:nowrap;vertical-align:middle;font-size:inherit!important}
.mp-profile .vxProfileClub .teamBadge{display:inline-block!important;width:18px!important;height:18px!important;object-fit:contain;flex:0 0 18px!important;margin:0!important}
.mp-profile .vxProfileFixtureScroll{overflow-x:auto;max-width:100%;padding:2px 0 8px;scrollbar-width:thin}
.mp-profile .vxProfileFixtureTable{border-collapse:separate;border-spacing:3px 3px;min-width:100%;width:max-content;font-size:14px;font-family:Arial,"Liberation Sans",sans-serif;text-align:center;font-variant-numeric:tabular-nums}
.mp-profile .vxProfileFixtureTable th{white-space:nowrap;padding:3px 4px;font-weight:800}
.mp-profile .vxProfileFixtureTable td{min-width:64px;padding:0;vertical-align:middle}
.mp-profile .vxProfileFixtureTable .matrixCell,.mp-profile .mp-profilefixtures .matrixCell{display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:44px;min-width:62px;gap:3px;padding:4px 3px;margin:0;line-height:1.2;border-radius:5px}
.mp-profile .vxProfileFixtureTable .matrixCell b,.mp-profile .mp-profilefixtures .matrixCell b{font-size:16px!important}
.mp-profile .vxProfileFixtureTable .matrixCell small,.mp-profile .mp-profilefixtures .matrixCell small{font-size:12px!important;white-space:nowrap}
.mp-profile .vxProfileFixtureTable tbody tr:last-child b{font-size:15px}
.mp-profile .vxProfileFixtureTable th:first-child{font-size:13px}
"""

def forecast_history_view(page):
    """Reuse the existing player pool, gameweek matrix and history table controls."""
    def once(old, new):
        nonlocal page
        if page.count(old) != 1:
            raise RuntimeError("Forecast view anchor changed: " + old[:80])
        page = page.replace(old, new, 1)
    once("let vxHistoryMetric='total_points';", "let vxHistoryMetric='xpts';")
    once("const vxHistoryMetrics=[", "const vxHistoryMetrics=[['xpts','xPts FORECAST'],")
    once("history:{k:'avg',dir:-1},injury:", "history:{k:'avg',dir:-1},forecast:{k:'avg',dir:-1},injury:")
    once("history:0,injury:0", "history:0,forecast:0,injury:0")
    once("function vxRenderHistory(players,tmap){", FORECAST_JS + "\nfunction vxRenderHistory(players,tmap){\n if(vxHistoryMetric==='xpts'){vxRenderForecast(players,tmap);return}")
    once("vxHomePages.history=0;homeRender()", "vxHomePages.history=0;vxHomePages.forecast=0;homeRender()")
    return page

FORECAST_JS = r"""
function vxForecastSelect(){
 return '<select class="input vxHistorySelect" aria-label="Gameweek statistic" data-vx-focus="history-metric" onchange="vxHistoryMetric=this.value;vxHomePages.history=0;vxHomePages.forecast=0;homeRender()">'+vxHistoryMetrics.map(([k,l])=>'<option value="'+k+'" '+(k===vxHistoryMetric?'selected':'')+'>'+esc(l)+'</option>').join('')+'</select>'
}
let vxForecastPlayers=[],vxForecastBusy=false,vxForecastAttempt=0,vxForecastAt=0,vxForecastError='';
let vxPastArchive=null,vxPastKey='',vxPastBusy=false,vxPastAttempt=0,vxPastError='';
function vxPastSeason(){
 const year=Number(String(HOME.data?.events?.find(e=>+e.id===1)?.deadline_time||'').slice(0,4));
 return Number.isInteger(year)&&year>=2000&&year<2100?year+'-'+String((year+1)%100).padStart(2,'0'):''
}
async function vxPastRefresh(season,gw,force=false){
 const key=season+':'+gw;
 if(!season||!Number.isInteger(gw)||gw<1||gw>38)return;
 if(vxPastKey===key&&(vxPastBusy||(!force&&(vxPastArchive||Date.now()-vxPastAttempt<60000))))return;
 vxPastKey=key;vxPastArchive=null;vxPastError='';vxPastBusy=true;vxPastAttempt=Date.now();
 try{
   const d=await api('/api/historical-forecast?season='+encodeURIComponent(season)+'&before_gw='+gw);
   if(d?.season!==season||+d.before_gw!==gw||d.family!=='phase12'||!d.players)throw Error('Historical archive identity mismatch');
   if(vxPastKey===key)vxPastArchive=d;
 }catch(e){if(vxPastKey===key)vxPastError=e.message||'Historical archive unavailable'}
 finally{if(vxPastKey===key){vxPastBusy=false;homeRender()}}
}
const VX_FORECAST_REFRESH=300000;
async function vxForecastRefresh(force=false){
 if(vxForecastBusy||(!force&&(Date.now()-vxForecastAttempt<60000||Date.now()-vxForecastAt<VX_FORECAST_REFRESH)))return;
 vxForecastBusy=true;vxForecastAttempt=Date.now();vxForecastError='';
 try{
   const d=await api('/api/players?horizon=10');
   if(!Array.isArray(d?.players)||!d.players.length)throw Error('No VORTEX forecast data returned');
   vxForecastPlayers=d.players;vxForecastAt=Date.now();
 }catch(e){vxForecastError=e.message||'Forecast unavailable';if(force)toast(vxForecastError)}
 finally{vxForecastBusy=false;homeRender()}
}
function vxForecastRetry(){void vxPastRefresh(vxPastSeason(),Number(state.teamMatrix?.gw),true);return vxForecastRefresh(true)}
setInterval(()=>{if(document.visibilityState==='visible'&&$('#pitch')?.classList.contains('active')&&vxHistoryMetric==='xpts')vxForecastRefresh()},60000);
function vxRenderForecast(players,tmap){
 const root=$('#homeHistory');if(!root)return;
 const gw=Number(state.teamMatrix?.gw),gws=Number.isInteger(gw)&&gw>=1&&gw<=38?Array.from({length:Math.min(5,39-gw)},(_,i)=>gw+i):[];
 const pool=new Map([...(state.playerDb||[]),...vxForecastPlayers].filter(p=>!p._fallback&&Array.isArray(p.weeks)&&p.weeks.some(w=>+w.gw===gw)).map(p=>[+p.id,p]));
 const season=vxPastSeason(),key=season+':'+gw,past=vxPastKey===key?vxPastArchive:null;
 if(season&&gws.length)void vxPastRefresh(season,gw);
 const rows=players.filter(p=>!p.removed&&pool.has(+p.id)).map(p=>{
   const model=pool.get(+p.id),hist=past?.players?.[p.id+':'+p.code],r={p,model,player:p.web_name,avg:mpNum(hist?.avg),hist};
   for(const g of gws)r['gw'+g]=mpNum(model.weeks.find(w=>+w.gw===g)?.xpts);
   return r
 });
 if(gws.length&&players.length&&document.visibilityState==='visible'&&$('#pitch')?.classList.contains('active'))void vxForecastRefresh();
 if(!gws.length||!rows.length){
   const message=vxForecastError?'Forecast refresh failed: '+vxForecastError:'Loading VORTEX player forecasts and canonical fixtures…';
   vxHomePut(root,'<div class="hp"><div class="hpHead"><h3>PAST + NEXT 5 GW FORECAST</h3>'+vxForecastSelect()+'</div><div class="hpEmpty" role="status">'+esc(message)+'</div><button class="btn" onclick="vxForecastRetry()">RETRY</button></div>');return
 }
 const sort=vxHomeSortState.forecast;
 if((sort.k==='avg'&&!past?.available_gameweeks?.length)||(sort.k.startsWith('gw')&&!gws.includes(+sort.k.slice(2))))sort.k='gw'+gw;
 const cols=[['player','PLAYER'],['avg',gw>1?'AVG xPts GW1–'+(gw-1):'PAST xPts'],...gws.map(g=>['gw'+g,'GW'+g])];
 const historyNote=past?.available_gameweeks?.length?'Historical Phase 12 research forecasts · '+past.available_gameweeks.length+'/'+past.expected_gameweeks+' GW captured. Latest genuine pre-deadline snapshot per settled GW; exact model only.':'Historical VORTEX xPts archive unavailable for this window'+(vxPastKey===key&&vxPastBusy?' (checking local archive)':'')+'.';
 const note=historyNote+' Past values are never reconstructed from actual points or official ep_next. Future xPts uses the existing player model. — = unavailable.'+(vxPastError&&vxPastKey===key?' History refresh failed.':'')+(vxForecastError?' Refresh failed; showing available forecasts.':vxForecastAt?' Updated '+new Date(vxForecastAt).toLocaleTimeString()+'.':'');
 const markup=vxHomePaged('forecast','PAST + NEXT 5 GW FORECAST',vxForecastSelect(),cols,rows,r=>'<tr><td>'+vxHomePlayer(r.p,tmap)+'</td><td class="vxForecastPast" title="'+esc(r.hist?(r.hist.sample_count+'/'+past.expected_gameweeks+' gameweeks; Phase 12 research forecast'):'No authentic historical forecast')+'">'+mpFmt(r.avg)+(r.hist&&r.hist.sample_count>0?'<span class="tiny" style="display:block">'+r.hist.sample_count+'/'+past.expected_gameweeks+' GW</span>':'')+'</td>'+gws.map(g=>{
   const canonical=mpHomeWeek(r.model,g),fx=canonical?mpCompactVenue(sharedFixtureChip(r.model,g,'vxForecastFixture')):'<span class="vxForecastFixture blank">—</span>';
   return '<td class="vxForecastCell">'+fx+'<b class="vxForecastPoints">'+mpFmt(r['gw'+g])+'</b></td>'
 }).join('')+'</tr>',note,10);
 vxHomePut(root,markup)
}
"""

FORECAST_CSS = """
#pitch #homeHistory .vxTable-forecast{font-family:var(--vx-font,Inter,system-ui,sans-serif);font-variant-numeric:tabular-nums;border-collapse:collapse!important}
#pitch #homeHistory .vxTable-forecast th:first-child{width:30%!important}
#pitch #homeHistory .vxTable-forecast th:nth-child(2){width:15%!important}
#pitch #homeHistory .vxTable-forecast th:not(:first-child),#pitch #homeHistory .vxTable-forecast td:not(:first-child){text-align:center}
#pitch #homeHistory .vxTable-forecast td,#pitch #homeHistory .vxTable-forecast th{border-bottom:1px solid var(--line);padding:5px 3px!important}
#pitch #homeHistory .vxForecastFixture{display:block;border-radius:5px;padding:3px 1px;font-family:inherit;font-weight:800;font-size:clamp(10px,1vw,13px);line-height:1.15;white-space:nowrap;margin:1px 0;text-align:center}
#pitch #homeHistory .vxForecastPoints{display:block;font-family:inherit;font-variant-numeric:tabular-nums;font-weight:800;font-size:14px!important;color:var(--text);line-height:1.3;margin-top:3px}
#pitch #homeHistory .vxForecastPast{color:var(--muted)}
#pitch #homeHistory .vxTable-history,#pitch #homeHistory .vxTable-history td,#pitch #homeHistory .vxTable-history th,#pitch #homeHistory .vxTable-history b{font-family:var(--vx-font,Inter,system-ui,sans-serif);font-variant-numeric:tabular-nums}
#pitch #homeHistory .vxTable-history td,#pitch #homeHistory .vxTable-history th{border-color:var(--line)}
@media(max-width:699px){#pitch #homeHistory .vxTable-forecast{min-width:560px!important}#pitch #homeHistory .vxHomeScroll:has(.vxTable-forecast){overflow-x:auto!important;overflow-y:hidden!important;max-width:100%}}
"""

def home_net_points_view(page):
    """Present official transfer costs once on Home, without changing scoring math."""
    def once(old, new):
        nonlocal page
        if page.count(old) != 1:
            raise RuntimeError("Home score anchor changed: " + old[:80])
        page = page.replace(old, new, 1)
    once("state.entry=d.entry||state.entry;state.history=d.history||state.history;", "state.entry=d.entry||state.entry;state.history=d.history||state.history;state.homeHit=d.public_picks_available?{manager:String(mid),gw:Number(d.gw),cost:mpNum(d.entry_history?.event_transfers_cost)}:null;")
    once("function topSummary(){let sc=liveScore()", HOME_NET_JS + "\nfunction topSummary(){let sc=vxHomeNetScore()")
    once("${(+sc.value||0).toFixed(sc.label==='LIVE'?0:1)}</b><span>${sc.label}</span>", "${sc.display}</b><span>${sc.label}</span>${sc.detail}")
    return page

HOME_NET_JS = r"""
function vxHomeNetScore(){
 const sc=liveScore(),gross=Number(sc.value)||0;
 if(sc.label!=='LIVE')return {...sc,display:gross.toFixed(1),detail:''};
 const id=String(state.managerId||''),gw=Number(state.gw);
 // Only deduct a cost for the official published squad for the same manager and GW.
 if(state.source!=='manager'||!id||String(state.entry?.id||'')!==id)
   return {...sc,label:'LIVE GROSS',display:gross.toFixed(0),detail:''};
 const pick=state.homeHit,history=state.history?.current?.find(r=>Number(r.event)===gw);
 const hit=pick?.manager===id&&pick.gw===gw&&pick.cost!=null?mpNum(pick.cost):mpNum(history?.event_transfers_cost);
 if(hit==null||hit<0)return {...sc,label:'LIVE GROSS',display:gross.toFixed(0),detail:''};
 const net=gross-hit;
 return {...sc,value:net,label:'LIVE NET',display:net.toFixed(0),detail:hit?'<small class="vxNetBreakdown" aria-label="Gross points minus transfer hits equals net points">'+gross.toFixed(0)+' − '+hit.toFixed(0)+' = '+net.toFixed(0)+'</small>':''}
}
"""
