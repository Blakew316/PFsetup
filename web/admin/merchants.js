// PF Fireworks admin page, part 2 of 4: Merchants. Add stores (which emails them a one-time TV activation
// code), give a store another code, switch stores or TVs off, and search or filter the stores.
"use strict";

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

// ---------- merchants: add a store ----------
const day = (iso) => new Date(iso).toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" });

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
  } catch (err) { failed(err, (msg) => { $("add-error").textContent = msg; }); }
  finally { btn.disabled = false; }
});

// ---------- merchants: status, search and filters ----------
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
  const live = all.filter((m) => storeStatus(m) === "online").length;
  const summary = all.length ? `${plural(all.length, "store", "stores")} · ${fmt(live)} online` : "No stores yet";
  $("merchants-sub").textContent = summary;
  $("sub-merchants").textContent = all.length ? fmt(all.length) : "";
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

// Keep the store list (and Online / Offline) current while it is on screen.
setInterval(() => {
  if (!$("shell").hidden && view === "merchants" && document.visibilityState === "visible") call("list").then(render).catch(() => {});
}, 60_000);
