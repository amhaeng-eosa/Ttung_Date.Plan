// 뚱플랜 오프라인 저장: 한 번 받은 앱·데이터를 폰에 두고 바로 보여 준 뒤, 뒤에서 새 버전을 받아 둠(다음에 열 때 반영)
const C = 'ttung-v1';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  const same = u.origin === location.origin;
  const ext = /^(fonts\.googleapis\.com|fonts\.gstatic\.com|cdn\.jsdelivr\.net)$/.test(u.host);
  if (!same && !ext) return; // 로그인·Firestore 등은 그대로
  // 날씨·뉴스는 최신 우선(안 되면 저장본)
  if (same && /\/data\/(weather|news)\.json$/.test(u.pathname)) {
    e.respondWith(fetch(r).then(res => { const c = res.clone(); caches.open(C).then(x => x.put(r, c)); return res; })
      .catch(() => caches.match(r)));
    return;
  }
  // 나머지는 저장본 먼저, 뒤에서 갱신
  e.respondWith(caches.open(C).then(async x => {
    const hit = await x.match(r);
    const net = fetch(r).then(res => { if (res.ok || res.type === 'opaque') x.put(r, res.clone()); return res; }).catch(() => hit);
    e.waitUntil(net.catch(() => {}));
    return hit || net;
  }));
});
