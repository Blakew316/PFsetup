// Draws real, scannable barcodes as SVG: UPC-A / EAN-13 for retail codes (check digit
// verified), Code 128 for everything else (item numbers like BP2453).

const C128 = ["212222","222122","222221","121223","121322","131222","122213","122312","132212","221213","221312","231212","112232","122132","122231","113222","123122","123221","223211","221132","221231","213212","223112","312131","311222","321122","321221","312212","322112","322211","212123","212321","232121","111323","131123","131321","112313","132113","132311","211313","231113","231311","112133","112331","132131","113123","113321","133121","313121","211331","231131","213113","213311","213131","311123","311321","331121","312113","312311","332111","314111","221411","431111","111224","111422","121124","121421","141122","141221","112214","112412","122114","122411","142112","142211","241211","221114","413111","241112","134111","111242","121142","121241","114212","124112","124211","411212","421112","421211","212141","214121","412121","111143","111341","131141","114113","114311","411113","411311","113141","114131","311141","411131","211412","211214","211232","2331112"];

function code128Modules(text) {
  // Code C (digit pairs) when the whole value is an even run of digits; Code B otherwise.
  const useC = /^\d+$/.test(text) && text.length % 2 === 0 && text.length >= 4;
  const values = useC ? [105, ...text.match(/\d\d/g).map(Number)] : [104, ...[...text].map((ch) => ch.charCodeAt(0) - 32)];
  let check = values[0];
  values.slice(1).forEach((v, i) => { check += v * (i + 1); });
  values.push(check % 103, 106);
  const widths = values.map((v) => C128[v]).join("");
  let bars = "", black = true;
  for (const w of widths) { bars += (black ? "1" : "0").repeat(Number(w)); black = !black; }
  return bars;
}

const L = ["0001101","0011001","0010011","0111101","0100011","0110001","0101111","0111011","0110111","0001011"];
const R = L.map((p) => [...p].map((b) => (b === "1" ? "0" : "1")).join(""));
const G = R.map((p) => [...p].reverse().join(""));
const PARITY = ["LLLLLL","LLGLGL","LLGGLG","LLGGGL","LGLLGG","LGGLLG","LGGGLL","LGLGLG","LGLGGL","LGGLGL"];

export function gtinValid(digits) {
  if (!/^\d{12,13}$/.test(digits)) return false;
  let sum = 0;
  for (let i = digits.length - 2, w = 3; i >= 0; i--, w = 4 - w) sum += Number(digits[i]) * w;
  return (10 - (sum % 10)) % 10 === Number(digits[digits.length - 1]);
}

function ean13Modules(digits13) {
  const d = [...digits13].map(Number);
  const parity = PARITY[d[0]];
  let bars = "101";
  for (let i = 1; i <= 6; i++) bars += (parity[i - 1] === "L" ? L : G)[d[i]];
  bars += "01010";
  for (let i = 7; i <= 12; i++) bars += R[d[i]];
  return bars + "101";
}

/** An SVG element for `code`. UPC-A/EAN-13 when it's a valid 12/13-digit retail code. */
export function barcodeSvg(code) {
  const retail = gtinValid(code);
  const modules = retail ? ean13Modules(code.length === 12 ? "0" + code : code) : code128Modules(code);
  const quiet = retail ? 9 : 10, m = 2, h = 90;
  const width = (modules.length + quiet * 2) * m;
  let rects = "";
  for (let i = 0; i < modules.length; ) {
    if (modules[i] === "1") {
      let j = i; while (modules[j] === "1") j++;
      rects += `<rect x="${(quiet + i) * m}" y="8" width="${(j - i) * m}" height="${h}"/>`;
      i = j;
    } else i++;
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${h + 34}" role="img" aria-label="Barcode ${code}">
    <rect width="100%" height="100%" fill="#fff"/><g fill="#000">${rects}</g>
    <text x="${width / 2}" y="${h + 28}" text-anchor="middle" font-family="ui-monospace, Menlo, monospace" font-size="20" fill="#000">${code}</text></svg>`;
  const wrap = document.createElement("div");
  wrap.className = "code";
  wrap.innerHTML = svg;
  return wrap;
}
