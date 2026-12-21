/* ==========================================================================
   FPL VORTEX — Core Workspace Shell & Progressive Enhancements
   1. Desktop Sidebar Rail (fplcore-inspired workspace navigation, collapsible)
      mirroring all native tabs and secondary tools with zero duplicate logic.
   2. Contextual Workspace Header Title & Clean Mobile Bottom Dock (< 1024px).
   3. Symbolic FDR & Live Refresh controls inside #pitch .vxDashNav.
   4. Keyboard shortcuts (1-6), subtle micro-interactions, lazy images, SW.
   - Zero changes to FDR ratings, matrix cells, or math formulas.
   ========================================================================== */

(() => {
  const prefersReducedMotion = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* 1. OS Theme (auto-switching unless explicitly saved) & Sidebar Collapse */
  const colorSchemeMedia = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;
  function syncOsTheme() {
    try {
      const saved = localStorage.getItem('vortex_theme');
      if (saved === 'light' || saved === 'dark') return;
      const next = colorSchemeMedia && colorSchemeMedia.matches ? 'light' : 'dark';
      if (typeof window.setTheme === 'function') window.setTheme(next, false);
      else document.documentElement.setAttribute('data-theme', next);
    } catch (_err) {}
  }
  syncOsTheme();
  if (colorSchemeMedia) {
    const onSchemeChange = () => syncOsTheme();
    if (typeof colorSchemeMedia.addEventListener === 'function') {
      colorSchemeMedia.addEventListener('change', onSchemeChange);
    } else if (typeof colorSchemeMedia.addListener === 'function') {
      colorSchemeMedia.addListener(onSchemeChange);
    }
  }
  try {
    if (localStorage.getItem('vortex_sidebar_collapsed') === '1') {
      document.documentElement.setAttribute('data-sidebar-collapsed', 'true');
    }
  } catch (_err) {}

  /* 2. Navigation Taxonomy & Clean Icons */
  const PRIMARY_ORDER = ['pitch', 'fixtureinsights', 'manualplan', 'rivals', 'players', 'planner'];
  const DOCK_ORDER = [...PRIMARY_ORDER, '__more__'];

  const NAV_LABELS = {
    pitch: 'Home',
    fixtureinsights: 'Fixtures',
    manualplan: 'Plan',
    rivals: 'Rival Tracker',
    minileague: 'Mini-Leagues',
    players: 'Players',
    planner: 'Optimize',
    ownership: 'Ownership',
    press: 'Press',
    prices: 'Prices',
    injuries: 'Injuries',
    solver: 'Solver',
    chips: 'Chips',
    insights: 'Insights',
    settings: 'Settings',
    __more__: 'More',
  };

  const PAGE_TITLES = {
    pitch: 'Squad & Matchday',
    fixtureinsights: 'Fixtures & Insights',
    manualplan: 'Gameweek Planner',
    rivals: 'Rival Tracker',
    minileague: 'Mini-League Intelligence',
    players: 'Players Explorer',
    planner: 'Squad Optimizer',
    ownership: 'Ownership & EO',
    press: 'Press & Team News',
    prices: 'Price Changes',
    injuries: 'Injury Monitor',
    solver: 'Transfer Solver',
    chips: 'Chip Strategy Lab',
    insights: 'Season Insights',
    settings: 'Workspace Settings',
  };

  /* Crisp geometric icons (stroke-based for sidebar & mobile dock) */
  const ICONS = {
    pitch: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M12 4v16"/><circle cx="12" cy="12" r="2.75"/><path d="M3 9h2.5v6H3M21 9h-2.5v6H21"/></svg>`,
    fixtureinsights: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="16" rx="2.5"/><path d="M3.5 9.5h17M8 3v3M16 3v3M8 14h3M13 14h3M8 17.5h2.5M13 17.5h3"/></svg>`,
    manualplan: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><rect x="9" y="3" width="6" height="4" rx="1.2"/><path d="M8.5 13h7M8.5 17h4.5"/></svg>`,
    rivals: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3"/></svg>`,
    minileague: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/></svg>`,
    players: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/></svg>`,
    planner: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 2 4 14h7l-1 8 10-12h-7l0-8Z"/></svg>`,
    ownership: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21.21 15.89A10 10 0 1 1 8 2.83"/><path d="M22 12A10 10 0 0 0 12 2v10z"/></svg>`,
    press: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/><path d="M10 6h8M10 10h8M10 14h5"/></svg>`,
    prices: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 17l6-6 4 4 8-8"/><path d="M17 7h4v4"/></svg>`,
    injuries: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M12 9v6M9 12h6"/></svg>`,
    solver: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v3M12 18v3M4.2 6.2l2.1 2.1M17.7 15.7l2.1 2.1M3 12h3M18 12h3M4.2 17.8l2.1-2.1M17.7 8.3l2.1-2.1"/><circle cx="12" cy="12" r="3.5"/></svg>`,
    chips: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="5" width="14" height="14" rx="3"/><path d="M9 9h6v6H9zM9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/></svg>`,
    insights: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3v18h18"/><rect x="7" y="12" width="3" height="6" rx="0.8"/><rect x="12" y="8" width="3" height="10" rx="0.8"/><rect x="17" y="5" width="3" height="13" rx="0.8"/></svg>`,
    settings: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>`,
    __more__: `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="6" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="18" cy="12" r="2"/></svg>`,
  };

  function getActiveTabId() {
    return document.querySelector('main > .page.active')?.id || 'pitch';
  }

  function activateTab(tabId) {
    if (typeof window.showTab === 'function') {
      window.showTab(tabId);
    } else {
      const btn = document.querySelector(`.footer [data-tab="${tabId}"]`);
      if (btn) btn.click();
    }
    syncWorkspaceState();
  }

  /* 3. Desktop Left Sidebar Navigation (fplcore.com workspace rail) */
  function buildDesktopSidebar() {
    if (document.getElementById('vxSidebar')) return;

    const sidebar = document.createElement('aside');
    sidebar.id = 'vxSidebar';
    sidebar.className = 'vx-sidebar';
    sidebar.setAttribute('aria-label', 'Workspace navigation');

    const brand = document.createElement('div');
    brand.className = 'vx-sb-head';
    brand.innerHTML = `
      <a href="#pitch" class="vx-sb-brand" aria-label="FPL VORTEX Home">
        <img src="/logo-icon.png" alt="FPL VORTEX" class="vx-sb-icon" width="32" height="32">
        <span class="vx-sb-wordmark">FPL VORTEX</span>
      </a>
      <button type="button" class="vx-sb-collapse" id="vxSidebarToggle" title="Toggle sidebar" aria-label="Collapse sidebar">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>
      </button>
    `;

    const nav = document.createElement('nav');
    nav.className = 'vx-sb-nav';

    const makeGroup = (labelText, ids, withShortcut) => {
      const group = document.createElement('div');
      group.className = 'vx-sb-group';
      const label = document.createElement('div');
      label.className = 'vx-sb-group-label';
      label.textContent = labelText;
      group.appendChild(label);

      ids.forEach((id, idx) => {
        if (!document.getElementById(id)) return;
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'vx-sb-item';
        btn.dataset.vxTab = id;
        btn.title = NAV_LABELS[id] || id;
        btn.innerHTML = `
          <span class="vx-sb-item-icon">${ICONS[id] || ICONS.insights}</span>
          <span class="vx-sb-item-label">${NAV_LABELS[id] || id}</span>
          ${withShortcut && idx < 6 ? `<kbd class="vx-sb-kbd">${idx + 1}</kbd>` : ''}
        `;
        btn.addEventListener('click', () => activateTab(id));
        group.appendChild(btn);
      });
      return group;
    };

    const primaryIds = PRIMARY_ORDER;
    const secondaryIds = ['minileague', 'ownership', 'prices', 'injuries', 'press', 'solver', 'chips', 'insights', 'settings'];

    nav.appendChild(makeGroup('Workspace', primaryIds, true));
    nav.appendChild(makeGroup('Analytics & Tools', secondaryIds, false));

    const foot = document.createElement('div');
    foot.className = 'vx-sb-foot';
    foot.innerHTML = `<span class="vx-sb-hint">Press 1–6 to switch views</span>`;

    sidebar.append(brand, nav, foot);
    document.body.prepend(sidebar);

    sidebar.querySelector('.vx-sb-brand')?.addEventListener('click', (e) => {
      e.preventDefault();
      activateTab('pitch');
    });

    const toggle = document.getElementById('vxSidebarToggle');
    toggle?.addEventListener('click', () => {
      const collapsed = document.documentElement.getAttribute('data-sidebar-collapsed') === 'true';
      if (collapsed) {
        document.documentElement.removeAttribute('data-sidebar-collapsed');
        try { localStorage.setItem('vortex_sidebar_collapsed', '0'); } catch (_e) {}
      } else {
        document.documentElement.setAttribute('data-sidebar-collapsed', 'true');
        try { localStorage.setItem('vortex_sidebar_collapsed', '1'); } catch (_e) {}
      }
      toggle.setAttribute('aria-label', collapsed ? 'Collapse sidebar' : 'Expand sidebar');
    });
  }

  /* 4. Contextual Header Context & Clean Top Bar */
  function syncWorkspaceState() {
    const activeId = getActiveTabId();

    // Update desktop sidebar active item
    document.querySelectorAll('.vx-sb-item[data-vx-tab]').forEach((btn) => {
      const on = btn.dataset.vxTab === activeId;
      btn.classList.toggle('is-active', on);
      if (on) btn.setAttribute('aria-current', 'page');
      else btn.removeAttribute('aria-current');
    });

    // Inject / update clean contextual title inside header.top
    const header = document.querySelector('header.top');
    if (header) {
      let ctx = document.getElementById('vxWorkspaceTitle');
      if (!ctx) {
        ctx = document.createElement('div');
        ctx.id = 'vxWorkspaceTitle';
        ctx.className = 'vx-workspace-title';
        const actions = header.querySelector('.topActions');
        if (actions) header.insertBefore(ctx, actions);
        else header.appendChild(ctx);
      }
      const nextTitle = PAGE_TITLES[activeId] || NAV_LABELS[activeId] || 'FPL VORTEX';
      if (ctx.textContent !== nextTitle) ctx.textContent = nextTitle;
    }
  }

  /* 5. Mobile Bottom Dock (< 1024px) */
  function upgradeBottomDock() {
    const bar = document.getElementById('tabsBottom');
    if (!bar) return;

    const btnMap = new Map();
    bar.querySelectorAll('button').forEach((btn) => {
      if (btn.id === 'moreBtn') btnMap.set('__more__', btn);
      else if (btn.dataset.tab) btnMap.set(btn.dataset.tab, btn);
    });

    if (btnMap.size === 0) return;

    let changedOrder = false;
    const desiredNodes = [];
    DOCK_ORDER.forEach((key) => {
      const node = btnMap.get(key);
      if (node) desiredNodes.push([key, node]);
    });
    const currentChildren = [...bar.children];
    if (desiredNodes.length === currentChildren.length) {
      for (let i = 0; i < desiredNodes.length; i++) {
        if (currentChildren[i] !== desiredNodes[i][1]) {
          changedOrder = true;
          break;
        }
      }
    }

    desiredNodes.forEach(([key, btn]) => {
      if (btn.dataset.vxDock !== key) {
        btn.dataset.vxDock = key;
        const iconWrap = document.createElement('span');
        iconWrap.className = 'vx-dock-icon';
        iconWrap.innerHTML = ICONS[key] || '';
        const labelSpan = document.createElement('span');
        labelSpan.className = 'vx-dock-label';
        labelSpan.textContent = NAV_LABELS[key] || btn.textContent.trim();
        btn.replaceChildren(iconWrap, labelSpan);
        btn.setAttribute('aria-label', NAV_LABELS[key] || key);
      }
      if (changedOrder) bar.appendChild(btn);
    });
  }

  /* 6. Symbolic FDR & Refresh buttons right after ‹ Gameweek X › */
  const FDR_SYM_SVG = `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <rect x="3" y="3" width="8" height="8" rx="2" fill="#43df8c"/>
    <rect x="13" y="3" width="8" height="8" rx="2" fill="#4dd8ff"/>
    <rect x="3" y="13" width="8" height="8" rx="2" fill="#f6b85b"/>
    <rect x="13" y="13" width="8" height="8" rx="2" fill="#ff5d7a"/>
  </svg>`;

  const REFRESH_SYM_SVG = `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path d="M20 11A8 8 0 1 0 17.6 17" stroke="url(#vxRefGrad)" stroke-width="2.2" stroke-linecap="round"/>
    <path d="M20 5V11H14" stroke="url(#vxRefGrad)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    <defs>
      <linearGradient id="vxRefGrad" x1="4" y1="4" x2="20" y2="20" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stop-color="#4dd8ff"/>
        <stop offset="100%" stop-color="#43df8c"/>
      </linearGradient>
    </defs>
  </svg>`;

  function injectNavSymbols() {
    const nav = document.querySelector('#pitch .vxDashNav');
    if (!nav || nav.querySelector('.vx-nav-sym-group')) return;

    const group = document.createElement('span');
    group.className = 'vx-nav-sym-group';

    const fdrBtn = document.createElement('button');
    fdrBtn.type = 'button';
    fdrBtn.className = 'vx-sym-btn is-fdr';
    fdrBtn.dataset.tooltip = 'FDR';
    fdrBtn.title = 'FDR — Fixture Difficulty Ratings';
    fdrBtn.setAttribute('aria-label', 'FDR — Open Fixture Difficulty Ratings');
    fdrBtn.innerHTML = FDR_SYM_SVG;
    fdrBtn.addEventListener('click', () => {
      if (typeof window.vxOpenFixtureBoard === 'function') window.vxOpenFixtureBoard();
    });

    const refBtn = document.createElement('button');
    refBtn.type = 'button';
    refBtn.className = 'vx-sym-btn is-refresh';
    refBtn.dataset.tooltip = 'Refresh';
    refBtn.title = 'Refresh Live FPL Data';
    refBtn.setAttribute('aria-label', 'Refresh Live FPL Data');
    refBtn.innerHTML = REFRESH_SYM_SVG;
    let refreshing = false;
    refBtn.addEventListener('click', async () => {
      if (refreshing) return;
      refreshing = true;
      refBtn.disabled = true;
      refBtn.classList.add('is-busy');
      refBtn.dataset.tooltip = 'Refreshing…';
      try {
        const res = await fetch('/api/refresh', { method: 'POST', cache: 'no-store' });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data.ok) throw new Error(data.error || 'Refresh failed');
        if (typeof window.vxDashLoadMatches === 'function') window.vxDashLoadMatches(true);
        if (typeof window.refreshLive === 'function') window.refreshLive(true);
        if (typeof window.homeFetch === 'function') window.homeFetch(true);
        if (typeof window.syncManager === 'function' && window.state?.managerId) {
          window.syncManager(true, window.state.managerId).catch(() => {});
        }
        const stamp = new Date((data.fetched_at || Date.now() / 1000) * 1000);
        const label = stamp.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
        refBtn.dataset.tooltip = 'Updated ' + label;
        refBtn.title = 'Live FPL data refreshed at ' + label;
        if (typeof window.toast === 'function') window.toast('Live FPL data refreshed · ' + label);
      } catch (_err) {
        refBtn.dataset.tooltip = 'Retry Refresh';
        if (typeof window.toast === 'function') window.toast('Live refresh failed — kept last available data');
      } finally {
        refreshing = false;
        refBtn.disabled = false;
        refBtn.classList.remove('is-busy');
      }
    });

    group.append(fdrBtn, refBtn);
    nav.appendChild(group);
  }

  /* 7. Keyboard Navigation (1-6 quick view switch when not typing) */
  function attachKeyboardShortcuts() {
    document.addEventListener('keydown', (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : '';
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || e.target?.isContentEditable) return;
      const num = Number(e.key);
      if (num >= 1 && num <= PRIMARY_ORDER.length) {
        const target = PRIMARY_ORDER[num - 1];
        if (target && document.getElementById(target)) {
          activateTab(target);
        }
      }
    });
  }

  /* 8. Subtle Button Ripple Micro-interaction */
  function attachRipple() {
    if (prefersReducedMotion) return;
    document.addEventListener('pointerdown', (e) => {
      const target = e.target.closest('button, .btn');
      if (!target || target.disabled) return;
      if (target.closest('#teamMatrix, #vxInsightsFdr, .matrixCell, .vortex-fdr, .fdrStrip, .rolling-grid, .vx-sym-btn, .vx-sb-item')) return;

      const rect = target.getBoundingClientRect();
      const size = Math.max(rect.width, rect.height, 44);
      const ripple = document.createElement('span');
      ripple.className = 'ds-ripple';
      ripple.style.width = `${size}px`;
      ripple.style.height = `${size}px`;
      ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
      ripple.style.top = `${e.clientY - rect.top - size / 2}px`;
      target.appendChild(ripple);
      ripple.addEventListener('animationend', () => ripple.remove(), { once: true });
    }, { passive: true });
  }

  /* 9. Lazy-load non-hero images */
  function optimizeImages() {
    document.querySelectorAll('img').forEach((img, index) => {
      if (index > 0 && !img.hasAttribute('loading')) img.setAttribute('loading', 'lazy');
      if (!img.hasAttribute('decoding')) img.setAttribute('decoding', 'async');
    });
  }

  /* 9b. Ensure Home Share button sits inside .vxHomeActions ahead of Plan Week */
  function ensureHomeSharePlacement() {
    const pitch = document.getElementById('pitch');
    if (!pitch) return;
    const actions = pitch.querySelector('.vxHomeTop .vxHomeActions');
    const share = pitch.querySelector('.vxPitchShare');
    if (!actions || !share) return;
    const future = actions.querySelector('.vxHomeFuture');
    if (share.parentElement !== actions || (future && share.nextElementSibling !== future)) {
      actions.insertBefore(share, future || actions.firstChild);
    }
  }

  /* 9c. Purposeful metric & rank delta transitions */
  function attachMetricMotion() {
    if (prefersReducedMotion || !('MutationObserver' in window)) return;
    const main = document.querySelector('main.shell');
    if (!main) return;
    const mObs = new MutationObserver((mutations) => {
      for (const m of mutations) {
        const el = (m.target.nodeType === 3 ? m.target.parentElement : m.target)
          ?.closest('.miniK b, .vxTrackNet b, .vxTrackSafety, .rv-rank-up, .rv-rank-down');
        if (!el || el.classList.contains('vx-metric-pop')) continue;
        el.classList.add('vx-metric-pop');
        el.addEventListener('animationend', () => el.classList.remove('vx-metric-pop'), { once: true });
      }
    });
    mObs.observe(main, { characterData: true, childList: true, subtree: true });
  }

  /* 9d. Exact height parity between soccer pitch card and GW schedule / Market Odds on desktop */
  let pitchResizeObs = null;
  let pitchObservedNode = null;
  function syncPitchScheduleHeight() {
    const hero = document.querySelector('#pitch .homeHero');
    const squad = hero?.querySelector('.homeSquad');
    if (!hero || !squad) return;
    if (window.innerWidth >= 1100) {
      const h = Math.round(squad.getBoundingClientRect().height);
      if (h > 100) hero.style.setProperty('--vx-pitch-card-h', `${h}px`);
      if ('ResizeObserver' in window && pitchObservedNode !== squad) {
        pitchResizeObs?.disconnect();
        pitchObservedNode = squad;
        pitchResizeObs = new ResizeObserver(() => syncPitchScheduleHeight());
        pitchResizeObs.observe(squad);
      }
    } else {
      hero.style.removeProperty('--vx-pitch-card-h');
    }
  }

  /* 10. Keep enhancements alive across SPA re-renders */
  function observeUI() {
    window.addEventListener('resize', syncPitchScheduleHeight, { passive: true });
    if (!('MutationObserver' in window)) return;
    let rafPending = false;
    const schedule = () => {
      if (rafPending) return;
      rafPending = true;
      requestAnimationFrame(() => {
        rafPending = false;
        upgradeBottomDock();
        injectNavSymbols();
        ensureHomeSharePlacement();
        syncWorkspaceState();
        syncPitchScheduleHeight();
      });
    };

    const obs = new MutationObserver(schedule);
    const main = document.querySelector('main.shell');
    const footer = document.querySelector('.footer');
    if (main) obs.observe(main, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
    if (footer) obs.observe(footer, { childList: true, subtree: true });
  }

  /* 11. Service Worker */
  function registerServiceWorker() {
    if (!('serviceWorker' in navigator)) return;
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js', { scope: '/' })
        .then((reg) => reg.update?.())
        .catch(() => {});
    });
  }

  function init() {
    document.getElementById('ds-pulse-panel')?.remove();
    buildDesktopSidebar();
    upgradeBottomDock();
    injectNavSymbols();
    ensureHomeSharePlacement();
    syncWorkspaceState();
    syncPitchScheduleHeight();
    attachKeyboardShortcuts();
    attachRipple();
    attachMetricMotion();
    optimizeImages();
    observeUI();
    registerServiceWorker();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();
