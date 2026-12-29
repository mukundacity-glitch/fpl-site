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
  const FT_OVERRIDE_KEY = 'vortex_gg_ft_override_v1';
  const XMINS_OVR_KEY = 'vortex_gg_xmins_overrides_v1';

  const MONTH_MAP = {
    jan: 0, january: 0, feb: 1, february: 1, mar: 2, march: 2,
    apr: 3, april: 3, may: 4, jun: 5, june: 5, jul: 6, july: 6,
    aug: 7, august: 7, sep: 8, sept: 8, september: 8, oct: 9, october: 9,
    nov: 10, november: 10, dec: 11, december: 11,
  };
  const UNKNOWN_INJURY_CURVE = [0.0, 0.20, 0.45, 0.65, 0.80, 0.90, 0.95, 1.0, 1.0, 1.0];
  const UNKNOWN_SUSPENSION_CURVE = [0.0, 0.35, 0.70, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0];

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
    ftEstimated: false,
    ftEstimateReason: '',
    ftPendingCount: 0,
    ftManualActive: false,
    startGw: 1,
    deadline: '',
    teamId: 0,
    lineup: { starters: [], bench: [], captainId: 0, viceId: 0 },
    chipsUsedThisHalf: [],
    projectionsById: new Map(),// id -> player with weeks[] (length up to 10)
    projCacheKey: '',
    projLoading: false,
    gwDeadlines: {},
    xminsOverrides: readJson(XMINS_OVR_KEY, {}),
    availOpen: false,
    availShowAll: false,
    availFilterQ: '',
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
    modalTab: 'compare',       // 'compare' | 'plan_1' .. 'plan_5'
    sideRecTab: 'plan_1',      // persistent side recommendation preview tab
    pendingApply: null,        // { kind: 'move'|'gw'|'plan', gw?, move?, planId?, label }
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
      if (disk.gwDeadlines && typeof disk.gwDeadlines === 'object') {
        store.gwDeadlines = disk.gwDeadlines;
      }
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
      coverage: w?.coverage || 'complete',
      live_availability_overlay: w?.live_availability_overlay || null,
      fixtures: (w?.fixtures || []).map(f => ({
        opp_short: f?.opp_short || '',
        home: !!f?.home,
        fdr: Number(safeNum(f?.fdr, 3).toFixed(1)),
      })),
    }));
    const rawChance = p.chance ?? p.chance_of_playing_next_round;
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
      chance: rawChance != null ? safeNum(rawChance, 100) : null,
      news: p.news || '',
      xmins: Math.round(safeNum(p.xmins, 0)),
      next_xpts: Number(safeNum(p.next_xpts, 0).toFixed(2)),
      ep_next: Number(safeNum(p.ep_next, 0).toFixed(2)),
      weeks,
    };
  }

  async function ensureProjections(forceRefresh = false) {
    const { gw, dl, key } = computeDeadlineKey();
    // Always fetch up to 10 GWs once (cached by gw + deadline) so sliding 1..10 is instant
    const wantH = Math.max(store.horizonGws, 10);
    const cacheKey = `${key}_h${wantH}`;
    if (!forceRefresh && readCachedProjections(cacheKey)) return true;

    // Fast path: reuse already-loaded window.state.playerDb if available
    if (!forceRefresh && Array.isArray(window.state?.playerDb?.players) && window.state.playerDb.players.length > 200) {
      const sampleLen = window.state.playerDb.players[0]?.weeks?.length || 0;
      if (sampleLen >= wantH) {
        store.projCacheKey = cacheKey;
        if (window.state.playerDb.gw_deadlines) store.gwDeadlines = window.state.playerDb.gw_deadlines;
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
        if (data.gw_deadlines && typeof data.gw_deadlines === 'object') {
          store.gwDeadlines = data.gw_deadlines;
        }
        store.projCacheKey = `gw${realGw}_${dl}_h${wantH}`;
        hydrateProjectionsFromArray(list);
        // Save compact copy to localStorage
        const compact = list.map(compactPlayerForCache);
        writeJson(PROJ_CACHE_KEY, { key: store.projCacheKey, savedAt: Date.now(), gwDeadlines: store.gwDeadlines, players: compact });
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
    const ftCtxKey = `${store.teamId || 'draft'}:${startGw}`;
    const manualOvr = readJson(FT_OVERRIDE_KEY, null);
    let legacyOverrideCtx = null;
    try { legacyOverrideCtx = localStorage.getItem('vortex_ft_override_context'); } catch (_) {}
    let walletFt = null;
    try {
      const w = typeof window.plannerWallet === 'function' ? window.plannerWallet() : null;
      if (w?.bank != null && Number.isFinite(Number(w.bank))) {
        store.bank = Number((Number(w.bank) / 10).toFixed(1));
      }
      if (w?.ft != null && Number.isFinite(Number(w.ft))) {
        walletFt = Math.max(0, Math.min(5, Math.round(Number(w.ft))));
      }
    } catch (_) {}

    const pendingCnt = Math.max(0, Math.round(safeNum(st.pendingTransfersCount, 0)));
    store.ftPendingCount = pendingCnt;
    store.ftManualActive = false;
    store.ftEstimated = false;
    store.ftEstimateReason = '';

    if (manualOvr && manualOvr.key === ftCtxKey && Number.isFinite(Number(manualOvr.ft))) {
      store.freeTransfers = Math.max(0, Math.min(5, Math.round(Number(manualOvr.ft))));
      store.ftManualActive = true;
    } else if (legacyOverrideCtx === ftCtxKey && walletFt != null) {
      store.freeTransfers = walletFt;
      store.ftManualActive = true;
    } else if (st.freeTransfersRemaining != null && Number.isFinite(Number(st.freeTransfersRemaining))) {
      store.freeTransfers = Math.max(0, Math.min(5, Math.round(Number(st.freeTransfersRemaining))));
      store.ftEstimated = Boolean(st.freeTransfersEstimated);
      store.ftEstimateReason = String(st.freeTransfersEstimated ? 'incomplete_history' : '');
    } else if (st.home_next_ft != null && Number.isFinite(Number(st.home_next_ft))) {
      store.freeTransfers = Math.max(0, Math.min(5, Math.round(Number(st.home_next_ft)) - pendingCnt));
      store.ftEstimated = Boolean(st.freeTransfersEstimated);
      store.ftEstimateReason = String(st.freeTransfersEstimated ? 'incomplete_history' : '');
    } else if (walletFt != null) {
      store.freeTransfers = walletFt;
      store.ftEstimated = true;
      store.ftEstimateReason = 'wallet_fallback';
    } else {
      store.freeTransfers = 1;
      store.ftEstimated = true;
      store.ftEstimateReason = 'default';
    }

    // Merge any existing window.state.overrides (e.g. from Settings) if local store is unset
    if (st.overrides && typeof st.overrides === 'object') {
      const mergedOvr = Object.assign({}, store.xminsOverrides);
      for (const [k, v] of Object.entries(st.overrides)) {
        if (mergedOvr[k] == null && v != null && Number.isFinite(Number(v))) {
          mergedOvr[String(k)] = Math.max(0, Math.min(90, Math.round(Number(v))));
        }
      }
      store.xminsOverrides = mergedOvr;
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
        status: raw.status || proj?.status || 'a',
        chance: raw.chance ?? raw.chance_of_playing_next_round ?? proj?.chance ?? null,
        news: raw.news || proj?.news || '',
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

  function getGwDeadlinesMap() {
    const out = Object.assign({}, store.gwDeadlines || {});
    const events = window.state?.catalog?.events || window.state?.events || window.state?.bootstrap?.events || [];
    if (Array.isArray(events)) {
      for (const e of events) {
        if (e?.id && e?.deadline_time && !out[String(e.id)]) {
          out[String(e.id)] = e.deadline_time;
        }
      }
    }
    return out;
  }

  function parseIsoUtcDate(raw) {
    const s = String(raw || '').trim();
    if (!s) return null;
    const d = new Date(s);
    if (Number.isNaN(d.getTime())) return null;
    return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
  }

  function parseReturnSignal(news, refUtcMs) {
    const text = String(news || '').trim();
    if (!text) return { permanent: false, returnUtc: null, weeksOut: null };
    if (/\b(permanently|on loan|rest of (?:the )?season|out for (?:the )?season|departed|free agent|transferred out|left the club)\b/i.test(text)) {
      return { permanent: true, returnUtc: null, weeksOut: null };
    }
    const mDate = text.match(/(?:expected back|back|until|return(?:ing)?(?: on)?|from)\s+(\d{1,2})\s+([A-Za-z]{3,9})\b|\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\b/i);
    if (mDate) {
      const day = parseInt(mDate[1] || mDate[3], 10);
      const monKey = String(mDate[2] || mDate[4] || '').toLowerCase().slice(0, 3);
      const month = MONTH_MAP[monKey];
      if (day >= 1 && day <= 31 && month !== undefined) {
        const anchor = refUtcMs != null ? new Date(refUtcMs) : new Date();
        const aMonth = anchor.getUTCMonth();
        let year = anchor.getUTCFullYear();
        if (aMonth >= 7 && month <= 5) year += 1;
        else if (aMonth <= 5 && month >= 7) year -= 1;
        const dt = Date.UTC(year, month, day);
        if (Number.isFinite(dt)) return { permanent: false, returnUtc: dt, weeksOut: null };
      }
    }
    const mWks = text.match(/\b(?:out|sidelined|miss(?:ing)?)\s+(?:for\s+)?(?:(\d+)\s*[-–]\s*)?(\d+)\s*(week|wk|month|game|match)s?\b/i);
    if (mWks) {
      const lo = parseInt(mWks[1] || mWks[2], 10);
      const hi = parseInt(mWks[2], 10);
      const avg = (lo + hi) / 2;
      const unit = String(mWks[3] || '').toLowerCase();
      const weeksOut = unit.startsWith('month') ? Math.max(1, Math.round(avg * 4)) : Math.max(1, Math.round(avg));
      return { permanent: false, returnUtc: null, weeksOut };
    }
    return { permanent: false, returnUtc: null, weeksOut: null };
  }

  function computeHorizonAvailability(player, startGw, horizon, gwDeadlines, xminsOverride) {
    const status = String(player?.status || 'a').trim().toLowerCase();
    const rawChance = player?.chance ?? player?.chance_of_playing_next_round;
    const chance = rawChance == null ? null : Math.max(0, Math.min(100, Math.round(safeNum(rawChance, 100))));
    const news = String(player?.news || '').trim();
    const dlMap = gwDeadlines || {};
    const parsedDls = [];
    for (const [k, v] of Object.entries(dlMap)) {
      const gi = parseInt(k, 10);
      const utc = parseIsoUtcDate(v);
      if (gi > 0 && utc != null) parsedDls.push([gi, utc]);
    }
    parsedDls.sort((a, b) => a[0] - b[0]);
    const dlByGw = Object.fromEntries(parsedDls);
    let baseUtc = dlByGw[startGw];
    if (baseUtc == null) {
      baseUtc = parsedDls.length ? (parsedDls[0][1] + (startGw - parsedDls[0][0]) * 7 * 86400000) : Date.UTC(2026, 11, 29);
    }
    const dlDates = Array.from({ length: horizon }, (_, i) => dlByGw[startGw + i] ?? (baseUtc + i * 7 * 86400000));

    let factors = new Array(horizon).fill(1.0);
    let flag = null;
    const isHealthy = status === 'a' && (chance == null || chance >= 100) && !news;

    if (!isHealthy) {
      const sig = parseReturnSignal(news, dlDates[0]);
      const isSusp = status === 's' || news.toLowerCase().includes('suspend');
      let returnGw = null;
      let returnText = '';
      let code = 'DOUBT';
      let label = 'DOUBT';

      if (status === 'u' || sig.permanent) {
        factors = new Array(horizon).fill(0.0);
        code = 'OUT';
        label = 'OUT';
        returnText = 'Unavailable across horizon';
        flag = { code, label, returnGw: null, returnText, news, chance };
      } else if (sig.returnUtc != null) {
        factors = [];
        let firstBack = false;
        for (let i = 0; i < horizon; i++) {
          const dUtc = dlDates[i];
          if (dUtc < sig.returnUtc) {
            factors.push(0.0);
          } else if (!firstBack) {
            firstBack = true;
            returnGw = startGw + i;
            if (isSusp) factors.push(1.0);
            else factors.push((dUtc - sig.returnUtc) / 86400000 <= 2 ? 0.75 : 0.85);
          } else {
            factors.push(1.0);
          }
        }
        code = isSusp ? 'SUSP' : ((chance === 0 || status === 'i') ? 'INJ' : 'DOUBT');
        label = returnGw ? `${code} · Back GW${returnGw}` : code;
        returnText = returnGw ? `Expected back GW${returnGw}` : 'Beyond current horizon';
        flag = { code, label, returnGw, returnText, news, chance };
      } else if (sig.weeksOut != null) {
        const wks = sig.weeksOut;
        factors = [];
        for (let i = 0; i < horizon; i++) {
          if (i < wks) factors.push(0.0);
          else if (i === wks) { returnGw = startGw + i; factors.push(isSusp ? 1.0 : 0.80); }
          else factors.push(1.0);
        }
        code = isSusp ? 'SUSP' : 'INJ';
        label = returnGw ? `${code} · Back GW${returnGw}` : `${code} · ${wks}w`;
        returnText = `~${wks}w out`;
        flag = { code, label, returnGw, returnText, news, chance };
      } else if (isSusp) {
        factors = Array.from({ length: horizon }, (_, i) => UNKNOWN_SUSPENSION_CURVE[i] ?? 1.0);
        flag = { code: 'SUSP', label: 'SUSP', returnGw: null, returnText: 'Suspension curve', news, chance };
      } else if (status === 'i' || chance === 0) {
        factors = Array.from({ length: horizon }, (_, i) => UNKNOWN_INJURY_CURVE[i] ?? 1.0);
        flag = { code: 'INJ', label: 'INJ 0%', returnGw: null, returnText: 'Recovery curve (unknown return)', news, chance };
      } else if (status === 'd' || (chance != null && chance < 100)) {
        const p0 = chance != null ? chance / 100.0 : 0.75;
        factors = Array.from({ length: horizon }, (_, i) => i === 0 ? Number(p0.toFixed(3)) : Number(Math.min(1.0, 1.0 - (1.0 - p0) * Math.pow(0.45, i)).toFixed(3)));
        const pct = Math.round(p0 * 100);
        flag = { code: 'DOUBT', label: `DOUBT ${pct}%`, returnGw: null, returnText: `${pct}% next GW · recovery curve`, news, chance };
      }
    }

    const weeksRaw = Array.isArray(player?.weeks) ? player.weeks : [];
    const byGw = {};
    weeksRaw.forEach((w, idx) => {
      if (w && typeof w === 'object') byGw[safeNum(w.gw, startGw + idx)] = w;
    });
    const ovValid = xminsOverride != null && xminsOverride !== '' && Number.isFinite(Number(xminsOverride));
    const overrideVal = ovValid ? Math.max(0, Math.min(90, Number(xminsOverride))) : null;

    const healthyRates = [];
    for (let i = 0; i < horizon; i++) {
      const w = byGw[startGw + i] || weeksRaw[i];
      if (!w) continue;
      const wxm = safeNum(w.xmins, 0);
      const wxp = safeNum(w.xpts, 0);
      if (wxm > 10 && wxp > 0) healthyRates.push(wxp / wxm);
    }
    const fallbackRate = healthyRates.length
      ? (healthyRates.reduce((a, b) => a + b, 0) / healthyRates.length)
      : (safeNum(player?.ep_next, 2.0) / 90.0);

    const weeks = [];
    for (let i = 0; i < horizon; i++) {
      const gw = startGw + i;
      const w = byGw[gw] || weeksRaw[i];
      const isBlank = Boolean(w && w.coverage === 'blank');
      const rawXp = Math.max(0, safeNum(w?.xpts, i === 0 ? safeNum(player?.next_xpts ?? player?.ep_next, 0) : safeNum(player?.ep_next, 0)));
      const rawXm = Math.max(0, safeNum(w?.xmins, safeNum(player?.xmins, 0)));

      if (isBlank) {
        weeks.push(Object.assign({}, w || {}, { gw, xpts: 0, xmins: 0, avail: 0 }));
        continue;
      }
      if (overrideVal !== null) {
        let newXp = 0;
        let newXm = 0;
        if (overrideVal > 0) {
          if (rawXm > 1e-6) {
            const sc = overrideVal / rawXm;
            newXp = Number((rawXp * sc).toFixed(2));
            newXm = Math.round(overrideVal);
          } else {
            const fxCnt = Math.max(1, (w?.fixtures || []).length);
            newXp = Number((fallbackRate * overrideVal * fxCnt).toFixed(2));
            newXm = Math.round(overrideVal * fxCnt);
          }
        }
        weeks.push(Object.assign({}, w || {}, { gw, xpts: newXp, xmins: newXm, avail: Number((overrideVal / 90).toFixed(3)) }));
        continue;
      }

      const alreadyW0 = i === 0 && w && (
        Boolean(w.live_availability_overlay)
        || (flag && factors[0] === 0 && rawXp === 0 && rawXm === 0)
        || (flag && flag.code === 'DOUBT' && rawXm <= 90 * factors[0] + 2 && rawXm < 80)
      );
      const fac = alreadyW0 ? 1.0 : factors[i];
      weeks.push(Object.assign({}, w || {}, {
        gw,
        xpts: Number(Math.max(0, rawXp * fac).toFixed(2)),
        xmins: Math.round(Math.max(0, rawXm * fac)),
        avail: factors[i],
      }));
    }

    if (overrideVal !== null) {
      const ovInt = Math.round(overrideVal);
      flag = {
        code: 'OVR',
        label: `xMins ${ovInt}m`,
        returnGw: null,
        returnText: `Manual override: ${ovInt} min/GW`,
        news: flag?.news || news,
        chance: flag?.chance ?? chance,
      };
    }

    return { factors, flag, weeks, overrideVal };
  }

  function playerAvailabilityInfo(p) {
    if (!p) return { factors: [], flag: null, weeks: [], overrideVal: null };
    const pid = safeNum(p.id || p.playerId, 0);
    const ov = store.xminsOverrides?.[String(pid)];
    return computeHorizonAvailability(p, store.startGw, Math.max(store.horizonGws, 10), getGwDeadlinesMap(), ov);
  }

  function playerById(pid) {
    const id = safeNum(pid, 0);
    return store.projectionsById.get(id)
      || store.squad.find(p => p.id === id)
      || null;
  }

  function playerGwObj(p, gwIdx) {
    if (!p) return null;
    const info = playerAvailabilityInfo(p);
    const gw = store.startGw + gwIdx;
    return info.weeks.find(w => safeNum(w?.gw, -1) === gw) || info.weeks[gwIdx] || null;
  }

  function playerGwXpts(p, gwIdx) {
    if (!p) return 0;
    const w = playerGwObj(p, gwIdx);
    if (w && w.xpts != null) return safeNum(w.xpts, 0);
    return gwIdx === 0 ? safeNum(p.next_xpts ?? p.ep_next, 0) : 0;
  }

  function renderFlagTag(p) {
    const info = playerAvailabilityInfo(p);
    if (!info.flag) return '';
    const f = info.flag;
    const cls = f.code === 'OUT' || f.code === 'INJ'
      ? 'is-neg'
      : (f.code === 'OVR' ? 'is-ovr' : 'is-warn');
    return `<span class="gg-flag ${cls}" title="${escHtml(f.news || f.returnText || f.label)}">${escHtml(f.label)}</span>`;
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

  function computeWeekFt(ftBefore, transfersCount, chip) {
    const before = Math.max(0, Math.min(5, Math.round(safeNum(ftBefore, 1))));
    const moves = Math.max(0, Math.round(safeNum(transfersCount, 0)));
    const isFreeChip = chip === 'FH' || chip === 'WC';
    const remaining = isFreeChip ? before : Math.max(0, before - moves);
    const hits = isFreeChip ? 0 : Math.max(0, moves - before);
    const after = isFreeChip ? before : Math.min(5, remaining + 1);
    return { ftBefore: before, ftRemaining: remaining, ftAfter: after, hits, hitCost: hits * 4 };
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

      const ftInfo = computeWeekFt(curFt, appliedMoves.length, chip);
      const hits = ftInfo.hits;
      const hitCost = ftInfo.hitCost;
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
      const ftBefore = ftInfo.ftBefore;
      const ftRemaining = ftInfo.ftRemaining;
      const ftAfter = ftInfo.ftAfter;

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
        ftRemaining,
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
      JSON.stringify(store.xminsOverrides || {}),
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
      const info = playerAvailabilityInfo(p);
      copy.weeks = info.weeks;
      const w = info.weeks[wi] || playerGwObj(p, wi);
      if (w) {
        copy.xmins = Math.round(safeNum(w.xmins, copy.xmins));
        copy.next_xpts = safeNum(w.xpts, copy.next_xpts);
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
      let runningFt = store.freeTransfers;
      let ftState = computeWeekFt(runningFt, 0, null);
      for (let i = 0; i <= idx; i++) {
        const gwi = store.previewPlan.gameweeks[i];
        ftState = computeWeekFt(runningFt, (gwi?.transfers || []).length, gwi?.chip || null);
        runningFt = ftState.ftAfter;
      }
      const gr = store.previewPlan.gameweeks[idx];
      const baseSum = getActiveSummary();
      const fallback = baseSum.weeks[idx] || baseSum.weeks[0];
      return {
        wi: idx,
        gw: gr.gw,
        chip: gr.chip || null,
        transfers: gr.transfers || [],
        hits: ftState.hits,
        hitCost: ftState.hitCost,
        ftBefore: ftState.ftBefore,
        ftRemaining: ftState.ftRemaining,
        ftAfter: ftState.ftAfter,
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
    const ftState = computeWeekFt(displayWeek.ftBefore, (displayWeek.transfers || []).length, displayWeek.chip);
    const ftBadge = store.ftManualActive
      ? `<span class="gg-ft-tag is-ovr" title="Manual FT override active">manual</span>`
      : (store.ftEstimated
          ? `<span class="gg-ft-tag is-est" title="Estimated from incomplete FPL history">estimated</span>`
          : '');
    const ftPendingSub = (displayWeek.wi === 0 && store.ftPendingCount > 0)
      ? ` · -${store.ftPendingCount} made`
      : '';
    const ftOverrideOpts = [`<option value="auto" ${!store.ftManualActive ? 'selected' : ''}>Auto</option>`]
      .concat([0, 1, 2, 3, 4, 5].map(n => `<option value="${n}" ${store.ftManualActive && store.freeTransfers === n ? 'selected' : ''}>${n} FT</option>`))
      .join('');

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
      + `<div class="gg-horizon-readout">GW${startGw} → GW${endGw} · ${store.horizonGws} GW${store.horizonGws > 1 ? 's' : ''}</div>`
      + `</div>`
      + `<div class="gg-gw-strip" role="tablist" aria-label="Active gameweek strip">${pills}</div>`
      + `<div class="gg-kpi-strip">`
      + `<div class="gg-kpi"><span class="gg-kpi-lbl">GW${displayWeek.gw} xPts</span><span class="gg-kpi-val">${safeNum(displayWeek.gwNetXpts, 0).toFixed(1)}</span><span class="gg-kpi-sub">${displayWeek.chip ? `${displayWeek.chip} active` : (displayWeek.hits ? `Includes -${displayWeek.hitCost} hit` : `C: ${escHtml(displayWeek.captainName || '—')}`)}</span></div>`
      + `<div class="gg-kpi"><span class="gg-kpi-lbl">Horizon Total</span><span class="gg-kpi-val">${horizonNet.toFixed(1)}</span><span class="gg-kpi-sub">Net · GW${startGw}–${endGw}</span></div>`
      + `<div class="gg-kpi"><span class="gg-kpi-lbl">In the Bank</span><span class="gg-kpi-val">${fmtBank(displayWeek.bankAfter)}</span><span class="gg-kpi-sub">Remaining ITB</span></div>`
      + `<div class="gg-kpi"><div class="gg-kpi-head-row"><span class="gg-kpi-lbl">Free Transfers</span>${ftBadge}</div><div class="gg-kpi-val-row"><span class="gg-kpi-val">${ftState.ftRemaining}/${ftMax}</span><select class="gg-ft-override-sel" aria-label="Override opening free transfers" title="Override opening free transfers" onchange="ggSetManualFt(this.value)">${ftOverrideOpts}</select></div><span class="gg-kpi-sub">Start ${ftState.ftBefore} → Next ${ftState.ftAfter}/${ftMax}${ftPendingSub}</span></div>`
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

  function renderPendingApplyBanner() {
    const pa = store.pendingApply;
    if (!pa) return '';
    return `<div class="gg-apply-bar" role="dialog" aria-label="Apply recommendation">`
      + `<div class="gg-apply-copy"><strong>Apply ${escHtml(pa.label)}</strong><span>Choose whether to update your active draft or start a new one.</span></div>`
      + `<div class="gg-apply-actions">`
      + `<button type="button" class="gg-btn is-sm is-primary" onclick="ggConfirmPendingApply('overwrite')">Overwrite Current Draft</button>`
      + `<button type="button" class="gg-btn is-sm" onclick="ggConfirmPendingApply('new')">Save as New Draft</button>`
      + `<button type="button" class="gg-btn is-sm is-link" onclick="ggCancelPendingApply()">Cancel</button>`
      + `</div></div>`;
  }

  function renderSideRecommendationsCard() {
    const res = store.solveResults;
    const plans = res?.plans || [];
    if (!plans.length) {
      return `<section class="gg-card gg-side-rec">`
        + `<div class="gg-card-head">`
        + `<div><h3 class="gg-card-title">Advisor Recommendations</h3><div class="gg-card-sub">Analyze your current team to get 5 real legal plans (up to 10 GWs) with arrow-to-apply moves.</div></div>`
        + `<button type="button" class="gg-btn is-sm is-primary" onclick="ggAnalyzeCurrentTeam()">Analyze My Team</button>`
        + `</div></section>`;
    }
    const selId = plans.some(p => p.planId === store.sideRecTab) ? store.sideRecTab : plans[0].planId;
    const p = plans.find(x => x.planId === selId) || plans[0];
    const tabBtns = plans.map(pl =>
      `<button type="button" class="${pl.planId === selId ? 'active' : ''}" onclick="ggSetSideRecTab('${escHtml(pl.planId)}')">P${pl.rank}${pl.rank === 1 ? ' ★' : ''}</button>`
    ).join('');

    const gwMovesHtml = (p.gameweeks || []).map((g, gi) => {
      const mvs = g.transfers || [];
      const chipBadge = g.chip ? ` <span class="gg-gw-chip is-${g.chip}">${g.chip}</span>` : '';
      if (!mvs.length) {
        return `<div class="gg-rec-row">`
          + `<div class="gg-rec-gw"><strong class="gg-num">GW${g.gw}</strong>${chipBadge}</div>`
          + `<div class="gg-rec-body"><span class="gg-roll-lbl">ROLL FT · C: ${escHtml(g.captainName || '—')}</span></div>`
          + `<div class="gg-rec-meta"><span class="gg-num">${safeNum(g.gwNetXpts, 0).toFixed(1)}</span>`
          + `<button type="button" class="gg-arrow-btn" onclick="ggSelectGw(${Math.min(gi, store.horizonGws - 1)});ggPreviewPlan('${escHtml(p.planId)}')" title="View GW${g.gw} on pitch" aria-label="View GW${g.gw} on pitch">→</button></div>`
          + `</div>`;
      }
      return `<div class="gg-rec-row">`
        + `<div class="gg-rec-gw"><strong class="gg-num">GW${g.gw}</strong>${chipBadge}</div>`
        + `<div class="gg-rec-body">${mvs.map((m, mi) => {
            const outFlg = renderFlagTag(playerById(m.outPlayerId));
            const inFlg = renderFlagTag(playerById(m.inPlayerId));
            return `<div class="gg-rec-move"><span><span class="gg-out">${escHtml(m.outName)}</span>${outFlg ? ' ' + outFlg : ''} → <span class="gg-in">${escHtml(m.inName)}</span>${inFlg ? ' ' + inFlg : ''}${m.xptsGain != null ? ` <small class="gg-gain">${m.xptsGain >= 0 ? '+' : ''}${safeNum(m.xptsGain, 0).toFixed(1)}</small>` : ''}</span>`
              + `<button type="button" class="gg-arrow-btn" onclick="ggPromptApplyMove('${escHtml(p.planId)}',${g.gw},${mi})" title="Apply this move (${escHtml(m.outName)} → ${escHtml(m.inName)})" aria-label="Apply move">→</button></div>`;
          }).join('')}</div>`
        + `<div class="gg-rec-meta"><span class="gg-num">${safeNum(g.gwNetXpts, 0).toFixed(1)}</span></div>`
        + `</div>`;
    }).join('');

    const metaBits = [
      res.pathsEvaluated ? `${res.pathsEvaluated.toLocaleString()} paths` : null,
      res.chipSchedulesTested > 1 ? `${res.chipSchedulesTested} chip schedules` : null,
      `${res.elapsedMs || 0}ms`,
    ].filter(Boolean).join(' · ');

    return `<section class="gg-card gg-side-rec">`
      + `<div class="gg-card-head">`
      + `<div><h3 class="gg-card-title">Recommendations · ${plans.length} Plans</h3><div class="gg-card-sub">GW${res.horizon.startGw}–${res.horizon.endGw} · ${escHtml(metaBits)}</div></div>`
      + `<div style="display:flex;gap:6px;flex-wrap:wrap">`
      + `<button type="button" class="gg-btn is-sm" onclick="ggOpenResultsModal()">Compare All ${plans.length}</button>`
      + `<button type="button" class="gg-btn is-sm" onclick="ggAnalyzeCurrentTeam()">Re-Analyze</button>`
      + `</div></div>`
      + `<div class="gg-rec-tabs-row">`
      + `<div class="gg-seg">${tabBtns}</div>`
      + `<div class="gg-rec-summary"><strong>${escHtml(p.strategyTag || p.label)}</strong> · <span class="gg-num">${safeNum(p.netXpts, 0).toFixed(1)}</span> pts <span class="gg-delta ${p.deltaVsBaseline >= 0 ? 'is-pos' : 'is-neg'}">${p.deltaVsBaseline >= 0 ? '+' : ''}${safeNum(p.deltaVsBaseline, 0).toFixed(1)}</span></div>`
      + `</div>`
      + `<div class="gg-rec-list">${gwMovesHtml}</div>`
      + `<div class="gg-rec-foot">`
      + `<button type="button" class="gg-btn is-sm" onclick="ggPreviewPlan('${escHtml(p.planId)}')">Preview on Pitch</button>`
      + `<button type="button" class="gg-btn is-sm is-primary" onclick="ggSavePlanToCurrent('${escHtml(p.planId)}')">Overwrite Current Draft</button>`
      + `<button type="button" class="gg-btn is-sm" onclick="ggSavePlanAsNew('${escHtml(p.planId)}')">Save as New Draft</button>`
      + `</div></section>`;
  }

  function renderSwapPickerCard(activeSummary) {
    const st = store.swapTarget;
    if (!st) return '';
    const wk = activeSummary.weeks[st.gwIdx];
    if (!wk) return '';
    const sqPlayers = (wk.squadIds || []).map(id => playerById(id)).filter(Boolean);
    const outP = st.outId ? sqPlayers.find(p => p.id === st.outId) : null;
    const q = String(store.swapQ || '').trim().toLowerCase();

    if (!outP) {
      return `<section class="gg-card gg-swap-card">`
        + `<div class="gg-card-head"><div><h3 class="gg-card-title">Manual Transfer · GW${wk.gw}</h3><div class="gg-card-sub">Step 1: Pick the player to transfer OUT (Bank: ${fmtBank(wk.bankAfter)})</div></div>`
        + `<button type="button" class="gg-btn is-sm is-link" onclick="ggCloseSwapPicker()">Close</button></div>`
        + `<div class="gg-swap-grid">${sqPlayers.map(p => {
            const flg = renderFlagTag(p);
            return `<button type="button" class="gg-search-row" onclick="ggPickSwapOut(${p.id})"><span class="gg-row-name-wrap"><strong>${escHtml(p.name)}</strong> · ${escHtml(p.team_short)} · ${p.position}${flg ? ' ' + flg : ''}</span><span class="gg-num">${fmtBank(p.sellPrice ?? p.price)}</span></button>`;
          }).join('')}</div></section>`;
    }

    const sqSet = new Set(wk.squadIds || []);
    const clubCounts = {};
    sqPlayers.forEach(p => {
      if (p.id !== outP.id) clubCounts[p.team_short] = (clubCounts[p.team_short] || 0) + 1;
    });
    const budget = safeNum(wk.bankAfter, 0) + safeNum(outP.sellPrice ?? outP.price, 4.5);
    const candidates = [...store.projectionsById.values()]
      .filter(p => p.position === outP.position && !sqSet.has(p.id) && safeNum(p.price, 99) <= budget + 1e-6 && (clubCounts[p.team_short] || 0) < 3)
      .filter(p => !q || p.name.toLowerCase().includes(q) || String(p.team_short || '').toLowerCase().includes(q))
      .sort((a, b) => playerGwXpts(b, st.gwIdx) - playerGwXpts(a, st.gwIdx))
      .slice(0, 10);

    return `<section class="gg-card gg-swap-card">`
      + `<div class="gg-card-head"><div><h3 class="gg-card-title">Replace ${escHtml(outP.name)} · GW${wk.gw}</h3><div class="gg-card-sub">Step 2: Choose ${outP.position} within ${fmtBank(budget)} budget</div></div>`
      + `<div style="display:flex;gap:6px"><button type="button" class="gg-btn is-sm is-link" onclick="ggBackSwapOut()">← Back</button><button type="button" class="gg-btn is-sm is-link" onclick="ggCloseSwapPicker()">Close</button></div></div>`
      + `<input id="ggSwapSearchInput" class="gg-input" placeholder="Search ${outP.position} replacements…" value="${escHtml(store.swapQ)}" oninput="ggSetSwapSearch(this.value)">`
      + `<div class="gg-search-results">${candidates.map(p => {
          const flg = renderFlagTag(p);
          return `<button type="button" class="gg-search-row" onclick="ggPromptManualSwap(${wk.gw},${outP.id},${p.id})"><span class="gg-row-name-wrap"><strong>${escHtml(p.name)}</strong> · ${escHtml(p.team_short)}${flg ? ' ' + flg : ''} · <span class="gg-gain">${playerGwXpts(p, st.gwIdx).toFixed(1)} xPts</span></span><span class="gg-num">${fmtBank(p.price)} →</span></button>`;
        }).join('') || '<div class="gg-card-sub">No affordable legal replacements found.</div>'}</div></section>`;
  }

  function renderAvailabilitySection() {
    const squadMeta = store.squad.map(p => {
      const info = playerAvailabilityInfo(p);
      return {
        p,
        info,
        isFlagged: Boolean(info.flag),
        isOverride: info.overrideVal !== null,
      };
    });
    const flagged = squadMeta.filter(x => x.isFlagged);
    const overrideCount = squadMeta.filter(x => x.isOverride).length;
    const activeGwIdx = Math.max(0, Math.min(store.horizonGws - 1, store.selectedGwIdx));
    const activeGw = store.startGw + activeGwIdx;

    const headSub = flagged.length
      ? `${flagged.length} flagged across GW${store.startGw}–${store.startGw + store.horizonGws - 1}${overrideCount ? ` · ${overrideCount} manual xMins` : ''}`
      : (overrideCount ? `${overrideCount} manual xMins override${overrideCount > 1 ? 's' : ''}` : 'All 15 squad players fit across horizon');

    const renderRow = ({ p, info }) => {
      const w = info.weeks[activeGwIdx] || playerGwObj(p, activeGwIdx);
      const gwXp = safeNum(w?.xpts, 0).toFixed(1);
      const gwXm = Math.round(safeNum(w?.xmins, 0));
      const ovVal = info.overrideVal;
      const flgHtml = renderFlagTag(p);
      const note = info.flag?.news || info.flag?.returnText || '';
      const presets = [
        ['auto', 'Auto', ovVal === null],
        [0, '0', ovVal === 0],
        [60, '60', ovVal === 60],
        [90, '90', ovVal === 90],
      ];
      return `<div class="gg-avail-row ${info.overrideVal !== null ? 'is-ovr' : ''}">`
        + `<div class="gg-avail-main">`
        + `<div class="gg-avail-title"><strong>${escHtml(p.name)}</strong> <span class="gg-avail-meta">${escHtml(p.position)} · ${escHtml(p.team_short)}</span> ${flgHtml}</div>`
        + `<div class="gg-avail-sub">${note ? `${escHtml(note)} · ` : ''}GW${activeGw}: <span class="gg-num">${gwXp} xPts</span> · <span class="gg-num">${gwXm}m</span></div>`
        + `</div>`
        + `<div class="gg-avail-ctrls">`
        + `<div class="gg-avail-presets">${presets.map(([v, lbl, act]) =>
            `<button type="button" class="gg-mini-btn ${act ? 'active' : ''}" onclick="ggSetXminsOverride(${p.id},'${v}')">${lbl}</button>`
          ).join('')}</div>`
        + `<input type="number" class="gg-xmins-num" min="0" max="90" step="5" placeholder="${gwXm}m" value="${ovVal !== null ? Math.round(ovVal) : ''}" aria-label="Custom expected minutes for ${escHtml(p.name)}" onchange="ggSetXminsOverride(${p.id}, this.value === '' ? 'auto' : this.value)">`
        + `</div></div>`;
    };

    if (!store.availOpen && flagged.length === 0 && overrideCount === 0) {
      return `<section class="gg-card gg-avail-card is-compact" id="ggAvailabilityCard">`
        + `<div class="gg-card-head">`
        + `<div><h3 class="gg-card-title">Squad Availability &amp; xMins</h3><div class="gg-card-sub">${escHtml(headSub)}</div></div>`
        + `<button type="button" class="gg-btn is-sm" onclick="ggToggleAvailOpen()">Edit xMins (15) ▾</button>`
        + `</div></section>`;
    }

    const q = String(store.availFilterQ || '').trim().toLowerCase();
    const visibleList = store.availOpen
      ? squadMeta.filter(x => (store.availShowAll || x.isFlagged || x.isOverride)
          && (!q || x.p.name.toLowerCase().includes(q) || String(x.p.team_short || '').toLowerCase().includes(q)))
      : flagged;

    const toolbar = store.availOpen
      ? `<div class="gg-avail-toolbar">`
        + `<input id="ggAvailSearchInput" class="gg-input" placeholder="Filter squad by player or club…" value="${escHtml(store.availFilterQ)}" oninput="ggSetAvailFilter(this.value)">`
        + `<div class="gg-seg">`
        + `<button type="button" class="${!store.availShowAll ? 'active' : ''}" onclick="ggSetAvailShowAll(false)">Flagged (${flagged.length})</button>`
        + `<button type="button" class="${store.availShowAll ? 'active' : ''}" onclick="ggSetAvailShowAll(true)">All 15</button>`
        + `</div></div>`
      : '';

    return `<section class="gg-card gg-avail-card" id="ggAvailabilityCard">`
      + `<div class="gg-card-head">`
      + `<div><h3 class="gg-card-title">Squad Availability &amp; xMins</h3><div class="gg-card-sub">${escHtml(headSub)}</div></div>`
      + `<div style="display:flex;gap:6px;flex-wrap:wrap">`
      + (overrideCount ? `<button type="button" class="gg-btn is-sm is-link" onclick="ggResetAllXminsOverrides()">Reset xMins</button>` : '')
      + `<button type="button" class="gg-btn is-sm" onclick="ggToggleAvailOpen()">${store.availOpen ? 'Collapse ▴' : `Manage All 15 ▾`}</button>`
      + `</div></div>`
      + toolbar
      + `<div class="gg-avail-list">${visibleList.map(renderRow).join('') || '<div class="gg-card-sub">No matching squad players.</div>'}</div>`
      + `</section>`;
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
        ? `<button type="button" class="gg-arrow-btn" onclick="event.stopPropagation();ggAnalyzeCurrentTeam()" title="Analyze Current Team" aria-label="Analyze Current Team">→</button>`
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
      + `<div><h3 class="gg-card-title">Saved Plans &amp; Drafts</h3><div class="gg-card-sub">Horizon Total (Net xPts minus hits) · GW${startGw}–${endGw} (${store.horizonGws} GWs)</div></div>`
      + `<div style="display:flex;gap:8px;flex-wrap:wrap">`
      + `<button type="button" class="gg-btn is-sm" onclick="ggNewBlankDraft()">+ New Blank Draft</button>`
      + `<button type="button" class="gg-btn is-sm is-primary" onclick="ggSaveAllDrafts()">Save All</button>`
      + `</div></div>`
      + `<div class="gg-drafts-wrap"><table class="gg-drafts-tbl">`
      + `<thead><tr><th>Plan</th><th class="num">Horizon Total</th><th>Chips</th><th class="num">Actions</th></tr></thead>`
      + `<tbody>${draftRows}</tbody>`
      + `</table></div>`
      + `</section>`;

    // 2. Selected Draft Timeline (1:1 synced with slider & pitch + chip picker + manual swap + small arrow)
    const bestPlan = store.solveResults?.plans?.[0] || null;
    const timelineRows = activeSummary.weeks.map((w, idx) => {
      const selCls = idx === store.selectedGwIdx ? 'is-selected' : '';
      const dots = (w.fdrSample || []).map(f => `<span class="gg-fdr-dot" style="background:${fdrDotColor(f)}" title="FDR ${f}"></span>`).join('');
      const ftRow = computeWeekFt(w.ftBefore, (w.transfers || []).length, w.chip);
      const movesHtml = (w.transfers || []).length
        ? w.transfers.map((m, mi) => {
            const outFlg = renderFlagTag(playerById(m.outPlayerId));
            const inFlg = renderFlagTag(playerById(m.inPlayerId));
            return `<div class="gg-move-line">`
              + `<span class="gg-out">${escHtml(m.outName)}</span>${outFlg ? ' ' + outFlg : ''}`
              + `<span aria-hidden="true">→</span>`
              + `<span class="gg-in">${escHtml(m.inName)}</span>${inFlg ? ' ' + inFlg : ''}`
              + `<button type="button" class="gg-btn is-sm is-link" style="padding:0 5px;min-height:22px" onclick="event.stopPropagation();ggUndoMove(${w.gw},${mi})" title="Undo transfer" aria-label="Undo transfer">✕</button>`
              + `</div>`;
          }).join('')
        : `<span class="gg-roll-lbl">ROLL FT (${ftRow.ftBefore} → ${ftRow.ftAfter})</span>`;

      // Hint arrow from latest real Solver plan if available and not yet applied
      const recGw = bestPlan?.gameweeks?.find(g => g.gw === w.gw);
      const recHint = (recGw && (recGw.transfers || []).length && !(w.transfers || []).length)
        ? `<div class="gg-rec-hint"><span>Suggested: <span class="gg-out">${escHtml(recGw.transfers[0].outName)}</span> → <span class="gg-in">${escHtml(recGw.transfers[0].inName)}</span>${recGw.transfers.length > 1 ? ` (+${recGw.transfers.length - 1})` : ''}</span>`
          + `<button type="button" class="gg-arrow-btn" onclick="event.stopPropagation();ggPromptApplyGw('${escHtml(bestPlan.planId)}',${w.gw})" title="Apply suggested GW${w.gw} move" aria-label="Apply suggested move">→</button></div>`
        : '';

      const chipOpts = ['', ...CHIP_ORDER].map(code => {
        if (!code) return `<option value="" ${!w.chip ? 'selected' : ''}>Chip: —</option>`;
        const used = store.chipsUsedThisHalf.includes(code);
        return `<option value="${code}" ${w.chip === code ? 'selected' : ''} ${used ? 'disabled' : ''}>${code}${used ? ' (used)' : ''}</option>`;
      }).join('');

      return `<div class="gg-gw-row ${selCls}" onclick="ggSelectGw(${idx})">`
        + `<div class="gg-gw-row-head">`
        + `<div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap"><span class="gg-gw-row-num">GW${w.gw}</span>${w.chip ? `<span class="gg-gw-chip is-${w.chip}">${w.chip}</span>` : ''}</div>`
        + `<div class="gg-fdr-dots">${dots}</div>`
        + `<select class="gg-chip-mini" onclick="event.stopPropagation()" onchange="ggSetDraftChip(${w.gw},this.value)" aria-label="Plan chip for GW${w.gw}">${chipOpts}</select>`
        + `</div>`
        + `<div class="gg-moves-list">${movesHtml}${recHint}<div class="gg-card-sub">C: ${escHtml(w.captainName || '—')} · ${ftRow.hits ? `<span style="color:var(--gg-neg)">-${ftRow.hitCost} hit</span> · ` : ''}Left ${ftRow.ftRemaining}/5 → Next ${ftRow.ftAfter}/5 · ${fmtBank(w.bankAfter)}</div></div>`
        + `<div class="gg-gw-row-meta"><span class="gg-gw-row-pts">${w.gwNetXpts.toFixed(1)}</span><span class="gg-gw-row-sub">xPts</span>`
        + `<button type="button" class="gg-btn is-sm is-link" style="padding:2px 4px;min-height:22px;font-size:11px" onclick="event.stopPropagation();ggOpenSwapPicker(${idx})" title="Manual transfer in GW${w.gw}">+ Swap</button></div>`
        + `</div>`;
    }).join('');

    const timelineCard = `<section class="gg-card">`
      + `<div class="gg-card-head">`
      + `<div><h3 class="gg-card-title">${escHtml(activeSummary.name)} Timeline</h3><div class="gg-card-sub">Click any GW row to sync pitch · use chip dropdown or → arrow to apply advice</div></div>`
      + `</div>`
      + `<div class="gg-timeline">${timelineRows}</div>`
      + `</section>`;

    // 3. Bottom Quick Actions Bar (clean 3 actions)
    const actionsCard = `<div class="gg-quick-actions">`
      + `<button type="button" class="gg-btn is-primary" onclick="ggOptimizeXiAndCaptain()">Optimize XI &amp; Captain</button>`
      + `<button type="button" class="gg-btn" onclick="ggAnalyzeCurrentTeam()">Analyze Team (5 Plans)</button>`
      + `<button type="button" class="gg-btn" onclick="ggUndoResetDraft()">Undo / Reset Draft</button>`
      + `</div>`;

    return renderPendingApplyBanner() + renderSwapPickerCard(activeSummary) + renderAvailabilitySection() + renderSideRecommendationsCard() + draftsCard + timelineCard + actionsCard;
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
      + `<div class="gg-card-head"><h3 class="gg-card-title"><span class="gg-step-idx">01</span> Core Strategy</h3><span class="gg-card-sub">Sensible defaults ready to solve immediately</span></div>`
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

    // Solver Horizon Slide Bar (1..10 GWs synced with top bar!)
    const cardHorizon = `<section class="gg-card">`
      + `<div class="gg-card-head"><h3 class="gg-card-title">Solver Gameweek Horizon</h3>`
      + `<span class="gg-horizon-readout">GW${store.startGw} → GW${store.startGw + store.horizonGws - 1} (${store.horizonGws} GW${store.horizonGws > 1 ? 's' : ''})</span></div>`
      + `<input class="gg-slider" type="range" min="1" max="10" step="1" value="${store.horizonGws}" oninput="ggSetHorizon(this.value)" aria-label="Solver horizon gameweeks">`
      + `<div class="gg-slider-ticks"><span>1 GW</span><span>5 GWs</span><span>8 GWs</span><span>10 GWs (Deep)</span></div>`
      + `</section>`;

    // CARD 2: Chips Strategy (2x2 rectangular cards INSIDE Solver — Manual GW Slide Bar + Auto Best)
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
    const minGw = store.startGw;
    const maxGw = store.startGw + store.horizonGws - 1;
    const chipCards = CHIP_ORDER.map(code => {
      const meta = CHIP_META[code];
      const used = store.chipsUsedThisHalf.includes(code);
      const c = ch[meta.key];
      const isConf = gwConflictSet.has(code);
      const status = (ch.mode === 'none' || used) ? 'off' : c.status;
      const curGw = Math.max(minGw, Math.min(maxGw, safeNum(c.gw, minGw)));
      return `<div class="gg-chip-card ${used ? 'is-used' : ''} ${isConf ? 'is-conflict' : ''}">`
        + `<div class="gg-chip-top"><span class="gg-chip-name"><span class="gg-gw-chip is-${code}">${code}</span>${meta.name}</span>`
        + (used ? `<span class="gg-card-sub">Used</span>` : `<div class="gg-seg">${[['off', 'Off'], ['manual', 'Manual'], ['auto', 'Auto Best']].map(([k, l]) => `<button type="button" class="${status === k ? 'active' : ''}" onclick="ggSetChip('${code}','${k}')">${l}</button>`).join('')}</div>`)
        + `</div>`
        + (status === 'manual' && !used
            ? `<div class="gg-chip-slider-wrap">`
              + `<div class="gg-chip-slider-head"><span>Target Gameweek</span><strong class="gg-num">GW${curGw}</strong></div>`
              + `<input class="gg-slider" type="range" min="${minGw}" max="${maxGw}" step="1" value="${curGw}" oninput="ggSetChipGw('${code}',Number(this.value))" aria-label="${meta.name} gameweek">`
              + `<div class="gg-slider-ticks"><span>GW${minGw}</span><span>GW${maxGw}</span></div>`
              + `</div>`
            : '')
        + `<div class="gg-chip-desc">${meta.desc}</div>`
        + `</div>`;
    }).join('');

    const card2 = `<section class="gg-card" id="ggSolverChipsCard">`
      + `<div class="gg-card-head"><h3 class="gg-card-title"><span class="gg-step-idx">02</span> Chips Strategy</h3>`
      + `<div class="gg-seg">${[['none', 'None'], ['manual', 'Manual'], ['auto', 'Auto Best']].map(([k, l]) => `<button type="button" class="${ch.mode === k ? 'active' : ''}" onclick="ggSetChipsMode('${k}')">${l}</button>`).join('')}</div></div>`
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
        + `<div class="gg-search-results">${matches.map(p => {
            const flg = renderFlagTag(p);
            return `<button type="button" class="gg-search-row" onclick="ggAddHold(${p.id})"><span class="gg-row-name-wrap"><strong>${escHtml(p.name)}</strong> · ${escHtml(p.team_short)} · ${p.position}${flg ? ' ' + flg : ''}</span><span class="gg-num">${fmtBank(p.sellPrice ?? p.price)}</span></button>`;
          }).join('')}</div>`;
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
        + `<div class="gg-search-results">${matches.map(p => {
            const flg = renderFlagTag(p);
            return `<button type="button" class="gg-search-row" onclick="ggAddForceSell(${p.id})"><span class="gg-row-name-wrap"><strong>${escHtml(p.name)}</strong> · ${escHtml(p.team_short)} · ${p.position}${flg ? ' ' + flg : ''}</span><span class="gg-num">${fmtBank(p.sellPrice ?? p.price)}</span></button>`;
          }).join('')}</div>`;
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
        + `<div class="gg-search-results">${matches.map(p => {
            const flg = renderFlagTag(p);
            return `<button type="button" class="gg-search-row" onclick="ggAddForceBuy(${p.id})"><span class="gg-row-name-wrap"><strong>${escHtml(p.name)}</strong> · ${escHtml(p.team_short)} · ${p.position || ''}${flg ? ' ' + flg : ''}</span><span class="gg-num">${fmtBank(p.price)}</span></button>`;
          }).join('')}</div>`;
    } else if (store.solverRulePill === 'club') {
      const clubs = [...new Set([...store.projectionsById.values()].map(p => String(p.team_short || '').toUpperCase()).filter(Boolean))].sort();
      ruleSub = `<div class="gg-card-sub">Click clubs to exclude from new buys</div>`
        + `<div class="gg-club-grid">${clubs.map(c => `<button type="button" class="gg-club-btn ${rl.avoidClubs.includes(c) ? 'is-avoid' : ''}" onclick="ggToggleAvoidClub('${escHtml(c)}')">${escHtml(c)}</button>`).join('')}</div>`;
    } else {
      ruleSub = `<div class="gg-card-sub">Check gameweeks where the solver must roll / keep free transfers</div>`
        + `<div class="gg-keep-grid">${gws.map(g => `<label class="gg-keep-item"><input type="checkbox" ${rl.keepFtsInGws.includes(g) ? 'checked' : ''} onchange="ggToggleKeepFt(${g},this.checked)"> GW${g}</label>`).join('')}</div>`;
    }

    const card3 = `<section class="gg-card">`
      + `<div class="gg-card-head"><h3 class="gg-card-title"><span class="gg-step-idx">03</span> Player &amp; Team Rules</h3><span class="gg-card-sub">${countActiveRules()} active</span></div>`
      + (ruleConflict ? `<div class="gg-conflict-msg">${escHtml(ruleConflict)}</div>` : '')
      + `<div class="gg-rules-pills">${pillsHtml}</div>`
      + `<div class="gg-rule-body">${ruleSub}</div>`
      + `</section>`;

    // CARD 4: Advanced Rules (collapsed by default)
    const card4 = `<section class="gg-card">`
      + `<button type="button" class="gg-card-head" style="background:none;border:none;padding:0;cursor:pointer;width:100%;text-align:left" onclick="ggToggleAdvanced()">`
      + `<span class="gg-card-title"><span class="gg-step-idx">04</span> Advanced Rules ${store.advancedOpen ? '▴' : '▾'}</span>`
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

    return cardHorizon + card1 + card2 + card3 + card4 + sticky + (store.solveResults?.plans?.length ? renderPendingApplyBanner() + renderSideRecommendationsCard() : '');
  }

  function renderModals() {
    // Running overlay uses #vxSolverOverlay directly in #planner (spinning logo + flute music + progress bar)
    if (store.solveRunning) return '';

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
          + `<div><div style="display:flex;justify-content:space-between;align-items:baseline;gap:6px"><strong style="font-size:15px">${escHtml(p.label)} · <span class="gg-num">${safeNum(p.netXpts, 0).toFixed(1)}</span> pts</strong>`
          + `<span class="gg-delta ${p.deltaVsBaseline >= 0 ? 'is-pos' : 'is-neg'}">${p.deltaVsBaseline >= 0 ? '+' : ''}${safeNum(p.deltaVsBaseline, 0).toFixed(1)}</span></div>`
          + `<div class="gg-card-sub">${escHtml(p.strategyTag || (p.rank === 1 ? 'Best Overall' : 'Alternative'))}</div></div>`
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
          + `<button type="button" class="gg-btn is-sm is-primary ${flashCls}" onclick="ggSavePlanToCurrent('${escHtml(p.planId)}')">Overwrite Current</button>`
          + `<button type="button" class="gg-btn is-sm" onclick="ggSavePlanAsNew('${escHtml(p.planId)}')">Save as New Draft</button>`
          + `</div></div></div>`;
      }).join('')}</div>`;
    } else {
      const p = plans.find(x => x.planId === tab) || plans[0];
      const rows = (p?.gameweeks || []).map(g => {
        const mv = (g.transfers || []).length
          ? g.transfers.map((m, mi) => `<div class="gg-move-line"><span class="gg-out">${escHtml(m.outName)}</span> (${escHtml(m.outClub)} · ${fmtBank(m.outPrice)}) → <span class="gg-in">${escHtml(m.inName)}</span> (${escHtml(m.inClub)} · ${fmtBank(m.inPrice)}) <button type="button" class="gg-arrow-btn" onclick="ggCloseModal();ggPromptApplyMove('${escHtml(p.planId)}',${g.gw},${mi})" title="Apply this transfer" aria-label="Apply transfer">→</button></div>`).join('')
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
        + `<button type="button" class="gg-btn is-primary" onclick="ggSavePlanToCurrent('${escHtml(p.planId)}')">Overwrite Current Draft</button>`
        + `<button type="button" class="gg-btn" onclick="ggSavePlanAsNew('${escHtml(p.planId)}')">Save as New Draft</button>`
        + `</div>`;
    }

    const statsSub = [
      `Baseline: ${safeNum(res.baselineNetXpts, 0).toFixed(1)} net pts`,
      res.pathsEvaluated ? `${res.pathsEvaluated.toLocaleString()} paths analyzed` : null,
      res.chipSchedulesTested > 1 ? `${res.chipSchedulesTested} chip schedules` : null,
      `${res.elapsedMs || 0}ms`,
    ].filter(Boolean).join(' · ');

    return `<div class="gg-modal-backdrop" role="dialog" aria-modal="true" aria-label="Transfer Plans" onclick="if(event.target===this)ggCloseModal()">`
      + `<div class="gg-modal">`
      + `<div class="gg-card-head"><div><h3 class="gg-card-title" style="font-size:18px">Transfer Plans (${plans.length}) · GW${res.horizon.startGw}–${res.horizon.endGw}</h3><div class="gg-card-sub">${escHtml(statsSub)}</div></div>`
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
    const flaggedCnt = store.squad.filter(p => Boolean(playerAvailabilityInfo(p).flag)).length;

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
      + `<button type="button" class="gg-avail-toggle ${flaggedCnt ? 'has-flags' : ''} ${store.availOpen ? 'active' : ''}" onclick="ggToggleAvailOpen()" title="Manage squad availability & manual xMins">xMins${flaggedCnt ? ` · ${flaggedCnt}` : ''}</button>`
      + `<button type="button" class="gg-refresh-btn" onclick="ggRefreshData()" title="Refresh squad & projections" aria-label="Refresh data">↻</button>`
      + `</div>`
      + rightBody
      + `</div></div>`
      + (store.solveError ? `<div class="gg-conflict-msg" role="alert">${escHtml(store.solveError)}</div>` : '')
      + renderModals()
      + `</div>`;

    if (activeId === 'ggRuleSearchInput' || activeId === 'ggSwapSearchInput' || activeId === 'ggAvailSearchInput') {
      const inp = document.getElementById(activeId);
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
  window.ggSetManualFt = (val) => {
    const ctxKey = `${store.teamId || 'draft'}:${store.startGw}`;
    if (String(val || '').toLowerCase() === 'auto') {
      try {
        localStorage.removeItem(FT_OVERRIDE_KEY);
        localStorage.removeItem('vortex_ft_override_context');
      } catch (_) {}
      syncStoreFromAppState();
      showToast('Free transfers synced to automatic calculation');
      renderGG();
      return;
    }
    const n = Math.max(0, Math.min(5, Math.round(safeNum(val, 1))));
    writeJson(FT_OVERRIDE_KEY, { key: ctxKey, ft: n });
    try {
      localStorage.setItem('vortex_ft_override_context', ctxKey);
      if (typeof window.PLANNER_FT_KEY === 'string') localStorage.setItem(window.PLANNER_FT_KEY, String(n));
      else localStorage.setItem('vortex_v9_planner_ft', String(n));
    } catch (_) {}
    if (window.state) window.state.plannerFreeTransfers = n;
    store.freeTransfers = n;
    store.ftManualActive = true;
    store.ftEstimated = false;
    store._memoKey = '';
    showToast(`Opening Free Transfers set to ${n}/5`);
    renderGG();
  };
  window.ggToggleAvailOpen = () => {
    store.availOpen = !store.availOpen;
    if (store.availOpen && store.activeTab !== 'planner') {
      store.activeTab = 'planner';
    }
    renderGG();
    if (store.availOpen && typeof document?.getElementById === 'function') {
      setTimeout(() => document.getElementById('ggAvailabilityCard')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 30);
    }
  };
  window.ggSetAvailShowAll = (flag) => {
    store.availShowAll = Boolean(flag);
    renderGG();
  };
  window.ggSetAvailFilter = (q) => {
    store.availFilterQ = String(q || '');
    renderGG();
  };
  window.ggSetXminsOverride = (pid, val) => {
    const id = String(safeNum(pid, 0));
    if (id === '0') return;
    const next = Object.assign({}, store.xminsOverrides || {});
    if (val === null || val === undefined || String(val).trim().toLowerCase() === 'auto' || String(val).trim() === '') {
      delete next[id];
      if (window.state?.overrides) delete window.state.overrides[id];
      showToast('xMins set to Auto');
    } else {
      const m = Math.max(0, Math.min(90, Math.round(safeNum(val, 90))));
      next[id] = m;
      if (window.state) {
        window.state.overrides = Object.assign({}, window.state.overrides || {}, { [id]: m });
      }
      showToast(`xMins override set to ${m} min`);
    }
    store.xminsOverrides = next;
    writeJson(XMINS_OVR_KEY, next);
    try {
      const legacy = readJson('vortex_v4_xmins', {});
      if (next[id] == null) delete legacy[id];
      else legacy[id] = next[id];
      writeJson('vortex_v4_xmins', legacy);
    } catch (_) {}
    store._memoKey = '';
    renderGG();
  };
  window.ggResetAllXminsOverrides = () => {
    store.xminsOverrides = {};
    writeJson(XMINS_OVR_KEY, {});
    try {
      if (window.state?.overrides) window.state.overrides = {};
      localStorage.removeItem('vortex_v4_xmins');
    } catch (_) {}
    store._memoKey = '';
    showToast('All xMins overrides cleared');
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
    } else if (mode === 'auto') {
      CHIP_ORDER.forEach(c => {
        if (!store.chipsUsedThisHalf.includes(c)) {
          store.solverConfig.chips[CHIP_META[c].key] = { status: 'auto', gw: null };
        }
      });
    } else if (mode === 'manual') {
      let offIdx = 0;
      CHIP_ORDER.forEach(c => {
        if (!store.chipsUsedThisHalf.includes(c)) {
          const cur = store.solverConfig.chips[CHIP_META[c].key];
          if (cur.status === 'off') {
            store.solverConfig.chips[CHIP_META[c].key] = {
              status: 'manual',
              gw: Math.min(store.startGw + store.horizonGws - 1, store.startGw + offIdx),
            };
            offIdx++;
          }
        }
      });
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

  // =====================================================================
  // SWEET FLUTE AMBIENT SYNTH + CENTERED SPINNING LOGO OVERLAY
  // Reuses existing #vxSolverOverlay styles and /assets/aistudio/logo_988005b6.png
  // =====================================================================
  const ggFluteAudio = (() => {
    let ctx = null;
    let masterGain = null;
    let muteGain = null;
    let timer = 0;
    let stopTimer = 0;
    let runToken = 0;
    let muted = false;
    let playing = false;

    // Gentle peaceful bamboo/concert flute pentatonic melody (D major / B minor feel)
    const MELODY = [
      587.33, 659.25, 739.99, 880.00, 739.99, 659.25, 587.33, 493.88,
      587.33, 739.99, 880.00, 987.77, 880.00, 739.99, 659.25, 587.33,
      493.88, 587.33, 659.25, 739.99, 659.25, 587.33, 493.88, 440.00,
    ];
    const DRONES = [146.83, 220.00, 196.00, 220.00];

    function ensureGraph() {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      if (!ctx) ctx = new AC();
      if (ctx.state === 'suspended') {
        try { ctx.resume(); } catch (_) {}
      }
      if (!masterGain) {
        muteGain = ctx.createGain();
        muteGain.gain.setValueAtTime(muted ? 0.0001 : 1.0, ctx.currentTime);
        muteGain.connect(ctx.destination);
        masterGain = ctx.createGain();
        masterGain.gain.setValueAtTime(0.0001, ctx.currentTime);
        masterGain.connect(muteGain);
      }
      return ctx;
    }

    function playFluteNote(freq, startTime, dur, peak) {
      if (!ctx || !masterGain) return;
      try {
        // Warm flute fundamental + soft 2nd harmonic + gentle vibrato LFO
        const osc = ctx.createOscillator();
        const over = ctx.createOscillator();
        const lfo = ctx.createOscillator();
        const lfoGain = ctx.createGain();
        const lp = ctx.createBiquadFilter();
        const g = ctx.createGain();

        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, startTime);
        over.type = 'triangle';
        over.frequency.setValueAtTime(freq * 2, startTime);

        lfo.type = 'sine';
        lfo.frequency.setValueAtTime(5.1, startTime);
        lfoGain.gain.setValueAtTime(freq * 0.007, startTime);
        lfo.connect(lfoGain);
        lfoGain.connect(osc.frequency);

        const overGain = ctx.createGain();
        overGain.gain.setValueAtTime(0.11, startTime);
        over.connect(overGain);

        lp.type = 'lowpass';
        lp.frequency.setValueAtTime(2100, startTime);
        lp.Q.setValueAtTime(0.6, startTime);

        g.gain.setValueAtTime(0.0001, startTime);
        g.gain.linearRampToValueAtTime(peak, startTime + Math.min(0.14, dur * 0.25));
        g.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);

        osc.connect(lp);
        overGain.connect(lp);
        lp.connect(g);
        g.connect(masterGain);

        osc.start(startTime);
        over.start(startTime);
        lfo.start(startTime);
        osc.stop(startTime + dur + 0.06);
        over.stop(startTime + dur + 0.06);
        lfo.stop(startTime + dur + 0.06);
      } catch (_) {}
    }

    function playDrone(freq, startTime, dur) {
      if (!ctx || !masterGain) return;
      try {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, startTime);
        g.gain.setValueAtTime(0.0001, startTime);
        g.gain.linearRampToValueAtTime(0.06, startTime + 0.45);
        g.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);
        osc.connect(g);
        g.connect(masterGain);
        osc.start(startTime);
        osc.stop(startTime + dur + 0.08);
      } catch (_) {}
    }

    function startSync() {
      clearTimeout(stopTimer);
      clearInterval(timer);
      const token = ++runToken;
      const ac = ensureGraph();
      if (!ac) return;
      playing = true;
      const now = ac.currentTime;
      masterGain.gain.cancelScheduledValues(now);
      masterGain.gain.setValueAtTime(0.0001, now);
      masterGain.gain.linearRampToValueAtTime(0.28, now + 0.55);

      let step = 0;
      const stepMs = 460;
      const tick = () => {
        if (!playing || token !== runToken || !ctx) return;
        const t0 = ctx.currentTime + 0.02;
        if (step % 6 === 0) {
          playDrone(DRONES[(step / 6) % DRONES.length | 0], t0, (stepMs * 6) / 1000);
        }
        const hz = MELODY[step % MELODY.length];
        playFluteNote(hz, t0, (stepMs * 1.45) / 1000, step % 4 === 0 ? 0.14 : 0.10);
        step++;
      };
      tick();
      timer = setInterval(tick, stepMs);
    }

    function fadeOut(ms = 750) {
      if (!playing) return;
      const token = runToken;
      clearInterval(timer);
      timer = 0;
      if (!ctx || !masterGain) { playing = false; return; }
      const now = ctx.currentTime;
      try {
        masterGain.gain.cancelScheduledValues(now);
        masterGain.gain.setValueAtTime(Math.max(0.0001, masterGain.gain.value), now);
        masterGain.gain.linearRampToValueAtTime(0.0001, now + Math.max(0.15, ms / 1000));
      } catch (_) {}
      clearTimeout(stopTimer);
      stopTimer = setTimeout(() => {
        if (token !== runToken) return;
        playing = false;
        try { if (ctx && ctx.state === 'running') ctx.suspend().catch(() => {}); } catch (_) {}
      }, ms + 60);
    }

    function stopNow() {
      runToken++;
      clearInterval(timer);
      clearTimeout(stopTimer);
      timer = 0;
      playing = false;
      if (ctx && masterGain) {
        try {
          const now = ctx.currentTime;
          masterGain.gain.cancelScheduledValues(now);
          masterGain.gain.setValueAtTime(0.0001, now);
          if (ctx.state === 'running') ctx.suspend().catch(() => {});
        } catch (_) {}
      }
    }

    function toggleMute() {
      muted = !muted;
      if (ctx && muteGain) {
        const now = ctx.currentTime;
        muteGain.gain.cancelScheduledValues(now);
        muteGain.gain.setTargetAtTime(muted ? 0.0001 : 1.0, now, 0.05);
      }
      return muted;
    }

    return { startSync, fadeOut, stopNow, toggleMute, isMuted: () => muted };
  })();

  const ggSolverOverlay = (() => {
    const MUTE_ON = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>';
    const MUTE_OFF = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>';
    let el = null;
    let rafId = 0;
    let currentPct = 1;
    let startTs = 0;
    let active = false;
    let seq = 0;

    function syncMute() {
      if (!el) return;
      const b = el.querySelector('.vx-solver-mute');
      if (!b) return;
      const m = ggFluteAudio.isMuted();
      b.setAttribute('aria-pressed', m ? 'true' : 'false');
      b.innerHTML = m ? MUTE_OFF : MUTE_ON;
    }

    function ensureEl() {
      const root = document.getElementById('planner');
      if (!root) return null;
      if (el && el.parentElement === root) return el;
      const node = document.getElementById('vxSolverOverlay') || document.createElement('div');
      node.id = 'vxSolverOverlay';
      node.className = 'vx-solver-overlay';
      node.setAttribute('role', 'dialog');
      node.setAttribute('aria-modal', 'true');
      node.setAttribute('aria-label', 'Deep Analysis running');
      node.innerHTML = `<div class="vx-solver-sticky">`
        + `<button type="button" class="vx-solver-mute" aria-pressed="false" aria-label="Mute flute music" title="Mute / Unmute flute music">${MUTE_ON}</button>`
        + `<div class="vx-solver-stage">`
        + `<div class="vx-solver-orbit" aria-hidden="true">`
        + `<span class="vx-solver-halo"></span>`
        + `<span class="vx-solver-ring is-r3"></span>`
        + `<span class="vx-solver-ring is-r2"></span>`
        + `<span class="vx-solver-ring is-r1"></span>`
        + `<div class="vx-solver-emblem"><img src="/assets/aistudio/logo_988005b6.png" onerror="this.onerror=null;this.src='/logo.png'" alt="FPL VORTEX"></div>`
        + `</div>`
        + `<div class="vx-solver-progress-box">`
        + `<div class="vx-solver-pct" aria-live="polite">1%</div>`
        + `<div class="gg-overlay-status">Deep analyzing squad, fixtures &amp; chip timing…</div>`
        + `<div class="vx-solver-bar-track"><div class="vx-solver-bar-fill"></div></div>`
        + `<button type="button" class="gg-btn is-sm is-danger gg-overlay-cancel" onclick="ggCancelSolver()">Cancel</button>`
        + `</div></div></div>`;
      const mb = node.querySelector('.vx-solver-mute');
      mb.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); ggFluteAudio.toggleMute(); syncMute(); });
      if (node.parentElement !== root) root.appendChild(node);
      el = node;
      return el;
    }

    function paint(pct, label) {
      if (!el) return;
      const c = Math.max(1, Math.min(100, Math.round(pct)));
      currentPct = c;
      const pEl = el.querySelector('.vx-solver-pct');
      const fEl = el.querySelector('.vx-solver-bar-fill');
      const sEl = el.querySelector('.gg-overlay-status');
      if (pEl && !pEl.classList.contains('is-done')) pEl.textContent = c + '%';
      if (fEl) fEl.style.width = c + '%';
      if (sEl && label) sEl.textContent = label;
    }

    function begin(statusText) {
      const root = document.getElementById('planner');
      if (!root) return;
      const mySeq = ++seq;
      active = true;
      cancelAnimationFrame(rafId);
      const node = ensureEl();
      if (!node) return;
      root.classList.add('is-solver-locked');
      node.classList.remove('is-exiting', 'is-done');
      const pEl = node.querySelector('.vx-solver-pct');
      if (pEl) { pEl.classList.remove('is-done'); pEl.textContent = '1%'; }
      syncMute();
      startTs = performance.now();
      paint(1, statusText || `Deep analyzing ${store.horizonGws} GWs & building 5 plans…`);
      const step = (now) => {
        if (!active || mySeq !== seq) return;
        const sec = Math.max(0, (now - startTs) / 1000);
        let pct = 1;
        if (sec < 1.0) pct = 1 + (sec / 1.0) * 32;
        else if (sec < 3.0) pct = 33 + ((sec - 1.0) / 2.0) * 42;
        else pct = 75 + 20 * (1 - Math.exp(-(sec - 3.0) / 5.0));
        if (pct > currentPct) paint(Math.min(96, pct));
        rafId = requestAnimationFrame(step);
      };
      rafId = requestAnimationFrame(step);
    }

    function finish() {
      if (!active || !el) return Promise.resolve();
      const mySeq = seq;
      cancelAnimationFrame(rafId);
      const waitMin = Math.max(0, 1250 - (performance.now() - startTs));
      return new Promise((resolve) => {
        setTimeout(() => {
          if (mySeq !== seq || !el) return resolve();
          paint(100, 'Top 5 distinct legal plans ready');
          el.classList.add('is-done');
          const pEl = el.querySelector('.vx-solver-pct');
          if (pEl) { pEl.classList.add('is-done'); pEl.textContent = 'VORTEX SOLVER DONE'; }
          ggFluteAudio.fadeOut(850);
          setTimeout(() => {
            if (mySeq !== seq || !el) return resolve();
            el.classList.add('is-exiting');
            setTimeout(() => {
              if (mySeq !== seq) return resolve();
              cleanup();
              resolve();
            }, 240);
          }, 680);
        }, waitMin);
      });
    }

    function cleanup() {
      active = false;
      seq++;
      cancelAnimationFrame(rafId);
      const root = document.getElementById('planner');
      if (root) root.classList.remove('is-solver-locked');
      if (el) { el.remove(); el = null; }
    }

    return { begin, finish, cleanup, setStatus: (txt) => paint(currentPct, txt) };
  })();

  // Planner helper handlers (arrow actions, overwrite/new prompt, manual chip, manual swap)
  window.ggSetSideRecTab = (id) => { store.sideRecTab = id; renderGG(); };
  window.ggOpenResultsModal = () => { store.modalOpen = true; store.modalTab = 'compare'; renderGG(); };
  window.ggSetDraftChip = (gw, code) => {
    const d = ensureEditableDraft();
    d.chips = d.chips || {};
    if (code) {
      if (store.chipsUsedThisHalf.includes(code)) return showToast(`${code} already used this half`);
      // Prevent duplicate chip in two GWs inside same draft
      for (const [k, v] of Object.entries(d.chips)) {
        if (v === code && Number(k) !== Number(gw)) delete d.chips[k];
      }
      d.chips[gw] = code;
      showToast(`${code} planned for GW${gw}`);
    } else {
      delete d.chips[gw];
      showToast(`Chip cleared for GW${gw}`);
    }
    store.unsavedDraftIds[d.id] = true;
    persistDrafts();
    renderGG();
  };

  window.ggPromptApplyMove = (planId, gw, moveIdx) => {
    const p = (store.solveResults?.plans || []).find(x => x.planId === planId);
    const g = p?.gameweeks?.find(x => Number(x.gw) === Number(gw));
    const mv = g?.transfers?.[moveIdx];
    if (!mv) return;
    store.pendingApply = {
      kind: 'move',
      gw: Number(gw),
      move: mv,
      label: `GW${gw}: ${mv.outName} → ${mv.inName}`,
    };
    renderGG();
  };
  window.ggPromptApplyGw = (planId, gw) => {
    const p = (store.solveResults?.plans || []).find(x => x.planId === planId);
    const g = p?.gameweeks?.find(x => Number(x.gw) === Number(gw));
    if (!g) return;
    store.pendingApply = {
      kind: 'gw',
      gw: Number(gw),
      gwData: g,
      label: `GW${gw} (${(g.transfers || []).length} transfer${(g.transfers || []).length === 1 ? '' : 's'})`,
    };
    renderGG();
  };
  window.ggOpenSwapPicker = (gwIdx) => { store.swapTarget = { gwIdx, outId: 0 }; store.swapQ = ''; renderGG(); };
  window.ggPickSwapOut = (outId) => { if (store.swapTarget) { store.swapTarget.outId = outId; store.swapQ = ''; renderGG(); } };
  window.ggBackSwapOut = () => { if (store.swapTarget) { store.swapTarget.outId = 0; store.swapQ = ''; renderGG(); } };
  window.ggCloseSwapPicker = () => { store.swapTarget = null; store.swapQ = ''; renderGG(); };
  window.ggSetSwapSearch = (v) => { store.swapQ = v; renderGG(); };
  window.ggPromptManualSwap = (gw, outId, inId) => {
    const outP = playerById(outId);
    const inP = playerById(inId);
    if (!outP || !inP) return;
    store.pendingApply = {
      kind: 'move',
      gw: Number(gw),
      move: {
        outPlayerId: outP.id, outName: outP.name, outClub: outP.team_short, outPrice: safeNum(outP.sellPrice ?? outP.price, 4.5),
        inPlayerId: inP.id, inName: inP.name, inClub: inP.team_short, inPrice: safeNum(inP.price, 4.5),
      },
      label: `GW${gw}: ${outP.name} → ${inP.name}`,
    };
    store.swapTarget = null;
    store.swapQ = '';
    renderGG();
  };
  window.ggCancelPendingApply = () => { store.pendingApply = null; renderGG(); };
  window.ggConfirmPendingApply = (mode) => {
    const pa = store.pendingApply;
    if (!pa) return;
    let d;
    if (mode === 'new') {
      const id = 'draft_' + Date.now();
      const name = `Draft ${store.savedDrafts.length + 1} (${pa.label.slice(0, 18)})`;
      d = { id, name, transfersByGw: {}, chips: {}, lineupByGw: {} };
      store.savedDrafts.push(d);
      store.activeDraftId = id;
    } else {
      d = ensureEditableDraft();
    }
    d.transfersByGw = d.transfersByGw || {};
    if (pa.kind === 'move' && pa.move) {
      d.transfersByGw[pa.gw] = [...(d.transfersByGw[pa.gw] || []), pa.move];
    } else if (pa.kind === 'gw' && pa.gwData) {
      d.transfersByGw[pa.gw] = JSON.parse(JSON.stringify(pa.gwData.transfers || []));
      if (pa.gwData.chip) {
        d.chips = d.chips || {};
        d.chips[pa.gw] = pa.gwData.chip;
      }
    }
    store.pendingApply = null;
    store.previewPlan = null;
    store.unsavedDraftIds[d.id] = false;
    persistDrafts();
    const targetIdx = Math.max(0, Math.min(store.horizonGws - 1, pa.gw - store.startGw));
    store.selectedGwIdx = targetIdx;
    showToast(`✓ Applied to ${d.name}`);
    renderGG();
  };

  // Quick real deep analysis triggered from Planner ("Analyze My Team" / arrow)
  window.ggAnalyzeCurrentTeam = () => {
    if (store.horizonGws < 5) {
      store.horizonGws = 5;
      try { localStorage.setItem(HORIZON_KEY, '5'); } catch (_) {}
    }
    window.ggRunSolver(true);
  };

  // Async non-blocking POST /api/solver/run with spinning logo + sweet flute music + AbortController
  window.ggRunSolver = async (fromPlanner = false) => {
    const chipConf = getChipConflict();
    const ruleConf = getRuleConflict();
    if (chipConf || ruleConf) {
      store.solveError = chipConf || ruleConf;
      renderGG();
      return;
    }
    // Start sweet flute music & centered spinning logo SYNCHRONOUSLY in click gesture
    ggFluteAudio.startSync();
    ggSolverOverlay.begin(`Deep analyzing ${store.horizonGws} GWs & building 5 legal plans…`);

    store.solveError = '';
    store.solveRunning = true;
    const ctrl = new AbortController();
    store.solveAbort = ctrl;

    const t1 = setTimeout(() => {
      if (store.solveRunning) ggSolverOverlay.setStatus('Testing transfers, pairs, triples & chip timings…');
    }, 550);
    const t2 = setTimeout(() => {
      if (store.solveRunning) ggSolverOverlay.setStatus('Ranking top 5 distinct legal plans…');
    }, 1100);

    try {
      const body = {
        teamId: store.teamId,
        baseDraftId: store.activeDraftId,
        startGw: store.startGw,
        horizonGws: store.horizonGws,
        numPlans: 5,
        depth: 'deep',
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
        xminsOverrides: store.xminsOverrides || {},
        gwDeadlines: getGwDeadlinesMap(),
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
      await ggSolverOverlay.finish();
      store.solveResults = data;
      store.sideRecTab = data?.plans?.[0]?.planId || 'plan_1';
      store.modalOpen = !fromPlanner;
      store.modalTab = 'compare';
    } catch (e) {
      ggFluteAudio.stopNow();
      ggSolverOverlay.cleanup();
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
    ggFluteAudio.stopNow();
    ggSolverOverlay.cleanup();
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
    ctx.fillStyle = '#0b101d';
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.fillStyle = '#f5c451';
    ctx.font = 'bold 24px system-ui, sans-serif';
    ctx.fillText(`FPL VORTEX — ${p.label} (${safeNum(p.netXpts, 0).toFixed(1)} net pts)`, 32, 48);
    ctx.fillStyle = '#94a3b8';
    ctx.font = '14px system-ui, sans-serif';
    ctx.fillText(`Transfers: ${p.totalTransfers} · Hits: ${p.totalHits} · End ITB: ${fmtBank(p.endingBank)}`, 32, 74);
    (p.gameweeks || []).forEach((g, i) => {
      const y = 116 + i * 44;
      ctx.fillStyle = '#141d30';
      ctx.fillRect(32, y - 24, c.width - 64, 34);
      ctx.fillStyle = '#f8fafc';
      ctx.font = 'bold 14px system-ui, sans-serif';
      ctx.fillText(`GW${g.gw}${g.chip ? ' [' + g.chip + ']' : ''}`, 46, y - 2);
      ctx.font = '13px system-ui, sans-serif';
      const mv = (g.transfers || []).length ? g.transfers.map(m => `${m.outName} → ${m.inName}`).join(', ') : 'ROLL FT';
      ctx.fillText(mv, 150, y - 2);
      ctx.fillStyle = '#f5c451';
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
  window.__vxTaskGgTest = {
    computeWeekFt,
    replayDraftWeeks,
    getActiveDisplayWeek,
    syncStoreFromAppState,
    renderTopBar,
    renderPlannerTab,
    renderSolverTab,
    renderSwapPickerCard,
    renderAvailabilitySection,
    parseReturnSignal,
    computeHorizonAvailability,
    playerAvailabilityInfo,
    ggSetXminsOverride: (...args) => window.ggSetXminsOverride(...args),
    ggResetAllXminsOverrides: () => window.ggResetAllXminsOverrides(),
    store,
  };

  // Close menus on outside click
  document.addEventListener('click', () => {
    if (store.draftMenuOpenId) {
      store.draftMenuOpenId = null;
      renderGG();
    }
  });
})();
