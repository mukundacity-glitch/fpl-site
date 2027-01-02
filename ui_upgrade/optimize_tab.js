/* ==========================================================================
   VORTEX OPTIMIZE TAB (#planner) — 10-GW SPLIT PLANNER WORKSPACE
   Strictly scoped to #planner; leaves Home, Plan, and Fixture tabs untouched.
   ========================================================================== */
(() => {
  'use strict';

  const OPT_DRAFTS_KEY = 'vortex_opt_saved_drafts_v2';
  const OPT_CHIPS_KEY = 'vortex_opt_chip_plan_v1';
  const OPT_SOLVER_KEY = 'vortex_opt_solver_cfg_v1';
  const OPT_BLEND_KEY = 'vortex_opt_blend_v1';

  const CHIP_LABELS = {
    WC: 'Wildcard',
    FH: 'Free Hit',
    BB: 'Bench Boost',
    TC: 'Triple Captain',
  };

  const DRAFT_ACCENTS = ['#F43F5E', '#38BDF8', '#10B981', '#F59E0B', '#A855F7', '#EC4899'];

  function optEsc(v) {
    return typeof esc === 'function'
      ? esc(v)
      : String(v ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
  }
  const optStatusIcon = p => (typeof window.vxStatusIcon === 'function' ? window.vxStatusIcon(p) : '');
  const optStatusCard = p => (typeof window.vxStatusIcon === 'function' ? window.vxStatusIcon(p, 'is-card') : '');

  function optCalcSellingPrice(purchaseTenths, currentTenths) {
    const cur = Number(currentTenths);
    const buy = Number(purchaseTenths);
    if (!Number.isFinite(cur) || cur <= 0) return 0;
    const curI = Math.round(cur);
    if (!Number.isFinite(buy) || buy <= 0) return curI;
    const buyI = Math.round(buy);
    if (curI <= buyI) return curI;
    return buyI + Math.floor((curI - buyI) / 2);
  }
  function optSellingPrice(p) {
    if (!p) return 0;
    const sp = p.selling_price_tenths;
    if (sp != null && sp !== '' && Number.isFinite(Number(sp)) && Number(sp) > 0) {
      return Math.max(1, Math.round(Number(sp)));
    }
    const cur = Number(p.price_tenths ?? p.now_cost ?? 0);
    const buy = p.purchase_price_tenths;
    if (buy != null && buy !== '' && Number.isFinite(Number(buy)) && Number(buy) > 0 && cur > 0) {
      return Math.max(1, optCalcSellingPrice(buy, cur));
    }
    return Math.max(0, Math.round(cur || 0));
  }
  window.optCalcSellingPrice = optCalcSellingPrice;
  window.optSellingPrice = optSellingPrice;

  function vxStepFT(ftBefore, transfersCount = 0, chip = '') {
    if (typeof window.tpStepFT === 'function' && window.tpStepFT !== vxStepFT) {
      return window.tpStepFT(ftBefore, transfersCount, chip);
    }
    const ftB = Math.max(0, Math.min(5, Number.isFinite(+ftBefore) ? Math.round(+ftBefore) : 1));
    const n = Math.max(0, Math.round(+transfersCount || 0));
    const c = String(chip || '').trim().toLowerCase();
    const isFree = c === 'wc' || c === 'wildcard' || c === 'fh' || c === 'freehit';
    if (isFree) {
      return { ftBefore: ftB, transfersUsed: n, hits: 0, remainingFree: ftB, ftAfter: ftB, isFreeChip: true };
    }
    const hits = Math.max(0, n - ftB);
    const rem = Math.max(0, ftB - n);
    const ftAfter = Math.min(5, rem + 1);
    return { ftBefore: ftB, transfersUsed: n, hits, remainingFree: rem, ftAfter, isFreeChip: false };
  }
  if (typeof window.tpStepFT !== 'function') window.tpStepFT = vxStepFT;

  function optOverrideCtxKey() {
    return `${String(window.state?.managerId || 'draft')}:${String(window.state?.teamStateGW || window.state?.gw || '')}`;
  }

  function isManualFtOverride() {
    try {
      return localStorage.getItem('vortex_ft_override_context') === optOverrideCtxKey();
    } catch (_) {
      return false;
    }
  }

  function activeStartingFT(solverOnly=false) {
    if (!isManualFtOverride()) {
      const rem = Number(window.state?.freeTransfersRemaining);
      if ((!solverOnly || window.state?.freeTransfersRemaining != null && window.state?.freeTransfersRemaining !== "") && Number.isInteger(rem) && rem >= 0 && rem <= 5) return rem;
    }
    if (typeof plannerWallet === 'function') {
      const w = plannerWallet();
      if (w && Number.isFinite(+w.ft)) return Math.max(0, Math.min(5, Math.round(+w.ft)));
    }
    try {
      const key = typeof PLANNER_FT_KEY !== 'undefined' ? PLANNER_FT_KEY : 'vortex_v9_planner_ft';
      const raw = localStorage.getItem(key);
      if (raw !== null && raw !== '' && Number.isFinite(+raw)) {
        return Math.max(0, Math.min(5, Math.round(+raw)));
      }
    } catch (_) {}
    const hn = Number(window.state?.home_next_ft);
    if (Number.isInteger(hn) && hn >= 0 && hn <= 5) return hn;
    return 1;
  }

  function isFtEstimated() {
    if (isManualFtOverride()) return false;
    if (window.state?.freeTransfersEstimated === true || window.state?.ftEstimated === true) return true;
    return window.state?.teamPlanner?.data?.ft_estimated === true;
  }

  function optManualXm(id) {
    const ov = window.state?.overrides;
    if (!ov || id == null) return null;
    const raw = ov[String(id)];
    if (raw == null || raw === '' || !Number.isFinite(Number(raw))) return null;
    return Math.max(0, Math.min(90, Math.round(Number(raw))));
  }

  function optPlayerXm(p, wi = 0) {
    if (!p) return null;
    const manual = optManualXm(p.id);
    if (manual !== null) return manual;
    const wk = (p.weeks || [])[wi];
    if (wk && wk.xmins != null && Number.isFinite(Number(wk.xmins))) {
      return Math.max(0, Math.round(Number(wk.xmins)));
    }
    if (p.xmins != null && Number.isFinite(Number(p.xmins))) {
      return Math.max(0, Math.round(Number(p.xmins)));
    }
    return null;
  }

  function optAvailInfo(p, wi = 0) {
    if (!p) return null;
    const manual = optManualXm(p.id);
    const wk = (p.weeks || [])[wi] || {};
    const av = p.availability || null;
    const st = String(p.status || av?.status || 'a').toLowerCase();
    const ch = p.chance ?? av?.chance ?? null;
    const chNum = (ch !== null && ch !== '' && Number.isFinite(Number(ch))) ? Number(ch) : null;
    const af = (wk.availability_factor != null && Number.isFinite(Number(wk.availability_factor)))
      ? Number(wk.availability_factor)
      : null;
    const xm = optPlayerXm(p, wi);
    const yc = +(p.yellow_cards || 0);
    const retGw = av?.return_gw;
    const news = String(p.news || av?.note || '').trim();
    if (manual !== null) {
      return {
        kind: 'ovr',
        short: `OVR ${manual}'`,
        label: `OVR ${manual}m`,
        title: `Manual xMins override: ${manual}'${news ? ` · ${news}` : ''}`,
      };
    }
    if (st === 's' || (af === 0 && av?.source === 'suspension')) {
      const retTxt = retGw ? ` · GW${retGw}` : '';
      return {
        kind: 'out',
        short: `SUSP${retTxt}`,
        label: retGw ? `SUSP → GW${retGw}` : 'SUSP',
        title: news || 'Suspended',
      };
    }
    if (st === 'i' || st === 'u' || st === 'n' || chNum === 0 || (af !== null && af <= 0.0)) {
      const retTxt = retGw ? ` · GW${retGw}` : '';
      return {
        kind: 'out',
        short: `OUT${retTxt}`,
        label: retGw ? `INJ → GW${retGw}` : (av?.source === 'season_out' ? 'SEASON OUT' : 'INJ / OUT'),
        title: news || 'Injured / unavailable',
      };
    }
    if (st === 'd' || (chNum !== null && chNum < 100) || (af !== null && af < 0.99)) {
      const pct = af !== null ? Math.round(af * 100) : (chNum !== null ? Math.round(chNum) : 50);
      return {
        kind: 'doubt',
        short: `${pct}%`,
        label: av?.source === 'recovery_curve' && wi > 0 ? `CURVE ${pct}%` : `${pct}%`,
        title: news || `${pct}% availability (${wk.availability_source || av?.source || 'flag'})`,
      };
    }
    if (yc === 4) {
      return {
        kind: 'doubt',
        short: '4 YC',
        label: '4 YC',
        title: '4 yellow cards (1 away from suspension)',
      };
    }
    if (xm !== null && xm < 65) {
      return {
        kind: 'low',
        short: `${xm}'`,
        label: `LOW xM ${xm}'`,
        title: `Projected ${xm}' minutes`,
      };
    }
    return null;
  }

  function optAvailBadgeHtml(p, wi = 0, { compact = false } = {}) {
    if (window.VX_UI_GG2 === false) return '';
    const info = optAvailInfo(p, wi);
    if (!info) return '';
    const txt = compact ? info.short : info.label;
    return `<span class="tp-avail-flag is-${info.kind}" title="${optEsc(info.title)}">${optEsc(txt)}</span>`;
  }

  function optEstimateWeekXptsForXm(pl, w, nextXm) {
    const hasFix = (w?.fixtures || []).length > 0;
    if (!hasFix || nextXm <= 0) return 0;
    const baseXm = Number(w.xmins ?? pl?._orig_xmins ?? pl?.xmins ?? 0);
    const baseXp = Number(w.xpts || 0);
    const af = (w.availability_factor != null && Number.isFinite(Number(w.availability_factor)))
      ? Number(w.availability_factor)
      : null;
    if (baseXp > 0 && baseXm > 0) {
      let ratePerMin = baseXp / baseXm;
      if (af !== null && af > 0.05 && af < 0.99 && baseXm < 70) {
        ratePerMin = (baseXp / af) / Math.max(60, Math.min(90, baseXm / af));
      }
      return Number(Math.min(18, nextXm * ratePerMin).toFixed(2));
    }
    const origWeeks = pl?._orig_weeks || pl?.weeks || [];
    const healthyWk = origWeeks.find(ow => Number(ow?.xpts || 0) > 0 && Number(ow?.xmins || 0) >= 45);
    if (healthyWk) {
      const rate = Number(healthyWk.xpts) / Math.max(45, Number(healthyWk.xmins));
      const fMult = Math.max(1, (w.fixtures || []).length);
      return Number(Math.min(18, nextXm * rate * fMult).toFixed(2));
    }
    const fallbackXp = Number(pl?.original_xpts || pl?.ep_next || pl?.form || 0);
    if (fallbackXp > 0) {
      return Number(Math.min(15, (nextXm / 80.0) * fallbackXp).toFixed(2));
    }
    return 0;
  }

  function optSyncLocalPlayerXmins(pid, targetXm) {
    const t = state.teamPlanner;
    if (!t?.data) return;
    const scaleWeeks = (pl) => {
      if (!pl || +pl.id !== +pid || !Array.isArray(pl.weeks)) return;
      if (!pl._orig_weeks) {
        pl._orig_weeks = tpClone(pl.weeks);
        pl._orig_xmins = pl.xmins;
        pl._orig_next_xpts = pl.next_xpts;
        pl._orig_horizon_xpts = pl.horizon_xpts;
      }
      if (targetXm == null) {
        pl.weeks = tpClone(pl._orig_weeks);
        pl.xmins = pl._orig_xmins;
        pl.next_xpts = pl._orig_next_xpts;
        pl.horizon_xpts = pl._orig_horizon_xpts;
        delete pl.manual_xmins;
        return;
      }
      const nextXm = Math.max(0, Math.min(90, Math.round(Number(targetXm))));
      pl.manual_xmins = nextXm;
      pl.xmins = nextXm;
      pl.weeks = pl._orig_weeks.map((w) => {
        const hasFix = (w.fixtures || []).length > 0;
        if (!hasFix) return { ...w, xmins: 0, xpts: 0, availability_factor: 0 };
        const nextXp = optEstimateWeekXptsForXm(pl, w, nextXm);
        return {
          ...w,
          xmins: nextXm,
          xpts: nextXp,
          availability_factor: Number((nextXm / 90.0).toFixed(3)),
          availability_source: 'manual_override',
        };
      });
      pl.next_xpts = pl.weeks[0]?.xpts ?? 0;
      pl.horizon_xpts = Number(pl.weeks.reduce((a, w) => a + (+w.xpts || 0), 0).toFixed(2));
    };
    (t.data.candidates || []).forEach(scaleWeeks);
    (t.data.paths || []).forEach(pa => {
      (pa.weeks || []).forEach(w => {
        (w.all_players || []).forEach(scaleWeeks);
        (w.starters || []).forEach(scaleWeeks);
        (w.bench || []).forEach(scaleWeeks);
        const by = Object.fromEntries((w.all_players || []).map(x => [+x.id, x]));
        const wiIdx = +w.wi || 0;
        const pts = x => +(x?.weeks?.[wiIdx]?.xpts || 0);
        w.base_xi = Number((w.starters || []).reduce((a, x) => a + pts(x), 0).toFixed(2));
        w.score = Number((w.base_xi + pts(by[+w.captain_id]) + (+w.autosub_ev || 0)).toFixed(2));
        w.score_net = Number((w.score - 4 * (+w.hits || 0)).toFixed(2));
      });
    });
  }
  window.optSyncLocalPlayerXmins = optSyncLocalPlayerXmins;

  function optState() {
    if (typeof state === 'object' && state && !window.state) window.state = state;
    if (!window.state) window.state = {};
    if (!state.tpOpt) {
      let savedChips = {};
      let savedSolver = {};
      let savedBlend = { model: 'canonical', weight: 100 };
      try { savedChips = JSON.parse(localStorage.getItem(OPT_CHIPS_KEY) || '{}') || {}; } catch (_) {}
      try { savedSolver = JSON.parse(localStorage.getItem(OPT_SOLVER_KEY) || '{}') || {}; } catch (_) {}
      try { savedBlend = Object.assign(savedBlend, JSON.parse(localStorage.getItem(OPT_BLEND_KEY) || '{}') || {}); } catch (_) {}
      state.tpOpt = {
        pitchView: 'pitch',       // 'pitch' | 'list'
        gwWinStart: 0,            // index of first visible GW in the 4-GW arrow window
        chipsOpen: false,
        ftPopOpen: false,
        chipPlan: savedChips,     // { WC: gw, FH: gw, BB: gw, TC: gw }
        activeDraftId: '',        // '' -> active route row, or saved draft id
        expandLower: false,
        pricesScope: 'team',      // 'team' | 'all'
        pricesQ: '',
        pricesPos: 'ALL',         // 'ALL' | 'GK' | 'DEF' | 'MID' | 'FWD'
        pricesDir: 'all',         // 'all' | 'rise' | 'fall'
        pricesFilterOpen: false,
        pricesSortKey: 'pressure', // '24h' | 'pressure' | 'outlook'
        pricesSortDir: -1,
        riskBaseline: 'field',    // 'field' | 'current'
        riskScope: 'gw',          // 'gw' | 'horizon'
        riskDiffSortDir: -1,      // -1 desc | 1 asc
        riskThreatSortDir: -1,    // -1 desc | 1 asc
        solveExpanded: {},        // { [pathId]: bool }
        solveTargetDraft: 'auto', // 'auto' | draftId | 'new'
        planSavedDraftMap: {},    // { [planId]: draftName }
        projPos: 'ALL',           // 'ALL' | 'GK' | 'DEF' | 'MID' | 'FWD'
        projPriceMax: 200,        // tenths
        projMetric: 'xpts',       // 'xpts' | 'per90' | 'xmins'
        solverTab: 'exclusions',  // 'exclusions' | 'hold' | 'sell' | 'avoid_team' | 'more'
        planModePreview: 'Normal', // Solver-only server-side strategy.
        solverLeagueId: null,
        solverLeagueDirectory: null,
        solverChipExplicit: false,
        solverHorizonSelection: null, // explicit Solver-only horizon override
        solverConstraintsOpen: false,
        solverSettingsOpen: false,
        forceGw: 0,
        forceOutId: 0,
        forceInId: 0,
        editFilter: 'all',        // 'all' | 'squad' | 'edited'
        blendModel: savedBlend.model || 'canonical',
        blendWeight: Number.isFinite(+savedBlend.weight) ? +savedBlend.weight : 100,
        fixtureMode: 'FDR',       // 'FDR' | 'XG' | 'CS'
        fixtureSort: 'avg',
        syncPlatform: 'desktop',  // 'desktop' | 'mobile'
        pasteModalOpen: false,
        pasteError: '',
        xminsModalId: 0,
        xminsModalVal: 0,
        projFlaggedOnly: false,
        pendingSolvePlanId: '',
        pendingSolveModalOpen: false,
      };
      if (!state.tpSolverCfg) {
        state.tpSolverCfg = Object.assign({
          solver_mode: 'ev',
          max_hits: 1,
          rank_mode: 'balanced',
          min_xmins: 55,
          horizon: 10,
          transfer_depth: 10,
          hit_value: 4,
          gamma: 0.90,
          disruption_prob: 0.15,
          ft_value: 1.75,
          bank_value: 0.10,
          max_bench_value: 0,
          use_calibration: false,
          locks: [],
          bans: [],
          force_sells: [],
          avoid_teams: [],
          forced_moves: [],
          banQ: '',
        }, savedSolver);
      }
    }
    return state.tpOpt;
  }

  function optSolverCfg() {
    optState();
    if (!state.tpSolverCfg) {
      state.tpSolverCfg = {
        solver_mode: 'ev', max_hits: 1, rank_mode: 'balanced', min_xmins: 55, horizon: 10,
        transfer_depth: 10, hit_value: 4, gamma: 0.90,
        disruption_prob: 0.15, ft_value: 1.75, bank_value: 0.10, max_bench_value: 0, use_calibration: false,
        locks: [], bans: [], force_sells: [], avoid_teams: [], forced_moves: [], banQ: '',
      };
    }
    const cfg = state.tpSolverCfg;
    if (!cfg.solver_mode) cfg.solver_mode = 'ev';
    if (!Array.isArray(cfg.locks)) cfg.locks = [];
    if (!Array.isArray(cfg.bans)) cfg.bans = [];
    if (!Array.isArray(cfg.force_sells)) cfg.force_sells = [];
    if (!Array.isArray(cfg.avoid_teams)) cfg.avoid_teams = [];
    if (!Array.isArray(cfg.forced_moves)) cfg.forced_moves = [];
    if (!Array.isArray(cfg.target_buys)) cfg.target_buys = [];
    if (cfg.transfer_depth == null) cfg.transfer_depth = cfg.horizon || 10;
    if (cfg.hit_value == null) cfg.hit_value = 4;
    if (cfg.gamma == null) cfg.gamma = 0.90;
    if (cfg.disruption_prob == null) cfg.disruption_prob = 0.15;
    if (cfg.ft_value == null) cfg.ft_value = 1.75;
    if (cfg.bank_value == null) cfg.bank_value = 0.10;
    if (cfg.max_bench_value == null) cfg.max_bench_value = 0;
    if (cfg.use_calibration == null) cfg.use_calibration = false;
    return cfg;
  }

  function saveSolverCfg() {
    try { localStorage.setItem(OPT_SOLVER_KEY, JSON.stringify(optSolverCfg())); } catch (_) {}
  }

  function saveChipPlan() {
    try { localStorage.setItem(OPT_CHIPS_KEY, JSON.stringify(optState().chipPlan || {})); } catch (_) {}
    syncActiveDraftSnapshot();
  }

  function getSavedDrafts() {
    try {
      const list = JSON.parse(localStorage.getItem(OPT_DRAFTS_KEY) || '[]');
      return Array.isArray(list) ? list : [];
    } catch (_) { return []; }
  }

  function putSavedDrafts(list) {
    try { localStorage.setItem(OPT_DRAFTS_KEY, JSON.stringify(list)); } catch (_) {}
  }

  function optCompactPathSnapshot(pathObj) {
    if (!pathObj) return null;
    const playerMap = {};
    const packP = (p) => {
      if (!p || !p.id) return 0;
      const pid = +p.id;
      if (!playerMap[pid]) {
        playerMap[pid] = {
          id: pid, name: p.name, first_name: p.first_name, second_name: p.second_name,
          team_id: p.team_id, team: p.team, team_short: p.team_short,
          position: p.position, element_type: p.element_type,
          price_tenths: p.price_tenths, purchase_price_tenths: p.purchase_price_tenths, selling_price_tenths: optSellingPrice(p) || p.selling_price_tenths,
          xmins: p.xmins, status: p.status, chance: p.chance,
          code: p.code, photo: p.photo, photo_urls: p.photo_urls, badge_urls: p.badge_urls,
          selected_by_percent: p.selected_by_percent, price_pressure: p.price_pressure,
          transfers_in_event: p.transfers_in_event, transfers_out_event: p.transfers_out_event,
          weeks: p.weeks,
        };
      }
      return pid;
    };
    const weeks = (pathObj.weeks || []).map(w => ({
      wi: w.wi, gw: w.gw, active_chip: w.active_chip || '',
      score: w.score, score_net: w.score_net, hits: w.hits || 0,
      ft_before: w.ft_before, ft_after: w.ft_after, bank: w.bank,
      transfers: tpClone(w.transfers || []),
      starter_ids: (w.starters || []).map(packP).filter(Boolean),
      bench_ids: (w.bench || []).map(packP).filter(Boolean),
      all_ids: (w.all_players || []).map(packP).filter(Boolean),
      captain_id: +w.captain_id || 0,
      vice_id: +w.vice_id || 0,
      base_xi: w.base_xi || 0,
      autosub_ev: w.autosub_ev || 0,
      bench_points: w.bench_points || 0,
      cum_vs_hold: w.cum_vs_hold,
      delta_baseline: w.delta_baseline,
    }));
    return {
      v: 2,
      id: pathObj.id,
      label: pathObj.label,
      plan_code: pathObj.plan_code,
      horizon_score: pathObj.horizon_score,
      decayed_objective: pathObj.decayed_objective,
      mc_gw1: pathObj.mc_gw1 || null,
      horizon_std: pathObj.horizon_std ?? null,
      playerMap,
      weeks,
    };
  }

  function optHydratePathSnapshot(snap) {
    if (!snap || !Array.isArray(snap.weeks)) return null;
    if (!snap.v && snap.weeks[0]?.all_players) return snap;
    const pmap = snap.playerMap || {};
    const byId = (id) => pmap[+id] || (typeof tpPlayerById === 'function' ? tpPlayerById(id) : null);
    return {
      ...snap,
      weeks: snap.weeks.map(w => ({
        ...w,
        starters: (w.starter_ids || []).map(byId).filter(Boolean),
        bench: (w.bench_ids || []).map(byId).filter(Boolean),
        all_players: (w.all_ids || []).map(byId).filter(Boolean),
      })),
    };
  }

  function activeDraftObj() {
    const o = optState();
    if (!o.activeDraftId) return null;
    return getSavedDrafts().find(d => d.id === o.activeDraftId) || null;
  }

  function resolveSelectedPath() {
    const t = state.teamPlanner;
    if (!t) return null;
    const d = activeDraftObj();
    if (d?.pathSnapshot) {
      const hydrated = optHydratePathSnapshot(d.pathSnapshot);
      if (hydrated) return hydrated;
    }
    const paths = t.data?.paths || [];
    return paths.find(x => x.id === t.selected) || paths[0] || null;
  }

  const origTpPath = window.tpPath;
  window.tpPath = function () {
    const resolved = resolveSelectedPath();
    if (resolved) return resolved;
    return typeof origTpPath === 'function' ? origTpPath() : null;
  };

  function syncActiveDraftSnapshot() {
    const o = optState();
    const t = state.teamPlanner;
    if (!o.activeDraftId || !t) return;
    const drafts = getSavedDrafts();
    const d = drafts.find(x => x.id === o.activeDraftId);
    if (!d) return;
    d.selected = t.selected;
    d.manual = tpClone(t.manual || {});
    d.chipPlan = tpClone(o.chipPlan || {});
    d.savedAt = Date.now();
    putSavedDrafts(drafts);
  }

  function chipBaseCode(code) {
    return String(code || '').toUpperCase().replace(/_2$/, '');
  }

  function getHalfForGw(gw) {
    const g = Number(gw) || 0;
    return g > 0 && g <= 19 ? 1 : 2;
  }

  function getGw19DeadlineLabel() {
    const ev = (window.state?.catalog?.events || []).find(e => +e.id === 19);
    const raw = ev?.deadline_time;
    if (raw) {
      const d = new Date(raw);
      if (!Number.isNaN(d.getTime())) {
        const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
        return `${d.getUTCDate()} ${months[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
      }
    }
    return '1 Jan 2027';
  }

  function getUsedChipMap() {
    if (typeof usedChipEvents === 'function') return usedChipEvents();
    const arr = Array.isArray(window.state?.history?.chips) ? window.state.history.chips : [];
    const map = { BB: [], TC: [], FH: [], WC: [] };
    for (const c of arr) {
      const n = String(c?.name || c?.chip || '').toLowerCase();
      const gw = Number(c?.event || c?.gw || 0);
      if (!gw) continue;
      if (n.includes('bboost') || n.includes('bench')) map.BB.push(gw);
      else if (n.includes('3xc') || n.includes('triple')) map.TC.push(gw);
      else if (n.includes('freehit') || n.includes('free')) map.FH.push(gw);
      else if (n.includes('wild')) map.WC.push(gw);
    }
    return map;
  }

  function getChipBlockedReason(code, gw, customPlan = null) {
    const base = chipBaseCode(code);
    const g = Number(gw) || 0;
    if (!g || !CHIP_LABELS[base]) return 'Invalid GW';
    if (g === 1 && (base === 'WC' || base === 'FH')) return 'Unavailable GW1';
    const usedMap = getUsedChipMap();
    const half = getHalfForGw(g);
    const usedHalfGw = (usedMap[base] || []).find(ug => getHalfForGw(ug) === half);
    if (usedHalfGw) return `Used GW${usedHalfGw}`;
    if (base === 'FH') {
      if ((usedMap.FH || []).some(ug => ug === g - 1)) {
        return `No consecutive FH (used GW${g - 1})`;
      }
      const plan = customPlan || optState().chipPlan || {};
      const adjScheduled = Object.entries(plan).find(([k, v]) => {
        const kb = chipBaseCode(k);
        const vg = Number(v) || 0;
        return kb === 'FH' && vg > 0 && vg !== g && Math.abs(vg - g) === 1;
      });
      if (adjScheduled) {
        return `No consecutive FH (GW${adjScheduled[1]} scheduled)`;
      }
    }
    return '';
  }

  function chipForGw(gw, customPlan = null) {
    const plan = customPlan || optState().chipPlan || {};
    for (const [rawCode, cgw] of Object.entries(plan)) {
      const code = chipBaseCode(rawCode);
      if (CHIP_LABELS[code] && +cgw === +gw) return code;
    }
    return '';
  }

  function activeChipCount() {
    const plan = optState().chipPlan || {};
    return Object.entries(plan).filter(([k, v]) => CHIP_LABELS[chipBaseCode(k)] && +v > 0).length;
  }

  function effectiveWeekWithChip(w, wi, customPlan = null) {
    if (!w) return null;
    const chip = w.active_chip || chipForGw(w.gw, customPlan);
    const ftSt = vxStepFT(w.ft_before, (w.transfers || []).length, chip);
    if (!chip || chip === w.active_chip) {
      return {
        ...w,
        active_chip: chip,
        ft_before: ftSt.ftBefore,
        ft_after: ftSt.ftAfter,
        hits: ftSt.hits,
        score_net: Number(((+w.score || 0) - 4 * ftSt.hits).toFixed(2)),
      };
    }
    let score = +w.score || 0;
    if (chip === 'BB') {
      const benchSum = (w.bench || []).reduce((acc, p) => acc + (+(p.weeks?.[wi]?.xpts) || 0), 0);
      score = (+w.base_xi || (w.starters || []).reduce((a, p) => a + (+(p.weeks?.[wi]?.xpts) || 0), 0))
        + (+(w.starters || []).find(p => +p.id === +w.captain_id)?.weeks?.[wi]?.xpts || 0)
        + benchSum;
    } else if (chip === 'TC') {
      const capXp = +(w.starters || []).find(p => +p.id === +w.captain_id)?.weeks?.[wi]?.xpts || 0;
      score += capXp;
    }
    return {
      ...w,
      active_chip: chip,
      ft_before: ftSt.ftBefore,
      ft_after: ftSt.ftAfter,
      hits: ftSt.hits,
      score: Number(score.toFixed(2)),
      score_net: Number((score - 4 * ftSt.hits).toFixed(2)),
    };
  }

  function computeWeekFromManual(rawW, wi, manualMap, routeId, customPlan, cascadeFtBefore = null) {
    if (!rawW) return null;
    const key = `${routeId}:${wi}`;
    const m = manualMap && manualMap[key];
    let wk = { ...rawW };
    if (cascadeFtBefore != null && m?.ft_before == null) {
      wk.ft_before = +cascadeFtBefore;
    }
    if (m) {
      const x = tpClone(wk);
      const all = m.players || x.all_players || [];
      const by = Object.fromEntries(all.map(p => [p.id, p]));
      x.all_players = all;
      x.starters = (m.starters || []).map(id => by[id]).filter(Boolean);
      x.bench = (m.bench || []).map(id => by[id]).filter(Boolean);
      x.captain_id = +m.captain_id || 0;
      x.vice_id = +m.vice_id || 0;
      x.bank = m.bank ?? x.bank;
      x.transfers = m.transfers ?? x.transfers;
      if (m.ft_before != null) x.ft_before = +m.ft_before;
      if (m.active_chip != null) x.active_chip = m.active_chip;
      const pts = p => +(p?.weeks?.[wi]?.xpts || 0);
      const baseXi = x.starters.reduce((a, p) => a + pts(p), 0);
      const capPts = pts(by[x.captain_id]);
      const autosubEv = +(m.autosub_ev ?? x.autosub_ev ?? 0);
      x.base_xi = Number(baseXi.toFixed(2));
      x.autosub_ev = autosubEv;
      x.score = Number((baseXi + capPts + autosubEv).toFixed(2));
      wk = x;
    }
    return effectiveWeekWithChip(wk, wi, customPlan);
  }

  function buildCascadedWeeks(basePath, manualMap, chipPlan, seedStartFt = null) {
    const rawWeeks = basePath?.weeks || [];
    const out = [];
    let rollingFt = seedStartFt;
    for (let wi = 0; wi < rawWeeks.length; wi++) {
      const rw = rawWeeks[wi];
      const m = manualMap?.[`${basePath.id}:${wi}`];
      const forcedFt = m?.ft_before != null ? +m.ft_before : rollingFt;
      const wk = computeWeekFromManual(rw, wi, manualMap, basePath.id, chipPlan, forcedFt);
      out.push(wk);
      rollingFt = wk?.ft_after ?? null;
    }
    return out;
  }

  function resolveSeedFtForPath(basePath) {
    if (!basePath?.weeks?.length) return null;
    if (basePath.id === 'baseline' || isManualFtOverride()) {
      return activeStartingFT();
    }
    return null;
  }

  window.tpEffective = function () {
    const t = state.teamPlanner;
    const p = resolveSelectedPath();
    if (!t || !p || !(p.weeks || []).length) return null;
    const wi = Math.max(0, Math.min(t.wi || 0, (p.weeks?.length || 1) - 1));
    const cascaded = buildCascadedWeeks(p, t.manual || {}, optState().chipPlan || {}, resolveSeedFtForPath(p));
    return cascaded[wi] || null;
  };

  function ensureGwWindow(wi, total) {
    const o = optState();
        const win = Math.min(6, Math.max(1, total));
    const maxStart = Math.max(0, total - win);
    let ws = Number.isFinite(+o.gwWinStart) ? +o.gwWinStart : 0;
    if (wi < ws) ws = wi;
    else if (wi >= ws + win) ws = wi - win + 1;
    o.gwWinStart = Math.max(0, Math.min(maxStart, ws));
    return { ws: o.gwWinStart, win };
  }

  function optHomeManagerId() {
    const raw = (typeof vxActiveManagerId === 'function' ? vxActiveManagerId() : '')
      || state.managerId
      || (() => { try { return localStorage.getItem('vortex_manager') || ''; } catch (_) { return ''; } })()
      || document.querySelector('#pitchManager')?.value?.trim()
      || document.querySelector('#manager')?.value?.trim()
      || '';
    const s = String(raw || '').trim();
    return /^[1-9]\d*$/.test(s) ? s : '';
  }

  async function optAwaitSync(maxMs = 4000) {
    if (typeof window._vxAwaitSync === 'function') {
      await window._vxAwaitSync(maxMs);
      return;
    }
    const deadline = Date.now() + maxMs;
    while (typeof managerSyncPending !== 'undefined' && managerSyncPending && Date.now() < deadline) {
      await new Promise(r => setTimeout(r, 120));
    }
  }

  function buildLegalStarterDraft(players) {
    const quotas = { 1: 2, 2: 5, 3: 5, 4: 3 };
    const clubMax = 3;
    const budgetMax = 1000;
    const chosen = [];
    const chosenIds = new Set();
    const clubCounts = {};
    const byPos = { 1: [], 2: [], 3: [], 4: [] };

    const rankScore = (p) => {
      const avail = p.status === 'a' ? 1000 : (p.status === 'd' ? 100 : 0);
      const own = Number(p.selected_by_percent ?? p.ownership ?? 0) || 0;
      const pts = Number(p.total_points || 0) || 0;
      const ep = Number(p.ep_next || 0) || 0;
      return avail + own * 2.5 + pts * 0.25 + ep * 3.0;
    };

    for (const p of (players || [])) {
      const pos = Number(p.element_type || (p.position === 'GK' ? 1 : p.position === 'DEF' ? 2 : p.position === 'MID' ? 3 : 4));
      const cost = Number(p.price_tenths || p.now_cost || 0);
      if (byPos[pos] && Number.isInteger(+p.id) && +p.id > 0 && cost > 0) {
        byPos[pos].push({ ...p, _pos: pos, _cost: cost, _tid: Number(p.team_id || p.team || 0), _score: rankScore(p) });
      }
    }
    const minCostByPos = {};
    for (const pos of [1, 2, 3, 4]) {
      byPos[pos].sort((a, b) => b._score - a._score);
      const cheapest = [...byPos[pos]].sort((a, b) => a._cost - b._cost);
      minCostByPos[pos] = cheapest;
    }

    const remReserve = (remQuotas) => {
      let res = 0;
      for (const pos of [1, 2, 3, 4]) {
        const need = remQuotas[pos] || 0;
        const pool = minCostByPos[pos] || [];
        for (let i = 0, took = 0; i < pool.length && took < need; i++) {
          if (!chosenIds.has(pool[i].id)) {
            res += pool[i]._cost;
            took++;
          }
        }
      }
      return res;
    };

    const rem = { ...quotas };
    let spent = 0;
    for (const pos of [1, 4, 3, 2]) {
      while (rem[pos] > 0) {
        rem[pos]--;
        const reserve = remReserve(rem);
        let picked = byPos[pos].find(c => !chosenIds.has(c.id) && (clubCounts[c._tid] || 0) < clubMax && spent + c._cost + reserve <= budgetMax);
        if (!picked) {
          picked = minCostByPos[pos].find(c => !chosenIds.has(c.id) && (clubCounts[c._tid] || 0) < clubMax && spent + c._cost <= budgetMax);
        }
        if (!picked) {
          picked = minCostByPos[pos].find(c => !chosenIds.has(c.id) && (clubCounts[c._tid] || 0) < clubMax);
        }
        if (!picked) break;
        chosen.push(picked);
        chosenIds.add(picked.id);
        clubCounts[picked._tid] = (clubCounts[picked._tid] || 0) + 1;
        spent += picked._cost;
      }
    }
    if (chosen.length !== 15) return { ids: [], names: [], players: [], bank: 0 };
    return {
      ids: chosen.map(p => +p.id),
      names: chosen.map(p => p.name),
      players: chosen,
      bank: Math.max(0, budgetMax - spent),
    };
  }

  function applyLocalCatalogStarterSquad(ids, catalogPlayers) {
    const byId = new Map((catalogPlayers || []).map(p => [+p.id, p]));
    const picked = ids.map(id => byId.get(+id)).filter(Boolean);
    if (picked.length !== 15) return false;
    const norm = picked.map(p => ({
      ...p,
      id: +p.id,
      team_id: +(p.team_id || 0),
      team_short: p.team_short || p.team || '',
      price_tenths: +(p.price_tenths || p.now_cost || 45),
      position: p.position || ({ 1: 'GK', 2: 'DEF', 3: 'MID', 4: 'FWD' }[+p.element_type] || 'MID'),
    }));
    const gks = norm.filter(p => p.position === 'GK');
    const defs = norm.filter(p => p.position === 'DEF');
    const mids = norm.filter(p => p.position === 'MID');
    const fwds = norm.filter(p => p.position === 'FWD');
    const starters = [
      ...gks.slice(0, 1),
      ...defs.slice(0, 4),
      ...mids.slice(0, 4),
      ...fwds.slice(0, 2),
    ];
    if (starters.length !== 11) return false;
    const stIds = new Set(starters.map(p => p.id));
    const bench = [
      ...gks.filter(p => !stIds.has(p.id)),
      ...norm.filter(p => p.position !== 'GK' && !stIds.has(p.id)),
    ].slice(0, 4);
    if (bench.length !== 4) return false;
    const sortedCap = [...starters].sort((a, b) => (+b.selected_by_percent || 0) - (+a.selected_by_percent || 0));
    const cap = sortedCap[0]?.id || starters[0].id;
    const vice = sortedCap.find(p => p.id !== cap)?.id || starters[1].id;
    const totalCost = norm.reduce((s, p) => s + (+p.price_tenths || 0), 0);
    state.squad = norm;
    state.lineup = { starters, bench, captain_id: cap, vice_id: vice };
    state.captainId = cap;
    state.viceId = vice;
    state.manualStarterIds = starters.map(p => p.id);
    state.manualBenchIds = bench.map(p => p.id);
    state.bank = Math.max(0, 1000 - totalCost);
    state.source = state.source || 'draft';
    if (!state.gw && state.catalog?.gw) state.gw = state.catalog.gw;
    return true;
  }

  async function optEnsureSquadAndStart() {
    if (state._optAutoBooting || state.tpRun || state.tpWorkspaceLoading) return;
    state._optAutoBooting = true;
    try {
      const mid = optHomeManagerId();
      if (mid) {
        state.managerId = mid;
        if (typeof vxStoreManager === 'function') vxStoreManager(mid);
        await optAwaitSync(4000);
        const needsManagerSync = (state.squad || []).length !== 15
          || String(state.managerId || '') !== mid
          || (state.entry?.id != null && String(state.entry.id) !== mid);
        if (needsManagerSync && state._optSyncAttemptedMid !== mid && typeof syncManager === 'function') {
          state._optSyncAttemptedMid = mid;
          await syncManager(true, mid);
        }
      }
      if ((state.squad || []).length !== 15) {
        if (!(state.draftIds?.length || state.draft?.length)) {
          if (!state.catalog && typeof api === 'function') {
            state.catalog = await api('/api/catalog').catch(() => null);
          }
          if (state.catalog?.default_draft?.length) {
            state.draft = [...state.catalog.default_draft];
          } else if (Array.isArray(state.catalog?.players) && state.catalog.players.length >= 15) {
            const starter = buildLegalStarterDraft(state.catalog.players);
            if (starter.ids.length === 15) {
              state.draftIds = starter.ids;
              state.draft = starter.names;
              try {
                if (typeof localStorage !== 'undefined') {
                  localStorage.setItem('vortex_v4_draft_ids', JSON.stringify(state.draftIds));
                  localStorage.setItem('vortex_v4_draft', JSON.stringify(state.draft));
                }
              } catch (_) {}
            }
          }
        }
        if ((state.draftIds?.length || state.draft?.length) && typeof loadDraft === 'function') {
          await loadDraft().catch(() => {});
        }
        if ((state.squad || []).length !== 15 && state.draftIds?.length === 15 && Array.isArray(state.catalog?.players)) {
          applyLocalCatalogStarterSquad(state.draftIds, state.catalog.players);
        }
      }
      if ((state.squad || []).length === 15) {
        state.tpLandingManual = false;
        state.tp90Entered = true;
        state.tpError = '';
        state._optEmptyResolved = false;
        if (typeof window.vxPreviewCheckOptimize === 'function') {
          await window.vxPreviewCheckOptimize();
        } else {
          await tpLoad(true);
        }
      } else {
        state._optEmptyResolved = true;
        state.tpError = 'UNABLE TO RESOLVE A 15-PLAYER SQUAD YET. TAP RETRY.';
        renderPlanner();
      }
    } catch (e) {
      state._optEmptyResolved = true;
      state.tpError = e?.message || 'UNABLE TO LOAD OPTIMIZE VIEW.';
      renderPlanner();
    } finally {
      state._optAutoBooting = false;
    }
  }

  const origTpLoad = window.tpLoad;
  window.tpLoad = async function (baselineOnly = false) {
    const mid = optHomeManagerId();
    if (mid) {
      await optAwaitSync(4000);
      const needsSync = (state.squad || []).length !== 15 || (state.entry?.id != null && String(state.entry.id) !== mid);
      if (needsSync && state._optSyncAttemptedMid !== mid && typeof syncManager === 'function') {
        state._optSyncAttemptedMid = mid;
        await syncManager(true, mid);
      }
    }
    if ((state.squad || []).length !== 15) {
      if (!state._optAutoBooting) await optEnsureSquadAndStart();
      return;
    }
    const sentIds = (state.squad || []).map(p => +p.id).sort((a, b) => a - b).join(',');
    if (typeof origTpLoad === 'function') {
      const res = await origTpLoad(baselineOnly);
      const nowIds = (state.squad || []).map(p => +p.id).sort((a, b) => a - b).join(',');
      if (sentIds !== nowIds) {
        state.teamPlanner = null;
      }
      return res;
    }
  };

  window.tpOptimizationPanel = function () {
    const run = state.tpRun;
    const mid = optHomeManagerId();
    if (run) {
      return `<div class="card tpRun">`
        + `<div class="tpOrb" aria-hidden="true"><img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX"></div>`
        + `<h2>VORTEX Is Analyzing</h2>`
        + `<p class="tiny">EVALUATING 10-GW TRANSFER PATHS${mid ? ` FOR MANAGER #${optEsc(mid)}` : ''}…</p>`
        + `<p id="tpStage" role="status"></p>`
        + `<progress id="tpProgress" class="tpRunProgress" max="100" value="0" aria-label="Analysis progress"></progress>`
        + `<b id="tpPercent">0%</b></div>`;
    }
    if (window.VX_UI_FIX_BB && typeof window.vxBbLoadingShell === 'function') {
      return window.vxBbLoadingShell(mid);
    }
    return `<div class="card tpRun">`
      + `<div class="tpOrb" aria-hidden="true"><img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX"></div>`
      + `<h2>Loading Optimize Workspace</h2>`
      + `<p class="tiny">${mid ? `USING HOME MANAGER ID #${optEsc(mid)} · ` : ''}PREPARING SOCCER PITCH &amp; 10-GW PROJECTIONS…</p>`
      + `</div>`;
  };

  // Never show an ID-insert or landing screen on Optimize; always open straight into the planner workspace
  window.tp90Back = function () {
    state.tpLandingManual = false;
    state.tp90Entered = true;
    renderPlanner();
  };

  window.tp90Landing = function () {
    const mid = optHomeManagerId();
    if (window.VX_UI_FIX_BB && typeof window.vxBbLoadingShell === 'function') {
      return window.vxBbLoadingShell(mid);
    }
    return `<div class="tp-init-shell"><div class="card tpRun"><div class="tpOrb" aria-hidden="true"><img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX"></div><h2>Loading Optimize Workspace</h2><p class="tiny">${mid ? `USING HOME MANAGER ID #${optEsc(mid)} · ` : ''}LOADING SOCCER PITCH &amp; 10-GW DATA…</p></div></div>`;
  };

  // Load baseline current-team 10-GW projections immediately on entering Optimize; user adds Drafts (B, C...) or runs Solver on demand
  window.tp90Start = function (fresh = false) {
    if (fresh) {
      try {
        localStorage.removeItem(tpDraftKey());
        sessionStorage.removeItem('vortex_planner_job');
      } catch (_) {}
      state.teamPlanner = null;
      optState().gwWinStart = 0;
    }
    state.tpLandingManual = false;
    state.tp90Entered = true;
    state.tpError = '';
    state._optEmptyResolved = false;
    const mid = optHomeManagerId();
    const mismatch = mid && ((state.squad || []).length !== 15 || String(state.entry?.id || '') !== mid);
    if (!mismatch && state.teamPlanner?.draftKey === tpDraftKey()) {
      ensureGwWindow(state.teamPlanner.wi || 0, Math.max(1, (tpPath()?.weeks || []).length));
      renderPlanner();
      return;
    }
    state.teamPlanner = null;
    optEnsureSquadAndStart();
  };

  window.tpGoWeek = function (i) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const total = Math.max(1, (tpPath()?.weeks || []).length);
    const nextWi = Math.max(0, Math.min(total - 1, Number(i) || 0));
    t.wi = nextWi;
    t.replaceOutId = 0;
    ensureGwWindow(nextWi, total);
    tpSave();
    renderPlanner();
  };

  window.tpStepWeek = function (delta) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const total = Math.max(1, (tpPath()?.weeks || []).length);
    const nextWi = Math.max(0, Math.min(total - 1, (t.wi || 0) + Number(delta || 0)));
    if (nextWi === t.wi) return;
    t.wi = nextWi;
    t.replaceOutId = 0;
    ensureGwWindow(nextWi, total);
    tpSave();
    renderPlanner();
  };

  // Match Home tab card layout, graphics, and canonical VORTEX FDR chips while preserving compact Optimize pitch dimensions
  window.tpCard = function (p, benchIndex = -1) {
    const t = state.teamPlanner;
    const eff = t && typeof tpEffective === 'function' ? tpEffective() : null;
    const wi = t?.wi || 0;
    const w = (p.weeks || [])[wi] || {};
    const fallbackCap = typeof capId === 'function' ? capId() : state.captainId;
    const fallbackVice = typeof viceId === 'function' ? viceId() : state.viceId;
    const arm = +p.id === +(eff ? eff.captain_id : fallbackCap) ? 'C' : (+p.id === +(eff ? eff.vice_id : fallbackVice) ? 'V' : '');
    if (t?.replaceOutId === p.id) {
      const inner = `<button type="button" class="mp-person mp-vacant" onclick="tpCancelReplace()"><small>${benchIndex >= 0 ? (benchIndex === 0 ? 'GK' : 'B' + benchIndex) : optEsc(p.position)}</small><strong>+</strong><span>REPLACE ${optEsc(p.name || '')}</span><small>CANCEL</small></button>`;
      return benchIndex >= 0 ? `<div class="mp-pitchslot">${inner}</div>` : inner;
    }
    const xp = mpNum(w.xpts);
    const xpText = xp === null ? (t ? '0.0' : '—') : xp.toFixed(1);
    const risk = p.xmins != null && +p.xmins < 65 ? ' is-risk' : '';
    const outCls = (p.status && p.status !== 'a') ? ' is-out' : '';
    const fs = w.fixtures || [];
    const fxHtml = fs.length
      ? fs.map((f) => {
          const fv = vortexMetricRound(f.fdr, 1);
          const fdrCls = fv === null ? 'vfdrUnknown' : (typeof fdrClassVal === 'function' ? fdrClassVal(fv) : 'vfdrUnknown');
          const oppShort = String(f.opp_short || '—').toUpperCase();
          const oppLabel = `${oppShort} (${f.home ? 'H' : 'A'})`;
          const fdrTitle = fv === null ? '—' : fv.toFixed(1);
          return `<span class="vxHomeFixture vortex-fdr ${fdrCls}" title="GW${optEsc(w.gw || '')} · FDR ${fdrTitle}">${optEsc(oppLabel)}</span>`;
        }).join('')
      : `<span class="vxHomeFixture blank">—</span>`;
    const oppSummary = fs.length
      ? fs.map((f) => `${String(f.opp_short || '—').toUpperCase()} (${f.home ? 'H' : 'A'})`).join(' / ')
      : 'BGW';
    const xmVal = optPlayerXm(p, wi) ?? 0;
    const availFlag = optAvailInfo(p, wi);
    const nameHtml = typeof vxName === 'function'
      ? vxName(p)
      : `<span class="vxOneName">${optEsc((p.name || '').toUpperCase())}</span>`;
    const slotTag = benchIndex >= 0 ? (benchIndex === 0 ? 'GK' : 'B' + benchIndex) : '';
    const cardFlagHtml = (window.VX_UI_GG2 !== false && availFlag && (availFlag.kind === 'out' || availFlag.kind === 'doubt' || availFlag.kind === 'ovr'))
      ? `<span class="tp-card-flag is-${availFlag.kind}" title="${optEsc(availFlag.title)}">${optEsc(availFlag.short)}</span>`
      : '';
    const card = `<button type="button" class="mp-person tp-opt-card${risk}${outCls}" data-tpid="${p.id}" onclick="mpProfile(${p.id},'optimization')" aria-label="Edit ${optEsc(p.name || 'player')}" title="GW${w.gw || ''} · ${oppSummary} · ${xpText} XPTS · ${xmVal}'${availFlag ? ` · ${availFlag.title}` : ''}">`
      + `<div class="mp-portrait">${badgeTag(p)}${optStatusCard(p)}${imgTag(p, 'mp-photo')}`
      + `${slotTag ? `<span class="tp-bench-badge">${slotTag}</span>` : ''}`
      + `${arm ? `<span class="mp-arm ${arm === 'C' ? 'is-cap' : 'is-vice'}">${arm}</span>` : ''}`
      + `<span class="tp-stat">${xpText}</span>`
      + `</div>`
      + `<div class="mp-name">${nameHtml}</div>`
      + cardFlagHtml
      + `<div class="tp-fix" title="Projected minutes: ${xmVal}'">${fxHtml}</div>`
      + `</button>`;
    return benchIndex >= 0 ? `<div class="mp-pitchslot">${card}</div>` : card;
  };

  window.tpPitch = function (s) {
    const xi = s?.starters || [];
    const grp = pos => xi.filter(p => p.position === pos);
    return `<div class="tpPitch"><div class="mp-pitch"><div class="mp-field">`
      + `<div class="boxTop"></div><div class="goalTop"></div><div class="centreCircle"></div>`
      + `<div class="mp-lines">${['GK', 'DEF', 'MID', 'FWD'].map(pos => `<div class="mp-line">${grp(pos).map(p => tpCard(p)).join('')}</div>`).join('')}</div>`
      + `</div>`
      + `<div class="mp-bench"><h3 class="vxHomeBench tp-bench-title">Substitutes</h3><div class="mp-benchrow">${(s?.bench || []).map((p, i) => tpCard(p, i)).join('')}</div></div>`
      + `</div></div>`;
  };

  function tpListView(s) {
    const wi = state.teamPlanner?.wi || 0;
    const isBb = !!window.VX_UI_FIX_BB;
    const gg2 = window.VX_UI_GG2 !== false;
    const renderRow = (p, isBench, idx) => {
      const w = (p.weeks || [])[wi] || {};
      const xp = mpNum(w.xpts);
      const fs = w.fixtures || [];
      const f = fs[0];
      const fv = f ? vortexMetricRound(f.fdr, 1) : null;
      const fx = fs.length ? `${f.opp_short} (${f.home ? 'H' : 'A'})` : 'BGW';
      const arm = +p.id === +s.captain_id ? 'C' : (+p.id === +s.vice_id ? 'V' : '');
      const xmNum = optPlayerXm(p, wi);
      const hasOvr = optManualXm(p.id) !== null;
      const availInfo = gg2 ? optAvailInfo(p, wi) : null;
      const flagHtml = gg2 ? optAvailBadgeHtml(p, wi, { compact: true }) : '';
      const xmTitle = hasOvr ? `Manual xMins override (${xmNum}') · click to edit` : `GW${w.gw || ''} projected minutes (${xmNum ?? '—'}') · click to override`;
      const xmChip = gg2
        ? `<button type="button" class="tp-xm-chip ${hasOvr ? 'is-ovr' : (availInfo ? `is-${availInfo.kind}` : '')}" onclick="event.stopPropagation();tpOptOpenXmins(${p.id})" title="${optEsc(xmTitle)}">${xmNum === null ? '—' : xmNum + (hasOvr ? '*' : '')}</button>`
        : (xmNum === null ? '—' : xmNum);
      const xmCell = isBb
        ? `<td class="num tp-sq-xm">${xmChip}</td>`
        : `<td class="num">${xmChip}</td>`;
      return `<tr class="${isBench ? 'is-bench' : ''}">`
        + `<td><span class="tp-pos-tag">${isBench ? (idx === 0 ? 'GKP' : 'B' + idx) : optEsc(p.position)}</span></td>`
        + `<td><button type="button" class="tp-proj-player" onclick="mpProfile(${p.id},'optimization')">${imgTag(p, 'tp-mini-pic')}<span class="tp-proj-meta"><b>${optStatusIcon(p)}${optEsc(p.name)}${arm ? ` <span class="tp-arm-inline">${arm}</span>` : ''}${flagHtml}</b><small>${badgeTag(p)}${optEsc(p.team_short)} · ${money(p.price_tenths)}</small></span></button></td>`
        + `<td><span class="tp-fdrchip vortex-fdr ${fv === null ? 'vfdrUnknown' : fdrClassVal(fv)}">${optEsc(fx)}</span></td>`
        + xmCell
        + `<td class="num"><b>${xp === null ? '—' : xp.toFixed(1)}</b></td>`
        + `<td class="num"><button type="button" class="tp-btn-xs" onclick="tpChooseOut(${p.id})">Swap</button></td>`
        + `</tr>`;
    };
    const colGroup = isBb
      ? `<colgroup><col class="tp-sq-col-slot"><col class="tp-sq-col-player"><col class="tp-sq-col-fix"><col class="tp-sq-col-xm"><col class="tp-sq-col-xp"><col class="tp-sq-col-act"></colgroup>`
      : '';
    return `<div class="tp-list-view tpTableWrap${isBb ? ' tp-bb-list' : ''}"><table class="tpTable tp-squad-tbl">${colGroup}<thead><tr><th>Slot</th><th>Player</th><th>Fixture</th><th class="num">xM</th><th class="num">xPts</th><th class="num">Act</th></tr></thead><tbody>`
      + (s.starters || []).map(p => renderRow(p, false, -1)).join('')
      + `<tr class="tp-bench-divider"><td colspan="6">SUBSTITUTES</td></tr>`
      + (s.bench || []).map((p, i) => renderRow(p, true, i)).join('')
      + `</tbody></table></div>`;
  }
  window.tpListView = tpListView;

  // Interactive actions exposed to window
  window.tpOptSetChip = function (code, gwVal, halfScope = null) {
    const o = optState();
    o.autoChips = false;
    const base = chipBaseCode(code);
    if (!CHIP_LABELS[base]) return;
    const gw = Number(gwVal) || 0;
    const nextPlan = { ...(o.chipPlan || {}) };
    if (gw <= 0) {
      if (halfScope === 1 || halfScope === 2) {
        for (const k of Object.keys(nextPlan)) {
          if (chipBaseCode(k) === base && getHalfForGw(nextPlan[k]) === halfScope) {
            delete nextPlan[k];
          }
        }
      } else {
        delete nextPlan[base];
        delete nextPlan[`${base}_2`];
      }
    } else {
      const targetHalf = getHalfForGw(gw);
      // Enforce GW19/GW20 half rules and consecutive FH rule (including GW19 -> GW20)
      const tempPlan = { ...nextPlan };
      for (const k of Object.keys(tempPlan)) {
        if (+tempPlan[k] === gw || (chipBaseCode(k) === base && getHalfForGw(tempPlan[k]) === targetHalf)) {
          delete tempPlan[k];
        }
      }
      const blocked = getChipBlockedReason(base, gw, tempPlan);
      if (blocked) {
        if (typeof toast === 'function') toast(`${CHIP_LABELS[base]} GW${gw}: ${blocked}`);
        renderPlanner();
        return;
      }
      for (const k of Object.keys(nextPlan)) {
        if (+nextPlan[k] === gw || (chipBaseCode(k) === base && getHalfForGw(nextPlan[k]) === targetHalf)) {
          delete nextPlan[k];
        }
      }
      const storeKey = (targetHalf === 2 && nextPlan[base] && getHalfForGw(nextPlan[base]) === 1)
        ? `${base}_2`
        : (!nextPlan[base] ? base : `${base}_2`);
      nextPlan[storeKey] = gw;
    }
    o.chipPlan = nextPlan;
    saveChipPlan();
    renderPlanner();
  };

  window.tpOptClearChips = function () {
    const o = optState();
    o.autoChips = false;
    o.chipPlan = {};
    saveChipPlan();
    renderPlanner();
  };

  window.tpOptToggleChipsPopover = function () {
    const o = optState();
    o.chipsOpen = !o.chipsOpen;
    if (o.chipsOpen) o.ftPopOpen = false;
    renderPlanner();
  };

  window.tpOptToggleFtPopover = function () {
    const o = optState();
    o.ftPopOpen = !o.ftPopOpen;
    if (o.ftPopOpen) o.chipsOpen = false;
    renderPlanner();
  };

  window.tp90SetFT = function (v) {
    const val = Math.max(0, Math.min(5, Math.round(Number(v) || 0)));
    const key = typeof PLANNER_FT_KEY !== 'undefined' ? PLANNER_FT_KEY : 'vortex_v9_planner_ft';
    try {
      localStorage.setItem(key, String(val));
      localStorage.setItem('vortex_ft_override_context', optOverrideCtxKey());
    } catch (_) {}
    state.plannerFreeTransfers = val;
    if (state.teamPlanner?.data?.paths) {
      const baseP = state.teamPlanner.data.paths.find(p => p.id === 'baseline');
      if (baseP?.weeks?.[0]) baseP.weeks[0].ft_before = val;
    }
    optState().ftPopOpen = false;
    if (typeof tpSave === 'function') tpSave();
    if (typeof saveSnapshot === 'function') saveSnapshot();
    if (typeof toast === 'function') toast(`Starting FT set to ${val} (manual override)`);
    renderPlanner();
  };

  window.tpOptClearFTOverride = function () {
    const key = typeof PLANNER_FT_KEY !== 'undefined' ? PLANNER_FT_KEY : 'vortex_v9_planner_ft';
    try { localStorage.removeItem('vortex_ft_override_context'); } catch (_) {}
    const synced = Number.isInteger(state.syncedFreeTransfers)
      ? state.syncedFreeTransfers
      : (Number.isInteger(state.home_next_ft) ? state.home_next_ft : 1);
    const clamped = Math.max(0, Math.min(5, Math.round(Number(synced) || 1)));
    try { localStorage.setItem(key, String(clamped)); } catch (_) {}
    state.plannerFreeTransfers = clamped;
    if (state.teamPlanner?.data?.paths) {
      const baseP = state.teamPlanner.data.paths.find(p => p.id === 'baseline');
      if (baseP?.weeks?.[0]) baseP.weeks[0].ft_before = clamped;
    }
    optState().ftPopOpen = false;
    if (typeof tpSave === 'function') tpSave();
    if (typeof saveSnapshot === 'function') saveSnapshot();
    if (typeof toast === 'function') toast(`Restored synced FT (${clamped})`);
    renderPlanner();
  };

  window.tpOptOpenXmins = function (id) {
    const p = (typeof tpPlayerById === 'function' ? tpPlayerById(id) : null)
      || (tpEffective()?.all_players || []).find(x => +x.id === +id);
    if (!p) return;
    const o = optState();
    const wi = state.teamPlanner?.wi || 0;
    o.xminsModalId = +p.id;
    o.xminsModalVal = optPlayerXm(p, wi) ?? 80;
    o.ftPopOpen = false;
    o.chipsOpen = false;
    renderPlanner();
  };

  window.tpOptSetModalXm = function (val) {
    const o = optState();
    const n = Math.max(0, Math.min(90, Math.round(Number(val) || 0)));
    o.xminsModalVal = n;
    const numEl = document.getElementById('tpXmModalNum');
    const rngEl = document.getElementById('tpXmModalRange');
    if (numEl && Number(numEl.value) !== n) numEl.value = String(n);
    if (rngEl && Number(rngEl.value) !== n) rngEl.value = String(n);
    const pv = document.getElementById('tpXmModalPreview');
    const p = tpPlayerById(o.xminsModalId);
    if (pv && p) {
      const wi = state.teamPlanner?.wi || 0;
      const baseW = (p._orig_weeks || p.weeks || [])[wi] || {};
      const estXp = optEstimateWeekXptsForXm(p, baseW, n);
      pv.textContent = `${estXp.toFixed(1)} xPts (GW${baseW.gw || ''})`;
    }
    document.querySelectorAll('#planner .tp-xm-modal-presets button').forEach(btn => {
      btn.classList.toggle('active', Number(btn.dataset.xm) === n);
    });
  };

  window.tpOptSaveModalXm = async function (mode = 'preview') {
    const o = optState();
    const pid = +o.xminsModalId;
    if (!pid) return;
    const val = Math.max(0, Math.min(90, Math.round(Number(o.xminsModalVal) || 0)));
    state.overrides = state.overrides || {};
    state.overrides[String(pid)] = val;
    try { localStorage.setItem('vortex_v4_xmins', JSON.stringify(state.overrides)); } catch (_) {}
    optSyncLocalPlayerXmins(pid, val);
    o.xminsModalId = 0;
    if (mode === 'sync') {
      if (typeof toast === 'function') toast(`Updating 10-GW projections (${val}' xMins)…`);
      if (typeof tpSave === 'function') tpSave();
      await tpLoad(true);
      return;
    }
    if (mode === 'solve') {
      if (typeof tpSave === 'function') tpSave();
      tpRunCustomSolver();
      return;
    }
    if (typeof toast === 'function') toast(`Saved ${val}' xMins preview`);
    if (typeof tpSave === 'function') tpSave();
    renderPlanner();
  };

  window.tpOptClearModalXm = async function (syncNow = false) {
    const o = optState();
    const pid = +o.xminsModalId;
    if (!pid) return;
    if (state.overrides) delete state.overrides[String(pid)];
    try { localStorage.setItem('vortex_v4_xmins', JSON.stringify(state.overrides || {})); } catch (_) {}
    optSyncLocalPlayerXmins(pid, null);
    o.xminsModalId = 0;
    if (syncNow) {
      await tpLoad(true);
      return;
    }
    if (typeof toast === 'function') toast('Restored official VORTEX xMins');
    if (typeof tpSave === 'function') tpSave();
    renderPlanner();
  };

  window.tpOptApplyXminsFast = async function () {
    if (state.tpRun || state.tpWorkspaceLoading) return;
    if (typeof toast === 'function') toast('Applying xMins overrides across GW+1..GW+10…');
    await tpLoad(true);
  };

  if (!window._vxOptOutsideClickBound) {
    window._vxOptOutsideClickBound = true;
    document.addEventListener('click', (ev) => {
      const o = window.state?.tpOpt;
      if (!o || (!o.ftPopOpen && !o.chipsOpen)) return;
      const tgt = ev.target;
      if (o.ftPopOpen && !tgt.closest('.tp-ft-kpi')) {
        o.ftPopOpen = false;
        if (document.getElementById('planner')?.classList.contains('active')) renderPlanner();
      }
      if (o.chipsOpen && !tgt.closest('.tp-chips-wrap')) {
        o.chipsOpen = false;
        if (document.getElementById('planner')?.classList.contains('active')) renderPlanner();
      }
    });
  }

  window.tpOptAddDraft = function () {
    const t = state.teamPlanner;
    if (!t) return;
    const o = optState();
    const drafts = getSavedDrafts();
    const letter = String.fromCharCode(66 + drafts.length);
    const p = tpPath();
    const snap = p ? optCompactPathSnapshot(p) : null;
    const item = {
      id: 'draft-' + Date.now(),
      name: `DRAFT ${letter}`,
      savedAt: Date.now(),
      selected: p?.id || t.selected || 'baseline',
      pathSnapshot: snap,
      manual: tpClone(t.manual || {}),
      chipPlan: tpClone(o.chipPlan || {}),
    };
    drafts.push(item);
    putSavedDrafts(drafts.slice(0, 12));
    o.activeDraftId = item.id;
    toast(`ADDED ${item.name}`);
    renderPlanner();
  };

  window.tpOptSaveDraft = function () {
    const t = state.teamPlanner;
    if (!t) return;
    const o = optState();
    const drafts = getSavedDrafts();
    let existing = drafts.find(d => d.id === o.activeDraftId);
    const p = tpPath();
    if (!existing) {
      const letter = String.fromCharCode(66 + drafts.length);
      const baseName = p?.id === 'baseline' ? `DRAFT ${letter}` : String(p?.label || `DRAFT ${letter}`).toUpperCase();
      existing = {
        id: 'draft-' + Date.now(),
        name: baseName,
      };
      drafts.push(existing);
      o.activeDraftId = existing.id;
    }
    existing.savedAt = Date.now();
    existing.selected = p?.id || t.selected;
    if (p) existing.pathSnapshot = optCompactPathSnapshot(p);
    existing.manual = tpClone(t.manual || {});
    existing.chipPlan = tpClone(o.chipPlan || {});
    putSavedDrafts(drafts.slice(0, 12));
    tpSave();
    toast(`SAVED "${existing.name}"`);
    renderPlanner();
  };

  window.tpOptApplyPlanToCurrent = function (planId) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const o = optState();
    const paths = t.data?.paths || [];
    const planPath = paths.find(p => p.id === planId);
    const baselinePath = paths.find(p => p.id === 'baseline') || paths[0];
    if (!planPath || !baselinePath) return;
    tpSaveHistory();
    const nextManual = { ...(t.manual || {}) };
    Object.keys(nextManual).forEach(k => {
      if (k.startsWith(baselinePath.id + ':')) delete nextManual[k];
    });
    const nextChips = {};
    (planPath.weeks || []).forEach((w, wi) => {
      if (w.active_chip) {
        const base = chipBaseCode(w.active_chip);
        const cKey = (getHalfForGw(w.gw) === 2 && nextChips[base] && getHalfForGw(nextChips[base]) === 1) ? `${base}_2` : base;
        nextChips[cKey] = w.gw;
      }
      nextManual[`${baselinePath.id}:${wi}`] = {
        players: tpClone(w.all_players || []),
        starters: (w.starters || []).map(p => p.id),
        bench: (w.bench || []).map(p => p.id),
        captain_id: w.captain_id,
        vice_id: w.vice_id,
        bank: w.bank,
        transfers: tpClone(w.transfers || []),
        hits: w.hits || 0,
        ft_before: w.ft_before,
        ft_after: w.ft_after,
        active_chip: w.active_chip || '',
        autosub_ev: +w.autosub_ev || 0,
        score_net: w.score_net,
      };
    });
    t.manual = nextManual;
    t.selected = baselinePath.id;
    o.activeDraftId = '';
    if (Object.keys(nextChips).length) {
      o.chipPlan = nextChips;
      try { localStorage.setItem(OPT_CHIPS_KEY, JSON.stringify(o.chipPlan)); } catch (_) {}
    }
    o.planSavedDraftMap = { ...(o.planSavedDraftMap || {}), [planId]: 'Current' };
    o.pendingSolvePlanId = '';
    o.pendingSolveModalOpen = false;
    t.replaceOutId = 0;
    tpSave();
    toast(`SAVED ${String(planPath.label || planId).toUpperCase()} TO CURRENT`);
    renderPlanner();
  };

  window.tpOptSavePendingToVortexPlan1 = function () {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const o = optState();
    const paths = t.data?.paths || [];
    const planId = o.pendingSolvePlanId || t.data?.recommended_path_id || (paths.find(p => p.id === 'plan-1') || paths.find(p => p.is_top_plan) || paths.find(p => p.id === 'custom-solver'))?.id;
    const planPath = paths.find(p => p.id === planId);
    if (!planPath) return;
    o.showSolvedRow = true;
    o.activeDraftId = '';
    o.pendingSolvePlanId = '';
    o.pendingSolveModalOpen = false;
    t.selected = planPath.id;
    t.replaceOutId = 0;
    tpSave();
    toast('SAVED IN VORTEX PLAN 1');
    renderPlanner();
  };

  window.tpOptSavePlanToDraft = function (planId, slotTarget) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const o = optState();
    const paths = t.data?.paths || [];
    const planPath = paths.find(p => p.id === planId);
    if (!planPath) return;
    const drafts = getSavedDrafts();
    const snap = optCompactPathSnapshot(planPath);
    const planChips = {};
    (planPath.weeks || []).forEach(w => {
      if (w.active_chip) {
        const base = chipBaseCode(w.active_chip);
        const cKey = (getHalfForGw(w.gw) === 2 && planChips[base] && getHalfForGw(planChips[base]) === 1) ? `${base}_2` : base;
        planChips[cKey] = w.gw;
      }
    });
    let targetDraft = drafts.find(d => d.id === slotTarget);
    if (!targetDraft && slotTarget && slotTarget !== 'new') {
      targetDraft = drafts.find(d => String(d.name || '').toUpperCase() === String(slotTarget).toUpperCase());
    }
    if (!targetDraft) {
      const nextLetter = String.fromCharCode(66 + drafts.length);
      const customName = (slotTarget && slotTarget !== 'new') ? String(slotTarget).toUpperCase() : `DRAFT ${nextLetter}`;
      targetDraft = {
        id: 'draft-' + Date.now() + '-' + Math.floor(Math.random() * 1000),
        name: customName,
      };
      drafts.push(targetDraft);
    }
    targetDraft.savedAt = Date.now();
    targetDraft.selected = planPath.id;
    targetDraft.pathSnapshot = snap;
    targetDraft.manual = {};
    targetDraft.chipPlan = tpClone(Object.keys(planChips).length ? planChips : (o.chipPlan || {}));
    putSavedDrafts(drafts.slice(0, 12));
    o.planSavedDraftMap = { ...(o.planSavedDraftMap || {}), [planId]: targetDraft.name };
    toast(`SAVED ${String(planPath.label || planId).toUpperCase()} → ${targetDraft.name}`);
    renderPlanner();
  };

  window.tpOptPreviewCompareCell = function (planId, gwIdx) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const o = optState();
    o.activeDraftId = '';
    t.selected = planId;
    const totalWeeks = Math.max(1, tpPath()?.weeks?.length || 1);
    t.wi = Math.max(0, Math.min(totalWeeks - 1, Number(gwIdx) || 0));
    ensureGwWindow(t.wi, totalWeeks);
    t.replaceOutId = 0;
    tpSave();
    renderPlanner();
  };

  window.tpOptPruneDrafts = function () {
    const o = optState();
    const drafts = getSavedDrafts();
    if (!drafts.length) {
      toast('ONLY CURRENT TEAM ROW ACTIVE');
      return;
    }
    const kept = o.activeDraftId ? drafts.filter(d => d.id === o.activeDraftId) : [];
    putSavedDrafts(kept);
    toast(kept.length ? 'PRUNED INACTIVE DRAFTS' : 'PRUNED CUSTOM DRAFTS');
    renderPlanner();
  };

  window.tpOptDeleteDraft = function (kind, id) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const o = optState();
    if (kind === 'route') {
      if (id === 'baseline') return;
      if (id === 'custom-solver' || id.startsWith('plan-')) {
        o.showSolvedRow = false;
      }
      if (!o.activeDraftId && t.selected === id) {
        t.selected = 'baseline';
        t.manual = {};
      }
    } else if (kind === 'draft') {
      const drafts = getSavedDrafts();
      const next = drafts.filter(d => d.id !== id);
      putSavedDrafts(next);
      if (o.activeDraftId === id) {
        o.activeDraftId = '';
        t.selected = 'baseline';
        t.manual = {};
        o.chipPlan = {};
        try { localStorage.setItem(OPT_CHIPS_KEY, '{}'); } catch (_) {}
      }
    }
    t.replaceOutId = 0;
    tpSave();
    renderPlanner();
    toast('DRAFT DELETED');
  };

  window.tpOptOpenMainPrices = function () {
    const sbBtn = document.querySelector('.vx-sb-item[data-vx-tab="prices"]');
    if (sbBtn) {
      sbBtn.click();
    } else if (typeof window.showTab === 'function') {
      window.showTab('prices');
    }
  };

  window.tpOptSelectMatrixCell = function (kind, id, gwIdx) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const o = optState();
    if (kind === 'draft') {
      const found = getSavedDrafts().find(d => d.id === id);
      if (found) {
        o.activeDraftId = found.id;
        t.selected = found.pathSnapshot?.id || ((t.data?.paths || []).some(p => p.id === found.selected) ? found.selected : 'baseline');
        t.manual = tpClone(found.manual || {});
        o.chipPlan = tpClone(found.chipPlan || {});
        try { localStorage.setItem(OPT_CHIPS_KEY, JSON.stringify(o.chipPlan || {})); } catch (_) {}
      }
    } else {
      o.activeDraftId = '';
      t.selected = id;
    }
    const totalWeeks = Math.max(1, tpPath()?.weeks?.length || 1);
    const maxWi = totalWeeks - 1;
    t.wi = Math.max(0, Math.min(maxWi, Number.isFinite(+gwIdx) ? +gwIdx : (t.wi || 0)));
    ensureGwWindow(t.wi, totalWeeks);
    t.replaceOutId = 0;
    tpSave();
    renderPlanner();
  };

  window.tpOptResetAll = function () {
    const t = state.teamPlanner;
    if (!t) return;
    tpSaveHistory();
    t.manual = {};
    t.selected = 'baseline';
    t.wi = 0;
    t.replaceOutId = 0;
    optState().gwWinStart = 0;
    optState().chipPlan = {};
    optState().activeDraftId = '';
    optState().showSolvedRow = false;
    optState().pendingSolvePlanId = '';
    optState().pendingSolveModalOpen = false;
    putSavedDrafts([]);
    try { localStorage.setItem(OPT_CHIPS_KEY, '{}'); } catch (_) {}
    tpSave();
    renderPlanner();
    toast('RESET TO CURRENT TEAM');
  };

  function solverStartGW() {
    const v=Number(state.source==='manager' && state.teamStateGW ? state.teamStateGW : state.teamPlanner?.data?.paths?.find(p=>p.id==='baseline')?.weeks?.[0]?.gw);
    return Number.isInteger(v)&&v>=1&&v<=38?v:0;
  }

  function completedLedger() {
    const o=optState(), gw=solverStartGW();
    // User records belong to the opening account, gameweek and (for a draft)
    // exact opening roster. A new deadline cannot replay an old ledger.
    const ctx=[state.source==='manager'?String(state.managerId):'draft',gw,
      state.source==='manager'?'official':(state.squad||[]).map(p=>+p.id).sort((a,b)=>a-b).join(',')].join(':');
    if (o.completedContext!==ctx) {
      o.completedContext=ctx;o.completedMoves=[];o.doneOut=0;o.doneIn=0;
      try {
        const saved=JSON.parse(localStorage.getItem('vortex_solver_completed_v1')||'null');
        if(gw&&saved?.context===ctx&&Array.isArray(saved.rows))o.completedMoves=saved.rows;
      } catch (_) {}
      o.doneSell='';o.doneBuy='';
    }
    return o.completedMoves || (o.completedMoves=[]);
  }

  function saveCompletedLedger() {
    const rows=completedLedger();
    try {localStorage.setItem('vortex_solver_completed_v1',JSON.stringify({context:optState().completedContext,rows}));}catch(_){}
  }

  function solverOpeningPlayers() {
    const rows=completedLedger(), roster=(state.squad||[]).slice();
    // Local preview only; the server independently verifies actual costs and
    // all official pending records. The source squad is never mutated.
    for (const m of rows) {
      const at=roster.findIndex(p=>+p.id===m.out_id);
      const incoming=tpPlayerById(m.in_id);
      if (at>=0&&incoming&&!roster.some(p=>+p.id===m.in_id))roster[at]=incoming;
    }
    const result=state.teamPlanner?.data?.team_state;
    const base=state.teamPlanner?.data?.paths?.find(p=>p.id==='baseline')?.weeks?.[0]?.all_players;
    // Only use a completed result snapshot when its actual reported rows
    // still match the ledger and the account/gameweek context.
    if (result&&base&&result.gw===solverStartGW()&&optState().lastCompletedContext===optState().completedContext
      && optState().lastCompletedSignature===JSON.stringify(rows))return base;
    return roster;
  }

  window.tpOptToggleTargetBuy = function(id) {
    const cfg=optSolverCfg(),pid=+id;
    const idx=cfg.target_buys.indexOf(pid);
    if(idx>=0)cfg.target_buys.splice(idx,1);
    else{cfg.target_buys.push(pid);cfg.bans=cfg.bans.filter(x=>+x!==pid);cfg.force_sells=cfg.force_sells.filter(x=>+x!==pid);}
    saveSolverCfg();renderPlanner();
  };

  window.tpOptAddCompleted = function() {
    const o=optState(),rows=completedLedger(),gw=solverStartGW();
    const out=solverOpeningPlayers().find(p=>+p.id===+o.doneOut),inp=tpPlayerById(+o.doneIn);
    const tenths=v=>/^\d+(?:\.\d)?$/.test(String(v).trim())?Math.round(Number(v)*10):0;
    const sell=tenths(o.doneSell),buy=tenths(o.doneBuy);
    if(!gw||!out||!inp||+out.id===+inp.id||+out.element_type!==+inp.element_type||sell<=0||buy<=0)
      return toast('Select matching positions and enter both actual transaction prices (£m, one decimal).');
    if(solverOpeningPlayers().some(p=>+p.id===+inp.id))return toast('Incoming player is already in the opening squad.');
    rows.push({gw,out_id:+out.id,in_id:+inp.id,sell_tenths:sell,buy_tenths:buy});
    o.doneOut=0;o.doneIn=0;o.doneSell='';o.doneBuy='';saveCompletedLedger();renderPlanner();
  };
  window.tpOptRemoveCompleted = function(index) {
    completedLedger().splice(index,1);saveCompletedLedger();renderPlanner();
  };

  window.tpOptToggleForceSell = function (id) {
    const cfg = optSolverCfg();
    const pid = +id;
    const idx = cfg.force_sells.indexOf(pid);
    if (idx >= 0) cfg.force_sells.splice(idx, 1);
    else cfg.force_sells.push(pid);
    if (idx < 0) {cfg.locks = cfg.locks.filter(x => +x !== pid);cfg.target_buys=cfg.target_buys.filter(x=>+x!==pid);}
    saveSolverCfg();
    renderPlanner();
  };

  window.tpOptToggleLock = function (id) {
    const cfg = optSolverCfg();
    const pid = +id;
    const idx = cfg.locks.indexOf(pid);
    if (idx >= 0) cfg.locks.splice(idx, 1);
    else cfg.locks.push(pid);
    if (idx < 0) cfg.force_sells = cfg.force_sells.filter(x => +x !== pid);
    saveSolverCfg();
    renderPlanner();
  };

  window.tpOptToggleBan = function (id) {
    const cfg = optSolverCfg();
    const pid = +id;
    const idx = cfg.bans.indexOf(pid);
    if (idx >= 0) cfg.bans.splice(idx, 1);
    else {cfg.bans.push(pid);cfg.target_buys=cfg.target_buys.filter(x=>+x!==pid);}
    saveSolverCfg();
    renderPlanner();
  };

  window.tpOptToggleAvoidTeam = function (teamId) {
    const cfg = optSolverCfg();
    const tid = +teamId;
    const idx = cfg.avoid_teams.indexOf(tid);
    if (idx >= 0) cfg.avoid_teams.splice(idx, 1);
    else cfg.avoid_teams.push(tid);
    saveSolverCfg();
    renderPlanner();
  };

  window.tpOptAddForcedMove = function () {
    const o = optState();
    const cfg = optSolverCfg();
    const eff = tpEffective();
    const gws = tpPath()?.weeks || [];
    const gw = +(o.forceGw || gws[state.teamPlanner?.wi || 0]?.gw || gws[0]?.gw || 0);
    const outId = +(o.forceOutId || 0);
    const inId = +(o.forceInId || 0);
    if (!gw || !outId || !inId || outId === inId) {
      return toast('Select a GW, outgoing player, and replacement');
    }
    const outP = tpPlayerById(outId) || (eff?.all_players || []).find(p => +p.id === outId);
    const inP = (state.teamPlanner?.data?.candidates || []).find(p => +p.id === inId);
    if (!outP || !inP || +outP.element_type !== +inP.element_type) {
      return toast('Forced move requires matching positions');
    }
    if (cfg.locks.includes(outId)||cfg.bans.includes(inId)||cfg.avoid_teams.includes(+inP.team_id))
      return toast('Scheduled move conflicts with hold or exclusion constraints.');
    if ((cfg.forced_moves||[]).some(m=>+m.gw===gw&&+m.out_id!==outId&&(+m.in_id===inId||+m.out_id===inId||+m.in_id===outId)))
      return toast('Same-week transfers must have distinct incoming and outgoing players.');
    cfg.forced_moves = (cfg.forced_moves || []).filter(m => !(+m.gw === gw && +m.out_id === outId));
    cfg.forced_moves.push({
      gw,
      out_id: outId,
      out_name: outP.name,
      in_id: inId,
      in_name: inP.name,
    });
    saveSolverCfg();
    o.forceInId = 0;
    toast(`Added forced move GW${gw}: ${outP.name} → ${inP.name}`);
    renderPlanner();
  };

  window.tpOptRemoveForcedMove = function (idx) {
    const cfg = optSolverCfg();
    cfg.forced_moves.splice(idx, 1);
    saveSolverCfg();
    renderPlanner();
  };

  /* --------------------------------------------------------------------------
     VORTEX SOLVER — 5-Track Web Audio Ambient Engine & Centered Orbit Overlay
     Strictly scoped to #planner Solve/Run Solve execution.
     -------------------------------------------------------------------------- */
  const SOLVER_LOGO_SRC = '/assets/aistudio/logo_988005b6.png';
  const SOLVER_TRACKS = [
    {
      name: 'Midnight Velvet',
      stepMs: 420,
      cutoff: 1550,
      chords: [
        [174.61, 220.00, 261.63, 329.63], // Fmaj7
        [164.81, 196.00, 246.94, 293.66], // Em7
        [146.83, 174.61, 220.00, 329.63], // Dm9
        [130.81, 164.81, 196.00, 293.66], // Cmaj9
      ],
      arp: [523.25, 659.25, 587.33, 440.00, 523.25, 698.46, 659.25, 493.88],
      padWave: 'triangle',
      arpWave: 'sine',
    },
    {
      name: 'Emerald Drift',
      stepMs: 470,
      cutoff: 1350,
      chords: [
        [220.00, 261.63, 329.63, 493.88], // Am9
        [174.61, 220.00, 261.63, 329.63], // Fmaj7
        [130.81, 164.81, 196.00, 246.94], // Cmaj7
        [196.00, 246.94, 293.66, 329.63], // G6
      ],
      arp: [659.25, 493.88, 523.25, 440.00, 659.25, 587.33, 523.25, 392.00],
      padWave: 'sine',
      arpWave: 'triangle',
    },
    {
      name: 'Neon Rain',
      stepMs: 385,
      cutoff: 1700,
      chords: [
        [146.83, 185.00, 220.00, 329.63], // Dmaj9
        [123.47, 146.83, 185.00, 220.00], // Bm7
        [196.00, 246.94, 293.66, 369.99], // Gmaj7
        [220.00, 277.18, 329.63, 369.99], // A6
      ],
      arp: [587.33, 440.00, 493.88, 659.25, 739.99, 659.25, 587.33, 440.00],
      padWave: 'triangle',
      arpWave: 'sine',
    },
    {
      name: 'Golden Horizon',
      stepMs: 445,
      cutoff: 1450,
      chords: [
        [155.56, 196.00, 233.08, 293.66], // Ebmaj7
        [130.81, 155.56, 196.00, 293.66], // Cm9
        [207.65, 261.63, 311.13, 392.00], // Abmaj7
        [233.08, 293.66, 349.23, 392.00], // Bb6
      ],
      arp: [622.25, 466.16, 587.33, 523.25, 622.25, 783.99, 698.46, 587.33],
      padWave: 'sine',
      arpWave: 'sine',
    },
    {
      name: 'Velvet Orbit',
      stepMs: 400,
      cutoff: 1600,
      chords: [
        [130.81, 155.56, 196.00, 233.08, 293.66], // Cm9
        [207.65, 246.94, 311.13, 392.00],         // Abmaj7
        [155.56, 196.00, 233.08, 293.66],         // Ebmaj7
        [196.00, 233.08, 293.66, 349.23],         // Gm7
      ],
      arp: [587.33, 466.16, 392.00, 523.25, 622.25, 587.33, 466.16, 349.23],
      padWave: 'triangle',
      arpWave: 'triangle',
    },
  ];

  const vxSolverAudio = (() => {
    let ctx = null;
    let masterGain = null;
    let muteGain = null;
    let filterNode = null;
    let delayNode = null;
    let delayGain = null;
    let timer = 0;
    let stopTimer = 0;
    let runToken = 0;
    let lastTrackIdx = -1;
    let muted = false;
    let playing = false;

    function ensureGraph(track) {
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

        filterNode = ctx.createBiquadFilter();
        filterNode.type = 'lowpass';
        filterNode.frequency.setValueAtTime(track.cutoff, ctx.currentTime);
        filterNode.Q.setValueAtTime(0.65, ctx.currentTime);
        filterNode.connect(masterGain);

        delayNode = ctx.createDelay(1.0);
        delayNode.delayTime.setValueAtTime(0.32, ctx.currentTime);
        delayGain = ctx.createGain();
        delayGain.gain.setValueAtTime(0.24, ctx.currentTime);
        const delayFilter = ctx.createBiquadFilter();
        delayFilter.type = 'lowpass';
        delayFilter.frequency.setValueAtTime(1100, ctx.currentTime);
        delayNode.connect(delayFilter);
        delayFilter.connect(delayGain);
        delayGain.connect(delayNode);
        delayFilter.connect(masterGain);
      } else {
        filterNode.frequency.setTargetAtTime(track.cutoff, ctx.currentTime, 0.08);
      }
      return ctx;
    }

    function playVoice(freq, startTime, duration, type, peakGain, sendDelay) {
      if (!ctx || !filterNode) return;
      try {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = type || 'sine';
        osc.frequency.setValueAtTime(freq, startTime);
        const attack = Math.min(0.22, duration * 0.25);
        g.gain.setValueAtTime(0.0001, startTime);
        g.gain.linearRampToValueAtTime(peakGain, startTime + attack);
        g.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);
        osc.connect(g);
        g.connect(filterNode);
        if (sendDelay && delayNode) {
          const send = ctx.createGain();
          send.gain.setValueAtTime(sendDelay, startTime);
          g.connect(send);
          send.connect(delayNode);
        }
        osc.start(startTime);
        osc.stop(startTime + duration + 0.05);
      } catch (_) {}
    }

    function pickRandomTrackIdx() {
      const count = SOLVER_TRACKS.length;
      if (count <= 1) return 0;
      let idx = Math.floor(Math.random() * count);
      if (idx === lastTrackIdx) {
        idx = (idx + 1 + Math.floor(Math.random() * (count - 1))) % count;
      }
      lastTrackIdx = idx;
      return idx;
    }

    let crowdAudio = null;
    function startSync() {
      if (!crowdAudio && typeof Audio !== 'undefined') { crowdAudio = new Audio('/assets/solver-crowd.ogg'); crowdAudio.loop = true; crowdAudio.volume = 0.08; }
      if (crowdAudio) { crowdAudio.muted = muted; if (typeof crowdAudio.play === 'function') crowdAudio.play().catch(() => {}); }
      clearTimeout(stopTimer);
      clearInterval(timer);
      const token = ++runToken;
      const track = { name: 'Stadium Anthem', stepMs: 300, cutoff: 1900, chords: [[130.81,164.81,196,261.63],[98,146.83,196,246.94],[110,164.81,220,261.63],[87.31,130.81,174.61,220]], arp: [392,392,440,523.25,493.88,440,392,293.66,329.63,392,440,523.25,440,392,349.23,329.63], padWave: 'triangle', arpWave: 'sawtooth' };
      const ac = ensureGraph(track);
      if (!ac) return;
      playing = true;

      const now = ac.currentTime;
      masterGain.gain.cancelScheduledValues(now);
      masterGain.gain.setValueAtTime(0.0001, now);
      masterGain.gain.linearRampToValueAtTime(0.10, now + 0.85);

      let step = 0;
      const beatSec = track.stepMs / 1000;
      const chordSec = beatSec * 8;

      const tick = () => {
        if (!playing || token !== runToken || !ctx) return;
        const t0 = ctx.currentTime + 0.025;
        if (step % 8 === 0) {
          const chordIdx = Math.floor(step / 8) % track.chords.length;
          const chord = track.chords[chordIdx];
          // Warm sub root
          playVoice(chord[0] * 0.5, t0, chordSec * 0.95, 'sine', 0.14, 0);
          // Calm ambient chord pad
          chord.forEach((hz, i) => {
            playVoice(hz, t0 + i * 0.03, chordSec * 0.94, track.padWave, 0.052, 0.18);
          });
        }
        // Gentle lo-fi melodic bell/arp every step with soft spacing
        if (step % 2 === 0) {
          const arpHz = track.arp[Math.floor(step / 2) % track.arp.length];
          const dur = step % 2 === 0 ? beatSec * 1.9 : beatSec * 1.25;
          const vel = step % 4 === 0 ? 0.055 : 0.036;
          playVoice(arpHz, t0, dur, track.arpWave, vel, 0.35);
        }
        step++;
      };

      tick();
      timer = setInterval(tick, track.stepMs);
    }

    function fadeOut(ms = 800) {
      if (crowdAudio) { crowdAudio.pause(); try { crowdAudio.currentTime = 0; } catch (_) {} }
      if (!playing) return;
      const token = runToken;
      clearInterval(timer);
      timer = 0;
      if (!ctx || !masterGain) {
        playing = false;
        return;
      }
      const now = ctx.currentTime;
      const sec = Math.max(0.12, ms / 1000);
      try {
        masterGain.gain.cancelScheduledValues(now);
        masterGain.gain.setValueAtTime(Math.max(0.0001, masterGain.gain.value), now);
        masterGain.gain.linearRampToValueAtTime(0.0001, now + sec);
      } catch (_) {}
      clearTimeout(stopTimer);
      stopTimer = setTimeout(() => {
        if (token !== runToken) return;
        playing = false;
        try {
          if (ctx && ctx.state === 'running') ctx.suspend().catch(() => {});
        } catch (_) {}
      }, ms + 60);
    }

    function stopNow() {
      if (crowdAudio) { crowdAudio.pause(); try { crowdAudio.currentTime = 0; } catch (_) {} }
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
      if (crowdAudio) crowdAudio.muted = muted;
      if (ctx && muteGain) {
        const now = ctx.currentTime;
        muteGain.gain.cancelScheduledValues(now);
        muteGain.gain.setTargetAtTime(muted ? 0.0001 : 1.0, now, 0.05);
      }
      return muted;
    }

    return {
      startSync,
      fadeOut,
      stopNow,
      toggleMute,
      isMuted: () => muted,
    };
  })();

  const vxSolverOverlay = (() => {
    const MUTE_SVG_ON = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>';
    const MUTE_SVG_OFF = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>';

    let el = null;
    let active = false;
    let finishing = false;
    let rafId = 0;
    let startTs = 0;
    let currentPct = 1;
    let runSeq = 0;

    function syncMuteBtn() {
      if (!el) return;
      const btn = el.querySelector('.vx-solver-mute');
      if (!btn) return;
      const isMuted = vxSolverAudio.isMuted();
      btn.setAttribute('aria-pressed', isMuted ? 'true' : 'false');
      btn.setAttribute('aria-label', isMuted ? 'Unmute stadium sound' : 'Mute stadium sound');
      btn.title = isMuted ? 'Unmute stadium sound' : 'Mute stadium sound';
      btn.classList.toggle('is-muted', isMuted);
      btn.innerHTML = isMuted ? MUTE_SVG_OFF : MUTE_SVG_ON;
    }

    function ensureEl() {
      const root = document.getElementById('planner');
      if (!root) return null;
      if (el && el.parentElement === root) return el;
      const existing = root.querySelector(':scope > #vxSolverOverlay');
      if (existing) {
        el = existing;
        return el;
      }
      const node = document.createElement('div');
      node.id = 'vxSolverOverlay';
      node.className = 'vx-solver-overlay';
      node.setAttribute('role', 'dialog');
      node.setAttribute('aria-modal', 'true');
      node.setAttribute('aria-label', 'VORTEX Solver running');
      node.innerHTML = `<div class="vx-solver-sticky">`
        + `<button type="button" class="vx-solver-mute" aria-pressed="false" aria-label="Mute solver music">${MUTE_SVG_ON}</button>`
        + `<div class="vx-solver-stage">`
        + `<div class="vx-solver-orbit" aria-hidden="true">`
        + `<span class="vx-solver-halo"></span>`
        + `<span class="vx-solver-ring is-r3"></span>`
        + `<span class="vx-solver-ring is-r2"></span>`
        + `<span class="vx-solver-ring is-r1"></span>`
        + `<div class="vx-solver-emblem"><img src="${SOLVER_LOGO_SRC}" alt="FPL VORTEX"></div>`
        + `</div>`
        + `<div class="vx-solver-progress-box">`
        + `<div class="vx-solver-pct" aria-live="polite">1%</div>`
        + `<div class="vx-solver-bar-track"><div class="vx-solver-bar-fill"></div></div>`
        + `<button type="button" class="vx-solver-cancel btn">Cancel Solve</button>`
+ '<div style="font-size:11px;opacity:.85;margin-top:8px">Stadium sound: <a style="color:inherit;text-decoration:underline" href="https://commons.wikimedia.org/wiki/File:WWS_FootballAustriavs.Sweden.ogg" target="_blank" rel="noopener noreferrer">Work With Sounds / Torsten Nilsson</a> · <a style="color:inherit;text-decoration:underline" href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a></div>'
        + `</div>`
        + `</div>`
        + `</div>`;
      const muteBtn = node.querySelector('.vx-solver-mute');
      muteBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        vxSolverAudio.toggleMute();
        syncMuteBtn();
      });
      const cancelBtn = node.querySelector('.vx-solver-cancel');
      if (cancelBtn) {
        cancelBtn.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          if (typeof window.tpCancelRun === 'function') window.tpCancelRun();
          else abort();
        });
      }
      root.appendChild(node);
      el = node;
      return el;
    }

    function paintProgress(pct) {
      if (!el) return;
      const clamped = Math.max(1, Math.min(100, Math.round(pct)));
      currentPct = clamped;
      const pctEl = el.querySelector('.vx-solver-pct');
      const fillEl = el.querySelector('.vx-solver-bar-fill');
      if (pctEl && !pctEl.classList.contains('is-done')) {
        const nextText = clamped + '%';
        if (pctEl.textContent !== nextText) pctEl.textContent = nextText;
      }
      if (fillEl) {
        fillEl.style.width = clamped + '%';
      }
    }

    function begin() {
      const root = document.getElementById('planner');
      if (!root) return;
      const seq = ++runSeq;
      active = true;
      finishing = false;
      cancelAnimationFrame(rafId);
      const node = ensureEl();
      if (!node) return;
      root.classList.add('is-solver-locked');
      node.classList.remove('is-exiting', 'is-done');
      const pctEl = node.querySelector('.vx-solver-pct');
      if (pctEl) {
        pctEl.classList.remove('is-done');
        pctEl.textContent = '1%';
      }
      syncMuteBtn();
      currentPct = 1;
      paintProgress(1);
      startTs = performance.now();

      const step = (now) => {
        if (!active || finishing || seq !== runSeq) return;
        const sec = Math.max(0, (now - startTs) / 1000);
        // Smooth progressive curve: 1% -> 18% -> 62% -> 88% -> asymptotically ~96%
        let curve = 1;
        if (sec < 1.2) curve = 1 + (sec / 1.2) * 17;
        else if (sec < 6.0) curve = 18 + ((sec - 1.2) / 4.8) * 44;
        else if (sec < 18.0) curve = 62 + ((sec - 6.0) / 12.0) * 26;
        else curve = 88 + 8 * (1 - Math.exp(-(sec - 18.0) / 14.0));
        const realPct = Number(state.tpRun?.percent || 0);
        const target = Math.min(97, Math.max(currentPct, Math.floor(curve), realPct >= 99 ? 97 : realPct));
        if (target > currentPct) paintProgress(target);
        rafId = requestAnimationFrame(step);
      };
      rafId = requestAnimationFrame(step);
    }

    function completeAndReveal() {
      if (!active || !el) return Promise.resolve();
      const seq = runSeq;
      finishing = true;
      cancelAnimationFrame(rafId);

      return new Promise((resolve) => {
        const startVal = Math.max(1, currentPct);
        const rampStart = performance.now();
        const rampMs = 240;

        const finishRamp = (now) => {
          if (seq !== runSeq || !el) return resolve();
          const p = Math.min(1, (now - rampStart) / rampMs);
          const eased = startVal + (100 - startVal) * (1 - Math.pow(1 - p, 2));
          paintProgress(eased);
          if (p < 1) {
            rafId = requestAnimationFrame(finishRamp);
            return;
          }
          paintProgress(100);
          setTimeout(() => {
            if (seq !== runSeq || !el) return resolve();
            el.classList.add('is-done');
            const pctEl = el.querySelector('.vx-solver-pct');
            if (pctEl) {
              pctEl.classList.add('is-done');
              pctEl.textContent = 'VORTEX SOLVER DONE';
            }
            vxSolverAudio.fadeOut(900);
            setTimeout(() => {
              if (seq !== runSeq || !el) return resolve();
              el.classList.add('is-exiting');
              setTimeout(() => {
                if (seq !== runSeq) return resolve();
                cleanup();
                resolve();
              }, 260);
            }, 1000);
          }, 80);
        };
        rafId = requestAnimationFrame(finishRamp);
      });
    }

    function cleanup() {
      cancelAnimationFrame(rafId);
      active = false;
      finishing = false;
      const root = document.getElementById('planner');
      if (root) root.classList.remove('is-solver-locked');
      if (el && el.parentElement) el.parentElement.removeChild(el);
      el = null;
    }

    function abort() {
      runSeq++;
      vxSolverAudio.fadeOut(220);
      cleanup();
    }

    return {
      begin,
      completeAndReveal,
      abort,
      isActive: () => active,
    };
  })();
  window.vxSolverOverlay = vxSolverOverlay;

  const origTpFetch = window.tpFetch;
  if (typeof origTpFetch === 'function') {
    window.tpFetch = async function (body, notice = 'Team Planner paths ready', fromSelectedWeek = false) {
      if (state.tpRun) return;
      const isUserSolve = !(body && body.baseline_only);
      const startTab = state.tpTab || 'planner';
      let cancelledByUser = false;
      if (isUserSolve && !vxSolverOverlay.isActive()) {
        vxSolverOverlay.begin();
      }
      try {
        const res = await origTpFetch(body, notice, fromSelectedWeek);
        cancelledByUser = !vxSolverOverlay.isActive() && isUserSolve;
        if (isUserSolve) {
          if (state.tpError || cancelledByUser) {
            vxSolverOverlay.abort();
          } else {
            if (body?.custom_solver && state.teamPlanner) {
              const o = optState();
              const paths = state.teamPlanner.data?.paths || [];
              const recId = state.teamPlanner.data?.recommended_path_id;
              const bestPlan = paths.find(x => x.id === recId) || paths.find(x => x.is_top_plan) || paths.find(x => x.id === 'custom-solver');
              o.showSolvedRow = false;
              o.pendingSolvePlanId = bestPlan ? bestPlan.id : '';
              o.pendingSolveModalOpen = false;
              o.planSavedDraftMap = {};
              o.activeDraftId = '';
              state.tpTab = startTab === 'solver' ? 'solver' : 'planner';
              state.tpSubTab = 'transfers';
              state.teamPlanner.selected = 'baseline';
              if (typeof window.renderPlanner === 'function') window.renderPlanner();
            }
            await vxSolverOverlay.completeAndReveal();
            if (state.tpTab === 'solver') {
              const cmpEl = document.querySelector('#planner .tp-solve-compare');
              if (cmpEl) cmpEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }
          }
        }
        return res;
      } catch (err) {
        if (isUserSolve) vxSolverOverlay.abort();
        throw err;
      }
    };
  }

  const origTpSetOverride = window.tpSetOverride;
  if (typeof origTpSetOverride === 'function') {
    window.tpSetOverride = function (id, val) {
      const n = Math.max(0, Math.min(90, Math.round(Number(val))));
      if (!Number.isFinite(n)) return;
      state.overrides = state.overrides || {};
      state.overrides[String(id)] = n;
      try { localStorage.setItem('vortex_v4_xmins', JSON.stringify(state.overrides)); } catch (_) {}
      optSyncLocalPlayerXmins(id, n);
      if (typeof renderPlanner === 'function') renderPlanner();
    };
  }

  const origTpOpenPlayer = window.tpOpenPlayer;
  if (typeof origTpOpenPlayer === 'function') {
    window.tpOpenPlayer = function (id) {
      const res = origTpOpenPlayer.apply(this, arguments);
      const body = document.getElementById('modalBody');
      if (!body || !window.VX_UI_GG2) return res;
      const s = typeof tpEffective === 'function' ? tpEffective() : null;
      const p = (s?.all_players || []).find(x => +x.id === +id);
      if (!p) return res;
      const wi = state.teamPlanner?.wi || 0;
      const sub = body.querySelector('.sheetSub');
      const xm = optPlayerXm(p, wi);
      if (sub && xm != null) {
        sub.textContent = `GW${s.gw} · ${p.team_short} · ${p.position} · ${money(p.price_tenths)} · xM ${xm}`;
      }
      if (p.news && !body.querySelector('.tp-modal-news')) {
        const grow = body.querySelector('.grow');
        if (grow) {
          const note = document.createElement('div');
          note.className = 'tiny tp-modal-news';
          note.textContent = p.news;
          grow.appendChild(note);
        }
      }
      const actions = body.querySelector('.actionChoice');
      if (actions && !actions.querySelector('.tp-xm-action')) {
        const xmBtn = document.createElement('button');
        xmBtn.type = 'button';
        xmBtn.className = 'btn tp-xm-action';
        xmBtn.textContent = '⏱ xMINS';
        xmBtn.onclick = () => {
          if (typeof closeModal === 'function') closeModal();
          if (typeof window.tpOptOpenXmins === 'function') window.tpOptOpenXmins(id);
        };
        const closeBtn = actions.querySelector('.btn.red');
        actions.insertBefore(xmBtn, closeBtn || null);
      }
      return res;
    };
  }

  const origTpClearOverride = window.tpClearOverride;
  if (typeof origTpClearOverride === 'function') {
    window.tpClearOverride = function (id) {
      if (id == null) {
        const ids = Object.keys(state.overrides || {});
        const res = origTpClearOverride.apply(this, arguments);
        ids.forEach(k => optSyncLocalPlayerXmins(+k, null));
        if (typeof renderPlanner === 'function') renderPlanner();
        return res;
      }
      const res = origTpClearOverride.apply(this, arguments);
      optSyncLocalPlayerXmins(id, null);
      if (typeof renderPlanner === 'function') renderPlanner();
      return res;
    };
  }

  const origTpApplyOverridesAndRun = window.tpApplyOverridesAndRun;
  if (typeof origTpApplyOverridesAndRun === 'function') {
    window.tpApplyOverridesAndRun = function () {
      if ((state.squad || []).length === 15 && !state.tpRun) {
        vxSolverAudio.startSync();
        vxSolverOverlay.begin();
      }
      return origTpApplyOverridesAndRun.apply(this, arguments);
    };
  }

  const origTpOptimizeHere = window.tpOptimizeHere;
  if (typeof origTpOptimizeHere === 'function') {
    window.tpOptimizeHere = function () {
      if (tpEffective() && !state.tpRun) {
        vxSolverAudio.startSync();
        vxSolverOverlay.begin();
      }
      return origTpOptimizeHere.apply(this, arguments);
    };
  }

  // The server selects the mathematical policy; never modify shared legacy
  // parameters when the user switches modes.
  window.tpSetSolverPlanMode = function (value) {
    if (!['Template', 'Normal', 'Aggressive'].includes(value) || state.tpRun) return;
    optState().planModePreview = value;
    renderPlanner();
  };

  function solverManagerId() {
    const mid = state.source === 'manager' ? optHomeManagerId() : '';
    return /^[1-9][0-9]{0,7}$/.test(mid) ? Number(mid) : null;
  }

  function ensureSolverLeagues(force = false) {
    const o = optState(), mid = solverManagerId();
    if (!mid) return;
    const old = o.solverLeagueDirectory;
    if (old?.mid === mid && (old.loading || (!force && Date.now() - old.checked < 300000))) return;
    if (old?.mid !== mid) o.solverLeagueId = null;
    const req = {mid, loading:true, checked:Date.now(), leagues:[]};
    o.solverLeagueDirectory = req;
    api('/api/mini-leagues/' + mid, {timeout:15000, retries:0}).then(data => {
      if (o.solverLeagueDirectory !== req || solverManagerId() !== mid) return;
      const stamp = Number(data?.source_time);
      const age = Date.now()/1000 - stamp;
      if (Number(data?.id) !== mid || !Number.isFinite(stamp) || age < -5 || age > 900 || !Array.isArray(data?.leagues)) {
        req.error = 'Fresh mini-league memberships unavailable';
        o.solverLeagueId = null;
      } else {
        req.leagues = data.leagues.filter(l => l.kind === 'classic' && Number.isInteger(l.id) && l.id > 0 && l.id !== 314);
        if (!req.leagues.some(l => l.id === o.solverLeagueId)) o.solverLeagueId = req.leagues.length === 1 ? req.leagues[0].id : null;
      }
    }).catch(() => { if (o.solverLeagueDirectory === req) { req.error = 'Mini-league directory unavailable'; o.solverLeagueId = null; } })
    .finally(() => {
      req.loading = false; req.checked = Date.now();
      if (state.tpTab === 'solver' && o.planModePreview === 'Normal' && o.solverLeagueDirectory === req) renderPlanner();
    });
  }

  window.tpRefreshSolverLeagues = function () { ensureSolverLeagues(true); renderPlanner(); };
  window.tpSetSolverLeague = function (value) {
    const o = optState(), id = Number(value), d = o.solverLeagueDirectory;
    o.solverLeagueId = d?.mid === solverManagerId() && d.leagues.some(l => l.id === id) ? id : null;
    renderPlanner();
  };

  function legacySolverWindow(cfg) {
    const depth = Math.max(3, Math.min(10, Math.round(Number(cfg.transfer_depth ?? cfg.horizon ?? 10))));
    return { depth, horizon: Math.max(depth, Math.min(10, Math.round(Number(cfg.horizon ?? 10)))) };
  }

  function solverHorizonLimit() {
    const start = Number(tpPath()?.weeks?.[0]?.gw);
    return Number.isInteger(start) && start >= 1 && start <= 38 ? Math.min(10, 39 - start) : 10;
  }

  window.tpSetSolverHorizon = function (value) {
    const n = Number(value);
    if (!Number.isInteger(n) || n < 1 || n > solverHorizonLimit() || state.tpRun) return;
    optState().solverHorizonSelection = n;
    const output = document.getElementById('vxSolverHorizonValue');
    if (output) output.textContent = n + ' GW';
  };

  function solverRequestWindow(cfg, o, startTab) {
    const old = legacySolverWindow(cfg);
    // Preserve byte-equivalent existing requests unless the new range is explicitly used.
    if (startTab !== 'solver' || !Number.isInteger(o.solverHorizonSelection)) return old;
    const horizon = Math.max(1, Math.min(solverHorizonLimit(), o.solverHorizonSelection));
    return { horizon, depth: Math.min(old.depth, horizon) };
  }

  window.tpOptPreviewRecommended = function () {
    const t = state.teamPlanner;
    const id = t?.data?.recommended_path_id;
    if (!id || id === 'baseline' || !t.data.paths?.some(p => p.id === id)) return;
    tpOptPreviewCompareCell(id, 0);
  };

  window.tpToggleSolverConstraints = function () {
    const o = optState();
    const open = o.solverConstraintsOpen || o.solverTab !== 'exclusions';
    o.solverConstraintsOpen = !open;
    if (open) o.solverTab = 'exclusions';
    renderPlanner();
  };

  window.tpRunCustomSolver = async function () {
    if ((state.squad || []).length !== 15) return toast('LOAD A 15-PLAYER SQUAD FIRST');
    if (state.tpRun) return;
    // Start audio and lock overlay synchronously inside the click gesture so browsers never block audio
    vxSolverAudio.startSync();
    vxSolverOverlay.begin();
    const cfg = optSolverCfg();
    const o = optState();
    saveSolverCfg();
    const startTab = state.tpTab || 'planner';
    if(state.source==='manager' && !state.teamStateStatus && typeof syncManager==='function' && state.managerId){await syncManager(true,state.managerId);}
    const sales = {};
    const purchases = {};
    state.squad.forEach(p => {
      sales[p.id] = Math.max(1, optSellingPrice(p));
      const bp = Math.round(Number(p.purchase_price_tenths) || 0);
      if (bp > 0) purchases[p.id] = bp;
    });
    const chipPlanClean = {};
    const chipEntries = Object.entries(o.chipPlan || {});
    if (startTab === 'solver') chipEntries.sort((a,b) => Number(a[1])-Number(b[1]));
    for (const [rawCode, rawGw] of chipEntries) {
      const base = chipBaseCode(rawCode);
      const gv = +rawGw || 0;
      if (CHIP_LABELS[base] && gv > 0) {
        const key = (getHalfForGw(gv) === 2 && chipPlanClean[base] && getHalfForGw(chipPlanClean[base]) === 1) ? `${base}_2` : base;
        chipPlanClean[key] = gv;
      }
    }
    const maxBenchCap = Math.round(Number(cfg.max_bench_value) || 0);
    const { depth, horizon } = solverRequestWindow(cfg, o, startTab);
    const strategy = startTab === 'solver' ? {
      planning_mode: ['Template','Normal','Aggressive'].includes(o.planModePreview) ? o.planModePreview : 'Normal',
      planning_manager_id: solverManagerId(),
      planning_league_id: o.solverLeagueDirectory?.mid === solverManagerId() && o.solverLeagueDirectory?.leagues.some(l => l.id === o.solverLeagueId) ? o.solverLeagueId : null,
    } : {};
    const completed=startTab==='solver'?completedLedger():[];
    const managerState=startTab==='solver'&&state.source==='manager'&&solverManagerId();
    const startGw=solverStartGW();
    if(startTab==='solver'&&managerState&&!startGw)return toast('Refresh the official squad before solving.');
    const ledgerContext=startTab==='solver'&&startGw&&(managerState||completed.length) ? {
      solver_team_state:{kind:managerState?'official':'manual',gw:startGw,
        ...(managerState?{manager_id:solverManagerId()}:{}),completed_moves:completed.map(m=>({...m})),
        ...(managerState&&isManualFtOverride()?{remaining_ft:activeStartingFT(true)}: {})}
    } : {};
    const completedSignature=JSON.stringify(completed),completedContext=o.completedContext;
    await tpFetch({
      ...strategy,...ledgerContext,
      ids: state.squad.map(p => Math.round(Number(p.id))).filter(n => Number.isInteger(n) && n > 0),
      bank: Math.max(0, Math.min(2000, Math.round(Number(state.bank) || 0))),
      free_transfers: Math.max(0, Math.min(5, Math.round(Number(activeStartingFT(startTab==='solver')) ?? 1))),
      horizon,
      baseline_only: false,
      sale_prices: sales,
      purchase_prices: purchases,
      unverified_sell_ids: state.squad.filter(p => p.sale_price_status === "unknown").map(p => p.id),
      used: Array.isArray(state.history?.chips) ? state.history.chips : null,
      xmins_overrides: state.overrides,
      locked_ids: (cfg.locks || []).map(Number).filter(n => n > 0),
      banned_ids: (cfg.bans || []).map(Number).filter(n => n > 0),
      custom_solver: {
        solver_mode: cfg.solver_mode || 'ev',
        max_hits: Math.max(0, Math.min(3, +cfg.max_hits || 0)),
        rank_mode: cfg.rank_mode || 'balanced',
        min_xmins: Math.max(0, Math.min(90, +cfg.min_xmins || 55)),
        search_horizon: depth,
        gamma: Math.max(0.7, Math.min(1.0, +cfg.gamma || 0.90)),
        hit_value: Math.max(2, Math.min(10, +cfg.hit_value || 4)),
        disruption_prob: Math.max(0, Math.min(0.5, cfg.disruption_prob == null ? 0.15 : +cfg.disruption_prob)),
        ft_value: Math.max(0.5, Math.min(3.5, cfg.ft_value == null ? 1.75 : +cfg.ft_value)),
        bank_value: Math.max(0, Math.min(0.5, cfg.bank_value == null ? 0.10 : +cfg.bank_value)),
        max_bench_value: maxBenchCap > 0 ? maxBenchCap : null,
        use_calibration: cfg.use_calibration === true,
        auto_chips: !Object.keys(chipPlanClean).length && (startTab === 'solver' && !o.solverChipExplicit ? true : !!o.autoChips),
        avoid_team_ids: (cfg.avoid_teams || []).map(Number).filter(n => n > 0),
        force_sell_ids: (cfg.force_sells || []).map(Number).filter(n => n > 0),
        forced_moves: (cfg.forced_moves || []).map(m => ({ gw: +m.gw, out_id: +m.out_id, in_id: +m.in_id })),
        ...(startTab==='solver'&&cfg.target_buys.length?{target_buy_ids:cfg.target_buys.map(Number)}:{}),
        chip_plan: chipPlanClean,
      },
    }, '10-GW SOLVE COMPLETE');
    const t = state.teamPlanner;
    if (t) {
      if(t.data?.team_state&&!state.tpError){o.lastCompletedContext=completedContext;o.lastCompletedSignature=completedSignature;}
      state.tpTab = startTab === 'solver' ? 'solver' : 'planner';
      renderPlanner();
    }
  };

  window.tpOptApplyBlend = function (model, weightVal) {
    const o = optState();
    if (model != null) o.blendModel = model;
    if (weightVal != null) o.blendWeight = Math.max(0, Math.min(100, +weightVal));
    try { localStorage.setItem(OPT_BLEND_KEY, JSON.stringify({ model: o.blendModel, weight: o.blendWeight })); } catch (_) {}
    if (o.blendModel !== 'canonical' && state.teamPlanner?.data?.candidates) {
      const mult = o.blendModel === 'conservative' ? 0.92 : o.blendModel === 'ceiling' ? 1.05 : 1.0;
      const wFactor = o.blendWeight / 100;
      const nextOv = { ...(state.overrides || {}) };
      (tpEffective()?.all_players || []).forEach(p => {
        const baseXm = +p.xmins || 80;
        const target = Math.max(0, Math.min(90, Math.round(baseXm * (1 - wFactor + wFactor * mult))));
        if (Math.abs(target - baseXm) >= 2) nextOv[String(p.id)] = target;
      });
      state.overrides = nextOv;
      try { localStorage.setItem('vortex_v4_xmins', JSON.stringify(state.overrides)); } catch (_) {}
    }
    renderPlanner();
  };

  window.tpOptSyncManagerId = async function () {
    const raw = optHomeManagerId();
    if (!raw) return toast('SET MANAGER ID ON HOME TAB FIRST');
    toast(`SYNCING HOME MANAGER #${raw}…`);
    const ok = await syncManager(true, raw);
    if (ok && (state.squad || []).length === 15) {
      state.teamPlanner = null;
      await tpLoad(false);
    } else {
      renderPlanner();
    }
  };

  window.tpOptImportJson = async function () {
    const o = optState();
    const ta = document.getElementById('tpPasteJsonArea');
    const rawText = (ta?.value || '').trim();
    if (!rawText) {
      o.pasteError = 'Paste JSON from FPL API (my-team or picks) or a 15-ID array.';
      renderPlanner();
      return;
    }
    try {
      const parsed = JSON.parse(rawText);
      let ids = [];
      let bank = state.bank || 0;
      let ft = plannerWallet().ft ?? 1;
      if (Array.isArray(parsed)) {
        ids = parsed.map(x => Number(typeof x === 'object' ? (x.element || x.id) : x)).filter(n => Number.isInteger(n) && n > 0);
      } else if (parsed && typeof parsed === 'object') {
        if (Array.isArray(parsed.picks)) {
          ids = parsed.picks.map(x => Number(x.element || x.id)).filter(n => Number.isInteger(n) && n > 0);
        } else if (Array.isArray(parsed.ids)) {
          ids = parsed.ids.map(Number).filter(n => Number.isInteger(n) && n > 0);
        }
        if (parsed.transfers && parsed.transfers.bank != null) bank = Math.max(0, Number(parsed.transfers.bank) || 0);
        else if (parsed.entry_history && parsed.entry_history.bank != null) bank = Math.max(0, Number(parsed.entry_history.bank) || 0);
        if (parsed.transfers && parsed.transfers.limit != null && parsed.transfers.made != null) {
          ft = Math.max(0, Math.min(5, Number(parsed.transfers.limit) - Number(parsed.transfers.made)));
        }
      }
      if (ids.length !== 15) {
        o.pasteError = `Found ${ids.length} player ID(s); expected 15 valid FPL player IDs.`;
        renderPlanner();
        return;
      }
      o.pasteError = '';
      o.pasteModalOpen = false;
      const sqRes = await api('/api/squad', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ ids, horizon: 10, xmins_overrides: state.overrides || {} }),
      });
      if ((sqRes.players || []).length !== 15) {
        throw Error(sqRes.error || 'Imported JSON is not a valid 15-player FPL squad.');
      }
      state.squad = sqRes.players;
      state.lineup = sqRes.lineup;
      state.bank = bank;
      state.gw = sqRes.gw || state.gw;
      localStorage.setItem(PLANNER_FT_KEY, String(Math.max(0, Math.min(5, ft))));
      state.teamPlanner = null;
      if (typeof saveSnapshot === 'function') saveSnapshot();
      toast('Imported 15-player squad JSON');
      await tpLoad(false);
    } catch (e) {
      o.pasteError = e.message || 'Invalid JSON format.';
      renderPlanner();
    }
  };

  function renderPriceSparkline(p) {
    const pp = p.price_pressure || {};
    const score = Number(pp.score || 0);
    const ti = Number(p.transfers_in_event || 0);
    const to = Number(p.transfers_out_event || 0);
    const net = Number(pp.net ?? (ti - to));
    const slope = Math.max(-1, Math.min(1, (score ? score / 100 : net / 80000)));
    const pts = [0, 0.25, 0.52, 0.78, 1].map((t, i) => {
      const y = 14 - slope * 9 * Math.pow(t, 0.85);
      return `${2 + i * 13},${Math.max(2, Math.min(18, y)).toFixed(1)}`;
    });
    const stroke = slope >= 0.12 ? 'var(--ds-mint, #34D399)' : (slope <= -0.12 ? '#FB7185' : 'var(--ds-text-muted, #94A3B8)');
    return `<svg class="tp-spark" viewBox="0 0 56 20" width="56" height="20" aria-hidden="true">`
      + `<line x1="0" y1="14" x2="56" y2="14" stroke="currentColor" stroke-opacity="0.18" stroke-dasharray="2 2"/>`
      + `<polyline fill="none" stroke="${stroke}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" points="${pts.join(' ')}"/>`
      + `</svg>`;
  }

  window.tpOptSortPrices = function (key) {
    const o = optState();
    if (o.pricesSortKey === key) o.pricesSortDir = -(o.pricesSortDir || -1);
    else {
      o.pricesSortKey = key;
      o.pricesSortDir = -1;
    }
    renderPlanner();
  };

  function priceMetrics(p) {
    const pp = p.price_pressure || {};
    const ti = Number(p.transfers_in_event || 0);
    const to = Number(p.transfers_out_event || 0);
    const net = Number(pp.net ?? (ti - to));
    const score = pp.score != null ? Number(pp.score) : Math.max(-150, Math.min(150, Math.round(net / 900)));
    const label = String(pp.label || (score >= 90 ? 'HOT RISE' : score >= 40 ? 'RISE WATCH' : score <= -90 ? 'HOT FALL' : score <= -40 ? 'FALL WATCH' : 'STABLE')).toUpperCase();
    const netTxt = Math.abs(net) >= 1000
      ? `${net >= 0 ? '+' : ''}${(net / 1000).toFixed(1)}K`
      : `${net >= 0 ? '+' : ''}${Math.round(net)}`;
    return { net, score, label, netTxt };
  }

  function renderPricesSubtab(activeEntry) {
    const o = optState();
    const t = state.teamPlanner;
    const s = tpEffective();
    const wi = t?.wi || 0;
    const q = (o.pricesQ || '').toLowerCase().trim();
    const ownedIds = new Set((s?.all_players || []).map(p => +p.id));
    const sortKey = o.pricesSortKey || 'pressure';
    const sortDir = o.pricesSortDir || -1;
    const candMap = new Map((t?.data?.candidates || []).map(c => [+c.id, c]));

    const sorter = (a, b) => {
      const ma = priceMetrics(a);
      const mb = priceMetrics(b);
      let av = 0;
      let bv = 0;
      if (sortKey === '24h') {
        av = ma.net;
        bv = mb.net;
      } else if (sortKey === 'outlook') {
        av = ma.score;
        bv = mb.score;
      } else {
        av = Math.abs(ma.score);
        bv = Math.abs(mb.score);
      }
      if (av === bv) return Math.abs(mb.net) - Math.abs(ma.net);
      return sortDir * (av - bv);
    };

    const renderRow = (p, tagLabel) => {
      const m = priceMetrics(p);
      const dirCls = m.score > 12 ? 'is-pos' : (m.score < -12 ? 'is-neg' : 'is-flat');
      const own = ownedIds.has(+p.id);
      const outlookCls = m.label.includes('RISE') ? 'is-rise' : (m.label.includes('FALL') ? 'is-fall' : 'is-flat');
      const subTag = tagLabel || (own ? 'XI' : '');
      return `<tr class="${own ? 'is-owned' : ''}" onclick="mpProfile(${p.id},'optimization')">`
        + `<td class="tp-pr-pcell"><div class="tp-pr-player">${imgTag(p, 'tp-mini-pic')}<div class="tp-pr-meta"><b>${optStatusIcon(p)}${optEsc(p.name)}</b><small>${optEsc(p.team_short)} · ${optEsc(p.position)} · ${money(p.price_tenths)}${subTag ? ` · ${optEsc(subTag)}` : ''}</small></div></div></td>`
        + `<td class="num tp-pr-flow"><div class="tp-pr-flowbox">${renderPriceSparkline(p)}<small class="${dirCls}">${optEsc(m.netTxt)}</small></div></td>`
        + `<td class="num tp-pr-presscell"><span class="tp-pr-pct ${dirCls}">${m.score >= 0 ? '+' : ''}${m.score.toFixed(1)}%</span></td>`
        + `<td class="num tp-pr-outcell"><span class="tp-pr-outlook ${outlookCls}">${optEsc(m.label)}</span></td>`
        + `</tr>`;
    };

    // Left panel: Selected Current Team / Draft squad players (auto-updates when clicking any draft row)
    const activeWeek = (activeEntry?.weeks || [])[wi] || s;
    const baseSquad = (activeWeek?.all_players || s?.all_players || []).slice();
    const seenSq = new Set(baseSquad.map(x => +x.id));
    const draftTagMap = new Map();
    (activeEntry?.weeks || []).forEach(wk => {
      (wk.transfers || []).forEach(tr => {
        const inId = +tr.in_id;
        if (!inId) return;
        if (!draftTagMap.has(inId)) draftTagMap.set(inId, `GW${wk.gw} IN`);
        if (!seenSq.has(inId) && candMap.has(inId)) {
          seenSq.add(inId);
          baseSquad.push(candMap.get(inId));
        }
      });
    });
    const squadList = baseSquad.sort(sorter);
    const squadHeading = activeEntry
      ? `${activeEntry.letter} · ${String(activeEntry.label || 'CURRENT TEAM').toUpperCase()}`
      : 'CURRENT TEAM';

    // Right panel: Market Movers preview + Next button to full main menu Prices page
    const posFilter = o.pricesPos || 'ALL';
    const dirFilter = o.pricesDir || 'all';
    const filteredMarket = (t?.data?.candidates || [])
      .filter(p => {
        if (q && ![p.name, p.first_name, p.second_name, p.team_short, p.position].join(' ').toLowerCase().includes(q)) return false;
        if (posFilter !== 'ALL' && p.position !== posFilter) return false;
        const m = priceMetrics(p);
        if (dirFilter === 'rise' && m.score <= 0) return false;
        if (dirFilter === 'fall' && m.score >= 0) return false;
        return true;
      })
      .slice()
      .sort(sorter);
    const marketPreviewLimit = 25;
    const marketList = filteredMarket.slice(0, marketPreviewLimit);
    const totalMovers = filteredMarket.length;

    const thSort = (key, label) => `<button type="button" class="tp-thbtn ${sortKey === key ? 'is-sorted' : ''}" onclick="tpOptSortPrices('${key}')">${label}${sortKey === key ? (sortDir > 0 ? ' ↑' : ' ↓') : ' ⌄'}</button>`;

    const squadBody = squadList.map(p => renderRow(p, draftTagMap.get(+p.id) || '')).join('') || `<tr><td colspan="4" class="tp-empty-cell">NO SQUAD PRICE RECORDS.</td></tr>`;
    const marketBody = marketList.map(p => renderRow(p, ownedIds.has(+p.id) ? 'XI' : '')).join('') || `<tr><td colspan="4" class="tp-empty-cell">NO MATCHING MARKET MOVERS.</td></tr>`;

    return `<div class="tp-prices-split">`
      + `<div class="tp-pr-pane">`
      + `<div class="tp-pr-head"><h4>${optEsc(squadHeading)}</h4><span class="tp-pr-sub">${squadList.length} PLAYERS</span></div>`
      + `<div class="tpTableWrap tp-pr-wrap"><table class="tpTable tp-pr-table"><colgroup><col class="tp-pr-col-p"><col class="tp-pr-col-f"><col class="tp-pr-col-r"><col class="tp-pr-col-o"></colgroup><thead><tr><th>PLAYER</th><th class="num">${thSort('24h', 'FLOW')}</th><th class="num">${thSort('pressure', 'PRESS')}</th><th class="num">${thSort('outlook', 'OUTLOOK')}</th></tr></thead><tbody>${squadBody}</tbody></table></div>`
      + `</div>`
      + `<div class="tp-pr-pane">`
      + `<div class="tp-pr-head"><h4>Market Movers</h4><div class="tp-pr-tools"><input id="tpPriceQ" class="input tp-pr-search" placeholder="SEARCH…" value="${optEsc(o.pricesQ)}" oninput="state.tpOpt.pricesQ=this.value;renderPlanner()"><button type="button" class="tp-pr-filtbtn ${o.pricesFilterOpen || posFilter !== 'ALL' || dirFilter !== 'all' ? 'active' : ''}" onclick="state.tpOpt.pricesFilterOpen=!state.tpOpt.pricesFilterOpen;renderPlanner()" title="Filter market" aria-label="Filter market"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 5h14M6 10h8M8 15h4"/></svg></button></div></div>`
      + (o.pricesFilterOpen ? `<div class="tp-pr-filterbar"><div class="tp-seg">${['ALL', 'GK', 'DEF', 'MID', 'FWD'].map(pos => `<button type="button" class="${posFilter === pos ? 'active' : ''}" onclick="state.tpOpt.pricesPos='${pos}';renderPlanner()">${pos}</button>`).join('')}</div><div class="tp-seg">${[['all', 'ALL'], ['rise', 'RISERS'], ['fall', 'FALLERS']].map(([k, l]) => `<button type="button" class="${dirFilter === k ? 'active' : ''}" onclick="state.tpOpt.pricesDir='${k}';renderPlanner()">${l}</button>`).join('')}</div></div>` : '')
      + `<div class="tpTableWrap tp-pr-wrap"><table class="tpTable tp-pr-table"><colgroup><col class="tp-pr-col-p"><col class="tp-pr-col-f"><col class="tp-pr-col-r"><col class="tp-pr-col-o"></colgroup><thead><tr><th>PLAYER</th><th class="num">${thSort('24h', 'FLOW')}</th><th class="num">${thSort('pressure', 'PRESS')}</th><th class="num">${thSort('outlook', 'OUTLOOK')}</th></tr></thead><tbody>${marketBody}</tbody></table></div>`
      + `<div class="tp-pr-foot"><span class="tp-pr-count">TOP ${marketList.length} OF ${totalMovers} MOVERS</span><button type="button" class="tp-pr-nextbtn" onclick="tpOptOpenMainPrices()">NEXT · ALL PRICES →</button></div>`
      + `</div>`
      + `</div>`;
  }

  function playerEoPct(p, eoMap) {
    const serverEo = eoMap && eoMap[String(p.id)];
    if (serverEo != null && Number.isFinite(Number(serverEo))) return Number(serverEo);
    if (typeof ownershipEoEstimate === 'function') return Number(ownershipEoEstimate(p)) || 0;
    return Number(p.selected_by_percent || 0);
  }

  function playerRiskSwingPts(p, wi, isHorizon, weeksCount) {
    const wks = p.weeks || [];
    if (!isHorizon) return Number(wks[wi]?.xpts ?? p.next_xpts ?? 0);
    let sum = 0;
    for (let i = wi; i < Math.min(wks.length, wi + weeksCount); i++) {
      sum += Number(wks[i]?.xpts || 0);
    }
    return sum;
  }

  function renderRiskSubtab(activeEntry) {
    const o = optState();
    const t = state.teamPlanner;
    const p = tpPath();
    const s = tpEffective();
    const wi = t?.wi || 0;
    const scope = o.riskScope === 'horizon' ? 'horizon' : 'gw';
    const isHorizon = scope === 'horizon';
    const baselineMode = o.riskBaseline === 'current' ? 'current' : 'field';
    const weeks = activeEntry?.weeks || p?.weeks || [];
    const curW = weeks[wi] || s || {};
    const gwNum = curW.gw || s?.gw || '';
    const horizonLen = Math.max(1, weeks.length - wi);
    const eoMap = t?.data?.eo_map || {};
    const fieldUnavailable = t?.data?.eo_source === 'not_verified' && baselineMode === 'field';

    const baseWeeks = (t?.data?.paths?.[0]?.weeks) || [];
    const baseCurW = baseWeeks[wi] || {};
    const baseOwnedMap = new Map();
    if (baselineMode === 'current') {
      (baseCurW.starters || []).forEach(bp => baseOwnedMap.set(+bp.id, +bp.id === +baseCurW.captain_id ? 200 : 100));
    }

    const allSq = s?.all_players || [];
    const ownedIds = new Set(allSq.map(x => +x.id));
    const starterIds = new Set((s?.starters || []).map(x => +x.id));
    const capId = +(s?.captain_id || 0);
    const viceId = +(s?.vice_id || 0);

    const diffItems = (fieldUnavailable ? [] : allSq).map(x => {
      const isStarter = starterIds.has(+x.id);
      const isCap = +x.id === capId;
      const isVice = +x.id === viceId;
      const myEo = isCap ? 200 : (isStarter ? 100 : 0);
      const refEo = baselineMode === 'current'
        ? (baseOwnedMap.get(+x.id) || 0)
        : playerEoPct(x, eoMap);
      const netEo = myEo - refEo;
      const xp = playerRiskSwingPts(x, wi, isHorizon, horizonLen);
      const swing = Math.abs(netEo / 100) * xp;
      return { p: x, eo: playerEoPct(x, eoMap), refEo, netEo, swing, isCap, isVice, isBench: !isStarter };
    })
      .filter(it => it.netEo >= 0 || !it.isBench)
      .sort((a, b) => (o.riskDiffSortDir || -1) * (a.swing - b.swing));

    const maxDiffNet = Math.max(25, ...diffItems.map(x => Math.abs(x.netEo)));
    const diffRows = diffItems.map(it => {
      const x = it.p;
      const tag = it.isCap ? '<span class="tp-rk-tag is-c">C</span>' : (it.isVice ? '<span class="tp-rk-tag is-v">V</span>' : (it.isBench ? '<span class="tp-rk-tag is-b">BENCH</span>' : ''));
      const barPct = Math.min(100, Math.round((Math.abs(it.netEo) / maxDiffNet) * 100));
      const netSign = it.netEo >= 0 ? '+' : '';
      return `<button type="button" class="tp-rk-row" onclick="mpProfile(${x.id},'optimization')">`
        + `<div class="tp-rk-p">${imgTag(x, 'tp-mini-pic')}<div class="tp-rk-meta"><b>${optStatusIcon(x)}${optEsc(x.name)}${tag}${optAvailBadgeHtml(x, wi, { compact: true })}</b><small>${optEsc(x.team_short)} · ${optEsc(x.position)} · EO ${Math.round(it.eo)}%</small></div></div>`
        + `<div class="tp-rk-net"><div class="tp-rk-track"><div class="tp-rk-bar is-pos" style="width:${barPct}%"></div></div><span class="${it.netEo >= 0 ? 'is-pos' : 'is-neg'}">${netSign}${Math.round(it.netEo)}%</span></div>`
        + `<div class="tp-rk-swing">±${it.swing.toFixed(1)}</div>`
        + `</button>`;
    }).join('') || `<p class="tp-empty-cell">NO VERIFIED COHORT EO AVAILABLE.</p>`;

    const threatItems = (fieldUnavailable ? [] : (t?.data?.candidates || []))
      .filter(c => !ownedIds.has(+c.id))
      .map(c => {
        const eo = playerEoPct(c, eoMap);
        const refEo = baselineMode === 'current' ? (baseOwnedMap.get(+c.id) || eo * 0.5) : eo;
        const netEo = -refEo;
        const xp = playerRiskSwingPts(c, wi, isHorizon, horizonLen);
        const swing = (Math.abs(netEo) / 100) * xp;
        return { p: c, eo, netEo, swing };
      })
      .filter(it => it.swing >= 0.05)
      .sort((a, b) => (o.riskThreatSortDir || -1) * (a.swing - b.swing))
      .slice(0, 45);

    const maxThreatNet = Math.max(25, ...threatItems.map(x => Math.abs(x.netEo)));
    const threatRows = threatItems.map(it => {
      const fp = it.p;
      const barPct = Math.min(100, Math.round((Math.abs(it.netEo) / maxThreatNet) * 100));
      return `<button type="button" class="tp-rk-row" onclick="mpProfile(${fp.id},'optimization')">`
        + `<div class="tp-rk-p">${imgTag(fp, 'tp-mini-pic')}<div class="tp-rk-meta"><b>${optStatusIcon(fp)}${optEsc(fp.name)}${optAvailBadgeHtml(fp, wi, { compact: true })}</b><small>${optEsc(fp.team_short)} · ${optEsc(fp.position)} · EO ${Math.round(it.eo)}%</small></div></div>`
        + `<div class="tp-rk-net"><div class="tp-rk-track"><div class="tp-rk-bar is-neg" style="width:${barPct}%"></div></div><span class="is-neg">${Math.round(it.netEo)}%</span></div>`
        + `<div class="tp-rk-swing">±${it.swing.toFixed(1)}</div>`
        + `</button>`;
    }).join('') || `<p class="tp-empty-cell">NO VERIFIED FIELD THREAT DATA AVAILABLE.</p>`;

    const mc = p?.mc_gw1;
    const gwEv = Number(curW.score_net ?? curW.score ?? 0);
    const gwSd = mc && mc.std != null ? Number(mc.std) : null;
    const horEv = Number(activeEntry?.evalScore ?? p?.horizon_score ?? 0);
    const horSd = p?.horizon_std != null ? Number(p.horizon_std) : null;
    const mode = String(optSolverCfg().rank_mode || p?.style || 'balanced').toLowerCase();
    const stanceLabel = mode === 'protect' || mode === 'safe'
      ? 'SHIELD'
      : (mode === 'chase' || mode === 'upside' ? 'ATTACKING' : 'BALANCED');
    const activeCell = mode === 'protect' || mode === 'safe' ? 3 : (mode === 'chase' || mode === 'upside' ? 7 : 5);
    const stanceNote = `GW${gwNum}: ${p?.label || 'VORTEX XI'}`;

    const spectrumHtml = Array.from({ length: 11 }, (_, idx) => {
      const cls = idx === activeCell ? 'is-active' : (idx < 4 ? 'is-low' : (idx > 6 ? 'is-high' : 'is-mid'));
      return `<span class="tp-rk-tick ${cls}"></span>`;
    }).join('');

    const eoLabel = isHorizon ? 'HORIZON NET EO' : `GW${gwNum} NET EO`;

    return `<div class="tp-risk-panel">`
      + `<div class="tp-rk-benchbar">`
      + `<select class="input tp-rk-sel" aria-label="Risk comparison baseline" onchange="state.tpOpt.riskBaseline=this.value;renderPlanner()">`
      + `<option value="field" ${baselineMode === 'field' ? 'selected' : ''}>VS FIELD EO</option>`
      + `<option value="current" ${baselineMode === 'current' ? 'selected' : ''}>VS CURRENT XI</option>`
      + `</select>`
      + `<div class="tp-rk-krow"><span>GW${gwNum}</span><b>${gwEv.toFixed(1)}</b><small>EV</small><span class="tp-rk-dot">·</span><b>${gwSd==null?'N/A':'±'+gwSd.toFixed(1)}</b><small>SD</small></div>`
      + `<div class="tp-rk-krow"><span>HORIZON</span><b>${horEv.toFixed(1)}</b><small>VORTEX</small><span class="tp-rk-dot">·</span><b>${horSd==null?'N/A':'±'+horSd.toFixed(1)}</b><small>SD</small></div>`
      + `<div class="tp-seg tp-rk-scope"><button type="button" class="${!isHorizon ? 'active' : ''}" onclick="state.tpOpt.riskScope='gw';renderPlanner()">GW${gwNum}</button><button type="button" class="${isHorizon ? 'active' : ''}" onclick="state.tpOpt.riskScope='horizon';renderPlanner()">HORIZON</button></div>`
      + `<div class="tp-rk-stance"><div class="tp-rk-stance-txt"><b>${stanceLabel}</b><small>${optEsc(stanceNote)}</small></div><div class="tp-rk-spectrum" aria-label="Risk stance">${spectrumHtml}</div></div>`
      + `</div>`
      + `<div class="tp-risk-split tp-rk-split2">`
      + `<div class="tp-risk-section tp-rk-col">`
      + `<div class="tp-rk-colhead"><h4>Squad Differentials <span>(${diffItems.length})</span></h4></div>`
      + `<div class="tp-rk-tblhead"><span>PLAYER</span><span>${eoLabel}</span><button type="button" class="tp-thbtn is-sorted" onclick="state.tpOpt.riskDiffSortDir=-(state.tpOpt.riskDiffSortDir||-1);renderPlanner()">SWING ${(o.riskDiffSortDir || -1) > 0 ? '↑' : '↓'}</button></div>`
      + `<div class="tp-rk-list">${diffRows}</div>`
      + `</div>`
      + `<div class="tp-risk-section tp-rk-col">`
      + `<div class="tp-rk-colhead"><h4>Field Threats <span>(${threatItems.length})</span></h4></div>`
      + `<div class="tp-rk-tblhead"><span>PLAYER</span><span>${eoLabel}</span><button type="button" class="tp-thbtn is-sorted" onclick="state.tpOpt.riskThreatSortDir=-(state.tpOpt.riskThreatSortDir||-1);renderPlanner()">SWING ${(o.riskThreatSortDir || -1) > 0 ? '↑' : '↓'}</button></div>`
      + `<div class="tp-rk-list">${threatRows}</div>`
      + `</div>`
      + `</div></div>`;
  }

  function renderTransfersSubtab(activeEntry) {
    const t = state.teamPlanner;
    const o = optState();
    const byId = id => tpPlayerById(id);
    const pendingPlan = (!o.showSolvedRow && o.pendingSolvePlanId)
      ? (t.data?.paths || []).find(p => p.id === o.pendingSolvePlanId)
      : null;
    const weeks = (pendingPlan?.weeks?.length ? pendingPlan.weeks : activeEntry?.weeks) || [];
    if (!weeks.length) {
      return `<div class="tp-empty-transfers"><p>NO GAMEWEEK SCHEDULE AVAILABLE.</p></div>`;
    }

    const baseWeeks = t.data?.paths?.[0]?.weeks || [];
    const estActive = isFtEstimated();
    const rows = weeks.map((w, i) => {
      const ms = w.transfers || [];
      const chip = w.active_chip;
      const ftStep = vxStepFT(w.ft_before, ms.length, chip);
      const baseNet = +(baseWeeks[i]?.score_net ?? w.score_net);
      const cum = w.cum_vs_hold ?? (w.score_net - baseNet);
      const movesHtml = ms.length
        ? ms.map(m => {
            const po = byId(m.out_id) || { id: m.out_id, name: m.out };
            const pi = byId(m.in_id) || { id: m.in_id, name: m.in };
            return `<span class="tp-move-chip">${imgTag(po, 'tp-micro-pic')}<span class="tp-out">${optStatusIcon(po)}${optEsc(m.out)}${optAvailBadgeHtml(po, i, { compact: true })}</span><span class="tp-arrow">→</span>${imgTag(pi, 'tp-micro-pic')}<span class="tp-in">${optStatusIcon(pi)}${optEsc(m.in)}${optAvailBadgeHtml(pi, i, { compact: true })}</span></span>`;
          }).join('')
        : `<span class="tp-roll-pill">${chip === 'WC' ? 'WILDCARD ACTIVE' : (chip === 'FH' ? 'FREE HIT ACTIVE' : (chip ? `${CHIP_LABELS[chip] || chip} ACTIVE` : 'ROLL TRANSFER'))}</span>`;
      const estTag = (i === 0 && estActive) ? ` <em class="tp-ft-tag is-est" title="Estimated from incomplete FPL history">estimated</em>` : '';
      const milestoneTag = +w.gw === 19
        ? `<span class="tp-gw-milestone">1st set expires</span>`
        : (+w.gw === 20 ? `<span class="tp-gw-milestone">Fresh chip set</span>` : '');
      const capObj = byId(w.captain_id);
      const capTag = capObj ? ` · C: ${optEsc(capObj.name)}` : '';
      const metaHtml = `FT ${ftStep.ftBefore}→${ftStep.ftAfter}${ftStep.isFreeChip ? ` (${optEsc(chip)} held)` : ''}${estTag}${capTag} · ${money(w.bank)} ITB${ftStep.hits ? ` · <b class="tp-hit-txt">-${ftStep.hitCost} HIT</b>` : ''}`;
      return `<button type="button" class="tpRec tpRec-1line ${i === t.wi ? 'active' : ''}" onclick="tpGoWeek(${i})">`
        + `<span class="tp-rec-gw-1"><b>GW ${w.gw}${milestoneTag}</b>${chip ? `<em class="tp-chip-tag">${chip}</em>` : ''}<small>${(+w.score_net || 0).toFixed(1)} XP</small></span>`
        + `<span class="tp-rec-act-1">${movesHtml}</span>`
        + `<span class="tp-rec-meta-1">${metaHtml}</span>`
        + `<span class="tp-rec-cum-1 ${cum >= 0 ? 'is-pos' : 'is-neg'}"><b>${cum >= 0 ? '+' : ''}${cum.toFixed(1)}</b><small>VS HOLD</small></span>`
        + `</button>`;
    }).join('');
    return `<div class="tp-rec-list tp-rec-zebra">${rows}</div>`;
  }

  function buildDraftMatrixEntries() {
    const t = state.teamPlanner;
    const o = optState();
    const paths = t?.data?.paths || [];
    const saved = getSavedDrafts();
    const entries = [];
    const gamma = Math.max(0.75, Math.min(0.98, +optSolverCfg().gamma || 0.90));

    const mkEntry = ({ kind, id, label, accentIdx, basePath, manualMap, chipPlan, isSelected }) => {
      const rawWeeks = basePath?.weeks || [];
      const seedFt = (basePath?.id === 'baseline' || (isSelected && isManualFtOverride())) ? activeStartingFT() : null;
      const weeks = buildCascadedWeeks(basePath, manualMap, chipPlan, seedFt);
      const grossTotal = weeks.reduce((acc, w) => acc + (+w?.score_net || 0), 0);
      const edited = rawWeeks.some((w, wi) => manualMap?.[basePath.id + ':' + wi]
        || (weeks[wi]?.active_chip || '') !== (w.active_chip || '')
        || (weeks[wi]?.ft_before !== w.ft_before));
      const evalScore = !edited && Number.isFinite(basePath?.decayed_objective)
        ? basePath.decayed_objective
        : weeks.reduce((acc, w, wi) => acc + (+w?.score_net || 0) * Math.pow(gamma, wi), 0);
      const mc = basePath?.mc_gw1;
      const relRisk = mc && mc.p90 != null && mc.p10 != null ? Math.max(4.0, (Number(mc.p90) - Number(mc.p10)) / 2) : null;
      return {
        kind,
        id,
        letter: String.fromCharCode(65 + entries.length),
        label,
        accent: DRAFT_ACCENTS[accentIdx % DRAFT_ACCENTS.length],
        weeks,
        grossTotal,
        evalScore,
        relRisk,
        isSelected,
      };
    };

    // Row A: CURRENT TEAM (baseline current team 10-GW projection with auto-XI per GW)
    const baselinePath = paths.find(p => p.id === 'baseline') || paths[0];
    if (baselinePath) {
      const baseSel = !o.activeDraftId && (t.selected === baselinePath.id || !o.showSolvedRow);
      entries.push(mkEntry({
        kind: 'route',
        id: baselinePath.id,
        label: 'CURRENT TEAM',
        accentIdx: 0,
        basePath: baselinePath,
        manualMap: t.manual || {},
        chipPlan: baseSel ? (o.chipPlan || {}) : {},
        isSelected: baseSel,
      }));
    }

    // Show solved route ONLY if RUN SOLVE was executed (keeps legacy VORTEX SOLVE & Plan 1..3 accessible)
    const solvedCustom = paths.find(p => p.id === 'plan-1') || paths.find(p => p.id === 'custom-solver');
    if (solvedCustom && o.showSolvedRow) {
      const isSolvedSelected = !o.activeDraftId && (t.selected === solvedCustom.id || paths.some(p => p.id !== 'baseline' && p.id === t.selected));
      const activeSolvedPath = (isSolvedSelected ? paths.find(p => p.id === t.selected) : null) || solvedCustom;
      entries.push(mkEntry({
        kind: 'route',
        id: activeSolvedPath.id,
        label: activeSolvedPath.is_top_plan ? `VORTEX · ${String(activeSolvedPath.label || 'PLAN 1').toUpperCase()}` : 'VORTEX SOLVE',
        accentIdx: entries.length,
        basePath: activeSolvedPath,
        manualMap: isSolvedSelected ? (t.manual || {}) : {},
        chipPlan: isSolvedSelected ? (o.chipPlan || {}) : {},
        isSelected: isSolvedSelected,
      }));
    }

    // Additional user drafts added via "+ ADD DRAFT" or saved from Compare (Draft B, Draft C...)
    saved.forEach((d) => {
      const bp = d.pathSnapshot
        ? optHydratePathSnapshot(d.pathSnapshot)
        : (paths.find(p => p.id === d.selected) || baselinePath || paths[0]);
      if (!bp) return;
      const isSel = o.activeDraftId === d.id;
      entries.push(mkEntry({
        kind: 'draft',
        id: d.id,
        label: String(d.name || `DRAFT ${String.fromCharCode(65 + entries.length)}`).toUpperCase(),
        accentIdx: entries.length,
        basePath: bp,
        manualMap: isSel ? (t.manual || {}) : (d.manual || {}),
        chipPlan: isSel ? (o.chipPlan || {}) : (d.chipPlan || {}),
        isSelected: isSel,
      }));
    });

    return entries;
  }

  function renderPlannerTab() {
    const t = state.teamPlanner;
    const o = optState();
    const isBb = !!(window.VX_UI_FIX_BB && typeof window.vxBbRenderAdvisor === 'function');
    const validSubs = isBb ? ['advisor', 'transfers', 'prices', 'risk'] : ['transfers', 'prices', 'risk'];
    const sub = validSubs.includes(state.tpSubTab) ? state.tpSubTab : (isBb ? 'advisor' : 'transfers');
    state.tpSubTab = sub;
    if (typeof window.vxBbEnsureTabIntel === 'function') window.vxBbEnsureTabIntel('planner', sub);
    const busy = !!state.tpRun;
    const entries = buildDraftMatrixEntries();
    const activeEntry = entries.find(e => e.isSelected) || entries[0];
    const gws = activeEntry?.weeks || tpPath()?.weeks || [];

    const draftRowsHtml = entries.map((entry) => {
      const rowCls = entry.isSelected ? 'is-selected' : '';
      const gwCellsHtml = entry.weeks.map((w, wi) => {
        const moves = (w.transfers || []).length;
        const chip = w.active_chip;
        const ftBef = +w.ft_before || 1;
        const subLine = chip ? `${chip}/${ftBef}` : (moves > 0 ? `${moves}T/${ftBef}` : `-/${ftBef}`);
        const cellActive = entry.isSelected && wi === t.wi ? 'is-cur-gw' : '';
        return `<td>`
          + `<button type="button" class="tp-mx-pill ${entry.isSelected ? 'is-row-sel' : ''} ${cellActive}" onclick="tpOptSelectMatrixCell('${entry.kind}','${optEsc(entry.id)}',${wi})" title="INSPECT ${optEsc(entry.label)} · GW${w.gw}">`
          + `<b>${(+w.score_net || 0).toFixed(1)}</b>`
          + `<small>${optEsc(subLine)}</small>`
          + `</button></td>`;
      }).join('');

      const delBtnHtml = entry.letter !== 'A'
        ? `<button type="button" class="tp-mx-del" onclick="event.stopPropagation();tpOptDeleteDraft('${entry.kind}','${optEsc(entry.id)}')" title="DELETE ${optEsc(entry.label)}" aria-label="Delete ${optEsc(entry.label)}">✕</button>`
        : '';

      return `<tr class="${rowCls}" style="--tp-draft-accent:${entry.accent}">`
        + `<td class="tp-mx-draftcol" onclick="tpOptSelectMatrixCell('${entry.kind}','${optEsc(entry.id)}',${t.wi})">`
        + `<div class="tp-mx-draftcell"><span class="tp-mx-bar" aria-hidden="true"></span><span class="tp-mx-letter">${entry.letter}</span><span class="tp-mx-name">${optEsc(entry.label)}</span>${delBtnHtml}</div>`
        + `</td>`
        + gwCellsHtml
        + `<td class="tp-mx-eval" onclick="tpOptSelectMatrixCell('${entry.kind}','${optEsc(entry.id)}',${t.wi})"><b>${entry.evalScore.toFixed(1)}</b><small>${entry.grossTotal.toFixed(1)} TOT</small></td>`
        + `<td class="tp-mx-risk" onclick="tpOptSelectMatrixCell('${entry.kind}','${optEsc(entry.id)}',${t.wi})"><span>${entry.relRisk==null?'N/A':'±'+entry.relRisk.toFixed(1)}</span></td>`
        + `</tr>`;
    }).join('');

    const matrixCard = `<div class="tp-card tp-draft-card">`
      + `<div class="tp-mx-scroll">`
      + `<table class="tp-mx-table">`
      + `<thead><tr>`
      + `<th class="tp-mx-draftcol">DRAFT</th>`
      + gws.map((w, wi) => `<th class="num ${wi === t.wi ? 'is-cur-gw' : ''}">GW${w.gw}</th>`).join('')
      + `<th class="num">VORTEX <span class="tp-sort-caret">⌄</span></th>`
      + `<th class="num">RISK</th>`
      + `</tr></thead>`
      + `<tbody>${draftRowsHtml}</tbody>`
      + `</table>`
      + `</div>`
      + `<div class="tp-mx-footer">`
      + `<div class="tp-mx-foot-left">`
      + `<button type="button" class="tp-act-text" onclick="tpOptAddDraft()">+ ADD DRAFT</button>`
      + `<button type="button" class="tp-act-solve" onclick="tpRunCustomSolver()" ${busy ? 'disabled' : ''}><span>&gt;_</span> ${busy ? 'SOLVING…' : 'RUN SOLVE'}</button>`
      + ((!o.showSolvedRow && o.pendingSolvePlanId && (t?.data?.paths || []).some(p => p.id === o.pendingSolvePlanId))
        ? `<button type="button" class="tp-pending-solve-arrow" onclick="state.tpOpt.pendingSolveModalOpen=true;renderPlanner()" title="Choose where to apply solved transfers" aria-label="Choose where to apply solved transfers"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="4" x2="12" y2="18"/><polyline points="6 12 12 18 18 12"/></svg></button>`
        : '')
      + ((t?.data?.paths || []).some(p => p.is_top_plan) ? `<button type="button" class="tp-act-muted" onclick="tpSetTab('solver')">COMPARE PLANS →</button>` : '')
      + `</div>`
      + `<div class="tp-mx-foot-right">`
      + `<button type="button" class="tp-act-muted" onclick="tpOptSaveDraft()">SAVE</button>`
      + `<button type="button" class="tp-act-muted" onclick="tpOptPruneDrafts()">PRUNE ▾</button>`
      + `<button type="button" class="tp-act-danger" onclick="tpOptResetAll()">RESET ALL</button>`
      + `</div>`
      + `</div>`
      + (busy ? `<div class="tp-inline-prog"><progress id="tpProgress" class="tpRunProgress" max="100" value="0"></progress><div class="tp-inline-prog-meta"><span id="tpStage">OPTIMIZING 10-GW ROUTES…</span><span><b id="tpPercent">0%</b> <button type="button" class="tp-btn-xs" onclick="tpCancelRun()">Cancel</button></span></div></div>` : '')
      + `</div>`;

    const subTabList = isBb
      ? [['advisor', 'ADVISOR'], ['transfers', 'TRANSFERS'], ['prices', 'PRICES'], ['risk', 'RISK']]
      : [['transfers', 'TRANSFERS'], ['prices', 'PRICES'], ['risk', 'RISK']];
    const subTabs = `<div class="tp-lower-head">`
      + `<div class="tp-lower-tabs" role="tablist">`
      + subTabList.map(([k, l]) =>
          `<button type="button" role="tab" aria-selected="${sub === k}" class="${sub === k ? 'active' : ''}" onclick="tpSetSubTab('${k}')">${l}</button>`
        ).join('')
      + `</div>`
      + `<button type="button" class="tp-expand-btn" onclick="state.tpOpt.expandLower=!state.tpOpt.expandLower;renderPlanner()" title="${o.expandLower ? 'RESTORE SPLIT HEIGHT' : 'EXPAND DETAILS'}" aria-label="Toggle expand panel">⤢</button>`
      + `</div>`;

    const subBody = sub === 'advisor' && isBb
      ? window.vxBbRenderAdvisor(activeEntry)
      : (sub === 'transfers'
        ? renderTransfersSubtab(activeEntry)
        : (sub === 'prices' ? renderPricesSubtab(activeEntry) : renderRiskSubtab(activeEntry)));

    const lowerCard = `<div class="tp-card tp-lower-card ${o.expandLower ? 'is-expanded' : ''}">`
      + subTabs
      + `<div class="tp-lower-body">${subBody}</div>`
      + `</div>`;

    return `<div class="tp-planner-pane">${o.expandLower ? '' : matrixCard}${lowerCard}${!o.expandLower && (t?.data?.paths || []).some(p => p.is_top_plan) ? '<p class="tiny">Last solve is hypothetical. Re-run after squad, forecast or control changes; objective and net xPts differ.</p>' + renderComparePlansGraphic(true) : ''}</div>`;
  }

  function renderProjectionsTab() {
    const t = state.teamPlanner;
    const o = optState();
    const s = tpEffective();
    const outId = t.replaceOutId;
    const allCands = t.data?.candidates || [];
    const owned = new Set((s?.all_players || []).map(p => p.id));
    const out = (s?.all_players || []).find(p => p.id === outId);
    const afford = out ? (+(s.bank || 0) + optSellingPrice(out)) : 9999;

    const q = (t.q || '').toLowerCase().trim();
    const pos = out ? out.position : (o.projPos || 'ALL');
    const team = t.team || 'ALL';
    const maxP = +o.projPriceMax || 200;
    const metric = o.projMetric || 'xpts';
    const sortSt = state.tpProjSort || { key: 'horizon', dir: -1 };

    let list = allCands.filter(p => {
      if (q && ![p.name, p.first_name, p.second_name, p.team_short, p.position].join(' ').toLowerCase().includes(q)) return false;
      if (pos !== 'ALL' && p.position !== pos) return false;
      if (team !== 'ALL' && p.team_short !== team) return false;
      if (maxP < 200 && +p.price_tenths > maxP) return false;
      if (state.tpProjAvail && p.status !== 'a') return false;
      if (o.projFlaggedOnly && !optAvailInfo(p, t?.wi || 0)) return false;
      if (state.tpProjExcludeOwned && owned.has(p.id)) return false;
      return true;
    });
    if (out) {
      list = list.filter(p => !owned.has(p.id));
      if (state.tpProjWithinBudget) list = list.filter(p => +p.price_tenths <= afford);
    }

    const metricVal = (p, gi) => {
      const wk = p.weeks?.[gi];
      if (!wk) return null;
      const xp = tpProjNum(wk.xpts);
      const xm = optPlayerXm(p, gi);
      if (metric === 'xmins') {
        return (wk.fixtures?.length ? (xm ?? 0) : 0);
      }
      if (metric === 'per90') {
        if (xp === null) return null;
        return (xm && xm > 0) ? (xp * 90 / xm) : xp;
      }
      return xp;
    };

    const valFor = (p, k) => {
      if (k === 'name') return String(p.name || '');
      if (k === 'own') return tpProjNum(p.selected_by_percent) ?? -1;
      if (k === 'xm') return optPlayerXm(p, t?.wi || 0) ?? -1;
      if (k === 'val') return p.price_tenths > 0 ? ((+p.horizon_xpts || 0) / (p.price_tenths / 10)) : -1;
      if (k.startsWith('gw:')) return metricVal(p, +k.slice(3)) ?? -1;
      return (p.weeks || []).reduce((acc, _, gi) => acc + (metricVal(p, gi) || 0), 0);
    };

    list.sort((a, b) => {
      if (out) {
        const la = +a.price_tenths <= afford && ((s.all_players || []).filter(x => x.id !== out.id && +x.team_id === +a.team_id).length < 3) ? 1 : 0;
        const lb = +b.price_tenths <= afford && ((s.all_players || []).filter(x => x.id !== out.id && +x.team_id === +b.team_id).length < 3) ? 1 : 0;
        if (la !== lb) return lb - la;
      }
      const av = valFor(a, sortSt.key);
      const bv = valFor(b, sortSt.key);
      return sortSt.dir * (typeof av === 'string' ? av.localeCompare(String(bv)) : (av - bv));
    });

    const pageSize = 30;
    const pages = Math.max(1, Math.ceil(list.length / pageSize));
    const page = Math.max(0, Math.min(pages - 1, state.tpProjPage || 0));
    state.tpProjPage = page;
    const slice = list.slice(page * pageSize, (page + 1) * pageSize);

    const gwList = tpPath()?.weeks || t.data?.paths?.[0]?.weeks || [];
    const teams = [...new Set(allCands.map(p => p.team_short).filter(Boolean))].sort();
    const sortHdr = (k, lbl) => `<button type="button" class="tp-thbtn ${sortSt.key === k ? 'is-sorted' : ''}" onclick="tpSortProj('${k}')">${lbl}${sortSt.key === k ? (sortSt.dir > 0 ? ' ↑' : ' ↓') : ''}</button>`;

    const replaceBanner = out ? `<div class="tp-replace-banner"><div><small>SELECT REPLACEMENT FOR GW${s.gw}</small><strong>${optEsc(out.name)} (${out.position} · ${optEsc(out.team_short)}) · Spend ${money(afford)}</strong></div><div class="tp-replace-actions"><label class="tp-chk"><input type="checkbox" ${state.tpProjWithinBudget ? 'checked' : ''} onchange="state.tpProjWithinBudget=this.checked;state.tpProjPage=0;renderPlanner()"> Budget</label><button type="button" class="btn" onclick="tpCancelReplace()">Cancel</button></div></div>` : '';

    const bodyRows = slice.map(p => {
      const isOwned = owned.has(p.id);
      const legal = !!out && p.element_type === out.element_type && +p.price_tenths <= afford && ((s.all_players || []).filter(x => x.id !== out.id && +x.team_id === +p.team_id).length < 3);
      const totVal = gwList.reduce((acc, _, gi) => acc + (metricVal(p, gi) || 0), 0);
      const xpPerM = p.price_tenths > 0 ? ((+p.horizon_xpts || 0) / (p.price_tenths / 10)) : null;
      const wiCur = t?.wi || 0;
      const xmCur = optPlayerXm(p, wiCur);
      const hasOvr = optManualXm(p.id) !== null;
      const flagHtml = optAvailBadgeHtml(p, wiCur, { compact: true });
      const availInfo = optAvailInfo(p, wiCur);
      return `<tr class="${isOwned ? 'is-owned' : ''} ${out && !legal ? 'is-over' : ''}">`
        + `<td class="tp-sticky-col"><button type="button" class="tp-proj-player" onclick="${legal ? `tpTransferIn(${p.id})` : `mpProfile(${p.id},'optimization')`}">${imgTag(p, 'tp-proj-pic')}<span class="tp-proj-meta"><b>${optStatusIcon(p)}${optEsc(p.name)}${flagHtml}</b><small>${badgeTag(p)}${optEsc(p.team_short)} · ${p.position} · ${money(p.price_tenths)}${isOwned ? ' · Squad' : ''}</small></span></button></td>`
        + `<td class="num">${p.selected_by_percent ?? '—'}%</td>`
        + gwList.map((_, gi) => {
            const wk = p.weeks?.[gi];
            const mv = metricVal(p, gi);
            const hCls = metric === 'xmins' ? '' : tpHeatStyle(mv);
            const af = wk?.availability_factor;
            const dimCls = (af != null && af < 0.99) ? (af === 0 ? ' is-gw-out' : ' is-gw-dim') : '';
            const afTip = (af != null && af < 0.99) ? ` title="GW${wk?.gw || ''}: ${Math.round(af * 100)}% avail (${wk?.availability_source || 'curve'})"` : '';
            return `<td class="num ${hCls}${dimCls}"${afTip}>${mv === null ? '—' : (metric === 'xmins' ? Math.round(mv) + "'" : mv.toFixed(1))}</td>`;
          }).join('')
        + `<td class="num tp-total-cell"><b>${metric === 'xmins' ? Math.round(totVal) + "'" : totVal.toFixed(1)}</b></td>`
        + `<td class="num"><button type="button" class="tp-xm-chip ${hasOvr ? 'is-ovr' : (availInfo ? `is-${availInfo.kind}` : '')}" onclick="tpOptOpenXmins(${p.id})" title="Click to override xMins">${xmCur ?? '—'}'${hasOvr ? '*' : ''}</button><small class="tp-sub-val">${xpPerM === null ? '' : xpPerM.toFixed(1) + '/£m'}</small></td>`
        + `<td class="num">${out ? `<button type="button" class="btn ${legal ? 'primary' : ''}" ${legal ? '' : 'disabled'} onclick="tpTransferIn(${p.id})">${legal ? 'IN' : (+p.price_tenths > afford ? '££' : '3/C')}</button>` : (isOwned ? '<span class="tp-in-squad">XI</span>' : `<button type="button" class="tp-btn-xs" onclick="mpProfile(${p.id},'optimization')">View</button>`)}</td>`
        + `</tr>`;
    }).join('') || `<tr><td colspan="${gwList.length + 5}" class="tp-empty-cell">No matching players. Adjust filters.</td></tr>`;

    return `<div class="tp-card tp-panel-full tp-proj-panel"><div class="tpCandidates tp-proj-candidates">${replaceBanner}`
      + `<div class="tp-proj-controls tp-proj-bar" role="region" aria-label="Projection filters">`
      + `<input id="tpSearch" class="input tp-proj-search" placeholder="Search player, club…" value="${optEsc(t.q || '')}" oninput="state.teamPlanner.q=this.value;state.tpProjPage=0;renderPlanner()">`
      + `<span class="tp-proj-sep" aria-hidden="true">|</span>`
      + `<div class="tp-pos-pills tp-proj-pos">${[['ALL', 'All'], ['GK', 'G'], ['DEF', 'D'], ['MID', 'M'], ['FWD', 'F']].map(([k, lbl]) => `<button type="button" class="${pos === k ? 'active' : ''}" ${out && k !== out.position ? 'disabled' : ''} onclick="state.tpOpt.projPos='${k}';state.tpProjPage=0;renderPlanner()">${lbl}</button>`).join('')}</div>`
      + `<span class="tp-proj-sep" aria-hidden="true">|</span>`
      + `<select class="input tp-filter-sel tp-proj-sel" aria-label="Filter by team" onchange="state.teamPlanner.team=this.value;state.tpProjPage=0;renderPlanner()"><option value="ALL" ${team === 'ALL' ? 'selected' : ''}>All Teams</option>${teams.map(x => `<option value="${x}" ${team === x ? 'selected' : ''}>${x}</option>`).join('')}</select>`
      + `<span class="tp-proj-sep" aria-hidden="true">|</span>`
      + `<select class="input tp-filter-sel tp-proj-sel" aria-label="Filter by max price" onchange="state.tpOpt.projPriceMax=+this.value;state.tpProjPage=0;renderPlanner()">${[[200, 'All Prices'], [45, '≤ £4.5m'], [55, '≤ £5.5m'], [65, '≤ £6.5m'], [80, '≤ £8.0m'], [105, '≤ £10.5m']].map(([v, l]) => `<option value="${v}" ${maxP === v ? 'selected' : ''}>${l}</option>`).join('')}</select>`
      + `<span class="tp-proj-sep" aria-hidden="true">|</span>`
      + `<div class="tp-seg tp-proj-metric">${[['per90', 'Per 90'], ['xpts', 'xPts'], ['xmins', 'xMins']].map(([k, l]) => `<button type="button" class="${metric === k ? 'active' : ''}" onclick="state.tpOpt.projMetric='${k}';renderPlanner()">${l}</button>`).join('')}</div>`
      + `<span class="tp-proj-sep" aria-hidden="true">|</span>`
      + `<div class="tp-proj-checks"><label class="tp-chk"><input type="checkbox" ${state.tpProjAvail ? 'checked' : ''} onchange="state.tpProjAvail=this.checked;state.tpProjPage=0;renderPlanner()"> Available only</label><label class="tp-chk"><input type="checkbox" ${o.projFlaggedOnly ? 'checked' : ''} onchange="state.tpOpt.projFlaggedOnly=this.checked;if(this.checked)state.tpProjAvail=false;state.tpProjPage=0;renderPlanner()"> Flagged only</label><label class="tp-chk"><input type="checkbox" ${state.tpProjExcludeOwned ? 'checked' : ''} onchange="state.tpProjExcludeOwned=this.checked;state.tpProjPage=0;renderPlanner()"> Hide owned</label></div>`
      + `</div>`
      + `<div class="tpTableWrap tp-proj-wrap" tabindex="0" aria-label="Interactive player projections table"><table class="tpTable tp-proj-table"><thead><tr><th class="tp-sticky-col">${sortHdr('name', 'PLAYER')}</th><th class="num">${sortHdr('own', 'OWN')}</th>${gwList.map((wk, gi) => `<th class="num">${sortHdr('gw:' + gi, 'GW' + wk.gw)}</th>`).join('')}<th class="num">${sortHdr('horizon', 'TOTAL')}</th><th class="num">${sortHdr('xm', 'xM / £')}</th><th class="num">${sortHdr('val', 'ACT')}</th></tr></thead><tbody>${bodyRows}</tbody></table></div>`
      + `<div class="tp-proj-foot"><span class="tiny">${list.length} players · Page ${page + 1}/${pages}</span><div class="tp-pager-btns"><button type="button" class="btn" ${page === 0 ? 'disabled' : ''} onclick="state.tpProjPage=${page - 1};renderPlanner()">‹ Prev</button><button type="button" class="btn" ${page >= pages - 1 ? 'disabled' : ''} onclick="state.tpProjPage=${page + 1};renderPlanner()">Page ›</button><button type="button" class="btn primary tp-proj-next-insights" onclick="tpProjGoToInsights()">Next →</button></div></div>`
      + `<details class="tp-details-fold"><summary><span>Projection Methodology &amp; Availability Weights</span><span>Click xM chip to override</span></summary><div class="tiny">Weekly xPts follow the VORTEX canonical projection model scaled per gameweek by official injury/suspension return timelines and manual xMins overrides. Click any player's xM value to preview and sync custom minutes across GW+1..GW+10.</div></details>`
      + `</div></div>`;
  }

  window.tpProjGoToInsights = function () {
    const t = state.teamPlanner || {};
    const o = optState();
    const vs = (typeof window.vxStats !== 'undefined' && window.vxStats)
      ? window.vxStats
      : (typeof vxStats !== 'undefined' ? vxStats : null);
    if (vs) {
      vs.q = String(t.q || '');
      vs.pos = (o.projPos && o.projPos !== 'ALL') ? o.projPos : 'ALL';
      vs.team = (t.team && t.team !== 'ALL') ? t.team : 'ALL';
      vs.avail = !!state.tpProjAvail;
      vs.scope = state.tpProjExcludeOwned ? 'other' : 'all';
      vs.max = (+o.projPriceMax && +o.projPriceMax < 200) ? String(+o.projPriceMax / 10) : '';
      vs.mode = o.projMetric === 'per90' ? '90' : 'total';
      vs.page = 0;
    }
    const navBtn = document.querySelector('.vx-sb-item[data-vx-tab="players"]');
    if (navBtn) navBtn.click();
    else if (typeof window.showTab === 'function') window.showTab('players');
    setTimeout(() => {
      try {
        if (typeof window.vxInsApplyFromProj === 'function') {
          window.vxInsApplyFromProj({
            q: String(t.q || ''),
            pos: o.projPos || 'ALL',
            team: t.team || 'ALL',
            avail: !!state.tpProjAvail,
            maxPrice: (+o.projPriceMax && +o.projPriceMax < 200) ? (+o.projPriceMax / 10) : '',
            metric: o.projMetric || 'xpts',
          });
        } else if (typeof window.drawPlayerDb === 'function') {
          window.drawPlayerDb();
        } else if (typeof drawPlayerDb === 'function') {
          drawPlayerDb();
        }
      } catch (_) {}
      const insightsEl = document.getElementById('players');
      if (insightsEl) insightsEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 60);
  };

  function decisionSummary(data) {
    const d = data?.decision;
    if (!d || d.ft_after == null) return '';
    const choice = data.paths.find(p => p.id === data.recommended_path_id);
    const first = choice?.weeks?.[0];
    if (!first) return '';
    const chipNames = {TC: 'Triple Captain', BB: 'Bench Boost', FH: 'Free Hit', WC: 'Wildcard'};
    const action = d.active_chip ? chipNames[d.active_chip] : d.verdict === 'ROLL'
      ? 'Roll' : d.opening_hit_cost ? 'Take a hit' : 'Transfer';
    const bits = ['GW' + first.gw + ' · ' + action];
    if (first.transfers?.length) bits.push(first.transfers.map(m => m.out + ' → ' + m.in).join(', '));
    if (d.opening_hit_cost) bits.push('−' + d.opening_hit_cost + ' points');
    bits.push('FT ' + d.ft_before + ' → ' + d.ft_after);
    const gain = (n, label) => (n > 0 ? '+' : '') + n.toFixed(2) + ' net xPts vs ' + label;
    if (d.verdict === 'ROLL') {
      if (d.ft_before === 5) bits.push('Already at the 5 FT cap');
      const alternative = data.paths.find(p => p.is_top_plan && !p.is_roll && p.id !== choice.id);
      if (alternative && Number.isFinite(alternative.net_points_vs_roll)) {
        bits.push(gain(-alternative.net_points_vs_roll, 'Plan ' + alternative.plan_rank));
        if (alternative.net_points_vs_roll > 0) bits.push('Saved transfers and timing affect the ranking');
      }
      const next = choice.weeks.slice(1).find(w => w.transfers?.length);
      if (next) bits.push('Next planned move GW' + next.gw);
    } else if (d.net_points_vs_roll != null) bits.push(gain(d.net_points_vs_roll, 'rolling now'));
    if (d.vs_no_hit_now) {
      bits.push(gain(d.vs_no_hit_now.net_gain, 'avoiding a hit now'));
      if (d.vs_no_hit_now.net_gain <= 0) bits.push('No net points advantage from the hit');
    }
    if (d.vs_no_chips) bits.push(gain(d.vs_no_chips.net_gain, 'saving all chips'));
    if (d.chip_status === 'history_missing') bits.push('Sync chip history for automatic chip advice');
    if (d.chip_status === 'manual_unverified') bits.push('Check chip availability before playing');
    if (d.chip_status?.startsWith('manual')) bits.push('Manual chip selection');
    const later = (d.chip_events || []).filter(e => e.gw !== first.gw);
    if (later.length) bits.push('Later · ' + later.map(e => chipNames[e.chip] + ' GW' + e.gw).join(', '));
    if (d.chip_status === 'strategy_unavailable') bits.push('Automatic chips withheld: fresh strategy evidence unavailable. Rerun when fresh data is available, or select hypothetical chips manually');
    if (d.chip_status === 'confirmed_active') bits.push('Already active chip included');
    if (d.chip_analysis && d.chip_status === 'auto') {
      const reserved = (d.chip_analysis.windows || []).some(w => w.status === 'reserved');
      if (reserved) bits.push('Uncompared future chips reserved');
      if (!d.chip_events?.length) bits.push('No defensible chip plan selected');
    }
    if (d.chip_events?.length && d.chip_status === 'auto') bits.push('Chip comparison covers this horizon only');
    return bits.map(v => optEsc(String(v))).join(' · ');
  }

  function renderComparePlansGraphic(fromPlanner = false) {
    const t = state.teamPlanner;
    const o = optState();
    const paths = t?.data?.paths || [];
    let comparePlans = paths.filter(p => p.is_top_plan);
    if (!comparePlans.length && (o.showSolvedRow || (state.tpTab === 'solver' && t?.data?.recommended_path_id && t.data.recommended_path_id !== 'baseline'))) {
      comparePlans = paths.filter(p => p.id !== 'baseline').slice(0, 3);
    }
    if (!comparePlans.length) return '';

    const savedDrafts = getSavedDrafts();
    const nextLetter = String.fromCharCode(66 + savedDrafts.length);
    const defaultSlotName = `DRAFT ${nextLetter}`;
    const defaultSlotLabel = `Draft ${nextLetter}`;
    const automatedMath = (state.tpTab === 'solver' || fromPlanner) && !!t?.data?.strategy?.math_status;
    const bestScore = automatedMath ? (comparePlans[0].horizon_score ?? 0) : (comparePlans[0].decayed_objective ?? comparePlans[0].horizon_score ?? 0);
    const totalWeeks = Math.max(...comparePlans.map(p => (p.weeks || []).length), 0);
    const activeWi = t?.wi || 0;

    const headCols = comparePlans.map((plan, idx) => {
      const rank = plan.plan_rank || (idx + 1);
      const planCode = plan.plan_code || `PLAN_${String(rank).padStart(2, '0')}`;
      const hasObjective = !automatedMath && Number.isFinite(plan.decayed_objective);
      const scoreVal = hasObjective ? plan.decayed_objective : (+plan.horizon_score || 0);
      const delta = !automatedMath && plan.delta_best != null ? +plan.delta_best : (scoreVal - bestScore);
      const deltaStr = Math.abs(delta) < 0.05 ? '0.0' : `${delta > 0 ? '+' : ''}${delta.toFixed(1)}`;
      const deltaCls = Math.abs(delta) < 0.05 ? 'is-zero' : (delta > 0 ? 'is-pos' : 'is-neg');
      const isActivePlan = !o.activeDraftId && t.selected === plan.id;
      const savedTag = (o.planSavedDraftMap || {})[plan.id];
      const slotOptions = [
        `<option value="" selected>▾</option>`,
        ...savedDrafts.map(d => `<option value="${optEsc(d.id)}">Overwrite ${optEsc(d.name)}</option>`),
        `<option value="new">+ New Draft (${nextLetter})</option>`,
      ].join('');

      const hmc = plan.horizon_mc || null;
      const chipTags = (plan.weeks || []).filter(w => w.active_chip).map(w => optEsc(w.active_chip) + ' GW' + Number(w.gw)).join(' ');
      const distBits = [];
      if (plan.is_roll) distBits.push('Roll now');
      else if (!automatedMath && hmc && hmc.p_beats_roll != null) distBits.push(`${Math.round(hmc.p_beats_roll * 100)}% beat Roll (sim.)`);
      else if (hasObjective) distBits.push('Roll unavailable');
      if (!automatedMath && hmc && hmc.p10 != null && hmc.p90 != null) distBits.push(`${Math.round(hmc.p10)}–${Math.round(hmc.p90)}`);
      const distLine = distBits.length ? `<div class="tp-cmp-dist-sub" title="Fixed-plan simulations. Win rates have not been calibrated against results.">${distBits.join(' · ')}</div>` : '';

      const statusLabel = plan.optimality_status === 'OPTIMAL'
        ? 'EXACT 1-GW'
        : (plan.timed_out ? 'TIME CAP' : 'BOUNDED');
      return `<th class="tp-cmp-plancol ${isActivePlan ? 'is-active-plan' : ''}">`
        + `<div class="tp-cmp-phead">`
        + `<div class="tp-cmp-ptitle"><span>Plan ${rank}</span>${savedTag ? `<em class="tp-cmp-saved-tag">✓ ${optEsc(savedTag)}</em>` : ''}</div>`
        + `<div class="tp-cmp-meta-row"><span class="tp-cmp-code">${optEsc(planCode)}</span><span class="tp-cmp-badge">${statusLabel}</span>${chipTags ? `<span class="tp-cmp-chip-tag">${optEsc(chipTags)}</span>` : ''}</div>`
        + `<div class="tp-cmp-score-row"><strong>${scoreVal.toFixed(1)}</strong><span class="tp-cmp-delta ${deltaCls}">(${deltaStr})</span></div>`
        + `<div class="tp-cmp-score-sub">${hasObjective ? 'Eval · ' + Number(plan.horizon_score).toFixed(1) + ' net xPts' : 'Net xPts'}${plan.net_points_vs_roll != null ? ` (${plan.net_points_vs_roll >= 0 ? '+' : ''}${Number(plan.net_points_vs_roll).toFixed(1)} vs Roll)` : ''} · ${plan.total_transfers ?? 0}T${plan.hits ? ` · -${plan.hits * 4} hit` : ''}${plan.horizon_std != null ? ` · ±${Number(plan.horizon_std).toFixed(1)} sd` : ''}</div>`
        + distLine
        + `<div class="tp-cmp-actions">`
        + `<button type="button" class="tp-cmp-btn-cur" onclick="tpOptApplyPlanToCurrent('${optEsc(plan.id)}')">Save to Current</button>`
        + `<div class="tp-cmp-draft-split">`
        + `<button type="button" class="tp-cmp-btn-dft" onclick="tpOptSavePlanToDraft('${optEsc(plan.id)}','${optEsc(savedDrafts.length ? defaultSlotName : 'DRAFT B')}')">${optEsc(savedDrafts.length ? defaultSlotLabel : 'Draft B')}</button>`
        + `<select class="tp-cmp-slot-sel" aria-label="Choose draft slot for Plan ${rank}" onchange="if(this.value){tpOptSavePlanToDraft('${optEsc(plan.id)}',this.value);this.value='';}">${slotOptions}</select>`
        + `</div>`
        + `</div>`
        + `</div>`
        + `</th>`;
    }).join('');

    const gwRows = Array.from({ length: totalWeeks }, (_, wi) => {
      const gwNum = comparePlans[0]?.weeks?.[wi]?.gw || (wi + 1);
      const isCurRow = wi === activeWi;
      const cells = comparePlans.map((plan) => {
        const w = plan.weeks?.[wi];
        if (!w) return `<td class="tp-cmp-cell is-empty">—</td>`;
        const ms = w.transfers || [];
        const usedFt = ms.length;
        const ftBefore = +w.ft_before || 0;
        const itbTxt = `ITB ${money(w.bank || 0)}`;
        const chip = w.active_chip;
        const isCellSel = !o.activeDraftId && t.selected === plan.id && wi === activeWi;

        let bodyHtml = '';
        if (ms.length) {
          bodyHtml = `<div class="tp-cmp-moves">` + ms.map(m => {
            const po = tpPlayerById(m.out_id) || { id: m.out_id, name: m.out };
            const pi = tpPlayerById(m.in_id) || { id: m.in_id, name: m.in };
            return `<div class="tp-cmp-move">`
              + `<span class="tp-cmp-out">${optStatusIcon(po)}${optEsc(m.out)}</span>`
              + `<span class="tp-cmp-arrows" aria-hidden="true">»»</span>`
              + `<span class="tp-cmp-in">${optStatusIcon(pi)}${optEsc(m.in)}</span>`
              + `</div>`;
          }).join('') + `</div>`;
        } else if (chip) {
          bodyHtml = `<div class="tp-cmp-hold is-chip">${optEsc(CHIP_LABELS[chip] || chip)} ACTIVE</div>`;
        } else if (wi === 0) {
          bodyHtml = `<div class="tp-cmp-hold is-roll">ROLL TRANSFER</div>`;
        } else {
          bodyHtml = `<div class="tp-cmp-hold">NO KEY TRANSFER</div>`;
        }

        return `<td class="tp-cmp-cell ${isCellSel ? 'is-selected' : ''}" onclick="tpOptPreviewCompareCell('${optEsc(plan.id)}',${wi})" title="Preview Plan ${plan.plan_rank || ''} GW${gwNum} on Pitch">`
          + `<div class="tp-cmp-cell-top">`
          + `<span class="tp-cmp-ft">${usedFt}/${ftBefore} FT</span>`
          + `<span class="tp-cmp-itb">${optEsc(itbTxt)}</span>`
          + `<span class="tp-cmp-gwxp">${(+w.score_net || 0).toFixed(1)}</span>`
          + `</div>`
          + (chip ? `<span class="tp-cmp-chip-pill">${optEsc(chip)}</span>` : '')
          + (w.hits ? `<span class="tp-cmp-hit-pill">-${w.hits * 4}</span>` : '')
          + bodyHtml
          + `</td>`;
      }).join('');

      return `<tr class="${isCurRow ? 'is-cur-gw' : ''}">`
        + `<th class="tp-cmp-gwcol" scope="row"><div class="tp-cmp-gwtag"><span>GW${gwNum}</span>${wi === 0 ? `<em class="tp-cmp-live">LIVE</em>` : ''}</div></th>`
        + cells
        + `</tr>`;
    }).join('');

    const decInfo = t?.data?.decision || {};
    const searchMetaTxt = decInfo.paths_evaluated
      ? `${decInfo.bounded_search === false ? 'Exact' : 'Bounded search'} · ${Number(decInfo.paths_evaluated).toLocaleString()} paths${decInfo.wall_time_s != null ? ` · ${Number(decInfo.wall_time_s).toFixed(2)}s` : ''}${decInfo.timed_out ? ' · Time cap reached' : ''}`
      : 'Bounded beam search · Click any GW cell to preview on pitch';
    return `<section class="tp-solve-compare" aria-label="Solved plans comparison">`
      + `<div class="tp-cmp-bar">`
      + `<div class="tp-cmp-bar-title"><strong>Compare Solved Plans</strong><span>${decisionSummary(t.data) || searchMetaTxt}</span></div>`
      + `<button type="button" class="tp-btn-xs" onclick="tpSetTab('planner')">Open Planner Matrix →</button>`
      + `</div>`
      + `<div class="tp-cmp-scroll">`
      + `<table class="tp-cmp-table">`
      + `<thead><tr><th class="tp-cmp-gwcol tp-cmp-corner">Compare</th>${headCols}</tr></thead>`
      + `<tbody>${gwRows}</tbody>`
      + `</table>`
      + `</div>`
      + `</section>`;
  }

  function renderSolverTab() {
    const t = state.teamPlanner;
    const o = optState();
    const s = tpEffective();
    const cands = t.data?.candidates || [];
    const busy = !!state.tpRun;
    const cfg = optSolverCfg();
    const sub = o.solverTab || 'exclusions';
    const constraintsOpen = !!o.solverConstraintsOpen || sub !== 'exclusions';
    const locks = new Set((cfg.locks || []).map(Number));
    const bans = new Set((cfg.bans || []).map(Number));
    const sells = new Set((cfg.force_sells || []).map(Number));
    const targets = new Set(cfg.target_buys.map(Number));
    const avoidTeams = new Set((cfg.avoid_teams || []).map(Number));
    const gwStart=solverStartGW();
    const requested=solverRequestWindow(cfg,o,'solver').horizon;
    const gws=gwStart?Array.from({length:Math.min(requested,39-gwStart)},(_,i)=>({gw:gwStart+i})):(tpPath()?.weeks||[]);
    const sq = solverOpeningPlayers();
    const completed=completedLedger();

    const curChipEntries = Object.entries(o.chipPlan || {}).filter(([, g]) => +g > 0);
    const chipSelVal = curChipEntries.length ? `${curChipEntries[0][0]}:${curChipEntries[0][1]}` : (!o.solverChipExplicit || o.autoChips ? 'auto' : 'none');

    const banQ = (cfg.banQ || '').toLowerCase().trim();
    const banList = banQ ? cands.filter(p => !bans.has(+p.id) && [p.name, p.team_short].join(' ').toLowerCase().includes(banQ)).slice(0, 8) : [];
    const banChips = (cfg.bans || []).map(id => tpPlayerById(id)).filter(Boolean)
      .map(p => `<button type="button" class="tp-tag is-ban" onclick="tpOptToggleBan(${p.id})">${imgTag(p, 'tp-micro-pic')}<span>${optStatusIcon(p)}${optEsc(p.name)}</span><b>✕</b></button>`).join('');

    const forceGwVal = gws.some(w=>w.gw===+o.forceGw) ? +o.forceGw : +(gws[t.wi]?.gw || gws[0]?.gw || 0);
    // Replay only the user's earlier scheduled moves to populate later
    // outgoing choices, never a previous optimizer recommendation.
    let futureSq=sq.slice();
    for(const move of [...cfg.forced_moves].sort((a,b)=>a.gw-b.gw))if(+move.gw<forceGwVal){
      const idx=futureSq.findIndex(p=>+p.id===+move.out_id);const inp=tpPlayerById(move.in_id);
      if(idx>=0&&inp)futureSq[idx]=inp;
    }
    const forceOutP = futureSq.find(p => +p.id === +o.forceOutId) || futureSq[0];
    const forceOutIdEff = forceOutP ? +forceOutP.id : 0;
    const ownedSet = new Set(futureSq.map(p => +p.id));
    const forceInChoices = forceOutP
      ? cands.filter(p => +p.element_type === +forceOutP.element_type && !ownedSet.has(+p.id))
      : [];

    let matrixTeams = state.teamMatrix?.teams || [];
    if(!matrixTeams.length)matrixTeams=[...new Map(cands.filter(p=>+p.team_id>0).map(p=>[+p.team_id,{id:+p.team_id,short_name:p.team_short||p.team,code:p.team_code}])).values()].sort((a,b)=>String(a.short_name).localeCompare(String(b.short_name)));

    const isBb = !!(window.VX_UI_FIX_BB && typeof window.vxBbRenderSolverChips === 'function');
    const chipCount = activeChipCount();
    let constraintBody = '';
    if (sub === 'exclusions') {
      constraintBody = `<div class="tp-solver-subbody"><input id="tpBanSearch" class="input" placeholder="Search player to exclude from solve…" value="${optEsc(cfg.banQ || '')}" oninput="state.tpSolverCfg.banQ=this.value;clearTimeout(window._tpBanTimer);window._tpBanTimer=setTimeout(()=>renderPlanner(),90)">`
        + (banList.length ? `<div class="tp-ban-results">${banList.map(p => `<button type="button" class="tp-ban-cand" onclick="state.tpSolverCfg.banQ='';tpOptToggleBan(${p.id})">${imgTag(p, 'tp-micro-pic')}<span><b>${optStatusIcon(p)}${optEsc(p.name)}</b><small>${optEsc(p.team_short)} · ${money(p.price_tenths)}</small></span><em>＋ Exclude</em></button>`).join('')}</div>` : '')
        + `<div class="tp-tag-list">${banChips || '<span class="tiny">No players excluded yet. Search above to block targets.</span>'}</div></div>`;
    } else if (sub === 'target') {
      const q=String(o.targetQ||'').toLowerCase().trim();
      const options=q?cands.filter(p=>!targets.has(+p.id)&&[p.name,p.team_short].join(' ').toLowerCase().includes(q)).slice(0,12):[];
      const tags=[...targets].map(id=>{const p=tpPlayerById(id);return `<button type="button" class="tp-tag" onclick="tpOptToggleTargetBuy(${id})">${optEsc(p?.name||'Player '+id)} ✕</button>`}).join('');
      constraintBody=`<div class="tp-solver-subbody"><p class="tiny">Require these players in the permanent squad by the end of the selected horizon. The solver chooses affordable timing.</p><input class="input" aria-label="Search target buy" placeholder="Search target buy…" value="${optEsc(o.targetQ||'')}" oninput="state.tpOpt.targetQ=this.value;clearTimeout(window._tpBuyTimer);window._tpBuyTimer=setTimeout(()=>renderPlanner(),90)">`
        + options.map(p=>`<button type="button" class="tp-ban-cand" onclick="tpOptToggleTargetBuy(${p.id})">${imgTag(p,'tp-micro-pic')}<span>${optEsc(p.name)} · ${money(p.price_tenths)}</span><em>＋ Target</em></button>`).join('')
        + `<div class="tp-tag-list">${tags||'<span class="tiny">No target buys selected.</span>'}</div></div>`;
    } else if (sub === 'completed') {
      const out=sq.find(p=>+p.id===+o.doneOut)||null;
      const choices=out?cands.filter(p=>+p.element_type===+out.element_type&&!sq.some(x=>+x.id===+p.id)):[];
      constraintBody=`<div class="tp-solver-subbody tp-force-box"><p class="tiny">Record ordinary transfers already made for GW${gwStart||'—'} using actual FPL transaction prices. Start from the public deadline squad (or an unchanged manual opening squad). Do not enter moves already included in a manually edited squad. Official visible records are matched automatically; private pending moves cannot be verified.</p>
        <div class="tp-force-grid"><label class="tp-field"><span>Sold</span><select class="input" aria-label="Completed outgoing player" onchange="state.tpOpt.doneOut=+this.value;state.tpOpt.doneIn=0;renderPlanner()"><option value="0">Choose sold player…</option>${sq.map(p=>`<option value="${p.id}" ${+p.id===+o.doneOut?'selected':''}>${optEsc(p.name)}</option>`).join('')}</select></label>
        <label class="tp-field"><span>Bought</span><select class="input" aria-label="Completed incoming player" onchange="state.tpOpt.doneIn=+this.value"><option value="0">Choose bought player…</option>${choices.map(p=>`<option value="${p.id}" ${+p.id===+o.doneIn?'selected':''}>${optEsc(p.name)}</option>`).join('')}</select></label>
        <label class="tp-field"><span>Actual sale (£m)</span><input type="number" class="input" min="0.1" step="0.1" value="${optEsc(o.doneSell||'')}" oninput="state.tpOpt.doneSell=this.value"></label>
        <label class="tp-field"><span>Actual purchase (£m)</span><input type="number" class="input" min="0.1" step="0.1" value="${optEsc(o.doneBuy||'')}" oninput="state.tpOpt.doneBuy=this.value"></label>
        <button type="button" class="btn primary" onclick="tpOptAddCompleted()">Record completed transfer</button></div>
        <div class="tp-fm-list">${completed.map((m,i)=>`<div class="tp-fm-row"><span>${optEsc(tpPlayerById(m.out_id)?.name||m.out_id)} → ${optEsc(tpPlayerById(m.in_id)?.name||m.in_id)} · ${money(m.sell_tenths)} / ${money(m.buy_tenths)}</span><button type="button" class="tp-btn-xs" aria-label="Remove completed transfer" onclick="tpOptRemoveCompleted(${i})">✕</button></div>`).join('')||'<span class="tiny">No user-reported completed transfers.</span>'}</div></div>`;
    } else if (sub === 'hold') {
      constraintBody = `<div class="tp-solver-subbody"><p class="tiny">Lock squad players to prevent the solver from selling them (${locks.size} held).</p><div class="tp-lock-grid">${sq.map(p => `<button type="button" class="tp-lock-pill ${locks.has(+p.id) ? 'active' : ''}" onclick="tpOptToggleLock(${p.id})">${imgTag(p, 'tp-micro-pic')}<span>${optStatusIcon(p)}${optEsc(p.name)}</span></button>`).join('')}</div></div>`;
    } else if (sub === 'sell') {
      constraintBody = `<div class="tp-solver-subbody"><p class="tiny">Require these squad players to be permanently sold by the end of the selected horizon (${sells.size} flagged).</p><div class="tp-lock-grid">${sq.map(p => `<button type="button" class="tp-lock-pill is-sell ${sells.has(+p.id) ? 'active' : ''}" onclick="tpOptToggleForceSell(${p.id})">${imgTag(p, 'tp-micro-pic')}<span>${optStatusIcon(p)}${optEsc(p.name)}</span></button>`).join('')}</div></div>`;
    } else if (sub === 'avoid_team') {
      constraintBody = `<div class="tp-solver-subbody"><p class="tiny">Block incoming targets from selected clubs (${avoidTeams.size} avoided).</p><div class="tp-team-pill-grid">${matrixTeams.map(tm => `<button type="button" class="tp-team-pill ${avoidTeams.has(+tm.id) ? 'active' : ''}" onclick="tpOptToggleAvoidTeam(${tm.id})">${teamBadge(tm)}<span>${optEsc(tm.short_name)}</span></button>`).join('') || '<span class="tiny">Loading clubs…</span>'}</div></div>`;
    } else if (isBb && sub === 'chips') {
      constraintBody = window.vxBbRenderSolverChips(gws, sq);
    } else {
      const fmRows = (cfg.forced_moves || []).map((fm, idx) => {
        const op = tpPlayerById(fm.out_id) || { id: fm.out_id, name: fm.out_name };
        const ip = tpPlayerById(fm.in_id) || { id: fm.in_id, name: fm.in_name };
        return `<div class="tp-fm-row"><span class="tp-fm-gw">GW${fm.gw}</span><div class="tp-move-chip">${imgTag(op, 'tp-micro-pic')}<span class="tp-out">${optStatusIcon(op)}${optEsc(fm.out_name)}</span><span class="tp-arrow">→</span>${imgTag(ip, 'tp-micro-pic')}<span class="tp-in">${optStatusIcon(ip)}${optEsc(fm.in_name)}</span></div><button type="button" class="tp-btn-xs" onclick="tpOptRemoveForcedMove(${idx})">✕</button></div>`;
      }).join('');
      constraintBody = `<div class="tp-solver-subbody tp-force-box"><h4>Force a Move</h4>`
        + `<div class="tp-force-grid">`
        + `<label class="tp-field"><span>Out</span><select class="input" onchange="state.tpOpt.forceOutId=+this.value;state.tpOpt.forceInId=0;renderPlanner()">${futureSq.map(p => `<option value="${p.id}" ${+p.id === forceOutIdEff ? 'selected' : ''}>${optEsc(p.name)} (${p.position} · ${money(p.price_tenths)})</option>`).join('')}</select></label>`
        + `<label class="tp-field"><span>In</span><select class="input" onchange="state.tpOpt.forceInId=+this.value"><option value="0">Choose replacement…</option>${forceInChoices.map(p => `<option value="${p.id}" ${+p.id === +o.forceInId ? 'selected' : ''}>${optEsc(p.name)} (${optEsc(p.team_short)} · ${money(p.price_tenths)} · ${(+p.horizon_xpts || 0).toFixed(1)} xP)</option>`).join('')}</select></label>`
        + `<label class="tp-field"><span>GW</span><select class="input" onchange="state.tpOpt.forceGw=+this.value;state.tpOpt.forceOutId=0;state.tpOpt.forceInId=0;renderPlanner()">${gws.map(w => `<option value="${w.gw}" ${+w.gw === forceGwVal ? 'selected' : ''}>GW ${w.gw}</option>`).join('')}</select></label>`
        + `<button type="button" class="btn primary tp-add-move-btn" onclick="state.tpOpt.forceOutId=${forceOutIdEff};state.tpOpt.forceGw=${forceGwVal};tpOptAddForcedMove()">+ Add move</button>`
        + `</div><div class="tp-fm-list">${fmRows || '<span class="tiny">No forced transfers scheduled.</span>'}</div></div>`;
    }

    const totalConstraints = locks.size + bans.size + sells.size + targets.size + avoidTeams.size + (cfg.forced_moves || []).length + completed.length;
    const compareHtml = renderComparePlansGraphic();
    const solverTabsArr = isBb
      ? [['exclusions', `Exclusions (${bans.size})`], ['hold', `Hold (${locks.size})`], ['sell', `Sell (${sells.size})`], ['target', `Buy (${targets.size})`], ['completed', `Completed (${completed.length})`], ['avoid_team', `Avoid Team (${avoidTeams.size})`], ['chips', `Chips${chipCount ? ` (${chipCount})` : (o.autoChips ? ' (Auto)' : '')}`], ['more', `Schedule (${(cfg.forced_moves || []).length})`]]
      : [['exclusions', `Exclusions (${bans.size})`], ['hold', `Hold (${locks.size})`], ['sell', `Sell (${sells.size})`], ['target', `Buy (${targets.size})`], ['completed', `Completed (${completed.length})`], ['avoid_team', `Avoid Team (${avoidTeams.size})`], ['more', `Schedule (${(cfg.forced_moves || []).length})`]];

    const modes = ['Template', 'Normal', 'Aggressive'];
    const chosenMode = modes.includes(o.planModePreview) ? o.planModePreview : 'Normal';
    if (chosenMode === 'Normal' && !busy) ensureSolverLeagues();
    const leagueDirectory = o.solverLeagueDirectory;
    const manager = solverManagerId();
    const sameDirectory = manager && leagueDirectory?.mid === manager;
    const leagueChoices = sameDirectory ? leagueDirectory.leagues : [];
    const modeNotes = {Template:'Protect projected points with verified Top 10K manager ownership.', Normal:'Use your selected mini-league and published rival transfers to plan a sustainable route.', Aggressive:'Find verified low-owned upside; compare hits and chips against their net points.'};
    const leagueControl = chosenMode === 'Normal' ? `<label class="tp-field tp-solver-league"><span>Classic mini-league</span><select class="input" aria-label="Classic mini-league" onchange="tpSetSolverLeague(this.value)" ${busy || !leagueChoices.length ? 'disabled' : ''}><option value="">${!manager ? 'Sync manager on Home' : sameDirectory && leagueDirectory.loading ? 'Loading memberships…' : leagueChoices.length ? 'Select mini-league' : 'No verified leagues'}</option>${leagueChoices.map(l=>`<option value="${l.id}" ${l.id===o.solverLeagueId?'selected':''}>${optEsc(l.name)}</option>`).join('')}</select>${sameDirectory && leagueDirectory.error ? `<button type="button" class="tp-btn-xs" onclick="tpRefreshSolverLeagues()" ${busy?'disabled':''}>Retry leagues</button>` : ''}</label>` : '';
    const windowCfg = solverRequestWindow(cfg, o, 'solver');
    const limit = solverHorizonLimit();
    const shownHorizon = Math.min(limit, windowCfg.horizon);
    const syncedLedger=t.data?.team_state;
    const freshLedger=syncedLedger?.gw===gwStart&&o.lastCompletedContext===o.completedContext&&o.lastCompletedSignature===JSON.stringify(completed);
    const pendingLabel=freshLedger?`${syncedLedger.completed_count} reconciled · ${syncedLedger.remaining_ft} FT · ${money(syncedLedger.bank)} bank`
      : completed.length?`${completed.length} reported · reconcile on solve`:'Private moves unconfirmed';
    const ledgerNote=freshLedger?`<p class="tiny">${syncedLedger.official_count} official · ${syncedLedger.reported_count} user-reported. Prior hits: ${syncedLedger.opening_ft_estimated?'estimated ':''}${syncedLedger.completed_hits*4} pts (not charged again in recommendations). ${syncedLedger.fulfilled_schedules||syncedLedger.fulfilled_sells?'Completed records also satisfy '+((syncedLedger.fulfilled_schedules||0)+(syncedLedger.fulfilled_sells||0))+' planned constraints.':''}${syncedLedger.pending_private_unverified?' Unpublished transfers may not be visible.':''}</p>`:'';
    const selectedPlan = (t.data?.paths || []).find(p => p.id === t.data?.recommended_path_id && p.id !== 'baseline');
    const lastStrategy = t.data?.strategy;
    const strategyInfo = lastStrategy ? `<section class="tp-solver-mode-result" aria-label="Strategy evidence"><strong>${optEsc(lastStrategy.mode)} · ${lastStrategy.status==='active'?'Verified observations':'Conservative fallback'}</strong><p>${optEsc(lastStrategy.objective || '')}</p><p>${optEsc(lastStrategy.note || '')}</p>${lastStrategy.math_status ? `<p>${lastStrategy.math_status.robustness==='sensitive'?'Alternatives are close under changing planning assumptions. ':''}${lastStrategy.math_status.appearance==='partial'?'Some appearance information is unavailable. ':''}${lastStrategy.math_status.joint_evidence==='published_joint_uncalibrated'?'Published outcome evidence is limited; no verified win probability.':'Joint outcome confidence unavailable.'}</p>` : ''}${lastStrategy.status==='active' ? `<small>${lastStrategy.published_gw ? 'Published GW'+optEsc(lastStrategy.published_gw)+' · ' : ''}${optEsc(lastStrategy.sample)} ${lastStrategy.mode==='Aggressive'?'player ownership records':'manager squads'}${lastStrategy.strata ? ' · '+optEsc(lastStrategy.strata)+' rank strata' : ''}${lastStrategy.observed_at ? ' · '+optEsc(new Date(lastStrategy.observed_at*1000).toLocaleString()) : ''}</small>` : ''}${lastStrategy.mode==='Normal' && lastStrategy.status==='active' ? `<p>${optEsc(lastStrategy.league_name)} · Rank ${optEsc(lastStrategy.own_rank)} · ${lastStrategy.leader_gap>0?optEsc(lastStrategy.leader_gap)+' points behind leader':optEsc(Math.abs(lastStrategy.leader_gap))+' points ahead of nearest sampled rival'} · ${optEsc(lastStrategy.recent_transfers)} recent observed rival transfers</p>${(lastStrategy.rivals||[]).map(x=>`<p>Rank ${optEsc(x.rank)}: ${Number(x.expected_swing)>=0?'+':''}${optEsc(x.expected_swing)} xPts vs fixed published squad · ${optEsc(x.observed_recent_transfers)} observed moves${x.recent_buys?.length?' · Bought '+optEsc(x.recent_buys.join(', ')):''}${x.recent_sells?.length?' · Sold '+optEsc(x.recent_sells.join(', ')):''}</p>`).join('')}` : ''}${lastStrategy.recommendation?.hits ? `<p>${lastStrategy.recommendation.manual_constraints?'User-forced constraints; ':''}${lastStrategy.recommendation.net_vs_no_hit==null?'Net advantage versus no-hit unavailable':optEsc(lastStrategy.recommendation.net_vs_no_hit)+' net xPts vs best found zero-hit route'}</p>` : ''}${lastStrategy.recommendation?.chips ? `<p>${lastStrategy.recommendation.net_vs_no_chip==null?'No comparable chip-free route':optEsc(lastStrategy.recommendation.net_vs_no_chip)+' net xPts vs best found chip-free route'}</p>` : ''}${(lastStrategy.incoming||[]).length ? `<p>${(lastStrategy.incoming||[]).map(x=>optEsc(x.name)+' '+optEsc(x.ownership_percent)+'% '+(lastStrategy.mode==='Aggressive'?(x.differential?'differential':'overall owned'):'sample owned')).join(' · ')}</p>` : ''}</section>` : '';
    const planSummary = selectedPlan
      ? `<div class="tp-solver-result-card"><div class="tp-solver-result-head"><div><small>Last completed solution${lastStrategy ? ' · '+optEsc(lastStrategy.mode) : ' · Legacy'} · ${optEsc(selectedPlan.weeks?.length || t.data?.horizon || '—')} GW</small><h4>${optEsc(selectedPlan.label || 'Recommended route')}</h4></div><div class="tp-solver-score"><strong>${selectedPlan.horizon_score != null && Number.isFinite(+selectedPlan.horizon_score) ? (+selectedPlan.horizon_score).toFixed(1) : '—'}</strong><span>Net xPts</span></div></div><div class="tp-solver-result-meta"><span>${optEsc(selectedPlan.total_transfers ?? '—')} transfers</span><span>${optEsc(selectedPlan.hits ?? '—')} hits</span><span>${selectedPlan.bank_final == null ? '—' : money(selectedPlan.bank_final)} bank</span></div><button type="button" class="btn tp-solver-preview" onclick="tpOptPreviewRecommended()" ${busy ? 'disabled' : ''}>Preview on pitch</button></div>`
      : '<div class="tp-solver-result-empty"><strong>Recommendations</strong><p>Run the solver to compare legal transfer paths with holding your squad.</p></div>';
    const legacySettings = `<div class="tp-solver-adv"><label class="tp-field"><span>Max bench value (optional squad constraint)</span><select class="input" aria-label="Max bench value" onchange="state.tpSolverCfg.max_bench_value=+this.value">${[[0,'No cap'],[165,'≤ £16.5m'],[175,'≤ £17.5m'],[185,'≤ £18.5m'],[200,'≤ £20.0m'],[220,'≤ £22.0m']].map(([v,l])=>`<option value="${v}" ${Math.round(+(cfg.max_bench_value||0))===v?'selected':''}>${l}</option>`).join('')}</select></label></div>`;
    return `<div class="tp-card tp-panel-full tp-solver-workspace"><div class="tp-solver-pane">`
      + `<div class="tp-solver-clean-heading"><div><h3>Transfer solver</h3></div><span class="tp-solver-engine-status">${busy ? 'Solving' : (t.data?._workspaceOnly || t._bbInstantPreview) ? 'Squad preview' : 'Squad loaded'}</span></div>`
      + `<div class="tp-solver-controls" aria-label="Solver controls">`
      + `<div class="tp-solver-control-row tp-solver-primary-row"><label class="tp-field tp-solver-mode"><span>Plan mode</span><select class="input" aria-label="Plan mode" aria-describedby="vxSolverModeNote" onchange="tpSetSolverPlanMode(this.value)" ${busy ? 'disabled' : ''}>${modes.map(mode => `<option value="${mode}" ${mode===chosenMode?'selected':''}>${mode}</option>`).join('')}</select></label><label class="tp-field tp-solver-horizon"><span class="tp-solver-range-label">Planning horizon <output id="vxSolverHorizonValue">${shownHorizon} GW</output></span><input type="range" min="1" max="${limit}" step="1" value="${shownHorizon}" aria-label="Planning horizon in gameweeks" oninput="tpSetSolverHorizon(this.value)" ${busy ? 'disabled' : ''}></label></div>`
      + `<p id="vxSolverModeNote" class="tp-solver-mode-note">${optEsc(modeNotes[chosenMode])}</p>`
      + leagueControl
      + `<div class="tp-solver-control-row tp-solver-secondary-row"><button type="button" class="tp-solver-constraint-toggle" aria-expanded="${constraintsOpen}" onclick="tpToggleSolverConstraints()" ${busy ? 'disabled' : ''}><span>Player constraints</span><strong>${totalConstraints || 'None'} <span aria-hidden="true">⌄</span></strong></button>`
      + `<label class="tp-field"><span>Chip strategy</span><select class="input" aria-label="Chip strategy" onchange="state.tpOpt.solverChipExplicit=true;const val=this.value;if(val==='none'){state.tpOpt.autoChips=false;tpOptClearChips()}else if(val==='auto'){state.tpOpt.autoChips=true;state.tpOpt.chipPlan={};saveChipPlan();renderPlanner()}else{state.tpOpt.autoChips=false;const [c,g]=val.split(':');tpOptSetChip(c,g)}"><option value="none" ${chipSelVal === 'none' ? 'selected' : ''}>No Chip</option><option value="auto" ${chipSelVal === 'auto' ? 'selected' : ''}>Auto · Compare chip plans</option>${(() => {
          const h1W = gws.slice(0, 10).filter(w => getHalfForGw(w.gw) === 1);
          const h2W = gws.slice(0, 10).filter(w => getHalfForGw(w.gw) === 2);
          const dl19 = getGw19DeadlineLabel();
          const renderGrp = (label, wks) => wks.length ? `<optgroup label="${optEsc(label)}">${['WC', 'FH', 'BB', 'TC'].map(c => wks.map(w => {
            const blk = getChipBlockedReason(c, w.gw);
            const val = `${c}:${w.gw}`;
            return `<option value="${val}" ${blk ? 'disabled' : ''} ${chipSelVal === val ? 'selected' : ''}>${c} · GW${w.gw}${blk ? ` (${optEsc(blk)})` : ''}</option>`;
          }).join('')).join('')}</optgroup>` : '';
          return renderGrp(`First Set · Expires GW19 (${dl19})`, h1W) + renderGrp('Second Set · GW20+ Fresh Set', h2W);
        })()}</select></label>`
      + `<div class="tp-solver-transfers-status"><span>Already transferred</span><strong>${optEsc(pendingLabel)}</strong></div></div>${ledgerNote}</div>`
          + (curChipEntries.length > 1 ? '<p class="tp-solver-mode-note">Manual schedule: ' + optEsc(curChipEntries.map(([c, gw]) => c + ' GW' + gw).join(' · ')) + '. Edit in Player constraints → Chips.</p>' : '')
      + (constraintsOpen ? `<div class="tp-solver-constraints"><div class="tp-subtabs-inline tp-solver-tabs">${solverTabsArr.map(([k,l])=>`<button type="button" class="${sub===k?'active':''}" onclick="state.tpOpt.solverTab='${k}';renderPlanner()">${l}</button>`).join('')}</div><div class="tp-pane-scroll">${constraintBody}</div></div>` : '')
      + `<div class="tp-solver-run-row"><button type="button" class="tp90Optimize tp-run-btn tp-solver-primary-action" onclick="tpRunCustomSolver()" ${busy ? 'disabled' : ''}>${busy ? 'SOLVING…' : 'RUN SOLVER'}</button><button type="button" class="tp-solver-legacy-toggle" aria-expanded="${!!o.solverSettingsOpen}" onclick="state.tpOpt.solverSettingsOpen=!state.tpOpt.solverSettingsOpen;renderPlanner()" ${busy?'disabled':''}>${o.solverSettingsOpen ? 'Hide' : 'Show'} squad constraint</button></div>`
      + (o.solverSettingsOpen ? `<div class="tp-solver-legacy">${legacySettings}</div>` : '')
      + (busy ? tpOptimizationPanel() : '')
      + planSummary
      + strategyInfo
      + compareHtml
      + `</div></div>`;
  }

  function renderEditTab() {
    const t = state.teamPlanner;
    const o = optState();
    const s = tpEffective();
    const sub = state.tpEditTab || 'overview';
    const ov = state.overrides || {};

    const subBar = `<div class="tp-subtabs-inline">${[['overview', 'Overview'], ['teams', 'Team Strengths'], ['fixtures', 'Fixtures'], ['sync', 'Sync Squad']].map(([k, l]) => `<button type="button" class="${sub === k || (sub === 'xmins' && k === 'overview') ? 'active' : ''}" onclick="tpSetEditTab('${k}')">${l}</button>`).join('')}</div>`;

    if (sub === 'overview' || sub === 'xmins') {
      const q = (state.tpEditQ || '').toLowerCase().trim();
      const owned = new Set((s?.all_players || []).map(p => +p.id));
      const cands = t.data?.candidates || [];
      const wiCur = t?.wi || 0;
      const flaggedPool = [...(s?.all_players || []), ...cands.filter(p => !owned.has(+p.id) && optAvailInfo(p, wiCur))];
      const basePool = o.editFilter === 'flagged'
        ? flaggedPool
        : [...(s?.all_players || []), ...cands.filter(p => !owned.has(+p.id)).slice(0, 60)];
      const seenIds = new Set();
      const pool = basePool.filter(p => {
        if (seenIds.has(+p.id)) return false;
        seenIds.add(+p.id);
        return true;
      });
      const flaggedCount = pool.filter(p => !!optAvailInfo(p, wiCur)).length;
      const shown = pool.filter(p => {
        if (o.editFilter === 'squad' && !owned.has(+p.id)) return false;
        if (o.editFilter === 'flagged' && !optAvailInfo(p, wiCur)) return false;
        if (o.editFilter === 'edited' && ov[String(p.id)] === undefined) return false;
        if (q && ![p.name, p.team_short, p.position, p.news || ''].join(' ').toLowerCase().includes(q)) return false;
        return true;
      }).slice(0, 42);

      const rows = shown.map(p => {
        const has = ov[String(p.id)] !== undefined;
        const val = has ? ov[String(p.id)] : (optPlayerXm(p, wiCur) ?? p.xmins ?? 90);
        const flagHtml = optAvailBadgeHtml(p, wiCur);
        const curveTxt = (p.weeks || []).slice(wiCur, wiCur + 4)
          .map(wk => `GW${wk.gw}:${wk.xmins != null ? Math.round(+wk.xmins) : Math.round(+p.xmins || 0)}'`).join(' · ');
        const noteSub = p.news || p.availability?.note || '';
        return `<div class="tp-edit-row ${has ? 'is-edited' : ''}">`
          + `<div class="tp-edit-id">${imgTag(p, 'tp-proj-pic')}<div><b>${optStatusIcon(p)}${optEsc(p.name)}${flagHtml}</b><small>${badgeTag(p)}${optEsc(p.team_short)} · ${p.position}${owned.has(+p.id) ? ' · Squad' : ''}${noteSub ? ` · ${optEsc(noteSub)}` : ''}</small>${curveTxt ? `<small class="tp-edit-curve">${optEsc(curveTxt)}</small>` : ''}</div></div>`
          + `<div class="tp-edit-ctrls">${[0, 60, 75, 90].map(m => `<button type="button" class="tp-xm-preset ${+val === m ? 'active' : ''}" onclick="tpSetOverride(${p.id},${m})">${m}</button>`).join('')}<input type="number" class="input tp-xm-input" min="0" max="90" value="${optEsc(val)}" onchange="tpSetOverride(${p.id},this.value)">${has ? `<button type="button" class="btn" title="Reset override" onclick="tpClearOverride(${p.id})">✕</button>` : ''}</div>`
          + `</div>`;
      }).join('') || `<p class="tiny tp-empty-cell">No players match current filter.</p>`;

      const ovCount = Object.keys(ov).length;
      return `<div class="tp-card tp-panel-full"><div class="tp-edit-pane">${subBar}`
        + `<div class="tp-blend-card">`
        + `<label class="tp-field"><span>Blend Model</span><select class="input" onchange="tpOptApplyBlend(this.value, null)">${[['canonical', 'VORTEX Canonical'], ['conservative', 'Conservative Minutes (-8%)'], ['ceiling', 'High Ceiling (+5%)'], ['custom', 'Custom Blend']].map(([k, l]) => `<option value="${k}" ${o.blendModel === k ? 'selected' : ''}>${l}</option>`).join('')}</select></label>`
        + `<label class="tp-field tp-slider-field"><span>Weight <b>${o.blendWeight}%</b></span><input type="range" min="0" max="100" step="5" value="${o.blendWeight}" oninput="tpOptApplyBlend(null, this.value)"></label>`
        + `<div class="tp-blend-actions"><button type="button" class="btn" onclick="tpClearOverride(null)">Reset (${ovCount})</button><button type="button" class="btn" onclick="tpOptApplyXminsFast()">Apply xMins</button><button type="button" class="btn primary" onclick="tpApplyOverridesAndRun()">Apply &amp; Solve</button></div>`
        + `</div>`
        + `<div class="tp-edit-toolbar"><input id="tpEditQ" class="input" placeholder="Search player, club, or injury news…" value="${optEsc(state.tpEditQ || '')}" oninput="state.tpEditQ=this.value;clearTimeout(window._tpEditTimer);window._tpEditTimer=setTimeout(()=>renderPlanner(),90)"><div class="tp-seg">${[['all', 'All'], ['squad', 'Squad'], ['flagged', `Flagged (${flaggedCount})`], ['edited', `Edited (${ovCount})`]].map(([k, l]) => `<button type="button" class="${o.editFilter === k ? 'active' : ''}" onclick="state.tpOpt.editFilter='${k}';renderPlanner()">${l}</button>`).join('')}</div></div>`
        + `<div class="tp-edit-hdr"><span>xMINS &amp; AVAILABILITY OVERRIDES</span><small>${ovCount} active override${ovCount === 1 ? '' : 's'}</small></div>`
        + `<div class="tp-pane-scroll tp-edit-list">${rows}</div></div></div>`;
    }

    const matrix = state.teamMatrix?.teams || [];
    if (!matrix.length && !state._optMatrixRequested) {
      state._optMatrixRequested = true;
      ensureTeamMatrix().then(() => renderPlanner()).catch(() => {});
    }

    if (sub === 'teams') {
      const attDef = matrix.map(tm => {
        const avgXg = Number(avgText(tm, 'XG')) || 1.2;
        const avgCs = Number(String(avgText(tm, 'CS')).replace('%', '')) || 25;
        return { tm, avgXg, avgCs, attPct: Math.min(100, Math.round((avgXg / 2.4) * 100)), defPct: Math.min(100, Math.round((avgCs / 48) * 100)) };
      }).sort((a, b) => (b.avgXg + b.avgCs / 20) - (a.avgXg + a.avgCs / 20));

      return `<div class="tp-card tp-panel-full"><div class="tp-edit-pane">${subBar}<div class="tp-pane-scroll">${attDef.length ? `<div class="tp-strength-list">${attDef.map(({ tm, avgXg, avgCs, attPct, defPct }) =>
        `<div class="tp-str-row">`
        + `<div class="tp-str-club">${teamBadge(tm)}<div><b>${optEsc(tm.short_name || tm.name)}</b><small>${optEsc(tm.name || '')}</small></div></div>`
        + `<div class="tp-str-bars">`
        + `<div class="tp-bar-line"><span>ATT</span><div class="tp-bar-track"><div class="tp-bar-fill is-att" style="width:${attPct}%"></div></div><b>${avgXg.toFixed(2)} xG</b></div>`
        + `<div class="tp-bar-line"><span>DEF</span><div class="tp-bar-track"><div class="tp-bar-fill is-def" style="width:${defPct}%"></div></div><b>${Math.round(avgCs)}% CS</b></div>`
        + `</div></div>`
      ).join('')}</div>` : '<p class="tiny tp-empty-cell">Loading 20-team Attack & Defense projections…</p>'}</div></div></div>`;
    }

    if (sub === 'fixtures') {
      const gws = matrix[0]?.weeks || [];
      const fMode = o.fixtureMode || 'FDR';
      const sortKey = o.fixtureSort || 'avg';
      const sorted = [...matrix].sort((a, b) => {
        if (sortKey.startsWith('gw:')) {
          const gi = +sortKey.slice(3);
          const av = a.weeks?.[gi]?.fixtures?.[0]?.[fMode === 'FDR' ? 'fdr' : (fMode === 'XG' ? 'xg' : 'cs_pct')] ?? 99;
          const bv = b.weeks?.[gi]?.fixtures?.[0]?.[fMode === 'FDR' ? 'fdr' : (fMode === 'XG' ? 'xg' : 'cs_pct')] ?? 99;
          return fMode === 'FDR' ? (+av - +bv) : (+bv - +av);
        }
        return matrixEasyCompare(a, b, fMode);
      });
      return `<div class="tp-card tp-panel-full"><div class="tp-edit-pane">${subBar}`
        + `<div class="tp-subtoolbar"><span class="tiny">10-GW Fixture Matrix · All ${matrix.length || 20} clubs unlocked</span><div class="tp-seg">${[['FDR', 'FDR'], ['XG', 'xG'], ['CS', 'CS%']].map(([k, l]) => `<button type="button" class="${fMode === k ? 'active' : ''}" onclick="state.tpOpt.fixtureMode='${k}';renderPlanner()">${l}</button>`).join('')}</div></div>`
        + `<div class="tp-pane-scroll">${sorted.length ? `<div class="tpTableWrap teamTable tp-fix-table"><table class="tpTable"><thead><tr><th class="stickyTeam">Team</th>${gws.map((w, gi) => `<th class="num"><button type="button" class="tp-thbtn ${sortKey === 'gw:' + gi ? 'is-sorted' : ''}" onclick="state.tpOpt.fixtureSort='gw:${gi}';renderPlanner()">GW${w.gw}</button></th>`).join('')}<th class="num"><button type="button" class="tp-thbtn ${sortKey === 'avg' ? 'is-sorted' : ''}" onclick="state.tpOpt.fixtureSort='avg';renderPlanner()">AVG</button></th></tr></thead><tbody>${sorted.map(tm => `<tr><td class="stickyTeam"><div class="teamName">${teamBadge(tm)}<b>${optEsc(tm.short_name)}</b></div></td>${tm.weeks.map(w => `<td>${matrixCell(w, fMode)}</td>`).join('')}<td class="num"><b>${avgText(tm, fMode)}</b></td></tr>`).join('')}</tbody></table></div>` : '<p class="tiny tp-empty-cell">Loading unlocked 10-GW fixture matrix…</p>'}</div></div></div>`;
    }

    const plat = o.syncPlatform || 'desktop';
    const homeMid = optHomeManagerId();
    return `<div class="tp-card tp-panel-full"><div class="tp-edit-pane">${subBar}<div class="tp-pane-scroll tp-sync-pane">`
      + `<div class="tp-sync-card">`
      + `<h4>Home Manager Sync</h4>`
      + `<p class="tiny">${homeMid ? `USING MANAGER ID #${optEsc(homeMid)} SET ON HOME TAB.` : 'NO HOME MANAGER ID SET YET — ENTER YOUR ID ON THE HOME TAB.'}</p>`
      + `<div class="tp-sync-id-row"><button type="button" class="btn primary" onclick="tpOptSyncManagerId()">${homeMid ? `RE-SYNC MANAGER #${optEsc(homeMid)}` : 'SYNC SQUAD'}</button></div>`
      + `</div>`
      + `<div class="tp-sync-card">`
      + `<div class="tp-sync-inst-head"><h4>Direct Team JSON Import</h4><div class="tp-seg"><button type="button" class="${plat === 'desktop' ? 'active' : ''}" onclick="state.tpOpt.syncPlatform='desktop';renderPlanner()">Desktop</button><button type="button" class="${plat === 'mobile' ? 'active' : ''}" onclick="state.tpOpt.syncPlatform='mobile';renderPlanner()">Mobile</button></div></div>`
      + (plat === 'desktop'
        ? `<ol class="tp-sync-steps"><li>Log in to <b>fantasy.premierleague.com</b> on desktop.</li><li>Open <code>/api/my-team/YOUR_ID/</code> (or current GW picks JSON) in a browser tab.</li><li>Copy the full JSON response and paste it below to sync exact bank & FT before deadline.</li></ol>`
        : `<ol class="tp-sync-steps"><li>Log in to FPL in Safari / Chrome on mobile.</li><li>Visit <code>fantasy.premierleague.com/api/my-team/YOUR_ID/</code> and copy all text.</li><li>Tap <b>Go to Paste JSON</b> below to load your exact 15-player squad.</li></ol>`)
      + `<button type="button" class="tp90Optimize tp-paste-open-btn" onclick="state.tpOpt.pasteModalOpen=true;state.tpOpt.pasteError='';renderPlanner()">Go to Paste JSON →</button>`
      + `</div>`
      + `</div></div>`;
  }

  function renderChipsDropdown(weeks) {
    const o = optState();
    const chipCount = activeChipCount();
    const h1Weeks = (weeks || []).filter(w => getHalfForGw(w.gw) === 1);
    const h2Weeks = (weeks || []).filter(w => getHalfForGw(w.gw) === 2);
    const dl19 = getGw19DeadlineLabel();
    const usedMap = getUsedChipMap();
    const assignedForHalf = (code, h) => {
      for (const [k, v] of Object.entries(o.chipPlan || {})) {
        if (chipBaseCode(k) === code && +v > 0 && getHalfForGw(v) === h) return +v;
      }
      return 0;
    };
    const renderOptList = (code, wks) => wks.map(w => {
      const blk = getChipBlockedReason(code, w.gw);
      const sel = assignedForHalf(code, getHalfForGw(w.gw)) === +w.gw;
      return `<option value="${w.gw}" ${blk ? 'disabled' : ''} ${sel ? 'selected' : ''}>GW ${w.gw}${blk ? ` · ${optEsc(blk)}` : ''}</option>`;
    }).join('');
    return `<div class="tp-chips-wrap">`
      + `<button type="button" class="tp-chips-btn ${chipCount > 0 ? 'has-chips' : ''}" onclick="tpOptToggleChipsPopover()" aria-expanded="${!!o.chipsOpen}">`
      + `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="3"/><path d="M9 9h6v6H9zM9 1v3M15 1v3M9 20v3M15 20v3M1 9h3M1 15h3M20 9h3M20 15h3"/></svg>`
      + `<span>Chips${chipCount ? ` (${chipCount})` : ''}</span><span class="tp-caret" aria-hidden="true">⌄</span></button>`
      + (o.chipsOpen ? `<div class="tp-chips-popover" role="dialog" aria-label="Chip Strategy">`
          + `<div class="tp-chips-pop-head"><strong>Chip Strategy</strong><button type="button" class="tp-btn-xs" onclick="tpOptClearChips()">Clear</button></div>`
          + `<div class="tp-chips-half-note">${h1Weeks.length ? `<span>1st Set expires GW19 (${optEsc(dl19)})</span>` : ''}${h2Weeks.length ? `<span>${h1Weeks.length ? ' · ' : ''}GW20+ fresh set of 4</span>` : ''}</div>`
          + ['WC', 'FH', 'BB', 'TC'].map(code => {
              const a1 = assignedForHalf(code, 1);
              const a2 = assignedForHalf(code, 2);
              const u1 = (usedMap[code] || []).find(g => g <= 19);
              const u2 = (usedMap[code] || []).find(g => g >= 20);
              const activeTxt = [a1 ? `GW${a1} (expires GW19)` : '', a2 ? `GW${a2} (GW20+ set)` : ''].filter(Boolean).join(' · ');
              const subTxt = activeTxt || [u1 ? `1st used GW${u1}` : (h1Weeks.length ? '1st avail · expires GW19' : ''), u2 ? `2nd used GW${u2}` : (h2Weeks.length ? 'GW20+ fresh' : '')].filter(Boolean).join(' · ');
              if (h1Weeks.length && h2Weeks.length) {
                return `<div class="tp-chip-row ${(a1 || a2) ? 'is-active' : ''}">`
                  + `<div class="tp-chip-info"><b>${CHIP_LABELS[code]}</b><small>${optEsc(subTxt)}</small></div>`
                  + `<div class="tp-chip-sels">`
                  + `<select class="input tp-chip-sel" aria-label="${CHIP_LABELS[code]} first half (expires GW19)" ${u1 ? 'disabled' : ''} onchange="tpOptSetChip('${code}', this.value, 1)"><option value="0" ${a1 === 0 ? 'selected' : ''}>${u1 ? `Used GW${u1}` : '1st: Off'}</option>${renderOptList(code, h1Weeks)}</select>`
                  + `<select class="input tp-chip-sel" aria-label="${CHIP_LABELS[code]} second half (GW20+)" ${u2 ? 'disabled' : ''} onchange="tpOptSetChip('${code}', this.value, 2)"><option value="0" ${a2 === 0 ? 'selected' : ''}>${u2 ? `Used GW${u2}` : '2nd: Off'}</option>${renderOptList(code, h2Weeks)}</select>`
                  + `</div></div>`;
              }
              const onlyWks = h1Weeks.length ? h1Weeks : h2Weeks;
              const half = h1Weeks.length ? 1 : 2;
              const a = half === 1 ? a1 : a2;
              const u = half === 1 ? u1 : u2;
              return `<div class="tp-chip-row ${a ? 'is-active' : ''}">`
                + `<div class="tp-chip-info"><b>${CHIP_LABELS[code]}</b><small>${optEsc(subTxt)}</small></div>`
                + `<select class="input tp-chip-sel" aria-label="${CHIP_LABELS[code]} gameweek" ${u ? 'disabled' : ''} onchange="tpOptSetChip('${code}', this.value, ${half})"><option value="0" ${a === 0 ? 'selected' : ''}>${u ? `Used GW${u}` : 'Off'}</option>${renderOptList(code, onlyWks)}</select>`
                + `</div>`;
            }).join('')
          + `<div class="tp-chips-pop-foot"><button type="button" class="btn primary" onclick="state.tpOpt.chipsOpen=false;tpRunCustomSolver()">Apply & Solve</button><button type="button" class="btn" onclick="state.tpOpt.chipsOpen=false;renderPlanner()">Done</button></div>`
          + `</div>` : '')
      + `</div>`;
  }

  function renderPasteModal() {
    const o = optState();
    if (!o.pasteModalOpen) return '';
    return `<div class="tp-modal-backdrop" role="dialog" aria-modal="true" aria-label="Paste FPL Squad JSON">`
      + `<div class="tp-modal-card">`
      + `<div class="tp-modal-head"><h3>Paste FPL Squad JSON</h3><button type="button" class="btn" onclick="state.tpOpt.pasteModalOpen=false;renderPlanner()">✕</button></div>`
      + `<p class="tiny">Paste the JSON response from <code>/api/my-team/{id}/</code>, <code>/picks/</code>, or a JSON array of 15 player IDs.</p>`
      + `<textarea id="tpPasteJsonArea" class="input tp-paste-area" rows="7" placeholder='{"picks":[{"element":1},{"element":2}...],"transfers":{"bank":15,"limit":2,"made":0}}'></textarea>`
      + (o.pasteError ? `<div class="plannerError">${optEsc(o.pasteError)}</div>` : '')
      + `<div class="tp-modal-foot"><button type="button" class="btn" onclick="state.tpOpt.pasteModalOpen=false;renderPlanner()">Cancel</button><button type="button" class="btn primary" onclick="tpOptImportJson()">Import Squad & Optimize</button></div>`
      + `</div></div>`;
  }

  function renderPendingSolveModal() {
    const o = optState();
    const t = state.teamPlanner;
    if (!o.pendingSolveModalOpen || !o.pendingSolvePlanId || !t) return '';
    const plan = (t.data?.paths || []).find(p => p.id === o.pendingSolvePlanId);
    if (!plan) return '';
    return `<div class="tp-modal-backdrop" role="dialog" aria-modal="true" aria-label="Apply solved plan" onclick="if(event.target===this){state.tpOpt.pendingSolveModalOpen=false;renderPlanner()}">`
      + `<div class="tp-modal-card tp-pending-modal">`
      + `<div class="tp-modal-head"><h3>Apply Solved Result</h3><button type="button" class="btn" onclick="state.tpOpt.pendingSolveModalOpen=false;renderPlanner()" aria-label="Close">✕</button></div>`
      + `<div class="tp-pending-choices">`
      + `<button type="button" class="btn tp-pending-choice-btn" onclick="tpOptApplyPlanToCurrent('${optEsc(plan.id)}')">Overwrite Current Team?</button>`
      + `<button type="button" class="btn primary tp-pending-choice-btn" onclick="tpOptSavePendingToVortexPlan1()">Save in Vortex Plan 1?</button>`
      + `</div>`
      + `</div></div>`;
  }

  function renderXminsModal() {
    const o = optState();
    const pid = +o.xminsModalId;
    if (!pid || window.VX_UI_GG2 === false) return '';
    const p = tpPlayerById(pid) || (tpEffective()?.all_players || []).find(x => +x.id === pid);
    if (!p) return '';
    const wi = state.teamPlanner?.wi || 0;
    const hasOvr = optManualXm(pid) !== null;
    const val = Math.max(0, Math.min(90, Math.round(Number(o.xminsModalVal ?? optPlayerXm(p, wi) ?? 80))));
    const baseW = (p._orig_weeks || p.weeks || [])[wi] || {};
    const estXp = optEstimateWeekXptsForXm(p, baseW, val);
    const flagHtml = optAvailBadgeHtml(p, wi);
    const newsTxt = p.news || p.availability?.note || '';
    const wks = (p._orig_weeks || p.weeks || []).slice(0, 10);
    const curveHtml = wks.map(wk => {
      const af = wk.availability_factor;
      const pct = af != null ? Math.round(af * 100) : 100;
      const xmW = wk.xmins != null ? Math.round(+wk.xmins) : Math.round(+p.xmins || 0);
      const cls = af != null && af <= 0 ? 'is-out' : (af != null && af < 0.99 ? 'is-dim' : 'is-ok');
      return `<div class="tp-xm-cell ${cls}" title="GW${wk.gw}: ${pct}% avail · ${xmW}' xMins"><span>GW${wk.gw}</span><b>${xmW}'</b></div>`;
    }).join('');

    return `<div class="tp-modal-backdrop" role="dialog" aria-modal="true" aria-label="Adjust Expected Minutes" onclick="if(event.target===this){state.tpOpt.xminsModalId=0;renderPlanner()}">`
      + `<div class="tp-modal-card tp-xmins-modal">`
      + `<div class="tp-modal-head">`
      + `<div class="tp-xm-head-id">${imgTag(p, 'tp-mini-pic')}<div><h3>${optEsc(p.name)}${flagHtml}</h3><small>${optEsc(p.team_short)} · ${optEsc(p.position)} · ${money(p.price_tenths)}${newsTxt ? ` · ${optEsc(newsTxt)}` : ''}</small></div></div>`
      + `<button type="button" class="btn" onclick="state.tpOpt.xminsModalId=0;renderPlanner()" aria-label="Close">✕</button>`
      + `</div>`
      + `<div class="tp-xm-curve-box"><div class="tp-xm-curve-lbl"><span>Official GW+1..GW+10 Availability Horizon</span><small>${optEsc(p.availability?.source || 'canonical')}</small></div><div class="tp-xm-curve-grid">${curveHtml}</div></div>`
      + `<div class="tp-xm-edit-box">`
      + `<div class="tp-xm-input-row"><label for="tpXmModalRange">Manual xMins Override</label><div class="tp-xm-num-wrap"><input id="tpXmModalNum" type="number" class="input tp-xm-input" min="0" max="90" value="${val}" oninput="tpOptSetModalXm(this.value)"><strong id="tpXmModalPreview">${estXp.toFixed(1)} xPts (GW${baseW.gw || ''})</strong></div></div>`
      + `<input id="tpXmModalRange" type="range" min="0" max="90" step="5" value="${val}" oninput="tpOptSetModalXm(this.value)">`
      + `<div class="tp-xm-modal-presets">${[[0, "0' Out"], [30, "30' Sub"], [45, "45' Risk"], [60, "60' Early"], [75, "75' Reg"], [90, "90' Full"]].map(([m, l]) => `<button type="button" data-xm="${m}" class="tp-xm-preset ${val === m ? 'active' : ''}" onclick="tpOptSetModalXm(${m})">${l}</button>`).join('')}</div>`
      + `</div>`
      + `<div class="tp-modal-foot tp-xm-modal-foot">`
      + (hasOvr ? `<button type="button" class="btn" onclick="tpOptClearModalXm(true)">Reset Official</button>` : `<button type="button" class="btn" onclick="state.tpOpt.xminsModalId=0;renderPlanner()">Cancel</button>`)
      + `<div class="tp-xm-foot-actions"><button type="button" class="btn" onclick="tpOptSaveModalXm('preview')">Preview</button><button type="button" class="btn" onclick="tpOptSaveModalXm('sync')">Apply xMins</button><button type="button" class="btn primary" onclick="tpOptSaveModalXm('solve')">Apply &amp; Solve</button></div>`
      + `</div></div></div>`;
  }

  function ensureWorkspaceHost(root) {
    let host = root.querySelector(':scope > .tp-workspace-host');
    if (!host) {
      host = document.createElement('div');
      host.className = 'tp-workspace-host';
      root.insertBefore(host, root.firstChild);
    }
    return host;
  }

  window.renderPlanner = function () {
    const root = document.getElementById('planner');
    if (!root) return;
    const host = ensureWorkspaceHost(root);
    const focus = document.activeElement?.id;
    const selStart = document.activeElement?.selectionStart;

    state.tpLandingManual = false;
    state.tp90Entered = true;

    const homeMid = optHomeManagerId();
    const needManagerRefresh = Boolean(
      homeMid && (
        String(state.managerId || '') !== homeMid ||
        (state.entry?.id != null && String(state.entry.id) !== homeMid) ||
        (state.teamPlanner && !String(state.teamPlanner.draftKey || '').includes(':' + homeMid + ':'))
      )
    );
    if (state.teamPlanner && !state.tpRun && !state._optAutoBooting && (
      (needManagerRefresh && state._optSyncAttemptedMid !== homeMid) ||
      ((state.squad || []).length === 15 && state.teamPlanner.draftKey !== tpDraftKey())
    )) {
      state.teamPlanner = null;
    }

    const isBb = !!window.VX_UI_FIX_BB;
    if (isBb && !state.teamPlanner && typeof window.vxBbEnsureInstantPlanner === 'function') {
      window.vxBbEnsureInstantPlanner();
    }
    if (isBb && state.teamPlanner?._bbInstantPreview && !state.tpRun && !state._optAutoBooting && !state.tpWorkspaceLoading && !state.tpError) {
      optEnsureSquadAndStart();
    }
    if (!state.teamPlanner) {
      if ((state.squad || []).length !== 15 && !state.tpRun && !state._optAutoBooting && !state.tpWorkspaceLoading && (state._optEmptyResolved || state.tpError)) {
        host.innerHTML = `<div class="tpShell tp90 tp-pro-shell">`
          + (state.tpError ? `<div class="tp-state-banner is-error" role="alert"><span>${optEsc(state.tpError)}</span><button type="button" class="btn" onclick="state.tpError='';state._optEmptyResolved=false;tp90Start(false)">Retry</button></div>` : '')
          + `<div class="tp-empty-state">`
          + `<h3>No 15-Player Squad Loaded Yet</h3>`
          + `<p class="tiny">Enter your FPL Manager ID on Home, or import your 15-man squad JSON directly to run 10-GW transfer and chip optimization.</p>`
          + `<div class="tp-empty-actions">`
          + `<button type="button" class="btn primary" onclick="state.tpOpt=state.tpOpt||{};state.tpOpt.pasteModalOpen=true;state.tpOpt.pasteError='';renderPlanner()">Import Squad JSON</button>`
          + `<button type="button" class="btn" onclick="if(typeof showTab==='function')showTab('pitch')">Go to Home Sync</button>`
          + `<button type="button" class="btn" onclick="state.tpError='';state._optEmptyResolved=false;tp90Start(false)">Retry</button>`
          + `</div></div>${renderPasteModal()}</div>`;
        return;
      }
      if (!state.tpRun && !state._optAutoBooting && !state.tpError) {
        optEnsureSquadAndStart();
      }
      if (isBb && !state.tpRun && typeof window.vxBbLoadingShell === 'function') {
        host.innerHTML = window.vxBbLoadingShell(homeMid)
          + (state.tpError ? `<div class="tp-state-banner is-error" role="alert"><span>${optEsc(state.tpError)}</span><button type="button" class="btn primary" onclick="state.tpError='';state._optSyncAttemptedMid='';tp90Start(false)">Retry</button></div>` : '');
        return;
      }
      host.innerHTML = `<div class="tp-init-shell">`
        + (state.tpRun
            ? tpOptimizationPanel()
            : `<div class="card tpRun"><div class="tpOrb" aria-hidden="true"><img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX"></div><h2>Loading Optimize Workspace</h2><p class="tiny">${homeMid ? `USING HOME MANAGER ID #${optEsc(homeMid)} · ` : ''}PREPARING SOCCER PITCH &amp; 10-GW PROJECTIONS…</p></div>`)
        + (state.tpError ? `<div class="tp-state-banner is-error" role="alert"><span>${optEsc(state.tpError)}</span><button type="button" class="btn primary" onclick="state.tpError='';state._optSyncAttemptedMid='';tp90Start(false)">Retry</button></div>` : '')
        + `</div>`;
      if (state.tpRun) tpUpdateProgress(state.tpRun);
      return;
    }

    const o = optState();
    const t = state.teamPlanner;
    const p = tpPath();
    const cascadedWeeks = p ? buildCascadedWeeks(p, t.manual || {}, o.chipPlan || {}, resolveSeedFtForPath(p)) : [];
    const totalWeeks = cascadedWeeks.length;
    if (t.wi >= totalWeeks) t.wi = Math.max(0, totalWeeks - 1);
    if (t.wi < 0) t.wi = 0;
    const { ws, win } = ensureGwWindow(t.wi || 0, totalWeeks);
    const visibleWeeks = cascadedWeeks.slice(ws, ws + win);
    const v = cascadedWeeks[t.wi] || effectiveWeekWithChip(tpEffective(), t.wi);
    const busy = !!state.tpRun;
    const tab = state.tpTab || 'planner';

    if (o.activeDraftId && !busy) syncActiveDraftSnapshot();

    const horizonNet = cascadedWeeks.reduce((acc, ew) => acc + (+ew?.score_net || 0), 0);
    const ms = v?.transfers || [];
    const ftStep = vxStepFT(v?.ft_before ?? activeStartingFT(), ms.length, v?.active_chip || '');
    const ftDisplay = `${ftStep.remainingFree}/${ftStep.ftBefore}`;
    const startFtVal = activeStartingFT();
    const ftIsEst = isFtEstimated();
    const ftIsManual = isManualFtOverride();
    const syncedFtVal = Number.isInteger(state.syncedFreeTransfers)
      ? state.syncedFreeTransfers
      : (Number.isInteger(state.home_next_ft) ? state.home_next_ft : 1);
    const pendingCnt = Number(state.pendingTransfersCount || 0);
    const gg2Enabled = window.VX_UI_GG2 !== false;

    let rightBody = '';
    if (tab === 'planner') rightBody = renderPlannerTab();
    else if (tab === 'projections') rightBody = renderProjectionsTab();
    else if (tab === 'solver') rightBody = renderSolverTab();
    else rightBody = renderEditTab();

    const prevBtn = `<button type="button" class="tp-gw-arrow" onclick="tpStepWeek(-1)" ${t.wi <= 0 || busy ? 'disabled' : ''} aria-label="Previous Gameweek" title="Previous Gameweek"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12.5 15L7.5 10l5-5"/></svg></button>`;
    const nextBtn = `<button type="button" class="tp-gw-arrow" onclick="tpStepWeek(1)" ${t.wi >= totalWeeks - 1 || busy ? 'disabled' : ''} aria-label="Next Gameweek" title="Next Gameweek"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7.5 15l5-5-5-5"/></svg></button>`;

    const ftKpiHtml = gg2Enabled
      ? `<div class="tp-kpi tp-ft-kpi">`
        + `<button type="button" class="tp-ft-trigger ${o.ftPopOpen ? 'is-open' : ''}" onclick="tpOptToggleFtPopover()" aria-expanded="${!!o.ftPopOpen}" title="View or manually override Starting Free Transfers">`
        + `<span>FT${ftIsEst ? `<em class="tp-ft-tag is-est">estimated</em>` : (ftIsManual ? `<em class="tp-ft-tag is-manual">manual</em>` : '')}</span>`
        + `<b>${ftDisplay}<span class="tp-ft-caret" aria-hidden="true">⌄</span></b>`
        + `</button>`
        + (o.ftPopOpen
            ? `<div class="tp-ft-popover" role="dialog" aria-label="Starting Free Transfers">`
              + `<div class="tp-ft-pop-head"><strong>Starting FT</strong>${ftIsManual ? `<button type="button" class="tp-btn-xs" onclick="tpOptClearFTOverride()">Use synced (${syncedFtVal})</button>` : ''}</div>`
              + `<div class="tp-ft-numgrid">${[0, 1, 2, 3, 4, 5].map(n => `<button type="button" class="tp-ft-num ${startFtVal === n ? 'active' : ''}" onclick="tp90SetFT(${n})">${n}</button>`).join('')}</div>`
              + `<p class="tp-ft-note">${ftIsEst ? 'Estimated from incomplete official history. Tap a number to override.' : (ftIsManual ? `Manual override active for GW${cascadedWeeks[0]?.gw || state.gw}.` : `Synced from official FPL history${pendingCnt > 0 ? ` (${pendingCnt} made this GW)` : ''}.`)}</p>`
              + `</div>`
            : '')
        + `</div>`
      : `<div class="tp-kpi"><span>FT</span><b>${ftDisplay}</b></div>`;

    // Left panel combined top control card (windowed 4-GW selector with arrows, zero horizontal scrollbar)
    const leftTopBox = `<div class="tp-left-topbox">`
      + `<div class="tp-gw-topbar${isBb ? ' is-bb-no-chips' : ''}">`
      + `<div class="tp-gw-navwrap">`
      + prevBtn
      + `<div class="tp-gw-strip" role="tablist" aria-label="10-GW Selector">`
      + visibleWeeks.map((ew, idx) => {
          const i = ws + idx;
          const chip = ew.active_chip || chipForGw(ew.gw);
          const moves = (ew.transfers || []).length;
          return `<button type="button" role="tab" aria-selected="${i === t.wi}" class="tp-gw-pill ${i === t.wi ? 'active' : ''}" onclick="tpGoWeek(${i})" title="GW ${ew.gw}: ${(+ew.score_net || 0).toFixed(1)} XPTS${moves ? ` · ${moves} TRANSFER${moves > 1 ? 'S' : ''}` : ''}">`
            + `<span class="tp-gw-lbl">GW ${ew.gw}</span>`
            + `<span class="tp-gw-xpts">${ew.score_net != null && Number.isFinite(+ew.score_net) ? (+ew.score_net).toFixed(1) : '—'}</span>`
            + `${chip ? `<span class="tp-gw-mini-badge">${chip}</span>` : (moves ? `<span class="tp-gw-mini-badge is-mv">${moves}T</span>` : '')}`
            + `</button>`;
        }).join('')
      + `</div>`
      + nextBtn
      + `</div>`
      + (isBb ? '' : `<div class="tp-gw-sep" aria-hidden="true"></div>` + renderChipsDropdown(cascadedWeeks))
      + `</div>`
      + (cascadedWeeks.length > 1 ? `<div class="tp-horizon-slider" style="display:flex;align-items:center;gap:8px;padding:8px 10px;margin:6px 0;border-radius:10px;background:rgba(124,58,237,.08);font-size:12px"><span style="font-weight:700;white-space:nowrap">GW ${cascadedWeeks[0].gw}</span><input type="range" min="0" max="${cascadedWeeks.length - 1}" step="1" value="${t.wi || 0}" aria-label="Select gameweek" aria-valuetext="Gameweek ${cascadedWeeks[t.wi]?.gw ?? ''}" onchange="tpGoWeek(this.value);document.querySelector('#planner .tp-horizon-slider input')?.focus({preventScroll:true})" style="flex:1;min-width:0;accent-color:#7c3aed"><span style="font-weight:700;white-space:nowrap">GW ${cascadedWeeks[cascadedWeeks.length - 1].gw}</span></div>` : '')
      + `<div class="tp-metrics-bar">`
      + `<div class="tp-kpis">`
      + `<div class="tp-kpi"><span>GW PTS</span><b>${(+v?.score_net || 0).toFixed(1)}</b></div>`
      + `<div class="tp-kpi-div" aria-hidden="true"></div>`
      + `<div class="tp-kpi"><span>TOTAL</span><b>${horizonNet.toFixed(1)}</b></div>`
      + `<div class="tp-kpi-div" aria-hidden="true"></div>`
      + `<div class="tp-kpi"><span>ITB</span><b>${money(v?.bank || 0)}</b></div>`
      + `<div class="tp-kpi-div" aria-hidden="true"></div>`
      + ftKpiHtml
      + `</div>`
      + `<div class="tp-left-tools">`
      + `<div class="tp-seg tp-view-seg"><button type="button" class="${o.pitchView === 'pitch' ? 'active' : ''}" onclick="state.tpOpt.pitchView='pitch';renderPlanner()">PITCH</button><button type="button" class="${o.pitchView === 'list' ? 'active' : ''}" onclick="state.tpOpt.pitchView='list';renderPlanner()">LIST</button></div>`
      + `<button type="button" class="tp-icon-btn" onclick="tpUndo()" ${!t.undo?.length || busy ? 'disabled' : ''} title="UNDO">↶</button>`
      + `<button type="button" class="tp-icon-btn" onclick="tpRedo()" ${!t.redo?.length || busy ? 'disabled' : ''} title="REDO">↷</button>`
      + `</div></div></div>`;

    const leftBody = o.pitchView === 'list' ? tpListView(v) : tpPitch(v);

    const rightTabsHtml = `<div class="tp-right-topbar">`
      + `<nav class="tp-main-tabs" role="tablist" aria-label="Optimize panels">`
      + [['planner', 'PLANNER'], ['projections', 'PROJECTIONS'], ['solver', 'SOLVER'], ['edit', 'EDIT']].map(([k, l]) =>
          `<button type="button" role="tab" aria-selected="${tab === k}" class="${tab === k ? 'active' : ''}" onclick="tpSetTab('${k}')">${l}</button>`
        ).join('')
      + `</nav>`
      + `<div class="tp-right-topicons">`
      + `<button type="button" class="tp-top-ic" data-vx-opt-refresh="1" onclick="tpOptRefresh(this)" title="REFRESH DATA" aria-label="Refresh optimize data">↻</button>`
      + `<button type="button" class="tp-top-ic" onclick="tpSetTab('edit');tpSetEditTab('sync')" title="SYNC / IMPORT FPL SQUAD" aria-label="Sync or import squad">⇄</button>`
      + `<button type="button" class="tp-top-ic" onclick="tpSetTab('solver')" title="SOLVER SETTINGS" aria-label="Solver settings">⚙</button>`
      + `</div></div>`;

    if (!window.tpOptRefresh) {
      window.tpOptRefresh = async function (btn) {
        if (btn) {
          btn.disabled = true;
          btn.textContent = '…';
        }
        try {
          if (typeof api === 'function') await api('/api/refresh').catch(() => null);
          state.teamMatrix = null;
          state.playerDb = null;
          window._vxCompactDb = null;
          const tasks = [];
          if (typeof ensureTeamMatrix === 'function') tasks.push(ensureTeamMatrix(true));
          if (typeof ensurePlayerDb === 'function') tasks.push(ensurePlayerDb(true));
          await Promise.allSettled(tasks);
          if (typeof optHomeManagerId === 'function' && optHomeManagerId() && typeof window.tpOptSyncManagerId === 'function') {
            await window.tpOptSyncManagerId(optHomeManagerId(), true).catch(() => null);
          }
          if (typeof renderPlanner === 'function') renderPlanner();
          if (typeof toast === 'function') toast('Optimize data refreshed');
        } catch (_e) {
          if (typeof toast === 'function') toast('Refresh failed — try again');
        } finally {
          if (btn && btn.isConnected) {
            btn.disabled = false;
            btn.textContent = '↻';
          }
        }
      };
    }

    const chipEntriesList = Object.entries(o.chipPlan || {}).filter(([, gwv]) => +gwv > 0);
    const activeChipSummary = v?.active_chip
      ? `${v.active_chip} GW${v.gw}`
      : (chipEntriesList.length
        ? chipEntriesList.map(([c, gwv]) => `${chipBaseCode(c)} GW${gwv}`).join(', ')
        : (o.autoChips ? 'Auto-chip' : 'No chip scheduled'));
    const provLabel = ftIsManual
      ? 'manual override'
      : (ftIsEst ? 'estimated FT' : (state.source === 'manager' && state.managerId ? `synced #${state.managerId}` : 'local draft'));
    const repoTs = window._vxBbIntel?.repo?.repo_updated_utc || t.data?.model?.source?.updated_utc || '';
    const decisionTopBarHtml = `<div class="tp-right-decision-bar">`
      + `<div class="tp-rdb-items">`
      + `<span class="tp-rdb-item"><span>GW</span><b>${optEsc(v?.gw || state.gw || '—')}</b></span>`
      + `<span class="tp-rdb-item"><span>FT</span><b>${ftStep.ftBefore} → ${ftStep.ftAfter}</b></span>`
      + `<span class="tp-rdb-item"><span>Bank</span><b>${money(v?.bank || 0)}</b></span>`
      + `<span class="tp-rdb-item"><span>Chips</span><b>${optEsc(activeChipSummary)}</b></span>`
      + (repoTs ? `<span class="tp-rdb-item"><span>Data</span><b>${optEsc(repoTs)}</b></span>` : '')
      + `</div>`
      + `<span class="tp-rdb-prov ${ftIsEst || state.teamStateStatus === 'stale' ? 'is-warn' : ''}">${optEsc(provLabel)}</span>`
      + `</div>`;

    const staleBannerHtml = state.teamStateStatus === 'stale'
      ? `<div class="tp-state-banner" role="status"><span>Squad state may be stale since last deadline. Re-sync or import JSON for exact FT and selling prices.</span><button type="button" class="tp-btn-xs" onclick="tpOptRefresh(this)">Re-sync</button></div>`
      : '';
    const errBannerHtml = state.tpError
      ? `<div class="tp-state-banner is-error" role="alert"><span>${optEsc(state.tpError)}</span><button type="button" class="tp-btn-xs" onclick="state.tpError='';tpRunCustomSolver()">Retry</button></div>`
      : '';

    host.innerHTML = `<div class="tpShell tp90 tp-pro-shell${tab === 'solver' ? ' tp-solver-focused' : ''}">`
      + errBannerHtml
      + staleBannerHtml
      + `<div class="tp-pro-grid">`
      + `<section class="tp-left-pane">${leftTopBox}<div class="tp-pitch-stage">${leftBody}</div></section>`
      + `<section class="tp-right-pane">${rightTabsHtml}${decisionTopBarHtml}<div class="tp-right-body">${rightBody}</div></section>`
      + `</div>`
      + renderPasteModal()
      + renderPendingSolveModal()
      + renderXminsModal()
      + `</div>`;

    if (busy) tpUpdateProgress(state.tpRun);
    if (focus === 'tpSearch' || focus === 'tpBanSearch' || focus === 'tpPriceQ' || focus === 'tpEditQ') {
      const el = document.getElementById(focus);
      if (el) {
        el.focus();
        try { el.setSelectionRange(selStart, selStart); } catch (_) {}
      }
    }
  };
})();
