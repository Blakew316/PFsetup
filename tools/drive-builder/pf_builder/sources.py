"""Importers for public fireworks product lists.

* State "permissible fireworks" lists (Virginia publishes ~3,000 rows a year):
  distributor, item number, product name — no UPCs. Text comes from ``pdftotext -layout``.
* TNT Fireworks product pages: UPC, category, shot count and a hosted MP4 demo.
* Approved lists laid out wholesaler | name | product no. (Washington DC): item numbers,
  and the brand where the wholesaler is the brand (TNT, Winda, Raccoon).
* Shopify stores (``/products.json`` + each product's ``.json``, which carries barcodes)
  and WooCommerce maker sites (Store API + product pages for the demo video).
* Printed catalogues that list ``<item> • UPC : <code>`` per product (Royal Pyrotechnie).

All are public; the TNT crawler reads the sitemap, waits between requests and
stops on errors. Re-check each site's terms before running it commercially.

Web importers use :class:`PoliteFetcher`: an honest User-Agent, robots.txt, at least
one second between requests to a host, and a hard stop (:class:`Blocked`) on 401/403/429
or a bot check. Many fireworks stores' terms forbid crawling (Shopify's stock terms say
"spider, crawl, or scrape"), so read a store's terms before pointing an importer at it.
Barcodes are only kept when :func:`normalize_gtin` accepts them (check digit, no
store-internal ranges); nothing is derived or repaired.
"""

from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.parse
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
    "red apple": "Red Apple Fireworks",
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


# Wholesalers on approved lists that are also the brand on the box.
WHOLESALER_BRANDS = [
    (re.compile(r"(?i)^tnt\b"), "TNT Fireworks"), (re.compile(r"(?i)^winda\b"), "Winda Fireworks"),
    (re.compile(r"(?i)^raccoon\b"), "Raccoon Fireworks"), (re.compile(r"(?i)^phantom\b"), "Phantom Fireworks"),
]


def parse_approved_list(text: str, source: str) -> list[Record]:
    """An approved-fireworks list laid out as ``wholesaler | product name | product no. | made in``
    (Washington DC's yearly listing; ``pdftotext -layout`` output).

    The wholesaler becomes the brand only when it is the brand (TNT, Winda, Raccoon,
    Phantom); a name wrapped onto two lines ("Raccoon Safe & Sane" / "Products") is
    joined. DOT approval numbers ("EX-8401029") are not item numbers and are dropped.
    """
    records: dict[tuple[str, str], Record] = {}
    previous = ""
    for line in text.splitlines():
        parts = [p.strip() for p in re.split(r"\s{2,}", line.strip()) if p.strip()]
        if len(parts) == 1:
            previous = parts[0]
            continue
        if len(parts) != 4 or not re.fullmatch(r"[A-Z][A-Z ]{2,14}", parts[3]) or parts[0].lower() == "wholesaler":
            previous = ""
            continue
        wholesaler, name, item, _ = parts
        if previous and wholesaler[:1].isupper() and len(wholesaler.split()) == 1 and not wholesaler_brand(wholesaler):
            wholesaler = f"{previous} {wholesaler}"
        previous = ""
        sku = clean_sku(item)
        if re.match(r"^EX\W?\d", sku) or not re.search(r"\d", sku) or len(sku) > 20:
            sku = ""
        name = re.sub(r"\s+", " ", name.replace("’’", '"').replace("”", '"')).strip(" *")
        if not name:
            continue
        brand = wholesaler_brand(wholesaler)
        key = (sku, name.lower())
        if key not in records:
            records[key] = Record(name=_title(name), brand=brand, sku=sku, sources=[source])
    return list(records.values())


def wholesaler_brand(wholesaler: str) -> str:
    return next((brand for pattern, brand in WHOLESALER_BRANDS if pattern.search(wholesaler)), "")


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
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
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


# ------------------------------------------------------------ shared helpers

