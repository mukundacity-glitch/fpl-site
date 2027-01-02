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
  const UI_ZZ = !!window.VX_UI_ZZ;
  const ZZ_REMOVED_TABS = new Set(['videos', 'solver', 'chips', 'insights', 'settings']);
  const PRIMARY_ORDER = ['pitch', 'fixtureinsights', 'manualplan', 'rivals', 'players', 'planner'];
  const DOCK_ORDER = [...PRIMARY_ORDER, '__more__'];

  const NAV_LABELS = {
    pitch: 'Home',
    fixtureinsights: 'Fixtures',
    manualplan: 'Plan',
    rivals: 'Rival Tracker',
    minileague: 'Mini-Leagues',
    players: 'Insights',
    planner: 'Optimize',
    ownership: 'Ownership',
    press: 'Press',
    prices: 'Prices',
    injuries: 'Injuries',
    solver: 'Solver',
    chips: 'Chips',
    insights: 'Live Insights',
    videos: 'Videos',
    settings: 'Settings',
    __more__: 'More',
  };

  const PAGE_TITLES = {
    pitch: 'SQUAD & MATCHDAY',
    fixtureinsights: 'FIXTURES & INSIGHTS',
    manualplan: 'GAMEWEEK PLANNER',
    rivals: 'RIVAL TRACKER',
    minileague: 'MINI-LEAGUE INTELLIGENCE',
    players: 'INSIGHTS',
    planner: 'SQUAD OPTIMIZER',
    ownership: 'OWNERSHIP & EO',
    press: 'PRESS & TEAM NEWS',
    prices: 'PRICE CHANGES',
    injuries: 'INJURY MONITOR',
    solver: 'TRANSFER SOLVER',
    chips: 'CHIP STRATEGY LAB',
    insights: 'LIVE INSIGHTS',
    videos: 'VORTEX VIDEOS',
    settings: 'WORKSPACE SETTINGS',
  };

  /* Crisp geometric icons (stroke-based for sidebar & mobile dock) */
  const ICONS = {
    pitch: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M12 4v16"/><circle cx="12" cy="12" r="2.75"/><path d="M3 9h2.5v6H3M21 9h-2.5v6H21"/></svg>`,
    fixtureinsights: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="16" rx="2.5"/><path d="M3.5 9.5h17M8 3v3M16 3v3M8 14h3M13 14h3M8 17.5h2.5M13 17.5h3"/></svg>`,
    manualplan: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><rect x="9" y="3" width="6" height="4" rx="1.2"/><path d="M8.5 13h7M8.5 17h4.5"/></svg>`,
    rivals: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3"/></svg>`,
    minileague: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/></svg>`,
    players: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 21v-2a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 2 19v2"/><circle cx="8" cy="8" r="3.5"/><path d="M14.5 11.5l2.8-2.8 2 2 3.2-3.7"/><path d="M19.8 7h2.7v2.7"/></svg>`,
    planner: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 2 4 14h7l-1 8 10-12h-7l0-8Z"/></svg>`,
    ownership: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21.21 15.89A10 10 0 1 1 8 2.83"/><path d="M22 12A10 10 0 0 0 12 2v10z"/></svg>`,
    press: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/><path d="M10 6h8M10 10h8M10 14h5"/></svg>`,
    prices: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 17l6-6 4 4 8-8"/><path d="M17 7h4v4"/></svg>`,
    injuries: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M12 9v6M9 12h6"/></svg>`,
    solver: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v3M12 18v3M4.2 6.2l2.1 2.1M17.7 15.7l2.1 2.1M3 12h3M18 12h3M4.2 17.8l2.1-2.1M17.7 8.3l2.1-2.1"/><circle cx="12" cy="12" r="3.5"/></svg>`,
    chips: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="5" width="14" height="14" rx="3"/><path d="M9 9h6v6H9zM9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/></svg>`,
    insights: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3v18h18"/><rect x="7" y="12" width="3" height="6" rx="0.8"/><rect x="12" y="8" width="3" height="10" rx="0.8"/><rect x="17" y="5" width="3" height="13" rx="0.8"/></svg>`,
    videos: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2.5" y="4.5" width="19" height="15" rx="3"/><polygon points="10 9 16 12 10 15" fill="currentColor" stroke="none"/></svg>`,
    settings: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>`,
    __more__: `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="6" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="18" cy="12" r="2"/></svg>`,
  };

  function getActiveTabId() {
    return document.querySelector('main > .page.active')?.id || 'pitch';
  }

  function activateTab(tabId) {
    if (typeof window.showTab === 'function') {
      window.showTab(tabId);
      if (!window.showTab._vxVideosWrapped) syncWorkspaceState();
    } else {
      const btn = document.querySelector(`.footer [data-tab="${tabId}"]`);
      if (btn) btn.click();
      syncWorkspaceState();
    }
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
        <img src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX" class="vx-sb-banner" width="2172" height="724" decoding="async">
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
    const secondaryIds = UI_ZZ
      ? ['minileague', 'ownership', 'prices', 'injuries', 'press']
      : ['videos', 'minileague', 'ownership', 'prices', 'injuries', 'press', 'solver', 'chips', 'insights', 'settings'];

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
        lockup.innerHTML = `<img class="vx-mobile-banner" src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX" width="720" height="240" decoding="async">`;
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
      let nextTitle = (PAGE_TITLES[activeId] || NAV_LABELS[activeId] || 'HOME').toUpperCase();
      if (UI_ZZ) {
        if (activeId === 'ownership') {
          const gwNum = Number((typeof _vxState === 'function' ? _vxState()?.gw : 0) || window.HOME?.gw || 0);
          nextTitle = gwNum ? `OWNERSHIP & EO — GW${gwNum}` : 'OWNERSHIP & EO';
        } else if (activeId === 'prices') {
          nextTitle = 'PRICE WATCH';
        } else if (activeId === 'injuries') {
          nextTitle = 'INJURY & AVAILABILITY MONITOR';
        } else if (activeId === 'press') {
          nextTitle = 'PRESS ROOM & TEAM NEWS';
        }
      }
      if (ctx.textContent !== nextTitle) ctx.textContent = nextTitle;
      const fdrTitle = document.getElementById('vxTopFdrTitle');
      const onFixtures = activeId === 'fixtureinsights';
      const onPlayers = activeId === 'players';
      ctx.hidden = !!(onPlayers || (fdrTitle && onFixtures));
      if (fdrTitle) {
        if (fdrTitle.hidden !== !onFixtures) fdrTitle.hidden = !onFixtures;
        if (ctx.nextElementSibling !== fdrTitle) {
          ctx.insertAdjacentElement('afterend', fdrTitle);
        }
      }
    }
    if (typeof syncPlayerForecastControls === 'function') {
      syncPlayerForecastControls(activeId);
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

    let slider = bar.querySelector('.vx-dock-slider');
    if (!slider) {
      slider = document.createElement('span');
      slider.className = 'vx-dock-slider';
      slider.setAttribute('aria-hidden', 'true');
      bar.prepend(slider);
    }
    const activeBtn = bar.querySelector('button.tab.active');
    if (activeBtn && bar.offsetWidth > 0) {
      const left = activeBtn.offsetLeft;
      const width = activeBtn.offsetWidth;
      if (slider.dataset.vxLeft !== String(left) || slider.dataset.vxWidth !== String(width) || slider.dataset.vxVis !== '1') {
        slider.dataset.vxLeft = String(left);
        slider.dataset.vxWidth = String(width);
        slider.dataset.vxVis = '1';
        slider.style.width = `${width}px`;
        slider.style.transform = `translate3d(${left}px, 0, 0)`;
        slider.style.opacity = '1';
      }
    } else if (slider.dataset.vxVis !== '0') {
      slider.dataset.vxVis = '0';
      slider.style.opacity = '0';
    }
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
    // Keep Home header clean: remove unrelated FDR/Refresh shortcut icons beside ‹ Gameweek X ›.
    document.querySelectorAll('#pitch .vx-nav-sym-group, #pitch .vx-fdr-sym-refresh').forEach((el) => el.remove());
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
        else if (det.rank === det.previous_rank) trend = 'up';
      }
      if (!trend && tracker?.dataset?.tone) {
        const valText = (netBox.querySelector('b')?.textContent || '').trim();
        const hasNet = valText !== '' && valText !== '—';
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
            if (currRank <= prevRank) trend = 'up';
            else trend = 'down';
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
  let pitchHeroNode = null;
  let lastPitchHeight = 0;
  function syncPitchScheduleHeight() {
    const pitchPage = document.getElementById('pitch');
    if (!pitchPage || !pitchPage.classList.contains('active')) return;
    const hero = pitchPage.querySelector('.homeHero');
    const squad = hero?.querySelector('.homeSquad');
    if (!hero || !squad) return;
    if (pitchHeroNode !== hero) {
      pitchHeroNode = hero;
      lastPitchHeight = 0;
    }
    const useHeightSync = window.innerWidth >= 850 && !(window.innerWidth >= 1280 && window.innerHeight >= 760);
    if (useHeightSync) {
      const h = Math.round(squad.getBoundingClientRect().height);
      if (h > 100 && Math.abs(h - lastPitchHeight) > 1) {
        lastPitchHeight = h;
        hero.style.setProperty('--vx-pitch-card-h', `${h}px`);
      }
      if ('ResizeObserver' in window && pitchObservedNode !== squad) {
        pitchResizeObs?.disconnect();
        pitchObservedNode = squad;
        pitchResizeObs = new ResizeObserver(() => requestAnimationFrame(syncPitchScheduleHeight));
        pitchObservedNode && pitchResizeObs.observe(squad);
      }
    } else {
      lastPitchHeight = 0;
      hero.style.removeProperty('--vx-pitch-card-h');
    }
  }

  let viewportResyncTimer1 = 0;
  let viewportResyncTimer2 = 0;
  let viewportResyncRaf = 0;
  function resyncHomeViewportLayout(resetScroll) {
    lastPitchHeight = 0;
    const pitchPage = document.getElementById('pitch');
    if (resetScroll && pitchPage) {
      pitchPage.scrollLeft = 0;
      const shell = pitchPage.querySelector('.vxStudioShell');
      if (shell) {
        shell.scrollLeft = 0;
        if (window.innerWidth < 1280 || window.innerHeight < 760) {
          shell.scrollTop = 0;
          pitchPage.scrollTop = 0;
        }
      }
      const squad = pitchPage.querySelector('.homeSquad');
      if (squad) squad.scrollLeft = 0;
      document.documentElement.scrollLeft = 0;
      document.body.scrollLeft = 0;
    }
    syncWorkspaceState();
    syncPitchScheduleHeight();
    upgradeBottomDock();
    syncPitchClubBackdrops();
    if (typeof window.vxFitNames === 'function') {
      try { window.vxFitNames(); } catch (_e) {}
    }
    if (typeof window.vxFitMatrix === 'function') {
      try { window.vxFitMatrix(); } catch (_e) {}
    }
  }

  function scheduleViewportResync(resetScroll = false) {
    if (viewportResyncRaf) cancelAnimationFrame(viewportResyncRaf);
    clearTimeout(viewportResyncTimer1);
    clearTimeout(viewportResyncTimer2);
    viewportResyncRaf = requestAnimationFrame(() => {
      viewportResyncRaf = 0;
      resyncHomeViewportLayout(resetScroll);
    });
    viewportResyncTimer1 = setTimeout(() => resyncHomeViewportLayout(resetScroll), 140);
    viewportResyncTimer2 = setTimeout(() => resyncHomeViewportLayout(resetScroll), 380);
  }

  /* 10. Keep enhancements alive across SPA re-renders (debounced & non-blocking) */
  function observeUI() {
    let resizeRaf = false;
    window.addEventListener('resize', () => {
      if (!resizeRaf) {
        resizeRaf = true;
        requestAnimationFrame(() => {
          resizeRaf = false;
          resyncHomeViewportLayout(false);
        });
      }
      clearTimeout(viewportResyncTimer1);
      clearTimeout(viewportResyncTimer2);
      viewportResyncTimer1 = setTimeout(() => resyncHomeViewportLayout(false), 160);
      viewportResyncTimer2 = setTimeout(() => resyncHomeViewportLayout(false), 400);
    }, { passive: true });
    window.addEventListener('orientationchange', () => scheduleViewportResync(true), { passive: true });
    window.addEventListener('pageshow', () => scheduleViewportResync(true), { passive: true });
    document.addEventListener('fullscreenchange', () => scheduleViewportResync(true));
    document.addEventListener('webkitfullscreenchange', () => scheduleViewportResync(true));
    if (window.visualViewport && typeof window.visualViewport.addEventListener === 'function') {
      window.visualViewport.addEventListener('resize', () => scheduleViewportResync(false), { passive: true });
    }
    if (!('MutationObserver' in window)) return;
    let obsTimer = null;
    let rafPending = false;
    let running = false;
    const runPass = () => {
      rafPending = false;
      if (running) return;
      running = true;
      try {
        upgradeBottomDock();
        upgradeMoreMenuDrawer();
        injectNavSymbols();
        ensureHomeSharePlacement();
        syncWorkspaceState();
        syncLiveNetRankTone();
        syncPitchScheduleHeight();
        ensureHomeEditorialHero();
        enhanceHomeOverview();
      } finally {
        running = false;
      }
    };
    const isIgnoredNode = (n) => {
      if (!n || n.nodeType !== 1) return true;
      if (n.matches('#vxShareDialog,#vxShareStage,.vxShareButton,#vxInsFilterDrawer,#vxInsFilterBackdrop,.ds-ripple,#moreMenu,#teamMatrix')) return true;
      if (n.closest('#vxShareDialog,#vxShareStage,#vxInsFilterDrawer,#vxInsightsStatsPanel,#vxForecastPanel,#rivals,#minileague,#manualplan,#planner,#ownership,#prices,#injuries,#press,#solver,#chips,#videos,#fixtureinsights,#insights,#settings,#live,#teamMatrix,#homeProj,#homeTop,#homeTr,#moreMenu,.page:not(.active)')) return true;
      return false;
    };
    const schedule = (records) => {
      if (Array.isArray(records)) {
        let relevant = false;
        for (const r of records) {
          if (r.target instanceof Element && r.target.closest('#vxShareDialog,#vxShareStage,#vxInsightsStatsPanel,#vxForecastPanel,#rivals,#minileague,#manualplan,#planner,#ownership,#prices,#injuries,#press,#solver,#chips,#videos,#fixtureinsights,#insights,#settings,#live,#teamMatrix,#homeProj,#homeTop,#homeTr,#moreMenu,.page:not(.active)')) continue;
          for (const n of r.addedNodes) { if (!isIgnoredNode(n)) { relevant = true; break; } }
          if (!relevant) { for (const n of r.removedNodes) { if (!isIgnoredNode(n)) { relevant = true; break; } } }
          if (relevant) break;
        }
        if (!relevant) return;
      }
      if (running || rafPending) return;
      clearTimeout(obsTimer);
      obsTimer = setTimeout(() => {
        if (rafPending || running) return;
        rafPending = true;
        requestAnimationFrame(runPass);
      }, 90);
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
      if (document.hidden) return;
      try {
        const st = _vxState();
        const vs = _vxStatsObj();
        const hasFullRows = (rows) => Array.isArray(rows) && rows.length >= 100 && (rows[0]?.weeks?.length || 0) >= 8;
        if (hasFullRows(vs?.rows)) {
          window._vxCompactDb = vs.rows;
          if (st && !hasFullRows(st.playerDb)) st.playerDb = vs.rows;
        } else if (hasFullRows(st?.playerDb)) {
          window._vxCompactDb = st.playerDb;
          if (vs && !hasFullRows(vs.rows)) vs.rows = st.playerDb;
        } else if (!vs || !hasFullRows(vs.rows)) {
          // Single shared fetch avoids downloading both /api/players and /api/player-stats simultaneously.
          const d = typeof window.vxFetchPlayerStats === 'function'
            ? await window.vxFetchPlayerStats(false).catch(() => null)
            : await fetch('/api/player-stats').then(r => r.ok ? r.json() : null).catch(() => null);
          if (d && Array.isArray(d.players) && d.players.length) {
            if (vs) {
              vs.rows = d.players;
              vs.meta = d;
              vs.updated = Date.now() / 1000;
            }
            window._vxCompactDb = d.players;
            if (st) {
              st.playerDb = d.players;
              if (d.matrix) {
                st.teamMatrix = d.matrix;
                try { if (typeof HOME !== 'undefined') HOME.tm = d.matrix; } catch (_e) {}
              }
            }
            if (document.querySelector('#players.active') && typeof window.drawPlayerDb === 'function') {
              window.drawPlayerDb();
            }
          }
        }
        await new Promise((r) => setTimeout(r, 120));
        if (typeof window.ensureTeamMatrix === 'function' && !st?.teamMatrix) {
          await window.ensureTeamMatrix(false).then(() => {
            if (typeof window.vxRenderStudio === 'function') window.vxRenderStudio();
          }).catch(() => {});
        }
        await new Promise((r) => setTimeout(r, 120));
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
      window.requestIdleCallback(() => run(), { timeout: 1600 });
    } else {
      setTimeout(run, 600);
    }
  }

  function vxEsc(s) {
    return typeof window.esc === 'function' ? window.esc(s) : String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
  }

  function vxStatusHtml(p) {
    return typeof window.vxStatusIcon === 'function' ? window.vxStatusIcon(p) : '';
  }

  function vxMoney(t) {
    return typeof window.money === 'function' ? window.money(t) : ('£' + ((+t || 0) / 10).toFixed(1) + 'm');
  }

  function vxPlanMoney(t) {
    if (typeof window.mpMoney === 'function') return window.mpMoney(t);
    const v = Number(t) || 0;
    return v < 0 ? `-${(Math.abs(v) / 10).toFixed(1)}M` : `£${(v / 10).toFixed(1)}m`;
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
    const meta = [p.position, p.team_short].filter(Boolean).join(' · ');
    return `<div class="vx-cell-player" role="button" tabindex="0" onclick="if(typeof mpProfile==='function')mpProfile(${Number(p.id)},'player')">
      <img class="vx-mini-pic" src="${vxEsc(pic)}" onerror="this.onerror=null;this.src='/silhouette.svg'" alt="" loading="lazy">
      ${vxCrestImg(p)}
      <div class="vx-cell-meta"><b>${vxStatusHtml(p)}${vxEsc(p.name || p.web_name || '')}</b>${meta ? `<small class="vx-mini-sub">${vxEsc(meta)}</small>` : ''}</div>
    </div>`;
  }

  function vxTeamList(db) {
    const set = new Set();
    (db || []).forEach(p => { if (p.team_short) set.add(p.team_short); });
    return [...set].sort();
  }

  function vxApiJson(url, opt = {}) {
    if (typeof window.api === 'function') {
      return window.api(url, { timeout: 60000, retries: 2, ...opt });
    }
    return fetch(url, opt.cache ? { cache: opt.cache } : undefined).then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    });
  }

  async function vxEnsureDb(root, force = false) {
    const st = _vxState();
    const vs = _vxStatsObj();
    if (!force) {
      if (st?.playerDb?.length) return st.playerDb;
      if (window._vxCompactDb?.length) {
        if (st && !st.playerDb?.length) st.playerDb = window._vxCompactDb;
        return window._vxCompactDb;
      }
      if (vs?.rows?.length) {
        window._vxCompactDb = vs.rows;
        if (st && !st.playerDb?.length) st.playerDb = vs.rows;
        return vs.rows;
      }
    }
    if (root && !force) {
      root.innerHTML = `<div class="vx-skel-panel" aria-busy="true" aria-label="Loading Premier League data">
        <div class="vx-skeleton vx-skel-bar"></div>
        ${Array.from({ length: 7 }, () => `<div class="vx-skel-row">
          <i class="vx-skeleton is-circle"></i>
          <i class="vx-skeleton"></i>
          <i class="vx-skeleton"></i>
          <i class="vx-skeleton"></i>
          <i class="vx-skeleton"></i>
        </div>`).join('')}
      </div>`;
    }
    let db = null;
    if (force) {
      const json = typeof window.vxFetchPlayerStats === 'function'
        ? await window.vxFetchPlayerStats(true)
        : await vxApiJson('/api/player-stats?refresh=1', { cache: 'no-store' });
      db = json?.players || [];
      if (vs && db.length) {
        vs.rows = db;
        vs.meta = json;
        vs.updated = Date.now() / 1000;
      }
    } else {
      if (typeof window.ensurePlayerDb === 'function') {
        db = await window.ensurePlayerDb(false).catch(() => null);
      }
      if (!Array.isArray(db) || !db.length) {
        const json = await vxApiJson('/api/players?horizon=8');
        db = json?.players || [];
      }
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

    async function vxCompactRefresh(tab, btn) {
      if (btn) {
        btn.disabled = true;
        btn.textContent = 'Refreshing…';
      }
      try {
        await vxEnsureDb(document.getElementById(tab), true);
        if (tab === 'ownership') await window.renderOwnership();
        else if (tab === 'prices') await window.renderPrices();
        else if (tab === 'injuries') await window.renderInjuries();
        else if (tab === 'press') {
          await window.renderPress();
          if (compact.press.activeTeam) {
            await window.loadPress(compact.press.activeTeam, compact.press.activeName || compact.press.activeTeam, true);
          }
        }
        if (typeof window.toast === 'function') window.toast('Data refreshed');
      } catch (e) {
        if (typeof window.toast === 'function') window.toast(e?.message || 'Refresh failed');
      } finally {
        if (btn && btn.isConnected) {
          btn.disabled = false;
          btn.textContent = '↻ Refresh';
        }
      }
    }

    /* --- 1. Ownership & EO --- */
    window.renderOwnership = async function () {
      const root = document.getElementById('ownership');
      if (!root) return;
      let db;
      try { db = await vxEnsureDb(root); } catch (e) {
        root.innerHTML = `<div class="vx-compact-panel"><p class="offline">${vxEsc(e.message)}</p><button type="button" class="btn" data-vx-compact-refresh="ownership">↻ Retry</button></div>`;
        root.querySelector('[data-vx-compact-refresh]')?.addEventListener('click', (ev) => vxCompactRefresh('ownership', ev.currentTarget));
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

      if (UI_ZZ) syncWorkspaceState();
      const thSort = (k, label) => `<th class="num"><button type="button" class="vx-sort-hdr ${st.sort === k ? 'is-on' : ''}" data-vx-own-sort="${k}">${label}${st.sort === k ? (st.dir < 0 ? ' ↓' : ' ↑') : ''}</button></th>`;
      const ownMetaHtml = `<span class="tiny">${rows.length} players</span><button type="button" class="btn vx-compact-refresh" data-vx-compact-refresh="ownership" style="min-height:28px;padding:0 10px;font-size:12px">↻ Refresh</button>`;

      root.innerHTML = `<div class="vx-compact-panel">
        ${UI_ZZ ? '' : `<div class="vx-compact-top">
          <h2>Ownership &amp; EO — GW${vxEsc(appState?.gw || '')}</h2>
          <div style="display:flex;align-items:center;gap:8px">
            ${ownMetaHtml}
          </div>
        </div>`}
        <div class="vx-compact-bar">
          <div class="vx-compact-segs">
            ${['ALL', 'GK', 'DEF', 'MID', 'FWD'].map(pos => `<button type="button" class="${st.pos === pos ? 'is-on' : ''}" data-vx-own-pos="${pos}">${pos}</button>`).join('')}
          </div>
          <input id="vxOwnSearch" class="vx-compact-search" placeholder="⌕ Search player or club" value="${vxEsc(st.q)}">
          ${squadIds.size ? `<button type="button" class="btn ${st.squadOnly ? 'primary' : ''}" data-vx-own-squad="1">${st.squadOnly ? '✓ My Squad' : 'My Squad'}</button>` : ''}
          ${UI_ZZ ? `<div class="vx-compact-bar-meta">${ownMetaHtml}</div>` : ''}
        </div>
        <div class="vx-compact-wrap">
          <table class="vx-compact-tbl">
            <thead><tr>
              <th>#</th><th>Player</th><th class="vx-hide-sm">Pos</th><th class="vx-hide-sm">Club</th>
              ${thSort('price', 'Price')}${thSort('own', 'Own %')}${thSort('eo', 'EO est.')}${thSort('trend', 'Trend')}${thSort('xpts', 'xPts')}
            </tr></thead>
            <tbody>${shown.map((r, idx) => {
              const rank = st.page * st.size + idx + 1;
              const tCls = r.trend > 0 ? 'vx-num-pos' : r.trend < 0 ? 'vx-num-neg' : '';
              return `<tr>
                <td class="num">${rank}</td>
                <td>${vxMiniPlayerCell(r.p)}</td>
                <td class="vx-hide-sm"><span class="vx-pill-tag pos-${vxEsc(r.p.position)}">${vxEsc(r.p.position)}</span></td>
                <td class="vx-hide-sm">${vxEsc(r.p.team_short)}</td>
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
          <span>Official FPL · Sorted by Own %</span>
          <div class="vx-compact-pager">
            <button type="button" data-vx-own-pg="-1" ${st.page === 0 ? 'disabled' : ''}>‹ Prev</button>
            <span>Page ${st.page + 1} / ${pages}</span>
            <button type="button" data-vx-own-pg="1" ${st.page >= pages - 1 ? 'disabled' : ''}>Next ›</button>
          </div>
        </div>
      </div>`;

      root.querySelector('[data-vx-compact-refresh]')?.addEventListener('click', (ev) => vxCompactRefresh('ownership', ev.currentTarget));
      root.querySelectorAll('[data-vx-own-pos]').forEach(b => b.addEventListener('click', () => { st.pos = b.dataset.vxOwnPos; st.page = 0; window.renderOwnership(); }));
      root.querySelectorAll('[data-vx-own-sort]').forEach(b => b.addEventListener('click', () => { const k = b.dataset.vxOwnSort; st.dir = st.sort === k ? -st.dir : -1; st.sort = k; st.page = 0; window.renderOwnership(); }));
      root.querySelectorAll('[data-vx-own-pg]').forEach(b => b.addEventListener('click', () => { st.page += Number(b.dataset.vxOwnPg); window.renderOwnership(); }));
      root.querySelector('[data-vx-own-squad]')?.addEventListener('click', () => { st.squadOnly = !st.squadOnly; st.page = 0; window.renderOwnership(); });
      const inp = root.querySelector('#vxOwnSearch');
      inp?.addEventListener('input', () => {
        st.q = inp.value; st.page = 0;
        clearTimeout(st._qTimer);
        st._qTimer = setTimeout(() => {
          const active = document.getElementById('vxOwnSearch');
          const pos = active ? active.selectionStart : null;
          window.renderOwnership().then(() => {
            const n = document.getElementById('vxOwnSearch');
            if (n) { n.focus({ preventScroll: true }); if (typeof pos === 'number') n.setSelectionRange(pos, pos); }
          });
        }, 95);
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
          <div class="vx-pr-line1"><b>${vxStatusHtml(p)}${vxEsc(name)}</b><span class="vx-pr-club"> - ${vxEsc(club)} | ${vxEsc(vxMoney(priceTenths))}</span></div>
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
        root.innerHTML = `<div class="vx-compact-panel"><p class="offline">${vxEsc(e.message)}</p><button type="button" class="btn" data-vx-compact-refresh="prices">↻ Retry</button></div>`;
        root.querySelector('[data-vx-compact-refresh]')?.addEventListener('click', (ev) => vxCompactRefresh('prices', ev.currentTarget));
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
                const pctBar = r.score !== 0 ? Math.max(4, Math.min(100, Math.abs(r.score))).toFixed(1) : '0.0';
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

      if (UI_ZZ) syncWorkspaceState();
      const priceMetaHtml = `<span class="tiny">Live FPL transfer pressure · ${risers.length} risers · ${fallers.length} fallers</span><button type="button" class="btn vx-compact-refresh" data-vx-compact-refresh="prices" style="min-height:28px;padding:0 10px;font-size:12px">↻ Refresh</button>`;

      root.innerHTML = `<div class="vx-compact-panel">
        ${UI_ZZ ? '' : `<div class="vx-compact-top">
          <h2>Price Watch</h2>
          <div style="display:flex;align-items:center;gap:8px">
            ${priceMetaHtml}
          </div>
        </div>`}
        <div class="vx-compact-bar">
          <div class="vx-compact-segs">
            <button type="button" class="${!useSquad ? 'is-on' : ''}" data-vx-pr-scope="all">All PL</button>
            ${squadIds.size ? `<button type="button" class="${useSquad ? 'is-on' : ''}" data-vx-pr-scope="squad">My Squad</button>` : ''}
          </div>
          <select class="vx-compact-select" data-vx-pr-pos="1">
            ${[['ALL', 'Pos: All'], ['GK', 'GK'], ['DEF', 'DEF'], ['MID', 'MID'], ['FWD', 'FWD']].map(([v, l]) => `<option value="${v}" ${st.pos === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
          <input id="vxPriceSearch" class="vx-compact-search" placeholder="⌕ Search player or club" value="${vxEsc(st.q)}">
          ${UI_ZZ ? `<div class="vx-compact-bar-meta">${priceMetaHtml}</div>` : ''}
        </div>
        <div class="vx-prices-split">
          ${renderHalf('Price Increase', shownRisers, risers.length, true)}
          ${renderHalf('Price Decrease', shownFallers, fallers.length, false)}
        </div>
        <div class="vx-compact-foot">
          <span>Live transfer velocity</span>
          <div class="vx-compact-pager">
            <button type="button" data-vx-pr-pg="-1" ${st.page === 0 ? 'disabled' : ''}>‹ Prev</button>
            <span>Page ${st.page + 1} / ${pages}</span>
            <button type="button" data-vx-pr-pg="1" ${st.page >= pages - 1 ? 'disabled' : ''}>Next ›</button>
          </div>
        </div>
      </div>`;

      root.querySelector('[data-vx-compact-refresh]')?.addEventListener('click', (ev) => vxCompactRefresh('prices', ev.currentTarget));
      root.querySelectorAll('[data-vx-pr-scope]').forEach(b => b.addEventListener('click', () => { st.scope = b.dataset.vxPrScope; st.page = 0; window.renderPrices(); }));
      root.querySelectorAll('[data-vx-pr-sort]').forEach(b => b.addEventListener('click', () => { const k = b.dataset.vxPrSort; st.dir = st.sort === k ? -st.dir : -1; st.sort = k; st.page = 0; window.renderPrices(); }));
      root.querySelectorAll('[data-vx-pr-pg]').forEach(b => b.addEventListener('click', () => { st.page += Number(b.dataset.vxPrPg); window.renderPrices(); }));
      root.querySelector('[data-vx-pr-pos]')?.addEventListener('change', e => { st.pos = e.target.value; st.page = 0; window.renderPrices(); });
      const inp = root.querySelector('#vxPriceSearch');
      inp?.addEventListener('input', () => {
        st.q = inp.value; st.page = 0;
        clearTimeout(st._qTimer);
        st._qTimer = setTimeout(() => {
          const active = document.getElementById('vxPriceSearch');
          const pos = active ? active.selectionStart : null;
          window.renderPrices().then(() => {
            const n = document.getElementById('vxPriceSearch');
            if (n) { n.focus({ preventScroll: true }); if (typeof pos === 'number') n.setSelectionRange(pos, pos); }
          });
        }, 95);
      });
    };

    /* --- 3. Injuries & Flags --- */
    window.renderInjuries = async function () {
      const root = document.getElementById('injuries');
      if (!root) return;
      let db;
      try { db = await vxEnsureDb(root); } catch (e) {
        root.innerHTML = `<div class="vx-compact-panel"><p class="offline">${vxEsc(e.message)}</p><button type="button" class="btn" data-vx-compact-refresh="injuries">↻ Retry</button></div>`;
        root.querySelector('[data-vx-compact-refresh]')?.addEventListener('click', (ev) => vxCompactRefresh('injuries', ev.currentTarget));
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

      if (UI_ZZ) syncWorkspaceState();
      const injMetaHtml = `<span class="tiny">${rows.length} flagged players</span><button type="button" class="btn vx-compact-refresh" data-vx-compact-refresh="injuries" style="min-height:28px;padding:0 10px;font-size:12px">↻ Refresh</button>`;

      root.innerHTML = `<div class="vx-compact-panel">
        ${UI_ZZ ? '' : `<div class="vx-compact-top">
          <h2>Injury &amp; Availability Monitor</h2>
          <div style="display:flex;align-items:center;gap:8px">
            ${injMetaHtml}
          </div>
        </div>`}
        <div class="vx-compact-bar">
          <div class="vx-compact-segs">
            <button type="button" class="${!useSquad ? 'is-on' : ''}" data-vx-inj-scope="all">All PL</button>
            ${squadIds.size ? `<button type="button" class="${useSquad ? 'is-on' : ''}" data-vx-inj-scope="squad">My Squad</button>` : ''}
          </div>
          <div class="vx-compact-segs">
            ${[['FLAGGED', 'Flagged'], ['AVOID', 'Unavailable'], ['DOUBT', 'Doubtful'], ['MINUTES', 'Mins Risk']].map(([k, l]) => `<button type="button" class="${st.filt === k ? 'is-on' : ''}" data-vx-inj-filt="${k}">${l}</button>`).join('')}
          </div>
          <input id="vxInjSearch" class="vx-compact-search" placeholder="⌕ Search player, club or news" value="${vxEsc(st.q)}">
          ${UI_ZZ ? `<div class="vx-compact-bar-meta">${injMetaHtml}</div>` : ''}
        </div>
        <div class="vx-compact-wrap">
          <table class="vx-compact-tbl">
            <thead><tr>
              <th>Player</th><th class="vx-hide-sm">Pos</th><th class="vx-hide-sm">Club</th>
              <th class="num">Own %</th><th class="num">Chance</th><th class="num">xMins</th>
              <th>Verdict</th><th>FPL Note</th>
            </tr></thead>
            <tbody>${shown.map(p => {
              const code = vxVerdictCode(p);
              const reason = vxVerdictReason(p);
              const xm = p.xmins != null && Number.isFinite(+p.xmins) ? Math.round(+p.xmins) : '—';
              const chance = p.chance != null && p.chance !== '' ? `${Math.round(+p.chance)}%` : (p.status === 'a' ? '100%' : '—');
              const newsText = p.news || (p.status !== 'a' ? 'Flagged by status' : '—');
              return `<tr>
                <td>${vxMiniPlayerCell(p)}</td>
                <td class="vx-hide-sm"><span class="vx-pill-tag pos-${vxEsc(p.position)}">${vxEsc(p.position)}</span></td>
                <td class="vx-hide-sm">${vxEsc(p.team_short)}</td>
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
          <span>Sorted by ownership · Tap player for detail</span>
          <div class="vx-compact-pager">
            <button type="button" data-vx-inj-pg="-1" ${st.page === 0 ? 'disabled' : ''}>‹ Prev</button>
            <span>Page ${st.page + 1} / ${pages}</span>
            <button type="button" data-vx-inj-pg="1" ${st.page >= pages - 1 ? 'disabled' : ''}>Next ›</button>
          </div>
        </div>
      </div>`;

      root.querySelector('[data-vx-compact-refresh]')?.addEventListener('click', (ev) => vxCompactRefresh('injuries', ev.currentTarget));
      root.querySelectorAll('[data-vx-inj-scope]').forEach(b => b.addEventListener('click', () => { st.scope = b.dataset.vxInjScope; st.page = 0; window.renderInjuries(); }));
      root.querySelectorAll('[data-vx-inj-filt]').forEach(b => b.addEventListener('click', () => { st.filt = b.dataset.vxInjFilt; st.page = 0; window.renderInjuries(); }));
      root.querySelectorAll('[data-vx-inj-pg]').forEach(b => b.addEventListener('click', () => { st.page += Number(b.dataset.vxInjPg); window.renderInjuries(); }));
      const inp = root.querySelector('#vxInjSearch');
      inp?.addEventListener('input', () => {
        st.q = inp.value; st.page = 0;
        clearTimeout(st._qTimer);
        st._qTimer = setTimeout(() => {
          const active = document.getElementById('vxInjSearch');
          const pos = active ? active.selectionStart : null;
          window.renderInjuries().then(() => {
            const n = document.getElementById('vxInjSearch');
            if (n) { n.focus({ preventScroll: true }); if (typeof pos === 'number') n.setSelectionRange(pos, pos); }
          });
        }, 95);
      });
    };

    /* --- 4. Press Room & Team News --- */
    window.loadPress = async function (short, name, force = false) {
      const box = document.getElementById('pressHeadlines');
      if (!box) return;
      compact.press.activeTeam = short;
      compact.press.activeName = name;
      box.innerHTML = `<div class="vx-press-wire"><h3>${vxEsc(name || short)} Press Wire</h3><p class="tiny">Fetching latest club headlines…</p></div>`;
      try {
        const url = `/api/press?team=${encodeURIComponent(name || short)}&limit=7` + (force ? '&refresh=1' : '');
        const d = force
          ? await fetch(url, { cache: 'no-store' }).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
          : await window.api(url);
        const items = d.items || [];
        box.innerHTML = `<div class="vx-press-wire">
          <h3>${vxEsc(name || short)} Press Wire</h3>
          ${items.map(x => `<div class="vx-press-item">
            <a target="_blank" rel="noopener noreferrer" href="${vxEsc(x.link)}">${vxEsc(x.title)}</a>
            <small>${vxEsc(x.source || 'Press')} · ${vxEsc(x.pubDate || '')}</small>
          </div>`).join('') || '<p class="tiny">No recent headlines returned for this club.</p>'}
          <p class="tiny" style="margin-top:8px">Media wire · Availability uses FPL status</p>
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
        root.innerHTML = `<div class="vx-compact-panel"><p class="offline">${vxEsc(e.message)}</p><button type="button" class="btn" data-vx-compact-refresh="press">↻ Retry</button></div>`;
        root.querySelector('[data-vx-compact-refresh]')?.addEventListener('click', (ev) => vxCompactRefresh('press', ev.currentTarget));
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

      if (UI_ZZ) syncWorkspaceState();
      const pressMetaHtml = `<span class="tiny">FPL status + club wire</span><button type="button" class="btn vx-compact-refresh" data-vx-compact-refresh="press" style="min-height:28px;padding:0 10px;font-size:12px">↻ Refresh</button>`;

      root.innerHTML = `<div class="vx-compact-panel">
        ${UI_ZZ ? '' : `<div class="vx-compact-top">
          <h2>Press Room &amp; Team News</h2>
          <div style="display:flex;align-items:center;gap:8px">
            ${pressMetaHtml}
          </div>
        </div>`}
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
          ${UI_ZZ ? `<div class="vx-compact-bar-meta">${pressMetaHtml}</div>` : ''}
        </div>
        <div class="vx-press-grid">
          <div>
            <div class="vx-compact-wrap">
              <table class="vx-compact-tbl">
                <thead><tr>
                  <th>Player</th><th class="vx-hide-sm">Club</th><th class="num">xMins</th><th>Verdict</th><th>Update</th><th></th>
                </tr></thead>
                <tbody>${shown.map(p => {
                  const code = vxVerdictCode(p);
                  const xm = p.xmins != null && Number.isFinite(+p.xmins) ? Math.round(+p.xmins) : '—';
                  const fullTeam = (appState?.catalog?.teams || []).find(t => +t.id === +p.team_id || t.short_name === p.team_short)?.name || p.team || p.team_short;
                  return `<tr>
                    <td>${vxMiniPlayerCell(p)}</td>
                    <td class="vx-hide-sm">${vxEsc(p.team_short)}</td>
                    <td class="num">${xm}</td>
                    <td><span class="vx-pill-tag ${vxSigClass(code)}" title="${vxEsc(vxVerdictReason(p))}">${vxEsc(code)}</span></td>
                    <td class="vx-news-cell" title="${vxEsc(p.news || 'No official update')}">${vxEsc(p.news || '—')}</td>
                    <td><button type="button" class="btn" style="min-height:26px;padding:0 8px;font-size:11px" data-vx-press-btn="1" data-short="${vxEsc(p.team_short)}" data-team="${vxEsc(fullTeam)}">Press</button></td>
                  </tr>`;
                }).join('') || `<tr><td colspan="6" class="tiny">No players match your filter.</td></tr>`}</tbody>
              </table>
            </div>
            <div class="vx-compact-foot">
              <span>${rows.length} players · Flagged first</span>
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
              <p class="tiny">Select a club to load headlines.</p>
            </div>
          </div>
        </div>
      </div>`;

      root.querySelector('[data-vx-compact-refresh]')?.addEventListener('click', (ev) => vxCompactRefresh('press', ev.currentTarget));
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
        st.q = inp.value; st.page = 0;
        clearTimeout(st._qTimer);
        st._qTimer = setTimeout(() => {
          const active = document.getElementById('vxPressSearch');
          const pos = active ? active.selectionStart : null;
          window.renderPress().then(() => {
            const n = document.getElementById('vxPressSearch');
            if (n) { n.focus({ preventScroll: true }); if (typeof pos === 'number') n.setSelectionRange(pos, pos); }
          });
        }, 95);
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
      const req = typeof window.vxFetchPlayerStats === 'function'
        ? window.vxFetchPlayerStats(false)
        : vxApiJson('/api/player-stats');
      statsFetchPromise = Promise.resolve(req)
        .then(d => {
          const rows = Array.isArray(d?.players) ? d.players : [];
          if (rows.length && vs) {
            vs.rows = rows;
            vs.meta = d;
            vs.updated = Date.now() / 1000;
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
        yellow_cards: nVal(raw.yellow_cards),
        red_cards: nVal(raw.red_cards),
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
      if (typeof window.portraitUrls === 'function') {
        try { (window.portraitUrls(p) || []).forEach(push); } catch (_e) {}
      }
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

    function getBadgeCandidates(pOrTeam) {
      const urls = [];
      const push = (u) => { if (u && !urls.includes(u)) urls.push(u); };
      if (!pOrTeam) return ['/api/jersey/ARS.svg'];
      if (typeof pOrTeam === 'object') {
        if (typeof window.badgeUrlsFor === 'function') {
          try { (window.badgeUrlsFor(pOrTeam) || []).forEach(push); } catch (_e) {}
        }
        if (Array.isArray(pOrTeam.badge_urls)) pOrTeam.badge_urls.forEach(push);
        if (pOrTeam.team_code) {
          push(`https://resources.premierleague.com/premierleague/badges/100/t${pOrTeam.team_code}.png`);
          push(`/crest/${pOrTeam.team_code}.png`);
        }
        if (pOrTeam.team_short) push(`/api/jersey/${encodeURIComponent(pOrTeam.team_short)}.svg`);
      } else {
        const short = String(pOrTeam);
        const st = _vxState();
        const hm = _getHOME();
        const t = (st?.catalog?.teams || hm?.data?.teams || []).find(x => x.short_name === short || +x.id === +short);
        if (Array.isArray(t?.badge_urls)) t.badge_urls.forEach(push);
        if (t?.code) {
          push(`https://resources.premierleague.com/premierleague/badges/100/t${t.code}.png`);
          push(`/crest/${t.code}.png`);
        }
        push(`/api/jersey/${encodeURIComponent(t?.short_name || short)}.svg`);
      }
      return urls.length ? urls : ['/api/jersey/ARS.svg'];
    }

    function getBadgeUrl(pOrTeam) {
      return getBadgeCandidates(pOrTeam)[0];
    }

    function fdrRoundedVal(fdr) {
      if (typeof window.vortexMetricRound === 'function') {
        const r = window.vortexMetricRound(fdr, 1);
        return r === null || r === undefined ? null : r;
      }
      const v = nVal(fdr);
      return v === null ? null : Math.round(v * 10) / 10;
    }

    function fdrToneClass(fdr) {
      const v = fdrRoundedVal(fdr);
      if (typeof window.fdrClassVal === 'function') return `vortex-fdr ${window.fdrClassVal(v)}`;
      if (v === null) return 'vortex-fdr vfdrUnknown';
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
        document.getElementById('vxPlayerCompareOverlay') ||
        document.getElementById('vxCmpSubOverlay') ||
        document.getElementById('vxCmpShotOverlay')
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
      if (typeof bd._vxCleanup === 'function') {
        try { bd._vxCleanup(); } catch (_e) {}
      }
      bd.remove();
      syncBodyScrollLock();
      return true;
    }

    function closeAllUnifiedModals() {
      closeOverlayById('vxCmpShotOverlay');
      closeOverlayById('vxCmpSubOverlay');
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
      const yc = nVal(p?.yellow_cards);
      if (st === 'i') return { text: 'Injured', out: true, warn: false };
      if (st === 's') return { text: 'Susp', out: true, warn: false };
      if (st === 'u' || st === 'n') return { text: 'Out', out: true, warn: false };
      if (st === 'd' || (ch !== null && ch < 100)) return { text: ch !== null ? `${Math.round(ch)}%` : 'Doubt', out: ch !== null && ch <= 25, warn: true };
      if (yc === 4) return { text: '4 YC', out: false, warn: true };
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
      else if (ctx === 'home' && !hasHome) ctx = 'home';
      else if (ctx === 'optimization' && !hasOpt) ctx = hasPlan ? 'plan' : hasHome ? 'home' : ctx;
      else if (ctx === 'chip' && !hasChip) ctx = hasPlan ? 'plan' : hasHome ? 'home' : ctx;
      else if ((ctx === 'player' || ctx === 'rival') && hasHome && getActiveTabId() === 'players') ctx = 'home';

      if (ctx === 'plan' && hasPlan) {
        const w = mp.weeks[mp.wi];
        const p = w.players.find(x => +x.id === pid);
        const sqMatch = (st?.squad || []).find(x => +x.id === pid);
        const draftBuy = mp.draft?.purchases?.[pid] ?? mp.store?.purchases?.[pid];
        const draftSale = mp.draft?.sales?.[pid];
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
          canTransfer: typeof window.mpSellOut === 'function' || typeof window.mpReplace === 'function',
          isStarter: isStar,
          isBench,
          isCap: +w.cap === pid,
          isVice: +w.vice === pid,
          canBenchUp: isBench && p.position !== 'GK' && benchIdx > 1,
          canBenchDown: isBench && p.position !== 'GK' && benchIdx >= 1 && benchIdx < w.bench.length - 1,
          canEditSale: typeof window.mpEditSale === 'function',
          canEditPurchase: typeof window.mpSetPurchasePrice === 'function',
          purchasePrice: draftBuy ?? p.purchase_price_tenths ?? sqMatch?.purchase_price_tenths ?? null,
          sellPrice: draftSale ?? p.selling_price_tenths ?? sqMatch?.selling_price_tenths ?? p.price_tenths ?? null,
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

    const LIVE_BREAKDOWN_STATS = {
      GK: [
        ['goals_scored', 'Goals', v => `- ${v}`],
        ['assists', 'Assists', v => `- ${v}`],
        ['clean_sheets', 'Clean sheet', v => `- ${v}`],
        ['saves', 'Saves', v => `- ${v}`],
        ['penalties_saved', 'Penalties saved', v => `- ${v}`],
        ['goals_conceded', 'Goals conceded', v => `- ${v}`],
        ['penalties_missed', 'Missed Penalty', v => `- ${v}`],
        ['own_goals', 'Own goals', v => `- ${v}`],
        ['yellow_cards', 'Yellow cards', v => `- ${v}`],
        ['red_cards', 'Red cards', v => `- ${v}`],
        ['minutes', 'Played', v => `- ${v}min`],
      ],
      DEF: [
        ['goals_scored', 'Goals', v => `- ${v}`],
        ['assists', 'Assists', v => `- ${v}`],
        ['clean_sheets', 'Clean sheet', v => `- ${v}`],
        ['goals_conceded', 'Goals conceded', v => `- ${v}`],
        ['defensive_contribution', 'Defensive contribution', v => `- ${v}`],
        ['penalties_missed', 'Missed Penalty', v => `- ${v}`],
        ['own_goals', 'Own goals', v => `- ${v}`],
        ['yellow_cards', 'Yellow cards', v => `- ${v}`],
        ['red_cards', 'Red cards', v => `- ${v}`],
        ['minutes', 'Played', v => `- ${v}min`],
      ],
      MID: [
        ['goals_scored', 'Goals', v => `- ${v}`],
        ['assists', 'Assists', v => `- ${v}`],
        ['clean_sheets', 'Clean sheet', v => `- ${v}`],
        ['defensive_contribution', 'Defensive contribution', v => `- ${v}`],
        ['penalties_missed', 'Missed Penalty', v => `- ${v}`],
        ['own_goals', 'Own goals', v => `- ${v}`],
        ['yellow_cards', 'Yellow cards', v => `- ${v}`],
        ['red_cards', 'Red cards', v => `- ${v}`],
        ['minutes', 'Played', v => `- ${v}min`],
      ],
      FWD: [
        ['goals_scored', 'Goals', v => `- ${v}`],
        ['assists', 'Assists', v => `- ${v}`],
        ['defensive_contribution', 'Defensive contribution', v => `- ${v}`],
        ['penalties_missed', 'Missed Penalty', v => `- ${v}`],
        ['own_goals', 'Own goals', v => `- ${v}`],
        ['yellow_cards', 'Yellow cards', v => `- ${v}`],
        ['red_cards', 'Red cards', v => `- ${v}`],
        ['minutes', 'Played', v => `- ${v}min`],
      ],
    };

    function getLivePlayerBreakdown(p, gw) {
      const st = _vxState();
      const pid = +p?.id;
      const liveEl = st?.liveMap?.[pid];
      const fixturesById = st?.liveFixtures || {};
      const teamId = +(p?.team_id || p?.team || 0);
      const pos = normalizePos(p);
      const spec = LIVE_BREAKDOWN_STATS[pos] || LIVE_BREAKDOWN_STATS.MID;
      const explain = Array.isArray(liveEl?.explain) ? liveEl.explain : [];
      const blocks = [];

      const formatFixtureHeader = (fx) => {
        if (!fx) return { title: 'Match', stateLabel: '' };
        const isHome = +fx.team_h === teamId;
        const oppShort = isHome ? (fx.team_a_short || '?') : (fx.team_h_short || '?');
        const myScore = isHome ? fx.team_h_score : fx.team_a_score;
        const oppScore = isHome ? fx.team_a_score : fx.team_h_score;
        const hasScore = (fx.started || fx.finished || fx.finished_provisional) && myScore != null && oppScore != null;
        const scorePart = hasScore ? `${myScore}-${oppScore}` : '';
        const title = `${oppShort}[${isHome ? 'H' : 'A'}]${scorePart ? ' ' + scorePart : ''}`;
        let stateLabel = '';
        if (fx.finished || fx.finished_provisional) stateLabel = 'FT';
        else if (fx.started) stateLabel = fx.minutes != null ? `LIVE ${fx.minutes}'` : 'LIVE';
        else if (fx.kickoff_time) {
          try {
            stateLabel = new Date(fx.kickoff_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
          } catch (_e) { stateLabel = 'NS'; }
        }
        return { title, stateLabel };
      };

      const seenFixtureIds = new Set();
      for (const ex of explain) {
        const fid = String(ex?.fixture || '');
        if (fid) seenFixtureIds.add(fid);
        const fx = fixturesById[fid] || null;
        const { title, stateLabel } = formatFixtureHeader(fx);
        const statMap = new Map();
        for (const row of (ex?.stats || [])) {
          if (row?.identifier) statMap.set(row.identifier, row);
        }

        const rows = [];
        let totalPts = 0;
        for (const [ident, label, fmtDetail] of spec) {
          const item = statMap.get(ident);
          const pts = Number(item?.points || 0);
          if (pts !== 0) {
            const val = Number(item?.value ?? 0);
            rows.push({ label, detail: fmtDetail(val), points: pts });
            totalPts += pts;
          }
        }

        const bonusItem = statMap.get('bonus');
        const apiBonusPts = Number(bonusItem?.points || 0);
        const provBonusPts = Number(fx?.prov_bonus?.[String(pid)] ?? 0);
        const bonusAdded = Boolean(fx?.bonus_added || st?.liveDataChecked);
        const effectiveBonus = bonusAdded ? apiBonusPts : (apiBonusPts || provBonusPts);
        if (effectiveBonus !== 0) {
          const bpsVal = Number(fx?.bps?.[String(pid)] ?? liveEl?.stats?.bps ?? 0);
          const bonusStatus = bonusAdded ? '' : ' prov';
          rows.push({
            label: 'Bonus',
            detail: `- ${bpsVal}(bps)${bonusStatus}`,
            points: effectiveBonus,
          });
          totalPts += effectiveBonus;
        }

        blocks.push({
          title,
          stateLabel,
          rows,
          total: totalPts,
          started: Boolean(fx ? (fx.started || fx.finished || fx.finished_provisional) : (rows.length > 0)),
        });
      }

      // Include any current-GW fixture for this team not yet present in explain[]
      const teamFixtures = Object.values(fixturesById)
        .filter(fx => fx && (+fx.team_h === teamId || +fx.team_a === teamId) && !seenFixtureIds.has(String(fx.id)))
        .sort((a, b) => String(a.kickoff_time || '').localeCompare(String(b.kickoff_time || '')));
      for (const fx of teamFixtures) {
        const { title, stateLabel } = formatFixtureHeader(fx);
        blocks.push({
          title,
          stateLabel,
          rows: [],
          total: 0,
          started: Boolean(fx.started || fx.finished || fx.finished_provisional),
        });
      }

      // Fallback when fixtures_by_id wasn't populated yet
      if (!blocks.length) {
        const gwWeeks = Array.isArray(p?.weeks) ? p.weeks.find(w => +w.gw === +gw) : null;
        const f0 = gwWeeks?.fixtures?.[0];
        const title = f0 ? `${f0.opp_short || '?'}[${f0.home ? 'H' : 'A'}]` : `GW ${gw}`;
        blocks.push({ title, stateLabel: '', rows: [], total: Number(liveEl?.stats?.total_points || 0), started: false });
      }

      return blocks;
    }

    function renderLiveBreakdownHtml(p, gw, loading = false) {
      if (loading) {
        return `<div class="vx-act-livebox"><p class="vx-act-live-empty">Loading live match points…</p></div>`;
      }
      const blocks = getLivePlayerBreakdown(p, gw);
      return `
        <div class="vx-act-livebox">
          ${blocks.map(b => `
            <div class="vx-act-liveblock">
              <div class="vx-act-livehead">
                <span class="vx-act-livematch">${vxEsc(b.title)}</span>
                ${b.stateLabel ? `<span class="vx-act-livestate">${vxEsc(b.stateLabel)}</span>` : ''}
              </div>
              <div class="vx-act-liverows">
                ${b.rows.length
                  ? b.rows.map(r => `
                    <div class="vx-act-liverow ${r.points < 0 ? 'is-neg' : 'is-pos'}">
                      <span class="vx-act-livelabel">${vxEsc(r.label)}</span>
                      <span class="vx-act-liveval">${vxEsc(r.detail)}</span>
                      <span class="vx-act-livepts">${r.points}</span>
                    </div>
                  `).join('')
                  : `<div class="vx-act-liverow is-empty"><span class="vx-act-livelabel">${b.started ? 'No points scored yet' : 'Match not started yet'}</span><span class="vx-act-liveval"></span><span class="vx-act-livepts">0</span></div>`
                }
              </div>
              <div class="vx-act-livedivider"></div>
              <div class="vx-act-livetotal">
                <span>Total</span>
                <strong>${b.total}</strong>
              </div>
            </div>
          `).join('')}
        </div>
      `;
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

        const isHomeMode = caps.mode === 'home' || ctx === 'home';
        const stNow = _vxState();
        const currentGw = Number(stNow?.gw || 0);
        const modalGw = Number(extra?.gw ?? currentGw);
        const isLiveMode = Boolean(stNow?.liveStarted) || Object.values(stNow?.liveFixtures || {}).some(f => f && (f.started || f.finished || f.finished_provisional));
        const isHomeLiveCurrentGw = isHomeMode && getActiveTabId() === 'pitch' && currentGw > 0 && modalGw === currentGw && isLiveMode;
        const isFromList = Boolean(extra?.fromList);
        const hideSquadTransfer = isHomeMode || isFromList || !caps.inSquad;
        const swapDisabledTip = caps.inSquad
          ? 'No legal formation swap available with bench'
          : 'Available when inspecting a player in your Plan or Squad XI/Bench';
        const transferDisabledTip = 'Transfer replacement works for players inside your active squad';

        const swapTargetsHtml = (!hideSquadTransfer && swapOpen) ? `
          <div class="vx-act-swappanel">
            <div class="vx-act-swappanel-head">
              <span>${caps.isStarter ? 'Swap starter with eligible bench player' : (caps.mode === 'plan' ? 'Swap with starting XI or reorder bench' : 'Bring into starting XI (legal formations only)')}</span>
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
                    <b>${vxStatusHtml(x)}${vxEsc(x.name)}</b>
                    <small>${vxEsc(x.position)} · ${vxEsc(x.team_short || '')} · ${xp != null ? Number(xp).toFixed(1) + ' xPts' : vxMoney(x.price_tenths)}</small>
                  </div>
                  <span class="vx-act-mini is-on">SWAP</span>
                </button>`;
              }).join('') || '<p class="tiny" style="margin:2px 0">No legal swap available for current formation.</p>'}
            </div>
          </div>` : '';

        const squadBarHtml = (caps.inSquad && !isFromList) ? `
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

        const middlePanelHtml = isHomeLiveCurrentGw
          ? renderLiveBreakdownHtml(p, currentGw, !Object.keys(stNow?.liveFixtures || {}).length && !Object.keys(stNow?.liveMap || {}).length)
          : `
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
            </div>`;

        card.innerHTML = `
          <div class="vx-umodal-head">
            <div class="vx-umodal-brand">
              <img class="vx-umodal-logo" src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX">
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
                  ${statusTag ? `<span class="vx-act-status-dot ${statusTag.out ? 'is-out' : (statusTag.warn ? 'is-warn' : '')}">${vxEsc(statusTag.text)}</span>` : ''}
                </div>
                <div class="vx-act-info">
                  <h3 class="vx-act-name">${vxStatusHtml(p)}${vxEsc(p.name)}</h3>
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

              <div class="vx-act-buttons ${hideSquadTransfer ? 'is-two' : ''}">
                ${hideSquadTransfer ? '' : `
                  <button type="button" class="vx-act-btn vx-act-btn--swap" data-vx-act="swap" ${caps.canSwap ? '' : `disabled title="${vxEsc(swapDisabledTip)}"`}>
                    <svg viewBox="0 0 24 24"><path d="M17 1l4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><path d="M7 23l-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/></svg>
                    <span>SWAP</span>
                  </button>
                  <button type="button" class="vx-act-btn vx-act-btn--transfer" data-vx-act="transfer" ${caps.canTransfer ? '' : `disabled title="${vxEsc(transferDisabledTip)}"`}>
                    <svg viewBox="0 0 24 24"><path d="M7 16V4M7 4L3 8M7 4l4 4M17 8v12M17 20l4-4M17 20l-4-4"/></svg>
                    <span>TRANSFER</span>
                  </button>
                `}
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

            ${middlePanelHtml}

            ${(() => {
              const isEditablePlanPurchase = caps.mode === 'plan' && caps.inSquad && caps.canEditPurchase;
              const buyInputVal = caps.purchasePrice != null
                ? (Number(caps.purchasePrice) / 10).toFixed(1)
                : (p.price_tenths != null ? (Number(p.price_tenths) / 10).toFixed(1) : '');
              return `
                <div class="vx-act-pricebox">
                  <div class="vx-act-pricegrid">
                    ${showOwnedPrices ? `
                      ${isEditablePlanPurchase ? `
                        <div class="vx-act-buyedit">
                          <label for="vxActPurchaseInput">Purchase</label>
                          <div class="vx-act-buyrow">
                            <span class="vx-act-pound">£</span>
                            <input id="vxActPurchaseInput" class="vx-act-buyinput" type="number" step="0.1" min="0.1" max="30.0" value="${vxEsc(buyInputVal)}" aria-label="Manual purchase price in £m">
                            <button type="button" class="vx-act-buysave" data-vx-act="save-purchase">Save</button>
                          </div>
                        </div>
                      ` : `<div><span>Purchase</span><strong>${vxEsc(buyTxt)}</strong></div>`}
                      <div class="is-current"><span>Current</span><strong>${vxEsc(curTxt)}</strong></div>
                      <div><span>Sell</span><strong id="vxActSellVal">${vxEsc(sellTxt)}</strong></div>
                    ` : `
                      <div><span>Total Pts</span><strong>${fmtNum(p.total_points, 0)}</strong></div>
                      <div class="is-current"><span>Current</span><strong>${vxEsc(curTxt)}</strong></div>
                      <div><span>Form</span><strong>${fmtNum(p.form, 1)}</strong></div>
                    `}
                  </div>
                  ${showOwnedPrices ? `<p class="vx-act-pricenote">${isEditablePlanPurchase ? 'Edit purchase price (£m) and save to recalculate selling value & bank across Plan' : 'A price drop will affect your selling value'}</p>` : ''}
                </div>
              `;
            })()}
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
        const buyInput = card.querySelector('#vxActPurchaseInput');
        const sellValEl = card.querySelector('#vxActSellVal');
        if (buyInput) {
          const commitPurchase = (rerenderModal = true) => {
            if (typeof window.mpSetPurchasePrice === 'function' && window.mpSetPurchasePrice(id, buyInput.value)) {
              if (rerenderModal) {
                render();
              } else {
                const updatedCaps = getSquadCapabilities(id, ctx);
                const nextSell = updatedCaps?.sellPrice ?? p.price_tenths;
                if (sellValEl && nextSell != null) sellValEl.textContent = (Number(nextSell) / 10).toFixed(1);
                const sellBtn = card.querySelector('[data-vx-act="edit-sale"]');
                if (sellBtn && nextSell != null) sellBtn.textContent = `✎ Sell ${vxMoney(nextSell)}`;
              }
            }
          };
          buyInput.addEventListener('input', () => {
            const b = Math.round(Number(buyInput.value) * 10);
            const c = Number(p.price_tenths);
            if (sellValEl && Number.isFinite(b) && b > 0 && Number.isFinite(c) && c > 0) {
              const sp = c <= b ? c : b + Math.floor((c - b) / 2);
              sellValEl.textContent = (sp / 10).toFixed(1);
            }
          });
          buyInput.addEventListener('change', () => commitPurchase(false));
          buyInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              commitPurchase(true);
            }
          });
          card.querySelector('[data-vx-act="save-purchase"]')?.addEventListener('click', () => commitPurchase(true));
        }
        card.querySelector('[data-vx-act="transfer"]')?.addEventListener('click', () => {
          closeOverlayById('vxPlayerActionOverlay');
          const sellFn = window.mpSellOut || window.mpReplace;
          if (caps.mode === 'plan' && typeof sellFn === 'function') {
            sellFn(id);
            if (window.innerWidth <= 1020) {
              setTimeout(() => document.getElementById('mpMarket')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 60);
            }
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
      const stInit = _vxState();
      if (stInit?.liveStarted && !Object.keys(stInit.liveFixtures || {}).length && typeof window.refreshLive === 'function') {
        Promise.resolve(window.refreshLive(false)).then(() => {
          if (document.getElementById('vxPlayerActionOverlay')) render();
        }).catch(() => {});
      }
      const onLiveUpdated = () => {
        if (document.getElementById('vxPlayerActionOverlay')) render();
        else window.removeEventListener('vortex:live-updated', onLiveUpdated);
      };
      window.addEventListener('vortex:live-updated', onLiveUpdated);
      ensurePlayerStatsLoaded().then(() => {
        if (document.getElementById('vxPlayerActionOverlay')) render();
      });
    }

    /* ----------------------------------------------------------------------
       MODAL 2: PLAYER COMPARE MODAL (2–4 Auto-Fit Visual Suite + Camera PNG)
       ---------------------------------------------------------------------- */
    const CMP_SLOT_COLORS = ['#0EA5E9', '#F59E0B', '#A855F7', '#F43F5E'];
    const CMP_CUSTOM_KEY = 'vortex_compare_custom_metrics';
    const CMP_DEFAULT_CUSTOM = ['mins_game', 'pts', 'bonus', 'goals', 'xg', 'assists', 'xa', 'xgi', 'cs'];

    const CMP_METRIC_DEFS = {
      apps_starts: {
        key: 'apps_starts', label: 'Apps (Starts)', group: 'General', dec: 0, scalable: false,
        get: agg => agg.apps,
        fmtText: (_v, agg) => (agg.apps !== null
          ? `${Math.round(agg.apps)}${agg.starts !== null ? ` (${Math.round(agg.starts)})` : ''}`
          : '—'),
      },
      mins_game: {
        key: 'mins_game', label: 'Minutes a Game', group: 'General', dec: 0, scalable: false,
        get: agg => agg.mins_per_game,
        fmt: v => `${Math.round(v)}'`,
      },
      mins: { key: 'mins', label: 'Minutes', group: 'General', dec: 0, scalable: false, get: agg => agg.minutes },
      pts: { key: 'pts', label: 'Points', group: 'General', dec: 0, rateDec: 2, scalable: true, get: agg => agg.total_points },
      form: { key: 'form', label: 'Form', group: 'General', dec: 1, scalable: false, get: agg => agg.form },
      price: { key: 'price', label: 'Price', group: 'General', dec: 1, lowerBest: true, scalable: false, get: agg => agg.price, fmt: v => `£${v.toFixed(1)}m` },
      own: { key: 'own', label: 'Ownership', group: 'General', dec: 1, scalable: false, get: agg => agg.selected_by_percent, fmt: v => `${v.toFixed(1)}%` },
      next_xp: { key: 'next_xp', label: 'Next GW xPts', group: 'General', dec: 1, scalable: false, get: agg => agg.next_xpts },
      fdr5: { key: 'fdr5', label: '5-GW Avg FDR', group: 'General', dec: 2, lowerBest: true, scalable: false, get: agg => agg.avg_fdr },
      goals: { key: 'goals', label: 'Goals', group: 'Attack', dec: 0, rateDec: 2, scalable: true, get: agg => agg.goals_scored },
      xg: { key: 'xg', label: 'xG', group: 'Attack', dec: 2, rateDec: 2, scalable: true, get: agg => agg.expected_goals },
      assists: { key: 'assists', label: 'Assists', group: 'Attack', dec: 0, rateDec: 2, scalable: true, get: agg => agg.assists },
      xa: { key: 'xa', label: 'xA', group: 'Attack', dec: 2, rateDec: 2, scalable: true, get: agg => agg.expected_assists },
      gi: { key: 'gi', label: 'Goal Involvements', group: 'Attack', dec: 0, rateDec: 2, scalable: true, get: agg => agg.goal_involvements },
      xgi: { key: 'xgi', label: 'xGI', group: 'Attack', dec: 2, rateDec: 2, scalable: true, get: agg => agg.expected_goal_involvements },
      creativity: { key: 'creativity', label: 'Creativity (KP)', group: 'Attack', dec: 1, rateDec: 1, scalable: true, get: agg => agg.creativity },
      threat: { key: 'threat', label: 'Threat (Shots)', group: 'Attack', dec: 1, rateDec: 1, scalable: true, get: agg => agg.threat },
      ict: { key: 'ict', label: 'ICT Index', group: 'Attack', dec: 1, rateDec: 1, scalable: true, get: agg => agg.ict_index },
      cs: { key: 'cs', label: 'Clean Sheets', group: 'Defence', dec: 0, rateDec: 2, scalable: true, get: agg => agg.clean_sheets },
      gc: { key: 'gc', label: 'Goals Conceded', group: 'Defence', dec: 0, rateDec: 2, lowerBest: true, scalable: true, get: agg => agg.goals_conceded },
      xgc: { key: 'xgc', label: 'xGC', group: 'Defence', dec: 2, rateDec: 2, lowerBest: true, scalable: true, get: agg => agg.expected_goals_conceded },
      saves: { key: 'saves', label: 'Saves', group: 'Defence', dec: 0, rateDec: 2, scalable: true, get: agg => agg.saves },
      savepct: { key: 'savepct', label: 'Save %', group: 'Defence', dec: 1, scalable: false, get: agg => agg.save_pct, fmt: v => `${v.toFixed(1)}%` },
      psave: { key: 'psave', label: 'Penalty Saves', group: 'Defence', dec: 0, scalable: false, get: agg => agg.penalties_saved },
      dc: { key: 'dc', label: 'DefCon Actions', group: 'Defence', dec: 0, rateDec: 2, scalable: true, get: agg => agg.dc_actions },
      tackles: { key: 'tackles', label: 'Tackles', group: 'Defence', dec: 0, rateDec: 2, scalable: true, get: agg => agg.tackles },
      cbi: { key: 'cbi', label: 'Clear / Block / Int', group: 'Defence', dec: 0, rateDec: 2, scalable: true, get: agg => agg.cbi },
      recov: { key: 'recov', label: 'Recoveries', group: 'Defence', dec: 0, rateDec: 2, scalable: true, get: agg => agg.recoveries },
      bonus: { key: 'bonus', label: 'Bonus', group: 'General', dec: 0, rateDec: 2, scalable: true, get: agg => agg.bonus },
      bps: { key: 'bps', label: 'BPS', group: 'General', dec: 0, rateDec: 1, scalable: true, get: agg => agg.bps },
      yc: { key: 'yc', label: 'Yellow Cards', group: 'Defence', dec: 0, rateDec: 2, lowerBest: true, scalable: true, get: agg => agg.yellow_cards },
    };

    const CMP_TAB_KEYS = {
      GK: {
        overview: ['apps_starts', 'mins_game', 'pts', 'saves', 'savepct', 'cs', 'gc', 'xgc', 'bonus', 'bps', 'fdr5'],
        attack: ['pts', 'form', 'next_xp', 'bonus', 'bps', 'assists', 'yc'],
        defence: ['saves', 'savepct', 'cs', 'gc', 'xgc', 'psave', 'recov', 'bonus', 'fdr5'],
      },
      DEF: {
        overview: ['apps_starts', 'mins_game', 'pts', 'cs', 'gc', 'xgc', 'dc', 'goals', 'assists', 'xgi', 'bonus'],
        attack: ['goals', 'xg', 'assists', 'xa', 'gi', 'xgi', 'creativity', 'threat', 'ict'],
        defence: ['cs', 'gc', 'xgc', 'dc', 'tackles', 'cbi', 'recov', 'yc', 'fdr5'],
      },
      MID: {
        overview: ['apps_starts', 'mins_game', 'pts', 'goals', 'xg', 'assists', 'xa', 'xgi', 'cs', 'dc', 'bonus'],
        attack: ['goals', 'xg', 'assists', 'xa', 'gi', 'xgi', 'creativity', 'threat', 'ict'],
        defence: ['cs', 'dc', 'tackles', 'cbi', 'recov', 'gc', 'yc', 'fdr5'],
      },
      FWD: {
        overview: ['apps_starts', 'mins_game', 'pts', 'goals', 'xg', 'assists', 'xa', 'gi', 'xgi', 'bonus', 'yc'],
        attack: ['goals', 'xg', 'assists', 'xa', 'gi', 'xgi', 'threat', 'creativity', 'ict'],
        defence: ['mins_game', 'dc', 'cs', 'recov', 'bonus', 'bps', 'yc', 'fdr5'],
      },
    };

    function loadCustomCompareMetrics() {
      try {
        const raw = localStorage.getItem(CMP_CUSTOM_KEY);
        if (raw) {
          const parsed = JSON.parse(raw);
          if (Array.isArray(parsed)) {
            const valid = parsed.filter(k => Boolean(CMP_METRIC_DEFS[k]));
            if (valid.length) return valid;
          }
        }
      } catch (_e) {}
      return [...CMP_DEFAULT_CUSTOM];
    }

    function saveCustomCompareMetrics(keys) {
      try {
        localStorage.setItem(CMP_CUSTOM_KEY, JSON.stringify(keys));
      } catch (_e) {}
    }

    function getCompareMaxGw(slotPlayers, profileMap) {
      let maxGw = 0;
      slotPlayers.forEach(p => {
        if (!p) return;
        const prof = profileMap.get(+p.id);
        const hist = Array.isArray(prof?.history) ? prof.history : [];
        hist.forEach(r => {
          const g = nVal(r.round);
          if (g !== null && g > maxGw) maxGw = g;
        });
      });
      if (maxGw > 0) return maxGw;
      return nVal(_getHOME()?.gwLive ?? _vxState()?.gw) || 16;
    }

    function getCompareTimeframeLabel(tf, maxGw) {
      if (tf === 'last3') return `GW ${Math.max(1, maxGw - 2)}–${maxGw}`;
      if (tf === 'last6') return `GW ${Math.max(1, maxGw - 5)}–${maxGw}`;
      if (tf === 'last10') return `GW ${Math.max(1, maxGw - 9)}–${maxGw}`;
      return '2026/27 · Season';
    }

    function buildCompareAgg(p, profData, tf, maxGw, context) {
      const totals = profData?.totals || {};
      const history = Array.isArray(profData?.history) ? [...profData.history].sort((a, b) => (+a.round || 0) - (+b.round || 0)) : [];
      const upcoming = getUpcomingFixtures(p, context).slice(0, 5);
      const fdrs = upcoming.map(f => nVal(f.fdr)).filter(v => v !== null);
      const avgFdr = fdrs.length ? fdrs.reduce((a, b) => a + b, 0) / fdrs.length : null;
      const totalXp5 = upcoming.reduce((acc, f) => acc + (nVal(f.xpts) ?? 0), 0);

      const pick = (k) => nVal(totals[k] ?? p?.[k]);
      const baseShared = {
        price: p?.price_tenths != null ? p.price_tenths / 10 : null,
        selected_by_percent: nVal(p?.selected_by_percent),
        form: nVal(p?.form),
        next_xpts: nVal(p?.next_xpts ?? p?.ep_next ?? upcoming[0]?.xpts),
        avg_fdr: avgFdr,
        upcoming,
        total_xp5: upcoming.length ? totalXp5 : null,
      };

      if (tf === 'season') {
        const mins = pick('minutes');
        const apps = nVal(totals.appearances ?? p?.appearances ?? totals.starts ?? p?.starts)
          ?? (history.length ? history.filter(r => (nVal(r.minutes) || 0) > 0).length : null);
        const starts = nVal(totals.starts ?? p?.starts)
          ?? (history.length ? history.filter(r => (nVal(r.starts) || 0) > 0).length : null);
        const saves = pick('saves');
        const gc = pick('goals_conceded');
        const goals = pick('goals_scored');
        const assists = pick('assists');
        const savePct = (saves !== null && gc !== null && saves + gc > 0)
          ? (saves / (saves + gc)) * 100
          : nVal(p?.save_pct);

        return {
          ...baseShared,
          apps,
          starts,
          minutes: mins,
          mins_per_game: (apps && apps > 0 && mins !== null) ? mins / apps : null,
          total_points: pick('total_points'),
          goals_scored: goals,
          assists,
          goal_involvements: (goals !== null || assists !== null) ? (goals || 0) + (assists || 0) : null,
          expected_goals: pick('expected_goals'),
          expected_assists: pick('expected_assists'),
          expected_goal_involvements: pick('expected_goal_involvements'),
          clean_sheets: pick('clean_sheets'),
          goals_conceded: gc,
          expected_goals_conceded: pick('expected_goals_conceded'),
          saves,
          save_pct: savePct,
          penalties_saved: pick('penalties_saved'),
          dc_actions: nVal(totals.dc_actions ?? p?.dc_actions ?? p?.defensive_contribution),
          tackles: pick('tackles'),
          cbi: pick('clearances_blocks_interceptions'),
          recoveries: pick('recoveries'),
          creativity: pick('creativity'),
          threat: pick('threat'),
          ict_index: pick('ict_index'),
          bonus: pick('bonus'),
          bps: pick('bps'),
          yellow_cards: pick('yellow_cards'),
          gwSeries: history.map(r => ({ gw: +r.round, pts: nVal(r.total_points) ?? 0 })),
        };
      }

      // Rolling GW Window: last3 / last6 / last10
      const winSize = tf === 'last3' ? 3 : tf === 'last6' ? 6 : 10;
      const minGw = Math.max(1, maxGw - winSize + 1);
      const rows = history.filter(r => (+r.round || 0) >= minGw && (+r.round || 0) <= maxGw);
      const byGw = new Map();
      rows.forEach(r => {
        const prev = byGw.get(+r.round);
        if (!prev) {
          byGw.set(+r.round, { ...r });
        } else {
          Object.keys(r).forEach(k => {
            if (k !== 'round' && typeof r[k] === 'number') prev[k] = (Number(prev[k]) || 0) + r[k];
          });
        }
      });

      const gwSeries = [];
      for (let g = minGw; g <= maxGw; g++) {
        const row = byGw.get(g);
        gwSeries.push({ gw: g, pts: row ? (nVal(row.total_points) ?? 0) : 0, played: Boolean(row) });
      }

      if (!history.length) {
        return { ...baseShared, apps: null, starts: null, minutes: null, mins_per_game: null, gwSeries };
      }

      const sumF = (field) => {
        let sum = 0;
        let seen = false;
        rows.forEach(r => {
          const v = nVal(r[field]);
          if (v !== null) { sum += v; seen = true; }
        });
        return seen ? sum : null;
      };

      const mins = sumF('minutes');
      const apps = rows.filter(r => (nVal(r.minutes) || 0) > 0).length;
      const starts = rows.filter(r => (nVal(r.starts) || 0) > 0).length;
      const saves = sumF('saves');
      const gc = sumF('goals_conceded');
      const goals = sumF('goals_scored');
      const assists = sumF('assists');

      return {
        ...baseShared,
        apps,
        starts,
        minutes: mins,
        mins_per_game: (apps > 0 && mins !== null) ? mins / apps : null,
        total_points: sumF('total_points'),
        goals_scored: goals,
        assists,
        goal_involvements: (goals !== null || assists !== null) ? (goals || 0) + (assists || 0) : null,
        expected_goals: sumF('expected_goals'),
        expected_assists: sumF('expected_assists'),
        expected_goal_involvements: sumF('expected_goal_involvements'),
        clean_sheets: sumF('clean_sheets'),
        goals_conceded: gc,
        expected_goals_conceded: sumF('expected_goals_conceded'),
        saves,
        save_pct: (saves !== null && gc !== null && saves + gc > 0) ? (saves / (saves + gc)) * 100 : null,
        penalties_saved: sumF('penalties_saved'),
        dc_actions: sumF('dc_actions'),
        tackles: sumF('tackles'),
        cbi: sumF('clearances_blocks_interceptions'),
        recoveries: sumF('recoveries'),
        creativity: sumF('creativity'),
        threat: sumF('threat'),
        ict_index: sumF('ict_index'),
        bonus: sumF('bonus'),
        bps: sumF('bps'),
        yellow_cards: sumF('yellow_cards'),
        gwSeries,
      };
    }

    function getCompareMetricSpecs(pos, mode, tab = 'overview', customKeys = null) {
      const p90 = mode === 'per90';
      const keys = tab === 'custom'
        ? (Array.isArray(customKeys) && customKeys.length ? customKeys : CMP_DEFAULT_CUSTOM)
        : ((CMP_TAB_KEYS[pos] || CMP_TAB_KEYS.MID)[tab] || (CMP_TAB_KEYS[pos] || CMP_TAB_KEYS.MID).overview);

      return keys.map(k => CMP_METRIC_DEFS[k]).filter(Boolean).map(def => {
        const useP90 = p90 && def.scalable;
        const dec = useP90 ? (def.rateDec ?? 2) : (def.dec ?? 0);
        return {
          key: def.key,
          label: useP90 ? `${def.label} / 90` : def.label,
          dec,
          lowerBest: Boolean(def.lowerBest),
          evalMetric(agg) {
            const raw = nVal(def.get(agg));
            if (def.fmtText && !useP90) {
              return { val: raw, text: def.fmtText(raw, agg) };
            }
            if (raw === null) return { val: null, text: '—' };
            let val = raw;
            if (useP90) {
              const m = nVal(agg.minutes) || 0;
              if (m <= 0) return { val: null, text: '—' };
              val = (raw * 90) / m;
            }
            const text = def.fmt ? def.fmt(val) : (dec > 0 ? val.toFixed(dec) : Math.round(val).toLocaleString());
            return { val, text };
          },
        };
      });
    }

    function roundRectPath(ctx, x, y, w, h, r) {
      const rad = Math.min(r, w / 2, h / 2);
      ctx.beginPath();
      ctx.moveTo(x + rad, y);
      ctx.arcTo(x + w, y, x + w, y + h, rad);
      ctx.arcTo(x + w, y + h, x, y + h, rad);
      ctx.arcTo(x, y + h, x, y, rad);
      ctx.arcTo(x, y, x + w, y, rad);
      ctx.closePath();
    }

    function loadCanvasImage(url, timeoutMs = 2600) {
      return new Promise((resolve) => {
        if (!url) return resolve(null);
        const proxied = /^https?:\/\/resources\.premierleague\.com\//i.test(url)
          ? `/api/share-image?url=${encodeURIComponent(url)}`
          : url;
        const img = new Image();
        img.crossOrigin = 'anonymous';
        let settled = false;
        const done = (val) => {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          resolve(val);
        };
        const timer = setTimeout(() => done(null), timeoutMs);
        img.onload = () => {
          const ok = (img.naturalWidth || img.width || 0) > 0;
          done(ok ? img : null);
        };
        img.onerror = () => done(null);
        img.src = proxied;
      });
    }

    async function loadFirstCanvasImage(urls, timeoutMs = 2600) {
      for (const u of urls) {
        if (!u || u === '/silhouette.svg') continue;
        const img = await loadCanvasImage(u, timeoutMs);
        if (img) return img;
      }
      return loadCanvasImage('/silhouette.svg', 3000);
    }

    async function loadFirstBadgeImage(urls) {
      for (const u of urls) {
        if (!u) continue;
        const img = await loadCanvasImage(u, 2200);
        if (img) return img;
      }
      return null;
    }

    function drawImageCover(ctx, img, dx, dy, dw, dh) {
      if (!img) return;
      const iw = img.naturalWidth || img.width || 0;
      const ih = img.naturalHeight || img.height || 0;
      if (!iw || !ih) return;
      try {
        const scale = Math.max(dw / iw, dh / ih);
        const sw = dw / scale;
        const sh = dh / scale;
        const sx = Math.max(0, (iw - sw) / 2);
        const sy = Math.max(0, (ih - sh) * 0.15);
        ctx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);
      } catch (_e) {}
    }

    function fdrCanvasColors(fdr) {
      const v = fdrRoundedVal(fdr);
      if (v === null) return { bg: '#8796a8', fg: '#0b1015' };
      if (v <= 2.6) return { bg: '#47df81', fg: '#000000' };
      if (v <= 3.5) return { bg: '#61d9f1', fg: '#000000' };
      if (v <= 4.0) return { bg: '#d8dee9', fg: '#000000' };
      return { bg: '#da265c', fg: '#ffffff' };
    }

    function resolveCompareTheme(explicitTheme) {
      if (explicitTheme === 'light') return 'light';
      if (explicitTheme === 'dark') return 'dark';
      const themeAttr = document.documentElement.getAttribute('data-theme');
      const isLight = themeAttr === 'light' || (!themeAttr && Boolean(colorSchemeMedia && colorSchemeMedia.matches));
      return isLight ? 'light' : 'dark';
    }

    async function renderComparePosterBlob(activeEntries, pos, opts) {
      const { mode = 'totals', tab = 'overview', timeframeLabel = '2026/27 · Season', specs = [], theme = null } = opts || {};
      const n = activeEntries.length;
      if (!n) return null;

      // Exact 2:3 portrait geometry scaled cleanly for 2, 3, 4+ players (zero hardcoding)
      const W = n <= 3 ? 1200 : 1360;
      const H = Math.round(W * 1.5);
      const isLight = resolveCompareTheme(theme) === 'light';

      const pal = isLight ? {
        bgTop: '#EEF1FA',
        bgBot: '#E6EBF7',
        auraA: 'rgba(30, 47, 214, 0.08)',
        auraB: 'rgba(109, 40, 217, 0.06)',
        cardBg: '#FFFFFF',
        cardAlt: '#F4F6FC',
        pillBg: '#E8ECFC',
        border: '#D5DCF0',
        divider: 'rgba(15, 27, 61, 0.10)',
        fg: '#0F1B3D',
        fgSoft: '#1D2948',
        muted: '#475579',
        trackBg: '#DCE3F5',
        zeroLine: 'rgba(15, 27, 61, 0.28)',
        gridLine: 'rgba(15, 27, 61, 0.08)',
        badgeBg1: '#FDF3E1',
        badgeBg2: '#FDE6B8',
        badgeBorder: 'rgba(138, 75, 0, 0.35)',
        badgeFg: '#0F1B3D',
        winFg: '#096B2B',
        slotBar: ['#1E2FD6', '#E5A910', '#6D28D9', '#D81B53'],
        slotText: ['#1E2FD6', '#8A4B00', '#5B21B6', '#B51445'],
        shadow: 'rgba(15, 27, 61, 0.07)',
      } : {
        bgTop: '#0A1424',
        bgBot: '#050B14',
        auraA: 'rgba(56, 189, 248, 0.13)',
        auraB: 'rgba(16, 185, 129, 0.09)',
        cardBg: '#0F1E34',
        cardAlt: '#132540',
        pillBg: 'rgba(15, 23, 42, 0.88)',
        border: 'rgba(148, 163, 184, 0.22)',
        divider: 'rgba(148, 163, 184, 0.14)',
        fg: '#F8FAFC',
        fgSoft: '#E2E8F0',
        muted: '#94A3B8',
        trackBg: 'rgba(148, 163, 184, 0.18)',
        zeroLine: 'rgba(148, 163, 184, 0.38)',
        gridLine: 'rgba(148, 163, 184, 0.09)',
        badgeBg1: '#FDE047',
        badgeBg2: '#F59E0B',
        badgeBorder: 'rgba(250, 204, 21, 0.48)',
        badgeFg: '#091322',
        winFg: '#34D399',
        slotBar: ['#38BDF8', '#FBBF24', '#C084FC', '#FB7185'],
        slotText: ['#38BDF8', '#FBBF24', '#C084FC', '#FB7185'],
        shadow: 'rgba(0, 0, 0, 0.38)',
      };

      const canvas = document.createElement('canvas');
      canvas.width = W;
      canvas.height = H;
      const ctx = canvas.getContext('2d');
      if (!ctx) return null;

      // Canvas Background + Ambient Editorial Wash
      const bgGrad = ctx.createLinearGradient(0, 0, 0, H);
      bgGrad.addColorStop(0, pal.bgTop);
      bgGrad.addColorStop(1, pal.bgBot);
      ctx.fillStyle = bgGrad;
      ctx.fillRect(0, 0, W, H);

      const aura1 = ctx.createRadialGradient(W * 0.18, H * 0.08, 10, W * 0.18, H * 0.08, W * 0.55);
      aura1.addColorStop(0, pal.auraA);
      aura1.addColorStop(1, 'transparent');
      ctx.fillStyle = aura1;
      ctx.fillRect(0, 0, W, H * 0.45);

      const aura2 = ctx.createRadialGradient(W * 0.85, H * 0.16, 10, W * 0.85, H * 0.16, W * 0.5);
      aura2.addColorStop(0, pal.auraB);
      aura2.addColorStop(1, 'transparent');
      ctx.fillStyle = aura2;
      ctx.fillRect(0, 0, W, H * 0.5);

      const [logoIconImg, ...assets] = await Promise.all([
        loadFirstBadgeImage(['/assets/aistudio/logo_988005b6.png', '/logo.png', '/1.png']),
        ...activeEntries.map(async e => ({
          pic: await loadFirstCanvasImage(getPortraitCandidates(e.player), 2400),
          badge: await loadFirstBadgeImage(getBadgeCandidates(e.player)),
        })),
      ]);

      // Dynamic Vertical Budget (guarantees all sections fit cleanly inside exact 2:3 H)
      const padX = Math.round(W * 0.036);
      const innerW = W - padX * 2;
      const topPad = Math.round(H * 0.015);
      const brandBarH = Math.round(H * 0.034);
      const titleH = Math.round(H * 0.044);
      let heroH = Math.round(H * (n >= 4 ? 0.122 : 0.132));
      let gwBlockH = Math.round(H * 0.146);
      const fxHeaderH = 44;
      let fxRowH = n <= 3 ? 52 : 48;
      let fxBlockH = fxHeaderH + n * fxRowH + 14;
      const footerH = Math.round(H * 0.030);
      const secGap = Math.round(H * 0.0085);

      const usedFixed = topPad + brandBarH + titleH + heroH + gwBlockH + fxBlockH + footerH + secGap * 5;
      const availStatsBoxH = Math.max(200, H - usedFixed);
      const statsPadY = 10;
      const rowCount = Math.max(1, specs.length);
      let statRowH = (availStatsBoxH - statsPadY * 2) / rowCount;
      statRowH = Math.min(n <= 2 ? 78 : 84, Math.max(38, statRowH));
      const actualStatsBoxH = statsPadY * 2 + statRowH * rowCount;
      const extraSpace = availStatsBoxH - actualStatsBoxH;

      // Distribute leftover space when a user picks fewer metrics so 2:3 framing stays balanced
      let extraGap = 0;
      if (extraSpace > 8) {
        const addHero = Math.min(34, Math.round(extraSpace * 0.25));
        const addGw = Math.min(54, Math.round(extraSpace * 0.40));
        const addFxRow = Math.min(10, Math.floor((extraSpace * 0.18) / Math.max(1, n)));
        heroH += addHero;
        gwBlockH += addGw;
        fxRowH += addFxRow;
        fxBlockH = fxHeaderH + n * fxRowH + 14;
        const consumed = addHero + addGw + addFxRow * n;
        extraGap = Math.max(0, Math.floor((extraSpace - consumed) / 4));
      }

      const drawCardSurface = (x, y, w, h, r, optsCard = {}) => {
        ctx.save();
        ctx.shadowColor = pal.shadow;
        ctx.shadowBlur = isLight ? 14 : 18;
        ctx.shadowOffsetY = isLight ? 4 : 6;
        roundRectPath(ctx, x, y, w, h, r);
        ctx.fillStyle = optsCard.fill || pal.cardBg;
        ctx.fill();
        ctx.restore();

        ctx.save();
        roundRectPath(ctx, x, y, w, h, r);
        ctx.lineWidth = optsCard.lineWidth || 1.5;
        ctx.strokeStyle = optsCard.stroke || pal.border;
        ctx.stroke();
        ctx.restore();
      };

      // 1. Top Brand Header (HD Logo only — channel name is inside the logo)
      let curY = topPad;
      const logoSize = Math.round(brandBarH * 0.94);
      const logoX = padX;
      const logoY = curY + Math.round((brandBarH - logoSize) / 2);
      if (logoIconImg && (logoIconImg.naturalWidth || logoIconImg.width) > 0) {
        const iw = logoIconImg.naturalWidth || logoIconImg.width;
        const ih = logoIconImg.naturalHeight || logoIconImg.height;
        const drawW = iw > ih * 1.4 ? Math.round((iw / ih) * logoSize) : logoSize;
        ctx.save();
        ctx.shadowColor = isLight ? 'rgba(15, 23, 42, 0.25)' : 'rgba(0, 0, 0, 0.55)';
        ctx.shadowBlur = isLight ? 4 : 8;
        ctx.shadowOffsetY = 2;
        try { ctx.drawImage(logoIconImg, logoX, logoY, drawW, logoSize); } catch (_e) {}
        ctx.restore();
      } else {
        ctx.fillStyle = pal.fg;
        ctx.font = '800 21px "Inter", system-ui, sans-serif';
        ctx.textAlign = 'left';
        ctx.fillText('LIVE INTELLIGENCE', logoX, curY + 32);
      }

      // Centered "COMPARE" Badge
      const pillW = 148;
      const pillH = 38;
      const pillX = Math.round(W / 2 - pillW / 2);
      const pillY = curY + Math.round((brandBarH - pillH) / 2);
      ctx.save();
      const badgeGrad = ctx.createLinearGradient(pillX, pillY, pillX + pillW, pillY + pillH);
      badgeGrad.addColorStop(0, pal.badgeBg1);
      badgeGrad.addColorStop(1, pal.badgeBg2);
      roundRectPath(ctx, pillX, pillY, pillW, pillH, 12);
      ctx.fillStyle = badgeGrad;
      ctx.fill();
      ctx.lineWidth = 1.25;
      ctx.strokeStyle = pal.badgeBorder;
      ctx.stroke();
      ctx.fillStyle = pal.badgeFg;
      ctx.font = '800 18px "Inter", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('COMPARE', W / 2, pillY + 25);
      ctx.restore();

      curY += brandBarH + 4;

      // Headline & Context Subtitle
      const namesTitle = n === 2
        ? `${activeEntries[0].player.web_name || activeEntries[0].player.name} vs ${activeEntries[1].player.web_name || activeEntries[1].player.name}`
        : activeEntries.map(e => e.player.web_name || e.player.name).join(' · ');
      const titleFontPx = n <= 2 ? 36 : n === 3 ? 33 : 29;
      ctx.fillStyle = pal.fg;
      ctx.font = `800 ${titleFontPx}px "Inter", system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.fillText(namesTitle, W / 2, curY + 34, innerW);

      const tabCap = tab.charAt(0).toUpperCase() + tab.slice(1);
      const modeCap = mode === 'per90' ? 'Per 90' : 'Totals';
      ctx.fillStyle = pal.muted;
      ctx.font = '600 17.5px "Inter", system-ui, sans-serif';
      ctx.fillText(`${timeframeLabel} · ${modeCap} · ${tabCap} · ${POS_FULL[pos] || pos}`, W / 2, curY + 64, innerW);
      ctx.textAlign = 'left';

      curY += titleH + secGap + Math.round(extraGap * 0.3);

      // 2. Auto-Fit Hero Cards Grid (2, 3, 4+ players)
      const gap = n <= 3 ? 16 : 14;
      const colW = (innerW - gap * (n - 1)) / n;
      const heroY = curY;

      for (let i = 0; i < n; i++) {
        const p = activeEntries[i].player;
        const barAccent = pal.slotBar[i % pal.slotBar.length];
        const x = padX + i * (colW + gap);

        drawCardSurface(x, heroY, colW, heroH, 16, {
          fill: pal.cardBg,
          stroke: isLight ? `${barAccent}40` : `${barAccent}4D`,
        });

        ctx.save();
        roundRectPath(ctx, x, heroY, colW, heroH, 16);
        ctx.clip();

        // Top radial glow & crisp top accent bar
        const rad = ctx.createRadialGradient(x + colW / 2, heroY + 26, 8, x + colW / 2, heroY + 48, colW * 0.62);
        rad.addColorStop(0, barAccent + (isLight ? '30' : '44'));
        rad.addColorStop(1, barAccent + '00');
        ctx.fillStyle = rad;
        ctx.fillRect(x, heroY, colW, heroH * 0.56);

        ctx.fillStyle = barAccent;
        ctx.fillRect(x, heroY, colW, 4);
        ctx.restore();

        // Portrait sizing proportional to heroH & colW
        const picH = Math.round(heroH * 0.45);
        const picW = Math.round(picH * 0.84);
        const picX = x + colW / 2 - picW / 2;
        const picY = heroY + 14;
        const a = assets[i];
        if (a?.pic) {
          ctx.save();
          roundRectPath(ctx, picX, picY, picW, picH, 12);
          ctx.clip();
          drawImageCover(ctx, a.pic, picX, picY, picW, picH);
          ctx.restore();
        }

        // Player Name
        const nameY = picY + picH + Math.round(heroH * 0.115);
        ctx.fillStyle = pal.fg;
        ctx.font = `800 ${n <= 2 ? 23 : n === 3 ? 21 : 18.5}px "Inter", system-ui, sans-serif`;
        ctx.textAlign = 'center';
        ctx.fillText(String(p.web_name || p.name), x + colW / 2, nameY, colW - 22);

        // Crest Badge + CLUB · POS
        const subY = nameY + Math.round(heroH * 0.095);
        const subTxt = `${p.team_short || ''} · ${p.position || pos}`;
        ctx.font = `700 ${n >= 4 ? 14 : 15}px "Inter", system-ui, sans-serif`;
        const txtW = ctx.measureText(subTxt).width;
        const hasBadge = a?.badge && (a.badge.naturalWidth || a.badge.width) > 0;
        const badgeSz = 17;
        if (hasBadge) {
          const totalSubW = badgeSz + 6 + txtW;
          const bx = x + colW / 2 - totalSubW / 2;
          try { ctx.drawImage(a.badge, bx, subY - 13, badgeSz, badgeSz); } catch (_e) {}
          ctx.fillStyle = pal.muted;
          ctx.textAlign = 'left';
          ctx.fillText(subTxt, bx + badgeSz + 6, subY);
          ctx.textAlign = 'center';
        } else {
          ctx.fillStyle = pal.muted;
          ctx.fillText(subTxt, x + colW / 2, subY);
        }

        // Price & Ownership Chips
        const priceStr = p.price_tenths != null ? `£${(p.price_tenths / 10).toFixed(1)}m` : '—';
        const ownStr = p.selected_by_percent != null ? `${Number(p.selected_by_percent).toFixed(1)}%` : '—';
        const chipW = Math.min(92, Math.floor((colW - 32) / 2));
        const chipH = 30;
        const chipGap = 8;
        const chipY = heroY + heroH - chipH - 13;
        [priceStr, ownStr].forEach((chipTxt, ci) => {
          const cx = ci === 0
            ? x + colW / 2 - chipW - chipGap / 2
            : x + colW / 2 + chipGap / 2;
          roundRectPath(ctx, cx, chipY, chipW, chipH, 15);
          ctx.fillStyle = pal.pillBg;
          ctx.fill();
          ctx.lineWidth = 1.2;
          ctx.strokeStyle = pal.border;
          ctx.stroke();
          ctx.fillStyle = pal.fg;
          ctx.font = `700 ${n >= 4 ? 13 : 14}px "Inter", system-ui, sans-serif`;
          ctx.fillText(chipTxt, cx + chipW / 2, chipY + 20, chipW - 8);
        });
        ctx.textAlign = 'left';
      }

      curY += heroH + secGap + Math.round(extraGap * 0.4);

      // 3. Proportional Stat Bars Card (All metrics dynamically scaled to fit exact 2:3 height)
      const statsY = curY;
      drawCardSurface(padX, statsY, innerW, actualStatsBoxH, 16);

      const scaleFactor = Math.min(1, statRowH / 66);
      const lblFontPx = Math.max(12.5, Math.round(16 * (0.76 + 0.24 * scaleFactor)));
      const valFontPx = Math.max(14, Math.round((n <= 2 ? 21 : n === 3 ? 20 : 18) * (0.78 + 0.22 * scaleFactor)));
      const barH = Math.max(6, Math.round(8.5 * scaleFactor));
      const barPadX = padX + 20;
      const barInnerW = innerW - 40;
      const barColW = (barInnerW - gap * (n - 1)) / n;

      let ry = statsY + statsPadY;
      specs.forEach((m, rIdx) => {
        const res = activeEntries.map(e => m.evalMetric(e.agg));
        const valid = res.map(r => r.val).filter(v => v !== null);
        const bestVal = valid.length >= 2 ? (m.lowerBest ? Math.min(...valid) : Math.max(...valid)) : null;

        if (rIdx > 0) {
          ctx.strokeStyle = pal.divider;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(barPadX, ry);
          ctx.lineTo(padX + innerW - 20, ry);
          ctx.stroke();
        }

        if (n === 2) {
          const b0 = bestVal !== null && res[0].val !== null && Math.abs(res[0].val - bestVal) < 1e-6;
          const b1 = bestVal !== null && res[1].val !== null && Math.abs(res[1].val - bestVal) < 1e-6;
          const textBaseY = ry + Math.round(statRowH * 0.44);

          ctx.font = `${b0 ? '800' : '700'} ${valFontPx}px "Inter", system-ui, sans-serif`;
          ctx.fillStyle = b0 ? pal.slotText[0] : pal.fg;
          ctx.textAlign = 'left';
          ctx.fillText(res[0].text, barPadX, textBaseY);

          ctx.font = `700 ${lblFontPx}px "Inter", system-ui, sans-serif`;
          ctx.fillStyle = pal.muted;
          ctx.textAlign = 'center';
          ctx.fillText(m.label, W / 2, textBaseY - 1);

          ctx.font = `${b1 ? '800' : '700'} ${valFontPx}px "Inter", system-ui, sans-serif`;
          ctx.fillStyle = b1 ? pal.slotText[1] : pal.fg;
          ctx.textAlign = 'right';
          ctx.fillText(res[1].text, padX + innerW - 20, textBaseY);
        } else {
          const lblY = ry + Math.round(statRowH * 0.28);
          const valY = ry + Math.round(statRowH * 0.62);
          ctx.font = `700 ${lblFontPx}px "Inter", system-ui, sans-serif`;
          ctx.fillStyle = pal.muted;
          ctx.textAlign = 'center';
          ctx.fillText(m.label, W / 2, lblY);

          for (let i = 0; i < n; i++) {
            const xCenter = barPadX + i * (barColW + gap) + barColW / 2;
            const isBest = bestVal !== null && res[i].val !== null && Math.abs(res[i].val - bestVal) < 1e-6;
            ctx.fillStyle = isBest ? pal.slotText[i % pal.slotText.length] : pal.fg;
            ctx.font = `${isBest ? '800' : '700'} ${valFontPx}px "Inter", system-ui, sans-serif`;
            ctx.fillText(res[i].text, xCenter, valY, barColW - 8);
          }
        }
        ctx.textAlign = 'left';

        const barY = ry + statRowH - barH - Math.max(6, Math.round(statRowH * 0.12));
        const weights = res.map(r => (r.val !== null && r.val > 0 ? r.val : 0));
        const sumW = weights.reduce((a, b) => a + b, 0);

        ctx.save();
        roundRectPath(ctx, barPadX, barY, barInnerW, barH, barH / 2);
        ctx.fillStyle = pal.trackBg;
        ctx.fill();
        ctx.clip();

        if (sumW > 0) {
          let bx = barPadX;
          const activeSegs = weights.filter(w => w > 0).length;
          const totalGap = Math.max(0, activeSegs - 1) * 3;
          const availW = barInnerW - totalGap;
          weights.forEach((w, i) => {
            if (w <= 0) return;
            const sw = (w / sumW) * availW;
            ctx.fillStyle = pal.slotBar[i % pal.slotBar.length];
            ctx.fillRect(bx, barY, sw, barH);
            bx += sw + 3;
          });
        }
        ctx.restore();
        ry += statRowH;
      });

      curY = statsY + actualStatsBoxH + secGap + Math.round(extraGap * 0.5);

      // 4. Points by Gameweek Chart Panel (Auto-fit multi-player bars + positive/negative points + legend)
      const gwY = curY;
      drawCardSurface(padX, gwY, innerW, gwBlockH, 16);

      const allGwsSet = new Set();
      activeEntries.forEach(e => e.agg.gwSeries.forEach(pt => allGwsSet.add(pt.gw)));
      const gws = [...allGwsSet].sort((a, b) => a - b);
      const ptMap = activeEntries.map(e => new Map(e.agg.gwSeries.map(pt => [pt.gw, pt.pts])));
      const periodTotals = activeEntries.map((_, idx) => gws.reduce((s, g) => s + (ptMap[idx].get(g) || 0), 0));

      const gwRangeTxt = gws.length ? ` · GW ${gws[0]}–${gws[gws.length - 1]}` : '';
      ctx.fillStyle = pal.fg;
      ctx.font = '800 18px "Inter", system-ui, sans-serif';
      const gwHeadLeft = 'Points by Gameweek';
      ctx.fillText(gwHeadLeft, padX + 20, gwY + 30);
      const gwTitleW = ctx.measureText(gwHeadLeft).width;
      ctx.fillStyle = pal.muted;
      ctx.font = '600 15px "Inter", system-ui, sans-serif';
      ctx.fillText(`${timeframeLabel}${gwRangeTxt}`, padX + 20 + gwTitleW + 10, gwY + 29);

      // Legend Row
      const legY = gwY + 54;
      ctx.fillStyle = pal.muted;
      ctx.font = '600 13.5px "Inter", system-ui, sans-serif';
      ctx.fillText('Total', padX + 20, legY);

      ctx.font = '700 14px "Inter", system-ui, sans-serif';
      const legItems = activeEntries.map((e, idx) => {
        const nm = String(e.player.web_name || e.player.name).slice(0, n >= 4 ? 12 : 16);
        const tot = `${periodTotals[idx]} pts`;
        const wNm = ctx.measureText(nm + ' ').width;
        const wTot = ctx.measureText(tot).width;
        return { nm, tot, col: pal.slotBar[idx % pal.slotBar.length], w: 14 + wNm + wTot };
      });
      const legGap = n >= 4 ? 14 : 20;
      const totalLegW = legItems.reduce((s, it) => s + it.w, 0) + legGap * Math.max(0, legItems.length - 1);
      let lx = Math.max(padX + 86, padX + innerW - 20 - totalLegW);
      if (lx + totalLegW > padX + innerW - 18) lx = padX + innerW - 18 - totalLegW;
      legItems.forEach((it) => {
        ctx.fillStyle = it.col;
        ctx.beginPath();
        ctx.arc(lx + 5, legY - 4, 4.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = pal.fgSoft;
        ctx.font = '700 14px "Inter", system-ui, sans-serif';
        ctx.fillText(it.nm, lx + 14, legY);
        const nmW = ctx.measureText(it.nm + ' ').width;
        ctx.fillStyle = pal.fg;
        ctx.font = '800 14px "Inter", system-ui, sans-serif';
        ctx.fillText(it.tot, lx + 14 + nmW, legY);
        lx += it.w + legGap;
      });

      // Plot Area
      if (gws.length) {
        const plotX = padX + 22;
        const plotY = gwY + 74;
        const plotW = innerW - 44;
        const plotH = gwBlockH - 112;
        const allVals = gws.flatMap(g => ptMap.map(mp => mp.get(g) || 0));
        const maxPos = Math.max(4, ...allVals);
        const minNeg = Math.min(0, ...allVals);
        const span = Math.max(1, maxPos - minNeg);
        const zeroY = plotY + (maxPos / span) * plotH;

        // Subtle gridlines & zero axis
        ctx.strokeStyle = pal.gridLine;
        ctx.lineWidth = 1;
        [0.25, 0.55].forEach((f) => {
          const gy = plotY + Math.round((zeroY - plotY) * f);
          ctx.beginPath();
          ctx.moveTo(plotX, gy);
          ctx.lineTo(plotX + plotW, gy);
          ctx.stroke();
        });
        ctx.strokeStyle = pal.zeroLine;
        ctx.lineWidth = 1.25;
        ctx.beginPath();
        ctx.moveTo(plotX, zeroY);
        ctx.lineTo(plotX + plotW, zeroY);
        ctx.stroke();

        const slotW = plotW / gws.length;
        const barGap = Math.max(2, Math.min(4, slotW * 0.06));
        const barW = Math.max(4, Math.min(18, (slotW * 0.72 - barGap * (n - 1)) / n));
        const groupW = n * barW + (n - 1) * barGap;
        const peakThreshold = Math.max(8, Math.round(maxPos * 0.68));
        const axisStep = gws.length > 22 ? 2 : 1;

        gws.forEach((g, gi) => {
          const slotLeft = plotX + gi * slotW;
          const groupLeft = slotLeft + (slotW - groupW) / 2;
          let colBestVal = -Infinity;
          let colBestX = slotLeft + slotW / 2;
          let colBestTopY = zeroY;
          let colNegVal = 0;
          let colNegX = slotLeft + slotW / 2;
          let colNegBotY = zeroY;

          for (let i = 0; i < n; i++) {
            const v = ptMap[i].get(g) || 0;
            const bx = groupLeft + i * (barW + barGap);
            const col = pal.slotBar[i % pal.slotBar.length];
            ctx.fillStyle = col;

            if (v >= 0) {
              const bh = Math.max(v > 0 ? 4 : 2, (v / span) * plotH);
              const by = zeroY - bh;
              ctx.save();
              roundRectPath(ctx, bx, by, barW, bh, Math.min(4, barW / 2));
              ctx.fill();
              ctx.restore();
              if (v > colBestVal) {
                colBestVal = v;
                colBestX = bx + barW / 2;
                colBestTopY = by;
              }
            } else {
              const bh = Math.max(4, (Math.abs(v) / span) * plotH);
              ctx.save();
              roundRectPath(ctx, bx, zeroY, barW, bh, Math.min(4, barW / 2));
              ctx.fill();
              ctx.restore();
              if (v < colNegVal) {
                colNegVal = v;
                colNegX = bx + barW / 2;
                colNegBotY = zeroY + bh;
              }
            }
          }

          // Clean peak labels above high bars & negative bars
          ctx.font = '800 11px "Inter", system-ui, sans-serif';
          ctx.textAlign = 'center';
          if (colBestVal >= peakThreshold) {
            ctx.fillStyle = pal.fg;
            ctx.fillText(String(colBestVal), colBestX, Math.max(gwY + 68, colBestTopY - 5));
          }
          if (colNegVal < 0) {
            ctx.fillStyle = pal.fgSoft;
            ctx.fillText(String(colNegVal), colNegX, Math.min(gwY + gwBlockH - 22, colNegBotY + 12));
          }

          // Bottom GW axis labels
          if (gi % axisStep === 0) {
            ctx.fillStyle = pal.muted;
            ctx.font = `700 ${gws.length > 16 ? 10.5 : 12}px "Inter", system-ui, sans-serif`;
            ctx.fillText(`GW ${g}`, slotLeft + slotW / 2, gwY + gwBlockH - 12);
          }
        });
        ctx.textAlign = 'left';
      } else {
        ctx.fillStyle = pal.muted;
        ctx.font = '600 15px "Inter", system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Gameweek points breakdown loading or unavailable', W / 2, gwY + gwBlockH * 0.62);
        ctx.textAlign = 'left';
      }

      curY = gwY + gwBlockH + secGap + Math.round(extraGap * 0.4);

      // 5. Next 5 Gameweeks · VORTEX FDR & Model xPts Panel (Canonical FDR colors + Model xP inside each box)
      const fxY = curY;
      drawCardSurface(padX, fxY, innerW, fxBlockH, 16);

      ctx.fillStyle = pal.fg;
      ctx.font = '800 17.5px "Inter", system-ui, sans-serif';
      ctx.fillText('NEXT 5 GAMEWEEKS · VORTEX FDR & MODEL xPts', padX + 20, fxY + 29);

      ctx.fillStyle = pal.muted;
      ctx.font = '700 13px "Inter", system-ui, sans-serif';
      ctx.textAlign = 'right';
      ctx.fillText('Official VORTEX FDR', padX + innerW - 20, fxY + 29);
      ctx.textAlign = 'left';

      const bestXp5 = Math.max(-Infinity, ...activeEntries.map(e => e.agg.total_xp5 ?? -Infinity));
      let fy = fxY + fxHeaderH;
      const chipH = Math.min(42, Math.max(36, fxRowH - 10));
      const chipYOff = Math.round((fxRowH - chipH) / 2);

      for (let i = 0; i < n; i++) {
        const entry = activeEntries[i];
        const p = entry.player;
        const a = assets[i];
        const fxList = entry.agg.upcoming.slice(0, 5);
        const accent = pal.slotBar[i % pal.slotBar.length];
        const midY = fy + Math.round(fxRowH / 2);

        if (i > 0) {
          ctx.strokeStyle = pal.divider;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(padX + 20, fy);
          ctx.lineTo(padX + innerW - 20, fy);
          ctx.stroke();
        }

        // Player dot + mini portrait + name
        ctx.fillStyle = accent;
        ctx.beginPath();
        ctx.arc(padX + 25, midY, 5, 0, Math.PI * 2);
        ctx.fill();

        if (a?.pic) {
          ctx.save();
          roundRectPath(ctx, padX + 38, midY - 16, 28, 32, 6);
          ctx.clip();
          drawImageCover(ctx, a.pic, padX + 38, midY - 16, 28, 32);
          ctx.restore();
        }
        ctx.fillStyle = pal.fg;
        ctx.font = '800 16px "Inter", system-ui, sans-serif';
        ctx.fillText(String(p.web_name || p.name), padX + 75, midY + 5, 134);

        // 5 Canonical VORTEX FDR Boxes WITH Model xP inside
        const chipsStart = padX + 220;
        const xpColW = 108;
        const chipsTotalW = W - padX - 20 - xpColW - chipsStart;
        const chipGap = 8;
        const chipW = (chipsTotalW - chipGap * 4) / 5;

        for (let fi = 0; fi < 5; fi++) {
          const fx = fxList[fi];
          const cx = chipsStart + fi * (chipW + chipGap);
          const cy = fy + chipYOff;
          const col = fdrCanvasColors(fx?.fdr);
          roundRectPath(ctx, cx, cy, chipW, chipH, 8);
          ctx.fillStyle = col.bg;
          ctx.fill();

          ctx.fillStyle = col.fg;
          ctx.textAlign = 'center';
          ctx.font = '800 13.5px "Inter", system-ui, sans-serif';
          ctx.fillText(fx ? fx.oppShortLabel : '—', cx + chipW / 2, cy + Math.round(chipH * 0.44), chipW - 10);
          if (fx) {
            ctx.font = '700 11.5px "Inter", system-ui, sans-serif';
            const xpBoxTxt = fx.xpts !== null ? `${fx.xpts.toFixed(1)} xP` : `GW ${fx.gw}`;
            ctx.fillText(xpBoxTxt, cx + chipW / 2, cy + Math.round(chipH * 0.82), chipW - 10);
          }
        }

        // Right-aligned 5-GW Model xPts Total
        const xpVal = entry.agg.total_xp5;
        const isXpBest = bestXp5 > -Infinity && xpVal !== null && Math.abs(xpVal - bestXp5) < 1e-6 && n >= 2;
        ctx.fillStyle = isXpBest ? pal.winFg : pal.fg;
        ctx.font = '800 17px "Inter", system-ui, sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(xpVal !== null ? `${xpVal.toFixed(1)} xPts` : '—', padX + innerW - 20, midY + 6);
        ctx.textAlign = 'left';
        fy += fxRowH;
      }

      // 6. Branded Footer with HD Logo
      const footY = H - Math.round(footerH * 0.56);
      const footLogoSz = 34;
      let footLogoW = 0;
      if (logoIconImg && (logoIconImg.naturalWidth || logoIconImg.width) > 0) {
        const iw = logoIconImg.naturalWidth || logoIconImg.width;
        const ih = logoIconImg.naturalHeight || logoIconImg.height;
        footLogoW = iw > ih * 1.4 ? Math.min(110, Math.round((iw / ih) * footLogoSz)) : footLogoSz;
      }
      if (footLogoW > 0) {
        const footStartX = Math.round(W / 2 - footLogoW / 2);
        try { ctx.drawImage(logoIconImg, footStartX, footY - footLogoSz / 2 - 2, footLogoW, footLogoSz); } catch (_e) {}
      } else {
        ctx.fillStyle = pal.muted;
        ctx.font = '700 15px "Inter", system-ui, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Live Official Premier League Intelligence', Math.round(W / 2), footY + 4);
      }

      return new Promise((resolve) => {
        const fallbackFromDataUrl = () => {
          try {
            const dataUrl = canvas.toDataURL('image/png');
            const parts = dataUrl.split(',');
            if (parts.length < 2) return resolve(null);
            const bin = atob(parts[1]);
            const bytes = new Uint8Array(bin.length);
            for (let k = 0; k < bin.length; k++) bytes[k] = bin.charCodeAt(k);
            resolve({ blob: new Blob([bytes], { type: 'image/png' }), width: W, height: H });
          } catch (_e) {
            resolve(null);
          }
        };
        if (typeof canvas.toBlob === 'function') {
          try {
            canvas.toBlob((b) => {
              if (b && b.size > 0) resolve({ blob: b, width: W, height: H });
              else fallbackFromDataUrl();
            }, 'image/png');
          } catch (_e) {
            fallbackFromDataUrl();
          }
        } else {
          fallbackFromDataUrl();
        }
      });
    }

    function openUnifiedCompareModal(id, context = 'auto', seedPlayer = null) {
      cleanupLegacyModals();
      const seed = resolveUnifiedPlayer(id, context, seedPlayer);
      if (!seed) return;
      const pos = seed.position || 'MID';

      // Initial active slots: starts with [seed.id]; expanding adds up to 4 players
      let slots = [+seed.id];
      let timeframe = 'season';
      let mode = 'totals';
      let tab = 'overview';
      let tfMenuOpen = false;
      let customKeys = loadCustomCompareMetrics();
      let selectedGw = null;
      const profileMap = new Map();
      const loadingIds = new Set();

      const { card } = mountOverlay('vxPlayerCompareOverlay', 'is-compare', 'vx-umodal-card--compare');

      const loadMissingProfiles = () => {
        slots.forEach(sid => {
          if (!sid || profileMap.has(sid) || loadingIds.has(sid)) return;
          const mem = localProfileCache.get(sid)?.data || _getMP()?.profileCache?.[sid]?.data;
          if (mem) {
            profileMap.set(sid, mem);
            return;
          }
          loadingIds.add(sid);
          fetchProfileData(sid).then(d => {
            loadingIds.delete(sid);
            if (d) profileMap.set(sid, d);
            if (document.getElementById('vxPlayerCompareOverlay')) render();
          });
        });
      };

      const openPlayerPicker = (targetIdx) => {
        const { card: subCard } = mountOverlay('vxCmpSubOverlay', 'is-sub', 'vx-cmp-subcard');
        let searchQ = '';
        let sortKey = 'total_points';

        const renderPicker = () => {
          const allPos = getAllKnownPlayers().filter(x => x.position === pos);
          const chosenSet = new Set(slots.filter((_, i) => i !== targetIdx));
          const q = searchQ.trim().toLowerCase();
          const filtered = allPos
            .filter(cand => !q
              || (cand.name || '').toLowerCase().includes(q)
              || (cand.web_name || '').toLowerCase().includes(q)
              || (cand.team_short || '').toLowerCase().includes(q)
              || (cand.team || '').toLowerCase().includes(q))
            .sort((a, b) => {
              if (sortKey === 'price') return (b.price_tenths || 0) - (a.price_tenths || 0);
              if (sortKey === 'form') return (nVal(b.form) || 0) - (nVal(a.form) || 0);
              return (nVal(b.total_points) || 0) - (nVal(a.total_points) || 0) || (nVal(b.selected_by_percent) || 0) - (nVal(a.selected_by_percent) || 0);
            })
            .slice(0, 45);

          subCard.innerHTML = `
            <div class="vx-umodal-head">
              <div class="vx-umodal-brand">
                <h2 class="vx-umodal-title">${targetIdx >= slots.length ? 'Add Player to Compare' : 'Choose Player'} <span class="vx-price-dot">•</span> ${vxEsc(pos)}</h2>
              </div>
              <div class="vx-umodal-head-right">
                <button type="button" class="vx-umodal-close" data-vx-close-sub aria-label="Close picker" title="Close (Esc)">×</button>
              </div>
            </div>
            <div class="vx-cmp-subbody">
              <input type="search" class="vx-cmp-searchbar" id="vxCmpPickSearch" value="${vxEsc(searchQ)}" placeholder="Search ${allPos.length} ${vxEsc(pos)} players by name or club...">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
                <span class="tiny">${allPos.length ? `${filtered.length} shown (${pos} only)` : 'Loading players…'}</span>
                <div class="vx-cmp-seg">
                  <button type="button" class="${sortKey === 'total_points' ? 'is-on' : ''}" data-vx-sort="total_points">Points</button>
                  <button type="button" class="${sortKey === 'price' ? 'is-on' : ''}" data-vx-sort="price">Price</button>
                  <button type="button" class="${sortKey === 'form' ? 'is-on' : ''}" data-vx-sort="form">Form</button>
                </div>
              </div>
              <div class="vx-cmp-picklist">
                ${filtered.map(m => {
                  const mc = getPortraitCandidates(m);
                  const already = chosenSet.has(+m.id);
                  return `<button type="button" class="vx-cmp-pickrow" data-vx-pick-id="${+m.id}" ${already ? 'disabled' : ''}>
                    <img src="${vxEsc(mc[0])}" data-vx-fallbacks="${vxEsc(JSON.stringify(mc))}" alt="">
                    <div class="vx-cmp-pickrow-info">
                      <b>${vxStatusHtml(m)}${vxEsc(m.web_name || m.name)}${already ? ' (Selected)' : ''}</b>
                      <small>${vxEsc(m.team_short || '')} · ${vxEsc(vxMoney(m.price_tenths))} · ${m.selected_by_percent != null ? m.selected_by_percent.toFixed(1) + '%' : '—'}</small>
                    </div>
                    <div class="vx-cmp-pickrow-stat">${m.total_points != null ? Math.round(m.total_points) + ' pts' : '—'}</div>
                  </button>`;
                }).join('') || '<p class="tiny" style="text-align:center;margin:18px 0">No matching players found.</p>'}
              </div>
            </div>
          `;
          wireImageFallbacks(subCard);
          subCard.querySelector('[data-vx-close-sub]')?.addEventListener('click', () => closeOverlayById('vxCmpSubOverlay'));
          const inp = subCard.querySelector('#vxCmpPickSearch');
          inp?.addEventListener('input', () => {
            const cur = inp.selectionStart;
            searchQ = inp.value;
            renderPicker();
            const again = subCard.querySelector('#vxCmpPickSearch');
            if (again) {
              again.focus();
              try { again.setSelectionRange(cur, cur); } catch (_e) {}
            }
          });
          subCard.querySelectorAll('[data-vx-sort]').forEach(b => {
            b.addEventListener('click', () => {
              sortKey = b.dataset.vxSort;
              renderPicker();
            });
          });
          subCard.querySelectorAll('[data-vx-pick-id]').forEach(b => {
            b.addEventListener('click', () => {
              const pid = +b.dataset.vxPickId;
              if (!pid) return;
              if (targetIdx >= slots.length && slots.length < 4) slots.push(pid);
              else slots[targetIdx] = pid;
              closeOverlayById('vxCmpSubOverlay');
              loadMissingProfiles();
              render();
            });
          });
        };

        renderPicker();
        subCard.querySelector('#vxCmpPickSearch')?.focus({ preventScroll: true });
      };

      const openCustomEditor = () => {
        const { card: subCard } = mountOverlay('vxCmpSubOverlay', 'is-sub', 'vx-cmp-subcard');
        const allDefs = Object.values(CMP_METRIC_DEFS);

        const renderCustom = () => {
          subCard.innerHTML = `
            <div class="vx-umodal-head">
              <div class="vx-umodal-brand">
                <h2 class="vx-umodal-title">Customize Metrics <span class="vx-price-dot">•</span> ${customKeys.length} selected</h2>
              </div>
              <div class="vx-umodal-head-right">
                <button type="button" class="vx-umodal-close" data-vx-close-sub aria-label="Close metric editor" title="Close (Esc)">×</button>
              </div>
            </div>
            <div class="vx-cmp-subbody">
              <div class="vx-cmp-customgrid">
                ${allDefs.map(def => {
                  const checked = customKeys.includes(def.key);
                  return `<label class="vx-cmp-checkitem">
                    <input type="checkbox" value="${vxEsc(def.key)}" ${checked ? 'checked' : ''}>
                    <span>${vxEsc(def.label)}</span>
                  </label>`;
                }).join('')}
              </div>
              <div class="vx-cmp-shotactions">
                <button type="button" class="vx-cmp-exportbtn is-ghost" id="vxCmpCustomReset">Reset Preset</button>
                <button type="button" class="vx-cmp-exportbtn is-share" id="vxCmpCustomDone">Apply & View Custom</button>
              </div>
            </div>
          `;
          subCard.querySelector('[data-vx-close-sub]')?.addEventListener('click', () => closeOverlayById('vxCmpSubOverlay'));
          subCard.querySelectorAll('input[type="checkbox"]').forEach(cb => {
            cb.addEventListener('change', () => {
              const k = cb.value;
              if (cb.checked) {
                if (!customKeys.includes(k)) customKeys.push(k);
              } else if (customKeys.length > 1) {
                customKeys = customKeys.filter(x => x !== k);
              } else {
                cb.checked = true;
              }
              saveCustomCompareMetrics(customKeys);
              tab = 'custom';
              renderCustom();
              render();
            });
          });
          subCard.querySelector('#vxCmpCustomReset')?.addEventListener('click', () => {
            customKeys = [...CMP_DEFAULT_CUSTOM];
            saveCustomCompareMetrics(customKeys);
            tab = 'custom';
            renderCustom();
            render();
          });
          subCard.querySelector('#vxCmpCustomDone')?.addEventListener('click', () => {
            tab = 'custom';
            closeOverlayById('vxCmpSubOverlay');
            render();
          });
        };
        renderCustom();
      };

      const openSnapshotPreview = async (activeEntries, specs, timeframeLabel) => {
        const camBtn = card.querySelector('#vxCmpCamBtn');
        if (camBtn) camBtn.disabled = true;
        let posterTheme = resolveCompareTheme(null);
        let currentBlob = null;
        let currentObjUrl = null;

        try {
          const first = await renderComparePosterBlob(activeEntries, pos, { mode, tab, timeframeLabel, specs, theme: posterTheme });
          if (!first?.blob) throw new Error('Snapshot failed');
          currentBlob = first.blob;
          currentObjUrl = URL.createObjectURL(first.blob);

          const { bd, card: shotCard } = mountOverlay('vxCmpShotOverlay', 'is-sub', 'vx-cmp-subcard is-shot');
          bd._vxCleanup = () => {
            if (currentObjUrl) {
              try { URL.revokeObjectURL(currentObjUrl); } catch (_e) {}
              currentObjUrl = null;
            }
          };

          const fname = `FPL-VORTEX-Compare-${activeEntries.map(e => e.player.web_name || e.player.name).join('-vs-').replace(/[^a-z0-9-]+/gi, '_')}.png`;

          const drawShotModal = (width, height) => {
            shotCard.innerHTML = `
              <div class="vx-umodal-head">
                <div class="vx-umodal-brand">
                  <img class="vx-umodal-logo" src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX">
                  <div>
                    <h2 class="vx-umodal-title">2:3 Export Preview <span class="vx-price-dot">•</span> ${width}×${height}</h2>
                  </div>
                </div>
                <div class="vx-umodal-head-right">
                  <div class="vx-cmp-seg vx-cmp-shot-themes" role="group" aria-label="Poster background theme">
                    <button type="button" class="${posterTheme === 'dark' ? 'is-on' : ''}" data-vx-shot-theme="dark">Dark</button>
                    <button type="button" class="${posterTheme === 'light' ? 'is-on' : ''}" data-vx-shot-theme="light">Light</button>
                  </div>
                  <button type="button" class="vx-umodal-close" data-vx-close-shot aria-label="Close snapshot preview" title="Close (Esc)">×</button>
                </div>
              </div>
              <div class="vx-cmp-subbody">
                <div class="vx-cmp-shotframe ${posterTheme === 'light' ? 'is-light-poster' : 'is-dark-poster'}">
                  <img src="${currentObjUrl}" alt="Player comparison 2:3 full-page snapshot">
                </div>
                <div class="vx-cmp-shotactions">
                  <button type="button" class="vx-cmp-exportbtn" id="vxCmpShotDownload">↓ Download 2:3 PNG</button>
                  <button type="button" class="vx-cmp-exportbtn is-share" id="vxCmpShotShare">↗ Share Image</button>
                </div>
              </div>
            `;
            shotCard.querySelector('[data-vx-close-shot]')?.addEventListener('click', () => closeOverlayById('vxCmpShotOverlay'));
            shotCard.querySelectorAll('[data-vx-shot-theme]').forEach(tbtn => {
              tbtn.addEventListener('click', async () => {
                const nextTheme = tbtn.dataset.vxShotTheme;
                if (nextTheme === posterTheme) return;
                posterTheme = nextTheme;
                shotCard.querySelectorAll('[data-vx-shot-theme]').forEach(b => { b.disabled = true; });
                const nextRes = await renderComparePosterBlob(activeEntries, pos, { mode, tab, timeframeLabel, specs, theme: posterTheme });
                if (nextRes?.blob) {
                  if (currentObjUrl) {
                    try { URL.revokeObjectURL(currentObjUrl); } catch (_e) {}
                  }
                  currentBlob = nextRes.blob;
                  currentObjUrl = URL.createObjectURL(nextRes.blob);
                  drawShotModal(nextRes.width, nextRes.height);
                } else {
                  shotCard.querySelectorAll('[data-vx-shot-theme]').forEach(b => { b.disabled = false; });
                }
              });
            });
            shotCard.querySelector('#vxCmpShotDownload')?.addEventListener('click', () => {
              const a = document.createElement('a');
              a.href = currentObjUrl;
              a.download = fname;
              document.body.appendChild(a);
              a.click();
              a.remove();
              if (typeof window.toast === 'function') window.toast('2:3 PNG saved');
            });
            shotCard.querySelector('#vxCmpShotShare')?.addEventListener('click', async () => {
              try {
                if (navigator.canShare && typeof File !== 'undefined' && currentBlob) {
                  const file = new File([currentBlob], fname, { type: 'image/png' });
                  if (navigator.canShare({ files: [file] })) {
                    await navigator.share({ title: `FPL VORTEX ${pos} Comparison`, files: [file] });
                    return;
                  }
                }
              } catch (err) {
                if (err && err.name === 'AbortError') return;
              }
              const a = document.createElement('a');
              a.href = currentObjUrl;
              a.download = fname;
              document.body.appendChild(a);
              a.click();
              a.remove();
              if (typeof window.toast === 'function') window.toast('2:3 PNG downloaded — ready to share');
            });
          };

          drawShotModal(first.width, first.height);
        } catch (err) {
          console.warn('Compare snapshot failed:', err);
          if (typeof window.toast === 'function') window.toast('Snapshot unavailable right now');
        } finally {
          if (camBtn) camBtn.disabled = false;
        }
      };

      const render = () => {
        const allPos = getAllKnownPlayers().filter(x => x.position === pos);
        const byId = new Map(allPos.map(x => [+x.id, x]));
        const slotPlayers = slots.map(sid => resolveUnifiedPlayer(sid, context, byId.get(sid)) || byId.get(sid)).filter(Boolean);
        const maxGw = getCompareMaxGw(slotPlayers, profileMap);
        const tfLabel = getCompareTimeframeLabel(timeframe, maxGw);
        const activeEntries = slotPlayers.map((p, idx) => ({
          idx,
          player: p,
          accent: CMP_SLOT_COLORS[idx % CMP_SLOT_COLORS.length],
          prof: profileMap.get(+p.id) || null,
          agg: buildCompareAgg(p, profileMap.get(+p.id) || null, timeframe, maxGw, context),
        }));

        const n = activeEntries.length;
        const headerCols = n < 2 ? 2 : n;
        const specs = getCompareMetricSpecs(pos, mode, tab, customKeys);

        // Hero Cards (Auto-fits 2, 3, or 4 players; or 1 player + Choose Slot)
        const heroCardsHtml = activeEntries.map((entry, idx) => {
          const p = entry.player;
          const cands = getPortraitCandidates(p);
          const status = getStatusTag(p);
          const canRemove = n > 1;
          return `<div class="vx-cmp-herocard is-slot-${idx}">
            <span class="vx-cmp-slotdot" aria-hidden="true"></span>
            ${canRemove ? `<button type="button" class="vx-cmp-slotremove" data-vx-cmp-rem="${idx}" title="Remove player" aria-label="Remove ${vxEsc(p.name)}">×</button>` : ''}
            <img class="vx-cmp-pic" src="${vxEsc(cands[0])}" data-vx-fallbacks="${vxEsc(JSON.stringify(cands))}" alt="${vxEsc(p.name)}">
            <div class="vx-cmp-heroname">
              <span>${vxEsc(p.web_name || p.name)}</span>
              ${status ? `<i class="vx-cmp-flagdot ${status.out ? 'is-out' : ''}" title="${vxEsc(status.text)}">!</i>` : ''}
            </div>
            <div class="vx-cmp-herosub">
              <img src="${vxEsc(getBadgeUrl(p))}" alt="">
              <span>${vxEsc(p.team_short || '')} · ${vxEsc(p.position || pos)}</span>
            </div>
            <div class="vx-cmp-herochips">
              <span class="vx-cmp-herochip">${vxEsc(vxMoney(p.price_tenths))}</span>
              <span class="vx-cmp-herochip">${p.selected_by_percent != null ? p.selected_by_percent.toFixed(1) + '%' : '—'}</span>
            </div>
            <button type="button" class="vx-cmp-changebtn" data-vx-cmp-change="${idx}">Change</button>
          </div>`;
        }).join('');

        const emptyChooseHtml = n < 2
          ? `<button type="button" class="vx-cmp-emptycard" data-vx-cmp-addslot="1">
              <span class="vx-cmp-emptyplus">+</span>
              <b>Choose a player</b>
              <small>Select a ${vxEsc(POS_FULL[pos] || pos)} to compare</small>
            </button>`
          : '';

        const swapSeamsHtml = n >= 2
          ? `<div class="vx-cmp-swapbar" style="--vx-cmp-cols:${headerCols}">
              ${activeEntries.map((_, idx) => idx < n - 1
                ? `<div class="vx-cmp-swapseam"><button type="button" class="vx-cmp-swapbtn" data-vx-cmp-swap="${idx}" title="Swap player order" aria-label="Swap positions ${idx + 1} and ${idx + 2}">⇄</button></div>`
                : `<div class="vx-cmp-swapseam"></div>`).join('')}
            </div>`
          : '';

        // Compare With Quick-Pick (when only 1 player active)
        const p0 = activeEntries[0]?.player;
        const p0Price = p0?.price_tenths ?? 60;
        const suggestions = n < 2
          ? allPos
            .filter(cand => +cand.id !== +p0?.id)
            .sort((a, b) => Math.abs((a.price_tenths ?? 60) - p0Price) - Math.abs((b.price_tenths ?? 60) - p0Price)
              || (nVal(b.total_points) || 0) - (nVal(a.total_points) || 0))
            .slice(0, 8)
          : [];

        const quickPickHtml = n < 2 ? `
          <div class="vx-cmp-suggest">
            <div class="vx-cmp-suggest-head">
              <div>
                <h4>Compare With</h4>
                <small>Similar price ${vxEsc(pos)}s</small>
              </div>
              <button type="button" class="vx-cmp-headbtn" data-vx-cmp-addslot="1">⌕ Search all ${vxEsc(pos)}s</button>
            </div>
            <div class="vx-cmp-suggest-list">
              ${suggestions.map(s => {
                const sc = getPortraitCandidates(s);
                return `<button type="button" class="vx-cmp-suggest-item" data-vx-cmp-quick="${+s.id}">
                  <img class="vx-cmp-sugpic" src="${vxEsc(sc[0])}" data-vx-fallbacks="${vxEsc(JSON.stringify(sc))}" alt="">
                  <div class="vx-cmp-suggest-meta">
                    <b>${vxEsc(s.web_name || s.name)}</b>
                    <small>${vxEsc(s.team_short || '')} · ${vxEsc(vxMoney(s.price_tenths))} · ${s.selected_by_percent != null ? s.selected_by_percent.toFixed(1) + '%' : '—'}</small>
                  </div>
                  <span class="vx-cmp-suggest-pts">${s.total_points != null ? Math.round(s.total_points) + ' pts' : '—'}</span>
                </button>`;
              }).join('') || '<p class="tiny" style="padding:14px;margin:0">Loading players…</p>'}
            </div>
          </div>
        ` : '';

        // Visual Stat Bar Comparison Rows (for >= 2 players)
        const statRowsHtml = n >= 2 ? specs.map(m => {
          const evaluated = activeEntries.map(e => m.evalMetric(e.agg));
          const valid = evaluated.map(r => r.val).filter(v => v !== null);
          const best = valid.length >= 2 ? (m.lowerBest ? Math.min(...valid) : Math.max(...valid)) : null;

          const headHtml = n === 2
            ? `<div class="vx-cmp-stathead-2">
                ${evaluated.map((r, idx) => {
                  const isBest = best !== null && r.val !== null && Math.abs(r.val - best) < 1e-6;
                  return `<span class="vx-cmp-statval ${isBest ? 'is-best' : ''}">
                    ${idx === 0 ? `<i class="vx-cmp-valdot" style="background:${CMP_SLOT_COLORS[0]}"></i>` : ''}
                    ${vxEsc(r.text)}
                    ${idx === 1 ? `<i class="vx-cmp-valdot" style="background:${CMP_SLOT_COLORS[1]}"></i>` : ''}
                  </span>`;
                }).join(`<span class="vx-cmp-statlbl">${vxEsc(m.label)}</span>`)}
              </div>`
            : `<div class="vx-cmp-stathead-n">
                <div class="vx-cmp-statlbl">${vxEsc(m.label)}</div>
                <div class="vx-cmp-statvals-n" style="--vx-cmp-cols:${n}">
                  ${evaluated.map((r, idx) => {
                    const isBest = best !== null && r.val !== null && Math.abs(r.val - best) < 1e-6;
                    return `<span class="vx-cmp-statval ${isBest ? 'is-best' : ''}">
                      <i class="vx-cmp-valdot" style="background:${CMP_SLOT_COLORS[idx % CMP_SLOT_COLORS.length]}"></i>
                      ${vxEsc(r.text)}
                    </span>`;
                  }).join('')}
                </div>
              </div>`;

          const weights = evaluated.map(r => (r.val !== null && r.val > 0 ? r.val : 0));
          const totalW = weights.reduce((a, b) => a + b, 0);
          const barHtml = totalW > 0
            ? weights.map((w, idx) => (w > 0
              ? `<span class="vx-cmp-segbar" style="flex-grow:${w};background:${CMP_SLOT_COLORS[idx % CMP_SLOT_COLORS.length]}"></span>`
              : '')).join('')
            : `<span class="vx-cmp-segbar is-muted" style="flex-grow:1"></span>`;

          return `<div class="vx-cmp-statrow">
            ${headHtml}
            <div class="vx-cmp-track" aria-hidden="true">${barHtml}</div>
          </div>`;
        }).join('') : '';

        // Points by Gameweek Chart (for >= 2 players)
        let gwChartHtml = '';
        if (n >= 2) {
          const allGwsSet = new Set();
          activeEntries.forEach(e => e.agg.gwSeries.forEach(pt => allGwsSet.add(pt.gw)));
          const gws = [...allGwsSet].sort((a, b) => a - b);
          const isLoadingAny = activeEntries.some(e => loadingIds.has(+e.player.id));
          const ptMap = activeEntries.map(e => new Map(e.agg.gwSeries.map(pt => [pt.gw, pt.pts])));
          const maxGwPts = Math.max(1, ...gws.flatMap(g => ptMap.map(mp => Math.abs(mp.get(g) || 0))));
          const periodTotals = activeEntries.map((_, idx) => gws.reduce((s, g) => s + (ptMap[idx].get(g) || 0), 0));
          const activeGw = selectedGw && gws.includes(selectedGw) ? selectedGw : (gws[gws.length - 1] || null);

          gwChartHtml = `
            <div class="vx-cmp-panel">
              <div class="vx-cmp-panelhead">
                <h4>Points by Gameweek <span class="tiny">(${vxEsc(tfLabel)})</span></h4>
                <div class="vx-cmp-legend">
                  ${activeEntries.map((e, idx) => `
                    <span class="vx-cmp-legpill">
                      <i class="vx-cmp-valdot" style="background:${e.accent}"></i>
                      <span>${vxEsc(e.player.web_name || e.player.name)}</span>
                      <b>${periodTotals[idx]} pts</b>
                    </span>
                  `).join('')}
                </div>
              </div>
              ${gws.length ? `
                <div class="vx-cmp-gwchart">
                  <div class="vx-cmp-gwgrid">
                    ${gws.map(g => {
                      const vals = ptMap.map(mp => mp.get(g) || 0);
                      const isOn = activeGw === g;
                      if (n === 2) {
                        const h0 = Math.max(3, Math.round((Math.max(0, vals[0]) / maxGwPts) * 48));
                        const h1 = Math.max(3, Math.round((Math.max(0, vals[1]) / maxGwPts) * 48));
                        return `<div class="vx-cmp-gwcol ${isOn ? 'is-active' : ''}" data-vx-gw-col="${g}">
                          <div class="vx-cmp-gwtop"><span class="vx-cmp-gwbar" style="height:${h0}px;background:${CMP_SLOT_COLORS[0]}"></span></div>
                          <div class="vx-cmp-gwzero"></div>
                          <div class="vx-cmp-gwbot"><span class="vx-cmp-gwbar is-down" style="height:${h1}px;background:${CMP_SLOT_COLORS[1]}"></span></div>
                          <span class="vx-cmp-gwlbl">${g}</span>
                        </div>`;
                      }
                      return `<div class="vx-cmp-gwcol ${isOn ? 'is-active' : ''}" data-vx-gw-col="${g}">
                        <div class="vx-cmp-gwgroup">
                          ${vals.map((v, idx) => {
                            const h = Math.max(3, Math.round((Math.max(0, v) / maxGwPts) * 76));
                            return `<span class="vx-cmp-gwbar" style="height:${h}px;background:${CMP_SLOT_COLORS[idx % CMP_SLOT_COLORS.length]}"></span>`;
                          }).join('')}
                        </div>
                        <span class="vx-cmp-gwlbl">${g}</span>
                      </div>`;
                    }).join('')}
                  </div>
                </div>
                ${activeGw ? `
                  <div class="vx-cmp-gwtooltip">
                    <span>GW ${activeGw}</span>
                    ${activeEntries.map((e, idx) => `
                      <span style="display:inline-flex;align-items:center;gap:4px">
                        <i class="vx-cmp-valdot" style="background:${e.accent}"></i>
                        ${vxEsc(e.player.web_name || e.player.name)}: <b>${ptMap[idx].get(activeGw) ?? 0} pts</b>
                      </span>
                    `).join('')}
                  </div>
                ` : ''}
              ` : `<p class="tiny" style="margin:8px 0;text-align:center">${isLoadingAny ? 'Loading gameweek history…' : 'Gameweek points history unavailable'}</p>`}
            </div>
          `;
        }

        // Next Fixtures (Model xP & VORTEX FDR)
        let fixturesHtml = '';
        if (n >= 2) {
          const bestXp5 = Math.max(-Infinity, ...activeEntries.map(e => e.agg.total_xp5 ?? -Infinity));
          fixturesHtml = `
            <div class="vx-cmp-panel">
              <div class="vx-cmp-panelhead">
                <h4>Next 5 Gameweeks · VORTEX FDR & Model xPts</h4>
                <span class="tiny">Official VORTEX FDR</span>
              </div>
              <div class="vx-cmp-fxrows">
                ${activeEntries.map(e => {
                  const mc = getPortraitCandidates(e.player);
                  const fxs = e.agg.upcoming.slice(0, 5);
                  const xp5 = e.agg.total_xp5;
                  const isBestXp = bestXp5 > -Infinity && xp5 !== null && Math.abs(xp5 - bestXp5) < 1e-6;
                  return `<div class="vx-cmp-fxrow">
                    <div class="vx-cmp-fxplayer">
                      <i class="vx-cmp-valdot" style="background:${e.accent}"></i>
                      <img src="${vxEsc(mc[0])}" data-vx-fallbacks="${vxEsc(JSON.stringify(mc))}" alt="">
                      <span>${vxEsc(e.player.web_name || e.player.name)}</span>
                    </div>
                    <div class="vx-cmp-fxchips">
                      ${Array.from({ length: 5 }, (_, fi) => {
                        const fx = fxs[fi];
                        if (!fx) return `<span class="vx-cmp-fxchip vfdrUnknown">—</span>`;
                        return `<span class="vx-cmp-fxchip ${fdrToneClass(fx.fdr)}" title="GW${vxEsc(fx.gw)}: ${vxEsc(fx.oppLabel)}">
                          ${vxEsc(fx.oppShortLabel)}
                          <small>${fx.xpts !== null ? fx.xpts.toFixed(1) + ' xP' : 'GW' + fx.gw}</small>
                        </span>`;
                      }).join('')}
                    </div>
                    <div class="vx-cmp-fxxp ${isBestXp ? 'is-best' : ''}">
                      ${xp5 !== null ? xp5.toFixed(1) + ' xPts' : '—'}
                    </div>
                  </div>`;
                }).join('')}
              </div>
            </div>
          `;
        }

        const tfOptions = [
          ['season', 'Full Season (2026/27)', 'Season'],
          ['last3', `Last 3 GWs (GW ${Math.max(1, maxGw - 2)}–${maxGw})`, '3 GW'],
          ['last6', `Last 6 GWs (GW ${Math.max(1, maxGw - 5)}–${maxGw})`, '6 GW'],
          ['last10', `Last 10 GWs (GW ${Math.max(1, maxGw - 9)}–${maxGw})`, '10 GW'],
        ];

        card.innerHTML = `
          <div class="vx-umodal-head">
            <div class="vx-umodal-brand">
              <img class="vx-umodal-logo" src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX">
              <div>
                <h2 class="vx-umodal-title">Compare <span class="vx-price-dot">•</span> ${vxEsc(POS_FULL[pos] || pos)}</h2>
                <span class="vx-cmp-head-sub">${n}/4 players · ${vxEsc(tfLabel)}</span>
              </div>
            </div>
            <div class="vx-umodal-head-right">
              ${n >= 1 && n < 4 ? `<button type="button" class="vx-cmp-headbtn" id="vxCmpAddBtn">+ Add</button>` : ''}
              ${n >= 2 ? `<button type="button" class="vx-cmp-cambtn" id="vxCmpCamBtn" title="Capture full-page shareable PNG" aria-label="Capture full-page snapshot PNG">
                <svg viewBox="0 0 24 24"><path d="M4 7h3l2-2h6l2 2h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z"/><circle cx="12" cy="13" r="3.5"/></svg>
              </button>` : ''}
              <button type="button" class="vx-umodal-close" data-vx-close="compare" aria-label="Close comparison" title="Close (Esc)">×</button>
            </div>
          </div>

          <div class="vx-cmp-body">
            <div class="vx-cmp-slots-wrap">
              <div class="vx-cmp-slots" data-cols="${headerCols}" style="--vx-cmp-cols:${headerCols}">
                ${heroCardsHtml}
                ${emptyChooseHtml}
              </div>
              ${swapSeamsHtml}
            </div>

            ${quickPickHtml}

            ${n >= 2 ? `
              <div class="vx-cmp-controls">
                <div class="vx-cmp-tfwrap">
                  <button type="button" class="vx-cmp-tfbtn" id="vxCmpTfBtn">
                    <span>${vxEsc(tfLabel)}</span>
                    <span aria-hidden="true">▾</span>
                  </button>
                  ${tfMenuOpen ? `
                    <div class="vx-cmp-tfmenu" role="menu">
                      ${tfOptions.map(([k, lbl, tag]) => `
                        <button type="button" class="vx-cmp-tfopt ${timeframe === k ? 'is-on' : ''}" data-vx-cmp-tf="${k}">
                          <span>${vxEsc(lbl)}</span>
                          <small>${vxEsc(tag)}</small>
                        </button>
                      `).join('')}
                    </div>
                  ` : ''}
                </div>
                <div class="vx-cmp-seg">
                  <button type="button" class="${mode === 'per90' ? 'is-on' : ''}" data-vx-cmp-mode="per90">Per 90</button>
                  <button type="button" class="${mode === 'totals' ? 'is-on' : ''}" data-vx-cmp-mode="totals">Totals</button>
                </div>
              </div>

              <div class="vx-cmp-tabsbar">
                <div class="vx-cmp-tabs" role="tablist">
                  ${['overview', 'attack', 'defence', 'custom'].map(tKey => `
                    <button type="button" class="vx-cmp-tab ${tab === tKey ? 'is-on' : ''}" data-vx-cmp-tab="${tKey}">
                      ${tKey.charAt(0).toUpperCase() + tKey.slice(1)}
                    </button>
                  `).join('')}
                </div>
                <button type="button" class="vx-cmp-editbtn" id="vxCmpEditCustom">✎ Edit</button>
              </div>

              ${vxBuildCompareRadarHtml(activeEntries, pos)}
              <div class="vx-cmp-stats">${statRowsHtml}</div>
              ${gwChartHtml}
              ${fixturesHtml}
            ` : ''}
          </div>
        `;

        wireImageFallbacks(card);
        card.querySelector('[data-vx-close="compare"]')?.addEventListener('click', () => closeOverlayById('vxPlayerCompareOverlay'));
        card.querySelector('#vxCmpAddBtn')?.addEventListener('click', () => openPlayerPicker(slots.length));
        card.querySelector('#vxCmpCamBtn')?.addEventListener('click', () => openSnapshotPreview(activeEntries, specs, tfLabel));
        card.querySelector('#vxCmpEditCustom')?.addEventListener('click', () => openCustomEditor());

        card.querySelector('#vxCmpTfBtn')?.addEventListener('click', (e) => {
          e.stopPropagation();
          tfMenuOpen = !tfMenuOpen;
          render();
        });
        card.querySelectorAll('[data-vx-cmp-tf]').forEach(btn => {
          btn.addEventListener('click', () => {
            timeframe = btn.dataset.vxCmpTf;
            tfMenuOpen = false;
            selectedGw = null;
            render();
          });
        });

        card.querySelectorAll('[data-vx-cmp-mode]').forEach(btn => {
          btn.addEventListener('click', () => {
            mode = btn.dataset.vxCmpMode;
            render();
          });
        });
        card.querySelectorAll('[data-vx-cmp-tab]').forEach(btn => {
          btn.addEventListener('click', () => {
            tab = btn.dataset.vxCmpTab;
            render();
          });
        });

        card.querySelectorAll('[data-vx-cmp-rem]').forEach(btn => {
          btn.addEventListener('click', () => {
            const idx = +btn.dataset.vxCmpRem;
            if (slots.length <= 1) return;
            slots.splice(idx, 1);
            render();
          });
        });
        card.querySelectorAll('[data-vx-cmp-change]').forEach(btn => {
          btn.addEventListener('click', () => openPlayerPicker(+btn.dataset.vxCmpChange));
        });
        card.querySelectorAll('[data-vx-cmp-addslot]').forEach(btn => {
          btn.addEventListener('click', () => openPlayerPicker(slots.length));
        });
        card.querySelectorAll('[data-vx-cmp-swap]').forEach(btn => {
          btn.addEventListener('click', () => {
            const idx = +btn.dataset.vxCmpSwap;
            if (idx >= 0 && idx + 1 < slots.length) {
              const tmp = slots[idx];
              slots[idx] = slots[idx + 1];
              slots[idx + 1] = tmp;
              render();
            }
          });
        });
        card.querySelectorAll('[data-vx-cmp-quick]').forEach(btn => {
          btn.addEventListener('click', () => {
            const pid = +btn.dataset.vxCmpQuick;
            if (pid && !slots.includes(pid) && slots.length < 4) {
              slots.push(pid);
              loadMissingProfiles();
              render();
            }
          });
        });
        card.querySelectorAll('[data-vx-gw-col]').forEach(col => {
          col.addEventListener('click', () => {
            selectedGw = +col.dataset.vxGwCol;
            render();
          });
        });
        if (tfMenuOpen) {
          card.addEventListener('click', () => {
            if (tfMenuOpen) { tfMenuOpen = false; render(); }
          }, { once: true });
        }
      };

      loadMissingProfiles();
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

        // Interactive Last 8 GW Points + Form Trend SVG Chart
        const lastSeries = history.slice(-8);
        const chartHtml = lastSeries.length
          ? vxBuildProfileTrendHtml(lastSeries)
          : (loading
            ? `<div class="vx-skeleton vx-skel-chart" aria-label="Loading gameweek form chart"></div>`
            : `<p class="tiny" style="text-align:center;margin:28px 0">No recent gameweek match history returned</p>`);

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
                ${statusTag ? `<div class="vx-prof-hero-quick"><span class="vx-act-status-dot ${statusTag.out ? 'is-out' : (statusTag.warn ? 'is-warn' : '')}">${vxEsc(statusTag.text)}</span></div>` : ''}
                ${portraitHtml(p, 'vx-prof-hero-img')}
                <h3 class="vx-prof-hero-name">${vxStatusHtml(p)}${vxEsc(p.web_name || p.name)}</h3>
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
                <h3>Season Stats (FPL)</h3>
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
                  <h3>Last 6 Gameweeks Points</h3>
                </div>
                ${chartHtml}
              </div>

              <div class="vx-prof-panel">
                <div class="vx-prof-panelhead">
                  <h3>${currentGw ? `GW${vxEsc(currentGw)} ` : ''}Transfers</h3>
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
              <h3>Upcoming Fixtures (FDR)</h3>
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
                    ${fx.oppShort ? `<img src="${vxEsc(getBadgeUrl(fx.oppShort))}" alt="" loading="lazy" decoding="async">` : ''}
                    <span>${vxEsc(fx.oppShortLabel)}</span>
                  </div>
                  <div class="vx-prof-fdrcard-xp">xPts ${fx.xpts !== null ? fx.xpts.toFixed(1) : '—'}</div>
                </div>
              `).join('') || '<p class="tiny" style="margin:6px 0">No upcoming fixtures loaded</p>'}
            </div>
            ${upcoming.length ? vxBuildFdrBarStripHtml(upcoming) : ''}
          </div>
        `;

        const resultsHtml = `
          <div class="vx-prof-panel">
            <div class="vx-prof-panelhead">
              <h3>Gameweek Match Log</h3>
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
              <h3>Market &amp; Price Trends</h3>
              <span class="tiny">Price ${vxEsc(vxMoney(p.price_tenths))} · Owned ${p.selected_by_percent != null ? p.selected_by_percent.toFixed(1) + '%' : '—'}</span>
            </div>
            ${history.length ? vxBuildMarketNetSvgHtml(history.slice(-10)) : (loading ? `<div class="vx-skeleton vx-skel-chart" style="margin-bottom:10px"></div>` : '')}
            <div class="vx-prof-tblwrap">
              <table class="vx-prof-tbl">
                <thead><tr>
                  <th>GW</th><th>Price</th><th>Trend</th><th>Net Transfers</th><th>In</th><th>Out</th><th>Selected By</th>
                </tr></thead>
                <tbody>
                  ${[...history].slice(-12).reverse().map((r) => {
                    const net = nVal(r.transfers_balance) ?? ((nVal(r.transfers_in) !== null && nVal(r.transfers_out) !== null) ? (nVal(r.transfers_in) - nVal(r.transfers_out)) : null);
                    const val = nVal(r.value);
                    const selCount = Math.max(25000, nVal(r.selected) || 0);
                    const score = net !== null ? Math.max(-150, Math.min(150, (100 * net) / Math.max(2200, selCount * 0.0125))) : 0;
                    const tone = score > 0 ? 'rise' : score < 0 ? 'fall' : 'flat';
                    const barW = score !== 0 ? Math.max(4, Math.min(100, Math.round(Math.abs(score)))) : 0;
                    const pctLabel = `${score > 0 ? '+' : ''}${Math.round(score)}%`;
                    const netCls = net > 0 ? 'vx-mkt-in' : net < 0 ? 'vx-mkt-out' : '';
                    return `<tr>
                      <td>GW${vxEsc(r.round)}</td>
                      <td>${val != null ? `£${(val / 10).toFixed(1)}m` : '—'}</td>
                      <td><div class="vx-mkt-trend ${tone}"><span class="vx-mkt-trend-pct">${vxEsc(pctLabel)}</span><span class="vx-mkt-trend-bar" aria-hidden="true"><i style="width:${barW}%"></i></span></div></td>
                      <td class="${netCls}">${net != null ? `${net >= 0 ? '+' : ''}${fmtCompact(net)}` : '—'}</td>
                      <td class="vx-mkt-in">${fmtCompact(r.transfers_in)}</td>
                      <td class="vx-mkt-out">${fmtCompact(r.transfers_out)}</td>
                      <td>${r.selected != null ? fmtCompact(r.selected) : '—'}</td>
                    </tr>`;
                  }).join('') || `<tr><td colspan="7" class="tiny">${loading ? 'Loading market trend history…' : 'No trend history available'}</td></tr>`}
                </tbody>
              </table>
            </div>
          </div>
        `;

        card.innerHTML = `
          <div class="vx-prof-topbanner">
            <div class="vx-umodal-brand">
              <img class="vx-umodal-logo" src="/assets/aistudio/logo_988005b6.png" alt="FPL VORTEX">
              ${currentGw ? `<span class="vx-prof-gwbadge">GW${vxEsc(currentGw)}</span>` : ''}
            </div>
            <div class="vx-prof-tagline">THE NUMBERS BEHIND THE POINTS</div>
            <div class="vx-umodal-head-right">
              <button type="button" class="vx-umodal-backbtn" id="vxProfToActions" aria-label="Go back one step">← Back</button>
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
        wireProfileChartTooltips(card);
        card.querySelector('[data-vx-close="profile"]')?.addEventListener('click', () => closeOverlayById('vxPlayerProfileOverlay'));
        card.querySelector('#vxProfToActions')?.addEventListener('click', () => {
          closeOverlayById('vxPlayerProfileOverlay');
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
      if (target.closest('#vxPlayerActionOverlay, #vxPlayerProfileOverlay, #vxPlayerCompareOverlay, #vxCmpSubOverlay, #vxCmpShotOverlay')) return;
      if (target.closest('.mp-vacant')) return;
      if (window._vxMpLastCanceled && (Date.now() - window._vxMpLastCanceled.at) < 450 && target.closest('#manualplan .mp-pitch')) return;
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
        if (closeOverlayById('vxCmpShotOverlay') || closeOverlayById('vxCmpSubOverlay') || closeOverlayById('vxPlayerCompareOverlay') || closeOverlayById('vxPlayerProfileOverlay') || closeOverlayById('vxPlayerActionOverlay')) {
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

  /* 15. Plan Tab Market -> Discover / Price Watch / Availability Compact Dashboard */
  function installPlanMarketPlayersUpgrade() {
    if (window.__vxPlanMarketPlayersInstalled) return;
    window.__vxPlanMarketPlayersInstalled = true;

    const getMP = () => { try { return typeof MP !== 'undefined' ? MP : window.MP || null; } catch (_e) { return null; } };
    const getSt = () => _vxState();
    const getVs = () => _vxStatsObj();

    const ui = {
      activeTab: 'discover', // 'discover' | 'prices' | 'avail'
      scope: 'all',          // 'all' | 'other' | 'squad'
      sortKey: 'gw_xp',      // 'gw_xp' | 'avg_xp' | 'last6' | 'pts' | 'price' | 'own' | 'name'
      sortDir: -1,
      xpMode: 'gw',          // 'gw' | 'avg5'
      l6Compact: false,
      availOnly: false,
      // Price Watch filters
      pwShowPred: true,
      pwShowConf: true,
      pwSort: 'chance',      // 'chance' | 'net' | 'last6' | 'price'
      pwScope: 'all',        // 'all' | 'squad'
      pwBand: 'all',         // 'all' | 'high' (chance >= 40)
      // Availability filters
      avStatus: 'all',       // 'all' | 'out' | 'doubtful' | 'suspended' | 'returning'
      avSort: 'return',      // 'return' | 'severity' | 'last6' | 'own'
      avSquadOnly: false,
      // Interactive two-way swap/replace state
      pendingBuyId: 0,
      // Caches
      statsPromise: null,
      statsAttempted: false,
      advStats: null,
      advPromise: null,
      advAttempted: false,
      _idxSig: '',
      _idxMap: null,
      _enrCand: null,
      _enrIdx: null,
      _enrAdv: null,
      _enrList: null,
      _searchTimer: 0,
      _serverOffsetMs: 0,
      _clockTimer: 0,
    };

    const num = (v) => {
      if (v === null || v === undefined || v === '') return null;
      const n = Number(v);
      return Number.isFinite(n) ? n : null;
    };

    function buildStatsIndex() {
      const st = getSt();
      const vs = getVs();
      let homeEls = null;
      try { if (typeof HOME !== 'undefined') homeEls = HOME?.data?.elements || null; } catch (_e) {}
      const cat = st?.catalog?.players || null;
      const db = st?.playerDb || null;
      const comp = window._vxCompactDb || null;
      const rows = vs?.rows || null;
      const sig = [homeEls?.length || 0, cat?.length || 0, db?.length || 0, comp?.length || 0, rows?.length || 0].join(':');
      if (ui._idxMap && ui._idxSig === sig && ui._idxSrc0 === rows && ui._idxSrc1 === db) {
        return ui._idxMap;
      }
      const map = new Map();
      const ingest = (arr) => {
        if (!Array.isArray(arr)) return;
        for (const r of arr) {
          if (!r || !r.id) continue;
          const prev = map.get(+r.id);
          map.set(+r.id, prev ? { ...prev, ...r } : { ...r });
        }
      };
      ingest(homeEls);
      ingest(cat);
      ingest(db);
      ingest(comp);
      ingest(rows);
      ui._idxSig = sig;
      ui._idxSrc0 = rows;
      ui._idxSrc1 = db;
      ui._idxMap = map;
      return map;
    }

    function ensureFullStats() {
      const vs = getVs();
      if (vs?.rows?.length && vs.rows.some(r => r.goals_scored != null || r.expected_goal_involvements != null)) {
        return;
      }
      if (ui.statsPromise || ui.statsAttempted) return;
      ui.statsAttempted = true;
      const req = typeof window.vxFetchPlayerStats === 'function'
        ? window.vxFetchPlayerStats(false)
        : vxApiJson('/api/player-stats');
      ui.statsPromise = Promise.resolve(req)
        .then(d => {
          const rows = Array.isArray(d?.players) ? d.players : [];
          if (rows.length && vs) {
            vs.rows = rows;
            vs.meta = d;
            vs.updated = Date.now() / 1000;
          }
          if (rows.length) {
            window._vxCompactDb = rows;
            const st = getSt();
            if (st && (!st.playerDb || !st.playerDb.length)) st.playerDb = rows;
            if (st && d?.matrix && !st.teamMatrix?.teams?.length) st.teamMatrix = d.matrix;
            if (document.querySelector('#manualplan.active')) renderUpgradedMarket();
          } else {
            ui.statsAttempted = false;
          }
        })
        .catch(() => { ui.statsAttempted = false; })
        .finally(() => { ui.statsPromise = null; });
    }

    function ensureAdvancedStats() {
      if (ui.advStats || ui.advPromise || ui.advAttempted) return;
      ui.advAttempted = true;
      ui.advPromise = vxApiJson('/api/player-advanced-stats')
        .then(d => {
          if (d && d.players && typeof d.players === 'object') {
            ui.advStats = d.players;
            if (document.querySelector('#manualplan.active')) renderUpgradedMarket();
          } else {
            ui.advAttempted = false;
          }
        })
        .catch(() => { ui.advAttempted = false; })
        .finally(() => { ui.advPromise = null; });
    }

    function getNextGwXpts(p, w, allowFallback = false) {
      const gw = Number(w?.gw);
      if (typeof window.mpMarketXp === 'function') {
        const x = window.mpMarketXp(p, gw);
        if (x !== null && Number.isFinite(x)) return x;
      }
      const wk = (p?.weeks || []).find(x => +x.gw === gw);
      if (wk) {
        const v = num(wk.xpts);
        if (v !== null) return v;
      }
      if (allowFallback && (+gw === +(getMP()?.data?.gw || gw))) {
        return num(p?.next_xpts);
      }
      return null;
    }

    function getAvgGwXpts(p, gws) {
      if (!gws || !gws.length) return null;
      let sum = 0;
      let count = 0;
      for (const gw of gws) {
        const val = getNextGwXpts(p, { gw });
        if (val !== null) {
          sum += val;
          count += 1;
        }
      }
      if (!count) return null;
      return sum / count;
    }

    function getMarketWeek(p, gw, st) {
      const hasFdr = (wk) => Array.isArray(wk?.fixtures) && (!wk.fixtures.length || wk.fixtures.some(f => num(f?.fdr) !== null));
      let week = null;
      if (typeof window.mpMarketWeek === 'function') {
        try { week = window.mpMarketWeek(p, gw); } catch (_e) {}
      }
      if (week && hasFdr(week)) return week;
      const tmWeek = st?.teamMatrix?.teams?.find(t => +t.id === +p.team_id)?.weeks?.find(x => +x.gw === +gw) || null;
      if (tmWeek && hasFdr(tmWeek)) return tmWeek;
      const pWeek = (p?.weeks || []).find(x => +x.gw === +gw) || null;
      if (pWeek && hasFdr(pWeek)) return pWeek;
      if (!week && typeof window.sharedFixtureWeek === 'function') {
        try { week = window.sharedFixtureWeek(p, gw); } catch (_e) {}
      }
      return week || tmWeek || pWeek || null;
    }

    function getFdrBadgeClass(fdr) {
      const r = typeof window.vortexMetricRound === 'function' ? window.vortexMetricRound(fdr, 1) : (num(fdr) !== null ? Math.round(num(fdr) * 10) / 10 : null);
      if (typeof window.fdrClassVal === 'function') return `vortex-fdr ${window.fdrClassVal(r)}`;
      if (r === null) return 'vortex-fdr vfdrUnknown';
      if (r <= 2.6) return 'vortex-fdr vfdrGreen';
      if (r <= 3.5) return 'vortex-fdr vfdrCyan';
      if (r <= 4.0) return 'vortex-fdr vfdrGrey';
      return 'vortex-fdr vfdrRed';
    }

    function formatPosShort(pos) {
      const up = String(pos || 'MID').toUpperCase();
      return up === 'GK' ? 'GKP' : up;
    }

    function avatarMarkup(p) {
      let img = '';
      if (typeof window.imgTag === 'function') {
        img = window.imgTag(p, 'vx-mp-avatar');
      } else {
        const src = p?.photo_url || '/silhouette.svg';
        img = `<img class="vx-mp-avatar" src="${vxEsc(src)}" alt="${vxEsc(p?.name || '')}" loading="lazy">`;
      }
      const st = String(p?.status || 'a').toLowerCase();
      let badge = '';
      if (st === 'i' || st === 'n' || st === 's') badge = `<span class="vx-mp-avbadge is-out" title="${vxEsc(p?.news || 'Unavailable')}">!</span>`;
      else if (st === 'd') badge = `<span class="vx-mp-avbadge is-warn" title="${vxEsc(p?.news || 'Doubtful')}">?</span>`;
      return `<div class="vx-mp-avwrap">${img}${badge}</div>`;
    }

    function clubLogoMarkup(p) {
      const urls = typeof window.badgeUrlsFor === 'function' ? window.badgeUrlsFor(p) : (p?.badge_urls || []);
      const src = urls[0] || `/api/jersey/${encodeURIComponent(p?.team_short || 'ARS')}.svg`;
      return `<img class="vx-mp-clublogo" src="${vxEsc(src)}" alt="${vxEsc(p?.team_short || '')}" loading="lazy">`;
    }

    const LAST6_COLORS = [
      '#0EA5E9', '#10B981', '#F59E0B', '#EC4899', '#8B5CF6',
      '#EF4444', '#06B6D4', '#84CC16', '#F97316', '#6366F1',
    ];

    function getLast6Points(p) {
      const hist = Array.isArray(p?.recent_history) ? [...p.recent_history] : [];
      if (!hist.length) return [];
      hist.sort((a, b) => (Number(a?.gw) || 0) - (Number(b?.gw) || 0));
      return hist.slice(-6).map(h => {
        const pts = num(h?.points ?? h?.total_points);
        return pts !== null ? Math.round(pts) : 0;
      });
    }

    function getLast6Sum(p) {
      const pts = getLast6Points(p);
      return pts.length ? pts.reduce((a, b) => a + b, 0) : null;
    }

    function renderLast6Block(p, rowIdx, compact = false) {
      const pts = getLast6Points(p);
      if (!pts.length) {
        return `<div class="vx-mp-l6col is-empty" title="Last 6 GWs unavailable"><span class="vx-mp-l6-empty">—</span></div>`;
      }
      const sum = pts.reduce((a, b) => a + b, 0);
      const color = LAST6_COLORS[Math.abs(Number(rowIdx) || 0) % LAST6_COLORS.length];
      const W = 72;
      const H = 14;
      const padX = 4;
      const padY = 2.5;
      const minV = Math.min(0, ...pts);
      const maxV = Math.max(2, ...pts);
      const span = Math.max(1, maxV - minV);
      const coords = pts.map((v, i) => {
        const x = pts.length === 1 ? W / 2 : padX + (i / (pts.length - 1)) * (W - padX * 2);
        const y = H - padY - ((v - minV) / span) * (H - padY * 2);
        return [Number(x.toFixed(1)), Number(y.toFixed(1))];
      });
      const poly = coords.map(([x, y]) => `${x},${y}`).join(' ');
      const dots = coords.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="1.65" fill="${color}"/>`).join('');
      const nums = pts.map(v => `<span>${v}</span>`).join('<i aria-hidden="true">·</i>');
      return `<div class="vx-mp-l6col ${compact ? 'is-compact' : ''}" title="Last ${pts.length} GWs: ${pts.join(' · ')} (Total ${sum} pts)">
        <div class="vx-mp-l6top">
          <span class="vx-mp-l6lbl">L6</span>
          <span class="vx-mp-l6sum">${sum}</span>
        </div>
        ${!compact ? `<svg class="vx-mp-l6-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
          ${coords.length > 1 ? `<polyline fill="none" stroke="${color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" points="${poly}"/>` : ''}
          ${dots}
        </svg>` : ''}
        <div class="vx-mp-l6-pts">${nums}</div>
      </div>`;
    }

    function renderCompactFx3(p, gws3, st) {
      if (!gws3.length) return '<span class="vx-mp-fxempty">—</span>';
      const chips = gws3.map(gw => {
        const wk = getMarketWeek(p, gw, st);
        const fs = wk?.fixtures || [];
        if (!fs.length) return `<span class="vx-mp-d-fxchip blank" title="GW${vxEsc(gw)} Blank">—</span>`;
        return fs.slice(0, 2).map(f => {
          const r = typeof window.vortexMetricRound === 'function' ? window.vortexMetricRound(f.fdr, 1) : (num(f.fdr) !== null ? Math.round(num(f.fdr) * 10) / 10 : null);
          const shortCode = f.home ? String(f.opp_short || '').toUpperCase() : String(f.opp_short || '').toLowerCase();
          const fdrTxt = r !== null ? r.toFixed(1) : '—';
          return `<span class="vx-mp-d-fxchip ${getFdrBadgeClass(f.fdr)}" title="GW${vxEsc(gw)} · ${vxEsc(String(f.opp_short || '').toUpperCase())} (${f.home ? 'H' : 'A'}) · FDR ${vxEsc(fdrTxt)}">${vxEsc(shortCode)}</span>`;
        }).join('');
      }).join('');
      return `<div class="vx-mp-d-fxwrap"><div class="vx-mp-d-fxrow">${chips}</div></div>`;
    }

    function getPriceMoveInfo(p) {
      const pp = p?.price_pressure || {};
      const ins = num(pp.in ?? p?.transfers_in_event) ?? 0;
      const outs = num(pp.out ?? p?.transfers_out_event) ?? 0;
      const net = num(pp.net) ?? (ins - outs);
      const rawCost = num(pp.cost_change_event) ?? 0;
      const costDelta = Math.abs(rawCost) >= 1 ? rawCost / 10 : rawCost;
      const lik = num(pp.official_likelihood) ?? 0;
      const absLik = Math.abs(lik);
      const dir = Math.sign(costDelta) || Math.sign(lik) || (net > 0 ? 1 : net < 0 ? -1 : 0);
      const confirmed = Math.sign(costDelta) !== 0;
      const rawScore = Math.abs(num(pp.score) ?? 0);
      const likBase = { 3: 72, 2: 48, 1: 24, 0: 8 }[Math.min(3, absLik)] ?? 8;
      const own = Math.max(0.25, num(p?.selected_by_percent) ?? 0.5);
      const flowScale = Math.max(2500, own * 1800);
      const flowBonus = Math.min(24, Math.round((Math.abs(net) / flowScale) * 24));
      const chance = confirmed
        ? 100
        : (dir === 0 ? 0 : Math.max(5, Math.min(97, Math.max(rawScore, likBase + flowBonus))));
      const significant = confirmed || absLik >= 1 || Math.abs(net) >= 250;
      return { dir, net, ins, outs, costDelta, confirmed, chance, significant };
    }

    function formatSignedInt(n) {
      const v = Math.round(Number(n) || 0);
      const sign = v > 0 ? '+' : v < 0 ? '−' : '';
      return `${sign}${Math.abs(v).toLocaleString()}`;
    }

    function formatPriceCountdown() {
      const nowMs = Date.now() + (Number(ui._serverOffsetMs) || 0);
      try {
        const parts = new Intl.DateTimeFormat('en-US', {
          timeZone: 'Europe/London',
          hourCycle: 'h23',
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        }).formatToParts(new Date(nowMs));
        const map = {};
        for (const pt of parts) map[pt.type] = Number(pt.value);
        const h = Number.isFinite(map.hour) ? map.hour : 0;
        const m = Number.isFinite(map.minute) ? map.minute : 0;
        const s = Number.isFinite(map.second) ? map.second : 0;
        const secOfDay = h * 3600 + m * 60 + s;
        const targetSec = 1 * 3600 + 30 * 60; // Official FPL daily price change: 01:30 UK
        const rem = secOfDay < targetSec ? (targetSec - secOfDay) : (86400 - secOfDay + targetSec);
        const hh = String(Math.floor(rem / 3600)).padStart(2, '0');
        const mm = String(Math.floor((rem % 3600) / 60)).padStart(2, '0');
        const ss = String(rem % 60).padStart(2, '0');
        return `${hh}:${mm}:${ss}`;
      } catch (_e) {
        const d = new Date(nowMs);
        const secOfDay = d.getUTCHours() * 3600 + d.getUTCMinutes() * 60 + d.getUTCSeconds();
        const targetSec = 5400;
        const rem = secOfDay < targetSec ? (targetSec - secOfDay) : (86400 - secOfDay + targetSec);
        const hh = String(Math.floor(rem / 3600)).padStart(2, '0');
        const mm = String(Math.floor((rem % 3600) / 60)).padStart(2, '0');
        const ss = String(rem % 60).padStart(2, '0');
        return `${hh}:${mm}:${ss}`;
      }
    }

    function ensurePriceClockTicking() {
      if (ui._clockTimer) return;
      ui._clockTimer = setInterval(() => {
        const el = document.querySelector('#manualplan.active [data-vx-pw-countdown]');
        if (!el) return;
        el.textContent = formatPriceCountdown();
      }, 1000);
    }

    function renderPriceMovementsChart(risersAll, fallersAll, w) {
      const tiers = [
        { label: 'All', min: 1 },
        { label: '20%+', min: 20 },
        { label: '40%+', min: 40 },
        { label: '60%+', min: 60 },
        { label: '80%+', min: 80 },
        { label: '90%+', min: 90 },
        { label: 'Live', min: 100 },
      ];
      const risePts = tiers.map(t => risersAll.filter(x => x._pm.chance >= t.min).length);
      const fallPts = tiers.map(t => fallersAll.filter(x => x._pm.chance >= t.min).length);
      const maxVal = Math.max(4, ...risePts, ...fallPts);
      const niceStep = maxVal <= 10 ? 2 : maxVal <= 25 ? 5 : maxVal <= 60 ? 15 : maxVal <= 120 ? 30 : Math.ceil(maxVal / 4 / 20) * 20;
      const yTop = Math.ceil(maxVal / niceStep) * niceStep;

      // Rectangular viewBox matched to container aspect ratio so text never distorts
      const W = 330;
      const H = 104;
      const padL = 30;
      const padR = 12;
      const padT = 10;
      const padB = 20;
      const plotW = W - padL - padR;
      const plotH = H - padT - padB;
      const toX = (i) => padL + (i / (tiers.length - 1)) * plotW;
      const toY = (v) => padT + plotH - (Math.min(yTop, Math.max(0, v)) / Math.max(1, yTop)) * plotH;

      const gridTicks = [0, 0.33, 0.67, 1].map(f => {
        const val = Math.round(yTop * f);
        return { y: toY(val), val };
      });

      const risePoly = risePts.map((v, i) => `${toX(i).toFixed(1)},${toY(v).toFixed(1)}`).join(' ');
      const fallPoly = fallPts.map((v, i) => `${toX(i).toFixed(1)},${toY(v).toFixed(1)}`).join(' ');

      return `
        <div class="vx-mp-pw-chartcard">
          <div class="vx-mp-pw-charthead">
            <div class="vx-mp-pw-charttitle">
              <span class="vx-mp-bar-accent is-amber" aria-hidden="true"></span>
              <strong>Price movements</strong>
            </div>
            <div class="vx-mp-pw-bandtabs" role="group" aria-label="Price threshold scope">
              <button type="button" class="vx-mp-bandbtn ${ui.pwBand === 'all' ? 'is-on' : ''}" data-vx-mp-pwband="all">All</button>
              <button type="button" class="vx-mp-bandbtn ${ui.pwBand === 'high' ? 'is-on' : ''}" data-vx-mp-pwband="high">40%+</button>
            </div>
            <span class="vx-mp-pw-livecap">GW${vxEsc(w.gw)} live</span>
          </div>
          <div class="vx-mp-pw-chartbody">
            <div class="vx-mp-pw-svgwrap">
              <svg class="vx-mp-pw-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Live risers and fallers across probability bands">
                <g class="vx-mp-pw-grid">
                  ${gridTicks.map(g => `<line x1="${padL}" y1="${g.y.toFixed(1)}" x2="${W - padR}" y2="${g.y.toFixed(1)}"/><text x="${padL - 5}" y="${(g.y + 3.5).toFixed(1)}" text-anchor="end">${g.val}</text>`).join('')}
                </g>
                <polyline fill="none" stroke="#10A343" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" points="${risePoly}"/>
                <polyline fill="none" stroke="#D81B53" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" points="${fallPoly}"/>
                ${risePts.map((v, i) => `<circle cx="${toX(i).toFixed(1)}" cy="${toY(v).toFixed(1)}" r="2.8" fill="#FFFFFF" stroke="#10A343" stroke-width="1.7"><title>${tiers[i].label}: ${v} Rising</title></circle>`).join('')}
                ${fallPts.map((v, i) => `<circle cx="${toX(i).toFixed(1)}" cy="${toY(v).toFixed(1)}" r="2.8" fill="#FFFFFF" stroke="#D81B53" stroke-width="1.7"><title>${tiers[i].label}: ${v} Falling</title></circle>`).join('')}
                ${tiers.map((t, i) => `<text class="vx-mp-pw-xlabel" x="${toX(i).toFixed(1)}" y="${H - 4}" text-anchor="middle">${vxEsc(t.label)}</text>`).join('')}
              </svg>
              <div class="vx-mp-pw-legend">
                <span><i class="is-rise"></i> Rises</span>
                <span><i class="is-fall"></i> Falls</span>
              </div>
            </div>
            <div class="vx-mp-pw-summarybox">
              <div class="vx-mp-pw-sumhead">Live (GW${vxEsc(w.gw)})</div>
              <div class="vx-mp-pw-sumpill is-rise"><strong>+${risersAll.length}</strong> <span>Rises</span></div>
              <div class="vx-mp-pw-sumpill is-fall"><strong>−${fallersAll.length}</strong> <span>Falls</span></div>
            </div>
          </div>
        </div>
      `;
    }

    function parseAvailInfo(p) {
      const st = String(p?.status || 'a').toLowerCase();
      const news = String(p?.news || '').trim();
      let chance = num(p?.chance_of_playing_next_round) ?? num(p?.chance_of_playing_this_round) ?? num(p?.chance);
      if (chance === null && news) {
        const m = news.match(/(\d+)\s*%\s*chance/i);
        if (m) chance = Number(m[1]);
      }

      let group = null;
      let statusLabel = '';
      let subPctText = '';
      let subKind = '';
      let barPct = null;

      if (st === 's') {
        group = 'suspended';
        statusLabel = 'Suspended';
        const matchM = news.match(/(\d+\s*match(?:es)?)/i);
        subPctText = matchM ? `${matchM[1]} ban` : 'Ban active';
        subKind = 'suspension';
      } else if (st === 'i' || st === 'n') {
        group = 'out';
        statusLabel = 'Out';
        subPctText = '0% available';
        subKind = st === 'n' ? 'unavailable' : 'injured';
      } else if (st === 'd') {
        const pct = chance !== null ? Math.max(0, Math.min(100, Math.round(chance))) : 50;
        barPct = pct;
        if (pct > 50) {
          group = 'returning';
          statusLabel = 'Returning';
          subPctText = `${pct}% fit`;
          subKind = 'recovery';
        } else {
          group = 'doubtful';
          statusLabel = 'Doubtful';
          subPctText = `${pct}% available`;
          subKind = /ill|unwell|sick/i.test(news) ? 'unwell' : 'assessment';
        }
      } else if (news && st !== 'u') {
        // Fallback if player has explicit injury news with flag
        const pct = chance !== null ? Math.round(chance) : 50;
        if (pct < 100) {
          group = pct > 50 ? 'returning' : 'doubtful';
          statusLabel = pct > 50 ? 'Returning' : 'Doubtful';
          subPctText = `${pct}% available`;
          subKind = 'assessment';
          barPct = pct;
        }
      }

      // Extract Expected Return date and concise reason
      let expectedReturn = 'Unknown';
      const backM = news.match(/(?:expected\s+back|suspended\s+until|until)\s+([^·\n]+)$/i);
      if (backM) {
        expectedReturn = backM[1].trim().replace(/\.$/, '');
      }

      let reason = news
        .replace(/\s*[-–—]\s*(?:expected\s+back|unknown\s+return|\d+%\s*chance).*$/i, '')
        .trim();
      if (!reason) {
        reason = group === 'suspended' ? 'Suspension' : group === 'returning' ? 'Recovering' : 'Unavailable';
      }

      return { group, statusLabel, subPctText, subKind, barPct, reason, expectedReturn, chance: chance ?? (group === 'out' || group === 'suspended' ? 0 : 50) };
    }

    function updatePitchPendingHighlights(pendingCand, out) {
      const root = document.getElementById('manualplan');
      if (!root) return;
      const cards = root.querySelectorAll('.mp-pitch .mp-person[data-mpid]');
      cards.forEach(card => {
        card.classList.remove('vx-mp-pitch-eligible', 'vx-mp-pitch-muted');
        if (!pendingCand || out) return;
        const pid = +card.dataset.mpid;
        const mp = getMP();
        const w = mp?.weeks?.[mp?.wi];
        const sqPlayer = w?.players?.find(x => +x.id === pid);
        if (!sqPlayer) return;
        const samePos = String(sqPlayer.position || '') === String(pendingCand.position || '');
        if (samePos) card.classList.add('vx-mp-pitch-eligible');
        else card.classList.add('vx-mp-pitch-muted');
      });
    }

    // Wrap mpPitchTap once so clicking a pitch player after clicking '+' completes replacement cleanly
    if (!window.__vxMpPitchTapWrapped && typeof window.mpPitchTap === 'function') {
      window.__vxMpPitchTapWrapped = true;
      const origMpPitchTap = window.mpPitchTap;
      window.mpPitchTap = function (id) {
        const mp = getMP();
        const w = mp?.weeks?.[mp?.wi];
        if (ui.pendingBuyId > 0 && mp && w && !mp.out && !mp.subId) {
          const buyId = ui.pendingBuyId;
          const cand = (mp.data?.candidates || []).find(x => +x.id === buyId);
          const outPl = w.players.find(x => +x.id === +id);
          if (cand && outPl) {
            if (String(cand.position || '') !== String(outPl.position || '')) {
              if (typeof window.toast === 'function') window.toast(`Pick a ${cand.position} on the pitch to bring in ${cand.name}`);
              return;
            }
            const clubs = new Map();
            for (const pl of w.players) {
              if (+pl.id !== +outPl.id) clubs.set(+pl.team_id, (clubs.get(+pl.team_id) || 0) + 1);
            }
            if ((clubs.get(+cand.team_id) || 0) >= 3) {
              if (typeof window.toast === 'function') window.toast(`Max 3 players from ${cand.team_short || 'club'}`);
              return;
            }
            ui.pendingBuyId = 0;
            mp.out = +outPl.id;
            if (typeof window.mpBuy === 'function') window.mpBuy(buyId);
            return;
          }
          ui.pendingBuyId = 0;
        }
        return origMpPitchTap(id);
      };
    }

    function renderUpgradedMarket() {
      const mp = getMP();
      const marketEl = document.querySelector('#manualplan #mpMarket');
      const w = mp?.weeks?.[mp?.wi];
      if (!marketEl || !mp?.data?.candidates || !w) return;

      if (!mp.data._workspaceOnly && !mp.workspaceChecking) {
        ensureFullStats();
        ensureAdvancedStats();
      } else if (!mp.workspaceChecking) {
        ensureAdvancedStats();
      }
      const st = getSt();

      const activeEl = document.activeElement;
      const hadSearchFocus = activeEl && activeEl.id === 'vxMpSearch';
      const selStart = hadSearchFocus ? activeEl.selectionStart : null;
      const selEnd = hadSearchFocus ? activeEl.selectionEnd : null;
      const prevScroll = marketEl.querySelector('.vx-mp-scroll');
      const prevScrollTop = prevScroll ? prevScroll.scrollTop : 0;
      const prevColsOpen = Boolean(marketEl.querySelector('#vxMpColsDrop')?.open);

      marketEl.classList.add('vx-mp-upgraded');
      const pendingOuts = Array.isArray(w.pendingOuts) ? w.pendingOuts.map(Number) : [];
      const pendingSet = new Set(pendingOuts);
      const pendingPlayers = pendingOuts.map(oid => w.players.find(x => +x.id === oid)).filter(Boolean);
      const pendingPositions = new Set(pendingPlayers.map(x => x.position));
      const out = w.players.find(p => +p.id === +mp.out) || pendingPlayers[0] || null;
      if (out) ui.pendingBuyId = 0;
      marketEl.classList.toggle('mp-replace-mode', Boolean(out));

      const prevOutId = +(marketEl.dataset.vxOutId || 0);
      const enteringReplace = Boolean(out && +out.id !== prevOutId);
      marketEl.dataset.vxOutId = out ? String(+out.id) : '0';
      if (enteringReplace) {
        mp.pos = out.position;
        mp.team = 'ALL';
        mp.page = 0;
      } else if (out && pendingPositions.size <= 1) {
        mp.pos = out.position;
      }
      if (!['discover', 'prices', 'avail'].includes(ui.activeTab)) {
        ui.activeTab = 'discover';
      }
      mp.tab = ui.activeTab === 'prices' ? 'market' : ui.activeTab === 'avail' ? 'injuries' : 'players';

      const owned = new Set(w.players.filter(p => !pendingSet.has(+p.id)).map(p => +p.id));
      const sold = new Set((w.moves || []).map(m => +m.out_id).concat(pendingOuts));
      const stepActions = Array.isArray(mp.draft?.steps?.[w.gw]?.actions) ? mp.draft.steps[w.gw].actions : [];
      const replaceOriginIds = new Set();
      if (out) {
        const mOut = stepActions.find(a => +a.in === +out.id);
        if (mOut) replaceOriginIds.add(+mOut.out);
      }
      for (const oid of pendingOuts) {
        const mOut = stepActions.find(a => +a.in === +oid);
        if (mOut) replaceOriginIds.add(+mOut.out);
      }
      const clubs = new Map();
      for (const pl of w.players) {
        if (+pl.id !== +mp.out && !pendingSet.has(+pl.id)) {
          clubs.set(+pl.team_id, (clubs.get(+pl.team_id) || 0) + 1);
        }
      }

      const statsIdx = buildStatsIndex();
      const advMap = ui.advStats || {};
      const mergeWeeks = (cWeeks, sWeeks) => {
        const cwList = Array.isArray(cWeeks) ? cWeeks : [];
        const swList = Array.isArray(sWeeks) ? sWeeks : [];
        if (!cwList.length) return swList;
        if (!swList.length) return cwList;
        const swByGw = new Map(swList.map(w => [+w.gw, w]));
        return cwList.map(cw => {
          const sw = swByGw.get(+cw.gw);
          if (!sw) return cw;
          const cwHasFdr = Array.isArray(cw.fixtures) && cw.fixtures.some(f => f && f.fdr != null);
          const swHasFdr = Array.isArray(sw.fixtures) && sw.fixtures.some(f => f && f.fdr != null);
          return {
            ...sw,
            ...cw,
            xpts: cw.xpts != null ? cw.xpts : sw.xpts,
            xmins: cw.xmins != null ? cw.xmins : sw.xmins,
            coverage: cw.xpts != null ? cw.coverage : (sw.coverage || cw.coverage),
            fixtures: cwHasFdr ? cw.fixtures : (swHasFdr ? sw.fixtures : (cw.fixtures?.length ? cw.fixtures : sw.fixtures)),
          };
        });
      };

      let enriched;
      if (ui._enrCand === mp.data.candidates && ui._enrIdx === statsIdx && ui._enrAdv === advMap && ui._enrList) {
        enriched = ui._enrList;
      } else {
        enriched = mp.data.candidates.map(c => {
          const s = statsIdx.get(+c.id);
          const merged = s ? {
            ...s,
            ...c,
            next_xpts: c.next_xpts != null ? c.next_xpts : s.next_xpts,
            horizon_xpts: c.horizon_xpts != null ? c.horizon_xpts : s.horizon_xpts,
            xmins: c.xmins != null ? c.xmins : s.xmins,
            selected_by_percent: c.selected_by_percent ?? c.ownership ?? s.selected_by_percent ?? s.ownership ?? null,
            total_points: c.total_points != null ? c.total_points : s.total_points,
            weeks: mergeWeeks(c.weeks, s.weeks),
          } : { ...c };
          merged._adv = advMap[String(+c.id)] || null;
          return merged;
        });
        ui._enrCand = mp.data.candidates;
        ui._enrIdx = statsIdx;
        ui._enrAdv = advMap;
        ui._enrList = enriched;
      }

      const pendingCand = ui.pendingBuyId ? enriched.find(x => +x.id === +ui.pendingBuyId) || null : null;
      if (ui.pendingBuyId && (!pendingCand || owned.has(+pendingCand.id))) {
        ui.pendingBuyId = 0;
      }

      const teamsMap = new Map();
      for (const p of enriched) {
        if (p.team_id && !teamsMap.has(+p.team_id)) {
          teamsMap.set(+p.team_id, {
            id: +p.team_id,
            short: p.team_short || String(p.team_id),
            name: p.team || p.team_short || String(p.team_id),
          });
        }
      }
      const teamsList = [...teamsMap.values()].sort((a, b) => a.name.localeCompare(b.name));

      const activePos = (out && pendingPositions.size <= 1) ? out.position : (mp.pos || 'ALL');
      const q = String(mp.q || '').trim().toLowerCase();
      const availBudget = out
        ? (typeof window.mpAvailable === 'function' ? window.mpAvailable(w, out) : w.bank)
        : null;
      const gws3 = (mp.weeks || []).slice(w.i, w.i + 3).map(x => x.gw);
      const gws5 = (mp.weeks || []).slice(w.i, w.i + 5).map(x => x.gw);

      const matchesSearch = (p) => !q || [p.name, p.web_name, p.first_name, p.second_name, p.team_short, p.team].join(' ').toLowerCase().includes(q);
      const matchesBase = (p) => {
        if (!matchesSearch(p)) return false;
        if (activePos !== 'ALL' && p.position !== activePos) return false;
        if (mp.team && mp.team !== 'ALL' && String(p.team_id) !== String(mp.team)) return false;
        return true;
      };

      const renderActionCell = (p, isListArrow = false, isCompact = false) => {
        const pid = +p.id;
        if (pendingSet.has(pid)) {
          return `<button type="button" class="vx-mp-actpill is-restore" data-vx-mp-restore="${pid}" title="Restore ${vxEsc(p.name)} to squad">${isCompact ? 'Undo' : 'Restore'}</button>`;
        }
        const isCurrent = owned.has(pid);
        if (isCurrent) {
          return `<span class="vx-mp-actpill is-current" title="In your squad">${isCompact ? 'Squad' : 'In squad'}</span>`;
        }
        const clubConflict = (clubs.get(+p.team_id) || 0) >= 3;
        const alreadySold = sold.has(pid) && !replaceOriginIds.has(pid);
        const noOpenSlot = pendingPositions.size > 0 && !pendingPositions.has(p.position);
        const isUnavailable = clubConflict || (Boolean(out) && alreadySold) || noOpenSlot;
        if (isUnavailable) {
          const tip = alreadySold ? 'Already transferred out' : clubConflict ? `Max 3 from ${p.team_short || 'club'}` : `Only open slots: ${[...pendingPositions].join(', ')}`;
          return `<span class="vx-mp-actpill is-unavail" title="${vxEsc(tip)}">${isCompact ? 'N/A' : 'Unavailable'}</span>`;
        }
        if (isListArrow && !out) {
          return `<button type="button" class="vx-mp-acticon is-arrow" data-vx-mp-prof="${pid}" title="View ${vxEsc(p.name)} details" aria-label="View ${vxEsc(p.name)} details">›</button>`;
        }
        const targetOut = (out && out.position === p.position ? out : pendingPlayers.find(x => x.position === p.position)) || null;
        const armed = ui.pendingBuyId === pid;
        return `<button type="button" class="vx-mp-addbtn ${armed ? 'is-armed' : ''}" data-vx-mp-buy="${pid}" title="${targetOut ? `Replace ${vxEsc(targetOut.name)} with ${vxEsc(p.name)}` : `Select ${vxEsc(p.name)} to bring in`}" aria-label="${targetOut ? `Replace ${vxEsc(targetOut.name)} with ${vxEsc(p.name)}` : `Select ${vxEsc(p.name)}`}">${armed ? '✓' : '+'}</button>`;
      };

      // Shared header (Discover | Price Watch | Availability | Search | Reset)
      const headerHtml = `
        <div class="vx-mp-toprow">
          <div class="vx-mp-tabs" role="tablist" aria-label="Market tabs">
            <button type="button" role="tab" class="vx-mp-tab ${ui.activeTab === 'discover' ? 'is-on' : ''}" data-vx-mp-tab="discover" aria-selected="${ui.activeTab === 'discover'}">Discover</button>
            <button type="button" role="tab" class="vx-mp-tab ${ui.activeTab === 'prices' ? 'is-on' : ''}" data-vx-mp-tab="prices" aria-selected="${ui.activeTab === 'prices'}">Price Watch</button>
            <button type="button" role="tab" class="vx-mp-tab ${ui.activeTab === 'avail' ? 'is-on' : ''}" data-vx-mp-tab="avail" aria-selected="${ui.activeTab === 'avail'}">Availability</button>
          </div>
          <div class="vx-mp-toptools">
            <div class="vx-mp-searchbox">
              <svg class="vx-mp-searchico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
              <input id="vxMpSearch" class="vx-mp-searchinput" type="search" placeholder="Search players..." aria-label="Search players" value="${vxEsc(mp.q || '')}">
              ${mp.q ? `<button type="button" class="vx-mp-clearsearch" id="vxMpClearQ" aria-label="Clear search">×</button>` : ''}
            </div>
            <button type="button" class="vx-mp-resetbtn" id="vxMpReset" title="Reset filters">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>
              <span>Reset</span>
            </button>
          </div>
        </div>
      `;

      const posSegHtml = `
        <div class="vx-mp-posseg" role="group" aria-label="Position filter">
          ${['ALL', 'GK', 'DEF', 'MID', 'FWD'].map(pk => {
            const label = pk === 'ALL' ? 'All' : pk;
            const dis = pendingPositions.size > 1
              ? (pk !== 'ALL' && !pendingPositions.has(pk))
              : Boolean(out && pk !== out.position);
            return `<button type="button" class="vx-mp-posbtn ${activePos === pk ? 'is-on' : ''}" data-vx-mp-pos="${pk}" ${dis ? 'disabled title="Locked to transfer position"' : ''}>${label}</button>`;
          }).join('')}
        </div>
      `;

      const teamSelectHtml = `
        <select id="vxMpTeam" class="vx-mp-ctlselect" aria-label="Filter by club">
          <option value="ALL" ${mp.team === 'ALL' ? 'selected' : ''}>Teams</option>
          ${teamsList.map(t => `<option value="${t.id}" ${String(mp.team) === String(t.id) ? 'selected' : ''}>${vxEsc(t.short)} · ${vxEsc(t.name)}</option>`).join('')}
        </select>
      `;

      let subcontrolsHtml = '';
      let bodyHtml = '';
      let footerCountText = '';
      let footerMidBtn = '';
      let currentPage = Math.max(0, Number(mp.page) || 0);
      let totalPages = 1;

      if (ui.activeTab === 'discover') {
        const priceChoices = [
          [200, 'Any £'],
          [160, '£16.0m'],
          [120, '£12.0m'],
          [100, '£10.0m'],
          [80, '£8.0m'],
          [65, '£6.5m'],
          [55, '£5.5m'],
          [45, '£4.5m'],
        ];
        const curMaxPrice = mp.maxPrice != null ? +mp.maxPrice : 200;
        if (!priceChoices.some(([v]) => v === curMaxPrice)) {
          priceChoices.push([curMaxPrice, `£${(curMaxPrice / 10).toFixed(1)}m`]);
          priceChoices.sort((a, b) => b[0] - a[0]);
        }

        const ownChoices = [100, 50, 30, 20, 10, 5];
        const curMaxOwn = mp.maxOwn != null ? +mp.maxOwn : 100;
        if (!ownChoices.includes(curMaxOwn)) ownChoices.push(curMaxOwn);
        ownChoices.sort((a, b) => b - a);

        const filtered = enriched.filter(p => {
          if (!matchesBase(p)) return false;
          if (p.status === 'u' && !q && (!out || +p.id !== +out.id)) return false;
          if (ui.scope === 'squad' && !owned.has(+p.id)) return false;
          if (ui.scope === 'other' && owned.has(+p.id)) return false;
          if (p.price_tenths != null && mp.maxPrice != null && +p.price_tenths > +mp.maxPrice && (!out || +p.id !== +out.id)) return false;
          if (mp.maxOwn != null && +mp.maxOwn < 100 && (num(p.selected_by_percent) ?? 101) > +mp.maxOwn && (!out || +p.id !== +out.id)) return false;
          if (ui.availOnly && p.status && p.status !== 'a' && (!out || +p.id !== +out.id)) return false;
          if (out) {
            if (owned.has(+p.id) && +p.id !== +out.id) return false;
            if (mp.withinBudget && availBudget !== null && p.price_tenths > availBudget && +p.id !== +out.id) return false;
          }
          return true;
        });

        const getDiscoverSortVal = (p) => {
          switch (ui.sortKey) {
            case 'avg_xp': return getAvgGwXpts(p, gws5);
            case 'last6': return getLast6Sum(p);
            case 'pts': return num(p.total_points);
            case 'price': return num(p.price_tenths);
            case 'own': return num(p.selected_by_percent);
            case 'name': return String(p.name || '');
            case 'gw_xp':
            default:
              return getNextGwXpts(p, w, true);
          }
        };

        const sortVals = new Map(filtered.map(p => [+p.id, getDiscoverSortVal(p)]));
        filtered.sort((a, b) => {
          if (out) {
            if (+a.id === +out.id) return -1;
            if (+b.id === +out.id) return 1;
          }
          const av = sortVals.get(+a.id);
          const bv = sortVals.get(+b.id);
          if (av === null || av === undefined) return (bv === null || bv === undefined) ? 0 : 1;
          if (bv === null || bv === undefined) return -1;
          if (typeof av === 'string' && typeof bv === 'string') return ui.sortDir * av.localeCompare(bv);
          const diff = Number(av) - Number(bv);
          if (Math.abs(diff) > 1e-9) return ui.sortDir * diff;
          return (getNextGwXpts(b, w, true) ?? -1) - (getNextGwXpts(a, w, true) ?? -1);
        });

        const pageSize = 30;
        totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
        currentPage = Math.max(0, Math.min(currentPage, totalPages - 1));
        mp.page = currentPage;
        const shown = filtered.slice(currentPage * pageSize, (currentPage + 1) * pageSize);

        const sortLabels = {
          gw_xp: `GW${w.gw} xP`,
          avg_xp: '5GW Avg xP',
          last6: 'Last 6 pts',
          pts: 'Season pts',
          price: 'Price',
          own: 'Ownership',
          name: 'Name',
        };

        const ctxLeft = pendingPlayers.length > 1
          ? `<div class="vx-mp-ctxreplace">
              <span><strong>${pendingPlayers.length} open slots</strong> (${pendingPlayers.map(x => vxEsc(x.name)).join(', ')}) · Bank <b class="${w.bank < 0 ? 'mp-danger' : 'mp-positive'}">${vxEsc(vxPlanMoney(w.bank))}</b></span>
            </div>
            <label class="vx-mp-checkinline"><input type="checkbox" id="vxMpWithinBudget" ${mp.withinBudget ? 'checked' : ''}> Within budget</label>`
          : out
            ? `<div class="vx-mp-ctxreplace">
                <span>Replacing <strong>${vxEsc(out.name)}</strong> · Budget <b class="${availBudget < 0 ? 'mp-danger' : 'mp-positive'}">${vxEsc(vxPlanMoney(availBudget))}</b></span>
                <button type="button" class="vx-mp-ctxcancel" id="vxMpCancelOut" title="Restore ${vxEsc(out.name)}">✕</button>
              </div>
              <label class="vx-mp-checkinline"><input type="checkbox" id="vxMpWithinBudget" ${mp.withinBudget ? 'checked' : ''}> Within budget</label>`
            : pendingCand
              ? `<div class="vx-mp-ctxreplace">
                  <span>Tap a <b>${vxEsc(pendingCand.position)}</b> on pitch to replace with <strong>${vxEsc(pendingCand.name)}</strong></span>
                  <button type="button" class="vx-mp-ctxcancel" id="vxMpCancelPending" title="Cancel selection">✕</button>
                </div>`
              : `<span class="vx-mp-ctxhint">Click a pitch player or <b>+</b> to replace</span>`;

        subcontrolsHtml = `
          <div class="vx-mp-filterrow">
            ${posSegHtml}
            <span class="vx-mp-vdiv" aria-hidden="true"></span>
            <select id="vxMpMaxPriceSel" class="vx-mp-ctlselect" aria-label="Maximum price">
              ${priceChoices.map(([v, l]) => `<option value="${v}" ${curMaxPrice === v ? 'selected' : ''}>${vxEsc(l)}</option>`).join('')}
            </select>
            <select id="vxMpMaxOwnSel" class="vx-mp-ctlselect" aria-label="Maximum ownership">
              ${ownChoices.map(v => `<option value="${v}" ${curMaxOwn === v ? 'selected' : ''}>Own ≤${v}%</option>`).join('')}
            </select>
            ${teamSelectHtml}
            <details id="vxMpColsDrop" class="vx-mp-colsdrop" ${prevColsOpen ? 'open' : ''}>
              <summary class="vx-mp-colsbtn">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>
                <span>Columns</span>
              </summary>
              <div class="vx-mp-colsmenu">
                <label>Scope
                  <select id="vxMpScope">
                    <option value="all" ${ui.scope === 'all' ? 'selected' : ''}>All Players</option>
                    <option value="other" ${ui.scope === 'other' ? 'selected' : ''}>Not in Squad</option>
                    <option value="squad" ${ui.scope === 'squad' ? 'selected' : ''}>My Squad</option>
                  </select>
                </label>
                <label>xP metric
                  <select id="vxMpXpMode">
                    <option value="gw" ${ui.xpMode === 'gw' ? 'selected' : ''}>GW${w.gw} xP</option>
                    <option value="avg5" ${ui.xpMode === 'avg5' ? 'selected' : ''}>5-GW Avg xP</option>
                  </select>
                </label>
                <label class="vx-mp-check"><input type="checkbox" id="vxMpAvailOnly" ${ui.availOnly ? 'checked' : ''}> Available only</label>
                <label class="vx-mp-check"><input type="checkbox" id="vxMpL6Compact" ${ui.l6Compact ? 'checked' : ''}> Compact L6 nums</label>
              </div>
            </details>
          </div>
          <div class="vx-mp-ctxrow ${out || pendingCand ? 'is-active' : ''}">
            <div class="vx-mp-ctxleft">${ctxLeft}</div>
            <div class="vx-mp-ctxright">
              <div class="vx-mp-sortwrap">
                <select id="vxMpDiscoverSort" class="vx-mp-ctlselect vx-mp-sortselect" aria-label="Sort players">
                  ${Object.entries(sortLabels).map(([k, l]) => `<option value="${k}" ${ui.sortKey === k ? 'selected' : ''}>Sort: ${vxEsc(l)}</option>`).join('')}
                </select>
                <button type="button" id="vxMpSortDirBtn" class="vx-mp-sortdir" title="Toggle sort direction" aria-label="Toggle sort direction">${ui.sortDir < 0 ? '↓' : '↑'}</button>
              </div>
              <strong class="vx-mp-cnttxt">${filtered.length} players</strong>
            </div>
          </div>
        `;

        const xpGwsNext3 = [1, 2, 3].map(offset => {
          const wkObj = (mp.weeks || [])[w.i + offset];
          const g = wkObj?.gw ?? (Number(w.gw) + offset);
          return (Number.isFinite(g) && g >= 1 && g <= 38) ? g : null;
        });

        const cardsHtml = shown.map((p, idx) => {
          const isCurrent = Boolean(owned.has(+p.id));
          const clubConflict = (clubs.get(+p.team_id) || 0) >= 3 && !owned.has(+p.id);
          const alreadySold = Boolean(out && sold.has(+p.id) && !pendingSet.has(+p.id) && !replaceOriginIds.has(+p.id));
          const noOpenSlot = pendingPositions.size > 0 && !pendingPositions.has(p.position) && !pendingSet.has(+p.id);
          const isBlocked = Boolean(!isCurrent && !pendingSet.has(+p.id) && (clubConflict || alreadySold || noOpenSlot));
          const priceTxt = p.price_tenths != null ? `£${(Number(p.price_tenths) / 10).toFixed(1)}m` : '—';
          const ownVal = num(p.selected_by_percent ?? p.ownership);
          const ownTxt = ownVal !== null ? `${ownVal.toFixed(1)}%` : '—';
          const xpVal = ui.xpMode === 'avg5' ? getAvgGwXpts(p, gws5) : getNextGwXpts(p, w, true);
          const xpTxt = xpVal !== null && Number.isFinite(xpVal) ? xpVal.toFixed(1) : '—';
          const xpCls = xpVal !== null && xpVal >= 5 ? 'is-hi' : xpVal !== null && xpVal >= 3.5 ? 'is-mid' : '';
          const totPts = num(p.total_points);
          const totTxt = totPts !== null ? String(Math.round(totPts)) : '—';
          const xpCells3 = xpGwsNext3.map(g => {
            if (!g) return `<div class="vx-mp-d-xpcell"><strong>—</strong></div>`;
            const v = getNextGwXpts(p, { gw: g }, false);
            const txt = v !== null && Number.isFinite(v) ? v.toFixed(1) : '—';
            const cls = v !== null && v >= 5 ? 'is-hi' : v !== null && v >= 3.5 ? 'is-mid' : '';
            return `<div class="vx-mp-d-xpcell ${cls}" title="GW${g} projected xP: ${txt}"><strong>${vxEsc(txt)}</strong></div>`;
          }).join('');

          return `
            <div class="vx-mp-d-row ${isCurrent ? 'is-current' : ''} ${isBlocked ? 'is-blocked' : ''}" data-vx-mp-card="${+p.id}">
              <div class="vx-mp-d-player" data-vx-mp-prof="${+p.id}" role="button" tabindex="0" title="Open ${vxEsc(p.name)} details">
                ${avatarMarkup(p)}
                <div class="vx-mp-d-pmeta">
                  <div class="vx-mp-d-pname">${vxStatusHtml(p)}<strong>${vxEsc(p.name)}</strong></div>
                  <div class="vx-mp-d-psub">${clubLogoMarkup(p)}<span>${vxEsc(formatPosShort(p.position))}</span></div>
                </div>
              </div>
              <div class="vx-mp-d-own" title="Ownership: ${vxEsc(ownTxt)}">
                <strong>${vxEsc(ownTxt)}</strong>
              </div>
              <div class="vx-mp-d-price">
                <strong>${vxEsc(priceTxt)}</strong>
              </div>
              <div class="vx-mp-d-fx">
                ${renderCompactFx3(p, gws3, st)}
              </div>
              <div class="vx-mp-d-pts" title="Season total points: ${vxEsc(totTxt)}">
                <strong>${vxEsc(totTxt)}</strong>
              </div>
              <div class="vx-mp-d-xp ${xpCls}" title="${ui.xpMode === 'avg5' ? '5-GW average xP' : `GW${w.gw} projected xP`}: ${vxEsc(xpTxt)}">
                <strong>${vxEsc(xpTxt)}</strong>
              </div>
              ${xpCells3}
              <div class="vx-mp-d-l6wrap">
                ${renderLast6Block(p, idx, ui.l6Compact)}
              </div>
              <div class="vx-mp-d-act">
                ${renderActionCell(p, false)}
              </div>
            </div>
          `;
        }).join('') || `<div class="vx-mp-empty">No matching players. Try clearing search or resetting filters.</div>`;

        const fxHeadLabel = gws3.length === 1 ? `GW${gws3[0]}` : (gws3.length ? `GW${gws3[0]}–${gws3[gws3.length - 1]}` : 'Fixtures');
        const xpHeadLabel = ui.xpMode === 'avg5' ? '5GW' : `GW${w.gw}`;
        const xpHead3 = xpGwsNext3.map(g => `<span class="vx-mp-d-xph" title="${g ? `GW${g} projected xP` : 'No gameweek'}">${g ? `GW${g}` : '—'}</span>`).join('');
        const discoverHeadHtml = shown.length ? `
          <div class="vx-mp-d-colhead" aria-hidden="true">
            <span>Player</span>
            <span>Own %</span>
            <span>Price</span>
            <span>${vxEsc(fxHeadLabel)}</span>
            <span>Tot Pts</span>
            <span>${vxEsc(xpHeadLabel)}</span>
            ${xpHead3}
            <span>Last 6</span>
            <span>Action</span>
          </div>
        ` : '';

        bodyHtml = `<div class="vx-mp-scroll" tabindex="0" aria-label="Discover players list">${discoverHeadHtml}<div class="vx-mp-d-list">${cardsHtml}</div></div>`;
        footerCountText = `${filtered.length} players · Page ${currentPage + 1} of ${totalPages}`;
        footerMidBtn = `<button type="button" class="vx-mp-foot-link" data-vx-mp-nav="prices" title="Go to Prices page">Injuries</button>`;
      } else if (ui.activeTab === 'prices') {
        const pool = enriched.filter(p => {
          if (!matchesBase(p)) return false;
          if (p.status === 'u' && !q && (!out || +p.id !== +out.id)) return false;
          if (ui.pwScope === 'squad' && !owned.has(+p.id)) return false;
          if (out && owned.has(+p.id) && +p.id !== +out.id) return false;
          if (out && mp.withinBudget && availBudget !== null && p.price_tenths > availBudget) return false;
          return true;
        }).map(p => ({ p, _pm: getPriceMoveInfo(p) }));

        const risersAll = pool.filter(x => x._pm.dir > 0 && x._pm.significant);
        const fallersAll = pool.filter(x => x._pm.dir < 0 && x._pm.significant);

        const filterMoves = (arr) => arr.filter(x => {
          if (x._pm.confirmed && !ui.pwShowConf) return false;
          if (!x._pm.confirmed && !ui.pwShowPred) return false;
          if (ui.pwBand === 'high' && x._pm.chance < 40) return false;
          return true;
        });

        const risers = filterMoves(risersAll);
        const fallers = filterMoves(fallersAll);

        const sortMoves = (arr) => {
          arr.sort((a, b) => {
            if (ui.pwSort === 'net') return Math.abs(b._pm.net) - Math.abs(a._pm.net) || (b._pm.chance - a._pm.chance);
            if (ui.pwSort === 'price') return (num(b.p.price_tenths) ?? 0) - (num(a.p.price_tenths) ?? 0);
            return (b._pm.chance - a._pm.chance) || (Math.abs(b._pm.net) - Math.abs(a._pm.net));
          });
        };
        sortMoves(risers);
        sortMoves(fallers);

        const perSide = 25; // Up to 25 risers on left half + 25 fallers on right half = 50 players/page
        const totalMovers = risers.length + fallers.length;
        totalPages = Math.max(1, Math.ceil(Math.max(risers.length, fallers.length) / perSide));
        currentPage = Math.max(0, Math.min(currentPage, totalPages - 1));
        mp.page = currentPage;
        const shownRises = risers.slice(currentPage * perSide, (currentPage + 1) * perSide);
        const shownFalls = fallers.slice(currentPage * perSide, (currentPage + 1) * perSide);
        ensurePriceClockTicking();

        subcontrolsHtml = `
          <div class="vx-mp-filterrow">
            ${posSegHtml}
            <span class="vx-mp-vdiv" aria-hidden="true"></span>
            ${teamSelectHtml}
            <select id="vxMpPwSortTop" class="vx-mp-ctlselect" aria-label="Sort price movers">
              <option value="chance" ${ui.pwSort === 'chance' ? 'selected' : ''}>Sort: Change probability</option>
              <option value="net" ${ui.pwSort === 'net' ? 'selected' : ''}>Sort: Net transfers</option>
              <option value="price" ${ui.pwSort === 'price' ? 'selected' : ''}>Sort: Price</option>
            </select>
            <select id="vxMpPwScope" class="vx-mp-ctlselect" aria-label="Squad scope">
              <option value="all" ${ui.pwScope === 'all' ? 'selected' : ''}>GW${w.gw} All PL</option>
              <option value="squad" ${ui.pwScope === 'squad' ? 'selected' : ''}>My Squad</option>
            </select>
          </div>
          ${out ? `
            <div class="vx-mp-ctxrow is-active">
              <div class="vx-mp-ctxleft">
                <div class="vx-mp-ctxreplace">
                  <span>${pendingPlayers.length > 1 ? `<strong>${pendingPlayers.length} open slots</strong> · Bank <b class="${w.bank < 0 ? 'mp-danger' : 'mp-positive'}">${vxEsc(vxPlanMoney(w.bank))}</b>` : `Replacing <strong>${vxEsc(out.name)}</strong> · Budget <b class="${availBudget < 0 ? 'mp-danger' : 'mp-positive'}">${vxEsc(vxPlanMoney(availBudget))}</b>`}</span>
                  <button type="button" class="vx-mp-ctxcancel" id="vxMpCancelOut" title="Cancel replacement">✕</button>
                </div>
              </div>
              <div class="vx-mp-ctxright"><strong class="vx-mp-cnttxt">${totalMovers} players</strong></div>
            </div>
          ` : pendingCand ? `
            <div class="vx-mp-ctxrow is-active">
              <div class="vx-mp-ctxleft">
                <div class="vx-mp-ctxreplace">
                  <span>Tap a <b>${vxEsc(pendingCand.position)}</b> on pitch to replace with <strong>${vxEsc(pendingCand.name)}</strong></span>
                  <button type="button" class="vx-mp-ctxcancel" id="vxMpCancelPending">✕</button>
                </div>
              </div>
              <div class="vx-mp-ctxright"><strong class="vx-mp-cnttxt">${totalMovers} players</strong></div>
            </div>
          ` : ''}
          ${renderPriceMovementsChart(risersAll, fallersAll, w)}
          <div class="vx-mp-pw-checkrow">
            <label class="vx-mp-checkchip ${ui.pwShowPred ? 'is-on' : ''}"><input type="checkbox" id="vxMpPwPred" ${ui.pwShowPred ? 'checked' : ''}> Predicted</label>
            <label class="vx-mp-checkchip ${ui.pwShowConf ? 'is-on' : ''}"><input type="checkbox" id="vxMpPwConf" ${ui.pwShowConf ? 'checked' : ''}> Confirmed</label>
            <span class="vx-mp-vdiv" aria-hidden="true"></span>
            <select id="vxMpPwSortMid" class="vx-mp-ctlselect" aria-label="Sort price movers">
              <option value="chance" ${ui.pwSort === 'chance' ? 'selected' : ''}>Sort: Change probability</option>
              <option value="net" ${ui.pwSort === 'net' ? 'selected' : ''}>Sort: Net transfers</option>
              <option value="price" ${ui.pwSort === 'price' ? 'selected' : ''}>Sort: Price</option>
            </select>
          </div>
        `;

        const renderMoveHalf = (title, sub, tone, list, totalSide, withClock) => {
          const rows = list.map((item) => {
            const { p, _pm } = item;
            const priceTxt = p.price_tenths != null ? `£${(Number(p.price_tenths) / 10).toFixed(1)}m` : '—';
            const deltaVal = _pm.confirmed ? _pm.costDelta : (tone === 'rise' ? 0.1 : -0.1);
            const deltaTxt = `${deltaVal >= 0 ? '+' : '−'}£${Math.abs(deltaVal).toFixed(1)}m`;
            const pct = Math.max(4, Math.min(100, Math.round(_pm.chance)));
            return `
              <div class="vx-mp-pw-row is-compact ${out && +p.id === +out.id ? 'is-current' : ''}">
                <div class="vx-mp-pw-player" data-vx-mp-prof="${+p.id}" role="button" tabindex="0">
                  ${avatarMarkup(p)}
                  <div class="vx-mp-d-pmeta">
                    <div class="vx-mp-d-pname">${vxStatusHtml(p)}<strong>${vxEsc(p.name)}</strong></div>
                    <div class="vx-mp-d-psub">${clubLogoMarkup(p)}<span>${vxEsc(formatPosShort(p.position))}</span></div>
                  </div>
                </div>
                <div class="vx-mp-pw-pricecol">
                  <strong>${vxEsc(priceTxt)}</strong>
                  <span class="vx-mp-deltabadge is-${tone}${_pm.confirmed ? ' is-conf' : ''}" title="${_pm.confirmed ? 'Confirmed GW change' : 'Projected change'}">${vxEsc(deltaTxt)}</span>
                </div>
                <div class="vx-mp-pw-chancecol">
                  <div class="vx-mp-pw-chancetop">
                    <span>${pct}%</span>
                    <div class="vx-mp-pw-bar is-${tone}"><i style="width:${pct}%"></i></div>
                  </div>
                  <div class="vx-mp-pw-net is-${tone}">${vxEsc(formatSignedInt(_pm.net))}</div>
                </div>
                <div class="vx-mp-pw-act">${renderActionCell(p, false, true)}</div>
              </div>
            `;
          }).join('') || `<div class="vx-mp-empty-inline">No players match current filters.</div>`;

          const headRight = withClock
            ? `<span class="vx-mp-pw-clock" title="Next official FPL nightly price change (01:30 UK · Live API clock)"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg><b data-vx-pw-countdown>${vxEsc(formatPriceCountdown())}</b><small>01:30 UK</small></span>`
            : `<span class="vx-mp-pw-cnt">${totalSide}</span>`;

          return `
            <section class="vx-mp-pw-card is-${tone}">
              <div class="vx-mp-pw-cardhead is-${tone}">
                <div class="vx-mp-pw-headtop">
                  <div class="vx-mp-pw-cardtitle">
                    <span class="vx-mp-bar-accent is-${tone}" aria-hidden="true"></span>
                    <strong>${vxEsc(title)}</strong>
                  </div>
                  ${headRight}
                </div>
                <em class="vx-mp-pw-sub">(${vxEsc(sub)})</em>
              </div>
              <div class="vx-mp-pw-colhead is-compact">
                <span>Player</span>
                <span>Price / Δ</span>
                <span>Chance / Net</span>
                <span></span>
              </div>
              <div class="vx-mp-pw-rows">${rows}</div>
            </section>
          `;
        };

        bodyHtml = `
          <div class="vx-mp-scroll" tabindex="0" aria-label="Price watch risers and fallers">
            <div class="vx-mp-pw-split">
              ${renderMoveHalf('Likely rises', 'prices expected to increase', 'rise', shownRises, risers.length, true)}
              ${renderMoveHalf('Likely falls', 'prices expected to decrease', 'fall', shownFalls, fallers.length, false)}
            </div>
          </div>
        `;
        footerCountText = `${totalMovers} players · Page ${currentPage + 1} of ${totalPages}`;
        footerMidBtn = `<button type="button" class="vx-mp-foot-link" data-vx-mp-nav="prices" title="Go to Prices page">Injuries</button>`;
      } else {
        // Availability tab
        const baseAvailPool = enriched.filter(p => {
          if (!matchesBase(p)) return false;
          if (p.status === 'u' && !q) return false;
          if (ui.avSquadOnly && !owned.has(+p.id)) return false;
          return true;
        });

        const parsedPool = [];
        const counts = { out: 0, doubtful: 0, suspended: 0, returning: 0 };
        for (const p of baseAvailPool) {
          const av = parseAvailInfo(p);
          if (!av.group) continue;
          counts[av.group] += 1;
          if (ui.avStatus !== 'all' && av.group !== ui.avStatus) continue;
          parsedPool.push({ p, av });
        }

        const groupOrder = { returning: 0, suspended: 1, out: 2, doubtful: 3 };
        parsedPool.sort((a, b) => {
          if (ui.avSort === 'own') return (num(b.p.selected_by_percent) ?? -1) - (num(a.p.selected_by_percent) ?? -1);
          if (ui.avSort === 'severity') {
            const sev = { out: 0, suspended: 1, doubtful: 2, returning: 3 };
            const gd = sev[a.av.group] - sev[b.av.group];
            if (gd !== 0) return gd;
            return (num(b.p.selected_by_percent) ?? 0) - (num(a.p.selected_by_percent) ?? 0);
          }
          const ga = groupOrder[a.av.group];
          const gb = groupOrder[b.av.group];
          if (ga !== gb) return ga - gb;
          const ak = a.av.expectedReturn !== 'Unknown' ? 0 : 1;
          const bk = b.av.expectedReturn !== 'Unknown' ? 0 : 1;
          if (ak !== bk) return ak - bk;
          return (num(b.p.selected_by_percent) ?? 0) - (num(a.p.selected_by_percent) ?? 0);
        });

        const buckets = { out: [], doubtful: [], suspended: [], returning: [] };
        for (const item of parsedPool) {
          if (buckets[item.av.group]) buckets[item.av.group].push(item);
        }

        const perGroup = ui.avStatus === 'all' ? 16 : 36;
        const maxGroupLen = Math.max(
          buckets.out.length,
          buckets.doubtful.length,
          buckets.suspended.length,
          buckets.returning.length,
          1
        );
        totalPages = Math.max(1, Math.ceil(maxGroupLen / perGroup));
        currentPage = Math.max(0, Math.min(currentPage, totalPages - 1));
        mp.page = currentPage;

        subcontrolsHtml = `
          <div class="vx-mp-filterrow">
            ${posSegHtml}
            <span class="vx-mp-vdiv" aria-hidden="true"></span>
            ${teamSelectHtml}
            <select id="vxMpAvStatus" class="vx-mp-ctlselect" aria-label="Status filter">
              <option value="all" ${ui.avStatus === 'all' ? 'selected' : ''}>Status: All</option>
              <option value="out" ${ui.avStatus === 'out' ? 'selected' : ''}>Out</option>
              <option value="doubtful" ${ui.avStatus === 'doubtful' ? 'selected' : ''}>Doubtful</option>
              <option value="suspended" ${ui.avStatus === 'suspended' ? 'selected' : ''}>Suspended</option>
              <option value="returning" ${ui.avStatus === 'returning' ? 'selected' : ''}>Returning</option>
            </select>
            <select id="vxMpAvSort" class="vx-mp-ctlselect" aria-label="Sort availability">
              <option value="return" ${ui.avSort === 'return' ? 'selected' : ''}>Sort: Expected return</option>
              <option value="severity" ${ui.avSort === 'severity' ? 'selected' : ''}>Sort: Severity</option>
              <option value="own" ${ui.avSort === 'own' ? 'selected' : ''}>Sort: Ownership</option>
            </select>
          </div>
          ${out ? `
            <div class="vx-mp-ctxrow is-active">
              <div class="vx-mp-ctxleft">
                <div class="vx-mp-ctxreplace">
                  <span>${pendingPlayers.length > 1 ? `<strong>${pendingPlayers.length} open slots</strong> · Bank <b class="${w.bank < 0 ? 'mp-danger' : 'mp-positive'}">${vxEsc(vxPlanMoney(w.bank))}</b>` : `Replacing <strong>${vxEsc(out.name)}</strong> · Budget <b class="${availBudget < 0 ? 'mp-danger' : 'mp-positive'}">${vxEsc(vxPlanMoney(availBudget))}</b>`}</span>
                  <button type="button" class="vx-mp-ctxcancel" id="vxMpCancelOut">✕</button>
                </div>
              </div>
              <div class="vx-mp-ctxright"><strong class="vx-mp-cnttxt">${parsedPool.length} players</strong></div>
            </div>
          ` : ''}
          <div class="vx-mp-av-sumbar">
            <div class="vx-mp-av-counts">
              <span class="vx-mp-bar-accent is-amber" aria-hidden="true"></span>
              <button type="button" class="vx-mp-av-pill is-out ${ui.avStatus === 'out' ? 'is-on' : ''}" data-vx-mp-avpill="out">Out: <b>${counts.out}</b></button>
              <button type="button" class="vx-mp-av-pill is-doubtful ${ui.avStatus === 'doubtful' ? 'is-on' : ''}" data-vx-mp-avpill="doubtful">Doubtful: <b>${counts.doubtful}</b></button>
              <button type="button" class="vx-mp-av-pill is-suspended ${ui.avStatus === 'suspended' ? 'is-on' : ''}" data-vx-mp-avpill="suspended">Suspended: <b>${counts.suspended}</b></button>
              <button type="button" class="vx-mp-av-pill is-returning ${ui.avStatus === 'returning' ? 'is-on' : ''}" data-vx-mp-avpill="returning">Returning: <b>${counts.returning}</b></button>
            </div>
            <label class="vx-mp-switchwrap">
              <span>In my squad</span>
              <input type="checkbox" id="vxMpAvSwitch" ${ui.avSquadOnly ? 'checked' : ''}>
              <span class="vx-mp-switchtrack" aria-hidden="true"><i></i></span>
            </label>
          </div>
          <div class="vx-mp-pw-checkrow">
            <label class="vx-mp-checkchip ${!ui.avSquadOnly ? 'is-on' : ''}"><input type="radio" name="vxMpAvScope" value="all" ${!ui.avSquadOnly ? 'checked' : ''}> All updates</label>
            <label class="vx-mp-checkchip ${ui.avSquadOnly ? 'is-on' : ''}"><input type="radio" name="vxMpAvScope" value="squad" ${ui.avSquadOnly ? 'checked' : ''}> My squad</label>
            <span class="vx-mp-av-rightnote">${parsedPool.length} flagged players</span>
          </div>
        `;

        const renderAvailSection = (key, title, sub) => {
          const allItems = buckets[key] || [];
          const items = allItems.slice(currentPage * perGroup, (currentPage + 1) * perGroup);
          if (!items.length && ui.avStatus === 'all') {
            return `
              <section class="vx-mp-av-card is-${key}">
                <div class="vx-mp-av-cardhead is-${key}">
                  <span class="vx-mp-bar-accent is-${key}" aria-hidden="true"></span>
                  <strong>${vxEsc(title)}</strong>
                  <em>(${vxEsc(sub)})</em>
                </div>
                <div class="vx-mp-empty-inline">None</div>
              </section>
            `;
          }
          if (!items.length) return '';

          const rowsHtml = items.map(({ p, av }) => {
            const pctHtml = av.barPct !== null
              ? `<div class="vx-mp-av-fitline"><span class="vx-mp-av-badge is-${key}">${vxEsc(av.statusLabel)} ${av.barPct}%</span><div class="vx-mp-av-bar is-${key}"><i style="width:${av.barPct}%"></i></div></div>`
              : `<div class="vx-mp-av-fitline"><span class="vx-mp-av-badge is-${key}">${vxEsc(av.statusLabel)}</span><small>${vxEsc(av.subPctText)}</small></div>`;
            return `
              <div class="vx-mp-av-row is-compact">
                <div class="vx-mp-av-player" data-vx-mp-prof="${+p.id}" role="button" tabindex="0">
                  ${avatarMarkup(p)}
                  <div class="vx-mp-d-pmeta">
                    <div class="vx-mp-d-pname"><strong>${vxEsc(p.name)}</strong></div>
                    <div class="vx-mp-d-psub">${clubLogoMarkup(p)}<span>${vxEsc(formatPosShort(p.position))}</span></div>
                  </div>
                </div>
                <div class="vx-mp-av-midcol" title="${vxEsc(p.news || av.reason)}">
                  ${pctHtml}
                  <div class="vx-mp-av-reasonline"><strong>${vxEsc(av.reason)}</strong></div>
                </div>
                <div class="vx-mp-av-ret">
                  <small>Return</small>
                  <strong>${vxEsc(av.expectedReturn)}</strong>
                </div>
                <div class="vx-mp-av-act">${renderActionCell(p, true, true)}</div>
              </div>
            `;
          }).join('');

          return `
            <section class="vx-mp-av-card is-${key}">
              <div class="vx-mp-av-cardhead is-${key}">
                <span class="vx-mp-bar-accent is-${key}" aria-hidden="true"></span>
                <strong>${vxEsc(title)}</strong>
                <em>(${vxEsc(sub)})</em>
                <span class="vx-mp-pw-cnt">${allItems.length}</span>
              </div>
              <div class="vx-mp-av-rows">${rowsHtml}</div>
            </section>
          `;
        };

        let avSectionsHtml = '';
        if (ui.avStatus === 'all') {
          avSectionsHtml = `
            <div class="vx-mp-av-split">
              <div class="vx-mp-av-col is-left">
                ${renderAvailSection('returning', 'Returning', 'close to a return')}
                ${renderAvailSection('suspended', 'Suspended', 'due to a ban')}
              </div>
              <div class="vx-mp-av-col is-right">
                ${renderAvailSection('out', 'Out', 'currently unavailable')}
                ${renderAvailSection('doubtful', 'Doubtful', 'risk of not playing')}
              </div>
            </div>
          `;
        } else {
          const singleMap = {
            out: ['Out', 'currently unavailable'],
            doubtful: ['Doubtful', 'a risk of not playing'],
            suspended: ['Suspended', 'not available due to a ban'],
            returning: ['Returning', 'close to a return'],
          };
          const meta = singleMap[ui.avStatus] || ['Players', 'flagged'];
          avSectionsHtml = `<div class="vx-mp-av-sections">${renderAvailSection(ui.avStatus, meta[0], meta[1]) || `<div class="vx-mp-empty">No flagged players match the selected filters.</div>`}</div>`;
        }

        bodyHtml = `
          <div class="vx-mp-scroll" tabindex="0" aria-label="Availability injury and suspension list">
            ${parsedPool.length ? avSectionsHtml : `<div class="vx-mp-empty">No flagged players match the selected filters.</div>`}
          </div>
        `;
        footerCountText = `${parsedPool.length} players · Page ${currentPage + 1} of ${totalPages}`;
        footerMidBtn = `<button type="button" class="vx-mp-foot-link" data-vx-mp-nav="press" title="Go to Press & Team News">Press</button>`;
      }

      const footerHtml = `
        <div class="vx-mp-panel-foot">
          <span class="vx-mp-foot-count">${vxEsc(footerCountText)}</span>
          <div class="vx-mp-foot-actions">
            ${footerMidBtn}
            <button type="button" class="vx-mp-pagebtn" id="vxMpPrev" ${currentPage <= 0 ? 'disabled' : ''}>‹ Previous</button>
            <button type="button" class="vx-mp-pagebtn is-next" id="vxMpNext" ${currentPage >= totalPages - 1 ? 'disabled' : ''}>Next ›</button>
          </div>
        </div>
      `;

      marketEl.innerHTML = `
        <div class="vx-mp-panel">
          ${headerHtml}
          ${subcontrolsHtml}
          ${bodyHtml}
          ${footerHtml}
        </div>
      `;

      updatePitchPendingHighlights(pendingCand, out);

      const planRoot = document.getElementById('manualplan');
      const shellEl = planRoot?.querySelector('.mp-shell');
      if (planRoot && shellEl) {
        let bottomRow = planRoot.querySelector('#vxMpBottomRow');
        if (!bottomRow) {
          bottomRow = document.createElement('div');
          bottomRow.id = 'vxMpBottomRow';
          bottomRow.className = 'vx-mp-bottomrow';
          shellEl.insertAdjacentElement('afterend', bottomRow);
        }
        bottomRow.innerHTML = `<button type="button" id="vxMpAllPlayers" class="vx-mp-allplayers-tab">INSIGHTS →</button>`;
        bottomRow.querySelector('#vxMpAllPlayers')?.addEventListener('click', () => {
          activateTab('players');
        });
      }

      const nextSearch = marketEl.querySelector('#vxMpSearch');
      if (hadSearchFocus && nextSearch) {
        nextSearch.focus({ preventScroll: true });
        if (selStart !== null && selEnd !== null) {
          try { nextSearch.setSelectionRange(selStart, selEnd); } catch (_e) {}
        }
      }
      const nextScroll = marketEl.querySelector('.vx-mp-scroll');
      if (nextScroll) {
        nextScroll.scrollTop = enteringReplace ? 0 : prevScrollTop;
      }

      // Wire Tabs
      marketEl.querySelectorAll('[data-vx-mp-tab]').forEach(btn => {
        btn.addEventListener('click', () => {
          const nextTab = btn.dataset.vxMpTab;
          if (!nextTab || nextTab === ui.activeTab) return;
          ui.activeTab = nextTab;
          mp.page = 0;
          renderUpgradedMarket();
        });
      });

      // Wire Search & Reset
      nextSearch?.addEventListener('input', () => {
        mp.q = nextSearch.value;
        mp.page = 0;
        clearTimeout(ui._searchTimer);
        ui._searchTimer = setTimeout(() => {
          ui._searchTimer = 0;
          if (document.querySelector('#manualplan.active')) renderUpgradedMarket();
        }, 90);
      });
      marketEl.querySelector('#vxMpClearQ')?.addEventListener('click', () => {
        mp.q = '';
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpReset')?.addEventListener('click', () => {
        mp.q = '';
        mp.pos = out ? out.position : 'ALL';
        mp.team = 'ALL';
        mp.maxPrice = 200;
        mp.maxOwn = 100;
        mp.withinBudget = false;
        mp.page = 0;
        ui.scope = 'all';
        ui.sortKey = 'gw_xp';
        ui.sortDir = -1;
        ui.xpMode = 'gw';
        ui.availOnly = false;
        ui.l6Compact = false;
        ui.pwShowPred = true;
        ui.pwShowConf = true;
        ui.pwSort = 'chance';
        ui.pwScope = 'all';
        ui.pwBand = 'all';
        ui.avStatus = 'all';
        ui.avSort = 'return';
        ui.avSquadOnly = false;
        ui.pendingBuyId = 0;
        renderUpgradedMarket();
      });

      // Wire shared Pos & Team filters
      marketEl.querySelectorAll('[data-vx-mp-pos]').forEach(btn => {
        btn.addEventListener('click', () => {
          if (out && pendingPositions.size <= 1) return;
          mp.pos = btn.dataset.vxMpPos || 'ALL';
          mp.page = 0;
          renderUpgradedMarket();
        });
      });
      marketEl.querySelector('#vxMpTeam')?.addEventListener('change', (e) => {
        mp.team = e.target.value;
        mp.page = 0;
        renderUpgradedMarket();
      });

      // Wire Cancel Replace / Pending
      marketEl.querySelector('#vxMpCancelOut')?.addEventListener('click', () => {
        if (typeof window.mpCancelReplace === 'function') window.mpCancelReplace();
      });
      marketEl.querySelector('#vxMpCancelPending')?.addEventListener('click', () => {
        ui.pendingBuyId = 0;
        renderUpgradedMarket();
      });

      // Wire Discover controls
      marketEl.querySelector('#vxMpMaxPriceSel')?.addEventListener('change', (e) => {
        mp.maxPrice = Number(e.target.value) || 200;
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpMaxOwnSel')?.addEventListener('change', (e) => {
        mp.maxOwn = Number(e.target.value) || 100;
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpScope')?.addEventListener('change', (e) => {
        ui.scope = e.target.value;
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpXpMode')?.addEventListener('change', (e) => {
        ui.xpMode = e.target.value === 'avg5' ? 'avg5' : 'gw';
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpAvailOnly')?.addEventListener('change', (e) => {
        ui.availOnly = e.target.checked;
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpL6Compact')?.addEventListener('change', (e) => {
        ui.l6Compact = e.target.checked;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpWithinBudget')?.addEventListener('change', (e) => {
        mp.withinBudget = e.target.checked;
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpDiscoverSort')?.addEventListener('change', (e) => {
        const k = e.target.value;
        ui.sortKey = k;
        ui.sortDir = k === 'name' ? 1 : -1;
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpSortDirBtn')?.addEventListener('click', () => {
        ui.sortDir *= -1;
        mp.page = 0;
        renderUpgradedMarket();
      });

      // Wire Price Watch controls
      marketEl.querySelectorAll('[data-vx-mp-pwband]').forEach(btn => {
        btn.addEventListener('click', () => {
          ui.pwBand = btn.dataset.vxMpPwband || 'all';
          mp.page = 0;
          renderUpgradedMarket();
        });
      });
      marketEl.querySelector('#vxMpPwScope')?.addEventListener('change', (e) => {
        ui.pwScope = e.target.value === 'squad' ? 'squad' : 'all';
        mp.page = 0;
        renderUpgradedMarket();
      });
      const onPwSort = (val) => {
        ui.pwSort = val;
        mp.page = 0;
        renderUpgradedMarket();
      };
      marketEl.querySelector('#vxMpPwSortTop')?.addEventListener('change', (e) => onPwSort(e.target.value));
      marketEl.querySelector('#vxMpPwSortMid')?.addEventListener('change', (e) => onPwSort(e.target.value));
      marketEl.querySelector('#vxMpPwPred')?.addEventListener('change', (e) => {
        ui.pwShowPred = e.target.checked;
        if (!ui.pwShowPred && !ui.pwShowConf) ui.pwShowConf = true;
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpPwConf')?.addEventListener('change', (e) => {
        ui.pwShowConf = e.target.checked;
        if (!ui.pwShowPred && !ui.pwShowConf) ui.pwShowPred = true;
        mp.page = 0;
        renderUpgradedMarket();
      });

      // Wire Availability controls
      marketEl.querySelector('#vxMpAvStatus')?.addEventListener('change', (e) => {
        ui.avStatus = e.target.value || 'all';
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelector('#vxMpAvSort')?.addEventListener('change', (e) => {
        ui.avSort = e.target.value || 'return';
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelectorAll('[data-vx-mp-avpill]').forEach(btn => {
        btn.addEventListener('click', () => {
          const stKey = btn.dataset.vxMpAvpill;
          ui.avStatus = ui.avStatus === stKey ? 'all' : stKey;
          mp.page = 0;
          renderUpgradedMarket();
        });
      });
      marketEl.querySelector('#vxMpAvSwitch')?.addEventListener('change', (e) => {
        ui.avSquadOnly = e.target.checked;
        mp.page = 0;
        renderUpgradedMarket();
      });
      marketEl.querySelectorAll('input[name="vxMpAvScope"]').forEach(inp => {
        inp.addEventListener('change', () => {
          ui.avSquadOnly = inp.value === 'squad';
          mp.page = 0;
          renderUpgradedMarket();
        });
      });

      // Wire Footer navigation & Pagination
      marketEl.querySelectorAll('[data-vx-mp-nav]').forEach(btn => {
        btn.addEventListener('click', () => {
          const targetTab = btn.dataset.vxMpNav;
          if (targetTab) activateTab(targetTab);
        });
      });
      marketEl.querySelector('#vxMpPrev')?.addEventListener('click', () => {
        if (currentPage > 0) {
          mp.page = currentPage - 1;
          renderUpgradedMarket();
          const sc = marketEl.querySelector('.vx-mp-scroll');
          if (sc) sc.scrollTop = 0;
        }
      });
      marketEl.querySelector('#vxMpNext')?.addEventListener('click', () => {
        if (currentPage < totalPages - 1) {
          mp.page = currentPage + 1;
          renderUpgradedMarket();
          const sc = marketEl.querySelector('.vx-mp-scroll');
          if (sc) sc.scrollTop = 0;
        }
      });

      // Wire '+' Replace buttons, Restore pills & Player Profile clicks
      marketEl.querySelectorAll('[data-vx-mp-restore]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          const pid = +btn.dataset.vxMpRestore;
          if (pid && typeof window.mpRestoreOut === 'function') window.mpRestoreOut(pid);
        });
      });

      marketEl.querySelectorAll('[data-vx-mp-buy]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          const pid = +btn.dataset.vxMpBuy;
          if (!pid) return;
          const cand = enriched.find(x => +x.id === pid);
          const matchOut = (out && cand && out.position === cand.position)
            ? out
            : (cand ? pendingPlayers.find(x => x.position === cand.position) : null);
          if (matchOut) {
            if (owned.has(pid)) {
              if (typeof window.toast === 'function') window.toast('Already in your GW squad');
              return;
            }
            if (sold.has(pid) && !replaceOriginIds.has(pid)) {
              if (typeof window.toast === 'function') window.toast('Already transferred out this GW');
              return;
            }
            if (cand && (clubs.get(+cand.team_id) || 0) >= 3) {
              if (typeof window.toast === 'function') window.toast(`Max 3 players from ${cand.team_short || 'club'}`);
              return;
            }
            mp.out = +matchOut.id;
            if (typeof window.mpBuy === 'function') window.mpBuy(pid);
            return;
          }
          if (pendingPlayers.length > 0 && cand) {
            if (typeof window.toast === 'function') window.toast(`Pick a ${[...pendingPositions].join(' or ')} replacement first, or click pitch player`);
            return;
          }
          // Reverse flow: '+' clicked before choosing a pitch player
          ui.pendingBuyId = ui.pendingBuyId === pid ? 0 : pid;
          if (ui.pendingBuyId && cand && typeof window.toast === 'function') {
            window.toast(`Click a ${cand.position} on the pitch to replace with ${cand.name}`);
          }
          renderUpgradedMarket();
        });
      });

      marketEl.querySelectorAll('[data-vx-mp-prof]').forEach(node => {
        const openProf = (e) => {
          if (e.target instanceof Element && e.target.closest('[data-vx-mp-buy]')) return;
          e.preventDefault();
          e.stopPropagation();
          const pid = +node.dataset.vxMpProf;
          if (pid && typeof window.mpProfile === 'function') {
            window.mpProfile(pid, 'plan', { fromList: true });
          }
        };
        node.addEventListener('click', openProf);
        node.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' || e.key === ' ') openProf(e);
        });
      });

      requestAnimationFrame(() => {
        if (typeof window.mpAlignMarket === 'function') {
          try { window.mpAlignMarket(); } catch (_e) {}
        }
      });
    }

    const origMpDrawMarket = window.mpDrawMarket;
    window.mpDrawMarket = function () {
      if (document.querySelector('#manualplan #mpMarket')) {
        renderUpgradedMarket();
        return;
      }
      if (typeof origMpDrawMarket === 'function') origMpDrawMarket();
    };

    const origRenderManualPlan = window.renderManualPlan;
    if (typeof origRenderManualPlan === 'function') {
      window.renderManualPlan = function () {
        origRenderManualPlan();
        if (document.querySelector('#manualplan #mpMarket')) {
          renderUpgradedMarket();
        }
      };
    }

    if (document.querySelector('#manualplan #mpMarket') && getMP()?.data) {
      renderUpgradedMarket();
    }
  }

  /* ==========================================================================
     13. Theme-Aware Interactive SVG Charts & Sparklines
     ========================================================================== */
  function vxChartNum(v) {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function vxBuildProfileTrendHtml(series) {
    const ptsArr = series.map(r => ({
      gw: r.round,
      pts: Number(r.total_points ?? 0) || 0,
      mins: Number(r.minutes ?? 0) || 0,
      opp: `${r.opponent || '—'} ${r.was_home ? '(H)' : '(A)'}`,
      xgi: r.expected_goal_involvements != null ? Number(r.expected_goal_involvements).toFixed(2) : '—',
    }));
    const w = 320;
    const h = 136;
    const padL = 22;
    const padR = 10;
    const padT = 18;
    const padB = 22;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const maxPts = Math.max(4, ...ptsArr.map(d => Math.abs(d.pts)));
    const bw = Math.max(12, Math.min(24, plotW / Math.max(1, ptsArr.length) - 8));
    const step = plotW / Math.max(1, ptsArr.length);

    // 3-GW rolling trend polyline
    const rollPoints = ptsArr.map((d, i) => {
      const slice = ptsArr.slice(Math.max(0, i - 2), i + 1);
      const avg = slice.reduce((a, b) => a + b.pts, 0) / slice.length;
      const cx = padL + i * step + step / 2;
      const cy = padT + plotH - (Math.max(0, avg) / maxPts) * plotH;
      return `${cx.toFixed(1)},${cy.toFixed(1)}`;
    }).join(' ');

    const gridYs = [0, 0.5, 1].map(f => ({
      y: padT + plotH - f * plotH,
      lbl: Math.round(maxPts * f),
    }));

    return `<div class="vx-chart-wrap" data-vx-trend-wrap>
      <div class="vx-svg-tooltip" data-vx-trend-tip></div>
      <svg class="vx-svg-chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="Recent gameweek points and rolling trend">
        <defs>
          <linearGradient id="vxProfBarGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#22D3EE"/>
            <stop offset="100%" stop-color="#0284C7"/>
          </linearGradient>
        </defs>
        <g class="vx-svg-grid">
          ${gridYs.map(g => `<line x1="${padL}" y1="${g.y.toFixed(1)}" x2="${w - padR}" y2="${g.y.toFixed(1)}"/>
            <text class="vx-svg-label" x="${padL - 4}" y="${(g.y + 3).toFixed(1)}" text-anchor="end">${g.lbl}</text>`).join('')}
        </g>
        ${ptsArr.map((d, i) => {
          const cx = padL + i * step + step / 2;
          const barH = Math.max(4, (Math.max(0, d.pts) / maxPts) * plotH);
          const x = cx - bw / 2;
          const y = padT + plotH - barH;
          const tip = `GW${d.gw} ${d.opp} · ${d.pts} pts (${d.mins}' · xGI ${d.xgi})`;
          return `<g class="vx-svg-bar" tabindex="0" data-vx-tip="${vxEsc(tip)}">
            <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${barH.toFixed(1)}" rx="5" fill="${d.pts >= 8 ? '#10B981' : d.pts <= 1 ? '#64748B' : 'url(#vxProfBarGrad)'}"/>
            <text class="vx-svg-val" x="${cx.toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="middle">${d.pts}</text>
            <text class="vx-svg-label" x="${cx.toFixed(1)}" y="${h - 6}" text-anchor="middle">${vxEsc(d.gw)}</text>
          </g>`;
        }).join('')}
        ${ptsArr.length >= 2 ? `<polyline fill="none" stroke="#F59E0B" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="${rollPoints}"/>` : ''}
      </svg>
    </div>`;
  }

  function vxBuildFdrBarStripHtml(upcoming) {
    return `<div class="vx-fdr-bars" aria-label="Fixture difficulty intensity and projected points">
      ${upcoming.slice(0, 5).map(fx => {
        const fdr = vxChartNum(fx.fdr);
        const pct = fdr !== null ? Math.max(18, Math.min(100, Math.round((fdr / 5) * 100))) : 25;
        const fill = fdr === null ? '#64748B' : fdr <= 2.6 ? '#10B981' : fdr <= 3.5 ? '#0EA5E9' : fdr <= 4.0 ? '#94A3B8' : '#EF4444';
        return `<div class="vx-fdr-barcell" title="GW${vxEsc(fx.gw)}: FDR ${fdr !== null ? fdr.toFixed(1) : '—'} · xPts ${fx.xpts !== null ? fx.xpts.toFixed(1) : '—'}">
          <div class="vx-fdr-barrail"><div class="vx-fdr-barfill" style="height:${pct}%;background:${fill}"></div></div>
          <small>GW${vxEsc(fx.gw)} · ${fx.xpts !== null ? fx.xpts.toFixed(1) : '—'}</small>
        </div>`;
      }).join('')}
    </div>`;
  }

  function vxBuildMarketNetSvgHtml(history) {
    const rows = history.map(r => ({ gw: r.round, net: Number(r.transfers_balance ?? 0) || 0 }));
    if (!rows.length) return '';
    const w = 520;
    const h = 122;
    const padX = 20;
    const midY = 54;
    const maxAbs = Math.max(100, ...rows.map(r => Math.abs(r.net)));
    const step = (w - padX * 2) / Math.max(1, rows.length);
    const bw = Math.max(12, Math.min(28, step - 8));
    return `<div class="vx-chart-wrap" style="margin-bottom:10px">
      <svg class="vx-svg-chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="Gameweek net transfers trend">
        <g class="vx-svg-axis"><line x1="${padX}" y1="${midY}" x2="${w - padX}" y2="${midY}"/></g>
        ${rows.map((r, i) => {
          const cx = padX + i * step + step / 2;
          const barH = Math.max(3, Math.round((Math.abs(r.net) / maxAbs) * 30));
          const y = r.net >= 0 ? (midY - barH) : midY;
          const fill = r.net >= 0 ? 'var(--vx-up-bg, #2DCB81)' : 'var(--vx-down-bg, #C8304B)';
          const lbl = `${r.net >= 0 ? '+' : '-'}${Math.abs(r.net) >= 1000 ? Math.round(Math.abs(r.net) / 1000) + 'k' : Math.abs(r.net)}`;
          return `<g>
            <rect x="${(cx - bw / 2).toFixed(1)}" y="${y}" width="${bw.toFixed(1)}" height="${barH}" rx="4" fill="${fill}" opacity="0.9"/>
            <text class="vx-svg-label" x="${cx.toFixed(1)}" y="${r.net >= 0 ? y - 4 : y + barH + 10}" text-anchor="middle">${lbl}</text>
            <text class="vx-svg-label" x="${cx.toFixed(1)}" y="${h - 4}" text-anchor="middle">${vxEsc(r.gw)}</text>
          </g>`;
        }).join('')}
      </svg>
    </div>`;
  }

  function wireProfileChartTooltips(root) {
    if (!root) return;
    root.querySelectorAll('[data-vx-trend-wrap]').forEach(wrap => {
      const tip = wrap.querySelector('[data-vx-trend-tip]');
      if (!tip) return;
      wrap.querySelectorAll('[data-vx-tip]').forEach(bar => {
        const show = () => {
          tip.textContent = bar.dataset.vxTip || '';
          tip.classList.add('is-visible');
          bar.classList.add('is-active');
        };
        const hide = () => {
          tip.classList.remove('is-visible');
          bar.classList.remove('is-active');
        };
        bar.addEventListener('mouseenter', show);
        bar.addEventListener('focus', show);
        bar.addEventListener('mouseleave', hide);
        bar.addEventListener('blur', hide);
      });
    });
  }

  function vxBuildCompareRadarHtml(activeEntries, pos) {
    if (!activeEntries || activeEntries.length < 2) return '';
    const axes = pos === 'GK'
      ? [
          { key: 'total_points', label: 'Pts', get: a => a.total_points ?? 0 },
          { key: 'saves', label: 'Saves', get: a => a.saves ?? 0 },
          { key: 'clean_sheets', label: 'CS', get: a => a.clean_sheets ?? 0 },
          { key: 'bonus', label: 'Bonus', get: a => a.bonus ?? 0 },
          { key: 'total_xp5', label: '5GW xP', get: a => a.total_xp5 ?? 0 },
        ]
      : pos === 'DEF'
        ? [
            { key: 'total_points', label: 'Pts', get: a => a.total_points ?? 0 },
            { key: 'clean_sheets', label: 'CS', get: a => a.clean_sheets ?? 0 },
            { key: 'dc_actions', label: 'DefCon', get: a => a.dc_actions ?? 0 },
            { key: 'expected_goal_involvements', label: 'xGI', get: a => a.expected_goal_involvements ?? 0 },
            { key: 'total_xp5', label: '5GW xP', get: a => a.total_xp5 ?? 0 },
          ]
        : [
            { key: 'total_points', label: 'Pts', get: a => a.total_points ?? 0 },
            { key: 'expected_goal_involvements', label: 'xGI', get: a => a.expected_goal_involvements ?? 0 },
            { key: 'threat', label: 'Threat', get: a => a.threat ?? 0 },
            { key: 'creativity', label: 'Creativity', get: a => a.creativity ?? 0 },
            { key: 'total_xp5', label: '5GW xP', get: a => a.total_xp5 ?? 0 },
          ];

    const cx = 128;
    const cy = 108;
    const rMax = 74;
    const maxVals = axes.map(ax => Math.max(0.01, ...activeEntries.map(e => Math.max(0, Number(ax.get(e.agg)) || 0))));
    const angleFor = (idx) => (-Math.PI / 2) + (idx * 2 * Math.PI) / axes.length;
    const pointAt = (idx, ratio) => {
      const ang = angleFor(idx);
      const r = rMax * Math.max(0.08, Math.min(1, ratio));
      return [cx + Math.cos(ang) * r, cy + Math.sin(ang) * r];
    };

    const rings = [0.33, 0.66, 1].map(ring => {
      const pts = axes.map((_, i) => pointAt(i, ring).map(n => n.toFixed(1)).join(',')).join(' ');
      return `<polygon points="${pts}" fill="none" stroke="var(--ds-chart-grid)" stroke-width="1"/>`;
    }).join('');

    const spokes = axes.map((ax, i) => {
      const [px, py] = pointAt(i, 1);
      const [lx, ly] = pointAt(i, 1.24);
      return `<line x1="${cx}" y1="${cy}" x2="${px.toFixed(1)}" y2="${py.toFixed(1)}" stroke="var(--ds-chart-axis)" stroke-width="1"/>
        <text class="vx-svg-label" x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" text-anchor="middle">${vxEsc(ax.label)}</text>`;
    }).join('');

    const polys = activeEntries.map(e => {
      const pts = axes.map((ax, i) => {
        const val = Math.max(0, Number(ax.get(e.agg)) || 0);
        return pointAt(i, val / maxVals[i]).map(n => n.toFixed(1)).join(',');
      }).join(' ');
      return `<polygon points="${pts}" fill="${e.accent}" fill-opacity="0.16" stroke="${e.accent}" stroke-width="2"/>`;
    }).join('');

    return `<div class="vx-radar-panel">
      <svg class="vx-svg-chart" viewBox="0 0 256 216" role="img" aria-label="Normalized player radar profile">
        ${rings}${spokes}${polys}
      </svg>
      <div class="vx-radar-legend">
        ${activeEntries.map(e => `<div class="vx-radar-legrow">
          <strong><i class="vx-cmp-valdot" style="background:${e.accent}"></i>${vxEsc(e.player.web_name || e.player.name)}</strong>
          <span>${Math.round(Number(e.agg.total_points) || 0)} pts · ${e.agg.total_xp5 != null ? e.agg.total_xp5.toFixed(1) + ' xP5' : '—'}</span>
        </div>`).join('')}
      </div>
    </div>`;
  }

  /* Remove separate Home editorial hero row so SQUAD & MATCHDAY lives in header.top */
  function ensureHomeEditorialHero() {
    const pitch = document.getElementById('pitch');
    if (!pitch) return;
    pitch.querySelector(':scope > .vxHomeEditorial')?.remove();
  }

  /* Add responsive Attack vs Clean Sheet summary chart inside #homeProj */
  function enhanceHomeOverview() {
    ensureHomeEditorialHero();
    const homeProj = document.getElementById('homeProj');
    if (!homeProj) return;
    const hp = homeProj.querySelector('.hp');
    if (!hp) return;
    // Upgrade plain empty state with shimmer skeleton while bootstrapping
    const empty = hp.querySelector('.hpEmpty');
    if (empty && /loading live/i.test(empty.textContent || '') && !empty.dataset.vxSkel) {
      empty.dataset.vxSkel = '1';
      empty.innerHTML = `<div class="vx-skel-panel" style="border:none;padding:4px 0">
        <div class="vx-skeleton vx-skel-chart"></div>
      </div>`;
      return;
    }
    if (hp.querySelector('.vx-home-chart-wrap')) return;
    const rows = [...hp.querySelectorAll('.pgRow')].slice(0, 6);
    if (!rows.length) return;
    const parsed = rows.map(r => {
      const club = r.querySelector('b')?.textContent?.trim() || '';
      const rawVal = (r.querySelector('.v')?.textContent || '0').replace(/[^0-9.]/g, '');
      return { club, val: Number(rawVal) || 0 };
    }).filter(x => x.club && x.val > 0);
    if (!parsed.length) return;
    const maxV = Math.max(1, ...parsed.map(x => x.val));
    const w = 360;
    const h = 92;
    const step = w / parsed.length;
    const bw = Math.min(34, step - 12);
    const chart = document.createElement('div');
    chart.className = 'vx-home-chart-wrap';
    chart.innerHTML = `<div class="vx-home-chart-title"><span>Top 6 GW Leaders</span><span>Visual Snapshot</span></div>
      <svg class="vx-svg-chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="Top 6 teams chart">
        <g class="vx-svg-grid"><line x1="8" y1="20" x2="${w - 8}" y2="20"/><line x1="8" y1="45" x2="${w - 8}" y2="45"/></g>
        ${parsed.map((d, i) => {
          const cx = i * step + step / 2;
          const bh = Math.max(6, Math.round((d.val / maxV) * 52));
          const y = 72 - bh;
          return `<g>
            <rect x="${(cx - bw / 2).toFixed(1)}" y="${y}" width="${bw.toFixed(1)}" height="${bh}" rx="5" fill="${i < 2 ? 'var(--vx-accent-gold, #EDC467)' : 'var(--vx-fdr-fav-bg, #55C4EF)'}" opacity="${i < 2 ? '0.95' : '0.82'}"/>
            <text class="vx-svg-val" x="${cx.toFixed(1)}" y="${y - 4}" text-anchor="middle">${d.val % 1 === 0 ? d.val : d.val.toFixed(2)}</text>
            <text class="vx-svg-label" x="${cx.toFixed(1)}" y="87" text-anchor="middle">${vxEsc(d.club)}</text>
          </g>`;
        }).join('')}
      </svg>`;
    const upd = hp.querySelector('.hpUpd');
    if (upd) upd.insertAdjacentElement('afterend', chart);
    else hp.appendChild(chart);
  }

  /* ==========================================================================
     14. More Tab -> VORTEX Videos Hub (Lazy Click-to-Play Showcase)
     ========================================================================== */
  const VIDEO_GUIDE_CATALOG = [
    {
      title: 'Buy, Sell & Hold Breakdown: Navigating Double & Blank Fixtures',
      category: 'Buy / Sell / Hold',
      duration: '14:20',
      published: 'Weekly Series',
      desc: 'Evaluating transfer priorities using expected points, rolling FDR swings, and effective ownership leverage.',
      url: 'https://www.youtube.com/@fplvortex/videos',
    },
    {
      title: 'Gameweek Preview: Optimal Captaincy & Differential Targets',
      category: 'GW Preview',
      duration: '11:45',
      published: 'Matchweek Brief',
      desc: 'Final team selection walkthrough, clean-sheet odds vs attacking upside, and late team news checks.',
      url: 'https://www.youtube.com/@fplvortex/videos',
    },
    {
      title: 'Chip Strategy Blueprint: Wildcard, Bench Boost & Free Hit Windows',
      category: 'Strategy & Chips',
      duration: '16:10',
      published: 'Strategy Guide',
      desc: 'Mapping upcoming fixture turns to squeeze maximum value from your remaining chips without taking unnecessary hits.',
      url: 'https://www.youtube.com/@fplvortex/videos',
    },
  ];

  const videoHubState = {
    category: 'All',
    items: [],
    loading: false,
    loaded: false,
    activeId: null,
  };

  function classifyVideoTitle(title) {
    const t = String(title || '').toLowerCase();
    if (/buy|sell|hold|transfer|target|differen/.test(t)) return 'Buy / Sell / Hold';
    if (/wildcard|chip|bench boost|free hit|triple|strategy|guide/.test(t)) return 'Strategy & Chips';
    return 'GW Preview';
  }

  function formatVideoDate(iso) {
    if (!iso) return 'FPL VORTEX';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return String(iso);
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  }

  async function ensureVideosLoaded(force = false) {
    if (videoHubState.loading) return;
    if (videoHubState.loaded && !force) return;
    videoHubState.loading = true;
    renderVideosHub();
    try {
      const res = await fetch('/api/youtube-latest' + (force ? '?refresh=1' : ''));
      const json = res.ok ? await res.json() : null;
      const apiList = Array.isArray(json?.videos) && json.videos.length
        ? json.videos
        : (json?.video_id ? [json] : []);
      const valid = apiList
        .filter(v => /^[A-Za-z0-9_-]{11}$/.test(String(v?.video_id || '')))
        .map((v, idx) => ({
          video_id: v.video_id,
          title: v.title || 'FPL VORTEX Upload',
          category: classifyVideoTitle(v.title),
          duration: idx === 0 ? 'LATEST' : 'HD',
          published: formatVideoDate(v.published),
          desc: 'Official @fplvortex channel breakdown — click to stream right inside the workspace.',
          url: `https://www.youtube.com/watch?v=${v.video_id}`,
        }));
      videoHubState.items = valid.length >= 3
        ? valid
        : [...valid, ...VIDEO_GUIDE_CATALOG.slice(0, Math.max(0, 6 - valid.length))];
      videoHubState.loaded = true;
    } catch (_e) {
      videoHubState.items = [...VIDEO_GUIDE_CATALOG];
      videoHubState.loaded = true;
    } finally {
      videoHubState.loading = false;
      renderVideosHub();
      upgradeMoreMenuDrawer();
    }
  }

  function renderVideosHub() {
    const root = document.getElementById('videos');
    if (!root) return;

    if (videoHubState.loading && !videoHubState.items.length) {
      root.innerHTML = `<div class="vx-videos-shell">
        <div class="vx-videos-hero"><div><span class="vx-videos-eyebrow">▶ FPL VORTEX CHANNEL</span><h1 class="vx-videos-title">VORTEX Video Breakdowns</h1><p class="vx-videos-sub">Buy/Sell/Hold reviews, Gameweek previews, and chip blueprints.</p></div></div>
        <div class="vx-skel-grid">${Array.from({ length: 6 }, () => `<div class="vx-skeleton vx-skel-card"></div>`).join('')}</div>
      </div>`;
      return;
    }

    const cats = ['All', 'GW Preview', 'Buy / Sell / Hold', 'Strategy & Chips'];
    const items = videoHubState.items.length ? videoHubState.items : VIDEO_GUIDE_CATALOG;
    const filtered = videoHubState.category === 'All'
      ? items
      : items.filter(v => v.category === videoHubState.category);

    const activeVideo = items.find(v => v.video_id && v.video_id === videoHubState.activeId) || null;
    const stageHtml = activeVideo ? `
      <div class="vx-videos-stage">
        <div class="vx-videos-stage-head">
          <strong>▶ ${vxEsc(activeVideo.title)}</strong>
          <button type="button" class="btn" id="vxCloseVideoStage">✕ Close Player</button>
        </div>
        <div class="vx-videos-embed">
          <iframe
            src="https://www.youtube-nocookie.com/embed/${vxEsc(activeVideo.video_id)}?autoplay=1&rel=0"
            title="${vxEsc(activeVideo.title)}"
            loading="lazy"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
            allowfullscreen></iframe>
        </div>
      </div>` : '';

    root.innerHTML = `<div class="vx-videos-shell">
      <div class="vx-videos-hero">
        <div>
          <span class="vx-videos-eyebrow">● FPL VORTEX MEDIA HUB</span>
          <h1 class="vx-videos-title">Buy / Sell / Hold &amp; Gameweek Videos</h1>
          <p class="vx-videos-sub">Lightweight click-to-play video cards from @fplvortex — zero impact on initial page speed.</p>
        </div>
        <div class="vx-videos-actions">
          <button type="button" class="btn" id="vxVideosRefresh">↻ Refresh Feed</button>
          <a class="btn primary" href="https://www.youtube.com/@fplvortex/videos" target="_blank" rel="noopener noreferrer">Open YouTube ↗</a>
        </div>
      </div>

      ${stageHtml}

      <div class="vx-videos-filters" role="tablist" aria-label="Video categories">
        ${cats.map(c => `<button type="button" class="vx-vcat-btn ${videoHubState.category === c ? 'is-on' : ''}" data-vx-vcat="${vxEsc(c)}">${vxEsc(c)}</button>`).join('')}
      </div>

      <div class="vx-videos-grid">
        ${filtered.map((v, idx) => {
          const hasId = /^[A-Za-z0-9_-]{11}$/.test(String(v.video_id || ''));
          const playing = hasId && v.video_id === videoHubState.activeId;
          const thumbSrc = hasId ? `https://i.ytimg.com/vi/${v.video_id}/hqdefault.jpg` : '';
          return `<button type="button" class="vx-video-card ${playing ? 'is-playing' : ''}" ${hasId ? `data-vx-vid="${vxEsc(v.video_id)}"` : `data-vx-vurl="${vxEsc(v.url || 'https://www.youtube.com/@fplvortex/videos')}"`}>
            <div class="vx-video-thumb">
              <div class="vx-video-fallback"><b>FPL VORTEX</b><small>${vxEsc(v.category)}</small></div>
              ${thumbSrc ? `<img src="${vxEsc(thumbSrc)}" alt="${vxEsc(v.title)}" loading="lazy" decoding="async" onerror="this.style.display='none'">` : ''}
              <span class="vx-video-play" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></span>
              <span class="vx-video-dur">${vxEsc(v.duration || 'VIDEO')}</span>
            </div>
            <div class="vx-video-body">
              <div class="vx-video-meta">
                <span class="vx-video-cat">${vxEsc(v.category)}</span>
                <span class="vx-video-date">${vxEsc(v.published || `#${idx + 1}`)}</span>
              </div>
              <h3 class="vx-video-name">${vxEsc(v.title)}</h3>
              <p class="vx-video-desc">${vxEsc(v.desc)}</p>
            </div>
          </button>`;
        }).join('')}
      </div>
    </div>`;

    root.querySelector('#vxVideosRefresh')?.addEventListener('click', () => ensureVideosLoaded(true));
    root.querySelector('#vxCloseVideoStage')?.addEventListener('click', () => {
      videoHubState.activeId = null;
      renderVideosHub();
    });
    root.querySelectorAll('[data-vx-vcat]').forEach(b => b.addEventListener('click', () => {
      videoHubState.category = b.dataset.vxVcat;
      renderVideosHub();
    }));
    root.querySelectorAll('[data-vx-vid]').forEach(card => card.addEventListener('click', () => {
      videoHubState.activeId = card.dataset.vxVid;
      renderVideosHub();
      root.querySelector('.vx-videos-stage')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }));
    root.querySelectorAll('[data-vx-vurl]').forEach(card => card.addEventListener('click', () => {
      const url = card.dataset.vxVurl;
      if (url) window.open(url, '_blank', 'noopener,noreferrer');
    }));
  }

  function upgradeMoreMenuDrawer() {
    const panel = document.getElementById('moreMenu');
    if (!panel) return;
    if (UI_ZZ) {
      panel.querySelector('[data-vx-more-feat]')?.remove();
      panel.querySelectorAll('[data-tab]').forEach((el) => {
        if (ZZ_REMOVED_TABS.has(el.dataset.tab)) el.remove();
      });
    } else {
      if (!panel.querySelector('[data-vx-more-feat]')) {
        const feat = document.createElement('button');
        feat.type = 'button';
        feat.className = 'vx-more-video-feat';
        feat.dataset.vxMoreFeat = '1';
        feat.innerHTML = `<div class="vx-more-video-feat-left">
            <span class="vx-more-video-play" aria-hidden="true">▶</span>
            <div class="vx-more-video-copy">
              <strong>VORTEX Videos &amp; Breakdowns</strong>
              <small>Buy/Sell/Hold guides &amp; GW previews</small>
            </div>
          </div>
          <span class="vx-more-video-arrow">Watch ›</span>`;
        feat.addEventListener('click', () => activateTab('videos'));
        panel.prepend(feat);
      }
      const latest = videoHubState.items[0];
      const titleEl = panel.querySelector('.vx-more-video-copy strong');
      if (latest?.title && titleEl && titleEl.textContent !== latest.title) {
        titleEl.textContent = latest.title;
      }
      if (!panel.querySelector('[data-tab="videos"]')) {
        const item = document.createElement('button');
        item.type = 'button';
        item.className = 'moreItem';
        item.dataset.tab = 'videos';
        item.setAttribute('aria-controls', 'videos');
        item.textContent = 'Videos';
        const firstMore = panel.querySelector('.moreItem');
        if (firstMore) firstMore.before(item);
        else panel.appendChild(item);
      }
    }

    const moreOrder = UI_ZZ
      ? ['minileague', 'ownership', 'prices', 'injuries', 'press']
      : ['videos', 'minileague', 'ownership', 'prices', 'injuries', 'press', 'solver', 'chips', 'insights', 'settings'];

    moreOrder.forEach((id) => {
      if (!document.getElementById(id)) return;
      let item = panel.querySelector(`.moreItem[data-tab="${id}"]`);
      if (!item) {
        item = document.createElement('button');
        item.type = 'button';
        item.className = 'moreItem';
        item.dataset.tab = id;
        item.setAttribute('aria-controls', id);
        panel.appendChild(item);
      }
      if (item.dataset.vxMoreIcon !== id) {
        item.dataset.vxMoreIcon = id;
        const labelText = NAV_LABELS[id] || item.textContent.trim() || id;
        item.innerHTML = `<span class="vx-more-icon" aria-hidden="true">${ICONS[id] || ICONS.insights}</span><span class="vx-more-label">${vxEsc(labelText)}</span>`;
      }
      item.setAttribute('type', 'button');
      item.onclick = () => {
        panel.classList.remove('open');
        document.getElementById('moreBtn')?.setAttribute('aria-expanded', 'false');
        activateTab(id);
      };
      panel.appendChild(item);
    });

    const activeId = getActiveTabId();
    panel.querySelectorAll('.moreItem[data-tab]').forEach((btn) => {
      const current = btn.dataset.tab === activeId;
      btn.classList.toggle('active', current);
      if (current) btn.setAttribute('aria-current', 'page');
      else btn.removeAttribute('aria-current');
    });
  }

  function installVideosHub() {
    if (!UI_ZZ) {
      const main = document.querySelector('main.shell');
      if (main && !document.getElementById('videos')) {
        const sec = document.createElement('section');
        sec.id = 'videos';
        sec.className = 'page';
        sec.setAttribute('aria-label', 'VORTEX Videos');
        main.appendChild(sec);
      }
    }

    if (typeof window.showTab === 'function' && !window.showTab._vxVideosWrapped) {
      const origShowTab = window.showTab;
      const wrapped = function (id) {
        if (UI_ZZ && ZZ_REMOVED_TABS.has(id)) {
          id = 'pitch';
          arguments[0] = 'pitch';
        }
        const res = origShowTab.apply(this, arguments);
        if (!UI_ZZ && id === 'videos') {
          ensureVideosLoaded(false);
          renderVideosHub();
        }
        syncWorkspaceState();
        upgradeBottomDock();
        return res;
      };
      wrapped._vxVideosWrapped = true;
      window.showTab = wrapped;
    }

    upgradeMoreMenuDrawer();
  }

  /* 15. INSIGHTS Page (STATS + PREDICTION Switcher & Opta-Style Stats) */
  const forecastState = {
    open: false,
    loading: false,
    attempted: false,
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
    pageSize: 26,
    gwRange: 'default',
    rangeRows: {},
    rangeLoading: '',
  };

  const insightsStatsState = {
    entity: 'players',
    category: 'attack',
    per90: false,
    teamPerMatch: false,
    q: '',
    sortKey: 'goals',
    sortDir: -1,
    page: 0,
    pageSize: 26,
    gwRange: 'default',
    matrix38: null,
    matrix38Promise: null,
    filterOpen: false,
    minsActive: false,
    minMins: 0,
    maxMins: 1440,
    draftMin: 0,
    draftMax: 1440,
    advData: null,
    advPromise: null,
    advAttempted: false,
    statsAttempted: false,
    statsError: '',
    teamAttempted: false,
    teamError: '',
  };

  const INS_GW_RANGES = [
    ['default', 'Default (+3 GWs)'],
    ['1-10', 'GW 1–10'],
    ['11-20', 'GW 11–20'],
    ['21-30', 'GW 21–30'],
    ['31-38', 'GW 31–38'],
  ];

  function insParseGwRange(key) {
    if (key === '1-10') return { start: 1, end: 10, len: 10 };
    if (key === '11-20') return { start: 11, end: 20, len: 10 };
    if (key === '21-30') return { start: 21, end: 30, len: 10 };
    if (key === '31-38') return { start: 31, end: 38, len: 8 };
    return null;
  }

  function insEnsureMatrix38() {
    if (insightsStatsState.matrix38 || insightsStatsState.matrix38Promise) {
      return insightsStatsState.matrix38Promise || Promise.resolve(insightsStatsState.matrix38);
    }
    insightsStatsState.matrix38Promise = vxApiJson('/api/team-matrix?horizon=38&start_gw=1')
      .then((d) => {
        if (d && Array.isArray(d.teams)) {
          insightsStatsState.matrix38 = d;
          scheduleInsightsRender();
        }
        return insightsStatsState.matrix38;
      })
      .catch(() => null)
      .finally(() => {
        insightsStatsState.matrix38Promise = null;
      });
    return insightsStatsState.matrix38Promise;
  }

  function fcEnsureRangeData(rangeKey) {
    if (!rangeKey || rangeKey === 'default') {
      if (!forecastState.rangeRows['default11'] && forecastState.rangeLoading !== 'default11') {
        forecastState.rangeLoading = 'default11';
        const waitStats = window._vxPlayerStatsPromise
          ? Promise.resolve(window._vxPlayerStatsPromise).catch(() => null)
          : Promise.resolve(null);
        waitStats
          .then(() => vxApiJson('/api/players?horizon=11'))
          .then((d) => {
            if (d && Array.isArray(d.players)) {
              forecastState.rangeRows['default11'] = d.players;
              scheduleInsightsRender();
            }
          })
          .catch(() => null)
          .finally(() => {
            if (forecastState.rangeLoading === 'default11') forecastState.rangeLoading = '';
          });
      }
      return;
    }
    const parsed = insParseGwRange(rangeKey);
    if (!parsed || forecastState.rangeRows[rangeKey] || forecastState.rangeLoading === rangeKey) return;
    forecastState.rangeLoading = rangeKey;
    scheduleInsightsRender();
    vxApiJson(`/api/players?horizon=${parsed.len}&start_gw=${parsed.start}`)
      .then((d) => {
        if (d && Array.isArray(d.players)) {
          forecastState.rangeRows[rangeKey] = d.players;
        }
      })
      .catch(() => null)
      .finally(() => {
        if (forecastState.rangeLoading === rangeKey) forecastState.rangeLoading = '';
        scheduleInsightsRender();
      });
    insEnsureMatrix38();
  }

  function insFixturesStrip(item) {
    const rng = insParseGwRange(insightsStatsState.gwRange);
    const st = _vxState();
    const tid = +(item.team_id ?? item.id);
    if (rng && !insightsStatsState.matrix38) insEnsureMatrix38();
    const srcTeams = (rng && insightsStatsState.matrix38?.teams) || st?.teamMatrix?.teams || [];
    const teamWeeks = srcTeams.find((t) => +t.id === tid)?.weeks || item.display_fixtures || [];
    let weeks = [];
    if (rng) {
      weeks = teamWeeks.filter((w) => +w.gw >= rng.start && +w.gw <= rng.end);
      if (!weeks.length) weeks = teamWeeks.slice(0, rng.len);
    } else {
      // Show 3 additional Gameweeks in Stats (5 -> 8)
      weeks = teamWeeks.slice(0, 8);
    }
    if (!weeks.length && typeof window.vxFixtures === 'function') {
      return window.vxFixtures(item);
    }
    const cellFn = typeof window.matrixCell === 'function' ? window.matrixCell : null;
    if (!cellFn) {
      return typeof window.vxFixtures === 'function' ? window.vxFixtures(item) : '';
    }
    return `<div class="vx-fixture-strip teamTable">${weeks.map((w) => `<div title="GW${w.gw}">${cellFn(w, 'FDR')}</div>`).join('')}</div>`;
  }

  window.vxInsApplyFromProj = function (opts = {}) {
    forecastState.q = String(opts.q || '');
    forecastState.pos = opts.pos && opts.pos !== 'ALL' ? opts.pos : 'ALL';
    forecastState.team = opts.team && opts.team !== 'ALL' ? opts.team : 'ALL';
    forecastState.availOnly = Boolean(opts.avail);
    forecastState.maxPrice = opts.maxPrice ? String(opts.maxPrice) : '';
    forecastState.metric = opts.metric === 'xmins' ? 'xmins' : 'xpts';
    forecastState.page = 0;
    forecastState.open = true;
    insightsStatsState.q = forecastState.q;
    insightsStatsState.page = 0;
    if (opts.metric === 'per90') insightsStatsState.per90 = true;
    ensurePlayerForecastData(false);
    fcEnsureRangeData(forecastState.gwRange);
    syncPlayerForecastControls('players');
    renderPlayerForecastPanel();
  };

  let insRenderRaf = 0;
  function scheduleInsightsRender() {
    if (insRenderRaf) return;
    insRenderRaf = requestAnimationFrame(() => {
      insRenderRaf = 0;
      if (forecastState.open) {
        if (document.querySelector('#players.active')) renderPlayerForecastPanel();
      } else if (document.querySelector('#players.active')) {
        renderInsightsStatsPanel();
      }
    });
  }

  function ensureInsightsAdvData(force = false) {
    if (!force && insightsStatsState.advData) return Promise.resolve(insightsStatsState.advData);
    if (!force && insightsStatsState.advAttempted) return Promise.resolve(insightsStatsState.advData);
    if (!force && insightsStatsState.advPromise) return insightsStatsState.advPromise;
    insightsStatsState.advAttempted = true;
    const url = force ? '/api/player-advanced-stats?refresh=1' : '/api/player-advanced-stats';
    insightsStatsState.advPromise = vxApiJson(url, force ? { cache: 'no-store' } : {})
      .then((d) => {
        if (d && (d.players || d.teams)) {
          insightsStatsState.advData = d;
          if (!forecastState.open && document.querySelector('#players.active')) {
            scheduleInsightsRender();
          }
        } else {
          insightsStatsState.advAttempted = false;
        }
        return insightsStatsState.advData;
      })
      .catch(() => {
        insightsStatsState.advAttempted = false;
        return null;
      })
      .finally(() => {
        insightsStatsState.advPromise = null;
      });
    return insightsStatsState.advPromise;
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
        renderInsightsStatsPanel();
      });

      bar.querySelector('#vxInsBtnPred')?.addEventListener('click', () => {
        forecastState.open = true;
        forecastState.filtersOpen = false;
        forecastState.customOpen = false;
        insightsStatsState.filterOpen = false;
        ensurePlayerForecastData();
        syncPlayerForecastControls(getActiveTabId());
        renderPlayerForecastPanel();
      });
    }
    return bar;
  }

  function syncPlayerForecastControls(activeId) {
    const bar = ensureInsightsModeBar();
    const isPlayers = activeId === 'players';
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
    const root = document.getElementById('players');
    if (!root) return;
    const predActive = forecastState.open && root.classList.contains('active');
    const panel = root.querySelector('.vx-panel');
    const insWrap = root.querySelector('#vxInsightsStatsPanel');
    const detail = root.querySelector('#dbDetail');
    const editor = root.querySelector(':scope > details.card');
    if (panel) panel.hidden = predActive;
    if (insWrap) insWrap.hidden = predActive;
    if (detail) detail.hidden = true;
    if (editor) editor.hidden = true;
    const fcPanel = document.getElementById('vxForecastPanel');
    if (fcPanel && !forecastState.open) {
      fcPanel.hidden = true;
    }
  }

  function getForecastSourceRows() {
    const vs = _vxStatsObj();
    const st = _vxState();
    const statsRows = Array.isArray(vs?.rows) ? vs.rows : [];
    const dbRows = Array.isArray(st?.playerDb)
      ? st.playerDb
      : (Array.isArray(window._vxCompactDb) ? window._vxCompactDb : []);
    if (statsRows.length && (statsRows[0]?.weeks?.length || 0) >= 8) {
      return statsRows;
    }
    if (dbRows.length && (dbRows[0]?.weeks?.length || 0) >= 8) {
      if (!statsRows.length) return dbRows;
      const statsMap = new Map(statsRows.map((p) => [+p.id, p]));
      return dbRows.map((p) => {
        const s = statsMap.get(+p.id);
        return s ? { ...p, ...s, weeks: (s.weeks?.length || 0) >= 8 ? s.weeks : p.weeks } : p;
      });
    }
    return statsRows.length ? statsRows : dbRows;
  }

  async function ensurePlayerForecastData(force = false) {
    const current = getForecastSourceRows();
    if (!force && current.length && (current[0]?.weeks?.length || 0) >= 8) {
      forecastState.error = '';
      renderPlayerForecastPanel();
      return;
    }
    if (forecastState.loading) return;
    if (!force && forecastState.attempted && !current.length) {
      if (!forecastState.error) forecastState.error = 'Unable to load 8-GW forecasts';
      renderPlayerForecastPanel();
      return;
    }
    forecastState.loading = true;
    forecastState.attempted = true;
    forecastState.error = '';
    renderPlayerForecastPanel();
    try {
      const fetches = [];
      const vs = _vxStatsObj();
      const st = _vxState();
      if (typeof window.vxFetchPlayerStats === 'function') {
        fetches.push(window.vxFetchPlayerStats(force));
      } else if (force) {
        fetches.push(
          vxApiJson('/api/player-stats?refresh=1', { cache: 'no-store' })
            .then((d) => {
              if (Array.isArray(d?.players)) {
                if (vs) {
                  vs.rows = d.players;
                  vs.meta = d;
                  vs.updated = Date.now() / 1000;
                }
                window._vxCompactDb = d.players;
                if (st) {
                  st.playerDb = d.players;
                  if (d.matrix) st.teamMatrix = d.matrix;
                }
              }
            })
        );
      } else if (typeof window.ensurePlayerDb === 'function') {
        fetches.push(window.ensurePlayerDb(false));
      } else {
        fetches.push(
          vxApiJson('/api/players?horizon=8')
            .then((d) => {
              if (Array.isArray(d?.players)) {
                window._vxCompactDb = d.players;
                if (st) st.playerDb = d.players;
              }
            })
        );
      }
      if ((force || !st?.teamMatrix) && typeof window.ensureTeamMatrix === 'function') {
        fetches.push(window.ensureTeamMatrix(force).catch(() => null));
      }
      await Promise.all(fetches);
      const after = getForecastSourceRows();
      if (!after.length) {
        forecastState.error = 'Forecast data currently unavailable';
        forecastState.attempted = false;
      } else if (force && typeof window.toast === 'function') {
        window.toast('8-GW forecast data refreshed');
      }
    } catch (err) {
      forecastState.error = err?.message || 'Unable to load 8-GW forecasts';
      forecastState.attempted = false;
      if (force && typeof window.toast === 'function') window.toast(forecastState.error);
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
    if (metric === 'xmins') {
      return idx === 0
        ? fcNum(p.original_xmins ?? w?.xmins ?? p.xmins)
        : fcNum(w?.xmins ?? p.xmins);
    }
    return idx === 0
      ? fcNum(p.original_xpts ?? w?.xpts ?? p.next_xpts)
      : fcNum(w?.xpts);
  }

  function fcVisibleGwIndices(gwList) {
    const out = [];
    for (let i = 0; i < gwList.length; i++) {
      if (!forecastState.hiddenGws.has(i)) out.push(i);
    }
    return out.length ? out : gwList.map((_, i) => i);
  }

  function fcAvgValue(p, visibleIndices, metric) {
    let sum = 0;
    let count = 0;
    for (const idx of visibleIndices) {
      const val = fcWeekValue(p, idx, metric);
      if (val !== null) {
        sum += val;
        count += 1;
      }
    }
    return count > 0 ? sum / count : null;
  }

  function fcTotalValue(p, visibleIndices, metric) {
    let sum = 0;
    let has = false;
    for (const idx of visibleIndices) {
      const val = fcWeekValue(p, idx, metric);
      if (val !== null) {
        sum += val;
        has = true;
      }
    }
    return has ? sum : null;
  }

  function fcRenderFixturePills(p, idx, gwNum, teamWeeksMap = null) {
    if (!forecastState.showFdr) return '';
    const matrixWeeks = teamWeeksMap
      ? teamWeeksMap.get(+p.team_id)
      : _vxState()?.teamMatrix?.teams?.find((t) => +t.id === +p.team_id)?.weeks;
    const w =
      matrixWeeks?.find((x) => +x.gw === +gwNum) ||
      p.display_fixtures?.find((x) => +x.gw === +gwNum) ||
      p.weeks?.[idx] ||
      null;
    const fs = w?.fixtures || [];
    if (!fs.length) {
      return '<span class="vx-fc-fxpill is-blank">Blank</span>';
    }
    return fs
      .map((f) => {
        const v = typeof window.vortexMetricRound === 'function' ? window.vortexMetricRound(f.fdr, 1) : fcNum(f.fdr);
        const cls = typeof window.fdrClassVal === 'function' ? window.fdrClassVal(v) : 'vfdrGrey';
        const rating = v === null ? '—' : v.toFixed(1);
        const label = `${f.opp_short || ''} (${f.home ? 'H' : 'A'})`;
        return `<span class="vx-fc-fxpill vortex-fdr ${cls}" title="GW${gwNum} · FDR ${vxEsc(rating)}">${vxEsc(label)}</span>`;
      })
      .join('');
  }

  function renderPlayerForecastPanel() {
    const root = document.getElementById('players');
    if (!root || !root.classList.contains('active')) return;
    if (!forecastState.open) {
      syncPlayerForecastVisibility();
      return;
    }

    let panel = document.getElementById('vxForecastPanel');
    if (!panel) {
      panel = document.createElement('section');
      panel.id = 'vxForecastPanel';
      panel.setAttribute('aria-label', 'Player Forecast 8-Gameweek Table');
      root.prepend(panel);
    }
    panel.hidden = false;
    syncPlayerForecastVisibility();

    const activeEl = document.activeElement;
    const focusId = activeEl && panel.contains(activeEl) ? activeEl.id : '';
    const selStart = focusId && activeEl.type === 'text' ? activeEl.selectionStart : null;
    const prevScroll = panel.querySelector('.vx-fc-scroll');
    const sx = prevScroll ? prevScroll.scrollLeft : 0;
    const sy = prevScroll ? prevScroll.scrollTop : 0;

    const baseRows = getForecastSourceRows();
    const rngKey = forecastState.gwRange || 'default';
    fcEnsureRangeData(rngKey);
    const rngParsed = insParseGwRange(rngKey);
    const rangeOverrideRows = rngParsed
      ? forecastState.rangeRows[rngKey]
      : forecastState.rangeRows['default11'];
    const allRows = (Array.isArray(rangeOverrideRows) && rangeOverrideRows.length) ? rangeOverrideRows : baseRows;
    if (!allRows.length && forecastState.loading) {
      panel.innerHTML = `<div class="vx-fc-topbar"><div class="vx-fc-left"><strong>Player Forecast</strong></div><div class="vx-fc-right"><button type="button" class="vx-fc-close" id="vxFcClose" aria-label="Close Player Forecast">✕</button></div></div><div style="padding:28px 16px;text-align:center;color:var(--muted,#94A3B8);">Loading 11-gameweek player forecasts…</div>`;
      panel.querySelector('#vxFcClose')?.addEventListener('click', closePlayerForecast);
      return;
    }
    if (!allRows.length && forecastState.error) {
      panel.innerHTML = `<div class="vx-fc-topbar"><div class="vx-fc-left"><strong>Player Forecast</strong></div><div class="vx-fc-right"><button type="button" class="vx-fc-close" id="vxFcClose" aria-label="Close Player Forecast">✕</button></div></div><div style="padding:24px 16px;text-align:center;">${vxEsc(forecastState.error)} <button type="button" class="vx-fc-btn" id="vxFcRetry">Retry</button></div>`;
      panel.querySelector('#vxFcClose')?.addEventListener('click', closePlayerForecast);
      panel.querySelector('#vxFcRetry')?.addEventListener('click', () => ensurePlayerForecastData(true));
      return;
    }

    const st = _vxState();
    const vs = _vxStatsObj();
    const baseGw = +(st?.teamMatrix?.gw || vs?.meta?.gw || st?.gw || 1);
    const defaultLen = 11; // 8 + 3 additional Gameweeks
    const targetLen = rngParsed ? rngParsed.len : defaultLen;
    const sampleWeeks = allRows.find((r) => Array.isArray(r.weeks) && r.weeks.length >= targetLen)?.weeks || allRows[0]?.weeks || [];
    const gwList = rngParsed
      ? Array.from({ length: rngParsed.len }, (_, i) => rngParsed.start + i)
      : Array.from({ length: defaultLen }, (_, i) => +(sampleWeeks[i]?.gw || baseGw + i));
    const visibleIdx = fcVisibleGwIndices(gwList);

    const teams = [...new Set(allRows.map((p) => p.team_short).filter(Boolean))].sort();
    const squadIds = new Set((st?.squad || []).map((p) => +p.id));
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

    filtered.sort((a, b) => {
      if (sortKey === 'player') {
        const cmp = String(a.name || '').localeCompare(String(b.name || ''));
        return sortDir * cmp;
      }
      let av = null;
      let bv = null;
      if (sortKey === 'avg' || sortKey === 'total') {
        av = fcAvgValue(a, visibleIdx, metric);
        bv = fcAvgValue(b, visibleIdx, metric);
      } else if (sortKey.startsWith('gw:')) {
        const idx = Number(sortKey.slice(3)) || 0;
        av = fcWeekValue(a, idx, metric);
        bv = fcWeekValue(b, idx, metric);
      }
      if (av === null && bv === null) return String(a.name || '').localeCompare(String(b.name || ''));
      if (av === null) return 1;
      if (bv === null) return -1;
      if (av === bv) {
        const at = fcAvgValue(a, visibleIdx, metric) ?? -1;
        const bt = fcAvgValue(b, visibleIdx, metric) ?? -1;
        return bt - at;
      }
      return sortDir * (av - bv);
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

    const totalSorted = sortKey === 'avg' || sortKey === 'total';
    const playerSorted = sortKey === 'player';

    const teamWeeksMap = new Map(
      ((rngParsed && insightsStatsState.matrix38?.teams) || _vxState()?.teamMatrix?.teams || []).map((t) => [+t.id, t.weeks])
    );

    const bodyHtml = shown.length
      ? shown
          .map((p) => {
            const pm = fcPriceMillions(p);
            const priceLabel = pm === null ? '—' : `£${pm.toFixed(1)}m`;
            const imgHtml = typeof window.imgTag === 'function' ? window.imgTag(p, 'vx-fc-photo') : '';
            const stHtml = typeof window.vxStatusIcon === 'function' ? window.vxStatusIcon(p, 'is-inline') : '';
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
            const avgVal = fcAvgValue(p, visibleIdx, metric);
            const avgTxt =
              avgVal === null ? '—' : metric === 'xmins' ? `${Math.round(avgVal)}'` : avgVal.toFixed(2);
            return `<tr><td><button type="button" class="vx-fc-player" data-fc-pid="${p.id}">${imgHtml}<span class="vx-fc-pmeta"><span class="vx-fc-pname"><span>${vxEsc(p.name)}</span>${stHtml}</span><span class="vx-fc-psub">${badgeHtml}<span>${vxEsc(p.position || '')} · ${priceLabel}</span></span></span></button></td>${cells}<td class="${totalSorted ? 'is-sorted' : ''}"><span class="vx-fc-tot">${avgTxt}</span></td></tr>`;
          })
          .join('')
      : `<tr><td colspan="${visibleIdx.length + 2}" style="padding:24px;color:var(--muted,#94A3B8);">No players match your filters. <button type="button" class="vx-fc-btn" id="vxFcEmptyReset">Reset filters</button></td></tr>`;

    const filtersDrawer = forecastState.filtersOpen
      ? `<div class="vx-fc-filters-drawer">
          <label>Min mins <input id="vxFcMinMins" type="number" min="0" value="${vxEsc(forecastState.minMins)}"></label>
          <label>Max £m <input id="vxFcMaxPrice" type="number" min="0" step="0.1" value="${vxEsc(forecastState.maxPrice)}"></label>
          <label>Max own % <input id="vxFcMaxOwn" type="number" min="0" max="100" value="${vxEsc(forecastState.maxOwn)}"></label>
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
          <input id="vxFcSearch" class="vx-fc-input" type="text" placeholder="Search players" aria-label="Search players" value="${vxEsc(forecastState.q)}">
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
            ${teams.map((t) => `<option value="${vxEsc(t)}" ${forecastState.team === t ? 'selected' : ''}>${vxEsc(t)}</option>`).join('')}
          </select>
          <button type="button" class="vx-fc-btn ${forecastState.filtersOpen || hasFilterExtras ? 'is-on' : ''}" id="vxFcFiltersBtn">Filter Stats</button>
          <select id="vxFcGwRange" class="vx-fc-select vx-gw-range-sel" aria-label="Gameweek range">
            ${INS_GW_RANGES.map(([val, lbl]) => `<option value="${val}" ${forecastState.gwRange === val ? 'selected' : ''}>${lbl}</option>`).join('')}
          </select>
        </div>
        <div class="vx-fc-right">
          <button type="button" class="vx-fc-btn" id="vxFcRefreshBtn" ${forecastState.loading ? 'disabled' : ''} title="Refresh forecasts">${forecastState.loading ? '↻ …' : '↻ Refresh'}</button>
          <button type="button" class="vx-fc-btn ${forecastState.myTeam ? 'is-on' : ''}" id="vxFcMyTeam">My Team</button>
          <button type="button" class="vx-fc-btn ${forecastState.customOpen || hasCustom ? 'is-on' : ''}" id="vxFcCustomBtn">Customize</button>
          <button type="button" class="vx-fc-close" id="vxFcClose" aria-label="Close Player Forecast" title="Close Player Forecast">✕</button>
        </div>
      </div>
      ${filtersDrawer}
      ${customDrawer}
      <div class="vx-fc-scroll" tabindex="0" aria-label="Player forecasts table">
        <table class="vx-fc-table">
          <thead>
            <tr>
              <th class="${playerSorted ? 'is-sorted' : ''}" aria-sort="${playerSorted ? (sortDir === -1 ? 'descending' : 'ascending') : 'none'}"><button type="button" class="vx-fc-sortbtn" data-fc-sort="player">Player <span>${sortArrow('player')}</span></button></th>
              ${headCols}
              <th class="${totalSorted ? 'is-sorted' : ''}" aria-sort="${totalSorted ? (sortDir === -1 ? 'descending' : 'ascending') : 'none'}"><button type="button" class="vx-fc-sortbtn" data-fc-sort="avg">${metric === 'xmins' ? 'AVG xMins' : 'AVG xPts'} <span>${sortArrow('avg')}</span></button></th>
            </tr>
          </thead>
          <tbody>${bodyHtml}</tbody>
        </table>
      </div>
      <div class="vx-fc-footer">
        <label>Rows per page
          <select id="vxFcPageSize" aria-label="Rows per page">
            ${[26, 50, 100].map((n) => `<option value="${n}" ${forecastState.pageSize === n ? 'selected' : ''}>${n}</option>`).join('')}
          </select>
        </label>
        <span>${filtered.length} players${forecastState.rangeLoading === rngKey ? ' · Loading range…' : ''}</span>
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
    if (typeof window.drawPlayerDb === 'function') {
      window.drawPlayerDb();
    }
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
    panel.querySelector('#vxFcGwRange')?.addEventListener('change', (e) => {
      forecastState.gwRange = e.target.value || 'default';
      forecastState.hiddenGws.clear();
      forecastState.page = 0;
      fcEnsureRangeData(forecastState.gwRange);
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
      if (!forecastState.myTeam && !(_vxState()?.squad?.length)) {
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
      forecastState.pageSize = Number(e.target.value) || 26;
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
    if (!insightsStatsState.teamPerMatch || !isRate) return val;
    if (!played || played <= 0) return null;
    return val / played;
  }

  function insComputeFdrTiers(rows, cols) {
    const map = new Map();
    if (!Array.isArray(rows) || rows.length < 2) return map;
    for (const c of cols) {
      if (c.heat !== 'high' && c.heat !== 'low') continue;
      const vals = [];
      for (const r of rows) {
        const v = c.val(r);
        if (v !== null && Number.isFinite(v)) vals.push(v);
      }
      const n = vals.length;
      if (n < 2) continue;
      let minV = vals[0];
      let maxV = vals[0];
      for (let i = 1; i < n; i++) {
        if (vals[i] < minV) minV = vals[i];
        if (vals[i] > maxV) maxV = vals[i];
      }
      if (maxV - minV < 1e-9) continue;
      const colMap = new Map();
      for (const r of rows) {
        const v = c.val(r);
        if (v === null || !Number.isFinite(v)) continue;
        let betterCount = 0;
        if (c.heat === 'high') {
          for (let i = 0; i < n; i++) if (vals[i] < v - 1e-9) betterCount++;
        } else {
          for (let i = 0; i < n; i++) if (vals[i] > v + 1e-9) betterCount++;
        }
        const pct = betterCount / n;
        let tier = 'vx-fdr-tier-red';
        if (pct >= 0.80) tier = 'vx-fdr-tier-green';
        else if (pct >= 0.55) tier = 'vx-fdr-tier-cyan';
        else if (pct >= 0.30) tier = 'vx-fdr-tier-grey';
        colMap.set(r.id, tier);
      }
      map.set(c.key, colMap);
    }
    return map;
  }

  let insCachedBase = null;
  let insCachedAdv = null;
  let insCachedRows = [];
  let insCachedMaxMins = 1440;
  function insGetPlayerRows() {
    const vs = _vxStatsObj();
    const st = _vxState();
    const statsRows = Array.isArray(vs?.rows) ? vs.rows : [];
    const dbRows = Array.isArray(st?.playerDb)
      ? st.playerDb
      : (Array.isArray(window._vxCompactDb) ? window._vxCompactDb : []);
    const base = statsRows.length ? statsRows : dbRows;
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
      const row = Object.assign({}, p, { _adv: adv });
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
    const st = _vxState();
    const matrixTeams = Array.isArray(st?.teamMatrix?.teams) ? st.teamMatrix.teams : [];
    const catTeams = Array.isArray(st?.catalog?.teams) ? st.catalog.teams : [];
    const advTeams = insightsStatsState.advData?.teams || {};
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
        name: cur.name || t.name || t.short || t.short_name || String(t.id),
        team_short: t.short || t.short_name || cur.team_short || String(t.id),
        weeks: t.weeks || cur.weeks,
      });
    }
    if (!teamMap.size) {
      const playerPool = insGetPlayerRows();
      for (const p of playerPool) {
        if (p?.team_id == null || teamMap.has(+p.team_id)) continue;
        teamMap.set(+p.team_id, {
          id: +p.team_id,
          team_id: +p.team_id,
          name: p.team_name || p.team || p.team_short || `Team ${p.team_id}`,
          team_short: p.team_short || String(p.team_id),
        });
      }
    }
    for (const tidStr of Object.keys(advTeams)) {
      const tid = +tidStr;
      if (!Number.isFinite(tid) || teamMap.has(tid)) continue;
      teamMap.set(tid, {
        id: tid,
        team_id: tid,
        name: `Team ${tid}`,
        team_short: String(tid),
      });
    }
    return [...teamMap.values()].map((t) => ({
      ...t,
      _adv: advTeams[String(+t.id)] || null,
    }));
  }

  function insGetColumns(entity, category) {
    const perRate = insightsStatsState.per90;
    const fmtIntOrRate = (v) => (v === null ? '—' : perRate ? v.toFixed(2) : String(Math.round(v)));
    const fmtSignedDec2 = (v) => (v === null ? '—' : (v > 0 ? `+${v.toFixed(2)}` : v.toFixed(2)));
    const fmtDec2 = (v) => (v === null ? '—' : v.toFixed(2));
    const fmtPct1 = (v) => (v === null ? '—' : `${v.toFixed(1)}%`);
    const fmtPct2 = (v) => (v === null ? '—' : `${v.toFixed(2)}%`);
    const subPer90 = perRate ? 'per 90' : '';

    if (entity === 'players') {
      const getMins = (p) => insNum(p._adv?.mins) ?? insNum(p.minutes) ?? 0;
      const getApps = (p) => insNum(p._adv?.apps) ?? insNum(p.appearances) ?? insNum(p.starts) ?? null;
      const getTeamPlayed = (p) => {
        const advTeams = insightsStatsState.advData?.teams || {};
        const tp = insNum(advTeams[String(+p.team_id)]?.attack?.played);
        if (tp !== null && tp > 0) return tp;
        const maxGw = insNum(insightsStatsState.advData?.max_gw);
        return maxGw !== null && maxGw > 0 ? maxGw : null;
      };

      if (category === 'attack') {
        const goalsOf = (p) => insNum(p._adv?.goals) ?? insNum(p.goals_scored);
        const xgOf = (p) => insNum(p._adv?.xg) ?? insNum(p.expected_goals);
        const shotsOf = (p) => insNum(p._adv?.shots);
        const sotOf = (p) => insNum(p._adv?.sot);
        return {
          showFixtures: true,
          groups: null,
          defaultSort: 'goals',
          cols: [
            { key: 'mins', label: 'MINS', sub: '', val: (p) => getMins(p), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
            { key: 'goals', label: 'GOALS', sub: subPer90, val: (p) => insScalePlayer(getMins(p), goalsOf(p), true), fmt: fmtIntOrRate },
            {
              key: 'apps',
              label: 'APPS',
              sub: '',
              val: (p) => getApps(p),
              fmt: (v, p) => {
                if (v === null) return '—';
                const a = Math.round(v);
                const tp = p ? getTeamPlayed(p) : null;
                return tp !== null ? `${a}/${Math.max(tp, a)}` : String(a);
              },
            },
            { key: 'xg', label: 'XG', sub: subPer90, val: (p) => insScalePlayer(getMins(p), xgOf(p), true), fmt: fmtDec2 },
            {
              key: 'gvsxg',
              label: 'GOALS VS XG',
              sub: subPer90,
              val: (p) => {
                const g = goalsOf(p);
                const xg = xgOf(p);
                if (g === null || xg === null) return null;
                return insScalePlayer(getMins(p), g - xg, true);
              },
              fmt: (v) => (v === null ? '—' : v.toFixed(2)),
            },
            { key: 'shots', label: 'SHOTS', sub: subPer90, val: (p) => insScalePlayer(getMins(p), shotsOf(p), true), fmt: fmtIntOrRate },
            { key: 'sot', label: 'SOT', sub: subPer90, val: (p) => insScalePlayer(getMins(p), sotOf(p), true), fmt: fmtIntOrRate },
            {
              key: 'conv',
              label: 'CONV %',
              sub: '',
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
              sub: '',
              val: (p) => {
                const xg = xgOf(p);
                const sh = shotsOf(p);
                if (xg === null || sh === null || sh <= 0) return null;
                return xg / sh;
              },
              fmt: fmtDec2,
            },
            { key: 'pts', label: 'PTS', sub: subPer90, val: (p) => insScalePlayer(getMins(p), insNum(p.total_points), true), fmt: fmtIntOrRate },
            { key: 'own', label: 'OWN %', sub: '', val: (p) => insNum(p.selected_by_percent), fmt: fmtPct1 },
            { key: 'form', label: 'FORM', sub: '', val: (p) => insNum(p.form), fmt: fmtDec2 },
            { key: 'xgi', label: 'xGI', sub: subPer90, val: (p) => insScalePlayer(getMins(p), insNum(p.expected_goal_involvements), true), fmt: fmtDec2 },
            {
              key: 'ppm',
              label: 'PTS/£M',
              sub: '',
              val: (p) => {
                const pts = insNum(p.total_points);
                const pr = insNum(p.price_tenths);
                if (pts === null || pr === null || pr <= 0) return null;
                return pts / (pr / 10);
              },
              fmt: fmtDec2,
            },
            { key: 'bonus', label: 'BONUS', sub: subPer90, val: (p) => insScalePlayer(getMins(p), insNum(p.bonus), true), fmt: fmtIntOrRate },
          ],
        };
      }

      if (category === 'defence') {
        const dcActionsOf = (p) => {
          const dca = insNum(p.dc_actions) ?? insNum(p.defensive_contribution);
          if (dca !== null) return dca;
          const tck = insNum(p._adv?.tackles) ?? insNum(p._adv?.tackles_won);
          const cl = insNum(p._adv?.clearances);
          const bl = insNum(p._adv?.blocks);
          const it = insNum(p._adv?.ints);
          if (tck !== null || cl !== null || bl !== null || it !== null) {
            return (tck || 0) + (cl || 0) + (bl || 0) + (it || 0);
          }
          return null;
        };
        const tckOf = (p) => insNum(p.tackles) ?? insNum(p._adv?.tackles) ?? insNum(p._adv?.tackles_won);
        const cbiOf = (p) => {
          const cbi = insNum(p.clearances_blocks_interceptions);
          if (cbi !== null) return cbi;
          const cl = insNum(p._adv?.clearances);
          const bl = insNum(p._adv?.blocks);
          const it = insNum(p._adv?.ints);
          if (cl === null && bl === null && it === null) return null;
          return (cl || 0) + (bl || 0) + (it || 0);
        };
        const duelsOf = (p) => {
          const gw = insNum(p._adv?.gd_won);
          const aw = insNum(p._adv?.ad_won);
          if (gw === null && aw === null) return null;
          return (gw || 0) + (aw || 0);
        };
        return {
          showFixtures: false,
          groups: null,
          defaultSort: 'dc_hits',
          cols: [
            {
              key: 'mins',
              label: 'Mins',
              sub: perRate ? 'per gm' : 'total',
              val: (p) => {
                const m = getMins(p);
                if (!perRate) return m;
                const a = getApps(p);
                return a && a > 0 ? m / a : null;
              },
              fmt: (v) => (v === null ? '—' : perRate ? `${Math.round(v)}'` : String(Math.round(v))),
            },
            {
              key: 'pts',
              label: 'Pts',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), insNum(p.total_points), true),
              fmt: fmtIntOrRate,
            },
            {
              key: 'dc_hits',
              label: 'DC Hits',
              sub: '% of apps',
              val: (p) => {
                const h = insNum(p.dc_hits);
                const a = getApps(p);
                if (h === null || a === null || a <= 0) return null;
                const pct = Math.round((h / a) * 100);
                return pct + Math.min(99, h) * 0.001;
              },
              fmt: (v, p) => {
                if (v === null || !p) return '—';
                const h = insNum(p.dc_hits);
                const a = getApps(p);
                if (h === null || !a) return '—';
                return `${Math.round(h)} (${Math.round((h / a) * 100)}%)`;
              },
            },
            {
              key: 'dc',
              label: 'DC',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), dcActionsOf(p), true),
              fmt: fmtIntOrRate,
            },
            {
              key: 'cs',
              label: 'CS',
              sub: '',
              val: (p) => insNum(p.clean_sheets),
              fmt: (v) => (v === null ? '—' : String(Math.round(v))),
            },
            {
              key: 'gc',
              label: 'GC',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), insNum(p.goals_conceded) ?? insNum(p._adv?.gc), true),
              fmt: fmtIntOrRate,
            },
            {
              key: 'xgc',
              label: 'xGC',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), insNum(p.expected_goals_conceded), true),
              fmt: fmtDec2,
            },
            {
              key: 'tck',
              label: 'Tck',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), tckOf(p), true),
              fmt: fmtIntOrRate,
            },
            {
              key: 'cbi',
              label: 'CBI',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), cbiOf(p), true),
              fmt: fmtIntOrRate,
            },
            {
              key: 'rec',
              label: 'Rec',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), insNum(p.recoveries), true),
              fmt: fmtIntOrRate,
            },
            {
              key: 'duels',
              label: 'Duels',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), duelsOf(p), true),
              fmt: fmtIntOrRate,
            },
            {
              key: 'aerials',
              label: 'Aerials',
              sub: subPer90,
              val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.ad_won), true),
              fmt: fmtIntOrRate,
            },
            {
              key: 'og',
              label: 'OG',
              sub: '',
              val: (p) => insNum(p.own_goals) ?? 0,
              fmt: (v) => (v === null ? '0' : String(Math.round(v))),
            },
            { key: 'own', label: 'OWN %', sub: '', val: (p) => insNum(p.selected_by_percent), fmt: fmtPct1 },
            { key: 'form', label: 'FORM', sub: '', val: (p) => insNum(p.form), fmt: fmtDec2 },
            {
              key: 'ppm',
              label: 'PTS/£M',
              sub: '',
              val: (p) => {
                const pts = insNum(p.total_points);
                const pr = insNum(p.price_tenths);
                if (pts === null || pr === null || pr <= 0) return null;
                return pts / (pr / 10);
              },
              fmt: fmtDec2,
            },
            { key: 'bonus', label: 'BONUS', sub: subPer90, val: (p) => insScalePlayer(getMins(p), insNum(p.bonus), true), fmt: fmtIntOrRate },
            { key: 'bps', label: 'BPS', sub: subPer90, val: (p) => insScalePlayer(getMins(p), insNum(p.bps), true), fmt: fmtIntOrRate },
          ],
        };
      }

      // Goalkeeping
      return {
        showFixtures: false,
        groups: null,
        defaultSort: 'pts',
        cols: [
          {
            key: 'pts',
            label: 'Pts',
            sub: subPer90,
            val: (p) => insScalePlayer(getMins(p), insNum(p.total_points), true),
            fmt: fmtIntOrRate,
          },
          {
            key: 'saves',
            label: 'Saves',
            sub: subPer90,
            val: (p) => insScalePlayer(getMins(p), insNum(p.saves) ?? insNum(p._adv?.saves), true),
            fmt: fmtIntOrRate,
          },
          {
            key: 'gp',
            label: 'xGOT − G',
            sub: subPer90,
            val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.goals_prevented), true),
            fmt: fmtSignedDec2,
          },
          {
            key: 'cs',
            label: 'CS',
            sub: '',
            val: (p) => insNum(p.clean_sheets),
            fmt: (v) => (v === null ? '—' : String(Math.round(v))),
          },
          {
            key: 'gc',
            label: 'GC',
            sub: subPer90,
            val: (p) => insScalePlayer(getMins(p), insNum(p.goals_conceded) ?? insNum(p._adv?.gc), true),
            fmt: fmtIntOrRate,
          },
          {
            key: 'xgc',
            label: 'xGC',
            sub: subPer90,
            val: (p) => insScalePlayer(getMins(p), insNum(p.expected_goals_conceded), true),
            fmt: fmtDec2,
          },
          {
            key: 'xgot',
            label: 'xGOT Fcd',
            sub: subPer90,
            val: (p) => insScalePlayer(getMins(p), insNum(p._adv?.xgot_faced), true),
            fmt: fmtDec2,
          },
          {
            key: 'ps',
            label: 'PS',
            sub: '',
            val: (p) => insNum(p.penalties_saved),
            fmt: (v) => (v === null ? '0' : String(Math.round(v))),
          },
          {
            key: 'bonus',
            label: 'Bonus',
            sub: subPer90,
            val: (p) => insScalePlayer(getMins(p), insNum(p.bonus), true),
            fmt: fmtIntOrRate,
          },
          { key: 'own', label: 'OWN %', sub: '', val: (p) => insNum(p.selected_by_percent), fmt: fmtPct1 },
          { key: 'form', label: 'FORM', sub: '', val: (p) => insNum(p.form), fmt: fmtDec2 },
          {
            key: 'ppm',
            label: 'PTS/£M',
            sub: '',
            val: (p) => {
              const pts = insNum(p.total_points);
              const pr = insNum(p.price_tenths);
              if (pts === null || pr === null || pr <= 0) return null;
              return pts / (pr / 10);
            },
            fmt: fmtDec2,
          },
        ],
      };
    }

    // TEAMS entity
    const perMatch = Boolean(insightsStatsState.teamPerMatch);
    const subPerMatch = perMatch ? 'per gm' : '';
    const sec = category === 'defence' ? 'defence' : 'attack';
    const playedOf = (t) => insNum(t._adv?.[sec]?.played);
    const atkVal = (t, k) => insNum(t._adv?.attack?.[k]);
    const secVal = (t, k) => insNum(t._adv?.[sec]?.[k]);
    const fmtTeamCount = (v) => (v === null ? '—' : perMatch ? v.toFixed(2) : String(Math.round(v)));
    const fmtTeamDec1OrInt = (v) => (v === null ? '—' : perMatch ? v.toFixed(1) : String(Math.round(v)));
    const fmtTeamAvgMin = (v) => (v === null ? '—' : `${v.toFixed(1)}'`);
    const avgMinCol = (srcSec, heatMode) => ({
      key: 'avg_min',
      label: 'Avg',
      sub: 'Min',
      heat: heatMode,
      val: (t) => {
        const pl = playedOf(t);
        const g = insNum(t._adv?.[srcSec]?.goals);
        if (pl === null || g === null || g <= 0) return null;
        return (pl * 90) / g;
      },
      fmt: fmtTeamAvgMin,
    });

    if (category === 'attack') {
      const flat = [
        {
          key: 'played',
          label: 'MP',
          sub: '',
          heat: null,
          val: (t) => playedOf(t),
          fmt: (v) => (v === null ? '—' : String(Math.round(v))),
        },
        {
          key: 'touches_box',
          label: 'Box',
          sub: perMatch ? 'Touch/gm' : 'Touches',
          heat: 'high',
          val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'touches_box'), true),
          fmt: fmtTeamDec1OrInt,
        },
        {
          key: 'woodwork',
          label: 'Woodwork',
          sub: subPerMatch,
          heat: 'high',
          val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'woodwork'), true),
          fmt: fmtTeamCount,
        },
        {
          key: 'offsides',
          label: 'Offsides',
          sub: subPerMatch,
          heat: null,
          val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'offsides'), true),
          fmt: fmtTeamCount,
        },
      ];
      const groups = [
        {
          label: 'Penalties',
          cols: [
            {
              key: 'pen_att',
              label: 'Taken',
              sub: '',
              heat: 'high',
              val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'pen_att'), true),
              fmt: fmtTeamCount,
            },
            {
              key: 'pen_goals',
              label: 'Scored',
              sub: '',
              heat: 'high',
              val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'pen_goals'), true),
              fmt: fmtTeamCount,
            },
          ],
        },
        {
          label: 'Free Kicks',
          cols: [
            {
              key: 'fk_att',
              label: 'Taken',
              sub: '',
              heat: 'high',
              val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'fk_att'), true),
              fmt: fmtTeamCount,
            },
            {
              key: 'fk_goals',
              label: 'Scored',
              sub: '',
              heat: 'high',
              val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'fk_goals'), true),
              fmt: fmtTeamCount,
            },
          ],
        },
        {
          label: 'Headers',
          cols: [
            {
              key: 'hdr_att',
              label: 'Att',
              sub: '',
              heat: 'high',
              val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'hdr_att'), true),
              fmt: fmtTeamCount,
            },
            {
              key: 'hdr_goals',
              label: 'Goals',
              sub: '',
              heat: 'high',
              val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'hdr_goals'), true),
              fmt: fmtTeamCount,
            },
          ],
        },
        {
          label: 'Fast Breaks',
          cols: [
            {
              key: 'fb_att',
              label: 'Att',
              sub: '',
              heat: 'high',
              val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'fb_att'), true),
              fmt: fmtTeamCount,
            },
            {
              key: 'fb_goals',
              label: 'Goals',
              sub: '',
              heat: 'high',
              val: (t) => insScaleTeam(playedOf(t), atkVal(t, 'fb_goals'), true),
              fmt: fmtTeamCount,
            },
          ],
        },
      ];
      const tailCols = [avgMinCol('attack', 'low')];
      return {
        showFixtures: true,
        nameLabel: 'Club',
        fixturesLabel: 'Next Fixtures',
        flat,
        groups,
        tailCols,
        defaultSort: 'touches_box',
        cols: [...flat, ...groups.flatMap((g) => g.cols), ...tailCols],
      };
    }

    const goalsOf = (t) => secVal(t, 'goals');
    const xgOf = (t) => secVal(t, 'xg');
    const shotsOf = (t) => secVal(t, 'shots');
    const sotOf = (t) => secVal(t, 'sot');
    const isDef = sec === 'defence';
    const heatDir = isDef ? 'low' : 'high';
    const fmtTeamNum = (v) => (v === null ? '—' : perMatch ? v.toFixed(2) : String(Math.round(v)));
    const fmtTeamDec2 = (v) => (v === null ? '—' : v.toFixed(2));

    const teamCols = [
      { key: 'played', label: 'MP', sub: '', heat: null, val: (t) => playedOf(t), fmt: (v) => (v === null ? '—' : String(Math.round(v))) },
      { key: 'goals', label: isDef ? 'GA' : 'Goals', sub: subPerMatch, heat: heatDir, val: (t) => insScaleTeam(playedOf(t), goalsOf(t), true), fmt: fmtTeamNum },
      { key: 'xg', label: isDef ? 'xGA' : 'xG', sub: subPerMatch, heat: heatDir, val: (t) => insScaleTeam(playedOf(t), xgOf(t), true), fmt: fmtTeamDec2 },
      {
        key: 'gvsxg',
        label: isDef ? 'GA vs xGA' : 'G vs xG',
        sub: subPerMatch,
        heat: heatDir,
        val: (t) => {
          const g = goalsOf(t);
          const xg = xgOf(t);
          if (g === null || xg === null) return null;
          return insScaleTeam(playedOf(t), g - xg, true);
        },
        fmt: (v) => (v === null ? '—' : (v > 0 ? `+${v.toFixed(2)}` : v.toFixed(2))),
      },
      { key: 'shots', label: isDef ? 'Shots Fcd' : 'Shots', sub: subPerMatch, heat: heatDir, val: (t) => insScaleTeam(playedOf(t), shotsOf(t), true), fmt: fmtTeamNum },
      { key: 'sot', label: isDef ? 'SoT Fcd' : 'SoT', sub: subPerMatch, heat: heatDir, val: (t) => insScaleTeam(playedOf(t), sotOf(t), true), fmt: fmtTeamNum },
      {
        key: 'conv',
        label: 'Conv %',
        sub: '',
        heat: heatDir,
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
        label: isDef ? 'xGA / Shot' : 'xG / Shot',
        sub: '',
        heat: heatDir,
        val: (t) => {
          const xg = xgOf(t);
          const sh = shotsOf(t);
          if (xg === null || sh === null || sh <= 0) return null;
          return xg / sh;
        },
        fmt: fmtDec2,
      },
    ];

    if (isDef) {
      teamCols.push(
        {
          key: 'shots_box_pct',
          label: 'Box Shots %',
          sub: '',
          heat: 'low',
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
          label: 'Box Goals %',
          sub: '',
          heat: 'low',
          val: (t) => {
            const gib = insNum(t._adv?.defence?.goals_in_box);
            const g = goalsOf(t);
            if (gib === null || g === null || g <= 0) return null;
            return (gib / g) * 100;
          },
          fmt: fmtPct2,
        }
      );
    } else {
      teamCols.push(avgMinCol('attack', 'low'));
    }

    return {
      showFixtures: true,
      nameLabel: 'Club',
      fixturesLabel: 'Next Fixtures',
      groups: null,
      defaultSort: isDef ? 'xg' : 'goals',
      cols: teamCols,
    };
  }

  let insTeamPromise = null;
  let insStatsPromise = null;
  let insSearchTimer = 0;

  function triggerInsightsLoad(force = false) {
    if (force) {
      insightsStatsState.statsAttempted = false;
      insightsStatsState.statsError = '';
      insightsStatsState.teamAttempted = false;
      insightsStatsState.teamError = '';
      insightsStatsState.advAttempted = false;
    }
    const vs = _vxStatsObj();
    const st = _vxState();
    const playerRows = insGetPlayerRows();
    const teamRows = insGetTeamRows();
    if ((force || (!playerRows.length && !insightsStatsState.statsAttempted)) && !insStatsPromise) {
      insightsStatsState.statsAttempted = true;
      insightsStatsState.statsError = '';
      const p = typeof window.vxFetchPlayerStats === 'function'
        ? window.vxFetchPlayerStats(force)
        : (typeof window.ensurePlayerDb === 'function'
            ? window.ensurePlayerDb(force)
            : vxApiJson('/api/player-stats'));
      insStatsPromise = Promise.resolve(p)
        .then(async (res) => {
          if (res && Array.isArray(res.players) && res.players.length) {
            if (vs) {
              vs.rows = res.players;
              vs.meta = res;
              vs.updated = Date.now() / 1000;
            }
            window._vxCompactDb = res.players;
            if (st) {
              st.playerDb = res.players;
              if (res.matrix && !st.teamMatrix) st.teamMatrix = res.matrix;
            }
          } else if (Array.isArray(res) && res.length) {
            window._vxCompactDb = res;
            if (st) st.playerDb = res;
          } else if (!insGetPlayerRows().length) {
            const direct = await vxApiJson('/api/player-stats', force ? { cache: 'no-store' } : {})
              .catch(() => null);
            if (Array.isArray(direct?.players) && direct.players.length) {
              if (vs) {
                vs.rows = direct.players;
                vs.meta = direct;
                vs.updated = Date.now() / 1000;
              }
              window._vxCompactDb = direct.players;
              if (st) {
                st.playerDb = direct.players;
                if (direct.matrix && !st.teamMatrix) st.teamMatrix = direct.matrix;
              }
            }
          }
          if (!insGetPlayerRows().length) {
            insightsStatsState.statsError = 'Player statistics feed is currently unavailable.';
            insightsStatsState.statsAttempted = false;
          }
        })
        .catch((err) => {
          insightsStatsState.statsError = err?.message || 'Player statistics feed is currently unavailable.';
          insightsStatsState.statsAttempted = false;
        })
        .finally(() => {
          insStatsPromise = null;
          if (!forecastState.open && document.querySelector('#players.active')) {
            scheduleInsightsRender();
          }
        });
    }
    if ((force || (!teamRows.length && !insightsStatsState.teamAttempted) || !st?.teamMatrix?.teams?.length) && !insTeamPromise) {
      insightsStatsState.teamAttempted = true;
      insightsStatsState.teamError = '';
      const tmPromise = typeof window.ensureTeamMatrix === 'function'
        ? window.ensureTeamMatrix(force)
        : vxApiJson('/api/team-matrix?horizon=10');
      const catPromise = (!st?.catalog?.teams?.length)
        ? vxApiJson('/api/catalog').catch(() => null)
        : Promise.resolve(null);
      insTeamPromise = Promise.all([tmPromise, catPromise])
        .then(([tm, cat]) => {
          if (tm?.teams?.length && st && !st.teamMatrix) st.teamMatrix = tm;
          if (cat?.teams?.length && st && !st.catalog) st.catalog = cat;
          if (!insGetTeamRows().length && !tm?.teams?.length) {
            insightsStatsState.teamError = 'Team fixture matrix is currently unavailable.';
            insightsStatsState.teamAttempted = false;
          }
        })
        .catch((err) => {
          if (!insGetTeamRows().length) {
            insightsStatsState.teamError = err?.message || 'Team fixture matrix is currently unavailable.';
            insightsStatsState.teamAttempted = false;
          }
        })
        .finally(() => {
          insTeamPromise = null;
          if (!forecastState.open && document.querySelector('#players.active')) {
            scheduleInsightsRender();
          }
        });
    }
    ensureInsightsAdvData(force);
  }

  function renderInsightsStatsPanel() {
    const root = document.getElementById('players');
    if (!root || !root.classList.contains('active')) return;
    if (forecastState.open) {
      syncPlayerForecastVisibility();
      return;
    }

    ensureInsightsAdvData(false);

    const st = _vxState();
    const playerRows = insGetPlayerRows();
    const teamRows = insGetTeamRows();
    if ((!playerRows.length && !insightsStatsState.statsAttempted && !insStatsPromise) ||
        ((!teamRows.length || !st?.teamMatrix?.teams?.length) && !insightsStatsState.teamAttempted && !insTeamPromise)) {
      triggerInsightsLoad(false);
    }

    let wrap = root.querySelector('#vxInsightsStatsPanel');
    if (!wrap) {
      root.innerHTML = '';
      wrap = document.createElement('section');
      wrap.id = 'vxInsightsStatsPanel';
      wrap.className = 'vx-panel vx-ins-panel';
      root.appendChild(wrap);
    } else {
      Array.from(root.children).forEach((child) => {
        if (child !== wrap && child.id !== 'vxForecastPanel') child.remove();
      });
    }
    wrap.hidden = false;

    const entity = insightsStatsState.entity === 'teams' ? 'teams' : 'players';
    if (entity === 'teams' && insightsStatsState.category === 'goalkeeping') {
      insightsStatsState.category = 'attack';
    } else if (entity === 'players' && insightsStatsState.category === 'xg') {
      insightsStatsState.category = 'attack';
    }
    const category = insightsStatsState.category;
    const colCfg = insGetColumns(entity, category);
    const validKeys = new Set(['name', ...colCfg.cols.map((c) => c.key)]);
    if (!validKeys.has(insightsStatsState.sortKey)) {
      insightsStatsState.sortKey = colCfg.defaultSort;
      insightsStatsState.sortDir = (colCfg.defaultSort === 'avg_min' && entity === 'teams') ? 1 : -1;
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
        if (category === 'defence' && (p.position === 'GK' || +p.element_type === 1)) return false;
        if (q) {
          const hay = [p.name, p.web_name, p.first_name, p.second_name, p.team_short, p.team].join(' ').toLowerCase();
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

    const showFx = colCfg.showFixtures !== false;
    const nameLabel = colCfg.nameLabel || 'NAME';
    const fxLabel = colCfg.fixturesLabel || 'NEXT FIXTURES';
    const renderTh = (c, rowSpan = 1, extraCls = '') => {
      const sorted = insightsStatsState.sortKey === c.key;
      const subHtml = c.sub ? `<span class="vx-ins-thsub">${vxEsc(c.sub)}</span>` : '';
      const colCls = `vx-ins-col-${c.key}`;
      return `<th ${rowSpan > 1 ? `rowspan="${rowSpan}"` : ''} class="${colCls}${extraCls ? ` ${extraCls}` : ''}${sorted ? ' is-sorted' : ''}" aria-sort="${sorted ? (sortDir < 0 ? 'descending' : 'ascending') : 'none'}">
        <button type="button" class="vx-ins-sortbtn" data-ins-sort="${vxEsc(c.key)}"><span class="vx-ins-thstack"><span class="vx-ins-thmain">${vxEsc(c.label)}</span>${subHtml}</span>${arrowFor(c.key)}</button>
      </th>`;
    };

    const fxThHtml = showFx ? `<th class="vx-ins-fxcol">${vxEsc(fxLabel)}</th>` : '';
    const fxGroupThHtml = showFx ? `<th rowspan="2" class="vx-ins-fxcol">${vxEsc(fxLabel)}</th>` : '';
    let theadHtml = '';
    if (colCfg.groups) {
      const row1Flat = (colCfg.flat || []).map((c) => renderTh(c, 2)).join('');
      const row1Groups = colCfg.groups
        .map((g, idx) => `<th colspan="${g.cols.length}" class="vx-ins-group-th${idx === 0 ? ' is-first-group' : ''}">${vxEsc(g.label)}</th>`)
        .join('');
      const row1Tail = (colCfg.tailCols || []).map((c) => renderTh(c, 2, 'vx-ins-tail-th')).join('');
      const row2Sub = colCfg.groups
        .flatMap((g) => g.cols.map((c, idx) => renderTh(c, 1, idx === 0 ? 'vx-ins-grp-start' : '')))
        .join('');
      theadHtml = `
        <tr>
          <th rowspan="2" class="vx-ins-namecol ${insightsStatsState.sortKey === 'name' ? 'is-sorted' : ''}"><button type="button" class="vx-ins-sortbtn" data-ins-sort="name"><span class="vx-ins-thstack"><span class="vx-ins-thmain">${vxEsc(nameLabel)}</span></span>${arrowFor('name')}</button></th>
          ${fxGroupThHtml}
          ${row1Flat}${row1Groups}${row1Tail}
        </tr>
        <tr class="vx-ins-subrow">${row2Sub}</tr>
      `;
    } else {
      theadHtml = `
        <tr>
          <th class="vx-ins-namecol ${insightsStatsState.sortKey === 'name' ? 'is-sorted' : ''}"><button type="button" class="vx-ins-sortbtn" data-ins-sort="name"><span class="vx-ins-thstack"><span class="vx-ins-thmain">${vxEsc(nameLabel)}</span></span>${arrowFor('name')}</button></th>
          ${fxThHtml}
          ${colCfg.cols.map((c) => renderTh(c, 1)).join('')}
        </tr>
      `;
    }

    const fixFn = (item) => insFixturesStrip(item);
    const imgFn = typeof window.imgTag === 'function' ? window.imgTag : () => '';
    const badgeFn = typeof window.badgeTag === 'function' ? window.badgeTag : () => '';
    const stFn = typeof window.vxStatusIcon === 'function' ? window.vxStatusIcon : () => '';

    const vsObj = _vxStatsObj();
    const emptyColSpan = colCfg.cols.length + 1 + (showFx ? 1 : 0);
    const isLoadingInitial = !shown.length && (
      (entity === 'players' && !playerRows.length && Boolean(insStatsPromise || vsObj?.loading || window._vxPlayerStatsPromise || insightsStatsState.advPromise)) ||
      (entity === 'teams' && !teamRows.length && Boolean(insTeamPromise || insightsStatsState.advPromise))
    );
    const unavailableMsg = !shown.length && !isLoadingInitial && (
      (entity === 'players' && !playerRows.length)
        ? (insightsStatsState.statsError || 'Player statistics are temporarily unavailable.')
        : (entity === 'teams' && !teamRows.length)
          ? (insightsStatsState.teamError || 'Team statistics are temporarily unavailable.')
          : ''
    );

    const groupStarts = new Set((colCfg.groups || []).map((g) => g.cols[0]?.key).filter(Boolean));
    const tailKeys = new Set((colCfg.tailCols || []).map((c) => c.key));

    const leaderByCol = new Map();
    if (entity === 'teams' && filtered.length > 1) {
      for (const c of colCfg.cols) {
        if (c.heat !== 'high' && c.heat !== 'low') continue;
        let best = null;
        for (const row of filtered) {
          const v = c.val(row);
          if (v === null || v === undefined || !Number.isFinite(Number(v))) continue;
          const nv = Number(v);
          if (c.heat === 'low' && c.key === 'avg_min' && nv <= 0) continue;
          if (best === null) best = nv;
          else if (c.heat === 'high' ? nv > best : nv < best) best = nv;
        }
        if (best !== null && (c.heat !== 'high' || best > 0)) {
          leaderByCol.set(c.key, best);
        }
      }
    }

    const tbodyHtml = shown.length
      ? shown
          .map((item) => {
            const cells = colCfg.cols
              .map((c) => {
                const raw = c.val(item);
                const sorted = insightsStatsState.sortKey === c.key;
                const clsParts = [`vx-ins-col-${c.key}`];
                if (sorted) clsParts.push('is-sorted');
                if (groupStarts.has(c.key)) clsParts.push('vx-ins-grp-start');
                if (tailKeys.has(c.key)) clsParts.push('vx-ins-tail-td');
                if ((c.key === 'gvsxg' || c.key === 'gp') && raw !== null) {
                  if (raw > 0.005) clsParts.push('is-pos');
                  else if (raw < -0.005) clsParts.push('is-neg');
                }
                const leaderVal = leaderByCol.get(c.key);
                const isLeader =
                  entity === 'teams' &&
                  leaderVal !== undefined &&
                  raw !== null &&
                  raw !== undefined &&
                  Number.isFinite(Number(raw)) &&
                  Math.abs(Number(raw) - leaderVal) < 1e-6;
                const formatted = vxEsc(c.fmt(raw, item));
                const inner = isLeader ? `<span class="vx-ins-leader">${formatted}</span>` : formatted;
                return `<td class="${clsParts.join(' ')}">${inner}</td>`;
              })
              .join('');

            if (entity === 'players') {
              const clubTag = badgeFn(item);
              const statusHtml = stFn(item, 'is-inline');
              const fxTd = showFx ? `<td class="vx-fixtures vx-ins-fxcol">${fixFn(item)}</td>` : '';
              return `<tr>
                <td class="vx-player vx-ins-namecol">
                  <button type="button" class="vx-person vx-ins-person" data-ins-pid="${item.id}">
                    ${imgFn(item, 'vx-photo')}
                    <span class="vx-ins-pmeta">
                      <strong class="vx-pname-row"><span class="vx-pname-txt">${vxEsc(item.name)}</span>${statusHtml}</strong>
                      <small>${clubTag}<span>${vxEsc(item.position || '')} · ${insMoney(item.price_tenths)}</span></small>
                    </span>
                  </button>
                </td>
                ${fxTd}
                ${cells}
              </tr>`;
            }

            const clubBadge = badgeFn({ team_id: item.id, team_short: item.team_short, badge_urls: item.badge_urls });
            const fxTd = showFx ? `<td class="vx-fixtures vx-ins-fxcol">${fixFn({ team_id: item.id })}</td>` : '';
            return `<tr>
              <td class="vx-player vx-ins-namecol">
                <button type="button" class="vx-person vx-ins-person vx-ins-teamrow" data-ins-tid="${item.id}">
                  ${clubBadge}
                  <span class="vx-ins-pmeta">
                    <strong class="vx-pname-row"><span class="vx-pname-txt">${vxEsc(item.name)}</span></strong>
                    <small>${vxEsc(item.team_short || '')}</small>
                  </span>
                </button>
              </td>
              ${fxTd}
              ${cells}
            </tr>`;
          })
          .join('')
      : isLoadingInitial
        ? `<tr><td colspan="${emptyColSpan}" class="vx-ins-empty">Loading ${entity} statistics…</td></tr>`
        : unavailableMsg
          ? `<tr><td colspan="${emptyColSpan}" class="vx-ins-empty">${vxEsc(unavailableMsg)} <button type="button" class="vx-ins-resetbtn" id="vxInsRetryBtn">Retry</button></td></tr>`
          : `<tr><td colspan="${emptyColSpan}" class="vx-ins-empty">No ${entity} match your search or filter. <button type="button" class="vx-ins-resetbtn" id="vxInsEmptyReset">Reset</button></td></tr>`;

    const rateLabel = 'Per 90';
    const dMin = Math.min(insightsStatsState.minMins, insightsStatsState.maxMins);
    const dMax = Math.max(insightsStatsState.minMins, insightsStatsState.maxMins);
    const minPct = maxSeasonMins > 0 ? (dMin / maxSeasonMins) * 100 : 0;
    const maxPct = maxSeasonMins > 0 ? (dMax / maxSeasonMins) * 100 : 100;

    const inlineFilterHtml =
      entity === 'players' && insightsStatsState.filterOpen
        ? `<div class="vx-ins-inline-filter" id="vxInsInlineFilter" role="region" aria-label="Filter players by minutes played">
             <div class="vx-ins-inline-head">
               <span class="vx-ins-inline-title" id="vxInsRangeLabel">MINS PLAYED: ${dMin} - ${dMax}</span>
               <div class="vx-ins-inline-actions">
                 <button type="button" class="vx-ins-inline-reset" id="vxInsDrawerReset"${insightsStatsState.minsActive ? '' : ' hidden'}>Reset</button>
                 <button type="button" class="vx-ins-inline-close" id="vxInsDrawerClose" aria-label="Close minutes filter">✕</button>
               </div>
             </div>
             <div class="vx-ins-rangeslider vx-ins-rangeslider--purple">
               <div class="vx-ins-range-track">
                 <div class="vx-ins-range-fill" id="vxInsRangeFill" style="left:${minPct.toFixed(1)}%;width:${Math.max(0, maxPct - minPct).toFixed(1)}%"></div>
               </div>
               <input type="range" id="vxInsSliderMin" min="0" max="${maxSeasonMins}" step="10" value="${dMin}" aria-label="Minimum minutes played" style="z-index:${dMin > maxSeasonMins * 0.85 ? 5 : 3}">
               <input type="range" id="vxInsSliderMax" min="0" max="${maxSeasonMins}" step="10" value="${dMax}" aria-label="Maximum minutes played" style="z-index:4">
             </div>
           </div>`
        : '';

    const catOptions =
      entity === 'players'
        ? [
            ['attack', 'ATTACK'],
            ['defence', 'DEFENCE'],
            ['goalkeeping', 'GOALKEEPING'],
          ]
        : [
            ['attack', 'ATTACK BREAKDOWN'],
            ['xg', 'XG & SHOTS'],
            ['defence', 'DEFENCE'],
          ];

    const minsChipHtml =
      entity === 'players' && insightsStatsState.minsActive
        ? `<span class="vx-ins-minchip">mins played: ${dMin} - ${dMax}<button type="button" id="vxInsClearMins" aria-label="Clear minutes filter">✕</button></span>`
        : '';

    const fdrLegendHtml =
      entity === 'teams'
        ? `<span class="vx-fdr-legend" aria-label="Fixture difficulty scale"><span>Easier fixture</span><i class="vx-fdr-sw green"></i><i class="vx-fdr-sw cyan"></i><i class="vx-fdr-sw grey"></i><i class="vx-fdr-sw red"></i><span>Harder</span></span>`
        : '';

    const attackNoteHtml =
      entity === 'players' && category === 'attack'
        ? `<span class="vx-ins-note">Conv % includes blocked shots</span>`
        : entity === 'teams'
          ? `${fdrLegendHtml}<span class="vx-ins-note vx-ins-note-gold">Gold marks the league leader${category === 'attack' ? ' · Avg Min = minutes per goal' : ''}</span>`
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
            <div id="vxInsTeamModeSeg" class="vx-ins-modeseg" role="group" aria-label="Team stat aggregation mode" hidden>
              <button type="button" class="vx-ins-modebtn-seg" data-ins-teammode="total">Total</button>
              <button type="button" class="vx-ins-modebtn-seg" data-ins-teammode="match">Per Match</button>
            </div>
          </div>
        </div>

        <div class="vx-ins-row2">
          <div class="vx-ins-row2-left">
            <select id="vxInsCat" class="vx-ins-catselect" aria-label="Statistics category"></select>
            <button type="button" id="vxInsFilterBtn" class="vx-ins-filterbtn" aria-label="Filter players by minutes">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/></svg>
              <span>Filter</span>
            </button>
            <select id="vxInsGwRange" class="vx-ins-catselect vx-gw-range-sel" aria-label="Gameweek range">
              ${INS_GW_RANGES.map(([val, lbl]) => `<option value="${val}" ${insightsStatsState.gwRange === val ? 'selected' : ''}>${lbl}</option>`).join('')}
            </select>
            <button type="button" id="vxInsRefreshBtn" class="vx-ins-filterbtn" aria-label="Refresh statistics" title="Refresh statistics">↻ Refresh</button>
            <span id="vxInsMetaSlot" class="vx-ins-meta"></span>
          </div>
        </div>

        <div id="vxInsInlineFilterSlot"></div>

        <div class="vx-ins-scroll" tabindex="0" aria-label="Insights statistics table">
          <table class="vx-table vx-ins-table vx-ins-cat-${vxEsc(entity)}-${vxEsc(category)}">
            <thead id="vxInsThead"></thead>
            <tbody id="vxInsTbody"></tbody>
          </table>
        </div>

        <div class="vx-bottom vx-ins-bottom">
          <label>Rows per page
            <select id="vxInsPageSize" aria-label="Rows per page">
              ${[26, 50, 100].map((n) => `<option value="${n}">${n}</option>`).join('')}
            </select>
          </label>
          <span id="vxInsCount"></span>
          <span class="vx-space"></span>
          <span id="vxInsPageInfo"></span>
          <button type="button" class="vx-btn" id="vxInsPrev">‹ Prev</button>
          <button type="button" class="vx-btn" id="vxInsNext">Next ›</button>
        </div>
      `;
      wrap._vxInsBuilt = true;
      bindInsightsStatsEvents(wrap);
    }

    const tblEl = wrap.querySelector('.vx-ins-table');
    if (tblEl) {
      tblEl.className = `vx-table vx-ins-table vx-ins-cat-${entity}-${category}`;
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
      const hideRate = entity === 'teams';
      rateToggle.hidden = hideRate;
      rateToggle.style.display = hideRate ? 'none' : '';
      rateToggle.setAttribute('aria-hidden', String(hideRate));
      rateToggle.classList.toggle('is-blue', Boolean(insightsStatsState.per90));
      rateToggle.setAttribute('aria-pressed', String(Boolean(insightsStatsState.per90)));
    }
    const rateLabelEl = wrap.querySelector('#vxInsRateLabel');
    if (rateLabelEl && rateLabelEl.textContent !== rateLabel) rateLabelEl.textContent = rateLabel;

    const teamSeg = wrap.querySelector('#vxInsTeamModeSeg');
    if (teamSeg) {
      const hideTeamSeg = entity !== 'teams';
      teamSeg.hidden = hideTeamSeg;
      teamSeg.style.display = hideTeamSeg ? 'none' : '';
      teamSeg.setAttribute('aria-hidden', String(hideTeamSeg));
      teamSeg.querySelectorAll('[data-ins-teammode]').forEach((b) => {
        const active = b.dataset.insTeammode === (insightsStatsState.teamPerMatch ? 'match' : 'total');
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-pressed', String(active));
      });
    }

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
      const hideFilter = entity !== 'players';
      filterBtn.hidden = hideFilter;
      filterBtn.style.display = hideFilter ? 'none' : '';
      filterBtn.setAttribute('aria-hidden', String(hideFilter));
      filterBtn.classList.toggle('is-active', Boolean(insightsStatsState.minsActive || insightsStatsState.filterOpen));
      filterBtn.setAttribute('aria-expanded', String(Boolean(insightsStatsState.filterOpen)));
    }

    const metaSlot = wrap.querySelector('#vxInsMetaSlot');
    if (metaSlot) metaSlot.innerHTML = `${minsChipHtml}${attackNoteHtml}`;

    const theadEl = wrap.querySelector('#vxInsThead');
    const tbodyEl = wrap.querySelector('#vxInsTbody');
    if (theadEl) theadEl.innerHTML = theadHtml;
    if (tbodyEl) tbodyEl.innerHTML = tbodyHtml;

    const gwRangeSel = wrap.querySelector('#vxInsGwRange');
    if (gwRangeSel) gwRangeSel.value = insightsStatsState.gwRange || 'default';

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

    const filterSlot = wrap.querySelector('#vxInsInlineFilterSlot');
    if (filterSlot) {
      const filterWanted = Boolean(entity === 'players' && insightsStatsState.filterOpen);
      const hasInlineFilter = Boolean(filterSlot.querySelector('#vxInsInlineFilter'));
      if (!filterWanted) {
        if (hasInlineFilter) filterSlot.innerHTML = '';
      } else if (!hasInlineFilter || Number(filterSlot.dataset.maxMins || 0) !== maxSeasonMins) {
        filterSlot.dataset.maxMins = String(maxSeasonMins);
        filterSlot.innerHTML = inlineFilterHtml;
      } else {
        const lbl = filterSlot.querySelector('#vxInsRangeLabel');
        if (lbl) lbl.textContent = `MINS PLAYED: ${dMin} - ${dMax}`;
        const fill = filterSlot.querySelector('#vxInsRangeFill');
        if (fill) {
          fill.style.left = `${minPct.toFixed(1)}%`;
          fill.style.width = `${Math.max(0, maxPct - minPct).toFixed(1)}%`;
        }
        const rst = filterSlot.querySelector('#vxInsDrawerReset');
        if (rst) rst.hidden = !insightsStatsState.minsActive;
        const sMin = filterSlot.querySelector('#vxInsSliderMin');
        const sMax = filterSlot.querySelector('#vxInsSliderMax');
        if (sMin && document.activeElement !== sMin) sMin.value = String(dMin);
        if (sMax && document.activeElement !== sMax) sMax.value = String(dMax);
        if (sMin) sMin.style.zIndex = dMin > maxSeasonMins * 0.85 ? '5' : '3';
      }
    }
  }

  function bindInsightsStatsEvents(wrap) {
    if (wrap._vxInsBound) return;
    wrap._vxInsBound = true;

    const getMaxMins = () => Number(insightsStatsState.maxSeasonMins) || 1440;

    const applyInlineRange = (lo, hi) => {
      const maxSeasonMins = getMaxMins();
      insightsStatsState.minMins = lo;
      insightsStatsState.maxMins = hi;
      insightsStatsState.draftMin = lo;
      insightsStatsState.draftMax = hi;
      insightsStatsState.minsActive = lo > 0 || hi < maxSeasonMins;
      insightsStatsState.page = 0;
      renderInsightsStatsPanel();
    };

    wrap.addEventListener('click', async (e) => {
      const t = e.target;
      if (!(t instanceof Element)) return;

      const entityBtn = t.closest('[data-ins-entity]');
      if (entityBtn) {
        const nextEntity = entityBtn.dataset.insEntity;
        if (!nextEntity || insightsStatsState.entity === nextEntity) return;
        insightsStatsState.entity = nextEntity;
        if (nextEntity === 'teams') {
          if (insightsStatsState.category === 'goalkeeping') insightsStatsState.category = 'attack';
        } else {
          if (insightsStatsState.category === 'xg') insightsStatsState.category = 'attack';
        }
        insightsStatsState.filterOpen = false;
        insightsStatsState.page = 0;
        const cfg = insGetColumns(insightsStatsState.entity, insightsStatsState.category);
        insightsStatsState.sortKey = cfg.defaultSort;
        insightsStatsState.sortDir = -1;
        renderInsightsStatsPanel();
        return;
      }

      const teamModeBtn = t.closest('[data-ins-teammode]');
      if (teamModeBtn) {
        insightsStatsState.teamPerMatch = teamModeBtn.dataset.insTeammode === 'match';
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
        if (!insightsStatsState.minsActive) {
          insightsStatsState.minMins = 0;
          insightsStatsState.maxMins = maxSeasonMins;
        }
        insightsStatsState.draftMin = insightsStatsState.minMins;
        insightsStatsState.draftMax = insightsStatsState.maxMins;
        insightsStatsState.filterOpen = !insightsStatsState.filterOpen;
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsRetryBtn')) {
        triggerInsightsLoad(true);
        renderInsightsStatsPanel();
        return;
      }

      const refreshBtn = t.closest('#vxInsRefreshBtn');
      if (refreshBtn) {
        refreshBtn.disabled = true;
        refreshBtn.textContent = '↻ …';
        insightsStatsState.statsAttempted = true;
        insightsStatsState.statsError = '';
        insightsStatsState.teamAttempted = true;
        insightsStatsState.teamError = '';
        insightsStatsState.advAttempted = true;
        try {
          const vs = _vxStatsObj();
          const st = _vxState();
          insCachedBase = null;
          insCachedAdv = null;
          const statsPromise =
            typeof window.vxFetchPlayerStats === 'function'
              ? window.vxFetchPlayerStats(true)
              : fetch('/api/player-stats?refresh=1', { cache: 'no-store' }).then(async (res) => {
                  if (!res.ok) return null;
                  const d = await res.json();
                  if (Array.isArray(d?.players) && d.players.length) {
                    if (vs) {
                      vs.rows = d.players;
                      vs.meta = d;
                      vs.updated = Date.now() / 1000;
                    }
                    window._vxCompactDb = d.players;
                    if (st) {
                      st.playerDb = d.players;
                      if (d.matrix) st.teamMatrix = d.matrix;
                    }
                  }
                  return d;
                });
          await Promise.allSettled([
            statsPromise,
            ensureInsightsAdvData(true),
            typeof window.ensureTeamMatrix === 'function' ? window.ensureTeamMatrix(true) : Promise.resolve(),
          ]);
          if (!insGetPlayerRows().length) {
            insightsStatsState.statsError = 'Player statistics feed is currently unavailable.';
          }
          renderInsightsStatsPanel();
          if (typeof window.toast === 'function') window.toast(insGetPlayerRows().length ? 'Insights stats refreshed' : 'Insights data unavailable');
        } catch (_e) {
          insightsStatsState.statsError = 'Refresh failed';
          if (typeof window.toast === 'function') window.toast('Refresh failed');
        } finally {
          if (refreshBtn.isConnected) {
            refreshBtn.disabled = false;
            refreshBtn.textContent = '↻ Refresh';
          }
        }
        return;
      }

      if (t.closest('#vxInsClearMins')) {
        const maxSeasonMins = getMaxMins();
        applyInlineRange(0, maxSeasonMins);
        return;
      }

      if (t.closest('#vxInsEmptyReset')) {
        const maxSeasonMins = getMaxMins();
        insightsStatsState.q = '';
        const searchEl = wrap.querySelector('#vxInsSearch');
        if (searchEl) searchEl.value = '';
        applyInlineRange(0, maxSeasonMins);
        return;
      }

      if (t.closest('#vxInsDrawerClose')) {
        insightsStatsState.filterOpen = false;
        renderInsightsStatsPanel();
        return;
      }

      if (t.closest('#vxInsDrawerReset')) {
        const maxSeasonMins = getMaxMins();
        applyInlineRange(0, maxSeasonMins);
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
          insightsStatsState.sortDir = (key === 'name' || key === 'avg_min') ? 1 : -1;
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
        if (tid && typeof window.vxOpenTeamDialog === 'function') {
          window.vxOpenTeamDialog(tid);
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

      if (t.id === 'vxInsGwRange') {
        insightsStatsState.gwRange = t.value || 'default';
        if (insParseGwRange(insightsStatsState.gwRange)) insEnsureMatrix38();
        renderInsightsStatsPanel();
        return;
      }

      if (t.id === 'vxInsPageSize') {
        insightsStatsState.pageSize = Number(t.value) || 26;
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
          if (!forecastState.open && document.querySelector('#players.active')) {
            renderInsightsStatsPanel();
          }
        }, 90);
        return;
      }

      const maxSeasonMins = getMaxMins();
      const sMin = wrap.querySelector('#vxInsSliderMin');
      const sMax = wrap.querySelector('#vxInsSliderMax');

      if (t.id === 'vxInsSliderMin') {
        const curMax = Math.max(0, Math.min(maxSeasonMins, Number(sMax?.value ?? maxSeasonMins)));
        const lo = Math.max(0, Math.min(Number(t.value) || 0, curMax));
        t.value = String(lo);
        applyInlineRange(lo, curMax);
      } else if (t.id === 'vxInsSliderMax') {
        const curMin = Math.max(0, Math.min(maxSeasonMins, Number(sMin?.value ?? 0)));
        const hi = Math.min(maxSeasonMins, Math.max(Number(t.value) || 0, curMin));
        t.value = String(hi);
        applyInlineRange(curMin, hi);
      }
    });
  }

  function installPlayerForecastView() {
    ensureInsightsModeBar();
    if (typeof window.drawPlayerDb === 'function' && !window.drawPlayerDb._vxForecastWrapped) {
      const wrappedDraw = function () {
        const activeId = getActiveTabId();
        syncPlayerForecastControls(activeId);
        if (activeId !== 'players') return;
        scheduleInsightsRender();
      };
      wrappedDraw._vxForecastWrapped = true;
      window.drawPlayerDb = wrappedDraw;
    }
    if (typeof window.showTab === 'function' && !window.showTab._vxForecastWrapped) {
      const origShow = window.showTab;
      const wrappedShow = function () {
        const prevActiveId = getActiveTabId();
        insightsStatsState.filterOpen = false;
        forecastState.filtersOpen = false;
        forecastState.customOpen = false;
        document.getElementById('moreMenu')?.classList.remove('open');
        document.getElementById('moreBtn')?.setAttribute('aria-expanded', 'false');
        if (typeof window.mpClosePop === 'function') window.mpClosePop();
        document.getElementById('modal')?.classList.remove('show');
        const td = document.getElementById('vxTeamDialog');
        if (td && td.open) { try { td.close(); } catch (_) {} }
        const out = origShow.apply(this, arguments);
        const activeId = getActiveTabId();
        if (prevActiveId === 'rivals' && activeId !== 'rivals' && typeof window.rvAbortBackground === 'function') {
          window.rvAbortBackground();
        }
        syncPlayerForecastControls(activeId);
        if (activeId === 'players') {
          if (forecastState.open) {
            ensurePlayerForecastData();
            scheduleInsightsRender();
          } else {
            scheduleInsightsRender();
          }
        }
        syncLiveNetRankTone();
        if (activeId === 'pitch') syncPitchScheduleHeight();
        setTimeout(syncPitchClubBackdrops, 0);
        return out;
      };
      wrappedShow._vxForecastWrapped = true;
      window.showTab = wrappedShow;
    }
    syncPlayerForecastControls(getActiveTabId());
    if (getActiveTabId() === 'players' && !forecastState.open) {
      renderInsightsStatsPanel();
    }
  }

  /* 15b. Pitch-Only Club Color Backdrop & Transparent Logo Watermark */
  const PITCH_CLUB_BG = {
    ARS: 'linear-gradient(155deg, #d71920 0%, #8f0a12 100%)',
    AVL: 'linear-gradient(155deg, #670e36 0%, #430722 70%, #95bfe5 160%)',
    BOU: 'linear-gradient(155deg, #d71920 0%, #6b0c12 72%, #18181b 100%)',
    BRE: 'linear-gradient(155deg, #e30613 0%, #960610 100%)',
    BHA: 'linear-gradient(155deg, #0057b8 0%, #003575 100%)',
    BUR: 'linear-gradient(155deg, #6c1d45 0%, #46102c 72%, #99d6ea 160%)',
    CHE: 'linear-gradient(155deg, #034694 0%, #022a5e 100%)',
    COV: 'linear-gradient(155deg, #27a9e1 0%, #0369a1 100%)',
    CRY: 'linear-gradient(155deg, #1b458f 0%, #163670 62%, #c4122e 100%)',
    EVE: 'linear-gradient(155deg, #003399 0%, #001f63 100%)',
    FUL: 'linear-gradient(155deg, #f8fafc 0%, #cbd5e1 100%)',
    HUL: 'linear-gradient(155deg, #f5a400 0%, #b46900 100%)',
    IPS: 'linear-gradient(155deg, #0044aa 0%, #00296b 100%)',
    LEE: 'linear-gradient(155deg, #f1f5f9 0%, #cbd5e1 70%, #1d428a 145%)',
    LIV: 'linear-gradient(155deg, #c8102e 0%, #86091e 100%)',
    MCI: 'linear-gradient(155deg, #6cabdd 0%, #3b7db3 100%)',
    MUN: 'linear-gradient(155deg, #da291c 0%, #8f140d 100%)',
    NEW: 'linear-gradient(155deg, #27272a 0%, #09090b 100%)',
    NFO: 'linear-gradient(155deg, #dd0000 0%, #8e0000 100%)',
    SUN: 'linear-gradient(155deg, #eb172b 0%, #9b0c1a 100%)',
    TOT: 'linear-gradient(155deg, #eef2f9 0%, #c6d3e8 78%, #132257 150%)',
    WHU: 'linear-gradient(155deg, #7a263a 0%, #4d1423 72%, #1bb1e7 165%)',
    WOL: 'linear-gradient(155deg, #fdb913 0%, #c48504 100%)',
  };
  const PITCH_CODE_SHORT = {
    1: 'MUN', 2: 'LEE', 3: 'ARS', 4: 'NEW', 6: 'TOT', 7: 'AVL', 8: 'CHE',
    9: 'COV', 11: 'EVE', 14: 'LIV', 17: 'NFO', 21: 'WHU', 31: 'CRY', 36: 'BHA',
    39: 'WOL', 40: 'IPS', 43: 'MCI', 54: 'FUL', 56: 'SUN', 88: 'HUL', 90: 'BUR',
    91: 'BOU', 94: 'BRE',
  };

  function resolvePitchClub(box) {
    const teams = window.state?.catalog?.teams || window.HOME?.data?.teams || [];
    let short = String(box.dataset.teamShort || '').toUpperCase().trim();
    let code = Number(box.dataset.teamCode || 0) || 0;
    let badgeUrls = box.dataset.badgeUrl ? [box.dataset.badgeUrl] : [];

    const photoImg = box.querySelector('img.photo, img.mp-photo, img.rv-pcard-photo, img.ml-pcard-photo');
    const pid = Number(photoImg?.dataset.vortexPlayer || 0);
    if ((!short || !code || !badgeUrls.length) && pid > 0) {
      const pools = [
        window.state?.squad,
        window.HOME?.data?.elements,
        window.state?.catalog?.players,
        window.state?.playerDb,
        window.vxStats?.rows,
        window.MP?.data?.candidates,
        window.MP?.weeks?.[window.MP?.wi]?.players,
        window.state?.teamPlanner?.all_players,
      ];
      let p = null;
      for (const arr of pools) {
        if (Array.isArray(arr)) {
          p = arr.find((x) => +x.id === pid);
          if (p) break;
        }
      }
      if (p) {
        const tid = p.team_id ?? (Number.isInteger(p.team) ? p.team : null);
        const tm = teams.find((t) => +t.id === +tid || t.short_name === p.team_short || t.short_name === p.team);
        if (!short) short = String(tm?.short_name || p.team_short || (typeof p.team === 'string' ? p.team : '')).toUpperCase().trim();
        if (!code) code = Number(tm?.code || p.team_code || 0) || 0;
        if (!badgeUrls.length) {
          badgeUrls = [...(tm?.badge_urls || []), ...(p.badge_urls || [])].filter(Boolean);
        }
      }
    }

    if (!code || !badgeUrls.length || !short) {
      const badgeEl = box.querySelector('img.badge, img.rv-pcard-crest, img.ml-pcard-badge');
      const src = badgeEl?.getAttribute('src') || '';
      if (src && !badgeUrls.includes(src) && !src.includes('/api/jersey/')) badgeUrls.unshift(src);
      const m = src.match(/(?:\/crest\/|\/badges\/\d+\/t)(\d+)\.png/i);
      if (m && !code) code = Number(m[1]) || 0;
    }

    if (!short && code) {
      const tm = teams.find((t) => +t.code === code);
      short = String(tm?.short_name || PITCH_CODE_SHORT[code] || '').toUpperCase().trim();
    }
    if (!code && short) {
      const tm = teams.find((t) => String(t.short_name || '').toUpperCase() === short);
      code = Number(tm?.code || 0) || 0;
      if (!code) {
        const found = Object.entries(PITCH_CODE_SHORT).find(([, s]) => s === short);
        if (found) code = Number(found[0]) || 0;
      }
    }
    if (code) {
      const localCrest = `/crest/${code}.png`;
      if (!badgeUrls.includes(localCrest)) badgeUrls.unshift(localCrest);
    }
    if (typeof window.badgeUrlsFor === 'function' && (short || code)) {
      try {
        const extra = window.badgeUrlsFor({ team_short: short, team_code: code });
        if (Array.isArray(extra)) {
          for (const u of extra) {
            if (u && !badgeUrls.includes(u) && !u.includes('/api/jersey/')) badgeUrls.push(u);
          }
        }
      } catch (_e) {}
    }

    return { short, code, badgeUrls };
  }

  function clearPitchPortraitBackdrop(box) {
    if (box.dataset.vxPitchBgApplied) {
      box.style.removeProperty('background');
      delete box.dataset.vxPitchBgApplied;
    }
    box.querySelector('.vx-pitch-wm')?.remove();
  }

  function syncPitchClubBackdrops() {
    document.querySelectorAll('.homeSquad[data-home-view="list"] .vxHomePortrait').forEach(clearPitchPortraitBackdrop);

    const selector = [
      '.homeSquad:not([data-home-view="list"]) .pCard .vxHomePortrait',
      '#manualplan .mp-pitch .mp-portrait',
      '#planner .tpPitch .mp-pitch .mp-portrait',
      '#rivals .rv-site-pitch .rv-pcard-top',
      '#rivals .rv-pitch-bench .rv-pcard-top',
      'dialog.rv-dialog .rv-pcard-top',
      '.ml-pcard.is-xy-circle .ml-pcard-circle',
      '.ml-pcard:not(.is-xy-circle) .ml-pcard-top',
    ].join(', ');

    document.querySelectorAll(selector).forEach((box) => {
      const photoImg = box.querySelector('img.photo, img.mp-photo, img.rv-pcard-photo, img.ml-pcard-photo');
      if (photoImg) {
        photoImg.style.setProperty('background', 'transparent', 'important');
      }

      const { short, badgeUrls } = resolvePitchClub(box);
      const bg = PITCH_CLUB_BG[short];
      if (bg && box.dataset.vxPitchBgApplied !== short) {
        box.style.setProperty('background', bg, 'important');
        box.dataset.vxPitchBgApplied = short;
      }

      const photoSrc = photoImg?.getAttribute('src') || '';
      const photoIsCrestFallback = !photoImg || photoSrc.includes('/badges/') || photoSrc.includes('/crest/') || photoSrc.includes('/api/jersey/');
      const wmSrc = badgeUrls[0] || '';
      let wm = box.querySelector('.vx-pitch-wm');

      if (!wmSrc || photoIsCrestFallback) {
        if (wm) wm.remove();
        return;
      }

      if (!wm) {
        wm = document.createElement('img');
        wm.className = 'vx-pitch-wm';
        wm.alt = '';
        wm.setAttribute('aria-hidden', 'true');
        wm.decoding = 'async';
        wm.loading = 'lazy';
        box.insertBefore(wm, box.firstChild);
      }

      if (wm.dataset.wmKey !== `${short}:${wmSrc}`) {
        wm.dataset.wmKey = `${short}:${wmSrc}`;
        wm.dataset.wmFallbacks = JSON.stringify(badgeUrls.slice(1));
        wm.dataset.wmIdx = '0';
        wm.onerror = function () {
          try {
            const list = JSON.parse(this.dataset.wmFallbacks || '[]');
            const idx = Number(this.dataset.wmIdx || '0');
            if (idx < list.length) {
              this.dataset.wmIdx = String(idx + 1);
              this.src = list[idx];
              return;
            }
          } catch (_e) {}
          this.style.display = 'none';
        };
        wm.style.display = '';
        wm.src = wmSrc;
      }
    });
  }

  let pitchBackdropObserverInstalled = false;
  function observePitchClubBackdrops() {
    if (pitchBackdropObserverInstalled || !('MutationObserver' in window)) return;
    pitchBackdropObserverInstalled = true;
    let rafId = 0;
    const queue = () => {
      if (rafId) return;
      rafId = requestAnimationFrame(() => {
        rafId = 0;
        syncPitchClubBackdrops();
      });
    };
    const obs = new MutationObserver((records) => {
      for (const r of records) {
        if (r.type === 'attributes') {
          if (r.attributeName === 'data-home-view') { queue(); return; }
          if (r.attributeName === 'src' && r.target.matches?.('img.photo, img.mp-photo, img.rv-pcard-photo, img.ml-pcard-photo')) {
            queue(); return;
          }
          continue;
        }
        for (const n of r.addedNodes) {
          if (n.nodeType !== 1) continue;
          if (n.classList?.contains('vx-pitch-wm')) continue;
          if (n.matches?.('.vxHomePortrait, .mp-portrait, .rv-pcard-top, .ml-pcard-circle, .ml-pcard-top, .pCard, .mp-person, .rv-pcard, .ml-pcard, .pitchWrap, .mp-pitch, .rv-pitch-shell, .ml-pitch, dialog.rv-dialog, dialog.ml-dialog') ||
              n.querySelector?.('.vxHomePortrait, .mp-portrait, .rv-pcard-top, .ml-pcard-circle, .ml-pcard-top')) {
            queue();
            return;
          }
        }
      }
    });
    obs.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['data-home-view', 'src'],
    });
  }

  /* 16. Live Data Bootstrap */
  function init() {
    document.getElementById('ds-pulse-panel')?.remove();
    document.getElementById('vxPitchCardPreview')?.remove();
    installCompactRenderers();
    installUnifiedPlayerModals();
    installPlanMarketPlayersUpgrade();
    installVideosHub();
    installPlayerForecastView();
    buildDesktopSidebar();
    upgradeBottomDock();
    injectNavSymbols();
    ensureHomeSharePlacement();
    syncWorkspaceState();
    syncLiveNetRankTone();
    syncPitchScheduleHeight();
    ensureHomeEditorialHero();
    enhanceHomeOverview();
    if (typeof window.renderPitch === 'function' && !window.renderPitch._vxHeroWrapped) {
      const origRenderPitch = window.renderPitch;
      const wrappedRenderPitch = function () {
        const out = origRenderPitch.apply(this, arguments);
        ensureHomeEditorialHero();
        syncPitchClubBackdrops();
        return out;
      };
      wrappedRenderPitch._vxHeroWrapped = true;
      window.renderPitch = wrappedRenderPitch;
    }
    attachKeyboardShortcuts();
    attachRipple();
    attachMetricMotion();
    optimizeImages();
    observeUI();
    syncPitchClubBackdrops();
    observePitchClubBackdrops();
    scheduleBackgroundPrefetch();
    registerServiceWorker();
  }

  if (typeof window.homeRender === 'function' && !window.homeRender._vxEnhanced) {
    const origHomeRender = window.homeRender;
    const wrappedHomeRender = function () {
      const out = origHomeRender.apply(this, arguments);
      enhanceHomeOverview();
      syncLiveNetRankTone();
      if (typeof window.vxRenderStudio === 'function') window.vxRenderStudio();
      syncPitchClubBackdrops();
      return out;
    };
    wrappedHomeRender._vxEnhanced = true;
    window.homeRender = wrappedHomeRender;
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();


