// PF Fireworks admin page, part 1 of 4: shared helpers, the Supabase Auth session, log in / log out,
// the sidebar that switches workspaces, confirmations and toasts, and the fireworks video.
// merchants.js, inventory.js and editor.js add the workspaces; editor.js starts the page.
// Talks to Supabase Auth and the pf-admin edge function only. The session lives in this tab
// (sessionStorage); Log out ends it.
"use strict";

const SUPABASE = "https://huwcrbkplpudpsfczbyg.supabase.co";
const API = SUPABASE + "/functions/v1/pf-admin";
const AUTH = SUPABASE + "/auth/v1";
const PUBLIC_KEY = "sb_publishable_exFUL5voOBa-XERzwFLkqg_DKEydcc3";
const SESSION_KEY = "pf.admin.session";
const VIEW_KEY = "pf.admin.view";
const INVENTORY_KEY = "pf.admin.inventory.v2"; // v2: A–Z by name is the default order
const ONLINE_MS = 15 * 60 * 1000; // TVs check in every 5 minutes; seen in the last 15 = online
const SVG = "http://www.w3.org/2000/svg";

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...kids.filter((k) => k !== "" && k != null && k !== false));
  return n;
};
/** One of the page's SF Symbols-style glyphs (the sprite at the top of index.html). */
function icon(name) {
  const s = document.createElementNS(SVG, "svg");
  s.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG, "use");
  use.setAttribute("href", "#i-" + name);
  s.append(use);
  return s;
}
const fmt = (n) => Number(n || 0).toLocaleString("en-US");
const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const plural = (n, one, many) => `${fmt(n)} ${n === 1 ? one : many}`;
const store = {
  get(key) { try { return JSON.parse(sessionStorage.getItem(key) || "null"); } catch { return null; } },
  set(key, value) { try { value == null ? sessionStorage.removeItem(key) : sessionStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode */ } },
};

// ---------- session (Supabase Auth) ----------
let session = store.get(SESSION_KEY); // { access_token, refresh_token, expires_at (seconds) }

function saveSession(s) {
  session = s ? { access_token: s.access_token, refresh_token: s.refresh_token,
    expires_at: s.expires_at || Math.floor(Date.now() / 1000) + (s.expires_in || 3600) } : null;
  store.set(SESSION_KEY, session);
}

/** The signed-in email, read from the access token (display only; the server checks the token itself). */
function signedInEmail() {
  try {
    const part = session.access_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return String(JSON.parse(atob(part)).email || "");
  } catch { return ""; }
}

async function auth(path, body, token) {
  const headers = { apikey: PUBLIC_KEY, "Content-Type": "application/json" };
  if (token) headers.Authorization = "Bearer " + token;
  const res = await fetch(AUTH + path, { method: "POST", headers, body: JSON.stringify(body || {}) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data.error_description || data.msg || data.message || "";
    throw new Error(/invalid login credentials/i.test(msg) ? "Wrong email or password." : msg || "Couldn't log in. Try again.");
  }
  return data;
}

async function refresh() {
  if (!session || !session.refresh_token) return false;
  try { saveSession(await auth("/token?grant_type=refresh_token", { refresh_token: session.refresh_token })); return true; }
  catch { saveSession(null); return false; }
}

// Actions that only read; any other inventory action changes items, and the inventory forgets the pages it kept.
const READS = new Set(["inventory_list", "inventory_get", "inventory_stats"]);

/** Calls pf-admin. signal: an AbortSignal, so a search typed over can drop the request it replaced. */
async function call(action, body = {}, retried = false, signal = undefined) {
  if (session && session.expires_at - 60 < Date.now() / 1000) await refresh();
  const headers = { "Content-Type": "application/json" };
  if (session) headers.Authorization = "Bearer " + session.access_token;
  const res = await fetch(API, { method: "POST", headers, body: JSON.stringify({ action, ...body }), signal });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && session && !retried && await refresh()) return call(action, body, true, signal);
  if (!res.ok) throw Object.assign(new Error(data.error || `Request failed (${res.status})`), { status: res.status });
  if (action.startsWith("inventory_") && !READS.has(action)) document.dispatchEvent(new Event("pf:inventory-changed"));
  return data;
}

// ---------- log in / log out ----------
function showLogin(message = "") {
  closeSheetNow();
  hideSelbar();
  storeSelection.clear();
  hideStoreSelbar();
  hideToast();
  resetInventory();
  $("shell").hidden = true;
  document.body.classList.remove("is-signed-in");
  $("top").hidden = false;
  $("login-main").hidden = false;
  $("login-view").hidden = false;
  $("login-error").textContent = message;
  document.title = "PF Fireworks Admin";
}

$("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("login-error").textContent = "";
  $("login-btn").disabled = true;
  try {
    saveSession(await auth("/token?grant_type=password", { email: $("login-email").value.trim(), password: $("login-password").value }));
    $("login-password").value = "";
    await openApp();
  } catch (err) {
    $("login-error").textContent = err.message;
  } finally { $("login-btn").disabled = false; }
});

