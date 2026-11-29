// PF Fireworks phone scanner: pair with a store TV, then scan products with the camera.
import { CONFIG } from "./config.js";
import { Relay, newId, roomFromUrl, pollFromUrl } from "./relay.js";
import { Scanner, releaseCamera } from "./scanner.js";
import { findProduct, nameKey, matchKey } from "./match.js";
import { restore, backupSoon } from "./durable.js";
import { loadCatalog, catalogHit } from "./catalog.js";

const $ = (id) => document.getElementById(id);
const HISTORY_KEY = document.body.dataset.mode === "demo" ? "pf.demo.history" : "pf.history";
// Settings survive the browser clearing site data: see durable.js.
const save = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch {} backupSoon(); };
const store = {
  get room() { try { return localStorage.getItem("pf.room"); } catch { return null; } },
  set room(v) { save("pf.room", v || null); },
  // "roku" when paired with a TV that is reached through polling
  get kind() { try { return localStorage.getItem("pf.tvkind") || ""; } catch { return ""; } },
  set kind(v) { save("pf.tvkind", v || null); },
  get tv() { try { return JSON.parse(localStorage.getItem("pf.tv") || "{}"); } catch { return {}; } },
  set tv(v) { save("pf.tv", JSON.stringify(v)); },
  get links() { try { return JSON.parse(localStorage.getItem("pf.links") || "[]"); } catch { return []; } },
  set links(v) { save("pf.links", JSON.stringify(v)); },
  get history() { try { return JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]"); } catch { return []; } },
  set history(v) { save(HISTORY_KEY, JSON.stringify(v.slice(0, 12))); },
};

let relay = null;
let scanner = null;
let lastHelloAt = 0;
const pending = new Map(); // scan id -> { code, timer }
let outbox = null;
let tvProducts = null;      // the paired TV's product list, fetched when linking a barcode
let linkingCode = "";
let productWaiters = []; // a scan made while (re)connecting; sent as soon as the channel is joined

// ---------- boot ----------
const DEMO = document.body.dataset.mode === "demo";
const IOS = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const STANDALONE = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
$("version").textContent = `v${CONFIG.version}`;
if (!DEMO) await restore(); // put back a pairing the browser cleared
if (!DEMO) loadCatalog(); // in the background: scans use it as soon as it's ready
const fromLink = DEMO ? null : roomFromUrl(location.href);
if (fromLink) {
  store.room = fromLink;
  store.kind = pollFromUrl(location.href) ? "roku" : "";
}
if (!DEMO) keepPairingInUrl();
if ("serviceWorker" in navigator && !DEMO) navigator.serviceWorker.register("sw.js").catch(() => {});
if (DEMO) startDemo();
else store.room ? showScanner() : showPairing();

// ---------- pairing ----------
// Not connected yet: the camera opens right away and looks for the code on the TV screen.
function showPairing({ cancel = false } = {}) {
  stopAll();
  view("pair");
  $("open-menu").hidden = true;
  $("pair-cancel").hidden = !cancel;
  $("pair-form").hidden = true;
  $("pair-paste").hidden = false;
  startCamera(onPairCode, { hold: 1200, aim: false });
}

function onPairCode(code) {
  const room = roomFromUrl(code);
  if (room) { pairWith(room, pollFromUrl(code)); return true; }
  toast("That's a product. Scan the code on the TV screen.");
  return false;
}

$("pair-paste").addEventListener("click", () => {
  $("pair-form").hidden = false;
  $("pair-paste").hidden = true;
  $("pair-input").focus();
});
$("pair-cancel").addEventListener("click", () => showScanner());
$("pair-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const room = roomFromUrl($("pair-input").value);
  if (!room) return toast("That isn't a PF Fireworks TV link.");
  pairWith(room, pollFromUrl($("pair-input").value));
});

function pairWith(room, poll = false) {
  store.room = room;
  store.kind = poll ? "roku" : "";
  store.tv = {};
  lastHelloAt = 0;
  keepPairingInUrl();
  buzz([20, 40, 20]);
  showScanner();
  toast("Connected to the TV");
}

