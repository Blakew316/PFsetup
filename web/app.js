// PF Fireworks phone scanner: pair with a store TV, then scan products with the camera.
import { CONFIG } from "./config.js";
import { Relay, newId, roomFromUrl } from "./relay.js";
import { Scanner } from "./scanner.js";

const $ = (id) => document.getElementById(id);
const HISTORY_KEY = document.body.dataset.mode === "demo" ? "pf.demo.history" : "pf.history";
const store = {
  get room() { try { return localStorage.getItem("pf.room"); } catch { return null; } },
  set room(v) { try { v ? localStorage.setItem("pf.room", v) : localStorage.removeItem("pf.room"); } catch {} },
  get tv() { try { return JSON.parse(localStorage.getItem("pf.tv") || "{}"); } catch { return {}; } },
  set tv(v) { try { localStorage.setItem("pf.tv", JSON.stringify(v)); } catch {} },
  get history() { try { return JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]"); } catch { return []; } },
  set history(v) { try { localStorage.setItem(HISTORY_KEY, JSON.stringify(v.slice(0, 12))); } catch {} },
};

let relay = null;
let scanner = null;
let lastHelloAt = 0;
const pending = new Map(); // scan id -> { code, timer }
let outbox = null; // a scan made while (re)connecting; sent as soon as the channel is joined

// ---------- boot ----------
const DEMO = document.body.dataset.mode === "demo";
$("version").textContent = `v${CONFIG.version}`;
const fromLink = DEMO ? null : roomFromUrl(location.href);
if (fromLink) {
  store.room = fromLink;
  history.replaceState(null, "", location.pathname); // keep the secret out of the address bar
}
if ("serviceWorker" in navigator && !DEMO) navigator.serviceWorker.register("sw.js").catch(() => {});
if (DEMO) startDemo();
else store.room ? showScanner() : showPairing();

// ---------- pairing ----------
function showPairing() {
  stopAll();
  $("status").hidden = true;
  $("view-scan").hidden = true;
  $("view-pair").hidden = false;
}

$("pair-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const room = roomFromUrl($("pair-input").value);
  if (!room) return toast("That isn't a PF Fireworks pairing link.");
  pairWith(room);
});

$("pair-scan").addEventListener("click", () => {
  // Reuse the scanner view in "pairing" mode: the first QR with a pairing link wins.
  $("view-pair").hidden = true;
  $("view-scan").hidden = false;
  setResult("waiting", "Pairing", "Point at the code on the TV", "Settings → Phone scanner on the TV remote.");
  startCamera((code) => {
    const room = roomFromUrl(code);
    if (room) { pairWith(room); return true; }
    toast("That's a product barcode. Scan the pairing code on the TV first.");
    return false;
  });
});

function pairWith(room) {
  store.room = room;
  store.tv = {};
  buzz([20, 40, 20]);
  showScanner();
  toast("Paired. Scan any product to play it on the TV.");
}

$("unpair").addEventListener("click", () => {
  store.room = null;
  store.tv = {};
  $("menu-sheet").close();
  showPairing();
  toast("This phone is no longer paired.");
});

// ---------- scanning ----------
function showScanner() {
  $("view-pair").hidden = true;
  $("view-scan").hidden = false;
  $("status").hidden = false;
  setResult("ready", "Ready", "Point at a barcode", "The demo plays on the TV the moment it scans.");
  renderHistory();
  connect();
  startCamera((code) => { sendScan(code); return false; });
}

function connect() {
  relay?.stop();
  relay = new Relay({ url: CONFIG.relayUrl, key: CONFIG.relayKey, room: store.room });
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
    const scanning = !$("view-scan").hidden && (DEMO ? $("tv").hidden : store.room);
    if (scanning) scanner?.start().catch(() => {});
  }
  else scanner?.stop();
});

function onMessage({ event, payload }) {
  if (event === "hello") {
    lastHelloAt = Date.now();
    store.tv = { store: payload.store || "Store TV", demos: payload.demos || 0 };
    renderStatus();
  } else if (event === "result") {
    lastHelloAt = Date.now();
    const entry = pending.get(payload.id);
    if (!entry) return;
    clearTimeout(entry.timer);
    pending.delete(payload.id);
    if (payload.found) {
      setResult("playing", "Playing on the TV", payload.name, [payload.category, payload.brand].filter(Boolean).join(" · ") || entry.code);
      remember(entry.code, payload.name, true);
      buzz(25);
    } else if (payload.reason === "no-drive") {
      setResult("missing", "TV has no drive", "Plug in the PF Fireworks drive", "The TV received the scan but has no videos loaded.");
    } else {
      setResult("missing", "No demo for this one yet", entry.code, "Add it to the drive and it will play next time.");
      remember(entry.code, null, false);
      buzz([15, 60, 15]);
    }
    renderStatus();
  }
}

function sendScan(code) {
  const clean = code.trim().slice(0, 64);
  if (!clean) return;
  if (DEMO) return demoScan(clean);
  if (roomFromUrl(clean)) { // scanned a (new) TV's pairing code
    if (roomFromUrl(clean) !== store.room) pairWith(roomFromUrl(clean));
    return;
  }
  const id = newId();
  if (!relay?.send("scan", { id, code: clean })) {
    outbox = { code: clean, at: Date.now() };
    setResult("waiting", "Connecting", clean, "It will play as soon as the connection is ready.");
    return;
  }
  flashHit();
  setResult("waiting", "Sending to the TV", clean, "…");
  const timer = setTimeout(() => {
    pending.delete(id);
    setResult("missing", "The TV didn't answer", clean, "Check the TV is on and showing PF Fireworks.");
  }, 5000);
  pending.set(id, { code: clean, timer });
}

