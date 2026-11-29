// The shared product catalogue on the phone, so a scan is answered instantly with no request.
// One compact file (written by the pf-sync-products function after every catalogue load) is kept
// in the Cache API: at start-up the saved copy is ready at once, even offline, and a background
// check downloads a newer copy only when it changed (the browser revalidates by ETag). Same barcode rules as the server.
import { CONFIG } from "./config.js";
import { matchKey } from "./match.js";

const CACHE = "pf-catalog";            // sw.js leaves this cache alone
let catalog = null;                     // { products: [[name, brand, category, sku, video, kind]], codes: {key: i} }

function use(data) {
  if (data && data.format === 1 && Array.isArray(data.products) && data.codes) catalog = data;
}

async function saved() {
  try { return await (await caches.open(CACHE)).match(CONFIG.catalogFileUrl); } catch { return undefined; }
}

/** Load the saved copy, then refresh it in the background. Call once at start-up. */
export async function loadCatalog() {
  const copy = await saved();
  if (copy) { try { use(await copy.clone().json()); } catch { /* damaged copy: replaced below */ } }
  try {
    // "no-cache": the browser re-checks its copy with the server (ETag) and only downloads a changed file.
    const res = await fetch(CONFIG.catalogFileUrl, { cache: "no-cache" });
    if (!res.ok) return;
    const fresh = res.clone();
    const data = await res.json();
    if (catalog && data.synced_at === catalog.synced_at) return;
    use(data);
    try { await (await caches.open(CACHE)).put(CONFIG.catalogFileUrl, fresh); } catch { /* storage full: memory copy still works */ }
  } catch { /* offline: the saved copy is used */ }
}

/**
 * The product for a scanned code: an object, null when the catalogue doesn't know it,
 * or undefined while the catalogue isn't loaded yet (ask the server instead).
 */
export function catalogHit(code) {
  if (!catalog) return undefined;
  const i = catalog.codes[matchKey(code)];
  if (i === undefined) return null;
  const [name, brand, category, sku, video, kind] = catalog.products[i] || [];
  return name ? { name, brand, category, sku, video, kind } : null;
}
