"""lpsfireworks.com (LPS Wholesale Fireworks, DFW TX). The catalogue page loads the site's own public JSON file
/lps_wholesale_fireworks_catalog.json: item number, description, brand code, case pack, case and piece prices.
price = piece price; case_price/case_pack kept as extra fields; brand codes kept raw in brand_code. Writes out/lpsfireworks.com.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked
from crawl import row, shots_of, SKIP_TITLE

if __name__ == "__main__":
    fetch = PoliteFetcher(delay=1.2, timeout=60, cache_dir=WORK + "/cache")
    try: d = json.loads(fetch("https://lpsfireworks.com/lps_wholesale_fireworks_catalog.json"))
    except Blocked as e: print("BLOCKED lpsfireworks.com", e); sys.exit()
    n, seen = 0, set()
    with open(f"{WORK}/out/lpsfireworks.com.jsonl", "w") as fh:
        for c in d.get("categories") or []:
            for p in c.get("products") or []:
                name = (p.get("itemDescription") or "").strip()
                sku = (p.get("itemNumber") or "").strip()
                if not name or SKIP_TITLE.search(name) or (sku, name) in seen: continue
                seen.add((sku, name))
                fmt = lambda v: f"{float(v):.2f}" if isinstance(v, (int, float)) and v > 0 else ""
                img = p.get("imagePlaceholder") or ""
                fh.write(json.dumps(row(store="lpsfireworks.com", url="https://lpsfireworks.com/catalog", name=name, brand="",
                         sku=sku, upcs=[], price=fmt(p.get("piecePrice")), compare_at="", currency="USD", category=c.get("category", ""),
                         shots=shots_of(name), duration="", description="", video="",
                         image=("https://lpsfireworks.com" + img) if img.startswith("/") else img, brand_code=p.get("brand", ""),
                         case_pack=p.get("casePack", ""), case_price=fmt(p.get("casePrice")),
                         price_note="piece price; case price in case_price"), ensure_ascii=False) + "\n"); n += 1
    print(f"DONE lpsfireworks.com: {n} rows")
