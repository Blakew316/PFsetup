"""Miva Merchant shops (nhpyro.com = Stateline Fireworks NH, connfireworks.com = Dapkus CT).
The site's own 'all products' listing (product-list.html?Per_Page=-1) gives name, price, image and link;
each product page adds the product code as printed, description and an embedded demo video.
Usage: python3 sites/_miva.py <www.domain> <store>   (writes out/<store>.jsonl)"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import collections, html, json, re, sys, urllib.parse
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids
from crawl import row, text, shots_of, duration_of, codes_in, SKIP_TITLE

def main(host, store):
    fetch = PoliteFetcher(delay=1.2, timeout=60, cache_dir=WORK + "/cache")
    base = f"https://{host}"
    lst = fetch(base + "/product-list.html?Category_Code=&Product_Code=&Search=&Sort_By=disp_order&Per_Page=-1")
    items = []
    for blk in re.findall(r'(?is)<div class="column[^"]*category-product">(.*?)</div>\s*(?=<div class="column[^"]*category-product"|</div>)', lst):
        a = re.search(r'href="([^"]+)" title="([^"]*)"', blk)
        if not a: continue
        pr = re.search(r"<strong>\s*\$([\d,.]+)", blk)
        img = re.search(r'<img src="([^"]+)"', blk)
        items.append((html.unescape(a.group(1)), html.unescape(a.group(2)).strip(), pr.group(1).replace(",", "") if pr else "",
                      urllib.parse.urljoin(base + "/", img.group(1)) if img else ""))
    items = list({i[0]: i for i in items}.values())
    print(f"{host}: {len(items)} products listed", flush=True)
    rows = []
    for k, (u, name, price, img) in enumerate(items, 1):
        if SKIP_TITLE.search(name): continue
        sku, desc, yt = "", "", []
        try:
            if fetch.allowed(u):
                p = fetch(u)
                m = re.search(r'name="Product_Code" value="([^"]+)"', p)
                sku = html.unescape(m.group(1)) if m else ""
                dm = re.search(r'(?is)<div[^>]+(?:id|class)="[^"]*(?:product-description|prod-desc|js-product-description)[^"]*"[^>]*>(.*?)</div>', p)
                desc = text(dm.group(1)) if dm else ""
                yt = list(dict.fromkeys(youtube_ids(p)))
        except Blocked: raise
        except Exception as e: print("  ", u, e, flush=True)
        rows.append(row(store=store, url=u, name=name, brand="", sku=sku, upcs=codes_in(desc), price=price, compare_at="",
                        currency="USD", category="", shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600],
                        video="", image=img, _yt=yt))
        if k % 100 == 0: print(f"  {k}/{len(items)}", flush=True)
    return rows

if __name__ == "__main__":
    host, store = sys.argv[1:3]
    rows, status = [], "DONE"
    try: rows = main(host, store)
    except Blocked as e: status = f"BLOCKED ({e})"
    yc = collections.Counter(y for r in rows for y in r["_yt"])
    with open(f"{WORK}/out/{store}.jsonl", "w") as fh:
        for r in rows:
            own = [y for y in r.pop("_yt") if yc[y] <= 3]
            if len(own) == 1: r["video"] = f"https://www.youtube.com/watch?v={own[0]}"
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{status} {store}: {len(rows)} rows", flush=True)