/** iPhone gives a Home Screen app its own storage, so a pairing made in Safari would be
    lost on "Add to Home Screen". The app starts from the page's address (the manifest has
    no start_url on purpose), so in Safari the pairing rides along in the address. */
function keepPairingInUrl() {
  const want = IOS && !STANDALONE && store.room ? `#pair=${store.room}${store.kind === "roku" ? "&tv=roku" : ""}` : "";
  if (location.hash !== want) history.replaceState(null, "", location.pathname + location.search + want);
}

$("unpair").addEventListener("click", () => {
  store.room = null;
  store.kind = "";
  store.tv = {};
  keepPairingInUrl();
  $("menu-sheet").close();
  showPairing();
  toast("Disconnected");
});
$("connect-tv").addEventListener("click", () => {
  $("menu-sheet").close();
  showPairing({ cancel: true });
});

function view(name) { document.body.dataset.view = name; }

// ---------- scanning ----------
function showScanner() {
  view("scan");
  $("open-menu").hidden = false;
  setResult("ready", "Ready", "Point at a barcode", "");
  renderHistory();
  connect();
  startCamera((code) => { sendScan(code); return false; });
}

function connect() {
  relay?.stop();
  relay = new Relay({ url: CONFIG.relayUrl, key: CONFIG.relayKey, room: store.room, poll: store.kind === "roku" });
  relay.addEventListener("state", renderStatus);
  relay.addEventListener("joined", () => {
    relay.send("ping", {});
    if (outbox && Date.now() - outbox.at < 15000) { const code = outbox.code; outbox = null; sendScan(code); }
  });
  relay.addEventListener("message", ({ detail }) => onMessage(detail));
  relay.start();
  renderStatus();
}

// The TV answers pings with "hello"; re-ping so the status reflects whether it's on.
setInterval(() => { if (relay?.state === "online" && document.visibilityState === "visible") relay.send("ping", {}); renderStatus(); }, 20000);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    relay?.send("ping", {});
    const scanning = DEMO ? $("tv").hidden : (document.body.dataset.view === "pair" || store.room);
    if (scanning) scanner?.start().catch(() => {});
  }
  else {
    scanner?.stop();
    // Android remembers the camera permission, so the camera can be switched off in the background.
    // iPhones may ask again for a new camera request, so there it stays open (iOS pauses it anyway).
    if (!IOS) releaseCamera();
  }
});

function onMessage({ event, payload }) {
  if (event === "hello") {
    lastHelloAt = Date.now();
    store.tv = { store: payload.store || "Store TV", demos: payload.demos || 0 };
    if ($("result").dataset.kind === "ready") $("result-meta").textContent = "";
    renderStatus();
  } else if (event === "products") {
    tvProducts ??= [];
    if (payload.page === 0) tvProducts = [];
    tvProducts.push(...(payload.items || []));
    renderLinkResults();
    if (payload.page >= (payload.pages || 1) - 1) { productWaiters.forEach((r) => r(tvProducts)); productWaiters = []; }
  } else if (event === "result") {
    lastHelloAt = Date.now();
    const entry = pending.get(payload.id);
    if (!entry) return;
    clearTimeout(entry.timer);
    pending.delete(payload.id);
    handleResult(payload, entry);
  }
}

/** What the TV said about one scan (or play / stream request). */
function handleResult(payload, entry) {
  if (payload.found) {
    const shown = entry.streamed || payload; // a streamed demo: the TV doesn't repeat the name
    setResult("playing", "Playing on TV", shown.name, [shown.brand, shown.category].filter(Boolean).join(" · ") || entry.code);
    remember(entry.code, shown.name, true, entry.streamed ? "" : entry.video || ""); // a streamed demo replays by scanning again
  } else if (entry.streamed) { // the TV couldn't play the catalogue video
    offerOnPhone(entry.streamed, "The TV couldn't play this demo");
  } else if (payload.reason === "cant-stream" && entry.lookup) { // e.g. a YouTube demo on a Roku
    entry.lookup.then((hit) => hit ? offerOnPhone(hit, "This TV can't play this demo") : setResult("missing", "No demo for this product", entry.code, ""));
  } else if (entry.lookup && !entry.catalogTried) {
    entry.catalogTried = true;
    notOnDrive(entry, payload);
  } else if (payload.reason === "no-drive") {
    setResult("missing", "No drive in the TV", entry.code, "Plug the PF Fireworks drive into the TV box.");
  } else {
    if (!DEMO && entry.frame && !entry.autoTried) {
      autoIdentify(entry.code, entry.frame);
    } else {
      setResult("missing", "No demo for this product", entry.code, "");
      if (!DEMO) { linkingCode = entry.code; $("link-btn").hidden = false; }
      remember(entry.code, null, false);
      buzz([15, 60, 15]);
    }
  }
  renderStatus();
}

