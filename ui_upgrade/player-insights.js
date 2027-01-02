/* Player and team statistics and eight-gameweek forecasts. */
(() => {
  'use strict';
  /* 15. INSIGHTS Page (STATS + PREDICTION Switcher & Opta-Style Stats) */
  const forecastState = {
    open: false,
    loading: false,
    error: '',
    q: '',
    metric: 'xpts',
    pos: 'ALL',
    team: 'ALL',
    myTeam: false,
    filtersOpen: false,
    customOpen: false,
    minMins: '',
    maxPrice: '',
    maxOwn: '',
    availOnly: false,
    hiddenGws: new Set(),
    showFdr: true,
    sortKey: 'gw:0',
    sortDir: -1,
    page: 0,
    pageSize: 25,
  };

  const insightsStatsState = {
    entity: 'players',
    category: 'attack',
    per90: false,
    q: '',
    sortKey: 'goals',
    sortDir: -1,
    page: 0,
    pageSize: 25,
    filterOpen: false,
    minsActive: false,
    minMins: 0,
    maxMins: 1440,
    draftMin: 0,
    draftMax: 1440,
    advData: null,
  };

  let insRenderRaf = 0;
  function scheduleInsightsRender() {
    if (insRenderRaf) return;
    insRenderRaf = requestAnimationFrame(() => {
      insRenderRaf = 0;
      if (forecastState.open) {
        if (document.querySelector('#playerinsights.active')) renderPlayerForecastPanel();
      } else if (document.querySelector('#playerinsights.active')) {
        renderInsightsStatsPanel();
      }
    });
  }

  let statsRequest = null;
  let statsError = '';
  let fixturesRequest = null;

  function loadInsightsFixtures(force = false) {
    if (fixturesRequest || (!force && state.teamMatrix?.teams?.length)) return;
    fixturesRequest = ensureTeamMatrix(force).then(
      data => { if (data.teams?.length) scheduleInsightsRender(); },
      () => {}
    ).finally(() => { fixturesRequest = null; });
  }

  function insightAvailability(player) {
    const flag = insFlagText(player);
    return flag ? ` <span title="${esc(player.news || flag)}">${esc(flag)}</span>` : '';
  }

  function loadInsightsStats(force = false) {
    if (statsRequest) return statsRequest;
    if (!force && state.catalog?.players?.length && insightsStatsState.advData) return;
    statsError = '';
    const catalogRequest = state.catalog?.players?.length && !force
      ? Promise.resolve(state.catalog)
      : ensureCatalog(force);
    const advanced = insightsStatsState.advData && !force
      ? Promise.resolve(insightsStatsState.advData)
      : api('/api/player-advanced-stats', {timeout: 8000, retries: 0, cache: force ? 'no-store' : 'default'}).then(data => {
        if (!Object.keys(data.players ?? {}).length) throw Error('Advanced statistics unavailable.');
        insightsStatsState.advData = data;
      });
    statsRequest = Promise.allSettled([catalogRequest, advanced]).then(results => {
      statsError = results.some(result => result.status === 'rejected')
        ? 'Some statistics could not load. Select Refresh to retry.'
        : '';
    }).finally(() => {
      statsRequest = null;
      scheduleInsightsRender();
    });
    return statsRequest;
  }

  function ensureInsightsModeBar() {
    document.getElementById('vxPlayerForecastBtn')?.remove();
    let bar = document.getElementById('vxInsightsModeBar');
    const header = document.querySelector('header.top');
    const actions = header?.querySelector('.topActions');
    if (!bar && header) {
      bar = document.createElement('div');
      bar.id = 'vxInsightsModeBar';
      bar.className = 'vx-ins-modebar';
      bar.hidden = true;
      bar.setAttribute('role', 'tablist');
      bar.setAttribute('aria-label', 'Insights view mode');
      bar.innerHTML = `
        <button type="button" id="vxInsBtnStats" class="vx-ins-modebtn is-stats is-active" role="tab" aria-selected="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/></svg>
          <span>STATS</span>
        </button>
        <button type="button" id="vxInsBtnPred" class="vx-ins-modebtn is-pred" role="tab" aria-selected="false">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 17l6-6 4 4 8-8"/><path d="M17 7h4v4"/></svg>
          <span>PREDICTION</span>
        </button>
      `;
      if (actions) header.insertBefore(bar, actions);
      else header.appendChild(bar);

      bar.querySelector('#vxInsBtnStats')?.addEventListener('click', () => {
        forecastState.open = false;
        forecastState.filtersOpen = false;
        forecastState.customOpen = false;
        syncPlayerForecastControls(getActiveTabId());
        loadInsightsStats();
        scheduleInsightsRender();
      });

      bar.querySelector('#vxInsBtnPred')?.addEventListener('click', () => {
        forecastState.open = true;
        forecastState.filtersOpen = false;
        forecastState.customOpen = false;
        insightsStatsState.filterOpen = false;
        ensurePlayerForecastData();
        syncPlayerForecastControls(getActiveTabId());
      });
    }
    return bar;
  }

  function getActiveTabId() {
    return document.querySelector('.page.active')?.id;
  }

  function syncPlayerForecastControls(activeId) {
    const bar = document.getElementById('vxInsightsModeBar');
    const isPlayers = activeId === 'playerinsights';
    if (bar) {
      bar.hidden = !isPlayers;
      const statsBtn = bar.querySelector('#vxInsBtnStats');
      const predBtn = bar.querySelector('#vxInsBtnPred');
      const predOn = Boolean(isPlayers && forecastState.open);
      const statsOn = Boolean(isPlayers && !forecastState.open);
      if (statsBtn) {
        statsBtn.classList.toggle('is-active', statsOn);
        statsBtn.setAttribute('aria-selected', String(statsOn));
      }
      if (predBtn) {
        predBtn.classList.toggle('is-active', predOn);
        predBtn.setAttribute('aria-selected', String(predOn));
      }
    }
    syncPlayerForecastVisibility();
  }

  function syncPlayerForecastVisibility() {
    const root = document.getElementById('playerinsights');
    if (!root) return;
    const predActive = forecastState.open && root.classList.contains('active');
    const insWrap = root.querySelector('#vxInsightsStatsPanel');
    if (insWrap) insWrap.hidden = predActive;
    const fcPanel = document.getElementById('vxForecastPanel');
    if (fcPanel && !forecastState.open) {
      fcPanel.hidden = true;
    }
  }

  let forecastRows = null;
  let forecastGameweek = null;
  let forecastStaleNote = '';
  let forecastLoadedAt = 0;

  function getForecastSourceRows() {
    return forecastRows ?? [];
  }

  async function ensurePlayerForecastData(force = false) {
    if (forecastState.loading) return;
    if (!force && forecastRows && Date.now() - forecastLoadedAt < 60000) {
      scheduleInsightsRender();
      return;
    }
    forecastState.loading = true;
    forecastState.error = '';
    scheduleInsightsRender();
    try {
      const data = await api('/api/players?horizon=8&view=insights', {timeout: 22000, retries: 0});
      const players = Array.isArray(data.players) ? data.players : [];
      const hasForecast = players.some(player =>
        player.weeks?.some(week => Number.isFinite(week.xpts) || Number.isFinite(week.xmins)));
      if (!hasForecast) {
        const reason = data.diagnostics?.[0]?.reason
          || players.find(player => player.diagnostics?.length)?.diagnostics[0].reason;
        throw Error(reason || 'Verified player forecasts are temporarily unavailable.');
      }
      forecastRows = players;
      forecastGameweek = data.gw;
      forecastStaleNote = data.stale_diagnostic?.reason || '';
      forecastLoadedAt = Date.now();
    } catch (error) {
      forecastState.error = error.message || 'Unable to load player forecasts.';
    } finally {
      forecastState.loading = false;
      scheduleInsightsRender();
    }
  }

  function fcNum(v) {
    if (v === null || v === undefined || v === '') return null;
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function fcPriceMillions(p) {
    const pr = fcNum(p.price);
    if (pr !== null) return pr;
    const pt = fcNum(p.price_tenths);
    return pt !== null ? pt / 10 : null;
  }

  function fcWeekValue(p, idx, metric) {
    const w = Array.isArray(p.weeks) ? p.weeks[idx] : null;
    return fcNum(w?.[metric]);
  }

  function fcVisibleGwIndices(gwList) {
    const out = [];
    for (let i = 0; i < gwList.length; i++) {
      if (!forecastState.hiddenGws.has(i)) out.push(i);
    }
    return out.length ? out : gwList.map((_, i) => i);
  }

  function fcTotalValue(p, visibleIndices, metric) {
    let sum = 0;
    for (const idx of visibleIndices) {
      const value = fcWeekValue(p, idx, metric);
      if (value === null) return null;
      sum += value;
    }
    return visibleIndices.length ? sum : null;
  }

  function fcRenderFixturePills(p, idx, gwNum, teamWeeksMap = null) {
    if (!forecastState.showFdr) return '';
    const matrixWeeks = teamWeeksMap
      ? teamWeeksMap.get(+p.team_id)
      : state?.teamMatrix?.teams?.find((t) => +t.id === +p.team_id)?.weeks;
    const w =
      p.weeks?.[idx] ||
      matrixWeeks?.find((x) => +x.gw === +gwNum) ||
      null;
    const fs = w?.fixtures || [];
    if (!fs.length) {
      const label = w?.coverage === 'blank' || w?.blank ? 'Blank' : '—';
      return `<span class="vx-fc-fxpill is-blank">${label}</span>`;
    }
    return fs
      .map((f) => {
        const v = typeof window.vortexMetricRound === 'function' ? window.vortexMetricRound(f.fdr, 1) : fcNum(f.fdr);
        const cls = typeof window.fdrClassVal === 'function' ? window.fdrClassVal(v) : 'vfdrGrey';
        const rating = v === null ? '—' : v.toFixed(1);
        const label = `${f.opp_short || ''} (${f.home ? 'H' : 'A'})`;
        return `<span class="vx-fc-fxpill vortex-fdr ${cls}" title="GW${gwNum} · FDR ${esc(rating)}">${esc(label)}</span>`;
      })
      .join('');
  }

  function ensureInsightsPageTitle(root) {
    if (!root) return;
    let head = root.querySelector(':scope > .vx-page-head');
    if (!head) {
      head = document.createElement('header');
      head.className = 'vx-page-head';
      const title = document.createElement('h2');
      title.className = 'vx-page-title';
      title.id = 'vxPlayerInsightsTitle';
      title.textContent = 'Player Insights';
      head.appendChild(title);
    }
    if (root.firstElementChild !== head) root.prepend(head);
  }

  function renderPlayerForecastPanel() {
    const root = document.getElementById('playerinsights');
    if (!root || !root.classList.contains('active')) return;
    ensureInsightsPageTitle(root);
    if (!forecastState.open) {
      syncPlayerForecastVisibility();
      return;
    }

    let panel = document.getElementById('vxForecastPanel');
    if (!panel) {
      panel = document.createElement('section');
      panel.id = 'vxForecastPanel';
      panel.setAttribute('aria-label', 'Player Forecast 8-Gameweek Table');
      const title = root.querySelector(':scope > .vx-page-head');
      if (title) title.after(panel);
      else root.prepend(panel);
    }
    panel.hidden = false;
    syncPlayerForecastVisibility();

    const activeEl = document.activeElement;
    const focusId = activeEl && panel.contains(activeEl) ? activeEl.id : '';
    const selStart = focusId && activeEl.type === 'text' ? activeEl.selectionStart : null;
    const prevScroll = panel.querySelector('.vx-fc-scroll');
    const sx = prevScroll ? prevScroll.scrollLeft : 0;
    const sy = prevScroll ? prevScroll.scrollTop : 0;

    const allRows = getForecastSourceRows();
    if (!allRows.length && forecastState.loading) {
      panel.innerHTML = `<div class="vx-fc-topbar"><div class="vx-fc-left"><strong>Player Forecast</strong></div><div class="vx-fc-right"><button type="button" class="vx-fc-close" id="vxFcClose" aria-label="Close Player Forecast">✕</button></div></div><div style="padding:28px 16px;text-align:center;color:var(--muted,#94A3B8);">Loading 8-gameweek player forecasts…</div>`;
      panel.querySelector('#vxFcClose')?.addEventListener('click', closePlayerForecast);
      return;
    }
    if (!allRows.length && forecastState.error) {
      panel.innerHTML = `<div class="vx-fc-topbar"><div class="vx-fc-left"><strong>Player Forecast</strong></div><div class="vx-fc-right"><button type="button" class="vx-fc-close" id="vxFcClose" aria-label="Close Player Forecast">✕</button></div></div><div style="padding:24px 16px;text-align:center;">${esc(forecastState.error)} <button type="button" class="vx-fc-btn" id="vxFcRetry">Retry</button></div>`;
      panel.querySelector('#vxFcClose')?.addEventListener('click', closePlayerForecast);
      panel.querySelector('#vxFcRetry')?.addEventListener('click', () => ensurePlayerForecastData(true));
      return;
    }

    const baseGw = +(forecastGameweek || state.gw || 1);
    const sampleWeeks = allRows.find((r) => Array.isArray(r.weeks) && r.weeks.length >= 8)?.weeks || allRows[0]?.weeks || [];
    const gwList = sampleWeeks.map((week, i) => +(week.gw || baseGw + i));
    const visibleIdx = fcVisibleGwIndices(gwList);

    const teams = [...new Set(allRows.map((p) => p.team_short).filter(Boolean))].sort();
    const squadIds = new Set((state?.squad || []).map((p) => +p.id));
    const q = forecastState.q.toLowerCase().trim();
    const posCodeMap = { GK: 1, DEF: 2, MID: 3, FWD: 4 };

    const filtered = allRows.filter((p) => {
      if (q && ![p.name, p.first_name, p.second_name, p.team_short].join(' ').toLowerCase().includes(q)) {
        return false;
      }
      if (forecastState.pos !== 'ALL' && +p.element_type !== posCodeMap[forecastState.pos]) {
        return false;
      }
      if (forecastState.team !== 'ALL' && p.team_short !== forecastState.team) {
        return false;
      }
      if (forecastState.myTeam && !squadIds.has(+p.id)) {
        return false;
      }
      if (forecastState.minMins !== '' && (fcNum(p.minutes) ?? -1) < +forecastState.minMins) {
        return false;
      }
      if (forecastState.maxPrice !== '' && (fcPriceMillions(p) ?? Infinity) > +forecastState.maxPrice) {
        return false;
      }
      if (forecastState.maxOwn !== '' && (fcNum(p.selected_by_percent) ?? Infinity) > +forecastState.maxOwn) {
        return false;
      }
      if (forecastState.availOnly && p.status && p.status !== 'a') {
        return false;
      }
      return true;
    });

    const metric = forecastState.metric;
    const sortKey = forecastState.sortKey;
    const sortDir = forecastState.sortDir;

    const sortWeek = sortKey.startsWith('gw:') ? Number(sortKey.slice(3)) : null;
    const totals = new Map();
    const values = new Map();
    if (sortKey !== 'player') {
      for (const player of filtered) {
        const total = fcTotalValue(player, visibleIdx, metric);
        totals.set(player, total);
        values.set(player, sortWeek === null ? total : fcWeekValue(player, sortWeek, metric));
      }
    }
    filtered.sort((a, b) => {
      if (sortKey === 'player') return sortDir * String(a.name || '').localeCompare(String(b.name || ''));
      const av = values.get(a);
      const bv = values.get(b);
      if (av === null && bv === null) return String(a.name || '').localeCompare(String(b.name || ''));
      if (av === null) return 1;
      if (bv === null) return -1;
      return av === bv ? (totals.get(b) ?? -1) - (totals.get(a) ?? -1) : sortDir * (av - bv);
    });

    const pages = Math.max(1, Math.ceil(filtered.length / forecastState.pageSize));
    forecastState.page = Math.max(0, Math.min(forecastState.page, pages - 1));
    const start = forecastState.page * forecastState.pageSize;
    const shown = filtered.slice(start, start + forecastState.pageSize);

    const sortArrow = (k) => (sortKey === k ? (sortDir === -1 ? '↓' : '↑') : '↕');
    const hasFilterExtras =
      forecastState.minMins !== '' ||
      forecastState.maxPrice !== '' ||
      forecastState.maxOwn !== '' ||
      forecastState.availOnly;
    const hasCustom = forecastState.hiddenGws.size > 0 || !forecastState.showFdr;

    const headCols = visibleIdx
      .map((idx) => {
        const key = 'gw:' + idx;
        const sorted = sortKey === key;
        return `<th class="${sorted ? 'is-sorted' : ''}" aria-sort="${sorted ? (sortDir === -1 ? 'descending' : 'ascending') : 'none'}"><button type="button" class="vx-fc-sortbtn" data-fc-sort="${key}">GW ${gwList[idx]} <span>${sortArrow(key)}</span></button></th>`;
      })
      .join('');

    const totalSorted = sortKey === 'total';
    const playerSorted = sortKey === 'player';

    const teamWeeksMap = new Map(
      (state?.teamMatrix?.teams || []).map((t) => [+t.id, t.weeks])
    );

    const bodyHtml = shown.length
      ? shown
          .map((p) => {
            const pm = fcPriceMillions(p);
            const priceLabel = pm === null ? '—' : `£${pm.toFixed(1)}m`;
            const imgHtml = typeof window.imgTag === 'function' ? window.imgTag(p, 'vx-fc-photo') : '';
            const stHtml = insightAvailability(p);
            const badgeHtml = typeof window.badgeTag === 'function' ? window.badgeTag(p) : '';
            const cells = visibleIdx
              .map((idx) => {
                const key = 'gw:' + idx;
                const sorted = sortKey === key;
                const val = fcWeekValue(p, idx, metric);
                const valTxt =
                  val === null ? '—' : metric === 'xmins' ? `${Math.round(val)}'` : val.toFixed(1);
                return `<td class="${sorted ? 'is-sorted' : ''}"><div class="vx-fc-cell"><span class="vx-fc-xp">${valTxt}</span>${fcRenderFixturePills(p, idx, gwList[idx], teamWeeksMap)}</div></td>`;
              })
              .join('');
            const tot = totals.has(p) ? totals.get(p) : fcTotalValue(p, visibleIdx, metric);
            const totTxt =
              tot === null ? '—' : metric === 'xmins' ? `${Math.round(tot)}'` : tot.toFixed(1);
            return `<tr><td><button type="button" class="vx-fc-player" data-fc-pid="${p.id}">${imgHtml}<span class="vx-fc-pmeta"><span class="vx-fc-pname"><span>${esc(p.name)}</span>${stHtml}</span><span class="vx-fc-psub">${badgeHtml}<span>${esc(p.position || '')} · ${priceLabel}</span></span></span></button></td>${cells}<td class="${totalSorted ? 'is-sorted' : ''}"><span class="vx-fc-tot">${totTxt}</span></td></tr>`;
          })
          .join('')
      : `<tr><td colspan="${visibleIdx.length + 2}" style="padding:24px;color:var(--muted,#94A3B8);">No players match your filters. <button type="button" class="vx-fc-btn" id="vxFcEmptyReset">Reset filters</button></td></tr>`;

    const filtersDrawer = forecastState.filtersOpen
      ? `<div class="vx-fc-filters-drawer">
          <label>Min mins <input id="vxFcMinMins" type="number" min="0" value="${esc(forecastState.minMins)}"></label>
          <label>Max £m <input id="vxFcMaxPrice" type="number" min="0" step="0.1" value="${esc(forecastState.maxPrice)}"></label>
          <label>Max own % <input id="vxFcMaxOwn" type="number" min="0" max="100" value="${esc(forecastState.maxOwn)}"></label>
          <label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;"><input id="vxFcAvail" type="checkbox" ${forecastState.availOnly ? 'checked' : ''}> Available only</label>
          <button type="button" class="vx-fc-btn" id="vxFcReset">Reset filters</button>
        </div>`
      : '';

    const customDrawer = forecastState.customOpen
      ? `<div class="vx-fc-custom-drawer">
          <label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;"><input id="vxFcShowFdr" type="checkbox" ${forecastState.showFdr ? 'checked' : ''}> Show fixtures</label>
          ${gwList
            .map(
              (gw, idx) =>
                `<label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer;"><input type="checkbox" data-fc-gw="${idx}" ${!forecastState.hiddenGws.has(idx) ? 'checked' : ''}> GW ${gw}</label>`
            )
            .join('')}
          <button type="button" class="vx-fc-btn" id="vxFcCustomReset">Reset</button>
        </div>`
      : '';

    panel.innerHTML = `
      <div class="vx-fc-topbar">
        <div class="vx-fc-left">
          <input id="vxFcSearch" class="vx-fc-input" type="text" placeholder="Search players" aria-label="Search players" value="${esc(forecastState.q)}">
          <select id="vxFcMetric" class="vx-fc-select" aria-label="Forecast metric">
            <option value="xpts" ${metric === 'xpts' ? 'selected' : ''}>Expected points</option>
            <option value="xmins" ${metric === 'xmins' ? 'selected' : ''}>Expected mins</option>
          </select>
          <select id="vxFcPos" class="vx-fc-select" aria-label="Position filter">
            <option value="ALL" ${forecastState.pos === 'ALL' ? 'selected' : ''}>Position</option>
            <option value="GK" ${forecastState.pos === 'GK' ? 'selected' : ''}>GK</option>
            <option value="DEF" ${forecastState.pos === 'DEF' ? 'selected' : ''}>DEF</option>
            <option value="MID" ${forecastState.pos === 'MID' ? 'selected' : ''}>MID</option>
            <option value="FWD" ${forecastState.pos === 'FWD' ? 'selected' : ''}>FWD</option>
          </select>
          <select id="vxFcTeam" class="vx-fc-select" aria-label="Team filter">
            <option value="ALL" ${forecastState.team === 'ALL' ? 'selected' : ''}>Teams</option>
            ${teams.map((t) => `<option value="${esc(t)}" ${forecastState.team === t ? 'selected' : ''}>${esc(t)}</option>`).join('')}
          </select>
          <button type="button" class="vx-fc-btn ${forecastState.filtersOpen || hasFilterExtras ? 'is-on' : ''}" id="vxFcFiltersBtn">Filter Stats</button>
        </div>
        <div class="vx-fc-right">
          <button type="button" class="vx-fc-btn" id="vxFcRefreshBtn" ${forecastState.loading ? 'disabled' : ''} title="Refresh 8-GW forecasts">${forecastState.loading ? '↻ …' : '↻ Refresh'}</button>
          <button type="button" class="vx-fc-btn ${forecastState.myTeam ? 'is-on' : ''}" id="vxFcMyTeam">My Team</button>
          <button type="button" class="vx-fc-btn ${forecastState.customOpen || hasCustom ? 'is-on' : ''}" id="vxFcCustomBtn">Customize</button>
          <button type="button" class="vx-fc-close" id="vxFcClose" aria-label="Close Player Forecast" title="Close Player Forecast">✕</button>
        </div>
      </div>
      ${forecastState.error || forecastStaleNote ? `<p role="status">${esc(forecastState.error || forecastStaleNote)}</p>` : ''}
      ${filtersDrawer}
      ${customDrawer}
      <div class="vx-fc-scroll" tabindex="0" aria-label="8-gameweek player forecasts">
        <table class="vx-fc-table">
          <thead>
            <tr>
              <th class="${playerSorted ? 'is-sorted' : ''}" aria-sort="${playerSorted ? (sortDir === -1 ? 'descending' : 'ascending') : 'none'}"><button type="button" class="vx-fc-sortbtn" data-fc-sort="player">Player <span>${sortArrow('player')}</span></button></th>
              ${headCols}
              <th class="${totalSorted ? 'is-sorted' : ''}" aria-sort="${totalSorted ? (sortDir === -1 ? 'descending' : 'ascending') : 'none'}"><button type="button" class="vx-fc-sortbtn" data-fc-sort="total">Total <span>${sortArrow('total')}</span></button></th>
            </tr>
          </thead>
          <tbody>${bodyHtml}</tbody>
        </table>
      </div>
      <div class="vx-fc-footer">
        <label>Rows per page
          <select id="vxFcPageSize" aria-label="Rows per page">
            ${[25, 50, 100].map((n) => `<option value="${n}" ${forecastState.pageSize === n ? 'selected' : ''}>${n}</option>`).join('')}
          </select>
        </label>
        <span>${filtered.length} players</span>
        <span class="vx-fc-spacer"></span>
        <span>Page ${forecastState.page + 1} of ${pages}</span>
        <button type="button" class="vx-fc-btn" id="vxFcPrev" ${forecastState.page === 0 ? 'disabled' : ''}>‹ Prev</button>
        <button type="button" class="vx-fc-btn" id="vxFcNext" ${forecastState.page >= pages - 1 ? 'disabled' : ''}>Next ›</button>
      </div>
    `;

    bindPlayerForecastEvents(panel);

    const nextScroll = panel.querySelector('.vx-fc-scroll');
    if (nextScroll) {
      nextScroll.scrollLeft = sx;
      nextScroll.scrollTop = sy;
    }
    if (focusId) {
      const f = document.getElementById(focusId);
      if (f) {
        f.focus({ preventScroll: true });
        if (typeof selStart === 'number' && f.type === 'text') {
          f.setSelectionRange(selStart, selStart);
        }
      }
    }
  }

  function closePlayerForecast() {
    forecastState.open = false;
    forecastState.filtersOpen = false;
    forecastState.customOpen = false;
    syncPlayerForecastControls(getActiveTabId());
    loadInsightsStats();
    scheduleInsightsRender();
  }

  function resetForecastFilters() {
    forecastState.q = '';
    forecastState.pos = 'ALL';
    forecastState.team = 'ALL';
    forecastState.myTeam = false;
    forecastState.minMins = '';
    forecastState.maxPrice = '';
    forecastState.maxOwn = '';
    forecastState.availOnly = false;
    forecastState.page = 0;
    renderPlayerForecastPanel();
  }

  function bindPlayerForecastEvents(panel) {
    panel.querySelector('#vxFcClose')?.addEventListener('click', closePlayerForecast);
    panel.querySelector('#vxFcRefreshBtn')?.addEventListener('click', () => ensurePlayerForecastData(true));
    panel.querySelector('#vxFcEmptyReset')?.addEventListener('click', resetForecastFilters);
    panel.querySelector('#vxFcReset')?.addEventListener('click', resetForecastFilters);

    let fcSearchTimer = 0;
    panel.querySelector('#vxFcSearch')?.addEventListener('input', (e) => {
      forecastState.q = e.target.value;
      forecastState.page = 0;
      clearTimeout(fcSearchTimer);
      fcSearchTimer = setTimeout(() => renderPlayerForecastPanel(), 90);
    });
    panel.querySelector('#vxFcMetric')?.addEventListener('change', (e) => {
      forecastState.metric = e.target.value;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcPos')?.addEventListener('change', (e) => {
      forecastState.pos = e.target.value;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcTeam')?.addEventListener('change', (e) => {
      forecastState.team = e.target.value;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcFiltersBtn')?.addEventListener('click', () => {
      forecastState.filtersOpen = !forecastState.filtersOpen;
      if (forecastState.filtersOpen) forecastState.customOpen = false;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcCustomBtn')?.addEventListener('click', () => {
      forecastState.customOpen = !forecastState.customOpen;
      if (forecastState.customOpen) forecastState.filtersOpen = false;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcMyTeam')?.addEventListener('click', () => {
      if (!forecastState.myTeam && !(state?.squad?.length)) {
        if (typeof window.toast === 'function') window.toast('Sync or load your squad first to filter My Team');
        return;
      }
      forecastState.myTeam = !forecastState.myTeam;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });

    panel.querySelector('#vxFcMinMins')?.addEventListener('change', (e) => {
      forecastState.minMins = e.target.value;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcMaxPrice')?.addEventListener('change', (e) => {
      forecastState.maxPrice = e.target.value;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcMaxOwn')?.addEventListener('change', (e) => {
      forecastState.maxOwn = e.target.value;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcAvail')?.addEventListener('change', (e) => {
      forecastState.availOnly = e.target.checked;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });

    panel.querySelector('#vxFcShowFdr')?.addEventListener('change', (e) => {
      forecastState.showFdr = e.target.checked;
      renderPlayerForecastPanel();
    });
    panel.querySelectorAll('[data-fc-gw]').forEach((cb) => {
      cb.addEventListener('change', (e) => {
        const idx = Number(cb.dataset.fcGw);
        if (e.target.checked) forecastState.hiddenGws.delete(idx);
        else forecastState.hiddenGws.add(idx);
        renderPlayerForecastPanel();
      });
    });
    panel.querySelector('#vxFcCustomReset')?.addEventListener('click', () => {
      forecastState.hiddenGws.clear();
      forecastState.showFdr = true;
      renderPlayerForecastPanel();
    });

    panel.querySelectorAll('[data-fc-sort]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const key = btn.dataset.fcSort;
        if (forecastState.sortKey === key) {
          forecastState.sortDir = -forecastState.sortDir;
        } else {
          forecastState.sortKey = key;
          forecastState.sortDir = key === 'player' ? 1 : -1;
        }
        forecastState.page = 0;
        renderPlayerForecastPanel();
      });
    });

    panel.querySelectorAll('[data-fc-pid]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const pid = Number(btn.dataset.fcPid);
        if (pid && typeof window.mpProfile === 'function') {
          window.mpProfile(pid, 'player');
        }
      });
    });

    panel.querySelector('#vxFcPageSize')?.addEventListener('change', (e) => {
      forecastState.pageSize = Number(e.target.value) || 25;
      forecastState.page = 0;
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcPrev')?.addEventListener('click', () => {
      forecastState.page = Math.max(0, forecastState.page - 1);
      renderPlayerForecastPanel();
    });
    panel.querySelector('#vxFcNext')?.addEventListener('click', () => {
      forecastState.page += 1;
      renderPlayerForecastPanel();
    });
  }

  function insNum(v) {
    if (v === null || v === undefined || v === '') return null;
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function insMoney(tenths) {
    const n = insNum(tenths);
    return n !== null ? `£${(n / 10).toFixed(1)}m` : '—';
  }

  function insScalePlayer(mins, val, isRate) {
    if (val === null || !Number.isFinite(val)) return null;
    if (!insightsStatsState.per90 || !isRate) return val;
    if (!mins || mins <= 0) return null;
    return (val * 90) / mins;
  }

  function insScaleTeam(played, val, isRate) {
    if (val === null || !Number.isFinite(val)) return null;
    if (!insightsStatsState.per90 || !isRate) return val;
    if (!played || played <= 0) return null;
    return val / played;
  }

  let insCachedBase = null;
  let insCachedAdv = null;
  let insCachedRows = [];
  let insCachedMaxMins = 1440;
  function insGetPlayerRows() {
    const base = state.catalog?.players ?? [];
    if (!base.length) return [];
    const advData = insightsStatsState.advData || null;
    if (insCachedBase === base && insCachedAdv === advData && insCachedRows.length === base.length) {
      return insCachedRows;
    }
    const advPlayers = advData?.players || {};
    let maxM = 1440;
    const out = new Array(base.length);
    for (let i = 0; i < base.length; i++) {
      const p = base[i];
      const adv = advPlayers[String(+p.id)] || null;
      const row = { ...p, team_short: p.team, _adv: adv };
      out[i] = row;
      const m = insNum(adv?.mins) ?? insNum(p.minutes) ?? 0;
      if (m > maxM) maxM = m;
    }
    insCachedBase = base;
    insCachedAdv = advData;
    insCachedRows = out;
    insCachedMaxMins = maxM;
    return out;
  }

  function insGetTeamRows() {
    const matrixTeams = Array.isArray(state?.teamMatrix?.teams) ? state.teamMatrix.teams : [];
    const catTeams = Array.isArray(state?.catalog?.teams) ? state.catalog.teams : [];
    const teamMap = new Map();
    for (const t of catTeams) {
      if (t?.id == null) continue;
      teamMap.set(+t.id, {
        id: +t.id,
        team_id: +t.id,
        name: t.name || t.short_name || String(t.id),
        team_short: t.short_name || t.short || String(t.id),
      });
    }
    for (const t of matrixTeams) {
      if (t?.id == null) continue;
      const cur = teamMap.get(+t.id) || { id: +t.id, team_id: +t.id };
      teamMap.set(+t.id, {
        ...cur,
        name: cur.name || t.name || t.short || String(t.id),
        team_short: t.short || cur.team_short || String(t.id),
        weeks: t.weeks || cur.weeks,
      });
    }
    const advTeams = insightsStatsState.advData?.teams || {};
    return [...teamMap.values()].map((t) => ({
      ...t,
      _adv: advTeams[String(+t.id)] || null,
    }));
  }

  function insGetColumns(entity, category) {
    const perRate = insightsStatsState.per90;
    const fmtIntOrRate = (v) => (v === null ? '—' : perRate ? v.toFixed(2) : String(Math.round(v)));
    const fmtSignedDec2 = (v) => (v === null ? '—' : (v > 0 && !perRate ? `+${v.toFixed(2)}` : v.toFixed(2)));
    const fmtDec2 = (v) => (v === null ? '—' : v.toFixed(2));
    const fmtDec1 = (v) => (v === null ? '—' : v.toFixed(1));
    const fmtPct1 = (v) => (v === null ? '—' : `${v.toFixed(1)}%`);
    const fmtPct2 = (v) => (v === null ? '—' : `${v.toFixed(2)}%`);

    if (entity === 'players') {
      const getMins = (p) => insNum(p._adv?.mins) ?? insNum(p.minutes) ?? 0;
      const getApps = (p) => insNum(p._adv?.apps) ?? insNum(p.starts) ?? null;

      if (category === 'attack') {
        const goalsOf = (p) => insNum(p._adv?.goals) ?? insNum(p.goals_scored);
        const xgOf = (p) => insNum(p._adv?.xg) ?? insNum(p.expected_goals);
        const shotsOf = (p) => insNum(p._adv?.shots);
        const sotOf = (p) => insNum(p._adv?.sot);
        return {
          groups: null,
          defaultSort: 'goals',
          cols: [
            { key: 'apps', label: 'APPS', val: (p) => getApps(p), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
            { key: 'mins', label: 'MINS', val: (p) => getMins(p), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
            { key: 'goals', label: 'GOALS', val: (p) => insScalePlayer(getMins(p), goalsOf(p), true), fmt: fmtIntOrRate },
            { key: 'xg', label: 'XG', val: (p) => insScalePlayer(getMins(p), xgOf(p), true), fmt: fmtDec2 },
            {
              key: 'gvsxg',
              label: 'GOALS VS XG',
              val: (p) => {
                const g = goalsOf(p);
                const xg = xgOf(p);
                if (g === null || xg === null) return null;
                return insScalePlayer(getMins(p), g - xg, true);
              },
              fmt: (v) => (v === null ? '—' : v.toFixed(2)),
            },
            { key: 'shots', label: 'SHOTS', val: (p) => insScalePlayer(getMins(p), shotsOf(p), true), fmt: fmtIntOrRate },
            { key: 'sot', label: 'SOT', val: (p) => insScalePlayer(getMins(p), sotOf(p), true), fmt: fmtIntOrRate },
            {
              key: 'conv',
              label: 'CONV %',
              val: (p) => {
                const g = goalsOf(p);
                const sh = shotsOf(p);
                if (g === null || sh === null || sh <= 0) return null;
                return (g / sh) * 100;
              },
              fmt: fmtPct2,
            },
            {
              key: 'xgps',
              label: 'XG PER SHOT',
              val: (p) => {
                const xg = xgOf(p);
                const sh = shotsOf(p);
                if (xg === null || sh === null || sh <= 0) return null;
                return xg / sh;
              },
              fmt: fmtDec2,
            },
          ],
        };
      }

      if (category === 'defence') {
        const flat = [
          { key: 'apps', label: 'APPS', val: (p) => getApps(p), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
          { key: 'mins', label: 'MINS', val: (p) => getMins(p), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
          { key: 'tackles', label: 'TACKLES', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.tackles_won), true), fmt: fmtIntOrRate },
          { key: 'ints', label: 'INTS', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.ints), true), fmt: fmtIntOrRate },
          { key: 'pos_won', label: 'POS WON', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.pos_won), true), fmt: fmtIntOrRate },
          { key: 'blocks', label: 'BLOCKS', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.blocks), true), fmt: fmtIntOrRate },
          { key: 'clearances', label: 'CLEARANCES', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.clearances), true), fmt: fmtIntOrRate },
        ];
        const gdGroup = [
          { key: 'gd_total', label: 'TOTAL', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.gd_total), true), fmt: fmtIntOrRate },
          { key: 'gd_won', label: 'WON', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.gd_won), true), fmt: fmtIntOrRate },
          {
            key: 'gd_pct',
            label: '%',
            val: (p) => {
              const t = insNum(p._adv?.gd_total);
              const w = insNum(p._adv?.gd_won);
              if (t === null || w === null || t <= 0) return null;
              return (w / t) * 100;
            },
            fmt: fmtPct1,
          },
        ];
        const adGroup = [
          { key: 'ad_total', label: 'TOTAL', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.ad_total), true), fmt: fmtIntOrRate },
          { key: 'ad_won', label: 'WON', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.ad_won), true), fmt: fmtIntOrRate },
          {
            key: 'ad_pct',
            label: '%',
            val: (p) => {
              const t = insNum(p._adv?.ad_total);
              const w = insNum(p._adv?.ad_won);
              if (t === null || w === null || t <= 0) return null;
              return (w / t) * 100;
            },
            fmt: fmtPct1,
          },
        ];
        return {
          defaultSort: 'tackles',
          flat,
          groups: [
            { label: 'GROUND DUELS', cols: gdGroup },
            { label: 'AERIAL DUELS', cols: adGroup },
          ],
          cols: [...flat, ...gdGroup, ...adGroup],
        };
      }

      // Goalkeeping
      return {
        groups: null,
        defaultSort: 'saves',
        cols: [
          { key: 'apps', label: 'APPS', val: (p) => getApps(p), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
          { key: 'mins', label: 'MINS', val: (p) => getMins(p), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
          { key: 'gc', label: 'GOALS CONCEDED', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.gc) ?? insNum(p.goals_conceded), true), fmt: fmtIntOrRate },
          { key: 'saves', label: 'SAVES MADE', val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.saves) ?? insNum(p.saves), true), fmt: fmtIntOrRate },
          {
            key: 'save_pct',
            label: 'SAVE %',
            val: (p) => {
              const sv = insNum(p._adv?.saves) ?? insNum(p.saves);
              const gc = insNum(p._adv?.gc) ?? insNum(p.goals_conceded);
              if (sv === null || gc === null || sv + gc <= 0) return null;
              return (sv / (sv + gc)) * 100;
            },
            fmt: fmtDec1,
          },
          {
            key: 'xgot',
            label: 'XGOT CONCEDED',
            val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.xgot_faced), true),
            fmt: (v) => (v === null ? '—' : (perRate ? v.toFixed(2) : v.toFixed(1))),
          },
          {
            key: 'gp',
            label: 'GOALS PREVENTED',
            val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.goals_prevented), true),
            fmt: (v) => (v === null ? '—' : (perRate ? v.toFixed(2) : v.toFixed(1))),
          },
          {
            key: 'gp_rate',
            label: 'GP RATE',
            val: (p) => {
              const gc = insNum(p._adv?.gc) ?? insNum(p.goals_conceded);
              const gp = insNum(p._adv?.goals_prevented);
              if (gc === null || gp === null || gc <= 0) return null;
              return 1 + gp / gc;
            },
            fmt: fmtDec1,
          },
        ],
      };
    }

    // TEAMS entity
    const sec = category === 'defence' ? 'defence' : 'attack';
    const playedOf = (t) => insNum(t._adv?.[sec]?.played);
    const goalsOf = (t) => insNum(t._adv?.[sec]?.goals);
    const xgOf = (t) => insNum(t._adv?.[sec]?.xg);
    const shotsOf = (t) => insNum(t._adv?.[sec]?.shots);
    const sotOf = (t) => insNum(t._adv?.[sec]?.sot);

    const commonTeamCols = [
      { key: 'played', label: 'PLAYED', val: (t) => playedOf(t), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
      { key: 'goals', label: 'GOALS', val: (t) => insScaleTeam(playedOf(t), goalsOf(t), true), fmt: fmtIntOrRate },
      { key: 'xg', label: 'XG', val: (t) => insScaleTeam(playedOf(t), xgOf(t), true), fmt: fmtDec2 },
      {
        key: 'gvsxg',
        label: 'GOALS VS XG',
        val: (t) => {
          const g = goalsOf(t);
          const xg = xgOf(t);
          if (g === null || xg === null) return null;
          return insScaleTeam(playedOf(t), g - xg, true);
        },
        fmt: (v) => (v === null ? '—' : v.toFixed(2)),
      },
      { key: 'shots', label: 'SHOTS', val: (t) => insScaleTeam(playedOf(t), shotsOf(t), true), fmt: fmtIntOrRate },
      { key: 'sot', label: 'SOT', val: (t) => insScaleTeam(playedOf(t), sotOf(t), true), fmt: fmtIntOrRate },
      {
        key: 'conv',
        label: 'CONV %',
        val: (t) => {
          const g = goalsOf(t);
          const sh = shotsOf(t);
          if (g === null || sh === null || sh <= 0) return null;
          return (g / sh) * 100;
        },
        fmt: fmtPct2,
      },
      {
        key: 'xgps',
        label: 'XG PER SHOT',
        val: (t) => {
          const xg = xgOf(t);
          const sh = shotsOf(t);
          if (xg === null || sh === null || sh <= 0) return null;
          return xg / sh;
        },
        fmt: fmtDec2,
      },
    ];

    if (sec === 'defence') {
      commonTeamCols.push(
        {
          key: 'shots_box_pct',
          label: 'SHOTS IN BOX %',
          val: (t) => {
            const sib = insNum(t._adv?.defence?.shots_in_box);
            const sh = shotsOf(t);
            if (sib === null || sh === null || sh <= 0) return null;
            return (sib / sh) * 100;
          },
          fmt: fmtPct2,
        },
        {
          key: 'goals_box_pct',
          label: 'GOALS IN BOX %',
          val: (t) => {
            const gib = insNum(t._adv?.defence?.goals_in_box);
            const g = goalsOf(t);
            if (gib === null || g === null || g <= 0) return null;
            return (gib / g) * 100;
          },
          fmt: fmtPct2,
        }
      );
    }

    return {
      groups: null,
      defaultSort: 'goals',
      cols: commonTeamCols,
    };
  }

  let insSearchTimer = 0;

  function renderInsightsStatsPanel() {
    const root = document.getElementById('playerinsights');
    if (!root || !root.classList.contains('active')) return;
    ensureInsightsPageTitle(root);
    if (forecastState.open) {
      syncPlayerForecastVisibility();
      return;
    }

    const playerRows = insGetPlayerRows();
    const teamRows = insGetTeamRows();

    let wrap = root.querySelector('#vxInsightsStatsPanel');
    if (!wrap) {
      wrap = document.createElement('section');
      wrap.id = 'vxInsightsStatsPanel';
      wrap.className = 'vx-panel vx-ins-panel';
      root.appendChild(wrap);
    } else {
      Array.from(root.children).forEach((child) => {
        if (child !== wrap && child.id !== 'vxForecastPanel' && !child.classList.contains('vx-page-head')) child.remove();
      });
    }
    wrap.hidden = false;

    const entity = insightsStatsState.entity === 'teams' ? 'teams' : 'players';
    if (entity === 'teams' && insightsStatsState.category === 'goalkeeping') {
      insightsStatsState.category = 'attack';
    }
    const category = insightsStatsState.category;
    const colCfg = insGetColumns(entity, category);
    const validKeys = new Set(['name', ...colCfg.cols.map((c) => c.key)]);
    if (!validKeys.has(insightsStatsState.sortKey)) {
      insightsStatsState.sortKey = colCfg.defaultSort;
      insightsStatsState.sortDir = -1;
    }

    const q = insightsStatsState.q.trim().toLowerCase();
    const maxSeasonMins = insCachedMaxMins || 1440;
    insightsStatsState.maxSeasonMins = maxSeasonMins;
    if (insightsStatsState.maxMins > maxSeasonMins) insightsStatsState.maxMins = maxSeasonMins;
    if (insightsStatsState.draftMax > maxSeasonMins) insightsStatsState.draftMax = maxSeasonMins;

    let filtered = [];
    if (entity === 'players') {
      filtered = playerRows.filter((p) => {
        if (category === 'goalkeeping' && p.position !== 'GK' && +p.element_type !== 1) return false;
        if (q) {
          const hay = [p.name, p.full_name, p.team_short].join(' ').toLowerCase();
          if (!hay.includes(q)) return false;
        }
        if (insightsStatsState.minsActive) {
          const m = insNum(p._adv?.mins) ?? insNum(p.minutes) ?? 0;
          if (m < insightsStatsState.minMins || m > insightsStatsState.maxMins) return false;
        }
        return true;
      });
    } else {
      filtered = teamRows.filter((t) => {
        if (q) {
          const hay = [t.name, t.team_short].join(' ').toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });
    }

    const sortCol = colCfg.cols.find((c) => c.key === insightsStatsState.sortKey) || null;
    const sortDir = insightsStatsState.sortDir;
    const valMap = new Map();
    for (const item of filtered) {
      valMap.set(item, insightsStatsState.sortKey === 'name' ? String(item.name || '') : (sortCol ? sortCol.val(item) : null));
    }

    filtered.sort((a, b) => {
      if (insightsStatsState.sortKey === 'name') {
        return sortDir * String(a.name || '').localeCompare(String(b.name || ''));
      }
      const av = valMap.get(a);
      const bv = valMap.get(b);
      if (av === null || av === undefined) return (bv === null || bv === undefined) ? String(a.name || '').localeCompare(String(b.name || '')) : 1;
      if (bv === null || bv === undefined) return -1;
      const diff = Number(av) - Number(bv);
      if (Math.abs(diff) > 1e-9) return sortDir * diff;
      const ma = entity === 'players' ? (insNum(a._adv?.mins) ?? insNum(a.minutes) ?? 0) : 0;
      const mb = entity === 'players' ? (insNum(b._adv?.mins) ?? insNum(b.minutes) ?? 0) : 0;
      if (mb !== ma) return mb - ma;
      return String(a.name || '').localeCompare(String(b.name || ''));
    });

    const pages = Math.max(1, Math.ceil(filtered.length / insightsStatsState.pageSize));
    insightsStatsState.page = Math.max(0, Math.min(insightsStatsState.page, pages - 1));
    const start = insightsStatsState.page * insightsStatsState.pageSize;
    const shown = filtered.slice(start, start + insightsStatsState.pageSize);

    const arrowFor = (key) => {
      if (insightsStatsState.sortKey !== key) return '<span class="vx-ins-sortarr">↕</span>';
      return `<span class="vx-ins-sortarr is-on">${sortDir < 0 ? '↓' : '↑'}</span>`;
    };

    const renderTh = (c, rowSpan = 1) => {
      const sorted = insightsStatsState.sortKey === c.key;
      return `<th ${rowSpan > 1 ? `rowspan="${rowSpan}"` : ''} class="${sorted ? 'is-sorted' : ''}" aria-sort="${sorted ? (sortDir < 0 ? 'descending' : 'ascending') : 'none'}">
        <button type="button" class="vx-ins-sortbtn" data-ins-sort="${esc(c.key)}">${esc(c.label)} ${arrowFor(c.key)}</button>
      </th>`;
    };

    let theadHtml = '';
    if (colCfg.groups) {
      const row1Flat = colCfg.flat.map((c) => renderTh(c, 2)).join('');
      const row1Groups = colCfg.groups
        .map((g) => `<th colspan="${g.cols.length}" class="vx-ins-group-th">${esc(g.label)}</th>`)
        .join('');
      const row2Sub = colCfg.groups.flatMap((g) => g.cols).map((c) => renderTh(c, 1)).join('');
      theadHtml = `
        <tr>
          <th rowspan="2" class="vx-ins-namecol ${insightsStatsState.sortKey === 'name' ? 'is-sorted' : ''}"><button type="button" class="vx-ins-sortbtn" data-ins-sort="name">NAME ${arrowFor('name')}</button></th>
          <th rowspan="2" class="vx-ins-fxcol">NEXT FIXTURES</th>
          ${row1Flat}${row1Groups}
        </tr>
        <tr class="vx-ins-subrow">${row2Sub}</tr>
      `;
    } else {
      theadHtml = `
        <tr>
          <th class="vx-ins-namecol ${insightsStatsState.sortKey === 'name' ? 'is-sorted' : ''}"><button type="button" class="vx-ins-sortbtn" data-ins-sort="name">NAME ${arrowFor('name')}</button></th>
          <th class="vx-ins-fxcol">NEXT FIXTURES</th>
          ${colCfg.cols.map((c) => renderTh(c, 1)).join('')}
        </tr>
      `;
    }

    const fixFn = typeof window.vxFixtures === 'function' ? window.vxFixtures : () => '';
    const imgFn = typeof window.imgTag === 'function' ? window.imgTag : () => '';
    const badgeFn = typeof window.badgeTag === 'function' ? window.badgeTag : () => '';
    const stFn = insightAvailability;

    const isLoadingInitial = !shown.length && statsRequest;

    const tbodyHtml = shown.length
      ? shown
          .map((item) => {
            const cells = colCfg.cols
              .map((c) => {
                const raw = c.val(item);
                const sorted = insightsStatsState.sortKey === c.key;
                let cls = sorted ? 'is-sorted' : '';
                if (c.key === 'gvsxg' && raw !== null) {
                  if (raw > 0.005) cls += ' is-pos';
                  else if (raw < -0.005) cls += ' is-neg';
                }
                return `<td class="${cls}">${esc(c.fmt(raw))}</td>`;
              })
              .join('');

            if (entity === 'players') {
              const clubTag = badgeFn(item);
              const statusHtml = stFn(item);
              return `<tr>
                <td class="vx-player vx-ins-namecol">
                  <button type="button" class="vx-person vx-ins-person" data-ins-pid="${item.id}">
                    ${imgFn(item, 'vx-photo')}
                    <span class="vx-ins-pmeta">
                      <strong class="vx-pname-row"><span class="vx-pname-txt">${esc(item.name)}</span>${statusHtml}</strong>
                      <small>${clubTag}<span>${esc(item.position || '')} · ${insMoney(item.price_tenths)}</span></small>
                    </span>
                  </button>
                </td>
                <td class="vx-fixtures vx-ins-fxcol">${fixFn(item)}</td>
                ${cells}
              </tr>`;
            }

            const clubBadge = badgeFn({ team_id: item.id, team_short: item.team_short });
            return `<tr>
              <td class="vx-player vx-ins-namecol">
                <button type="button" class="vx-person vx-ins-person vx-ins-teamrow" data-ins-tid="${item.id}">
                  ${clubBadge}
                  <span class="vx-ins-pmeta">
                    <strong class="vx-pname-row"><span class="vx-pname-txt">${esc(item.name)}</span></strong>
                    <small>${esc(item.team_short || '')}</small>
                  </span>
                </button>
              </td>
              <td class="vx-fixtures vx-ins-fxcol">${fixFn({ team_id: item.id })}</td>
              ${cells}
            </tr>`;
          })
          .join('')
      : isLoadingInitial
        ? `<tr><td colspan="${colCfg.cols.length + 2}" class="vx-ins-empty">Loading ${entity} statistics…</td></tr>`
        : `<tr><td colspan="${colCfg.cols.length + 2}" class="vx-ins-empty">No ${entity} match your search or filter. <button type="button" class="vx-ins-resetbtn" id="vxInsEmptyReset">Reset</button></td></tr>`;

    const rateLabel = entity === 'teams' ? 'Per Match' : 'Per 90';
    const dMin = Math.min(insightsStatsState.draftMin, insightsStatsState.draftMax);
    const dMax = Math.max(insightsStatsState.draftMin, insightsStatsState.draftMax);
    const minPct = maxSeasonMins > 0 ? (dMin / maxSeasonMins) * 100 : 0;
    const maxPct = maxSeasonMins > 0 ? (dMax / maxSeasonMins) * 100 : 100;

    const filterDrawerHtml =
      entity === 'players' && insightsStatsState.filterOpen
        ? `<div class="vx-ins-backdrop" id="vxInsFilterBackdrop"></div>
           <aside class="vx-ins-drawer" id="vxInsFilterDrawer" role="dialog" aria-modal="true" aria-label="Filter players by minutes played">
             <div class="vx-ins-drawer-head">
               <h3>Filter Players</h3>
               <button type="button" class="vx-ins-drawer-close" id="vxInsDrawerClose" aria-label="Close filter">✕</button>
             </div>
             <div class="vx-ins-drawer-body">
               <div class="vx-ins-range-hdr">
                 <span>Minutes Played</span>
                 <strong id="vxInsRangeLabel">mins played: ${dMin} - ${dMax}</strong>
               </div>
               <div class="vx-ins-rangeslider">
                 <div class="vx-ins-range-track">
                   <div class="vx-ins-range-fill" id="vxInsRangeFill" style="left:${minPct.toFixed(1)}%;width:${Math.max(0, maxPct - minPct).toFixed(1)}%"></div>
                 </div>
                 <input type="range" id="vxInsSliderMin" min="0" max="${maxSeasonMins}" step="10" value="${dMin}" aria-label="Minimum minutes played">
                 <input type="range" id="vxInsSliderMax" min="0" max="${maxSeasonMins}" step="10" value="${dMax}" aria-label="Maximum minutes played">
               </div>
               <div class="vx-ins-range-nums">
                 <label>Min <input type="number" id="vxInsNumMin" min="0" max="${maxSeasonMins}" value="${dMin}"></label>
                 <label>Max <input type="number" id="vxInsNumMax" min="0" max="${maxSeasonMins}" value="${dMax}"></label>
               </div>
             </div>
             <div class="vx-ins-drawer-foot">
               <button type="button" class="vx-ins-btn-sec" id="vxInsDrawerReset">Reset</button>
               <button type="button" class="vx-ins-btn-pri" id="vxInsDrawerSave">Save</button>
             </div>
           </aside>`
        : '';

    const catOptions =
      entity === 'players'
        ? [
            ['attack', 'ATTACK'],
            ['defence', 'DEFENCE'],
            ['goalkeeping', 'GOALKEEPING'],
          ]
        : [
            ['attack', 'ATTACK'],
            ['defence', 'DEFENCE'],
          ];

    const minsChipHtml =
      entity === 'players' && insightsStatsState.minsActive
        ? `<span class="vx-ins-minchip">mins played: ${insightsStatsState.minMins} - ${insightsStatsState.maxMins}<button type="button" id="vxInsClearMins" aria-label="Clear minutes filter">✕</button></span>`
        : '';

    const attackNoteHtml =
      entity === 'players' && category === 'attack'
        ? `<span class="vx-ins-note">Conv % includes blocked shots</span>`
        : '';

    if (!wrap._vxInsBuilt) {
      wrap.innerHTML = `
        <div class="vx-ins-row1">
          <div class="vx-ins-entity-tabs" role="tablist" aria-label="Stats entity">
            <button type="button" class="vx-ins-entity" data-ins-entity="players" role="tab">PLAYERS</button>
            <span class="vx-ins-sep" aria-hidden="true">|</span>
            <button type="button" class="vx-ins-entity" data-ins-entity="teams" role="tab">TEAMS</button>
          </div>
          <div class="vx-ins-searchstack">
            <div class="vx-ins-searchbox">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
              <input id="vxInsSearch" type="text" placeholder="Search players or teams" aria-label="Search players or teams">
            </div>
            <button type="button" id="vxInsRateToggle" class="vx-ins-ratetoggle">
              <span class="vx-ins-dot" aria-hidden="true"></span>
              <span id="vxInsRateLabel"></span>
            </button>
          </div>
        </div>

        <div class="vx-ins-row2">
          <div class="vx-ins-row2-left">
            <select id="vxInsCat" class="vx-ins-catselect" aria-label="Statistics category"></select>
            <button type="button" id="vxInsFilterBtn" class="vx-ins-filterbtn" aria-label="Filter players by minutes">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/></svg>
              <span>Filter</span>
            </button>
            <button type="button" id="vxInsRefreshBtn" class="vx-ins-filterbtn" aria-label="Refresh statistics" title="Refresh statistics">↻ Refresh</button>
            <span id="vxInsMetaSlot" class="vx-ins-meta"></span>
          </div>
        </div>

        <div class="vx-ins-scroll" tabindex="0" aria-label="Scrollable insights statistics">
          <table class="vx-table vx-ins-table">
            <thead id="vxInsThead"></thead>
            <tbody id="vxInsTbody"></tbody>
          </table>
        </div>

        <div class="vx-bottom vx-ins-bottom">
          <label>Rows per page
            <select id="vxInsPageSize" aria-label="Rows per page">
              ${[25, 50, 100].map((n) => `<option value="${n}">${n}</option>`).join('')}
            </select>
          </label>
          <span id="vxInsCount"></span>
          <span class="vx-space"></span>
          <span id="vxInsPageInfo"></span>
          <button type="button" class="vx-btn" id="vxInsPrev">‹ Prev</button>
          <button type="button" class="vx-btn" id="vxInsNext">Next ›</button>
        </div>
        <div id="vxInsDrawerSlot"></div>
      `;
      wrap._vxInsBuilt = true;
      bindInsightsStatsEvents(wrap);
    }

    wrap.querySelectorAll('[data-ins-entity]').forEach((btn) => {
      const isAct = btn.dataset.insEntity === entity;
      btn.classList.toggle('is-active', isAct);
      btn.setAttribute('aria-selected', String(isAct));
    });

    const searchInput = wrap.querySelector('#vxInsSearch');
    if (searchInput && document.activeElement !== searchInput && searchInput.value !== insightsStatsState.q) {
      searchInput.value = insightsStatsState.q;
    }

    const rateToggle = wrap.querySelector('#vxInsRateToggle');
    if (rateToggle) {
      rateToggle.classList.toggle('is-blue', Boolean(insightsStatsState.per90));
      rateToggle.setAttribute('aria-pressed', String(Boolean(insightsStatsState.per90)));
    }
    const rateLabelEl = wrap.querySelector('#vxInsRateLabel');
    if (rateLabelEl && rateLabelEl.textContent !== rateLabel) rateLabelEl.textContent = rateLabel;

    const catSel = wrap.querySelector('#vxInsCat');
    if (catSel) {
      const catSig = catOptions.map(([v]) => v).join(',');
      if (catSel.dataset.catSig !== catSig) {
        catSel.dataset.catSig = catSig;
        catSel.innerHTML = catOptions.map(([val, lbl]) => `<option value="${val}">${lbl}</option>`).join('');
      }
      catSel.value = category;
    }

    const filterBtn = wrap.querySelector('#vxInsFilterBtn');
    if (filterBtn) {
      filterBtn.hidden = entity !== 'players';
      filterBtn.classList.toggle('is-active', Boolean(insightsStatsState.minsActive));
    }

    const refresh = wrap.querySelector('#vxInsRefreshBtn');
    if (refresh) {
      refresh.disabled = !!statsRequest;
      refresh.textContent = statsRequest ? 'Refreshing…' : '↻ Refresh';
    }
    const snapshotWeek = insightsStatsState.advData?.max_gw;
    const advancedNote = snapshotWeek ? `<span class="vx-ins-note">Advanced stats through GW${esc(snapshotWeek)}</span>` : '';
    const fixtureNote = state.teamMatrix?.stale_diagnostic?.reason;
    const metaSlot = wrap.querySelector('#vxInsMetaSlot');
    if (metaSlot) metaSlot.innerHTML = `${minsChipHtml}${attackNoteHtml}${advancedNote}${fixtureNote ? `<span role="status">${esc(fixtureNote)}</span>` : ''}${statsError ? `<span role="status">${esc(statsError)}</span>` : ''}`;

    const theadEl = wrap.querySelector('#vxInsThead');
    const tbodyEl = wrap.querySelector('#vxInsTbody');
    if (theadEl) theadEl.innerHTML = theadHtml;
    if (tbodyEl) tbodyEl.innerHTML = tbodyHtml;

    const psSel = wrap.querySelector('#vxInsPageSize');
    if (psSel) psSel.value = String(insightsStatsState.pageSize);
    const countEl = wrap.querySelector('#vxInsCount');
    if (countEl) countEl.textContent = `${filtered.length} ${entity}`;
    const pageInfoEl = wrap.querySelector('#vxInsPageInfo');
    if (pageInfoEl) pageInfoEl.textContent = `Page ${insightsStatsState.page + 1} of ${pages}`;
    const prevBtn = wrap.querySelector('#vxInsPrev');
    if (prevBtn) prevBtn.disabled = insightsStatsState.page === 0;
    const nextBtn = wrap.querySelector('#vxInsNext');
    if (nextBtn) nextBtn.disabled = insightsStatsState.page >= pages - 1;

    const drawerSlot = wrap.querySelector('#vxInsDrawerSlot');
    if (drawerSlot) {
      const drawerActive = Boolean(entity === 'players' && insightsStatsState.filterOpen);
      const hasOpenDrawer = Boolean(drawerSlot.querySelector('#vxInsFilterDrawer'));
      if (!drawerActive) {
        if (hasOpenDrawer) drawerSlot.innerHTML = '';
      } else if (!hasOpenDrawer || Number(drawerSlot.dataset.maxMins || 0) !== maxSeasonMins) {
        drawerSlot.dataset.maxMins = String(maxSeasonMins);
        drawerSlot.innerHTML = filterDrawerHtml;
      }
    }
  }

  function bindInsightsStatsEvents(wrap) {
    if (wrap._vxInsBound) return;
    wrap._vxInsBound = true;

    const getMaxMins = () => Number(insightsStatsState.maxSeasonMins) || 1440;

    const syncDrawerUi = () => {
      const maxSeasonMins = getMaxMins();
      const a = Math.max(0, Math.min(maxSeasonMins, Number(insightsStatsState.draftMin) || 0));
      const b = Math.max(0, Math.min(maxSeasonMins, Number(insightsStatsState.draftMax) || 0));
      const lo = Math.min(a, b);
      const hi = Math.max(a, b);
      const lbl = wrap.querySelector('#vxInsRangeLabel');
      if (lbl) lbl.textContent = `mins played: ${lo} - ${hi}`;
      const fill = wrap.querySelector('#vxInsRangeFill');
      if (fill) {
        const lp = maxSeasonMins > 0 ? (lo / maxSeasonMins) * 100 : 0;
        const hp = maxSeasonMins > 0 ? (hi / maxSeasonMins) * 100 : 100;
        fill.style.left = `${lp.toFixed(1)}%`;
        fill.style.width = `${Math.max(0, hp - lp).toFixed(1)}%`;
      }
      const nMin = wrap.querySelector('#vxInsNumMin');
      const nMax = wrap.querySelector('#vxInsNumMax');
      if (nMin && document.activeElement !== nMin) nMin.value = String(lo);
      if (nMax && document.activeElement !== nMax) nMax.value = String(hi);
    };

    wrap.addEventListener('click', async (e) => {
      const t = e.target;
      if (!(t instanceof Element)) return;

      const entityBtn = t.closest('[data-ins-entity]');
      if (entityBtn) {
        const nextEntity = entityBtn.dataset.insEntity;
        if (!nextEntity || insightsStatsState.entity === nextEntity) return;
        insightsStatsState.entity = nextEntity;
        if (nextEntity === 'teams' && insightsStatsState.category === 'goalkeeping') {
          insightsStatsState.category = 'attack';
        }
        insightsStatsState.filterOpen = false;
        insightsStatsState.page = 0;
        const cfg = insGetColumns(insightsStatsState.entity, insightsStatsState.category);
        insightsStatsState.sortKey = cfg.defaultSort;
        insightsStatsState.sortDir = -1;
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsRateToggle')) {
        insightsStatsState.per90 = !insightsStatsState.per90;
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsFilterBtn')) {
        const maxSeasonMins = getMaxMins();
        insightsStatsState.draftMin = insightsStatsState.minsActive ? insightsStatsState.minMins : 0;
        insightsStatsState.draftMax = insightsStatsState.minsActive ? insightsStatsState.maxMins : maxSeasonMins;
        insightsStatsState.filterOpen = true;
        renderInsightsStatsPanel();
        return;
      }

      const refreshBtn = t.closest('#vxInsRefreshBtn');
      if (refreshBtn) {
        if (statsRequest) return;
        loadInsightsStats(true);
        loadInsightsFixtures(true);
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsClearMins')) {
        insightsStatsState.minsActive = false;
        insightsStatsState.minMins = 0;
        insightsStatsState.maxMins = getMaxMins();
        insightsStatsState.page = 0;
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsEmptyReset')) {
        insightsStatsState.q = '';
        insightsStatsState.minsActive = false;
        insightsStatsState.minMins = 0;
        insightsStatsState.maxMins = getMaxMins();
        insightsStatsState.page = 0;
        const searchEl = wrap.querySelector('#vxInsSearch');
        if (searchEl) searchEl.value = '';
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsFilterBackdrop') || t.closest('#vxInsDrawerClose')) {
        insightsStatsState.filterOpen = false;
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsDrawerReset')) {
        const maxSeasonMins = getMaxMins();
        insightsStatsState.minsActive = false;
        insightsStatsState.minMins = 0;
        insightsStatsState.maxMins = maxSeasonMins;
        insightsStatsState.draftMin = 0;
        insightsStatsState.draftMax = maxSeasonMins;
        insightsStatsState.filterOpen = false;
        insightsStatsState.page = 0;
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsDrawerSave')) {
        const maxSeasonMins = getMaxMins();
        const a = Math.max(0, Math.min(maxSeasonMins, Number(insightsStatsState.draftMin) || 0));
        const b = Math.max(0, Math.min(maxSeasonMins, Number(insightsStatsState.draftMax) || 0));
        insightsStatsState.minMins = Math.min(a, b);
        insightsStatsState.maxMins = Math.max(a, b);
        insightsStatsState.minsActive = insightsStatsState.minMins > 0 || insightsStatsState.maxMins < maxSeasonMins;
        insightsStatsState.filterOpen = false;
        insightsStatsState.page = 0;
        renderInsightsStatsPanel();
        return;
      }

      const sortBtn = t.closest('[data-ins-sort]');
      if (sortBtn) {
        const key = sortBtn.dataset.insSort;
        if (!key) return;
        if (insightsStatsState.sortKey === key) {
          insightsStatsState.sortDir = -insightsStatsState.sortDir;
        } else {
          insightsStatsState.sortKey = key;
          insightsStatsState.sortDir = key === 'name' ? 1 : -1;
        }
        insightsStatsState.page = 0;
        renderInsightsStatsPanel();
        return;
      }

      const pBtn = t.closest('[data-ins-pid]');
      if (pBtn) {
        const pid = Number(pBtn.dataset.insPid);
        if (pid && typeof window.mpProfile === 'function') {
          window.mpProfile(pid, 'player');
        }
        return;
      }

      const tBtn = t.closest('[data-ins-tid]');
      if (tBtn) {
        const tid = Number(tBtn.dataset.insTid);
        const team = insGetTeamRows().find(row => row.id === tid);
        if (team) {
          $('#modalBody').innerHTML = `<h2>${esc(team.name)}</h2>${vxFixtures(team)}<button type="button" class="btn" onclick="closeModal()">Close</button>`;
          $('#modal').classList.add('show');
        }
        return;
      }

      if (t.closest('#vxInsPrev')) {
        insightsStatsState.page = Math.max(0, insightsStatsState.page - 1);
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsNext')) {
        insightsStatsState.page += 1;
        renderInsightsStatsPanel();
      }
    });

    wrap.addEventListener('change', (e) => {
      const t = e.target;
      if (!(t instanceof Element)) return;

      if (t.id === 'vxInsCat') {
        insightsStatsState.category = t.value;
        const cfg = insGetColumns(insightsStatsState.entity, insightsStatsState.category);
        insightsStatsState.sortKey = cfg.defaultSort;
        insightsStatsState.sortDir = -1;
        insightsStatsState.page = 0;
        renderInsightsStatsPanel();
        return;
      }

      if (t.id === 'vxInsPageSize') {
        insightsStatsState.pageSize = Number(t.value) || 25;
        insightsStatsState.page = 0;
        renderInsightsStatsPanel();
      }
    });

    wrap.addEventListener('input', (e) => {
      const t = e.target;
      if (!(t instanceof Element)) return;

      if (t.id === 'vxInsSearch') {
        insightsStatsState.q = t.value;
        insightsStatsState.page = 0;
        clearTimeout(insSearchTimer);
        insSearchTimer = setTimeout(() => {
          insSearchTimer = 0;
          if (!forecastState.open && document.querySelector('#playerinsights.active')) {
            renderInsightsStatsPanel();
          }
        }, 90);
        return;
      }

      const maxSeasonMins = getMaxMins();
      const sMin = wrap.querySelector('#vxInsSliderMin');
      const sMax = wrap.querySelector('#vxInsSliderMax');

      if (t.id === 'vxInsSliderMin') {
        const v = Number(t.value);
        insightsStatsState.draftMin = Math.min(v, Number(sMax?.value ?? maxSeasonMins));
        t.value = String(insightsStatsState.draftMin);
        syncDrawerUi();
      } else if (t.id === 'vxInsSliderMax') {
        const v = Number(t.value);
        insightsStatsState.draftMax = Math.max(v, Number(sMin?.value ?? 0));
        t.value = String(insightsStatsState.draftMax);
        syncDrawerUi();
      } else if (t.id === 'vxInsNumMin') {
        const v = Math.max(0, Math.min(maxSeasonMins, Number(t.value) || 0));
        insightsStatsState.draftMin = v;
        if (sMin) sMin.value = String(Math.min(v, Number(sMax?.value ?? maxSeasonMins)));
        syncDrawerUi();
      } else if (t.id === 'vxInsNumMax') {
        const v = Math.max(0, Math.min(maxSeasonMins, Number(t.value) || 0));
        insightsStatsState.draftMax = v;
        if (sMax) sMax.value = String(Math.max(v, Number(sMin?.value ?? 0)));
        syncDrawerUi();
      }
    });
  }

  window.vxSyncPlayerInsights = function (id) {
    if (id === 'playerinsights') {
      ensureInsightsModeBar();
      if (forecastState.open) ensurePlayerForecastData();
      else {
        loadInsightsStats();
        loadInsightsFixtures();
      }
      scheduleInsightsRender();
    }
    syncPlayerForecastControls(id);
  };
})();
