/* ==========================================================================
   FPL VORTEX — Lightweight Offline-First Service Worker
   - Cache-first for versioned static assets (CSS, JS, manifest, icons)
   - Network-first for HTML navigation and read-only GET API calls
   - Never caches POST requests or non-200 responses
   ========================================================================== */

const CACHE_NAME = 'fpl-vortex-static-v17';
const STATIC_ASSETS = [
  '/manifest.webmanifest',
  '/assets/aistudio/logo_988005b6.png',
  '/icons/maskable-icon.svg',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(STATIC_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Cache-first for immutable design-system, crest & PWA assets
  if (STATIC_ASSETS.includes(url.pathname) || url.pathname === '/1.png' || url.pathname === '/logo.png' || url.pathname === '/logo-icon.png' || url.pathname.startsWith('/crest/')) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        });
      })
    );
    return;
  }

  // Always go straight to network on explicit refresh=1, _vxr reloads, or /api/refresh
  if (url.pathname === '/api/refresh' || url.searchParams.get('refresh') === '1' || url.searchParams.has('_vxr')) {
    event.respondWith(fetch(request, { cache: 'no-store' }));
    return;
  }

  // Network-first for HTML & read-only API calls, falling back to cache offline
  if (request.mode === 'navigate' || url.pathname.startsWith('/api/')) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(() => caches.match(request))
    );
  }
});
