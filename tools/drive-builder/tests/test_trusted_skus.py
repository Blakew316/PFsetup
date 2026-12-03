"""trusted_skus: a shop whose SKUs agree with the makers' own numbers gives item numbers, joins and new products."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from pf_builder.productdb import ProductDB, Record  # noqa: E402
from trusted_skus import (FINALE, Known, damaged, holds_two_numbers, is_pro, joined_agree, read, repaired,  # noqa: E402
                          run, same_item, score_sources, trusted_sources)

DOM = "Dominator Fireworks"
WORDS = ("zebra falcon otter badger heron lynx bison cobra eagle gecko hyena ibis jackal koala lemur mantis narwhal "
         "ocelot panda quail raven sloth tapir urchin viper walrus yak puma camel dingo ferret gopher hornet iguana jaguar").split()


def upc(body: str) -> str:
    """An 11-digit body with its UPC-A check digit."""
    s = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(body))
    return body + str((10 - s % 10) % 10)


B1, B2, B3, B4 = upc("01234567890"), upc("03600029145"), upc("04210000526"), upc("07051080123")


def row(store, sku, name, **kw):
    return {"store": store, "sku": sku, "name": name, "brand": "Dominator", "upcs": [], **kw}


def write(path: Path, rows) -> None:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def test_a_bundles_sku_holds_two_numbers_and_one_number_does_not():
    for raw in ("DM931/932", "BP2959 & BP2960", "TG0167, TG0168", "TG0167 6/1"):
        assert holds_two_numbers(raw), raw
    for raw in ("DM931", "MB-8867", "DM 931", "P5179/S", "DM2140A"):
        assert not holds_two_numbers(raw), raw


def test_pro_items_are_told_by_class_or_by_a_show_catalogues_name():
    assert is_pro({"class": "1.3G"}, "Red Peony")
    assert is_pro({"section": "Professional"}, "Red Peony")
    for name in ("Cake - 42s Blue Tail to Strobe", "62mm Red Peony Shell", "Pro Line Fan Cake", "Comet with e-match",
                 "30mm Single Shot Silver Tiger Tail", "Display Cake - 100s Red and Green Dahlia", "Proline brocade to blue"):
        assert is_pro({}, name), name
    for name in ("Knock Your Socks Off", "Smoke Balls", "Fountain of Youth", "Ground Bloom Flowers"):
        assert not is_pro({"class": "1.4G"}, name), name


def test_finales_consumer_section_counts_whatever_its_class_says_and_its_pro_sections_mark_the_number_pro(tmp_path):
    known = Known(ProductDB([Record(name=f"Item {w}", brand=DOM, sku=f"DM{101 + i}") for i, w in enumerate(WORDS[:5])],
                            tmp_path / "db.csv"))

    def fin(section, cls):
        return read({"store": FINALE, "brand": "Dominator", "sku": "DM555", "name": "Brocade Mine", "upcs": [],
                     "section": section, "class": cls}, FINALE, known)

    assert fin("Consumer Fireworks", "500g Cake")[3] is False and fin("Consumer Fireworks", "1.4G")[3] is False
    assert fin("Professional Fireworks", "1.4G")[3] is True and fin("European Fireworks", "Cake")[3] is True
    assert fin("Consumer Fireworks", "1.3G")[3] is True and fin("Community Effects", "Cake") is None


def test_a_name_with_lost_characters_is_damaged_but_a_question_in_a_name_is_not():
    assert damaged("Dark City Pack- Spawn ?it,  ??") and damaged("180'X3' Red/White/?Blue Bunting")
    for name in ('Got Ammo? 5" Canister 6pk', "Guess What???", "He or She?(Blue Smoke)", "Whatever?!"):
        assert not damaged(name) and repaired(name) == name, name
    assert repaired("Dark City Pack- Spawn ?it,  ??") == "Dark City Pack- Spawn"


def test_a_name_written_as_one_word_or_two_agrees():
    assert joined_agree("Nano Fury Standard Fountain", "Nanofury Fountain") and joined_agree("Boombox", "Boom Box 174-Shot")
    assert not joined_agree("Back Track 28-Shot", "Flashback 28 Shots") and not joined_agree("Of The Night", "Ofthe")


def test_a_pro_row_named_by_its_type_alone_does_not_count_against_a_shop(tmp_path):
    known = Known(ProductDB([Record(name=f"{w.title()} Blast", brand=DOM, sku=f"DM{100 + i}") for i, w in enumerate(WORDS)],
                            tmp_path / "db.csv"))
    out = tmp_path / "out"
    out.mkdir()
    write(out / "shop.example.com.jsonl",
          [row("shop.example.com", f"DM{100 + i}", f"{w.title()} Blast") for i, w in enumerate(WORDS[:20])]
          + [row("shop.example.com", f"DM{100 + i}", "25-Shot Pro-Line Cake") for i in range(20, 25)]
          + [row("shop.example.com", f"DM{100 + i}", f"{w.title()}blast") for i, w in enumerate(WORDS[25:30], 25)])
    assert score_sources(known, str(out)) == [("shop.example.com", 25, 0, 0, "shop.example.com.jsonl")]


def test_one_item_needs_more_than_one_shared_word():
    assert not same_item("Tank With Crackle", "Tank With Report")
    assert same_item("Spaceship", "Space Ship 25 Shot") and same_item("Night Owl", "Night Owl Crackle")


def test_a_source_is_trusted_with_30_agreeing_numbers_at_95_percent_and_never_a_pro_show_script():
    stats = [("a.com", 29, 0, 5, "a.jsonl"), ("b.com", 100, 6, 0, "b.jsonl"), ("c.com", 30, 1, 0, "c.jsonl"),
             ("pyroscript-template", 300, 0, 9, "p.jsonl")]
    assert trusted_sources(stats) == {"c.jsonl": "c.com"}


def test_a_number_is_written_the_way_the_maker_writes_its_numbers(tmp_path):
    db = ProductDB([Record(name=f"Item {w}", brand="Megabanger", sku=f"MB-{1001 + i}") for i, w in enumerate(WORDS[:5])]
                   + [Record(name=f"Item {w}", brand=DOM, sku=f"DM{101 + i}") for i, w in enumerate(WORDS[:5])], tmp_path / "db.csv")
    known = Known(db)
    assert known.spelled("Megabanger", "MB8867") == "MB-8867" and known.spelled(DOM, "DM-931") == "DM931"


def test_a_trusted_shop_gives_a_number_joins_a_split_listing_and_adds_what_two_sources_agree_on(tmp_path):
    held = [Record(name=f"{w.title()} Blast", brand=DOM, sku=f"DM{100 + i}") for i, w in enumerate(WORDS)]
    lone = Record(name="Thunder King", brand="", upcs=[B1])
    split_bar = Record(name="Night Owl Crackle", brand=DOM, upcs=[B2])
    split_num = Record(name="Night Owl", brand=DOM, sku="DM300")
    tank_bar = Record(name="Tank With Crackle", brand=DOM, upcs=[B3])
    tank_num = Record(name="Tank With Report", brand=DOM, sku="DM301")
    other_maker = Record(name="Twister Stix", brand="Cannon", upcs=[B4])
    db = ProductDB(held + [lone, split_bar, split_num, tank_bar, tank_num, other_maker], tmp_path / "db.csv")
    out = tmp_path / "out"
    out.mkdir()
    shop = "shop.example.com"
    write(out / "shop.example.com.jsonl",
          [row(shop, f"DM{100 + i}", f"{w.title()} Blast 6/1") for i, w in enumerate(WORDS)]
          + [row(shop, "DM200", "Thunder King", upcs=[B1]),                  # gives the barcode product its number
             row(shop, "DM300", "Night Owl Crackle", upcs=[B2]),             # the barcode and number listings are one item
             row(shop, "DM301", "Tank With Crackle", upcs=[B3]),             # ... but these are two items
             row(shop, "DM400", "Twister Stix", upcs=[B4]),                  # another maker's product: no number
             row(shop, "DM7/78", "Blast Combo - BUY 1 GET 1 FREE"),          # a bundle (glued, "DM778" looks like a number)
             row(shop, "DM777", "Glow Worm"),
             row(shop, "DM888", "Cake - 42s Blue Tail to Strobe"),            # a pro item
             row(shop, "DM555", "Brocade Mine")])                            # ... and one only the video calls pro
    write(out / "youtube-demos.jsonl",
          [row("youtube-demos", f"DM{100 + i}", f"{w.upper()} BLAST") for i, w in enumerate(WORDS)]
          + [row("youtube-demos", "DM777", "GLOW WORM 25 shots", video="https://www.youtube.com/watch?v=abcdefghijk"),
             row("youtube-demos", "DM999", "Lone Video"),                     # a title alone is not enough
             row("youtube-demos", "DM555", "Proline Brocade Mine")])

    db, n = run(db, str(out))

    assert n == dict(trusted=2, gained=1, joins=1, kept_apart=1, added=1, merged=0, thin=1)
    assert (lone.sku, lone.brand) == ("DM200", DOM) and "web-shop-example" in lone.sources
    assert split_bar not in db.records and B2 in split_num.upcs
    assert tank_bar in db.records and tank_num.upcs == [] and other_maker.sku == ""
    glow = db.records[-1]
    assert (glow.name, glow.sku, glow.video_url) == ("Glow Worm", "DM777", "https://www.youtube.com/watch?v=abcdefghijk")
    assert glow.sources == ["web-shop-example", "web-youtube-demos"]
    assert not [r for r in db.records if r.sku in ("DM888", "DM999", "DM778", "DM555")]
