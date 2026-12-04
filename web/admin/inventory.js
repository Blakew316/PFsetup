// PF Fireworks admin page, part 3 of 4: Inventory. Every product of the master file as a table, Clover-style:
// search, filter, sort, page, select rows and delete them (with Undo), and export to CSV.
"use strict";

// ---------- inventory: list state ----------
const SORTS = { brand: "asc", name: "asc", recent: "desc", price: "desc", cost: "desc" }; // each order's natural direction
const HAS = ["", "video", "no_video", "barcode", "no_barcode", "cost", "no_cost", "price", "no_price", "edited", "added"];
const DEFAULTS = { q: "", market: "", type: "", has: "", sort: "name", dir: "asc", per: 50, page: 0 };

// The words in the box, as the search sends them: a space typed between or after words changes nothing,
// so it must not reload the list (that reload made the table flash on every space).
const typedQuery = () => $("iq").value.replace(/\s+/g, " ").trim().slice(0, 80);

let inv = restoreInventory();
let items = [];          // the page on screen
let total = 0;           // how many items match (approximate when large)
let approx = false;
let listLoaded = false;
let listSeq = 0;         // only the newest list request may draw
// Pages already fetched, oldest first: backspacing in the search, or going back a page, draws them at once.
// Forgotten after a minute, and whenever an item is saved, deleted or restored (admin.js sends pf:inventory-changed).
const pageCache = new Map();
const PAGE_TTL = 60_000, PAGE_MAX = 60;
let listAbort = null;    // the list request in flight; a newer one cancels it
document.addEventListener("pf:inventory-changed", () => pageCache.clear());
let stats = null;        // totals for the tiles, markets and types
let statsLoading = null;
let statsFailed = false;
const selected = new Map(); // id -> name, kept across pages until the search or filters change
let anchorIndex = null;     // last row clicked, for shift-click ranges

function restoreInventory() {
  const s = { ...DEFAULTS, ...(store.get(INVENTORY_KEY) || {}) };
  if (!SORTS[s.sort]) s.sort = "name";
  if (s.dir !== "asc" && s.dir !== "desc") s.dir = SORTS[s.sort];
  if (!HAS.includes(s.has)) s.has = "";
  if (![25, 50, 100].includes(Number(s.per))) s.per = 50;
  s.page = Math.max(0, Math.floor(Number(s.page)) || 0);
  for (const k of ["q", "market", "type"]) s[k] = String(s[k] || "").slice(0, 80);
  s.q = s.q.replace(/\s+/g, " ").trim();
  return s;
}
const saveInventory = () => store.set(INVENTORY_KEY, inv);
const filtered = () => Boolean(inv.q || inv.market || inv.type || inv.has);
const listParams = () => ({ q: inv.q, market: inv.market, type: inv.type, has: inv.has, sort: inv.sort, dir: inv.dir });

function resetInventory() {
  items = []; total = 0; listLoaded = false; stats = null; statsLoading = null; statsFailed = false; listSeq++;
  pageCache.clear(); listAbort?.abort(); listAbort = null;
  selected.clear();
  $("inv-body").replaceChildren();
}

/** Puts the state into the toolbar controls (after a restore or a change made elsewhere). */
function syncControls() {
  // Only rewrite the box when the search changed elsewhere (restore, Clear), never while someone types in it:
  // writing the trimmed query back deletes the space they just typed and moves the cursor.
  if (typedQuery() !== inv.q && document.activeElement !== $("iq")) $("iq").value = inv.q;
  $("iq-x").hidden = !$("iq").value;
  setSelect($("if-market"), inv.market);
  setSelect($("if-type"), inv.type);
  $("if-has").value = inv.has;
  $("if-sort").value = `${inv.sort}:${inv.dir}`;
  if ($("if-sort").selectedIndex < 0) $("if-sort").value = "name:asc";
  $("inv-per").value = String(inv.per);
  for (const id of ["if-market", "if-type", "if-has"]) $(id).classList.toggle("active", Boolean($(id).value));
  $("if-clear").hidden = !filtered();
  for (const th of document.querySelectorAll(".inv-table th[data-sort]")) {
    if (th.dataset.sort === inv.sort) th.setAttribute("aria-sort", inv.dir === "asc" ? "ascending" : "descending");
    else th.removeAttribute("aria-sort");
    const use = th.querySelector("use");
    use.setAttribute("href", th.dataset.sort === inv.sort ? (inv.dir === "asc" ? "#i-up" : "#i-down") : "#i-updown");
  }
  renderKpis();
}

