/* ==========================================================================
   FPL VORTEX — Clean Progressive Enhancements
   1. Restyles #tabsBottom to exact glowing 7-tab dock order & SVG icons:
      Home | Fixtures | Plan | Rival Tracker | Players | Optimize | More ▲
   2. Places colorful glowing symbolic FDR & Refresh buttons (with hover name
      tooltips) right after ‹ Gameweek X › inside #pitch .vxDashNav
   3. Subtle button ripple, lazy images, theme fallback, and SW update.
   - Zero unwanted summary panels injected at top of page.
   - Zero changes to FDR ratings, matrix cells, or math formulas.
   ========================================================================== */

(() => {
  const prefersReducedMotion = window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* 1. OS Theme fallback when no explicit preference exists */
  try {
    const saved = localStorage.getItem('vortex_theme');
    if (!saved && window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) {
      document.documentElement.setAttribute('data-theme', 'light');
    }
  } catch (_err) {}

  /* 2. Exact glowing SVG icons matching the reference dock image */
  const DOCK_ORDER = ['pitch', 'fixtureinsights', 'manualplan', 'rivals', 'playerinsights', 'planner', '__more__'];

  const DOCK_LABELS = {
    pitch: 'Home',
    fixtureinsights: 'Fixtures',
    manualplan: 'Plan',
    rivals: 'Rival Tracker',
    playerinsights: 'Insights',
    planner: 'Optimize',
    __more__: 'More ▴',
  };

  const DOCK_SVGS = {
    pitch: `<svg class="vx-dock-svg" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="dockHome" x1="6" y1="5" x2="30" y2="32" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#ffe7a0"/><stop offset="55%" stop-color="#f6b85b"/><stop offset="100%" stop-color="#d88227"/>
        </linearGradient>
      </defs>
      <path d="M5 17.2L18 6.5L31 17.2" stroke="url(#dockHome)" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M9 15.8V28.5C9 29.6 9.9 30.5 11 30.5H25C26.1 30.5 27 29.6 27 28.5V15.8L18 8.3L9 15.8Z" fill="url(#dockHome)" fill-opacity="0.22" stroke="url(#dockHome)" stroke-width="2" stroke-linejoin="round"/>
      <path d="M18 16.5L19.6 20.4L23.5 22L19.6 23.6L18 27.5L16.4 23.6L12.5 22L16.4 20.4L18 16.5Z" fill="#fff0bd"/>
    </svg>`,
    fixtureinsights: `<svg class="vx-dock-svg" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="dockFix" x1="4" y1="6" x2="32" y2="30" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#8cf0ff"/><stop offset="100%" stop-color="#1ca7ec"/>
        </linearGradient>
      </defs>
      <rect x="6" y="8" width="20" height="17" rx="3" fill="url(#dockFix)" fill-opacity="0.16" stroke="url(#dockFix)" stroke-width="2"/>
      <path d="M6 13.5H26M11 6V10M21 6V10" stroke="url(#dockFix)" stroke-width="2" stroke-linecap="round"/>
      <path d="M10.5 17.5L13.5 20.5M13.5 17.5L10.5 20.5M17.5 18L20 20.5M20 18L17.5 20.5" stroke="#baf5ff" stroke-width="1.6" stroke-linecap="round"/>
      <ellipse cx="24" cy="25.5" rx="7" ry="4" fill="#0d2233" stroke="url(#dockFix)" stroke-width="1.9"/>
      <path d="M17 25.5V28.2C17 29.8 20.1 31 24 31C27.9 31 31 29.8 31 28.2V25.5" stroke="url(#dockFix)" stroke-width="1.9"/>
    </svg>`,
    manualplan: `<svg class="vx-dock-svg" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="dockPlan" x1="8" y1="5" x2="28" y2="32" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#a2ffd9"/><stop offset="100%" stop-color="#22c993"/>
        </linearGradient>
      </defs>
      <rect x="8.5" y="7.5" width="19" height="23.5" rx="3.2" fill="url(#dockPlan)" fill-opacity="0.14" stroke="url(#dockPlan)" stroke-width="2"/>
      <rect x="13.5" y="5" width="9" height="4.5" rx="1.6" fill="#0d2233" stroke="url(#dockPlan)" stroke-width="1.8"/>
      <path d="M13 14.5L16.5 18M16.5 14.5L13 18" stroke="#c8ffea" stroke-width="1.8" stroke-linecap="round"/>
      <circle cx="22.5" cy="16.2" r="2.1" stroke="#a2ffd9" stroke-width="1.7"/>
      <path d="M14 25.5C15.5 21.5 20 21.5 22.5 20.5" stroke="#c8ffea" stroke-width="1.8" stroke-linecap="round"/>
      <path d="M20.5 19.3L23.1 20.3L22 22.8" stroke="#c8ffea" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M20 26L23.5 29M23.5 26L20 29" stroke="#a2ffd9" stroke-width="1.6" stroke-linecap="round"/>
    </svg>`,
    rivals: `<svg class="vx-dock-svg" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="dockRiv" x1="5" y1="6" x2="31" y2="30" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#ff9b95"/><stop offset="100%" stop-color="#ea433f"/>
        </linearGradient>
      </defs>
      <circle cx="16.5" cy="17.5" r="10.5" fill="url(#dockRiv)" fill-opacity="0.12" stroke="url(#dockRiv)" stroke-width="1.9"/>
      <circle cx="16.5" cy="17.5" r="6.3" stroke="url(#dockRiv)" stroke-width="1.5" stroke-opacity="0.85"/>
      <circle cx="16.5" cy="17.5" r="2.3" fill="#ff9b95"/>
      <path d="M16.5 4.8V30.2M3.8 17.5H29.2M16.5 17.5L23.8 10.2" stroke="url(#dockRiv)" stroke-width="1.5" stroke-linecap="round"/>
      <path d="M25.5 18L30.8 20.2V24.6C30.8 28 28.4 30.2 25.5 31.3C22.6 30.2 20.2 28 20.2 24.6V20.2L25.5 18Z" fill="#2a1114" stroke="url(#dockRiv)" stroke-width="2" stroke-linejoin="round"/>
      <path d="M25.5 21V28" stroke="#ffb3af" stroke-width="1.5" stroke-linecap="round"/>
    </svg>`,
    playerinsights: `<svg class="vx-dock-svg" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="dockPl" x1="5" y1="6" x2="31" y2="31" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#d2b2ff"/><stop offset="100%" stop-color="#7c4dff"/>
        </linearGradient>
      </defs>
      <path d="M13 7.5L18 10.5L23 7.5L29.5 12L26.5 18L23.5 16.5V29.5H12.5V16.5L9.5 18L6.5 12L13 7.5Z" fill="url(#dockPl)" fill-opacity="0.24" stroke="url(#dockPl)" stroke-width="2" stroke-linejoin="round"/>
      <circle cx="18" cy="17" r="2.7" stroke="#ecdfff" stroke-width="1.6"/>
      <path d="M14.2 24.5C14.8 22.1 16.3 21 18 21C19.7 21 21.2 22.1 21.8 24.5" stroke="#ecdfff" stroke-width="1.6" stroke-linecap="round"/>
      <path d="M28.5 7L29.3 9.2L31.5 10L29.3 10.8L28.5 13L27.7 10.8L25.5 10L27.7 9.2L28.5 7Z" fill="#e6ccff"/>
    </svg>`,
    planner: `<svg class="vx-dock-svg" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="dockOptBolt" x1="10" y1="4" x2="22" y2="28" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#fff09d"/><stop offset="55%" stop-color="#ffb84d"/><stop offset="100%" stop-color="#f26a2e"/>
        </linearGradient>
        <linearGradient id="dockOptGear" x1="18" y1="16" x2="31" y2="30" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#ff99d6"/><stop offset="100%" stop-color="#d9468f"/>
        </linearGradient>
      </defs>
      <path d="M18.5 4.8L8.5 19H16L13.5 31.2L24.5 15.8H16.8L18.5 4.8Z" fill="url(#dockOptBolt)" fill-opacity="0.3" stroke="url(#dockOptBolt)" stroke-width="2" stroke-linejoin="round"/>
      <circle cx="24" cy="24" r="4.8" fill="#231223" stroke="url(#dockOptGear)" stroke-width="2.2"/>
      <circle cx="24" cy="24" r="1.9" fill="#ffbbe3"/>
      <path d="M24 17.5V19M24 29V30.5M17.5 24H19M29 24H30.5M19.4 19.4L20.5 20.5M27.5 27.5L28.6 28.6M28.6 19.4L27.5 20.5M20.5 27.5L19.4 28.6" stroke="url(#dockOptGear)" stroke-width="1.8" stroke-linecap="round"/>
      <path d="M27.5 7.5L28.3 9.7L30.5 10.5L28.3 11.3L27.5 13.5L26.7 11.3L24.5 10.5L26.7 9.7L27.5 7.5Z" fill="#ffe699"/>
    </svg>`,
    __more__: `<svg class="vx-dock-svg" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="dockMore" x1="6" y1="14" x2="30" y2="22" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#f2b8ff"/><stop offset="100%" stop-color="#c084fc"/>
        </linearGradient>
      </defs>
      <circle cx="10" cy="18" r="3" fill="url(#dockMore)"/>
      <circle cx="18" cy="18" r="3" fill="url(#dockMore)"/>
      <circle cx="26" cy="18" r="3" fill="url(#dockMore)"/>
    </svg>`,
  };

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
        iconWrap.innerHTML = DOCK_SVGS[key] || '';
        const labelSpan = document.createElement('span');
        labelSpan.className = 'vx-dock-label';
        labelSpan.textContent = DOCK_LABELS[key] || btn.textContent.trim();
        btn.replaceChildren(iconWrap, labelSpan);
        btn.setAttribute('aria-label', DOCK_LABELS[key].replace(/\s*▴$/, ''));
      }
      if (changedOrder) bar.appendChild(btn);
    });
  }

  /* 3. Symbolic colorful FDR & Refresh buttons right after ‹ Gameweek X › */
  const FDR_SYM_SVG = `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <rect x="3" y="3" width="8" height="8" rx="2" fill="#43df8c"/>
    <rect x="13" y="3" width="8" height="8" rx="2" fill="#4dd8ff"/>
    <rect x="3" y="13" width="8" height="8" rx="2" fill="#f6b85b"/>
    <rect x="13" y="13" width="8" height="8" rx="2" fill="#ff5d7a"/>
  </svg>`;

  const REFRESH_SYM_SVG = `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path d="M20 11A8 8 0 1 0 17.6 17" stroke="url(#vxRefGrad)" stroke-width="2.4" stroke-linecap="round"/>
    <path d="M20 5V11H14" stroke="url(#vxRefGrad)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
    <defs>
      <linearGradient id="vxRefGrad" x1="4" y1="4" x2="20" y2="20" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stop-color="#4dd8ff"/>
        <stop offset="100%" stop-color="#43df8c"/>
      </linearGradient>
    </defs>
  </svg>`;

  let refreshTask = null;
  function setRefreshBusy(busy) {
    document.querySelectorAll('#pitch .vx-sym-btn.is-refresh').forEach(btn => {
      btn.disabled = busy;
      btn.classList.toggle('is-busy', busy);
      btn.setAttribute('aria-busy', String(busy));
      btn.dataset.tooltip = busy ? 'Refreshing…' : 'Refresh';
    });
  }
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
    refBtn.addEventListener('click', async () => {
      if (refreshTask) return;
      setRefreshBusy(true);
      refreshTask = (async () => {
        const res = await fetch('/api/refresh', { method: 'POST', cache: 'no-store', signal: AbortSignal.timeout(20000) });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data.ok) throw new Error(data.error || 'Refresh failed');
        // Do not overwrite manual picks or launch a parallel manager sync.
        const results = await Promise.allSettled([
          typeof vxDashLoadMatches === 'function' ? vxDashLoadMatches(true) : null,
          typeof refreshLive === 'function' ? refreshLive(false) : null,
        ]);
        if (results.some(r => r.status === 'rejected')) throw new Error('Some data could not be refreshed');
      })();
      try {
        await refreshTask;
        if (typeof toast === 'function') toast('Official FPL feeds refreshed');
      } catch (_err) {
        if (typeof toast === 'function') toast('Live refresh failed — kept last available data');
      } finally {
        refreshTask = null;
        setRefreshBusy(false);
      }
    });

    group.append(fdrBtn, refBtn);
    nav.appendChild(group);
    if (refreshTask) setRefreshBusy(true);
  }

  /* 4. Button ripple micro-interaction (excludes FDR & nav icon tooltips) */
  function attachRipple() {
    if (prefersReducedMotion) return;
    document.addEventListener('pointerdown', (e) => {
      const target = e.target.closest('button, .btn');
      if (!target || target.disabled) return;
      if (target.closest('#teamMatrix, #vxInsightsFdr, .matrixCell, .vortex-fdr, .fdrStrip, .rolling-grid, .vx-sym-btn')) return;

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

  /* 5. Lazy-load non-hero images */
  function optimizeImages() {
    document.querySelectorAll('img').forEach((img, index) => {
      if (index > 0 && !img.hasAttribute('loading')) img.setAttribute('loading', 'lazy');
      if (!img.hasAttribute('decoding')) img.setAttribute('decoding', 'async');
    });
  }

  /* 6. Keep enhancements alive across SPA re-renders of Home & bottom dock */
  function observeUI() {
    if (!('MutationObserver' in window)) return;
    let rafPending = false;
    const schedule = () => {
      if (rafPending) return;
      rafPending = true;
      requestAnimationFrame(() => {
        rafPending = false;
        upgradeBottomDock();
        injectNavSymbols();
      });
    };

    const pitch = document.getElementById('pitch');
    const footer = document.querySelector('.footer');
    if (pitch) new MutationObserver(() => {
      if (!pitch.querySelector('.vxDashNav') || pitch.querySelector('.vx-nav-sym-group')) return;
      schedule();
    }).observe(pitch, { childList: true, subtree: true });
    if (footer) new MutationObserver(schedule).observe(footer, { childList: true, subtree: true });
  }

  /* Skip link: first Tab stop jumps past the navigation to the page content */
  function addSkipLink() {
    if (document.querySelector('.vxSkip')) return;
    const main = document.querySelector('main.shell');
    if (!main) return;
    if (!main.id) main.id = 'main-content';
    main.setAttribute('tabindex', '-1');
    const a = document.createElement('a');
    a.className = 'vxSkip';
    a.href = '#' + main.id;
    a.textContent = 'Skip to content';
    a.addEventListener('click', () => main.focus({ preventScroll: false }));
    document.body.prepend(a);
  }

  function addRailHeading() {
    const footer = document.querySelector('nav.footer');
    if (!footer || footer.querySelector('.vx-rail-heading')) return;
    const heading = document.createElement('p');
    heading.className = 'vx-rail-heading';
    heading.textContent = 'FPL VORTEX';
    footer.prepend(heading);
  }

  function init() {
    addSkipLink();
    addRailHeading();
    document.getElementById('ds-pulse-panel')?.remove();
    upgradeBottomDock();
    injectNavSymbols();
    attachRipple();
    optimizeImages();
    observeUI();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
})();
