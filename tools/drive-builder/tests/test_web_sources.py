"""Web-store and catalogue importers: all fixtures are small hand-made snippets, no network."""

import json

import pytest

from pf_builder.cli import main
from pf_builder.productdb import ProductDB, Record, names_agree
from pf_builder.sources import (
    Blocked, PoliteFetcher, canonical_brand, crawl_shopify, crawl_woocommerce, normalize_gtin,
    parse_shopify_product, parse_upc_catalog, parse_woo_product, shared_video_ids,
)


# ------------------------------------------------------------------ barcodes

def test_normalize_gtin_keeps_only_real_retail_codes():
    assert normalize_gtin("036000291452") == "036000291452"          # UPC-A
    assert normalize_gtin("0036000291452") == "036000291452"         # same code as EAN-13
    assert normalize_gtin("00036000291452") == "036000291452"        # ... and as GTIN-14
    assert normalize_gtin("6950165436487") == "6950165436487"        # EAN-13 from a Chinese factory
    assert normalize_gtin("036000291453") == ""                      # wrong check digit
    assert normalize_gtin("88092856") == ""                          # 8-digit store numbers ignored...
    assert normalize_gtin("96385074", allow_short=True) == "96385074"  # ...unless EAN-8 is asked for
    assert normalize_gtin("212345678992") == ""                      # UPC 2xxxx: in-store/random weight
    assert normalize_gtin("2001234567893") == ""                     # EAN 2x: in-store
    assert normalize_gtin("9780306406157") == ""                     # ISBN
    assert normalize_gtin("000000000000") == "" and normalize_gtin("") == ""
    assert normalize_gtin("888000002060") == "" and normalize_gtin("700000000023") == ""  # item no. on a fake prefix
    assert normalize_gtin("742900041447") == "742900041447"  # item no. as GS1 item reference: normal


def test_store_vendors_map_to_the_brand_names_already_used():
    assert canonical_brand("Brothers") == "Brothers Pyrotechnics"
    assert canonical_brand("Winda") == "Winda Fireworks"
    assert canonical_brand("Black Cat") == "Black Cat Fireworks"
    assert canonical_brand("Red Apple®") == "Red Apple Fireworks"
    assert canonical_brand("Flashing Fireworks") == "Flashing Fireworks"


# ------------------------------------------------------------- polite fetcher

class FakeSite:
    def __init__(self, pages):
        self.pages, self.calls, self.slept, self.now = pages, [], [], 0.0

    def open(self, url):
        self.calls.append(url)
        status, body = self.pages.get(url, (404, ""))
        return status, body.encode()

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds

    def clock(self):
        return self.now


def fetcher(site, delay=1.5):
    return PoliteFetcher(delay=delay, opener=site.open, sleep=site.sleep, clock=site.clock)


def test_fetcher_waits_between_requests_to_the_same_host():
    site = FakeSite({"https://a.test/robots.txt": (200, ""), "https://a.test/x": (200, "x"), "https://a.test/y": (200, "y")})
    get = fetcher(site)
    assert get("https://a.test/x") == "x" and get("https://a.test/y") == "y"
    assert site.calls == ["https://a.test/robots.txt", "https://a.test/x", "https://a.test/y"]
    assert site.slept == [1.5, 1.5]  # never two requests to a host less than the delay apart


def test_fetcher_keeps_the_crawl_delay_robots_txt_asks_for():
    site = FakeSite({"https://a.test/robots.txt": (200, "User-agent: *\nCrawl-delay: 10\n"),
                     "https://a.test/x": (200, "x"), "https://a.test/y": (200, "y"),
                     "https://b.test/robots.txt": (200, ""), "https://b.test/z": (200, "z")})
    get = fetcher(site)
    assert get("https://a.test/x") == "x" and get("https://a.test/y") == "y" and get("https://b.test/z") == "z"
    assert site.slept == [10, 10, 1.5]  # a.test asked for 10 s between requests; b.test asked nothing, so 1.5 s


