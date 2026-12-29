'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');

function makeStorage() {
  const map = new Map();
  return {
    getItem: k => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(String(k), String(v)),
    removeItem: k => map.delete(String(k)),
    _dump: () => Object.fromEntries(map.entries()),
  };
}

const GW_DEADLINES = {
  18: '2026-12-29T18:00:00Z',
  19: '2027-01-01T18:30:00Z',
  20: '2027-01-05T18:00:00Z',
  21: '2027-01-16T11:00:00Z',
  22: '2027-01-23T11:00:00Z',
  23: '2027-01-30T11:00:00Z',
  24: '2027-02-06T11:00:00Z',
  25: '2027-02-13T11:00:00Z',
  26: '2027-02-20T11:00:00Z',
  27: '2027-02-27T11:00:00Z',
};

function makePlayers() {
  const pos = [1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4];
  const players = [];
  for (let i = 1; i <= 18; i++) {
    const et = i <= 15 ? pos[i - 1] : 3;
    const base = {
      id: i,
      playerId: i,
      name: `Player${i}`,
      team_short: `T${(i % 10) + 1}`,
      team_id: (i % 10) + 1,
      element_type: et,
      position: ({ 1: 'GKP', 2: 'DEF', 3: 'MID', 4: 'FWD' }[et]),
      price: 5.5,
      price_tenths: 55,
      buy_price_tenths: 55,
      selling_price_tenths: 55,
      status: 'a',
      chance: null,
      news: '',
      xmins: 90,
      next_xpts: 5.0,
      ep_next: 5.0,
      weeks: Array.from({ length: 10 }, (_, wi) => ({
        gw: 18 + wi,
        xpts: 5.0,
        xmins: 90,
        coverage: 'complete',
        fixtures: [{ opp_short: 'OPP', home: wi % 2 === 0, fdr: 3 }],
      })),
    };
    if (i === 8) {
      base.next_xpts = 9.0;
      base.ep_next = 9.0;
      base.weeks.forEach(w => { w.xpts = 9.0; });
    } else if (i === 10) {
      base.status = 'i';
      base.chance = 0;
      base.news = 'Thigh injury - Expected back 2 Jan';
      base.name = 'InjuredStar';
    } else if (i === 11) {
      base.status = 'd';
      base.chance = 75;
      base.news = 'Foot injury - 75% chance of playing';
      base.name = 'DoubtMid';
    } else if (i === 16) {
      base.status = 's';
      base.chance = 0;
      base.news = 'Suspended until 2 Jan';
      base.name = 'SuspTarget';
    }
    players.push(base);
  }
  return players;
}

