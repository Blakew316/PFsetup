// Offline shell for the PF Fireworks scanner. Bump VERSION on every deploy that changes these files.
const VERSION = "pf-scanner-v2";
const SHELL = [
  "./", "index.html", "styles.css", "app.js", "relay.js", "scanner.js", "config.js", "manifest.webmanifest",
  "fonts/inter-400.woff2", "fonts/inter-500.woff2", "fonts/inter-600.woff2",
  "fonts/inter-display-300.woff2", "fonts/inter-display-600.woff2",
  "icons/icon-192.png", "icons/icon-512.png",
  "vendor/barcode-detector.js", "vendor/zxing_reader.wasm",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

// Same-origin GETs: serve from cache, refresh in the background.
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  e.respondWith(
    caches.open(VERSION).then(async (cache) => {
      const cached = await cache.match(e.request, { ignoreSearch: true });
      const network = fetch(e.request).then((res) => {
        if (res.ok) cache.put(e.request, res.clone());
        return res;
      }).catch(() => cached);
      return cached || network;
    }),
  );
});
