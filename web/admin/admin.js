// PF Fireworks admin page: log in (email + password, Supabase Auth), add stores (which emails them a
// one-time TV activation code), give a store another code, switch stores or TVs off, and search or
// filter the stores. Talks to Supabase Auth and the pf-admin edge function only.
// The session lives in this tab (sessionStorage); Log out ends it.
"use strict";

const SUPABASE = "https://huwcrbkplpudpsfczbyg.supabase.co";
const API = SUPABASE + "/functions/v1/pf-admin";
const AUTH = SUPABASE + "/auth/v1";
const PUBLIC_KEY = "sb_publishable_exFUL5voOBa-XERzwFLkqg_DKEydcc3";
const SESSION_KEY = "pf.admin.session";
const ONLINE_MS = 15 * 60 * 1000; // TVs check in every 5 minutes; seen in the last 15 = online

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...kids.filter((k) => k !== "" && k != null));
  return n;
};

// One row per TV brand / model line; each maps to the install steps it needs (the server's TV types).
const TVS = [
  ["samsung", "Samsung", "samsung"],
  ["lg", "LG", "lg"],
  ["sony", "Sony", "google"],
  ["tcl-google", "TCL Google TV", "google"],
  ["tcl-roku", "TCL Roku TV", "roku"],
  ["insignia-fire", "Insignia Fire TV", "firetv"],
  ["insignia-roku", "Insignia Roku TV", "roku"],
  ["toshiba-fire", "Toshiba Fire TV", "firetv"],
  ["hisense-google", "Hisense Google TV", "google"],
  ["hisense-roku", "Hisense Roku TV", "roku"],
  ["roku", "Roku stick or box", "roku"],
  ["firestick", "Fire TV Stick", "firetv"],
  ["googletv", "Google TV Streamer / Chromecast", "google"],
  ["other", "Other TV with a web browser", "browser"],
];
const tvKey = (brand) => (TVS.find((t) => t[0] === brand) || [])[2] || "";
const tvLabel = (brand) => (TVS.find((t) => t[0] === brand) || [])[1] || "";
/** The brand a store was set up with (older stores only know the install type). */
const storeBrand = (m) => (TVS.find((t) => t[0] === m.tv_brand) || TVS.find((t) => t[2] === (m.tv_type || "google")) || TVS[0])[0];

function tvOptions(select, placeholder, placeholderSelectable = false) {
  const options = TVS.map(([value, label]) => el("option", { value, textContent: label }));
  if (placeholder) options.unshift(el("option", { value: "", textContent: placeholder, disabled: !placeholderSelectable, defaultSelected: true }));
  select.replaceChildren(...options);
}
tvOptions($("tv"), "TV type");
tvOptions($("f-tv"), "All TVs", true);