(async () => {
  const ls = makeStorage();
  const pool = makePlayers();
  let lastFetchUrl = '';
  let lastFetchOpts = null;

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
    fetch: async (url, opts) => {
      lastFetchUrl = url;
      lastFetchOpts = opts;
      return {
        ok: true,
        status: 200,
        json: async () => ({
          runId: 'test_run',
          horizon: { startGw: 18, endGw: 22, count: 5 },
          baselineNetXpts: 100,
          pathsEvaluated: 50,
          chipSchedulesTested: 1,
          elapsedMs: 12,
          plans: [],
        }),
      };
    },
    performance: { now: () => 1000 },
    requestAnimationFrame: () => 0,
    cancelAnimationFrame: () => {},
    setTimeout,
    clearTimeout,
    setInterval,
    clearInterval,
    AbortController,
  });
  ctx.window = ctx;
  ctx.state = {
    managerId: '123',
    gw: 18,
    bank: 20,
    home_next_ft: 2,
    squad: pool.slice(0, 15),
    lineup: { starters: pool.slice(0, 11).map(p => p.id), bench: pool.slice(11, 15).map(p => p.id), captain_id: 1, vice_id: 2 },
    catalog: {
      gw: 18,
      deadline: '2026-12-29T18:00:00Z',
      events: Object.entries(GW_DEADLINES).map(([id, dl]) => ({ id: Number(id), deadline_time: dl })),
    },
    history: { chips: [] },
  };

  vm.runInContext(fs.readFileSync(path.join(root, 'ui_upgrade/task-gg-optimize.js'), 'utf8'), ctx);
  const testApi = ctx.window.__vxTaskGgTest;
  pool.forEach(p => testApi.store.projectionsById.set(p.id, p));
  testApi.store.gwDeadlines = GW_DEADLINES;
  assert.equal(testApi.syncStoreFromAppState(), true);

  // 1. JS parity for horizon availability schedule
  const p10Info = testApi.playerAvailabilityInfo(testApi.store.squad[9]);
  assert.deepEqual(JSON.parse(JSON.stringify(p10Info.factors.slice(0, 4))), [0, 0, 0.85, 1]);
  assert.equal(p10Info.flag.label, 'INJ · Back GW20');
  assert.equal(p10Info.weeks[0].xpts, 0);
  assert.equal(p10Info.weeks[1].xpts, 0);
  assert.equal(p10Info.weeks[2].xpts, 4.25);

  const p11Info = testApi.playerAvailabilityInfo(testApi.store.squad[10]);
  assert.equal(p11Info.flag.label, 'DOUBT 75%');
  assert.ok(p11Info.weeks[0].xpts < 5 && p11Info.weeks[1].xpts > p11Info.weeks[0].xpts);
  console.log('Case 1 (JS horizon availability parity & recovery curves): PASS');

  // 2. Availability section renders flagged players + status tags; Swap Picker & Solver Rules include flags
  const availHtml = testApi.renderAvailabilitySection();
  assert.match(availHtml, /InjuredStar/);
  assert.match(availHtml, /INJ · Back GW20/);
  assert.match(availHtml, /DOUBT 75%/);

  testApi.store.swapTarget = { gwIdx: 0, outId: 0 };
  const sum = testApi.replayDraftWeeks({ id: 'd1', name: 'Draft 1', transfersByGw: {}, chips: {} }, 5);
  const swapStep1 = testApi.renderSwapPickerCard(sum);
  assert.match(swapStep1, /INJ · Back GW20/);
  testApi.store.swapTarget = { gwIdx: 0, outId: 10 };
  const swapStep2 = testApi.renderSwapPickerCard(sum);
  assert.match(swapStep2, /SuspTarget/);
  assert.match(swapStep2, /SUSP · Back GW20/);
  testApi.store.swapTarget = null;

  testApi.store.solverRulePill = 'buy';
  const solverHtml = testApi.renderSolverTab();
  assert.match(solverHtml, /SuspTarget/);
  assert.match(solverHtml, /SUSP · Back GW20/);
  console.log('Case 2 (Availability flags shown in Availability drawer, Swap Picker & Solver rule results): PASS');

  // 3. Manual xMins override updates Horizon Total immediately, persists, and resets cleanly on 'auto'
  const baseSumBefore = testApi.replayDraftWeeks({ id: 'base', name: 'Base', transfersByGw: {}, chips: {} }, 5);
  // Set starter Player8 (fit MID) to 0 minutes
  testApi.ggSetXminsOverride(8, 0);
  const ovrStored = JSON.parse(ls.getItem('vortex_gg_xmins_overrides_v1'));
  assert.equal(ovrStored['8'], 0);
  const baseSumAfter0 = testApi.replayDraftWeeks({ id: 'base', name: 'Base', transfersByGw: {}, chips: {} }, 5);
  assert.ok(baseSumAfter0.netTotal < baseSumBefore.netTotal, 'Zero xMins override must reduce horizon xPts');
  // Revive InjuredStar (id=10) with 90 minutes override
  testApi.ggSetXminsOverride(10, 90);
  const p10OvrInfo = testApi.playerAvailabilityInfo(testApi.store.squad[9]);
  assert.equal(p10OvrInfo.flag.label, 'xMins 90m');
  assert.equal(p10OvrInfo.weeks[0].xmins, 90);
  assert.ok(p10OvrInfo.weeks[0].xpts > 0);
  console.log('Case 3 (Manual xMins override updates projections/UI & persists): PASS');

  // 4. ggRunSolver forwards xminsOverrides & gwDeadlines in POST /api/solver/run body
  await ctx.window.ggRunSolver(true);
  assert.equal(lastFetchUrl, '/api/solver/run');
  const sentBody = JSON.parse(lastFetchOpts.body);
  assert.deepEqual(sentBody.xminsOverrides, { 8: 0, 10: 90 });
  assert.equal(sentBody.gwDeadlines['20'], '2027-01-05T18:00:00Z');

  // Reset all overrides cleanly
  testApi.ggResetAllXminsOverrides();
  assert.deepEqual(JSON.parse(ls.getItem('vortex_gg_xmins_overrides_v1')), {});
  console.log('Case 4 (Solver payload sends xminsOverrides+gwDeadlines & Reset clears cleanly): PASS');

  // 5. Live Optimize stack (optimize_tab.js + fix-bb-optimize.js):
  // Flagged badges across Pitch/List/Advisor/Projections + manual xMins override revives injured player locally
  const liveLs = makeStorage();
  const livePool = makePlayers().map((p, idx) => {
    const clone = JSON.parse(JSON.stringify(p));
    if (clone.id === 10) {
      clone.weeks = clone.weeks.map((w, wi) => ({
        ...w,
        xpts: wi < 2 ? 0.0 : (wi === 2 ? 4.25 : 5.0),
        xmins: wi < 2 ? 0.0 : (wi === 2 ? 68.0 : 90.0),
        availability_factor: wi < 2 ? 0.0 : (wi === 2 ? 0.85 : 1.0),
        availability_source: wi < 2 ? 'return_date' : (wi === 2 ? 'return_date' : 'clean'),
      }));
      clone.availability = { is_affected: true, source: 'return_date', status: 'i', chance: 0, return_gw: 20, note: 'Thigh injury - Expected back 2 Jan' };
      clone.xmins = 0;
      clone.next_xpts = 0;
    } else if (clone.id === 11) {
      clone.weeks = clone.weeks.map((w, wi) => ({
        ...w,
        xpts: wi === 0 ? 3.75 : 4.5,
        xmins: wi === 0 ? 67.5 : 81.0,
        availability_factor: wi === 0 ? 0.75 : 0.9,
        availability_source: 'recovery_curve',
      }));
      clone.availability = { is_affected: true, source: 'recovery_curve', status: 'd', chance: 75, return_gw: 20, note: '75% chance' };
    }
    return clone;
  });
  const liveHost = { innerHTML: '', classList: { contains: () => true, add: () => {}, remove: () => {} }, querySelector: () => null };
  const liveRoot = {
    innerHTML: '',
    classList: { contains: () => true, add: () => {}, remove: () => {} },
    querySelector: sel => (sel === ':scope > .tp-workspace-host' ? liveHost : null),
    insertBefore: () => {},
  };
  const liveCtx = vm.createContext({
    VX_UI_FIX_BB: true,
    VX_UI_GG2: true,
    localStorage: liveLs,
    sessionStorage: makeStorage(),
    PLANNER_FT_KEY: 'vortex_v9_planner_ft',
    document: {
      readyState: 'loading',
      activeElement: null,
      addEventListener: () => {},
      getElementById: id => (id === 'planner' ? liveRoot : null),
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
    tpPlayerById: id => livePool.find(p => +p.id === +id) || null,
    fetch: async () => { throw new Error('no network in unit test'); },
    setTimeout,
    clearTimeout,
    setInterval,
    clearInterval,
    AbortController,
  });
  liveCtx.window = liveCtx;
  const vortexLines = fs.readFileSync(path.join(root, 'FPL_VORTEX_9_1_0.py'), 'utf8').split('\n');
  const sIdx = vortexLines.findIndex(l => l.startsWith('let state='));
  vm.runInContext(vortexLines.slice(sIdx, sIdx + 2).join('\n'), liveCtx);
  liveCtx.state.managerId = '123';
  liveCtx.state.gw = 18;
  liveCtx.state.bank = 20;
  liveCtx.state.home_next_ft = 2;
  liveCtx.state.freeTransfersRemaining = 2;
  liveCtx.state.squad = livePool.slice(0, 15);
  liveCtx.state.lineup = { starters: livePool.slice(0, 11).map(p => p.id), bench: livePool.slice(11, 15).map(p => p.id), captain_id: 8, vice_id: 9 };
  vm.runInContext(fs.readFileSync(path.join(root, 'ui_upgrade/optimize_tab.js'), 'utf8'), liveCtx);
  vm.runInContext(fs.readFileSync(path.join(root, 'ui_upgrade/fix-bb-optimize.js'), 'utf8'), liveCtx);
  liveCtx.window.vxBbEnsureInstantPlanner();
  liveCtx.state.teamPlanner._bbInstantPreview = false;
  liveCtx.state.teamPlanner.data.candidates = livePool;

  liveCtx.window.renderPlanner();
  assert.match(liveHost.innerHTML, /OUT · GW20/);
  assert.match(liveHost.innerHTML, /75%/);
  assert.match(liveHost.innerHTML, /InjuredStar/);

  // Open xMins modal on injured player (id=10, GW18 xPts=0.0) and save 75' preview -> revives GW18 xPts > 0!
  liveCtx.window.tpOptOpenXmins(10);
  liveCtx.window.tpOptSetModalXm(75);
  assert.match(liveHost.innerHTML, /GW18:0'|GW18: 0/);
  await liveCtx.window.tpOptSaveModalXm('preview');
  const p10Revived = liveCtx.window.tpEffective().all_players.find(p => +p.id === 10);
  assert.equal(p10Revived.weeks[0].xmins, 75);
  assert.ok(p10Revived.weeks[0].xpts > 3.5, `Expected revived GW18 xPts > 3.5, got ${p10Revived.weeks[0].xpts}`);
  assert.equal(JSON.parse(liveLs.getItem('vortex_v4_xmins'))['10'], 75);
  assert.match(liveHost.innerHTML, /OVR 75(&#39;|')/);

  console.log('Case 5 (Live Optimize stack availability flags + injured player xMins revival): PASS');
  console.log('ALL PHASE 2 JS TESTS PASSED');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