# An honest, identifiable client name: no browser impersonation.
USER_AGENT = "pf-fireworks-catalog/1.0 (fireworks product barcode database; honours robots.txt)"
_BOT_WALL = re.compile(r"(?i)captcha|are you a (?:human|robot)|confirm you(?:'|’)?re not a (?:bot|robot)|"
                       r"cf-chl-|challenge-platform|access denied|unusual traffic")


class Blocked(Exception):
    """The site refused automated access (robots.txt, 401/403/429, or a bot check). Stop using it."""


class PoliteFetcher:
    """GET with an honest User-Agent, robots.txt checks and a minimum delay per host.

    Raises :class:`Blocked` instead of retrying or working around a refusal.
    """

    def __init__(self, delay: float = 1.2, timeout: int = 30, opener: Callable[[str], tuple[int, bytes]] | None = None,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
                 cache_dir: str | None = None):
        self.delay, self.timeout, self.sleep, self.clock = max(1.0, delay), timeout, sleep, clock
        # Optional: keep successful responses on disk so a re-run doesn't ask the site again.
        # Keep the cache outside the repository; it is raw site content.
        self.cache_dir = cache_dir
        self.opener = opener or self._open
        self._last: dict[str, float] = {}
        self._robots: dict[str, object] = {}

    def _open(self, url: str) -> tuple[int, bytes]:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read() or b""

    def _wait(self, host: str, at_least: float = 0.0) -> None:
        last = self._last.get(host)
        if last is not None:
            gap = max(self.delay, at_least) - (self.clock() - last)
            if gap > 0:
                self.sleep(gap)
        self._last[host] = self.clock()

    def _crawl_delay(self, base: str) -> float:
        """The Crawl-delay a site's robots.txt asks of us (or of every robot); 0 until robots.txt has been read."""
        parser = self._robots.get(base)
        if parser is None:
            return 0.0
        try:
            return float(parser.crawl_delay(USER_AGENT) or 0)  # type: ignore[attr-defined]
        except (TypeError, ValueError):
            return 0.0

    def _cache_path(self, url: str):
        import hashlib
        from pathlib import Path
        return Path(self.cache_dir) / (hashlib.sha256(url.encode()).hexdigest()[:32] + ".txt")

    def _raw(self, url: str) -> str:
        if self.cache_dir:
            cached = self._cache_path(url)
            if cached.exists():
                return cached.read_text(encoding="utf-8")
        text = self._get(url)
        if self.cache_dir:
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_text(text, encoding="utf-8")
        return text

    def _get(self, url: str) -> str:
        parts = urllib.parse.urlsplit(url)
        host = parts.netloc
        self._wait(host, self._crawl_delay(f"{parts.scheme}://{host}"))
        status, data = self.opener(url)
        if data[:2] == b"\x1f\x8b":
            import gzip
            data = gzip.decompress(data)
        text = data.decode("utf-8", errors="replace")
        # 409 is how several hosting firewalls turn a crawler away; treat it like 403, not as a page to skip
        if status in (401, 403, 409, 429) or (status >= 400 and _BOT_WALL.search(text[:5000])):
            raise Blocked(f"{host} answered {status} for {url}")
        if status >= 400:
            raise urllib.error.HTTPError(url, status, "HTTP error", None, None)  # type: ignore[arg-type]
        if _BOT_WALL.search(text[:3000]) and "<html" in text[:3000].lower():
            raise Blocked(f"{host} showed a bot check for {url}")
        return text

    def allowed(self, url: str) -> bool:
        import urllib.robotparser
        parts = urllib.parse.urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            parser = urllib.robotparser.RobotFileParser()
            try:
                parser.parse(self._raw(base + "/robots.txt").splitlines())
            except Blocked:
                raise
            except Exception:
                parser.parse([])  # no robots.txt: everything is allowed
            self._robots[base] = parser
        return self._robots[base].can_fetch(USER_AGENT, url)  # type: ignore[attr-defined]

    def __call__(self, url: str) -> str:
        if not self.allowed(url):
            raise Blocked(f"robots.txt disallows {url}")
        return self._raw(url)