function sendScan(code) {
  const clean = code.trim().slice(0, 64);
  if (!clean) return;
  if (DEMO) return demoScan(clean);
  if (roomFromUrl(clean)) { // scanned a (new) TV's pairing code
    if (roomFromUrl(clean) !== store.room) pairWith(roomFromUrl(clean), pollFromUrl(clean));
    return;
  }
  const id = newId();
  // The phone's copy of the shared catalogue answers at once; the server only if it isn't loaded yet.
  const local = catalogHit(clean);
  const lookup = local !== undefined ? Promise.resolve(local) : lookupCatalog(clean);
  // One message: the TV plays its own file if the drive has one, otherwise streams this right away.
  const fallback = local && videoHref(local) ? { video: local.video, kind: local.kind, name: local.name, brand: local.brand || "", category: local.category || "" } : undefined;
  if (!relay?.send("scan", fallback ? { id, code: clean, fallback } : { id, code: clean })) {
    outbox = { code: clean, at: Date.now() };
    setResult("waiting", "Connecting…", clean, "");
    return;
  }
  // The name shows the moment the code is read; the TV's answer follows.
  if (local) setResult("waiting", "Starting the demo", local.name, metaOf(local));
  else setResult("waiting", "Sending to the TV", clean, "");
  const timer = setTimeout(async () => {
    pending.delete(id);
    const hit = await lookup;
    if (hit && videoHref(hit)) return offerOnPhone(hit, "TV not responding");
    setResult("missing", "TV not responding", hit?.name || clean, "Make sure the TV is on and showing PF Fireworks.");
  }, 5000);
  pending.set(id, { code: clean, timer, frame: grabFrame(), lookup, sentFallback: Boolean(fallback) });
}

// ---------- universal catalogue (Supabase): every barcode any store scans ----------
// The TV's own drive is asked first (a local file plays best). If the drive doesn't have it, the
// shared catalogue usually does: the TV streams the demo, or the phone plays it if the TV can't.

/** The product for a barcode from the shared catalogue, or null. Never throws. */
async function lookupCatalog(code) {
  const key = matchKey(code);
  if (!key) return null;
  try {
    const res = await fetch(CONFIG.catalogUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json", apikey: CONFIG.relayKey, Authorization: `Bearer ${CONFIG.relayKey}` },
      body: JSON.stringify({ p_key: key }),
      signal: AbortSignal.timeout(4000),
    });
    if (!res.ok) return null;
    const hit = await res.json();
    return hit && hit.name ? hit : null;
  } catch { return null; }
}

