'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');
const vortexLines = fs.readFileSync(path.join(root, 'FPL_VORTEX_9_1_0.py'), 'utf8').split('\n');
const stateLineIdx = vortexLines.findIndex(l => l.startsWith('let state='));
const syncLineIdx = vortexLines.findIndex(l => l.startsWith('async function syncManager('));
const syncEndIdx = vortexLines.findIndex(l => l.startsWith('async function syncManagerFromPitch('));
assert.notEqual(stateLineIdx, -1, 'state line must exist');
assert.notEqual(syncLineIdx, -1, 'syncManager line must exist');
assert.ok(syncEndIdx > syncLineIdx, 'manager sync block must be complete');

function makeStorage() {
  const map = new Map();
  return {
    getItem: k => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(String(k), String(v)),
    removeItem: k => map.delete(String(k)),
    _dump: () => Object.fromEntries(map.entries()),
  };
}

function makePlayers(startGw = 18) {
  const pos = [1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4];
  const players = [];
  for (let i = 1; i <= 20; i++) {
    const p = i <= 15 ? pos[i - 1] : 3;
    players.push({
      id: i,
      playerId: i,
      name: `P${i}`,
      team_short: `T${(i % 10) + 1}`,
      team_id: (i % 10) + 1,
      element_type: p,
      position: ({ 1: 'GKP', 2: 'DEF', 3: 'MID', 4: 'FWD' }[p]),
      price: 5.0,
      price_tenths: 50,
      buy_price_tenths: 50,
      selling_price_tenths: 50,
      pick_position: i <= 15 ? i : undefined,
      multiplier: i <= 11 ? 1 : 0,
      weeks: Array.from({ length: 10 }, (_, wi) => ({
        gw: startGw + wi,
        xpts: 4 + (i % 4) * 0.5,
        xmins: 90,
        fixtures: [{ opp_short: 'OPP', home: wi % 2 === 0, fdr: 3 }],
      })),
    });
  }
  return players;
}

// ---------------------------------------------------------------------------
// Case 10: syncManager sets state.home_next_ft = d.home_next_ft + syncs FT keys
// ---------------------------------------------------------------------------
async function testSyncManagerSetsHomeNextFt() {
  const ls = makeStorage();
  const mockPlayers = makePlayers(18).slice(0, 15);
  const ctx = vm.createContext({
    window: { VX_UI_TASK_GG: true },
    localStorage: ls,
    PLANNER_FT_KEY: 'vortex_v9_planner_ft',
    PLANNER_BANK_KEY: 'vortex_v9_planner_bank',
    document: { readyState: 'loading', visibilityState: 'visible', addEventListener: () => {}, getElementById: () => null },
    $: () => null,
    toast: () => {},
    renderPitch: () => {},
    saveSnapshot: () => {},
    applyDuePlannerPlan: async () => {},
    ensureTeamMatrix: async () => {},
    refreshLive: async () => {},
    showTab: () => {},
    api: async () => ({
      public_picks_available: true,
      current_picks_live: true,
      gw: 17,
      planning_gw: 18,
      bank: 12,
      home_next_ft: 3,
      free_transfers_at_deadline: 3,
      free_transfers_remaining: 2,
      free_transfers_estimated: true,
      pending_transfers_count: 1,
      active_chip: null,
      entry: { id: 123, started_event: 1 },
      history: { current: [], chips: [] },
      players: mockPlayers,
      lineup: { starters: mockPlayers.slice(0, 11).map(p => p.id), bench: mockPlayers.slice(11).map(p => p.id), captain_id: 1, vice_id: 2 },
    }),
  });
  ctx.window = ctx;
  vm.runInContext(vortexLines.slice(stateLineIdx, stateLineIdx + 2).join('\n'), ctx);
  vm.runInContext(vortexLines.slice(syncLineIdx - 1, syncEndIdx).join('\n'), ctx);

  const ok = await ctx.syncManager(true, '123');
  assert.equal(ok, true);
  assert.equal(ctx.state.home_next_ft, 3);
  assert.equal(ctx.state.freeTransfersRemaining, 2);
  assert.equal(ctx.state.freeTransfersEstimated, true);
  assert.equal(ctx.state.pendingTransfersCount, 1);
  assert.equal(ctx.state.plannerFreeTransfers, 2);
  assert.equal(ls.getItem('vortex_v9_planner_ft'), '2');
  console.log('Case 10 (syncManager -> state.home_next_ft=3, remaining=2): PASS');
  return { state: ctx.state, ls };
}

