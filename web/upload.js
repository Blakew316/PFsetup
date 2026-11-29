// Upload page: read a merchant's inventory, match it against the PF product database,
// let them fill gaps, and hand back download scripts + a product list. Nothing leaves the device.
import { readXlsx } from "./xlsx.js";
import { buildXlsx } from "./xlsx-write.js";
import { findProduct, matchKey, nameKey } from "./match.js";
import { CONFIG } from "./config.js";
import { createDetector, decodeImage } from "./scanner.js";

// Background video: the still frame shows at once; the video only starts downloading once
// the page itself has finished loading, so it never slows down the parts you use. It plays
// only while on screen, and never for reduced motion.
const heroVideo = document.getElementById("hero-video");
if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const start = () => {
    heroVideo.preload = "auto";
    new IntersectionObserver(([e]) => (e.isIntersecting ? heroVideo.play().catch(() => {}) : heroVideo.pause())).observe(heroVideo);
  };
  const afterLoad = () => ("requestIdleCallback" in window ? requestIdleCallback(start, { timeout: 1500 }) : setTimeout(start, 300));
  document.readyState === "complete" ? afterLoad() : addEventListener("load", afterLoad, { once: true });
}

const $ = (id) => document.getElementById(id);
const SAVE_KEY = "pf.upload";
let db = [];
let rows = [];
let filter = "all";
let editing = null;

// ---------- database ----------
const dbReady = fetch("products.json").then((r) => r.json()).then((data) => {
  db = data.products.map((p) => ({
    ...p,
    keys: [p.s, ...(p.u || [])].map(matchKey).filter(Boolean),
    names: [p.n, ...(p.a || [])].map(nameKey),
  }));
}).catch(() => { db = []; });

// ---------- reading files ----------
$("file").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  $("file-name").textContent = file.name;
  try {
    const table = /\.xlsx$/i.test(file.name) ? await readXlsx(file) : parseCsv(await file.text());
    await dbReady;
    rows = interpret(table).map(enrich);
    if (!rows.length) return toast("No products found in that file");
    save();
    render();
  } catch (err) {
    toast(err.message || "Couldn't read that file");
  }
});

function parseCsv(text) {
  const out = []; let row = [], field = "", q = false;
  text = text.replace(/^﻿/, "");
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') q = false;
      else field += c;
    } else if (c === '"') q = true;
    else if (c === "," || c === "\t") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(field); out.push(row.map((v) => v.trim())); row = []; field = "";
    } else field += c;
  }
  row.push(field); out.push(row.map((v) => v.trim()));
  return out.filter((r) => r.some(Boolean));
}

const ALIASES = {
  code: ["code", "codes", "upc", "upcs", "barcode", "barcodes", "ean", "gtin", "upccode"],
  sku: ["sku", "skus", "itemnumber", "itemno", "item", "model", "partnumber"],
  name: ["name", "product", "productname", "itemname", "title", "description"],
  video: ["url", "link", "youtube", "youtubelink", "video", "videourl", "videolink", "demo", "demolink", "videourl"],
  brand: ["brand", "manufacturer", "maker", "vendor"],
  category: ["category", "type", "producttype", "class"],
};
const norm = (h) => String(h || "").toLowerCase().replace(/[^a-z0-9]/g, "");
const SECTION_WORDS = ["case", "price", "onhand", "perunit", "value", "qty", "quantity", "cost"];

/** Understands normal spreadsheets (a header row) and printed inventory sheets
    (section headings like "500 Gram Multishot | Case | Price | On Hand"). */
function interpret(table) {
  const headerAt = table.findIndex((r) => r.some((c) => ALIASES.name.includes(norm(c))));
  if (headerAt >= 0) {
    const header = table[headerAt].map(norm);
    const col = {};
    for (const [field, names] of Object.entries(ALIASES)) {
      const i = header.findIndex((h) => names.includes(h));
      if (i >= 0) col[field] = i;
    }
    return table.slice(headerAt + 1).map((r) => ({
      name: r[col.name] || "",
      codes: (r[col.code] || "").split(/[,;|\n]+/).map((s) => s.trim()).filter(Boolean),
      sku: r[col.sku] || "",
      video: r[col.video] || "",
      brand: r[col.brand] || "",
      category: r[col.category] || "",
    })).filter((p) => p.name);
  }
  const out = [];
  let category = "";
  for (const r of table) {
    const first = (r[0] || "").trim();
    const rest = r.slice(1).map(norm);
    if (!first || /total/i.test(r.join(" "))) continue;
    if (rest.some((c) => SECTION_WORDS.includes(c))) { category = first.replace(/^0+\s*/, ""); continue; }
    if (/^[\d$.,\s]+$/.test(first)) continue;
    out.push({ name: first, codes: [], sku: "", video: "", brand: "", category, quantity: r[3] && /^\d+$/.test(r[3]) ? Number(r[3]) : "" });
  }
  return out;
}

