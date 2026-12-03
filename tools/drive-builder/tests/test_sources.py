from pf_builder.cli import main
from pf_builder.productdb import ProductDB, Record
from pf_builder.sources import clean_sku, parse_permissible_list, parse_tnt_page, tnt_product_urls

VA = """
 DISTRIBUTOR         ITEM #         PRODUCT NAME
                                 Fireworks Now
Fireworks Now       (BT)-P3601      Fancy Town
Fireworks Now        P0830 (A)      Friendship Fountain ( Small)
Fireworks Now    MM-T1515 (Box of 6)   Conic Fountain
Fireworks Over America          BP4354          SMASH HIT ( Brothers )
Fireworks Over America         BP 4328          FLIGHT OF FANCY ( BROTHERS )
Fireworks Over America         BP 4328          FLIGHT OF FANCY ( BROTHERS )
Fireworks Over America          P6025          JURASSIC JUNGLE ( Panda/WINDA )
Some heading line that is not a row
"""


def test_skus_are_cleaned():
    assert clean_sku("BP 4328") == "BP4328"
    assert clean_sku("(BT)-P3601") == "P3601"
    assert clean_sku("MM-T1515 (Box of 6)") == "MM-T1515"
    assert clean_sku("P0830 (A)") == "P0830"


def test_state_list_rows_become_records():
    recs = {r.sku: r for r in parse_permissible_list(VA, "va-2026")}
    assert set(recs) == {"P3601", "P0830", "MM-T1515", "BP4354", "BP4328", "P6025"}
    assert (recs["BP4354"].name, recs["BP4354"].brand) == ("Smash Hit", "Brothers Pyrotechnics")
    assert recs["BP4328"].name == "Flight Of Fancy"
    assert recs["P6025"].brand == "Winda Fireworks"           # from "( Panda/WINDA )"
    assert recs["P3601"].brand == ""                         # P#### alone is not proof of Winda
    assert recs["P0830"].name == "Friendship Fountain ( Small)"
    assert recs["BP4354"].sources == ["va-2026"]


def test_a_state_list_import_keeps_a_shared_item_number_apart_and_can_be_run_again(tmp_path):
    db_path = tmp_path / "db.csv"
    ProductDB([Record(name="Tank Battle", brand="Winda Fireworks", sku="P3601", sources=["winda"])], db_path).save()
    listing = tmp_path / "va.txt"
    listing.write_text(VA, encoding="utf-8")
    for _ in range(2):
        assert main(["import-list", str(listing), "--source", "va-2025", "--db", str(db_path)]) == 0
    db = ProductDB.load(db_path)
    assert sorted(r.name for r in db.all_by_code("P3601")) == ["Fancy Town", "Tank Battle"]  # one number, two products
    assert len(db.records) == 7 and db.by_code("BP4354").sources == ["va-2025"]       # each list row once


def test_strict_merge_joins_on_codes_and_exact_names_only(tmp_path):
    db = ProductDB([Record(name="Golden Flower", brand="Winda Fireworks", sku="P0831")], tmp_path / "db.csv")
    db.merge_strict(Record(name="Golden Flowers", sku="P0831", sources=["va"]))      # same SKU → merged
    db.merge_strict(Record(name="Golden Flower", brand="Other Brand", sources=["va"]))  # same name, other brand → new
    db.merge_strict(Record(name="Golden Flow", sources=["va"]))                        # close name → new
    assert len(db.records) == 3
    assert "Golden Flowers" in db.records[0].aliases and db.records[0].sources == ["va"]


PAGE = """<html><head><title>Fireworks | TNT Fireworks | BLAST MASTER&reg;</title></head>
<h1>Reloadables</h1>
<div>Shots: 24</div><div>UPC: 27736033607</div>
<div data-video-preview-src="https://s1.tntfireworks.com/d/products/2995/preview-abc-web.mp4"></div>
<div data-video-preview-src="https://s1.tntfireworks.com/d/products/3717/preview-def-web.mp4"></div></html>"""


def test_tnt_page_parsing_restores_the_leading_zero():
    p = parse_tnt_page("https://www.tntfireworks.com/fireworks/cat/reloadables/2995-blast-master", PAGE)
    assert (p.name, p.upc, p.category, p.shots) == ("Blast Master", "027736033607", "Reloadables", 24)
    assert p.pid == "2995" and p.video.endswith("/2995/preview-abc-web.mp4")  # its own video, not 3717's
    assert parse_tnt_page("x", "<h1>No code here</h1>") is None


def test_tnt_sitemap_follows_nested_sitemaps():
    pages = {
        "https://www.tntfireworks.com/robots.txt": "User-agent: *\nSitemap: https://www.tntfireworks.com/sitemap.xml",
        "https://www.tntfireworks.com/sitemap.xml": "<loc>https://www.tntfireworks.com/sitemap-products.xml</loc><loc>https://www.tntfireworks.com/about</loc>",
        "https://www.tntfireworks.com/sitemap-products.xml": "<loc>https://www.tntfireworks.com/fireworks/cat/fountains/1-a</loc><loc>https://www.tntfireworks.com/fireworks/cat/cakes/2-b</loc>",
    }
    assert tnt_product_urls(pages.__getitem__) == ["https://www.tntfireworks.com/fireworks/cat/cakes/2-b", "https://www.tntfireworks.com/fireworks/cat/fountains/1-a"]


def test_maker_table_keeps_good_skus_and_drops_mangled_ones():
    from pf_builder.sources import parse_product_table
    tsv = ("input_name\turl\tstatus\tofficial_name\titem_number\tupc\ttype\tshots\tduration\tvideo_url\n"
           "Derranged\thttps://x/deranged/\tFOUND\tDeranged\t1004001\t\t500 Gram Cakes\t30\t40 Seconds\t\n"
           "Executioner\thttps://x/executioner/\tFOUND\tExecutioner\t8.05253E+11\t\tShow Starters\t9\t23 Seconds\t\n"
           "Light Brigade\thttps://x/light-brigade/\tNOT_FOUND\t\t\t\t\t\t\t\n"
           "NOTES: done\n")
    recs = parse_product_table(tsv, "World Class Fireworks", "worldclass")
    assert [(r.name, r.sku, r.category) for r in recs] == [("Deranged", "1004001", "500 Gram Cakes"), ("Executioner", "", "Show Starters")]
    assert recs[0].aliases == ["Derranged"] and recs[0].brand == "World Class Fireworks"


def test_eleven_digit_item_numbers_become_full_upcs():
    from pf_builder.sources import parse_product_table, upc_check_digit
    assert upc_check_digit("03600029145") == "2"  # textbook UPC-A example 036000291452
    tsv = ("input_name\tstatus\tofficial_name\titem_number\tupc\ttype\n"
           "Wreckless\tFOUND\tWreckless\t80525313129\t\tShow Starters\n")
    rec = parse_product_table(tsv, "World Class Fireworks", "worldclass")[0]
    assert rec.upcs == ["805253131293"] and rec.sku == "" and "upc-derived" in rec.sources
