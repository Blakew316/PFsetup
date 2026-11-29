from pf_builder.naming import parse_stem, safe_name, video_stem


def test_round_trip():
    stem = video_stem(["071234567890", "0712-34567999"], "Dragon Fury")
    assert stem == "071234567890+071234567999__Dragon Fury"
    assert parse_stem(stem) == (["071234567890", "071234567999"], "Dragon Fury")


def test_unsafe_characters_are_removed():
    assert safe_name('Big "Bang": 50/50 <Pro>?') == "Big Bang 50 50 Pro"
    assert safe_name("A__B+C") == "A B and C"
    assert safe_name("...") == "Untitled"
    assert len(safe_name("x" * 300)) == 80


def test_bare_code_file_names_work():
    assert parse_stem("071234567890") == (["071234567890"], "071234567890")


def test_names_without_codes_are_rejected():
    assert parse_stem("my firework video") is None


def test_single_words_are_not_mistaken_for_codes():
    assert parse_stem("Finale") is None
