// Product-code and name matching for the browser. Same rules as the TV app (Barcode.kt)
// and the drive tool (barcode.py), pinned by spec/barcode-vectors.json.

export function matchKey(raw) {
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

export function nameKey(name) {
  return String(name || "").toLowerCase().replace(/&/g, " and ").replace(/['’`]/g, "")
    .replace(/[^a-z0-9]+/g, " ").trim();
}

/** Edit-distance similarity (0..1). Gives up early (returns 0) once it can't reach `floor`. */
function similarity(a, b, floor = 0) {
  if (a === b) return 1;
  const m = a.length, n = b.length;
  if (!m || !n) return 0;
  const longest = Math.max(m, n), budget = Math.floor((1 - floor) * longest);
  if (Math.abs(m - n) > budget) return 0;
  let prev = Array.from({ length: n + 1 }, (_, j) => j);
  for (let i = 1; i <= m; i++) {
    const cur = [i];
    let rowMin = i;
    for (let j = 1; j <= n; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (cur[j] < rowMin) rowMin = cur[j];
    }
    if (rowMin > budget) return 0;
    prev = cur;
  }
  return 1 - prev[n] / longest;
}

const digits = (n) => (n.match(/\d+/g) || []).join(" ");
const singularOf = (n) => n.replace(/s\b/g, "");

// Lookup tables are built once per database array and reused for every search.
const indexes = new WeakMap();
function indexFor(db) {
  let ix = indexes.get(db);
  if (ix && ix.size === db.length) return ix;
  ix = { size: db.length, byKey: new Map(), byName: new Map(), byDigits: new Map() };
  for (const r of db) {
    for (const k of r.keys) if (!ix.byKey.has(k)) ix.byKey.set(k, r);
    for (const n of r.names) {
      if (!ix.byName.has(n)) ix.byName.set(n, r);
      const d = digits(n);
      if (!ix.byDigits.has(d)) ix.byDigits.set(d, []);
      ix.byDigits.get(d).push({ n, s: singularOf(n), r });
    }
  }
  indexes.set(db, ix);
  return ix;
}

/** Finds a database record by any code, then exact name, then a close name (typos, plurals). */
export function findProduct(db, { codes = [], name = "" }) {
  const ix = indexFor(db);
  const keys = codes.map(matchKey).filter(Boolean);
  if (keys.length) {
    // the earliest record in the database that carries any of the codes
    let hit = null;
    for (const k of keys) {
      const r = ix.byKey.get(k);
      if (r && (!hit || db.indexOf(r) < db.indexOf(hit))) hit = r;
    }
    if (hit) return { record: hit, how: "code" };
  }
  const want = nameKey(name);
  if (!want) return null;
  const exact = ix.byName.get(want);
  if (exact) return { record: exact, how: "name" };
  const singular = singularOf(want);
  // Sizes and counts tell variants apart ("5 Ball" vs "10 Ball", "25 Shot" vs "100 Shot"):
  // a close spelling is only accepted when the numbers are the same.
  let best = null, score = 0.86;
  for (const { n, s, r } of ix.byDigits.get(digits(want)) || []) {
    const sc = s === singular ? 0.99 : similarity(want, n, score);
    if (sc > score) { score = sc; best = r; }
  }
  return best ? { record: best, how: "similar name" } : null;
}
