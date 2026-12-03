"""join_copies: a product held more than once (same maker, item number, agreeing names) becomes one product."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from pf_builder.productdb import ProductDB, Record  # noqa: E402
from join_copies import join_copies, join_split_listings  # noqa: E402

BC = "Black Cat Fireworks"


def test_copies_of_one_product_become_one_carrying_everything_they_knew():
    first = Record(name="Shhhh!", brand=BC, sku="BC2212", sources=["va-2026", "yt-dealers"],
                   video_url="https://www.youtube.com/watch?v=vXGjUaPEf5s", confidence="high")
    copies = [Record(name="Shhhh!", brand=BC, sku="BC 2212", sources=["web-va"]) for _ in range(3)]
    fountain = Record(name="Shhhh! Fountain", brand=BC, sku="BC2212", upcs=["012345678905"], sources=["shop"])
    new, joined = join_copies(ProductDB([first, *copies, fountain]))
    assert joined == 4 and new.records == [first]
    assert first.upcs == ["012345678905"] and first.sources == ["va-2026", "yt-dealers", "web-va", "shop"]
    assert first.aliases == ["Shhhh! Fountain"] and first.video_url.endswith("vXGjUaPEf5s")


def test_the_product_keeps_the_best_rated_demo_of_its_copies():
    first = Record(name="Mighty Rattler", brand="Dominator Fireworks", sku="DM200", video_url="https://youtu.be/aaaaaaaaaaa",
                   video_channel="A Dealer", confidence="medium")
    copy = Record(name="Mighty Rattler", brand="Dominator Fireworks", sku="DM200", video_url="https://youtu.be/bbbbbbbbbbb",
                  video_channel="Dominator Fireworks", confidence="verified")
    guess = Record(name="Mighty Rattler", brand="Dominator Fireworks", sku="DM200", video_url="https://youtu.be/ccccccccccc",
                   confidence="low")
    new, joined = join_copies(ProductDB([first, copy, guess]))
    assert joined == 2 and new.records == [first]
    assert (first.video_url, first.video_channel, first.confidence) == ("https://youtu.be/bbbbbbbbbbb", "Dominator Fireworks",
                                                                        "verified")


def test_different_products_stay_apart():
    records = [Record(name="Crackling Comet", brand=BC, sku="BC2212"),              # same number, other name
               Record(name="Shhhh!", brand=BC, sku="BC2212"),
               Record(name="Shhhh!", brand="Other Maker", sku="BC2212"),          # another maker's number
               Record(name="10 Ball Roman Candle", upcs=["631527328348"]),         # no item number: two stores'
               Record(name="10 Ball Roman Candle", upcs=["805253349728"])]         # products, not copies
    new, joined = join_copies(ProductDB(list(records)))
    assert joined == 0 and new.records == records


def test_a_makers_item_number_listing_and_a_stores_barcode_listing_of_one_name_become_one():
    catalog = Record(name="Kid's Pack", brand=BC, sku="ATKP-1", sources=["va-2026"])
    store = Record(name="Kid’s Pack", brand=BC, upcs=["715244001705"], sources=["web-shop"],
                   video_url="https://youtu.be/aaaaaaaaaaa", confidence="high")
    new, joined, skipped = join_split_listings(ProductDB([catalog, store]))
    assert joined == 1 and new.records == [catalog] and skipped == []
    assert (catalog.sku, catalog.upcs, catalog.sources) == ("ATKP-1", ["715244001705"], ["va-2026", "web-shop"])
    assert catalog.video_url == "https://youtu.be/aaaaaaaaaaa"


def test_a_name_held_by_a_third_listing_or_by_another_maker_is_not_joined():
    records = [Record(name="Fountastic", brand=BC, sku="BC2174"),
               Record(name="Fountastic", brand=BC, upcs=["715244021741"]),
               Record(name="Fountastic", brand=BC, upcs=["715244921744"]),           # a third listing: which is it?
               Record(name="Galaxy", brand=BC, sku="BC6000"),
               Record(name="Galaxy", brand="Winda Fireworks", upcs=["705108123450"]),  # another maker's Galaxy
               Record(name="Comet", sku="X100"), Record(name="Comet", upcs=["705108123467"])]  # maker unknown
    new, joined, _ = join_split_listings(ProductDB(list(records)))
    assert joined == 0 and new.records == records


def test_for_a_maker_whose_barcodes_spell_the_item_number_the_barcode_has_to_agree():
    unit = [Record(name="Pound Rockets", brand=BC, sku="BC0448"), Record(name="Pound Rockets", brand=BC, upcs=["715244004485"])]
    case = [Record(name="Proud To Be An American", brand=BC, sku="BC6464"),
            Record(name="Proud to be an American", brand=BC, upcs=["715244964642"])]      # the case barcode: 7152449 6464
    other = [Record(name="Dynamite Debbie", brand=BC, sku="BC8460"),
             Record(name="Dynamite Debbie", brand=BC, upcs=["012345678905"])]             # not Black Cat's barcode
    new, joined, skipped = join_split_listings(ProductDB([*unit, *case, *other]))
    assert joined == 2 and new.records == [unit[0], case[0], *other]
    assert len(skipped) == 1 and "BC8460" in skipped[0]
