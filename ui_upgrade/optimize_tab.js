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

  function optState() {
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
        projPos: 'ALL',           // 'ALL' | 'GK' | 'DEF' | 'MID' | 'FWD'
        projPriceMax: 200,        // tenths
        projMetric: 'xpts',       // 'xpts' | 'per90' | 'xmins'
        solverTab: 'exclusions',  // 'exclusions' | 'hold' | 'sell' | 'avoid_team' | 'more'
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
      };
      if (!state.tpSolverCfg) {
        state.tpSolverCfg = Object.assign({
          max_hits: 1,
          rank_mode: 'balanced',
          min_xmins: 55,
          horizon: 10,
          transfer_depth: 10,
          hit_value: 4,
          gamma: 0.90,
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
        max_hits: 1, rank_mode: 'balanced', min_xmins: 55, horizon: 10,
        transfer_depth: 10, hit_value: 4, gamma: 0.90,
        locks: [], bans: [], force_sells: [], avoid_teams: [], forced_moves: [], banQ: '',
      };
    }
    const cfg = state.tpSolverCfg;
    if (!Array.isArray(cfg.locks)) cfg.locks = [];
    if (!Array.isArray(cfg.bans)) cfg.bans = [];
    if (!Array.isArray(cfg.force_sells)) cfg.force_sells = [];
    if (!Array.isArray(cfg.avoid_teams)) cfg.avoid_teams = [];
    if (!Array.isArray(cfg.forced_moves)) cfg.forced_moves = [];
    if (cfg.transfer_depth == null) cfg.transfer_depth = cfg.horizon || 10;
    if (cfg.hit_value == null) cfg.hit_value = 4;
    if (cfg.gamma == null) cfg.gamma = 0.90;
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

  function chipForGw(gw, customPlan = null) {
    const plan = customPlan || optState().chipPlan || {};
    for (const code of ['WC', 'FH', 'BB', 'TC']) {
      if (+plan[code] === +gw) return code;
    }
    return '';
  }

  function activeChipCount() {
    const plan = optState().chipPlan || {};
    return ['WC', 'FH', 'BB', 'TC'].filter(c => +plan[c] > 0).length;
  }

  function effectiveWeekWithChip(w, wi, customPlan = null) {
    if (!w) return null;
    const chip = w.active_chip || chipForGw(w.gw, customPlan);
    if (!chip || chip === w.active_chip) return { ...w, active_chip: chip };
    let score = +w.score || 0;
    const hits = (chip === 'WC' || chip === 'FH') ? 0 : (+w.hits || 0);
    if (chip === 'BB') {
      const benchSum = (w.bench || []).reduce((acc, p) => acc + (+(p.weeks?.[wi]?.xpts) || 0), 0);
      score = (+w.base_xi || (w.starters || []).reduce((a, p) => a + (+(p.weeks?.[wi]?.xpts) || 0), 0))
        + (+(w.starters || []).find(p => +p.id === +w.captain_id)?.weeks?.[wi]?.xpts || 0)
        + benchSum;
    } else if (chip === 'TC') {
      const capXp = +(w.starters || []).find(p => +p.id === +w.captain_id)?.weeks?.[wi]?.xpts || 0;
      score += capXp;
    }
    return { ...w, active_chip: chip, hits, score: Number(score.toFixed(2)), score_net: Number((score - 4 * hits).toFixed(2)) };
  }

  function computeWeekFromManual(rawW, wi, manualMap, routeId, customPlan) {
    if (!rawW) return null;
    const key = `${routeId}:${wi}`;
    const m = manualMap && manualMap[key];
    let wk = rawW;
    if (m) {
      const x = tpClone(rawW);
      const all = m.players || x.all_players || [];
      const by = Object.fromEntries(all.map(p => [p.id, p]));
      x.all_players = all;
      x.starters = (m.starters || []).map(id => by[id]).filter(Boolean);
      x.bench = (m.bench || []).map(id => by[id]).filter(Boolean);
      x.captain_id = +m.captain_id || 0;
      x.vice_id = +m.vice_id || 0;
      x.bank = m.bank ?? x.bank;
      x.transfers = m.transfers ?? x.transfers;
      x.hits = m.hits ?? x.hits;
      const pts = p => +(p?.weeks?.[wi]?.xpts || 0);
      x.score = x.starters.reduce((a, p) => a + pts(p), 0) + pts(by[x.captain_id]);
      x.score_net = x.score - 4 * (+x.hits || 0);
      x.ft_after = Math.min(5, Math.max(0, (+x.ft_before || 0) - (x.transfers || []).length) + 1);
      wk = x;
    }
    return effectiveWeekWithChip(wk, wi, customPlan);
  }

  function ensureGwWindow(wi, total) {
    const o = optState();
    const win = Math.min(4, Math.max(1, total));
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

  async function optEnsureSquadAndStart() {
    if (state._optAutoBooting || state.tpRun) return;
    state._optAutoBooting = true;
    try {
      const mid = optHomeManagerId();
      if (mid) {
        state.managerId = mid;
        if (typeof vxStoreManager === 'function') vxStoreManager(mid);
        // Wait if Home just triggered syncManager(true, mid) before checking squad
        let waitLoops = 0;
        while (typeof managerSyncPending !== 'undefined' && managerSyncPending && waitLoops < 80) {
          await new Promise(r => setTimeout(r, 150));
          waitLoops++;
        }
        const needsManagerSync = (state.squad || []).length !== 15
          || String(state.managerId || '') !== mid
          || (state.entry?.id != null && String(state.entry.id) !== mid);
        if (needsManagerSync && typeof syncManager === 'function') {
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
          }
        }
        if ((state.draftIds?.length || state.draft?.length) && typeof loadDraft === 'function') {
          await loadDraft().catch(() => {});
        }
      }
      if ((state.squad || []).length === 15) {
        state.tpLandingManual = false;
        state.tp90Entered = true;
        state.tpError = '';
        await tpLoad(true);
      } else {
        state.tpError = 'UNABLE TO RESOLVE A 15-PLAYER SQUAD YET. TAP RETRY.';
        renderPlanner();
      }
    } catch (e) {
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
      let waitLoops = 0;
      while (typeof managerSyncPending !== 'undefined' && managerSyncPending && waitLoops < 80) {
        await new Promise(r => setTimeout(r, 150));
        waitLoops++;
      }
      if ((state.squad || []).length !== 15 || (state.entry?.id != null && String(state.entry.id) !== mid)) {
        if (typeof syncManager === 'function') await syncManager(true, mid);
      }
    }
    if ((state.squad || []).length !== 15) {
      await optEnsureSquadAndStart();
      return;
    }
    if (typeof origTpLoad === 'function') return await origTpLoad(baselineOnly);
  };

  window.tpOptimizationPanel = function () {
    const run = state.tpRun;
    const mid = optHomeManagerId();
    if (run) {
      return `<div class="card tpRun">`
        + `<div class="tpOrb" aria-hidden="true"><img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX"></div>`
        + `<h2>VORTEX IS ANALYZING</h2>`
        + `<p class="tiny">EVALUATING 10-GW TRANSFER PATHS${mid ? ` FOR MANAGER #${optEsc(mid)}` : ''}…</p>`
        + `<p id="tpStage" role="status"></p>`
        + `<progress id="tpProgress" class="tpRunProgress" max="100" value="0" aria-label="Analysis progress"></progress>`
        + `<b id="tpPercent">0%</b></div>`;
    }
    return `<div class="card tpRun">`
      + `<div class="tpOrb" aria-hidden="true"><img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX"></div>`
      + `<h2>LOADING OPTIMIZE WORKSPACE</h2>`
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
    return `<div class="tp-init-shell"><div class="card tpRun"><div class="tpOrb" aria-hidden="true"><img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX"></div><h2>LOADING OPTIMIZE WORKSPACE</h2><p class="tiny">${mid ? `USING HOME MANAGER ID #${optEsc(mid)} · ` : ''}LOADING SOCCER PITCH &amp; 10-GW DATA…</p></div></div>`;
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

  // Override tpCard for clean compact card inside 100vh left pane (real photo, club badge, C/VC, canonical VORTEX FDR fill on ALL-CAPS opp)
  window.tpCard = function (p, benchIndex = -1) {
    const t = state.teamPlanner;
    const eff = tpEffective();
    const wi = t?.wi || 0;
    const w = (p.weeks || [])[wi] || {};
    const arm = +p.id === +eff?.captain_id ? 'C' : (+p.id === +eff?.vice_id ? 'V' : '');
    if (t?.replaceOutId === p.id) {
      const inner = `<button type="button" class="mp-person mp-vacant" onclick="tpCancelReplace()"><small>${benchIndex >= 0 ? (benchIndex === 0 ? 'GKP' : 'B' + benchIndex) : optEsc(p.position)}</small><strong>+</strong><span>REPLACE ${optEsc(p.name || '')}</span><small>CANCEL</small></button>`;
      return benchIndex >= 0 ? `<div class="mp-pitchslot">${inner}</div>` : inner;
    }
    const xp = mpNum(w.xpts);
    const xpText = xp === null ? '0.0' : xp.toFixed(1);
    const risk = p.xmins != null && +p.xmins < 65 ? ' is-risk' : '';
    const outCls = (p.status && p.status !== 'a') ? ' is-out' : '';
    const fs = w.fixtures || [];
    const f = fs[0];
    const fv = f ? vortexMetricRound(f.fdr, 1) : null;
    const fdrCls = fv === null ? 'vfdrUnknown' : (typeof fdrClassVal === 'function' ? fdrClassVal(fv) : 'vfdrUnknown');
    const oppShort = f ? String(f.opp_short || '—').toUpperCase() : '';
    const oppText = fs.length
      ? `${oppShort}(${f.home ? 'H' : 'A'})${fs.length > 1 ? '+' : ''}`
      : 'BGW';
    const xmVal = p.xmins != null ? Math.round(+p.xmins) : 0;
    const nameHtml = `<span class="vxOneName">${optEsc((p.name || '').toUpperCase())}</span>`;
    const slotTag = benchIndex >= 0 ? (benchIndex === 0 ? 'GKP' : 'B' + benchIndex) : '';
    const card = `<button type="button" class="mp-person tp-opt-card${risk}${outCls}" data-tpid="${p.id}" onclick="mpProfile(${p.id},'optimization')" aria-label="Edit ${optEsc(p.name || 'player')}" title="GW${w.gw || ''} · ${oppText} · ${xpText} XPTS · ${xmVal}'">`
      + `<div class="mp-portrait">${badgeTag(p)}${imgTag(p, 'mp-photo')}`
      + `${slotTag ? `<span class="tp-bench-badge">${slotTag}</span>` : ''}`
      + `${arm ? `<span class="mp-arm ${arm === 'C' ? 'is-cap' : 'is-vice'}">${arm}</span>` : ''}`
      + `</div>`
      + `<div class="mp-name">${nameHtml}</div>`
      + `<div class="tp-card-strip">`
      + `<span class="tp-strip-xp">${xpText}</span>`
      + `<span class="tp-strip-opp vortex-fdr ${fdrCls}">${optEsc(oppText)}</span>`
      + `<span class="tp-strip-xm">${xmVal}'</span>`
      + `</div>`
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
      + `<div class="mp-bench"><div class="mp-benchrow">${(s?.bench || []).map((p, i) => tpCard(p, i)).join('')}</div></div>`
      + `</div></div>`;
  };

  function tpListView(s) {
    const wi = state.teamPlanner?.wi || 0;
    const renderRow = (p, isBench, idx) => {
      const w = (p.weeks || [])[wi] || {};
      const xp = mpNum(w.xpts);
      const fs = w.fixtures || [];
      const f = fs[0];
      const fv = f ? vortexMetricRound(f.fdr, 1) : null;
      const fx = fs.length ? `${f.opp_short} (${f.home ? 'H' : 'A'})` : 'BGW';
      const arm = +p.id === +s.captain_id ? 'C' : (+p.id === +s.vice_id ? 'V' : '');
      return `<tr class="${isBench ? 'is-bench' : ''}">`
        + `<td><span class="tp-pos-tag">${isBench ? (idx === 0 ? 'GKP' : 'B' + idx) : optEsc(p.position)}</span></td>`
        + `<td><button type="button" class="tp-proj-player" onclick="mpProfile(${p.id},'optimization')">${imgTag(p, 'tp-mini-pic')}<span class="tp-proj-meta"><b>${optEsc(p.name)}${arm ? ` <span class="tp-arm-inline">${arm}</span>` : ''}</b><small>${badgeTag(p)}${optEsc(p.team_short)} · ${money(p.price_tenths)}</small></span></button></td>`
        + `<td><span class="tp-fdrchip vortex-fdr ${fv === null ? 'vfdrUnknown' : fdrClassVal(fv)}">${optEsc(fx)}</span></td>`
        + `<td class="num">${p.xmins ?? '—'}'</td>`
        + `<td class="num"><b>${xp === null ? '—' : xp.toFixed(1)}</b></td>`
        + `<td class="num"><button type="button" class="tp-btn-xs" onclick="tpChooseOut(${p.id})">Swap</button></td>`
        + `</tr>`;
    };
    return `<div class="tp-list-view tpTableWrap"><table class="tpTable tp-squad-tbl"><thead><tr><th>Slot</th><th>Player</th><th>Fixture</th><th class="num">xM</th><th class="num">xPts</th><th class="num">Act</th></tr></thead><tbody>`
      + (s.starters || []).map(p => renderRow(p, false, -1)).join('')
      + `<tr class="tp-bench-divider"><td colspan="6">SUBSTITUTES</td></tr>`
      + (s.bench || []).map((p, i) => renderRow(p, true, i)).join('')
      + `</tbody></table></div>`;
  }

  // Interactive actions exposed to window
  window.tpOptSetChip = function (code, gwVal) {
    const o = optState();
    const gw = Number(gwVal) || 0;
    if (gw <= 0) {
      delete o.chipPlan[code];
    } else {
      for (const k of Object.keys(o.chipPlan)) {
        if (+o.chipPlan[k] === gw) delete o.chipPlan[k];
      }
      o.chipPlan[code] = gw;
    }
    saveChipPlan();
    renderPlanner();
  };

  window.tpOptClearChips = function () {
    optState().chipPlan = {};
    saveChipPlan();
    renderPlanner();
  };

  window.tpOptToggleChipsPopover = function () {
    optState().chipsOpen = !optState().chipsOpen;
    renderPlanner();
  };

  window.tpOptAddDraft = function () {
    const t = state.teamPlanner;
    if (!t) return;
    const o = optState();
    const drafts = getSavedDrafts();
    const idx = drafts.length + 1;
    const p = tpPath();
    const item = {
      id: 'draft-' + Date.now(),
      name: `DRAFT ${idx}`,
      savedAt: Date.now(),
      selected: p?.id === 'baseline' ? 'baseline' : (t.selected || 'baseline'),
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
    if (!existing) {
      const p = tpPath();
      const baseName = p?.id === 'baseline' ? `DRAFT ${drafts.length + 1}` : String(p?.label || `DRAFT ${drafts.length + 1}`).toUpperCase();
      existing = {
        id: 'draft-' + Date.now(),
        name: baseName,
      };
      drafts.push(existing);
      o.activeDraftId = existing.id;
    }
    existing.savedAt = Date.now();
    existing.selected = t.selected;
    existing.manual = tpClone(t.manual || {});
    existing.chipPlan = tpClone(o.chipPlan || {});
    putSavedDrafts(drafts.slice(0, 12));
    tpSave();
    toast(`SAVED "${existing.name}"`);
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

  window.tpOptSelectMatrixCell = function (kind, id, gwIdx) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const o = optState();
    if (kind === 'draft') {
      const found = getSavedDrafts().find(d => d.id === id);
      if (found) {
        o.activeDraftId = found.id;
        t.selected = (t.data?.paths || []).some(p => p.id === found.selected) ? found.selected : 'baseline';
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
    putSavedDrafts([]);
    try { localStorage.setItem(OPT_CHIPS_KEY, '{}'); } catch (_) {}
    tpSave();
    renderPlanner();
    toast('RESET TO CURRENT TEAM');
  };

  window.tpOptToggleForceSell = function (id) {
    const cfg = optSolverCfg();
    const pid = +id;
    const idx = cfg.force_sells.indexOf(pid);
    if (idx >= 0) cfg.force_sells.splice(idx, 1);
    else cfg.force_sells.push(pid);
    if (idx < 0) cfg.locks = cfg.locks.filter(x => +x !== pid);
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
    else cfg.bans.push(pid);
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
    const outP = (eff?.all_players || []).find(p => +p.id === outId);
    const inP = (state.teamPlanner?.data?.candidates || []).find(p => +p.id === inId);
    if (!outP || !inP || +outP.element_type !== +inP.element_type) {
      return toast('Forced move requires matching positions');
    }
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

  window.tpRunCustomSolver = async function () {
    if ((state.squad || []).length !== 15) return toast('LOAD A 15-PLAYER SQUAD FIRST');
    const cfg = optSolverCfg();
    const o = optState();
    saveSolverCfg();
    const prevDraftId = o.activeDraftId || '';
    const sales = {};
    state.squad.forEach(p => {
      sales[p.id] = Math.max(1, Math.round(Number(p.selling_price_tenths ?? p.price_tenths) || 0));
    });
    const wallet = plannerWallet();
    const depth = Math.max(1, Math.min(10, Number(cfg.transfer_depth || cfg.horizon) || 10));
    const horizon = Math.max(depth, Math.min(10, Number(cfg.horizon) || 10));
    const chipPlanClean = {};
    for (const c of ['WC', 'FH', 'BB', 'TC']) {
      if (+o.chipPlan?.[c] > 0) chipPlanClean[c] = +o.chipPlan[c];
    }
    await tpFetch({
      ids: state.squad.map(p => Math.round(Number(p.id))).filter(n => Number.isInteger(n) && n > 0),
      bank: Math.max(0, Math.min(2000, Math.round(Number(state.bank) || 0))),
      free_transfers: Math.max(0, Math.min(5, Math.round(Number(wallet.ft) ?? 1))),
      horizon,
      baseline_only: false,
      sale_prices: sales,
      xmins_overrides: state.overrides,
      locked_ids: (cfg.locks || []).map(Number).filter(n => n > 0),
      banned_ids: (cfg.bans || []).map(Number).filter(n => n > 0),
      custom_solver: {
        max_hits: Math.max(0, Math.min(3, +cfg.max_hits || 0)),
        rank_mode: cfg.rank_mode || 'balanced',
        min_xmins: Math.max(0, Math.min(90, +cfg.min_xmins || 55)),
        search_horizon: depth,
        gamma: Math.max(0.7, Math.min(1.0, +cfg.gamma || 0.90)),
        hit_value: Math.max(2, Math.min(10, +cfg.hit_value || 4)),
        avoid_team_ids: (cfg.avoid_teams || []).map(Number).filter(n => n > 0),
        force_sell_ids: (cfg.force_sells || []).map(Number).filter(n => n > 0),
        forced_moves: (cfg.forced_moves || []).map(m => ({ gw: +m.gw, out_id: +m.out_id, in_id: +m.in_id })),
        chip_plan: chipPlanClean,
      },
    }, '10-GW SOLVE COMPLETE');
    const t = state.teamPlanner;
    if (t && (t.data?.paths || []).some(x => x.id === 'custom-solver')) {
      state.tpTab = 'planner';
      state.tpSubTab = 'solve_output';
      if (prevDraftId) {
        const drafts = getSavedDrafts();
        const found = drafts.find(d => d.id === prevDraftId);
        if (found) {
          found.selected = 'custom-solver';
          found.manual = {};
          putSavedDrafts(drafts);
          o.activeDraftId = prevDraftId;
        }
      } else {
        o.showSolvedRow = true;
        o.activeDraftId = '';
        t.selected = 'custom-solver';
      }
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
      let ft = plannerWallet().ft || 1;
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
          ft = Math.max(0, Math.min(5, Number(parsed.transfers.limit) - Number(parsed.transfers.made) + 1));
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

  function renderPricesSubtab() {
    const o = optState();
    const t = state.teamPlanner;
    const s = tpEffective();
    const q = (o.pricesQ || '').toLowerCase().trim();
    const ownedIds = new Set((s?.all_players || []).map(p => +p.id));
    const sortKey = o.pricesSortKey || 'pressure';
    const sortDir = o.pricesSortDir || -1;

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

    const renderRow = (p, showOwnedTag) => {
      const m = priceMetrics(p);
      const dirCls = m.score > 12 ? 'is-pos' : (m.score < -12 ? 'is-neg' : 'is-flat');
      const own = ownedIds.has(+p.id);
      const outlookCls = m.label.includes('RISE') ? 'is-rise' : (m.label.includes('FALL') ? 'is-fall' : 'is-flat');
      return `<tr class="${own && showOwnedTag ? 'is-owned' : ''}" onclick="mpProfile(${p.id},'optimization')">`
        + `<td><div class="tp-pr-player">${imgTag(p, 'tp-mini-pic')}<div class="tp-pr-meta"><b>${optEsc(p.name)}</b><small>${optEsc(p.team_short)} · ${optEsc(p.position)} · ${money(p.price_tenths)}${own && showOwnedTag ? ' · XI' : ''}</small></div></div></td>`
        + `<td class="num tp-pr-flow"><div class="tp-pr-flowbox">${renderPriceSparkline(p)}<small class="${dirCls}">${optEsc(m.netTxt)}</small></div></td>`
        + `<td class="num"><span class="tp-pr-pct ${dirCls}">${m.score >= 0 ? '+' : ''}${m.score.toFixed(1)}%</span></td>`
        + `<td class="num"><span class="tp-pr-outlook ${outlookCls}">${optEsc(m.label)}</span></td>`
        + `</tr>`;
    };

    const squadList = (s?.all_players || []).slice().sort(sorter);
    const posFilter = o.pricesPos || 'ALL';
    const dirFilter = o.pricesDir || 'all';
    const marketList = (t?.data?.candidates || [])
      .filter(p => {
        if (q && ![p.name, p.first_name, p.second_name, p.team_short, p.position].join(' ').toLowerCase().includes(q)) return false;
        if (posFilter !== 'ALL' && p.position !== posFilter) return false;
        const m = priceMetrics(p);
        if (dirFilter === 'rise' && m.score <= 0) return false;
        if (dirFilter === 'fall' && m.score >= 0) return false;
        return true;
      })
      .slice()
      .sort(sorter)
      .slice(0, 45);

    const thSort = (key, label) => `<button type="button" class="tp-thbtn ${sortKey === key ? 'is-sorted' : ''}" onclick="tpOptSortPrices('${key}')">${label}${sortKey === key ? (sortDir > 0 ? ' ↑' : ' ↓') : ' ⌄'}</button>`;

    const squadBody = squadList.map(p => renderRow(p, false)).join('') || `<tr><td colspan="4" class="tp-empty-cell">NO SQUAD PRICE RECORDS.</td></tr>`;
    const marketBody = marketList.map(p => renderRow(p, true)).join('') || `<tr><td colspan="4" class="tp-empty-cell">NO MATCHING MARKET MOVERS.</td></tr>`;

    return `<div class="tp-prices-split">`
      + `<div class="tp-pr-pane">`
      + `<div class="tp-pr-head"><h4>MY SQUAD</h4><span class="tp-pr-sub">${squadList.length} PLAYERS</span></div>`
      + `<div class="tpTableWrap tp-pr-wrap"><table class="tpTable tp-pr-table"><thead><tr><th>PLAYER</th><th class="num">${thSort('24h', 'FLOW')}</th><th class="num">${thSort('pressure', 'PRESSURE')}</th><th class="num">${thSort('outlook', 'OUTLOOK')}</th></tr></thead><tbody>${squadBody}</tbody></table></div>`
      + `</div>`
      + `<div class="tp-pr-pane">`
      + `<div class="tp-pr-head"><h4>MARKET RADAR</h4><div class="tp-pr-tools"><input id="tpPriceQ" class="input tp-pr-search" placeholder="SEARCH PLAYER…" value="${optEsc(o.pricesQ)}" oninput="state.tpOpt.pricesQ=this.value;renderPlanner()"><button type="button" class="tp-pr-filtbtn ${o.pricesFilterOpen || posFilter !== 'ALL' || dirFilter !== 'all' ? 'active' : ''}" onclick="state.tpOpt.pricesFilterOpen=!state.tpOpt.pricesFilterOpen;renderPlanner()" title="Filter market" aria-label="Filter market"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 5h14M6 10h8M8 15h4"/></svg></button></div></div>`
      + (o.pricesFilterOpen ? `<div class="tp-pr-filterbar"><div class="tp-seg">${['ALL', 'GK', 'DEF', 'MID', 'FWD'].map(pos => `<button type="button" class="${posFilter === pos ? 'active' : ''}" onclick="state.tpOpt.pricesPos='${pos}';renderPlanner()">${pos}</button>`).join('')}</div><div class="tp-seg">${[['all', 'ALL'], ['rise', 'RISERS'], ['fall', 'FALLERS']].map(([k, l]) => `<button type="button" class="${dirFilter === k ? 'active' : ''}" onclick="state.tpOpt.pricesDir='${k}';renderPlanner()">${l}</button>`).join('')}</div></div>` : '')
      + `<div class="tpTableWrap tp-pr-wrap"><table class="tpTable tp-pr-table"><thead><tr><th>PLAYER</th><th class="num">${thSort('24h', 'FLOW')}</th><th class="num">${thSort('pressure', 'PRESSURE')}</th><th class="num">${thSort('outlook', 'OUTLOOK')}</th></tr></thead><tbody>${marketBody}</tbody></table></div>`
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

    const diffItems = allSq.map(x => {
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
        + `<div class="tp-rk-p">${imgTag(x, 'tp-mini-pic')}<div class="tp-rk-meta"><b>${optEsc(x.name)}${tag}</b><small>${optEsc(x.team_short)} · ${optEsc(x.position)} · EO ${Math.round(it.eo)}%</small></div></div>`
        + `<div class="tp-rk-net"><div class="tp-rk-track"><div class="tp-rk-bar is-pos" style="width:${barPct}%"></div></div><span class="${it.netEo >= 0 ? 'is-pos' : 'is-neg'}">${netSign}${Math.round(it.netEo)}%</span></div>`
        + `<div class="tp-rk-swing">±${it.swing.toFixed(1)}</div>`
        + `</button>`;
    }).join('') || `<p class="tp-empty-cell">NO DIFFERENTIAL DATA AVAILABLE.</p>`;

    const threatItems = (t?.data?.candidates || [])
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
      .slice(0, 18);

    const maxThreatNet = Math.max(25, ...threatItems.map(x => Math.abs(x.netEo)));
    const threatRows = threatItems.map(it => {
      const fp = it.p;
      const barPct = Math.min(100, Math.round((Math.abs(it.netEo) / maxThreatNet) * 100));
      return `<button type="button" class="tp-rk-row" onclick="mpProfile(${fp.id},'optimization')">`
        + `<div class="tp-rk-p">${imgTag(fp, 'tp-mini-pic')}<div class="tp-rk-meta"><b>${optEsc(fp.name)}</b><small>${optEsc(fp.team_short)} · ${optEsc(fp.position)} · EO ${Math.round(it.eo)}%</small></div></div>`
        + `<div class="tp-rk-net"><div class="tp-rk-track"><div class="tp-rk-bar is-neg" style="width:${barPct}%"></div></div><span class="is-neg">${Math.round(it.netEo)}%</span></div>`
        + `<div class="tp-rk-swing">±${it.swing.toFixed(1)}</div>`
        + `</button>`;
    }).join('') || `<p class="tp-empty-cell">NO HIGH-EO FIELD THREATS DETECTED.</p>`;

    const mc = p?.mc_gw1;
    const gwEv = Number(curW.score_net ?? curW.score ?? 0);
    const gwSd = mc && mc.std != null ? Number(mc.std) : Math.sqrt(Math.max(4, gwEv * 1.15));
    const horEv = Number(activeEntry?.evalScore ?? p?.horizon_score ?? 0);
    const horSd = p?.horizon_std != null ? Number(p.horizon_std) : Number(activeEntry?.relRisk ?? Math.max(gwSd, gwSd * Math.sqrt(Math.max(1, weeks.length) * 0.45)));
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
      + `<div class="tp-rk-bench-left">`
      + `<select class="input tp-rk-sel" aria-label="Risk comparison baseline" onchange="state.tpOpt.riskBaseline=this.value;renderPlanner()">`
      + `<option value="field" ${baselineMode === 'field' ? 'selected' : ''}>VS FIELD EO</option>`
      + `<option value="current" ${baselineMode === 'current' ? 'selected' : ''}>VS CURRENT XI</option>`
      + `</select>`
      + `<div class="tp-rk-kpis">`
      + `<div class="tp-rk-krow"><span>GW${gwNum}</span><b>${gwEv.toFixed(1)}</b><small>EV</small><span class="tp-rk-dot">·</span><b>±${gwSd.toFixed(1)}</b><small>SD</small></div>`
      + `<div class="tp-rk-krow"><span>HORIZON</span><b>${horEv.toFixed(1)}</b><small>VORTEX</small><span class="tp-rk-dot">·</span><b>±${horSd.toFixed(1)}</b><small>SD</small></div>`
      + `</div>`
      + `</div>`
      + `<div class="tp-rk-bench-right">`
      + `<div class="tp-seg tp-rk-scope"><button type="button" class="${!isHorizon ? 'active' : ''}" onclick="state.tpOpt.riskScope='gw';renderPlanner()">GW${gwNum}</button><button type="button" class="${isHorizon ? 'active' : ''}" onclick="state.tpOpt.riskScope='horizon';renderPlanner()">HORIZON</button></div>`
      + `<div class="tp-rk-stance"><div class="tp-rk-stance-txt"><b>${stanceLabel}</b><small>${optEsc(stanceNote)}</small></div><div class="tp-rk-spectrum" aria-label="Risk stance">${spectrumHtml}</div></div>`
      + `</div>`
      + `</div>`
      + `<div class="tp-risk-split tp-rk-split2">`
      + `<div class="tp-risk-section tp-rk-col">`
      + `<div class="tp-rk-colhead"><h4>SQUAD DIFFERENTIALS <span>(${diffItems.length})</span></h4></div>`
      + `<div class="tp-rk-tblhead"><span>PLAYER</span><span>${eoLabel}</span><button type="button" class="tp-thbtn is-sorted" onclick="state.tpOpt.riskDiffSortDir=-(state.tpOpt.riskDiffSortDir||-1);renderPlanner()">SWING ${(o.riskDiffSortDir || -1) > 0 ? '↑' : '↓'}</button></div>`
      + `<div class="tp-rk-list">${diffRows}</div>`
      + `</div>`
      + `<div class="tp-risk-section tp-rk-col">`
      + `<div class="tp-rk-colhead"><h4>FIELD THREATS <span>(${threatItems.length})</span></h4></div>`
      + `<div class="tp-rk-tblhead"><span>PLAYER</span><span>${eoLabel}</span><button type="button" class="tp-thbtn is-sorted" onclick="state.tpOpt.riskThreatSortDir=-(state.tpOpt.riskThreatSortDir||-1);renderPlanner()">SWING ${(o.riskThreatSortDir || -1) > 0 ? '↑' : '↓'}</button></div>`
      + `<div class="tp-rk-list">${threatRows}</div>`
      + `</div>`
      + `</div></div>`;
  }

  window.tpOptApplyRouteToDraft = function (pathId, explicitTarget = null) {
    const t = state.teamPlanner;
    if (!t || state.tpRun) return;
    const o = optState();
    const paths = t.data?.paths || [];
    const chosen = paths.find(x => x.id === pathId);
    if (!chosen) return;
    let drafts = getSavedDrafts();
    let target = explicitTarget || o.solveTargetDraft || 'auto';
    if (target === 'auto') {
      target = o.activeDraftId || (drafts[0]?.id || 'new');
    }
    if (target === 'new' || !drafts.some(d => d.id === target)) {
      const idx = drafts.length + 1;
      const item = {
        id: 'draft-' + Date.now(),
        name: `DRAFT ${idx}`,
        savedAt: Date.now(),
        selected: chosen.id,
        manual: {},
        chipPlan: tpClone(o.chipPlan || {}),
      };
      drafts.push(item);
      putSavedDrafts(drafts.slice(0, 12));
      o.activeDraftId = item.id;
      o.solveTargetDraft = item.id;
      t.selected = chosen.id;
      t.manual = {};
      tpSave();
      toast(`APPLIED TO ${item.name}`);
      renderPlanner();
      return;
    }
    const found = drafts.find(d => d.id === target);
    found.selected = chosen.id;
    found.manual = {};
    found.savedAt = Date.now();
    found.chipPlan = tpClone(o.chipPlan || {});
    putSavedDrafts(drafts);
    o.activeDraftId = found.id;
    t.selected = chosen.id;
    t.manual = {};
    tpSave();
    toast(`APPLIED TO ${String(found.name || 'DRAFT').toUpperCase()}`);
    renderPlanner();
  };

  function renderSolveOutputSubtab() {
    const t = state.teamPlanner;
    const o = optState();
    const cfg = optSolverCfg();
    const paths = t?.data?.paths || [];
    const basePath = paths.find(x => x.id === 'baseline') || paths[0];
    const drafts = getSavedDrafts();
    const activeDraft = drafts.find(d => d.id === o.activeDraftId);
    const baseLabel = activeDraft ? String(activeDraft.name || 'DRAFT').toUpperCase() : 'CURRENT TEAM';
    const gw0 = basePath?.weeks?.[0]?.gw || state.gw || '';
    const depth = cfg.transfer_depth || cfg.horizon || 10;
    const stanceTxt = cfg.rank_mode === 'protect' ? 'SHIELD' : (cfg.rank_mode === 'chase' ? 'AGGRESSIVE' : 'BALANCED');
    const gamma = Math.max(0.75, Math.min(0.98, +cfg.gamma || 0.90));

    const solvedCandidates = paths.filter(x => x.id !== 'baseline');
    const baseEval = (basePath?.weeks || []).reduce((a, w, wi) => a + (+w.score_net || 0) * Math.pow(gamma, wi), 0);

    // Resolve default apply target draft label matching buildDraftMatrixEntries()
    const hasSolvedRow = !!(o.showSolvedRow && paths.some(x => x.id === 'custom-solver'));
    const solvedOffset = hasSolvedRow ? 1 : 0;
    let targetDraftId = o.solveTargetDraft || 'auto';
    if (targetDraftId === 'auto') targetDraftId = activeDraft?.id || drafts[0]?.id || 'new';
    const targetDraftIdx = drafts.findIndex(d => d.id === targetDraftId);
    const targetLetter = targetDraftIdx >= 0
      ? String.fromCharCode(66 + solvedOffset + targetDraftIdx)
      : String.fromCharCode(66 + solvedOffset + drafts.length);

    const routeRowsHtml = solvedCandidates.map((path, idx) => {
      const weeks = path.weeks || [];
      const evalScore = weeks.reduce((a, w, wi) => a + (+w.score_net || 0) * Math.pow(gamma, wi), 0);
      const delta = evalScore - baseEval;
      const mc = path.mc_gw1;
      const relRisk = path.horizon_std != null
        ? Number(path.horizon_std)
        : (mc && mc.p90 != null && mc.p10 != null ? Math.max(4.0, (Number(mc.p90) - Number(mc.p10)) / 2) : 15.6);

      const firstWk = weeks[0] || {};
      const firstMoves = firstWk.transfers || [];
      const firstHtml = firstMoves.length
        ? firstMoves.map(m => `<span class="tp-so-pair"><b class="tp-out">${optEsc(m.out)}</b><span class="tp-arrow">→</span><b class="tp-in">${optEsc(m.in)}</b></span>`).join(', ')
        : `<b class="tp-so-roll">${firstWk.active_chip ? `${firstWk.active_chip} ACTIVE` : 'ROLL TRANSFER'}</b>`;

      const laterSteps = weeks.slice(1).filter(w => (w.transfers || []).length > 0 || w.active_chip);
      const laterLine = laterSteps.slice(0, 3).map(w => {
        const mTxt = (w.transfers || []).length
          ? w.transfers.map(m => `${m.out} → ${m.in}`).join(', ')
          : `${w.active_chip} CHIP`;
        return `<span class="tp-so-later-step"><b>GW${w.gw}</b> ${optEsc(mTxt)}</span>`;
      }).join(' · ');

      const isExp = !!o.solveExpanded?.[path.id];
      const timelineHtml = isExp
        ? `<tr class="tp-so-detail-row"><td colspan="5"><div class="tp-so-timeline">${weeks.map(w => {
            const ms = w.transfers || [];
            const act = ms.length
              ? ms.map(m => `<span class="tp-out">${optEsc(m.out)}</span> → <span class="tp-in">${optEsc(m.in)}</span>`).join(', ')
              : (w.active_chip ? `${w.active_chip} ACTIVE` : 'ROLL TRANSFER');
            return `<div class="tp-so-tl-item"><b>GW${w.gw}</b><span>${act}</span><small>${(+w.score_net || 0).toFixed(1)} XP · FT ${w.ft_before}→${w.ft_after} · ${money(w.bank)}</small></div>`;
          }).join('')}</div></td></tr>`
        : '';

      return `<tr class="tp-so-row">`
        + `<td class="tp-so-rank"><button type="button" class="tp-so-exp" onclick="state.tpOpt.solveExpanded['${optEsc(path.id)}']=!state.tpOpt.solveExpanded['${optEsc(path.id)}'];renderPlanner()" aria-expanded="${isExp}" title="Toggle route timeline"><span>${isExp ? '⌄' : '›'}</span><b>${idx + 1}</b></button></td>`
        + `<td class="tp-so-path">`
        + `<div class="tp-so-mainline"><span class="tp-so-gw">GW${firstWk.gw || gw0}</span><span class="tp-so-sep">|</span><div class="tp-so-moves">${firstHtml}</div><span class="tp-so-tag">${optEsc(path.label)}</span></div>`
        + (laterLine ? `<div class="tp-so-subline">${laterLine}</div>` : `<div class="tp-so-subline">NO FOLLOW-UP MOVES SCHEDULED</div>`)
        + `</td>`
        + `<td class="num tp-so-eval"><b>${evalScore.toFixed(1)}</b><small class="${delta >= 0 ? 'is-pos' : 'is-neg'}">${delta >= 0 ? '+' : ''}${delta.toFixed(1)}</small></td>`
        + `<td class="num tp-so-risk">±${relRisk.toFixed(1)}</td>`
        + `<td class="num tp-so-save"><div class="tp-so-applygrp"><button type="button" class="tp-so-applybtn" onclick="tpOptApplyRouteToDraft('${optEsc(path.id)}')">APPLY TO ${targetLetter}</button><select class="tp-so-applysel" aria-label="Choose target draft" onchange="state.tpOpt.solveTargetDraft=this.value;if(this.value!=='__pick')tpOptApplyRouteToDraft('${optEsc(path.id)}',this.value)"><option value="__pick" selected>▾</option>${drafts.map((d, di) => `<option value="${optEsc(d.id)}">DRAFT ${String.fromCharCode(66 + solvedOffset + di)} (${optEsc(d.name)})</option>`).join('')}<option value="new">+ NEW DRAFT</option></select></div></td>`
        + `</tr>`
        + timelineHtml;
    }).join('');

    const emptyNotice = !solvedCandidates.length
      ? `<div class="tp-so-empty"><p>RUN THE VORTEX SOLVER TO GENERATE RANKED MULTI-GW TRANSFER ROUTES.</p><button type="button" class="tp-act-solve" onclick="tpRunCustomSolver()"><span>&gt;_</span> RUN SOLVE NOW</button></div>`
      : `<div class="tpTableWrap tp-so-wrap"><table class="tpTable tp-so-table"><thead><tr><th>#</th><th>SUGGESTED ROUTE</th><th class="num">VORTEX</th><th class="num">RISK</th><th class="num">SAVE TO DRAFT</th></tr></thead><tbody>${routeRowsHtml}</tbody></table></div>`;

    return `<div class="tp-solve-pane">`
      + `<div class="tp-so-head">`
      + `<div class="tp-so-meta"><span>FROM <b>GW${gw0}</b></span><span>·</span><span>BASE: <b>${optEsc(baseLabel)}</b></span><span>·</span><span>STANCE: <b>${stanceTxt}</b></span><span>·</span><span>${depth}-GW DEPTH</span><span>·</span><button type="button" class="tp-so-settings-link" onclick="tpSetTab('solver')">SOLVER SETTINGS →</button></div>`
      + `<div class="tp-so-note"><span class="tp-so-dot" aria-hidden="true"></span><span>PREVIEW ROUTES · APPLY TO SAVE INTO A DRAFT</span></div>`
      + `</div>`
      + emptyNotice
      + `</div>`;
  }

  function renderTransfersSubtab(activeEntry) {
    const t = state.teamPlanner;
    const byId = id => tpPlayerById(id);
    const weeks = activeEntry?.weeks || [];
    if (!weeks.length) {
      return `<div class="tp-empty-transfers"><p>NO GAMEWEEK SCHEDULE AVAILABLE.</p></div>`;
    }

    const baseWeeks = t.data?.paths?.[0]?.weeks || [];
    const rows = weeks.map((w, i) => {
      const ms = w.transfers || [];
      const chip = w.active_chip;
      const baseNet = +(baseWeeks[i]?.score_net ?? w.score_net);
      const cum = w.cum_vs_hold ?? (w.score_net - baseNet);
      const movesHtml = ms.length
        ? ms.map(m => {
            const po = byId(m.out_id) || { id: m.out_id, name: m.out };
            const pi = byId(m.in_id) || { id: m.in_id, name: m.in };
            return `<span class="tp-move-chip">${imgTag(po, 'tp-micro-pic')}<span class="tp-out">${optEsc(m.out)}</span><span class="tp-arrow">→</span>${imgTag(pi, 'tp-micro-pic')}<span class="tp-in">${optEsc(m.in)}</span></span>`;
          }).join('')
        : `<span class="tp-roll-pill">${chip === 'WC' ? 'WILDCARD ACTIVE' : (chip === 'FH' ? 'FREE HIT ACTIVE' : (chip ? `${CHIP_LABELS[chip] || chip} ACTIVE` : 'ROLL TRANSFER'))}</span>`;
      const metaHtml = `FT ${w.ft_before}→${w.ft_after} · ${money(w.bank)} ITB${w.hits ? ` · <b class="tp-hit-txt">-${w.hits * 4} HIT</b>` : ''}`;
      return `<button type="button" class="tpRec tpRec-1line ${i === t.wi ? 'active' : ''}" onclick="tpGoWeek(${i})">`
        + `<span class="tp-rec-gw-1"><b>GW ${w.gw}</b>${chip ? `<em class="tp-chip-tag">${chip}</em>` : ''}<small>${(+w.score_net || 0).toFixed(1)} XP</small></span>`
        + `<span class="tp-rec-act-1">${movesHtml}</span>`
        + `<span class="tp-rec-meta-1">${metaHtml}</span>`
        + `<span class="tp-rec-cum-1 ${cum >= 0 ? 'is-pos' : 'is-neg'}"><b>${cum >= 0 ? '+' : ''}${cum.toFixed(1)}</b><small>HOLD</small></span>`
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
      const weeks = rawWeeks.map((rw, wi) => computeWeekFromManual(rw, wi, manualMap, basePath.id, chipPlan));
      const grossTotal = weeks.reduce((acc, w) => acc + (+w?.score_net || 0), 0);
      const evalScore = weeks.reduce((acc, w, wi) => acc + (+w?.score_net || 0) * Math.pow(gamma, wi), 0);
      const mc = basePath?.mc_gw1;
      let relRisk = 15.6;
      if (mc && mc.p90 != null && mc.p10 != null) {
        relRisk = Math.max(4.0, (Number(mc.p90) - Number(mc.p10)) / 2);
      } else {
        const w0 = weeks[0];
        const riskyCount = (w0?.starters || []).filter(p => +p.xmins < 70 || (p.status && p.status !== 'a')).length;
        relRisk = 13.8 + riskyCount * 1.4 + ((basePath?.total_transfers || 0) * 0.45);
      }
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
        manualMap: baseSel ? (t.manual || {}) : {},
        chipPlan: baseSel ? (o.chipPlan || {}) : {},
        isSelected: baseSel,
      }));
    }

    // Do NOT auto-populate B/C/D/E/F routes. Show solved route ONLY if RUN SOLVE was executed from Row A.
    const solvedCustom = paths.find(p => p.id === 'custom-solver');
    if (solvedCustom && o.showSolvedRow) {
      const solSel = !o.activeDraftId && t.selected === solvedCustom.id;
      entries.push(mkEntry({
        kind: 'route',
        id: solvedCustom.id,
        label: 'VORTEX SOLVE',
        accentIdx: entries.length,
        basePath: solvedCustom,
        manualMap: solSel ? (t.manual || {}) : {},
        chipPlan: solSel ? (o.chipPlan || {}) : {},
        isSelected: solSel,
      }));
    }

    // Additional user drafts added one-by-one via "+ ADD DRAFT" (B, C, D...)
    saved.forEach((d) => {
      const bp = paths.find(p => p.id === d.selected) || baselinePath || paths[0];
      if (!bp) return;
      const isSel = o.activeDraftId === d.id;
      entries.push(mkEntry({
        kind: 'draft',
        id: d.id,
        label: String(d.name || `DRAFT ${entries.length}`).toUpperCase(),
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
    const sub = state.tpSubTab || 'transfers';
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

      return `<tr class="${rowCls}" style="--tp-draft-accent:${entry.accent}">`
        + `<td class="tp-mx-draftcol" onclick="tpOptSelectMatrixCell('${entry.kind}','${optEsc(entry.id)}',${t.wi})">`
        + `<div class="tp-mx-draftcell"><span class="tp-mx-bar" aria-hidden="true"></span><span class="tp-mx-letter">${entry.letter}</span><span class="tp-mx-name">${optEsc(entry.label)}</span></div>`
        + `</td>`
        + gwCellsHtml
        + `<td class="tp-mx-eval" onclick="tpOptSelectMatrixCell('${entry.kind}','${optEsc(entry.id)}',${t.wi})"><b>${entry.evalScore.toFixed(1)}</b><small>${entry.grossTotal.toFixed(1)} TOT</small></td>`
        + `<td class="tp-mx-risk" onclick="tpOptSelectMatrixCell('${entry.kind}','${optEsc(entry.id)}',${t.wi})"><span>±${entry.relRisk.toFixed(1)}</span></td>`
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
      + `</div>`
      + `<div class="tp-mx-foot-right">`
      + `<button type="button" class="tp-act-muted" onclick="tpOptSaveDraft()">SAVE</button>`
      + `<button type="button" class="tp-act-muted" onclick="tpOptPruneDrafts()">PRUNE ▾</button>`
      + `<button type="button" class="tp-act-danger" onclick="tpOptResetAll()">RESET ALL</button>`
      + `</div>`
      + `</div>`
      + (busy ? `<div class="tp-inline-prog"><progress id="tpProgress" class="tpRunProgress" max="100" value="0"></progress><div class="tp-inline-prog-meta"><span id="tpStage">OPTIMIZING 10-GW ROUTES…</span><b id="tpPercent">0%</b></div></div>` : '')
      + `</div>`;

    const subTabs = `<div class="tp-lower-head">`
      + `<div class="tp-lower-tabs" role="tablist">`
      + [['transfers', 'TRANSFERS'], ['prices', 'PRICES'], ['risk', 'RISK'], ['solve_output', 'SOLVER OUTPUT']].map(([k, l]) =>
          `<button type="button" role="tab" aria-selected="${sub === k}" class="${sub === k ? 'active' : ''} ${k === 'solve_output' ? 'tp-tab-solveout' : ''}" onclick="tpSetSubTab('${k}')">${l}</button>`
        ).join('')
      + `</div>`
      + `<button type="button" class="tp-expand-btn" onclick="state.tpOpt.expandLower=!state.tpOpt.expandLower;renderPlanner()" title="${o.expandLower ? 'RESTORE SPLIT HEIGHT' : 'EXPAND DETAILS'}" aria-label="Toggle expand panel">⤢</button>`
      + `</div>`;

    const subBody = sub === 'transfers'
      ? renderTransfersSubtab(activeEntry)
      : (sub === 'prices'
        ? renderPricesSubtab()
        : (sub === 'solve_output' ? renderSolveOutputSubtab() : renderRiskSubtab(activeEntry)));

    const lowerCard = `<div class="tp-card tp-lower-card ${o.expandLower ? 'is-expanded' : ''}">`
      + subTabs
      + `<div class="tp-lower-body">${subBody}</div>`
      + `</div>`;

    return `<div class="tp-planner-pane">${o.expandLower ? '' : matrixCard}${lowerCard}</div>`;
  }

  function renderProjectionsTab() {
    const t = state.teamPlanner;
    const o = optState();
    const s = tpEffective();
    const outId = t.replaceOutId;
    const allCands = t.data?.candidates || [];
    const owned = new Set((s?.all_players || []).map(p => p.id));
    const out = (s?.all_players || []).find(p => p.id === outId);
    const afford = out ? (+(s.bank || 0) + +(out.selling_price_tenths || out.price_tenths || 0)) : 9999;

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
      const xm = tpProjNum(p.xmins);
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
      if (k === 'xm') return tpProjNum(p.xmins) ?? -1;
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
      return `<tr class="${isOwned ? 'is-owned' : ''} ${out && !legal ? 'is-over' : ''}">`
        + `<td class="tp-sticky-col"><button type="button" class="tp-proj-player" onclick="${legal ? `tpTransferIn(${p.id})` : `mpProfile(${p.id},'optimization')`}">${imgTag(p, 'tp-proj-pic')}<span class="tp-proj-meta"><b>${optEsc(p.name)}</b><small>${badgeTag(p)}${optEsc(p.team_short)} · ${p.position} · ${money(p.price_tenths)}${isOwned ? ' · Squad' : ''}</small></span></button></td>`
        + `<td class="num">${p.selected_by_percent ?? '—'}%</td>`
        + gwList.map((_, gi) => {
            const mv = metricVal(p, gi);
            const hCls = metric === 'xmins' ? '' : tpHeatStyle(mv);
            return `<td class="num ${hCls}">${mv === null ? '—' : (metric === 'xmins' ? Math.round(mv) + "'" : mv.toFixed(1))}</td>`;
          }).join('')
        + `<td class="num tp-total-cell"><b>${metric === 'xmins' ? Math.round(totVal) + "'" : totVal.toFixed(1)}</b></td>`
        + `<td class="num">${p.xmins ?? '—'}'<small class="tp-sub-val">${xpPerM === null ? '' : xpPerM.toFixed(1) + '/£m'}</small></td>`
        + `<td class="num">${out ? `<button type="button" class="btn ${legal ? 'primary' : ''}" ${legal ? '' : 'disabled'} onclick="tpTransferIn(${p.id})">${legal ? 'IN' : (+p.price_tenths > afford ? '££' : '3/C')}</button>` : (isOwned ? '<span class="tp-in-squad">XI</span>' : `<button type="button" class="tp-btn-xs" onclick="mpProfile(${p.id},'optimization')">View</button>`)}</td>`
        + `</tr>`;
    }).join('') || `<tr><td colspan="${gwList.length + 5}" class="tp-empty-cell">No matching players. Adjust filters.</td></tr>`;

    return `<div class="tp-card tp-panel-full"><div class="tpCandidates">${replaceBanner}`
      + `<div class="tp-proj-controls">`
      + `<div class="tp-proj-searchrow">`
      + `<input id="tpSearch" class="input" placeholder="Search player, club…" value="${optEsc(t.q || '')}" oninput="state.teamPlanner.q=this.value;state.tpProjPage=0;renderPlanner()">`
      + `<div class="tp-pos-pills">${[['ALL', 'All'], ['GK', 'G'], ['DEF', 'D'], ['MID', 'M'], ['FWD', 'F']].map(([k, lbl]) => `<button type="button" class="${pos === k ? 'active' : ''}" ${out && k !== out.position ? 'disabled' : ''} onclick="state.tpOpt.projPos='${k}';state.tpProjPage=0;renderPlanner()">${lbl}</button>`).join('')}</div>`
      + `<select class="input tp-filter-sel" aria-label="Filter by team" onchange="state.teamPlanner.team=this.value;state.tpProjPage=0;renderPlanner()"><option value="ALL" ${team === 'ALL' ? 'selected' : ''}>All Teams</option>${teams.map(x => `<option value="${x}" ${team === x ? 'selected' : ''}>${x}</option>`).join('')}</select>`
      + `<select class="input tp-filter-sel" aria-label="Filter by max price" onchange="state.tpOpt.projPriceMax=+this.value;state.tpProjPage=0;renderPlanner()">${[[200, 'All Prices'], [45, '≤ £4.5m'], [55, '≤ £5.5m'], [65, '≤ £6.5m'], [80, '≤ £8.0m'], [105, '≤ £10.5m']].map(([v, l]) => `<option value="${v}" ${maxP === v ? 'selected' : ''}>${l}</option>`).join('')}</select>`
      + `</div>`
      + `<div class="tp-proj-filterrow">`
      + `<div class="tp-seg">${[['per90', 'Per 90'], ['xpts', 'xPts'], ['xmins', 'xMins']].map(([k, l]) => `<button type="button" class="${metric === k ? 'active' : ''}" onclick="state.tpOpt.projMetric='${k}';renderPlanner()">${l}</button>`).join('')}</div>`
      + `<div class="tp-proj-checks"><label class="tp-chk"><input type="checkbox" ${state.tpProjAvail ? 'checked' : ''} onchange="state.tpProjAvail=this.checked;state.tpProjPage=0;renderPlanner()"> Available only</label><label class="tp-chk"><input type="checkbox" ${state.tpProjExcludeOwned ? 'checked' : ''} onchange="state.tpProjExcludeOwned=this.checked;state.tpProjPage=0;renderPlanner()"> Hide owned</label></div>`
      + `</div></div>`
      + `<div class="tpTableWrap tp-proj-wrap"><table class="tpTable tp-proj-table"><thead><tr><th class="tp-sticky-col">${sortHdr('name', 'PLAYER')}</th><th class="num">${sortHdr('own', 'OWN')}</th>${gwList.map((wk, gi) => `<th class="num">${sortHdr('gw:' + gi, 'GW' + wk.gw)}</th>`).join('')}<th class="num">${sortHdr('horizon', 'TOTAL')}</th><th class="num">${sortHdr('xm', 'xM / £')}</th><th class="num">ACT</th></tr></thead><tbody>${bodyRows}</tbody></table></div>`
      + `<div class="tp-proj-foot"><span class="tiny">${list.length} players · Page ${page + 1}/${pages}</span><div class="tp-pager-btns"><button type="button" class="btn" ${page === 0 ? 'disabled' : ''} onclick="state.tpProjPage=${page - 1};renderPlanner()">‹ Prev</button><button type="button" class="btn" ${page >= pages - 1 ? 'disabled' : ''} onclick="state.tpProjPage=${page + 1};renderPlanner()">Next ›</button></div></div>`
      + `</div></div>`;
  }

  function renderSolverTab() {
    const t = state.teamPlanner;
    const o = optState();
    const s = tpEffective();
    const cands = t.data?.candidates || [];
    const busy = !!state.tpRun;
    const cfg = optSolverCfg();
    const sub = o.solverTab || 'exclusions';
    const locks = new Set((cfg.locks || []).map(Number));
    const bans = new Set((cfg.bans || []).map(Number));
    const sells = new Set((cfg.force_sells || []).map(Number));
    const avoidTeams = new Set((cfg.avoid_teams || []).map(Number));
    const gws = tpPath()?.weeks || [];
    const sq = s?.all_players || [];

    const curChipEntries = Object.entries(o.chipPlan || {}).filter(([, g]) => +g > 0);
    const chipSelVal = curChipEntries.length ? `${curChipEntries[0][0]}:${curChipEntries[0][1]}` : 'none';

    const banQ = (cfg.banQ || '').toLowerCase().trim();
    const banList = banQ ? cands.filter(p => !bans.has(+p.id) && [p.name, p.team_short].join(' ').toLowerCase().includes(banQ)).slice(0, 8) : [];
    const banChips = (cfg.bans || []).map(id => tpPlayerById(id)).filter(Boolean)
      .map(p => `<button type="button" class="tp-tag is-ban" onclick="tpOptToggleBan(${p.id})">${imgTag(p, 'tp-micro-pic')}<span>${optEsc(p.name)}</span><b>✕</b></button>`).join('');

    const forceGwVal = +(o.forceGw || gws[t.wi]?.gw || gws[0]?.gw || 0);
    const forceOutP = sq.find(p => +p.id === +o.forceOutId) || sq[0];
    const forceOutIdEff = forceOutP ? +forceOutP.id : 0;
    const ownedSet = new Set(sq.map(p => +p.id));
    const forceInChoices = forceOutP
      ? cands.filter(p => +p.element_type === +forceOutP.element_type && !ownedSet.has(+p.id)).slice(0, 80)
      : [];

    let matrixTeams = state.teamMatrix?.teams || [];
    if (!matrixTeams.length && !state._optMatrixRequested) {
      state._optMatrixRequested = true;
      ensureTeamMatrix().then(() => renderPlanner()).catch(() => {});
    }

    let constraintBody = '';
    if (sub === 'exclusions') {
      constraintBody = `<div class="tp-solver-subbody"><input id="tpBanSearch" class="input" placeholder="Search player to exclude from solve…" value="${optEsc(cfg.banQ || '')}" oninput="state.tpSolverCfg.banQ=this.value;renderPlanner()">`
        + (banList.length ? `<div class="tp-ban-results">${banList.map(p => `<button type="button" class="tp-ban-cand" onclick="state.tpSolverCfg.banQ='';tpOptToggleBan(${p.id})">${imgTag(p, 'tp-micro-pic')}<span><b>${optEsc(p.name)}</b><small>${optEsc(p.team_short)} · ${money(p.price_tenths)}</small></span><em>＋ Exclude</em></button>`).join('')}</div>` : '')
        + `<div class="tp-tag-list">${banChips || '<span class="tiny">No players excluded yet. Search above to block targets.</span>'}</div></div>`;
    } else if (sub === 'hold') {
      constraintBody = `<div class="tp-solver-subbody"><p class="tiny">Lock squad players to prevent the solver from selling them (${locks.size} held).</p><div class="tp-lock-grid">${sq.map(p => `<button type="button" class="tp-lock-pill ${locks.has(+p.id) ? 'active' : ''}" onclick="tpOptToggleLock(${p.id})">${imgTag(p, 'tp-micro-pic')}<span>${optEsc(p.name)}</span></button>`).join('')}</div></div>`;
    } else if (sub === 'sell') {
      constraintBody = `<div class="tp-solver-subbody"><p class="tiny">Flag squad players the solver must transfer out (${sells.size} flagged).</p><div class="tp-lock-grid">${sq.map(p => `<button type="button" class="tp-lock-pill is-sell ${sells.has(+p.id) ? 'active' : ''}" onclick="tpOptToggleForceSell(${p.id})">${imgTag(p, 'tp-micro-pic')}<span>${optEsc(p.name)}</span></button>`).join('')}</div></div>`;
    } else if (sub === 'avoid_team') {
      constraintBody = `<div class="tp-solver-subbody"><p class="tiny">Block incoming targets from selected clubs (${avoidTeams.size} avoided).</p><div class="tp-team-pill-grid">${matrixTeams.map(tm => `<button type="button" class="tp-team-pill ${avoidTeams.has(+tm.id) ? 'active' : ''}" onclick="tpOptToggleAvoidTeam(${tm.id})">${teamBadge(tm)}<span>${optEsc(tm.short_name)}</span></button>`).join('') || '<span class="tiny">Loading clubs…</span>'}</div></div>`;
    } else {
      const fmRows = (cfg.forced_moves || []).map((fm, idx) => {
        const op = tpPlayerById(fm.out_id) || { id: fm.out_id, name: fm.out_name };
        const ip = tpPlayerById(fm.in_id) || { id: fm.in_id, name: fm.in_name };
        return `<div class="tp-fm-row"><span class="tp-fm-gw">GW${fm.gw}</span><div class="tp-move-chip">${imgTag(op, 'tp-micro-pic')}<span class="tp-out">${optEsc(fm.out_name)}</span><span class="tp-arrow">→</span>${imgTag(ip, 'tp-micro-pic')}<span class="tp-in">${optEsc(fm.in_name)}</span></div><button type="button" class="tp-btn-xs" onclick="tpOptRemoveForcedMove(${idx})">✕</button></div>`;
      }).join('');
      constraintBody = `<div class="tp-solver-subbody tp-force-box"><h4>Force a move</h4>`
        + `<div class="tp-force-grid">`
        + `<label class="tp-field"><span>Out</span><select class="input" onchange="state.tpOpt.forceOutId=+this.value;state.tpOpt.forceInId=0;renderPlanner()">${sq.map(p => `<option value="${p.id}" ${+p.id === forceOutIdEff ? 'selected' : ''}>${optEsc(p.name)} (${p.position} · ${money(p.price_tenths)})</option>`).join('')}</select></label>`
        + `<label class="tp-field"><span>In</span><select class="input" onchange="state.tpOpt.forceInId=+this.value"><option value="0">Choose replacement…</option>${forceInChoices.map(p => `<option value="${p.id}" ${+p.id === +o.forceInId ? 'selected' : ''}>${optEsc(p.name)} (${optEsc(p.team_short)} · ${money(p.price_tenths)} · ${(+p.horizon_xpts || 0).toFixed(1)} xP)</option>`).join('')}</select></label>`
        + `<label class="tp-field"><span>GW</span><select class="input" onchange="state.tpOpt.forceGw=+this.value">${gws.map(w => `<option value="${w.gw}" ${+w.gw === forceGwVal ? 'selected' : ''}>GW ${w.gw}</option>`).join('')}</select></label>`
        + `<button type="button" class="btn primary tp-add-move-btn" onclick="state.tpOpt.forceOutId=${forceOutIdEff};state.tpOpt.forceGw=${forceGwVal};tpOptAddForcedMove()">+ Add move</button>`
        + `</div><div class="tp-fm-list">${fmRows || '<span class="tiny">No forced transfers scheduled.</span>'}</div></div>`;
    }

    const totalConstraints = locks.size + bans.size + sells.size + avoidTeams.size + (cfg.forced_moves || []).length;

    return `<div class="tp-card tp-panel-full"><div class="tp-solver-pane">`
      + `<div class="tp-solver-head">`
      + `<div class="tp-solver-status"><span class="tp-status-dot ${busy ? 'is-busy' : ''}"></span><div><small>Transfer status</small><strong>${busy ? 'Solving 10-GW tree…' : 'Ready · Legal 15-man squad'}</strong></div></div>`
      + `<div class="tp-solver-head-right"><span class="tp-power-pill">Power · 10-GW</span><button type="button" class="btn ${o.solverSettingsOpen ? 'primary' : ''}" onclick="state.tpOpt.solverSettingsOpen=!state.tpOpt.solverSettingsOpen;renderPlanner()">${o.solverSettingsOpen ? 'Hide settings' : 'Show settings'}</button></div>`
      + `</div>`
      + `<div class="tp-solver-grid">`
      + `<label class="tp-field"><span>Transfer depth</span><select class="input" onchange="state.tpSolverCfg.transfer_depth=+this.value;state.tpSolverCfg.horizon=Math.max(+this.value,+(state.tpSolverCfg.horizon||10));renderPlanner()">${[3, 5, 6, 8, 10].map(d => `<option value="${d}" ${+cfg.transfer_depth === d ? 'selected' : ''}>${d} Gameweeks</option>`).join('')}</select></label>`
      + `<label class="tp-field"><span>Hit Value</span><select class="input" onchange="state.tpSolverCfg.hit_value=+this.value">${[[3, '-3 (Aggressive)'], [4, '-4 (Official)'], [5, '-5 (Cautious)'], [6, '-6 (Strict)'], [8, '-8 (Avoid hits)']].map(([v, l]) => `<option value="${v}" ${+cfg.hit_value === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>`
      + `<label class="tp-field"><span>Risk</span><select class="input" onchange="state.tpSolverCfg.rank_mode=this.value">${[['protect', 'Safe'], ['balanced', 'Neutral'], ['chase', 'Aggressive']].map(([k, l]) => `<option value="${k}" ${cfg.rank_mode === k ? 'selected' : ''}>${l}</option>`).join('')}</select></label>`
      + `<label class="tp-field"><span>Max Hits</span><select class="input" onchange="state.tpSolverCfg.max_hits=+this.value">${[[0, '0 Hits'], [1, '1 Hit (-4)'], [2, '2 Hits (-8)'], [3, '3 Hits (-12)']].map(([k, l]) => `<option value="${k}" ${+cfg.max_hits === k ? 'selected' : ''}>${l}</option>`).join('')}</select></label>`
      + `<label class="tp-field"><span>FT</span><select class="input" ${busy ? 'disabled' : ''} onchange="tp90SetFT(this.value)">${[0, 1, 2, 3, 4, 5].map(n => `<option value="${n}" ${plannerWallet().ft === n ? 'selected' : ''}>${n} FT</option>`).join('')}</select></label>`
      + `<label class="tp-field"><span>Chip</span><select class="input" onchange="const val=this.value;if(val==='none'){tpOptClearChips()}else{const [c,g]=val.split(':');tpOptSetChip(c,g)}"><option value="none" ${chipSelVal === 'none' ? 'selected' : ''}>No Chip</option>${['WC', 'FH', 'BB', 'TC'].map(c => gws.slice(0, 10).map(w => `<option value="${c}:${w.gw}" ${chipSelVal === `${c}:${w.gw}` ? 'selected' : ''}>${c} · GW${w.gw}</option>`).join('')).join('')}</select></label>`
      + `</div>`
      + (o.solverSettingsOpen ? `<div class="tp-solver-adv"><label class="tp-field"><span>Horizon</span><select class="input" onchange="state.tpSolverCfg.horizon=+this.value">${[6, 8, 10].map(h => `<option value="${h}" ${+cfg.horizon === h ? 'selected' : ''}>${h} GWs</option>`).join('')}</select></label><label class="tp-field"><span>Decay (γ)</span><select class="input" onchange="state.tpSolverCfg.gamma=+this.value">${[0.85, 0.90, 0.95, 1.00].map(g => `<option value="${g}" ${Math.abs(+cfg.gamma - g) < 0.01 ? 'selected' : ''}>${g.toFixed(2)}</option>`).join('')}</select></label><label class="tp-field"><span>Min xMins</span><select class="input" onchange="state.tpSolverCfg.min_xmins=+this.value">${[0, 30, 45, 55, 65, 75].map(m => `<option value="${m}" ${+cfg.min_xmins === m ? 'selected' : ''}>${m}m+</option>`).join('')}</select></label></div>` : '')
      + `<div class="tp-subtabs-inline tp-solver-tabs">${[['exclusions', `Exclusions (${bans.size})`], ['hold', `Hold (${locks.size})`], ['sell', `Sell (${sells.size})`], ['avoid_team', `Avoid Team (${avoidTeams.size})`], ['more', `More (${(cfg.forced_moves || []).length})`]].map(([k, l]) => `<button type="button" class="${sub === k ? 'active' : ''}" onclick="state.tpOpt.solverTab='${k}';renderPlanner()">${l}</button>`).join('')}</div>`
      + `<div class="tp-pane-scroll">${constraintBody}</div>`
      + `<div class="tp-solver-footer"><div class="tp-solver-summary">${totalConstraints} constraint${totalConstraints === 1 ? '' : 's'} active${curChipEntries.length ? ` · Chip: ${curChipEntries.map(([c, g]) => `${c} GW${g}`).join(', ')}` : ''}</div><button type="button" class="tp90Optimize tp-run-btn" onclick="tpRunCustomSolver()" ${busy ? 'disabled' : ''}>${busy ? 'SOLVING…' : 'RUN SOLVE'}</button></div>`
      + (busy ? tpOptimizationPanel() : '')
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
      const pool = [...(s?.all_players || []), ...(t.data?.candidates || []).filter(p => !owned.has(+p.id)).slice(0, 60)];
      const shown = pool.filter(p => {
        if (o.editFilter === 'squad' && !owned.has(+p.id)) return false;
        if (o.editFilter === 'edited' && ov[String(p.id)] === undefined) return false;
        if (q && ![p.name, p.team_short, p.position].join(' ').toLowerCase().includes(q)) return false;
        return true;
      }).slice(0, 36);

      const rows = shown.map(p => {
        const has = ov[String(p.id)] !== undefined;
        const val = has ? ov[String(p.id)] : (p.xmins ?? 90);
        return `<div class="tp-edit-row ${has ? 'is-edited' : ''}">`
          + `<div class="tp-edit-id">${imgTag(p, 'tp-proj-pic')}<div><b>${optEsc(p.name)}</b><small>${badgeTag(p)}${optEsc(p.team_short)} · ${p.position}${owned.has(+p.id) ? ' · Squad' : ''}</small></div></div>`
          + `<div class="tp-edit-ctrls">${[0, 60, 75, 90].map(m => `<button type="button" class="tp-xm-preset ${+val === m ? 'active' : ''}" onclick="tpSetOverride(${p.id},${m})">${m}</button>`).join('')}<input type="number" class="input tp-xm-input" min="0" max="90" value="${optEsc(val)}" onchange="tpSetOverride(${p.id},this.value)">${has ? `<button type="button" class="btn" title="Reset override" onclick="tpClearOverride(${p.id})">✕</button>` : ''}</div>`
          + `</div>`;
      }).join('') || `<p class="tiny tp-empty-cell">No players match current filter.</p>`;

      const ovCount = Object.keys(ov).length;
      return `<div class="tp-card tp-panel-full"><div class="tp-edit-pane">${subBar}`
        + `<div class="tp-blend-card">`
        + `<label class="tp-field"><span>Blend Model</span><select class="input" onchange="tpOptApplyBlend(this.value, null)">${[['canonical', 'VORTEX Canonical'], ['conservative', 'Conservative Minutes (-8%)'], ['ceiling', 'High Ceiling (+5%)'], ['custom', 'Custom Blend']].map(([k, l]) => `<option value="${k}" ${o.blendModel === k ? 'selected' : ''}>${l}</option>`).join('')}</select></label>`
        + `<label class="tp-field tp-slider-field"><span>Weight <b>${o.blendWeight}%</b></span><input type="range" min="0" max="100" step="5" value="${o.blendWeight}" oninput="tpOptApplyBlend(null, this.value)"></label>`
        + `<div class="tp-blend-actions"><button type="button" class="btn" onclick="tpClearOverride(null)">Reset (${ovCount})</button><button type="button" class="btn primary" onclick="tpApplyOverridesAndRun()">Apply & Solve</button></div>`
        + `</div>`
        + `<div class="tp-edit-toolbar"><input id="tpEditQ" class="input" placeholder="Search player or club…" value="${optEsc(state.tpEditQ || '')}" oninput="state.tpEditQ=this.value;renderPlanner()"><div class="tp-seg">${[['all', 'All'], ['squad', 'Squad'], ['edited', `Edited (${ovCount})`]].map(([k, l]) => `<button type="button" class="${o.editFilter === k ? 'active' : ''}" onclick="state.tpOpt.editFilter='${k}';renderPlanner()">${l}</button>`).join('')}</div></div>`
        + `<div class="tp-edit-hdr"><span>OVERRIDE EDITS</span><small>${ovCount} active override${ovCount === 1 ? '' : 's'}</small></div>`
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
      + `<h4>HOME MANAGER SYNC</h4>`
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
    return `<div class="tp-chips-wrap">`
      + `<button type="button" class="tp-chips-btn ${chipCount > 0 ? 'has-chips' : ''}" onclick="tpOptToggleChipsPopover()" aria-expanded="${!!o.chipsOpen}">`
      + `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="3"/><path d="M9 9h6v6H9zM9 1v3M15 1v3M9 20v3M15 20v3M1 9h3M1 15h3M20 9h3M20 15h3"/></svg>`
      + `<span>Chips${chipCount ? ` (${chipCount})` : ''}</span><span class="tp-caret" aria-hidden="true">⌄</span></button>`
      + (o.chipsOpen ? `<div class="tp-chips-popover" role="dialog" aria-label="Chip Strategy">`
          + `<div class="tp-chips-pop-head"><strong>Chip Strategy</strong><button type="button" class="tp-btn-xs" onclick="tpOptClearChips()">Clear</button></div>`
          + ['WC', 'FH', 'BB', 'TC'].map(code => {
              const assigned = +o.chipPlan?.[code] || 0;
              return `<div class="tp-chip-row ${assigned ? 'is-active' : ''}">`
                + `<div class="tp-chip-info"><b>${CHIP_LABELS[code]}</b><small>${assigned ? `Active GW ${assigned}` : 'Unassigned'}</small></div>`
                + `<select class="input tp-chip-sel" aria-label="${CHIP_LABELS[code]} gameweek" onchange="tpOptSetChip('${code}', this.value)"><option value="0" ${assigned === 0 ? 'selected' : ''}>Off</option>${weeks.map(w => `<option value="${w.gw}" ${assigned === +w.gw ? 'selected' : ''}>GW ${w.gw}</option>`).join('')}</select>`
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

  window.renderPlanner = function () {
    const root = document.getElementById('planner');
    if (!root) return;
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
      needManagerRefresh ||
      ((state.squad || []).length === 15 && state.teamPlanner.draftKey !== tpDraftKey())
    )) {
      state.teamPlanner = null;
    }

    if (!state.teamPlanner) {
      if (!state.tpRun && !state._optAutoBooting && !state.tpError) {
        optEnsureSquadAndStart();
      }
      root.innerHTML = `<div class="tp-init-shell">`
        + (state.tpRun
            ? tpOptimizationPanel()
            : `<div class="card tpRun"><div class="tpOrb" aria-hidden="true"><img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX"></div><h2>LOADING OPTIMIZE WORKSPACE</h2><p class="tiny">${homeMid ? `USING HOME MANAGER ID #${optEsc(homeMid)} · ` : ''}PREPARING SOCCER PITCH &amp; 10-GW PROJECTIONS…</p></div>`)
        + (state.tpError ? `<div class="plannerError" role="alert">${optEsc(state.tpError)}</div><button type="button" class="btn primary" onclick="state.tpError='';tp90Start(false)">RETRY</button>` : '')
        + `</div>`;
      if (state.tpRun) tpUpdateProgress(state.tpRun);
      return;
    }

    const o = optState();
    const t = state.teamPlanner;
    const p = tpPath();
    const rawWeeks = p?.weeks || [];
    const totalWeeks = rawWeeks.length;
    if (t.wi >= totalWeeks) t.wi = Math.max(0, totalWeeks - 1);
    if (t.wi < 0) t.wi = 0;
    const { ws, win } = ensureGwWindow(t.wi || 0, totalWeeks);
    const visibleWeeks = rawWeeks.slice(ws, ws + win);
    const baseEff = tpEffective();
    const v = effectiveWeekWithChip(baseEff, t.wi);
    const busy = !!state.tpRun;
    const tab = state.tpTab || 'planner';

    if (o.activeDraftId && !busy) syncActiveDraftSnapshot();

    const horizonNet = rawWeeks.reduce((acc, rawW, idx) => {
      const ew = idx === t.wi ? v : effectiveWeekWithChip(rawW, idx);
      return acc + (+ew?.score_net || 0);
    }, 0);
    const ms = v?.transfers || [];
    const remFt = Math.max(0, (+v?.ft_before || 0) - ms.length);
    const ftDisplay = `${remFt}/${+v?.ft_before || 0}`;

    let rightBody = '';
    if (tab === 'planner') rightBody = renderPlannerTab();
    else if (tab === 'projections') rightBody = renderProjectionsTab();
    else if (tab === 'solver') rightBody = renderSolverTab();
    else rightBody = renderEditTab();

    const prevBtn = `<button type="button" class="tp-gw-arrow" onclick="tpStepWeek(-1)" ${t.wi <= 0 || busy ? 'disabled' : ''} aria-label="Previous Gameweek" title="Previous Gameweek"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12.5 15L7.5 10l5-5"/></svg></button>`;
    const nextBtn = `<button type="button" class="tp-gw-arrow" onclick="tpStepWeek(1)" ${t.wi >= totalWeeks - 1 || busy ? 'disabled' : ''} aria-label="Next Gameweek" title="Next Gameweek"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7.5 15l5-5-5-5"/></svg></button>`;

    // Left panel combined top control card (windowed 4-GW selector with arrows, zero horizontal scrollbar)
    const leftTopBox = `<div class="tp-left-topbox">`
      + `<div class="tp-gw-topbar">`
      + `<div class="tp-gw-navwrap">`
      + prevBtn
      + `<div class="tp-gw-strip" role="tablist" aria-label="10-GW Selector">`
      + visibleWeeks.map((rawW, idx) => {
          const i = ws + idx;
          const ew = i === t.wi ? v : effectiveWeekWithChip(rawW, i);
          const chip = ew.active_chip || chipForGw(ew.gw);
          const moves = (ew.transfers || []).length;
          return `<button type="button" role="tab" aria-selected="${i === t.wi}" class="tp-gw-pill ${i === t.wi ? 'active' : ''}" onclick="tpGoWeek(${i})" title="GW ${ew.gw}: ${(+ew.score_net || 0).toFixed(1)} XPTS${moves ? ` · ${moves} TRANSFER${moves > 1 ? 'S' : ''}` : ''}">`
            + `<span class="tp-gw-lbl">GW ${ew.gw}</span>`
            + `${chip ? `<span class="tp-gw-mini-badge">${chip}</span>` : (moves ? `<span class="tp-gw-mini-badge is-mv">${moves}T</span>` : '')}`
            + `</button>`;
        }).join('')
      + `</div>`
      + nextBtn
      + `</div>`
      + `<div class="tp-gw-sep" aria-hidden="true"></div>`
      + renderChipsDropdown(rawWeeks)
      + `</div>`
      + `<div class="tp-metrics-bar">`
      + `<div class="tp-kpis">`
      + `<div class="tp-kpi"><span>GW PTS</span><b>${(+v?.score_net || 0).toFixed(1)}</b></div>`
      + `<div class="tp-kpi-div" aria-hidden="true"></div>`
      + `<div class="tp-kpi"><span>TOTAL</span><b>${horizonNet.toFixed(1)}</b></div>`
      + `<div class="tp-kpi-div" aria-hidden="true"></div>`
      + `<div class="tp-kpi"><span>ITB</span><b>${money(v?.bank || 0)}</b></div>`
      + `<div class="tp-kpi-div" aria-hidden="true"></div>`
      + `<div class="tp-kpi"><span>FT</span><b>${ftDisplay}</b></div>`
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
      + `<button type="button" class="tp-top-ic" onclick="tpSetTab('edit');tpSetEditTab('sync')" title="SYNC / IMPORT FPL SQUAD" aria-label="Sync or import squad">⇄</button>`
      + `<button type="button" class="tp-top-ic" onclick="tpSetTab('solver')" title="SOLVER SETTINGS" aria-label="Solver settings">⚙</button>`
      + `</div></div>`;

    root.innerHTML = `<div class="tpShell tp90 tp-pro-shell">`
      + (state.tpError ? `<div class="plannerError" role="alert">${optEsc(state.tpError)}</div>` : '')
      + `<div class="tp-pro-grid">`
      + `<section class="tp-left-pane">${leftTopBox}<div class="tp-pitch-stage">${leftBody}</div></section>`
      + `<section class="tp-right-pane">${rightTabsHtml}<div class="tp-right-body">${rightBody}</div></section>`
      + `</div>`
      + renderPasteModal()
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
