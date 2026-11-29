"""Importers for public fireworks product lists.

* State "permissible fireworks" lists (Virginia publishes ~3,000 rows a year):
  distributor, item number, product name — no UPCs. Text comes from ``pdftotext -layout``.
* TNT Fireworks product pages: UPC, category, shot count and a hosted MP4 demo.

Both are public; the TNT crawler reads the sitemap, waits between requests and
stops on errors. Re-check each site's terms before running it commercially.
"""

from __future__ import annotations

import html
import json
import re
import time
import urllib.request
from dataclasses import dataclass
from typing import Callable, Iterable

from .lookup import brand_from_sku  # noqa: F401  (BP/RA only, see parse_permissible_list)
from .productdb import Record

# Brand names that appear in brackets after product names on state lists.
BRAND_WORDS = {
    "brothers": "Brothers Pyrotechnics", "winda": "Winda Fireworks", "panda/winda": "Winda Fireworks",
    "raccoon": "Raccoon Fireworks", "world class": "World Class Fireworks", "cutting edge": "Cutting Edge Fireworks",
    "black cat": "Black Cat Fireworks", "showtime": "Showtime Fireworks", "dominator": "Dominator Fireworks",
    "boomer": "Boomer Fireworks", "mad ox": "Mad Ox Fireworks", "sky bacon": "Sky Bacon Fireworks",
    "bright star": "Bright Star Fireworks", "excalibur": "Excalibur Fireworks", "monkey mania": "Monkey Mania",
    "tnt": "TNT Fireworks", "shogun": "Shogun Fireworks", "legend": "Legend Fireworks",
}
_PARENS = re.compile(r"\(\s*([^)]*?)\s*\)")


def _title(text: str) -> str:
    """ALL CAPS names become Title Case; mixed-case names are left alone."""
    if text.isupper():
        return re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), text.lower())
    return text


def clean_sku(raw: str) -> str:
    sku = _PARENS.sub(" ", raw)                 # "(Box of 6)", "(pdq)", "(A)"
    sku = re.sub(r"^\s*-+", "", sku)            # "(BT)-P3601" -> "P3601"
    sku = re.sub(r"\s+", "", sku).strip("-")    # "BP 4328" -> "BP4328"
    return sku.upper()


def parse_permissible_list(text: str, source: str) -> list[Record]:
    """Parse a state permissible-fireworks list (``pdftotext -layout`` output)."""
    records: dict[tuple[str, str], Record] = {}
    for line in text.splitlines():
        parts = [p.strip() for p in re.split(r"\s{2,}", line.strip()) if p.strip()]
        if len(parts) != 3 or parts[0].upper() == "DISTRIBUTOR":
            continue
        distributor, item, name = parts
        sku = clean_sku(item)
        if not re.search(r"\d", sku) or len(sku) > 20:
            continue
        brand = ""
        for inner in _PARENS.findall(name):
            mapped = BRAND_WORDS.get(inner.strip().lower())
            if mapped:
                brand = mapped
                name = name.replace(f"({inner})", "").replace(f"( {inner} )", "")
                name = re.sub(r"\(\s*" + re.escape(inner) + r"\s*\)", "", name)
        name = _title(re.sub(r"\s+", " ", name).strip(" -"))
        if not name:
            continue
        # Only prefixes that are unambiguous across distributors (P#### is used by many).
        if not brand and re.match(r"^(BP|RA)\d", sku):
            brand = brand_from_sku(sku)
        key = (sku, name.lower())
        if key not in records:
            records[key] = Record(name=name, brand=brand, sku=sku, sources=[source],
                                  aliases=[], category="")
    return list(records.values())


# ---------------------------------------------------------------- TNT crawler

@dataclass
class TntProduct:
    pid: str
    url: str
    name: str
    upc: str
    category: str
    shots: int | None
    video: str


Fetch = Callable[[str], str]


def http_get(url: str, timeout: int = 30) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; product-catalog-check)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read()
    if data[:2] == b"\x1f\x8b":  # gzipped sitemap
        import gzip
        data = gzip.decompress(data)
    return data.decode("utf-8", errors="replace")


def tnt_product_urls(fetch: Fetch = http_get, base: str = "https://www.tntfireworks.com") -> list[str]:
    urls: list[str] = []
    pending = [f"{base}/sitemap.xml"]
    try:  # robots.txt names the real sitemap (TNT: sitemap.xml.gz)
        pending = re.findall(r"(?im)^sitemap:\s*(\S+)", fetch(f"{base}/robots.txt")) or pending
    except Exception:
        pass
    seen = set()
    while pending:
        sitemap = pending.pop()
        if sitemap in seen:
            continue
        seen.add(sitemap)
        xml = fetch(sitemap)
        for loc in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml):
            if loc.endswith(".xml"):
                pending.append(loc)
            elif re.search(r"/fireworks/cat/[^/]+/\d+", loc):
                urls.append(html.unescape(loc))
    return sorted(set(urls))


