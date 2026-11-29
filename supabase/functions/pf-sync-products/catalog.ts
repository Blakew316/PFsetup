// The catalogue built from products.json: products plus one-product-per-barcode keys.
// Kept apart from index.ts so it can be tested without starting the server.

export type Item = { n: string; a?: string[]; s?: string; u?: string[]; b?: string; c?: string; v?: string; w?: string; q?: string };

/** Same rules as web/match.js matchKey (pinned by spec/barcode-vectors.json). */
export function matchKey(raw: unknown): string {
  if (raw == null) return "";
  let text = String(raw).trim().replace(/^\][A-Za-z][0-9]/, "");
  const dec = text.match(/^(\d+)\.0+$/);
  if (dec) text = dec[1];
  else if (/^\d\.\d+[eE]\+?\d+$/.test(text)) {
    const [mant, exp] = text.split(/[eE]/);
    const digits = mant.replace(".", "");
    const shift = Number(exp.replace("+", "")) - (mant.split(".")[1]?.length ?? 0);
    if (shift >= 0) text = digits + "0".repeat(shift);
  }
  text = text.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
  if (/^\d+$/.test(text)) text = text.replace(/^0+/, "") || "0";
  return text;
}

/** An item number specific enough to identify one product across every brand. */
function specificItemNumber(key: string): boolean {
  if (key.length < 4 || key.length > 24) return false;
  if ((key.match(/\d/g) ?? []).length < 2) return false;     // "SPARKLER", "BC1"
  if (/[A-Z]{7,}/.test(key)) return false;                   // "10GOLDSPARKLERS" is a name, not a code
  if (/^\d+$/.test(key) && key.length < 5) return false;     // "1234": every maker has one
  return true;
}

/** Video links as TVs can play them: https for hosts that serve it, Dropbox share pages as the file. */
export function playableUrl(url: string): string {
  let u = url.trim();
  u = u.replace(/^http:\/\/(www\.)?dominatorfireworks\.com\//i, "https://dominatorfireworks.com/");
  if (/^https:\/\/www\.dropbox\.com\//i.test(u)) u = u.replace(/([?&])dl=0\b/, "$1raw=1");
  return u;
}

const RANK: Record<string, number> = { high: 3, medium: 2, low: 1 };
const score = (p: Item) => (p.v || p.w ? 10 : 0) + (RANK[p.q ?? ""] ?? 0) + (p.b ? 1 : 0);

export function buildCatalog(items: Item[]) {
  const products = items.map((p, i) => ({
    id: i + 1, name: p.n, brand: p.b ?? "", sku: p.s ?? "", category: p.c ?? "",
    video: p.v ?? (p.w ? playableUrl(p.w) : ""), kind: p.v ? "youtube" : p.w ? "url" : "", confidence: p.q ?? "", aliases: p.a ?? [],
  }));
  const upc = new Map<string, Set<number>>();
  const sku = new Map<string, Set<number>>();
  const add = (m: Map<string, Set<number>>, k: string, i: number) => { if (k) (m.get(k) ?? m.set(k, new Set()).get(k)!).add(i); };
  items.forEach((p, i) => {
    for (const c of p.u ?? []) { const k = matchKey(c); if (/^\d{6,14}$/.test(k)) add(upc, k, i); }  // real UPC/EAN/GTIN lengths only
    if (p.s) add(sku, matchKey(p.s), i);
  });
  const codes: { key: string; id: number }[] = [];
  let upcShared = 0, skuDropped = 0;
  for (const [key, ids] of upc) {
    const best = [...ids].sort((x, y) => score(items[y]) - score(items[x]) || x - y)[0];
    if (ids.size > 1) upcShared++;
    codes.push({ key, id: best + 1 });
  }
  for (const [key, ids] of sku) {
    if (upc.has(key)) continue;                                  // a real barcode wins
    if (ids.size !== 1 || !specificItemNumber(key)) { skuDropped++; continue; }
    codes.push({ key, id: [...ids][0] + 1 });
  }
  return { products, codes, upcShared, skuDropped };
}

/**
 * The same catalogue as one compact file for phones: they download it once (then only re-check it),
 * keep it in memory and look scans up instantly, with no request per scan.
 * products[i] = [name, brand, category, sku, video, kind]; codes[key] = i.
 */
export function compactCatalog(built: ReturnType<typeof buildCatalog>, syncedAt: string) {
  const codes: Record<string, number> = {};
  for (const c of built.codes) codes[c.key] = c.id - 1;
  return {
    format: 1,
    synced_at: syncedAt,
    products: built.products.map((p) => [p.name, p.brand, p.category, p.sku, p.video, p.kind]),
    codes,
  };
}
