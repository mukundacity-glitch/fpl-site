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
  state.tpTab='solver';ctx.renderPlanner();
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
 assert.match(hostEl.innerHTML,/Mode selection is a preview/);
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
   assert.equal(hash(JSON.stringify(fetchedBodies.at(-1))),expected.request,'Mode is UI-only');
 }
 assert.deepEqual(json(state.tpSolverCfg),original,'Mode must not mutate solver parameters');
 assert.equal(calls.length,before,'Mode selection does not fetch new data');
 for (const value of [1,2,5,10]){
   ctx.tpSetSolverHorizon(value);
   await ctx.tpRunCustomSolver();
   const body=fetchedBodies.at(-1);
   assert.equal(body.horizon,value);
   assert.equal(body.custom_solver.search_horizon,value);
   assert.deepEqual({...json(body.custom_solver),search_horizon:10},json(fetchedBodies[0].custom_solver));
 }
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
 console.log('Solver P2: P1 request and other tabs match; modes UI-only; 1–10 horizon, constraints and scope passed');
}
run().catch(e=>{console.error(e);process.exit(1)});
