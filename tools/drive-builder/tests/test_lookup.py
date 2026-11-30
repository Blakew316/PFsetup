from pf_builder.lookup import Candidate, brand_from_sku, category_hint, lookup, score, skus_in


def fake_search(results):
    calls = []

    def search(query, limit):
        calls.append(query)
        return results.get(query, [])
    search.calls = calls
    return search


def test_skus_are_read_from_titles_but_not_sizes_or_shot_counts():
    assert skus_in("RA530290 Archsentinels by Raccoon Fireworks - RDX Cake") == ["RA530290"]
    assert skus_in("MERA530290 Archsentinels 6/") == ["RA530290"]
    assert skus_in("Blond Joke BP2975/G 500G 36S") == ["BP2975/G"]
    assert skus_in("Angry Beaver 14 shot 200G cake M5000") == []


def test_sku_prefixes_name_the_brand():
    assert brand_from_sku("bp2453") == "Brothers Pyrotechnics"
    assert brand_from_sku("RA530290") == "Raccoon Fireworks"
    assert brand_from_sku("P5011") == "Winda Fireworks"
    assert brand_from_sku("XYZ1") == ""


def test_category_hint_from_merchant_headers():
    assert category_hint("500 Gram Muiltshot") == "500g cake"
    assert category_hint("00 Fountians") == "fountain"
    assert category_hint("00 Artilly Shells") == "artillery shell"


def test_demo_beats_review_and_wrong_category():
    demo = Candidate("a", "Taco Tuesday 500g Fountain Firework", "Jake's Fireworks", 84)
    cake = Candidate("b", "Taco Tuesday 12 shot 200g cake by Mag Value", "Den Fireworks", 60)
    review = Candidate("c", "Taco Tuesday fountain REVIEW and haul", "Someone", 900)
    scores = {c.video_id: score(c, "Taco Tuesday", category="Fountains").score for c in (demo, cake, review)}
    assert scores["a"] > scores["b"] and scores["a"] > scores["c"]


def test_lookup_learns_sku_and_brand_from_titles():
    results = {
        "Archsentinels firework": [
            Candidate("x1", "RA530290 Archsentinels by Raccoon Fireworks - RDX Cake", "Fireworks Factory Direct", 51),
            Candidate("x2", "RA530290 Archsentinels RACCOON FIREWORKS 1.4G", "Raccoon Fireworks", 51),
            Candidate("x3", "Fireworks compilation 2026", "Random", 1800),
        ]
    }
    result = lookup("Archsentinels", search=fake_search(results))
    assert result.sku == "RA530290"
    assert result.brand == "Raccoon Fireworks"
    assert result.best.video_id == "x2"  # maker's own channel wins once the brand is known
    assert result.confidence == "high"


def test_lookup_with_sku_searches_by_sku_first_and_stops_when_sure():
    search = fake_search({
        "BP2453 Light Brigade": [Candidate("g", "BP2453 Light Brigade 42 shots", "Brothers Pyrotechnics", 73)],
    })
    result = lookup("Light Brigade", sku="BP2453", search=search)
    assert result.confidence == "high" and result.best.video_id == "g"
    assert search.calls == ["BP2453 Light Brigade"]


def test_nothing_found_is_reported_not_guessed():
    result = lookup("Completely Unknown Thing", search=fake_search({}))
    assert result.best is None and result.confidence == "none"


def test_partial_title_match_is_never_high():
    search = fake_search({"Magic firework": [Candidate("m", "Black Magic 500g cake", "X", 40)]})
    assert lookup("Magic", search=search).confidence in ("none", "low", "medium")
    search = fake_search({"Mad Scientist firework": [Candidate("m", "Scientist fountain", "X", 40)]})
    assert lookup("Mad Scientist", search=search).confidence in ("none", "low")


def test_variants_with_different_counts_are_told_apart():
    hundred = Candidate("h", "K1130C12 100 Shot Saturn Missile By Jorge Fireworks (Demo)", "X", 40)
    quarter = Candidate("q", "Saturn Missile 25 shot", "X", 40)
    want = "Saturn Missles 25 Shot"
    assert score(quarter, want).score > score(hundred, want).score


def test_misspellings_and_plurals_still_match():
    assert "full name in title" in score(Candidate("w", "Whirly Bird 25s", "X", 30), "Whirley Bird").reasons
    assert "full name in title" in score(Candidate("s", "Super Annoying strobe", "X", 30), "Super Annoyings").reasons


def test_one_word_name_inside_a_longer_product_name_is_marked_down():
    other = score(Candidate("f", "Fantastic Frenzy 200g Fountain", "X", 40), "Frenzy", category="200 Gram Multishot")
    right = score(Candidate("r", "Frenzy firework 200g cake from World Class", "X", 40), "Frenzy",
                  category="200 Gram Multishot")
    assert right.score > other.score + 20


def test_conflicting_sku_is_penalised():
    wrong = score(Candidate("d", "DONUT SHELLS (6\") P8045 WINDA FIREWORKS", "X", 40), "Donut Shells", sku="P8084")
    assert "title shows a different SKU" in wrong.reasons


def test_only_the_whole_brand_counts_as_the_makers_channel():
    def bonus(brand, channel):
        return "maker's own channel" in score(Candidate("x", "Monkey Business demo", channel, 40), "Monkey Business",
                                              brand=brand).reasons
    assert bonus("Big King Fireworks", "Big King Fireworks")
    assert not bonus("Big King Fireworks", "BigFireworks")          # another brand that starts with the same word
    assert bonus("Black Cat Fireworks", "BlackCatFireworksUSA")
    assert not bonus("Black Cat Fireworks", "Black Scorpion Fireworks")
    assert bonus("T-Sky Fireworks", "T-Sky Fireworks")
    assert not bonus("T-Sky Fireworks", "Stateline Fireworks Inc")  # T-Sky's first word, "t", is in most names
    assert bonus("Dominator", "Dominator Fireworks")
