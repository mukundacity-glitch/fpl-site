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
    foot.innerHTML = `<span class="vx-sb-hint">Press 1–6 to switch views</span><p class="vx-sb-disclaimer">Unofficial fan project. Not affiliated with, endorsed or sponsored by the Premier League or any club. All names and marks belong to their respective owners.</p>`;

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

  function injectSiteFooter() {
    const main = document.querySelector('main.shell');
    if (!main || document.getElementById('vxSiteFooter')) return;
    const foot = document.createElement('footer');
    foot.id = 'vxSiteFooter';
    foot.className = 'vx-site-footer';
    foot.setAttribute('aria-label', 'Unofficial fan project disclaimer');
    foot.textContent = 'Unofficial fan project. Not affiliated with, endorsed or sponsored by the Premier League or any club. All names and marks belong to their respective owners.';
    main.appendChild(foot);
  }

  /* 13. Live Data Bootstrap */
  function init() {
    document.getElementById('ds-pulse-panel')?.remove();
    installCompactRenderers();
    buildDesktopSidebar();
    upgradeBottomDock();
    injectNavSymbols();
    ensureHomeSharePlacement();
    syncWorkspaceState();
    syncLiveNetRankTone();
    syncPitchScheduleHeight();
    injectSiteFooter();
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

