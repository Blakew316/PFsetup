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

function similarity(a, b) {
  if (a === b) return 1;
  const m = a.length, n = b.length;
  if (!m || !n) return 0;
  let prev = Array.from({ length: n + 1 }, (_, j) => j);
  for (let i = 1; i <= m; i++) {
    const cur = [i];
    for (let j = 1; j <= n; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    prev = cur;
  }
  return 1 - prev[n] / Math.max(m, n);
}

/** Finds a database record by any code, then exact name, then a close name (typos, plurals). */
export function findProduct(db, { codes = [], name = "" }) {
  const keys = codes.map(matchKey).filter(Boolean);
  if (keys.length) {
    const hit = db.find((r) => r.keys.some((k) => keys.includes(k)));
    if (hit) return { record: hit, how: "code" };
  }
  const want = nameKey(name);
  if (!want) return null;
  const exact = db.find((r) => r.names.includes(want));
  if (exact) return { record: exact, how: "name" };
  const singular = want.replace(/s\b/g, "");
  // Sizes and counts tell variants apart ("5 Ball" vs "10 Ball", "25 Shot" vs "100 Shot"):
  // a close spelling is only accepted when the numbers are the same.
  const digits = (n) => (n.match(/\d+/g) || []).join(" ");
  const wantDigits = digits(want);
  let best = null, score = 0.86;
  for (const r of db) {
    for (const n of r.names) {
      if (digits(n) !== wantDigits) continue;
      const sc = n.replace(/s\b/g, "") === singular ? 0.99 : similarity(want, n);
      if (sc > score) { score = sc; best = r; }
    }
  }
  return best ? { record: best, how: "similar name" } : null;
}