// ---------------------------------------------------------------------------
// Cases 11-13: Optimize reads home_next_ft, single computeWeekFt across
// Top Bar & Timeline & Preview vs Planner, estimated tag & manual FT override
// ---------------------------------------------------------------------------
async function testOptimizeFtBridgeAndUi() {
  const ls = makeStorage();
  const pool = makePlayers(18);
  const ctx = vm.createContext({
    VX_UI_TASK_GG: true,
    localStorage: ls,
    PLANNER_FT_KEY: 'vortex_v9_planner_ft',
    document: {
      readyState: 'complete',
      activeElement: null,
      addEventListener: () => {},
      getElementById: () => null,
    },
    fetch: async () => { throw new Error('no network in unit test'); },
    setTimeout,
    clearTimeout,
    AbortController,
  });
  ctx.window = ctx;
  ctx.state = {
    managerId: '123',
    gw: 18,
    bank: 12,
    home_next_ft: 4,
    pendingTransfersCount: 1,
    freeTransfersEstimated: true,
    squad: pool.slice(0, 15),
    lineup: { starters: pool.slice(0, 11).map(p => p.id), bench: pool.slice(11, 15).map(p => p.id), captain_id: 1, vice_id: 2 },
    catalog: { gw: 18, deadline: '2026-12-30T11:00:00Z' },
    history: { chips: [] },
  };
  vm.runInContext(fs.readFileSync(path.join(root, 'ui_upgrade/task-gg-optimize.js'), 'utf8'), ctx);
  const testApi = ctx.window.__vxTaskGgTest;
  pool.forEach(p => testApi.store.projectionsById.set(p.id, p));

  // Case 11: Optimize reads state.home_next_ft (4) minus pendingTransfersCount (1) = 3, with estimated flag
  assert.equal(testApi.syncStoreFromAppState(), true);
  assert.equal(testApi.store.freeTransfers, 3);
  assert.equal(testApi.store.ftEstimated, true);
  assert.equal(testApi.store.ftPendingCount, 1);

  const sumInit = testApi.replayDraftWeeks({ id: 'd1', name: 'Draft 1', transfersByGw: {}, chips: {} }, 5);
  const topHtmlInit = testApi.renderTopBar(sumInit.weeks[0], sumInit);
  assert.match(topHtmlInit, /class="gg-ft-tag is-est"[^>]*>estimated</);
  assert.match(topHtmlInit, /class="gg-kpi-val">3\/5</);
  assert.match(topHtmlInit, /Start 3 → Next 4\/5 · -1 made/);
  console.log('Case 11 (Optimize reads home_next_ft=4, pending=1 -> 3/5 + estimated badge): PASS');

  // Case 12: Single computeWeekFt matches Top Bar, Timeline, and Preview vs Planner (roll, hit, WC, FH, cap 5)
  const draft = {
    id: 'd_test',
    name: 'Test Draft',
    transfersByGw: {
      18: [], // GW18: roll (3 -> 4)
      19: [{ outPlayerId: 8, inPlayerId: 16 }, { outPlayerId: 9, inPlayerId: 17 }, { outPlayerId: 10, inPlayerId: 18 }, { outPlayerId: 11, inPlayerId: 19 }, { outPlayerId: 12, inPlayerId: 20 }], // wait 5 moves? let's do valid 1-move/3-move/WC/FH
    },
    chips: {},
  };
  // Clean legal draft across 5 GWs: GW18 Roll, GW19 Hit (3 moves on 4? use 0+0+Hit from manual FT=1), set store.freeTransfers = 1 via ggSetManualFt(1)
  ctx.window.ggSetManualFt(1);
  const testDraft = {
    id: 'd_ft',
    name: 'FT Parity Draft',
    transfersByGw: {
      18: [], // Roll: 1 -> 2
      19: [
        { outPlayerId: 8, inPlayerId: 16, outName: 'P8', inName: 'P16', outPrice: 5.0, inPrice: 5.0 },
        { outPlayerId: 9, inPlayerId: 17, outName: 'P9', inName: 'P17', outPrice: 5.0, inPrice: 5.0 },
        { outPlayerId: 10, inPlayerId: 18, outName: 'P10', inName: 'P18', outPrice: 5.0, inPrice: 5.0 },
      ], // Hit on 2 FT -> remaining 0, hit 1 (-4), next 1
      20: [{ outPlayerId: 11, inPlayerId: 19, outName: 'P11', inName: 'P19', outPrice: 5.0, inPrice: 5.0 }], // WC preserves 1 -> next 1
      21: [{ outPlayerId: 12, inPlayerId: 20, outName: 'P12', inName: 'P20', outPrice: 5.0, inPrice: 5.0 }], // FH preserves 1 -> next 1
      22: [], // Roll: 1 -> 2
    },
    chips: { 20: 'WC', 21: 'FH' },
  };
  const planSum = testApi.replayDraftWeeks(testDraft, 5);
  assert.deepEqual(
    JSON.parse(JSON.stringify(planSum.weeks.map(w => [w.gw, w.ftBefore, w.ftRemaining, w.ftAfter, w.hits]))),
    [
      [18, 1, 1, 2, 0], // roll
      [19, 2, 0, 1, 1], // 3T with 2 FT -> -4 hit, next 1
      [20, 1, 1, 1, 0], // WC preserves 1
      [21, 1, 1, 1, 0], // FH preserves 1
      [22, 1, 1, 2, 0], // roll
    ],
  );
  // Mirror exact same moves as a previewPlan and compare Preview vs Planner for every GW
  testApi.store.previewPlan = {
    planId: 'p1',
    label: 'Preview 1',
    netXpts: planSum.netTotal,
    gameweeks: planSum.weeks.map(w => ({
      gw: w.gw,
      chip: w.chip,
      transfers: w.transfers,
      gwGrossXpts: w.gwGrossXpts,
      gwNetXpts: w.gwNetXpts,
      bankAfterGw: w.bankAfter,
      startingXiIds: w.xiIds,
      benchOrderIds: w.benchIds,
      captainId: w.captainId,
      viceCaptainId: w.viceId,
    })),
  };
  for (let i = 0; i < 5; i++) {
    testApi.store.selectedGwIdx = i;
    const prevWk = testApi.getActiveDisplayWeek();
    const planWk = planSum.weeks[i];
    assert.equal(prevWk.ftBefore, planWk.ftBefore, `GW${planWk.gw} ftBefore`);
    assert.equal(prevWk.ftRemaining, planWk.ftRemaining, `GW${planWk.gw} ftRemaining`);
    assert.equal(prevWk.ftAfter, planWk.ftAfter, `GW${planWk.gw} ftAfter`);
    assert.equal(prevWk.hits, planWk.hits, `GW${planWk.gw} hits`);
    const topHtml = testApi.renderTopBar(prevWk, planSum);
    assert.ok(topHtml.includes(`Start ${planWk.ftBefore} → Next ${planWk.ftAfter}/5`), `TopBar mismatch at GW${planWk.gw}`);
  }
  testApi.store.previewPlan = null;
  testApi.store.selectedGwIdx = 1;
  const sumRow = Object.assign({}, planSum, { draftId: 'd_ft', delta: 0, locked: false });
  const timelineHtml = testApi.renderPlannerTab([sumRow], planSum);
  assert.ok(timelineHtml.includes('ROLL FT (1 → 2)'));
  assert.ok(timelineHtml.includes('-4 hit</span> · Left 0/5 → Next 1/5'));
  // Also verify cap 5 in computeWeekFt
  assert.deepEqual(JSON.parse(JSON.stringify(testApi.computeWeekFt(5, 0, null))), { ftBefore: 5, ftRemaining: 5, ftAfter: 5, hits: 0, hitCost: 0 });
  console.log('Case 12 (Single computeWeekFt parity across Top Bar, Timeline & Preview vs Planner + Cap 5): PASS');

  // Case 13: Manual FT override set & clear ('auto')
  ctx.window.ggSetManualFt('5');
  assert.equal(testApi.store.freeTransfers, 5);
  assert.equal(testApi.store.ftManualActive, true);
  assert.equal(testApi.store.ftEstimated, false);
  const ovrTop = testApi.renderTopBar(testApi.computeWeekFt(5, 0, null), planSum);
  assert.match(ovrTop, /class="gg-ft-tag is-ovr"[^>]*>manual</);
  ctx.window.ggSetManualFt('auto');
  assert.equal(testApi.store.ftManualActive, false);
  assert.equal(testApi.store.freeTransfers, 3);
  assert.equal(testApi.store.ftEstimated, true);
  console.log('Case 13 (Manual FT override set=5 -> manual tag, reset=auto -> restored 3 + estimated tag): PASS');
}

