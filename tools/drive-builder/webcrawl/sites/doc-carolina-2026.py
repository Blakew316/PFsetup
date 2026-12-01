"""Carolina Fireworks public Google Doc 'List of Items' (text export, 'Updated 6/17/2026'): category headings
followed by '* item' bullets. Names only - no item numbers, prices, packs, UPCs or links; the doc says it does not
list every item and some may be sold out. Brand: the doc lists the brands carried (World Class, Cutting Edge, BIG,
Megabanger, Brothers, Fisherman, Pyro Demon, Great Grizzly, Hog Wild, Boomer, Thunderbomb, Black Cat); a standalone
'BC' / 'WC' token in an item name is read as Black Cat / World Class (kept in brand_code too). The 'Shells' heading
holds parachutes (as printed). '(Continued)' headings are merged into their category."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://docs.google.com/document/d/1NpxUA9jM8-Q8a_ju9GBkTrxJxqMffaVLhaZcxvLLn8w/export?format=txt"
STORE = "carolinafireworks-2026-item-list"
CODES = {"BC": "Black Cat", "WC": "World Class"}

txt = d.download(URL, "gdoc-1Npx-carolina.txt").read_text(encoding="utf-8-sig").replace("\r", "")
rows, cat, started = [], "", False
for ln in txt.split("\n"):
    s = ln.strip()
    if not s or set(s) <= {"_"}: continue
    if s.startswith("Page ") and s.rstrip().endswith("of"): continue
    if s.startswith("* "):
        if not cat: continue
        raw = s[2:].strip()
        name = raw.rstrip("*").strip()
        toks = re.findall(r"\b(BC|WC)\b", name)
        brand = CODES[toks[0]] if toks else ""
        shots = re.search(r"(\d+)\s*Shots?\b", name, re.I)
        grams = re.search(r"([\d,]+)\s*g\b", name + " " + cat)
        extra = {"brand_code": toks[0]} if toks else {}
        rows.append(d.row(STORE, URL, name=name, name_raw=raw, brand=brand, sku="", category=cat,
                          shots=shots.group(1) if shots else "", grams=grams.group(1).replace(",", "") if grams else "",
                          case_price="", unit_price="", retail_price="", price="",
                          price_note="no price in Carolina Fireworks' item list (names only)", **extra))
        continue
    if s.startswith(("Updated", "List of Items", "Brands we carry", "**")): continue
    cat = re.sub(r"\s*\(Continued\)", "", s).strip()
d.write("carolina-2026", rows)
