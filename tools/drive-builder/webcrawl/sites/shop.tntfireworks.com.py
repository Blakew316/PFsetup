"""TNT Supercenter online shop -> out/shop.tntfireworks.com.jsonl

Category pages /product/cat/<slug>?page=N list /product/<id>; a product page shows the name (h1-ish text after
'Back to Category'), 'Price: $x' (for the default store), 'Product Description' and an optional YouTube embed.
The numeric product id is TNT's own item number. No barcodes on this shop (www.tntfireworks.com has them).
Usage: python3 sites/shop.tntfireworks.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids
from crawl import text, shots_of, duration_of

DOMAIN = "shop.tntfireworks.com"
BASE = "https://" + DOMAIN
SKIP = {"gift-cards", "merchandise", "collections", "250-years", "celebrations", "halloween", "diwali", "big-thunder",
        "hot-items", "new-fireworks", "aerials", "ground-based", "novelties", "assortments-shows"}


def log(m): print(m, flush=True)


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    home = fetch(BASE + "/")
    cats = sorted(set(re.findall(r'href="/product/cat/([a-z0-9-]+)"', home)))
    leaf = [c for c in cats if c not in SKIP] + [c for c in cats if c in SKIP and c not in ("gift-cards", "merchandise")]
    pcat = {}
    for c in leaf:
        page = 1
        while page < 40:
            u = f"{BASE}/product/cat/{c}" + (f"?page={page}&query=" if page > 1 else "")
            if not fetch.allowed(u): break
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: log(f"  {u}: {e}"); break
            ids = re.findall(r'href="/product/(\d+)"', p)
            new = [i for i in dict.fromkeys(ids)]
            for i in new: pcat.setdefault(i, c)
            if not new or f"page={page + 1}&" not in html.unescape(p): break
            page += 1
        log(f"  cat {c}: total ids {len(pcat)}")
    n = 0
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as fh:
        for pid, c in sorted(pcat.items()):
            u = f"{BASE}/product/{pid}"
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: log(f"  {u}: {e}"); continue
            body = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", p)
            t = text(body)
            m = re.search(r"Back to Category\s+(.+?)\s+Price:\s*\$?\s*([0-9.,]+)", t)
            name = m.group(1).strip() if m else ""
            if not name:
                h = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p); name = text(h.group(1)) if h else ""
            if not name: continue
            price = m.group(2).replace(",", "") if m else ""
            d = re.search(r"Product Description\s+(.*?)\s+(?:Add to Cart|Stocked in|Product Reviews)", t)
            desc = d.group(1).strip() if d else ""
            yt = list(dict.fromkeys(youtube_ids(p)))
            img = re.search(r'og:image"\s+content="([^"]+)"', p)
            if not img:
                img = re.search(r'<img[^>]+src="([^"]+/products?/[^"]+)"', p)
            row = dict(store=DOMAIN, url=u, name=html.unescape(name), brand="TNT Fireworks", sku=pid, upcs=[],
                       price=price, compare_at="", currency="USD", category=c.replace("-", " ").title(),
                       shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600],
                       video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "",
                       image=img.group(1) if img else "")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n"); fh.flush(); n += 1
            if n % 100 == 0: log(f"  {n} products")
    log(f"DONE {DOMAIN}: {n} rows")


if __name__ == "__main__":
    try: main()
    except Blocked as e: print(f"BLOCKED {DOMAIN}: {e}", flush=True)
