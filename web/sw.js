// Offline shell for the PF Fireworks scanner. Bump VERSION on every deploy that changes these files.
const VERSION = "pf-scanner-v21";
const SHELL = [
  "./", "index.html", "styles.css", "app.css", "app.js", "durable.js", "relay.js", "scanner.js", "config.js", "match.js", "catalog.js", "manifest.webmanifest",
  "icons/icon-192.png", "icons/icon-512.png",
  "vendor/barcode-detector.js", "vendor/zxing_reader.wasm",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    // "pf-state" holds the phone's saved settings (durable.js), never an old app version
    // "pf-catalog" holds the shared product catalogue (catalog.js)
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION && k !== "pf-state" && k !== "pf-catalog").map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

// Big files that rarely change (barcode reader, icons, the hero still): from the saved copy,
// refreshed in the background. Video is left to the browser entirely (it streams in pieces).
// Everything else is network first, so every update shows up on the next visit; the saved
// copy is only used when there's no connection (store Wi-Fi drops).
const STATIC = /\/(vendor|icons|fonts)\/|\/media\/.+\.(jpg|png|webp)$/;

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (e.request.headers.has("range") || /\.(mp4|webm)$/.test(url.pathname)) return;
  if (STATIC.test(url.pathname)) {
    e.respondWith(caches.open(VERSION).then(async (cache) => {
      const saved = await cache.match(e.request, { ignoreSearch: true });
      const fresh = fetch(e.request).then((res) => {
        if (res.ok && res.status === 200) cache.put(e.request, res.clone());
        return res;
      });
      if (saved) { e.waitUntil(fresh.catch(() => {})); return saved; }
      return fresh;
    }));
    return;
  }
  e.respondWith(
    fetch(e.request, { cache: "no-cache" })
      .then((res) => {
        if (res.ok && res.status === 200) caches.open(VERSION).then((cache) => cache.put(e.request, res.clone()));
        return res;
      })
      .catch(() => caches.open(VERSION).then((cache) => cache.match(e.request, { ignoreSearch: true })))
      .then((res) => res || new Response("Offline", { status: 503 })),
  );
});