def normalize_gtin(raw: str, allow_short: bool = False) -> str:
    """A retail barcode in canonical form, or ``""`` if it isn't a valid one.

    Accepts UPC-A (12), EAN-13 and GTIN-14 with a correct check digit; EAN-13/GTIN-14
    codes that are really UPC-As (leading zeros) come back as 12 digits, like TNT's.
    Rejects store-internal and coupon ranges (UPC 2/4/5, EAN 02/04/05/2x), ISBNs and
    placeholder-looking codes (a repeated digit or one digit, then zeros, then a number).
    Shopify stores often fill "barcode" with 8-digit internal numbers, so EAN-8 is
    only accepted with ``allow_short``.
    """
    code = re.sub(r"\D", "", raw or "")
    if len(code) == 8 and allow_short:
        return code if code[-1] == upc_check_digit_any(code[:-1]) else ""
    if len(code) not in (12, 13, 14) or not code.strip("0"):
        return ""
    if code[-1] != upc_check_digit_any(code[:-1]):
        return ""
    while len(code) > 12 and code[0] == "0":
        code = code[1:]
    if len(code) == 12 and code[0] in "245":
        return ""
    if len(code) == 13 and (code[0] == "2" or code.startswith(("978", "979"))):
        return ""
    if _PLACEHOLDER_PREFIX.match(code):
        return ""
    return code


# "888000002060", "700000000023": a store's item number padded onto a made-up prefix,
# not a code any GS1 member was issued.
_PLACEHOLDER_PREFIX = re.compile(r"^(\d)\1\1(?:000)|^\d00000")


def upc_check_digit_any(body: str) -> str:
    """GS1 check digit for a code of any length (weights 3,1,3,... from the right)."""
    total = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(body)))
    return str((10 - total % 10) % 10)


def canonical_brand(vendor: str) -> str:
    """Store "vendor" fields to the brand names the database already uses."""
    text = re.sub(r"[®™©]", "", html.unescape(vendor or "")).strip()
    key = text.lower()
    if key in BRAND_WORDS:
        return BRAND_WORDS[key]
    base = re.sub(r"\s+(fireworks?|pyrotechnics)$", "", key)
    return BRAND_WORDS.get(base, text)


_YOUTUBE = re.compile(r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=|shorts/)|youtu\.be/)([\w-]{11})")


def youtube_ids(text: str) -> list[str]:
    seen: list[str] = []
    for vid in _YOUTUBE.findall(text or ""):
        if vid not in seen:
            seen.append(vid)
    return seen


def _clean_shop_name(title: str, sku: str = "") -> str:
    name = re.sub(r"[®™©]", "", html.unescape(title or ""))
    if sku:
        name = re.sub(rf"\s*[-–|:]\s*{re.escape(sku)}\s*$", "", name, flags=re.I)
        name = re.sub(rf"^\s*{re.escape(sku)}\s*[-–|:]\s*", "", name, flags=re.I)
    name = re.sub(r"\s+", " ", name).strip(" -–|")
    return _title_words(name) if name.isupper() else name


# Things web stores sell that are not fireworks.
_NOT_FIREWORKS = re.compile(r"(?i)\b(t-?shirts?|tank tops?|hoodies?|apparel|hats?|gift ?cards?|tents?|stand|bunting|"
                            r"banners?|signs?|bags?|shipping|insurance|deposit|tannerite|targets?|displays? fixtures?|"
                            r"posters?|stickers?|lighters?|accessor(?:y|ies))\b")


# ------------------------------------------------------------ Shopify stores

def shopify_product_list(base: str, fetch: Fetch, max_pages: int = 100) -> list[dict]:
    """Every product in a Shopify store's public ``/products.json`` listing (250 a page)."""
    products: list[dict] = []
    for page in range(1, max_pages + 1):
        batch = json.loads(fetch(f"{base}/products.json?limit=250&page={page}")).get("products", [])
        if not batch:
            break
        products += batch
    return products


