'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.join(__dirname, '..');
const lines = fs.readFileSync(path.join(root, 'FPL_VORTEX_9_1_0.py'), 'utf8').split('\n');
const start = lines.findIndex(line => line.startsWith('let state='));
assert.notEqual(start, -1, 'state initialization must exist');
const context = vm.createContext({
  window: { VX_UI_FIX_BB: true },
  localStorage: { getItem: () => null },
  PLANNER_FT_KEY: 'ft',
  PLANNER_BANK_KEY: 'bank',
  document: { readyState: 'loading', addEventListener: () => {}, getElementById: () => null },
});
vm.runInContext(lines.slice(start, start + 2).join('\n'), context);
assert.equal(vm.runInContext('state === window.state', context), true);
vm.runInContext(fs.readFileSync(path.join(root, 'ui_upgrade/fix-bb-optimize.js'), 'utf8'), context);
context.window.vxBbFetchIntelligence = () => {};
assert.match(context.window.vxBbRenderAdvisor(null), /WAITING FOR 15-PLAYER SQUAD/);
vm.runInContext('state.squad = Array.from({length: 15}, (_, i) => ({id: i + 1})); state.teamPlanner = {wi: 0, data: {paths: [], candidates: []}};', context);
context.window.tpEffective = () => ({all_players: [], starters: [], bench: [], ft_before: 1});
assert.equal(context.window.state.squad.length, 15);
assert.ok(context.window.state.teamPlanner);
const advisor = context.window.vxBbRenderAdvisor(null);
assert.doesNotMatch(advisor, /WAITING FOR 15-PLAYER SQUAD/);
assert.match(advisor, /HOLD SQUAD/);
console.log('Optimize state bridge regression passed');
// The tab wrapper must not start a 10-GW warm-up on Home.
let timerCalls = 0, loadCalls = 0, fetchCalls = 0, intelligenceCalls = 0;
const tabCalls = [];
function originalTab(id, extra) { tabCalls.push([this, id, extra]); return 'shown'; }
originalTab.marker = 'kept';
const tabContext = vm.createContext({
  window: { VX_UI_FIX_BB: true, state: { squad: Array(15).fill(1) }, showTab: originalTab, tpLoad: () => { loadCalls++; } },
  localStorage: { getItem: () => null },
  document: { readyState: 'complete', getElementById: () => null },
  setInterval: () => { timerCalls++; },
  clearInterval: () => {},
  fetch: () => { fetchCalls++; },
});
vm.runInContext(fs.readFileSync(path.join(root, 'ui_upgrade/fix-bb-optimize.js'), 'utf8'), tabContext);
assert.equal(timerCalls, 0);
assert.equal(loadCalls, 0);
assert.equal(fetchCalls, 0);
assert.equal(tabContext.window.showTab.marker, 'kept');
tabContext.window.vxBbFetchIntelligence = force => { assert.equal(force, false); intelligenceCalls++; };
const owner = { show: tabContext.window.showTab };
assert.equal(owner.show('home', 7), 'shown');
assert.equal(intelligenceCalls, 0);
assert.equal(owner.show('planner', 8), 'shown');
assert.equal(intelligenceCalls, 1);
assert.deepEqual(tabCalls, [[owner, 'home', 7], [owner, 'planner', 8]]);
assert.equal(loadCalls, 0);
console.log('Optimize tab startup regression passed');
// The instant preview should use the same FT source as the server request.
const positions = [1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4];
for (const ft of [1, 3, 5]) {
  tabContext.window.state = {gw: 17, squad: positions.map((pos, i) => ({id: i + 1, element_type: pos, team_id: i + 1, xp: 3}))};
  tabContext.plannerWallet = () => ({ft});
  assert.equal(tabContext.window.vxBbEnsureInstantPlanner(), true);
  const weeks = tabContext.window.state.teamPlanner.data.paths[0].weeks;
  assert.equal(weeks[0].ft_before, ft);
  assert.equal(weeks[0].ft_after, Math.min(5, ft + 1));
}
console.log('Instant preview FT regression passed');
