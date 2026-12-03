"""rows.clean: listing pages go, product pages and documents stay."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from rows import clean, product_name, strip_pack_text  # noqa: E402


def row(store, url, name):
    return {"store": store, "url": url, "name": name, "upcs": [], "sku": ""}


def test_query_urls_that_name_one_product_are_product_pages():
    kept = clean([row("a.com", "https://a.com/shop/product_info.php?products_id=18", "Shhhh!"),
                  row("b.com", "https://b.com/index.php?main_page=product_info&products_id=1460", "Crackling Comet"),
                  row("c.com", "https://c.com/mm5/merchant.mvc?Screen=PROD&Product_Code=P5604", "Golden Palm"),
                  row("d.gov", "https://d.gov/gateway/notice_Files.asp?ID=3543330", "Gold Sparkler"),
                  row("e.com", "https://e.com/?list_57/633.html", "Jewel Strike")])
    assert len(kept) == 5


def test_rows_from_filtered_listing_urls_are_dropped():
    kept = clean([row("a.com", "https://a.com/raccoon/?page=5", "Raccoon Fireworks - Page 5"),
                  row("a.com", "https://a.com/brothers/?sort=price", "Brothers Fireworks"),
                  row("a.com", "https://a.com/products/jewel-strike", "Jewel Strike")])
    assert [r["name"] for r in kept] == ["Jewel Strike"]


def test_the_lines_of_one_document_are_kept():
    url = "https://docs.google.com/spreadsheets/d/1abc/export?format=xlsx"
    names = ["Atom Smasher", "Catapult", "Comet Blast", "Exoskeleton", "Flower Sea-A", "Little J"]
    assert len(clean([row("sheet", url, n) for n in names])) == 6


def test_demo_video_rows_are_still_left_to_the_video_matcher():
    url = "https://www.youtube.com/watch?v=jMHkvDyMl5g"
    assert clean([row("youtube-demos", url, n) for n in ["A1", "B2", "C3", "D4", "E5"]]) == []


def test_pack_and_case_text_after_a_name_goes():
    cases = {
        "10 Ball Blue Candle(Case Pack:24/6)": "10 Ball Blue Candle",
        "100 Dollar Special (Case Pack: 1/1)": "100 Dollar Special",
        "Hot Dog 16/1": "Hot Dog",
        "Skull Strobe Rocket 2/10/1": "Skull Strobe Rocket",
        "Pop Pop Snappers (6/50/32) (Case)": "Pop Pop Snappers",
        "Big Tom Thumbs Firecrackers Case 320/10/30": "Big Tom Thumbs Firecrackers",
        "#20 BC Sparkler Single box of 4/1": "#20 BC Sparkler",
        "Smokeless Birthday Candle Box of 30/4": "Smokeless Birthday Candle",
        "Earth Shaker By SC (Case - 2 Units)": "Earth Shaker",
        "KAREN KILLER BY 866(1/2)(Case - 1 Unit)": "KAREN KILLER",
        "FOUR ELEMENTS ASSORTED CASE BY BW(1/4) (Case - 4 Units Mixed)": "FOUR ELEMENTS ASSORTED CASE",
        "Bullet Justice By Rl (2/1)": "Bullet Justice",
        "3 PACK PYRO SHELLS BY 866-AM(3/24) (Case - 3 Units)": "3 PACK PYRO SHELLS",
        "Cant Touch This By W(": "Cant Touch This",
    }
    for raw, want in cases.items():
        assert strip_pack_text(raw) == want, raw


def test_sizes_and_ratios_that_belong_to_the_name_stay():
    for name in ("Artillery Shells 1 3/4", "1 3/4 Artillery Blue Box", "Never Forget 9/11", "Open 24/7",
                 'Little Dynamite 1-1/2"', "4/1", "Stand By Me", "Death By Stereo", "One if by Land"):
        assert strip_pack_text(name) == name, name


def test_a_shops_wholesale_prefix_and_case_text_go_from_product_names():
    assert product_name("Wholesale Fireworks Caught Ya Looking") == "Caught Ya Looking"
    assert product_name("Wholesale Fireworks Whistling Moon Travelers With Report Case 20/12/12") == \
        "Whistling Moon Travelers With Report"
    assert product_name("Wholesale Fireworks - Mardi Gras") == "Mardi Gras"
    assert product_name("Wholesale Fireworks") == "Wholesale Fireworks"   # nothing after it: left alone


def test_a_shops_promotion_goes_from_the_name_but_names_that_only_sound_like_one_stay():
    for raw, want in (("Thug Life BUY 1 GET 1 FREE", "Thug Life"), ("Assorted Color Snakes - BUY 1 GET 3 FREE", "Assorted Color Snakes"),
                      ("Neon Stars Special Over 50% Off", "Neon Stars"), ("WILLOW AMONG PALMS (Closeout)", "WILLOW AMONG PALMS"),
                      ("Sky Team - Buy 1 Get 1 FREE", "Sky Team")):
        assert product_name(raw) == want, raw
    for name in ("Knock Your Socks Off", "Yard Sale", "Buy 2Get 1 Free", "Big Deal", "Special Offer"):
        assert product_name(name) == name, name