def shopify_details(base: str, handle: str, fetch: Fetch) -> dict:
    """The single-product JSON, which (unlike the listing) carries each variant's ``barcode``."""
    return json.loads(fetch(f"{base}/products/{urllib.parse.quote(handle)}.json")).get("product", {})


_ASSORTMENT_PIECE = re.compile(r"(?i)^(cake|item|style|design|color|colour|option|piece|version)\s*[a-z0-9]$")


def parse_shopify_product(product: dict, source: str, shared_videos: set[str] = frozenset()) -> Record | None:
    """One Shopify product (listing entry, optionally with detail ``variants``) as a Record.

    * name: the title without trademark signs or a trailing item number
    * sku: the item number shared by the variants ("R-9765-C"/"R-9765-U" -> "R-9765")
    * upcs: valid 12-14 digit barcodes of the variants, except pieces of an assortment
      ("Cake A", "Cake B" are different products sold together)
    * video: the first YouTube embed in the description, unless the same video is on
      many products (a store promo, not a demo)
    """
    kind = product.get("product_type") or ""
    title = product.get("title") or ""
    vendor = product.get("vendor") or ""
    if _NOT_FIREWORKS.search(kind) or _NOT_FIREWORKS.search(vendor) or re.match(r"(?i)combo", title):
        return None
    variants = product.get("variants") or []
    skus = [(v.get("sku") or "").strip() for v in variants if not _ASSORTMENT_PIECE.match(v.get("title") or "")]
    skus = [s for s in skus if s]
    if any(re.match(r"(?i)combo", s) for s in skus):
        return None
    sku = _common_item_number(skus)
    upcs: list[str] = []
    for v in variants:
        if _ASSORTMENT_PIECE.match(v.get("title") or ""):
            continue
        code = normalize_gtin(v.get("barcode") or "")
        if code and code not in upcs:
            upcs.append(code)
    name = _clean_shop_name(title, sku)
    if not name or not (sku or upcs):
        return None
    videos = [v for v in youtube_ids(product.get("body_html") or "") if v not in shared_videos]
    video = f"https://www.youtube.com/watch?v={videos[0]}" if videos else ""
    return Record(name=name, brand=canonical_brand(vendor), sku=sku, upcs=upcs, category=kind.strip(),
                  video_url=video, video_title=name if video else "",
                  video_channel=canonical_brand(vendor) if video else "",
                  confidence="high" if video else "", sources=[source])


def _common_item_number(skus: list[str]) -> str:
    """The item number variants share: "FF4051" for "FF4051" and "FF4051-Case Pack"."""
    if not skus:
        return ""
    prefix = skus[0]
    for s in skus[1:]:
        while prefix and not s.upper().startswith(prefix.upper()):
            prefix = prefix[:-1]
    prefix = prefix.rstrip("-_ /.")
    whole = prefix and all(s.upper() == prefix.upper() or re.match(r"[-_ /.]", s[len(prefix):]) for s in skus)
    sku = prefix if whole and re.search(r"\d", prefix) and len(prefix) >= 3 else skus[0]
    return sku.upper() if re.search(r"\d", sku) and len(sku) <= 24 else ""


def shared_video_ids(products: list[dict], limit: int = 3) -> set[str]:
    """YouTube ids embedded on more than ``limit`` products: promos, not product demos."""
    from collections import Counter
    counts = Counter(v for p in products for v in youtube_ids(p.get("body_html") or ""))
    return {v for v, n in counts.items() if n > limit}


