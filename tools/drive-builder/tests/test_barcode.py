import json

from pf_builder.barcode import looks_lossy, match_key, split_codes

from conftest import REPO


def test_shared_vectors_match_the_tv_app_rules():
    vectors = json.loads((REPO / "spec" / "barcode-vectors.json").read_text())["vectors"]
    for vector in vectors:
        assert match_key(vector["input"]) == vector["key"], vector["why"]


def test_none_is_empty():
    assert match_key(None) == ""


def test_lossy_excel_codes_are_flagged():
    assert looks_lossy("6.90123E+12")
    assert not looks_lossy("7.1234567890E+10")
    assert not looks_lossy("071234567890")


def test_split_codes_accepts_common_separators():
    assert split_codes("0123, 0456 | 0789;0999\n1001") == ["0123", "0456", "0789", "0999", "1001"]


def test_slash_stays_inside_supplier_skus():
    assert split_codes("BP2975/G") == ["BP2975/G"]
    assert match_key("BP2975/G") == "BP2975G"
    assert split_codes("") == []
