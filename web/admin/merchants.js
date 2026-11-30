// PF Fireworks admin page, part 2 of 4: Merchants. Add stores (which emails them a one-time TV activation
// code), give a store another code, switch stores on or off, select several stores to switch or delete
// them together, and open a store to edit it (name, email, TV), switch its TVs, send a code or delete it.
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
tvOptions($("m-tv"));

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

// ---------- merchants: search, filters and the list ----------
const online = (d) => !d.disabled && Boolean(d.last_seen) && Date.now() - Date.parse(d.last_seen) < ONLINE_MS;
const storeStatus = (m) => (m.disabled ? "off" : (m.pf_devices || []).some(online) ? "online" : "offline");

/** "Online", "seen 12 min ago", "seen 3 h ago", "seen yesterday", "seen Nov 28" or "not seen yet". */
function lastSeen(d) {
  if (d.disabled) return "switched off";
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
let shownStores = [];               // the stores on screen, in order
const storeSelection = new Set();   // ids; cleared when the search or a filter changes
let storeAnchor = null;             // last store clicked, for shift-click ranges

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
    storeSelection.clear();
    storeAnchor = null;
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
  for (const id of [...storeSelection]) if (!all.some((m) => m.id === id)) storeSelection.delete(id); // gone since
  shownStores = all.filter(matches);
  const list = $("stores");
  list.replaceChildren();
  $("stores-head").hidden = !shownStores.length;
  if (!shownStores.length) {
    list.append(el("li", { className: "empty", textContent: all.length ? "No stores match." : "No stores yet." }));
  }
  shownStores.forEach((m, index) => list.append(storeRow(m, index)));
  syncStoreSelection();
  refreshOpenStore();
}

function storeRow(m, index) {
  const check = el("input", { type: "checkbox", className: "store-check" });
  check.setAttribute("aria-label", "Select " + m.store_name);
  check.addEventListener("click", (e) => { e.stopPropagation(); selectStores(index, check.checked, e.shiftKey); });
  const name = el("button", { type: "button", className: "store-name", textContent: m.store_name, title: "Edit " + m.store_name });
  name.addEventListener("click", (e) => { e.stopPropagation(); openStore(m.id); });
  const who = el("div", { className: "who" }, name, el("div", { className: "meta", textContent: m.email }));
  const picker = m.disabled ? null : tvPicker(m);
  const actions = el("div", { className: "actions" },
    picker,
    picker ? button("New code", "primary", async () => {
      showIssued(await call("new_code", { merchant_id: m.id, tv: tvKey(picker.value), brand: picker.value }));
    }) : "",
    button(m.disabled ? "Switch on" : "Switch off", m.disabled ? "" : "plain", async () => {
      if (!m.disabled && !(await confirmSwitchOff([m]))) return false;
      await call("set_merchant", { merchant_id: m.id, disabled: !m.disabled });
    }));
  const li = el("li", { className: "store-row" + (m.disabled ? " is-off" : "") }, check, el("div", { className: "store" }, who, actions));
  li.dataset.id = m.id;
  li.addEventListener("click", (e) => {
    if (e.target.closest("button, select, input, a")) return;
    if (e.shiftKey || e.metaKey || e.ctrlKey) { selectStores(index, !storeSelection.has(m.id), e.shiftKey); return; }
    openStore(m.id);
  });
  return li;
}

/** The TV for a store's next code, preselected to the one picked last time. */
function tvPicker(m) {
  const s = el("select", { title: "TV for the next code" });
  tvOptions(s);
  s.value = storeBrand(m);
  return s;
}

/** A button that runs an action, then redraws the list (an action that returns false changed nothing). */
function button(label, className, action) {
  const b = el("button", { type: "button", className, textContent: label });
  b.addEventListener("click", async (e) => {
    e.stopPropagation();
    b.disabled = true;
    try { if (await action() !== false) render(await call("list")); }
    catch (err) { failed(err, (msg) => toast(msg)); }
    finally { b.disabled = false; }
  });
  return b;
}

function confirmSwitchOff(stores) {
  return ask({
    title: stores.length === 1 ? `Switch off ${stores[0].store_name}?` : `Switch off ${fmt(stores.length)} stores?`,
    message: "Their TVs stop showing demos and unused activation codes are cancelled. You can switch them back on.",
    ok: "Switch off", destructive: true,
  });
}

// Keep the store list (and Online / Offline) current while it is on screen.
setInterval(() => {
  if (!$("shell").hidden && view === "merchants" && document.visibilityState === "visible") call("list").then(render).catch(() => {});
}, 60_000);

// ---------- merchants: selecting stores ----------
function selectStores(index, on, range) {
  const from = range && storeAnchor != null ? Math.min(storeAnchor, index) : index;
  const to = range && storeAnchor != null ? Math.max(storeAnchor, index) : index;
  for (const m of shownStores.slice(from, to + 1)) on ? storeSelection.add(m.id) : storeSelection.delete(m.id);
  storeAnchor = index;
  syncStoreSelection();
}

