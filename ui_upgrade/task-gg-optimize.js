/* ==========================================================================
   TASK GG — CLEAN 1-10 GW FPL PLANNER & TRANSFER SOLVER (#planner ONLY)
   Fast-revert: set UI_TASK_GG_ENABLED = False in vortex_web.py ("revert gg").
   - Single shared store (window.vxSquadStore) eliminates "WAITING FOR 15-PLAYER SQUAD..."
   - Lazy tabs: initial render mounts ONLY Pitch + Planner; Solver mounts on click
   - Projection cache in memory + localStorage keyed by gw + deadline
   - Non-blocking POST /api/solver/run with AbortController + working Cancel
   - Preserves existing player cards, tpPitch(), tpListView(), and all player images
   ========================================================================== */
(() => {
  'use strict';
  if (!window.VX_UI_TASK_GG) return;

  const DRAFTS_KEY = 'vortex_gg_saved_drafts_v1';
  const SOLVER_CFG_KEY = 'vortex_gg_solver_cfg_v1';
  const PROJ_CACHE_KEY = 'vortex_gg_proj_cache_v1';
  const HORIZON_KEY = 'vortex_gg_horizon_v1';

  const CHIP_META = {
    WC: { key: 'wildcard', name: 'Wildcard', desc: 'Unlimited free transfers and full squad rebuild for that GW.' },
    FH: { key: 'freeHit', name: 'Free Hit', desc: 'Unlimited transfers for 1 GW only; squad reverts automatically next GW.' },
    BB: { key: 'benchBoost', name: 'Bench Boost', desc: 'All 15 players score in that GW; optimizes bench strength too.' },
    TC: { key: 'tripleCaptain', name: 'Triple Captain', desc: 'Your best captain scores 3x instead of 2x in that GW.' },
  };
  const CHIP_ORDER = ['WC', 'FH', 'BB', 'TC'];

  function escHtml(v) {
    return String(v ?? '').replace(/[&<>"']/g, m => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]
    ));
  }

  function safeNum(v, d = 0) {
    const n = Number(v);
    return Number.isFinite(n) ? n : d;
  }

  function fmtBank(val) {
    return '£' + Math.max(0, safeNum(val, 0)).toFixed(1) + 'm';
  }

  function readJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function writeJson(key, val) {
    try {
      localStorage.setItem(key, JSON.stringify(val));
    } catch (_) {}
  }

  function defaultSolverConfig() {
    return {
      strategy: {
        riskMode: 'balanced',      // 'safe' | 'balanced' | 'aggressive'
        hitAllowance: 'smart',     // 'none' | 'smart' | 'max1' | 'max2'
        ftRollBonus: 'low',        // 'off' | 'low' | 'medium'
        benchWeight: 0.05,         // 0.0 - 0.15
      },
      chips: {
        mode: 'none',              // 'none' | 'manual' | 'auto'
        wildcard: { status: 'off', gw: null },
        freeHit: { status: 'off', gw: null },
        benchBoost: { status: 'off', gw: null },
        tripleCaptain: { status: 'off', gw: null },
      },
      rules: {
        holdPlayerIds: [],
        forceSell: [],             // [{ playerId, byGw }]
        forceBuy: [],              // [{ playerId, inGw }]
        avoidClubs: [],
        keepFtsInGws: [],
      },
      advanced: {
        maxPerClub: 3,
        maxBenchValue: null,
        maxGkPrice: null,
        targetPositionFilter: 'ANY',
        maxOwnershipPct: 100,
      },
    };
  }

  function mergeSolverConfig(saved) {
    const base = defaultSolverConfig();
    if (!saved || typeof saved !== 'object') return base;
    return {
      strategy: Object.assign(base.strategy, saved.strategy || {}),
      chips: {
        mode: (saved.chips && saved.chips.mode) || 'none',
        wildcard: Object.assign(base.chips.wildcard, saved.chips?.wildcard || {}),
        freeHit: Object.assign(base.chips.freeHit, saved.chips?.freeHit || {}),
        benchBoost: Object.assign(base.chips.benchBoost, saved.chips?.benchBoost || {}),
        tripleCaptain: Object.assign(base.chips.tripleCaptain, saved.chips?.tripleCaptain || {}),
      },
      rules: Object.assign(base.rules, saved.rules || {}),
      advanced: Object.assign(base.advanced, saved.advanced || {}),
    };
  }

  // =====================================================================
  // 1. SINGLE SHARED STORE (window.vxSquadStore)
  //    Eliminates "WAITING FOR 15-PLAYER SQUAD..." by hydrating pitch +
  //    right panel together in the exact same render.
  // =====================================================================
  const savedHorizon = Math.max(1, Math.min(10, parseInt(localStorage.getItem(HORIZON_KEY) || '5', 10) || 5));
  const store = (window.vxSquadStore = window.vxSquadStore || {
    squad: [],                 // 15 normalized player objects
    bank: 0,                   // £m (e.g. 0.9)
    freeTransfers: 1,          // 0..5
    startGw: 1,
    deadline: '',
    teamId: 0,
    lineup: { starters: [], bench: [], captainId: 0, viceId: 0 },
    chipsUsedThisHalf: [],
    projectionsById: new Map(),// id -> player with weeks[] (length up to 10)
    projCacheKey: '',
    projLoading: false,
    horizonGws: savedHorizon,  // 1..10, default 5
    selectedGwIdx: 0,
    activeTab: 'planner',      // 'planner' | 'solver' (ONLY 2 main tabs)
    pitchView: 'pitch',        // 'pitch' | 'list'
    savedDrafts: readJson(DRAFTS_KEY, []),
    activeDraftId: 'current_team',
    unsavedDraftIds: {},       // { [draftId]: true }
    draftMenuOpenId: null,
    renamingDraftId: null,
    previewPlan: null,         // temporary in-memory Solver plan (NEVER mutates savedDrafts)
    solverConfig: mergeSolverConfig(readJson(SOLVER_CFG_KEY, null)),
    solverRulePill: 'lock',    // 'lock' | 'sell' | 'buy' | 'club' | 'keepft'
    solverSearchQ: '',
    solverSellByGw: '',
    solverBuyInGw: '',
    advancedOpen: false,
    solveRunning: false,
    solveStatus: '',
    solveProgress: 0,
    solveError: '',
    solveAbort: null,
    solveResults: null,        // response from POST /api/solver/run
    modalOpen: false,
    modalTab: 'compare',       // 'compare' | 'plan_1' | 'plan_2' | 'plan_3'
    saveFlash: '',             // e.g. 'Saved to Draft 2'
    toastMsg: '',
    // Swap picker inside Planner
    swapTarget: null,          // { gwIdx, outId } | null
    swapQ: '',
    // Memoization buckets
    _memoKey: '',
    _memoDraftSummaries: null,
    _memoBaseline: null,
    _booting: false,
    _lastError: '',
  });

  function showToast(msg) {
    store.toastMsg = msg;
    if (typeof window.toast === 'function') {
      try { window.toast(msg); return; } catch (_) {}
    }
    setTimeout(() => {
      if (store.toastMsg === msg) {
        store.toastMsg = '';
        renderGG();
      }
    }, 2400);
  }

  function halfForGw(gw) {
    return safeNum(gw, 1) <= 19 ? 1 : 2;
  }

  function extractUsedChipsThisHalf(startGw) {
    const arr = Array.isArray(window.state?.history?.chips) ? window.state.history.chips : [];
    const targetHalf = halfForGw(startGw);
    const out = new Set();
    for (const c of arr) {
      const gw = safeNum(c?.event || c?.gw, 0);
      if (!gw || halfForGw(gw) !== targetHalf) continue;
      const n = String(c?.name || c?.chip || '').toLowerCase();
      if (n.includes('wild')) out.add('WC');
      else if (n.includes('free')) out.add('FH');
      else if (n.includes('bboost') || n.includes('bench')) out.add('BB');
      else if (n.includes('3xc') || n.includes('triple')) out.add('TC');
    }
    return [...out];
  }

  function activeManagerId() {
    const raw = (typeof window.vxActiveManagerId === 'function' ? window.vxActiveManagerId() : '')
      || window.state?.managerId
      || (() => { try { return localStorage.getItem('vortex_manager') || ''; } catch (_) { return ''; } })()
      || '';
    const s = String(raw || '').trim();
    return /^[1-9]\d*$/.test(s) ? parseInt(s, 10) : 0;
  }

  function computeDeadlineKey() {
    const st = window.state;
    const gw = safeNum(st?.teamMatrix?.teams?.[0]?.weeks?.[0]?.gw || st?.nextGw || st?.gw, 1);
    const events = st?.bootstrap?.events || st?.events || [];
    const ev = Array.isArray(events) ? events.find(e => safeNum(e?.id) === gw) : null;
    const dl = String(ev?.deadline_time || st?.deadline || 'current');
    return { gw, dl, key: `gw${gw}_${dl}` };
  }

  // =====================================================================
  // 2. FAST PROJECTION CACHE (memory + localStorage keyed by gw + deadline)
  // =====================================================================
  function hydrateProjectionsFromArray(players) {
    if (!Array.isArray(players) || !players.length) return;
    const m = new Map();
    for (const p of players) {
      const id = safeNum(p?.id, 0);
      if (id > 0) m.set(id, p);
    }
    store.projectionsById = m;
    store._memoKey = '';
  }

  function readCachedProjections(cacheKey) {
    if (store.projCacheKey === cacheKey && store.projectionsById.size > 200) {
      return true;
    }
    const disk = readJson(PROJ_CACHE_KEY, null);
    if (disk && disk.key === cacheKey && Array.isArray(disk.players) && disk.players.length > 200) {
      // Compact cache only stores up to 10 GWs of minimal fields
      store.projCacheKey = cacheKey;
      hydrateProjectionsFromArray(disk.players);
      return true;
    }
    return false;
  }

  function compactPlayerForCache(p) {
    const weeks = (p.weeks || []).slice(0, 10).map(w => ({
      gw: safeNum(w?.gw, 0),
      xpts: Number(safeNum(w?.xpts, 0).toFixed(2)),
      xmins: Math.round(safeNum(w?.xmins, 0)),
      fixtures: (w?.fixtures || []).map(f => ({
        opp_short: f?.opp_short || '',
        home: !!f?.home,
        fdr: Number(safeNum(f?.fdr, 3).toFixed(1)),
      })),
    }));
    return {
      id: safeNum(p.id, 0),
      code: safeNum(p.code, 0),
      photo: p.photo || '',
      name: p.name || '',
      team_id: safeNum(p.team_id || p.team, 0),
      team_short: p.team_short || '',
      element_type: safeNum(p.element_type, 0),
      position: p.position || '',
      price: Number(safeNum(p.price, 0).toFixed(1)),
      price_tenths: safeNum(p.price_tenths, Math.round(safeNum(p.price, 0) * 10)),
      selected_by_percent: safeNum(p.selected_by_percent, 0),
      status: p.status || 'a',
      news: p.news || '',
      xmins: Math.round(safeNum(p.xmins, 0)),
      next_xpts: Number(safeNum(p.next_xpts, 0).toFixed(2)),
      weeks,
    };
  }

  async function ensureProjections(forceRefresh = false) {
    const { gw, dl, key } = computeDeadlineKey();
    const wantH = Math.max(store.horizonGws, 5);
    const cacheKey = `${key}_h${wantH}`;
    if (!forceRefresh && readCachedProjections(cacheKey)) return true;

    // Fast path: reuse already-loaded window.state.playerDb if available
    if (!forceRefresh && Array.isArray(window.state?.playerDb?.players) && window.state.playerDb.players.length > 200) {
      const sampleLen = window.state.playerDb.players[0]?.weeks?.length || 0;
      if (sampleLen >= wantH) {
        store.projCacheKey = cacheKey;
        hydrateProjectionsFromArray(window.state.playerDb.players);
        return true;
      }
    }

    if (store.projLoading) return false;
    store.projLoading = true;
    try {
      const resp = await fetch(`/api/players?horizon=${wantH}`, { credentials: 'same-origin' });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const list = Array.isArray(data?.players) ? data.players : [];
      if (list.length) {
        const realGw = safeNum(data.gw, gw);
        store.startGw = realGw;
        store.deadline = dl;
        store.projCacheKey = `gw${realGw}_${dl}_h${wantH}`;
        hydrateProjectionsFromArray(list);
        // Save compact copy to localStorage
        const compact = list.map(compactPlayerForCache);
        writeJson(PROJ_CACHE_KEY, { key: store.projCacheKey, savedAt: Date.now(), players: compact });
      }
      return true;
    } catch (e) {
      store._lastError = `Unable to load player projections (${e?.message || 'network error'}).`;
      return false;
    } finally {
      store.projLoading = false;
    }
  }

  // =====================================================================
  // 3. SYNC SHARED STORE FROM window.state (instant, single-render hydration)
  // =====================================================================
  function syncStoreFromAppState() {
    const st = window.state;
    if (!st) return false;

    const rawSq = Array.isArray(st.squad) ? st.squad : [];
    if (rawSq.length !== 15) return false;

    const { gw, dl } = computeDeadlineKey();
    const firstTmGw = st.teamMatrix?.teams?.[0]?.weeks?.[0]?.gw;
    const startGw = safeNum(firstTmGw || rawSq[0]?.weeks?.[0]?.gw || gw, 1);

    store.startGw = startGw;
    store.deadline = dl;
    store.teamId = activeManagerId();
    // Bank in window.state is in tenths (e.g. 9 = £0.9m)
    const bankTenths = safeNum(st.bank, 0);
    store.bank = Number((bankTenths / 10).toFixed(1));
    try {
      const w = typeof window.plannerWallet === 'function' ? window.plannerWallet() : null;
      if (w?.bank != null && Number.isFinite(Number(w.bank))) {
        store.bank = Number((Number(w.bank) / 10).toFixed(1));
      }
      if (w?.ft != null && Number.isFinite(Number(w.ft))) {
        store.freeTransfers = Math.max(0, Math.min(5, Math.round(Number(w.ft))));
      }
    } catch (_) {}
    if (st.home_next_ft != null && Number.isFinite(Number(st.home_next_ft))) {
      store.freeTransfers = Math.max(0, Math.min(5, Math.round(Number(st.home_next_ft))));
    }

    store.chipsUsedThisHalf = extractUsedChipsThisHalf(startGw);

    // Normalize 15 squad players with merged projection weeks (WITHOUT changing player images!)
    const posCode = et => ({ 1: 'GKP', 2: 'DEF', 3: 'MID', 4: 'FWD' }[safeNum(et, 3)] || 'MID');
    store.squad = rawSq.map(raw => {
      const pid = safeNum(raw.id || raw.playerId, 0);
      const proj = store.projectionsById.get(pid);
      const buyTenths = safeNum(raw.buy_price_tenths || raw.price_tenths, 0);
      const sellTenths = safeNum(raw.selling_price_tenths || raw.sell_price_tenths || buyTenths, 0);
      const liveTenths = safeNum(proj?.price_tenths || raw.price_tenths, 0);
      const buyPrice = buyTenths > 0 ? Number((buyTenths / 10).toFixed(1)) : Number(safeNum(proj?.price || raw.price, 4.5).toFixed(1));
      const sellPrice = sellTenths > 0 ? Number((sellTenths / 10).toFixed(1)) : (liveTenths > 0 ? Number((liveTenths / 10).toFixed(1)) : buyPrice);
      const merged = Object.assign({}, proj || {}, raw, {
        id: pid,
        playerId: pid,
        position: raw.position || proj?.position || posCode(raw.element_type || proj?.element_type),
        element_type: safeNum(raw.element_type || proj?.element_type, 3),
        team_short: String(raw.team_short || proj?.team_short || '').toUpperCase(),
        buyPrice,
        sellPrice,
        price_tenths: liveTenths || Math.round(buyPrice * 10),
        weeks: (proj?.weeks?.length >= store.horizonGws) ? proj.weeks : (raw.weeks || proj?.weeks || []),
      });
      return merged;
    });

    const pById = new Map(store.squad.map(p => [p.id, p]));
    const lu = st.lineup || {};
    let starterIds = (Array.isArray(lu.starters) ? lu.starters : []).map(x => safeNum(typeof x === 'object' ? x.id : x, 0)).filter(id => pById.has(id));
    let benchIds = (Array.isArray(lu.bench) ? lu.bench : []).map(x => safeNum(typeof x === 'object' ? x.id : x, 0)).filter(id => pById.has(id));

    if (starterIds.length !== 11 || benchIds.length !== 4) {
      const opt = pickOptimalXi(store.squad, 0, null);
      starterIds = opt.xiIds;
      benchIds = opt.benchIds;
    }

    const sortedSt = [...starterIds].sort((a, b) => playerGwXpts(pById.get(b), 0) - playerGwXpts(pById.get(a), 0));
    const capId = pById.has(safeNum(lu.captain_id, 0)) ? safeNum(lu.captain_id, 0) : (sortedSt[0] || 0);
    const viceId = pById.has(safeNum(lu.vice_id, 0)) && safeNum(lu.vice_id, 0) !== capId
      ? safeNum(lu.vice_id, 0)
      : (sortedSt.find(id => id !== capId) || capId);

    store.lineup = { starters: starterIds, bench: benchIds, captainId: capId, viceId };
    store._memoKey = '';
    return true;
  }

  function playerById(pid) {
    const id = safeNum(pid, 0);
    return store.projectionsById.get(id)
      || store.squad.find(p => p.id === id)
      || null;
  }

  function playerGwObj(p, gwIdx) {
    if (!p) return null;
    const gw = store.startGw + gwIdx;
    const ws = p.weeks || [];
    return ws.find(w => safeNum(w?.gw, -1) === gw) || ws[gwIdx] || null;
  }

  function playerGwXpts(p, gwIdx) {
    if (!p) return 0;
    const w = playerGwObj(p, gwIdx);
    if (w && w.xpts != null) return safeNum(w.xpts, 0);
    return gwIdx === 0 ? safeNum(p.next_xpts ?? p.ep_next, 0) : 0;
  }

  function pickOptimalXi(players, gwIdx, chip) {
    const byPos = { 1: [], 2: [], 3: [], 4: [] };
    for (const p of players) {
      const et = safeNum(p?.element_type, 3);
      if (byPos[et]) byPos[et].push(p);
    }
    const sorter = (a, b) => playerGwXpts(b, gwIdx) - playerGwXpts(a, gwIdx);
    Object.values(byPos).forEach(arr => arr.sort(sorter));
    const xi = [];
    if (byPos[1][0]) xi.push(byPos[1][0]);
    xi.push(...byPos[2].slice(0, 3), ...byPos[3].slice(0, 2), ...byPos[4].slice(0, 1));
    const rest = [...byPos[2].slice(3), ...byPos[3].slice(2), ...byPos[4].slice(1)].sort(sorter);
    while (xi.length < 11 && rest.length) xi.push(rest.shift());
    const xiSet = new Set(xi.map(p => p.id));
    const gkSub = byPos[1].filter(p => !xiSet.has(p.id));
    const outSub = players.filter(p => !xiSet.has(p.id) && safeNum(p.element_type, 3) !== 1).sort(sorter);
    const bench = [...gkSub, ...outSub];
    const xiSorted = [...xi].sort(sorter);
    const capId = xiSorted[0]?.id || players[0]?.id || 0;
    const vcId = xiSorted[1]?.id || capId;
    const xiPts = xi.reduce((s, p) => s + playerGwXpts(p, gwIdx), 0);
    const capPts = playerGwXpts(xiSorted[0], gwIdx);
    const benchPts = bench.reduce((s, p) => s + playerGwXpts(p, gwIdx), 0);
    const gross = xiPts + (chip === 'TC' ? 2 : 1) * capPts + (chip === 'BB' ? benchPts : 0);
    return {
      xiIds: xi.map(p => p.id),
      benchIds: bench.map(p => p.id),
      captainId: capId,
      viceId: vcId,
      grossXpts: Number(gross.toFixed(2)),
    };
  }

  // =====================================================================
  // 4. DRAFT & TIMELINE REPLAY (pure, memoized — handles 1-10 GW slider)
  // =====================================================================
  function getActiveChipForGw(gw, draft) {
    if (draft?.chips && draft.chips[gw]) return draft.chips[gw];
    const ch = store.solverConfig.chips;
    if (ch.mode === 'none') return null;
    for (const code of CHIP_ORDER) {
      const cfg = ch[CHIP_META[code].key];
      if (cfg?.status === 'manual' && safeNum(cfg.gw, 0) === gw) return code;
    }
    return null;
  }

  function replayDraftWeeks(draft, horizon) {
    const startGw = store.startGw;
    const baseSqIds = store.squad.map(p => p.id);
    const sellMap = {};
    for (const p of store.squad) {
      sellMap[p.id] = safeNum(p.sellPrice ?? p.price, 4.5);
    }
    let curSq = [...baseSqIds];
    let curBank = store.bank;
    let curFt = store.freeTransfers;
    const weeks = [];
    let netTotal = 0;
    let grossTotal = 0;
    let totalHits = 0;
    let totalTransfers = 0;
    const chipsUsed = [];

    for (let wi = 0; wi < horizon; wi++) {
      const gw = startGw + wi;
      const chip = (draft?.id === 'current_team') ? null : getActiveChipForGw(gw, draft);
      if (chip) chipsUsed.push({ chip, gw });

      const plannedMoves = (draft?.transfersByGw && Array.isArray(draft.transfersByGw[gw]))
        ? draft.transfersByGw[gw]
        : [];
      const appliedMoves = [];
      let prevSq = null;
      let prevBank = curBank;
      if (chip === 'FH') {
        prevSq = [...curSq];
        prevBank = curBank;
      }

      for (const mv of plannedMoves) {
        const outId = safeNum(mv.outPlayerId || mv.outId, 0);
        const inId = safeNum(mv.inPlayerId || mv.inId, 0);
        if (!outId || !inId || !curSq.includes(outId) || curSq.includes(inId)) continue;
        const outP = playerById(outId);
        const inP = playerById(inId);
        const sp = safeNum(mv.outPrice, sellMap[outId] ?? safeNum(outP?.price, 4.5));
        const bp = safeNum(mv.inPrice, safeNum(inP?.price, 4.5));
        curSq = curSq.map(id => (id === outId ? inId : id));
        delete sellMap[outId];
        sellMap[inId] = bp;
        curBank = Number((curBank + sp - bp).toFixed(1));
        appliedMoves.push({
          outPlayerId: outId,
          outName: mv.outName || outP?.name || `#${outId}`,
          outClub: mv.outClub || outP?.team_short || '',
          outPrice: sp,
          inPlayerId: inId,
          inName: mv.inName || inP?.name || `#${inId}`,
          inClub: mv.inClub || inP?.team_short || '',
          inPrice: bp,
        });
      }

      const hits = (chip === 'WC' || chip === 'FH') ? 0 : Math.max(0, appliedMoves.length - curFt);
      const hitCost = hits * 4;
      const sqPlayers = curSq.map(id => playerById(id)).filter(Boolean);
      const ovr = draft?.lineupByGw?.[gw];
      let xiIds, benchIds, capId, vcId, gwGross;
      if (ovr && Array.isArray(ovr.xiIds) && ovr.xiIds.length === 11 && ovr.xiIds.every(id => curSq.includes(id))) {
        xiIds = ovr.xiIds;
        benchIds = (ovr.benchIds || []).filter(id => curSq.includes(id) && !xiIds.includes(id));
        const xiSet = new Set(xiIds);
        for (const id of curSq) if (!xiSet.has(id) && !benchIds.includes(id)) benchIds.push(id);
        capId = xiIds.includes(ovr.captainId) ? ovr.captainId : xiIds[0];
        vcId = xiIds.includes(ovr.viceId) && ovr.viceId !== capId ? ovr.viceId : (xiIds[1] || capId);
        const xiPts = xiIds.reduce((s, id) => s + playerGwXpts(playerById(id), wi), 0);
        const capPts = playerGwXpts(playerById(capId), wi);
        const bPts = benchIds.reduce((s, id) => s + playerGwXpts(playerById(id), wi), 0);
        gwGross = Number((xiPts + (chip === 'TC' ? 2 : 1) * capPts + (chip === 'BB' ? bPts : 0)).toFixed(2));
      } else {
        const opt = pickOptimalXi(sqPlayers, wi, chip);
        xiIds = opt.xiIds;
        benchIds = opt.benchIds;
        capId = opt.captainId;
        vcId = opt.viceId;
        gwGross = opt.grossXpts;
      }
      const gwNet = Number((gwGross - hitCost).toFixed(2));
      const ftBefore = curFt;
      const ftAfter = (chip === 'FH' || chip === 'WC')
        ? Math.min(5, curFt)
        : Math.min(5, Math.max(0, curFt - appliedMoves.length) + 1);

      const fdrAvg = (() => {
        const vals = [];
        for (const id of xiIds) {
          const w = playerGwObj(playerById(id), wi);
          for (const fx of (w?.fixtures || [])) {
            if (fx?.fdr != null) vals.push(safeNum(fx.fdr, 3));
          }
        }
        return vals;
      })();

      weeks.push({
        wi,
        gw,
        chip,
        transfers: appliedMoves,
        hits,
        hitCost,
        ftBefore,
        ftAfter,
        bankAfter: curBank,
        gwGrossXpts: gwGross,
        gwNetXpts: gwNet,
        captainId: capId,
        captainName: playerById(capId)?.name || '',
        viceId: vcId,
        viceName: playerById(vcId)?.name || '',
        xiIds,
        benchIds,
        squadIds: [...curSq],
        fdrSample: fdrAvg.slice(0, 5),
      });

      grossTotal += gwGross;
      netTotal += gwNet;
      totalHits += hits;
      totalTransfers += appliedMoves.length;

      if (chip === 'FH' && prevSq) {
        curSq = prevSq;
        curBank = prevBank;
      }
      curFt = ftAfter;
    }

    return {
      draftId: draft?.id || 'current_team',
      name: draft?.name || 'Current Team (Base)',
      grossTotal: Number(grossTotal.toFixed(1)),
      netTotal: Number(netTotal.toFixed(1)),
      totalHits,
      totalTransfers,
      chipsUsed,
      weeks,
      endingBank: curBank,
    };
  }

  function getMemoizedSummaries() {
    const key = [
      store.startGw,
      store.horizonGws,
      store.bank,
      store.freeTransfers,
      store.squad.map(p => p.id).join(','),
      JSON.stringify(store.savedDrafts),
      store.previewPlan?.planId || '',
      store.solverConfig.chips.mode,
    ].join('|');
    if (store._memoKey === key && store._memoDraftSummaries) {
      return store._memoDraftSummaries;
    }
    const baseDraft = { id: 'current_team', name: 'Current Team (Base)', locked: true, transfersByGw: {}, chips: {} };
    const baseline = replayDraftWeeks(baseDraft, store.horizonGws);
    const list = [Object.assign({}, baseline, { locked: true, delta: 0, draft: baseDraft })];
    for (const d of store.savedDrafts) {
      const rep = replayDraftWeeks(d, store.horizonGws);
      list.push(Object.assign({}, rep, {
        locked: false,
        delta: Number((rep.netTotal - baseline.netTotal).toFixed(1)),
        draft: d,
      }));
    }
    store._memoKey = key;
    store._memoBaseline = baseline;
    store._memoDraftSummaries = list;
    return list;
  }

  function getActiveSummary() {
    const list = getMemoizedSummaries();
    return list.find(s => s.draftId === store.activeDraftId) || list[0];
  }

  function persistDrafts() {
    writeJson(DRAFTS_KEY, store.savedDrafts);
    store._memoKey = '';
  }

  function persistSolverConfig() {
    writeJson(SOLVER_CFG_KEY, store.solverConfig);
    store._memoKey = '';
  }

  function ensureEditableDraft() {
    if (store.activeDraftId && store.activeDraftId !== 'current_team') {
      const found = store.savedDrafts.find(d => d.id === store.activeDraftId);
      if (found) return found;
    }
    // Auto-create Draft 1 if user edits from locked Current Team (Base)
    const id = 'draft_' + Date.now();
    const num = store.savedDrafts.length + 1;
    const d = {
      id,
      name: `Draft ${num}`,
      transfersByGw: {},
      chips: {},
      lineupByGw: {},
    };
    store.savedDrafts.push(d);
    store.activeDraftId = id;
    store.unsavedDraftIds[id] = true;
    persistDrafts();
    return d;
  }

  function planToDraftPatch(plan) {
    const transfersByGw = {};
    const chips = {};
    const lineupByGw = {};
    for (const gwRec of (plan?.gameweeks || [])) {
      const gw = safeNum(gwRec.gw, 0);
      if (!gw) continue;
      if (Array.isArray(gwRec.transfers) && gwRec.transfers.length) {
        transfersByGw[gw] = gwRec.transfers.map(m => ({
          outPlayerId: safeNum(m.outPlayerId, 0),
          outName: m.outName || '',
          outClub: m.outClub || '',
          outPrice: safeNum(m.outPrice, 0),
          inPlayerId: safeNum(m.inPlayerId, 0),
          inName: m.inName || '',
          inClub: m.inClub || '',
          inPrice: safeNum(m.inPrice, 0),
        }));
      }
      if (gwRec.chip) chips[gw] = gwRec.chip;
      if (Array.isArray(gwRec.startingXiIds) && gwRec.startingXiIds.length === 11) {
        lineupByGw[gw] = {
          xiIds: gwRec.startingXiIds,
          benchIds: gwRec.benchOrderIds || [],
          captainId: gwRec.captainId,
          viceId: gwRec.viceCaptainId,
        };
      }
    }
    return { transfersByGw, chips, lineupByGw };
  }

  // =====================================================================
  // 5. PITCH SYNC (REUSES EXISTING tpPitch/tpListView & PLAYER IMAGES!)
  // =====================================================================
  function buildPitchWeekObject(displayWeek) {
    const wi = displayWeek.wi;
    const toPlayerObj = (id) => {
      const p = playerById(id);
      if (!p) return null;
      const copy = Object.assign({}, p);
      if (!Array.isArray(copy.weeks) || copy.weeks.length < store.horizonGws) {
        const w = playerGwObj(p, wi);
        copy.weeks = Array.from({ length: store.horizonGws }, (_, idx) => (idx === wi && w ? w : (p.weeks?.[idx] || { gw: store.startGw + idx, xpts: 0, xmins: 0, fixtures: [] })));
      }
      return copy;
    };
    const starters = (displayWeek.xiIds || []).map(toPlayerObj).filter(Boolean);
    const bench = (displayWeek.benchIds || []).map(toPlayerObj).filter(Boolean);
    const allPlayers = [...starters, ...bench];

    // Keep state.teamPlanner minimally synced so existing tpCard()/tpPitch() works untouched
    if (!window.state) window.state = {};
    window.state.teamPlanner = Object.assign(window.state.teamPlanner || {}, {
      wi,
      selected: 'gg',
      manual: {},
      undo: window.state.teamPlanner?.undo || [],
      redo: window.state.teamPlanner?.redo || [],
    });

    return {
      wi,
      gw: displayWeek.gw,
      active_chip: displayWeek.chip || '',
      score: displayWeek.gwGrossXpts,
      score_net: displayWeek.gwNetXpts,
      hits: displayWeek.hits,
      bank: Math.round(safeNum(displayWeek.bankAfter, 0) * 10),
      ft_before: displayWeek.ftBefore,
      ft_after: displayWeek.ftAfter,
      transfers: displayWeek.transfers || [],
      starters,
      bench,
      all_players: allPlayers,
      captain_id: displayWeek.captainId,
      vice_id: displayWeek.viceId,
    };
  }

  function getActiveDisplayWeek() {
    if (store.previewPlan && Array.isArray(store.previewPlan.gameweeks) && store.previewPlan.gameweeks.length) {
      const idx = Math.max(0, Math.min(store.previewPlan.gameweeks.length - 1, store.selectedGwIdx));
      const gr = store.previewPlan.gameweeks[idx];
      const baseSum = getActiveSummary();
      const fallback = baseSum.weeks[idx] || baseSum.weeks[0];
      return {
        wi: idx,
        gw: gr.gw,
        chip: gr.chip || null,
        transfers: gr.transfers || [],
        hits: safeNum(gr.hits, 0),
        hitCost: safeNum(gr.hitCost, 0),
        ftBefore: idx === 0 ? store.freeTransfers : safeNum(store.previewPlan.gameweeks[idx - 1]?.ftAfterGw, 1),
        ftAfter: safeNum(gr.ftAfterGw, 1),
        bankAfter: safeNum(gr.bankAfterGw, store.bank),
        gwGrossXpts: safeNum(gr.gwGrossXpts, 0),
        gwNetXpts: safeNum(gr.gwNetXpts, 0),
        captainId: gr.captainId || fallback?.captainId || 0,
        captainName: gr.captainName || playerById(gr.captainId)?.name || '',
        viceId: gr.viceCaptainId || fallback?.viceId || 0,
        viceName: gr.viceCaptainName || playerById(gr.viceCaptainId)?.name || '',
        xiIds: (gr.startingXiIds && gr.startingXiIds.length === 11) ? gr.startingXiIds : (fallback?.xiIds || []),
        benchIds: (gr.benchOrderIds && gr.benchOrderIds.length === 4) ? gr.benchOrderIds : (fallback?.benchIds || []),
        isPreview: true,
      };
    }
    const sum = getActiveSummary();
    const idx = Math.max(0, Math.min(sum.weeks.length - 1, store.selectedGwIdx));
    return sum.weeks[idx] || sum.weeks[0];
  }

  // =====================================================================
  // 6. CHIP CONFLICT & RULE VALIDATION
  // =====================================================================
  function getChipConflict() {
    const ch = store.solverConfig.chips;
    if (ch.mode === 'none') return null;
    const seen = {};
    for (const code of CHIP_ORDER) {
      const cfg = ch[CHIP_META[code].key];
      if (!cfg || cfg.status !== 'manual' || !cfg.gw) continue;
      if (store.chipsUsedThisHalf.includes(code)) {
        return `${CHIP_META[code].name} (${code}) has already been used this half-season.`;
      }
      if (seen[cfg.gw]) {
        return `Conflict: ${CHIP_META[seen[cfg.gw]].name} and ${CHIP_META[code].name} are both scheduled in GW${cfg.gw}. Pick different gameweeks.`;
      }
      seen[cfg.gw] = code;
    }
    return null;
  }

  function getRuleConflict() {
    const r = store.solverConfig.rules;
    const holds = new Set((r.holdPlayerIds || []).map(Number));
    for (const fs of (r.forceSell || [])) {
      const id = safeNum(fs.playerId, 0);
      if (holds.has(id)) {
        const name = playerById(id)?.name || `#${id}`;
        return `Rule conflict: ${name} is both Locked (Hold) and Force Sold. Remove one rule before solving.`;
      }
    }
    return null;
  }

  function countActiveRules() {
    const r = store.solverConfig.rules;
    return (r.holdPlayerIds?.length || 0)
      + (r.forceSell?.length || 0)
      + (r.forceBuy?.length || 0)
      + (r.avoidClubs?.length || 0)
      + (r.keepFtsInGws?.length || 0);
  }

  // =====================================================================
  // 7. RENDERERS (Top Bar | Planner Tab | Solver Tab | Modal)
  // =====================================================================
  function renderTopBar(displayWeek, activeSummary) {
    const startGw = store.startGw;
    const endGw = startGw + store.horizonGws - 1;
    const isPreview = !!store.previewPlan;
    const weeksList = isPreview ? store.previewPlan.gameweeks : activeSummary.weeks;
    const horizonNet = isPreview
      ? safeNum(store.previewPlan.netXpts, 0)
      : activeSummary.netTotal;
    const ftMax = 5;
    const remFt = isPreview
      ? safeNum(displayWeek.ftAfter, 0)
      : Math.max(0, safeNum(displayWeek.ftBefore, 0) - (displayWeek.transfers?.length || 0));

    const pills = weeksList.map((w, idx) => {
      const gw = safeNum(w.gw, startGw + idx);
      const chip = w.chip || null;
      const moves = (w.transfers || []).length;
      const activeCls = idx === store.selectedGwIdx ? 'active' : '';
      return `<button type="button" role="tab" aria-selected="${idx === store.selectedGwIdx}" class="gg-gw-pill ${activeCls}" onclick="ggSelectGw(${idx})">`
        + `<span>GW${gw}</span>`
        + (chip ? `<span class="gg-gw-chip is-${chip}">${chip}</span>` : (moves ? `<span class="gg-gw-mv">${moves}T</span>` : ''))
        + `</button>`;
    }).join('');

    const previewBanner = isPreview
      ? `<div class="gg-preview-banner">`
        + `<span>Previewing <strong>${escHtml(store.previewPlan.label)}</strong> on pitch · Net <span class="gg-num">${safeNum(store.previewPlan.netXpts, 0).toFixed(1)}</span> pts (not saved yet)</span>`
        + `<div class="gg-preview-actions">`
        + `<button type="button" class="gg-btn is-sm is-primary" onclick="ggSavePlanToCurrent('${escHtml(store.previewPlan.planId)}')">Save to Current</button>`
        + `<button type="button" class="gg-btn is-sm" onclick="ggSavePlanAsNew('${escHtml(store.previewPlan.planId)}')">Save as New Draft</button>`
        + `<button type="button" class="gg-btn is-sm is-link" onclick="ggClearPreview()">Exit Preview</button>`
        + `</div></div>`
      : '';

    return `<div class="gg-topbar">`
      + `<div class="gg-horizon-row">`
      + `<label for="ggHorizonSlider" class="gg-horizon-label">Plan Horizon</label>`
      + `<div class="gg-horizon-slider-wrap">`
      + `<input id="ggHorizonSlider" class="gg-slider" type="range" min="1" max="10" step="1" value="${store.horizonGws}" oninput="ggSetHorizon(this.value)">`
      + `</div>`
      + `<div class="gg-horizon-readout">GW${startGw} → GW${endGw} (${store.horizonGws} GW${store.horizonGws > 1 ? 's' : ''})</div>`
      + `</div>`
      + `<div class="gg-gw-strip" role="tablist" aria-label="Active gameweek strip">${pills}</div>`
      + `<div class="gg-kpi-strip">`
      + `<div class="gg-kpi"><span class="gg-kpi-lbl">GW${displayWeek.gw} xPts</span><span class="gg-kpi-val">${safeNum(displayWeek.gwNetXpts, 0).toFixed(1)}</span><span class="gg-kpi-sub">${displayWeek.chip ? `${displayWeek.chip} active` : (displayWeek.hits ? `Includes -${displayWeek.hitCost} hit` : `C: ${escHtml(displayWeek.captainName || '—')}`)}</span></div>`
      + `<div class="gg-kpi"><span class="gg-kpi-lbl">Horizon Total</span><span class="gg-kpi-val">${horizonNet.toFixed(1)}</span><span class="gg-kpi-sub">Net · GW${startGw}–${endGw}</span></div>`
      + `<div class="gg-kpi"><span class="gg-kpi-lbl">In the Bank</span><span class="gg-kpi-val">${fmtBank(displayWeek.bankAfter)}</span><span class="gg-kpi-sub">Remaining ITB</span></div>`
      + `<div class="gg-kpi"><span class="gg-kpi-lbl">Free Transfers</span><span class="gg-kpi-val">${remFt}/${ftMax}</span><span class="gg-kpi-sub">Max 5 rolled</span></div>`
      + `</div>`
      + previewBanner
      + `</div>`;
  }

  function fdrDotColor(fdr) {
    if (fdr <= 2.2) return '#10b981';
    if (fdr <= 2.8) return '#38bdf8';
    if (fdr <= 3.4) return '#94a3b8';
    return '#ef4444';
  }

  function renderPlannerTab(summaries, activeSummary) {
    const startGw = store.startGw;
    const endGw = startGw + store.horizonGws - 1;

    // 1. Saved Plans / Drafts Table (Single HORIZON TOTAL + Delta vs Current Team)
    const draftRows = summaries.map(s => {
      const isAct = s.draftId === store.activeDraftId;
      const isUnsaved = !!store.unsavedDraftIds[s.draftId];
      const deltaStr = s.locked
        ? '<span class="gg-delta is-flat">Base</span>'
        : `<span class="gg-delta ${s.delta > 0.05 ? 'is-pos' : (s.delta < -0.05 ? 'is-neg' : 'is-flat')}">${s.delta >= 0 ? '+' : ''}${s.delta.toFixed(1)}</span>`;
      const chipsHtml = (s.chipsUsed || []).length
        ? s.chipsUsed.map(c => `<span class="gg-gw-chip is-${c.chip}">${c.chip} ${c.gw}</span>`).join(' ')
        : '<span class="gg-card-sub">—</span>';

      const nameCell = store.renamingDraftId === s.draftId
        ? `<input class="gg-input" style="max-width:190px;min-height:30px;padding:3px 8px" value="${escHtml(s.name)}" onclick="event.stopPropagation()" onkeydown="if(event.key==='Enter')ggCommitRename('${escHtml(s.draftId)}',this.value);if(event.key==='Escape')ggCancelRename()" onblur="ggCommitRename('${escHtml(s.draftId)}',this.value)" autofocus>`
        : `<span class="gg-draft-name">${isUnsaved ? '<span class="gg-unsaved-dot" title="Unsaved changes"></span>' : ''}${escHtml(s.name)}</span>`;

      const menuHtml = s.locked
        ? `<span class="gg-card-sub">Locked</span>`
        : `<div class="gg-menu-wrap">`
          + `<button type="button" class="gg-btn is-sm is-link" onclick="event.stopPropagation();ggToggleDraftMenu('${escHtml(s.draftId)}')" aria-label="Draft options">⋮</button>`
          + (store.draftMenuOpenId === s.draftId
              ? `<div class="gg-menu-pop" onclick="event.stopPropagation()">`
                + `<button type="button" onclick="ggStartRename('${escHtml(s.draftId)}')">Rename</button>`
                + `<button type="button" onclick="ggDuplicateDraft('${escHtml(s.draftId)}', false)">Duplicate</button>`
                + `<button type="button" onclick="ggDuplicateDraft('${escHtml(s.draftId)}', true)">Duplicate up to GW${startGw + store.selectedGwIdx}</button>`
                + `<button type="button" onclick="ggResetDraft('${escHtml(s.draftId)}')">Reset</button>`
                + `<button type="button" class="is-danger" onclick="ggDeleteDraft('${escHtml(s.draftId)}')">Delete</button>`
                + `</div>`
              : '')
          + `</div>`;

      return `<tr class="${isAct ? 'is-active' : ''}" onclick="ggSelectDraft('${escHtml(s.draftId)}')">`
        + `<td>${nameCell}</td>`
        + `<td class="num"><strong>${s.netTotal.toFixed(1)}</strong>${deltaStr}</td>`
        + `<td>${chipsHtml}</td>`
        + `<td class="num">${menuHtml}</td>`
        + `</tr>`;
    }).join('');

    const draftsCard = `<section class="gg-card">`
      + `<div class="gg-card-head">`
      + `<div><h3 class="gg-card-title">Saved Plans &amp; Drafts</h3><div class="gg-card-sub">Horizon Total (Net xPts minus hits) · GW${startGw}–${endGw}</div></div>`
      + `<div style="display:flex;gap:8px;flex-wrap:wrap">`
      + `<button type="button" class="gg-btn is-sm" onclick="ggNewBlankDraft()">+ New Blank Draft</button>`
      + `<button type="button" class="gg-btn is-sm is-primary" onclick="ggSaveAllDrafts()">Save All</button>`
      + `</div></div>`
      + `<div class="gg-drafts-wrap"><table class="gg-drafts-tbl">`
      + `<thead><tr><th>Plan</th><th class="num">Horizon Total</th><th>Chips</th><th class="num">Actions</th></tr></thead>`
      + `<tbody>${draftRows}</tbody>`
      + `</table></div>`
      + `</section>`;

    // 2. Selected Draft Timeline (1:1 synced with slider & pitch)
    const timelineRows = activeSummary.weeks.map((w, idx) => {
      const selCls = idx === store.selectedGwIdx ? 'is-selected' : '';
      const dots = (w.fdrSample || []).map(f => `<span class="gg-fdr-dot" style="background:${fdrDotColor(f)}" title="FDR ${f}"></span>`).join('');
      const movesHtml = (w.transfers || []).length
        ? w.transfers.map((m, mi) => `<div class="gg-move-line">`
            + `<span class="gg-out">${escHtml(m.outName)}</span>`
            + `<span aria-hidden="true">→</span>`
            + `<span class="gg-in">${escHtml(m.inName)}</span>`
            + `<button type="button" class="gg-btn is-sm is-link" style="padding:0 5px;min-height:22px" onclick="event.stopPropagation();ggUndoMove(${w.gw},${mi})" title="Undo transfer" aria-label="Undo transfer">✕</button>`
            + `</div>`).join('')
        : `<span class="gg-roll-lbl">ROLL FT (${w.ftBefore} → ${w.ftAfter})</span>`;
      const chipBadge = w.chip
        ? `<button type="button" class="gg-gw-chip is-${w.chip}" style="border:none;cursor:pointer" onclick="event.stopPropagation();ggJumpToSolverChips()" title="Edit chip in Solver">${w.chip}</button>`
        : '';

      return `<div class="gg-gw-row ${selCls}" onclick="ggSelectGw(${idx})">`
        + `<div class="gg-gw-row-head"><div style="display:flex;align-items:center;gap:5px"><span class="gg-gw-row-num">GW${w.gw}</span>${chipBadge}</div><div class="gg-fdr-dots">${dots}</div></div>`
        + `<div class="gg-moves-list">${movesHtml}<div class="gg-card-sub">C: ${escHtml(w.captainName || '—')} · ${w.hits ? `<span style="color:var(--gg-neg)">-${w.hitCost} hit</span> · ` : ''}FT ${w.ftAfter}/5 · ${fmtBank(w.bankAfter)}</div></div>`
        + `<div class="gg-gw-row-meta"><span class="gg-gw-row-pts">${w.gwNetXpts.toFixed(1)}</span><span class="gg-gw-row-sub">xPts</span></div>`
        + `</div>`;
    }).join('');

    const timelineCard = `<section class="gg-card">`
      + `<div class="gg-card-head">`
      + `<div><h3 class="gg-card-title">${escHtml(activeSummary.name)} Timeline</h3><div class="gg-card-sub">Click any GW row to sync the pitch</div></div>`
      + `</div>`
      + `<div class="gg-timeline">${timelineRows}</div>`
      + `</section>`;

    // 3. Bottom Quick Actions Bar (ONLY 3 buttons)
    const actionsCard = `<div class="gg-quick-actions">`
      + `<button type="button" class="gg-btn is-primary" onclick="ggOptimizeXiAndCaptain()">Optimize XI &amp; Captain</button>`
      + `<button type="button" class="gg-btn" onclick="ggAskSolverForUpgrades()">Ask Solver for Upgrades</button>`
      + `<button type="button" class="gg-btn" onclick="ggUndoResetDraft()">Undo / Reset Draft</button>`
      + `</div>`;

    return draftsCard + timelineCard + actionsCard;
  }

  function renderSolverTab() {
    const cfg = store.solverConfig;
    const st = cfg.strategy;
    const ch = cfg.chips;
    const rl = cfg.rules;
    const adv = cfg.advanced;
    const gws = Array.from({ length: store.horizonGws }, (_, i) => store.startGw + i);
    const chipConflict = getChipConflict();
    const ruleConflict = getRuleConflict();

    // CARD 1: Core Strategy (3-column grid)
    const card1 = `<section class="gg-card">`
      + `<div class="gg-card-head"><h3 class="gg-card-title">1. Core Strategy</h3><span class="gg-card-sub">Sensible defaults ready to solve immediately</span></div>`
      + `<div class="gg-core-grid">`
      + `<div class="gg-field"><span class="gg-field-lbl">Planning Style</span>`
      + `<div class="gg-seg">${[['safe', 'Safe'], ['balanced', 'Balanced'], ['aggressive', 'Aggressive']].map(([k, l]) => `<button type="button" class="${st.riskMode === k ? 'active' : ''}" onclick="ggSetStrategy('riskMode','${k}')">${l}</button>`).join('')}</div>`
      + `<span class="gg-field-hint">${st.riskMode === 'safe' ? 'Favors steady template picks.' : (st.riskMode === 'aggressive' ? 'Adds low-ownership rank leverage.' : 'Standard maximum expected points.')}</span></div>`
      + `<div class="gg-field"><span class="gg-field-lbl">Hit Allowance</span>`
      + `<select class="gg-select" onchange="ggSetStrategy('hitAllowance',this.value)">`
      + [['none', 'Avoid Hits (0)'], ['smart', 'Smart Hits (Auto)'], ['max1', 'Max 1 / GW'], ['max2', 'Max 2 / GW']].map(([k, l]) => `<option value="${k}" ${st.hitAllowance === k ? 'selected' : ''}>${l}</option>`).join('')
      + `</select><span class="gg-field-hint">Smart Hits only takes -4 when net gain exceeds 4 pts.</span></div>`
      + `<div class="gg-field"><span class="gg-field-lbl">Future Flexibility</span>`
      + `<div class="gg-seg">${[['off', 'Roll: Off'], ['low', 'Low'], ['medium', 'Med']].map(([k, l]) => `<button type="button" class="${st.ftRollBonus === k ? 'active' : ''}" onclick="ggSetStrategy('ftRollBonus','${k}')">${l}</button>`).join('')}</div>`
      + `<label class="gg-field-hint" style="display:flex;align-items:center;gap:8px">Bench weight: <strong class="gg-num">${Math.round(safeNum(st.benchWeight, 0.05) * 100)}%</strong></label>`
      + `<input class="gg-slider" type="range" min="0" max="15" step="1" value="${Math.round(safeNum(st.benchWeight, 0.05) * 100)}" oninput="ggSetStrategy('benchWeight', Number(this.value)/100)">`
      + `</div></div></section>`;

    // CARD 2: Chips Strategy (2x2 rectangular cards INSIDE Solver)
    const gwConflictSet = new Set();
    const seenGws = {};
    if (ch.mode !== 'none') {
      for (const code of CHIP_ORDER) {
        const c = ch[CHIP_META[code].key];
        if (c.status === 'manual' && c.gw) {
          if (seenGws[c.gw]) { gwConflictSet.add(code); gwConflictSet.add(seenGws[c.gw]); }
          seenGws[c.gw] = code;
        }
      }
    }
    const chipCards = CHIP_ORDER.map(code => {
      const meta = CHIP_META[code];
      const used = store.chipsUsedThisHalf.includes(code);
      const c = ch[meta.key];
      const isConf = gwConflictSet.has(code);
      const status = (ch.mode === 'none' || used) ? 'off' : c.status;
      return `<div class="gg-chip-card ${used ? 'is-used' : ''} ${isConf ? 'is-conflict' : ''}">`
        + `<div class="gg-chip-top"><span class="gg-chip-name"><span class="gg-gw-chip is-${code}">${code}</span>${meta.name}</span>`
        + (used ? `<span class="gg-card-sub">Used</span>` : `<div class="gg-seg">${[['off', 'Off'], ['manual', 'GW'], ['auto', 'Auto']].map(([k, l]) => `<button type="button" class="${status === k ? 'active' : ''}" onclick="ggSetChip('${code}','${k}')">${l}</button>`).join('')}</div>`)
        + `</div>`
        + (status === 'manual' && !used
            ? `<select class="gg-select" onchange="ggSetChipGw('${code}',Number(this.value))">${gws.map(g => `<option value="${g}" ${safeNum(c.gw, 0) === g ? 'selected' : ''}>GW${g}</option>`).join('')}</select>`
            : '')
        + `<div class="gg-chip-desc">${meta.desc}</div>`
        + `</div>`;
    }).join('');

    const card2 = `<section class="gg-card" id="ggSolverChipsCard">`
      + `<div class="gg-card-head"><h3 class="gg-card-title">2. Chips Strategy</h3>`
      + `<div class="gg-seg">${[['none', 'None'], ['manual', 'Manual GW'], ['auto', 'Auto-Find Best GW']].map(([k, l]) => `<button type="button" class="${ch.mode === k ? 'active' : ''}" onclick="ggSetChipsMode('${k}')">${l}</button>`).join('')}</div></div>`
      + (chipConflict ? `<div class="gg-conflict-msg">${escHtml(chipConflict)}</div>` : '')
      + `<div class="gg-chips-grid">${chipCards}</div>`
      + `</section>`;

    // CARD 3: Player & Team Rules (5 clean pills + 1 dynamic sub-box)
    const pillDef = [
      ['lock', 'Lock / Keep', rl.holdPlayerIds.length],
      ['sell', 'Force Sell', rl.forceSell.length],
      ['buy', 'Target / Buy', rl.forceBuy.length],
      ['club', 'Avoid Club', rl.avoidClubs.length],
      ['keepft', 'Keep FTs', rl.keepFtsInGws.length],
    ];
    const pillsHtml = pillDef.map(([k, l, cnt]) =>
      `<button type="button" class="gg-rule-pill ${store.solverRulePill === k ? 'active' : ''}" onclick="ggSetRulePill('${k}')">${l}${cnt ? ` (${cnt})` : ''}</button>`
    ).join('');

    let ruleSub = '';
    const q = store.solverSearchQ.trim().toLowerCase();
    if (store.solverRulePill === 'lock') {
      const tags = rl.holdPlayerIds.map(id => `<span class="gg-tag">${escHtml(playerById(id)?.name || `#${id}`)} <button type="button" onclick="ggRemoveHold(${id})">✕</button></span>`).join('');
      const matches = store.squad.filter(p => !rl.holdPlayerIds.includes(p.id) && (!q || p.name.toLowerCase().includes(q) || p.team_short.toLowerCase().includes(q))).slice(0, 8);
      ruleSub = `<input id="ggRuleSearchInput" class="gg-input" placeholder="Search squad players to lock (must NOT sell)…" value="${escHtml(store.solverSearchQ)}" oninput="ggSetRuleSearch(this.value)">`
        + (tags ? `<div class="gg-tags">${tags}</div>` : '')
        + `<div class="gg-search-results">${matches.map(p => `<button type="button" class="gg-search-row" onclick="ggAddHold(${p.id})"><span><strong>${escHtml(p.name)}</strong> · ${escHtml(p.team_short)} · ${p.position}</span><span class="gg-num">${fmtBank(p.sellPrice ?? p.price)}</span></button>`).join('')}</div>`;
    } else if (store.solverRulePill === 'sell') {
      const tags = rl.forceSell.map(fs => `<span class="gg-tag">${escHtml(playerById(fs.playerId)?.name || `#${fs.playerId}`)}${fs.byGw ? ` (by GW${fs.byGw})` : ''} <button type="button" onclick="ggRemoveForceSell(${fs.playerId})">✕</button></span>`).join('');
      const existingIds = new Set(rl.forceSell.map(x => safeNum(x.playerId, 0)));
      const matches = store.squad.filter(p => !existingIds.has(p.id) && (!q || p.name.toLowerCase().includes(q) || p.team_short.toLowerCase().includes(q))).slice(0, 8);
      ruleSub = `<div style="display:grid;grid-template-columns:1fr 150px;gap:8px">`
        + `<input id="ggRuleSearchInput" class="gg-input" placeholder="Search squad players to force sell…" value="${escHtml(store.solverSearchQ)}" oninput="ggSetRuleSearch(this.value)">`
        + `<select class="gg-select" onchange="window.vxSquadStore.solverSellByGw=this.value">`
        + `<option value="">Any GW</option>${gws.map(g => `<option value="${g}" ${String(store.solverSellByGw) === String(g) ? 'selected' : ''}>By GW${g}</option>`).join('')}`
        + `</select></div>`
        + (tags ? `<div class="gg-tags">${tags}</div>` : '')
        + `<div class="gg-search-results">${matches.map(p => `<button type="button" class="gg-search-row" onclick="ggAddForceSell(${p.id})"><span><strong>${escHtml(p.name)}</strong> · ${escHtml(p.team_short)} · ${p.position}</span><span class="gg-num">${fmtBank(p.sellPrice ?? p.price)}</span></button>`).join('')}</div>`;
    } else if (store.solverRulePill === 'buy') {
      const tags = rl.forceBuy.map(fb => `<span class="gg-tag">${escHtml(playerById(fb.playerId)?.name || `#${fb.playerId}`)}${fb.inGw ? ` (GW${fb.inGw})` : ''} <button type="button" onclick="ggRemoveForceBuy(${fb.playerId})">✕</button></span>`).join('');
      const sqSet = new Set(store.squad.map(p => p.id));
      const existingIds = new Set(rl.forceBuy.map(x => safeNum(x.playerId, 0)));
      const allPool = [...store.projectionsById.values()];
      const matches = allPool.filter(p => !sqSet.has(p.id) && !existingIds.has(p.id) && (!q || p.name.toLowerCase().includes(q) || String(p.team_short || '').toLowerCase().includes(q)))
        .sort((a, b) => playerGwXpts(b, 0) - playerGwXpts(a, 0))
        .slice(0, 8);
      ruleSub = `<div style="display:grid;grid-template-columns:1fr 150px;gap:8px">`
        + `<input id="ggRuleSearchInput" class="gg-input" placeholder="Search players to target / buy…" value="${escHtml(store.solverSearchQ)}" oninput="ggSetRuleSearch(this.value)">`
        + `<select class="gg-select" onchange="window.vxSquadStore.solverBuyInGw=this.value">`
        + `<option value="">Whenever optimal</option>${gws.map(g => `<option value="${g}" ${String(store.solverBuyInGw) === String(g) ? 'selected' : ''}>Force in GW${g}</option>`).join('')}`
        + `</select></div>`
        + (tags ? `<div class="gg-tags">${tags}</div>` : '')
        + `<div class="gg-search-results">${matches.map(p => `<button type="button" class="gg-search-row" onclick="ggAddForceBuy(${p.id})"><span><strong>${escHtml(p.name)}</strong> · ${escHtml(p.team_short)} · ${p.position || ''}</span><span class="gg-num">${fmtBank(p.price)}</span></button>`).join('')}</div>`;
    } else if (store.solverRulePill === 'club') {
      const clubs = [...new Set([...store.projectionsById.values()].map(p => String(p.team_short || '').toUpperCase()).filter(Boolean))].sort();
      ruleSub = `<div class="gg-card-sub">Click clubs to exclude from new buys</div>`
        + `<div class="gg-club-grid">${clubs.map(c => `<button type="button" class="gg-club-btn ${rl.avoidClubs.includes(c) ? 'is-avoid' : ''}" onclick="ggToggleAvoidClub('${escHtml(c)}')">${escHtml(c)}</button>`).join('')}</div>`;
    } else {
      ruleSub = `<div class="gg-card-sub">Check gameweeks where the solver must roll / keep free transfers</div>`
        + `<div class="gg-keep-grid">${gws.map(g => `<label class="gg-keep-item"><input type="checkbox" ${rl.keepFtsInGws.includes(g) ? 'checked' : ''} onchange="ggToggleKeepFt(${g},this.checked)"> GW${g}</label>`).join('')}</div>`;
    }

    const card3 = `<section class="gg-card">`
      + `<div class="gg-card-head"><h3 class="gg-card-title">3. Player &amp; Team Rules</h3><span class="gg-card-sub">${countActiveRules()} active</span></div>`
      + (ruleConflict ? `<div class="gg-conflict-msg">${escHtml(ruleConflict)}</div>` : '')
      + `<div class="gg-rules-pills">${pillsHtml}</div>`
      + `<div class="gg-rule-body">${ruleSub}</div>`
      + `</section>`;

    // CARD 4: Advanced Rules (collapsed by default)
    const card4 = `<section class="gg-card">`
      + `<button type="button" class="gg-card-head" style="background:none;border:none;padding:0;cursor:pointer;width:100%;text-align:left" onclick="ggToggleAdvanced()">`
      + `<span class="gg-card-title">4. Advanced Rules ${store.advancedOpen ? '▴' : '▾'}</span>`
      + `<span class="gg-card-sub">${store.advancedOpen ? 'Hide' : 'Optional filters'}</span></button>`
      + (store.advancedOpen
          ? `<div class="gg-adv-grid">`
            + `<div class="gg-field"><span class="gg-field-lbl">Max GK Price (£m)</span><input class="gg-input" type="number" step="0.1" min="4.0" max="7.5" placeholder="No cap" value="${adv.maxGkPrice ?? ''}" onchange="ggSetAdv('maxGkPrice',this.value?Number(this.value):null)"></div>`
            + `<div class="gg-field"><span class="gg-field-lbl">Max Players per Club</span><select class="gg-select" onchange="ggSetAdv('maxPerClub',Number(this.value))">${[1, 2, 3].map(n => `<option value="${n}" ${safeNum(adv.maxPerClub, 3) === n ? 'selected' : ''}>${n}</option>`).join('')}</select></div>`
            + `<div class="gg-field"><span class="gg-field-lbl">Max Bench Value Cap (£m)</span><input class="gg-input" type="number" step="0.5" min="15" max="30" placeholder="No cap" value="${adv.maxBenchValue ?? ''}" onchange="ggSetAdv('maxBenchValue',this.value?Number(this.value):null)"></div>`
            + `<div class="gg-field"><span class="gg-field-lbl">Target Position Filter</span><select class="gg-select" onchange="ggSetAdv('targetPositionFilter',this.value)">${['ANY', 'GKP', 'DEF', 'MID', 'FWD'].map(pos => `<option value="${pos}" ${adv.targetPositionFilter === pos ? 'selected' : ''}>${pos}</option>`).join('')}</select></div>`
            + `<div class="gg-field"><span class="gg-field-lbl">Max Ownership % (${adv.maxOwnershipPct}%)</span><input class="gg-slider" type="range" min="5" max="100" step="5" value="${adv.maxOwnershipPct}" oninput="ggSetAdv('maxOwnershipPct',Number(this.value))"></div>`
            + `<div class="gg-field" style="justify-content:flex-end"><button type="button" class="gg-btn is-sm is-link" onclick="ggResetSolverRules()">Reset Solver Rules to Default</button></div>`
            + `</div>`
          : '')
      + `</section>`;

    // Sticky Bottom Action Bar
    const chipSummary = ch.mode === 'none'
      ? 'No chips'
      : (CHIP_ORDER.filter(c => ch[CHIP_META[c].key].status !== 'off')
          .map(c => `${c} ${ch[CHIP_META[c].key].status === 'auto' ? 'Auto' : 'GW' + ch[CHIP_META[c].key].gw}`)
          .join(', ') || 'No chips');
    const summaryText = `GW${store.startGw}–${store.startGw + store.horizonGws - 1} · ${store.horizonGws} GWs · ${st.riskMode[0].toUpperCase() + st.riskMode.slice(1)} · ${st.hitAllowance === 'smart' ? 'Smart Hits' : st.hitAllowance} · ${chipSummary} · ${countActiveRules()} Rules`;

    const sticky = `<div class="gg-sticky-bar">`
      + `<div class="gg-sticky-summary">${escHtml(summaryText)}</div>`
      + `<div class="gg-sticky-actions">`
      + `<button type="button" class="gg-btn is-link" onclick="ggResetSolverRules()">Reset</button>`
      + `<button type="button" class="gg-btn is-primary" onclick="ggRunSolver()" ${store.solveRunning || chipConflict || ruleConflict ? 'disabled' : ''}>${store.solveRunning ? 'Solving…' : 'Analyze & Solve'}</button>`
      + `</div></div>`;

    return card1 + card2 + card3 + card4 + sticky;
  }

  function renderModals() {
    if (store.solveRunning) {
      return `<div class="gg-modal-backdrop" role="dialog" aria-modal="true" aria-label="Solving transfer plans">`
        + `<div class="gg-modal is-compact">`
        + `<h3 class="gg-card-title" style="font-size:18px">Optimizing Transfer Plans</h3>`
        + `<div class="gg-card-sub">${escHtml(store.solveStatus || 'Testing paths…')}</div>`
        + `<div class="gg-progress-track"><div class="gg-progress-fill" style="width:${store.solveProgress}%"></div></div>`
        + `<div><button type="button" class="gg-btn is-danger" onclick="ggCancelSolver()">Cancel</button></div>`
        + `</div></div>`;
    }

    if (!store.modalOpen || !store.solveResults) return '';
    const res = store.solveResults;
    const plans = res.plans || [];
    const tab = store.modalTab || 'compare';

    const tabsHtml = `<div class="gg-seg">`
      + `<button type="button" class="${tab === 'compare' ? 'active' : ''}" onclick="ggSetModalTab('compare')">Compare All ${plans.length}</button>`
      + plans.map(p => `<button type="button" class="${tab === p.planId ? 'active' : ''}" onclick="ggSetModalTab('${escHtml(p.planId)}')">${escHtml(p.label)}${p.rank === 1 ? ' (Best)' : ''}</button>`).join('')
      + `</div>`;

    let bodyHtml = '';
    if (tab === 'compare') {
      bodyHtml = `<div class="gg-plans-grid">${plans.map(p => {
        const chipTxt = (p.chipsUsed || []).length ? p.chipsUsed.map(c => `${c.chip} ${c.gw}`).join(', ') : 'None';
        const gwRows = (p.gameweeks || []).map(g => {
          const mv = (g.transfers || []).length
            ? g.transfers.map(m => `<span class="gg-out">${escHtml(m.outName)}</span> → <span class="gg-in">${escHtml(m.inName)}</span>`).join('<br>')
            : `<span class="gg-roll-lbl">ROLL FT</span>`;
          return `<div class="gg-gw-row" style="grid-template-columns:56px 1fr auto;padding:8px 10px;cursor:default">`
            + `<div><strong class="gg-num">GW${g.gw}</strong>${g.chip ? ` <span class="gg-gw-chip is-${g.chip}">${g.chip}</span>` : ''}</div>`
            + `<div style="font-size:12px">${mv}</div>`
            + `<div style="text-align:right;font-size:12px" class="gg-num"><strong>${safeNum(g.gwNetXpts, 0).toFixed(1)}</strong><div class="gg-card-sub">${g.ftAfterGw}/5 · ${fmtBank(g.bankAfterGw)}</div></div>`
            + `</div>`;
        }).join('');
        const flashCls = store.saveFlash && store.saveFlash.includes(p.planId) ? 'is-success' : '';
        return `<div class="gg-plan-card ${p.rank === 1 ? 'is-best' : ''}">`
          + `<div><div style="display:flex;justify-content:space-between;align-items:baseline"><strong style="font-size:16px">${escHtml(p.label)} · <span class="gg-num">${safeNum(p.netXpts, 0).toFixed(1)}</span> pts</strong>`
          + `<span class="gg-delta ${p.deltaVsBaseline >= 0 ? 'is-pos' : 'is-neg'}">${p.deltaVsBaseline >= 0 ? '+' : ''}${safeNum(p.deltaVsBaseline, 0).toFixed(1)}</span></div></div>`
          + `<div class="gg-plan-stats">`
          + `<div>Transfers<b>${p.totalTransfers}</b></div>`
          + `<div>Hits<b>${p.totalHits}${p.hitCost ? ` (-${p.hitCost})` : ''}</b></div>`
          + `<div>Chips<b>${escHtml(chipTxt)}</b></div>`
          + `<div>End ITB<b>${fmtBank(p.endingBank)}</b></div>`
          + `</div>`
          + `<div class="gg-plan-scroll">${gwRows}</div>`
          + `<div class="gg-plan-foot">`
          + `<button type="button" class="gg-btn is-sm" onclick="ggPreviewPlan('${escHtml(p.planId)}')">Preview on Pitch</button>`
          + `<div class="gg-plan-foot-row">`
          + `<button type="button" class="gg-btn is-sm is-primary ${flashCls}" onclick="ggSavePlanToCurrent('${escHtml(p.planId)}')">Save to Current</button>`
          + `<button type="button" class="gg-btn is-sm" onclick="ggSavePlanAsNew('${escHtml(p.planId)}')">Save as New Draft</button>`
          + `</div></div></div>`;
      }).join('')}</div>`;
    } else {
      const p = plans.find(x => x.planId === tab) || plans[0];
      const rows = (p?.gameweeks || []).map(g => {
        const mv = (g.transfers || []).length
          ? g.transfers.map(m => `<div class="gg-move-line"><span class="gg-out">${escHtml(m.outName)}</span> (${escHtml(m.outClub)} · ${fmtBank(m.outPrice)}) → <span class="gg-in">${escHtml(m.inName)}</span> (${escHtml(m.inClub)} · ${fmtBank(m.inPrice)})</div>`).join('')
          : `<span class="gg-roll-lbl">ROLL FT (keep flexibility)</span>`;
        return `<div class="gg-gw-row" style="cursor:default">`
          + `<div class="gg-gw-row-head"><span class="gg-gw-row-num">GW${g.gw}</span>${g.chip ? `<span class="gg-gw-chip is-${g.chip}">${g.chip}</span>` : ''}</div>`
          + `<div class="gg-moves-list">${mv}<div class="gg-card-sub">C: ${escHtml(g.captainName || '—')} · VC: ${escHtml(g.viceCaptainName || '—')} · FT ${g.ftAfterGw}/5 · ITB ${fmtBank(g.bankAfterGw)}</div></div>`
          + `<div class="gg-gw-row-meta"><span class="gg-gw-row-pts">${safeNum(g.gwNetXpts, 0).toFixed(1)} net</span><span class="gg-gw-row-sub">Gross ${safeNum(g.gwGrossXpts, 0).toFixed(1)}${g.hitCost ? ` · -${g.hitCost}` : ''}</span></div>`
          + `</div>`;
      }).join('');
      bodyHtml = `<div class="gg-timeline">${rows}</div>`
        + `<div style="display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap;border-top:1px solid var(--gg-border);padding-top:12px">`
        + `<button type="button" class="gg-btn" onclick="ggExportPlanImage('${escHtml(p.planId)}')">Export Image</button>`
        + `<button type="button" class="gg-btn is-link" onclick="ggCloseModal()">Close</button>`
        + `<button type="button" class="gg-btn is-primary" onclick="ggSavePlanToCurrent('${escHtml(p.planId)}')">Save to Current Plan</button>`
        + `<button type="button" class="gg-btn" onclick="ggSavePlanAsNew('${escHtml(p.planId)}')">Save as New Draft</button>`
        + `</div>`;
    }

    return `<div class="gg-modal-backdrop" role="dialog" aria-modal="true" aria-label="Transfer Plans" onclick="if(event.target===this)ggCloseModal()">`
      + `<div class="gg-modal">`
      + `<div class="gg-card-head"><div><h3 class="gg-card-title" style="font-size:18px">Transfer Plans · GW${res.horizon.startGw}–${res.horizon.endGw}</h3><div class="gg-card-sub">Baseline (Current Team): ${safeNum(res.baselineNetXpts, 0).toFixed(1)} net pts · Solved in ${res.elapsedMs || 0}ms</div></div>`
      + `<button type="button" class="gg-btn is-sm is-link" onclick="ggCloseModal()" aria-label="Close modal">✕</button></div>`
      + tabsHtml
      + bodyHtml
      + `</div></div>`;
  }

  // =====================================================================
  // 8. MAIN RENDER ENTRY (overrides renderPlanner when Task GG is enabled)
  // =====================================================================
  function renderGG() {
    const root = document.getElementById('planner');
    if (!root) return;
    let host = root.querySelector('.tpHost');
    if (!host) {
      host = document.createElement('div');
      host.className = 'tpHost';
      root.appendChild(host);
    }

    // Hydrate from window.state IMMEDIATELY if 15 players are already loaded
    if (store.squad.length !== 15 && Array.isArray(window.state?.squad) && window.state.squad.length === 15) {
      syncStoreFromAppState();
      ensureProjections(false).then(ok => {
        if (ok) {
          syncStoreFromAppState();
          renderGG();
        }
      });
    }

    if (store.squad.length !== 15) {
      if (!store._booting) bootSquad();
      host.innerHTML = `<div class="gg-shell"><div class="gg-empty">`
        + `<h3 class="gg-card-title">${store._booting ? 'Loading your 15-player squad…' : 'Ready to load your squad'}</h3>`
        + `<div class="gg-card-sub">${escHtml(store._lastError || 'Syncing squad, bank, free transfers, and projections in one step.')}</div>`
        + `<button type="button" class="gg-btn is-primary" onclick="ggRetryBoot()">Retry</button>`
        + `</div></div>`;
      return;
    }

    const summaries = getMemoizedSummaries();
    const activeSummary = getActiveSummary();
    if (store.selectedGwIdx >= store.horizonGws) store.selectedGwIdx = Math.max(0, store.horizonGws - 1);
    const displayWeek = getActiveDisplayWeek();
    const pitchWeekObj = buildPitchWeekObject(displayWeek);

    const leftBody = (store.pitchView === 'list' && typeof window.tpListView === 'function')
      ? window.tpListView(pitchWeekObj)
      : (typeof window.tpPitch === 'function' ? window.tpPitch(pitchWeekObj) : '<div class="gg-empty">Pitch view unavailable.</div>');

    // ONLY 2 tabs on the right: [ Planner ] [ Solver ] (lazy: only active tab renders!)
    const rightBody = store.activeTab === 'solver'
      ? renderSolverTab()
      : renderPlannerTab(summaries, activeSummary);

    const activeId = document.activeElement?.id || '';
    const caretPos = document.activeElement?.selectionStart;

    host.innerHTML = `<div class="gg-shell">`
      + renderTopBar(displayWeek, activeSummary)
      + `<div class="gg-grid">`
      + `<div class="gg-left-col">`
      + `<div class="gg-pitch-toolbar">`
      + `<span class="gg-pitch-title">GW${displayWeek.gw} Squad${displayWeek.chip ? ` · ${displayWeek.chip}` : ''}</span>`
      + `<div class="gg-seg">`
      + `<button type="button" class="${store.pitchView === 'pitch' ? 'active' : ''}" onclick="ggSetPitchView('pitch')">Pitch</button>`
      + `<button type="button" class="${store.pitchView === 'list' ? 'active' : ''}" onclick="ggSetPitchView('list')">List</button>`
      + `</div></div>`
      + `<div class="tp-pitch-stage">${leftBody}</div>`
      + `</div>`
      + `<div class="gg-right-col">`
      + `<div class="gg-tabs-bar">`
      + `<div class="gg-main-tabs" role="tablist" aria-label="Optimize panels">`
      + `<button type="button" role="tab" aria-selected="${store.activeTab === 'planner'}" class="gg-tab-btn ${store.activeTab === 'planner' ? 'active' : ''}" onclick="ggSetMainTab('planner')">Planner</button>`
      + `<button type="button" role="tab" aria-selected="${store.activeTab === 'solver'}" class="gg-tab-btn ${store.activeTab === 'solver' ? 'active' : ''}" onclick="ggSetMainTab('solver')">Solver</button>`
      + `</div>`
      + `<button type="button" class="gg-refresh-btn" onclick="ggRefreshData()" title="Refresh squad & projections" aria-label="Refresh data">↻</button>`
      + `</div>`
      + rightBody
      + `</div></div>`
      + (store.solveError ? `<div class="gg-conflict-msg" role="alert">${escHtml(store.solveError)}</div>` : '')
      + renderModals()
      + `</div>`;

    if (activeId === 'ggRuleSearchInput') {
      const inp = document.getElementById('ggRuleSearchInput');
      if (inp) {
        inp.focus();
        try { if (typeof caretPos === 'number') inp.setSelectionRange(caretPos, caretPos); } catch (_) {}
      }
    }
  }

  async function bootSquad() {
    if (store._booting) return;
    store._booting = true;
    store._lastError = '';
    try {
      const mid = activeManagerId();
      if (mid && typeof window.syncManager === 'function' && (window.state?.squad || []).length !== 15) {
        await window.syncManager(true, String(mid)).catch(() => null);
      }
      if ((window.state?.squad || []).length !== 15) {
        if (!window.state?.catalog && typeof window.api === 'function') {
          window.state.catalog = await window.api('/api/catalog').catch(() => null);
        }
        if (window.state?.catalog?.default_draft?.length && !(window.state.draft?.length)) {
          window.state.draft = [...window.state.catalog.default_draft];
        }
        if ((window.state?.draft?.length || window.state?.draftIds?.length) && typeof window.loadDraft === 'function') {
          await window.loadDraft().catch(() => null);
        }
      }
      await ensureProjections(false);
      syncStoreFromAppState();
      if (store.squad.length !== 15) {
        store._lastError = 'No 15-player squad found yet. Enter a Team ID on Home or tap Retry.';
      }
    } catch (e) {
      store._lastError = e?.message || 'Could not load squad.';
    } finally {
      store._booting = false;
      renderGG();
    }
  }

  // =====================================================================
  // 9. PUBLIC INTERACTIVE HANDLERS
  // =====================================================================
  window.ggRetryBoot = () => { store._lastError = ''; bootSquad(); };
  window.ggRefreshData = async () => {
    await ensureProjections(true);
    syncStoreFromAppState();
    showToast('Projections refreshed');
    renderGG();
  };
  window.ggSetHorizon = (val) => {
    const h = Math.max(1, Math.min(10, parseInt(val, 10) || 5));
    store.horizonGws = h;
    try { localStorage.setItem(HORIZON_KEY, String(h)); } catch (_) {}
    if (store.selectedGwIdx >= h) store.selectedGwIdx = h - 1;
    store._memoKey = '';
    renderGG();
    // Ensure projections cover the expanded horizon lazily (no lag on slider!)
    if (h > 5 && store.projectionsById.size > 0) {
      const sample = store.projectionsById.values().next().value;
      if ((sample?.weeks?.length || 0) < h) {
        ensureProjections(false).then(ok => { if (ok) { syncStoreFromAppState(); renderGG(); } });
      }
    }
  };
  window.ggSelectGw = (idx) => {
    store.selectedGwIdx = Math.max(0, Math.min(store.horizonGws - 1, safeNum(idx, 0)));
    renderGG();
  };
  window.ggSetPitchView = (v) => { store.pitchView = v === 'list' ? 'list' : 'pitch'; renderGG(); };
  window.ggSetMainTab = (t) => { store.activeTab = t === 'solver' ? 'solver' : 'planner'; store.draftMenuOpenId = null; renderGG(); };
  window.ggSelectDraft = (id) => { store.activeDraftId = id; store.previewPlan = null; store.draftMenuOpenId = null; renderGG(); };
  window.ggToggleDraftMenu = (id) => { store.draftMenuOpenId = store.draftMenuOpenId === id ? null : id; renderGG(); };
  window.ggStartRename = (id) => { store.renamingDraftId = id; store.draftMenuOpenId = null; renderGG(); };
  window.ggCancelRename = () => { store.renamingDraftId = null; renderGG(); };
  window.ggCommitRename = (id, val) => {
    const d = store.savedDrafts.find(x => x.id === id);
    if (d && String(val || '').trim()) {
      d.name = String(val).trim().slice(0, 48);
      persistDrafts();
    }
    store.renamingDraftId = null;
    renderGG();
  };
  window.ggNewBlankDraft = () => {
    const id = 'draft_' + Date.now();
    store.savedDrafts.push({ id, name: `Draft ${store.savedDrafts.length + 1}`, transfersByGw: {}, chips: {}, lineupByGw: {} });
    store.activeDraftId = id;
    store.previewPlan = null;
    persistDrafts();
    showToast('New blank draft created');
    renderGG();
  };
  window.ggSaveAllDrafts = () => {
    persistDrafts();
    store.unsavedDraftIds = {};
    showToast('Plan saved');
    renderGG();
  };
  window.ggDuplicateDraft = (id, upToCurrent) => {
    const src = store.savedDrafts.find(x => x.id === id);
    if (!src) return;
    const cutoffGw = store.startGw + store.selectedGwIdx;
    const tr = {};
    for (const [gw, list] of Object.entries(src.transfersByGw || {})) {
      if (!upToCurrent || Number(gw) <= cutoffGw) tr[gw] = JSON.parse(JSON.stringify(list));
    }
    const ch = {};
    for (const [gw, code] of Object.entries(src.chips || {})) {
      if (!upToCurrent || Number(gw) <= cutoffGw) ch[gw] = code;
    }
    const nid = 'draft_' + Date.now();
    store.savedDrafts.push({
      id: nid,
      name: upToCurrent ? `${src.name} (to GW${cutoffGw})` : `${src.name} Copy`,
      transfersByGw: tr,
      chips: ch,
      lineupByGw: {},
    });
    store.activeDraftId = nid;
    store.draftMenuOpenId = null;
    persistDrafts();
    showToast('Draft duplicated');
    renderGG();
  };
  window.ggResetDraft = (id) => {
    const d = store.savedDrafts.find(x => x.id === id);
    if (!d) return;
    d.transfersByGw = {};
    d.chips = {};
    d.lineupByGw = {};
    store.draftMenuOpenId = null;
    delete store.unsavedDraftIds[id];
    persistDrafts();
    showToast('Draft reset');
    renderGG();
  };
  window.ggDeleteDraft = (id) => {
    store.savedDrafts = store.savedDrafts.filter(x => x.id !== id);
    if (store.activeDraftId === id) store.activeDraftId = store.savedDrafts[0]?.id || 'current_team';
    store.draftMenuOpenId = null;
    persistDrafts();
    showToast('Draft deleted');
    renderGG();
  };
  window.ggUndoMove = (gw, idx) => {
    const d = ensureEditableDraft();
    const list = d.transfersByGw?.[gw];
    if (!Array.isArray(list)) return;
    list.splice(idx, 1);
    if (!list.length) delete d.transfersByGw[gw];
    store.unsavedDraftIds[d.id] = true;
    persistDrafts();
    showToast('Transfer removed');
    renderGG();
  };
  window.ggJumpToSolverChips = () => {
    store.activeTab = 'solver';
    renderGG();
    setTimeout(() => document.getElementById('ggSolverChipsCard')?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 40);
  };
  window.ggOptimizeXiAndCaptain = () => {
    const d = ensureEditableDraft();
    const sum = getActiveSummary();
    const wk = sum.weeks[store.selectedGwIdx];
    if (!wk) return;
    const sqPlayers = wk.squadIds.map(id => playerById(id)).filter(Boolean);
    const opt = pickOptimalXi(sqPlayers, store.selectedGwIdx, wk.chip);
    d.lineupByGw = d.lineupByGw || {};
    d.lineupByGw[wk.gw] = { xiIds: opt.xiIds, benchIds: opt.benchIds, captainId: opt.captainId, viceId: opt.viceId };
    store.unsavedDraftIds[d.id] = true;
    persistDrafts();
    showToast(`GW${wk.gw} XI & Captain optimized (${opt.grossXpts.toFixed(1)} xPts)`);
    renderGG();
  };
  window.ggAskSolverForUpgrades = () => {
    store.activeTab = 'solver';
    renderGG();
  };
  window.ggUndoResetDraft = () => {
    if (store.activeDraftId === 'current_team') {
      store.previewPlan = null;
      showToast('Already at Current Team baseline');
      renderGG();
      return;
    }
    store.savedDrafts = readJson(DRAFTS_KEY, []);
    store.unsavedDraftIds = {};
    store.previewPlan = null;
    store._memoKey = '';
    showToast('Reverted to last saved state');
    renderGG();
  };

  // Solver Config Handlers
  window.ggSetStrategy = (k, v) => { store.solverConfig.strategy[k] = v; persistSolverConfig(); renderGG(); };
  window.ggSetChipsMode = (mode) => {
    store.solverConfig.chips.mode = mode;
    if (mode === 'none') {
      CHIP_ORDER.forEach(c => { store.solverConfig.chips[CHIP_META[c].key] = { status: 'off', gw: null }; });
    }
    persistSolverConfig();
    renderGG();
  };
  window.ggSetChip = (code, status) => {
    if (store.chipsUsedThisHalf.includes(code)) return;
    if (status !== 'off' && store.solverConfig.chips.mode === 'none') {
      store.solverConfig.chips.mode = status === 'auto' ? 'auto' : 'manual';
    }
    const key = CHIP_META[code].key;
    store.solverConfig.chips[key] = {
      status,
      gw: status === 'manual' ? (store.solverConfig.chips[key].gw || store.startGw) : null,
    };
    persistSolverConfig();
    renderGG();
  };
  window.ggSetChipGw = (code, gw) => {
    const key = CHIP_META[code].key;
    store.solverConfig.chips[key].gw = gw;
    persistSolverConfig();
    renderGG();
  };
  window.ggSetRulePill = (p) => { store.solverRulePill = p; store.solverSearchQ = ''; renderGG(); };
  window.ggSetRuleSearch = (v) => { store.solverSearchQ = v; renderGG(); };
  window.ggAddHold = (id) => {
    const arr = store.solverConfig.rules.holdPlayerIds;
    if (!arr.includes(id)) arr.push(id);
    persistSolverConfig();
    renderGG();
  };
  window.ggRemoveHold = (id) => {
    store.solverConfig.rules.holdPlayerIds = store.solverConfig.rules.holdPlayerIds.filter(x => x !== id);
    persistSolverConfig();
    renderGG();
  };
  window.ggAddForceSell = (id) => {
    const byGw = store.solverSellByGw ? Number(store.solverSellByGw) : null;
    store.solverConfig.rules.forceSell.push({ playerId: id, byGw });
    persistSolverConfig();
    renderGG();
  };
  window.ggRemoveForceSell = (id) => {
    store.solverConfig.rules.forceSell = store.solverConfig.rules.forceSell.filter(x => safeNum(x.playerId, 0) !== id);
    persistSolverConfig();
    renderGG();
  };
  window.ggAddForceBuy = (id) => {
    const inGw = store.solverBuyInGw ? Number(store.solverBuyInGw) : null;
    store.solverConfig.rules.forceBuy.push({ playerId: id, inGw });
    persistSolverConfig();
    renderGG();
  };
  window.ggRemoveForceBuy = (id) => {
    store.solverConfig.rules.forceBuy = store.solverConfig.rules.forceBuy.filter(x => safeNum(x.playerId, 0) !== id);
    persistSolverConfig();
    renderGG();
  };
  window.ggToggleAvoidClub = (club) => {
    const arr = store.solverConfig.rules.avoidClubs;
    const i = arr.indexOf(club);
    if (i >= 0) arr.splice(i, 1); else arr.push(club);
    persistSolverConfig();
    renderGG();
  };
  window.ggToggleKeepFt = (gw, checked) => {
    const s = new Set(store.solverConfig.rules.keepFtsInGws);
    if (checked) s.add(gw); else s.delete(gw);
    store.solverConfig.rules.keepFtsInGws = [...s].sort((a, b) => a - b);
    persistSolverConfig();
    renderGG();
  };
  window.ggToggleAdvanced = () => { store.advancedOpen = !store.advancedOpen; renderGG(); };
  window.ggSetAdv = (k, v) => { store.solverConfig.advanced[k] = v; persistSolverConfig(); renderGG(); };
  window.ggResetSolverRules = () => { store.solverConfig = defaultSolverConfig(); persistSolverConfig(); showToast('Solver rules reset'); renderGG(); };

  // Async non-blocking POST /api/solver/run with AbortController
  window.ggRunSolver = async () => {
    const chipConf = getChipConflict();
    const ruleConf = getRuleConflict();
    if (chipConf || ruleConf) {
      store.solveError = chipConf || ruleConf;
      renderGG();
      return;
    }
    store.solveError = '';
    store.solveRunning = true;
    store.solveProgress = 18;
    store.solveStatus = `Testing transfer paths across ${store.horizonGws} gameweeks…`;
    const ctrl = new AbortController();
    store.solveAbort = ctrl;
    renderGG();

    const t1 = setTimeout(() => {
      if (store.solveRunning) { store.solveProgress = 52; store.solveStatus = 'Optimizing captaincy, bench & chips…'; renderGG(); }
    }, 380);
    const t2 = setTimeout(() => {
      if (store.solveRunning) { store.solveProgress = 82; store.solveStatus = 'Ranking top 3 distinct legal plans…'; renderGG(); }
    }, 850);

    try {
      const body = {
        teamId: store.teamId,
        baseDraftId: store.activeDraftId,
        startGw: store.startGw,
        horizonGws: store.horizonGws,
        squad: store.squad.map(p => ({
          playerId: p.id,
          position: p.position,
          club: p.team_short,
          buyPrice: safeNum(p.buyPrice ?? p.price, 4.5),
          sellPrice: safeNum(p.sellPrice ?? p.price, 4.5),
          locked: store.solverConfig.rules.holdPlayerIds.includes(p.id),
        })),
        bank: store.bank,
        freeTransfers: store.freeTransfers,
        chipsAlreadyUsedThisHalf: store.chipsUsedThisHalf,
        strategy: store.solverConfig.strategy,
        chips: store.solverConfig.chips,
        rules: store.solverConfig.rules,
        advanced: store.solverConfig.advanced,
      };
      const resp = await fetch('/api/solver/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: ctrl.signal,
        credentials: 'same-origin',
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        throw new Error(data?.error || `Solver failed (HTTP ${resp.status}).`);
      }
      store.solveProgress = 100;
      store.solveResults = data;
      store.modalOpen = true;
      store.modalTab = 'compare';
    } catch (e) {
      if (e?.name === 'AbortError') {
        showToast('Solve cancelled');
      } else {
        store.solveError = e?.message || 'Solver could not complete.';
      }
    } finally {
      clearTimeout(t1);
      clearTimeout(t2);
      store.solveRunning = false;
      store.solveAbort = null;
      renderGG();
    }
  };

  window.ggCancelSolver = () => {
    try { store.solveAbort?.abort(); } catch (_) {}
    store.solveRunning = false;
    store.solveAbort = null;
    renderGG();
  };
  window.ggSetModalTab = (t) => { store.modalTab = t; renderGG(); };
  window.ggCloseModal = () => { store.modalOpen = false; renderGG(); };

  // SAVE / PREVIEW CONTRACT:
  // 1. Preview on Pitch sets previewPlan ONLY (never mutates savedDrafts)
  window.ggPreviewPlan = (planId) => {
    const p = (store.solveResults?.plans || []).find(x => x.planId === planId);
    if (!p) return;
    store.previewPlan = p;
    store.selectedGwIdx = 0;
    store.modalOpen = false;
    showToast(`Previewing ${p.label} (not saved)`);
    renderGG();
  };
  window.ggClearPreview = () => { store.previewPlan = null; renderGG(); };

  // 2. Save to Current merges plan.gameweeks into activeDraftId & persists
  window.ggSavePlanToCurrent = (planId) => {
    const p = (store.solveResults?.plans || []).find(x => x.planId === planId)
      || (store.previewPlan?.planId === planId ? store.previewPlan : null);
    if (!p) return;
    const d = ensureEditableDraft();
    const patch = planToDraftPatch(p);
    d.transfersByGw = Object.assign({}, d.transfersByGw || {}, patch.transfersByGw);
    d.chips = Object.assign({}, d.chips || {}, patch.chips);
    d.lineupByGw = Object.assign({}, d.lineupByGw || {}, patch.lineupByGw);
    delete store.unsavedDraftIds[d.id];
    store.previewPlan = null;
    store.saveFlash = planId;
    persistDrafts();
    showToast(`✓ Saved to ${d.name}`);
    setTimeout(() => { store.saveFlash = ''; }, 1600);
    store.modalOpen = false;
    store.activeTab = 'planner';
    renderGG();
  };

  // 3. Save as New Draft appends a new entry to savedDrafts, activates it, switches to Planner
  window.ggSavePlanAsNew = (planId) => {
    const p = (store.solveResults?.plans || []).find(x => x.planId === planId)
      || (store.previewPlan?.planId === planId ? store.previewPlan : null);
    if (!p) return;
    const patch = planToDraftPatch(p);
    const id = 'draft_' + Date.now();
    const name = `Solver ${p.label} (GW${store.startGw}–${store.startGw + store.horizonGws - 1})`;
    store.savedDrafts.push({
      id,
      name,
      transfersByGw: patch.transfersByGw,
      chips: patch.chips,
      lineupByGw: patch.lineupByGw,
    });
    store.activeDraftId = id;
    store.previewPlan = null;
    persistDrafts();
    showToast(`✓ Saved as ${name}`);
    store.modalOpen = false;
    store.activeTab = 'planner';
    renderGG();
  };

  window.ggExportPlanImage = (planId) => {
    const p = (store.solveResults?.plans || []).find(x => x.planId === planId);
    if (!p) return;
    // Simple PNG export using canvas (zero external dependency fallback)
    const c = document.createElement('canvas');
    c.width = 920;
    c.height = 140 + (p.gameweeks?.length || 5) * 44;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#091723';
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.fillStyle = '#5ddce7';
    ctx.font = 'bold 24px system-ui, sans-serif';
    ctx.fillText(`FPL VORTEX — ${p.label} (${safeNum(p.netXpts, 0).toFixed(1)} net pts)`, 32, 48);
    ctx.fillStyle = '#a7bacb';
    ctx.font = '14px system-ui, sans-serif';
    ctx.fillText(`Transfers: ${p.totalTransfers} · Hits: ${p.totalHits} · End ITB: ${fmtBank(p.endingBank)}`, 32, 74);
    (p.gameweeks || []).forEach((g, i) => {
      const y = 116 + i * 44;
      ctx.fillStyle = '#102333';
      ctx.fillRect(32, y - 24, c.width - 64, 34);
      ctx.fillStyle = '#f8fafc';
      ctx.font = 'bold 14px system-ui, sans-serif';
      ctx.fillText(`GW${g.gw}${g.chip ? ' [' + g.chip + ']' : ''}`, 46, y - 2);
      ctx.font = '13px system-ui, sans-serif';
      const mv = (g.transfers || []).length ? g.transfers.map(m => `${m.outName} → ${m.inName}`).join(', ') : 'ROLL FT';
      ctx.fillText(mv, 150, y - 2);
      ctx.fillStyle = '#5ddce7';
      ctx.fillText(`${safeNum(g.gwNetXpts, 0).toFixed(1)} pts`, c.width - 120, y - 2);
    });
    const a = document.createElement('a');
    a.href = c.toDataURL('image/png');
    a.download = `fpl-vortex-${p.planId}.png`;
    a.click();
    showToast('Plan image downloaded');
  };

  // Override window.renderPlanner so Optimize (#planner) always uses Task GG when enabled
  window.renderPlanner = renderGG;

  // Close menus on outside click
  document.addEventListener('click', () => {
    if (store.draftMenuOpenId) {
      store.draftMenuOpenId = null;
      renderGG();
    }
  });
})();