def test_fetcher_never_goes_below_one_second():
    assert PoliteFetcher(delay=0.1).delay == 1.0


def test_fetcher_obeys_robots_txt():
    site = FakeSite({"https://a.test/robots.txt": (200, "User-agent: *\nDisallow: /private/\n"),
                     "https://a.test/private/x": (200, "secret")})
    with pytest.raises(Blocked):
        fetcher(site)("https://a.test/private/x")
    assert "https://a.test/private/x" not in site.calls


@pytest.mark.parametrize("status,body", [(403, "Forbidden"), (409, "Conflict"), (429, "slow down"),
                                         (200, "<html><body>Please confirm you're not a robot (captcha)</body></html>")])
def test_fetcher_stops_on_refusals_and_bot_checks(status, body):
    site = FakeSite({"https://a.test/robots.txt": (200, ""), "https://a.test/p": (status, body)})
    with pytest.raises(Blocked):
        fetcher(site)("https://a.test/p")


def test_a_site_blocking_robots_txt_is_a_refusal_not_a_free_pass():
    site = FakeSite({"https://a.test/robots.txt": (403, "no"), "https://a.test/p": (200, "page")})
    with pytest.raises(Blocked):
        fetcher(site)("https://a.test/p")
    assert site.calls == ["https://a.test/robots.txt"]


# ------------------------------------------------------------------- Shopify

CASE_UNIT = {
    "title": "Magic Wand™ 10 Shot Roman Candles", "handle": "magic-wand", "vendor": "Red Apple®",
    "product_type": "Standard Roman Candles",
    "body_html": '<p>Ten shots.</p><iframe src="https://www.youtube.com/embed/AbCdEfGhIjK"></iframe>',
    "variants": [{"title": "Case", "sku": "R-9530-C", "barcode": "688130233712"},
                 {"title": "Unit", "sku": "R-9530-U", "barcode": "688130233729"}],
}


def test_shopify_variants_share_one_item_number_and_keep_their_barcodes():
    rec = parse_shopify_product(CASE_UNIT, "shop")
    assert (rec.name, rec.brand, rec.sku, rec.category) == ("Magic Wand 10 Shot Roman Candles", "Red Apple Fireworks",
                                                           "R-9530", "Standard Roman Candles")
    assert rec.upcs == ["688130233712", "688130233729"]
    assert rec.video_url == "https://www.youtube.com/watch?v=AbCdEfGhIjK" and rec.confidence == "high"
    assert rec.sources == ["shop"]


def test_shopify_skips_assortment_pieces_bad_barcodes_and_merch():
    assortment = {"title": "Party Pack", "handle": "p", "vendor": "Brothers", "product_type": "Assortments",
                  "variants": [{"title": "Cake A", "sku": "BP1-A", "barcode": "6950165434018"},
                               {"title": "Default Title", "sku": "BP1", "barcode": "88092856"}]}
    rec = parse_shopify_product(assortment, "shop")
    assert rec.sku == "BP1" and rec.upcs == [] and rec.brand == "Brothers Pyrotechnics"
    shirt = {"title": "Logo Tee", "vendor": "Red Apple®", "product_type": "T-Shirt",
             "variants": [{"title": "XL", "sku": "4968869_8853", "barcode": "036000291452"}]}
    combo = {"title": "Combo Deal", "vendor": "X", "product_type": "Cakes", "variants": [{"sku": "ComboA1"}]}
    nothing = {"title": "Mystery", "vendor": "X", "product_type": "Cakes", "variants": [{"sku": "", "barcode": ""}]}
    assert parse_shopify_product(shirt, "shop") is None
    assert parse_shopify_product(combo, "shop") is None
    assert parse_shopify_product(nothing, "shop") is None


