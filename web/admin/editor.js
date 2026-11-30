// PF Fireworks admin page, part 4 of 4: the item editor (add or edit an item in a sheet), then the start.
"use strict";

// ---------- the item editor ----------
const MARKETS = ["US consumer (1.4G)", "Professional (1.3G)", "European", "Show-design effects"];
const SECTIONS = [
  { title: "Product", fields: [
    { k: "name", label: "Name", required: true },
    { k: "brand", label: "Brand" },
    { k: "market", label: "Market", kind: "market" },
    { k: "type", label: "Type", kind: "type" },
    { k: "category", label: "Category" },
  ] },
  { title: "Codes", fields: [
    { k: "item_number", label: "SKU (item #)", mono: true },
    { k: "barcode", label: "UPC", mono: true, numeric: true },
    { k: "more_barcodes", label: "Other UPCs", mono: true },
    { k: "store_skus", label: "Store SKUs", mono: true },
  ] },
  { title: "Specs", fields: [
    { k: "shots", label: "Shots", kind: "int" },
    { k: "duration", label: "Duration" },
    { k: "case_pack", label: "Case pack" },
    { k: "units_per_case", label: "Units per case", kind: "int" },
    { k: "effects", label: "Effects", kind: "text" },
  ] },
  { title: "Your cost", note: "From your price lists. Only admins can see it.", fields: [
    { k: "your_cost_case", label: "Cost per case", kind: "money" },
    { k: "terms", label: "Terms" },
    { k: "price_list", label: "Price list" },
  ] },
  { title: "Market prices", fields: [
    { k: "shelf_median", label: "Shelf price", kind: "money" },
    { k: "shelf_low", label: "Lowest shelf", kind: "money" },
    { k: "shelf_high", label: "Highest shelf", kind: "money" },
    { k: "wholesale_case", label: "Wholesale case", kind: "money" },
    { k: "wholesale_seller", label: "Wholesale seller" },
  ] },
  { title: "Media", fields: [
    { k: "demo_video", label: "Demo video", kind: "url" },
    { k: "image", label: "Picture", kind: "url" },
    { k: "product_page", label: "Product page", kind: "url" },
    { k: "possible_video", label: "Possible video", kind: "url" },
    { k: "more_videos", label: "More videos", kind: "text" },
  ] },
  { title: "Description", fields: [{ k: "description", label: "Description", kind: "text" }] },
];
const READ_ONLY = [
  { k: "stores_selling", label: "Stores selling" },
  { k: "prices_by_store", label: "Prices by store" },
  { k: "all_quotes", label: "All your quotes" },
  { k: "sources", label: "Found on" },
];
const FIELDS = SECTIONS.flatMap((s) => s.fields);

let editing = null;   // { id, item } while the sheet is open (id null for a new item)
let initial = {};     // the form's values when it opened, to know what changed
let lastFocus = null;
const sheet = $("sheet");
const form = $("item-form");

function openSheet() {
  if (!sheet.open) {
    lastFocus = document.activeElement;
    sheet.showModal();
  }
  $("sheet-scroll").scrollTop = 0;
  $("item-error").textContent = "";
}

/** Opens an item: the row's data shows at once, the full record follows. */
async function openItem(row) {
  editing = { id: row.id, item: null };
  openSheet();
  $("sheet-title").textContent = "Edit item";
  renderHero(row);
  $("item-fields").replaceChildren(el("div", { className: "fgroup" }, el("div", { className: "rows" },
    ...Array.from({ length: 6 }, () => el("div", { className: "row" }, el("span", { className: "sk w60" }), el("span", { className: "sk w80" }))))));
  $("item-danger").hidden = true;
  $("item-save").disabled = true;
  try {
    const { item } = await call("inventory_get", { id: row.id });
    if (!editing || editing.id !== row.id) return;
    editing.item = item;
    renderHero(item);
    renderForm(item);
  } catch (e) {
    failed(e, (msg) => { $("item-error").textContent = msg; });
  }
}

function openNew() {
  editing = { id: null, item: null };
  openSheet();
  $("sheet-title").textContent = "New item";
  const blank = { market: MARKETS[0] };
  renderHero(blank, true);
  renderForm(blank);
  form.elements.name.focus();
}
$("inv-add").addEventListener("click", openNew);

