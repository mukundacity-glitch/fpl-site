/* P2 contract fixture. Real renderer and request builder; test-only squad, API boundary stub. */
'use strict';
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const {buildContext} = require('./test_gg2_phase4.js');
const hash = value => crypto.createHash('sha256').update(value).digest('hex');
const json = x => JSON.parse(JSON.stringify(x));

function setup(source) {
  const calls=[];
  const env=buildContext(calls, source);
  env.ctx.vxBbEnsureInstantPlanner();
  env.ctx.renderPlanner();
  return {...env,calls};
}
async function baseline(source) {
  const env=setup(source), {ctx,state,hostEl,fetchedBodies}=env;
  const pages={};
  for (const tab of ['planner','projections','edit']) {
    state.tpTab=tab;ctx.renderPlanner();pages[tab]=hash(hostEl.innerHTML);
  }
  state.tpTab='planner';ctx.renderPlanner();
  await ctx.tpRunCustomSolver();
  return {pages,request:hash(JSON.stringify(fetchedBodies[0]))};
}
function fixture() {
 const {ctx,state,hostEl}=setup();
 state.tpTab='solver';
 // Test-only completed response: use the P1 actual solver result's summary,
 // with the existing DOM fixture for player rows. No real manager data.
 const sample=JSON.parse(fs.readFileSync(require('node:path').join(__dirname,'../docs/SOLVER_P1_BASELINE.json'),'utf8'))[1];
 const current=state.teamPlanner.data.paths[0];
 const ranked=sample.paths.filter(p=>p.id!=='baseline').map((p,i)=>({
   ...json(current),...p,label:'Fixture plan '+(i+1),plan_rank:i+1,is_top_plan:true,
   weeks:p.weeks.map((w,wi)=>({...json(current.weeks[wi]),...w}))
 }));
 state.teamPlanner.data.paths=[current,...ranked];
 state.teamPlanner.data.recommended_path_id=ranked[0].id;
 state.teamPlanner.data.strategy={mode:'Normal',status:'active',objective:'Sustainable expected points relative to published rivals.',note:'Fixture only; no future transfer predictions.',sample:3,published_gw:16,league_name:'Synthetic league',own_rank:2,leader_gap:12,recent_transfers:5,rivals:[{rank:1,expected_swing:4.2,observed_recent_transfers:2,recent_buys:['Player 16'],recent_sells:['Player 13']}],incoming:[{name:'Player 16',ownership_percent:33.3}]};
 ctx.renderPlanner();
 return hostEl.innerHTML;
}
async function run() {
 if(process.argv[2]==='--baseline'){
   console.log(JSON.stringify(await baseline(fs.readFileSync(process.argv[3],'utf8'))));return;
 }
 if(process.argv[2]==='--fixture'){process.stdout.write(fixture());return;}
 const expected=JSON.parse(fs.readFileSync(require('node:path').join(__dirname,'fixtures','solver-p2-baseline.json'),'utf8'));
 assert.deepEqual(await baseline(),expected,'Non-Solver tabs and default request must match the P1 fixture byte-for-byte');
 const {ctx,state,hostEl,fetchedBodies,calls}=setup();
 state.tpTab='solver';ctx.renderPlanner();
 assert.match(hostEl.innerHTML,/tp-solver-focused/);
 assert.match(hostEl.innerHTML,/aria-label="Plan mode"/);
 assert.match(hostEl.innerHTML,/selected mini-league/);
 assert.match(hostEl.innerHTML,/type="range" min="1" max="10"/);
 assert.match(hostEl.innerHTML,/RUN SOLVER/);
 assert.match(hostEl.innerHTML,/tpPitch/);
 assert(!hostEl.innerHTML.includes('Max bench value'),'Advanced parameters hidden by default');
 assert(!hostEl.innerHTML.includes('Search player to exclude'),'Constraints hidden by default');
 const original = json(state.tpSolverCfg);
 const before=calls.length;
 for(const mode of ['Template','Normal','Aggressive']){
   ctx.tpSetSolverPlanMode(mode);ctx.renderPlanner();
   assert.match(hostEl.innerHTML,new RegExp('value="'+mode+'" selected'));
   await ctx.tpRunCustomSolver();
   const req = fetchedBodies.at(-1);
   assert.equal(req.planning_mode,mode,'Explicit strategy only in Solver');
   assert.equal(req.planning_manager_id,null);
   assert.equal(req.planning_league_id,null);
   assert.equal(req.custom_solver.auto_chips,true);
   const {planning_mode,planning_manager_id,planning_league_id,...legacy}=json(req);
   legacy.custom_solver.auto_chips=false;
   assert.equal(hash(JSON.stringify(legacy)),expected.request,'All non-strategy payload fields unchanged');
 }
 assert.deepEqual(json(state.tpSolverCfg),original,'Mode must not mutate solver parameters');
 assert.equal(calls.length,before,'Draft mode must not fetch manager data');
 for (const value of [1,2,5,10]){
   ctx.tpSetSolverHorizon(value);
   await ctx.tpRunCustomSolver();
   const body=fetchedBodies.at(-1);
   assert.equal(body.horizon,value);
   assert.equal(body.custom_solver.search_horizon,value);
   assert.deepEqual({...json(body.custom_solver),search_horizon:10},json(fetchedBodies[0].custom_solver));
 }
 // Existing mini-league directory, selected membership, and no cross-account reuse.
 state.source='manager'; state.managerId='12345'; state.teamStateStatus='verified';
 ctx.api=async url=>{ if(url!=='/api/mini-leagues/12345') return {};
   return {id:12345,source_time:Date.now()/1000,leagues:[{id:111,kind:'classic',name:'League A'},{id:222,kind:'classic',name:'League B'},{id:333,kind:'h2h',name:'H2H'}]}; };
 ctx.tpSetSolverPlanMode('Normal');
 await new Promise(r=>setTimeout(r,20));
 assert.match(hostEl.innerHTML,/League A/); assert.match(hostEl.innerHTML,/League B/);
 assert(!hostEl.innerHTML.includes('>H2H<'));
 ctx.tpSetSolverLeague('222'); await ctx.tpRunCustomSolver();
 assert.equal(fetchedBodies.at(-1).planning_manager_id,12345);
 assert.equal(fetchedBodies.at(-1).planning_league_id,222);
 state.source='draft';state.managerId='';state.teamStateStatus=null;
 // Other panels' solve requests stay identical even after using the range.
 ctx.tpSetSolverHorizon(2);state.tpTab='planner';await ctx.tpRunCustomSolver();
 assert.equal(hash(JSON.stringify(fetchedBodies.at(-1))),expected.request);
 state.tpTab='solver';ctx.renderPlanner();
 ctx.tpToggleSolverConstraints();
 assert.match(hostEl.innerHTML,/Search player to exclude/);
 ctx.tpToggleSolverConstraints();
 assert(!hostEl.innerHTML.includes('Search player to exclude'));
 // Empty state and existing panel navigation remain unchanged.
 state.tpTab='projections';ctx.renderPlanner();assert(!hostEl.innerHTML.includes('tp-solver-focused'));
 state.tpTab='edit';ctx.renderPlanner();assert(!hostEl.innerHTML.includes('tp-solver-focused'));
 console.log('Solver P3: P1 request and other tabs match; Solver-only mode selection, 1–10 horizon, constraints and scope passed');
}
run().catch(e=>{console.error(e);process.exit(1)});