async function openApp() {
  try {
    const data = await call("list");
    $("login-view").hidden = true;
    $("login-main").hidden = true;
    $("top").hidden = true;
    $("shell").hidden = false;
    document.body.classList.add("is-signed-in");
    const email = signedInEmail();
    $("me-email").textContent = email;
    $("me-initial").textContent = (email.match(/[a-z0-9]/i) || ["A"])[0].toUpperCase();
    render(data);
    setView(startView(), "replace");
    loadStats(); // the Inventory tile shows the item count
  } catch (e) {
    if (e.status === 401 || e.status === 403) saveSession(null);
    showLogin(e.status === 401 ? "" : e.message);
  }
}

function logOut() {
  const token = session && session.access_token;
  saveSession(null);
  if (token) auth("/logout", {}, token).catch(() => {});
  showLogin();
}
for (const b of document.querySelectorAll("[data-logout]")) b.addEventListener("click", logOut);

/** A request failed: a lost session goes back to log in; anything else is shown. */
function failed(err, show) {
  if (err.status === 401 || err.status === 403) {
    saveSession(null);
    showLogin(err.status === 403 ? err.message : "Please log in again.");
    return;
  }
  show(err.message);
}

// ---------- workspaces: the sidebar tiles (a tab bar on phones) ----------
const VIEWS = ["merchants", "inventory"];
let view = "merchants";

function startView() {
  const fromHash = location.hash.slice(1);
  if (VIEWS.includes(fromHash)) return fromHash;
  const saved = store.get(VIEW_KEY);
  return VIEWS.includes(saved) ? saved : "merchants";
}

/** Shows one workspace. history: "push" adds a Back step, "replace" just records it, "none" leaves the URL. */
function setView(next, history = "none") {
  view = VIEWS.includes(next) ? next : "merchants";
  for (const name of VIEWS) {
    const on = name === view;
    $("view-" + name).hidden = !on;
    const tab = $("tab-" + name);
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
  }
  store.set(VIEW_KEY, view);
  if (history !== "none" && location.hash !== "#" + view) {
    window.history[history === "push" ? "pushState" : "replaceState"](null, "", "#" + view);
  }
  document.title = (view === "inventory" ? "Inventory" : "Merchants") + " · PF Fireworks Admin";
  if (view === "inventory") { hideStoreSelbar(); showInventory(); }
  else { hideSelbar(); syncStoreSelection(); }
}

for (const tab of document.querySelectorAll(".tile")) {
  tab.addEventListener("click", () => {
    if (tab.dataset.view !== view) { setView(tab.dataset.view, "push"); window.scrollTo(0, 0); }
  });
}
// Arrow keys move between the tiles, like any tab list.
document.querySelector(".tiles").addEventListener("keydown", (e) => {
  const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
  if (!step) return;
  e.preventDefault();
  const tabs = [...document.querySelectorAll(".tile")];
  const next = tabs[(tabs.indexOf(document.activeElement) + step + tabs.length) % tabs.length];
  next.focus();
  next.click();
});
window.addEventListener("popstate", () => { if (!$("shell").hidden) setView(startView()); });

// ---------- alerts and toasts ----------
/** A macOS-style confirmation. Resolves true for the main button, false for Cancel or Escape. */
function ask({ title, message = "", ok = "OK", cancel = "Cancel", destructive = false }) {
  return new Promise((resolve) => {
    const dialog = $("alert"), okBtn = $("alert-ok"), cancelBtn = $("alert-cancel");
    $("alert-title").textContent = title;
    $("alert-msg").textContent = message;
    $("alert-msg").hidden = !message;
    okBtn.textContent = ok;
    cancelBtn.textContent = cancel;
    okBtn.classList.toggle("is-destructive", destructive);
    const finish = (answer) => {
      okBtn.removeEventListener("click", yes);
      cancelBtn.removeEventListener("click", no);
      dialog.removeEventListener("cancel", esc);
      if (dialog.open) dialog.close();
      resolve(answer);
    };
    const yes = () => finish(true), no = () => finish(false), esc = (e) => { e.preventDefault(); finish(false); };
    okBtn.addEventListener("click", yes);
    cancelBtn.addEventListener("click", no);
    dialog.addEventListener("cancel", esc);
    dialog.showModal();
    (destructive ? cancelBtn : okBtn).focus(); // the safe choice is the default for anything destructive
  });
}

let toastTimer = 0;
/** A short message at the bottom, optionally with one action (Undo). */
function toast(text, actionLabel = null, action = null, ms = 6000) {
  const t = $("toast"), b = $("toast-action");
  $("toast-text").textContent = text;
  b.hidden = !actionLabel;
  b.textContent = actionLabel || "";
  b.onclick = actionLabel ? async () => {
    hideToast();
    try { await action(); } catch (e) { failed(e, (msg) => toast(msg)); }
  } : null;
  const fresh = t.hidden;
  t.hidden = false;
  if (fresh) { t.style.animation = "none"; void t.offsetWidth; t.style.animation = ""; }
  clearTimeout(toastTimer);
  toastTimer = setTimeout(hideToast, ms);
}

function hideToast() {
  clearTimeout(toastTimer);
  $("toast").hidden = true;
}

// ---------- the fireworks behind the page ----------
// iPhones in Low Power Mode hold back autoplay: start the video with the first tap or key instead,
// and again whenever the tab comes back into view.
const backdropVideo = $("backdrop-video");
const playBackdrop = () => {
  if (backdropVideo.paused && document.visibilityState === "visible") backdropVideo.play().catch(() => {});
};
for (const type of ["pointerup", "keydown", "visibilitychange"]) document.addEventListener(type, playBackdrop);
