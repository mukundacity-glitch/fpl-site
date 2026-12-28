/* ==========================================================================
   FIX C — Price Watch Live FPL Redesign (#prices page ONLY)
   Strictly scoped to #prices. Instant revert via UI_FIX_C_ENABLED = False.
   ========================================================================== */
(() => {
  'use strict';
  if (!window.VX_UI_FIX_C) return;

  const fcState = {
    pos: 'ALL',
    q: '',
    scope: 'all',
    riseTeam: 'ALL',
    fallTeam: 'ALL',
    riseSort: 'pct',
    riseDir: -1,
    fallSort: 'pct',
    fallDir: -1,
    risePage: 0,
    fallPage: 0,
    pageSize: computePageSize(),
    data: null,
    fetchedAtMs: 0,
    serverOffsetMs: 0,
    loading: false,
    error: null,
    clockTimer: null,
    inFlight: null,
    _qTimer: null,
  };

  function computePageSize() {
    return 16;
  }

  function escHtml(v) {
    if (typeof window.esc === 'function') return window.esc(v);
    return String(v ?? '').replace(/[&<>"']/g, (m) => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]
    ));
  }

  function formatMoneyShort(tenths) {
    const n = Number(tenths);
    if (!Number.isFinite(n)) return '£0.0';
    return '£' + (n / 10).toFixed(1);
  }

  function getSquadIds() {
    try {
      const sq = window.state?.squad;
      if (!Array.isArray(sq)) return new Set();
      return new Set(sq.map((p) => Number(p.id)).filter((id) => Number.isFinite(id) && id > 0));
    } catch (_e) {
      return new Set();
    }
  }

  async function fetchLivePrices(force = false) {
    const age = Date.now() - fcState.fetchedAtMs;
    if (!force && fcState.data && age < 15000) {
      return fcState.data;
    }
    if (!force && fcState.inFlight) {
      return fcState.inFlight;
    }
    const url = '/api/live-prices' + (force ? '?refresh=1&_=' + Date.now() : '');
    const req = fetch(url, { cache: 'no-store' })
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = await res.json();
        if (!json || !Array.isArray(json.elements)) {
          throw new Error('Live FPL price feed returned unexpected data');
        }
        const nowMs = Date.now();
        fcState.data = json;
        fcState.fetchedAtMs = nowMs;
        fcState.error = null;
        if (typeof json.server_time === 'number' && Number.isFinite(json.server_time)) {
          fcState.serverOffsetMs = json.server_time * 1000 - nowMs;
        }
        return json;
      })
      .finally(() => {
        if (fcState.inFlight === req) fcState.inFlight = null;
      });
    fcState.inFlight = req;
    return req;
  }

  function getSyncedNowMs() {
    return Date.now() + (Number.isFinite(fcState.serverOffsetMs) ? fcState.serverOffsetMs : 0);
  }

  function resolveNextPriceChangeMs(deadlines, nowMs) {
    if (Array.isArray(deadlines)) {
      const parsed = deadlines
        .map((d) => Date.parse(d))
        .filter((ts) => Number.isFinite(ts))
        .sort((a, b) => a - b);
      const next = parsed.find((ts) => ts > nowMs);
      if (next) return next;
    }
    // Fallback strictly to next 00:00:00 UTC boundary matching FPL daily cycle
    const d = new Date(nowMs);
    return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate() + 1, 0, 0, 0, 0);
  }

  function formatCountdown(ms) {
    const totalSec = Math.max(0, Math.floor(ms / 1000));
    const hrs = Math.floor(totalSec / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;
    return [hrs, mins, secs].map((n) => String(n).padStart(2, '0')).join(':');
  }

  function updateClocks() {
    const root = document.getElementById('prices');
    if (!root || !root.classList.contains('active')) return;
    const nowMs = getSyncedNowMs();
    const nowDate = new Date(nowMs);

    const hours = (nowDate.getHours() % 12) + nowDate.getMinutes() / 60 + nowDate.getSeconds() / 3600;
    const minutes = nowDate.getMinutes() + nowDate.getSeconds() / 60;
    const seconds = nowDate.getSeconds();

    const hrHand = root.querySelector('.vx-fc-hand-hr');
    const minHand = root.querySelector('.vx-fc-hand-min');
    const secHand = root.querySelector('.vx-fc-hand-sec');
    if (hrHand) hrHand.setAttribute('transform', `rotate(${(hours * 30).toFixed(2)} 50 50)`);
    if (minHand) minHand.setAttribute('transform', `rotate(${(minutes * 6).toFixed(2)} 50 50)`);
    if (secHand) secHand.setAttribute('transform', `rotate(${(seconds * 6).toFixed(2)} 50 50)`);

    const cdEl = root.querySelector('.vx-fc-countdown');
    if (cdEl) {
      const targetMs = resolveNextPriceChangeMs(fcState.data?.deadlines, nowMs);
      cdEl.textContent = formatCountdown(targetMs - nowMs);
    }
    const localTimeEl = root.querySelector('.vx-fc-localTime');
    if (localTimeEl) {
      localTimeEl.textContent = nowDate.toLocaleTimeString([], {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      });
    }
  }

  function ensureClockTimer() {
    if (fcState.clockTimer) return;
    fcState.clockTimer = setInterval(() => {
      const root = document.getElementById('prices');
      if (!root || !root.classList.contains('active')) return;
      updateClocks();
    }, 1000);
  }

  function buildAnalogClockSvg() {
    const ticks = [];
    for (let i = 0; i < 12; i += 1) {
      const major = i % 3 === 0;
      const y1 = major ? 9 : 11;
      const y2 = major ? 16 : 15;
      ticks.push(
        `<line x1="50" y1="${y1}" x2="50" y2="${y2}" transform="rotate(${i * 30} 50 50)" class="vx-fc-tick ${major ? 'is-major' : ''}" />`
      );
    }
    return `<svg class="vx-fc-analog" viewBox="0 0 100 100" role="img" aria-label="Real-time analog clock">
      <circle cx="50" cy="50" r="46" class="vx-fc-dialOuter" />
      <circle cx="50" cy="50" r="42" class="vx-fc-dialInner" />
      ${ticks.join('')}
      <line x1="50" y1="50" x2="50" y2="26" class="vx-fc-hand-hr" />
      <line x1="50" y1="50" x2="50" y2="17" class="vx-fc-hand-min" />
      <line x1="50" y1="58" x2="50" y2="13" class="vx-fc-hand-sec" />
      <circle cx="50" cy="50" r="3.4" class="vx-fc-centerPin" />
    </svg>`;
  }

  function buildPlayerCell(p) {
    const code = String(p.code || '').replace(/[^0-9]/g, '');
    const pic = code
      ? `https://resources.premierleague.com/premierleague25/photos/players/110x140/${code}.png`
      : '/silhouette.svg';
    const badgeSrc = (Array.isArray(p.badge_urls) && p.badge_urls[0])
      ? p.badge_urls[0]
      : (p.team_code ? `https://resources.premierleague.com/premierleague/badges/100/t${p.team_code}.png` : `/api/jersey/${encodeURIComponent(p.team_short || 'ARS')}.svg`);
    const statusHtml = typeof window.vxStatusIcon === 'function' ? window.vxStatusIcon(p) : '';
    const priceTxt = `${p.team_short || ''} | ${formatMoneyShort(p.price_tenths)}`;

    return `<div class="vx-fc-playerCell" role="button" tabindex="0" onclick="if(typeof mpProfile==='function')mpProfile(${Number(p.id)},'player')">
      <img class="vx-fc-pic" src="${escHtml(pic)}" onerror="this.onerror=null;this.src='/silhouette.svg'" alt="" loading="lazy">
      <img class="vx-fc-crest" src="${escHtml(badgeSrc)}" onerror="this.style.visibility='hidden'" alt="${escHtml(p.team_short || '')}" loading="lazy">
      <div class="vx-fc-pMeta">
        <div class="vx-fc-pLine1">
          <span class="vx-fc-pName">${statusHtml}${escHtml(p.name || '')}</span>
          <span class="vx-fc-pPrice">${escHtml(priceTxt)}</span>
        </div>
        <div class="vx-fc-pLine2">
          <span class="vx-fc-pPos pos-${escHtml(p.position || '')}">${escHtml(p.position || '')}</span>
        </div>
      </div>
    </div>`;
  }

  function buildTeamCell(p) {
    const badgeSrc = (Array.isArray(p.badge_urls) && p.badge_urls[0])
      ? p.badge_urls[0]
      : (p.team_code ? `https://resources.premierleague.com/premierleague/badges/100/t${p.team_code}.png` : '');
    return `<div class="vx-fc-teamCell" title="${escHtml(p.team_name || p.team_short || '')}">
      ${badgeSrc ? `<img class="vx-fc-teamLogo" src="${escHtml(badgeSrc)}" onerror="this.style.display='none'" alt="" loading="lazy">` : ''}
      <span>${escHtml(p.team_short || '—')}</span>
    </div>`;
  }

  function sortRows(rows, sortKey, dir, isRise) {
    const list = rows.slice();
    list.sort((a, b) => {
      let va = 0;
      let vb = 0;
      if (sortKey === 'own') {
        va = Number(a.selected_by_percent) || 0;
        vb = Number(b.selected_by_percent) || 0;
      } else if (sortKey === 'pred') {
        va = Number(a.projected_percent) || 0;
        vb = Number(b.projected_percent) || 0;
        if (!isRise && dir < 0) return va - vb; // most negative first when desc on fallers
        if (!isRise && dir > 0) return vb - va;
      } else if (sortKey === 'hr') {
        va = Number(a.hourly_change) || 0;
        vb = Number(b.hourly_change) || 0;
        if (!isRise && dir < 0) return va - vb;
        if (!isRise && dir > 0) return vb - va;
      } else {
        // Default: Progress magnitude
        va = isRise ? (Number(a.price_change_percent) || 0) : Math.abs(Number(a.price_change_percent) || 0);
        vb = isRise ? (Number(b.price_change_percent) || 0) : Math.abs(Number(b.price_change_percent) || 0);
      }
      if (va !== vb) return dir * (va - vb);
      return (Number(b.selected_by_percent) || 0) - (Number(a.selected_by_percent) || 0);
    });
    return list;
  }

  function formatSignedPct(val, decimals = 1) {
    const n = Number(val);
    if (!Number.isFinite(n)) return '—';
    const fixed = n.toFixed(decimals);
    if (n > 0 && !fixed.startsWith('+')) return '+' + fixed + '%';
    return fixed + '%';
  }

  function renderHalfTable(options) {
    const {
      isRise,
      title,
      rows,
      teams,
      selectedTeam,
      sortKey,
      sortDir,
      page,
      pageSize,
    } = options;

    const sideKey = isRise ? 'rise' : 'fall';
    const toneCls = isRise ? 'is-rise' : 'is-fall';
    const filtered = selectedTeam === 'ALL'
      ? rows
      : rows.filter((p) => String(p.team) === String(selectedTeam));
    const sorted = sortRows(filtered, sortKey, sortDir, isRise);

    const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
    const safePage = Math.min(page, totalPages - 1);
    if (isRise) fcState.risePage = safePage;
    else fcState.fallPage = safePage;
    const visible = sorted.slice(safePage * pageSize, (safePage + 1) * pageSize);

    const thSortBtn = (key, labelHtml) => {
      const active = sortKey === key;
      const arrow = active ? (sortDir < 0 ? ' ↓' : ' ↑') : '';
      return `<button type="button" class="vx-fc-sortBtn ${active ? 'is-on' : ''}" data-vx-fc-sort="${sideKey}:${key}">${labelHtml}${arrow}</button>`;
    };

    const teamOptionsHtml = [
      `<option value="ALL" ${selectedTeam === 'ALL' ? 'selected' : ''}>All Team</option>`,
      ...teams.map((t) => `<option value="${escHtml(t.id)}" ${String(selectedTeam) === String(t.id) ? 'selected' : ''}>${escHtml(t.name)} (${escHtml(t.short_name)})</option>`),
    ].join('');

    return `<section class="vx-fc-half ${toneCls}">
      <div class="vx-fc-halfHead">
        <div class="vx-fc-halfTitle">
          <span class="vx-fc-halfDot" aria-hidden="true"></span>
          <h3>${escHtml(title)}</h3>
        </div>
        <span class="vx-fc-countBadge">${sorted.length} players</span>
      </div>
      <div class="vx-fc-tableWrap">
        <table class="vx-fc-tbl">
          <colgroup>
            <col class="col-player">
            <col class="col-own">
            <col class="col-team">
            <col class="col-progress">
            <col class="col-pred">
            <col class="col-hourly">
          </colgroup>
          <thead>
            <tr>
              <th class="col-player">Player</th>
              <th class="col-own num">${thSortBtn('own', 'Own %')}</th>
              <th class="col-team">
                <select class="vx-fc-teamSelect" data-vx-fc-team="${sideKey}" aria-label="${escHtml(title)} Team Filter">
                  ${teamOptionsHtml}
                </select>
              </th>
              <th class="col-progress">${thSortBtn('pct', 'Progress')}</th>
              <th class="col-pred num">${thSortBtn('pred', 'Prediction')}</th>
              <th class="col-hourly num">
                <button type="button" class="vx-fc-sortBtn vx-fc-hourlyBtn ${sortKey === 'hr' ? 'is-on' : ''}" data-vx-fc-sort="${sideKey}:hr" title="Hourly percentage change">
                  <span class="vx-fc-hourlyLbl">Hourly${sortKey === 'hr' ? (sortDir < 0 ? ' ↓' : ' ↑') : ''}</span>
                  <span class="vx-fc-deltaBox">Δ/Hr</span>
                </button>
              </th>
            </tr>
          </thead>
          <tbody>
            ${visible.map((p) => {
              const pct = Number(p.price_change_percent ?? 0);
              const absPct = Math.abs(pct);
              const barWidth = absPct > 0 ? Math.max(3, Math.min(100, absPct)).toFixed(1) : '0.0';
              const pctDisplay = `${pct.toFixed(1)}%`;
              const predVal = p.projected_percent;
              const predDisplay = predVal != null && Number.isFinite(Number(predVal))
                ? `${Number(predVal).toFixed(1)}%`
                : '—';
              const hrVal = Number(p.hourly_change);
              const hrDisplay = Number.isFinite(hrVal) ? formatSignedPct(hrVal, 2) : '—';
              const hrCls = hrVal > 0 ? 'is-pos' : hrVal < 0 ? 'is-neg' : 'is-flat';
              const predCls = (Number(predVal) || 0) >= 100
                ? 'is-hot-rise'
                : (Number(predVal) || 0) <= -100
                  ? 'is-hot-fall'
                  : '';
              return `<tr>
                <td class="col-player">${buildPlayerCell(p)}</td>
                <td class="col-own num">${(Number(p.selected_by_percent) || 0).toFixed(1)}%</td>
                <td class="col-team">${buildTeamCell(p)}</td>
                <td class="col-progress">
                  <div class="vx-fc-progCell ${toneCls}">
                    <div class="vx-fc-progPct">${escHtml(pctDisplay)}</div>
                    <div class="vx-fc-barTrack" aria-hidden="true">
                      <span class="vx-fc-barFill ${toneCls}" style="width:${barWidth}%"></span>
                    </div>
                  </div>
                </td>
                <td class="col-pred num ${predCls}">${escHtml(predDisplay)}</td>
                <td class="col-hourly num ${hrCls}">${escHtml(hrDisplay)}</td>
              </tr>`;
            }).join('') || `<tr><td colspan="6" class="vx-fc-empty">No ${isRise ? 'rising' : 'falling'} players match your filters.</td></tr>`}
          </tbody>
        </table>
      </div>
      <div class="vx-fc-halfFoot">
        <span class="vx-fc-footNote">Official FPL Price Progress</span>
        <div class="vx-fc-pager">
          <button type="button" data-vx-fc-pg="${sideKey}:-1" ${safePage === 0 ? 'disabled' : ''}>‹ Prev</button>
          <span>${safePage + 1} / ${totalPages}</span>
          <button type="button" data-vx-fc-pg="${sideKey}:1" ${safePage >= totalPages - 1 ? 'disabled' : ''}>Next ›</button>
        </div>
      </div>
    </section>`;
  }

  function renderView() {
    const root = document.getElementById('prices');
    if (!root) return;
    fcState.pageSize = computePageSize();
    if (window.VX_UI_ZZ && typeof window.syncWorkspaceState === 'function') {
      try { window.syncWorkspaceState(); } catch (_e) {}
    }

    const data = fcState.data;
    if (!data && fcState.error) {
      root.innerHTML = `<div class="vx-fc-shell">
        <div class="vx-fc-errorBox">
          <p>${escHtml(fcState.error)}</p>
          <button type="button" class="btn primary" data-vx-fc-refresh="1">↻ Retry Live FPL Sync</button>
        </div>
      </div>`;
      root.querySelector('[data-vx-fc-refresh]')?.addEventListener('click', () => window.vxFixCRefresh());
      return;
    }

    if (!data) {
      root.innerHTML = `<div class="vx-fc-shell">
        <div class="vx-fc-loadingBox" aria-busy="true">
          <div class="vx-fc-spinner" aria-hidden="true"></div>
          <span>Syncing live Official FPL price feed…</span>
        </div>
      </div>`;
      return;
    }

    const elements = data.elements || [];
    const teams = data.teams || [];
    const squadIds = getSquadIds();
    const useSquad = fcState.scope === 'squad' && squadIds.size > 0;
    const q = fcState.q.trim().toLowerCase();

    const filteredPool = elements.filter((p) => {
      if (useSquad && !squadIds.has(Number(p.id))) return false;
      if (fcState.pos !== 'ALL' && p.position !== fcState.pos) return false;
      if (q) {
        const hay = `${p.name || ''} ${p.first_name || ''} ${p.second_name || ''} ${p.team_short || ''} ${p.team_name || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const risers = filteredPool.filter((p) => {
      const pct = p.price_change_percent;
      if (pct != null && Number.isFinite(Number(pct))) {
        const n = Number(pct);
        if (n > 0) return true;
        if (n === 0 && ((Number(p.projected_percent) || 0) > 0 || (Number(p.hourly_change) || 0) > 0)) return true;
        return false;
      }
      return (Number(p.transfers_in_event) || 0) > (Number(p.transfers_out_event) || 0);
    });

    const fallers = filteredPool.filter((p) => {
      const pct = p.price_change_percent;
      if (pct != null && Number.isFinite(Number(pct))) {
        const n = Number(pct);
        if (n < 0) return true;
        if (n === 0 && ((Number(p.projected_percent) || 0) < 0 || (Number(p.hourly_change) || 0) < 0)) return true;
        return false;
      }
      return (Number(p.transfers_out_event) || 0) > (Number(p.transfers_in_event) || 0);
    });

    const nowMs = getSyncedNowMs();
    const nextDlMs = resolveNextPriceChangeMs(data.deadlines, nowMs);
    const countdownText = formatCountdown(nextDlMs - nowMs);
    const updatedStr = data.last_updated
      ? new Date(data.last_updated).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : '';

    const searchIconSvg = `<svg class="vx-fc-searchIcon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7.5"/><path d="m20 20-3.8-3.8"/></svg>`;

    root.innerHTML = `<div class="vx-fc-shell">
      ${window.VX_UI_ZZ ? '' : `<div class="vx-fc-headBox"><h2>Price Watch</h2></div>`}

      <section class="vx-fc-clockBox" aria-label="Next Official FPL Price Change Clock">
        <div class="vx-fc-clockCenter">
          <div class="vx-fc-analogWrap">
            ${buildAnalogClockSvg()}
          </div>
          <div class="vx-fc-countdownWrap">
            <div class="vx-fc-nextLabel">Next Price Change</div>
            <div class="vx-fc-countdown" aria-live="off">${escHtml(countdownText)}</div>
            <div class="vx-fc-syncMeta">
              <span class="vx-fc-liveDot" aria-hidden="true"></span>
              <span>Official FPL API Live${updatedStr ? ` · Updated ${escHtml(updatedStr)}` : ''}</span>
              <span class="vx-fc-sep" aria-hidden="true">·</span>
              <span class="vx-fc-localTime" aria-hidden="true"></span>
            </div>
          </div>
        </div>
      </section>

      <section class="vx-fc-controlsBox" aria-label="Search and position filter">
        <div class="vx-fc-searchBlock">
          <div class="vx-fc-searchWrap">
            ${searchIconSvg}
            <input id="vxFcSearch" type="search" class="vx-fc-searchInput" placeholder="Players Search" value="${escHtml(fcState.q)}" autocomplete="off" aria-label="Players Search">
            ${fcState.q ? `<button type="button" class="vx-fc-clearSearch" data-vx-fc-clear="1" aria-label="Clear search">×</button>` : ''}
          </div>
          <select id="vxFcPosSelect" class="vx-fc-posSelect" aria-label="Filter by position">
            <option value="ALL" ${fcState.pos === 'ALL' ? 'selected' : ''}>All Players</option>
            <option value="GK" ${fcState.pos === 'GK' ? 'selected' : ''}>GK</option>
            <option value="DEF" ${fcState.pos === 'DEF' ? 'selected' : ''}>DEF</option>
            <option value="MID" ${fcState.pos === 'MID' ? 'selected' : ''}>MID</option>
            <option value="FWD" ${fcState.pos === 'FWD' ? 'selected' : ''}>FWD</option>
          </select>
        </div>
        <div class="vx-fc-controlsRight">
          ${squadIds.size ? `<div class="vx-fc-segs">
            <button type="button" class="${!useSquad ? 'is-on' : ''}" data-vx-fc-scope="all">All PL</button>
            <button type="button" class="${useSquad ? 'is-on' : ''}" data-vx-fc-scope="squad">My Squad</button>
          </div>` : ''}
          <button type="button" class="vx-fc-refreshBtn" data-vx-fc-refresh="1">↻ Refresh</button>
        </div>
      </section>

      <div class="vx-fc-split">
        ${renderHalfTable({
          isRise: true,
          title: 'Price Increase (Risers)',
          rows: risers,
          teams,
          selectedTeam: fcState.riseTeam,
          sortKey: fcState.riseSort,
          sortDir: fcState.riseDir,
          page: fcState.risePage,
          pageSize: fcState.pageSize,
        })}
        ${renderHalfTable({
          isRise: false,
          title: 'Price Decrease (Fallers)',
          rows: fallers,
          teams,
          selectedTeam: fcState.fallTeam,
          sortKey: fcState.fallSort,
          sortDir: fcState.fallDir,
          page: fcState.fallPage,
          pageSize: fcState.pageSize,
        })}
      </div>
    </div>`;

    updateClocks();
    ensureClockTimer();
    bindEvents(root);
  }

  function bindEvents(root) {
    root.querySelector('[data-vx-fc-refresh]')?.addEventListener('click', (ev) => {
      window.vxFixCRefresh(ev.currentTarget);
    });
    root.querySelector('[data-vx-fc-clear]')?.addEventListener('click', () => {
      fcState.q = '';
      fcState.risePage = 0;
      fcState.fallPage = 0;
      renderView();
      document.getElementById('vxFcSearch')?.focus({ preventScroll: true });
    });
    root.querySelector('#vxFcPosSelect')?.addEventListener('change', (ev) => {
      fcState.pos = ev.target.value;
      fcState.risePage = 0;
      fcState.fallPage = 0;
      renderView();
    });
    root.querySelectorAll('[data-vx-fc-scope]').forEach((btn) => {
      btn.addEventListener('click', () => {
        fcState.scope = btn.dataset.vxFcScope;
        fcState.risePage = 0;
        fcState.fallPage = 0;
        renderView();
      });
    });
    root.querySelectorAll('[data-vx-fc-team]').forEach((sel) => {
      sel.addEventListener('change', (ev) => {
        const side = sel.dataset.vxFcTeam;
        if (side === 'rise') {
          fcState.riseTeam = ev.target.value;
          fcState.risePage = 0;
        } else {
          fcState.fallTeam = ev.target.value;
          fcState.fallPage = 0;
        }
        renderView();
      });
    });
    root.querySelectorAll('[data-vx-fc-sort]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const [side, key] = btn.dataset.vxFcSort.split(':');
        if (side === 'rise') {
          fcState.riseDir = fcState.riseSort === key ? -fcState.riseDir : -1;
          fcState.riseSort = key;
          fcState.risePage = 0;
        } else {
          fcState.fallDir = fcState.fallSort === key ? -fcState.fallDir : -1;
          fcState.fallSort = key;
          fcState.fallPage = 0;
        }
        renderView();
      });
    });
    root.querySelectorAll('[data-vx-fc-pg]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const [side, delta] = btn.dataset.vxFcPg.split(':');
        if (side === 'rise') fcState.risePage = Math.max(0, fcState.risePage + Number(delta));
        else fcState.fallPage = Math.max(0, fcState.fallPage + Number(delta));
        renderView();
      });
    });

    const inp = root.querySelector('#vxFcSearch');
    inp?.addEventListener('input', () => {
      fcState.q = inp.value;
      fcState.risePage = 0;
      fcState.fallPage = 0;
      clearTimeout(fcState._qTimer);
      fcState._qTimer = setTimeout(() => {
        const active = document.getElementById('vxFcSearch');
        const selPos = active ? active.selectionStart : null;
        renderView();
        const nextInp = document.getElementById('vxFcSearch');
        if (nextInp) {
          nextInp.focus({ preventScroll: true });
          if (typeof selPos === 'number') {
            try { nextInp.setSelectionRange(selPos, selPos); } catch (_e) {}
          }
        }
      }, 90);
    });
  }

  window.vxFixCRefresh = async function (btn) {
    if (btn) {
      btn.disabled = true;
      btn.textContent = 'Syncing…';
    }
    try {
      await fetchLivePrices(true);
      renderView();
      if (typeof window.toast === 'function') window.toast('Live FPL prices synced');
    } catch (e) {
      fcState.error = e?.message || 'Unable to reach live FPL API';
      renderView();
      if (typeof window.toast === 'function') window.toast(fcState.error);
    } finally {
      if (btn && btn.isConnected) {
        btn.disabled = false;
        btn.textContent = '↻ Refresh';
      }
    }
  };

  async function vxFixCRenderPrices() {
    const root = document.getElementById('prices');
    if (!root) return;
    if (!fcState.data || Date.now() - fcState.fetchedAtMs >= 15000) {
      if (!fcState.data) renderView();
      try {
        await fetchLivePrices(false);
      } catch (e) {
        fcState.error = e?.message || 'Unable to load live FPL prices';
      }
    }
    renderView();
  }

  function installFixC() {
    window.renderPrices = vxFixCRenderPrices;
    if (!window._vxFixCResizeBound) {
      window._vxFixCResizeBound = true;
      let resizeTimer = null;
      window.addEventListener('resize', () => {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => {
          const activePrices = document.querySelector('#prices.active');
          if (!activePrices || !fcState.data) return;
          const nextSize = computePageSize();
          if (nextSize !== fcState.pageSize) {
            renderView();
          }
        }, 120);
      });
    }
    const activePrices = document.querySelector('#prices.active');
    if (activePrices) {
      vxFixCRenderPrices();
    }
  }

  installFixC();
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', installFixC, { once: true });
  }
})();
