"""gogofireworks.com (Golf Ball Outlet & Fireworks Mega Store, Hardeeville SC; nopCommerce).
Sitemap URLs; a page is a product when it has the product-essential block. Name, short description, price, image,
YouTube embed in the description. Golf items are skipped. Writes out/gogofireworks.com.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids
from crawl import row, text, shots_of, duration_of, codes_in, sku_in, SKIP_TITLE

def main():
    fetch = PoliteFetcher(delay=1.2, timeout=40, cache_dir=WORK + "/cache")
    urls = [html.unescape(u) for u in re.findall(r"<loc>\s*([^<\s]+)", fetch("https://www.gogofireworks.com/sitemap.xml"))]
    urls = [u for u in dict.fromkeys(urls) if not re.search(r"(?i)golf|ball|/blog|/news|contactus|search", u)]
    print(len(urls), "urls", flush=True)
    n = 0
    with open(f"{WORK}/out/gogofireworks.com.jsonl", "w") as fh:
        for i, u in enumerate(urls, 1):
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: print(" ", u, e, flush=True); continue
            if "product-essential" not in p: continue
            name = text((re.search(r"(?is)class=\"?product-name\"?>\s*<h[12][^>]*>(.*?)</h[12]>", p) or [0, ""])[1])
            if not name or SKIP_TITLE.search(name) or re.search(r"(?i)golf", name): continue
            price = (re.search(r"(?is)class=\"?price-value-\d+\"?>\s*\$\s*([\d,]+\.\d\d)", p) or [0, ""])[1].replace(",", "")
            sd = (re.search(r"(?is)class=\"?short-description\"?>(.*?)</div>", p) or [0, ""])[1]
            fd = (re.search(r"(?is)class=\"?full-description\"?[^>]*>(.*?)</div>", p) or [0, ""])[1]
            desc = text(sd + " " + fd)
            img = (re.search(r"data-full-image-url=\"?([^\s\">]+)", p) or [0, ""])[1]
            yt = list(dict.fromkeys(youtube_ids(sd + fd)))
            cat = text((re.search(r"(?is)class=\"?breadcrumb\"?.*?<li>.*?</li>\s*<li>(.*?)</li>", p) or [0, ""])[1])
            fh.write(json.dumps(row(store="gogofireworks.com", url=u, name=name, brand="", sku=sku_in(desc), upcs=codes_in(desc),
                     price=price, compare_at="", currency="USD", category=cat, shots=shots_of(name, desc), duration=duration_of(desc),
                     description=desc[:600], video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "", image=img),
                     ensure_ascii=False) + "\n"); n += 1
            if i % 100 == 0: print(f"  {i}/{len(urls)}, {n} rows", flush=True)
    print(f"DONE gogofireworks.com: {n} rows", flush=True)

if __name__ == "__main__":
    try: main()
    except Blocked as e: print("BLOCKED gogofireworks.com:", e, flush=True)