// ---------- session (Supabase Auth) ----------
let session = null; // { access_token, refresh_token, expires_at (seconds) }
try { session = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null"); } catch { session = null; }

function saveSession(s) {
  session = s ? { access_token: s.access_token, refresh_token: s.refresh_token,
    expires_at: s.expires_at || Math.floor(Date.now() / 1000) + (s.expires_in || 3600) } : null;
  try { session ? sessionStorage.setItem(SESSION_KEY, JSON.stringify(session)) : sessionStorage.removeItem(SESSION_KEY); } catch { /* private mode */ }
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

async function call(action, body = {}, retried = false) {
  if (session && session.expires_at - 60 < Date.now() / 1000) await refresh();
  const headers = { "Content-Type": "application/json" };
  if (session) headers.Authorization = "Bearer " + session.access_token;
  const res = await fetch(API, { method: "POST", headers, body: JSON.stringify({ action, ...body }) });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && session && !retried && await refresh()) return call(action, body, true);
  if (!res.ok) throw Object.assign(new Error(data.error || `Request failed (${res.status})`), { status: res.status });
  return data;
}

// ---------- log in / first-time setup / log out ----------
let setupMode = false;

function showLogin(message = "") {
  $("app").hidden = true;
  $("tools").hidden = true;
  $("logout").hidden = true;
  $("login-view").hidden = false;
  $("login-error").textContent = message;
  call("setup_status").then((r) => {
    $("setup-toggle").hidden = !r.setup_needed;
    if (!r.setup_needed && setupMode) toggleSetup();
  }).catch(() => {});
}

function toggleSetup() {
  setupMode = !setupMode;
  $("login-title").textContent = setupMode ? "Create admin account" : "Log in";
  $("login-btn").textContent = setupMode ? "Create account" : "Log in";
  $("setup-key").hidden = !setupMode;
  $("setup-key").required = setupMode;
  $("login-password").autocomplete = setupMode ? "new-password" : "current-password";
  $("setup-toggle").textContent = setupMode ? "Back to log in" : "First-time setup";
  $("login-error").textContent = "";
}
$("setup-toggle").addEventListener("click", toggleSetup);

$("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("login-error").textContent = "";
  $("login-btn").disabled = true;
  const email = $("login-email").value.trim(), password = $("login-password").value;
  try {
    if (setupMode) {
      const res = await fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-pf-admin": $("setup-key").value.trim() },
        body: JSON.stringify({ action: "setup", email, password }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || "Couldn't create the account.");
      toggleSetup();
    }
    saveSession(await auth("/token?grant_type=password", { email, password }));
    $("login-password").value = "";
    $("setup-key").value = "";
    await openApp();
  } catch (err) {
    $("login-error").textContent = err.message;
  } finally { $("login-btn").disabled = false; }
});

async function openApp() {
  try {
    const data = await call("list");
    $("login-view").hidden = true;
    $("app").hidden = false;
    $("tools").hidden = false;
    $("logout").hidden = false;
    render(data);
  } catch (e) {
    if (e.status === 401 || e.status === 403) saveSession(null);
    showLogin(e.status === 401 ? "" : e.message);
  }
}

$("logout").addEventListener("click", () => {
  const token = session && session.access_token;
  saveSession(null);
  if (token) auth("/logout", {}, token).catch(() => {});
  showLogin();
});

// ---------- add a store ----------
const day = (iso) => new Date(iso).toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" });

function showIssued(r) {
  $("issued").hidden = false;
  $("issued-for").textContent = r.merchant.store_name;
  $("issued-code").textContent = r.code.slice(0, 3) + " " + r.code.slice(3);
  $("issued-note").textContent = "Expires " + day(r.expires_at);
  $("issued-error").textContent = r.emailed ? "" : `Not emailed: ${r.email_error}`;
}

/** A request failed: a lost session goes back to log in; anything else is shown. */
function failed(err, show) {
  if (err.status === 401 || err.status === 403) {
    saveSession(null);
    showLogin(err.status === 403 ? err.message : "Please log in again.");
    return;
  }
  show(err.message);
}

$("add").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("add-error").textContent = "";
  const btn = $("add").querySelector("button");
  btn.disabled = true;
  try {
    const brand = $("tv").value;
    const r = await call("add_merchant", { store: $("store").value, email: $("email").value, tv: tvKey(brand), brand });
    showIssued(r);
    $("add").reset();
    render(await call("list"));
  } catch (err) { failed(err, (msg) => { $("add-error").textContent = msg; }); }
  finally { btn.disabled = false; }
});

// ---------- stores: status, search and filters ----------
const online = (d) => !d.disabled && Boolean(d.last_seen) && Date.now() - Date.parse(d.last_seen) < ONLINE_MS;
const storeStatus = (m) => (m.disabled ? "off" : (m.pf_devices || []).some(online) ? "online" : "offline");

