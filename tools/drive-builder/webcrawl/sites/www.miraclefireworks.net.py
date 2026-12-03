"""Miracle Fireworks (Miracle Trading, Liuyang) catalogue -> out/www.miraclefireworks.net.jsonl

The maker's own site lists every item by category (/a/Products/<category>/, paged as list_<n>_<page>.html).
Each product page (/a/Products/<category>/<yyyy>/<mmdd>/<id>.html) shows the name (<h1>), a labelled list
(Item Number, Packing, Duration, Shots, Performance) and the maker's own demo file (<source src="/mp4/<item>.mp4">).
The item number is printed on the box; barcodes are not shown (derive_upcs.py spells Miracle's from the item number).
"2027 New Items" sits at /a/Products/2025_New_Products/ (the path kept last season's name); an item listed there
and under its own category is written once, with the category it belongs to.
Usage: python3 sites/www.miraclefireworks.net.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
sys.path.insert(0, _DRIVE_BUILDER)
from pf_builder.sources import PoliteFetcher, Blocked

WORK = _WORK
DOMAIN = "www.miraclefireworks.net"
BASE = "https://" + DOMAIN
NEW_ITEMS = "2025_New_Products"
SKIP = {"Fireworks_Effects", "Miracle_Promotional_items"}  # effect samples; flags, banners, pens and T-shirts
# The pro line (MPL item numbers) is sold for electric firing, not to consumers: its rows are kept for the
# master file but marked, and to_db.records() leaves rows with a pro fireworks_class out of the database.
PRO_LINE = re.compile(r"(?i)pro[\s_]*lines?")


def log(m): print(m, flush=True)


def field(page, label):
    """The value after "<label>：" in the page's labelled list ("N/A" counts as empty)."""
    m = re.search(rf"(?is)>\s*{label}\s*[：:]\s*(.*?)</p>", page)
    v = html.unescape(re.sub(r"<[^>]+>", " ", m.group(1))) if m else ""
    v = re.sub(r"\s+", " ", v).strip()
    return "" if v.upper() in ("N/A", "NA", "-") else v


def categories(fetch):
    home = fetch(BASE + "/a/Products/")
    cats = {}
    for slug, label in re.findall(r'href="/a/Products/([^/"]+)/"[^>]*>\s*([^<]+?)\s*<', home):
        if slug not in SKIP: cats.setdefault(slug, html.unescape(label).strip())
    return cats


def product_links(fetch, slug):
    """Every product page a category lists, following its list_<n>_<page>.html pages."""
    base = f"{BASE}/a/Products/{slug}/"
    todo, seen, links = [base], set(), []
    while todo:
        u = todo.pop(0)
        if u in seen or not fetch.allowed(u): continue
        seen.add(u)
        page = fetch(u)
        for h in re.findall(rf'href="(/a/Products/{re.escape(slug)}/\d{{4}}/\d{{4}}/\d+\.html)"', page):
            if BASE + h not in links: links.append(BASE + h)
        for p in re.findall(r"href='(list_\d+_\d+\.html)'", page):
            if base + p not in seen: todo.append(base + p)
    return links


def parse(url, page, category):
    # the page header holds an empty <h1> too: the product's name is the first one with text
    heads = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()
             for h in re.findall(r"(?is)<h1[^>]*>(.*?)</h1>", page)]
    name = next((h for h in heads if h), "")
    sku = field(page, "Item Number").upper().replace(" ", "")
    video = re.search(r'<source\s+src="([^"]+\.mp4)"', page, re.I)
    img = re.search(r'<img src="(/uploads/[^"]+)"[^>]*alt=', page)
    shots = field(page, "Shots")
    if name.isupper():  # "SAILOR'S SPIRIT" -> "Sailor's Spirit" (str.title() would give "Sailor'S")
        name = " ".join(w[:1].upper() + w[1:].lower() for w in name.split())
    return dict(store=DOMAIN, url=url, name=name, brand="Miracle Fireworks", sku=sku,
                upcs=[], price="", compare_at="", currency="USD", category=category,
                shots=(re.search(r"\d+", shots).group() if re.search(r"\d+", shots) else ""),
                duration=field(page, "Duration"), description=field(page, "Performance")[:600],
                video=(BASE + video.group(1) if video and video.group(1).startswith("/") else (video.group(1) if video else "")),
                image=BASE + img.group(1) if img else "", packing=field(page, "Packing"))


def main():
    fetch = PoliteFetcher(delay=1.5, timeout=30, cache_dir=WORK + "/cache")
    cats = categories(fetch)
    log(f"{len(cats)} categories: {', '.join(cats)}")
    by_item, order = {}, []
    # The new-items list goes last so an item keeps the category it is also listed under.
    for slug in sorted(cats, key=lambda s: s == NEW_ITEMS):
        links = product_links(fetch, slug)
        log(f"  {slug}: {len(links)} products")
        for u in links:
            try: page = fetch(u)
            except Blocked: raise
            except Exception as e: log(f"  {u}: {e}"); continue
            r = parse(u, page, "" if slug == NEW_ITEMS else cats[slug])
            if not r["name"]: continue
            if PRO_LINE.search(slug) or r["sku"].startswith("MPL"): r["fireworks_class"] = "1.4G Pro Line"
            key = r["sku"] or r["name"].lower()
            if key in by_item:
                if r["video"] and not by_item[key]["video"]: by_item[key]["video"] = r["video"]
                continue
            by_item[key] = r; order.append(key)
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as f:
        for k in order: f.write(json.dumps(by_item[k]) + "\n")
    rows = [by_item[k] for k in order]
    log(f"DONE {DOMAIN}: {len(rows)} rows, {sum(bool(r['sku']) for r in rows)} item numbers, "
        f"{sum(bool(r['video']) for r in rows)} demo files")


if __name__ == "__main__":
    main()