def test_shopify_item_numbers_that_only_share_a_prefix_are_not_cut():
    product = {"title": "Two Cakes", "vendor": "X", "product_type": "Cakes",
               "variants": [{"title": "Red", "sku": "SP19100S"}, {"title": "Blue", "sku": "SP19200S"}]}
    assert parse_shopify_product(product, "shop").sku == "SP19100S"


def test_a_video_on_many_products_is_a_promo_not_a_demo():
    promo = '<iframe src="https://www.youtube.com/embed/PROMOPROMO1"></iframe>'
    products = [{"body_html": promo}] * 4 + [{"body_html": CASE_UNIT["body_html"]}]
    shared = shared_video_ids(products)
    assert shared == {"PROMOPROMO1"}
    rec = parse_shopify_product({**CASE_UNIT, "body_html": promo}, "shop", shared)
    assert rec.video_url == ""


def test_crawl_shopify_reads_barcodes_from_each_products_own_json():
    listing = {"products": [{**CASE_UNIT, "variants": [{"title": "Unit", "sku": "R-9530-U"}]}]}  # listing: no barcodes
    detail = {"product": {"variants": CASE_UNIT["variants"]}}
    pages = {"https://shop.test/products.json?limit=250&page=1": json.dumps(listing),
             "https://shop.test/products.json?limit=250&page=2": json.dumps({"products": []}),
             "https://shop.test/products/magic-wand.json": json.dumps(detail)}
    recs = crawl_shopify("shop.test", "shop", fetch=pages.__getitem__, log=lambda _: None)
    assert [r.upcs for r in recs] == [["688130233712", "688130233729"]]


# --------------------------------------------------------------- WooCommerce

WOO = {"name": "KNOCK&#8217;EM DEAD", "sku": "LC5021", "permalink": "https://maker.test/product/knockem-dead/",
       "categories": [{"name": "2026 New Items"}, {"name": "500Gram Cakes"}], "attributes": []}
WOO_PAGE = """<header><a href="https://www.youtube.com/watch?v=CHANNELLINK">YouTube</a></header>
<div class="product"><iframe title="KNOCK'EM DEAD - Legend fireworks" src="https://www.youtube.com/embed/dZ9C8d4ZXFE?feature=oembed"></iframe></div>
<footer><a href="https://youtu.be/FOOTERVIDEO">our channel</a></footer>"""


def test_woo_product_with_its_demo_video():
    from pf_builder.sources import _main_content
    rec = parse_woo_product(WOO, "Legend Fireworks", "legend-site", _main_content(WOO_PAGE))
    assert (rec.name, rec.sku, rec.category, rec.brand) == ("Knock’em Dead", "LC5021", "500Gram Cakes", "Legend Fireworks")
    assert rec.video_url.endswith("v=dZ9C8d4ZXFE") and rec.confidence == "verified"


def test_woo_pages_with_several_videos_or_no_item_number_are_not_guessed():
    two = '<iframe src="https://www.youtube.com/embed/AAAAAAAAAAA"></iframe><iframe src="https://youtu.be/BBBBBBBBBBB"></iframe>'
    assert parse_woo_product(WOO, "Legend Fireworks", "s", two).video_url == ""
    assert parse_woo_product({**WOO, "sku": ""}, "Legend Fireworks", "s") is None
    upc_attr = {**WOO, "attributes": [{"name": "UPC", "terms": [{"name": "036000291452"}, {"name": "123"}]}]}
    assert parse_woo_product(upc_attr, "Legend Fireworks", "s").upcs == ["036000291452"]


def test_crawl_woocommerce_pages_through_the_store_api():
    pages = {"https://maker.test/wp-json/wc/store/v1/products?per_page=100&page=1": json.dumps([WOO]),
             WOO["permalink"]: WOO_PAGE}
    recs = crawl_woocommerce("https://maker.test", "Legend Fireworks", "legend-site", fetch=pages.__getitem__,
                             log=lambda _: None)
    assert [(r.sku, r.video_url[-11:]) for r in recs] == [("LC5021", "dZ9C8d4ZXFE")]


