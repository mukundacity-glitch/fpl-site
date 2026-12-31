/* VORTEX release cache: public static art only. Never persist private manager
   responses, current forecasts, error bodies or HTML behind authentication. */
const CACHE_NAME = 'fpl-vortex-static-v18';
const STATIC_ASSETS = new Set(['/manifest.webmanifest','/assets/aistudio/logo_988005b6.png','/icons/maskable-icon.svg','/1.png','/logo.png','/logo-icon.png']);
self.addEventListener('install', event => { event.waitUntil(self.skipWaiting()); });
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith('fpl-vortex-') && key !== CACHE_NAME).map(key => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  // Never return cached personalized or stale data after a deployment.
  if (request.mode === 'navigate' || url.pathname.startsWith('/api/')) {
    event.respondWith(fetch(request, {cache:'no-store'}));
    return;
  }
  if (!STATIC_ASSETS.has(url.pathname) && !url.pathname.startsWith('/crest/')) return;
  event.respondWith(fetch(request).then(response => {
    if (response.ok && !/no-store|private/i.test(response.headers.get('Cache-Control') || '')) {
      const copy = response.clone();
      event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.put(request, copy)).catch(()=>{}));
    }
    return response;
  }).catch(async error => {
    const cache = await caches.open(CACHE_NAME);
    return (await cache.match(request)) || Promise.reject(error);
  }));
});
