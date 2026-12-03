"""tidy_names: pack text and a shop's prefix leave the names already in the database."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webcrawl"))

from pf_builder.productdb import ProductDB, Record  # noqa: E402
from tidy_names import tidy  # noqa: E402


def test_names_and_aliases_lose_pack_text_and_an_alias_equal_to_the_name_goes(tmp_path):
    db = ProductDB([Record(name="Hot Dog 16/1", brand="Winda Fireworks", sku="P1234", aliases=["Hot Dog", "Hot Dog Fountain 24/1"]),
                    Record(name="Wholesale Fireworks Caught Ya Looking", brand="", upcs=["705108123450"]),
                    Record(name="Artillery Shells 1 3/4", brand="", upcs=["705108123467"])], tmp_path / "db.csv")
    assert tidy(db) == 2
    assert [r.name for r in db.records] == ["Hot Dog", "Caught Ya Looking", "Artillery Shells 1 3/4"]
    assert db.records[0].aliases == ["Hot Dog Fountain"]
    assert tidy(db) == 0   # running it again changes nothing
