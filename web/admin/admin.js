// PF Fireworks admin page: add stores (which emails them a one-time TV activation code), give a store
// another code, and switch stores or individual TVs off. Talks only to the pf-admin edge function.
// The admin key is kept in this tab's memory, never saved: closing or reloading the tab logs out.
"use strict";

const API = "https://huwcrbkplpudpsfczbyg.supabase.co/functions/v1/pf-admin";
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...kids.filter((k) => k !== "" && k != null));
  return n;
};
let adminKey = "";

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

function tvOptions(select, placeholder) {
  const options = TVS.map(([value, label]) => el("option", { value, textContent: label }));
  if (placeholder) options.unshift(el("option", { value: "", textContent: placeholder, disabled: true, defaultSelected: true }));
  select.replaceChildren(...options);
}
tvOptions($("tv"), "TV type");

async function call(action, body = {}) {
  const res = await fetch(API, {
    method: "POST",
    headers: { "Content-Type": "application/json", "x-pf-admin": adminKey },
    body: JSON.stringify({ action, ...body }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.error || `Request failed (${res.status})`), { status: res.status });
  return data;
}

const day = (iso) => new Date(iso).toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" });

/** "seen today", "seen yesterday" or "seen Nov 28". */
function seen(iso) {
  if (!iso) return "not seen yet";
  const then = new Date(iso);
  const days = Math.round((new Date(new Date().toDateString()) - new Date(then.toDateString())) / 86_400_000);
  if (days <= 0) return "seen today";
  if (days === 1) return "seen yesterday";
  return "seen " + then.toLocaleDateString([], { month: "short", day: "numeric" });
}

// ---------- log in / log out ----------
async function logIn() {
  adminKey = $("key").value.trim();
  $("login-error").textContent = "";
  if (!adminKey) return;
  $("unlock").disabled = true;
  try {
    const data = await call("list");
    $("key").value = "";
    $("login").hidden = true;
    $("app").hidden = false;
    $("logout").hidden = false;
    render(data);
  } catch (e) {
    adminKey = "";
    $("login-error").textContent = e.status === 401 ? "That key isn't right." : e.message;
  } finally { $("unlock").disabled = false; }
}
$("unlock").addEventListener("click", logIn);
$("key").addEventListener("keydown", (e) => { if (e.key === "Enter") logIn(); });
$("logout").addEventListener("click", () => location.reload());

// ---------- add a store ----------
function showIssued(r) {
  $("issued").hidden = false;
  $("issued-for").textContent = r.merchant.store_name;
  $("issued-code").textContent = r.code.slice(0, 3) + " " + r.code.slice(3);
  $("issued-note").textContent = "Expires " + day(r.expires_at);
  $("issued-error").textContent = r.emailed ? "" : `Not emailed: ${r.email_error}`;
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
  } catch (err) { $("add-error").textContent = err.message; }
  finally { btn.disabled = false; }
});

// ---------- stores ----------
function render({ merchants = [] }) {
  const list = $("stores");
  list.replaceChildren();
  if (!merchants.length) { list.append(el("li", { className: "empty", textContent: "No stores yet." })); return; }
  for (const m of merchants) {
    const tvs = m.pf_devices || [];
    const who = el("div", { className: "who" },
      el("div", { className: "name" }, m.store_name, m.disabled ? el("span", { className: "off", textContent: "Off" }) : ""),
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
      el("span", { className: "chip" + (d.disabled ? " is-off" : "") },
        el("i", { className: "dot" }),
        `${d.label || d.platform || "TV"} · ${d.disabled ? "off" : seen(d.last_seen)}`,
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
  s.value = (TVS.find((t) => t[0] === m.tv_brand) || TVS.find((t) => t[2] === (m.tv_type || "google")) || TVS[0])[0];
  return s;
}

function button(label, className, action) {
  const b = el("button", { type: "button", className, textContent: label });
  b.addEventListener("click", async () => {
    b.disabled = true;
    try { await action(); render(await call("list")); }
    catch (e) { alert(e.message); }
    finally { b.disabled = false; }
  });
  return b;
}