function renderHero(it, isNew = false) {
  const links = el("div", { className: "hero-links" });
  const demo = safeLink(it.demo_video), page = safeLink(it.product_page);
  if (demo) links.append(el("a", { className: "chip-link", href: demo, target: "_blank", rel: "noopener noreferrer" }, icon("play"), "Watch demo"));
  if (page) links.append(el("a", { className: "chip-link", href: page, target: "_blank", rel: "noopener noreferrer" }, icon("open"), "Product page"));
  const meta = el("div", { className: "hero-meta" },
    isNew ? "Fill in what you know; only the name is needed." : [it.brand || "No brand", it.type].filter(Boolean).join(" · "),
    ...(isNew ? [] : badges(it)));
  if (!isNew && it.edited_at) meta.append(el("span", { textContent: (it.origin === "admin" ? "· added " : "· edited ") + day(it.edited_at) }));
  const hero = el("div", { className: "hero" }, thumb(it, { isNew }),
    el("div", {}, el("h3", { className: "hero-title", textContent: isNew ? "New item" : shown(it.name) }), meta, links.children.length ? links : ""));
  const nodes = [hero];
  const vid = youTubeId(it.demo_video);
  if (vid && demo) {
    const img = el("img", { alt: "", loading: "lazy", referrerPolicy: "no-referrer", src: `https://i.ytimg.com/vi/${vid}/hqdefault.jpg` });
    const card = el("a", { className: "video-card", href: demo, target: "_blank", rel: "noopener noreferrer" },
      img, el("span", { className: "big-play" }, icon("play")), el("span", { className: "video-label", textContent: "Demo video · opens YouTube" }));
    card.setAttribute("aria-label", "Watch the demo video on YouTube");
    nodes.push(card);
  }
  $("item-hero").replaceChildren(...nodes);
}

function renderForm(it) {
  const types = stats && stats.types ? stats.types : [];
  const groups = SECTIONS.map((s) => el("section", { className: "fgroup" },
    el("h3", { className: "fgroup-head", textContent: s.title }),
    el("div", { className: "rows" }, ...s.fields.map((f) => fieldRow(f, it[f.k]))),
    s.note ? el("p", { className: "fgroup-note", textContent: s.note }) : ""));
  const sold = READ_ONLY.filter((f) => it[f.k] != null && it[f.k] !== "");
  if (editing.id && sold.length) {
    groups.push(el("section", { className: "fgroup" },
      el("h3", { className: "fgroup-head", textContent: "Where it's sold" }),
      el("div", { className: "rows" }, ...sold.map((f) => el("div", { className: "row is-read" },
        el("span", { className: "row-label", textContent: f.label }),
        el("div", { className: "row-value", textContent: String(it[f.k]) })))),
      el("p", { className: "fgroup-note", textContent: "From the crawl of store sites and your price lists; it refreshes with the master file." })));
  }
  const list = el("datalist", { id: "type-list" }, ...types.map((t) => el("option", { value: t })));
  $("item-fields").replaceChildren(list, ...groups);
  initial = values();
  $("item-danger").hidden = !editing.id;
  $("item-save").disabled = false;
}

function fieldRow(f, value) {
  const id = "f-" + f.k;
  const shown = value == null ? "" : f.kind === "money" ? Number(value).toFixed(2) : String(value);
  let input;
  if (f.kind === "text") input = el("textarea", { id, name: f.k, rows: 3, value: shown });
  else if (f.kind === "market") {
    input = el("select", { id, name: f.k }, ...MARKETS.map((m) => el("option", { value: m, textContent: m })));
    setSelect(input, shown || MARKETS[0]);
  } else {
    input = el("input", { id, name: f.k, type: f.kind === "url" ? "url" : "text", value: shown, autocomplete: "off", spellcheck: false });
    if (f.kind === "money") { input.inputMode = "decimal"; input.placeholder = "0.00"; }
    if (f.kind === "int" || f.numeric) input.inputMode = "numeric";
    if (f.kind === "url") input.placeholder = "https://";
    if (f.kind === "type") input.setAttribute("list", "type-list");
  }
  if (f.mono) input.classList.add("is-mono");
  if (f.required) input.required = true;
  const label = el("label", { className: "row-label", htmlFor: id, textContent: f.label });
  const row = el("div", { className: "row" + (f.kind === "text" ? " is-tall" : "") }, label,
    f.kind === "money" ? el("div", { className: "money" }, el("span", { textContent: "$" }), input) : input);
  if (f.kind === "url") {
    const open = el("a", { className: "row-open", target: "_blank", rel: "noopener noreferrer", title: "Open" }, icon("open"));
    open.setAttribute("aria-label", "Open " + f.label.toLowerCase());
    const follow = () => { const href = safeLink(input.value); open.hidden = !href; if (href) open.href = href; };
    input.addEventListener("input", follow);
    follow();
    row.append(open);
  }
  return row;
}