/** A web address for a catalogue video, or "" (only YouTube ids and http(s) links are trusted). */
function videoHref(hit) {
  if (hit.kind === "youtube" && /^[\w-]{11}$/.test(hit.video || "")) return `https://www.youtube.com/watch?v=${hit.video}`;
  if (hit.kind === "url" && /^https?:\/\//i.test(hit.video || "")) return hit.video;
  return "";
}

const metaOf = (hit) => [hit.brand, hit.category].filter(Boolean).join(" · ");

async function notOnDrive(entry, payload) {
  const hit = await entry.lookup;
  if (hit && videoHref(hit)) return streamOnTv(hit, entry.code);
  if (hit) { // known product, no demo video anywhere yet
    setResult("missing", "No demo video yet", hit.name, metaOf(hit) || entry.code);
    remember(entry.code, hit.name, false);
    return;
  }
  // not in the catalogue either: carry on as before (read the box, or link it by hand)
  handleResult({ ...payload, id: undefined }, { ...entry, catalogTried: true });
}

function streamOnTv(hit, code) {
  const id = newId();
  if (!relay?.send("stream", { id, video: hit.video, kind: hit.kind, name: hit.name, brand: hit.brand || "", category: hit.category || "" })) {
    return offerOnPhone(hit, "Not connected to the TV");
  }
  setResult("waiting", "Starting the demo", hit.name, metaOf(hit));
  // TV apps from before the shared catalogue ignore "stream": then the phone offers the video itself.
  const timer = setTimeout(() => { pending.delete(id); offerOnPhone(hit, "This TV can't stream demos yet"); }, 6000);
  pending.set(id, { code, video: hit.video, timer, autoTried: true, catalogTried: true, streamed: hit });
}

function offerOnPhone(hit, why) {
  setResult("found", why, hit.name, metaOf(hit));
  const a = $("watch-btn");
  a.href = videoHref(hit);
  a.hidden = !a.href;
}

// ---------- camera permission: ask once ----------
// The browser, not the page, keeps the permission. Android Chrome remembers "Allow" for good.
// iPhone Safari asks again on later visits unless the phone is set to allow the camera, so iPhones
// get the exact setting to change, once.

async function cameraTip() {
  if (!IOS || DEMO || localStorage.getItem("pf.cameraTipShown")) return;
  let state = "";
  try { state = (await navigator.permissions?.query({ name: "camera" }))?.state || ""; } catch { /* not supported */ }
  if (state === "granted") return; // already allowed for good
  try { localStorage.setItem("pf.cameraTipShown", "1"); backupSoon(); } catch {}
  $("camera-tip").hidden = false;
}
$("camera-tip-close").addEventListener("click", () => { $("camera-tip").hidden = true; });

/** The camera frame at the moment of the scan: the box is in view, name and all. */
function grabFrame() {
  const v = $("video");
  if (!v || !v.videoWidth) return null;
  const scale = Math.min(1, 1600 / Math.max(v.videoWidth, v.videoHeight));
  const c = document.createElement("canvas");
  c.width = Math.round(v.videoWidth * scale);
  c.height = Math.round(v.videoHeight * scale);
  c.getContext("2d").drawImage(v, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", 0.85).split(",")[1];
}

async function startCamera(onCode, { hold = 2000, aim = true } = {}) {
  scanner?.stop();
  scanner = new Scanner($("video"), (code) => {
    const done = onCode(code);
    if (done) scanner.stop();
  }, { aim: aim ? $("aim") : null, hold, onHold: showHold });
  $("camera-msg").hidden = true;
  try {
    await scanner.start();
    $("torch").hidden = !scanner.canTorch;
    cameraTip();
  } catch (err) {
    const text = err.kind === "denied"
      ? "Camera access is off. Allow it in Settings › Safari › Camera, then try again."
      : err.kind === "unsupported"
        ? "This browser can't use the camera. Use Safari on iPhone or Chrome on Android."
        : "The camera couldn't start.";
    $("camera-msg-text").textContent = text;
    $("camera-msg").hidden = false;
  }
}
$("camera-retry").addEventListener("click", () => {
  if (document.body.dataset.view === "pair") startCamera(onPairCode, { hold: 1200, aim: false });
  else startCamera((c) => { sendScan(c); return false; });
});
$("torch").addEventListener("click", async () => {
  const on = await scanner?.toggleTorch();
  $("torch").setAttribute("aria-pressed", String(Boolean(on)));
});

// ---------- typed codes & menu ----------
$("type-code").addEventListener("click", () => {
  $("code-input").value = "";
  $("code-sheet").showModal();
  setTimeout(() => $("code-input").focus(), 50);
});
$("code-sheet").addEventListener("close", () => {
  if ($("code-sheet").returnValue === "send") sendScan($("code-input").value);
});

$("open-menu").addEventListener("click", openMenu);
function openMenu() {
  const tv = store.tv;
  $("menu-store").textContent = tv.store || "Store TV";
  $("menu-detail").textContent = tvOnline()
    ? `Connected · ${Number(tv.demos || 0).toLocaleString()} demos`
    : relay?.state === "offline" ? "No internet connection" : "Waiting for the TV";
  $("menu-dot").dataset.state = tvState();
  $("install-hint").hidden = STANDALONE;
  $("menu-code").value = localStorage.getItem(CODE_KEY) || "";
  const links = store.links.length;
  $("export-links").hidden = links === 0;
  $("export-links").textContent = `Export linked barcodes (${links})`;
  $("menu-sheet").showModal();
}
// ---------- Add to Home Screen ----------
// Android Chrome can show its own install prompt; we keep the event and show it on tap.
// iPhone has no such API (only Safari's Share menu can add a web app), so iPhones get the exact steps.
let installPrompt = null;
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); installPrompt = e; });
addEventListener("appinstalled", () => { installPrompt = null; $("install-hint").hidden = true; });

