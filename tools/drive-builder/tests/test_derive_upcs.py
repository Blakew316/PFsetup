"""derive_upcs: barcodes from item numbers only where the maker's known barcodes follow the rule; duplicates joined."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from pf_builder.productdb import ProductDB, Record  # noqa: E402
from derive_upcs import barcode, check_digit, derive  # noqa: E402

TSKY = "T-Sky Fireworks"
LOW = {"min_known": 2, "min_range": 2}


def known(sku, name, code=None):
    return Record(name=name, brand=TSKY, sku=sku, upcs=[code or barcode("8415271{d}", sku[2:])], sources=["web-store"])


def bare(sku, name):
    return Record(name=name, brand=TSKY, sku=sku, sources=["web-t-skyfireworks"])


def test_check_digit_matches_real_barcodes():
    assert check_digit("84152715721") == "7"      # T-Sky TS5721
    assert check_digit("70510840240") == "3"      # Winda P4024
    assert check_digit("80525301340") == "7"      # World Class


def test_item_number_only_products_get_the_barcode_the_rule_gives():
    db = ProductDB([known("TS5100", "Alpha"), known("TS5101", "Bravo"), bare("TS5284", "12'S Jaguar In Jungle"),
                    bare("TS5284A", "Odd One"), Record(name="Other Maker", brand="Winco", sku="TS5300")])
    new, stats, _ = derive(db, **LOW)
    jaguar = next(r for r in new.records if r.sku == "TS5284")
    assert jaguar.upcs == ["841527152847"] and "upc-derived" in jaguar.sources
    assert stats["derived"] == 1
    assert next(r for r in new.records if r.sku == "TS5284A").upcs == []     # not the rule's item number shape
    assert next(r for r in new.records if r.brand == "Winco").upcs == []      # another maker


def test_a_rule_the_known_barcodes_do_not_follow_is_not_used():
    off = known("TS5102", "Charlie", "012345678905")
    db = ProductDB([known("TS5100", "Alpha"), off, bare("TS5200", "Delta")])
    new, stats, _ = derive(db, **LOW)
    assert next(r for r in new.records if r.sku == "TS5200").upcs == [] and stats["derived"] == 0


def test_a_range_that_uses_another_prefix_gets_nothing():
    # T-Sky's 0xxx items carry 840142 barcodes: the maker-wide rule holds, the TS0 range does not follow it
    db = ProductDB([known("TS5100", "Alpha"), known("TS5101", "Bravo"), known("TS5102", "Charlie"),
                    known("TS0503", "Four Ways", "840142205037"), known("TS0505", "Dice", "840142205051"),
                    known("TS0523", "Spectacle"), bare("TS0511", "Fourth Of July Finale"), bare("TS5103", "Delta")])
    new, stats, _ = derive(db, min_share=0.6, maker_share=0.6, **LOW)
    assert next(r for r in new.records if r.sku == "TS0511").upcs == []
    assert next(r for r in new.records if r.sku == "TS5103").upcs == ["841527151031"] and stats["derived"] == 1


def test_the_same_product_listed_twice_is_joined_and_others_are_left_alone():
    store_copy = Record(name="Jewel Strike - 100 Shot", brand=TSKY, upcs=["841527152823"], sources=["web-store"])
    unrelated = Record(name="Blue Thunder Fountain", brand="Some Store", upcs=["841527152243"], sources=["web-x"])
    pink = known("TS4121", "352'S Rotating Machine Gun (Pink)", "841527141209")   # the store gave TS4120's code
    db = ProductDB([known("TS5100", "Alpha"), known("TS5101", "Bravo"), store_copy, unrelated, pink,
                    known("TS4122", "Echo"), known("TS4123", "Foxtrot"), bare("TS5282", "100'S Jewel Strike"),
                    bare("TS5224", "10'S Golden Palm"), bare("TS4120", "352'S Rotating Machine Gun")])
    new, stats, conflicts = derive(db, min_share=0.6, maker_share=0.6, **LOW)
    assert len(new.records) == 9
    assert store_copy.sku == "TS5282" and "100'S Jewel Strike" in store_copy.aliases
    assert next(r for r in new.records if r.sku == "TS5224").upcs == []       # code is on an unrelated product
    assert next(r for r in new.records if r.sku == "TS4120").upcs == []       # code is on another item number
    assert pink.aliases == [] and unrelated.name == "Blue Thunder Fountain"
    assert stats["joined"] == 1 and stats["left_out"] == 2 and len(conflicts) == 2


def test_a_store_listing_found_through_the_makers_barcode_takes_the_makers_name():
    winco = Record(name="Close Encounters", brand="Winco", upcs=["841527152823"], sources=["web-store"])
    db = ProductDB([known("TS5100", "Alpha"), known("TS5101", "Bravo"), winco, bare("TS5282", "Close Encounters")])
    new, stats, _ = derive(db, **LOW)
    assert stats["joined"] == 1 and len(new.records) == 3
    assert winco.brand == TSKY and winco.sku == "TS5282"


def test_a_joined_listing_keeps_the_better_rated_demo():
    store = Record(name="Jewel Strike", brand=TSKY, upcs=["841527152823"], video_url="https://youtu.be/aaaaaaaaaaa",
                   confidence="medium", sources=["web-store"])
    maker = bare("TS5282", "100'S Jewel Strike")
    maker.video_url, maker.video_channel, maker.confidence = "https://youtu.be/bbbbbbbbbbb", "T-Sky Fireworks", "verified"
    new, stats, _ = derive(ProductDB([known("TS5100", "Alpha"), known("TS5101", "Bravo"), store, maker]), **LOW)
    assert stats["joined"] == 1 and store.video_url.endswith("bbbbbbbbbbb") and store.confidence == "verified"
