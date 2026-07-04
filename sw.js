const CACHE = 'tharnthip-v4';
const ASSETS = [
  '/manifest.json', '/icon-192.png', '/icon-512.png', '/logo.png',
  '/vendor/react.development.js', '/vendor/react-dom.development.js',
  '/vendor/babel.min.js', '/vendor/tailwind.js',
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))
    ).then(() => clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;

  // Never cache API calls — they must always hit the live server (auth,
  // task state, points). Serving a stale /api/state would show wrong farm
  // data and a stale auth token offline isn't useful anyway.
  if (req.url.includes('/api/')) return;

  // HTML and manifest.json must be network-first: a cache-first app shell
  // previously caused a stale build (from before login/API existed) to
  // silently mask every later code change in the browser, with no visible
  // error — manifest.json hit the exact same trap once it started carrying
  // real app identity (name shown on the install shortcut) instead of
  // placeholder values. Only fall back to cache when truly offline.
  if (req.mode === 'navigate' || req.destination === 'document' || req.url.endsWith('/manifest.json')) {
    e.respondWith(
      fetch(req).then(resp => {
        const copy = resp.clone();
        caches.open(CACHE).then(c => c.put(req, copy));
        return resp;
      }).catch(() => caches.match(req))
    );
    return;
  }

  // Icons/logo: cache-first is fine, they're truly static image bytes.
  e.respondWith(
    caches.match(req).then(cached => cached || fetch(req))
  );
});
