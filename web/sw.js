// 지하 빈소처럼 연결이 끊긴 곳에서도 한 번 연 쪽은 다시 열린다. 연결되면 늘 새것을 먼저 받는다.
const STORE = 'sahul-1';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.registration.scope)) return;
  e.respondWith((async () => {
    const store = await caches.open(STORE);
    try {
      const fresh = await fetch(e.request);
      if (fresh.ok) e.waitUntil(store.put(e.request, fresh.clone()));
      return fresh;
    } catch (error) {
      const kept = await store.match(e.request);
      if (kept) return kept;
      throw error;
    }
  })());
});