function enrich(p) {
  const found = findProduct(db, { codes: [...p.codes, p.sku], name: p.name });
  const r = found?.record;
  return {
    name: p.name,
    quantity: p.quantity ?? "",
    check: Boolean(p.check),
    upc: p.codes.find((c) => /^\d{8,14}$/.test(c.replace(/\D/g, ""))) || p.codes[0] || (r?.u?.[0] ?? ""),
    sku: p.sku || r?.s || "",
    brand: p.brand || r?.b || "",
    category: p.category || r?.c || "",
    video: p.video || (r?.v ? `https://www.youtube.com/watch?v=${r.v}` : r?.w || ""),
    source: p.video ? "yours" : (r?.v || r?.w) ? (r.q === "medium" ? "check" : "found") : "missing",
  };
}

// ---------- rendering ----------
function render() {
  $("results").hidden = rows.length === 0;
  const withVideo = rows.filter((r) => r.video).length;
  const withCode = rows.filter((r) => r.upc || r.sku).length;
  $("stats").replaceChildren(
    stat(rows.length, "products"),
    stat(withVideo, "with a video"),
    stat(withCode, "with a code"),
  );
  const shown = rows.filter((r) => filter === "all"
    || (filter === "missing" && !r.video)
    || (filter === "nocode" && !(r.upc || r.sku))
    || (filter === "check" && (r.check || r.source === "check")));
  $("products").replaceChildren(...shown.map((r) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    const main = document.createElement("span"); main.className = "main";
    const name = document.createElement("span"); name.className = "name"; name.textContent = r.name;
    const sub = document.createElement("span"); sub.className = "sub2";
    sub.textContent = [r.upc, r.sku, r.brand].filter(Boolean).join(" · ") || "No code yet";
    main.append(name, sub);
    const state = document.createElement("span");
    const label = r.check ? "Check row" : { yours: "Your link", found: "Video found", check: "Check video", missing: "No video" }[r.source];
    state.className = "state " + (r.check || r.source === "check" ? "check" : r.video ? "found" : "missing");
    state.textContent = label;
    b.append(main, state);
    b.addEventListener("click", () => openEdit(r));
    li.append(b);
    return li;
  }));
}

function stat(n, label) {
  const d = document.createElement("div");
  const b = document.createElement("b"); b.textContent = n.toLocaleString();
  const s = document.createElement("span"); s.textContent = label;
  d.append(b, s);
  return d;
}

document.querySelectorAll(".segmented button").forEach((btn) => btn.addEventListener("click", () => {
  filter = btn.dataset.filter;
  document.querySelectorAll(".segmented button").forEach((b) => b.setAttribute("aria-selected", String(b === btn)));
  render();
}));