/** Selects a value in a pop-up, adding it as an option first if the list doesn't have it (yet). */
function setSelect(select, value) {
  if (value && ![...select.options].some((o) => o.value === value)) select.append(el("option", { value, textContent: value }));
  select.value = value;
}

function fillOptions(select, values, allLabel) {
  const current = select.value;
  select.replaceChildren(el("option", { value: "", textContent: allLabel }), ...values.map((v) => el("option", { value: v, textContent: v })));
  setSelect(select, current);
}

/** Changes the search, a filter, the order or the page size, and loads page 1. */
function setList(changes, { keepSelection = false } = {}) {
  Object.assign(inv, changes, { page: 0 });
  if (!keepSelection) { selected.clear(); anchorIndex = null; }
  syncControls();
  loadList();
}

function showInventory() {
  syncControls();
  if (!listLoaded) loadList();
  if (!stats && !statsLoading) loadStats();
  measureBar();
  syncSelection();
}

// ---------- inventory: totals ----------
const KPIS = [
  { key: "items", label: "Items", icon: "box", has: "" },
  { key: "with_video", label: "Demo videos", icon: "film", has: "video" },
  { key: "with_barcode", label: "UPC codes", icon: "barcode", has: "barcode" },
  { key: "with_cost", label: "Your cost", icon: "dollar", has: "cost" },
  { key: "with_price", label: "Shelf prices", icon: "tag", has: "price" },
];

async function loadStats() {
  const mine = statsLoading = call("inventory_stats");
  try {
    const s = await mine;
    if (statsLoading !== mine) return;
    stats = s;
    statsFailed = false;
  } catch (e) {
    if (statsLoading !== mine) return;
    statsLoading = null;
    if (e.status === 401 || e.status === 403) return failed(e, () => {});
    statsFailed = !stats;
  }
  statsLoading = null;
  renderStats();
}

function renderStats() {
  const s = stats;
  $("sub-inventory").textContent = s ? fmt(s.items) : "";
  $("inv-sub").textContent = s ? `${plural(s.items, "item", "items")} · ${plural(s.brands, "brand", "brands")}` : "";
  if (s) {
    fillOptions($("if-market"), s.markets || [], "All markets");
    fillOptions($("if-type"), s.types || [], "All types");
    syncControls(); // also draws the tiles
  } else renderKpis();
  if (listLoaded && s && !filtered()) { total = s.items; renderPager(); }
}

/** The five tiles: each shows how many items have something; a tap shows just those items. */
function renderKpis() {
  const s = stats;
  $("kpis").replaceChildren(...KPIS.map((k) => {
    const value = s ? Number(s[k.key] || 0) : 0;
    const share = s && s.items ? Math.round((value / s.items) * 100) : 0;
    const tile = el("button", { type: "button", className: `kpi glass${s || statsFailed ? "" : " is-loading"}` },
      el("span", { className: "kpi-top" }, icon(k.icon), el("span", { className: "kpi-label", textContent: k.label })),
      el("span", { className: "kpi-value", textContent: s ? fmt(value) : statsFailed ? "—" : "0" }),
      k.has
        ? el("span", { className: "kpi-foot" }, meter(share), el("span", { textContent: s ? `${share}%` : "" }))
        : el("span", { className: "kpi-foot", textContent: s ? plural(s.brands, "brand", "brands") : "" }));
    if (k.has) tile.setAttribute("aria-pressed", String(inv.has === k.has));
    tile.title = k.has ? `Show items with ${k.label.toLowerCase()}` : "Show every item";
    tile.addEventListener("click", () => setList({ has: inv.has === k.has ? "" : k.has }));
    return tile;
  }));
}

function meter(share) {
  const bar = el("i");
  bar.style.setProperty("--p", share + "%");
  return el("span", { className: "meter" }, bar);
}

