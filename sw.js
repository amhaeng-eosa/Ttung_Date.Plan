// 뚱플랜 오프라인 저장(v2, 12/9; 12/16 data/courses.js도 최신 우선): 앱 화면과 데이터는 열 때마다 새 버전을 먼저 받고(3.5초 안에 안 오거나 오프라인이면 저장본),
// 아이콘·글꼴·라이브러리처럼 잘 안 바뀌는 파일만 저장본 먼저. 캐시 이름을 바꾸면 예전 저장본은 지움.
const C = 'ttung-v2';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil((async () => {
  const old = (await caches.keys()).filter(k => k !== C);
  await Promise.all(old.map(k => caches.delete(k)));
  await self.clients.claim();
  // 예전 저장본으로 열려 있던 화면은 새 버전으로 바로 다시 열기
  if (old.length) (await self.clients.matchAll({ type: 'window' })).forEach(c => c.navigate(c.url).catch(() => {}));
})()));
function fresh(e, r) {
  const net = fetch(r, { cache: 'no-cache' }).then(res => {
    if (res.ok) { const c = res.clone(); caches.open(C).then(x => x.put(r, c)); }
    return res;
  });
  const slow = new Promise(ok => setTimeout(ok, 3500)).then(() => caches.match(r));
  return e.respondWith(
    Promise.race([net.catch(() => caches.match(r)), slow.then(h => h || net)])
      .then(res => res || caches.match(r))
  );
}
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  const same = u.origin === location.origin;
  const ext = /^(fonts\.googleapis\.com|fonts\.gstatic\.com|cdn\.jsdelivr\.net)$/.test(u.host);
  if (!same && !ext) return; // 로그인·Firestore 등은 그대로
  // 앱 화면(index.html)·데이터(json, data/courses.js)·manifest는 최신 우선
  if (same && (r.mode === 'navigate' || /\.(html|json|webmanifest)$/.test(u.pathname) || /\/data\/[^/]+\.js$/.test(u.pathname) || u.pathname.endsWith('/'))) return fresh(e, r);
  // 나머지(아이콘·글꼴·라이브러리)는 저장본 먼저, 뒤에서 갱신
  e.respondWith(caches.open(C).then(async x => {
    const hit = await x.match(r);
    const net = fetch(r).then(res => { if (res.ok || res.type === 'opaque') x.put(r, res.clone()); return res; }).catch(() => hit);
    e.waitUntil(net.catch(() => {}));
    return hit || net;
  }));
});
// 알림(12/16): 알림 서버(worker/)가 보낸 푸시를 알림창에 띄우고, 누르면 앱을 열기
// 받은 알림 기록(12/20): 띄운 알림을 이 폰의 IndexedDB(ttung/inbox)에도 남겨서 앱의 '받은 알림'에서 다시 볼 수 있게. 최근 100개만
function inboxSave(d) {
  return new Promise(ok => {
    let q;
    try { q = indexedDB.open('ttung', 1); } catch (_) { return ok(); }
    q.onupgradeneeded = () => { if (!q.result.objectStoreNames.contains('inbox')) q.result.createObjectStore('inbox', { keyPath: 'id' }); };
    q.onerror = () => ok();
    q.onsuccess = () => {
      const db = q.result; const at = Date.now();
      try {
        const tx = db.transaction('inbox', 'readwrite'); const os = tx.objectStore('inbox');
        os.put({ id: at.toString(36) + Math.random().toString(36).slice(2, 6), at, kind: String(d.kind || ''), title: String(d.title || '뚱플랜').slice(0, 80), body: String(d.body || '').slice(0, 200) });
        const keys = os.getAllKeys();
        keys.onsuccess = () => { const k = keys.result; if (k.length > 100) os.getAll().onsuccess = ev => ev.target.result.sort((a, b) => a.at - b.at).slice(0, ev.target.result.length - 100).forEach(r => os.delete(r.id)); };
        tx.oncomplete = () => { db.close(); ok(); }; tx.onerror = tx.onabort = () => { db.close(); ok(); };
      } catch (_) { db.close(); ok(); }
    };
  }).then(() => self.clients.matchAll({ type: 'window', includeUncontrolled: true }))
    .then(ws => ws.forEach(w => w.postMessage({ type: 'inbox' }))).catch(() => {});
}
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { body: e.data && e.data.text() }; }
  e.waitUntil(Promise.all([
    self.registration.showNotification(d.title || '뚱플랜', {
      body: d.body || '', tag: d.tag || undefined, icon: 'icon-192.png', badge: 'icon-192.png', data: { url: d.url || './' },
    }),
    inboxSave(d),
  ]));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = new URL((e.notification.data && e.notification.data.url) || './', self.location.href).href;
  e.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const w = wins.find(c => c.url.startsWith(self.registration.scope));
    if (w) { await w.focus(); const h = new URL(url).hash.slice(1); if (h) w.postMessage({ type: 'nav', hash: h }); return; }
    await self.clients.openWindow(url);
  })());
});
