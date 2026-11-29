from pf_builder.productdb import ProductDB, Record, name_key


def test_name_key_ignores_case_and_punctuation():
    assert name_key("High Falutin'") == name_key("high falutin")
    assert name_key("Stop Looking... I Found It!") == "stop looking i found it"


def test_find_by_upc_sku_name_and_fuzzy_name(tmp_path):
    db = ProductDB([Record(name="Saturn Missiles 100 Shot", brand="World Class", sku="",
                           upcs=["071234567890"])], tmp_path / "db.csv")
    db.upsert(Record(name="Light Brigade", brand="Brothers Pyrotechnics", sku="BP2453"))
    assert db.by_code("0071234567890").name == "Saturn Missiles 100 Shot"  # EAN-13 form of the UPC
    assert db.by_code("bp-2453").name == "Light Brigade"
    assert db.by_name("light brigade").sku == "BP2453"
    assert db.by_name("Saturn Missles 100 shot").name == "Saturn Missiles 100 Shot"  # merchant typo
    assert db.by_name("Nothing Like It") is None


def test_upsert_merges_without_losing_codes_or_good_videos(tmp_path):
    db = ProductDB([], tmp_path / "db.csv")
    first = db.upsert(Record(name="Bump Bear", sku="P5011", video_url="https://y/verified", confidence="verified"))
    db.upsert(Record(name="Bump Bear 16's", sku="P5011", brand="Winda Fireworks", upcs=["123456789012"],
                     video_url="https://y/guess", confidence="medium"))
    assert len(db.records) == 1
    assert first.brand == "Winda Fireworks"
    assert first.upcs == ["123456789012"]
    assert "Bump Bear 16's" in first.aliases
    assert first.video_url == "https://y/verified"


def test_learn_code_and_round_trip(tmp_path):
    path = tmp_path / "db.csv"
    db = ProductDB([], path)
    record = db.upsert(Record(name="Zeus", category="Artillery Shells"))
    assert db.learn_code(record, "012345678905")
    assert not db.learn_code(record, "12345678905")  # same barcode, different length
    db.save()
    again = ProductDB.load(path)
    assert again.by_code("012345678905").name == "Zeus"
    assert [r.name for r in again.suggest("zeu")] == ["Zeus"]


def test_fuzzy_name_never_crosses_sizes_or_counts(tmp_path):
    db = ProductDB([Record(name="BMR RC 10 Ball Bang"), Record(name="Saturn Missiles 100 Shot")], tmp_path / "db.csv")
    assert db.by_name("BMR RC 5 Ball Bang") is None
    assert db.by_name("Saturn Missles 25 Shot") is None
    assert db.by_name("Saturn Missles 100 shot").name == "Saturn Missiles 100 Shot"


def test_strict_merge_uses_aliases_and_overrides_guessed_brands(tmp_path):
    db = ProductDB([Record(name="Blazing Eagle", video_url="https://y/1"),
                    Record(name="Mad Scientist", brand="Mad Ox Fireworks", video_url="https://y/2")], tmp_path / "db.csv")
    db.merge_strict(Record(name="Blazin' Eagle", aliases=["Blazing Eagle"], brand="World Class Fireworks", sku="1004366", sources=["wc"]))
    db.merge_strict(Record(name="Mad Scientist", brand="World Class Fireworks", sku="1004017", sources=["wc"]))
    assert len(db.records) == 2
    assert db.by_name("Blazing Eagle").sku == "1004366" and db.by_name("Blazing Eagle").video_url == "https://y/1"
    assert db.by_name("Mad Scientist").brand == "World Class Fireworks" and db.by_name("Mad Scientist").sku == "1004017"


def test_lookups_follow_merges_and_outside_changes():
    """The code/name indexes stay correct when records are merged, learn codes, or the list is replaced."""
    from pf_builder.productdb import ProductDB, Record
    db = ProductDB([Record(name="Kapow", brand="Brothers Pyrotechnics", sku="BP6040")])
    assert db.by_code("BP6040").name == "Kapow"
    db.merge_checked(Record(name="Kapow", brand="Brothers Pyrotechnics", upcs=["687985604005"], sku="BP6040"))
    assert db.by_code("687985604005").name == "Kapow"
    new = db.merge_checked(Record(name="Hit The Road Jack", brand="Brothers Pyrotechnics", upcs=["687985245819"]))
    assert db.by_code("687985245819") is new
    db.learn_code(new, "BP2458")
    assert db.by_code("BP2458") is new
    db.records = [Record(name="Other", sku="X100")]
    assert db.by_code("BP6040") is None and db.by_code("X100").name == "Other"