// ---------- inventory: the table ----------
async function loadList() {
  const seq = ++listSeq;
  const card = $("inv-card");
  card.setAttribute("aria-busy", "true");
  if (!listLoaded) skeleton();
  saveInventory();
  const params = { ...listParams(), per: inv.per, page: inv.page };
  const key = JSON.stringify(params);
  listAbort?.abort();
  listAbort = null;
  try {
    let r = pageCache.get(key);
    if (r && Date.now() - r.at < PAGE_TTL) r = r.data;
    else {
      const abort = listAbort = new AbortController();
      r = await call("inventory_list", params, false, abort.signal);
      if (listAbort === abort) listAbort = null;
      pageCache.delete(key);
      pageCache.set(key, { data: r, at: Date.now() });
      while (pageCache.size > PAGE_MAX) pageCache.delete(pageCache.keys().next().value);
    }
    if (seq !== listSeq) return;
    items = r.items || [];
    total = Number(r.total) || 0;
    // Unfiltered, the cached totals are exact; a long filtered list's count is the database's estimate.
    if (!filtered() && stats) total = stats.items;
    approx = filtered() && total > 1000;
    listLoaded = true;
    if (!items.length && inv.page > 0) { // past the end (after deleting the last items of a page): step back
      inv.page = Math.max(0, Math.min(inv.page - 1, Math.ceil(total / inv.per) - 1));
      return loadList();
    }
    renderRows();
  } catch (e) {
    if (seq !== listSeq || e.name === "AbortError") return;
    if (e.status === 401 || e.status === 403) return failed(e, () => {});
    listLoaded = false;
    messageRow("Couldn't load the inventory", e.message, "Try again", () => loadList());
  } finally {
    if (seq === listSeq) card.removeAttribute("aria-busy");
  }
}

function skeleton() {
  const rows = Array.from({ length: 8 }, () => el("tr", { className: "is-skeleton" },
    el("td", { className: "c-check" }),
    el("td", { className: "c-item" }, el("div", { className: "item-cell" }, el("span", { className: "sk box" }),
      el("div", { className: "item-text" }, el("span", { className: "sk w80" }), el("span", { className: "sk w40" })))),
    el("td", { className: "c-type" }, el("span", { className: "sk w60" })),
    el("td", { className: "c-sku" }, el("span", { className: "sk w60" })),
    el("td", { className: "c-upc" }, el("span", { className: "sk w80" })),
    el("td", { className: "c-num" }, el("span", { className: "sk w60" })),
    el("td", { className: "c-num" }, el("span", { className: "sk w60" })),
    el("td", { className: "c-video" })));
  $("inv-body").replaceChildren(...rows);
  $("inv-range").textContent = "Loading…";
}

function messageRow(title, text, actionLabel, action) {
  const box = el("div", { className: "message" }, icon("box"), el("b", { textContent: title }), el("p", { textContent: text }));
  if (actionLabel) {
    const b = el("button", { type: "button", className: "btn glass", textContent: actionLabel });
    b.addEventListener("click", action);
    box.append(b);
  }
  $("inv-body").replaceChildren(el("tr", { className: "is-message" }, el("td", { colSpan: 8 }, box)));
  renderPager();
}

function renderRows() {
  if (!items.length) {
    if (filtered()) messageRow("No items match", "Try another search, or clear the filters to see every item.", "Clear search and filters", clearFilters);
    else messageRow("No items yet", "Add your first item, or import the master file.", "Add item", openNew);
  } else {
    $("inv-body").replaceChildren(...items.map(itemRow));
    renderPager();
  }
  syncSelection();
}

function itemRow(it, index) {
  const tr = el("tr");
  tr.dataset.id = it.id;
  const name = shown(it.name);
  const check = el("input", { type: "checkbox" });
  check.setAttribute("aria-label", "Select " + name);
  check.addEventListener("click", (e) => { e.stopPropagation(); select(index, check.checked, e.shiftKey); });
  const open = el("button", { type: "button", className: "item-name", textContent: name, title: name });
  open.addEventListener("click", (e) => { e.stopPropagation(); openItem(it); });
  const codes = [it.item_number && "SKU " + it.item_number, it.barcode && "UPC " + it.barcode].filter(Boolean).join(" · ");
  const about = [it.brand, it.shots ? `${it.shots} shots` : ""].filter(Boolean).join(" · ");
  const meta = el("span", { className: "item-meta" },
    el("span", { className: "brand-name", textContent: about || "No brand" }),
    ...badges(it),
    it.demo_video ? el("span", { className: "vid", title: "Has a demo video" }, icon("play")) : "");
  tr.append(
    el("td", { className: "c-check" }, check),
    el("td", { className: "c-item" }, el("div", { className: "item-cell" }, thumb(it),
      el("div", { className: "item-text" }, open, meta, el("span", { className: "item-codes", textContent: codes || "No SKU or UPC yet" })))),
    el("td", { className: "c-type", textContent: it.type || "—", title: it.type || "" }),
    codeCell("c-sku", it.item_number),
    codeCell("c-upc", it.barcode),
    moneyCell("is-price", it.shelf_median),
    moneyCell("is-cost", it.your_cost_case, true),
    el("td", { className: "c-video" }, it.demo_video && safeLink(it.demo_video) ? playLink(it) : el("span", { className: "none", textContent: "—" })));
  tr.addEventListener("click", (e) => {
    if (e.target.closest("a, input, button")) return;
    if (e.shiftKey || e.metaKey || e.ctrlKey) { select(index, !selected.has(it.id), e.shiftKey); return; }
    openItem(it);
  });
  return tr;
}

