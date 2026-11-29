// Keeps the phone's settings (TV pairing, recent scans, linked barcodes, access code) through
// anything short of the user deleting them: every pf.* value in localStorage is mirrored into
// IndexedDB and the Cache API, and missing values are put back on start-up. Browsers clear these
// stores independently (Safari's 7-day rule for tabs, Chrome under storage pressure), so one
// surviving copy is enough. The browser is also asked to treat the site's storage as persistent.

const PREFIX = "pf.";
const DB_NAME = "pf-state";
const CACHE_NAME = "pf-state";              // the service worker leaves this cache alone
const CACHE_URL = new URL("__pf-state__", document.baseURI).href;

function snapshot() {
  const out = {};
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k?.startsWith(PREFIX)) out[k] = localStorage.getItem(k);
    }
  } catch { /* storage blocked */ }
  return out;
}

function idb() {
  return new Promise((resolve, reject) => {
    if (!("indexedDB" in window)) return reject(new Error("no IndexedDB"));
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => req.result.createObjectStore("kv");
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function idbGet() {
  const db = await idb();
  return new Promise((resolve) => {
    const req = db.transaction("kv").objectStore("kv").get("state");
    req.onsuccess = () => resolve(req.result || null);
    req.onerror = () => resolve(null);
  });
}

async function idbPut(value) {
  const db = await idb();
  return new Promise((resolve) => {
    const tx = db.transaction("kv", "readwrite");
    tx.objectStore("kv").put(value, "state");
    tx.oncomplete = tx.onerror = () => resolve();
  });
}

async function cacheGet() {
  if (!("caches" in window)) return null;
  const res = await (await caches.open(CACHE_NAME)).match(CACHE_URL);
  return res ? res.json() : null;
}

async function cachePut(value) {
  if (!("caches" in window)) return;
  await (await caches.open(CACHE_NAME)).put(CACHE_URL, new Response(JSON.stringify(value), { headers: { "content-type": "application/json" } }));
}

/** Copy the current settings to the backup stores. Saves are stamped so the newest copy wins. */
export async function backup() {
  const value = { at: Date.now(), data: snapshot() };
  await Promise.allSettled([idbPut(value), cachePut(value)]);
}

let timer = 0;
/** Back up soon (several changes in a row are saved once). */
export function backupSoon() {
  clearTimeout(timer);
  timer = setTimeout(() => { backup(); }, 150);
}

/** On start-up: if localStorage lost its values, put back the newest backup. */
export async function restore() {
  try { navigator.storage?.persist?.(); } catch { /* not supported */ }
  const current = snapshot();
  const copies = (await Promise.allSettled([idbGet(), cacheGet()]))
    .map((r) => (r.status === "fulfilled" ? r.value : null))
    .filter((c) => c && c.data);
  const newest = copies.sort((a, b) => b.at - a.at)[0];
  if (!newest) { if (Object.keys(current).length) backup(); return false; }
  // localStorage still has settings: it is the live copy; only refresh the backups.
  if (Object.keys(current).length) { backup(); return false; }
  try {
    for (const [k, v] of Object.entries(newest.data)) if (v != null) localStorage.setItem(k, v);
  } catch { return false; }
  return Object.keys(newest.data).length > 0;
}

addEventListener("pagehide", () => { clearTimeout(timer); backup(); });