/** The form's current values, as text. */
function values() {
  const out = {};
  for (const f of FIELDS) out[f.k] = form.elements[f.k] ? form.elements[f.k].value : "";
  return out;
}

function changes() {
  const now = values(), out = {};
  for (const f of FIELDS) if (now[f.k] !== initial[f.k]) out[f.k] = now[f.k];
  return out;
}
const dirty = () => Boolean(editing && Object.keys(changes()).length);

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!editing) return;
  const isNew = !editing.id;
  const changed = changes();
  const name = form.elements.name.value.trim();
  if ((isNew || "name" in changed) && !name) {
    $("item-error").textContent = "The item needs a name.";
    form.elements.name.focus();
    return;
  }
  if (!isNew && !Object.keys(changed).length) { closeSheet(true); return; }
  const item = isNew ? Object.fromEntries(Object.entries(values()).filter(([, v]) => v.trim() !== "")) : changed;
  $("item-save").disabled = true;
  $("item-error").textContent = "";
  try {
    const r = await call("inventory_save", isNew ? { item } : { id: editing.id, item });
    closeSheet(true);
    if (isNew) Object.assign(inv, { sort: "recent", dir: "desc", page: 0 }); // the new item shows at the top
    syncControls();
    await loadList();
    loadStats();
    toast(isNew ? `Added “${shown(r.item.name)}”` : `Saved “${shown(r.item.name)}”`);
  } catch (err) {
    failed(err, (msg) => { $("item-error").textContent = msg; $("sheet-scroll").scrollTop = 0; });
  } finally { $("item-save").disabled = false; }
});

$("item-delete").addEventListener("click", async () => {
  if (!editing || !editing.id) return;
  const name = editing.item ? shown(editing.item.name) : "this item";
  const ok = await ask({ title: `Delete “${name}”?`, message: "It leaves the inventory and stays out when the master file is imported again. You can undo this right after.",
    ok: "Delete", destructive: true });
  if (!ok) return;
  const id = editing.id;
  closeSheet(true);
  removeItems([id], name);
});

$("sheet-cancel").addEventListener("click", () => closeSheet());
sheet.addEventListener("cancel", (e) => { e.preventDefault(); closeSheet(); }); // Escape
sheet.addEventListener("click", (e) => { if (e.target === sheet) closeSheet(); }); // the dimmed page around it
// Typing a new name, picture or video shows in the header right away.
form.addEventListener("input", (e) => {
  if (!editing || !["name", "brand", "type", "image", "demo_video", "product_page"].includes(e.target.name)) return;
  const v = values();
  const base = editing.item || {};
  renderHero({ ...base, ...v, name: v.name || (editing.id ? base.name : ""), edited_at: base.edited_at, origin: base.origin }, !editing.id && !v.name);
});

/** Closes the editor, asking first if there are unsaved changes (unless force). */
async function closeSheet(force = false) {
  if (!sheet.open) return;
  if (!force && dirty()) {
    const discard = await ask({ title: "Discard your changes?", message: "The changes you made to this item will be lost.",
      ok: "Discard", cancel: "Keep editing", destructive: true });
    if (!discard) return;
  }
  const done = () => {
    sheet.classList.remove("is-closing");
    if (sheet.open) sheet.close();
    editing = null;
    if (lastFocus && document.contains(lastFocus)) lastFocus.focus();
  };
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return done();
  sheet.classList.add("is-closing");
  setTimeout(done, 180);
}

/** Closes every sheet and alert at once, without asking (logging out). */
function closeSheetNow() {
  for (const d of document.querySelectorAll("dialog[open]")) d.close();
  editing = null;
  storeEditing = null;
}

// ---------- start ----------
if (session) openApp(); else showLogin();
