// Barcodes for the videos on a merchant's drive: from the last Upload-page list on this
// browser, or from pasted video file names. Scan them with the phone to test the TV.
import { barcodeSvg, gtinValid } from "./barcodes.js";

const $ = (id) => document.getElementById(id);

// The 52 videos on the test drive (made with the Upload page on Nov 29), by their file names.
const TEST_DRIVE = [
  "1003498__Angry Wife.mp4",
  "1003349__Bad Reputation.mp4",
  "1004129__Banana Bomb.mp4",
  "1004075__Birthday Blitz.mp4",
  "1004276__Blastastic.mp4",
  "1004366__Blazing Eagle.mp4",
  "1003698__Boxing King.mp4",
  "P5011__Bump Bear.mp4",
  "1004282__Chili Pepper Chaos.mp4",
  "1004015__Double Bubble.mp4",
  "1004374__Driving Forces.mp4",
  "1003894__Fire Thief.mp4",
  "1003685__Frenzy.mp4",
  "1004369__Frontier Master.mp4",
  "027736011414+L901__Garden In Spring.mp4",
  "1004314__Gorilla Jams.mp4",
  "805253151475__Gorilla Warfare.mp4",
  "805253153608__High Def.mp4",
  "1004071__Hillbilly Hero.mp4",
  "1004321__I Donut Care.mp4",
  "1004014__Kush King.mp4",
  "1004010__Lets Go Brandon.mp4",
  "BP2453__Light Brigade.mp4",
  "1004017__Mad Scientist.mp4",
  "1003655__Marine Life.mp4",
  "P5010__Mercurial Bee.mp4",
  "1004316__Milf.mp4",
  "805253320116__Mobsters.mp4",
  "1004367__Monumental Minds.mp4",
  "1004323__Mystic Willow.mp4",
  "1004322__Natures Rampage.mp4",
  "1004318__Neon Stripes.mp4",
  "HF702__Predator.mp4",
  "1004030__Push Your Limit.mp4",
  "1004324__Queen Kong.mp4",
  "1004279__Redneck Safari.mp4",
  "1004019__Reptile Dysfunction.mp4",
  "TGA766__Saturn Missles 100 shot.mp4",
  "TGA766__Saturn Missles 25 Shot.mp4",
  "TGA766__Saturn Missles 250 shot.mp4",
  "1004006__Second Amendment.mp4",
  "BP2778__Security Breach.mp4",
  "1004025__Slimy.mp4",
  "1004326__Spaz.mp4",
  "1004287__Tou Can Play.mp4",
  "1003654__Toxic.mp4",
  "1004281__Trippy Trails.mp4",
  "1004070__Trust Fund Baby.mp4",
  "1003294__Ultimate Warrior.mp4",
  "1004022__Western Green Mamba.mp4",
  "805253131293__Wreckless.mp4",
  "1003500__XOXO.mp4"
];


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
  render(pasted.length ? pasted : defaults());
});
function defaults() {
  const upload = fromUpload();
  return upload.length ? upload : TEST_DRIVE.map(parseName).filter(Boolean);
}
render(defaults());
