"""Fireworks Over America (NetSuite SuiteCommerce): the store's own item search API, details fieldset.
robots.txt asks Crawl-Delay: 20, so this uses a 20 s delay (8 requests for ~750 items).
Prices: the API marks ispricevisible=false for anonymous visitors (wholesale, login to see price), so price is left empty."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, re, sys
sys.path.insert(0, _DRIVE_BUILDER)
sys.path.insert(0, _HERE_PARENT)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids, canonical_brand
from crawl import text, shots_of, duration_of, codes_in, CACHE

D = "www.fireworksoveramerica.com"
OUT = f"{_WORK}/out/{D}.jsonl"
API = f"https://{D}/api/items?c=1134611&country=US&currency=USD&fieldset=details&language=en&limit=100&offset={{}}"

def clean(s):
    s = text(s or "")
    return "" if s in ("", "\xa0") else s

def main():
    fetch = PoliteFetcher(delay=20, timeout=60, cache_dir=CACHE)
    items, off, total = [], 0, None
    try:
        while total is None or off < total:
            u = API.format(off)
            if not fetch.allowed(u): print("disallowed", u); break
            d = json.loads(fetch(u))
            total = d.get("total") or 0
            batch = d.get("items") or []
            items += batch
            print(f"offset {off}: {len(batch)} (total {total})", flush=True)
            if not batch: break
            off += len(batch)
    except Blocked as e:
        print("BLOCKED", e)
    n = 0
    seen = set()
    with open(OUT, "w") as fh:
        for it in items:
            if it.get("internalid") in seen: continue
            seen.add(it.get("internalid"))
            html_desc = it.get("storedetaileddescription") or ""
            desc = clean(html_desc) or clean(it.get("storedescription")) or clean(it.get("custitem_foa_store_description"))
            name = clean(it.get("storedisplayname2")) or clean(it.get("displayname")) or clean(it.get("pagetitle"))
            vid = ""
            if it.get("custitem_vimeo_id"):
                vid = "https://vimeo.com/" + str(it["custitem_vimeo_id"]).strip()
            else:
                yt = youtube_ids(html_desc)
                m = re.search(r"player\.vimeo\.com/video/(\d+)", html_desc)
                vid = f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else (f"https://vimeo.com/{m.group(1)}" if m else "")
            ups = []
            for k, v in it.items():
                if re.search(r"(?i)upc|gtin|barcode|ean", k) and isinstance(v, (str, int)):
                    c = normalize_gtin(str(v))
                    if c and c not in ups: ups.append(c)
            ups += [c for c in codes_in(desc) if c not in ups]
            imgs = (it.get("itemimages_detail") or {}).get("urls") or []
            cats = clean(it.get("custitem_categories"))
            row = dict(store=D, url=f"https://{D}/{it.get('urlcomponent')}" if it.get("urlcomponent") else "",
                       name=name, brand=canonical_brand(clean(it.get("custitem_foa_webstore_brand"))),
                       sku=str(it.get("itemid") or "").strip(), upcs=ups, price="", compare_at="", currency="USD",
                       category=cats, shots=shots_of(name, desc), duration=duration_of(desc),
                       description=desc[:600], video=vid, image=imgs[0]["url"] if imgs else "",
                       pack=it.get("custitem_bpc_packconfig") or "")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n"); n += 1
    print(f"DONE {D}: {n} rows")

if __name__ == "__main__":
    main()
