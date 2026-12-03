"""join_copies: a product held more than once (same maker, item number, agreeing names) becomes one product."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from pf_builder.productdb import ProductDB, Record  # noqa: E402
from join_copies import join_copies  # noqa: E402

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
