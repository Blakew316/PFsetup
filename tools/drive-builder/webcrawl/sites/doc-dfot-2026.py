"""Discount Fireworks of Texas public Google Sheet 'Inventory' (special-order list, 'taking orders now to July 1st',
2026): sections (200/350 gram assortments, 500 gram cakes, Saturn missiles, canister shells, artillery shells, roman
candles, compound cakes, fountains), columns PRODUCT | #/CASE | # SHOTS | # CASES | PRICE | Video (hyperlink).
The sheet has ~1060 rows but only ~80 are products; the rest are blank.

* #/CASE: Google Sheets turned most packs ('3/4', '12/1') into dates of the current year shown 'm/d'; they are
  turned back into 'month/day' text (a date 2024-12-12 is '12/12'). The artillery 'Packs' section heads this column
  '#/SHELL' and holds a single number (kept in pack, with pack_note).
* # SHOTS: per piece for cakes and candles, but for Saturn missiles, canister shells and artillery singles it is the
  count per CASE (case pack product, e.g. 4/24 canisters -> 96; artillery singles: shells x breaks per case). Where the value equals the product of the pack
  numbers, or the section is Saturn missiles, it goes to shots_per_case and shots is taken from the name ('25 Saturn
  Missile' -> 25) or left empty. In the fountains section the column is 'Min' (duration in minutes).
* # CASES: 0/2/3/5 - cases available to order (kept as cases_available).
* PRICE: the dealer's price for one case of the #/CASE pack (the sheet does not say 'case' in the price heading;
  the per-case reading comes from the #/CASE column and '# CASES' quantity column).
* Video: hyperlink target of the cell; YouTube links go to video, anything else (maker product pages, images,
  TikTok, Vimeo) to link. No item numbers, UPCs or brands in the sheet."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, datetime, math; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl

URL = "https://docs.google.com/spreadsheets/d/1xJ4RKrArkFUF--32Ycr50W6_wkMo9d8RLxSEYiBhDP0/export?format=xlsx"
STORE = "discountfireworksoftexas-2026-gsheet"
YT = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|shorts/|embed/))([\w-]{11})")


def text(v):
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


def money(v):
    if isinstance(v, (int, float)): return f"{v:.2f}"
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)", str(v or ""))
    return f"{float(m.group(1).replace(',', '')):.2f}" if m else ""


def pack_text(v):
    if isinstance(v, (datetime.datetime, datetime.date)): return f"{v.month}/{v.day}", True
    return text(v), False


path = d.download(URL, "gsheet-1xJ4-dfot.xlsx")
ws = openpyxl.load_workbook(path).worksheets[0]
wv = openpyxl.load_workbook(path, data_only=True).worksheets[0]
rows, sec, hdr = [], "", []
for r, rv in zip(ws.iter_rows(), wv.iter_rows()):
    v = [c.value for c in r] + [None] * 6
    vv = [c.value for c in rv] + [None] * 6
    if text(v[0]) == "PRODUCT": hdr = [text(x) for x in v[:6]]; continue
    if v[0] is not None and all(x is None for x in v[1:5]):
        if not hdr or text(v[0]).startswith("What is"): pass
        if not text(v[0]).startswith(("What is", "*")): sec = text(v[0]); hdr = []
        continue
    if not hdr or not text(v[0]) or vv[4] is None: continue
    raw = text(v[0])
    name = raw.rstrip("* ").strip()
    pack, was_date = pack_text(v[1])
    col2 = vv[2]
    cell = r[5] if len(r) > 5 else None
    href = cell.hyperlink.target.strip() if cell is not None and cell.hyperlink and cell.hyperlink.target else ""
    if not href and re.match(r"https?://", text(v[5])): href = text(v[5])
    extra = {}
    shots, duration = "", ""
    if hdr[2] == "Min":
        duration = f"{text(col2)} min" if col2 not in (None, "") else ""
    else:
        n = col2 if isinstance(col2, (int, float)) else None
        nums = [int(x) for x in re.findall(r"\d+", pack)] if re.fullmatch(r"\d+(?:/\d+)+\+?", pack) else []
        per_case = n is not None and ((nums and math.prod(nums) == n) or "SATURN" in sec.upper()
                                      or ("ARTILLERY" in sec.upper() and "SINGLES" in sec.upper()))
        if per_case:
            extra["shots_per_case"] = text(n)
            m = re.match(r"(\d+)\s", name)
            shots = m.group(1) if m and "SATURN" in sec.upper() else ""
        else:
            shots = text(n) if n is not None else ("" if text(col2).upper() in ("NA", "N/A") else text(col2))
        if isinstance(v[2], str) and v[2].startswith("="): extra["shots_formula"] = v[2]
    if hdr[1] == "#/SHELL": extra["pack_note"] = "column headed '#/SHELL' in the artillery packs section"
    if was_date: extra["pack_recovered_from_date"] = True
    video = href if YT.search(href) else ""
    if href and not video: extra["link"] = href
    price = money(vv[4])
    rows.append(d.row(STORE, URL, name=name, name_raw=raw, brand="", sku="", category=sec.strip(), shots=shots,
                      duration=duration, video=video, pack=pack, cases_available=text(vv[3]),
                      case_price=price, unit_price="", price=price,
                      price_note=f"Discount Fireworks of Texas 2026 special-order PRICE for one case ({pack or '?'} per case), "
                                 "as listed in its public inventory sheet", **extra))
d.write("dfot-2026", rows)