// ---------- editing ----------
function openEdit(r) {
  editing = r;
  $("edit-name").textContent = r.name;
  $("edit-title").value = r.name;
  $("edit-detail").textContent = [r.brand, r.category].filter(Boolean).join(" · ");
  $("edit-upc").value = r.upc;
  $("edit-sku").value = r.sku;
  $("edit-video").value = r.video;
  $("edit-open").hidden = !r.video;
  if (r.video) $("edit-open").href = r.video;
  $("edit-sheet").showModal();
}
$("edit-sheet").addEventListener("close", () => {
  if ($("edit-sheet").returnValue !== "save" || !editing) return;
  const video = $("edit-video").value.trim();
  if (video && !/^https?:\/\//i.test(video)) return toast("The video link must start with https://");
  const changedVideo = video !== editing.video;
  Object.assign(editing, { name: $("edit-title").value.trim() || editing.name, upc: $("edit-upc").value.trim(), sku: $("edit-sku").value.trim(), video, check: false });
  if (changedVideo) editing.source = video ? "yours" : "missing";
  save();
  render();
});

// ---------- downloads ----------
const UNSAFE = /[<>:"/\\|?*!$`%^&]/g;
function fileStem(r) {
  const codes = [r.upc, r.sku].map((c) => String(c || "").replace(/[^A-Za-z0-9]/g, "")).filter(Boolean);
  const unique = codes.filter((c, i) => codes.findIndex((d) => matchKey(d) === matchKey(c)) === i);
  const name = r.name.replace(UNSAFE, " ").replace(/__/g, " ").replace(/\+/g, " and ").replace(/\s+/g, " ").trim().slice(0, 80);
  return `${unique.join("+")}__${name || "Untitled"}`;
}
const ready = () => rows.filter((r) => r.video && (r.upc || r.sku));

const YTDLP_OPTS = "--no-playlist -S vcodec:h264,res:1080,acodec:m4a --merge-output-format mp4 --retries 5";

$("dl-win").addEventListener("click", () => {
  const list = ready();
  if (!list.length) return toast("No products have both a code and a video yet");
  const lines = [
    "@echo off",
    "setlocal",
    "rem PF Fireworks demo downloads (Windows). Double-click this file.",
    "rem If Windows shows \"Windows protected your PC\", click More info, then Run anyway.",
    "",
    "where yt-dlp >nul 2>nul",
    "if errorlevel 1 (",
    "  echo yt-dlp is not installed yet. Open PowerShell and run these three lines:",
    "  echo     winget install yt-dlp.yt-dlp",
    "  echo     winget install Gyan.FFmpeg",
    "  echo     winget install DenoLand.Deno",
    "  echo Then close PowerShell and double-click this file again.",
    "  pause",
    "  exit /b 1",
    ")",
    "",
    "rem Where to save: an existing PF drive, else the first USB stick, else the Desktop.",
    'set "LOCAL=%USERPROFILE%\\Desktop\\PFFireworks\\videos"',
    'set "DEST="',
    'for %%D in (D E F G H I J K L M N O P Q R S T U V W X Y Z) do if not defined DEST if exist "%%D:\\PFFireworks\\videos\\" set "DEST=%%D:\\PFFireworks\\videos"',
    "if not defined DEST (",
    '  for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "(Get-CimInstance Win32_LogicalDisk -Filter \"DriveType=2\" | Select-Object -First 1).DeviceID"`) do set "DEST=%%D\\PFFireworks\\videos"',
    ")",
    "if not defined DEST (",
    '  set "DEST=%LOCAL%"',
    "  echo No USB stick found. Saving to your Desktop for now.",
    "  echo Plug in the USB stick and double-click this file again: everything is copied onto it.",
    ")",
    'if not exist "%DEST%" mkdir "%DEST%"',
    'if /i not "%DEST%"=="%LOCAL%" if exist "%LOCAL%\\*.mp4" (',
    "  echo Copying videos downloaded earlier onto the USB stick...",
    '  robocopy "%LOCAL%" "%DEST%" *.mp4 /XC /XN /XO /NJH /NJS /NDL /NP >nul',
    ")",
    'cd /d "%DEST%"',
    "echo Saving videos to %DEST%",
    "echo.",
    `set "OPTS=${YTDLP_OPTS}"`,
    "set /a OK=0",
    "set /a FAIL=0",
    "",
    ...list.map((r) => `yt-dlp %OPTS% -o "${fileStem(r)}.%%(ext)s" "${r.video}" && (set /a OK+=1) || (set /a FAIL+=1 & echo FAILED: ${fileStem(r).replace(/[&|<>^%]/g, " ")})`),
    "",
    "echo.",
    "echo Done: %OK% ready, %FAIL% failed. Videos are in %DEST%",
    'if /i not "%DEST%"=="%LOCAL%" echo Eject the USB stick safely, then plug it into the TV box.',
    "pause",
  ];
  download("pf-download-videos.bat", lines.join("\r\n") + "\r\n", "application/x-bat");
  skippedNote();
});

$("dl-mac").addEventListener("click", () => {
  const list = ready();
  if (!list.length) return toast("No products have both a code and a video yet");
  const q = (v) => `'${String(v).replace(/'/g, `'\\''`)}'`;
  const lines = [
    "#!/bin/bash",
    "# PF Fireworks demo downloads (Mac).",
    "# Run it in Terminal (double-clicking a downloaded script is blocked by macOS):",
    "#     bash ~/Downloads/pf-download-videos.sh",
    "",
    "if ! command -v yt-dlp >/dev/null 2>&1 || ! command -v ffmpeg >/dev/null 2>&1; then",
    '  echo "yt-dlp or ffmpeg is not installed yet. Run this in Terminal, then run this script again:"',
    '  echo "    brew install yt-dlp ffmpeg deno"',
    "  command -v brew >/dev/null 2>&1 || echo \"(Homebrew first: https://brew.sh)\"",
    "  exit 1",
    "fi",
    "",
    "# Where to save: an existing PF drive, else a USB stick, else the Desktop.",
    'LOCAL="$HOME/Desktop/PFFireworks/videos"',
    'VOLS="${PF_VOLUMES:-/Volumes}"',
    'DEST=""',
    'for d in "$VOLS"/*/PFFireworks/videos; do [ -d "$d" ] && DEST="$d" && break; done',
    'if [ -z "$DEST" ]; then',
    "  drives=()",
    '  for v in "$VOLS"/*; do',
    '    [ -d "$v" ] && [ -w "$v" ] || continue',
    '    case "$v" in */"Macintosh HD"*|*Recovery*|*TimeMachine*|*"Time Machine"*) continue;; esac',
    '    if command -v diskutil >/dev/null 2>&1; then',
    '      diskutil info "$v" 2>/dev/null | grep -Eq "Device Location: +External|Removable Media: +(Removable|Yes)" || continue',
    "    fi",
    '    drives+=("$v")',
    "  done",
    '  if [ "${#drives[@]}" -eq 1 ]; then DEST="${drives[0]}/PFFireworks/videos"',
    '  elif [ "${#drives[@]}" -gt 1 ]; then',
    '    echo "Which drive is the USB stick?"; i=1; for v in "${drives[@]}"; do echo "  $i) ${v##*/}"; i=$((i+1)); done',
    '    read -r -p "Number: " n; DEST="${drives[$((n-1))]}/PFFireworks/videos"',
    "  fi",
    "fi",
    'if [ -z "$DEST" ] || [ "$DEST" = "/PFFireworks/videos" ]; then',
    '  DEST="$LOCAL"',
    '  echo "No USB stick found. Saving to your Desktop for now."',
    '  echo "Plug in the USB stick and run this again: everything is copied onto it."',
    "fi",
    'mkdir -p "$DEST" || { echo "Could not create $DEST"; exit 1; }',
    'if [ "$DEST" != "$LOCAL" ] && ls "$LOCAL"/*.mp4 >/dev/null 2>&1; then',
    '  echo "Copying videos downloaded earlier onto the USB stick..."',
    '  cp -n "$LOCAL"/*.mp4 "$DEST"/ 2>/dev/null',
    "fi",
    'cd "$DEST" || exit 1',
    'echo "Saving videos to: $DEST"; echo',
    "",
    `OPTS=(${YTDLP_OPTS})`,
    "ok=0; fail=0; failed=()",
    'get() { if yt-dlp "${OPTS[@]}" -o "$1.%(ext)s" "$2"; then ok=$((ok+1)); else fail=$((fail+1)); failed+=("$1"); fi; }',
    "",
    ...list.map((r) => `get ${q(fileStem(r))} ${q(r.video)}`),
    "",
    'echo; echo "Done: $ok ready, $fail failed. Videos are in $DEST"',
    'for f in "${failed[@]}"; do echo "  failed: $f"; done',
    '[ "$DEST" != "$LOCAL" ] && echo "Eject the USB stick in Finder (the eject button next to it), then plug it into the TV box."',
  ];
  download("pf-download-videos.sh", lines.join("\n") + "\n", "text/x-shellscript");
  skippedNote();
});

$("dl-csv").addEventListener("click", () => {
  const esc = (v) => (/[",\n]/.test(v) ? `"${String(v).replace(/"/g, '""')}"` : String(v ?? ""));
  const lines = [["code", "sku", "name", "brand", "category", "video_url"].join(",")]
    .concat(rows.map((r) => [r.upc, r.sku, r.name, r.brand, r.category, r.video].map(esc).join(",")));
  download("products.csv", lines.join("\r\n") + "\r\n", "text/csv");
});

