// Offline shell for the PF Fireworks scanner. Bump VERSION on every deploy that changes these files.
const VERSION = "pf-scanner-v10";
const SHELL = [
  "./", "index.html", "styles.css", "app.js", "relay.js", "scanner.js", "config.js", "match.js", "manifest.webmanifest",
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

// Network first, so every update shows up on the next visit; the saved copy is only
// used when there's no connection (store Wi-Fi drops).
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  e.respondWith(
    fetch(e.request, { cache: "no-cache" })
      .then((res) => {
        if (res.ok) caches.open(VERSION).then((cache) => cache.put(e.request, res.clone()));
        return res;
      })
      .catch(() => caches.open(VERSION).then((cache) => cache.match(e.request, { ignoreSearch: true })))
      .then((res) => res || new Response("Offline", { status: 503 })),
  );
});