# -------------------------------------------------------- printed catalogues

def _line(x, y, text):
    words = "".join(f'<word xMin="{x}" yMin="{y}" xMax="{x + 10}" yMax="{y + 8}">{w}</word>' for w in text.split())
    return f'<line xMin="{x}" yMin="{y}" xMax="{x + 100}" yMax="{y + 8}">{words}</line>'


CATALOG = "<doc><page width=\"612\" height=\"792\"><flow><block>" + "".join([
    _line(139, 47, "PRELOAD SHELLS"),                      # section heading, far above the first item
    _line(138, 97, "COLOR BURST"), _line(252, 93, "4 15"),  # name and price
    _line(138, 116, "1 tir d’effet multicolore avec traînée verte"),
    _line(138, 126, "1 shot of green tail with multicolor stars"),
    _line(138, 141, "66301 • UPC : 066636663019 • C/S : 240"),
    _line(414, 128, "BLUE PEONY"),                          # second column
    _line(414, 158, "1 shot of bleu peony"),
    _line(414, 171, "66401 • UPC :066636664016 • C/S : 32"),
    _line(138, 249, "CROWN BURST"),                         # below the first item, same column
    _line(138, 278, "1 shot of brocade crown"),
    _line(138, 292, "66302 • UPC : 066636663029 • C/S : 240"),  # misprinted: bad check digit
    _line(138, 400, "MERLIN’S"), _line(138, 411, "MAGIC"),  # two-line name with an apostrophe
    _line(138, 440, "31416 • UPC : 620631314163 • C/S : 24"),
]) + "</block></flow></page></doc>"


def test_catalogue_names_come_from_the_capital_lines_above_each_code():
    recs = parse_upc_catalog(CATALOG, "Royal Pyrotechnie", "royal-2026")
    assert [(r.name, r.sku, r.upcs) for r in recs] == [
        ("Color Burst", "66301", ["066636663019"]),
        ("Blue Peony", "66401", ["066636664016"]),
        ("Merlin’s Magic", "31416", ["620631314163"]),
    ]  # the misprinted Crown Burst code is dropped, not repaired
    assert all(r.brand == "Royal Pyrotechnie" and r.sources == ["royal-2026"] for r in recs)


def test_import_catalog_command_merges_into_the_database(tmp_path, capsys):
    bbox = tmp_path / "catalog.html"
    bbox.write_text(CATALOG, encoding="utf-8")
    db_path = tmp_path / "db.csv"
    ProductDB([Record(name="Blue Peony", sku="66401", sources=["va-2026"])], db_path).save()
    assert main(["import-catalog", str(bbox), "--brand", "Royal Pyrotechnie", "--source", "royal-2026",
                 "--db", str(db_path)]) == 0
    db = ProductDB.load(db_path)
    assert len(db.records) == 3
    peony = db.by_code("066636664016")
    assert peony.brand == "Royal Pyrotechnie" and peony.sources == ["va-2026", "royal-2026"]
    assert "2 new" in capsys.readouterr().out


# ----------------------------------------------------------- guarded merging

def test_names_agree_ignores_generic_firework_words():
    assert names_agree(Record(name="Ice Frozen"), Record(name="Ice Frozen 20-Shot XL Aerial Cake"))
    assert not names_agree(Record(name="Golden Dragon 25 Shot Cake"), Record(name="Silver Tiger 25 Shot Cake"))
    assert names_agree(Record(name="500 Gram Cake"), Record(name="Anything"))  # nothing to compare


def test_same_item_number_different_product_stays_separate(tmp_path):
    db = ProductDB([Record(name="Friendship Fountain", sku="P0830", sources=["va-2026"])], tmp_path / "db.csv")
    db.merge_checked(Record(name="Thunder King", brand="Other Maker", sku="P0830", sources=["shop"]))
    assert len(db.records) == 2 and db.records[0].brand == ""