const SHARE_ICON = '<svg class="share-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7.5 7.5 12 3l4.5 4.5M6 11H5v10h14V11h-1"/></svg>';

$("install-hint").addEventListener("click", async () => {
  $("menu-sheet").close();
  if (installPrompt) {
    installPrompt.prompt();
    const { outcome } = await installPrompt.userChoice.catch(() => ({}));
    if (outcome === "accepted") installPrompt = null;
    return;
  }
  const ua = navigator.userAgent;
  const steps = !IOS
    ? ["Open the browser menu <strong>⋮</strong>.", "Tap <strong>Add to Home screen</strong> or <strong>Install app</strong>.", "Tap <strong>Install</strong>."]
    : /CriOS|FxiOS|EdgiOS/.test(ua)
      ? [`Tap <strong>Share</strong> ${SHARE_ICON} at the top right.`, "Tap <strong>Add to Home Screen</strong>.", "Tap <strong>Add</strong>."]
      : [`Tap <strong>Share</strong> ${SHARE_ICON} in Safari's toolbar. On newer iPhones tap <strong>⋯</strong> first, then Share.`,
         "Scroll down and tap <strong>Add to Home Screen</strong>.", "Keep <strong>Open as Web App</strong> on, then tap <strong>Add</strong>."];
  $("install-steps").innerHTML = steps.map((s) => `<li>${s}</li>`).join("");
  $("install-sheet").showModal();
});

// ---------- rendering ----------
function tvOnline() { return relay?.state === "online" && Date.now() - lastHelloAt < 50000; }

function tvState() {
  return relay?.state === "offline" ? "off" : tvOnline() ? "on" : "wait";
}

function renderStatus() {
  if (DEMO) return;
  const state = tvState();
  $("open-menu").dataset.state = state;
  $("tv-pill-text").textContent = state === "on" ? (store.tv.store || "TV connected") : state === "off" ? "Offline" : "Waiting for TV";
  // Connection problems are shown in place of the idle hint; nothing is shown when all is well.
  const r = $("result");
  if (r.dataset.kind !== "ready") return;
  const problem = relay?.state === "offline" ? "No internet connection"
    : relay?.state === "online" && !tvOnline() && lastHelloAt === 0 ? "Waiting for the TV…" : "";
  $("result-meta").textContent = problem;
}

function setResult(kind, eyebrow, title, meta) {
  const r = $("result");
  $("link-btn").hidden = true;
  $("watch-btn").hidden = true;
  r.dataset.kind = kind;
  $("result-eyebrow").textContent = eyebrow;
  $("result-title").textContent = title;
  $("result-meta").textContent = meta;
}

function remember(code, name, found, video = "") {
  const list = store.history.filter((h) => h.code !== code);
  list.unshift({ code, name, found, video, at: Date.now() });
  store.history = list;
  renderHistory();
}

