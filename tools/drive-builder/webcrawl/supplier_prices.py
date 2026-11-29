"""Supplier prices from the user's own price lists, for the private master file only (never the repo)."""
import os, glob, json, re, sys
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pf_builder.pricelist import _sheets, _columns, _text, source_label, file_brand, SHEET_BRANDS

PRICE = re.compile(r"(?i)price|cost|fob|\$|usd|wholesale|retail|msrp|each|per case|/cs|unit ?\$")
NOT_PRICE = re.compile(r"(?i)qty|quantity|cbm|weight|kg|pack|pkg|order|total|amount|upc|code|video|item|name|desc")

def prices(path):
    out = {}
    for sheet, rows in _sheets(path):
        cols = None
        heads = {}
        for row in rows:
            cells = [_text(v) for v in row]
            if cols is None:
                cols = _columns(row, sheet) if any(cells) else None
                if cols:
                    heads = {i: c for i, c in enumerate(cells) if c and PRICE.search(c) and not NOT_PRICE.search(c.replace("$", ""))}
                    heads.update({i: c for i, c in enumerate(cells) if c and re.search(r"(?i)price|cost|fob", c) and not re.search(r"(?i)video|link", c)})
                continue
            sku = re.sub(r"\s+", "", cells[cols["item"][0]] if cols["item"][0] < len(cells) else "").upper()
            if not sku: continue
            vals = []
            for i, h in heads.items():
                if i < len(cells) and re.fullmatch(r"\$?\s*\d{1,6}(\.\d{1,4})?", cells[i].replace(",", "")):
                    v = float(cells[i].replace("$", "").replace(",", ""))
                    if v > 0: vals.append(f"{re.sub(r'\\s+', ' ', h)}: {v:.2f}")
            if vals: out.setdefault(sku, "; ".join(vals))
    return out

if __name__ == "__main__":
    up = os.environ.get("PF_PRICELISTS", ".").rstrip("/") + "/"
    result = {}
    for f in sorted(glob.glob(up + "*.xls*")):
        p = Path(f)
        if "Jeeton" in f and f.endswith("081-1.xlsx"): continue  # identical duplicate upload
        ps = prices(p)
        result[source_label(p)] = ps
        print(f"{source_label(p):40s} {len(ps):5d} items priced", next(iter(ps.items()), ""))
    json.dump(result, open(os.path.join(os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl")), "supplier_prices.json"), "w"))