function badges(it) {
  const out = [];
  if (it.origin === "admin") out.push(el("span", { className: "badge is-added", textContent: "Added" }));
  else if (it.edited_at) out.push(el("span", { className: "badge is-edited", textContent: "Edited" }));
  if (it.market && it.market !== "US consumer (1.4G)") out.push(el("span", { className: "badge is-market", textContent: shortMarket(it.market) }));
  return out;
}
const shortMarket = (m) => ({ "Professional (1.3G)": "1.3G", "European": "EU", "Show-design effects": "Show" }[m] || m);

function codeCell(cls, value) {
  return el("td", { className: cls, title: value || "" }, value ? value : el("span", { className: "none", textContent: "—" }));
}

function moneyCell(cls, value, perCase = false) {
  if (value == null || value === "") return el("td", { className: "c-num " + cls }, el("span", { className: "none", textContent: "—" }));
  return el("td", { className: "c-num " + cls }, usd.format(Number(value)), perCase ? el("span", { className: "per-case", textContent: "/cs" }) : "");
}

function playLink(it) {
  const a = el("a", { className: "play", href: safeLink(it.demo_video), target: "_blank", rel: "noopener noreferrer", title: "Watch the demo" }, icon("play"));
  a.setAttribute("aria-label", "Watch the demo of " + shown(it.name));
  a.addEventListener("click", (e) => e.stopPropagation());
  return a;
}

/** A name as shown: spreadsheet line-break codes and runs of spaces removed (the editor keeps the raw text). */
const shown = (name) => String(name || "").replace(/_x000D_/gi, " ").replace(/\s+/g, " ").trim() || "Untitled";

