"""rows.clean: listing pages go, product pages and documents stay."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from rows import clean  # noqa: E402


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
