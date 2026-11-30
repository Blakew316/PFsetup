// PF Fireworks admin page: add stores (which emails them a one-time TV activation code), give a store
// another code, and switch stores or individual TVs off. Talks only to the pf-admin edge function.
// The admin key is kept in this tab's memory, never saved: closing or reloading the tab locks the page.
"use strict";

const API = "https://huwcrbkplpudpsfczbyg.supabase.co/functions/v1/pf-admin";
const $ = (id) => document.getElementById(id);
let adminKey = "";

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

const when = (iso) => iso ? new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "never";
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };

// ---------- sign in ----------
async function unlock() {
  adminKey = $("key").value.trim();
  $("login-error").textContent = "";
  if (!adminKey) return;
  $("unlock").disabled = true;
  try {
    const data = await call("list");
    $("key").value = "";
    $("login").hidden = true;
    $("app").hidden = false;
    $("lock").hidden = false;
    render(data);
  } catch (e) {
    adminKey = "";
    $("login-error").textContent = e.status === 401 ? "That key isn't right." : e.message;
  } finally { $("unlock").disabled = false; }
}
$("unlock").addEventListener("click", unlock);
$("key").addEventListener("keydown", (e) => { if (e.key === "Enter") unlock(); });
$("lock").addEventListener("click", () => location.reload());

// ---------- add a store ----------
function showIssued(r) {
  $("issued").hidden = false;
  $("issued-for").textContent = r.merchant.store_name + " · " + r.merchant.email;
  $("issued-code").textContent = r.code.slice(0, 3) + " " + r.code.slice(3);
  $("issued-note").textContent = (r.emailed ? "Emailed to the store. " : `Not emailed: ${r.email_error} Give the store this code yourself. `) +
    `Works once, on one TV, until ${when(r.expires_at)}.`;
}

$("add").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("add-error").textContent = "";
  const btn = e.submitter || $("add").querySelector("button");
  btn.disabled = true;
  try {
    const r = await call("add_merchant", { store: $("store").value, email: $("email").value, tv: $("tv").value });
    showIssued(r);
    $("add").reset();
    render(await call("list"));
  } catch (err) { $("add-error").textContent = err.message; }
  finally { btn.disabled = false; }
});

// ---------- store list ----------
function render({ merchants = [], email_ready }) {
  $("email-state").textContent = email_ready
    ? "Codes are emailed to the store automatically."
    : "Email isn't set up yet: codes are shown here for you to pass on.";
  const list = $("stores");
  list.replaceChildren();
  if (!merchants.length) { list.append(el("li", { className: "meta", textContent: "No stores yet." })); return; }
  for (const m of merchants) {
    const tvs = m.pf_devices || [];
    const head = el("div", { className: "row" },
      el("div", {}, el("span", { className: "name", textContent: m.store_name }), " ",
        m.disabled ? el("span", { className: "off", textContent: "OFF" }) : "",
        el("div", { className: "meta", textContent: `${m.email} · added ${when(m.created_at)} · ${tvs.length} TV${tvs.length === 1 ? "" : "s"} activated` })),
      el("div", { className: "actions" },
        m.disabled ? "" : tvPicker(m),
        button(m.disabled ? "" : "New code", "small", async (row) => {
          showIssued(await call("new_code", { merchant_id: m.id, tv: row.querySelector("select").value }));
        }),
        button(m.disabled ? "Switch on" : "Switch off", "small ghost", async () => {
          if (!m.disabled && !confirm(`Switch off ${m.store_name}? Its TVs stop working and unused codes are cancelled.`)) return;
          await call("set_merchant", { merchant_id: m.id, disabled: !m.disabled });
        })));
    const tvList = el("ul", { className: "tvs" });
    for (const d of tvs) {
      tvList.append(el("li", {},
        el("span", { textContent: `${d.label || d.platform || "TV"}${d.disabled ? " (off)" : ""} · activated ${when(d.activated_at)} · last seen ${when(d.last_seen)}` }),
        button(d.disabled ? "Switch on" : "Switch off", "small ghost", async () => {
          await call("set_device", { device_id: d.id, disabled: !d.disabled });
        })));
    }
    list.append(el("li", {}, head, tvs.length ? tvList : ""));
  }
}

/** The TV type for a store's next code (defaults to the type used last time). */
function tvPicker(m) {
  const s = el("select", { className: "small", title: "TV type for the next code" });
  s.innerHTML = $("tv").innerHTML;
  s.options[0].remove();
  s.value = m.tv_type || "google";
  return s;
}

function button(label, className, action) {
  if (!label) return "";
  const b = el("button", { type: "button", className, textContent: label });
  b.addEventListener("click", async () => {
    b.disabled = true;
    try { await action(b.parentElement); render(await call("list")); }
    catch (e) { alert(e.message); }
    finally { b.disabled = false; }
  });
  return b;
}
