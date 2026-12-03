"""unify_brands: one spelling per brand, misspellings joined to their brand, placeholder brands cleared."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from pf_builder.productdb import ProductDB, Record  # noqa: E402
from unify_brands import unify  # noqa: E402


def db_of(*brands):
    return ProductDB([Record(name=f"Item {i}", brand=b) for i, b in enumerate(brands)])


def test_spellings_and_misspellings_take_the_most_common_spelling():
    db = db_of("Raccoon Fireworks", "Raccoon Fireworks", "Racoon", "RACCOON",
               "Red Lantern", "Red Lantern", "Red Lanter",
               "World Class Fireworks", "World Class Fireworks", "Jake'S Wolrd Class Fireworks",
               "Miracle Fireworks", "Miracle Fireworks", "Miricle", "Spirit Of 76", "Spirit Of 76", "Spirit Of 78")
    unify(db)
    assert [r.brand for r in db.records] == (["Raccoon Fireworks"] * 4 + ["Red Lantern"] * 3 + ["World Class Fireworks"] * 3
                                             + ["Miracle Fireworks"] * 3 + ["Spirit Of 76"] * 3)


def test_different_brands_that_look_alike_stay_apart():
    db = db_of("Shogun Fireworks", "Shogun Fireworks", "Showgun", "Pyro Demon Fireworks", "Pyro Depot", "Blackboxx", "Blackfox")
    unify(db)
    assert [r.brand for r in db.records] == ["Shogun Fireworks", "Shogun Fireworks", "Showgun", "Pyro Demon Fireworks",
                                             "Pyro Depot", "Blackboxx", "Blackfox"]


def test_placeholder_brands_are_cleared_but_real_brands_stay():
    db = db_of("Vendor-Unknown", "Not specified", "China Generic", "Private Label", "Generic", "Big Fireworks", "Chili Fireworks")
    unify(db)
    assert [r.brand for r in db.records] == ["", "", "", "", "", "Big Fireworks", "Chili Fireworks"]
