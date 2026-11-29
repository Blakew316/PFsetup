"""Rizer Fireworks (western PA) catalogue -> out/www.rizerfireworks.com.jsonl

No product pages: each category page (/<category>.cfm) lists every product in a block with
.name, .description, .price-new, 'Product ID: N' (the site's own id, not a maker number) and a per-product
'See Video' YouTube link. Usage: python3 sites/www.rizerfireworks.com.py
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

DOMAIN = "www.rizerfireworks.com"
BASE = "https://" + DOMAIN
NOT_CAT = re.compile(r"directions|hours|index|notes|fireworks-near|specials")


def log(m): print(m, flush=True)


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    home = fetch(BASE + "/")
    cats = sorted({c for c in re.findall(r'href="https://www\.rizerfireworks\.com/([a-z0-9-]+)\.cfm"', home) if not NOT_CAT.search(c)})
    seen, n = set(), 0
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as fh:
        for c in cats:
            u = f"{BASE}/{c}.cfm"
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: log(f"  {u}: {e}"); continue
            blocks = re.split(r'<div class="left">', p)[1:]
            for b in blocks:
                nm = re.search(r'<div class="name"><a name="(\d+)">(.*?)</a>', b, re.S)
                if not nm: continue
                pid, name = nm.group(1), text(nm.group(2))
                if pid in seen: continue
                seen.add(pid)
                desc = text((re.search(r'<div class="description">(.*?)</div>', b, re.S) or [None, ""])[1])
                price = (re.search(r'class="price-new">\s*\$?([0-9.,]+)', b) or [None, ""])[1].replace(",", "")
                img = re.search(r'<div class="image"><a href="([^"]+)"', b)
                yt = list(dict.fromkeys(youtube_ids(b)))
                fh.write(json.dumps(dict(
                    store=DOMAIN, url=f"{u}#{pid}", name=html.unescape(name), brand="", sku="", upcs=[], price=price,
                    compare_at="", currency="USD", category=c.replace("-", " ").title(), shots=shots_of(name, desc),
                    duration=duration_of(desc), description=desc[:600],
                    video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "",
                    image=img.group(1) if img else "", site_id=pid), ensure_ascii=False) + "\n")
                n += 1
            log(f"  {c}: {n} so far")
    log(f"DONE {DOMAIN}: {n} rows")


if __name__ == "__main__":
    try: main()
    except Blocked as e: print(f"BLOCKED {DOMAIN}: {e}", flush=True)