function skippedNote() {
  const skipped = rows.length - ready().length;
  if (skipped) setTimeout(() => toast(`${skipped} products left out: they need a code and a video`), 1500);
}

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

// ---------- persistence ----------
function save() { try { localStorage.setItem(SAVE_KEY, JSON.stringify(rows)); } catch {} }
try {
  const saved = JSON.parse(localStorage.getItem(SAVE_KEY) || "[]");
  if (Array.isArray(saved) && saved.length) { rows = saved; render(); $("file-name").textContent = "Last upload"; }
} catch {}

let toastTimer;
function toast(text) {
  const t = $("toast");
  t.textContent = text;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 3600);
}

// ---------- photos ----------
const CODE_KEY = "pf.accessCode";
try { $("access-code").value = localStorage.getItem(CODE_KEY) || ""; } catch {}
$("access-code").addEventListener("change", () => { try { localStorage.setItem(CODE_KEY, $("access-code").value.trim()); } catch {} });

// Photos are collected first, then read with an explicit button.
let picked = []; // { file, kind, url }
for (const [id, kind] of [["photos-paper", "paperwork"], ["photos-boxes", "boxes"]]) {
  $(id).addEventListener("change", (e) => {
    for (const file of e.target.files) picked.push({ file, kind, url: URL.createObjectURL(file) });
    e.target.value = "";
    renderPicked();
  });
}
$("clear-photos").addEventListener("click", () => { picked.forEach((p) => URL.revokeObjectURL(p.url)); picked = []; renderPicked(); });
$("access-code").addEventListener("input", renderPicked);

