"""xfireworks.com (Xtreme Fireworks, Caledonia WI). Product category pages are image galleries: each item's caption is
'Name | ITEMCODE' with a short effect description. No prices or videos on the site. Writes out/xfireworks.com.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked
from crawl import row, text, shots_of

def main():
    fetch = PoliteFetcher(delay=1.2, timeout=40, cache_dir=WORK + "/cache")
    pages = [u for u in re.findall(r"<loc>\s*([^<\s]+)", fetch("https://xfireworks.com/wp-sitemap-posts-page-1.xml"))
             if re.search(r"/(products|deals)/[^/]+/$", u)]
    seen, n = set(), 0
    with open(f"{WORK}/out/xfireworks.com.jsonl", "w") as fh:
        for u in pages:
            if not fetch.allowed(u): continue
            p = fetch(u)
            cat = text((re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p) or [0, ""])[1]) or u.rstrip("/").split("/")[-1]
            for img, title, summ in re.findall(r'(?is)<a href="([^"]+)" class="gallery-item-link[^"]*".*?slide-info-title">(.*?)</span>\s*<span class="slide-info-summary">(.*?)</span>', p):
                t = text(title)
                name, _, code = t.partition(" | ")
                name, code, desc = name.strip(), code.strip(), text(summ)
                if not name or (name, code) in seen: continue
                seen.add((name, code))
                fh.write(json.dumps(row(store="xfireworks.com", url=u, name=name, brand="", sku=code, upcs=[], price="", compare_at="",
                         currency="USD", category=cat, shots=shots_of(name, desc), duration="", description=desc[:600], video="",
                         image=img), ensure_ascii=False) + "\n"); n += 1
            print(u, n, flush=True)
    print(f"DONE xfireworks.com: {n} rows", flush=True)

if __name__ == "__main__":
    try: main()
    except Blocked as e: print("BLOCKED xfireworks.com:", e, flush=True)
