// Barcodes for the videos on a merchant's drive: from the last Upload-page list on this
// browser, or from pasted video file names. Scan them with the phone to test the TV.
import { barcodeSvg, gtinValid } from "./barcodes.js";

const $ = (id) => document.getElementById(id);

// Same rules as the TV apps: "071234567890+BP2453__Light Brigade.mp4", or a bare number.
function parseName(line) {
  const file = line.trim().split("/").pop();
  const m = file.match(/^(.+)\.(mp4|m4v|mkv|mov)$/i);
  if (!m || file.startsWith(".") || file.includes(".part")) return null;
  const [codePart, name] = m[1].includes("__") ? [m[1].split("__")[0], m[1].split("__").slice(1).join("__").trim()]
    : /^\d{6,14}$/.test(m[1]) ? [m[1], ""] : [null, null];
  if (!codePart) return null;
  const codes = codePart.split("+").filter((c) => /^[A-Za-z0-9]+$/.test(c));
  return codes.length ? { name: name || codes[0], codes } : null;
}

function fromUpload() {
  let rows = [];
  try { rows = JSON.parse(localStorage.getItem("pf.upload") || "[]"); } catch {}
  return rows.filter((r) => r.video && (r.upc || r.sku)).map((r) => ({
    name: r.name,
    codes: [r.upc, r.sku].map((c) => String(c || "").replace(/[^A-Za-z0-9]/g, "")).filter(Boolean),
  }));
}

function render(products) {
  const grid = $("drive-grid");
  grid.replaceChildren(...products.map((p) => {
    // a real retail barcode when the video carries one, otherwise the item number
    const code = p.codes.find((c) => gtinValid(c)) || p.codes[0];
    const fig = document.createElement("figure");
    const cap = document.createElement("figcaption");
    const strong = document.createElement("strong"); strong.textContent = p.name;
    cap.append(strong);
    fig.append(barcodeSvg(code), cap);
    return fig;
  }));
  $("drive").hidden = products.length === 0;
  $("drive-count").textContent = products.length ? `${products.length}` : "";
}

$("names").addEventListener("input", () => {
  const pasted = $("names").value.split(/\r?\n/).map(parseName).filter(Boolean);
  render(pasted.length ? pasted : fromUpload());
});
render(fromUpload());