function renderHistory() {
  const list = store.history;
  $("history-wrap").hidden = list.length === 0;
  const ul = $("history");
  ul.replaceChildren(...list.map((h) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    const name = document.createElement("span");
    name.className = "name" + (h.found ? "" : " missing");
    name.textContent = h.found ? h.name : h.code;
    const when = document.createElement("span");
    when.className = "when";
    when.textContent = h.found ? "Play" : "No demo";
    b.append(name, when);
    b.addEventListener("click", () => (h.video ? playVideo({ v: h.video, n: h.name }) : sendScan(h.code)));
    li.append(b);
    return li;
  }));
}


// A read: the frame turns green, a spark bursts, and a bar runs down while the scanner waits.
let holdTimer;
function showHold(ms) {
  const v = $("viewfinder");
  v.style.setProperty("--hold", `${ms}ms`);
  v.classList.remove("hit");
  void v.offsetWidth; // restart the animations
  v.classList.add("hit");
  buzz(18);
  clearTimeout(holdTimer);
  holdTimer = setTimeout(() => v.classList.remove("hit"), ms);
}
function flashHit() { showHold(1200); }

let toastTimer;
function toast(text) {
  const t = $("toast");
  t.textContent = text;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 3600);
}

function buzz(pattern) { try { navigator.vibrate?.(pattern); } catch {} }

function stopAll() {
  scanner?.stop();
  releaseCamera();
  relay?.stop();
  relay = null;
  pending.forEach((p) => clearTimeout(p.timer));
  pending.clear();
}

// ---------- demo mode (/demo): no TV, no pairing; the demo plays on this page ----------
let demoCatalog = null;
let demoNext = 0;

async function startDemo() {
  const { DEMO_PRODUCTS } = await import("./demo-catalog.js");
  demoCatalog = DEMO_PRODUCTS;
  view("scan");
  setResult("ready", "Ready", "Point at a barcode", "");
  renderHistory();
  startCamera((code) => { if (!$("tv").hidden) return false; sendScan(code); return false; });
}

function demoKey(code) {
  const text = String(code).toUpperCase().replace(/[^A-Z0-9]/g, "");
  return /^\d+$/.test(text) ? text.replace(/^0+/, "") || "0" : text;
}

function demoScan(code) {
  if (!demoCatalog) return;
  let product = demoCatalog.find((p) => demoKey(p.code) === demoKey(code));
  const sample = !product;
  if (sample) product = demoCatalog[demoNext++ % demoCatalog.length];
  setResult("playing", sample ? "Sample demo" : "Playing", product.name,
    [product.brand, product.category].filter(Boolean).join(" · "));
  remember(code, product.name, true);
  openTv(product, sample, code);
}

function openTv(product, sample, code) {
  $("tv-name").textContent = product.name;
  $("tv-eyebrow").textContent = sample ? `Code ${code} isn't in the demo list, so a sample is playing.` : "";
  $("tv-item").textContent = product.code;
  $("tv-brand").textContent = product.brand || "—";
  $("tv-category").textContent = product.category || "—";
  $("tv-meta").textContent = "";
  setTvVideo(product.video, true);
  $("tv-sound").hidden = false;
  $("tv").dataset.video = product.video;
  $("tv").hidden = false;
  scanner?.stop();
}

function setTvVideo(id, muted) {
  // YouTube refuses embeds that don't identify the hosting site (error 153), so pass
  // origin + widget_referrer and let the frame send a referrer. Autoplay with sound
  // needs a tap, so start muted and offer Unmute.
  const params = new URLSearchParams({
    autoplay: "1", mute: muted ? "1" : "0", playsinline: "1", rel: "0",
    origin: location.origin, widget_referrer: location.href,
  });
  $("tv-frame").src = `https://www.youtube.com/embed/${id}?${params}`;
}

if (DEMO) {
  $("tv-sound").addEventListener("click", () => { setTvVideo($("tv").dataset.video, false); $("tv-sound").hidden = true; });
  $("tv-close").addEventListener("click", closeTv);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("tv").hidden) closeTv(); });
}

function closeTv() {
  $("tv").hidden = true;
  $("tv-frame").src = "about:blank";
  setResult("ready", "Ready", "Point at a barcode", "");
  startCamera((code) => { if (!$("tv").hidden) return false; sendScan(code); return false; });
}

