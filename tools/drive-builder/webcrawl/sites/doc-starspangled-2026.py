"""Star Spangled Novelties (Wisconsin, 715-693-1200) 2026 stock report PDF ('2026 SSR 8.18.pdf'; the pages are
stamped 'UPDATED 11.17'): stock code, item description, case count (pack), Discount 1 CASE price + piece price
(orders over $1K), Discount 2 CASE price + piece price (orders under $1K), suggested retail, 'OUT' = out of stock.
Sections are product types; the last pages ('2026 DISCOUNTED ITEMS') repeat items from the main list, so those are
merged into the main row (discounted_2026 = True) and only listed separately when absent from the main list.
A few rows read 'PRICING COMING SOON' (no price) or carry one or two amounts only (punks, retail sacks).
Stock codes are the makers'/importers' item numbers (BP#### Brothers, CE##### Cutting Edge, RA##### Raccoon, ...)
and go in sku; the letter prefix is kept as brand_code, and mapped to a brand only where the code family is certain.
price = Discount 2 CASE price (the under-$1K column, no minimum); unit_price = Discount 2 piece price."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://starspanglednovelties.com/documents/2026%20SSR%208.18.pdf"
STORE = "starspanglednovelties-com-2026-stock-report-pdf"
BRANDS = {"BP": "Brothers Pyrotechnics", "BPA": "Brothers Pyrotechnics", "CE": "Cutting Edge", "CEW": "Cutting Edge",
          "RA": "Raccoon", "BC": "Black Cat", "BS": "Bright Star"}
FULL = re.compile(r"^(\S+)\s{2,}(\S.*?)\s{2,}(\d+(?:/\d+)+)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)\s+([\d,.]+)"
                  r"(?:\s+([\d,.]+))?(?:\s+(OUT))?\s*$")
PART = re.compile(r"^(\S+)\s{2,}(\S.*?)\s{2,}(\d+(?:/\d+)+)\s+(PRICING COMING SOON|[\d,.]+(?:\s+[\d,.]+)?)(?:\s+(OUT))?\s*$")
HEAD = re.compile(r"^\s{10,}(?:DISCOU?T?NED\s+)?([A-Z0-9\" ]*[A-Z])(?:\s+CONTINUED)?\s*$")

def m2(s): return f"{float(s.replace(',', '')):.2f}" if s else ""

text = d.pdftext(d.download(URL, "starspangled-2026-ssr-8.18.pdf"))
rows, index, cat, disc = [], {}, "", False
for ln in text.split("\n"):
    if "2026 DISCOUNTED ITEMS *" in ln and ln.startswith("*"): disc = True; continue
    h = HEAD.match(ln)
    if h and "STOCK REPORT" not in ln:
        cat = re.sub(r"^DISCOU?T?NED\s+|\s+CONTINUED$", "", h.group(1).strip()).title(); continue
    m = FULL.match(ln)
    p = None if m else PART.match(ln)
    if not m and not p: continue
    if m:
        code, name, pack, c1, p1, c2, p2, retail, out = m.groups()
        c1, p1, c2, p2, retail = (m2(x) for x in (c1, p1, c2, p2, retail))
        amounts = ""
    else:
        code, name, pack, amounts, out = p.groups()
        c1 = p1 = c2 = p2 = retail = ""
        if amounts != "PRICING COMING SOON":
            c1 = m2(amounts.split()[0])             # lone amount sits in the Discount 1 case column
    name = re.sub(r"\s+", " ", name).strip()
    key = (code, name)
    if disc and key in index:
        index[key]["discounted_2026"] = True; continue
    pre = re.match(r"[A-Z]+(?=-?\d)", code)
    pre = pre.group(0) if pre else ""
    extra = {"brand_code": pre} if pre else {}
    shots = re.search(r"(\d+)\s*SHOTS?\b", name, re.I)
    if c2:
        price, unit, case = c2, p2, c2
        note = ("Star Spangled Novelties 2026 stock report: CASE price at 'Discount 2' (orders under $1K); unit_price = "
                "piece price at Discount 2; tier_prices.discount_1 = orders over $1K")
    elif c1:
        price, unit, case = c1, "", c1
        note = f"Star Spangled Novelties 2026 stock report: amount(s) printed: '{" / ".join(amounts.split())}'; read, in the Discount 1 case-price column"
    else:
        price = unit = case = ""
        note = "no price: 'PRICING COMING SOON' in the stock report"
    tiers = {}
    if c1 and p1: tiers["discount_1_over_1k"] = {"case": c1, "piece": p1}
    if c2: tiers["discount_2_under_1k"] = {"case": c2, "piece": p2}
    r = d.row(STORE, URL, name=name, brand=BRANDS.get(pre, ""), sku=code, category=cat,
              shots=shots.group(1) if shots else "", pack=pack, case_price=case, unit_price=unit,
              retail_price=retail, price=price, tier_prices=tiers, stock="out" if out else "in",
              discounted_2026=disc, price_note=note, **extra)
    rows.append(r); index[key] = r
d.write("starspangled-2026", rows)