const safeLink = (url) => (/^https?:\/\//i.test(String(url || "").trim()) ? String(url).trim() : "");

/** The YouTube video id of a link, or "". */
function youTubeId(url) {
  const m = String(url || "").match(/(?:youtube\.com\/(?:watch\?(?:[^#]*&)?v=|shorts\/|embed\/|live\/)|youtu\.be\/)([\w-]{11})/);
  return m ? m[1] : "";
}

/** The item's picture: its product photo, else its demo video's frame, else a monogram in a colour from the brand. */
function thumb(it, { isNew = false } = {}) {
  const t = el("span", { className: "thumb" + (isNew ? " is-new" : "") });
  if (isNew) { t.append(icon("box")); return t; }
  t.append(el("span", { className: "mono", textContent: initials(it) }));
  const photo = /^https:\/\//i.test(String(it.image || "")) ? String(it.image) : "";
  const video = youTubeId(it.demo_video);
  const src = photo || (video ? `https://i.ytimg.com/vi/${video}/mqdefault.jpg` : "");
  if (src) {
    if (!photo) t.classList.add("is-video");
    const img = el("img", { alt: "", loading: "lazy", decoding: "async", referrerPolicy: "no-referrer" });
    img.addEventListener("load", () => t.classList.add("has-img"));
    img.addEventListener("error", () => img.remove());
    img.src = src;
    t.append(img);
  }
  return t;
}

function initials(it) {
  const words = String(it.brand || it.name || "?").replace(/[^\p{L}\p{N}\s]/gu, " ").trim().split(/\s+/).filter(Boolean);
  return ((words[0] || "?")[0] + (words[1] ? words[1][0] : "")).toUpperCase();
}

function renderPager() {
  const from = items.length ? inv.page * inv.per + 1 : 0;
  const to = inv.page * inv.per + items.length;
  const count = `${approx ? "about " : ""}${fmt(Math.max(total, to))}`;
  $("inv-range").textContent = items.length ? `${fmt(from)}–${fmt(to)} of ${count}` : listLoaded ? "No items" : "";
  $("inv-prev").disabled = inv.page === 0;
  $("inv-next").disabled = items.length < inv.per || (!approx && to >= total);
}

function goToPage(page) {
  inv.page = Math.max(0, page);
  loadList();
  const top = $("inv-card").getBoundingClientRect().top + window.scrollY - $("inv-bar").offsetHeight - 24;
  if (window.scrollY > top) window.scrollTo({ top });
}
$("inv-prev").addEventListener("click", () => goToPage(inv.page - 1));
$("inv-next").addEventListener("click", () => goToPage(inv.page + 1));

// ---------- inventory: search, filters, order ----------
let searchTimer = 0;
$("iq").addEventListener("input", () => {
  $("iq-x").hidden = !$("iq").value;
  clearTimeout(searchTimer);
  if (typedQuery() === inv.q) return;
  searchTimer = setTimeout(() => { if (typedQuery() !== inv.q) setList({ q: typedQuery() }); }, 150);
});
$("iq").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); clearTimeout(searchTimer); if (typedQuery() !== inv.q) setList({ q: typedQuery() }); }
  if (e.key === "Escape" && $("iq").value) { e.preventDefault(); $("iq").value = ""; setList({ q: "" }); }
});
// The X in the box: empties it and shows every item again, whatever the browser does with its own clear button.
$("iq-x").addEventListener("click", () => {
  clearTimeout(searchTimer);
  $("iq").value = "";
  $("iq-x").hidden = true;
  setList({ q: "" });
  $("iq").focus();
});
$("if-market").addEventListener("change", () => setList({ market: $("if-market").value }));
$("if-type").addEventListener("change", () => setList({ type: $("if-type").value }));
$("if-has").addEventListener("change", () => setList({ has: $("if-has").value }));
$("if-sort").addEventListener("change", () => {
  const [sort, dir] = $("if-sort").value.split(":");
  setList({ sort, dir }, { keepSelection: true });
});
$("inv-per").addEventListener("change", () => setList({ per: Number($("inv-per").value) }, { keepSelection: true }));
$("if-clear").addEventListener("click", clearFilters);
function clearFilters() { setList({ q: "", market: "", type: "", has: "" }); }

// Column headers sort like Clover's: tap again to flip the direction.
for (const th of document.querySelectorAll(".inv-table th[data-sort]")) {
  th.querySelector("button").addEventListener("click", () => {
    const sort = th.dataset.sort;
    setList({ sort, dir: inv.sort === sort ? (inv.dir === "asc" ? "desc" : "asc") : SORTS[sort] }, { keepSelection: true });
  });
}

// "/" jumps to the search field, as in most dashboards.
document.addEventListener("keydown", (e) => {
  if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey || view !== "inventory" || $("shell").hidden) return;
  if (e.target.closest("input, textarea, select, [contenteditable]") || $("sheet").open || $("alert").open) return;
  e.preventDefault();
  $("iq").focus();
});

// The column titles stay just under the floating toolbar, however tall it wraps.
function measureBar() {
  document.documentElement.style.setProperty("--bar-h", $("inv-bar").offsetHeight + "px");
}
if ("ResizeObserver" in window) new ResizeObserver(measureBar).observe($("inv-bar"));

// ---------- inventory: selecting rows ----------
function select(index, on, range) {
  const from = range && anchorIndex != null ? Math.min(anchorIndex, index) : index;
  const to = range && anchorIndex != null ? Math.max(anchorIndex, index) : index;
  for (const it of items.slice(from, to + 1)) on ? selected.set(it.id, shown(it.name)) : selected.delete(it.id);
  anchorIndex = index;
  syncSelection();
}

$("inv-all").addEventListener("click", () => {
  const on = $("inv-all").checked;
  for (const it of items) on ? selected.set(it.id, shown(it.name)) : selected.delete(it.id);
  syncSelection();
});

function syncSelection() {
  for (const tr of $("inv-body").rows) {
    if (!tr.dataset.id) continue;
    const on = selected.has(tr.dataset.id);
    tr.classList.toggle("is-selected", on);
    tr.querySelector("input[type=checkbox]").checked = on;
  }
  const onPage = items.filter((it) => selected.has(it.id)).length;
  $("inv-all").checked = items.length > 0 && onPage === items.length;
  $("inv-all").indeterminate = onPage > 0 && onPage < items.length;
  if (selected.size && view === "inventory" && !$("shell").hidden) {
    $("sel-count").textContent = `${fmt(selected.size)} selected`;
    $("selbar").hidden = false;
    document.body.classList.add("has-selbar");
  } else hideSelbar();
}

function hideSelbar() {
  $("selbar").hidden = true;
  document.body.classList.toggle("has-selbar", !$("m-selbar").hidden);
}

$("sel-clear").addEventListener("click", () => { selected.clear(); anchorIndex = null; syncSelection(); });
$("sel-delete").addEventListener("click", async () => {
  const ids = [...selected.keys()];
  const only = ids.length === 1 ? selected.get(ids[0]) : "";
  const ok = await ask({
    title: only ? `Delete “${only}”?` : `Delete ${fmt(ids.length)} items?`,
    message: "They leave the inventory and stay out when the master file is imported again. You can undo this right after.",
    ok: "Delete", destructive: true,
  });
  if (ok) removeItems(ids, only);
});

/** Deletes items (100 per request), then offers Undo. */
async function removeItems(ids, name = "") {
  const btn = $("sel-delete");
  btn.disabled = true;
  try {
    let count = 0;
    for (let i = 0; i < ids.length; i += 100) count += (await call("inventory_delete", { ids: ids.slice(i, i + 100) })).count || 0;
    for (const id of ids) selected.delete(id);
    anchorIndex = null;
    await loadList();
    loadStats();
    toast(name ? `Deleted “${name}”` : `Deleted ${plural(count, "item", "items")}`, "Undo", async () => {
      for (let i = 0; i < ids.length; i += 100) await call("inventory_restore", { ids: ids.slice(i, i + 100) });
      await loadList();
      loadStats();
      toast(ids.length === 1 ? "Item restored" : `${plural(ids.length, "item", "items")} restored`);
    });
  } catch (e) {
    failed(e, (msg) => toast("Couldn't delete: " + msg));
  } finally { btn.disabled = false; }
}

// ---------- inventory: export ----------
const EXPORT_COLUMNS = [
  ["brand", "Brand"], ["name", "Name"], ["market", "Market"], ["type", "Type"], ["category", "Category"],
  ["item_number", "SKU (item #)"], ["barcode", "UPC"], ["more_barcodes", "Other UPCs"], ["store_skus", "Store SKUs"],
  ["shots", "Shots"], ["duration", "Duration"], ["effects", "Effects"], ["case_pack", "Case pack"], ["units_per_case", "Units per case"],
  ["your_cost_case", "Your cost / case"], ["terms", "Terms"], ["price_list", "Price list"],
  ["wholesale_case", "Wholesale case"], ["wholesale_seller", "Wholesale seller"],
  ["shelf_low", "Shelf price (low)"], ["shelf_median", "Shelf price"], ["shelf_high", "Shelf price (high)"],
  ["demo_video", "Demo video"], ["more_videos", "More videos"], ["product_page", "Product page"], ["image", "Picture"],
  ["stores_selling", "Stores selling"], ["description", "Description"], ["origin", "Source"], ["edited_at", "Edited"],
];
const EXPORT_MAX = 20;

/** A CSV cell. Text that a spreadsheet would run as a formula (=, +, -, @) gets a leading apostrophe. */
function csvCell(v) {
  if (v == null) return "";
  if (typeof v === "number") return String(v);
  let s = String(v);
  if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
  return /[",\r\n]/.test(s) || s !== s.trim() ? `"${s.replace(/"/g, '""')}"` : s;
}

$("inv-export").addEventListener("click", async () => {
  if (total > EXPORT_MAX * 1000) {
    const ok = await ask({
      title: `Export the first ${fmt(EXPORT_MAX * 1000)} items?`,
      message: `This list has ${approx ? "about " : ""}${fmt(total)} items. Narrow it with search or filters to export the rest.`,
      ok: "Export",
    });
    if (!ok) return;
  }
  const btn = $("inv-export");
  btn.disabled = true;
  const rows = [];
  try {
    for (let page = 0; page < EXPORT_MAX; page++) {
      toast(`Exporting… ${fmt(rows.length)} items so far`, null, null, 120_000);
      const r = await call("inventory_list", { ...listParams(), export: true, page });
      rows.push(...(r.items || []));
      if (!r.items || r.items.length < 1000) break;
    }
    const lines = [EXPORT_COLUMNS.map(([, title]) => csvCell(title)).join(",")];
    for (const r of rows) {
      lines.push(EXPORT_COLUMNS.map(([k]) => csvCell(k === "origin" ? (r.origin === "admin" ? "Added by you" : "Master file") : r[k])).join(","));
    }
    download("﻿" + lines.join("\r\n"), `pf-inventory-${new Date().toISOString().slice(0, 10)}.csv`);
    toast(`Exported ${plural(rows.length, "item", "items")}`);
  } catch (e) {
    failed(e, (msg) => toast("Export failed: " + msg));
  } finally { btn.disabled = false; }
});

function download(text, name) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  const a = el("a", { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
