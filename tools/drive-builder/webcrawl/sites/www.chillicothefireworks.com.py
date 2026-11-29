"""Chillicothe Fireworks (Ohio; Legend Web Works site) -> out/www.chillicothefireworks.com.jsonl

Category pages /products/<cat>/ list tiles linking /products/listing/<slug>; the detail page shows the name,
'Categories' (subcategory spans, e.g. 'Raccoon Brand', '500 Gram'), 'Price' and usually one YouTube embed.
Usage: python3 sites/www.chillicothefireworks.com.py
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

DOMAIN = "www.chillicothefireworks.com"
BASE = "https://" + DOMAIN
PROMO = re.compile(r"(?i)sale|buy 1|new for|brand")


def log(m): print(m, flush=True)


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    top = fetch(BASE + "/products/")
    cats = sorted(set(re.findall(r'href="https://www\.chillicothefireworks\.com/products/([a-z0-9-]+)/"', top)))
    slugs = {}
    for c in cats:
        u = f"{BASE}/products/{c}/"
        if not fetch.allowed(u): continue
        try: p = fetch(u)
        except Blocked: raise
        except Exception as e: log(f"  {u}: {e}"); continue
        for s in re.findall(r'href="https://www\.chillicothefireworks\.com/products/listing/([^"?]+)', p):
            slugs.setdefault(s, c)
        log(f"  {c}: {len(slugs)} products so far")
    n = 0
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as fh:
        for s in sorted(slugs):
            u = f"{BASE}/products/listing/{s}"
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: log(f"  {u}: {e}"); continue
            t = text(re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", p))
            m = re.search(r"Back to Products\s+(.+?)\s+Categories", t)
            name = m.group(1).strip() if m else ""
            if not name: continue
            cats = [text(x) for x in re.findall(r'spanSubcategoryDisplayHeader">([^<]+)<', p)]
            pr = re.search(r"\bPrice\s+\$?([0-9][0-9.,]*)", t)
            brand = next((c[:-6].strip() for c in cats if c.lower().endswith(" brand")), "")
            yt = list(dict.fromkeys(youtube_ids(p)))
            img = re.search(r'src="(https://www\.chillicothefireworks\.com/media/products/[^"]+)"', p)
            fh.write(json.dumps(dict(
                store=DOMAIN, url=u, name=html.unescape(name), brand=brand, sku="", upcs=[],
                price=pr.group(1).replace(",", "") if pr else "", compare_at="", currency="USD",
                category=" / ".join(c for c in cats if not PROMO.search(c)) or slugs[s].replace("-", " ").title(),
                shots=shots_of(name), duration="", description="",
                video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "",
                image=img.group(1).replace(" ", "%20") if img else ""), ensure_ascii=False) + "\n")
            n += 1
    log(f"DONE {DOMAIN}: {n} rows")


if __name__ == "__main__":
    try: main()
    except Blocked as e: print(f"BLOCKED {DOMAIN}: {e}", flush=True)