$("m-all").addEventListener("click", () => {
  const on = $("m-all").checked;
  for (const m of shownStores) on ? storeSelection.add(m.id) : storeSelection.delete(m.id);
  syncStoreSelection();
});

function syncStoreSelection() {
  for (const li of $("stores").children) {
    if (!li.dataset.id) continue;
    const on = storeSelection.has(li.dataset.id);
    li.classList.toggle("is-selected", on);
    li.querySelector(".store-check").checked = on;
  }
  const onScreen = shownStores.filter((m) => storeSelection.has(m.id)).length;
  $("m-all").checked = shownStores.length > 0 && onScreen === shownStores.length;
  $("m-all").indeterminate = onScreen > 0 && onScreen < shownStores.length;
  const show = storeSelection.size > 0 && view === "merchants" && !$("shell").hidden;
  $("m-selbar").hidden = !show;
  if (show) $("m-sel-count").textContent = `${fmt(storeSelection.size)} selected`;
  document.body.classList.toggle("has-selbar", show || !$("selbar").hidden);
}

function hideStoreSelbar() {
  $("m-selbar").hidden = true;
  document.body.classList.toggle("has-selbar", !$("selbar").hidden);
}

const selectedStores = () => (lastData.merchants || []).filter((m) => storeSelection.has(m.id));

/** Runs one action over the selected stores, 100 at a time, then redraws. */
async function bulkStores(btn, run, done) {
  const stores = selectedStores();
  if (!stores.length) return;
  btn.disabled = true;
  try {
    const ids = stores.map((m) => m.id);
    for (let i = 0; i < ids.length; i += 100) await run(ids.slice(i, i + 100));
    render(await call("list"));
    toast(done(stores));
  } catch (e) {
    failed(e, (msg) => toast(msg));
  } finally { btn.disabled = false; }
}

$("m-sel-off").addEventListener("click", async () => {
  if (!(await confirmSwitchOff(selectedStores()))) return;
  bulkStores($("m-sel-off"), (ids) => call("set_merchant", { merchant_ids: ids, disabled: true }),
    (s) => `Switched off ${plural(s.length, "store", "stores")}`);
});
$("m-sel-on").addEventListener("click", () => {
  bulkStores($("m-sel-on"), (ids) => call("set_merchant", { merchant_ids: ids, disabled: false }),
    (s) => `Switched on ${plural(s.length, "store", "stores")}`);
});
$("m-sel-delete").addEventListener("click", async () => {
  const stores = selectedStores();
  if (!stores.length || !(await confirmDelete(stores))) return;
  bulkStores($("m-sel-delete"), (ids) => call("delete_merchants", { ids }), (s) => `Deleted ${plural(s.length, "store", "stores")}`)
    .then(() => { storeSelection.clear(); syncStoreSelection(); });
});
$("m-sel-clear").addEventListener("click", () => { storeSelection.clear(); storeAnchor = null; syncStoreSelection(); });

function confirmDelete(stores) {
  return ask({
    title: stores.length === 1 ? `Delete ${stores[0].store_name}?` : `Delete ${fmt(stores.length)} stores?`,
    message: "Their TVs stop working and their activation codes are cancelled. This can't be undone.",
    ok: "Delete", destructive: true,
  });
}

// ---------- the store editor ----------
const storeSheet = $("m-sheet");
const storeForm = $("m-form");
let storeEditing = null; // the id of the store in the sheet
let storeInitial = {};
let storeLastFocus = null;

const storeById = (id) => (lastData.merchants || []).find((m) => m.id === id);
const storeValues = () => ({ store: $("m-name").value, email: $("m-email").value, brand: $("m-tv").value });
const storeDirty = () => Boolean(storeEditing) && JSON.stringify(storeValues()) !== JSON.stringify(storeInitial);

function openStore(id) {
  const m = storeById(id);
  if (!m) return;
  storeEditing = id;
  if (!storeSheet.open) { storeLastFocus = document.activeElement; storeSheet.showModal(); }
  $("m-scroll").scrollTop = 0;
  $("m-error").textContent = "";
  $("m-issued").hidden = true;
  $("m-name").value = m.store_name;
  $("m-email").value = m.email;
  $("m-tv").value = storeBrand(m);
  storeInitial = storeValues();
  renderStoreLive(m);
}

