"""Files the user downloaded and uploaded: Superior price list (CSV), Shogun 2027 catalogue (PDF),
fireworks.us Warehouse A catalogue (PDF). Writes staged rows to crawl/out/user-*.jsonl."""
import csv, json, re, subprocess, sys, os
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from pf_builder.sources import normalize_gtin
U = os.environ.get("PF_UPLOADS", ".").rstrip("/") + "/"
OUT = os.path.join(os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl")), "out") + "/"
row = lambda **k: {"store": "", "url": "", "name": "", "brand": "", "sku": "", "upcs": [], "price": "", "compare_at": "",
                   "currency": "USD", "category": "", "shots": "", "duration": "", "description": "", "video": "", "image": "", **k}

# ---------- Superior wholesale price list ----------
MAKER_CODE = re.compile(r"^(BP|BPA|RA|MM|KM|WC|P|CE|SW|SVR|LBM|SP|SPT|IMA|TG|BM|G\d|X)\d")
SKIP_CAT = {"Accessories", "Promotional Gear", "Confetti Cannons", "Ready-to-Go Shows™"}
n = 0
with open(OUT + "user-superior-2026.jsonl", "w") as out:
    for r in csv.DictReader(open(U + "c991b863-superiorfireworks-wholesale-pricelist.csv", encoding="utf-8-sig")):
        code = (r.get("Item Number") or "").strip()
        if not code or not r.get("Item Name") or r.get("Category") in SKIP_CAT or code == "GDTEST": continue
        maker = code[1:] if len(code) > 3 and MAKER_CODE.match(code[1:]) else ""   # "KBP2458" -> "BP2458"
        pack = re.sub(r"^Case Pack:\s*", "", r.get("Case Pack") or "")
        out.write(json.dumps(row(store="superiorfireworks.com-pricelist-2026", url="https://www.superiorfireworks.com/wholesale/",
            name=r["Item Name"].strip(), brand=(r.get("Brand") or "").strip(), sku=maker, category=r.get("Category", ""),
            shots=(re.search(r"(\d+)-?\s*Shot", r["Item Name"], re.I) or [None, ""])[1],
            price=r.get("Price", ""), price_note=f"wholesale CASE price ({pack}); per {r.get('Unit') or 'unit'} {r.get('Price/Unit') or ''}",
            store_sku=code, stock=r.get("Stock Status", ""))) + "\n"); n += 1
print("superior", n)

# ---------- Shogun 2027 catalogue: two products side by side per page ----------
CODE_LINE = re.compile(r"^\s*([A-Z]{1,5}-?\d{2,5}[A-Z]{0,2}(?:\s*\((?:NH|S)\))?)\s*$")
UPC = re.compile(r"(?<!\d)(\d)\s+(\d{5})\s+(\d{5})\s+(\d)(?!\d)")
def half(page, x0, w):
    return subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), "-x", str(x0), "-y", "0", "-W", str(w), "-H", "596",
                           "shogun.pdf", "-"], capture_output=True, text=True).stdout
pages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", "shogun.pdf"], capture_output=True, text=True).stdout).group(1))
n = 0; seen = set()
with open(OUT + "user-shogun-2027.jsonl", "w") as out:
    for p in range(1, pages + 1):
        for x0 in (0, 198):
            t = half(p, x0, 199)
            if "SIZE:" not in t and "PACKING" not in t: continue
            lines = t.splitlines()
            starts = [i for i, l in enumerate(lines) if CODE_LINE.match(l)]
            for k, s in enumerate(starts):
                block = lines[s: starts[k + 1] if k + 1 < len(starts) else len(lines)]
                text = "\n".join(block)
                if "SIZE:" not in text and "PACKING" not in text: continue
                code = CODE_LINE.match(block[0]).group(1).replace(" ", "")
                name_lines = []
                for l in block[1:]:
                    if re.match(r"\s*(SIZE|SHOTS|PACKING|CBM|GROSS|NEC|EX)", l) or not l.strip():
                        if name_lines: break
                        continue
                    name_lines.append(l.strip())
                name = re.sub(r"\s+", " ", " ".join(name_lines)).strip()
                ups = []
                for m in UPC.finditer(text):
                    c = normalize_gtin("".join(m.groups()))
                    if c and c not in ups: ups.append(c)
                perf = re.search(r"PERFORMANCE\s*\n(.*?)(?:VIEW VIDEO|\n\s*\d\s+\d{5}\s+\d{5}|\Z)", text, re.S)
                desc = re.sub(r"\s+", " ", perf.group(1)).strip() if perf else ""
                key = (code, name)
                if not name or key in seen: continue
                seen.add(key)
                out.write(json.dumps(row(store="shogunvulcan.com-catalog-2027", url="https://www.shogunvulcan.com", name=name.title(),
                    brand="Shogun Fireworks", sku=code, upcs=ups, shots=(re.search(r"SHOTS:\s*(\d+)", text) or [None, ""])[1],
                    category="", description=desc[:600], pack=(re.search(r"PACKING:\s*(\S+)", text) or [None, ""])[1],
                    catalog_page=p)) + "\n"); n += 1
print("shogun", n)

# ---------- fireworks.us Warehouse A: four products across each page ----------
n = 0
with open(OUT + "user-fireworksus-warehouse-a.jsonl", "w") as out:
    for p in range(2, 30):
        for x0 in (0, 198, 396, 594):
            t = subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), "-x", str(x0), "-y", "0", "-W", "198", "-H", "612",
                                "warehouse.pdf", "-"], capture_output=True, text=True).stdout
            for m in re.finditer(r"(?s)(.*?)SKU:\s*(\w+)\s*Our Price:\s*\$([\d,.]+)", t):
                body = m.group(1).strip().split("\n\n")
                name = re.sub(r"\s+", " ", body[0]).strip() if body else ""
                name = re.sub(r"(?i)(Warehouse A|Fireworks\.us Catalog|Page \d+)", "", name).strip(" -")
                rest = re.sub(r"\s+", " ", " ".join(body[1:]))
                if not name or len(name) > 80: continue
                out.write(json.dumps(row(store="fireworks.us-warehouse-a-2026", url="https://www.fireworks.us", name=name.title(),
                    price=m.group(3).replace(",", ""), price_note="list price as printed (fireworks.us)",
                    duration=(re.search(r"Duration:\s*([^.]+?(?:sec|min)[^.]*)", rest, re.I) or [None, ""])[1],
                    shots=(re.search(r"(\d+)\s*-?\s*SHOTS?", name, re.I) or [None, ""])[1],
                    description=rest[:600], store_sku=m.group(2))) + "\n"); n += 1
print("warehouse-a", n)
