"""Ka-Boomers (NE/KS/MO/SD/IA stands) product galleries -> out/kaboomersfireworks.net.jsonl

'Our Products' pages (/largemultishot, /artilleryshells, ...) are FooGallery image galleries: each item is
<a href=image data-caption-title=NAME data-caption-desc=DESCRIPTION>. No prices, numbers or videos.
Usage: python3 sites/kaboomersfireworks.net.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked
from crawl import text, shots_of, duration_of

DOMAIN = "kaboomersfireworks.net"
BASE = "https://" + DOMAIN
NOT = {"about-us", "contact-us", "blog", "feed", "locations", "earning-opportunity", "firework-descriptions", "vip_coupons"}


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    home = fetch(BASE + "/")
    pages = sorted({p for p in re.findall(r'href="https://kaboomersfireworks\.net/([a-z]+)/?"', home) if p not in NOT})
    seen, n = set(), 0
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as fh:
        for pg in pages:
            u = f"{BASE}/{pg}"
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: print(f"  {u}: {e}", flush=True); continue
            h = re.search(r"(?is)<h1>(.*?)</h1>", p); cat = text(h.group(1)) if h else pg
            for img, t, d in re.findall(r'<a href="([^"]+)"[^>]*data-caption-title="([^"]*)"(?:[^>]*data-caption-desc="([^"]*)")?', p):
                name, desc = text(html.unescape(t)), text(html.unescape(d or ""))
                if not name or (name, cat) in seen: continue
                seen.add((name, cat))
                fh.write(json.dumps(dict(
                    store=DOMAIN, url=u, name=name, brand="", sku="", upcs=[], price="", compare_at="", currency="USD",
                    category=cat, shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600],
                    video="", image=img), ensure_ascii=False) + "\n")
                n += 1
            print(f"  {pg}: {n}", flush=True)
    print(f"DONE {DOMAIN}: {n} rows", flush=True)


if __name__ == "__main__":
    try: main()
    except Blocked as e: print(f"BLOCKED {DOMAIN}: {e}", flush=True)
