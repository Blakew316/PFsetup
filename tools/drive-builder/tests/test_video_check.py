import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from pf_builder.productdb import ProductDB, Record  # noqa: E402
from video_check import check, generic_name, shared  # noqa: E402


def _makers() -> list[Record]:
    """Enough products for each maker to count as one, with Black Cat's barcodes on them."""
    out = []
    for brand, prefix in (("Phantom Fireworks", "038269"), ("Black Cat Fireworks", "715244"),
                          ("World Class Fireworks", "805253"), ("Dominator Fireworks", "851866"),
                          ("Hot Fireworks", "694512"), ("Boomer Fireworks", "805253"), ("Winda Fireworks", "705108"),
                          ("Bright Star Fireworks", "705108")):
        out += [Record(name=f"{brand} item {i}", brand=brand, upcs=[f"{prefix}{i:05d}0"]) for i in range(4)]
    return out


def _video(r: Record, title: str, channel: str = "PyroClips", confidence: str = "high", vid: str = "") -> Record:
    """A demo video on a product: its own video unless one id is given to several products."""
    vid = vid or hashlib.sha1(f"{r.name}|{title}".encode()).hexdigest()[:11]
    r.video_url, r.video_title, r.video_channel, r.confidence = f"https://youtu.be/{vid}", title, channel, confidence
    return r


def test_a_video_naming_another_maker_and_not_the_products_own_goes():
    r = _video(Record(name="Magical Barrage 100's", brand="Dominator Fireworks"), "Phantom Fireworks - Magical Barrage (100 Shots)")
    dropped = check(ProductDB([*_makers(), r]), min_products=3)
    assert r.video_url == "" and r.confidence == "" and len(dropped) == 1 and "Phantom" in dropped[0]


def test_a_video_naming_the_products_own_maker_or_item_number_stays():
    both = _video(Record(name="Sky Painter", brand="Black Cat Fireworks"), "SKY PAINTER (Black Cat Fireworks)", "Dominator Fireworks")
    sku = _video(Record(name="Twitter Glitter", brand="Dominator Fireworks", sku="DM0530L"),
                 "DM-0530L Twitter Glitter, Jumbo 200G Cake by World Class")
    joined = _video(Record(name="Thunder Bomb", brand="Black Cat Fireworks"), "Thunder Bomb by Phantom", "BlackCatFireworksUSA")
    assert check(ProductDB([*_makers(), both, sku, joined]), min_products=3) == []
    assert both.video_url and sku.video_url and joined.video_url


def test_a_distributors_product_carrying_the_named_makers_barcode_keeps_the_video():
    r = _video(Record(name="Banger Candle", brand="Winco", upcs=["715244105113"]), "Black Cat Banger Candle")
    assert check(ProductDB([*_makers(), r]), min_products=3) == [] and r.video_url


def test_a_generic_name_needs_its_maker_or_item_number_in_the_video():
    raceway = _video(Record(name="10/400", brand="Megabanger"), "Who Will Win At Pocono Raceway (Windows 10 400)")
    candle = _video(Record(name="5 Ball Roman Candle", brand="TNT Fireworks"), "5 Ball Roman Candle demo")
    own = _video(Record(name="5 Ball Roman Candle", brand="Black Cat Fireworks"), "5 Ball Roman Candle", "Black Cat Fireworks")
    distinct = _video(Record(name="Heli", brand="Megabanger"), "HELI flying spinner")
    dropped = check(ProductDB([*_makers(), raceway, candle, own, distinct]), min_products=3)
    assert len(dropped) == 2 and raceway.video_url == "" and candle.video_url == ""
    assert own.video_url and distinct.video_url


def test_a_word_of_the_products_own_name_is_not_another_maker():
    r = _video(Record(name="Phantom Menace", brand="Black Cat Fireworks", sku="BC1234"), "Phantom Menace 500g")
    assert check(ProductDB([*_makers(), r]), min_products=3) == [] and r.video_url


def test_verified_videos_and_products_without_a_maker_are_left_alone():
    verified = _video(Record(name="Magical Barrage", brand="Dominator Fireworks"), "Phantom Fireworks - Magical Barrage",
                      confidence="verified")
    nobrand = _video(Record(name="Twister 35's"), "TWISTER 35 SHOT - Phantom Fireworks")
    assert check(ProductDB([*_makers(), verified, nobrand]), min_products=3) == []
    assert verified.video_url and nobrand.video_url


