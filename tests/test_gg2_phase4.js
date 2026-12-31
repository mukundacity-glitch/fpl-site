'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');
const optimizeSrc = fs.readFileSync(path.join(root, 'ui_upgrade/optimize_tab.js'), 'utf8');
const fixBbSrc = fs.readFileSync(path.join(root, 'ui_upgrade/fix-bb-optimize.js'), 'utf8');

function makeStorage() {
  const map = new Map();
  return {
    getItem: k => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(String(k), String(v)),
    removeItem: k => map.delete(String(k)),
  };
}

function makeSquadAndDb(startGw = 18) {
  const pos = [1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4];
  const players = [];
  for (let i = 1; i <= 22; i++) {
    const p = i <= 15 ? pos[i - 1] : 3;
    players.push({
      id: i,
      name: `Player${i}`,
      team_short: `T${(i % 10) + 1}`,
      team_id: (i % 10) + 1,
      element_type: p,
      position: ({ 1: 'GK', 2: 'DEF', 3: 'MID', 4: 'FWD' }[p]),
      price_tenths: 50 + (i % 5) * 5,
      purchase_price_tenths: 48,
      selling_price_tenths: null,
      status: 'a',
      xmins: 85,
      selected_by_percent: 12.5,
      horizon_xpts: 45 + (i % 5) * 3,
      weeks: Array.from({ length: 10 }, (_, wi) => ({
        gw: startGw + wi,
        xpts: 4.5 + (i % 4) * 0.4,
        xmins: 85,
        availability_factor: 1.0,
        fixtures: [{ opp_short: 'OPP', home: wi % 2 === 0, fdr: 3 }],
      })),
    });
  }
  return players;
}

function buildContext(apiCalls = [], source = optimizeSrc) {
  const pool = makeSquadAndDb(18);
  const squad = pool.slice(0, 15);
  const hostEl = { innerHTML: '', className: 'tp-workspace-host' };
  const plannerEl = {
    id: 'planner',
    classList: { contains: () => true, add: () => {}, remove: () => {} },
    querySelector: sel => (sel === ':scope > .tp-workspace-host' ? hostEl : null),
    insertBefore: () => {},
    appendChild: () => {},
  };
  const fetchedBodies = [];
  const state = {
    gw: 17,
    source: 'draft',
    bank: 15,
    freeTransfersRemaining: 2,
    plannerFreeTransfers: 2,
    syncedFreeTransfers: 2,
    overrides: {},
    squad,
    playerDb: { players: pool },
    teamMatrix: { teams: [] },
    history: { chips: [] },
    catalog: { events: [] },
    tpTab: 'planner',
    tpSubTab: 'advisor',
    teamPlanner: null,
  };
  const ctx = vm.createContext({
    console,
    setTimeout,
    clearTimeout,
    setInterval,
    clearInterval,
    requestAnimationFrame: cb => setTimeout(() => cb(Date.now()), 0),
    cancelAnimationFrame: id => clearTimeout(id),
    performance: { now: () => Date.now() },
    localStorage: makeStorage(),
    sessionStorage: makeStorage(),
    VX_UI_FIX_BB: true,
    VX_UI_TASK_GG: false,
    VX_UI_GG2: true,
    PLANNER_FT_KEY: 'vortex_v9_planner_ft',
    state,
    document: {
      readyState: 'complete',
      activeElement: null,
      addEventListener: () => {},
      getElementById: id => (id === 'planner' ? plannerEl : null),
      querySelector: () => null,
      querySelectorAll: () => [],
      createElement: () => {
        const makeChild = () => ({
          style: {},
          textContent: '',
          innerHTML: '',
          title: '',
          classList: { add: () => {}, remove: () => {}, toggle: () => {}, contains: () => false },
          setAttribute: () => {},
          addEventListener: () => {},
        });
        return {
          className: '',
          parentElement: null,
          classList: { add: () => {}, remove: () => {}, toggle: () => {}, contains: () => false },
          setAttribute: () => {},
          querySelector: () => makeChild(),
          addEventListener: () => {},
        };
      },
    },
    esc: v => String(v ?? ''),
    money: t => `£${(Number(t || 0) / 10).toFixed(1)}m`,
    imgTag: (p, cls) => `<img class="${cls || ''}" alt="${p?.name || ''}">`,
    badgeTag: p => `<img class="badge" alt="${p?.team_short || ''}">`,
    teamBadge: tm => `<img class="badge" alt="${tm?.short_name || ''}">`,
    fdrClassVal: v => `vfdr${Math.round(v || 3)}`,
    vortexMetricRound: (v, d = 1) => (v == null ? null : Number(Number(v).toFixed(d))),
    tpProjNum: x => x == null || x === '' || !Number.isFinite(Number(x)) ? null : Number(x),
    tpHeatStyle: v => v == null || v === '' || !Number.isFinite(Number(v)) ? '' : v >= 7.5 ? 'tp-heat-4' : v >= 5.5 ? 'tp-heat-3' : v >= 3.8 ? 'tp-heat-2' : v >= 2 ? 'tp-heat-1' : 'tp-heat-0',
    tpPlayerById: id => pool.find(p => +p.id === +id),
    mpNum: v => (v == null || Number.isNaN(Number(v)) ? null : Number(v)),
    toast: () => {},
    mpProfile: () => {},
    plannerWallet: () => ({ ft: state.plannerFreeTransfers, bank: state.bank }),
    tpDraftKey: () => 'draft:18',
    tpSave: () => {},
    saveSnapshot: () => {},
    ensureTeamMatrix: async () => state.teamMatrix,
    ensurePlayerDb: async () => state.playerDb,
    api: async (url) => {
      apiCalls.push(url);
      if (url === '/api/optimize-repo-intel') return { accuracy: [{ gw: 16, vortex_mae: 1.91 }] };
      if (url === '/api/player-advanced-stats') return { max_gw: 16, players: {} };
      if (url === '/api/live-prices') return { elements: [] };
      if (url.startsWith('/api/rivals/template-team/')) return { players: [] };
      return {};
    },
    tpFetch: async (body) => {
      fetchedBodies.push(body);
      return { ok: true };
    },
    showTab: () => {},
  });
  ctx.window = ctx;
  vm.runInContext(fixBbSrc, ctx);
  vm.runInContext(source, ctx);
  return { ctx, state, hostEl, fetchedBodies };
}

