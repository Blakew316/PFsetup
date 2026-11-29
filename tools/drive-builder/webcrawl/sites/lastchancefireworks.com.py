"""lastchancefireworks.com (RAIN POS shop): product pages /shop/<Category>/p/<Name>.htm from the sitemap.
The page's pricing widget attribute (:pslrs) carries price, sku and UPC. Writes out/lastchancefireworks.com.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids
from crawl import row, text, shots_of, duration_of

def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    urls = [u for u in re.findall(r"<loc>\s*([^<\s]+)", fetch("https://lastchancefireworks.com/sitemap.xml")) if "/p/" in u]
    urls = list(dict.fromkeys(html.unescape(u) for u in urls))
    print(len(urls), "product URLs", flush=True)
    n = 0
    with open(f"{WORK}/out/lastchancefireworks.com.jsonl", "w") as fh:
        for i, u in enumerate(urls, 1):
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: print(" ", u, e, flush=True); continue
            name = html.unescape(re.sub(r"<[^>]+>", "", (re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p) or [0, ""])[1])).strip()
            if not name: continue
            m = re.search(r':pslrs="([^"]*)"', p)
            vs = json.loads(html.unescape(m.group(1))) if m else []
            ups, sku, price = [], "", ""
            for v in vs:
                c = normalize_gtin(str(v.get("upc") or ""))
                if c and c not in ups: ups.append(c)
                sku = sku or str(v.get("sku") or v.get("manufacturer_id") or "")
                if not price and v.get("price"): price = f"{float(v['price']):.2f}"
            img = (re.search(r'href="(https://media\.rainpos\.com/[^"]+)"', p) or [0, ""])[1]
            cat = urllib_cat = re.sub(r"-", " ", u.split("/shop/")[1].split("/p/")[0])
            dm = re.search(r'(?is)id="productDescription"[^>]*>(.*?)</div>', p) or re.search(r'(?is)class="[^"]*product-description[^"]*"[^>]*>(.*?)</div>', p)
            desc = text(dm.group(1)) if dm else ""
            yt = list(dict.fromkeys(youtube_ids(p)))
            fh.write(json.dumps(row(store="lastchancefireworks.com", url=u, name=name, brand="", sku=sku, upcs=ups, price=price,
                     compare_at="", currency="USD", category=cat, shots=shots_of(name, desc), duration=duration_of(desc),
                     description=desc[:600], video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "", image=img),
                     ensure_ascii=False) + "\n"); n += 1
            if i % 100 == 0: print(f"  {i} pages, {n} rows", flush=True)
    print(f"DONE lastchancefireworks.com: {n} rows", flush=True)

if __name__ == "__main__":
    try: main()
    except Blocked as e: print("BLOCKED lastchancefireworks.com:", e, flush=True)
