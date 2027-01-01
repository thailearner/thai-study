const CACHE_NAME = 'library-thai-pwa-v53';
const REQUIRED_ASSETS = [
  './index.html',
  './manifest.webmanifest',
  './data/catalog.js',
  '../data-words.js'
];
const OPTIONAL_ASSETS = [
  './data/loyal-pin.js',
  './data/whale-store.js',
  './data/pluto.js',
  './data/us.js',
  './data/girl-rules.js',
  './data/kapook-ciize.js',
  './data/enemies-with-benefits.js',
  './data/gap.js',
  './data/broken-of-love.js',
  './data/rollercoaster.js',
  './data/clairebell.js',
  './data/23point5.js',
  './data/khom-khlang.js',
  './data/affair.js',
  './data/my-safe-zone.js',
  './data/secret-of-us.js',
  './data/shades.js',
  './covers/loyal-pin.jpg',
  './covers/whale-store.jpg',
  './covers/pluto.jpg',
  './covers/us.jpg',
  './covers/girl-rules.jpg',
  './covers/kapook-ciize.jpg',
  './covers/enemies-with-benefits.jpg',
  './covers/gap.jpg',
  './covers/broken-of-love.jpg',
  './covers/rollercoaster.jpg',
  './covers/clairebell.jpg',
  './covers/23point5.jpg',
  './covers/khom-khlang.jpg',
  './covers/affair.jpg',
  './covers/my-safe-zone.jpg',
  './covers/secret-of-us.jpg',
  './covers/shades.jpg',
  '../icons/icon-512.png',
  '../icons/icon-192.png',
  '../icons/apple-touch-icon.png',
  '../icons/favicon-32.png'
];

// 리다이렉트 응답(res.redirected)으로 인한 모바일 PWA 접속 불가 방지
async function cleanResponse(res) {
  if (!res || !res.redirected) return res;
  const body = await res.arrayBuffer();
  return new Response(body, {
    status: res.status,
    statusText: res.statusText,
    headers: new Headers(res.headers)
  });
}

async function fetchWithTimeout(input, init, ms) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    return await fetch(input, { ...(init || {}), signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

function offlineFallbackHtml() {
  const html = [
    '<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8">',
    '<meta name="viewport" content="width=device-width,initial-scale=1">',
    '<title>Library · 시청각자료실</title>',
    '<style>body{margin:0;min-height:100dvh;display:flex;align-items:center;justify-content:center;background:#F2EFE9;color:#211F1C;font-family:-apple-system,sans-serif;text-align:center;padding:24px;}',
    '.box{background:#FAF8F4;border:1px solid rgba(33,31,28,0.16);border-radius:12px;padding:28px 22px;max-width:340px;width:100%;}',
    'h1{font-size:18px;margin:0 0 8px;color:#211F1C;}p{font-size:13px;color:#706A61;margin:0 0 18px;line-height:1.5;}',
    'button{background:#272522;color:#FAF8F4;border:0;border-radius:8px;padding:10px 20px;font-size:13px;font-weight:600;cursor:pointer;}</style>',
    '</head><body><div class="box"><h1>잠시 연결이 지연되고 있습니다</h1>',
    '<p>네트워크 상태를 확인한 뒤 아래 버튼을 눌러 다시 열어 주세요.</p>',
    '<button type="button" onclick="location.replace(\'./index.html\')">다시 시도</button></div></body></html>'
  ].join('');
  return new Response(html, {
    status: 200,
    headers: { 'Content-Type': 'text/html; charset=utf-8' }
  });
}

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    // 1) 필수 앱 셸: 하나라도 실패하면 설치를 중단하여 이전 정상 캐시를 보존
    for (const url of REQUIRED_ASSETS) {
      const res = await fetch(new Request(url, { cache: 'reload' }));
      if (!res || !res.ok) {
        await caches.delete(CACHE_NAME).catch(() => {});
        throw new Error('Required asset failed: ' + url);
      }
      const safeRes = await cleanResponse(res);
      await cache.put(url, safeRes);
    }
    // 2) 선택 자산(작품 데이터·표지·아이콘): 개별 캐싱(일부 실패해도 앱 셸 설치 유지)
    await Promise.allSettled(
      OPTIONAL_ASSETS.map(async url => {
        const res = await fetch(new Request(url, { cache: 'reload' }));
        if (res && res.ok) {
          const safeRes = await cleanResponse(res);
          await cache.put(url, safeRes);
        }
      })
    );
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k.startsWith('library-thai-pwa-') && k !== CACHE_NAME).map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // 1) 페이지 진입(홈 화면 아이콘 실행 포함): 4단계 안전 폴백
  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const netRes = await fetchWithTimeout(new Request('./index.html', { cache: 'no-cache' }), null, 4000);
        if (netRes && netRes.ok) {
          const safeRes = await cleanResponse(netRes);
          cache.put('./index.html', safeRes.clone()).catch(() => {});
          return safeRes;
        }
      } catch (e) {}

      const cached = await cache.match('./index.html', { ignoreSearch: true }) ||
                     await caches.match('./index.html', { ignoreSearch: true });
      if (cached) return await cleanResponse(cached);

      try {
        const retryRes = await fetch(new Request('./index.html', { cache: 'reload' }));
        if (retryRes && retryRes.ok) {
          const safeRetry = await cleanResponse(retryRes);
          cache.put('./index.html', safeRetry.clone()).catch(() => {});
          return safeRetry;
        }
      } catch (e) {}

      return offlineFallbackHtml();
    })());
    return;
  }

  // 2) 커버 이미지 & 드라마 데이터: 네트워크 우선(3.5초 타임아웃) -> 캐시 폴백
  if (/\/(covers|data)\//.test(url.pathname) || url.pathname.endsWith('/data-words.js')) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const netRes = await fetchWithTimeout(new Request(req.url, { cache: 'no-cache' }), null, 3500);
        if (netRes && netRes.ok && netRes.type === 'basic') {
          const safeRes = await cleanResponse(netRes);
          cache.put(req, safeRes.clone()).catch(() => {});
          return safeRes;
        }
      } catch (e) {}

      const cached = await cache.match(req, { ignoreSearch: true });
      if (cached) return await cleanResponse(cached);
      return new Response('', { status: 503, statusText: 'Offline' });
    })());
    return;
  }

  // 3) 아이콘·매니페스트 등 기타 정적 자산: 캐시 우선 + 정상(200) 응답만 저장
  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(req, { ignoreSearch: true });
    if (cached) return await cleanResponse(cached);
    try {
      const netRes = await fetch(req);
      if (netRes && netRes.ok && netRes.type === 'basic') {
        const safeRes = await cleanResponse(netRes);
        cache.put(req, safeRes.clone()).catch(() => {});
        return safeRes;
      }
      return netRes;
    } catch (e) {
      return new Response('', { status: 503, statusText: 'Offline' });
    }
  })());
});
