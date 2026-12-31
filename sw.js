const CACHE_NAME = 'thai-study-v65-0';
const REQUIRED_ASSETS = [
  './',
  './index.html',
  './data-words.js',
  './data-sentences.js',
  './data-grammar.js',
  './data-daily.js'
];
const OPTIONAL_ASSETS = [
  './manifest.json',
  './icons/favicon-32.png',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/apple-touch-icon.png'
];

async function networkFirstWithTimeout(req, fallbackUrl, timeoutMs = 4000) {
  const netPromise = fetch(req).then((res) => {
    if (res && res.ok) {
      const copy = res.clone();
      caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
    }
    return res;
  });

  const cached = await caches.match(req);
  if (!cached) {
    try {
      return await netPromise;
    } catch (e) {
      if (req.mode === 'navigate') {
        const navFallback = await caches.match(fallbackUrl);
        if (navFallback) return navFallback;
      }
      return Response.error();
    }
  }

  let timer;
  const timeoutPromise = new Promise((resolve) => {
    timer = setTimeout(() => resolve(null), timeoutMs);
  });

  try {
    const winner = await Promise.race([
      netPromise.catch(() => null),
      timeoutPromise
    ]);
    clearTimeout(timer);
    if (winner) return winner;
    netPromise.catch(() => {});
    return cached;
  } catch (e) {
    clearTimeout(timer);
    return cached;
  }
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(async (cache) => {
      await cache.addAll(REQUIRED_ASSETS);
      await Promise.allSettled(
        OPTIONAL_ASSETS.map((asset) => cache.add(asset).catch(() => {}))
      );
      await self.skipWaiting();
    })
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('thai-study-') && k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);

  if (url.hostname.includes('translate.google')) return;
  if (url.origin === self.location.origin && (url.pathname.includes('/play/') || url.pathname.includes('/library/'))) return;

  if (url.origin === self.location.origin) {
    event.respondWith(networkFirstWithTimeout(req, './index.html', 4000));
    return;
  }

  if (
    url.hostname === 'fonts.googleapis.com' ||
    url.hostname === 'fonts.gstatic.com' ||
    url.hostname === 'cdn.jsdelivr.net'
  ) {
    event.respondWith(
      caches.match(req).then((cached) => {
        const netFetch = fetch(req)
          .then((res) => {
            if (res && (res.ok || res.type === 'opaque')) {
              const copy = res.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
            }
            return res;
          })
          .catch(() => cached);
        return cached || netFetch;
      })
    );
  }
});
