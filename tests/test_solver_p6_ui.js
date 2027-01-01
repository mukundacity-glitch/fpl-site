'use strict';
const assert=require('node:assert/strict');
const {buildContext}=require('./test_gg2_phase4.js');
(async()=>{
 const {ctx,state,hostEl,fetchedBodies}=buildContext();
 ctx.vxBbEnsureInstantPlanner();state.tpTab='solver';ctx.renderPlanner();
 assert.match(hostEl.innerHTML,/Auto · Compare chip plans/);
 state.tpOpt.chipPlan={TC:20,TC_2:19};state.tpOpt.solverChipExplicit=true;state.tpOpt.autoChips=false;
 await ctx.tpRunCustomSolver();
 assert.deepEqual(JSON.parse(JSON.stringify(fetchedBodies.at(-1).custom_solver.chip_plan)),{TC:19,TC_2:20});
 state.tpOpt.chipPlan={};state.tpOpt.autoChips=true;
 await ctx.tpRunCustomSolver();
 assert.equal(fetchedBodies.at(-1).custom_solver.auto_chips,true);
 console.log('P6 Solver-only AUTO and order-independent two-pool manual chip payload passed');
})().catch(e=>{console.error(e);process.exit(1)});
