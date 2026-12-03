import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from crawl import skip_title  # noqa: E402


def test_merchandise_fees_and_unmistakable_gear_are_skipped_whatever_the_shop_files_them_under():
    for title, kind in (("Gift Card", "Gift Cards"), ("Firecracker T-Shirt", ""), ("Shipping Insurance", ""),
                        ("Safety Fuse (12 ft)", "Novelties"), ("Visco Fuse 20 ft", "Fuse"), ("Two Hour Punks", "Novelties"),
                        ("90 Minute Punk 200-3", "Novelty"), ("Shot Rack Replacement Tubes", "Multi-Shot 500 Grams"),
                        ("Great Lakes Mortar Racks 3 in. 18-Shot Display Rack", "Mortars & Racks"),
                        ("24-Tube Serpent Shooter Rack", "Aerials"), ("Butane Lighter", ""), ("#10 Punks USA 5pc", ""),
                        ("12 Shot Fan Rack", "Aerials"), ("BLACK-12 shot rack", ""), ("6 SHOT RACK (Single)", "Cakes"),
                        ("Big Bang - 50 Shot Fireworks Display Rack", ""), ("Orange Medium Cannonfuse (18 sec/ft)", "Novelty"),
                        ("FAST ARTILLERY FUSE", "Artillery Shells"), ("ROCKET LAUNCH TUBE", "Rockets"), ("fusee20", "")):
        assert skip_title(title, kind), title


def test_a_name_that_says_what_firework_it_is_stays():
    for title in ("High Lighter 8-Shot Standard Aerial Cake", "M-1000 Single Fuse Firecracker", "Fuse Sparklers",
                  "MAGA Hat Fountain", "Black Cat Combo Cakes", "Roman Candle Bundle Deal", "Migraine 9 Shot Rack",
                  "Willow Finale Rack 9 shot", "Uncle Sam 3\" 9-Shot Rack", "Power Candle Assortment with Launching Tube"):
        assert not skip_title(title), title


def test_words_that_only_contain_a_gear_word_are_not_gear():
    for title in ("CyberPunk 224-XXL Aerial Cake", "Night Flighter", "Refuse To Lose", "Defuse The Situation",
                  "Flashbang Fuseless", "Punkin Chunkin"):
        assert not skip_title(title), title


def test_other_words_go_unless_the_shop_files_the_item_as_a_firework():
    assert not skip_title("Ticket To Ride", "Cakes") and skip_title("Ticket To Ride", "")
    assert not skip_title("Pyro Bundle", "Assortments") and skip_title("Pyro Bundle", "Gifts")
    assert skip_title("30mm Red Triple Comet iShot + ematch Single Shot Pro-Line", "1.4G Pro Single Shot")
    assert skip_title("Death Rack", "Multi-Shot 500 Grams")  # a lone gear word needs the name itself to say firework