async function startCamera(onCode) {
  scanner?.stop();
  scanner = new Scanner($("video"), (code) => {
    const done = onCode(code);
    if (done) scanner.stop();
  });
  $("camera-msg").hidden = true;
  try {
    await scanner.start();
    $("torch").hidden = !scanner.canTorch;
  } catch (err) {
    const text = err.kind === "denied"
      ? "Camera access is off for this site. Allow it in your browser's settings, then try again. You can still type codes below."
      : err.kind === "unsupported"
        ? "This browser can't use the camera here. Try Safari on iPhone or Chrome on Android. You can still type codes below."
        : "The camera couldn't start. Close other apps using it and try again.";
    $("camera-msg-text").textContent = text;
    $("camera-msg").hidden = false;
  }
}
$("camera-retry").addEventListener("click", () => startCamera((c) => { sendScan(c); return false; }));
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
$("status").addEventListener("click", openMenu);
function openMenu() {
  const tv = store.tv;
  $("menu-store").textContent = tv.store || "Store TV";
  $("menu-detail").textContent = tvOnline()
    ? `Online · ${Number(tv.demos || 0).toLocaleString()} demos on the drive`
    : "Not responding. Check the TV is on and showing PF Fireworks.";
  $("install-hint").hidden = window.matchMedia("(display-mode: standalone)").matches;
  $("menu-sheet").showModal();
}
$("install-hint").addEventListener("click", () => {
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent);
  toast(ios ? "Tap the Share button, then “Add to Home Screen”." : "Open the browser menu (⋮), then “Add to Home screen” or “Install app”.");
});

// ---------- rendering ----------
function tvOnline() { return relay?.state === "online" && Date.now() - lastHelloAt < 50000; }

function renderStatus() {
  if (DEMO) return;
  const el = $("status");
  const name = store.tv.store || "Store TV";
  let state = relay?.state || "offline";
  let text = "Connecting…";
  if (state === "online") {
    if (tvOnline()) text = name;
    else { state = "connecting"; text = "Waiting for the TV"; }
  } else if (state === "offline") text = "Offline";
  el.dataset.state = state;
  $("status-text").textContent = text;
}

function setResult(kind, eyebrow, title, meta) {
  const r = $("result");
  r.dataset.kind = kind;
  $("result-eyebrow").textContent = eyebrow;
  $("result-title").textContent = title;
  $("result-meta").textContent = meta;
}

function remember(code, name, found) {
  const list = store.history.filter((h) => h.code !== code);
  list.unshift({ code, name, found, at: Date.now() });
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
    name.textContent = h.found ? h.name : `${h.code} · no demo`;
    const when = document.createElement("span");
    when.className = "when";
    when.textContent = h.found ? "Play again" : ago(h.at);
    b.append(name, when);
    b.addEventListener("click", () => sendScan(h.code));
    li.append(b);
    return li;
  }));
}

function ago(t) {
  const m = Math.round((Date.now() - t) / 60000);
  return m < 1 ? "just now" : m < 60 ? `${m} min ago` : new Date(t).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

function flashHit() {
  const v = $("viewfinder");
  v.classList.add("hit");
  setTimeout(() => v.classList.remove("hit"), 700);
}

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
  $("view-pair").hidden = true;
  $("view-scan").hidden = false;
  $("status").hidden = false;
  $("status").dataset.state = "online";
  $("status-text").textContent = "Demo mode";
  $("open-menu").hidden = true;
  $("status").disabled = true;
  setResult("ready", "Ready", "Point at a barcode", "Scan any product. Its demo video plays right here.");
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
  flashHit();
  buzz(25);
  setResult("playing", sample ? "Demo · sample video" : "Playing on the TV", product.name,
    [product.category, product.brand].filter(Boolean).join(" · "));
  remember(code, product.name, true);
  openTv(product, sample);
}

function openTv(product, sample) {
  $("tv-eyebrow").textContent = [product.category, product.brand].filter(Boolean).join("  ·  ").toUpperCase();
  $("tv-name").textContent = product.name;
  $("tv-meta").textContent = sample ? "Demo mode: playing a sample product for this barcode." : `Item ${product.code}`;
  setTvVideo(product.video, true);
  $("tv-sound").hidden = false;
  $("tv").dataset.video = product.video;
  $("tv").hidden = false;
  scanner?.stop();
}

function setTvVideo(id, muted) {
  // Autoplay with sound needs a tap, so start muted and offer "Turn sound on".
  const params = new URLSearchParams({ autoplay: "1", mute: muted ? "1" : "0", playsinline: "1", rel: "0", modestbranding: "1" });
  $("tv-frame").src = `https://www.youtube-nocookie.com/embed/${id}?${params}`;
}

if (DEMO) {
  $("tv-sound").addEventListener("click", () => { setTvVideo($("tv").dataset.video, false); $("tv-sound").hidden = true; });
  $("tv-close").addEventListener("click", closeTv);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("tv").hidden) closeTv(); });
}

function closeTv() {
  $("tv").hidden = true;
  $("tv-frame").src = "about:blank";
  setResult("ready", "Ready", "Point at a barcode", "Scan the next product.");
  startCamera((code) => { if (!$("tv").hidden) return false; sendScan(code); return false; });
}
