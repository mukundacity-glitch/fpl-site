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
      <a href="#pitch" class="vx-sb-brand" aria-label="Home">
        <img src="/1.png" alt="FPL VORTEX" class="vx-sb-banner" width="2172" height="724" decoding="async">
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
      requestAnimationFrame(() => { if (typeof window.vxInsightsFdr === 'function') window.vxInsightsFdr(); });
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

    // Inject / update clean contextual title & mobile lockup inside header.top
    const header = document.querySelector('header.top');
    if (header) {
      const lockup = header.querySelector('.vxBrandLockup');
      if (lockup && lockup.dataset.vxUpgraded !== '1') {
        lockup.dataset.vxUpgraded = '1';
        lockup.innerHTML = `<img class="vx-mobile-banner" src="/1.png" alt="FPL VORTEX" width="2172" height="724" decoding="async">`;
      }
      let ctx = document.getElementById('vxWorkspaceTitle');
      if (!ctx) {
        ctx = document.createElement('div');
        ctx.id = 'vxWorkspaceTitle';
        ctx.className = 'vx-workspace-title';
        const actions = header.querySelector('.topActions');
        if (actions) header.insertBefore(ctx, actions);
        else header.appendChild(ctx);
      }
      const nextTitle = PAGE_TITLES[activeId] || NAV_LABELS[activeId] || 'Home';
      if (ctx.textContent !== nextTitle) ctx.textContent = nextTitle;
      const fdrTitle = document.getElementById('vxTopFdrTitle');
      if (fdrTitle) {
        const onFixtures = activeId === 'fixtureinsights';
        if (fdrTitle.hidden !== !onFixtures) fdrTitle.hidden = !onFixtures;
        if (ctx.nextElementSibling !== fdrTitle) {
          ctx.insertAdjacentElement('afterend', fdrTitle);
        }
      }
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
    <rect x="2.5" y="2.5" width="8.5" height="8.5" rx="2" fill="#22C55E" stroke="rgba(15,23,42,0.25)" stroke-width="0.75"/>
    <rect x="13" y="2.5" width="8.5" height="8.5" rx="2" fill="#0EA5E9" stroke="rgba(15,23,42,0.25)" stroke-width="0.75"/>
    <rect x="2.5" y="13" width="8.5" height="8.5" rx="2" fill="#F59E0B" stroke="rgba(15,23,42,0.25)" stroke-width="0.75"/>
    <rect x="13" y="13" width="8.5" height="8.5" rx="2" fill="#EF4444" stroke="rgba(15,23,42,0.25)" stroke-width="0.75"/>
  </svg>`;

  const REFRESH_SYM_SVG = `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path d="M20 11A8 8 0 1 0 17.6 17" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>
    <path d="M20 5V11H14" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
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

  /* 9b. Remove Plan Week button and keep Home Share button inside .vxHomeActions */
  function ensureHomeSharePlacement() {
    const pitch = document.getElementById('pitch');
    if (!pitch) return;
    const actions = pitch.querySelector('.vxHomeTop .vxHomeActions');
    if (!actions) return;
    actions.querySelectorAll('.vxHomeFuture').forEach((btn) => btn.remove());
    const share = pitch.querySelector('.vxPitchShare');
    if (share && share.parentElement !== actions) {
      actions.appendChild(share);
    }
  }

  /* 9b2. Highlight LIVE NET / NET PTS box according to overall rank movement */
  function syncLiveNetRankTone() {
    const scorebar = document.querySelector('#pitch .vxHomeTop .scorebar');
    if (!scorebar) return;
    const netBox = scorebar.querySelector('.miniK.live') || scorebar.querySelector('.miniK:first-child');
    if (!netBox) return;
    const label = (netBox.querySelector('span')?.textContent || '').trim().toUpperCase();
    const isLiveOrPastNet = label.includes('LIVE') || label === 'NET PTS';
    let trend = '';
    if (isLiveOrPastNet) {
      const tracker = document.querySelector('#pitch .homeSquad .vxLiveTracker');
      const det = tracker?._vxSafetyDetails;
      if (det && Number.isInteger(det.rank) && det.rank > 0 && Number.isInteger(det.previous_rank) && det.previous_rank > 0) {
        if (det.rank < det.previous_rank) trend = 'up';
        else if (det.rank > det.previous_rank) trend = 'down';
      }
      if (!trend && tracker?.dataset?.tone) {
        const hasNet = (netBox.querySelector('b')?.textContent || '').trim() !== '—';
        if (hasNet && tracker.dataset.tone === 'positive') trend = 'up';
        else if (hasNet && tracker.dataset.tone === 'negative') trend = 'down';
      }
      if (!trend) {
        const st = _vxState();
        const gwMatch = (document.getElementById('vxDashGw')?.textContent || '').match(/\d+/);
        const g = gwMatch ? Number(gwMatch[0]) : Number(st?.gw || 0);
        const hist = Array.isArray(st?.history?.current) ? st.history.current : [];
        if (g > 1 && hist.length) {
          const prevRow = hist.find((r) => Number(r.event) === g - 1);
          const currRow = hist.find((r) => Number(r.event) === g);
          const prevRank = Number(prevRow?.overall_rank || 0);
          const currRank = Number(currRow?.overall_rank || (g === Number(st?.gw) ? st?.entry?.summary_overall_rank : 0) || 0);
          if (prevRank > 0 && currRank > 0) {
            if (currRank < prevRank) trend = 'up';
            else if (currRank > prevRank) trend = 'down';
          }
        }
      }
    }
    const prevTrend = netBox.getAttribute('data-rank-trend') || '';
    if (trend !== prevTrend) {
      if (trend) netBox.setAttribute('data-rank-trend', trend);
      else netBox.removeAttribute('data-rank-trend');
    }
  }

  /* 9c. Metric pulse disabled to prevent continuous blinking on 1s tracker ticks */
  function attachMetricMotion() {}

  /* 9d. Exact height parity between soccer pitch card and GW schedule / Market Odds on desktop */
  let pitchResizeObs = null;
  let pitchObservedNode = null;
  function syncPitchScheduleHeight() {
    const hero = document.querySelector('#pitch .homeHero');
    const squad = hero?.querySelector('.homeSquad');
    if (!hero || !squad) return;
    if (window.innerWidth >= 850) {
      const h = Math.round(squad.getBoundingClientRect().height);
      if (h > 100) hero.style.setProperty('--vx-pitch-card-h', `${h}px`);
      if ('ResizeObserver' in window && pitchObservedNode !== squad) {
        pitchResizeObs?.disconnect();
        pitchObservedNode = squad;
        pitchResizeObs = new ResizeObserver(() => syncPitchScheduleHeight());
        pitchObservedNode && pitchResizeObs.observe(squad);
      }
    } else {
      hero.style.removeProperty('--vx-pitch-card-h');
    }
  }

  /* 10. Keep enhancements alive across SPA re-renders */
  function observeUI() {
    window.addEventListener('resize', syncPitchScheduleHeight, { passive: true });
    setInterval(syncLiveNetRankTone, 1000);
    if (!('MutationObserver' in window)) return;
    let rafPending = false;
    let running = false;
    const schedule = () => {
      if (rafPending || running) return;
      rafPending = true;
      requestAnimationFrame(() => {
        rafPending = false;
        running = true;
        try {
          upgradeBottomDock();
          injectNavSymbols();
          ensureHomeSharePlacement();
          syncWorkspaceState();
          syncLiveNetRankTone();
          syncPitchScheduleHeight();
        } finally {
          running = false;
        }
      });
    };

    const obs = new MutationObserver(schedule);
    const main = document.querySelector('main.shell');
    const footer = document.querySelector('.footer');
    if (main) obs.observe(main, { childList: true, subtree: true });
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

  /* 12. Background Data Prefetch & Compact Table Views (Ownership, Prices, Injuries, Press) */
  function _vxState() {
    try {
      if (typeof state !== 'undefined' && state) return state;
    } catch (_e) {}
    return window.state || null;
  }

  function _vxStatsObj() {
    try {
      if (typeof vxStats !== 'undefined' && vxStats) return vxStats;
    } catch (_e) {}
    return window.vxStats || null;
  }

  let prefetchStarted = false;
  function scheduleBackgroundPrefetch() {
    if (prefetchStarted) return;
    prefetchStarted = true;
    const run = async () => {
      try {
        const st = _vxState();
        if (st && (!st.playerDb || !st.playerDb.length)) {
          if (typeof window.ensurePlayerDb === 'function') {
            const db = await window.ensurePlayerDb().catch(() => null);
            if (Array.isArray(db) && db.length) window._vxCompactDb = db;
          }
        }
        const vs = _vxStatsObj();
        if (vs && (!vs.rows || !vs.rows.length)) {
          fetch('/api/player-stats').then(r => r.ok ? r.json() : null).then(d => {
            if (d && Array.isArray(d.players) && d.players.length) {
              if (!vs.rows.length) {
                vs.rows = d.players;
                vs.meta = d;
                vs.updated = Date.now();
              }
              if (!window._vxCompactDb || !window._vxCompactDb.length) window._vxCompactDb = d.players;
              if (st && (!st.playerDb || !st.playerDb.length)) st.playerDb = d.players;
              if (document.querySelector('#players.active') && typeof window.drawPlayerDb === 'function') {
                window.drawPlayerDb();
              }
            }
          }).catch(() => {});
        }
        if (typeof window.homeFetch === 'function') {
          window.homeFetch(false);
        }
        if (typeof window.vxInsightsWeek === 'function' && typeof window.vxDashFdrLoad === 'function') {
          const wk = window.vxInsightsWeek();
          if (wk != null) window.vxDashFdrLoad(wk, 6, `rolling:${wk}:6`, false, 'rolling');
        }
      } catch (_e) {}
    };
    if ('requestIdleCallback' in window) {
      window.requestIdleCallback(() => run(), { timeout: 900 });
    } else {
      setTimeout(run, 250);
    }
  }

  function vxEsc(s) {
    return typeof window.esc === 'function' ? window.esc(s) : String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
  }

  function vxMoney(t) {
    return typeof window.money === 'function' ? window.money(t) : ('£' + ((+t || 0) / 10).toFixed(1) + 'm');
  }

  function vxVerdictCode(p) {
    if (!p || !p.verdict) return 'START';
    if (typeof p.verdict === 'object') return String(p.verdict.code || 'START');
    return String(p.verdict);
  }

  function vxVerdictReason(p) {
    if (p && p.verdict && typeof p.verdict === 'object' && p.verdict.reason) return String(p.verdict.reason);
    return String(p?.news || 'No official FPL note');
  }

  function vxSigClass(code) {
    const c = String(code || '').toUpperCase();
    if (c.includes('RISE') || c === 'START') return c === 'START' ? 'sig-start' : 'sig-rise';
    if (c.includes('FALL') || c === 'AVOID') return c === 'AVOID' ? 'sig-avoid' : 'sig-fall';
    if (c.includes('DOUBT')) return 'sig-doubt';
    if (c.includes('RISK') || c.includes('WATCH')) return 'sig-watch';
    return 'sig-stable';
  }

  function vxCrestImg(p) {
    const urls = typeof window.badgeUrlsFor === 'function' ? window.badgeUrlsFor(p) : (p.badge_urls || []);
    const src = urls[0] || `/api/jersey/${encodeURIComponent(p.team_short || 'ARS')}.svg`;
    return `<img class="vx-mini-crest" src="${vxEsc(src)}" alt="${vxEsc(p.team_short || '')}" loading="lazy">`;
  }

  function vxMiniPlayerCell(p) {
    const code = String(p.code || '').replace(/[^0-9]/g, '');
    const pic = code ? `https://resources.premierleague.com/premierleague25/photos/players/110x140/${code}.png` : '/silhouette.svg';
    return `<div class="vx-cell-player" role="button" tabindex="0" onclick="if(typeof mpProfile==='function')mpProfile(${Number(p.id)},'player')">
      <img class="vx-mini-pic" src="${vxEsc(pic)}" onerror="this.onerror=null;this.src='/silhouette.svg'" alt="" loading="lazy">
      ${vxCrestImg(p)}
      <b>${vxEsc(p.name || p.web_name || '')}</b>
    </div>`;
  }

  function vxTeamList(db) {
    const set = new Set();
    (db || []).forEach(p => { if (p.team_short) set.add(p.team_short); });
    return [...set].sort();
  }

  async function vxEnsureDb(root) {
    const st = _vxState();
    if (st?.playerDb?.length) return st.playerDb;
    if (window._vxCompactDb?.length) {
      if (st && !st.playerDb?.length) st.playerDb = window._vxCompactDb;
      return window._vxCompactDb;
    }
    const vs = _vxStatsObj();
    if (vs?.rows?.length) {
      window._vxCompactDb = vs.rows;
      if (st && !st.playerDb?.length) st.playerDb = vs.rows;
      return vs.rows;
    }
    if (root) root.innerHTML = `<div class="vx-compact-panel"><p class="tiny">Loading official Premier League data…</p></div>`;
    let db = null;
    if (typeof window.ensurePlayerDb === 'function') {
      db = await window.ensurePlayerDb().catch(() => null);
    }
    if (!Array.isArray(db) || !db.length) {
      const res = await fetch('/api/players?horizon=6');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      db = json.players || [];
    }
    if (db.length) {
      window._vxCompactDb = db;
      if (st) st.playerDb = db;
    }
    return db;
  }

  function installCompactRenderers() {
    const compact = {
      own: { pos: 'ALL', q: '', squadOnly: false, sort: 'own', dir: -1, page: 0, size: 50 },
      price: { scope: 'all', pos: 'ALL', q: '', sort: 'score', dir: -1, page: 0, size: 50 },
      inj: { scope: 'all', filt: 'FLAGGED', q: '', page: 0, size: 50 },
      press: { scope: 'all', team: 'ALL', q: '', activeTeam: null, activeName: null, page: 0, size: 40 },
    };

    /* --- 1. Ownership & EO --- */
    window.renderOwnership = async function () {
      const root = document.getElementById('ownership');
      if (!root) return;
      let db;
      try { db = await vxEnsureDb(root); } catch (e) {
        root.innerHTML = `<div class="vx-compact-panel"><p class="offline">${vxEsc(e.message)}</p><button class="btn" onclick="renderOwnership()">↻ Retry</button></div>`;
        return;
      }
      const st = compact.own;
      const appState = _vxState();
      const squadIds = new Set((appState?.squad || []).map(p => +p.id));
      const q = st.q.trim().toLowerCase();
      const eoFn = typeof window.ownershipEoEstimate === 'function' ? window.ownershipEoEstimate : (p => (+p.selected_by_percent || 0));
      const trFn = typeof window.ownershipTrendPct === 'function' ? window.ownershipTrendPct : (() => 0);

      let rows = db.filter(p =>
        (st.pos === 'ALL' || p.position === st.pos) &&
        (!st.squadOnly || squadIds.has(+p.id)) &&
        (!q || (p.name || '').toLowerCase().includes(q) || (p.team_short || '').toLowerCase().includes(q))
      ).map(p => ({
        p,
        own: +p.selected_by_percent || 0,
        eo: eoFn(p),
        trend: trFn(p),
        price: +p.price_tenths || 0,
        xpts: +p.next_xpts || 0,
      }));

      rows.sort((a, b) => st.dir * ((a[st.sort] ?? 0) - (b[st.sort] ?? 0)));
      const pages = Math.max(1, Math.ceil(rows.length / st.size));
      st.page = Math.min(st.page, pages - 1);
      const shown = rows.slice(st.page * st.size, (st.page + 1) * st.size);

      const thSort = (k, label) => `<th class="num"><button type="button" class="vx-sort-hdr ${st.sort === k ? 'is-on' : ''}" data-vx-own-sort="${k}">${label}${st.sort === k ? (st.dir < 0 ? ' ↓' : ' ↑') : ''}</button></th>`;

      root.innerHTML = `<div class="vx-compact-panel">
        <div class="vx-compact-top">
          <h2>Ownership &amp; EO — GW${vxEsc(appState?.gw || '')}</h2>
          <span class="tiny">${rows.length} players</span>
        </div>
        <div class="vx-compact-bar">
          <div class="vx-compact-segs">
            ${['ALL', 'GK', 'DEF', 'MID', 'FWD'].map(pos => `<button type="button" class="${st.pos === pos ? 'is-on' : ''}" data-vx-own-pos="${pos}">${pos}</button>`).join('')}
          </div>
          <input id="vxOwnSearch" class="vx-compact-search" placeholder="⌕ Search player or club" value="${vxEsc(st.q)}">
          ${squadIds.size ? `<button type="button" class="btn ${st.squadOnly ? 'primary' : ''}" data-vx-own-squad="1">${st.squadOnly ? '✓ My Squad' : 'My Squad'}</button>` : ''}
        </div>
        <div class="vx-compact-wrap">
          <table class="vx-compact-tbl">
            <thead><tr>
              <th>#</th><th>Player</th><th>Pos</th><th>Club</th>
              ${thSort('price', 'Price')}${thSort('own', 'Own %')}${thSort('eo', 'EO est.')}${thSort('trend', 'Trend')}${thSort('xpts', 'xPts')}
            </tr></thead>
            <tbody>${shown.map((r, idx) => {
              const rank = st.page * st.size + idx + 1;
              const tCls = r.trend > 0 ? 'vx-num-pos' : r.trend < 0 ? 'vx-num-neg' : '';
              return `<tr>
                <td class="num">${rank}</td>
                <td>${vxMiniPlayerCell(r.p)}</td>
                <td><span class="vx-pill-tag pos-${vxEsc(r.p.position)}">${vxEsc(r.p.position)}</span></td>
                <td>${vxEsc(r.p.team_short)}</td>
                <td class="num">${vxMoney(r.price)}</td>
                <td class="num"><b>${r.own.toFixed(1)}%</b></td>
                <td class="num">${r.eo.toFixed(1)}%</td>
                <td class="num ${tCls}">${r.trend >= 0 ? '+' : ''}${r.trend.toFixed(1)}%</td>
                <td class="num"><b>${r.xpts.toFixed(1)}</b></td>
              </tr>`;
            }).join('') || `<tr><td colspan="9" class="tiny">No players match your filters.</td></tr>`}</tbody>
          </table>
        </div>
        <div class="vx-compact-foot">
          <span>Official FPL API ownership &amp; trend; EO est. is ownership weighted by projected captaincy likelihood.</span>
          <div class="vx-compact-pager">
            <button type="button" data-vx-own-pg="-1" ${st.page === 0 ? 'disabled' : ''}>‹ Prev</button>
            <span>Page ${st.page + 1} / ${pages}</span>
            <button type="button" data-vx-own-pg="1" ${st.page >= pages - 1 ? 'disabled' : ''}>Next ›</button>
          </div>
        </div>
      </div>`;

      root.querySelectorAll('[data-vx-own-pos]').forEach(b => b.addEventListener('click', () => { st.pos = b.dataset.vxOwnPos; st.page = 0; window.renderOwnership(); }));
      root.querySelectorAll('[data-vx-own-sort]').forEach(b => b.addEventListener('click', () => { const k = b.dataset.vxOwnSort; st.dir = st.sort === k ? -st.dir : -1; st.sort = k; st.page = 0; window.renderOwnership(); }));
      root.querySelectorAll('[data-vx-own-pg]').forEach(b => b.addEventListener('click', () => { st.page += Number(b.dataset.vxOwnPg); window.renderOwnership(); }));
      root.querySelector('[data-vx-own-squad]')?.addEventListener('click', () => { st.squadOnly = !st.squadOnly; st.page = 0; window.renderOwnership(); });
      const inp = root.querySelector('#vxOwnSearch');
      inp?.addEventListener('input', () => {
        const pos = inp.selectionStart;
        st.q = inp.value; st.page = 0;
        window.renderOwnership().then(() => { const n = document.getElementById('vxOwnSearch'); if (n) { n.focus(); n.setSelectionRange(pos, pos); } });
      });
    };

    /* --- 2. Price Watch (Split: Left = Price Increase, Right = Price Decrease) --- */
    function vxPricePlayerCell(p, priceTenths) {
      const code = String(p.code || '').replace(/[^0-9]/g, '');
      const pic = code ? `https://resources.premierleague.com/premierleague25/photos/players/110x140/${code}.png` : '/silhouette.svg';
      const name = p.name || p.web_name || '';
      const club = p.team_short || '';
      const pos = p.position || '';
      return `<div class="vx-cell-player vx-pr-player" role="button" tabindex="0" onclick="if(typeof mpProfile==='function')mpProfile(${Number(p.id)},'player')">
        <img class="vx-mini-pic" src="${vxEsc(pic)}" onerror="this.onerror=null;this.src='/silhouette.svg'" alt="" loading="lazy">
        ${vxCrestImg(p)}
        <div class="vx-pr-id">
          <div class="vx-pr-line1"><b>${vxEsc(name)}</b><span class="vx-pr-club"> - ${vxEsc(club)} | ${vxEsc(vxMoney(priceTenths))}</span></div>
          <div class="vx-pr-line2"><span class="vx-pr-pos pos-${vxEsc(pos)}">${vxEsc(pos)}</span></div>
        </div>
      </div>`;
    }

    function vxPriceStatus(score, isRise) {
      if (isRise) {
        if (score >= 90) return 'Very likely to rise';
        if (score >= 40) return 'Likely to rise';
        if (score >= 15) return 'Rising watch';
        return 'Slowly rising';
      }
      if (score <= -90) return 'Very likely to drop';
      if (score <= -40) return 'Likely to drop';
      if (score <= -15) return 'Dropping watch';
      return 'Slowly dropping';
    }

    window.renderPrices = async function () {
      const root = document.getElementById('prices');
      if (!root) return;
      let db;
      try { db = await vxEnsureDb(root); } catch (e) {
        root.innerHTML = `<div class="vx-compact-panel"><p class="offline">${vxEsc(e.message)}</p><button class="btn" onclick="renderPrices()">↻ Retry</button></div>`;
        return;
      }
      const st = compact.price;
      const appState = _vxState();
      const squadIds = new Set((appState?.squad || []).map(p => +p.id));
      const useSquad = st.scope === 'squad' && squadIds.size > 0;
      const pool = useSquad ? appState.squad : db;
      const q = st.q.trim().toLowerCase();

      const allRows = pool.filter(p =>
        (st.pos === 'ALL' || p.position === st.pos) &&
        (!q || (p.name || '').toLowerCase().includes(q) || (p.team_short || '').toLowerCase().includes(q))
      ).map(p => {
        const pp = p.price_pressure || {};
        const net = Number(pp.net ?? ((+p.transfers_in_event || 0) - (+p.transfers_out_event || 0)));
        const score = Number(pp.score ?? 0);
        return { p, net, score, absScore: Math.abs(score), abs: Math.abs(net), own: +p.selected_by_percent || 0, price: +p.price_tenths || 0 };
      });

      const risers = allRows.filter(r => r.score > 0 || (r.score === 0 && r.net > 0));
      const fallers = allRows.filter(r => r.score < 0 || (r.score === 0 && r.net < 0));

      const sortSide = (list, isRise) => {
        list.sort((a, b) => {
          if (st.sort === 'score') {
            return isRise ? (st.dir * (a.score - b.score)) : (st.dir * (b.score - a.score));
          }
          if (st.sort === 'net') {
            return isRise ? (st.dir * (a.net - b.net)) : (st.dir * (b.net - a.net));
          }
          return st.dir * ((a[st.sort] ?? 0) - (b[st.sort] ?? 0));
        });
      };
      sortSide(risers, true);
      sortSide(fallers, false);

      const maxLen = Math.max(risers.length, fallers.length, 1);
      const pages = Math.max(1, Math.ceil(maxLen / st.size));
      st.page = Math.min(st.page, pages - 1);
      const shownRisers = risers.slice(st.page * st.size, (st.page + 1) * st.size);
      const shownFallers = fallers.slice(st.page * st.size, (st.page + 1) * st.size);

      const renderHalf = (title, list, totalCount, isRise) => {
        const tone = isRise ? 'is-rise' : 'is-fall';
        const thSort = (k, lbl, cls = 'num') => `<th class="${cls}"><button type="button" class="vx-sort-hdr ${st.sort === k ? 'is-on' : ''}" data-vx-pr-sort="${k}">${lbl}${st.sort === k ? (st.dir < 0 ? ' ↓' : ' ↑') : ''}</button></th>`;
        return `<section class="vx-pr-half ${tone}">
          <div class="vx-pr-halfHead">
            <h3>${title}</h3>
            <span class="vx-pr-count">${totalCount} players</span>
          </div>
          <div class="vx-compact-wrap">
            <table class="vx-compact-tbl vx-pr-tbl">
              <thead><tr>
                <th>Player</th>
                ${thSort('own', 'Own %')}
                ${thSort('net', 'Net GW')}
                ${thSort('score', 'Status', 'vx-pr-statusCol')}
              </tr></thead>
              <tbody>${list.map(r => {
                const pctBar = Math.min(100, Math.abs(r.score)).toFixed(1);
                const pctTxt = `${r.score > 0 ? '+' : ''}${r.score.toFixed(1)}%`;
                const statusTxt = vxPriceStatus(r.score, isRise);
                const cls = isRise ? 'vx-num-pos' : 'vx-num-neg';
                return `<tr>
                  <td>${vxPricePlayerCell(r.p, r.price)}</td>
                  <td class="num">${r.own.toFixed(1)}%</td>
                  <td class="num ${cls}">${r.net >= 0 ? '+' : ''}${Math.round(r.net).toLocaleString()}</td>
                  <td class="vx-pr-progCell">
                    <div class="vx-pr-prog ${tone}">
                      <div class="vx-pr-statTop">
                        <span class="vx-pr-status">${vxEsc(statusTxt)}</span>
                        <b class="vx-pr-pct">${vxEsc(pctTxt)}</b>
                      </div>
                      <div class="vx-pr-barTrack" aria-hidden="true">
                        <span class="vx-pr-barFill ${tone}" style="width:${pctBar}%"></span>
                      </div>
                    </div>
                  </td>
                </tr>`;
              }).join('') || `<tr><td colspan="4" class="tiny">No ${isRise ? 'rising' : 'dropping'} players match your filters.</td></tr>`}</tbody>
            </table>
          </div>
        </section>`;
      };

      root.innerHTML = `<div class="vx-compact-panel">
        <div class="vx-compact-top">
          <h2>Price Watch</h2>
          <span class="tiny">Live FPL transfer pressure · ${risers.length} risers · ${fallers.length} fallers</span>
        </div>
        <div class="vx-compact-bar">
          <div class="vx-compact-segs">
            <button type="button" class="${!useSquad ? 'is-on' : ''}" data-vx-pr-scope="all">All PL</button>
            ${squadIds.size ? `<button type="button" class="${useSquad ? 'is-on' : ''}" data-vx-pr-scope="squad">My Squad</button>` : ''}
          </div>
          <select class="vx-compact-select" data-vx-pr-pos="1">
            ${[['ALL', 'Pos: All'], ['GK', 'GK'], ['DEF', 'DEF'], ['MID', 'MID'], ['FWD', 'FWD']].map(([v, l]) => `<option value="${v}" ${st.pos === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
          <input id="vxPriceSearch" class="vx-compact-search" placeholder="⌕ Search player or club" value="${vxEsc(st.q)}">
        </div>
        <div class="vx-prices-split">
          ${renderHalf('Price Increase', shownRisers, risers.length, true)}
          ${renderHalf('Price Decrease', shownFallers, fallers.length, false)}
        </div>
        <div class="vx-compact-foot">
          <span>VORTEX pressure measures transfer velocity relative to ownership; official price thresholds are hidden.</span>
          <div class="vx-compact-pager">
            <button type="button" data-vx-pr-pg="-1" ${st.page === 0 ? 'disabled' : ''}>‹ Prev</button>
            <span>Page ${st.page + 1} / ${pages}</span>
            <button type="button" data-vx-pr-pg="1" ${st.page >= pages - 1 ? 'disabled' : ''}>Next ›</button>
          </div>
        </div>
      </div>`;

      root.querySelectorAll('[data-vx-pr-scope]').forEach(b => b.addEventListener('click', () => { st.scope = b.dataset.vxPrScope; st.page = 0; window.renderPrices(); }));
      root.querySelectorAll('[data-vx-pr-sort]').forEach(b => b.addEventListener('click', () => { const k = b.dataset.vxPrSort; st.dir = st.sort === k ? -st.dir : -1; st.sort = k; st.page = 0; window.renderPrices(); }));
      root.querySelectorAll('[data-vx-pr-pg]').forEach(b => b.addEventListener('click', () => { st.page += Number(b.dataset.vxPrPg); window.renderPrices(); }));
      root.querySelector('[data-vx-pr-pos]')?.addEventListener('change', e => { st.pos = e.target.value; st.page = 0; window.renderPrices(); });
      const inp = root.querySelector('#vxPriceSearch');
      inp?.addEventListener('input', () => {
        const pos = inp.selectionStart;
        st.q = inp.value; st.page = 0;
        window.renderPrices().then(() => { const n = document.getElementById('vxPriceSearch'); if (n) { n.focus(); n.setSelectionRange(pos, pos); } });
      });
    };

    /* --- 3. Injuries & Flags --- */
    window.renderInjuries = async function () {
      const root = document.getElementById('injuries');
      if (!root) return;
      let db;
      try { db = await vxEnsureDb(root); } catch (e) {
        root.innerHTML = `<div class="vx-compact-panel"><p class="offline">${vxEsc(e.message)}</p><button class="btn" onclick="renderInjuries()">↻ Retry</button></div>`;
        return;
      }
      const st = compact.inj;
      const appState = _vxState();
      const squadIds = new Set((appState?.squad || []).map(p => +p.id));
      const useSquad = st.scope === 'squad' && squadIds.size > 0;
      const pool = useSquad ? appState.squad : db;
      const q = st.q.trim().toLowerCase();

      let rows = pool.filter(p => {
        const code = vxVerdictCode(p);
        const isFlagged = p.status !== 'a' || Boolean(p.news) || (p.chance != null && +p.chance < 100);
        if (st.filt === 'FLAGGED' && !isFlagged) return false;
        if (st.filt === 'AVOID' && code !== 'AVOID') return false;
        if (st.filt === 'DOUBT' && code !== 'DOUBT') return false;
        if (st.filt === 'MINUTES' && code !== 'MINUTES RISK') return false;
        return !q || (p.name || '').toLowerCase().includes(q) || (p.team_short || '').toLowerCase().includes(q) || (p.news || '').toLowerCase().includes(q);
      }).sort((a, b) => (+b.selected_by_percent || 0) - (+a.selected_by_percent || 0));

      const pages = Math.max(1, Math.ceil(rows.length / st.size));
      st.page = Math.min(st.page, pages - 1);
      const shown = rows.slice(st.page * st.size, (st.page + 1) * st.size);

      root.innerHTML = `<div class="vx-compact-panel">
        <div class="vx-compact-top">
          <h2>Injury &amp; Availability Monitor</h2>
          <span class="tiny">${rows.length} flagged players</span>
        </div>
        <div class="vx-compact-bar">
          <div class="vx-compact-segs">
            <button type="button" class="${!useSquad ? 'is-on' : ''}" data-vx-inj-scope="all">All PL</button>
            ${squadIds.size ? `<button type="button" class="${useSquad ? 'is-on' : ''}" data-vx-inj-scope="squad">My Squad</button>` : ''}
          </div>
          <div class="vx-compact-segs">
            ${[['FLAGGED', 'Flagged'], ['AVOID', 'Unavailable'], ['DOUBT', 'Doubtful'], ['MINUTES', 'Mins Risk']].map(([k, l]) => `<button type="button" class="${st.filt === k ? 'is-on' : ''}" data-vx-inj-filt="${k}">${l}</button>`).join('')}
          </div>
          <input id="vxInjSearch" class="vx-compact-search" placeholder="⌕ Search player, club or news" value="${vxEsc(st.q)}">
        </div>
        <div class="vx-compact-wrap">
          <table class="vx-compact-tbl">
            <thead><tr>
              <th>Player</th><th>Pos</th><th>Club</th>
              <th class="num">Own %</th><th class="num">Chance</th><th class="num">xMins</th>
              <th>Verdict</th><th>Official FPL News</th>
            </tr></thead>
            <tbody>${shown.map(p => {
              const code = vxVerdictCode(p);
              const reason = vxVerdictReason(p);
              const xm = p.xmins != null && Number.isFinite(+p.xmins) ? Math.round(+p.xmins) : '—';
              const chance = p.chance != null && p.chance !== '' ? `${Math.round(+p.chance)}%` : (p.status === 'a' ? '100%' : '—');
              const newsText = p.news || (p.status !== 'a' ? 'Flagged by status' : '—');
              return `<tr>
                <td>${vxMiniPlayerCell(p)}</td>
                <td><span class="vx-pill-tag pos-${vxEsc(p.position)}">${vxEsc(p.position)}</span></td>
                <td>${vxEsc(p.team_short)}</td>
                <td class="num">${(+p.selected_by_percent || 0).toFixed(1)}%</td>
                <td class="num">${vxEsc(chance)}</td>
                <td class="num">${xm}</td>
                <td><span class="vx-pill-tag ${vxSigClass(code)}" title="${vxEsc(reason)}">${vxEsc(code)}</span></td>
                <td class="vx-news-cell" title="${vxEsc(newsText)}">${vxEsc(newsText)}</td>
              </tr>`;
            }).join('') || `<tr><td colspan="8" class="tiny">No flagged players match your filter.</td></tr>`}</tbody>
          </table>
        </div>
        <div class="vx-compact-foot">
          <span>Sorted by FPL ownership. Click any player for full fixture breakdown.</span>
          <div class="vx-compact-pager">
            <button type="button" data-vx-inj-pg="-1" ${st.page === 0 ? 'disabled' : ''}>‹ Prev</button>
            <span>Page ${st.page + 1} / ${pages}</span>
            <button type="button" data-vx-inj-pg="1" ${st.page >= pages - 1 ? 'disabled' : ''}>Next ›</button>
          </div>
        </div>
      </div>`;

      root.querySelectorAll('[data-vx-inj-scope]').forEach(b => b.addEventListener('click', () => { st.scope = b.dataset.vxInjScope; st.page = 0; window.renderInjuries(); }));
      root.querySelectorAll('[data-vx-inj-filt]').forEach(b => b.addEventListener('click', () => { st.filt = b.dataset.vxInjFilt; st.page = 0; window.renderInjuries(); }));
      root.querySelectorAll('[data-vx-inj-pg]').forEach(b => b.addEventListener('click', () => { st.page += Number(b.dataset.vxInjPg); window.renderInjuries(); }));
      const inp = root.querySelector('#vxInjSearch');
      inp?.addEventListener('input', () => {
        const pos = inp.selectionStart;
        st.q = inp.value; st.page = 0;
        window.renderInjuries().then(() => { const n = document.getElementById('vxInjSearch'); if (n) { n.focus(); n.setSelectionRange(pos, pos); } });
      });
    };

    /* --- 4. Press Room & Team News --- */
    window.loadPress = async function (short, name) {
      const box = document.getElementById('pressHeadlines');
      if (!box) return;
      compact.press.activeTeam = short;
      compact.press.activeName = name;
      box.innerHTML = `<div class="vx-press-wire"><h3>${vxEsc(name || short)} Press Wire</h3><p class="tiny">Fetching latest club headlines…</p></div>`;
      try {
        const d = await window.api(`/api/press?team=${encodeURIComponent(name || short)}&limit=7`);
        const items = d.items || [];
        box.innerHTML = `<div class="vx-press-wire">
          <h3>${vxEsc(name || short)} Press Wire</h3>
          ${items.map(x => `<div class="vx-press-item">
            <a target="_blank" rel="noopener noreferrer" href="${vxEsc(x.link)}">${vxEsc(x.title)}</a>
            <small>${vxEsc(x.source || 'Press')} · ${vxEsc(x.pubDate || '')}</small>
          </div>`).join('') || '<p class="tiny">No recent headlines returned for this club.</p>'}
          <p class="tiny" style="margin-top:8px">Headlines are media context only; availability verdicts use Official FPL status &amp; VORTEX xMins.</p>
        </div>`;
      } catch (e) {
        box.innerHTML = `<div class="vx-press-wire"><h3>${vxEsc(name || short)} Press Wire</h3><p class="offline">${vxEsc(e.message)}</p></div>`;
      }
    };

    window.renderPress = async function () {
      const root = document.getElementById('press');
      if (!root) return;
      let db;
      try { db = await vxEnsureDb(root); } catch (e) {
        root.innerHTML = `<div class="vx-compact-panel"><p class="offline">${vxEsc(e.message)}</p><button class="btn" onclick="renderPress()">↻ Retry</button></div>`;
        return;
      }
      const st = compact.press;
      const appState = _vxState();
      const squadIds = new Set((appState?.squad || []).map(p => +p.id));
      const useSquad = st.scope === 'squad' && squadIds.size > 0;
      const pool = useSquad ? appState.squad : db;
      const teams = vxTeamList(db);
      const q = st.q.trim().toLowerCase();

      let rows = pool.filter(p =>
        (st.team === 'ALL' || p.team_short === st.team) &&
        (!q || (p.name || '').toLowerCase().includes(q) || (p.news || '').toLowerCase().includes(q) || (p.team_short || '').toLowerCase().includes(q))
      ).sort((a, b) => {
        const af = a.status !== 'a' || a.news ? 1 : 0;
        const bf = b.status !== 'a' || b.news ? 1 : 0;
        if (bf !== af) return bf - af;
        return (+b.selected_by_percent || 0) - (+a.selected_by_percent || 0);
      });

      const pages = Math.max(1, Math.ceil(rows.length / st.size));
      st.page = Math.min(st.page, pages - 1);
      const shown = rows.slice(st.page * st.size, (st.page + 1) * st.size);

      root.innerHTML = `<div class="vx-compact-panel">
        <div class="vx-compact-top">
          <h2>Press Room &amp; Team News</h2>
          <span class="tiny">Official FPL status + club headlines</span>
        </div>
        <div class="vx-compact-bar">
          <div class="vx-compact-segs">
            <button type="button" class="${!useSquad ? 'is-on' : ''}" data-vx-pr-scope="all">All PL</button>
            ${squadIds.size ? `<button type="button" class="${useSquad ? 'is-on' : ''}" data-vx-pr-scope="squad">My Squad</button>` : ''}
          </div>
          <select class="vx-compact-select" data-vx-pr-team="1">
            <option value="ALL">Club: All</option>
            ${teams.map(t => `<option value="${vxEsc(t)}" ${st.team === t ? 'selected' : ''}>${vxEsc(t)}</option>`).join('')}
          </select>
          <input id="vxPressSearch" class="vx-compact-search" placeholder="⌕ Search player or status" value="${vxEsc(st.q)}">
        </div>
        <div class="vx-press-grid">
          <div>
            <div class="vx-compact-wrap">
              <table class="vx-compact-tbl">
                <thead><tr>
                  <th>Player</th><th>Club</th><th class="num">xMins</th><th>Verdict</th><th>Update</th><th></th>
                </tr></thead>
                <tbody>${shown.map(p => {
                  const code = vxVerdictCode(p);
                  const xm = p.xmins != null && Number.isFinite(+p.xmins) ? Math.round(+p.xmins) : '—';
                  const fullTeam = (appState?.catalog?.teams || []).find(t => +t.id === +p.team_id || t.short_name === p.team_short)?.name || p.team || p.team_short;
                  return `<tr>
                    <td>${vxMiniPlayerCell(p)}</td>
                    <td>${vxEsc(p.team_short)}</td>
                    <td class="num">${xm}</td>
                    <td><span class="vx-pill-tag ${vxSigClass(code)}" title="${vxEsc(vxVerdictReason(p))}">${vxEsc(code)}</span></td>
                    <td class="vx-news-cell" title="${vxEsc(p.news || 'No official update')}">${vxEsc(p.news || '—')}</td>
                    <td><button type="button" class="btn" style="min-height:26px;padding:0 8px;font-size:11px" data-vx-press-btn="1" data-short="${vxEsc(p.team_short)}" data-team="${vxEsc(fullTeam)}">Press</button></td>
                  </tr>`;
                }).join('') || `<tr><td colspan="6" class="tiny">No players match your filter.</td></tr>`}</tbody>
              </table>
            </div>
            <div class="vx-compact-foot">
              <span>${rows.length} players · Flagged updates shown first</span>
              <div class="vx-compact-pager">
                <button type="button" data-vx-ps-pg="-1" ${st.page === 0 ? 'disabled' : ''}>‹ Prev</button>
                <span>Page ${st.page + 1} / ${pages}</span>
                <button type="button" data-vx-ps-pg="1" ${st.page >= pages - 1 ? 'disabled' : ''}>Next ›</button>
              </div>
            </div>
          </div>
          <div id="pressHeadlines">
            <div class="vx-press-wire">
              <h3>Club Press Wire</h3>
              <p class="tiny">Select any club's <b>Press</b> button or pick a team above to load recent media headlines.</p>
            </div>
          </div>
        </div>
      </div>`;

      root.querySelectorAll('[data-vx-pr-scope]').forEach(b => b.addEventListener('click', () => { st.scope = b.dataset.vxPrScope; st.page = 0; window.renderPress(); }));
      root.querySelector('[data-vx-pr-team]')?.addEventListener('change', e => {
        st.team = e.target.value; st.page = 0;
        window.renderPress().then(() => {
          if (st.team !== 'ALL') {
            const curState = _vxState();
            const fullTeam = (curState?.catalog?.teams || []).find(t => t.short_name === st.team)?.name || st.team;
            window.loadPress(st.team, fullTeam);
          }
        });
      });
      root.querySelectorAll('[data-vx-ps-pg]').forEach(b => b.addEventListener('click', () => { st.page += Number(b.dataset.vxPsPg); window.renderPress(); }));
      root.querySelectorAll('[data-vx-press-btn]').forEach(b => b.addEventListener('click', () => window.loadPress(b.dataset.short, b.dataset.team)));
      const inp = root.querySelector('#vxPressSearch');
      inp?.addEventListener('input', () => {
        const pos = inp.selectionStart;
        st.q = inp.value; st.page = 0;
        window.renderPress().then(() => { const n = document.getElementById('vxPressSearch'); if (n) { n.focus(); n.setSelectionRange(pos, pos); } });
      });
      if (st.activeTeam) {
        window.loadPress(st.activeTeam, st.activeName || st.activeTeam);
      }
    };
  }

  /* 14. Unified Player Click Modals (Action Ref: Image 1, 4-Col Compare, Profile Ref: Image 2) */
  function installUnifiedPlayerModals() {
    if (window.__vxUnifiedModalsInstalled) return;
    window.__vxUnifiedModalsInstalled = true;

    const POS_NAMES = { 1: 'GK', 2: 'DEF', 3: 'MID', 4: 'FWD' };
    const POS_FULL = { GK: 'Goalkeeper', DEF: 'Defender', MID: 'Midfielder', FWD: 'Forward' };
    const localProfileCache = new Map();
    let statsFetchPromise = null;

    const _getMP = () => { try { return typeof MP !== 'undefined' ? MP : window.MP || null; } catch (_e) { return null; } };
    const _getHOME = () => { try { return typeof HOME !== 'undefined' ? HOME : window.HOME || null; } catch (_e) { return null; } };
    const _getChipState = () => { try { return typeof chipStrategyState !== 'undefined' ? chipStrategyState : window.chipStrategyState || null; } catch (_e) { return null; } };
    const _getTpEff = () => { try { return typeof window.tpEffective === 'function' ? window.tpEffective() : null; } catch (_e) { return null; } };

    function nVal(v) {
      if (v === null || v === undefined || v === '') return null;
      const n = Number(v);
      return Number.isFinite(n) ? n : null;
    }

    function fmtNum(v, dec = 0, suffix = '') {
      const n = nVal(v);
      if (n === null) return '—';
      const out = dec > 0 ? n.toFixed(dec) : String(Math.round(n));
      return suffix ? `${out}${suffix}` : out;
    }

    function fmtCompact(v) {
      const n = nVal(v);
      if (n === null) return '—';
      const abs = Math.abs(n);
      const sign = n < 0 ? '-' : '';
      if (abs >= 1e6) return `${sign}${(abs / 1e6).toFixed(1)}M`;
      if (abs >= 1e3) return `${sign}${(abs / 1e3).toFixed(1)}K`;
      return `${sign}${Math.round(abs).toLocaleString()}`;
    }

    function normalizePos(p) {
      if (!p) return 'MID';
      const raw = String(p.position || POS_NAMES[+p.element_type] || 'MID').toUpperCase();
      if (raw === 'GKP') return 'GK';
      return ['GK', 'DEF', 'MID', 'FWD'].includes(raw) ? raw : 'MID';
    }

    function ensurePlayerStatsLoaded() {
      const vs = _vxStatsObj();
      if (vs?.rows?.length && vs.rows.some(r => r.creativity != null || r.saves != null)) {
        return Promise.resolve(vs.rows);
      }
      if (statsFetchPromise) return statsFetchPromise;
      statsFetchPromise = fetch('/api/player-stats')
        .then(r => (r.ok ? r.json() : null))
        .then(d => {
          const rows = Array.isArray(d?.players) ? d.players : [];
          if (rows.length && vs) {
            vs.rows = rows;
            vs.meta = d;
            vs.updated = Date.now();
          }
          if (rows.length) {
            window._vxCompactDb = rows;
            const st = _vxState();
            if (st && (!st.playerDb || !st.playerDb.length)) st.playerDb = rows;
          }
          return rows;
        })
        .catch(() => [])
        .finally(() => { statsFetchPromise = null; });
      return statsFetchPromise;
    }

    function resolveContext(explicit) {
      if (explicit && explicit !== 'auto') return explicit;
      const tab = getActiveTabId();
      if (tab === 'manualplan') return 'plan';
      if (tab === 'planner') return 'optimization';
      if (tab === 'chips') return 'chip';
      if (tab === 'pitch') return 'home';
      if (tab === 'rivals') return 'rival';
      return 'player';
    }

    function getAllKnownPlayers() {
      const st = _vxState();
      const vs = _vxStatsObj();
      const hm = _getHOME();
      const mp = _getMP();
      const map = new Map();
      const ingest = (arr) => {
        if (!Array.isArray(arr)) return;
        for (const item of arr) {
          if (!item || !item.id) continue;
          const prev = map.get(+item.id);
          map.set(+item.id, prev ? { ...prev, ...item } : { ...item });
        }
      };
      ingest(hm?.data?.elements);
      ingest(st?.catalog?.players);
      ingest(st?.playerDb);
      ingest(window._vxCompactDb);
      ingest(vs?.rows);
      ingest(st?.squad);
      ingest(mp?.data?.candidates);
      ingest(mp?.weeks?.[mp?.wi || 0]?.players);
      return [...map.values()].map(raw => enrichPlayerRecord(raw));
    }

    function enrichPlayerRecord(raw) {
      if (!raw) return null;
      const st = _vxState();
      const hm = _getHOME();
      const teams = st?.catalog?.teams || hm?.data?.teams || [];
      const teamId = +(raw.team_id || raw.team || 0);
      const tObj = teams.find(t => +t.id === teamId || (raw.team_short && t.short_name === raw.team_short));
      const pos = normalizePos(raw);
      const etype = +(raw.element_type || ({ GK: 1, DEF: 2, MID: 3, FWD: 4 }[pos] || 3));
      const priceTenths = nVal(raw.price_tenths ?? raw.now_cost ?? (raw.price != null ? Math.round(+raw.price * 10) : null));
      const weeks = Array.isArray(raw.weeks) && raw.weeks.length
        ? raw.weeks
        : (st?.teamMatrix?.teams?.find(t => +t.id === (tObj?.id || teamId))?.weeks || []);
      const name = raw.name || raw.web_name || (raw.first_name && raw.second_name ? `${raw.first_name} ${raw.second_name}` : '') || 'Player';
      const minutes = nVal(raw.minutes) ?? 0;
      const starts = nVal(raw.starts ?? raw.appearances);
      const saves = nVal(raw.saves) ?? 0;
      const gc = nVal(raw.goals_conceded) ?? 0;
      const dcRaw = nVal(raw.defensive_contribution ?? raw.dc_actions);
      const tackles = nVal(raw.tackles);
      const cbi = nVal(raw.clearances_blocks_interceptions);
      const dcActions = dcRaw ?? ((tackles != null || cbi != null) ? ((tackles || 0) + (cbi || 0)) : null);
      const savePct = (saves + gc) > 0 ? (saves / (saves + gc)) * 100 : null;
      return {
        ...raw,
        id: +raw.id,
        name,
        web_name: raw.web_name || name,
        position: pos,
        element_type: etype,
        team_id: tObj?.id || teamId || raw.team_id,
        team_short: raw.team_short || tObj?.short_name || raw.team || '—',
        team: tObj?.name || (typeof raw.team === 'string' ? raw.team : '') || raw.team_short || 'Premier League',
        team_code: raw.team_code || tObj?.code || null,
        price_tenths: priceTenths,
        selected_by_percent: nVal(raw.selected_by_percent ?? raw.ownership),
        ep_next: nVal(raw.ep_next ?? raw.next_xpts),
        next_xpts: nVal(raw.next_xpts ?? raw.ep_next),
        form: nVal(raw.form),
        total_points: nVal(raw.total_points) ?? 0,
        points_per_game: nVal(raw.points_per_game) ?? (minutes > 0 && starts ? (nVal(raw.total_points) || 0) / Math.max(1, starts) : null),
        minutes,
        starts,
        appearances: nVal(raw.appearances ?? raw.starts),
        saves,
        save_pct: savePct,
        goals_conceded: gc,
        expected_goals_conceded: nVal(raw.expected_goals_conceded),
        penalties_saved: nVal(raw.penalties_saved) ?? 0,
        clean_sheets: nVal(raw.clean_sheets) ?? 0,
        goals_scored: nVal(raw.goals_scored) ?? 0,
        assists: nVal(raw.assists) ?? 0,
        expected_goals: nVal(raw.expected_goals),
        expected_assists: nVal(raw.expected_assists),
        expected_goal_involvements: nVal(raw.expected_goal_involvements),
        creativity: nVal(raw.creativity),
        threat: nVal(raw.threat),
        influence: nVal(raw.influence),
        ict_index: nVal(raw.ict_index),
        dc_actions: dcActions,
        dc_hits: nVal(raw.dc_hits),
        tackles,
        clearances_blocks_interceptions: cbi,
        recoveries: nVal(raw.recoveries),
        bonus: nVal(raw.bonus) ?? 0,
        bps: nVal(raw.bps) ?? 0,
        transfers_in_event: nVal(raw.transfers_in_event),
        transfers_out_event: nVal(raw.transfers_out_event),
        chance: nVal(raw.chance ?? raw.chance_of_playing_next_round),
        weeks,
      };
    }

    function resolveUnifiedPlayer(id, context, extraPlayer) {
      const pid = +id;
      if (!pid) return null;
      const ctx = resolveContext(context);
      const st = _vxState();
      const vs = _vxStatsObj();
      const hm = _getHOME();
      const mp = _getMP();
      const chip = _getChipState();
      const eff = ctx === 'optimization' ? _getTpEff() : null;
      const baseFn = typeof window.mpProfilePlayer === 'function' ? window.mpProfilePlayer : null;
      const baseResolved = baseFn ? (() => { try { return baseFn(pid, ctx); } catch (_e) { return null; } })() : null;
      const find = (arr) => (Array.isArray(arr) ? arr.find(x => +x.id === pid) : null);
      const merged = {
        ...(find(hm?.data?.elements) || {}),
        ...(find(st?.catalog?.players) || {}),
        ...(find(window._vxCompactDb) || {}),
        ...(find(st?.playerDb) || {}),
        ...(find(vs?.rows) || {}),
        ...(find(st?.squad) || {}),
        ...(baseResolved || {}),
        ...(ctx === 'plan' ? (find(mp?.weeks?.[mp?.wi || 0]?.players) || find(mp?.data?.candidates) || {}) : {}),
        ...(ctx === 'optimization' ? (find(eff?.all_players) || {}) : {}),
        ...(ctx === 'chip' ? (find(chip?.result?.players) || {}) : {}),
        ...(extraPlayer && typeof extraPlayer === 'object' ? extraPlayer : {}),
        id: pid,
      };
      return enrichPlayerRecord(merged);
    }

    function getPortraitCandidates(p) {
      const urls = [];
      const push = (u) => { if (u && !urls.includes(u)) urls.push(u); };
      if (typeof window.photoUrlsFor === 'function') {
        try { (window.photoUrlsFor(p) || []).forEach(push); } catch (_e) {}
      }
      if (Array.isArray(p?.photo_urls)) p.photo_urls.forEach(push);
      const code = String(p?.code || p?.photo || '').replace(/[^0-9]/g, '');
      if (code) {
        push(`https://resources.premierleague.com/premierleague25/photos/players/250x250/${code}.png`);
        push(`https://resources.premierleague.com/premierleague25/photos/players/110x140/${code}.png`);
        push(`https://resources.premierleague.com/premierleague/photos/players/250x250/p${code}.png`);
        push(`https://resources.premierleague.com/premierleague/photos/players/110x140/p${code}.png`);
      }
      push('/silhouette.svg');
      return urls;
    }

    function getBadgeUrl(pOrTeam) {
      if (!pOrTeam) return '/api/jersey/ARS.svg';
      if (typeof pOrTeam === 'object') {
        if (typeof window.badgeUrlsFor === 'function') {
          try {
            const list = window.badgeUrlsFor(pOrTeam);
            if (Array.isArray(list) && list.length) return list[0];
          } catch (_e) {}
        }
        if (Array.isArray(pOrTeam.badge_urls) && pOrTeam.badge_urls.length) return pOrTeam.badge_urls[0];
        if (pOrTeam.team_code) return `/crest/${pOrTeam.team_code}.png`;
        if (pOrTeam.team_short) return `/api/jersey/${encodeURIComponent(pOrTeam.team_short)}.svg`;
      }
      const short = String(pOrTeam);
      const st = _vxState();
      const hm = _getHOME();
      const t = (st?.catalog?.teams || hm?.data?.teams || []).find(x => x.short_name === short || +x.id === +short);
      if (t?.code) return `https://resources.premierleague.com/premierleague/badges/70/t${t.code}.png`;
      return `/api/jersey/${encodeURIComponent(short)}.svg`;
    }

    function fdrToneClass(fdr) {
      if (typeof window.fdrClassVal === 'function') return `vortex-fdr ${window.fdrClassVal(fdr)}`;
      const v = nVal(fdr);
      if (v === null) return 'vx-fx-neutral';
      if (v <= 2.6) return 'vortex-fdr vfdrGreen';
      if (v <= 3.5) return 'vortex-fdr vfdrCyan';
      if (v <= 4.0) return 'vortex-fdr vfdrGrey';
      return 'vortex-fdr vfdrRed';
    }

    function bindImgFallback(img, candidates) {
      if (!img) return;
      let idx = 0;
      img.onerror = () => {
        idx += 1;
        if (idx < candidates.length) img.src = candidates[idx];
        else img.onerror = null;
      };
    }

    function wireImageFallbacks(root) {
      root.querySelectorAll('img[data-vx-fallbacks]').forEach(img => {
        try {
          const list = JSON.parse(img.dataset.vxFallbacks || '[]');
          if (Array.isArray(list) && list.length) bindImgFallback(img, list);
        } catch (_e) {}
      });
    }

    function portraitHtml(p, cls) {
      const cands = getPortraitCandidates(p);
      return `<img class="${cls}" src="${vxEsc(cands[0])}" data-vx-fallbacks="${vxEsc(JSON.stringify(cands))}" alt="${vxEsc(p?.name || 'Player')}" decoding="async">`;
    }

    function cleanupLegacyModals() {
      document.getElementById('mpPopover')?.remove();
      document.getElementById('mpProfile')?.remove();
      try { if (typeof window.mpClosePop === 'function') window.mpClosePop(); } catch (_e) {}
      const m = document.getElementById('modal');
      if (m && m.classList.contains('show')) {
        try { if (typeof window.closeModal === 'function') window.closeModal(); else m.classList.remove('show'); } catch (_e) {}
      }
      ['rvHistorical', 'rvPlayingDialog'].forEach(did => {
        const dlg = document.getElementById(did);
        if (dlg?.open) try { dlg.close(); } catch (_e) {}
      });
    }

    function syncBodyScrollLock() {
      const anyOpen = Boolean(
        document.getElementById('vxPlayerActionOverlay') ||
        document.getElementById('vxPlayerProfileOverlay') ||
        document.getElementById('vxPlayerCompareOverlay')
      );
      document.body.style.overflow = anyOpen ? 'hidden' : '';
    }

    function mountOverlay(id, extraCls, cardCls) {
      let bd = document.getElementById(id);
      if (bd) bd.remove();
      bd = document.createElement('div');
      bd.id = id;
      bd.className = `vx-umodal-backdrop ${extraCls || ''}`.trim();
      bd.setAttribute('role', 'dialog');
      bd.setAttribute('aria-modal', 'true');
      const card = document.createElement('div');
      card.className = `vx-umodal-card ${cardCls || ''}`.trim();
      bd.appendChild(card);
      bd.addEventListener('click', (e) => {
        if (e.target === bd) closeOverlayById(id);
      });
      document.body.appendChild(bd);
      requestAnimationFrame(() => { bd.setAttribute('data-open', 'true'); });
      syncBodyScrollLock();
      return { bd, card };
    }

    function closeOverlayById(id) {
      const bd = document.getElementById(id);
      if (!bd) return false;
      bd.remove();
      syncBodyScrollLock();
      return true;
    }

    function closeAllUnifiedModals() {
      closeOverlayById('vxPlayerCompareOverlay');
      closeOverlayById('vxPlayerProfileOverlay');
      closeOverlayById('vxPlayerActionOverlay');
    }

    async function fetchProfileData(id) {
      const cached = localProfileCache.get(+id);
      const mp = _getMP();
      const mpCached = mp?.profileCache?.[+id];
      const best = (cached && Date.now() - cached.time < 120000) ? cached.data : (mpCached && Date.now() - mpCached.time < 120000 ? mpCached.data : null);
      if (best && !best.history_unavailable) return best;
      try {
        const res = await fetch(`/api/manual-plan/profile/${+id}`, { cache: 'no-store' });
        if (!res.ok) return best;
        const json = await res.json();
        const data = json.data || json;
        localProfileCache.set(+id, { time: Date.now(), data });
        if (mp && mp.profileCache) mp.profileCache[+id] = { time: Date.now(), data };
        return data;
      } catch (_e) {
        return best;
      }
    }

    function getStatusTag(p) {
      const st = String(p?.status || 'a').toLowerCase();
      const ch = nVal(p?.chance);
      if (st === 'i') return { text: 'Injured', out: true };
      if (st === 's') return { text: 'Susp', out: true };
      if (st === 'u' || st === 'n') return { text: 'Out', out: true };
      if (st === 'd' || (ch !== null && ch < 100)) return { text: ch !== null ? `${Math.round(ch)}%` : 'Doubt', out: ch !== null && ch <= 25 };
      return null;
    }

    function getSquadCapabilities(id, preferredContext) {
      const pid = +id;
      const mp = _getMP();
      const st = _vxState();
      const chip = _getChipState();
      const eff = _getTpEff();

      // Identify which editable squad contains this player, honoring preferred context first
      let ctx = resolveContext(preferredContext);
      const hasPlan = Boolean(mp?.weeks?.[mp?.wi]?.players?.some(x => +x.id === pid));
      const hasHome = Boolean(st?.squad?.some(x => +x.id === pid));
      const hasOpt = Boolean(eff?.all_players?.some(x => +x.id === pid));
      const hasChip = Boolean(chip?.result?.players?.some(x => +x.id === pid));
      const hasPlanner = Boolean(st?.planner?.players?.some(x => +x.id === pid));

      if (ctx === 'plan' && !hasPlan) ctx = hasHome ? 'home' : ctx;
      else if (ctx === 'home' && !hasHome) ctx = hasPlan ? 'plan' : ctx;
      else if (ctx === 'optimization' && !hasOpt) ctx = hasPlan ? 'plan' : hasHome ? 'home' : ctx;
      else if (ctx === 'chip' && !hasChip) ctx = hasPlan ? 'plan' : hasHome ? 'home' : ctx;
      else if ((ctx === 'player' || ctx === 'rival') && hasHome && getActiveTabId() === 'players') ctx = 'home';

      if (ctx === 'plan' && hasPlan) {
        const w = mp.weeks[mp.wi];
        const p = w.players.find(x => +x.id === pid);
        const isStar = w.star.includes(pid);
        const isBench = w.bench.includes(pid);
        const benchIdx = w.bench.indexOf(pid);
        const legalSwaps = w.players.filter(x => +x.id !== pid && typeof window.mpLegalSwap === 'function' && window.mpLegalSwap(pid, x.id, w));
        return {
          mode: 'plan',
          inSquad: true,
          weekObj: w,
          player: p,
          canSwap: legalSwaps.length > 0,
          swapTargets: legalSwaps,
          canTransfer: typeof window.mpReplace === 'function',
          isStarter: isStar,
          isBench,
          isCap: +w.cap === pid,
          isVice: +w.vice === pid,
          canBenchUp: isBench && p.position !== 'GK' && benchIdx > 1,
          canBenchDown: isBench && p.position !== 'GK' && benchIdx >= 1 && benchIdx < w.bench.length - 1,
          canEditSale: typeof window.mpEditSale === 'function',
          purchasePrice: p.purchase_price_tenths ?? null,
          sellPrice: p.selling_price_tenths ?? p.price_tenths ?? null,
        };
      }
      if (ctx === 'home' && hasHome) {
        const lineup = typeof window.currentLineup === 'function' ? window.currentLineup() : { starters: [], bench: [] };
        const star = (lineup.starters || []).map(x => +x.id);
        const bench = (lineup.bench || []).map(x => +x.id);
        const isStar = star.includes(pid);
        const pool = isStar ? (lineup.bench || []) : (lineup.starters || []);
        const legalSwaps = pool.filter(x => typeof window.canSubstitute === 'function' && window.canSubstitute(pid, x.id));
        const curCap = typeof window.capId === 'function' ? +window.capId() : +(st?.captainId || 0);
        const curVice = typeof window.viceId === 'function' ? +window.viceId() : +(st?.viceId || 0);
        return {
          mode: 'home',
          inSquad: true,
          player: st.squad.find(x => +x.id === pid),
          canSwap: legalSwaps.length > 0,
          swapTargets: legalSwaps,
          canTransfer: typeof window.openTransferCandidates === 'function' || typeof window.beginReplace === 'function',
          isStarter: isStar,
          isBench: bench.includes(pid),
          isCap: curCap === pid,
          isVice: curVice === pid,
          purchasePrice: st.squad.find(x => +x.id === pid)?.purchase_price_tenths ?? null,
          sellPrice: st.squad.find(x => +x.id === pid)?.selling_price_tenths ?? null,
        };
      }
      if (ctx === 'optimization' && hasOpt) {
        const star = (eff.starters || []).map(x => +x.id);
        const bench = (eff.bench || []).map(x => +x.id);
        const isStar = star.includes(pid);
        const me = eff.all_players.find(x => +x.id === pid);
        const pool = isStar ? (eff.bench || []) : (eff.starters || []);
        const legalSwaps = pool.filter(x => {
          if ((me.position === 'GK') !== (x.position === 'GK')) return false;
          const next = isStar ? star.map(z => (z === pid ? +x.id : z)) : star.map(z => (z === +x.id ? pid : z));
          return typeof window.tpLegalXi === 'function' && window.tpLegalXi(next, eff.all_players);
        });
        return {
          mode: 'optimization',
          inSquad: true,
          player: me,
          canSwap: legalSwaps.length > 0,
          swapTargets: legalSwaps,
          canTransfer: typeof window.tpChooseOut === 'function',
          isStarter: isStar,
          isBench: bench.includes(pid),
          isCap: +eff.captain_id === pid,
          isVice: +eff.vice_id === pid,
        };
      }
      if (ctx === 'chip' && hasChip) {
        const d = chip.result;
        const star = (d.starters || []).map(x => +x.id);
        const isStar = star.includes(pid);
        const me = d.players.find(x => +x.id === pid);
        const pool = isStar ? (d.bench || []) : (d.starters || []);
        const legalSwaps = pool.filter(x => {
          if ((me.position === 'GK') !== (x.position === 'GK')) return false;
          const next = isStar ? star.map(z => (z === pid ? +x.id : z)) : star.map(z => (z === +x.id ? pid : z));
          return typeof window.validStrategyXi === 'function' && window.validStrategyXi(next);
        });
        return {
          mode: 'chip',
          inSquad: true,
          player: me,
          canSwap: legalSwaps.length > 0,
          swapTargets: legalSwaps,
          canTransfer: typeof window.openStrategyTransfers === 'function',
          isStarter: isStar,
          isLocked: chip.locks?.has(pid),
        };
      }
      if (ctx === 'planner' && hasPlanner) {
        return {
          mode: 'planner',
          inSquad: true,
          player: st.planner.players.find(x => +x.id === pid),
          canSwap: false,
          swapTargets: [],
          canTransfer: typeof window.openPlannerTransferCandidates === 'function',
        };
      }
      return { mode: ctx, inSquad: false, canSwap: false, swapTargets: [], canTransfer: false };
    }

    function getUpcomingFixtures(p, context, weekStartGw) {
      const mp = _getMP();
      const weeks = Array.isArray(p?.weeks) ? p.weeks : [];
      const baseGw = weekStartGw ?? (context === 'plan' ? mp?.weeks?.[mp?.wi]?.gw : null) ?? weeks[0]?.gw ?? _vxState()?.gw ?? 1;
      let startIdx = weeks.findIndex(w => +w.gw >= +baseGw);
      if (startIdx < 0) startIdx = 0;
      const list = weeks.slice(startIdx, startIdx + 6);
      return list.map((w, idx) => {
        const fs = Array.isArray(w.fixtures) ? w.fixtures : [];
        let xp = nVal(w.xpts);
        if (xp === null && context === 'plan' && typeof window.mpXp === 'function' && mp?.weeks?.[mp?.wi]) {
          try { xp = nVal(window.mpXp(p, mp.weeks[mp.wi].i + idx)); } catch (_e) {}
        }
        if (xp === null && typeof window.mpProjected === 'function') {
          try { xp = nVal(window.mpProjected(p, w.gw)); } catch (_e) {}
        }
        if (xp === null && idx === 0) xp = nVal(p?.next_xpts ?? p?.ep_next);
        const f0 = fs[0];
        const worstFdr = fs.length ? Math.max(...fs.map(f => nVal(f.fdr) ?? 0)) || f0?.fdr : null;
        return {
          gw: w.gw,
          fixtures: fs,
          oppLabel: fs.length ? fs.map(f => `${f.home ? '(H)' : '(A)'} ${f.opp_name || f.opp_short || ''}`).join(' / ') : 'Blank GW',
          oppShortLabel: fs.length ? fs.map(f => `${f.opp_short || ''}${f.home ? ' (H)' : ' (A)'}`).join(' / ') : 'BGW',
          oppShort: f0?.opp_short || '',
          fdr: worstFdr,
          xpts: xp,
        };
      });
    }

    /* ----------------------------------------------------------------------
       MODAL 1: PLAYER ACTION MODAL (Ref: Image 1)
       ---------------------------------------------------------------------- */
    function openUnifiedActionModal(id, context = 'auto', extra = null) {
      cleanupLegacyModals();
      const extraPlayer = extra?.player || (extra && extra.id ? extra : null);
      const ctx = resolveContext(context);
      let p = resolveUnifiedPlayer(id, ctx, extraPlayer);
      if (!p) {
        if (typeof window.toast === 'function') window.toast('Player data is not loaded yet');
        return;
      }

      const activeOverlay = document.getElementById('vxPlayerActionOverlay');
      const { bd, card } = activeOverlay
        ? { bd: activeOverlay, card: activeOverlay.querySelector('.vx-umodal-card') }
        : mountOverlay('vxPlayerActionOverlay', '', 'vx-umodal-card--action');

      let swapOpen = false;

      const render = () => {
        p = resolveUnifiedPlayer(id, ctx, extraPlayer) || p;
        const caps = getSquadCapabilities(id, ctx);
        const statusTag = getStatusTag(p);
        const own = nVal(p.selected_by_percent);
        const eo = typeof window.ownershipEoEstimate === 'function' ? window.ownershipEoEstimate(p) : own;
        const fixtures = getUpcomingFixtures(p, caps.mode, extra?.gw);
        const clubBadge = getBadgeUrl(p);
        const priceTxt = p.price_tenths != null ? `${(p.price_tenths / 10).toFixed(1)}m` : '—';
        const showOwnedPrices = caps.inSquad && (caps.purchasePrice != null || caps.sellPrice != null || caps.mode === 'plan');
        const buyTxt = caps.purchasePrice != null ? (caps.purchasePrice / 10).toFixed(1) : (p.price_tenths != null ? (p.price_tenths / 10).toFixed(1) : '—');
        const curTxt = p.price_tenths != null ? (p.price_tenths / 10).toFixed(1) : '—';
        const sellTxt = caps.sellPrice != null ? (caps.sellPrice / 10).toFixed(1) : curTxt;

        const swapDisabledTip = caps.inSquad
          ? 'No legal formation swap available with bench'
          : 'Available when inspecting a player in your Plan or Squad XI/Bench';
        const transferDisabledTip = 'Transfer replacement works for players inside your active squad';

        const swapTargetsHtml = swapOpen ? `
          <div class="vx-act-swappanel">
            <div class="vx-act-swappanel-head">
              <span>${caps.isStarter ? 'Swap starter with eligible bench player' : 'Bring into starting XI (legal formations only)'}</span>
              ${caps.mode === 'plan' && typeof window.mpSwapMenu === 'function'
                ? `<button type="button" class="vx-act-mini" data-vx-act="swap-pitch">Pick on Pitch</button>`
                : ''}
            </div>
            <div class="vx-act-swaplist">
              ${caps.swapTargets.map(x => {
                const xp = x.next_xpts ?? (typeof window.mpProjected === 'function' ? window.mpProjected(x, caps.weekObj?.gw || _vxState()?.gw) : null);
                const cands = getPortraitCandidates(x);
                return `<button type="button" class="vx-act-swaprow" data-vx-swap-target="${+x.id}">
                  <img src="${vxEsc(cands[0])}" data-vx-fallbacks="${vxEsc(JSON.stringify(cands))}" alt="">
                  <div class="vx-act-swaprow-meta">
                    <b>${vxEsc(x.name)}</b>
                    <small>${vxEsc(x.position)} · ${vxEsc(x.team_short || '')} · ${xp != null ? Number(xp).toFixed(1) + ' xPts' : vxMoney(x.price_tenths)}</small>
                  </div>
                  <span class="vx-act-mini is-on">SWAP</span>
                </button>`;
              }).join('') || '<p class="tiny" style="margin:2px 0">No legal swap available for current formation.</p>'}
            </div>
          </div>` : '';

        const squadBarHtml = caps.inSquad ? `
          <div class="vx-act-squadbar">
            ${caps.isStarter && (caps.mode === 'plan' || caps.mode === 'home' || caps.mode === 'optimization') ? `
              <button type="button" class="vx-act-mini ${caps.isCap ? 'is-on' : ''}" data-vx-act="cap">♛ Captain</button>
              <button type="button" class="vx-act-mini ${caps.isVice ? 'is-on' : ''}" data-vx-act="vice">Ⓥ Vice</button>
            ` : ''}
            ${caps.canBenchUp ? `<button type="button" class="vx-act-mini" data-vx-act="bench-up">Bench ↑</button>` : ''}
            ${caps.canBenchDown ? `<button type="button" class="vx-act-mini" data-vx-act="bench-down">Bench ↓</button>` : ''}
            ${caps.canEditSale ? `<button type="button" class="vx-act-mini" data-vx-act="edit-sale">✎ Sell ${vxEsc(vxMoney(caps.sellPrice ?? p.price_tenths))}</button>` : ''}
            ${caps.mode === 'chip' ? `
              <button type="button" class="vx-act-mini ${caps.isLocked ? 'is-on' : ''}" data-vx-act="chip-lock">${caps.isLocked ? 'Unlock' : 'Lock'}</button>
              <button type="button" class="vx-act-mini" data-vx-act="chip-exclude">Exclude</button>
            ` : ''}
          </div>` : '';

        card.innerHTML = `
          <div class="vx-umodal-head">
            <div class="vx-umodal-brand">
              <img class="vx-umodal-logo" src="/logo.png" alt="FPL VORTEX">
              <h2 class="vx-umodal-title">${vxEsc(p.name)} <span class="vx-price-dot">•</span> ${vxEsc(priceTxt)}</h2>
            </div>
            <div class="vx-umodal-head-right">
              <button type="button" class="vx-umodal-close" data-vx-close="action" aria-label="Close player modal" title="Close (Esc)">×</button>
            </div>
          </div>

          <div class="vx-act-body">
            <div class="vx-act-top">
              <div class="vx-act-identity">
                <div class="vx-act-portrait">
                  ${portraitHtml(p, 'vx-act-photo')}
                  <img class="vx-act-portrait-crest" src="${vxEsc(clubBadge)}" alt="${vxEsc(p.team_short || '')}">
                  ${statusTag ? `<span class="vx-act-status-dot ${statusTag.out ? 'is-out' : ''}">${vxEsc(statusTag.text)}</span>` : ''}
                </div>
                <div class="vx-act-info">
                  <h3 class="vx-act-name">${vxEsc(p.name)}</h3>
                  <div class="vx-act-clubline">
                    <span class="vx-act-pos">${vxEsc(p.position)}</span>
                    <span>/</span>
                    <span>${vxEsc(p.team || p.team_short)}</span>
                    <img src="${vxEsc(clubBadge)}" alt="${vxEsc(p.team_short || '')}">
                  </div>
                  <div class="vx-act-meta-badges">
                    <div class="vx-act-chip">
                      <span>Ownership</span>
                      <strong>${own !== null ? own.toFixed(1) + '%' : '—'}</strong>
                    </div>
                    <div class="vx-act-chip">
                      <span>${eo !== null ? 'EO Est.' : 'Form'}</span>
                      <strong>${eo !== null ? eo.toFixed(1) + '%' : fmtNum(p.form, 1)}</strong>
                    </div>
                  </div>
                </div>
              </div>

              <div class="vx-act-buttons">
                <button type="button" class="vx-act-btn vx-act-btn--swap" data-vx-act="swap" ${caps.canSwap ? '' : `disabled title="${vxEsc(swapDisabledTip)}"`}>
                  <svg viewBox="0 0 24 24"><path d="M17 1l4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><path d="M7 23l-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>
                  <span>SWAP</span>
                </button>
                <button type="button" class="vx-act-btn vx-act-btn--transfer" data-vx-act="transfer" ${caps.canTransfer ? '' : `disabled title="${vxEsc(transferDisabledTip)}"`}>
                  <svg viewBox="0 0 24 24"><path d="M7 16V4M7 4L3 8M7 4l4 4M17 8v12M17 20l4-4M17 20l-4-4"/></svg>
                  <span>TRANSFER</span>
                </button>
                <button type="button" class="vx-act-btn vx-act-btn--profile" data-vx-act="profile">
                  <svg viewBox="0 0 24 24"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
                  <span>PROFILE</span>
                </button>
                <button type="button" class="vx-act-btn vx-act-btn--compare" data-vx-act="compare">
                  <svg viewBox="0 0 24 24"><path d="M12 3v18M4 7h16"/><path d="M4 7l-2 6h4l-2-6zM20 7l-2 6h4l-2-6z"/></svg>
                  <span>COMPARE</span>
                </button>
              </div>
            </div>

            ${p.news ? `<div class="vx-act-news">${vxEsc(p.news)}</div>` : ''}
            ${swapTargetsHtml}
            ${squadBarHtml}

            <div class="vx-act-fixtures">
              ${fixtures.map(fx => `
                <div class="vx-act-fxrow ${fdrToneClass(fx.fdr)}">
                  <span class="vx-act-fx-gw">${vxEsc(fx.gw)}</span>
                  <div class="vx-act-fx-opp">
                    ${fx.oppShort ? `<img src="${vxEsc(getBadgeUrl(fx.oppShort))}" alt="">` : ''}
                    <span>${vxEsc(fx.oppLabel)}</span>
                  </div>
                  <span class="vx-act-fx-xp">${fx.xpts !== null ? `${fx.xpts.toFixed(1)} xPts` : '—'}</span>
                </div>
              `).join('') || '<p class="tiny" style="text-align:center;margin:6px 0">Upcoming fixture forecast unavailable</p>'}
            </div>

            <div class="vx-act-pricebox">
              <div class="vx-act-pricegrid">
                ${showOwnedPrices ? `
                  <div><span>Purchase</span><strong>${vxEsc(buyTxt)}</strong></div>
                  <div class="is-current"><span>Current</span><strong>${vxEsc(curTxt)}</strong></div>
                  <div><span>Sell</span><strong>${vxEsc(sellTxt)}</strong></div>
                ` : `
                  <div><span>Total Pts</span><strong>${fmtNum(p.total_points, 0)}</strong></div>
                  <div class="is-current"><span>Current</span><strong>${vxEsc(curTxt)}</strong></div>
                  <div><span>Form</span><strong>${fmtNum(p.form, 1)}</strong></div>
                `}
              </div>
              ${showOwnedPrices ? `<p class="vx-act-pricenote">A price drop will affect your selling value</p>` : ''}
            </div>
          </div>
        `;

        wireImageFallbacks(card);
        card.querySelector('[data-vx-close="action"]')?.addEventListener('click', () => closeOverlayById('vxPlayerActionOverlay'));
        card.querySelector('[data-vx-act="profile"]')?.addEventListener('click', () => openUnifiedProfileModal(id, ctx, extraPlayer));
        card.querySelector('[data-vx-act="compare"]')?.addEventListener('click', () => openUnifiedCompareModal(id, ctx, p));
        card.querySelector('[data-vx-act="swap"]')?.addEventListener('click', () => {
          swapOpen = !swapOpen;
          render();
        });
        card.querySelector('[data-vx-act="swap-pitch"]')?.addEventListener('click', () => {
          closeOverlayById('vxPlayerActionOverlay');
          if (typeof window.mpSwapMenu === 'function') window.mpSwapMenu(id);
        });
        card.querySelectorAll('[data-vx-swap-target]').forEach(btn => {
          btn.addEventListener('click', () => {
            const targetId = +btn.dataset.vxSwapTarget;
            closeOverlayById('vxPlayerActionOverlay');
            if (caps.mode === 'plan' && typeof window.mpSwap === 'function') window.mpSwap(id, targetId);
            else if (caps.mode === 'home' && typeof window.applySubstitute === 'function') window.applySubstitute(id, targetId);
            else if (caps.mode === 'optimization' && typeof window.tpSwap === 'function') window.tpSwap(id, targetId);
            else if (caps.mode === 'chip' && typeof window.applyStrategySwitch === 'function') window.applyStrategySwitch(id, targetId);
          });
        });
        card.querySelector('[data-vx-act="transfer"]')?.addEventListener('click', () => {
          closeOverlayById('vxPlayerActionOverlay');
          if (caps.mode === 'plan' && typeof window.mpReplace === 'function') {
            window.mpReplace(id);
            setTimeout(() => document.getElementById('mpMarket')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 60);
          } else if (caps.mode === 'home') {
            if (getActiveTabId() === 'players' && typeof window.beginReplace === 'function') window.beginReplace(id);
            else if (typeof window.openTransferCandidates === 'function') window.openTransferCandidates(id);
          } else if (caps.mode === 'optimization' && typeof window.tpChooseOut === 'function') {
            window.tpChooseOut(id);
          } else if (caps.mode === 'chip' && typeof window.openStrategyTransfers === 'function') {
            window.openStrategyTransfers(id);
          } else if (caps.mode === 'planner' && typeof window.openPlannerTransferCandidates === 'function') {
            window.openPlannerTransferCandidates(id);
          }
        });
        card.querySelector('[data-vx-act="cap"]')?.addEventListener('click', () => {
          if (caps.mode === 'plan' && typeof window.mpArmband === 'function') window.mpArmband(id, 'cap');
          else if (caps.mode === 'home' && typeof window.setCaptain === 'function') window.setCaptain(id);
          else if (caps.mode === 'optimization' && typeof window.tpCaptain === 'function') window.tpCaptain(id);
          render();
        });
        card.querySelector('[data-vx-act="vice"]')?.addEventListener('click', () => {
          if (caps.mode === 'plan' && typeof window.mpArmband === 'function') window.mpArmband(id, 'vice');
          else if (caps.mode === 'home' && typeof window.setVice === 'function') window.setVice(id);
          else if (caps.mode === 'optimization' && typeof window.tpVice === 'function') window.tpVice(id);
          render();
        });
        card.querySelector('[data-vx-act="bench-up"]')?.addEventListener('click', () => {
          if (typeof window.mpBenchOrder === 'function') window.mpBenchOrder(id, -1);
          render();
        });
        card.querySelector('[data-vx-act="bench-down"]')?.addEventListener('click', () => {
          if (typeof window.mpBenchOrder === 'function') window.mpBenchOrder(id, 1);
          render();
        });
        card.querySelector('[data-vx-act="edit-sale"]')?.addEventListener('click', () => {
          if (typeof window.mpEditSale === 'function') window.mpEditSale(id);
          render();
        });
        card.querySelector('[data-vx-act="chip-lock"]')?.addEventListener('click', () => {
          if (typeof window.strategyLock === 'function') window.strategyLock(id);
          render();
        });
        card.querySelector('[data-vx-act="chip-exclude"]')?.addEventListener('click', () => {
          closeOverlayById('vxPlayerActionOverlay');
          if (typeof window.strategyExclude === 'function') window.strategyExclude(id);
        });
      };

      render();
      card.querySelector('.vx-umodal-close')?.focus({ preventScroll: true });
      ensurePlayerStatsLoaded().then(() => {
        if (document.getElementById('vxPlayerActionOverlay')) render();
      });
    }

    /* ----------------------------------------------------------------------
       MODAL 2: PLAYER COMPARE MODAL (4-Column Portrait + PNG Share/Download)
       ---------------------------------------------------------------------- */
    function getCompareMetricSpecs(pos, mode) {
      const p90 = mode === 'per90';
      const scale = (raw, mins) => {
        const v = nVal(raw);
        if (v === null) return null;
        if (!p90) return v;
        const m = nVal(mins) || 0;
        return m > 0 ? (v * 90) / m : null;
      };
      const avgFdr = (p) => {
        const fs = (p?.weeks || []).slice(0, 5).map(w => {
          const fl = w.fixtures || [];
          return fl.length ? nVal(fl[0].fdr) : null;
        }).filter(v => v !== null);
        return fs.length ? fs.reduce((a, b) => a + b, 0) / fs.length : null;
      };

      const shared = [
        { key: 'price', label: 'Price (£m)', dec: 1, lowerBest: true, get: p => (p.price_tenths != null ? p.price_tenths / 10 : null), fmt: v => `£${v.toFixed(1)}m` },
        { key: 'own', label: 'Ownership', dec: 1, get: p => p.selected_by_percent, fmt: v => `${v.toFixed(1)}%` },
        { key: 'pts', label: p90 ? 'Points / 90' : 'Total Points', dec: p90 ? 2 : 0, get: p => scale(p.total_points, p.minutes) },
        { key: 'form', label: 'Form', dec: 1, get: p => p.form },
        { key: 'xpts', label: 'Next GW xPts', dec: 1, get: p => p.next_xpts ?? p.ep_next },
        { key: 'fdr', label: '5-GW Avg FDR', dec: 2, lowerBest: true, get: avgFdr },
        { key: 'mins', label: 'Minutes', dec: 0, get: p => p.minutes },
      ];

      const byPos = {
        GK: [
          { key: 'saves', label: p90 ? 'Saves / 90' : 'Saves', dec: p90 ? 2 : 0, get: p => scale(p.saves, p.minutes) },
          { key: 'savepct', label: 'Save %', dec: 1, get: p => p.save_pct, fmt: v => `${v.toFixed(1)}%` },
          { key: 'cs', label: p90 ? 'Clean Sheets / 90' : 'Clean Sheets', dec: p90 ? 2 : 0, get: p => scale(p.clean_sheets, p.minutes) },
          { key: 'gc', label: p90 ? 'Goals Conc / 90' : 'Goals Conceded', dec: 2, lowerBest: true, get: p => scale(p.goals_conceded, p.minutes) },
          { key: 'xgc', label: p90 ? 'xGC / 90' : 'xGC', dec: 2, lowerBest: true, get: p => scale(p.expected_goals_conceded, p.minutes) },
          { key: 'psave', label: 'Penalty Saves', dec: 0, get: p => p.penalties_saved },
        ],
        DEF: [
          { key: 'cs', label: p90 ? 'Clean Sheets / 90' : 'Clean Sheets', dec: p90 ? 2 : 0, get: p => scale(p.clean_sheets, p.minutes) },
          { key: 'gc', label: p90 ? 'Goals Conc / 90' : 'Goals Conceded', dec: 2, lowerBest: true, get: p => scale(p.goals_conceded, p.minutes) },
          { key: 'xgc', label: p90 ? 'xGC / 90' : 'xGC', dec: 2, lowerBest: true, get: p => scale(p.expected_goals_conceded, p.minutes) },
          { key: 'goals', label: p90 ? 'Goals / 90' : 'Goals', dec: p90 ? 2 : 0, get: p => scale(p.goals_scored, p.minutes) },
          { key: 'assists', label: p90 ? 'Assists / 90' : 'Assists', dec: p90 ? 2 : 0, get: p => scale(p.assists, p.minutes) },
          { key: 'xgi', label: p90 ? 'xGI / 90' : 'xGI', dec: 2, get: p => scale(p.expected_goal_involvements, p.minutes) },
          { key: 'dc', label: p90 ? 'DefCon / 90' : 'DefCon Actions', dec: p90 ? 1 : 0, get: p => scale(p.dc_actions, p.minutes) },
        ],
        MID: [
          { key: 'goals', label: p90 ? 'Goals / 90' : 'Goals', dec: p90 ? 2 : 0, get: p => scale(p.goals_scored, p.minutes) },
          { key: 'assists', label: p90 ? 'Assists / 90' : 'Assists', dec: p90 ? 2 : 0, get: p => scale(p.assists, p.minutes) },
          { key: 'xg', label: p90 ? 'xG / 90' : 'xG', dec: 2, get: p => scale(p.expected_goals, p.minutes) },
          { key: 'xa', label: p90 ? 'xA / 90' : 'xA', dec: 2, get: p => scale(p.expected_assists, p.minutes) },
          { key: 'xgi', label: p90 ? 'xGI / 90' : 'xGI', dec: 2, get: p => scale(p.expected_goal_involvements, p.minutes) },
          { key: 'creativity', label: p90 ? 'Creativity / 90' : 'Creativity (KP)', dec: 1, get: p => scale(p.creativity, p.minutes) },
          { key: 'threat', label: p90 ? 'Threat / 90' : 'Threat (Shots)', dec: 1, get: p => scale(p.threat, p.minutes) },
        ],
        FWD: [
          { key: 'goals', label: p90 ? 'Goals / 90' : 'Goals', dec: p90 ? 2 : 0, get: p => scale(p.goals_scored, p.minutes) },
          { key: 'assists', label: p90 ? 'Assists / 90' : 'Assists', dec: p90 ? 2 : 0, get: p => scale(p.assists, p.minutes) },
          { key: 'xg', label: p90 ? 'xG / 90' : 'xG', dec: 2, get: p => scale(p.expected_goals, p.minutes) },
          { key: 'xa', label: p90 ? 'xA / 90' : 'xA', dec: 2, get: p => scale(p.expected_assists, p.minutes) },
          { key: 'xgi', label: p90 ? 'xGI / 90' : 'xGI', dec: 2, get: p => scale(p.expected_goal_involvements, p.minutes) },
          { key: 'threat', label: p90 ? 'Threat / 90' : 'Threat (Shots)', dec: 1, get: p => scale(p.threat, p.minutes) },
          { key: 'ict', label: p90 ? 'ICT Index / 90' : 'ICT Index', dec: 1, get: p => scale(p.ict_index, p.minutes) },
        ],
      };

      const tail = [
        { key: 'bonus', label: p90 ? 'Bonus / 90' : 'Bonus', dec: p90 ? 2 : 0, get: p => scale(p.bonus, p.minutes) },
        { key: 'bps', label: p90 ? 'BPS / 90' : 'BPS', dec: p90 ? 1 : 0, get: p => scale(p.bps, p.minutes) },
      ];
      return [...shared, ...(byPos[pos] || byPos.MID), ...tail];
    }

    function loadCanvasImage(url) {
      return new Promise((resolve) => {
        if (!url) return resolve(null);
        const proxied = /^https?:\/\/resources\.premierleague\.com\//i.test(url)
          ? `/api/share-image?url=${encodeURIComponent(url)}`
          : url;
        const img = new Image();
        img.crossOrigin = 'anonymous';
        const timer = setTimeout(() => resolve(null), 4500);
        img.onload = () => { clearTimeout(timer); resolve(img); };
        img.onerror = () => { clearTimeout(timer); resolve(null); };
        img.src = proxied;
      });
    }

    async function loadFirstCanvasImage(urls) {
      for (const u of urls) {
        if (!u || u === '/silhouette.svg') continue;
        const img = await loadCanvasImage(u);
        if (img) return img;
      }
      return loadCanvasImage('/silhouette.svg');
    }

    async function renderComparePosterBlob(slotPlayers, pos, mode) {
      const W = 1080;
      const H = 1540;
      const isLight = document.documentElement.getAttribute('data-theme') === 'light';
      const canvas = document.createElement('canvas');
      canvas.width = W;
      canvas.height = H;
      const ctx = canvas.getContext('2d');

      const bgGrad = ctx.createLinearGradient(0, 0, 0, H);
      if (isLight) {
        bgGrad.addColorStop(0, '#FFFFFF');
        bgGrad.addColorStop(1, '#EFF4FA');
      } else {
        bgGrad.addColorStop(0, '#0D1829');
        bgGrad.addColorStop(1, '#070D17');
      }
      ctx.fillStyle = bgGrad;
      ctx.fillRect(0, 0, W, H);

      const fg = isLight ? '#0F172A' : '#F8FAFC';
      const muted = isLight ? '#475569' : '#94A3B8';
      const line = isLight ? 'rgba(15,23,42,0.12)' : 'rgba(148,163,184,0.22)';
      const bestBg = isLight ? '#DCFCE7' : 'rgba(16,185,129,0.22)';
      const bestFg = isLight ? '#065F46' : '#34D399';

      const [logoImg, ...assets] = await Promise.all([
        loadCanvasImage('/logo.png'),
        ...slotPlayers.map(async p => (p ? {
          pic: await loadFirstCanvasImage(getPortraitCandidates(p)),
          badge: await loadCanvasImage(getBadgeUrl(p)),
        } : null)),
      ]);

      // Top Header
      ctx.fillStyle = isLight ? '#E2E8F0' : 'rgba(16,32,54,0.9)';
      ctx.fillRect(0, 0, W, 108);
      if (logoImg) {
        const lh = 56;
        const lw = Math.round((logoImg.width / Math.max(1, logoImg.height)) * lh);
        ctx.drawImage(logoImg, 36, 26, Math.min(180, lw), lh);
      }
      ctx.fillStyle = fg;
      ctx.font = '800 32px Inter, system-ui, sans-serif';
      ctx.fillText(`PLAYER COMPARISON · ${POS_FULL[pos] || pos}`, 230, 56);
      ctx.fillStyle = muted;
      ctx.font = '700 20px Inter, system-ui, sans-serif';
      ctx.fillText(`${mode === 'per90' ? 'Per 90 Minutes' : 'Season Totals'} · FPL VORTEX`, 230, 86);

      const labelW = 240;
      const colW = Math.floor((W - 48 - labelW) / 4);
      const startX = 24;

      // Portrait Header Cards
      for (let i = 0; i < 4; i++) {
        const p = slotPlayers[i];
        const cx = startX + labelW + i * colW;
        ctx.fillStyle = isLight ? '#FFFFFF' : 'rgba(18,32,52,0.85)';
        ctx.strokeStyle = line;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.roundRect(cx + 6, 128, colW - 12, 224, 14);
        ctx.fill();
        ctx.stroke();

        if (!p) {
          ctx.fillStyle = muted;
          ctx.font = '600 18px Inter, system-ui, sans-serif';
          ctx.textAlign = 'center';
          ctx.fillText('Empty Slot', cx + colW / 2, 245);
          ctx.textAlign = 'left';
          continue;
        }
        const a = assets[i];
        if (a?.pic) {
          ctx.save();
          ctx.beginPath();
          ctx.roundRect(cx + colW / 2 - 54, 140, 108, 132, 10);
          ctx.clip();
          ctx.drawImage(a.pic, cx + colW / 2 - 54, 140, 108, 132);
          ctx.restore();
        }
        ctx.fillStyle = fg;
        ctx.font = '800 20px Inter, system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(String(p.web_name || p.name).slice(0, 14), cx + colW / 2, 298);
        ctx.fillStyle = muted;
        ctx.font = '700 17px Inter, system-ui, sans-serif';
        const sub = `${p.team_short || ''} · ${p.price_tenths != null ? '£' + (p.price_tenths / 10).toFixed(1) + 'm' : '—'}`;
        ctx.fillText(sub, cx + colW / 2, 326);
        ctx.textAlign = 'left';
      }

      // Metric Rows
      const specs = getCompareMetricSpecs(pos, mode);
      let y = 374;
      const rowH = Math.min(62, Math.floor((H - y - 90) / Math.max(1, specs.length)));
      specs.forEach((m, idx) => {
        const vals = slotPlayers.map(p => (p ? nVal(m.get(p)) : null));
        const valid = vals.filter(v => v !== null);
        const bestVal = valid.length >= 2 ? (m.lowerBest ? Math.min(...valid) : Math.max(...valid)) : null;

        if (idx % 2 === 1) {
          ctx.fillStyle = isLight ? 'rgba(15,23,42,0.03)' : 'rgba(255,255,255,0.03)';
          ctx.fillRect(startX, y, W - 48, rowH);
        }
        ctx.strokeStyle = line;
        ctx.beginPath();
        ctx.moveTo(startX, y + rowH);
        ctx.lineTo(W - 24, y + rowH);
        ctx.stroke();

        ctx.fillStyle = muted;
        ctx.font = '700 20px Inter, system-ui, sans-serif';
        ctx.fillText(m.label, startX + 12, y + rowH / 2 + 7);

        for (let i = 0; i < 4; i++) {
          const v = vals[i];
          const cx = startX + labelW + i * colW;
          const isBest = bestVal !== null && v !== null && Math.abs(v - bestVal) < 1e-6;
          if (isBest) {
            ctx.fillStyle = bestBg;
            ctx.fillRect(cx + 6, y + 3, colW - 12, rowH - 6);
          }
          ctx.fillStyle = isBest ? bestFg : fg;
          ctx.font = `${isBest ? '800' : '700'} 21px Inter, system-ui, sans-serif`;
          ctx.textAlign = 'center';
          const str = v === null ? '—' : (m.fmt ? m.fmt(v) : (m.dec > 0 ? v.toFixed(m.dec) : String(Math.round(v))));
          ctx.fillText(str, cx + colW / 2, y + rowH / 2 + 7);
          ctx.textAlign = 'left';
        }
        y += rowH;
      });

      // Footer
      ctx.fillStyle = muted;
      ctx.font = '600 18px Inter, system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('Generated by FPL VORTEX · Live Official Premier League Data', W / 2, H - 34);
      ctx.textAlign = 'left';

      return new Promise(resolve => canvas.toBlob(b => resolve(b), 'image/png'));
    }

    function openUnifiedCompareModal(id, context = 'auto', seedPlayer = null) {
      cleanupLegacyModals();
      const seed = resolveUnifiedPlayer(id, context, seedPlayer);
      if (!seed) return;
      const pos = seed.position || 'MID';
      const slots = [+seed.id, null, null, null];
      const queries = ['', '', '', ''];
      let mode = 'season';
      let openSearchSlot = -1;

      const { card } = mountOverlay('vxPlayerCompareOverlay', 'is-compare', 'vx-umodal-card--compare');

      const render = () => {
        const all = getAllKnownPlayers().filter(x => x.position === pos);
        const byId = new Map(all.map(x => [+x.id, x]));
        const slotPlayers = slots.map(sid => (sid ? (resolveUnifiedPlayer(sid, context, byId.get(sid)) || byId.get(sid)) : null));
        const specs = getCompareMetricSpecs(pos, mode);
        const chosenSet = new Set(slots.filter(Boolean));

        const colHeadersHtml = slotPlayers.map((p, idx) => {
          if (p) {
            const cands = getPortraitCandidates(p);
            const canRemove = slots.filter(Boolean).length > 1 || idx > 0;
            return `<th class="vx-cmp-slot-th">
              <div class="vx-cmp-playerhead">
                ${canRemove ? `<button type="button" class="vx-cmp-slotremove" data-vx-cmp-rem="${idx}" title="Remove player" aria-label="Remove ${vxEsc(p.name)}">×</button>` : ''}
                <img class="vx-cmp-pic" src="${vxEsc(cands[0])}" data-vx-fallbacks="${vxEsc(JSON.stringify(cands))}" alt="${vxEsc(p.name)}">
                <b>${vxEsc(p.web_name || p.name)}</b>
                <small><img src="${vxEsc(getBadgeUrl(p))}" alt=""> ${vxEsc(p.team_short)} · ${vxEsc(vxMoney(p.price_tenths))}</small>
              </div>
            </th>`;
          }
          const q = queries[idx].trim().toLowerCase();
          const matches = all
            .filter(cand => !chosenSet.has(+cand.id))
            .filter(cand => !q || (cand.name || '').toLowerCase().includes(q) || (cand.web_name || '').toLowerCase().includes(q) || (cand.team_short || '').toLowerCase().includes(q) || (cand.team || '').toLowerCase().includes(q))
            .sort((a, b) => (+b.total_points || 0) - (+a.total_points || 0) || (+b.selected_by_percent || 0) - (+a.selected_by_percent || 0))
            .slice(0, 12);

          return `<th class="vx-cmp-slot-th">
            <div class="vx-cmp-searchbox">
              <input type="text" data-vx-cmp-q="${idx}" value="${vxEsc(queries[idx])}" placeholder="+ Add ${vxEsc(pos)}..." aria-label="Search ${vxEsc(pos)} player for slot ${idx + 1}">
              <span class="vx-cmp-searchhint">${all.length ? `Search ${all.length} ${pos}s` : 'Loading players…'}</span>
              ${openSearchSlot === idx && matches.length ? `
                <div class="vx-cmp-dropdown">
                  ${matches.map(m => {
                    const mc = getPortraitCandidates(m);
                    return `<button type="button" class="vx-cmp-dropitem" data-vx-cmp-pick="${idx}:${+m.id}">
                      <img src="${vxEsc(mc[0])}" data-vx-fallbacks="${vxEsc(JSON.stringify(mc))}" alt="">
                      <span>${vxEsc(m.web_name || m.name)}</span>
                      <small>${vxEsc(m.team_short)} · ${vxEsc(vxMoney(m.price_tenths))}</small>
                    </button>`;
                  }).join('')}
                </div>
              ` : ''}
            </div>
          </th>`;
        }).join('');

        const rowsHtml = specs.map(m => {
          const vals = slotPlayers.map(p => (p ? nVal(m.get(p)) : null));
          const valid = vals.filter(v => v !== null);
          const best = valid.length >= 2 ? (m.lowerBest ? Math.min(...valid) : Math.max(...valid)) : null;
          return `<tr>
            <td class="vx-cmp-metric-lbl">${vxEsc(m.label)}</td>
            ${vals.map(v => {
              const isBest = best !== null && v !== null && Math.abs(v - best) < 1e-6;
              const txt = v === null ? '—' : (m.fmt ? m.fmt(v) : (m.dec > 0 ? v.toFixed(m.dec) : String(Math.round(v))));
              return `<td class="vx-cmp-val ${isBest ? 'is-best' : ''}">${vxEsc(txt)}</td>`;
            }).join('')}
          </tr>`;
        }).join('');

        const fdrRowHtml = `<tr>
          <td class="vx-cmp-metric-lbl">Next 4 GWs</td>
          ${slotPlayers.map(p => {
            if (!p) return `<td class="vx-cmp-val">—</td>`;
            const fxs = getUpcomingFixtures(p, context).slice(0, 4);
            return `<td class="vx-cmp-val">${fxs.map(f => `<span class="${fdrToneClass(f.fdr)}" style="display:inline-block;padding:2px 5px;border-radius:5px;font-size:10px;margin:1px">${vxEsc(f.oppShortLabel)}</span>`).join('')}</td>`;
          }).join('')}
        </tr>`;

        card.innerHTML = `
          <div class="vx-umodal-head">
            <div class="vx-umodal-brand">
              <img class="vx-umodal-logo" src="/logo.png" alt="FPL VORTEX">
              <h2 class="vx-umodal-title">Compare Players <span class="vx-price-dot">•</span> ${vxEsc(POS_FULL[pos] || pos)}</h2>
            </div>
            <div class="vx-umodal-head-right">
              <button type="button" class="vx-umodal-close" data-vx-close="compare" aria-label="Close comparison" title="Close (Esc)">×</button>
            </div>
          </div>

          <div class="vx-cmp-body">
            <div class="vx-cmp-toolbar">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <span class="vx-cmp-pospill">${vxEsc(pos)} Only · Up to 4 Players</span>
                <div class="vx-cmp-seg">
                  <button type="button" class="${mode === 'season' ? 'is-on' : ''}" data-vx-cmp-mode="season">Season</button>
                  <button type="button" class="${mode === 'per90' ? 'is-on' : ''}" data-vx-cmp-mode="per90">Per 90</button>
                </div>
              </div>
              <div class="vx-cmp-actions">
                <button type="button" class="vx-cmp-exportbtn" id="vxCmpDownloadBtn">↓ Portrait PNG</button>
                <button type="button" class="vx-cmp-exportbtn is-share" id="vxCmpShareBtn">↗ Share PNG</button>
              </div>
            </div>

            <div class="vx-cmp-scroll">
              <table class="vx-cmp-table">
                <thead>
                  <tr>
                    <th class="vx-cmp-metric-col">Metric</th>
                    ${colHeadersHtml}
                  </tr>
                </thead>
                <tbody>
                  ${rowsHtml}
                  ${fdrRowHtml}
                </tbody>
              </table>
            </div>
          </div>
        `;

        wireImageFallbacks(card);
        card.querySelector('[data-vx-close="compare"]')?.addEventListener('click', () => closeOverlayById('vxPlayerCompareOverlay'));
        card.querySelectorAll('[data-vx-cmp-mode]').forEach(btn => {
          btn.addEventListener('click', () => {
            mode = btn.dataset.vxCmpMode;
            render();
          });
        });
        card.querySelectorAll('[data-vx-cmp-rem]').forEach(btn => {
          btn.addEventListener('click', () => {
            const idx = +btn.dataset.vxCmpRem;
            slots[idx] = null;
            queries[idx] = '';
            openSearchSlot = idx;
            render();
          });
        });
        card.querySelectorAll('[data-vx-cmp-q]').forEach(inp => {
          const idx = +inp.dataset.vxCmpQ;
          inp.addEventListener('focus', () => {
            if (openSearchSlot !== idx) {
              openSearchSlot = idx;
              render();
              const refreshed = card.querySelector(`[data-vx-cmp-q="${idx}"]`);
              refreshed?.focus();
            }
          });
          inp.addEventListener('input', () => {
            const posCursor = inp.selectionStart;
            queries[idx] = inp.value;
            openSearchSlot = idx;
            render();
            const refreshed = card.querySelector(`[data-vx-cmp-q="${idx}"]`);
            if (refreshed) {
              refreshed.focus();
              try { refreshed.setSelectionRange(posCursor, posCursor); } catch (_e) {}
            }
          });
        });
        card.querySelectorAll('[data-vx-cmp-pick]').forEach(btn => {
          btn.addEventListener('click', () => {
            const [sIdx, pid] = btn.dataset.vxCmpPick.split(':').map(Number);
            slots[sIdx] = pid;
            queries[sIdx] = '';
            openSearchSlot = -1;
            render();
          });
        });

        const dlBtn = card.querySelector('#vxCmpDownloadBtn');
        const shBtn = card.querySelector('#vxCmpShareBtn');
        const exportPng = async (share) => {
          if (dlBtn) dlBtn.disabled = true;
          if (shBtn) shBtn.disabled = true;
          try {
            const blob = await renderComparePosterBlob(slotPlayers, pos, mode);
            if (!blob) throw new Error('Could not generate image');
            const fname = `FPL-VORTEX-Compare-${pos}.png`;
            if (share && navigator.canShare && typeof File !== 'undefined') {
              const file = new File([blob], fname, { type: 'image/png' });
              if (navigator.canShare({ files: [file] })) {
                await navigator.share({ title: `FPL VORTEX ${pos} Comparison`, files: [file] });
                return;
              }
            }
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = fname;
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(() => URL.revokeObjectURL(url), 4000);
            if (share && typeof window.toast === 'function') window.toast('Portrait PNG downloaded — ready to share');
          } catch (_err) {
            if (typeof window.toast === 'function') window.toast('PNG export unavailable right now');
          } finally {
            if (dlBtn) dlBtn.disabled = false;
            if (shBtn) shBtn.disabled = false;
          }
        };
        dlBtn?.addEventListener('click', () => exportPng(false));
        shBtn?.addEventListener('click', () => exportPng(true));
      };

      render();
      card.querySelector('.vx-umodal-close')?.focus({ preventScroll: true });
      ensurePlayerStatsLoaded().then(() => {
        if (document.getElementById('vxPlayerCompareOverlay')) render();
      });
    }

    /* ----------------------------------------------------------------------
       MODAL 3: PLAYER PROFILE CARD (Ref: Image 2 — Position-Specific Stats)
       ---------------------------------------------------------------------- */
    const PROF_SVG = {
      apps: `<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 2v4M16 2v4M3 10h18"/></svg>`,
      mins: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>`,
      goal: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7l3 2.5-1 3.5h-4L9 9.5z"/></svg>`,
      assist: `<svg viewBox="0 0 24 24"><path d="M5 17l4-4 4 4 6-6"/><path d="M15 11h4v4"/></svg>`,
      xg: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/></svg>`,
      shield: `<svg viewBox="0 0 24 24"><path d="M12 3l7 3v6c0 5-3 8-7 9-4-1-7-4-7-9V6l7-3z"/></svg>`,
      save: `<svg viewBox="0 0 24 24"><path d="M7 11V7a5 5 0 0 1 10 0v4"/><rect x="4" y="11" width="16" height="9" rx="2"/></svg>`,
      star: `<svg viewBox="0 0 24 24"><polygon points="12 2 15 8.5 22 9.5 17 14.5 18 21.5 12 18 6 21.5 7 14.5 2 9.5 9 8.5"/></svg>`,
      bolt: `<svg viewBox="0 0 24 24"><path d="M13 2L4 14h7l-1 8 10-12h-7z"/></svg>`,
    };

    function getProfilePositionCards(p, data, statMode) {
      const totals = data?.totals || {};
      const ranks = data?.ranks || {};
      const peerCount = nVal(data?.peer_count);
      const mins = nVal(totals.minutes ?? p.minutes) ?? 0;
      const apps = nVal(totals.appearances ?? p.appearances ?? totals.starts ?? p.starts);
      const starts = nVal(totals.starts ?? p.starts);
      const isP90 = statMode === 'per90';

      const pick = (k, fallback) => nVal(totals[k] ?? p[k] ?? fallback);
      const rankOf = (k) => (ranks[k] != null ? `#${ranks[k]}${peerCount ? `/${peerCount}` : ''}` : '');
      const valFmt = (raw, dec = 0, scale = true) => {
        const v = nVal(raw);
        if (v === null) return '—';
        if (isP90 && scale) {
          if (mins <= 0) return '—';
          const per = (v * 90) / mins;
          return per.toFixed(dec > 0 ? dec : 2);
        }
        return dec > 0 ? v.toFixed(dec) : Math.round(v).toLocaleString();
      };

      const saves = pick('saves', 0) || 0;
      const gc = pick('goals_conceded', 0) || 0;
      const savePct = (saves + gc) > 0 ? `${((saves / (saves + gc)) * 100).toFixed(1)}%` : '—';
      const goals = pick('goals_scored', 0) || 0;
      const assists = pick('assists', 0) || 0;
      const xgc = pick('expected_goals_conceded');
      const xg = pick('expected_goals');
      const xa = pick('expected_assists');
      const xgi = pick('expected_goal_involvements');
      const cs = pick('clean_sheets', 0) || 0;
      const bonus = pick('bonus', 0) || 0;
      const bps = pick('bps', 0) || 0;
      const penSaves = pick('penalties_saved', 0) || 0;
      const dc = pick('dc_actions', pick('defensive_contribution'));
      const creativity = pick('creativity');
      const threat = pick('threat');
      const ict = pick('ict_index');

      const commonHead = [
        { icon: PROF_SVG.apps, val: apps !== null ? String(Math.round(apps)) : '—', sub: starts !== null ? `(${Math.round(starts)} Starts)` : '', lbl: 'Appearances', rank: '' },
        { icon: PROF_SVG.mins, val: mins ? Math.round(mins).toLocaleString() : '—', sub: 'MINS', lbl: 'Minutes', rank: rankOf('minutes') },
      ];

      if (p.position === 'GK') {
        return [
          ...commonHead,
          { icon: PROF_SVG.save, val: valFmt(saves, 0), sub: `Save % ${savePct}`, lbl: isP90 ? 'Saves / 90' : 'Saves', rank: rankOf('saves') },
          { icon: PROF_SVG.shield, val: valFmt(cs, 0), sub: '', lbl: isP90 ? 'Clean Sheets / 90' : 'Clean Sheets', rank: rankOf('clean_sheets') },
          { icon: PROF_SVG.goal, val: valFmt(gc, 0), sub: xgc != null ? `xGC ${valFmt(xgc, 2)}` : '', lbl: isP90 ? 'Goals Conc / 90' : 'Goals Conceded', rank: rankOf('goals_conceded') },
          { icon: PROF_SVG.save, val: valFmt(penSaves, 0, false), sub: '', lbl: 'Penalty Saves', rank: rankOf('penalties_saved') },
          { icon: PROF_SVG.star, val: valFmt(bonus, 0), sub: `BPS ${valFmt(bps, 0)}`, lbl: isP90 ? 'Bonus / 90' : 'Bonus / BPS', rank: rankOf('bonus') },
          { icon: PROF_SVG.bolt, val: fmtNum(p.points_per_game ?? totals.points_per_game, 1), sub: `Form ${fmtNum(p.form, 1)}`, lbl: 'Points Per Match', rank: '' },
        ];
      }
      if (p.position === 'DEF') {
        const tacklesCbi = (nVal(p.tackles) != null || nVal(p.clearances_blocks_interceptions) != null)
          ? `${Math.round(nVal(p.tackles) || 0)}T/${Math.round(nVal(p.clearances_blocks_interceptions) || 0)}C`
          : (p.dc_hits != null ? `${Math.round(p.dc_hits)} hits` : '');
        return [
          ...commonHead,
          { icon: PROF_SVG.shield, val: valFmt(cs, 0), sub: '', lbl: isP90 ? 'Clean Sheets / 90' : 'Clean Sheets', rank: rankOf('clean_sheets') },
          { icon: PROF_SVG.goal, val: valFmt(gc, 0), sub: xgc != null ? `xGC ${valFmt(xgc, 2)}` : '', lbl: isP90 ? 'Goals Conc / 90' : 'Goals Conceded', rank: rankOf('goals_conceded') },
          { icon: PROF_SVG.assist, val: isP90 ? `${valFmt(goals, 2)} / ${valFmt(assists, 2)}` : `${Math.round(goals)}G / ${Math.round(assists)}A`, sub: '', lbl: isP90 ? 'G / A per 90' : 'Goals / Assists', rank: rankOf('goals_scored') },
          { icon: PROF_SVG.xg, val: valFmt(xgi, 2), sub: xg != null ? `xG ${valFmt(xg, 2)}` : '', lbl: isP90 ? 'xGI / 90' : 'xGI', rank: rankOf('expected_goal_involvements') },
          { icon: PROF_SVG.shield, val: valFmt(dc, 0), sub: tacklesCbi, lbl: isP90 ? 'DefCon / 90' : 'DefCon Actions', rank: rankOf('dc_actions') },
          { icon: PROF_SVG.star, val: valFmt(bonus, 0), sub: `BPS ${valFmt(bps, 0)}`, lbl: isP90 ? 'Bonus / 90' : 'Bonus / BPS', rank: rankOf('bonus') },
        ];
      }
      if (p.position === 'MID') {
        return [
          ...commonHead,
          { icon: PROF_SVG.goal, val: valFmt(goals, 0), sub: `xG ${valFmt(xg, 2)}`, lbl: isP90 ? 'Goals / 90' : 'Goals', rank: rankOf('goals_scored') },
          { icon: PROF_SVG.assist, val: valFmt(assists, 0), sub: `xA ${valFmt(xa, 2)}`, lbl: isP90 ? 'Assists / 90' : 'Assists', rank: rankOf('assists') },
          { icon: PROF_SVG.xg, val: valFmt(xgi, 2), sub: ict != null ? `ICT ${valFmt(ict, 1)}` : '', lbl: isP90 ? 'xGI / 90' : 'Expected GI (xGI)', rank: rankOf('expected_goal_involvements') },
          { icon: PROF_SVG.bolt, val: valFmt(creativity, 1), sub: 'Chances / KP', lbl: isP90 ? 'Creativity / 90' : 'Creativity', rank: rankOf('creativity') },
          { icon: PROF_SVG.xg, val: valFmt(threat, 1), sub: 'Shots / Threat', lbl: isP90 ? 'Threat / 90' : 'Threat', rank: rankOf('threat') },
          { icon: PROF_SVG.star, val: valFmt(bonus, 0), sub: `BPS ${valFmt(bps, 0)}`, lbl: isP90 ? 'Bonus / 90' : 'Bonus / BPS', rank: rankOf('bonus') },
        ];
      }
      // FWD
      return [
        ...commonHead,
        { icon: PROF_SVG.goal, val: valFmt(goals, 0), sub: `xG ${valFmt(xg, 2)}`, lbl: isP90 ? 'Goals / 90' : 'Goals', rank: rankOf('goals_scored') },
        { icon: PROF_SVG.assist, val: valFmt(assists, 0), sub: `xA ${valFmt(xa, 2)}`, lbl: isP90 ? 'Assists / 90' : 'Assists', rank: rankOf('assists') },
        { icon: PROF_SVG.xg, val: valFmt(xgi, 2), sub: '', lbl: isP90 ? 'xGI / 90' : 'Expected GI (xGI)', rank: rankOf('expected_goal_involvements') },
        { icon: PROF_SVG.bolt, val: valFmt(threat, 1), sub: 'Shots / Threat', lbl: isP90 ? 'Threat / 90' : 'Threat', rank: rankOf('threat') },
        { icon: PROF_SVG.xg, val: valFmt(ict, 1), sub: creativity != null ? `Cr ${valFmt(creativity, 0)}` : '', lbl: isP90 ? 'ICT Index / 90' : 'ICT Index', rank: rankOf('ict_index') },
        { icon: PROF_SVG.star, val: valFmt(bonus, 0), sub: `BPS ${valFmt(bps, 0)}`, lbl: isP90 ? 'Bonus / 90' : 'Bonus / BPS', rank: rankOf('bonus') },
      ];
    }

    function openUnifiedProfileModal(id, context = 'auto', extra = null) {
      cleanupLegacyModals();
      const extraPlayer = extra?.player || (extra && extra.id ? extra : null);
      const ctx = resolveContext(context);
      let p = resolveUnifiedPlayer(id, ctx, extraPlayer);
      if (!p) {
        if (typeof window.toast === 'function') window.toast('Player data is not loaded yet');
        return;
      }

      const { card } = mountOverlay('vxPlayerProfileOverlay', 'is-top', 'vx-umodal-card--profile');
      let statMode = 'season';
      let subTab = 'overview';
      let profileData = localProfileCache.get(+id)?.data || _getMP()?.profileCache?.[+id]?.data || null;
      let loading = !profileData;

      const render = () => {
        p = resolveUnifiedPlayer(id, ctx, extraPlayer) || p;
        const totals = profileData?.totals || {};
        const ranks = profileData?.ranks || {};
        const history = Array.isArray(profileData?.history) ? profileData.history : [];
        const latestGwRow = history.length ? history[history.length - 1] : null;
        const currentGw = latestGwRow?.round ?? _getHOME()?.gwLive ?? _vxState()?.gw ?? p.weeks?.[0]?.gw ?? '';
        const statusTag = getStatusTag(p);
        const totalPts = nVal(totals.total_points ?? p.total_points) ?? 0;
        const mins = nVal(totals.minutes ?? p.minutes) ?? 0;
        const displayTotal = statMode === 'per90'
          ? (mins > 0 ? ((totalPts * 90) / mins).toFixed(2) : '—')
          : Math.round(totalPts).toLocaleString();
        const posRank = ranks.total_points != null ? `#${ranks.total_points} ${p.position} RANK` : `${POS_FULL[p.position] || p.position}`;

        const statCards = getProfilePositionCards(p, profileData, statMode);

        // Last 6 GW points chart
        const last6 = history.slice(-6);
        const maxBar = Math.max(1, ...last6.map(r => Math.abs(nVal(r.total_points) ?? 0)));
        const chartHtml = last6.length
          ? `<div class="vx-prof-chart">
              ${last6.map(r => {
                const pts = nVal(r.total_points) ?? 0;
                const h = Math.max(8, Math.round((Math.abs(pts) / maxBar) * 86));
                return `<div class="vx-prof-barcol">
                  <span class="vx-prof-barval">${pts} pts</span>
                  <div class="vx-prof-barfill ${pts < 0 ? 'is-neg' : ''}" style="height:${h}px"></div>
                  <span class="vx-prof-barlbl">${vxEsc(r.round)}</span>
                </div>`;
              }).join('')}
            </div>`
          : `<p class="tiny" style="text-align:center;margin:28px 0">${loading ? 'Loading gameweek history…' : 'No recent gameweek match history returned'}</p>`;

        // GW Transfers card
        const trIn = nVal(profileData?.transfers_in ?? p.transfers_in_event) ?? 0;
        const trOut = nVal(profileData?.transfers_out ?? p.transfers_out_event) ?? 0;
        const trNet = trIn - trOut;
        const trSum = Math.max(1, trIn + trOut);
        const inPct = Math.round((trIn / trSum) * 100);
        const outPct = 100 - inPct;

        // Latest GW Strip (Hero footer)
        const gwPts = nVal(latestGwRow?.total_points);
        const gwItems = p.position === 'GK'
          ? [
              [latestGwRow?.minutes ?? '—', 'MINS'],
              [latestGwRow?.saves ?? '—', 'SAVES'],
              [latestGwRow?.clean_sheets ?? '—', 'CS'],
              [latestGwRow?.goals_conceded ?? '—', 'GC'],
              [latestGwRow?.bonus ?? '—', 'BONUS'],
              [latestGwRow?.expected_goals_conceded != null ? Number(latestGwRow.expected_goals_conceded).toFixed(2) : '—', 'XGC'],
            ]
          : p.position === 'DEF'
            ? [
                [latestGwRow?.minutes ?? '—', 'MINS'],
                [latestGwRow?.clean_sheets ?? '—', 'CS'],
                [latestGwRow?.goals_scored ?? '—', 'GOALS'],
                [latestGwRow?.assists ?? '—', 'ASSISTS'],
                [latestGwRow?.bonus ?? '—', 'BONUS'],
                [latestGwRow?.expected_goal_involvements != null ? Number(latestGwRow.expected_goal_involvements).toFixed(2) : '—', 'XGI'],
              ]
            : [
                [latestGwRow?.minutes ?? '—', 'MINS'],
                [latestGwRow?.goals_scored ?? '—', 'GOALS'],
                [latestGwRow?.assists ?? '—', 'ASSIST'],
                [latestGwRow?.bonus ?? '—', 'BONUS'],
                [latestGwRow?.expected_goals != null ? Number(latestGwRow.expected_goals).toFixed(2) : '—', 'XG'],
                [latestGwRow?.expected_assists != null ? Number(latestGwRow.expected_assists).toFixed(2) : '—', 'XA'],
              ];

        const upcoming = getUpcomingFixtures(p, ctx, extra?.gw).slice(0, 5);

        const overviewHtml = `
          <div class="vx-prof-grid">
            <div style="display:flex;flex-direction:column;gap:12px;min-width:0">
              <div class="vx-prof-hero">
                <img class="vx-prof-hero-crest" src="${vxEsc(getBadgeUrl(p))}" alt="${vxEsc(p.team_short || '')}">
                ${statusTag ? `<div class="vx-prof-hero-quick"><span class="vx-act-status-dot ${statusTag.out ? 'is-out' : ''}">${vxEsc(statusTag.text)}</span></div>` : ''}
                ${portraitHtml(p, 'vx-prof-hero-img')}
                <h3 class="vx-prof-hero-name">${vxEsc(p.web_name || p.name)}</h3>
                <div class="vx-prof-hero-sub">${vxEsc(p.team || p.team_short)} · ${vxEsc(POS_FULL[p.position] || p.position)}</div>
                <div class="vx-prof-hero-pills">
                  <span class="vx-prof-hero-pill">PRICE: ${vxEsc(vxMoney(p.price_tenths))}</span>
                  <span class="vx-prof-hero-pill">OWNERSHIP: ${p.selected_by_percent != null ? p.selected_by_percent.toFixed(1) + '%' : '—'}</span>
                </div>
              </div>

              <div class="vx-prof-gwcard">
                <div class="vx-prof-gwhead">${currentGw ? `GW${vxEsc(currentGw)} ` : ''}POINTS: <span>${gwPts !== null ? gwPts : '—'}</span></div>
                <div class="vx-prof-gwcap">${gwPts !== null ? `${gwPts * 2} WITH CAPTAINCY` : 'LATEST GAMEWEEK'}</div>
                <div class="vx-prof-gwstrip">
                  ${gwItems.map(([val, lbl]) => `<div><b>${vxEsc(val)}</b><small>${vxEsc(lbl)}</small></div>`).join('')}
                </div>
              </div>
            </div>

            <div class="vx-prof-panel">
              <div class="vx-prof-panelhead">
                <h3>SEASON STATS (FPL)</h3>
                <div class="vx-cmp-seg">
                  <button type="button" class="${statMode === 'season' ? 'is-on' : ''}" data-vx-prof-mode="season">Season</button>
                  <button type="button" class="${statMode === 'per90' ? 'is-on' : ''}" data-vx-prof-mode="per90">Per 90</button>
                </div>
              </div>

              <div class="vx-prof-totalbox">
                <div class="vx-prof-totalleft">
                  <div class="vx-prof-trophy" aria-hidden="true">🏆</div>
                  <div>
                    <div class="vx-prof-totalval">${vxEsc(displayTotal)}</div>
                    <div class="vx-prof-totallbl">${statMode === 'per90' ? 'POINTS PER 90' : 'TOTAL POINTS'}</div>
                  </div>
                </div>
                <div class="vx-prof-posrank">
                  <b>${vxEsc(posRank)}</b>
                  <small>${vxEsc(POS_FULL[p.position] || p.position)}</small>
                </div>
              </div>

              <div class="vx-prof-statgrid">
                ${statCards.map(sc => `
                  <div class="vx-prof-statcard">
                    <span class="vx-prof-staticon" aria-hidden="true">${sc.icon}</span>
                    <div class="vx-prof-stattext">
                      <div class="vx-prof-statval"><span>${vxEsc(sc.val)}</span>${sc.sub ? `<small>${vxEsc(sc.sub)}</small>` : ''}</div>
                      <div class="vx-prof-statlbl"><span>${vxEsc(sc.lbl)}</span>${sc.rank ? `<span class="vx-prof-statrank">${vxEsc(sc.rank)}</span>` : ''}</div>
                    </div>
                  </div>
                `).join('')}
              </div>
            </div>

            <div class="vx-prof-rightcol">
              <div class="vx-prof-panel">
                <div class="vx-prof-panelhead">
                  <h3>LAST 6 GAMEWEEKS POINTS</h3>
                </div>
                ${chartHtml}
              </div>

              <div class="vx-prof-panel">
                <div class="vx-prof-panelhead">
                  <h3>${currentGw ? `GW${vxEsc(currentGw)} ` : ''}TRANSFERS</h3>
                </div>
                <div class="vx-prof-trnet ${trNet >= 0 ? 'is-pos' : 'is-neg'}">
                  NET ${trNet >= 0 ? '+' : ''}${vxEsc(fmtCompact(trNet))}
                </div>
                <div class="vx-prof-trsplit">
                  <span class="is-in">▲ ${vxEsc(fmtCompact(trIn))} IN</span>
                  <span class="is-out">▼ ${vxEsc(fmtCompact(trOut))} OUT</span>
                </div>
                <div class="vx-prof-trbar" aria-hidden="true">
                  <i style="width:${inPct}%"></i>
                  <i style="width:${outPct}%"></i>
                </div>
              </div>
            </div>
          </div>

          <div class="vx-prof-panel">
            <div class="vx-prof-panelhead">
              <h3>UPCOMING FIXTURES (FDR)</h3>
              <span class="tiny">${vxEsc(p.forecast_source || 'VORTEX Official Forecast')}</span>
            </div>
            <div class="vx-prof-fdrstrip">
              ${upcoming.map(fx => `
                <div class="vx-prof-fdrcard ${fdrToneClass(fx.fdr)}">
                  <div class="vx-prof-fdrcard-top">
                    <span>GW${vxEsc(fx.gw)}</span>
                    <span>${fx.fdr != null ? Number(fx.fdr).toFixed(1) : '—'}</span>
                  </div>
                  <div class="vx-prof-fdrcard-opp">
                    ${fx.oppShort ? `<img src="${vxEsc(getBadgeUrl(fx.oppShort))}" alt="">` : ''}
                    <span>${vxEsc(fx.oppShortLabel)}</span>
                  </div>
                  <div class="vx-prof-fdrcard-xp">xPts ${fx.xpts !== null ? fx.xpts.toFixed(1) : '—'}</div>
                </div>
              `).join('') || '<p class="tiny" style="margin:6px 0">No upcoming fixtures loaded</p>'}
            </div>
          </div>
        `;

        const resultsHtml = `
          <div class="vx-prof-panel">
            <div class="vx-prof-panelhead">
              <h3>GAMEWEEK MATCH LOG</h3>
              <span class="tiny">${history.length} matches</span>
            </div>
            <div class="vx-prof-tblwrap">
              <table class="vx-prof-tbl">
                <thead><tr>
                  <th>GW</th><th>Opp</th><th>Score</th><th>Pts</th><th>Mins</th><th>G</th><th>A</th><th>CS</th><th>xG</th><th>xA</th><th>xGI</th><th>Bonus</th>
                </tr></thead>
                <tbody>
                  ${[...history].reverse().map(r => `
                    <tr>
                      <td>GW${vxEsc(r.round)}</td>
                      <td>${vxEsc(r.opponent || '—')} ${r.was_home ? '(H)' : '(A)'}</td>
                      <td>${r.team_h_score != null ? `${r.team_h_score}-${r.team_a_score}` : '—'}</td>
                      <td><b>${vxEsc(r.total_points)}</b></td>
                      <td>${vxEsc(r.minutes)}</td>
                      <td>${vxEsc(r.goals_scored)}</td>
                      <td>${vxEsc(r.assists)}</td>
                      <td>${vxEsc(r.clean_sheets)}</td>
                      <td>${r.expected_goals != null ? Number(r.expected_goals).toFixed(2) : '—'}</td>
                      <td>${r.expected_assists != null ? Number(r.expected_assists).toFixed(2) : '—'}</td>
                      <td>${r.expected_goal_involvements != null ? Number(r.expected_goal_involvements).toFixed(2) : '—'}</td>
                      <td>${vxEsc(r.bonus)}</td>
                    </tr>
                  `).join('') || `<tr><td colspan="12" class="tiny">${loading ? 'Loading match results…' : 'No match history available'}</td></tr>`}
                </tbody>
              </table>
            </div>
          </div>
        `;

        const trendsHtml = `
          <div class="vx-prof-panel">
            <div class="vx-prof-panelhead">
              <h3>MARKET &amp; PRICE TRENDS</h3>
              <span class="tiny">Price ${vxEsc(vxMoney(p.price_tenths))} · Owned ${p.selected_by_percent != null ? p.selected_by_percent.toFixed(1) + '%' : '—'}</span>
            </div>
            <div class="vx-prof-tblwrap">
              <table class="vx-prof-tbl">
                <thead><tr>
                  <th>GW</th><th>Price</th><th>Net Transfers</th><th>In</th><th>Out</th><th>Selected By</th>
                </tr></thead>
                <tbody>
                  ${[...history].slice(-12).reverse().map(r => {
                    const net = nVal(r.transfers_balance);
                    const val = nVal(r.value);
                    return `<tr>
                      <td>GW${vxEsc(r.round)}</td>
                      <td>${val != null ? `£${(val / 10).toFixed(1)}m` : '—'}</td>
                      <td style="color:${net >= 0 ? '#34D399' : '#FB7185'};font-weight:800">${net != null ? `${net >= 0 ? '+' : ''}${fmtCompact(net)}` : '—'}</td>
                      <td>${fmtCompact(r.transfers_in)}</td>
                      <td>${fmtCompact(r.transfers_out)}</td>
                      <td>${r.selected != null ? fmtCompact(r.selected) : '—'}</td>
                    </tr>`;
                  }).join('') || `<tr><td colspan="6" class="tiny">${loading ? 'Loading market trend history…' : 'No trend history available'}</td></tr>`}
                </tbody>
              </table>
            </div>
          </div>
        `;

        card.innerHTML = `
          <div class="vx-prof-topbanner">
            <div class="vx-umodal-brand">
              <img class="vx-umodal-logo" src="/logo.png" alt="FPL VORTEX">
              ${currentGw ? `<span class="vx-prof-gwbadge">GW${vxEsc(currentGw)}</span>` : ''}
            </div>
            <div class="vx-prof-tagline">THE NUMBERS BEHIND THE POINTS</div>
            <div class="vx-umodal-head-right">
              <button type="button" class="vx-umodal-backbtn" id="vxProfToActions">← Actions</button>
              <button type="button" class="vx-umodal-backbtn" id="vxProfToCompare">⇄ Compare</button>
              <button type="button" class="vx-umodal-close" data-vx-close="profile" aria-label="Close player profile" title="Close (Esc)">×</button>
            </div>
          </div>

          <div class="vx-prof-body">
            <div class="vx-prof-tabs" role="tablist">
              <button type="button" class="vx-prof-tab ${subTab === 'overview' ? 'is-on' : ''}" data-vx-prof-tab="overview">Overview</button>
              <button type="button" class="vx-prof-tab ${subTab === 'results' ? 'is-on' : ''}" data-vx-prof-tab="results">Match Results</button>
              <button type="button" class="vx-prof-tab ${subTab === 'trends' ? 'is-on' : ''}" data-vx-prof-tab="trends">Market Trends</button>
            </div>

            ${subTab === 'overview' ? overviewHtml : subTab === 'results' ? resultsHtml : trendsHtml}

            <div class="vx-prof-footer">
              <span>FPL VORTEX Live Intelligence</span>
              <a href="https://www.youtube.com/@fplvortex" target="_blank" rel="noopener noreferrer">@FPLVORTEX</a>
              <a href="https://t.me/FPLVortexDailyBot" target="_blank" rel="noopener noreferrer">Telegram Bot</a>
            </div>
          </div>
        `;

        wireImageFallbacks(card);
        card.querySelector('[data-vx-close="profile"]')?.addEventListener('click', () => closeOverlayById('vxPlayerProfileOverlay'));
        card.querySelector('#vxProfToActions')?.addEventListener('click', () => {
          closeOverlayById('vxPlayerProfileOverlay');
          if (!document.getElementById('vxPlayerActionOverlay')) openUnifiedActionModal(id, ctx, extraPlayer);
        });
        card.querySelector('#vxProfToCompare')?.addEventListener('click', () => openUnifiedCompareModal(id, ctx, p));
        card.querySelectorAll('[data-vx-prof-tab]').forEach(btn => {
          btn.addEventListener('click', () => {
            subTab = btn.dataset.vxProfTab;
            render();
          });
        });
        card.querySelectorAll('[data-vx-prof-mode]').forEach(btn => {
          btn.addEventListener('click', () => {
            statMode = btn.dataset.vxProfMode;
            render();
          });
        });
      };

      render();
      card.querySelector('.vx-umodal-close')?.focus({ preventScroll: true });

      Promise.all([fetchProfileData(id), ensurePlayerStatsLoaded()]).then(([data]) => {
        if (data) profileData = data;
        loading = false;
        if (document.getElementById('vxPlayerProfileOverlay')) render();
      });
    }

    /* ----------------------------------------------------------------------
       GLOBAL HOOKS & UNIFIED PLAYER CLICK / KEYBOARD INTERCEPTION
       ---------------------------------------------------------------------- */
    window.mpPlayer = function (id, _pitch) {
      openUnifiedActionModal(id, 'plan');
    };
    window.mpProfile = function (id, context, extra) {
      openUnifiedActionModal(id, context || 'auto', extra);
    };
    window.openPlayer = function (id) {
      openUnifiedActionModal(id, 'home');
    };
    window.openLocalDetail = function (id) {
      openUnifiedActionModal(id, 'home');
    };
    window.tpOpenPlayer = function (id) {
      openUnifiedActionModal(id, 'optimization');
    };
    window.openStrategyPlayer = function (id) {
      openUnifiedActionModal(id, 'chip');
    };
    window.openPlannerPlayer = function (id) {
      openUnifiedActionModal(id, 'planner');
    };
    window.vxHomeOpenProfile = function (id, trigger) {
      let extra = null;
      try {
        if (typeof window.vxDashSelected === 'function') {
          const g = window.vxDashSelected();
          const cur = Number(_vxState()?.gw);
          let pl = null;
          if (g > cur && typeof window.vxDashFuture === 'function') pl = window.vxDashFuture(g)?.ps?.find(x => +x.id === +id);
          else if (g === cur) pl = (_vxState()?.squad || []).find(x => +x.id === +id);
          extra = { gw: g, player: pl, trigger };
        }
      } catch (_e) {}
      openUnifiedActionModal(id, 'home', extra);
    };
    window.rvProfile = function (id) {
      cleanupLegacyModals();
      openUnifiedActionModal(id, 'rival');
    };
    const origMpCloseProfile = window.mpCloseProfile;
    window.mpCloseProfile = function () {
      closeOverlayById('vxPlayerProfileOverlay');
      if (typeof origMpCloseProfile === 'function') try { origMpCloseProfile(); } catch (_e) {}
    };
    window.vxOpenPlayerAction = openUnifiedActionModal;
    window.vxOpenPlayerProfile = openUnifiedProfileModal;
    window.vxOpenPlayerCompare = openUnifiedCompareModal;

    function resolveRowTextPlayer(el) {
      const container = el.closest('#insights .lvRow, #live .lvRow, #insights .insTbl tbody tr');
      if (!container) return 0;
      const nameNode = container.querySelector('b, strong');
      const rawName = (nameNode?.textContent || '').trim().toLowerCase();
      if (!rawName) return 0;
      const all = getAllKnownPlayers();
      if (!all.length) return 0;
      const rowText = (container.textContent || '').toUpperCase();
      const exact = all.filter(p => (p.web_name || '').toLowerCase() === rawName || (p.name || '').toLowerCase() === rawName);
      if (exact.length === 1) return +exact[0].id;
      if (exact.length > 1) {
        const clubMatch = exact.find(p => p.team_short && rowText.includes(String(p.team_short).toUpperCase()));
        return +(clubMatch || exact[0]).id;
      }
      const partial = all.find(p => (p.name || '').toLowerCase().includes(rawName));
      return partial ? +partial.id : 0;
    }

    function handleGlobalPlayerTrigger(target, event) {
      if (!(target instanceof Element)) return;
      if (target.closest('#vxPlayerActionOverlay, #vxPlayerProfileOverlay, #vxPlayerCompareOverlay')) return;
      if (_getMP()?.subId && target.closest('#manualplan')) return;
      if (target.closest('button[onclick*="mpBuy"], tr[onclick*="mpBuy"], .mp-quick, .mp-add, button[onclick*="confirmReplacement"], button[onclick*="commitReplacement"], button[onclick*="tpTransferIn"], button[onclick*="applyStrategy"], a, input, select, textarea, summary, label')) return;

      // Skip elements whose own onclick already routes into our overridden global modal handlers
      const ocEl = target.closest('[onclick]');
      if (ocEl) {
        const oc = ocEl.getAttribute('onclick') || '';
        if (/mpPitchTap|mpPlayer|mpProfile|openPlayer|tpOpenPlayer|openStrategyPlayer|openPlannerPlayer|rvProfile|vxHomeOpenProfile|openLocalDetail/.test(oc)) {
          return;
        }
        return;
      }

      const btn = target.closest('button');
      if (btn && !btn.classList.contains('pCard') && !btn.classList.contains('vx-cell-player') && !btn.hasAttribute('data-mpid') && !btn.querySelector('img[data-vortex-player]')) {
        return;
      }

      const img = target.closest('img[data-vortex-player]')
        || target.closest('.tpRow, .trRow, .dbRow, .candRow, .subRow, .vxInsightIdentity, .vxTransferPlayer, .vx-cell-player, .tpCand, .strategyCandidate, .rvPlayerRow, .mlPlayerRow')?.querySelector('img[data-vortex-player]');
      let id = Number(img?.dataset?.vortexPlayer || 0);
      if (!id) {
        const mpNode = target.closest('[data-mpid]');
        if (mpNode) id = Number(mpNode.dataset.mpid || 0);
      }
      if (!id) id = resolveRowTextPlayer(target);
      if (id > 0) {
        event.preventDefault();
        event.stopPropagation();
        openUnifiedActionModal(id, 'auto');
      }
    }

    // Intercept Escape cleanly in capture phase so topmost unified modal closes first
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        if (closeOverlayById('vxPlayerCompareOverlay') || closeOverlayById('vxPlayerProfileOverlay') || closeOverlayById('vxPlayerActionOverlay')) {
          e.preventDefault();
          e.stopImmediatePropagation();
          return;
        }
      }
      if ((e.key === 'Enter' || e.key === ' ') && e.target instanceof Element) {
        const focusRow = e.target.closest('.tpRow, .trRow, .vxInsightIdentity, .vxTransferPlayer, .vx-cell-player, #insights .lvRow, #live .lvRow');
        if (focusRow && !e.target.closest('button, input, select, textarea, a')) {
          handleGlobalPlayerTrigger(focusRow, e);
        }
      }
    }, true);

    document.addEventListener('click', (e) => {
      if (e.target instanceof Element) handleGlobalPlayerTrigger(e.target, e);
    });
  }

  /* 13. Live Data Bootstrap */
  function init() {
    document.getElementById('ds-pulse-panel')?.remove();
    installCompactRenderers();
    installUnifiedPlayerModals();
    buildDesktopSidebar();
    upgradeBottomDock();
    injectNavSymbols();
    ensureHomeSharePlacement();
    syncWorkspaceState();
    syncLiveNetRankTone();
    syncPitchScheduleHeight();
    attachKeyboardShortcuts();
    attachRipple();
    attachMetricMotion();
    optimizeImages();
    observeUI();
    scheduleBackgroundPrefetch();
    registerServiceWorker();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();