// ---------- linking an unknown barcode to a product ----------
$("link-btn").addEventListener("click", () => openPicker(""));

function openPicker(search) {
  $("link-sheet").querySelector("h3").textContent = linkingCode ? "Link barcode" : "Pick the product";
  $("link-code").textContent = linkingCode ? `Barcode ${linkingCode}` : (search ? `Read from the box: “${search}”` : "");
  $("link-search").value = search;
  tvProducts = null;
  relay?.send("list", {});
  renderLinkResults();
  $("link-sheet").showModal();
}
$("link-search").addEventListener("input", renderLinkResults);
$("link-form").addEventListener("submit", (e) => { if (e.submitter?.value !== "cancel") e.preventDefault(); });

function renderLinkResults() {
  const ul = $("link-results");
  if (!tvProducts) {
    ul.replaceChildren(Object.assign(document.createElement("li"), { className: "empty", textContent: "Loading products from the TV…" }));
    return;
  }
  const q = $("link-search").value.trim().toLowerCase();
  const words = q.split(/\s+/).filter(Boolean);
  const hits = tvProducts.filter((p) => {
    const hay = `${p.n} ${p.b || ""} ${p.c || ""}`.toLowerCase();
    return words.every((w) => hay.includes(w));
  }).slice(0, 60);
  if (!hits.length) {
    ul.replaceChildren(Object.assign(document.createElement("li"), { className: "empty", textContent: q ? "No matching products on this drive" : "No products on this drive" }));
    return;
  }
  ul.replaceChildren(...hits.map((p) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    const name = document.createElement("span"); name.className = "name"; name.textContent = p.n;
    const sub = document.createElement("span"); sub.className = "sub2"; sub.textContent = [p.b, p.c].filter(Boolean).join(" · ");
    b.append(name, sub);
    b.addEventListener("click", () => linkTo(p));
    li.append(b);
    return li;
  }));
}

function linkTo(product, { auto = false } = {}) {
  const code = linkingCode;
  if (!code) { // picked after reading a box with no barcode: just play it
    if ($("link-sheet").open) $("link-sheet").close();
    return playVideo(product);
  }
  const id = newId();
  if (!relay?.send("link", { id, code, video: product.v })) return toast("Not connected to the TV");
  if ($("link-sheet").open) $("link-sheet").close();
  const links = store.links.filter((l) => l.code !== code);
  links.unshift({ code, name: product.n, brand: product.b || "", category: product.c || "", at: new Date().toISOString() });
  store.links = links;
  setResult("waiting", auto ? "Identified, starting the demo…" : "Linking…", product.n, "");
  const timer = setTimeout(() => { pending.delete(id); setResult("missing", "TV not responding", code, ""); }, 5000);
  pending.set(id, { code, timer, autoTried: true });
  if (!auto) toast("Linked. This barcode now plays this demo.");
}