def parse_tnt_page(url: str, page: str) -> TntProduct | None:
    text = html.unescape(re.sub(r"<[^>]+>", "\n", page))
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    def after(label: str) -> str:
        for i, line in enumerate(lines):
            m = re.match(rf"^{label}\s*:?\s*(.*)$", line, re.I)
            if m:
                return m.group(1).strip() or (lines[i + 1] if i + 1 < len(lines) else "")
        return ""

    og = re.search(r'og:title"\s+content="([^"]*)"', page) or re.search(r"<title>(?:[^<|]*\|)*\s*([^<|]+)</title>", page)
    name = _title(re.sub(r"[®™]", "", html.unescape(og.group(1))).strip()) if og else ""
    category = re.search(r"/fireworks/cat/([^/]+)/", url)
    upc = re.sub(r"\D", "", after("UPC"))
    if not name or not upc:
        return None
    if len(upc) == 11:  # site drops the leading zero of UPC-A
        upc = "0" + upc
    shots = re.search(r"\d+", after("Shots") or after("Shot Count"))
    own = re.search(r"/fireworks/cat/[^/]+/(\d+)", url)
    pid = own.group(1) if own else ""
    cat = category.group(1).replace("-", " ").title() if category else after("Category")
    # A page only shows preview videos for *other* products (its carousel); each video
    # path carries its product id, so videos are matched to products after the crawl.
    return TntProduct(pid, url, name, upc, cat, int(shots.group()) if shots else None,
                      tnt_videos(page).get(pid, ""))


def tnt_videos(page: str) -> dict[str, str]:
    """Product id -> preview MP4, for every preview video referenced on a page."""
    found = {}
    for m in re.finditer(r"https://s1\.tntfireworks\.com/d/products/(\d+)/preview-[^\"'\s>]+\.mp4", page):
        found.setdefault(m.group(1), m.group(0))
    return found


def crawl_tnt(limit: int | None = None, delay: float = 1.0, fetch: Fetch = http_get,
              log: Callable[[str], None] = print) -> list[TntProduct]:
    urls = tnt_product_urls(fetch)
    log(f"{len(urls)} product pages in the TNT sitemap")
    products: list[TntProduct] = []
    videos: dict[str, str] = {}
    for i, url in enumerate(urls[:limit] if limit else urls, start=1):
        try:
            page = fetch(url)
        except Exception as error:  # one bad page shouldn't stop the crawl
            log(f"  skip {url}: {error}")
            continue
        videos.update({k: v for k, v in tnt_videos(page).items() if k not in videos})
        product = parse_tnt_page(url, page)
        if product:
            products.append(product)
        if i % 50 == 0:
            log(f"  {i} pages read, {len(products)} with UPCs, {len(videos)} videos seen")
        time.sleep(delay)
    for product in products:
        product.video = product.video or videos.get(product.pid, "")
    return products


def tnt_record(product: TntProduct) -> Record:
    return Record(name=product.name, brand="TNT Fireworks", upcs=[product.upc], category=product.category,
                  video_url=product.video, video_title=product.name if product.video else "",
                  video_channel="TNT Fireworks" if product.video else "",
                  confidence="verified" if product.video else "", sources=["tnt"])


def to_json(records: list[Record]) -> str:
    return json.dumps([r.__dict__ for r in records], indent=1)


# ------------------------------------------------- manufacturer product tables

def upc_check_digit(first11: str) -> str:
    total = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(first11))
    return str((10 - total % 10) % 10)


def parse_product_table(text: str, brand: str, source: str) -> list[Record]:
    """Rows of ``official_name, item_number, upc, type, shots, video_url`` read from a
    manufacturer's product pages (tab-separated, header row first). Scientific-notation
    item numbers (a spreadsheet error on the maker's own site) are dropped, not guessed."""
    lines = [l for l in text.splitlines() if l.strip() and not l.startswith("NOTES:")]
    if not lines:
        return []
    header = [h.strip().lower() for h in lines[0].split("\t")]
    out = []
    for line in lines[1:]:
        cells = dict(zip(header, [c.strip() for c in line.split("\t")]))
        if cells.get("status", "FOUND").upper() != "FOUND":
            continue
        name = cells.get("official_name") or cells.get("input_name") or ""
        if not name:
            continue
        sku = cells.get("item_number", "")
        upc = re.sub(r"\D", "", cells.get("upc", ""))
        if re.search(r"[eE][+-]?\d", sku) or not re.search(r"\d", sku):
            sku = ""
        elif re.fullmatch(r"\d{11}", sku) and not upc:
            # A UPC-A printed without its check digit (World Class lists "80525313129").
            upc, sku = sku + upc_check_digit(sku), ""
        video = cells.get("video_url", "")
        record = Record(name=_title(name), brand=brand, sku=sku, upcs=[upc] if len(upc) >= 8 else [],
                        category=cells.get("type", ""), video_url=video,
                        video_title=name if video else "", confidence="verified" if video else "",
                        sources=[source] + (["upc-derived"] if upc and not cells.get("upc") else []))
        alias = cells.get("input_name", "")
        if alias and alias.lower() != name.lower():
            record.aliases.append(alias)
        out.append(record)
    return out
