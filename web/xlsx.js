// Minimal .xlsx reader: first worksheet → array of rows of strings.
// Avoids a heavyweight spreadsheet library; uses the browser's own zip inflater.

export async function readXlsx(file) {
  const buf = new Uint8Array(await file.arrayBuffer());
  const entries = listZip(buf);
  const text = async (name) => {
    const e = entries.get(name);
    return e ? new TextDecoder().decode(await inflate(buf, e)) : null;
  };
  const xml = (s) => new DOMParser().parseFromString(s, "application/xml");

  const shared = [];
  const sst = await text("xl/sharedStrings.xml");
  if (sst) for (const si of xml(sst).getElementsByTagName("si")) {
    shared.push([...si.getElementsByTagName("t")].map((t) => t.textContent).join(""));
  }

  // First sheet in workbook order.
  let sheetPath = "xl/worksheets/sheet1.xml";
  const wb = await text("xl/workbook.xml");
  const rels = await text("xl/_rels/workbook.xml.rels");
  if (wb && rels) {
    const first = xml(wb).getElementsByTagName("sheet")[0];
    const rid = first?.getAttribute("r:id") || first?.getAttributeNS("http://schemas.openxmlformats.org/officeDocument/2006/relationships", "id");
    const rel = [...xml(rels).getElementsByTagName("Relationship")].find((r) => r.getAttribute("Id") === rid);
    if (rel) {
      const target = rel.getAttribute("Target").replace(/^\//, "");
      sheetPath = target.startsWith("xl/") ? target : "xl/" + target;
    }
  }
  const sheet = await text(sheetPath);
  if (!sheet) throw new Error("No worksheet found in this file.");

  const rows = [];
  for (const row of xml(sheet).getElementsByTagName("row")) {
    const out = [];
    for (const c of row.getElementsByTagName("c")) {
      const col = colIndex(c.getAttribute("r") || "");
      const type = c.getAttribute("t");
      let value = "";
      if (type === "s") value = shared[Number(c.getElementsByTagName("v")[0]?.textContent)] ?? "";
      else if (type === "inlineStr") value = [...c.getElementsByTagName("t")].map((t) => t.textContent).join("");
      else value = c.getElementsByTagName("v")[0]?.textContent ?? "";
      out[col >= 0 ? col : out.length] = value;
    }
    rows.push(Array.from(out, (v) => (v ?? "").toString().trim()));
  }
  return rows;
}

function colIndex(ref) {
  const letters = ref.replace(/\d+/g, "");
  if (!letters) return -1;
  let n = 0;
  for (const ch of letters) n = n * 26 + (ch.charCodeAt(0) - 64);
  return n - 1;
}

function listZip(buf) {
  const view = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  let eocd = -1;
  for (let i = buf.length - 22; i >= Math.max(0, buf.length - 65557); i--) {
    if (view.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  }
  if (eocd < 0) throw new Error("This isn't a valid .xlsx file.");
  const count = view.getUint16(eocd + 10, true);
  let p = view.getUint32(eocd + 16, true);
  const entries = new Map();
  for (let i = 0; i < count; i++) {
    if (view.getUint32(p, true) !== 0x02014b50) break;
    const method = view.getUint16(p + 10, true);
    const size = view.getUint32(p + 20, true);
    const nameLen = view.getUint16(p + 28, true), extraLen = view.getUint16(p + 30, true), commentLen = view.getUint16(p + 32, true);
    const local = view.getUint32(p + 42, true);
    const name = new TextDecoder().decode(buf.subarray(p + 46, p + 46 + nameLen));
    entries.set(name, { method, size, local });
    p += 46 + nameLen + extraLen + commentLen;
  }
  return entries;
}

async function inflate(buf, { method, size, local }) {
  const view = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  const start = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
  const data = buf.subarray(start, start + size);
  if (method === 0) return data;
  if (method !== 8) throw new Error("Unsupported compression in this spreadsheet.");
  const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}
