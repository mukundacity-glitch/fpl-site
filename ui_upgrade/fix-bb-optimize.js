/* ==========================================================================
   VORTEX FIX BB — INTELLIGENT OPTIMIZE ENGINE (#planner ONLY)
   - Instant Optimize Front View (eliminates circular .tpOrb opening spinner)
   - Repo FPL Data (/api/optimize-repo-intel, /api/player-advanced-stats, /api/team-matrix)
     + Live FPL API (/api/home-bootstrap, /api/live-prices, /api/rivals/template-team/10000, /api/chips)
   - Interactive Solver Chip Lab + 1-Click AI Transfer & Captain Advisor
   Strictly scoped to #planner. Revertible via UI_FIX_BB_ENABLED = False.
   ========================================================================== */
(() => {
  'use strict';
  if (!window.VX_UI_FIX_BB || window.VX_UI_TASK_GG) return;

  const CHIP_LABELS = {
    WC: 'Wildcard',
    FH: 'Free Hit',
    BB: 'Bench Boost',
    TC: 'Triple Captain',
  };

  const INTEL = (window._vxBbIntel = window._vxBbIntel || {
    repo: null,
    advStats: null,
    prices: null,
    boot: null,
    template10k: null,
    chips: null,
    chipsSig: '',
    chipsLoading: false,
    loading: false,
    loadedAt: 0,
    bootById: null,
    priceById: null,
    templateById: null,
  });

  function escHtml(v) {
    return typeof esc === 'function'
      ? esc(v)
      : String(v ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
  }

  function fmtMoney(tenths) {
    const n = Number(tenths);
    if (!Number.isFinite(n)) return '—';
    return '£' + (n / 10).toFixed(1) + 'm';
  }

  function isPlannerActive() {
    const el = document.getElementById('planner');
    return Boolean(el && el.classList.contains('active'));
  }

  function safeRenderPlanner() {
    if (isPlannerActive() && typeof window.renderPlanner === 'function') {
      window.renderPlanner();
    }
  }

  function imgTagSafe(p, cls = 'tp-mini-pic') {
    if (typeof imgTag === 'function') return imgTag(p, cls);
    return '';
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

  function getChipBlockedReason(code, gw, usedMap, chipPlan) {
    const base = chipBaseCode(code);
    const g = Number(gw) || 0;
    if (!g || !CHIP_LABELS[base]) return 'Invalid GW';
    if (g === 1 && (base === 'WC' || base === 'FH')) return 'Unavailable GW1';
    const half = getHalfForGw(g);
    const usedHalfGw = (usedMap[base] || []).find(ug => getHalfForGw(ug) === half);
    if (usedHalfGw) return `Used GW${usedHalfGw}`;
    if (base === 'FH') {
      if ((usedMap.FH || []).some(ug => ug === g - 1)) {
        return `No consecutive FH (used GW${g - 1})`;
      }
      const adj = Object.entries(chipPlan || {}).find(([k, v]) => {
        const kb = chipBaseCode(k);
        const vg = Number(v) || 0;
        return kb === 'FH' && vg > 0 && vg !== g && Math.abs(vg - g) === 1;
      });
      if (adj) return `No consecutive FH (GW${adj[1]} scheduled)`;
    }
    return '';
  }

  window.vxBbUsedChipMap = function () {
    const arr = Array.isArray(window.state?.history?.chips) ? window.state.history.chips : [];
    const map = { BB: [], TC: [], FH: [], WC: [] };
    for (const c of arr) {
      const name = String(c?.name || c?.chip || '').toLowerCase();
      const gw = Number(c?.event || c?.gw || 0);
      if (!gw) continue;
      if (name.includes('bboost') || name.includes('bench')) map.BB.push(gw);
      else if (name.includes('3xc') || name.includes('triple')) map.TC.push(gw);
      else if (name.includes('freehit') || name.includes('free')) map.FH.push(gw);
      else if (name.includes('wild')) map.WC.push(gw);
    }
    for (const k of Object.keys(map)) {
      map[k] = [...new Set(map[k].filter(Boolean))];
    }
    return map;
  };

  function getMatrixFixtureIndex() {
    const teams = window.state?.teamMatrix?.teams || [];
    const byTeam = new Map();
    for (const tm of teams) {
      byTeam.set(Number(tm.id), tm.weeks || []);
    }
    return byTeam;
  }

  function buildInstantPlayerWeeks(p, startGw, horizon, matrixByTeam) {
    const existing = Array.isArray(p?.weeks) ? p.weeks : [];
    if (existing.length >= horizon) return existing.slice(0, horizon);
    const tmWeeks = matrixByTeam.get(Number(p?.team_id || p?.team || 0)) || [];
    const out = [];
    for (let wi = 0; wi < horizon; wi++) {
      if (existing[wi]) {
        out.push(existing[wi]);
        continue;
      }
      const tmW = tmWeeks[wi] || {};
      const gw = Number(tmW.gw || existing[0]?.gw ? (Number(existing[0]?.gw || startGw) + wi) : (startGw + wi));
      const baseXp = Number(p?.next_xpts ?? p?.xpts ?? p?.ep_next ?? 0);
      const fix = Array.isArray(tmW.fixtures) ? tmW.fixtures : [];
      const fdr = fix[0]?.fdr != null ? Number(fix[0].fdr) : 3;
      const scale = fix.length === 0 ? 0 : Math.max(0.55, Math.min(1.45, 1 + (3 - fdr) * 0.11)) * Math.max(1, fix.length);
      out.push({
        gw,
        wi,
        xpts: Number((wi === 0 ? baseXp : (baseXp * scale)).toFixed(2)),
        xmins: p?.xmins != null ? Number(p.xmins) : 80,
        fixtures: fix,
      });
    }
    return out;
  }

  window.vxBbEnsureInstantPlanner = function () {
    const st = window.state;
    if (!st || st.teamPlanner) return false;
    const sq = st.squad;
    if (!Array.isArray(sq) || sq.length !== 15) return false;

    const horizon = 10;
    const matrixByTeam = getMatrixFixtureIndex();
    const firstTmGw = st.teamMatrix?.teams?.[0]?.weeks?.[0]?.gw;
    const startGw = Number(firstTmGw || sq[0]?.weeks?.[0]?.gw || (Number(st.gw || 1) + 1));

    const normPlayers = sq.map((raw) => {
      const p = { ...raw };
      p.id = Number(p.id);
      p.team_id = Number(p.team_id || p.team || 0);
      p.weeks = buildInstantPlayerWeeks(p, startGw, horizon, matrixByTeam);
      if (p.xmins == null) p.xmins = p.weeks[0]?.xmins ?? 80;
      p.horizon_xpts = Number(p.weeks.reduce((a, w) => a + (Number(w?.xpts) || 0), 0).toFixed(2));
      return p;
    });

    const pById = new Map(normPlayers.map(p => [p.id, p]));
    const lu = st.lineup || {};
    let starterIds = Array.isArray(lu.starters) && lu.starters.length === 11
      ? lu.starters.map(x => Number(typeof x === 'object' ? x.id : x)).filter(id => pById.has(id))
      : [];
    let benchIds = Array.isArray(lu.bench) && lu.bench.length === 4
      ? lu.bench.map(x => Number(typeof x === 'object' ? x.id : x)).filter(id => pById.has(id))
      : [];

    if (starterIds.length !== 11 || benchIds.length !== 4) {
      const gks = normPlayers.filter(p => +p.element_type === 1).sort((a, b) => (b.weeks[0]?.xpts || 0) - (a.weeks[0]?.xpts || 0));
      const outf = normPlayers.filter(p => +p.element_type !== 1).sort((a, b) => (b.weeks[0]?.xpts || 0) - (a.weeks[0]?.xpts || 0));
      const chosen = [];
      if (gks[0]) chosen.push(gks[0]);
      // Ensure min formation 3 DEF, 2 MID, 1 FWD
      for (const [etype, minCnt] of [[2, 3], [3, 2], [4, 1]]) {
        outf.filter(p => +p.element_type === etype).slice(0, minCnt).forEach(p => chosen.push(p));
      }
      const chosenSet = new Set(chosen.map(p => p.id));
      for (const p of outf) {
        if (chosen.length >= 11) break;
        if (!chosenSet.has(p.id)) {
          chosen.push(p);
          chosenSet.add(p.id);
        }
      }
      starterIds = chosen.map(p => p.id);
      const gkSub = gks.find(p => !chosenSet.has(p.id));
      const outSubs = normPlayers.filter(p => !chosenSet.has(p.id) && (!gkSub || p.id !== gkSub.id));
      benchIds = [gkSub, ...outSubs].filter(Boolean).map(p => p.id);
    }

    const starters = starterIds.map(id => pById.get(id)).filter(Boolean);
    const bench = benchIds.map(id => pById.get(id)).filter(Boolean);
    const sortedCaps = [...starters].sort((a, b) => (b.weeks[0]?.xpts || 0) - (a.weeks[0]?.xpts || 0));
    const capId = Number(lu.captain_id || sortedCaps[0]?.id || starters[0]?.id || 0);
    const viceId = Number(lu.vice_id || sortedCaps.find(p => p.id !== capId)?.id || starters[1]?.id || 0);
    const bank = Number(st.bank || 0);
    let ftStart = 1;
    try {
      const ctxKey = `${String(st.managerId || 'draft')}:${String(st.teamStateGW || st.gw || '')}`;
      let hasOvr = false;
      try { hasOvr = localStorage.getItem('vortex_ft_override_context') === ctxKey; } catch (_) {}
      const rem = Number(st.freeTransfersRemaining);
      const wFt = typeof plannerWallet === 'function' ? Number(plannerWallet()?.ft) : NaN;
      const savedFt = localStorage.getItem('vortex_v9_planner_ft');
      const parsedFt = savedFt !== null && savedFt !== '' ? Number(savedFt) : NaN;
      if (!hasOvr && Number.isInteger(rem) && rem >= 0 && rem <= 5) {
        ftStart = rem;
      } else if (Number.isFinite(wFt) && wFt >= 0 && wFt <= 5) {
        ftStart = Math.round(wFt);
      } else if (Number.isFinite(parsedFt) && parsedFt >= 0 && parsedFt <= 5) {
        ftStart = Math.round(parsedFt);
      } else if (Number.isFinite(Number(st.home_next_ft))) {
        ftStart = Math.max(0, Math.min(5, Math.round(Number(st.home_next_ft))));
      }
    } catch (_) {}

    const stepFn = typeof window.tpStepFT === 'function'
      ? window.tpStepFT
      : ((ftB, n = 0, chip = '') => {
          const b = Math.max(0, Math.min(5, Number.isFinite(+ftB) ? Math.round(+ftB) : 1));
          const c = String(chip || '').trim().toLowerCase();
          if (c === 'wc' || c === 'wildcard' || c === 'fh' || c === 'freehit') {
            return { ftBefore: b, transfersUsed: n, hits: 0, remainingFree: b, ftAfter: b, isFreeChip: true };
          }
          const u = Math.max(0, Math.round(+n || 0));
          const hits = Math.max(0, u - b);
          const rem = Math.max(0, b - u);
          return { ftBefore: b, transfersUsed: u, hits, remainingFree: rem, ftAfter: Math.min(5, rem + 1), isFreeChip: false };
        });

    const weeks = [];
    let rollingFt = ftStart;
    for (let wi = 0; wi < horizon; wi++) {
      const gw = Number(normPlayers[0]?.weeks?.[wi]?.gw || (startGw + wi));
      const baseXi = starters.reduce((a, p) => a + (Number(p.weeks[wi]?.xpts) || 0), 0);
      const capXp = Number(pById.get(capId)?.weeks?.[wi]?.xpts || 0);
      const benchPts = bench.reduce((a, p) => a + (Number(p.weeks[wi]?.xpts) || 0), 0);
      const score = Number((baseXi + capXp).toFixed(2));
      const ftStep = stepFn(rollingFt, 0, '');
      rollingFt = ftStep.ftAfter;
      weeks.push({
        wi,
        gw,
        active_chip: '',
        base_xi: Number(baseXi.toFixed(2)),
        autosub_ev: 0,
        bench_points: Number(benchPts.toFixed(2)),
        score,
        score_net: score,
        hits: ftStep.hits,
        bank,
        ft_before: ftStep.ftBefore,
        ft_after: ftStep.ftAfter,
        transfers: [],
        starters,
        bench,
        all_players: normPlayers,
        captain_id: capId,
        vice_id: viceId,
      });
    }

    const totalScore = Number(weeks.reduce((a, w) => a + w.score_net, 0).toFixed(2));
    const decayedObj = Number(weeks.reduce((a, w, idx) => a + w.score_net * Math.pow(0.9, idx), 0).toFixed(2));
    const candidates = Array.isArray(st.playerDb?.players) && st.playerDb.players.length
      ? st.playerDb.players
      : normPlayers;

    st.teamPlanner = {
      _bbInstantPreview: true,
      data: {
        gw: startGw,
        solver_revision: 'vortex-counted-v2',
        paths: [{
          id: 'baseline',
          label: 'Current Team',
          horizon_score: totalScore,
          decayed_objective: decayedObj,
          total_transfers: 0,
          hits: 0,
          weeks,
        }],
        candidates,
      },
      draftKey: typeof tpDraftKey === 'function' ? tpDraftKey() : 'instant',
      selected: 'baseline',
      wi: 0,
      visible: 6,
      manual: {},
      undo: [],
      redo: [],
      q: '',
      pos: 'ALL',
      team: 'ALL',
      replaceOutId: 0,
    };
    if (!st.tpTab) st.tpTab = 'planner';
    if (!st.tpSubTab) st.tpSubTab = 'advisor';
    if (st.overrides && typeof window.optSyncLocalPlayerXmins === 'function') {
      Object.entries(st.overrides).forEach(([pid, xm]) => {
        if (xm != null && xm !== '' && Number.isFinite(Number(xm))) {
          window.optSyncLocalPlayerXmins(Number(pid), Number(xm));
        }
      });
    }
    return true;
  };

  window.vxBbLoadingShell = function (homeMid) {
    const gwBase = Math.max(1, Number(window.state?.gw || 17) + 1);
    const pills = [0, 1, 2, 3].map((i) =>
      `<button type="button" class="tp-gw-pill ${i === 0 ? 'active' : ''}" disabled><span class="tp-gw-lbl">GW ${gwBase + i}</span></button>`
    ).join('');
    const leftTopBox = `<div class="tp-left-topbox">`
      + `<div class="tp-gw-topbar is-bb-no-chips"><div class="tp-gw-navwrap">`
      + `<button type="button" class="tp-gw-arrow" disabled aria-label="Previous Gameweek">‹</button>`
      + `<div class="tp-gw-strip">${pills}</div>`
      + `<button type="button" class="tp-gw-arrow" disabled aria-label="Next Gameweek">›</button>`
      + `</div></div>`
      + `<div class="tp-metrics-bar"><div class="tp-kpis">`
      + `<div class="tp-kpi"><span>GW PTS</span><b>—</b></div><div class="tp-kpi-div"></div>`
      + `<div class="tp-kpi"><span>TOTAL</span><b>—</b></div><div class="tp-kpi-div"></div>`
      + `<div class="tp-kpi"><span>ITB</span><b>—</b></div><div class="tp-kpi-div"></div>`
      + `<div class="tp-kpi"><span>FT</span><b>—</b></div>`
      + `</div><span class="tp-bb-sync-pill">${homeMid ? `SYNCING #${escHtml(homeMid)}` : 'SYNCING SQUAD'}</span></div></div>`;

    const leftBody = `<div class="tp-bb-boot-card">`
      + `<strong>LOADING ${homeMid ? `MANAGER #${escHtml(homeMid)}` : 'OPTIMIZE DASHBOARD'}</strong>`
      + `<p class="tiny">PREPARING PITCH, CANONICAL FDR MATRIX, AND 10-GW INTELLIGENCE ENGINE…</p>`
      + `<div class="tp-bb-boot-bar" aria-hidden="true"></div>`
      + `</div>`;

    const rightTabs = `<div class="tp-right-topbar"><nav class="tp-main-tabs">`
      + `<button type="button" class="active">PLANNER</button><button type="button">PROJECTIONS</button><button type="button">SOLVER</button><button type="button">EDIT</button>`
      + `</nav></div>`;

    const rightBody = `<div class="tp-planner-pane"><div class="tp-card tp-lower-card"><div class="tp-lower-head"><div class="tp-lower-tabs">`
      + `<button type="button" class="active">ADVISOR</button><button type="button">TRANSFERS</button><button type="button">PRICES</button><button type="button">RISK</button>`
      + `</div></div><div class="tp-lower-body"><div class="tp-bb-boot-card"><strong>GATHERING REPO &amp; LIVE FPL SIGNALS…</strong><div class="tp-bb-boot-bar"></div></div></div></div></div>`;

    return `<div class="tpShell tp90 tp-pro-shell"><div class="tp-pro-grid">`
      + `<section class="tp-left-pane">${leftTopBox}<div class="tp-pitch-stage">${leftBody}</div></section>`
      + `<section class="tp-right-pane">${rightTabs}<div class="tp-right-body">${rightBody}</div></section>`
      + `</div></div>`;
  };

  async function fetchJsonSafe(url, opts = undefined) {
    try {
      if (typeof api === 'function') {
        return await api(url, opts);
      }
      const res = await fetch(url, opts);
      if (!res.ok) return null;
      return await res.json();
    } catch (_) {
      return null;
    }
  }

  function sellingPriceTenths(p) {
    if (!p) return 0;
    if (typeof window.optSellingPrice === 'function') return window.optSellingPrice(p);
    const sp = p.selling_price_tenths;
    if (sp != null && sp !== '' && Number.isFinite(Number(sp)) && Number(sp) > 0) {
      return Math.max(1, Math.round(Number(sp)));
    }
    const cur = Number(p.price_tenths ?? p.now_cost ?? 0);
    const buy = p.purchase_price_tenths;
    if (buy != null && buy !== '' && Number.isFinite(Number(buy)) && Number(buy) > 0 && cur > 0) {
      const cI = Math.round(cur);
      const bI = Math.round(Number(buy));
      return cI <= bI ? cI : bI + Math.floor((cI - bI) / 2);
    }
    return Math.max(0, Math.round(cur || 0));
  }

  function rebuildIntelMaps() {
    const bootEls = INTEL.boot?.elements
      || window.state?.raw?.boot?.elements
      || (Array.isArray(window.state?.playerDb?.players) ? window.state.playerDb.players : (Array.isArray(window.state?.playerDb) ? window.state.playerDb : null));
    if (Array.isArray(bootEls) && bootEls.length) {
      const m = new Map();
      for (const e of bootEls) m.set(Number(e.id), e);
      INTEL.bootById = m;
    }
    if (INTEL.prices?.elements) {
      const m = new Map();
      for (const e of INTEL.prices.elements) m.set(Number(e.id), e);
      INTEL.priceById = m;
    }
    const tplPlayers = INTEL.template10k?.players || INTEL.template10k?.elements || [];
    if (Array.isArray(tplPlayers) && tplPlayers.length) {
      const m = new Map();
      for (const row of tplPlayers) {
        const pid = Number(row.id ?? row.element);
        if (pid) m.set(pid, row);
      }
      INTEL.templateById = m;
    }
  }

  window.vxBbRunChipsLab = async function (force = false) {
    const st = window.state;
    const ids = (st?.squad || []).map(p => Math.round(Number(p.id))).filter(n => n > 0);
    if (ids.length !== 15) return null;
    const cfg = st.tpSolverCfg || {};
    const wallet = typeof plannerWallet === 'function' ? plannerWallet() : { ft: 1 };
    const used = window.vxBbUsedChipMap();
    const sig = JSON.stringify([ids, Number(st.bank || 0), cfg.rank_mode || 'balanced', used, st.overrides || {}]);
    if (!force && INTEL.chips && INTEL.chipsSig === sig) return INTEL.chips;
    if (INTEL.chipsLoading) return INTEL.chips;

    INTEL.chipsLoading = true;
    INTEL.chipsSig = sig;
    const sales = {};
    (st.squad || []).forEach(p => {
      sales[p.id] = Math.max(1, sellingPriceTenths(p));
    });
    try {
      const res = await fetchJsonSafe('/api/chips', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        timeout: 60000,
        body: JSON.stringify({
          current_ids: ids,
          bank: Math.max(0, Math.round(Number(st.bank) || 0)),
          horizon: 10,
          xmins_overrides: st.overrides || {},
          used,
          rank_mode: cfg.rank_mode || 'balanced',
          free_transfers: Math.max(1, Number(wallet.ft || 1)),
          sale_prices: sales,
        }),
      });
      if (res && !res.error) {
        INTEL.chips = res;
        safeRenderPlanner();
      }
      return res;
    } finally {
      INTEL.chipsLoading = false;
    }
  };

  window.vxBbFetchIntelligence = async function (force = false) {
    const now = Date.now();
    if (INTEL.loading) return INTEL;
    if (!force && INTEL.loadedAt && now - INTEL.loadedAt < 90000) {
      rebuildIntelMaps();
      return INTEL;
    }
    INTEL.loading = true;
    try {
      const hasBoot = Boolean(
        INTEL.boot?.elements?.length
        || window.state?.raw?.boot?.elements?.length
        || (Array.isArray(window.state?.playerDb?.players) ? window.state.playerDb.players.length : (Array.isArray(window.state?.playerDb) ? window.state.playerDb.length : 0))
      );
      const wantPrices = force || window.state?.tpSubTab === 'prices';
      const [repo, advStats, prices, boot] = await Promise.all([
        INTEL.repo && !force ? Promise.resolve(INTEL.repo) : fetchJsonSafe('/api/optimize-repo-intel'),
        INTEL.advStats && !force ? Promise.resolve(INTEL.advStats) : fetchJsonSafe('/api/player-advanced-stats'),
        (wantPrices && (!INTEL.prices || force)) ? fetchJsonSafe('/api/live-prices') : Promise.resolve(INTEL.prices),
        (!hasBoot && !INTEL.boot) ? fetchJsonSafe('/api/home-bootstrap?compact=1') : Promise.resolve(INTEL.boot),
      ]);
      if (repo) INTEL.repo = repo;
      if (advStats) INTEL.advStats = advStats;
      if (prices) INTEL.prices = prices;
      if (boot) INTEL.boot = boot;
      INTEL.loadedAt = Date.now();
      rebuildIntelMaps();
      safeRenderPlanner();
    } finally {
      INTEL.loading = false;
    }
    return INTEL;
  };

  window.vxBbEnsureTabIntel = function (tab, subTab) {
    if (tab === 'planner' && subTab === 'prices' && !INTEL.prices && !INTEL._pricesFetching) {
      INTEL._pricesFetching = true;
      fetchJsonSafe('/api/live-prices').then((pr) => {
        if (pr) {
          INTEL.prices = pr;
          rebuildIntelMaps();
          safeRenderPlanner();
        }
      }).finally(() => { INTEL._pricesFetching = false; });
    } else if (tab === 'planner' && subTab === 'risk' && !INTEL.template10k && !window.state?.teamPlanner?.data?.eo_map && !INTEL._tplFetching) {
      INTEL._tplFetching = true;
      fetchJsonSafe('/api/rivals/template-team/10000').then((tpl) => {
        if (tpl) {
          INTEL.template10k = tpl;
          rebuildIntelMaps();
          safeRenderPlanner();
        }
      }).finally(() => { INTEL._tplFetching = false; });
    }
  };

  function getAdvPlayer(pid) {
    return INTEL.advStats?.players?.[String(pid)] || null;
  }

  function getBootPlayer(pid) {
    if (!INTEL.bootById) rebuildIntelMaps();
    return INTEL.bootById?.get(Number(pid)) || null;
  }

  function getPricePlayer(pid) {
    if (!INTEL.priceById && INTEL.prices?.elements) rebuildIntelMaps();
    return INTEL.priceById?.get(Number(pid)) || null;
  }

  function getTop10kEo(pid, p) {
    if (!INTEL.templateById && INTEL.template10k) rebuildIntelMaps();
    const t = INTEL.templateById?.get(Number(pid));
    if (t && (t.template_eo_pct != null || t.template_own_pct != null || t.eo != null || t.ownership != null)) {
      return Number(t.template_eo_pct ?? t.template_own_pct ?? t.eo ?? t.ownership);
    }
    const serverEo = window.state?.teamPlanner?.data?.eo_map?.[String(pid)];
    if (serverEo != null) return Number(serverEo);
    return Number(p?.selected_by_percent || 0);
  }

  function computePlayerEdgeScore(p, wiStart = 0, horizon = 5) {
    const wks = p.weeks || [];
    let xpSum = 0;
    let fdrSum = 0;
    let fdrCnt = 0;
    for (let i = wiStart; i < Math.min(wks.length, wiStart + horizon); i++) {
      const w = wks[i];
      if (!w) continue;
      xpSum += Number(w.xpts || 0) * Math.pow(0.94, i - wiStart);
      for (const f of (w.fixtures || [])) {
        if (f?.fdr != null) {
          fdrSum += Number(f.fdr);
          fdrCnt++;
        }
      }
    }
    const adv = getAdvPlayer(p.id);
    const boot = getBootPlayer(p.id);
    const price = getPricePlayer(p.id);

    const mins90 = adv?.mins ? Math.max(1, adv.mins / 90) : 0;
    const xgDiff = adv ? (Number(adv.xg || 0) - Number(adv.goals || 0)) : 0;
    const xgDueBonus = mins90 >= 4 && xgDiff > 0 ? Math.min(1.8, xgDiff * 0.45) : 0;
    const defcon90 = adv && mins90 >= 4
      ? ((Number(adv.clearances || 0) + Number(adv.ints || 0) + Number(adv.blocks || 0) + Number(adv.tackles_won || 0)) / mins90)
      : 0;
    const defBonus = (+p.element_type === 2 || +p.element_type === 3) && defcon90 >= 7 ? Math.min(1.2, (defcon90 - 6) * 0.14) : 0;
    const gkBonus = +p.element_type === 1 && adv ? Math.max(-0.8, Math.min(1.2, Number(adv.goals_prevented || 0) * 0.18)) : 0;
    const penBonus = Number(boot?.penalties_order) === 1 ? 0.9 : 0;
    const hrVel = Number(price?.hourly_change || 0);
    const projPct = Number(price?.projected_percent ?? price?.price_change_percent ?? 0);
    const priceEdge = projPct >= 75 ? 0.35 : (projPct <= -75 ? -0.35 : 0) + Math.max(-0.25, Math.min(0.25, hrVel * 0.08));

    let availSum = 0;
    let availN = 0;
    let hasBackendAvail = false;
    for (let k = wiStart; k < Math.min(wks.length, wiStart + horizon); k++) {
      const wk = wks[k] || {};
      if (wk.availability_factor != null && Number.isFinite(Number(wk.availability_factor))) {
        hasBackendAvail = true;
      }
      const wkAf = wk.availability_factor != null
        ? Number(wk.availability_factor)
        : (wk.xmins != null ? Math.min(1.0, Math.max(0.0, Number(wk.xmins) / 75.0)) : null);
      if (wkAf != null && Number.isFinite(wkAf)) {
        availSum += wkAf;
        availN++;
      }
    }
    const xm = Number((wks[wiStart] && wks[wiStart].xmins != null) ? wks[wiStart].xmins : (p.xmins ?? 80));
    const availFactor = availN > 0
      ? Math.max(0.05, availSum / availN)
      : (p.status && p.status !== 'a' ? (xm >= 50 ? 0.65 : 0.15) : (xm >= 75 ? 1.0 : Math.max(0.45, xm / 80)));
    // Backend project_window already scales w.xpts by per-GW availability_factor; do not double-scale xpSum.
    const xpAvailAdj = hasBackendAvail ? 1.0 : availFactor;
    const score = xpSum * xpAvailAdj + xgDueBonus + defBonus + gkBonus + penBonus + priceEdge;

    return {
      xpSum,
      score,
      avgFdr: fdrCnt ? fdrSum / fdrCnt : 3.0,
      xgDiff,
      defcon90,
      isPen1: Number(boot?.penalties_order) === 1,
      epNext: boot?.ep_next != null ? Number(boot.ep_next) : null,
      projPct,
      hrVel,
      adv,
      boot,
      price,
    };
  }

  function findBestImmediateTransfer(eff, t) {
    if (!eff) return null;
    const wi = t?.wi || 0;
    const sq = eff.all_players || [];
    const sqIds = new Set(sq.map(p => Number(p.id)));
    const bank = Number(eff.bank || 0);
    const cands = t?.data?.candidates || [];
    if (!cands.length || sq.length !== 15) return null;

    const clubCounts = new Map();
    for (const p of sq) {
      const tid = Number(p.team_id || p.team || 0);
      clubCounts.set(tid, (clubCounts.get(tid) || 0) + 1);
    }

    const outScored = sq.map(p => ({ p, m: computePlayerEdgeScore(p, wi, 5) }))
      .sort((a, b) => a.m.score - b.m.score)
      .slice(0, 6);

    const candScored = cands
      .filter(p => !sqIds.has(Number(p.id)) && Number(p.xmins ?? 75) >= 60 && (!p.status || p.status === 'a'))
      .map(p => ({ p, m: computePlayerEdgeScore(p, wi, 5) }))
      .sort((a, b) => b.m.score - a.m.score)
      .slice(0, 45);

    let best = null;
    for (const outIt of outScored) {
      const outP = outIt.p;
      const outTid = Number(outP.team_id || outP.team || 0);
      const sellVal = sellingPriceTenths(outP);
      const maxSpend = bank + sellVal;
      for (const inIt of candScored) {
        const inP = inIt.p;
        if (Number(inP.element_type) !== Number(outP.element_type)) continue;
        if (Number(inP.price_tenths || 0) > maxSpend) continue;
        const inTid = Number(inP.team_id || inP.team || 0);
        const curClubCnt = (clubCounts.get(inTid) || 0) - (inTid === outTid ? 1 : 0);
        if (curClubCnt >= 3) continue;

        const gainXp = Number((inIt.m.xpSum - outIt.m.xpSum).toFixed(2));
        const edgeGain = Number((inIt.m.score - outIt.m.score).toFixed(2));
        if (!best || edgeGain > best.edgeGain) {
          best = {
            outP,
            inP,
            outMeta: outIt.m,
            inMeta: inIt.m,
            gainXp,
            edgeGain,
            newBank: maxSpend - Number(inP.price_tenths || 0),
          };
        }
      }
    }
    return best;
  }

  function buildReasoningTags(move) {
    if (!move) return [];
    const tags = [];
    if (move.gainXp >= 0.5) tags.push(`+${move.gainXp.toFixed(1)} 5-GW xPts`);
    if (move.inMeta.avgFdr + 0.35 < move.outMeta.avgFdr) {
      tags.push(`FDR ${move.outMeta.avgFdr.toFixed(1)}→${move.inMeta.avgFdr.toFixed(1)}`);
    }
    if (move.inMeta.isPen1) tags.push('Penalty Taker');
    if (move.inMeta.xgDiff >= 1.2) tags.push(`+${move.inMeta.xgDiff.toFixed(1)} xG Due`);
    if (move.inMeta.defcon90 >= 9) tags.push(`${move.inMeta.defcon90.toFixed(0)} DefCon/90`);
    if (move.inMeta.projPct >= 75) tags.push('Price Rise Alert');
    if (move.outMeta.projPct <= -75) tags.push('Avoid Out Price Drop');
    if (move.outP.status && move.outP.status !== 'a') tags.push('Replaces Flagged Player');
    return tags.slice(0, 4);
  }

  window.vxBbApplyBestMove = function () {
    const st = window.state;
    const t = st?.teamPlanner;
    const eff = typeof window.tpEffective === 'function' ? window.tpEffective() : null;
    if (!t || !eff) return;

    const best = findBestImmediateTransfer(eff, t);
    if (!best) {
      if (typeof toast === 'function') toast('NO HIGHER-VALUE SINGLE MOVE FOUND — HOLD FT');
      return;
    }

    if (typeof tpSaveHistory === 'function') tpSaveHistory();
    const p = typeof window.tpPath === 'function' ? window.tpPath() : null;
    if (!p) return;
    const wi = t.wi || 0;
    const key = `${p.id}:${wi}`;

    const clonePlayer = (src) => JSON.parse(JSON.stringify(src));
    const all = (eff.all_players || []).map(pl => (+pl.id === +best.outP.id ? clonePlayer(best.inP) : clonePlayer(pl)));
    const starters = (eff.starters || []).map(pl => (+pl.id === +best.outP.id ? +best.inP.id : +pl.id));
    const bench = (eff.bench || []).map(pl => (+pl.id === +best.outP.id ? +best.inP.id : +pl.id));
    let capId = +eff.captain_id;
    let viceId = +eff.vice_id;
    if (capId === +best.outP.id) capId = +best.inP.id;
    if (viceId === +best.outP.id) viceId = +best.inP.id;

    const prevTransfers = Array.isArray(eff.transfers) ? [...eff.transfers] : [];
    prevTransfers.push({
      out_id: +best.outP.id,
      out: best.outP.name,
      in_id: +best.inP.id,
      in: best.inP.name,
    });
    const ftBef = Math.max(0, Number(eff.ft_before ?? 1));
    const ftStep = typeof window.tpStepFT === 'function'
      ? window.tpStepFT(ftBef, prevTransfers.length, eff.active_chip || '')
      : {
          ftBefore: ftBef,
          hits: Math.max(0, prevTransfers.length - ftBef),
          ftAfter: Math.min(5, Math.max(0, ftBef - prevTransfers.length) + 1),
        };

    if (!t.manual) t.manual = {};
    t.manual[key] = {
      players: all,
      starters,
      bench,
      captain_id: capId,
      vice_id: viceId,
      bank: best.newBank,
      transfers: prevTransfers,
      hits: ftStep.hits,
      ft_before: ftStep.ftBefore,
      ft_after: ftStep.ftAfter,
      active_chip: eff.active_chip || '',
    };
    if (typeof tpSave === 'function') tpSave();
    if (typeof toast === 'function') toast(`APPLIED ${best.outP.name} → ${best.inP.name}`);
    safeRenderPlanner();
  };

  window.vxBbSetCaptain = function (capId, viceId) {
    const st = window.state;
    const t = st?.teamPlanner;
    const eff = typeof window.tpEffective === 'function' ? window.tpEffective() : null;
    const p = typeof window.tpPath === 'function' ? window.tpPath() : null;
    if (!t || !eff || !p) return;

    if (typeof tpSaveHistory === 'function') tpSaveHistory();
    const wi = t.wi || 0;
    const key = `${p.id}:${wi}`;
    const starters = (eff.starters || []).map(pl => +pl.id);
    const bench = (eff.bench || []).map(pl => +pl.id);
    const cId = Number(capId);
    const vId = Number(viceId) !== cId ? Number(viceId) : (starters.find(id => id !== cId) || Number(eff.vice_id));
    if (!t.manual) t.manual = {};
    const curM = t.manual[key] || {};
    t.manual[key] = {
      ...curM,
      players: curM.players || eff.all_players,
      starters: curM.starters || starters,
      bench: curM.bench || bench,
      captain_id: cId,
      vice_id: vId,
      bank: curM.bank ?? eff.bank,
      transfers: curM.transfers ?? eff.transfers,
      hits: curM.hits ?? eff.hits,
      ft_before: curM.ft_before ?? eff.ft_before,
    };
    if (typeof tpSave === 'function') tpSave();
    if (typeof toast === 'function') toast('UPDATED CAPTAIN & VICE ON PITCH');
    safeRenderPlanner();
  };

  window.vxBbQuickAssignChip = function (code, gw) {
    const g = Number(gw) || 0;
    const half = getHalfForGw(g);
    if (typeof window.tpOptSetChip === 'function') {
      window.tpOptSetChip(code, g, half);
    }
    if (typeof toast === 'function') toast(`${chipBaseCode(code)} SCHEDULED FOR GW${g}`);
  };

  window.vxBbToggleAutoChips = function (enabled) {
    const o = window.state?.tpOpt;
    if (!o) return;
    o.autoChips = !!enabled;
    if (o.autoChips) o.chipPlan = {};
    try { localStorage.setItem('vortex_opt_chip_plan_v1', JSON.stringify(o.chipPlan || {})); } catch (_) {}
    safeRenderPlanner();
  };

  window.vxBbRenderSolverChips = function (gws, _sq) {
    if (!INTEL.chips && !INTEL.chipsLoading && (window.state?.squad || []).length === 15) {
      window.vxBbRunChipsLab(false);
    }
    const o = window.state?.tpOpt || {};
    const chipPlan = o.chipPlan || {};
    const usedMap = window.vxBbUsedChipMap();
    const horizonWks = (gws || []).slice(0, 10);
    const h1Wks = horizonWks.filter(w => getHalfForGw(w.gw) === 1);
    const h2Wks = horizonWks.filter(w => getHalfForGw(w.gw) === 2);
    const dl19 = getGw19DeadlineLabel();
    const chipsData = INTEL.chips;

    const assignedForHalf = (code, half) => {
      for (const [k, v] of Object.entries(chipPlan)) {
        if (chipBaseCode(k) === code && Number(v) > 0 && getHalfForGw(v) === half) return Number(v);
      }
      return 0;
    };

    const getBestRec = (code) => {
      if (!chipsData) return null;
      const joint = (chipsData.joint_sequence?.chip_events || []).find(e => chipBaseCode(e.chip) === code);
      if (joint) return { gw: Number(joint.gw), gain: Number(joint.gain || 0), source: 'JOINT DP+MILP' };
      const arr = chipsData[code.toLowerCase()];
      if (Array.isArray(arr) && arr.length && Number(arr[0].gain) > 0) {
        return { gw: Number(arr[0].gw), gain: Number(arr[0].gain || 0), source: 'BEST WINDOW' };
      }
      return null;
    };

    const renderOpts = (code, wks, selectedGw) => wks.map(w => {
      const blk = getChipBlockedReason(code, w.gw, usedMap, chipPlan);
      return `<option value="${w.gw}" ${blk ? 'disabled' : ''} ${selectedGw === +w.gw ? 'selected' : ''}>GW ${w.gw}${blk ? ` · ${escHtml(blk)}` : ''}</option>`;
    }).join('');

    const cards = ['WC', 'FH', 'BB', 'TC'].map((code) => {
      const a1 = assignedForHalf(code, 1);
      const a2 = assignedForHalf(code, 2);
      const u1 = (usedMap[code] || []).find(g => g <= 19);
      const u2 = (usedMap[code] || []).find(g => g >= 20);
      const rec = getBestRec(code);
      const allUsedInHorizon = (h1Wks.length ? !!u1 : true) && (h2Wks.length ? !!u2 : true);
      const anyActive = Boolean(a1 || a2);

      const statusBits = [];
      if (h1Wks.length) {
        if (u1) statusBits.push(`1st used GW${u1}`);
        else if (a1) statusBits.push(`1st GW${a1} (expires GW19)`);
        else statusBits.push('1st avail · expires GW19');
      }
      if (h2Wks.length) {
        if (u2) statusBits.push(`2nd used GW${u2}`);
        else if (a2) statusBits.push(`2nd GW${a2} (GW20+ set)`);
        else statusBits.push('GW20+ fresh');
      }
      const statusTxt = statusBits.join(' · ') || 'Available';

      let selectHtml = '';
      if (h1Wks.length && h2Wks.length) {
        selectHtml = `<div class="tp-sc-sels">`
          + `<select class="input tp-chip-sel" aria-label="${CHIP_LABELS[code]} first half (expires GW19)" ${u1 ? 'disabled' : ''} onchange="tpOptSetChip('${code}',this.value,1)">`
          + `<option value="0" ${a1 === 0 ? 'selected' : ''}>${u1 ? `1st: Used GW${u1}` : '1st (≤GW19): Off'}</option>`
          + renderOpts(code, h1Wks, a1)
          + `</select>`
          + `<select class="input tp-chip-sel" aria-label="${CHIP_LABELS[code]} second half (GW20+ fresh set)" ${u2 ? 'disabled' : ''} onchange="tpOptSetChip('${code}',this.value,2)">`
          + `<option value="0" ${a2 === 0 ? 'selected' : ''}>${u2 ? `2nd: Used GW${u2}` : '2nd (GW20+): Off'}</option>`
          + renderOpts(code, h2Wks, a2)
          + `</select>`
          + `</div>`;
      } else {
        const onlyWks = h1Wks.length ? h1Wks : h2Wks;
        const half = h1Wks.length ? 1 : 2;
        const u = half === 1 ? u1 : u2;
        const a = half === 1 ? a1 : a2;
        selectHtml = `<select class="input tp-chip-sel" aria-label="${CHIP_LABELS[code]} gameweek" ${u ? 'disabled' : ''} onchange="tpOptSetChip('${code}',this.value,${half})">`
          + `<option value="0" ${a === 0 ? 'selected' : ''}>${u ? `Used GW${u}` : 'Off'}</option>`
          + renderOpts(code, onlyWks, a)
          + `</select>`;
      }

      const recBlocked = rec ? getChipBlockedReason(code, rec.gw, usedMap, chipPlan) : '';
      return `<div class="tp-sc-card ${anyActive ? 'is-active' : ''} ${allUsedInHorizon ? 'is-used' : ''}">`
        + `<div class="tp-sc-top">`
        + `<div class="tp-sc-id"><span class="tp-sc-badge">${code}</span><div class="tp-sc-title"><b>${CHIP_LABELS[code]}</b><small>${escHtml(statusTxt)}</small></div></div>`
        + selectHtml
        + `</div>`
        + `<div class="tp-sc-rec">`
        + (allUsedInHorizon
          ? `<span>Unavailable in visible GWs</span><span>${u1 ? `GW${u1}` : ''}${u2 ? ` GW${u2}` : ''}</span>`
          : (rec && !recBlocked
            ? `<span>${rec.source}: <b>GW${rec.gw} (+${rec.gain.toFixed(1)} xP)</b></span><button type="button" class="tp-btn-xs" onclick="vxBbQuickAssignChip('${code}',${rec.gw})">Assign</button>`
            : `<span>${INTEL.chipsLoading ? 'Calculating optimal GW…' : (h2Wks.length ? `GW20+ fresh set active (1st expires GW19 · ${escHtml(dl19)})` : `Expires GW19 (${escHtml(dl19)})`)}</span><span>—</span>`))
        + `</div>`
        + `</div>`;
    }).join('');

    const js = chipsData?.joint_sequence;
    const summaryLine = js && !js.error && js.chip_events?.length
      ? `Optimal Chip Sequence: ${js.chip_events.map(e => `${e.chip} GW${e.gw} (+${Number(e.gain || 0).toFixed(1)})`).join(' · ')} (${Number(js.total_score || 0).toFixed(1)} xPts)`
      : `First chip set expires GW19 (${dl19}); fresh set of 4 unlocks from GW20.`;

    return `<div class="tp-solver-subbody tp-solver-chips-box">`
      + `<div class="tp-solver-chips-head">`
      + `<div class="tiny">${escHtml(summaryLine)}</div>`
      + `<div class="tp-solver-chips-tools">`
      + `<label class="tp-chip-auto-lbl ${o.autoChips ? 'is-on' : ''}"><input type="checkbox" ${o.autoChips ? 'checked' : ''} onchange="vxBbToggleAutoChips(this.checked)"> Auto-Optimal Chips</label>`
      + `<button type="button" class="tp-btn-xs" onclick="vxBbRunChipsLab(true)">${INTEL.chipsLoading ? 'Analyzing…' : 'Analyze Timing'}</button>`
      + `<button type="button" class="tp-btn-xs" onclick="tpOptClearChips()">Clear All</button>`
      + `</div></div>`
      + `<div class="tp-solver-chip-cards">${cards}</div>`
      + `</div>`;
  };

  window.vxBbRenderAdvisor = function (_activeEntry) {
    if (!INTEL.loadedAt && !INTEL.loading) {
      window.vxBbFetchIntelligence(false);
    }

    const st = window.state;
    const t = st?.teamPlanner;
    const eff = typeof window.tpEffective === 'function' ? window.tpEffective() : null;
    const data = t?.data;
    if (!t || !eff) {
      return `<div class="tp-bb-boot-card"><strong>WAITING FOR 15-PLAYER SQUAD…</strong></div>`;
    }

    const wi = t.wi || 0;
    const dec = data?.decision || null;
    const recPath = data?.paths?.find(p => p.id === data.recommended_path_id) || null;
    const bestImmediate = findBestImmediateTransfer(eff, t);
    const ft = Math.max(0, Number(eff.ft_before ?? 1));
    const curGw = Number(eff.gw || 1);

    // 1. Primary Action Hero
    let verdictTag = 'ADVISORY ENGINE';
    let verdictCls = '';
    let heroTitle = '';
    let heroSub = '';
    let canApplyImmediate = false;

    if (dec && recPath && recPath.weeks?.[0]) {
      const w0 = recPath.weeks[0];
      const moves = w0.transfers || [];
      const hmc = recPath.horizon_mc || null;
      if (w0.active_chip) {
        verdictTag = `${w0.active_chip} WINDOW`;
        heroTitle = `GW${w0.gw}: ACTIVATE ${CHIP_LABELS[w0.active_chip] || w0.active_chip}${moves.length ? ` · ${moves.map(m => `${m.out} → ${m.in}`).join(', ')}` : ''}`;
      } else if (dec.verdict === 'ROLL' || !moves.length) {
        verdictTag = 'ROLL FT';
        verdictCls = 'is-roll';
        heroTitle = `GW${w0.gw}: ROLL FREE TRANSFER (${dec.ft_before} → ${dec.ft_after} FT)`;
      } else {
        verdictTag = dec.opening_hit_cost ? `TAKE -${dec.opening_hit_cost} HIT` : 'BEST TRANSFER';
        verdictCls = dec.opening_hit_cost ? 'is-hit' : '';
        heroTitle = `GW${w0.gw}: ${moves.map(m => `${m.out} → ${m.in}`).join(' · ')}`;
      }
      const bits = [];
      if (dec.net_points_vs_roll != null) bits.push(`${dec.net_points_vs_roll >= 0 ? '+' : ''}${Number(dec.net_points_vs_roll).toFixed(2)} NET XPTS VS ROLL`);
      if (hmc?.p_beats_roll != null) bits.push(`${Math.round(hmc.p_beats_roll * 100)}% MC WIN RATE`);
      if (hmc?.p10 != null && hmc?.p90 != null) bits.push(`10-GW RANGE ${Math.round(hmc.p10)}–${Math.round(hmc.p90)}${recPath.horizon_std != null ? ` (±${Number(recPath.horizon_std).toFixed(1)})` : ''}`);
      heroSub = bits.join(' · ') || '10-GW BOUNDED STOCHASTIC EV SEARCH';
    } else if (bestImmediate) {
      const rollBetter = ft < 5 && ((ft === 0 && bestImmediate.gainXp < 5.0) || (ft >= 1 && bestImmediate.gainXp < 1.3 && (!bestImmediate.outP.status || bestImmediate.outP.status === 'a')));
      if (rollBetter) {
        verdictTag = 'HOLD / ROLL';
        verdictCls = 'is-roll';
        heroTitle = `GW${curGw}: ROLL FT (${ft} → ${Math.min(5, ft + 1)} FT) · TOP UPGRADE ${bestImmediate.outP.name} → ${bestImmediate.inP.name} (+${bestImmediate.gainXp.toFixed(1)} 5-GW XP)`;
        heroSub = `Top player projection difference: +${bestImmediate.gainXp.toFixed(1)} over 5 GWs; not team gain. Run solver to compare lineups, hits and roll value.`;
      } else {
        verdictTag = ft === 0 ? 'POSSIBLE -4 MOVE' : 'PLAYER xPTS LEAD';
        verdictCls = ft === 0 ? 'is-hit' : '';
        heroTitle = `GW${curGw}: ${bestImmediate.outP.name} → ${bestImmediate.inP.name} (+${bestImmediate.gainXp.toFixed(1)} 5-GW XP)`;
        const tags = buildReasoningTags(bestImmediate);
        heroSub = `${tags.join(' · ')} · Leaves £${fmtMoney(bestImmediate.newBank)} ITB · Individual 5-GW difference, not team gain. Run solver for lineup and hit effects.`;
        canApplyImmediate = true;
      }
    } else {
      verdictTag = 'HOLD SQUAD';
      verdictCls = 'is-roll';
      heroTitle = `GW${curGw}: STRONG XI — SAVE FREE TRANSFER`;
      heroSub = `Run full 10-GW EV Solver to explore multi-transfer routes and chip windows.`;
    }

    const decPaths = dec?.paths_evaluated ?? recPath?.paths_evaluated;
    const decTime = dec?.wall_time_s ?? recPath?.wall_time_s;
    const searchStatusTxt = dec
      ? `${dec.bounded_search === false ? 'Exact' : 'Bounded search'}${decPaths ? ` · ${Number(decPaths).toLocaleString()} paths` : ''}${decTime != null ? ` · ${Number(decTime).toFixed(2)}s` : ''}`
      : '';
    const timeoutTagHtml = dec?.timed_out
      ? `<span class="tp-avail-flag is-doubt" title="Solver hit wall-clock budget and returned the best incumbent">TIME CAP · BEST INCUMBENT</span>`
      : '';

    const heroHtml = `<div class="tp-bb-hero">`
      + `<div class="tp-bb-hero-main">`
      + `<div class="tp-bb-verdict-row"><span class="tp-bb-verdict-tag ${verdictCls}">${escHtml(verdictTag)}</span>${t._bbInstantPreview ? `<span class="tp-bb-sync-pill">HYDRATING 10-GW SERVER TREE…</span>` : ''}${timeoutTagHtml}${searchStatusTxt ? `<span class="tp-search-honesty">${escHtml(searchStatusTxt)}</span>` : ''}</div>`
      + `<h4>${escHtml(heroTitle)}</h4>`
      + `<div class="tp-bb-hero-sub">${escHtml(heroSub)}</div>`
      + `</div>`
      + `<div class="tp-bb-hero-actions">`
      + (canApplyImmediate ? `<button type="button" class="tp-bb-act-btn" onclick="vxBbApplyBestMove()">PREVIEW MOVE</button>` : '')
      + `<button type="button" class="btn primary" onclick="tpRunCustomSolver()">RUN FULL 10-GW SOLVE</button>`
      + `</div></div>`;

    // 2. Captain & Vice Intelligence
    const capCands = (eff.starters || []).map(p => {
      const wXp = Number(p.weeks?.[wi]?.xpts || 0);
      const boot = getBootPlayer(p.id);
      const epNext = boot?.ep_next != null ? Number(boot.ep_next) : wXp;
      const consensus = wXp * 0.72 + epNext * 0.28;
      const eo = getTop10kEo(p.id, p);
      const isPen = Number(boot?.penalties_order) === 1;
      const fs = p.weeks?.[wi]?.fixtures || [];
      const opp = fs.length ? `${fs[0].opp_short} (${fs[0].home ? 'H' : 'A'})` : 'BGW';
      return { p, wXp, epNext, consensus, eo, isPen, opp };
    }).sort((a, b) => b.consensus - a.consensus);

    const c1 = capCands[0];
    const c2 = capCands[1];
    const capMatches = c1 && +eff.captain_id === +c1.p.id;
    const capHtml = `<div class="tp-bb-box">`
      + `<div class="tp-bb-box-head"><h5>CAPTAIN &amp; VICE PICKS (GW${curGw})</h5>`
      + (c1 && !capMatches ? `<button type="button" class="tp-btn-xs" onclick="vxBbSetCaptain(${c1.p.id},${c2?.p?.id || c1.p.id})">SET C/V</button>` : `<span>${capMatches ? '✓ ACTIVE' : 'TOP 2'}</span>`)
      + `</div>`
      + [c1, c2].filter(Boolean).map((it, idx) =>
        `<button type="button" class="tp-bb-row" onclick="mpProfile(${it.p.id},'optimization')">`
        + `<div class="tp-bb-row-l">${imgTagSafe(it.p)}<div class="tp-bb-row-meta"><b>${idx === 0 ? 'C' : 'V'} · ${escHtml(it.p.name)}${it.isPen ? ' · PEN' : ''}</b><small>${escHtml(it.p.team_short)} · ${escHtml(it.opp)} · EO ${Math.round(it.eo)}%</small></div></div>`
        + `<div class="tp-bb-row-r"><b>${it.wXp.toFixed(1)} xP</b><small>FPL ${it.epNext.toFixed(1)}</small></div>`
        + `</button>`
      ).join('')
      + `</div>`;

    // 3. Squad Price & Availability Alerts (per-GW horizon aware + manual xMins)
    const sqAlerts = (eff.all_players || []).map(p => {
      const pr = getPricePlayer(p.id);
      const boot = getBootPlayer(p.id);
      const wk = (p.weeks || [])[wi] || {};
      const curXm = Number(wk.xmins ?? p.xmins ?? 80);
      const ovVal = state.overrides && state.overrides[String(p.id)] != null ? Number(state.overrides[String(p.id)]) : null;
      const pct = Number(pr?.projected_percent ?? pr?.price_change_percent ?? p.price_pressure?.score ?? 0);
      const chance = boot?.chance_of_playing_next_round ?? p.chance;
      const af = wk.availability_factor != null ? Number(wk.availability_factor) : null;
      const isFlagged = ovVal != null || (p.status && p.status !== 'a') || (chance != null && Number(chance) < 100) || (af != null && af < 0.85) || curXm < 60;
      const isFalling = pct <= -50 || Number(pr?.hourly_change || 0) <= -2.0;
      const isRising = pct >= 65;
      const retGw = p.availability?.expected_return_gw;
      const retNote = ovVal != null
        ? `Manual ${ovVal}' xMins override across GW+1..+10`
        : (retGw ? `Est. return GW${retGw}${boot?.news || p.news ? ' · ' + (boot?.news || p.news) : ''}` : (boot?.news || pr?.news || p.news || ''));
      const urgency = (ovVal != null ? 130 : (isFlagged ? 120 : 0)) + (isFalling ? Math.abs(pct) : 0) + (isRising ? pct * 0.6 : 0);
      return { p, pct, chance, curXm, ovVal, retGw, retNote, isFlagged, isFalling, isRising, urgency };
    }).filter(x => x.urgency > 25).sort((a, b) => b.urgency - a.urgency).slice(0, 3);

    const alertsHtml = `<div class="tp-bb-box">`
      + `<div class="tp-bb-box-head"><h5>LIVE SQUAD FLAGS &amp; PRICES</h5><span>${sqAlerts.length ? `${sqAlerts.length} WATCH` : 'ALL CLEAR'}</span></div>`
      + (sqAlerts.length
        ? sqAlerts.map(a =>
          `<button type="button" class="tp-bb-row" onclick="${a.isFlagged ? `tpOptOpenXmins(${a.p.id})` : `mpProfile(${a.p.id},'optimization')`}" title="${a.isFlagged ? 'Click to adjust xMins override' : 'Inspect price trend'}">`
          + `<div class="tp-bb-row-l">${imgTagSafe(a.p)}<div class="tp-bb-row-meta"><b>${escHtml(a.p.name)}</b><small>${escHtml(a.retNote || (a.isFalling ? 'Net sells pushing price down' : (a.isRising ? 'High transfer-in momentum' : `Est. ${Math.round(a.curXm)}'`)))}</small></div></div>`
          + `<div class="tp-bb-row-r ${a.isFlagged || a.isFalling ? 'is-warn' : ''}"><b>${a.ovVal != null ? `${a.ovVal}'*` : (a.isFlagged ? (a.chance != null ? `${a.chance}%` : 'FLAG') : `${a.pct >= 0 ? '+' : ''}${Math.round(a.pct)}%`)}</b><small>${a.isFalling ? 'PRICE DROP' : (a.isRising ? 'RISING' : `${Math.round(a.curXm)} MIN`)}</small></div>`
          + `</button>`
        ).join('')
        : `<p class="tiny">All 15 squad players healthy with low imminent price-drop exposure.</p>`)
      + `</div>`;

    // 4. Repo Advanced Stats & Transfer Targets
    const sqSet = new Set((eff.all_players || []).map(p => Number(p.id)));
    const topTargets = (data?.candidates || [])
      .filter(p => !sqSet.has(Number(p.id)) && (!p.status || p.status === 'a') && Number(p.xmins ?? 75) >= 65)
      .map(p => ({ p, m: computePlayerEdgeScore(p, wi, 5) }))
      .sort((a, b) => b.m.score - a.m.score)
      .slice(0, 3);

    const targetsHtml = `<div class="tp-bb-box">`
      + `<div class="tp-bb-box-head"><h5>REPO xG &amp; DEFCON TARGETS</h5><span>GW1–${INTEL.advStats?.max_gw || 16} + 5-GW FDR</span></div>`
      + topTargets.map(({ p, m }) => {
        const subStats = [];
        if (m.adv) {
          if (+p.element_type === 1) subStats.push(`GP ${Number(m.adv.goals_prevented || 0).toFixed(1)}`);
          else if (+p.element_type === 2 && m.defcon90 >= 6) subStats.push(`${m.defcon90.toFixed(1)} DC/90`);
          else if (m.xgDiff > 0.4) subStats.push(`+${m.xgDiff.toFixed(1)} xG due`);
          else subStats.push(`${Number(m.adv.xg || 0).toFixed(1)} xG`);
        }
        if (m.isPen1) subStats.push('PEN');
        subStats.push(`FDR ${m.avgFdr.toFixed(1)}`);
        return `<button type="button" class="tp-bb-row" onclick="mpProfile(${p.id},'optimization')">`
          + `<div class="tp-bb-row-l">${imgTagSafe(p)}<div class="tp-bb-row-meta"><b>${escHtml(p.name)} · ${fmtMoney(p.price_tenths)}</b><small>${escHtml(p.team_short)} · ${p.position} · ${escHtml(subStats.join(' · '))}</small></div></div>`
          + `<div class="tp-bb-row-r"><b>${m.xpSum.toFixed(1)} xP</b><small>${m.projPct >= 60 ? 'RISING' : `EO ${Math.round(getTop10kEo(p.id, p))}%`}</small></div>`
          + `</button>`;
      }).join('')
      + `</div>`;

    // 5. Joint Chip Timing Advisor
    const js = INTEL.chips?.joint_sequence;
    const chipRows = (js?.chip_events?.length ? js.chip_events : (INTEL.chips?.roadmap || [])).slice(0, 3);
    const chipsHtml = `<div class="tp-bb-box">`
      + `<div class="tp-bb-box-head"><h5>JOINT DP+MILP CHIP ADVISOR</h5><button type="button" class="tp-btn-xs" onclick="state.tpOpt.solverTab='chips';tpSetTab('solver')">CHIPS →</button></div>`
      + (chipRows.length
        ? chipRows.map(ev =>
          `<button type="button" class="tp-bb-row" onclick="state.tpOpt.solverTab='chips';tpSetTab('solver')">`
          + `<div class="tp-bb-row-l"><span class="tp-sc-badge">${escHtml(ev.chip)}</span><div class="tp-bb-row-meta"><b>${escHtml(CHIP_LABELS[ev.chip] || ev.chip)} · GW${ev.gw}</b><small>Click to schedule or configure in Solver</small></div></div>`
          + `<div class="tp-bb-row-r"><b>+${Number(ev.gain || 0).toFixed(1)} xP</b><small>OPTIMAL</small></div>`
          + `</button>`
        ).join('')
        : `<p class="tiny">${INTEL.chipsLoading ? 'Solving optimal 10-GW BB/TC/FH/WC roadmap…' : 'Open Solver → Chips to schedule or auto-optimize chips.'}</p>`)
      + `</div>`;

    const acc = INTEL.repo?.accuracy || [];
    const latestAcc = acc[acc.length - 1];
    const maeTxt = latestAcc?.vortex_mae != null ? `GW${latestAcc.gw} MAE ${Number(latestAcc.vortex_mae).toFixed(2)}` : 'VORTEX Canonical xP';
    const updTxt = INTEL.repo?.repo_updated_utc ? `Repo updated ${INTEL.repo.repo_updated_utc}` : 'Live repo projections';

    return `<div class="tp-bb-advisor">`
      + heroHtml
      + `<div class="tp-bb-grid">${capHtml}${targetsHtml}${alertsHtml}${chipsHtml}</div>`
      + `<details class="tp-details-fold">`
      + `<summary><span>Projection &amp; Solver Assumptions</span><span>${escHtml(maeTxt)} · ${escHtml(updTxt)}</span></summary>`
      + `<div class="tiny">Multi-GW transfer optimization runs a bounded beam search in stdlib Python (no SciPy/PuLP MILP installed). Single-GW Wildcard/Free Hit uses bounded branch-and-bound. Player minutes follow GW+1..GW+10 return curves weighted by FPL status flags and manual xMins overrides.</div>`
      + `</details>`
      + `</div>`;
  };

  // Wrap showTab cleanly so opening #planner fires live+repo intelligence only when needed
  function hookShowTabAndWarmup() {
    if (typeof window.showTab === 'function' && !window.showTab._vxBbWrapped) {
      const origShowTab = window.showTab;
      const wrapped = function (id) {
        const res = origShowTab.apply(this, arguments);
        if (id === 'planner') {
          window.vxBbFetchIntelligence(false);
        }
        return res;
      };
      // Preserve any existing plugin marker properties
      Object.assign(wrapped, origShowTab);
      wrapped._vxBbWrapped = true;
      window.showTab = wrapped;
    }
    if (isPlannerActive() && (window.state?.squad || []).length === 15) {
      window.vxBbFetchIntelligence(false);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', hookShowTabAndWarmup);
  } else {
    hookShowTabAndWarmup();
  }
})();