def test_item_number_match_with_agreeing_names_fills_the_brand(tmp_path):
    db = ProductDB([Record(name="Ice Frozen", sku="SP19100S", sources=["va-2026"])], tmp_path / "db.csv")
    db.merge_checked(Record(name="Ice Frozen 20-Shot XL Aerial Cake", brand="Sky Painter", sku="SP19100S",
                            upcs=["019100413290"], sources=["shop"]))
    assert len(db.records) == 1
    rec = db.records[0]
    assert rec.brand == "Sky Painter" and rec.upcs == ["019100413290"] and rec.sources == ["va-2026", "shop"]


def test_same_name_from_another_distributor_is_not_fused(tmp_path):
    db = ProductDB([Record(name="Tornado", sku="J-036", sources=["va-2026"]),
                    Record(name="Volcano", sources=["va-2026"])], tmp_path / "db.csv")
    db.merge_checked(Record(name="Tornado", brand="Royal Pyrotechnie", sku="00182", upcs=["024298001822"], sources=["royal"]))
    db.merge_checked(Record(name="Volcano", brand="Royal Pyrotechnie", sku="00180", upcs=["024298001808"], sources=["royal"]))
    assert len(db.records) == 3                       # Tornado J-036 is someone else's
    assert db.by_code("024298001808").name == "Volcano" and db.by_code("00180").sources == ["va-2026", "royal"]


def test_a_barcode_owned_by_another_product_is_reported_not_merged(tmp_path):
    db = ProductDB([Record(name="Blast Master", brand="TNT Fireworks", upcs=["027736033607"], sources=["tnt"])],
                   tmp_path / "db.csv")
    notes = []
    rec = db.merge_checked(Record(name="Sky Dragon", brand="Other", sku="SD1", upcs=["027736033607"], sources=["shop"]),
                           notes)
    assert rec.upcs == [] and db.by_code("027736033607").name == "Blast Master"
    assert len(notes) == 1 and "027736033607" in notes[0]


def test_an_import_run_again_joins_its_product_when_another_product_shares_the_item_number(tmp_path):
    # Only the first holder of BC2212 used to be weighed: its name disagreed, so the Virginia list's "Shhhh!" was
    # added as a new product on every run (ten copies).
    db = ProductDB([Record(name="Crackling Comet", brand="Black Cat Fireworks", sku="BC2212", sources=["web-blackcat"]),
                    Record(name="Shhhh!", brand="Black Cat Fireworks", sku="BC2212", sources=["va-2026"])],
                   tmp_path / "db.csv")
    again = db.merge_checked(Record(name="Shhhh!", brand="Black Cat Fireworks", sku="BC 2212", sources=["web-va"]))
    assert len(db.records) == 2 and again is db.records[1] and again.sources == ["va-2026", "web-va"]


def test_a_barcode_on_two_products_joins_the_one_whose_name_agrees(tmp_path):
    db = ProductDB([Record(name="Blast Master", brand="TNT Fireworks", upcs=["027736033607"], sources=["tnt"]),
                    Record(name="Sky Dragon", brand="Other", upcs=["027736033607"], sources=["shop"])],
                   tmp_path / "db.csv")
    notes = []
    rec = db.merge_checked(Record(name="Sky Dragon 25 Shot", brand="Other", upcs=["027736033607"], sources=["shop2"]),
                           notes)
    assert rec is db.records[1] and len(db.records) == 2 and notes == []


# ----------------------------------------------------- DC-style approved list

DC = """
 Wholesaler                   Product Name                               Product No.          Manufacturer
 TNT Fireworks                #10 Gold Sparkler                          #10SP355A            THAILAND
 TNT Fireworks                #4 Dragon Blaster                          EX-8401029           CHINA
 TNT                          Diamond Shower                             APE 217              CHINA
 TNT Fireworks                Assorted Color Snakes                      CP1051 (A,B, C, D)   CHINA
 TNT Fireworks                3 Assorted Dinosaur Fountain**             CP299                CHINA
Raccoon Safe & Sane
Products              Bubble up Fountain       MM-F1709        CHINA
Pyro D Fireworks   Cup of Joe                         OX797               CHINA
                                              1
"""


