// PF Fireworks phone scanner: pair with a store TV, then scan products with the camera.
import { CONFIG } from "./config.js";
import { Relay, newId, roomFromUrl, pollFromUrl } from "./relay.js";
import { Scanner } from "./scanner.js";
import { findProduct, nameKey } from "./match.js";

const $ = (id) => document.getElementById(id);
const HISTORY_KEY = document.body.dataset.mode === "demo" ? "pf.demo.history" : "pf.history";
const store = {
  get room() { try { return localStorage.getItem("pf.room"); } catch { return null; } },
  set room(v) { try { v ? localStorage.setItem("pf.room", v) : localStorage.removeItem("pf.room"); } catch {} },
  // "roku" when paired with a TV that is reached through polling
  get kind() { try { return localStorage.getItem("pf.tvkind") || ""; } catch { return ""; } },
  set kind(v) { try { v ? localStorage.setItem("pf.tvkind", v) : localStorage.removeItem("pf.tvkind"); } catch {} },
  get tv() { try { return JSON.parse(localStorage.getItem("pf.tv") || "{}"); } catch { return {}; } },
  set tv(v) { try { localStorage.setItem("pf.tv", JSON.stringify(v)); } catch {} },
  get links() { try { return JSON.parse(localStorage.getItem("pf.links") || "[]"); } catch { return []; } },
  set links(v) { try { localStorage.setItem("pf.links", JSON.stringify(v)); } catch {} },
  get history() { try { return JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]"); } catch { return []; } },
  set history(v) { try { localStorage.setItem(HISTORY_KEY, JSON.stringify(v.slice(0, 12))); } catch {} },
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
$("version").textContent = `v${CONFIG.version}`;
const fromLink = DEMO ? null : roomFromUrl(location.href);
if (fromLink) {
  store.room = fromLink;
  store.kind = pollFromUrl(location.href) ? "roku" : "";
  history.replaceState(null, "", location.pathname); // keep the secret out of the address bar
}
if ("serviceWorker" in navigator && !DEMO) navigator.serviceWorker.register("sw.js").catch(() => {});
if (DEMO) startDemo();
else store.room ? showScanner() : showPairing();

// ---------- pairing ----------
function showPairing() {
  stopAll();
  $("open-menu").hidden = true;
  $("view-scan").hidden = true;
  $("view-pair").hidden = false;
}

$("pair-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const room = roomFromUrl($("pair-input").value);
  if (!room) return toast("That isn't a PF Fireworks pairing link.");
  pairWith(room, pollFromUrl($("pair-input").value));
});

$("pair-scan").addEventListener("click", () => {
  // Reuse the scanner view in "pairing" mode: the first QR with a pairing link wins.
  $("view-pair").hidden = true;
  $("view-scan").hidden = false;
  setResult("waiting", "Pairing", "Point the camera at the code on the TV", "");
  startCamera((code) => {
    const room = roomFromUrl(code);
    if (room) { pairWith(room, pollFromUrl(code)); return true; }
    toast("That's a product barcode. Scan the pairing code on the TV first.");
    return false;
  });
});

function pairWith(room, poll = false) {
  store.room = room;
  store.kind = poll ? "roku" : "";
  store.tv = {};
  buzz([20, 40, 20]);
  showScanner();
  toast("Paired with the TV");
}

$("unpair").addEventListener("click", () => {
  store.room = null;
  store.kind = "";
  store.tv = {};
  $("menu-sheet").close();
  showPairing();
  toast("Unpaired");
});

// ---------- scanning ----------
function showScanner() {
  $("view-pair").hidden = true;
  $("view-scan").hidden = false;
  $("open-menu").hidden = false;
  setResult("ready", "Ready", "Point the camera at a barcode", "");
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
    const scanning = !$("view-scan").hidden && (DEMO ? $("tv").hidden : store.room);
    if (scanning) scanner?.start().catch(() => {});
  }
  else scanner?.stop();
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
    if (payload.found) {
      setResult("playing", "Playing on TV", payload.name, [payload.brand, payload.category].filter(Boolean).join(" · ") || entry.code);
      remember(entry.code, payload.name, true);
      buzz(25);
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
  if (!relay?.send("scan", { id, code: clean })) {
    outbox = { code: clean, at: Date.now() };
    setResult("waiting", "Connecting…", clean, "");
    return;
  }
  flashHit();
  setResult("waiting", "Sending…", clean, "");
  const timer = setTimeout(() => {
    pending.delete(id);
    setResult("missing", "TV not responding", clean, "Make sure the TV is on and showing PF Fireworks.");
  }, 5000);
  pending.set(id, { code: clean, timer, frame: grabFrame() });
}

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
      ? "Camera access is off. Allow it in Settings › Safari › Camera, then try again."
      : err.kind === "unsupported"
        ? "This browser can't use the camera. Use Safari on iPhone or Chrome on Android."
        : "The camera couldn't start.";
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
function openMenu() {
  const tv = store.tv;
  $("menu-store").textContent = tv.store || "Store TV";
  $("menu-detail").textContent = tvOnline()
    ? `Connected · ${Number(tv.demos || 0).toLocaleString()} demos`
    : "Not connected";
  $("install-hint").hidden = window.matchMedia("(display-mode: standalone)").matches;
  $("menu-code").value = localStorage.getItem(CODE_KEY) || "";
  const links = store.links.length;
  $("export-links").hidden = links === 0;
  $("export-links").textContent = `Export linked barcodes (${links})`;
  $("menu-sheet").showModal();
}
$("install-hint").addEventListener("click", () => {
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent);
  toast(ios ? "Tap Share, then Add to Home Screen" : "Open the browser menu, then Add to Home screen");
});

// ---------- rendering ----------
function tvOnline() { return relay?.state === "online" && Date.now() - lastHelloAt < 50000; }

function renderStatus() {
  if (DEMO) return;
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
    name.textContent = h.found ? h.name : h.code;
    const when = document.createElement("span");
    when.className = "when";
    when.textContent = h.found ? "Play" : "No demo";
    b.append(name, when);
    b.addEventListener("click", () => sendScan(h.code));
    li.append(b);
    return li;
  }));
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
  setResult("ready", "Ready", "Point the camera at a barcode", "");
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
  setResult("ready", "Ready", "Point the camera at a barcode", "");
  startCamera((code) => { if (!$("tv").hidden) return false; sendScan(code); return false; });
}

// ---------- linking an unknown barcode to a product ----------
$("link-btn").addEventListener("click", () => {
  $("link-code").textContent = `Barcode ${linkingCode}`;
  $("link-search").value = "";
  tvProducts = null;
  relay?.send("list", {});
  renderLinkResults();
  $("link-sheet").showModal();
});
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

$("menu-code").addEventListener("change", () => { try { localStorage.setItem(CODE_KEY, $("menu-code").value.trim()); } catch {} });