async function runTests() {
  // 1. Exact integer FPL selling price rules
  {
    const { ctx } = buildContext();
    assert.equal(ctx.optCalcSellingPrice(48, 49), 48, '+0.1m gain yields +0.0m sale');
    assert.equal(ctx.optCalcSellingPrice(48, 50), 49, '+0.2m gain yields +0.1m sale');
    assert.equal(ctx.optCalcSellingPrice(48, 51), 49, '+0.3m gain yields +0.1m sale');
    assert.equal(ctx.optCalcSellingPrice(48, 52), 50, '+0.4m gain yields +0.2m sale');
    assert.equal(ctx.optCalcSellingPrice(55, 52), 52, 'loss uses exact current price');
    assert.equal(
      ctx.optSellingPrice({ price_tenths: 60, purchase_price_tenths: 50, selling_price_tenths: 55 }),
      55,
      'explicit verified selling_price_tenths takes priority',
    );
    assert.equal(
      ctx.optSellingPrice({ price_tenths: 63, purchase_price_tenths: 50 }),
      56,
      'computed sale uses floor((63-50)/2)=6 -> 56',
    );
  }

  // 2. maxBenchValue control + tpRunCustomSolver payload wiring
  {
    const { ctx, state, hostEl, fetchedBodies } = buildContext();
    ctx.vxBbEnsureInstantPlanner();
    ctx.renderPlanner();
    state.tpTab = 'solver';
    state.tpOpt.solverSettingsOpen = true;
    state.tpSolverCfg.max_bench_value = 185;
    ctx.renderPlanner();
    assert.ok(hostEl.innerHTML.includes('aria-label="Max bench value"'), 'Max bench value select must render in Solver settings');
    assert.ok(hostEl.innerHTML.includes('value="185" selected'), 'Selected maxBenchValue 185 must stay selected');

    await ctx.tpRunCustomSolver();
    assert.equal(fetchedBodies.length, 1, 'tpRunCustomSolver must invoke tpFetch once');
    assert.equal(fetchedBodies[0].horizon, 10);
    assert.equal(fetchedBodies[0].custom_solver.search_horizon, 10);
    assert.equal(fetchedBodies[0].custom_solver.max_bench_value, 185);

    state.tpSolverCfg.max_bench_value = 0;
    await ctx.tpRunCustomSolver();
    assert.equal(fetchedBodies[1].custom_solver.max_bench_value, null, '0 cap maps to null');
  }

  // 3. tpListView squad list formatting & render output
  {
    const { ctx, state, hostEl } = buildContext();
    ctx.vxBbEnsureInstantPlanner();
    ctx.renderPlanner();
    state.tpTab = 'planner';
    state.tpOpt.pitchView = 'list';
    ctx.renderPlanner();
    assert.ok(hostEl.innerHTML.includes('tp-squad-tbl'), 'List view must render .tp-squad-tbl');
    assert.ok(hostEl.innerHTML.includes('tp-bb-list'), 'List view must include .tp-bb-list compact colgroup styling');
    assert.ok(hostEl.innerHTML.includes('SUBSTITUTES'), 'List view must display substitutes divider');
    assert.ok(hostEl.innerHTML.includes('tpOptOpenXmins('), 'List view must expose per-row xMins override trigger');
    const rowCount = (hostEl.innerHTML.match(/tpChooseOut\(/g) || []).length;
    assert.equal(rowCount, 15, 'List view must display all 15 squad players');
  }

  // 4. Upfront network budget <= 2 calls when playerDb is already bootstrapped, deferring prices & rivals
  {
    const apiCalls = [];
    const { ctx } = buildContext(apiCalls);
    await ctx.vxBbFetchIntelligence(false);
    assert.ok(apiCalls.length <= 2, `Expected <=2 upfront calls when bootstrapped, got ${apiCalls.length}: ${apiCalls.join(', ')}`);
    assert.ok(!apiCalls.includes('/api/live-prices'), 'live-prices must be deferred until Prices subtab opens');
    assert.ok(!apiCalls.some(u => u.includes('/api/rivals/template-team/')), 'top-10k template must be deferred until Risk subtab opens');

    ctx.vxBbEnsureTabIntel('planner', 'prices');
    await new Promise(r => setTimeout(r, 10));
    assert.ok(apiCalls.includes('/api/live-prices'), 'opening Prices subtab fetches /api/live-prices on demand');

    ctx.vxBbEnsureTabIntel('planner', 'risk');
    await new Promise(r => setTimeout(r, 10));
    assert.ok(apiCalls.includes('/api/rivals/template-team/10000'), 'opening Risk subtab fetches /api/rivals/template-team/10000 on demand');
  }

  console.log('Phase 4 JS tests (selling prices, maxBenchValue, list view, lazy <=2 network calls): ALL PASS');
}

module.exports = { buildContext };
if (require.main === module) runTests().catch((err) => {
  console.error(err);
  process.exit(1);
});