/** "Online", "seen 12 min ago", "seen 3 h ago", "seen yesterday", "seen Nov 28" or "not seen yet". */
function lastSeen(d) {
  if (d.disabled) return "off";
  if (!d.last_seen) return "not seen yet";
  const ms = Date.now() - Date.parse(d.last_seen);
  if (ms < ONLINE_MS) return "Online";
  const mins = Math.round(ms / 60000);
  if (mins < 60) return `seen ${mins} min ago`;
  if (mins < 24 * 60) return `seen ${Math.round(mins / 60)} h ago`;
  const then = new Date(d.last_seen);
  const days = Math.round((new Date(new Date().toDateString()) - new Date(then.toDateString())) / 86_400_000);
  return days === 1 ? "seen yesterday" : "seen " + then.toLocaleDateString([], { month: "short", day: "numeric" });
}

let lastData = { merchants: [] };

function matches(m) {
  const q = $("q").value.trim().toLowerCase();
  const tv = $("f-tv").value, status = $("f-status").value;
  if (q && ![m.store_name, m.email, tvLabel(storeBrand(m))].some((s) => String(s || "").toLowerCase().includes(q))) return false;
  if (tv && storeBrand(m) !== tv) return false;
  if (status && storeStatus(m) !== status) return false;
  return true;
}

for (const id of ["q", "f-tv", "f-status"]) {
  $(id).addEventListener("input", () => {
    $("f-tv").classList.toggle("active", Boolean($("f-tv").value));
    $("f-status").classList.toggle("active", Boolean($("f-status").value));
    render(lastData);
  });
}

function render(data) {
  lastData = data;
  const all = data.merchants || [];
  const shown = all.filter(matches);
  const list = $("stores");
  list.replaceChildren();
  if (!shown.length) {
    list.append(el("li", { className: "empty", textContent: all.length ? "No stores match." : "No stores yet." }));
    return;
  }
  for (const m of shown) {
    const tvs = m.pf_devices || [];
    const status = storeStatus(m);
    const who = el("div", { className: "who" },
      el("div", { className: "name" },
        el("i", { className: "status is-" + status, title: status === "online" ? "Online" : status === "off" ? "Switched off" : "Offline" }),
        m.store_name, m.disabled ? el("span", { className: "off", textContent: "Off" }) : ""),
      el("div", { className: "meta", textContent: m.email }));
    const picker = m.disabled ? null : tvPicker(m);
    const actions = el("div", { className: "actions" },
      picker,
      picker ? button("New code", "primary", async () => {
        showIssued(await call("new_code", { merchant_id: m.id, tv: tvKey(picker.value), brand: picker.value }));
      }) : "",
      button(m.disabled ? "Switch on" : "Switch off", m.disabled ? "" : "plain", async () => {
        if (!m.disabled && !confirm(`Switch off ${m.store_name}? Its TVs stop working and unused codes are cancelled.`)) return;
        await call("set_merchant", { merchant_id: m.id, disabled: !m.disabled });
      }));
    const chips = tvs.length ? el("div", { className: "tvs" }, ...tvs.map((d) =>
      el("span", { className: "chip" + (d.disabled ? " is-off" : online(d) ? "" : " is-offline") },
        el("i", { className: "dot" }),
        `${d.label || d.platform || "TV"} · ${lastSeen(d)}`,
        button(d.disabled ? "Switch on" : "Switch off", "", async () => {
          await call("set_device", { device_id: d.id, disabled: !d.disabled });
        })))) : "";
    list.append(el("li", {}, el("div", { className: "store" }, who, actions), chips));
  }
}

/** The TV for a store's next code, preselected to the one picked last time. */
function tvPicker(m) {
  const s = el("select", { title: "TV for the next code" });
  tvOptions(s);
  s.value = storeBrand(m);
  return s;
}

function button(label, className, action) {
  const b = el("button", { type: "button", className, textContent: label });
  b.addEventListener("click", async () => {
    b.disabled = true;
    try { await action(); render(await call("list")); }
    catch (e) { failed(e, (msg) => alert(msg)); }
    finally { b.disabled = false; }
  });
  return b;
}

// Keep the list (and Online / Offline) current while the page is open.
setInterval(() => {
  if (!$("app").hidden && document.visibilityState === "visible") call("list").then(render).catch(() => {});
}, 60_000);

// ---------- start ----------
if (session) openApp(); else showLogin();