// ---------------------------------------------------------------------------
// Case 14: Live stack (FPL_VORTEX_9_1_0 state + optimize_tab.js + fix-bb-optimize.js)
// FT bridge, single tpStepFT parity, manual override + reset, GW19 expiry & GW20+ fresh chips
// ---------------------------------------------------------------------------
async function testLiveStackFtAndChips() {
  const ls = makeStorage();
  const pool = makePlayers(18);
  const host = { innerHTML: '', classList: { contains: () => true, add: () => {}, remove: () => {} }, querySelector: () => null };
  const plannerRoot = {
    innerHTML: '',
    classList: { contains: () => true, add: () => {}, remove: () => {} },
    querySelector: sel => (sel === ':scope > .tp-workspace-host' ? host : null),
    insertBefore: () => {},
  };
  const ctx = vm.createContext({
    VX_UI_FIX_BB: true,
    VX_UI_GG2: true,
    localStorage: ls,
    sessionStorage: makeStorage(),
    PLANNER_FT_KEY: 'vortex_v9_planner_ft',
    PLANNER_BANK_KEY: 'vortex_v9_planner_bank',
    document: {
      readyState: 'loading',
      activeElement: null,
      addEventListener: () => {},
      getElementById: id => (id === 'planner' ? plannerRoot : null),
      querySelector: () => null,
      querySelectorAll: () => [],
      createElement: () => ({ className: '', style: {}, setAttribute: () => {}, querySelector: () => null }),
    },
    esc: s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m])),
    money: t => `£${(Number(t || 0) / 10).toFixed(1)}m`,
    imgTag: () => '',
    badgeTag: () => '',
    teamBadge: () => '',
    mpNum: v => (Number.isFinite(+v) ? +v : null),
    tpProjNum: v => (Number.isFinite(+v) ? +v : null),
    tpHeatStyle: () => '',
    vortexMetricRound: v => (Number.isFinite(+v) ? +v : null),
    fdrClassVal: () => 'vfdr3',
    tpClone: v => JSON.parse(JSON.stringify(v)),
    tpDraftKey: () => 'tp:123:18',
    tpSave: () => {},
    tpSaveHistory: () => {},
    tpUpdateProgress: () => {},
    saveSnapshot: () => {},
    toast: () => {},
    ensureTeamMatrix: async () => {},
    ensurePlayerDb: async () => {},
    tpPlayerById: id => pool.find(p => +p.id === +id) || null,
    fetch: async () => { throw new Error('no network in unit test'); },
    setTimeout,
    clearTimeout,
    setInterval,
    clearInterval,
    AbortController,
  });
  ctx.window = ctx;

  // Execute live state definition line from FPL_VORTEX_9_1_0.py
  vm.runInContext(vortexLines.slice(stateLineIdx, stateLineIdx + 2).join('\n'), ctx);
  assert.equal(ctx.state === ctx.window.state, true, 'live window.state bridge must hold');

  // Seed synced manager state at GW17 planning GW18 (3 FT before deadline - 1 pending = 2 remaining, estimated)
  ctx.state.managerId = '123';
  ctx.state.gw = 18;
  ctx.state.teamStateGW = 17;
  ctx.state.bank = 12;
  ctx.state.home_next_ft = 3;
  ctx.state.freeTransfersRemaining = 2;
  ctx.state.syncedFreeTransfers = 2;
  ctx.state.pendingTransfersCount = 1;
  ctx.state.freeTransfersEstimated = true;
  ctx.state.squad = pool.slice(0, 15);
  ctx.state.lineup = { starters: pool.slice(0, 11).map(p => p.id), bench: pool.slice(11, 15).map(p => p.id), captain_id: 1, vice_id: 2 };
  ctx.state.catalog = { events: [{ id: 19, deadline_time: '2027-01-01T11:00:00Z' }] };
  ctx.state.history = { chips: [{ name: 'wildcard', event: 6 }, { name: 'freehit', event: 19 }] };
  ls.setItem('vortex_v9_planner_ft', '2');

  // Load live optimize_tab.js and fix-bb-optimize.js
  vm.runInContext(fs.readFileSync(path.join(root, 'ui_upgrade/optimize_tab.js'), 'utf8'), ctx);
  vm.runInContext(fs.readFileSync(path.join(root, 'ui_upgrade/fix-bb-optimize.js'), 'utf8'), ctx);

  // Instant planner starts with freeTransfersRemaining = 2 (no double subtraction)
  assert.equal(ctx.window.vxBbEnsureInstantPlanner(), true);
  assert.equal(ctx.state.teamPlanner.data.paths[0].weeks[0].ft_before, 2);
  ctx.state.teamPlanner._bbInstantPreview = false;

  // Render planner -> topbar & timeline both show 2/2 and estimated tag
  ctx.window.renderPlanner();
  assert.match(host.innerHTML, /class="tp-ft-tag is-est"[^>]*>estimated</);
  assert.match(host.innerHTML, /2\/2/);

  // Single tpStepFT consistency: Roll, Hit, WC, FH, Cap 5
  assert.deepEqual(JSON.parse(JSON.stringify(ctx.window.tpStepFT(5, 0, ''))), { ftBefore: 5, transfersUsed: 0, hits: 0, remainingFree: 5, ftAfter: 5, isFreeChip: false });
  assert.deepEqual(JSON.parse(JSON.stringify(ctx.window.tpStepFT(2, 3, ''))), { ftBefore: 2, transfersUsed: 3, hits: 1, remainingFree: 0, ftAfter: 1, isFreeChip: false });
  assert.deepEqual(JSON.parse(JSON.stringify(ctx.window.tpStepFT(2, 4, 'WC'))), { ftBefore: 2, transfersUsed: 4, hits: 0, remainingFree: 2, ftAfter: 2, isFreeChip: true });
  assert.deepEqual(JSON.parse(JSON.stringify(ctx.window.tpStepFT(3, 5, 'FH'))), { ftBefore: 3, transfersUsed: 5, hits: 0, remainingFree: 3, ftAfter: 3, isFreeChip: true });

  // Manual FT override -> manual badge, reset -> back to synced 2 + estimated
  ctx.window.tp90SetFT(4);
  assert.match(host.innerHTML, /class="tp-ft-tag is-manual"[^>]*>manual</);
  assert.match(host.innerHTML, /4\/4/);
  ctx.window.tpOptClearFTOverride();
  assert.match(host.innerHTML, /class="tp-ft-tag is-est"[^>]*>estimated</);
  assert.match(host.innerHTML, /2\/2/);

  // Chips UI: WC used in GW6 does NOT disable WC in GW20+; FH used GW19 blocks GW20 FH (consecutive FH)
  const gws = ctx.state.teamPlanner.data.paths[0].weeks; // GW18..GW27
  const chipsHtml = ctx.window.vxBbRenderSolverChips(gws, ctx.state.squad);
  assert.match(chipsHtml, /1st used GW6/);
  assert.match(chipsHtml, /GW20\+ fresh/);
  assert.match(chipsHtml, /1st avail · expires GW19/);
  assert.match(chipsHtml, /No consecutive FH \(used GW19\)/);
  // Schedule 2nd half WC in GW22 -> allowed despite WC used GW6!
  ctx.window.tpOptSetChip('WC', 22, 2);
  assert.equal(ctx.state.tpOpt.chipPlan.WC, 22);
  // Attempt FH in GW20 when FH used GW19 -> blocked!
  ctx.window.tpOptSetChip('FH', 20, 2);
  assert.equal(ctx.state.tpOpt.chipPlan.FH, undefined);

  console.log('Case 14 (Live stack bridge, single tpStepFT, FT manual override/reset, GW19/GW20 chips): PASS');
}

(async () => {
  await testSyncManagerSetsHomeNextFt();
  await testOptimizeFtBridgeAndUi();
  await testLiveStackFtAndChips();
  console.log('ALL PHASE 1 JS TESTS PASSED');
})().catch(err => {
  console.error(err);
  process.exit(1);
});