def test_dc_list_rows_keep_item_numbers_and_wholesaler_brands():
    from pf_builder.sources import parse_approved_list
    recs = {r.name: r for r in parse_approved_list(DC, "dc-2023")}
    assert (recs["Diamond Shower"].sku, recs["Diamond Shower"].brand) == ("APE217", "TNT Fireworks")
    assert recs["#4 Dragon Blaster"].sku == ""                 # a DOT EX number, not an item number
    assert recs["Assorted Color Snakes"].sku == "CP1051"
    assert recs["3 Assorted Dinosaur Fountain"].sku == "CP299"
    assert recs["Bubble up Fountain"].brand == "Raccoon Fireworks"  # wrapped wholesaler name
    assert recs["Cup of Joe"].brand == ""                       # a wholesaler, not a brand
    assert all(r.sources == ["dc-2023"] for r in recs.values())


def test_dc_list_gives_tnt_site_products_their_item_numbers(tmp_path):
    db_path = tmp_path / "db.csv"
    ProductDB([Record(name="Diamond Shower", brand="TNT Fireworks", upcs=["027736033607"], sources=["tnt"]),
               Record(name="Cup Of Joe", sku="OX797", sources=["va-2026"])], db_path).save()
    listing = tmp_path / "dc.txt"
    listing.write_text(DC, encoding="utf-8")
    assert main(["import-list", str(listing), "--format", "dc", "--source", "dc-2023", "--db", str(db_path)]) == 0
    db = ProductDB.load(db_path)
    assert db.by_code("APE217").upcs == ["027736033607"]       # joined on exact name + brand
    assert db.by_code("OX797").sources == ["va-2026", "dc-2023"]


def test_a_barcode_a_store_puts_on_several_products_is_a_placeholder():
    from pf_builder.sources import drop_shared_barcodes
    recs = [Record(name="Plum Crazy", upcs=["036000291452"]), Record(name="Catty Wampus", upcs=["036000291452"]),
            Record(name="Cyclone", upcs=["816597926520", "036000291452"]), Record(name="Lost Souls", upcs=["841527154148"])]
    assert drop_shared_barcodes(recs) == {"036000291452"}
    assert [r.upcs for r in recs] == [[], [], ["816597926520"], ["841527154148"]]


def test_one_makers_same_named_items_stay_separate_products(tmp_path):
    db = ProductDB([], tmp_path / "db.csv")
    for sku in ("LA16000D", "LA8000D", "LA500D"):
        db.merge_checked(Record(name="Liberty Legend Firecracker", brand="Legend Fireworks", sku=sku, sources=["legend-site"]))
    assert sorted(r.sku for r in db.records) == ["LA16000D", "LA500D", "LA8000D"]
    assert all(r.upcs == [] for r in db.records)
    # ...but another source naming the same product joins one of them
    db.merge_checked(Record(name="Liberty Legend Firecracker", brand="Legend Fireworks", sources=["shop"]))
    assert len(db.records) == 3


def test_fetcher_cache_answers_repeat_requests_without_the_network(tmp_path):
    site = FakeSite({"https://a.test/robots.txt": (200, ""), "https://a.test/x": (200, "x")})
    get = PoliteFetcher(opener=site.open, sleep=site.sleep, clock=site.clock, cache_dir=str(tmp_path))
    assert get("https://a.test/x") == "x"
    again = PoliteFetcher(opener=site.open, sleep=site.sleep, clock=site.clock, cache_dir=str(tmp_path))
    assert again("https://a.test/x") == "x"
    assert site.calls == ["https://a.test/robots.txt", "https://a.test/x"]