def crawl_shopify(base: str, source: str, fetch: Fetch | None = None, details: bool = True,
                  limit: int | None = None, log: Callable[[str], None] = print) -> list[Record]:
    """Read a Shopify store's catalogue. ``details`` fetches each product's JSON for barcodes
    (one request per product, spaced by the fetcher's delay)."""
    fetch = fetch or PoliteFetcher()
    base = base.rstrip("/")
    if not base.startswith("http"):
        base = "https://" + base
    products = shopify_product_list(base, fetch)
    log(f"{len(products)} products listed by {base}")
    shared = shared_video_ids(products)
    records = []
    for i, product in enumerate(products[:limit] if limit else products, start=1):
        if details and parse_shopify_product(product, source, shared) is not None:
            try:
                detail = shopify_details(base, product["handle"], fetch)
                product = {**product, "variants": detail.get("variants") or product.get("variants")}
            except Blocked:
                raise
            except Exception as error:
                log(f"  skip details for {product.get('handle')}: {error}")
        record = parse_shopify_product(product, source, shared)
        if record:
            records.append(record)
        if i % 50 == 0:
            log(f"  {i} products read, {sum(1 for r in records if r.upcs)} with barcodes")
    dropped = drop_shared_barcodes(records)
    if dropped:
        log(f"  {len(dropped)} barcodes are on several different products in this store (placeholders); dropped")
    return records


def drop_shared_barcodes(records: list[Record]) -> set[str]:
    """Remove barcodes one source puts on more than one product.

    Stores fill the barcode field with placeholders (Flashing Fireworks has one code on
    15 different cakes); such a code identifies none of them, so it is dropped from all.
    """
    from collections import Counter
    counts = Counter(code for r in records for code in set(r.upcs))
    shared = {code for code, n in counts.items() if n > 1}
    for record in records:
        record.upcs = [code for code in record.upcs if code not in shared]
    return shared


# ------------------------------------------------- WooCommerce maker sites

def woo_product_list(base: str, fetch: Fetch, per_page: int = 100, max_pages: int = 50) -> list[dict]:
    """Products from the public WooCommerce Store API (no key; what the shop pages use)."""
    products: list[dict] = []
    for page in range(1, max_pages + 1):
        batch = json.loads(fetch(f"{base}/wp-json/wc/store/v1/products?per_page={per_page}&page={page}"))
        if not batch:
            break
        products += batch
        if len(batch) < per_page:
            break
    return products


def parse_woo_product(product: dict, brand: str, source: str, page: str = "") -> Record | None:
    """A Store API product, plus the YouTube demo embedded on its own page if fetched."""
    sku = (product.get("sku") or "").strip().upper()
    name = _clean_shop_name(product.get("name") or "", sku)
    if not name or not re.search(r"\d", sku) or len(sku) > 24:
        return None
    categories = [html.unescape(c.get("name", "")) for c in product.get("categories") or []]
    categories = [c for c in categories if not re.search(r"(?i)new items|top \d+|series|uncategori", c)]
    if categories and all(_NOT_FIREWORKS.search(c) for c in categories):
        return None
    upcs = []
    for attr in product.get("attributes") or []:
        if re.search(r"(?i)upc|barcode|gtin|ean", attr.get("name", "")):
            upcs += [c for c in (normalize_gtin(t.get("name", "")) for t in attr.get("terms") or []) if c]
    videos = youtube_ids(page)
    video = f"https://www.youtube.com/watch?v={videos[0]}" if len(videos) == 1 else ""
    return Record(name=name, brand=brand, sku=sku, upcs=upcs, category=categories[0] if categories else "",
                  video_url=video, video_title=name if video else "", video_channel=brand if video else "",
                  confidence="verified" if video else "", sources=[source])


def crawl_woocommerce(base: str, brand: str, source: str, fetch: Fetch | None = None, pages: bool = True,
                      limit: int | None = None, log: Callable[[str], None] = print) -> list[Record]:
    """A maker's WooCommerce catalogue; ``pages`` also opens each product page for its demo video.
    A page embedding more than one video is left without one (can't tell which is the demo)."""
    fetch = fetch or PoliteFetcher()
    base = base.rstrip("/")
    if not base.startswith("http"):
        base = "https://" + base
    products = woo_product_list(base, fetch)
    log(f"{len(products)} products listed by {base}")
    records = []
    for i, product in enumerate(products[:limit] if limit else products, start=1):
        page = ""
        if pages and product.get("permalink") and parse_woo_product(product, brand, source):
            try:
                page = fetch(product["permalink"])
            except Blocked:
                raise
            except Exception as error:
                log(f"  skip page {product['permalink']}: {error}")
        record = parse_woo_product(product, brand, source, _main_content(page))
        if record:
            records.append(record)
        if i % 50 == 0:
            log(f"  {i} products read, {sum(1 for r in records if r.video_url)} with videos")
    return records


