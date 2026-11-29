"""allstarfireworks.net (Duda site, Sioux Falls SD): one 'dynamic page' per product listed in the sitemap.
Fields come from the page's data bindings (Item Name, Category, Brand, Shots, Seconds, Item #, Description) and the
page's own YouTube embed. Writes out/allstarfireworks.net.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import collections, html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids, canonical_brand
from crawl import row, text, codes_in

def main():
    fetch = PoliteFetcher(delay=1.2, timeout=40, cache_dir=WORK + "/cache")
    urls = [html.unescape(u) for u in re.findall(r"<loc>\s*([^<\s]+)", fetch("https://www.allstarfireworks.net/sitemap.xml"))]
    urls = [u for u in dict.fromkeys(urls) if re.search(r"allstarfireworks\.net/[^/]+/[^/]+$", u)]
    print(len(urls), "item pages", flush=True)
    rows = []
    for i, u in enumerate(urls, 1):
        if not fetch.allowed(u): continue
        try: p = fetch(u)
        except Blocked: raise
        except Exception as e: print(" ", u, e, flush=True); continue
        b = {}
        for k, v in re.findall(r'(?is)data-inline-binding="dynamic_page_collection\.([^"]+)"[^>]*>(.*?)</span>', p):
            b.setdefault(k.strip().lower(), text(v))
        name = b.get("item name", "")
        if not name: continue
        desc = b.get("description", "")
        img = (re.search(r'(?is)<meta property="og:image" content="([^"]+)"', p) or [0, ""])[1]
        rows.append(row(store="allstarfireworks.net", url=u, name=name, brand=canonical_brand(b.get("brand", "")),
                        sku=b.get("item #", "") or b.get("item number", ""), upcs=codes_in(desc), price=b.get("price", "").lstrip("$"),
                        compare_at="", currency="USD", category=b.get("category", ""), shots=re.sub(r"\D.*", "", b.get("shots", "")),
                        duration=b.get("seconds", "") and b.get("seconds") + " sec", description=desc[:600], video="", image=img,
                        case_pack=b.get("case pack", ""), _yt=list(dict.fromkeys(youtube_ids(p)))))
        if i % 100 == 0: print(f"  {i}/{len(urls)}, {len(rows)} rows", flush=True)
    return rows

if __name__ == "__main__":
    rows, st = [], "DONE"
    try: rows = main()
    except Blocked as e: st = f"BLOCKED ({e})"
    yc = collections.Counter(y for r in rows for y in r["_yt"])
    with open(f"{WORK}/out/allstarfireworks.net.jsonl", "w") as fh:
        for r in rows:
            own = [y for y in r.pop("_yt") if yc[y] <= 3]
            if len(own) == 1: r["video"] = f"https://www.youtube.com/watch?v={own[0]}"
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{st} allstarfireworks.net: {len(rows)} rows", flush=True)