$("export-links").addEventListener("click", () => {
  const esc = (v) => (/[",\n]/.test(v) ? `"${String(v).replace(/"/g, '""')}"` : String(v ?? ""));
  const rows = [["upc", "name", "brand", "category", "linked_at"].join(",")]
    .concat(store.links.map((l) => [l.code, l.name, l.brand, l.category, l.at].map(esc).join(",")));
  const url = URL.createObjectURL(new Blob([rows.join("\r\n") + "\r\n"], { type: "text/csv" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "pf-linked-barcodes.csv" });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
});

// ---------- no barcode: read the box's name from the camera and play it ----------
$("read-box").addEventListener("click", readBox);

async function readBox() {
  if (DEMO) return toast("Reading boxes needs the store TV.");
  const accessCode = (localStorage.getItem(CODE_KEY) || "").trim();
  if (!accessCode) {
    setResult("missing", "Access code needed", "Reading box names", "Add your access code in Settings, then try again.");
    return openMenu();
  }
  const frame = grabFrame();
  if (!frame) return toast("Point the camera at the box first.");
  showHold(1500);
  scanner?.pause(4000);
  linkingCode = "";
  setResult("waiting", "Reading the box…", "Hold it steady", "");
  try {
    const [res, products] = await Promise.all([
      fetch(CONFIG.readUrl, {
        method: "POST",
        headers: { "content-type": "application/json", "x-pf-access-code": accessCode },
        body: JSON.stringify({ kind: "boxes", images: [{ media_type: "image/jpeg", data: frame }] }),
      }).then(async (r) => ({ ok: r.ok, body: await r.json().catch(() => ({})) })),
      requestProducts(),
    ]);
    if (!res.ok) throw new Error(res.body.error || "Couldn't read the box");
    const read = (res.body.items || [])[0];
    if (!read || !read.name) {
      return setResult("missing", "Couldn't read the box", "Try again", "Fill the frame with the front of the box, name and all.");
    }
    const index = products.map((p) => ({ keys: [], names: [nameKey(p.n)], p }));
    const hit = findProduct(index, { name: read.name });
    if (hit) return playVideo(hit.record.p);
    setResult("missing", `Read “${read.name}”`, "Pick it below", "It isn't matched on the drive yet.");
    openPicker(read.name);
  } catch (err) {
    setResult("missing", "Couldn't read the box", err.message, "");
  }
}

/** Play one of the TV's products directly (no barcode). Needs the TV app from 2026-11-29 or later. */
function playVideo(product) {
  const id = newId();
  if (!relay?.send("play", { id, video: product.v })) return toast("Not connected to the TV");
  setResult("waiting", "Starting the demo", product.n, "");
  const timer = setTimeout(() => {
    pending.delete(id);
    setResult("missing", "TV not responding", product.n, "Make sure the TV is on. If it keeps happening, update the TV app.");
  }, 5000);
  pending.set(id, { code: product.n, video: product.v, timer, autoTried: true });
}

// ---------- unknown barcode: identify the box automatically ----------
// The barcode is read exactly; the product name is read off the same camera frame,
// matched to the products on the TV's drive, and the barcode is linked for good.
const CODE_KEY = "pf.accessCode";

function requestProducts() {
  if (tvProducts && tvProducts.length) return Promise.resolve(tvProducts);
  return new Promise((resolve) => {
    productWaiters.push(resolve);
    relay?.send("list", {});
    setTimeout(() => resolve(tvProducts || []), 6000);
  });
}

async function autoIdentify(code, frame) {
  const accessCode = (localStorage.getItem(CODE_KEY) || "").trim();
  linkingCode = code;
  if (!accessCode) {
    setResult("missing", "New product", code, "Add your access code in Settings to identify boxes automatically.");
    $("link-btn").hidden = false;
    return;
  }
  setResult("waiting", "New product: reading the box…", code, "");
  try {
    const [res, products] = await Promise.all([
      fetch(CONFIG.readUrl, {
        method: "POST",
        headers: { "content-type": "application/json", "x-pf-access-code": accessCode },
        body: JSON.stringify({ kind: "boxes", images: [{ media_type: "image/jpeg", data: frame }] }),
      }).then(async (r) => ({ ok: r.ok, body: await r.json().catch(() => ({})) })),
      requestProducts(),
    ]);
    if (!res.ok) throw new Error(res.body.error || "Couldn't read the box");
    const read = (res.body.items || [])[0];
    const index = products.map((p) => ({ keys: [], names: [nameKey(p.n)], p }));
    const hit = read ? findProduct(index, { name: read.name }) : null;
    if (hit) {
      linkTo(hit.record.p, { auto: true });
      return;
    }
    setResult("missing", read ? `Read “${read.name}” but it isn't on the drive` : "Couldn't read the box", code,
      read ? "Add its video to the drive, or link it to a product below." : "Hold the box so its name is in view and scan again.");
    $("link-btn").hidden = false;
    remember(code, null, false);
  } catch (err) {
    setResult("missing", "Couldn't identify this box", code, err.message);
    $("link-btn").hidden = false;
  }
}

$("menu-code").addEventListener("change", () => save(CODE_KEY, $("menu-code").value.trim()));
