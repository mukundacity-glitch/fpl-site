const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const path=require('node:path');
const src=fs.readFileSync(path.join(__dirname,'../vortex_continuity.py'),'utf8');
const actual=src.split("_PREVIEW_WORKSPACE_JS = r'''")[1].split("\n'''")[0];
let calls=[],active='#manualplan.active',status={status:'pending',code:'ROSTER_CHANGED',gameweek:19,official_players:695,published_players:692},recover,draws=0,solves=0;
const teams=Array.from({length:20},(_,i)=>({id:i+1,short_name:'T'+(i+1)}));
const fixture={id:101,event:19,team_h:1,team_a:2,kickoff_time:'2027-01-01T18:30:00Z'};
const elems={};
const shell={prepend:n=>{elems[n.id]=n}};
function makeNode(){return {id:'',className:'',textContent:'',setAttribute(){},remove(){delete elems[this.id]}}}
let clock=1798680000000;
class TestDate extends Date { static now(){return clock;} }
const C={console,Date:TestDate,document:{visibilityState:'visible',querySelector:s=>s==='main.shell'?shell:s===active?{}:null,getElementById:id=>elems[id]||null,createElement:makeNode,addEventListener:()=>{}},
 state:{squad:Array.from({length:15},(_,i)=>({id:i+1})),catalog:{teams,events:[{id:19,is_next:true}]},managerId:'123',source:'manager',gw:18,bank:9},
 MP:{data:{gw:19,horizon:11,_workspaceOnly:true},weeks:[{gw:19}],wi:0,key:'123',workspaceChecking:false},
 mpKey:()=> '123',renderManualPlan:()=>{},mpLoad:()=>{},mpPlanRefresh:()=>{},
 mpFxTeam:()=>({weeks:[null]}),mpMarketWeek:()=>null,mpFxEnsure:()=>{},mpCardForecasts:(p)=>[19,23].map(g=>'<div title="GW'+g+' · '+(C.mpMarketWeek(p,g)?.fixtures?.[0]?.opp_short||'Blank')+'"></div>').join(''),
 mpRefreshPitchForecasts:()=>{draws++},mpDrawMarket:()=>{},enrichOfficialRoster:async()=>{calls.push('enrich')},
 managerSyncSeq:1,managerSyncPending:false,
 tpLoad:async()=>{solves++;},renderPlanner:()=>{},
 setTimeout:()=>{},setInterval:fn=>{recover=fn;},
 api:async(url)=>{calls.push(url);if(url==='/api/preview-forecast-status')return status;
 if(url.startsWith('/api/home-fixtures?gw=')){let gw=Number(url.split('=')[1]);return {source:'Official FPL',stale:false,gameweek:gw,teams:gw===19?teams.slice(0,2):[],fixtures:gw===19?[fixture]:[]};}throw Error('Unexpected request '+url);}
};C.window=C;vm.createContext(C);vm.runInContext(actual,C);
async function flush(){for(let i=0;i<12;i++)await new Promise(r=>setImmediate(r));}
(async()=>{
 const player={team_id:1};assert.match(C.mpCardForecasts(player,{}),/Fixtures pending/);
 await C.mpFxEnsure();
 const official=C.mpMarketWeek(player,19);
 assert.equal(official.fixtures[0].opp_short,'T2');assert.equal(official.fixtures[0].home,true);assert.equal(official.fixtures[0].fdr,null);
 assert.equal(C.mpMarketWeek({team_id:2},19).fixtures[0].home,false);
 assert.equal(C.mpMarketWeek({team_id:3},19).fixtures.length,0);
 assert.match(C.mpCardForecasts(player,{}),/GW19 · T2/);assert.match(C.mpCardForecasts({team_id:3},{}),/GW19 · Blank/);
 assert.ok(calls.filter(c=>c.startsWith('/api/home-fixtures')).length===5);
 active='#planner.active';await C.vxPreviewCheckOptimize();assert.equal(solves,0);
 assert.equal(calls.filter(c=>c==='/api/preview-forecast-status').length,1);
 recover();await flush();assert.equal(solves,0);
 clock+=121000;status={status:'eligible',code:'RECEIPT_MATCH',gameweek:19,official_players:695,published_players:695,edition:'a'.repeat(64),history_pending_gameweek:18};
 recover();await flush();assert.equal(solves,1);
 recover();await flush();assert.equal(solves,1);
 assert.ok(draws>0);
 assert.match(elems['vx-provider-history-notice'].textContent,/GW18 provider statistics pending.*GW17/);
 clock+=121000;delete status.history_pending_gameweek;
 await C.vxPreviewCheckOptimize();
 assert.equal(elems['vx-provider-history-notice'],undefined);
 status={status:'pending',code:'STALE_EDITION',stale_usable:false,gameweek:19,official_players:695,published_players:695,edition:'b'.repeat(64)};
 clock+=121000;
 await C.vxPreviewCheckOptimize();
 assert.equal(solves,2);
 status={status:'pending',code:'STALE_EDITION',stale_usable:true,gameweek:19,official_players:695,published_players:695,edition:'b'.repeat(64)};
 clock+=121000;
 await C.vxPreviewCheckOptimize();
 assert.equal(solves,3);
 await C.enrichOfficialRoster('123',1);
 assert.ok(calls.includes('enrich'));

 console.log('PASS: official fixture identity, pending vs blank, no fabricated FDR, mismatch gating, publication recovery, bounded retry');
})().catch(e=>{console.error(e);process.exitCode=1;});