function renderPicked() {
  $("picked").hidden = picked.length === 0;
  $("thumbs").replaceChildren(...picked.map((p) => Object.assign(document.createElement("img"), { src: p.url, alt: "" })));
  const paper = picked.filter((p) => p.kind === "paperwork").length, boxes = picked.length - paper;
  $("picked-text").textContent = [paper && `${paper} sheet${paper === 1 ? "" : "s"}`, boxes && `${boxes} box${boxes === 1 ? "" : "es"}`].filter(Boolean).join(" · ");
  const btn = $("read-photos");
  const hasCode = $("access-code").value.trim().length > 0;
  btn.disabled = !picked.length || !hasCode;
  btn.textContent = !picked.length || !hasCode ? "Read" : `Read ${picked.length} photo${picked.length === 1 ? "" : "s"}`;
}

$("read-photos").addEventListener("click", async () => {
  const jobs = picked.slice();
  if (!jobs.length) return;
  const code = $("access-code").value.trim();
  if (!code) { $("access-code").focus(); toast("Enter your PF access code first"); return; }
  try { localStorage.setItem(CODE_KEY, code); } catch {}
  $("read-photos").disabled = true;
  $("progress").hidden = false;
  $("progress-bar").style.width = "4%";
  const failed = await readPhotos(jobs, code);
  $("progress").hidden = true;
  // Photos that went through are cleared; any that failed stay, ready for another try.
  for (const p of picked) if (!failed.has(p)) URL.revokeObjectURL(p.url);
  picked = picked.filter((p) => failed.has(p));
  if (failed.size < jobs.length) $("results").scrollIntoView({ behavior: "smooth", block: "start" });
  renderPicked();
});
renderPicked();

// Two photos per request and three requests at a time: the first results show up quickly
// and a long sheet doesn't wait on the one before it.
const BATCH = 2;
const PARALLEL = 3;