/** The parts of the sheet that follow the server: header, TVs, the on/off button. Typed fields are left alone. */
function renderStoreLive(m) {
  const initials = m.store_name.replace(/[^\p{L}\p{N}\s]/gu, " ").trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
  $("m-hero").replaceChildren(el("div", { className: "hero" },
    el("span", { className: "thumb" }, el("span", { className: "mono", textContent: initials || "?" })),
    el("div", {},
      el("h3", { className: "hero-title", textContent: m.store_name }),
      el("div", { className: "hero-meta", textContent: [m.email, m.created_at ? "added " + day(m.created_at) : "", m.disabled ? "switched off" : ""]
        .filter(Boolean).join(" · ") }))));
  const tvs = m.pf_devices || [];
  $("m-tvs").replaceChildren(...(tvs.length ? tvs.map((d) => {
    const flip = el("button", { type: "button", className: "btn small " + (d.disabled ? "primary" : "plain"), textContent: d.disabled ? "Switch on" : "Switch off" });
    flip.addEventListener("click", () => storeAction(flip, () => call("set_device", { device_id: d.id, disabled: !d.disabled })));
    return el("div", { className: "row tv-row" },
      el("div", { className: "tv-text" },
        el("span", { className: "tv-name", textContent: d.label || d.platform || "TV" }),
        el("span", { className: "tv-seen", textContent: lastSeen(d) + (d.activated_at ? " · activated " + day(d.activated_at) : "") })),
      flip);
  }) : [el("div", { className: "row" }, el("span", { className: "row-text", textContent: "No TVs activated yet. Send a code below." }))]));
  $("m-toggle").textContent = m.disabled ? "Switch on store" : "Switch off store";
  $("m-toggle").classList.toggle("primary", m.disabled);
  $("m-code").disabled = m.disabled;
}

function refreshOpenStore() {
  if (!storeEditing || !storeSheet.open) return;
  const m = storeById(storeEditing);
  if (m) renderStoreLive(m);
}

/** Runs one of the sheet's instant actions, then reloads the list (which redraws the sheet). */
async function storeAction(btn, run) {
  btn.disabled = true;
  $("m-error").textContent = "";
  try {
    const result = await run();
    if (result !== false) render(await call("list"));
    return result;
  } catch (e) {
    failed(e, (msg) => { $("m-error").textContent = msg; });
  } finally { btn.disabled = false; }
}

storeForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!storeEditing) return;
  if (!storeDirty()) { closeStore(true); return; }
  const v = storeValues();
  $("m-save").disabled = true;
  $("m-error").textContent = "";
  try {
    const r = await call("edit_merchant", { merchant_id: storeEditing, store: v.store, email: v.email, tv: tvKey(v.brand), brand: v.brand });
    closeStore(true);
    render(await call("list"));
    toast(`Saved ${r.merchant.store_name}`);
  } catch (err) {
    failed(err, (msg) => { $("m-error").textContent = msg; $("m-scroll").scrollTop = 0; });
  } finally { $("m-save").disabled = false; }
});

$("m-code").addEventListener("click", () => storeAction($("m-code"), async () => {
  const brand = $("m-tv").value;
  const r = await call("new_code", { merchant_id: storeEditing, tv: tvKey(brand), brand });
  const box = $("m-issued");
  box.replaceChildren(
    el("p", { className: "issued-for", textContent: r.emailed ? `Emailed to ${r.merchant.email}` : "Not emailed" }),
    el("p", { className: "code", textContent: r.code.slice(0, 3) + " " + r.code.slice(3) }),
    el("p", { className: "note", textContent: "Expires " + day(r.expires_at) }),
    r.emailed ? "" : el("p", { className: "error", textContent: r.email_error }));
  box.hidden = false;
}));

$("m-toggle").addEventListener("click", async () => {
  const m = storeById(storeEditing);
  if (!m) return;
  if (!m.disabled && !(await confirmSwitchOff([m]))) return;
  storeAction($("m-toggle"), () => call("set_merchant", { merchant_id: m.id, disabled: !m.disabled }));
});

$("m-delete").addEventListener("click", async () => {
  const m = storeById(storeEditing);
  if (!m || !(await confirmDelete([m]))) return;
  const done = await storeAction($("m-delete"), async () => { await call("delete_merchants", { ids: [m.id] }); return true; });
  if (done) {
    storeSelection.delete(m.id);
    closeStore(true);
    toast(`Deleted ${m.store_name}`);
  }
});

$("m-cancel").addEventListener("click", () => closeStore());
storeSheet.addEventListener("cancel", (e) => { e.preventDefault(); closeStore(); }); // Escape
storeSheet.addEventListener("click", (e) => { if (e.target === storeSheet) closeStore(); }); // the dimmed page around it

/** Closes the store sheet, asking first if typed changes would be lost (unless force). */
async function closeStore(force = false) {
  if (!storeSheet.open) return;
  if (!force && storeDirty()) {
    const discard = await ask({ title: "Discard your changes?", message: "The changes you made to this store will be lost.",
      ok: "Discard", cancel: "Keep editing", destructive: true });
    if (!discard) return;
  }
  const done = () => {
    storeSheet.classList.remove("is-closing");
    if (storeSheet.open) storeSheet.close();
    storeEditing = null;
    if (storeLastFocus && document.contains(storeLastFocus)) storeLastFocus.focus();
  };
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return done();
  storeSheet.classList.add("is-closing");
  setTimeout(done, 180);
}