def _main_content(page: str) -> str:
    """Drop header/footer chrome (social links to the maker's channel aren't product videos)."""
    page = re.sub(r"(?is)<(header|footer|nav)\b.*?</\1>", " ", page)
    return re.sub(r"(?is)<script\b.*?</script>", " ", page)


# --------------------------------------------- printed catalogues with UPCs

_CATALOG_CODE = re.compile(r"(\d{4,6})\s*•\s*UPC\s*:?\s*(\d{12,14})")
_CAPS_LINE = re.compile(r"^[A-Z0-9ÀÂÄÇÉÈÊËÎÏÔÖÙÛÜ'’&!#.,\-/\s]+$")


def _title_words(text: str) -> str:
    """Title Case that copes with accents and curly apostrophes ("MERLIN’S", "AMÉTHYSTE");
    words with digits ("DFC-1201") keep their capitals."""
    words = re.sub(r"\s+", " ", text).strip().split(" ")
    return " ".join(w if re.search(r"\d", w) else w[:1].upper() + w[1:].lower() for w in words)


def parse_bbox_lines(bbox_html: str) -> list[list[tuple[float, float, float, str]]]:
    """``pdftotext -bbox-layout`` output -> per page, lines of (yMin, xMin, yMax, text)."""
    pages = []
    for body in re.findall(r"(?s)<page\b[^>]*>(.*?)</page>", bbox_html):
        lines = []
        for m in re.finditer(r'(?s)<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(.*?)</line>', body):
            words = [html.unescape(w) for w in re.findall(r">([^<]*)</word>", m.group(4))]
            lines.append((float(m.group(2)), float(m.group(1)), float(m.group(3)), " ".join(words).strip()))
        pages.append(sorted(lines))
    return pages


def parse_upc_catalog(bbox_html: str, brand: str, source: str, column_slack: float = 12, reach: float = 120) -> list[Record]:
    """A printed catalogue whose items end with ``<item no> • UPC : <code> • C/S : <n>``
    (Royal Pyrotechnie's layout). The product name is the block of capital-letter lines
    above it in the same column; prices, French/English blurbs and section titles are
    skipped. Codes failing the check digit are dropped."""
    records: list[Record] = []
    seen: set[str] = set()
    for lines in parse_bbox_lines(bbox_html):
        codes = [(y, x, m) for y, x, _, t in lines for m in [_CATALOG_CODE.search(t)] if m]
        for y, x, match in codes:
            upc = normalize_gtin(match.group(2))
            if not upc or upc in seen:
                continue
            floor = max([cy for cy, cx, _ in codes if cy < y - 1 and abs(cx - x) <= column_slack], default=-1)
            caps = [(ly, ly2, t) for ly, lx, ly2, t in lines
                    if floor < ly and ly2 <= y and y - ly <= reach and abs(lx - x) <= column_slack
                    and _CAPS_LINE.match(t) and len(re.findall(r"[A-Z]", t)) >= 2]
            if not caps:
                continue
            # The name is the run of capital lines nearest the code; a section heading
            # further up the page is separated from it by a wide gap.
            block = [caps[-1]]
            for line in reversed(caps[:-1]):
                if block[0][0] - line[1] > 12:
                    break
                block.insert(0, line)
            title = [t for _, _, t in block]
            name = _title_words(" ".join(title))
            seen.add(upc)
            records.append(Record(name=name, brand=brand, sku=match.group(1), upcs=[upc], sources=[source]))
    return records