/** Reads every picked photo. Returns the set of jobs that couldn't be read. */
async function readPhotos(jobs, code) {
  const status = $("photo-status");
  await dbReady;
  const needsDetector = jobs.some((j) => j.kind === "boxes");
  const detector = needsDetector ? createDetector().catch(() => null) : null;
  const batches = [];
  for (const kind of ["paperwork", "boxes"]) {
    const ofKind = jobs.filter((j) => j.kind === kind);
    for (let i = 0; i < ofKind.length; i += BATCH) batches.push({ kind, jobs: ofKind.slice(i, i + BATCH) });
  }
  let added = 0, updated = 0, done = 0;
  const problems = [], errors = [], failed = new Set();
  const total = jobs.length;
  const progress = () => {
    $("progress-bar").style.width = `${Math.max(4, (done / total) * 100)}%`;
    status.textContent = done < total ? `Reading ${total} photo${total === 1 ? "" : "s"}… ${done} done` : "";
  };
  progress();

  async function run(batch) {
    const prepared = await Promise.all(batch.jobs.map((j) => prepareImage(j.file, batch.kind === "boxes")));
    // Barcodes are decoded on this device from the full-size photo (exact digits, no
    // guessing), while the request is in flight.
    const decoding = batch.kind === "boxes"
      ? detector.then((d) => (d ? Promise.all(prepared.map((p) => decodeImage(d, p.bitmap))) : []))
      : Promise.resolve([]);
    let result;
    try {
      const res = await fetch(CONFIG.readUrl, {
        method: "POST",
        headers: { "content-type": "application/json", "x-pf-access-code": code },
        body: JSON.stringify({ kind: batch.kind, images: prepared.map((p) => ({ media_type: "image/jpeg", data: p.base64 })) }),
      });
      result = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(result.error || `Error ${res.status}`);
    } catch (err) {
      errors.push(err.message === "Failed to fetch" ? "No connection." : err.message);
      batch.jobs.forEach((j) => failed.add(j));
      return;
    } finally {
      done += batch.jobs.length;
      progress();
    }
    const decoded = await decoding;
    prepared.forEach((p) => p.bitmap?.close?.());
    for (const item of result.items || []) {
      const photo = batch.jobs.length > 1 ? (item.photo || 1) - 1 : 0;
      const scanned = decoded[photo]?.[0] || "";
      const outcome = mergeItem(item, scanned, batch.kind);
      outcome === "added" ? added++ : outcome === "updated" ? updated++ : null;
    }
    const number = (n) => jobs.indexOf(batch.jobs[Number(n) - 1]) + 1;
    problems.push(...(result.unreadable || []).map((u) => u.replace(/photo (\d+)/i, (m, n) => `photo ${number(n)}`)));
    save();
    render();
  }

  let next = 0;
  await Promise.all(Array.from({ length: Math.min(PARALLEL, batches.length) }, async () => {
    while (next < batches.length) await run(batches[next++]);
  }));

  status.textContent = [
    `Done: ${added} added, ${updated} updated.`,
    problems.length ? `Couldn't read: ${problems.join("; ")}` : "",
    failed.size ? `${failed.size} photo${failed.size === 1 ? "" : "s"} not read (${[...new Set(errors)].join(" ")}) — press Read to try again.` : "",
  ].filter(Boolean).join(" ");
  return failed;
}

function mergeItem(item, scannedCode, kind) {
  let upc = scannedCode || (item.upc ? item.upc.replace(/\D/g, "") : "");
  if (/^0\d{12}$/.test(upc)) upc = upc.slice(1); // EAN-13 form of a US UPC-A → the 12 digits on the box
  const name = (item.name || "").trim();
  if (!name && !upc) return null;
  // Same product already in the list? Match by code first, then by name.
  const index = rows.map((r) => ({ ...r, keys: [r.upc, r.sku].map(matchKey).filter(Boolean), names: [nameKey(r.name)] }));
  const hit = findProduct(index, { codes: [upc, item.item_number].filter(Boolean), name });
  if (hit) {
    const row = rows[index.indexOf(hit.record)];
    if (upc && !row.upc) row.upc = upc;
    if (item.item_number && !row.sku) row.sku = item.item_number;
    if (item.brand && !row.brand) row.brand = item.brand;
    if (item.quantity != null && row.quantity === "") row.quantity = item.quantity;
    return "updated";
  }
  const row = enrich({
    name: name || upc, codes: upc ? [upc] : [], sku: item.item_number || "", video: "",
    brand: item.brand || "", category: (item.category || "").replace(/^0+\s*/, ""), quantity: item.quantity ?? "",
    check: Boolean(item.uncertain) || (kind === "boxes" && !scannedCode && !item.upc),
  });
  rows.push(row);
  return "added";
}

/** Downscale to the size the model reads at (1568px on the long side), as JPEG. Box photos
    keep the full-size bitmap for barcode reading; sheets don't need it. */
async function prepareImage(file, keepBitmap) {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, 1568 / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  if (!keepBitmap) bitmap.close?.();
  const blob = await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.85));
  const base64 = await new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.readAsDataURL(blob);
  });
  return { bitmap: keepBitmap ? bitmap : null, base64 };
}

// ---------- Excel download ----------
$("dl-xlsx-top").addEventListener("click", () => $("dl-xlsx").click());
$("dl-xlsx").addEventListener("click", () => {
  if (!rows.length) return toast("Add products first");
  const headers = ["Barcode (UPC)", "Item number", "Product", "Brand", "Category", "Quantity", "Demo video", "Needs check"];
  const data = rows.map((r) => [r.upc, r.sku, r.name, r.brand, r.category, r.quantity, r.video,
    [r.check ? "row" : "", !r.video ? "video" : "", !(r.upc || r.sku) ? "barcode" : ""].filter(Boolean).join(", ")]);
  const blob = buildXlsx(headers, data, { widths: [17, 13, 34, 24, 22, 9, 44, 18] });
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: "pf-inventory.xlsx" });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
});
