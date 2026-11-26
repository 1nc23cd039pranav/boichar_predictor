// Cleanup worker: removes legacy cache-first shell entries and unregisters itself
// so browsers always fetch the latest HTML entrypoint cleanly.
self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      if ('caches' in self) {
        const keys = await caches.keys();
        await Promise.all(keys.map((key) => caches.delete(key)));
      }
      await self.clients.claim();
      await self.registration.unregister();
    })()
  );
});