def test_generic_names():
    for n in ("10/400", "5 Ball Roman Candle", "#10 Bamboo Sparklers", "2 Oz. Rockets", "Assorted Fountain",
              "100 Shot Saturn Missile", '36" Morning Glory Sparklers', "Blue Star"):
        assert generic_name(n), n
    for n in ("Heli", "Magical Barrage 100's", "Mighty Cracker", "Twitter Glitter Jumbo", "Bug King 25 Shots"):
        assert not generic_name(n), n


def test_a_one_word_maker_is_named_only_with_fireworks_or_pyro_after_it():
    spam = _video(Record(name="Red Hot Rocket Pack", brand="Dominator Fireworks"), "Hot Sale Fireworks High Quality Red Hot Rocket Pack")
    named = _video(Record(name="Crazy Comet", brand="Dominator Fireworks"), "Crazy Comet - Hot Fireworks 2025")
    inside = _video(Record(name="Kush King", brand="World Class Fireworks"), "Kush King 500 Gram 162 Shot Fireworks Cake")
    tagged = _video(Record(name="Lucky Duck", brand="Dominator Fireworks"), "Lucky Duck #HotFireworksUSA")
    dropped = check(ProductDB([*_makers(), spam, named, inside, tagged]), min_products=3)
    assert spam.video_url and inside.video_url and named.video_url == "" and tagged.video_url == "" and len(dropped) == 2


def test_a_dealers_channel_or_a_sister_maker_is_not_another_maker():
    dealer = _video(Record(name="Sniper Shot", brand="Dominator Fireworks"), "Sniper Shot", "Boomer Fireworks")
    sister = _video(Record(name="Shriek Freak", brand="Bright Star Fireworks"), "Shriek Freak 22 Shot by Winda Fireworks")
    assert check(ProductDB([*_makers(), dealer, sister]), min_products=3) == []
    assert dealer.video_url and sister.video_url


def test_a_video_several_products_carry_stays_only_on_the_one_its_real_title_names():
    one = "aaaaaaaaaaa"
    box = _video(Record(name="Jack In The Box", brand="TNT Fireworks", sku="SP-T1569"), "Jack In The Box", "TNT", "medium", one)
    flowers = _video(Record(name="Blossoming Flowers Fountain", brand="TNT Fireworks"), "Blossoming Flowers Fountain",
                     "TNT", "medium", one)
    sparkler = _video(Record(name="#10 Gold Sparkler", brand="TNT Fireworks"), "#10 Gold Sparkler", "TNT", "medium", one)
    dropped = shared(ProductDB([box, flowers, sparkler]), {"aaaaaaaaaaa": "JACK IN THE BOX SP-T1569"})
    assert box.video_title == "JACK IN THE BOX SP-T1569" and box.video_url
    assert flowers.video_url == "" and sparkler.video_url == "" and len(dropped) == 2


def test_without_the_real_title_a_shared_video_stays_where_most_stored_titles_name_the_product():
    a = _video(Record(name="Rowdy Rampage", brand="Dominator Fireworks"), "Rowdy Rampage 9 Shot", vid="aaaaaaaaaaa")
    b = _video(Record(name="Rowdy Rampage 9 Shot", brand="Dominator Fireworks"), "Rowdy Rampage", vid="aaaaaaaaaaa")
    c = _video(Record(name="Snafu", brand="Dominator Fireworks"), "Snafu", vid="aaaaaaaaaaa")
    copied = [_video(Record(name=n, brand="TNT Fireworks"), n, vid="bbbbbbbbbbb") for n in ("Pit Stop", "Party Time", "Smoke Ball")]
    shared(ProductDB([a, b, c, *copied]))
    assert a.video_url and b.video_url and c.video_url == ""
    assert all(r.video_url == "" for r in copied)  # a title copied from each product's own name names no one


def test_a_verified_video_or_one_on_a_single_product_is_left_alone():
    one = _video(Record(name="Pit Stop", brand="TNT Fireworks"), "Something Else Entirely")
    v1 = _video(Record(name="Alpha", brand="TNT Fireworks"), "Alpha", confidence="verified", vid="ccccccccccc")
    v2 = _video(Record(name="Beta", brand="TNT Fireworks"), "Beta", confidence="verified", vid="ccccccccccc")
    assert shared(ProductDB([one, v1, v2])) == [] and one.video_url and v1.video_url and v2.video_url
