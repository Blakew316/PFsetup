"""Mess's Fireworks (fireworks1.com, Great Bend PA) older retail price lists, 2021 / 2022 / 2023: same layout family
as the 2026 list (doc-fireworks1-2026.py): name, unit retail price, case count, discounted case price ("Case Prices
are 20% off Retail"; 'No Disc.' = no case discount), brand code and the maker's item number. Accessories at the end
(fuse, punks, racks...) carry only a unit price. One output per year (doc-fireworks1-<year>.jsonl), store label with
the year. The 2021 list offered wholesale by e-mail ($2,000 minimum); prices here are the printed retail prices."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
DOCS = [("2021", "https://fireworks1.com/uploads/file/2021_price_list.pdf", "fireworks1-2021.pdf"),
        ("2022", "https://fireworks1.com/uploads/file/2022_price_list_Working(1).pdf", "fireworks1-2022.pdf"),
        ("2023", "https://fireworks1.com/uploads/file/2023_price_list_Done.pdf", "fireworks1-2023.pdf")]
# same conservative code map as the 2026 reader; other codes stay in brand_code
BRANDS = {"TG": "Top Gun", "WIN": "Winda", "WC": "World Class", "CE": "Cutting Edge", "BP": "Brothers", "BR": "Brothers",
          "BC": "Black Cat", "FOA": "Fireworks Over America"}
ROW = re.compile(r"^\s*(\S.*?)\s{2,}\$([\d,]+\.\d\d)\s+(\d+|--)\s+(No Disc\.?|\$[\d,]+\.\d\d|--)\s+(\S+)(?:\s+(\S+))?\s*$")
BARE = re.compile(r"^\s*(\S.*?)\s{2,}\$([\d,]+\.\d\d)\s*$")
LOOSE = re.compile(r"^\s*(\S.*?)\s{2,}\$?(\d[\d,]*\.\d\d)\s{2,}(\S.*?)\s*$")   # odd rows: '?', '#VALUE!', 'NA', '-', no '$'
ORPHAN = re.compile(r"^\s{40,}([A-Z0-9][A-Z0-9\-]{2,})\s*$")
SKIP = re.compile(r"(?i)subject to|price list|available|website|wholesale|main st|^\s*name\s|^\s*case price|^\s*discounted|"
                  r"^\s*\d{3}-\d{3}-\d{4}|^\s*\d{3}-\d{3}-\d{4}|interested in|discretion|^\s*brand\s|item number|case count")


def loose(lo):
    """(name, price, case count, disc, code, item) from a row whose middle columns hold placeholders."""
    name, price, rest = lo.groups()
    toks = re.split(r"\s{2,}", rest)
    cc = disc = ""
    left = []
    for t in toks:
        if re.fullmatch(r"\d+", t) and not cc and not left: cc = t
        elif re.fullmatch(r"\$[\d,]+\.\d\d", t) and not left: disc = t if t != "$0.00" else ""
        elif re.fullmatch(r"(?i)no disc\.?", t) and not left: disc = "No Disc."
        elif re.fullmatch(r"(?i)\?|#VALUE!|NA|n/a|-+", t) and not left: pass
        else: left.append(t)
    if len(left) > 2 or any(" " in t for t in left): return None
    code, item = (left + ["", ""])[:2]
    if code and not re.fullmatch(r"[A-Z0-9]{1,4}", code): return None
    return name, price, cc, disc, code, item


def parse(year, url, fn):
    store = f"fireworks1-com-{year}-pricelist"
    text = d.pdftext(d.download(url, fn))
    rows, cat, seen = [], "", set()
    prev = ""
    for ln in text.split("\n"):
        blank_before, prev = not prev.strip(), ln
        m = ROW.match(ln); b = None if m else BARE.match(ln)
        if not m and not b:
            lo = LOOSE.match(ln)
            if lo and not SKIP.search(ln):
                m = loose(lo)
        if not m and not b:
            o = ORPHAN.match(ln)
            if o and rows and not rows[-1]["sku"] and rows[-1].get("brand_code"):
                rows[-1]["sku"] = o.group(1); continue
            s = ln.strip()
            # a section heading stands after a blank line; a bare name inside a section (no price) is not one
            if s and blank_before and "$" not in s and len(s) < 60 and not SKIP.search(s) and not ORPHAN.match(ln): cat = s
            continue
        if isinstance(m, tuple):
            name, price, cc, disc, code, item = m
        elif m:
            name, price, cc, disc, code, item = m.groups()
        else:
            (name, price), cc, disc, code, item = b.groups(), "", "", "", ""
        item = "" if not item or item in ("N/A",) or set(item) <= {"-"} else item
        code = "" if not code or set(code) <= {"-"} or code == "N/A" else code
        cc = "" if not cc or cc in ("--", "0") else cc
        if code and not item and len(code) >= 4 and re.search(r"\d", code):   # brand cell empty: the item number shifted left
            code, item = "", code
        unit = price.replace(",", "")
        case = disc.replace("$", "").replace(",", "") if disc.startswith("$") else ""
        key = (name.strip().lower(), item, unit, cc)
        if key in seen: continue
        seen.add(key)
        extra = {"brand_code": code} if code else {}
        shots = None if re.search(r"(?i)\brack\b", name) else re.search(r"(\d+)\s*Shots?\b", name, re.I)
        tier = "case price = 20% off retail for a full case" if case else ("no case discount ('No Disc.')" if disc.startswith("No") else "")
        rows.append(d.row(store, url, name=name.strip(), brand=BRANDS.get(code, ""), sku=item, category=cat,
                          shots=shots.group(1) if shots else "", pack=cc, case_count=cc,
                          case_price=case, unit_price=unit, price=case or unit, price_tier=tier,
                          price_note=(f"discounted CASE price (case of {cc}), Mess's Fireworks {year} retail price list; unit_price = retail each") if case
                          else f"unit RETAIL price, Mess's Fireworks {year} retail price list", **extra))
    d.write(f"fireworks1-{year}", rows)


for year, url, fn in DOCS:
    parse(year, url, fn)
