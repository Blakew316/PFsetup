"""Fill empty prices from already-cached pages (no network): WooCommerce JSON-LD puts the price in
offers[].priceSpecification as a LIST, which crawl.py's offer_price() misses; also falls back to <p class="price">.
Usage: python3 sites/_fix_prices.py <domain> [...]   (rewrites out/<domain>.jsonl in place)
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import hashlib, html, json, re, sys
from pathlib import Path
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from crawl import ld_products


def cached(url):
    p = Path(WORK + "/cache") / (hashlib.sha256(url.encode()).hexdigest()[:32] + ".txt")
    return p.read_text(encoding="utf-8") if p.exists() else ""


def price_of(page):
    for d in ld_products(page):
        offers = d.get("offers"); offers = offers if isinstance(offers, list) else [offers]
        for o in offers:
            if not isinstance(o, dict): continue
            ps = o.get("priceSpecification"); ps = ps if isinstance(ps, list) else [ps]
            for s in ps:
                if isinstance(s, dict) and s.get("price") not in (None, ""): return str(s["price"])
    m = re.search(r'(?s)<p class="price">(.*?)</p>', page)
    if m:
        amts = re.findall(r"</span>\s*([0-9][0-9,]*\.?\d*)", m.group(1))
        if amts: return amts[-1].replace(",", "")
    return ""


for dom in sys.argv[1:]:
    f = Path(f"{WORK}/out/{dom}.jsonl")
    rows = [json.loads(l) for l in f.open()]
    fixed = 0
    for r in rows:
        if not r.get("price"):
            p = price_of(cached(r["url"]))
            if p: r["price"] = p; r["currency"] = r.get("currency") or "USD"; fixed += 1
    f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(dom, len(rows), "prices filled:", fixed)
