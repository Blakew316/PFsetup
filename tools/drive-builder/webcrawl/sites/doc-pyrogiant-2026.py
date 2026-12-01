"""PyroGiant.com wholesale price list PDF ('!MASTER Pricing and Ordering Sheet - CONSUMER', last updated
Nov 16 2026): SKU, item name, label (brand), case pack, note ('OUT' = out of stock), WHOLESALE CASE price and
'HIGH TIER DISCOUNTED' CASE price (bonus tier, see PyroGiant's FAQ). Section headings ('* 200 GRAM AERIAL
REPEATERS') give the category; indented lines under an assortment list its contents (kept as description).
The SKU column is PyroGiant's own numbering (101, 2221, 4811W ...), not the maker's box number, so it goes in
dealer_item and sku stays empty. Label 'Generic' = no brand. price = the regular WHOLESALE case price."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://www.pyrogiant.com/_files/ugd/edcdcc_77ee1383391d46239dd3151ab0f58a55.pdf"
STORE = "pyrogiant-com-2026-11-16-wholesale-pdf"
BRAND_FIX = {"T-Sky": "T-Sky Fireworks", "Brothers": "Brothers Pyrotechnics", "RIAKEO": "Riakeo"}
ROW = re.compile(r"^\s*(\S+)\s{2,}(\S.*?)\s{2,}(\S.*?)\s+(\d+(?:/\d+)*)\s+(?:(OUT)\s+)?\$([\d,]+\.\d\d)\s+\$([\d,]+\.\d\d)\s*$")
HEAD = re.compile(r"^\s*\*\s{3,}(\S.*?)\s*$")
SKIP = re.compile(r"PyroGiant|LAST UPDATED|Out Of Stock|CASE PRICE|ITEM NAME|Visit www|Sale Items|See Website FAQs")

text = d.pdftext(d.download(URL, "pyrogiant-2026-11-16.pdf"))
rows, cat = [], ""
for ln in text.split("\n"):
    if not ln.strip() or SKIP.search(ln): continue
    h = HEAD.match(ln)
    if h: cat = h.group(1).title(); continue
    m = ROW.match(ln)
    if not m:
        if rows and re.match(r"^\s{8,}\S", ln):          # assortment contents (and a stray OUT) under the item
            s = re.sub(r"\s{2,}OUT\s*$", "", ln).strip()
            if re.search(r"\s{2,}OUT\s*$", ln): rows[-1]["stock"] = "out"
            rows[-1]["description"] = (rows[-1]["description"] + " " + s).strip()
        else:
            print("unparsed:", ln.strip()[:120], file=sys.stderr)
        continue
    code, name, label, pack, out, whole, high = m.groups()
    name = re.sub(r"\s+", " ", name).strip()
    notes = []
    mm = re.search(r"\s+-\s+NEW$", name)
    if mm: notes.append("NEW"); name = name[:mm.start()]
    label = label.strip()
    brand = "" if label.lower() == "generic" else BRAND_FIX.get(label, label)
    whole, high = whole.replace(",", ""), high.replace(",", "")
    shots = re.search(r"(\d+)\s*SHOTS?\b", name, re.I)
    rows.append(d.row(STORE, URL, name=name, brand=brand, label=label, sku="", dealer_item=code, category=cat,
                      shots=shots.group(1) if shots else "", pack=pack, case_price=whole, unit_price="",
                      price=whole, tier_prices={"wholesale": whole, "high_tier_discounted": high},
                      stock="out" if out else "in", notes=notes,
                      price_note="PyroGiant wholesale CASE price (list of Nov 16 2026); tier_prices.high_tier_discounted = "
                                 "CASE price at PyroGiant's high (bonus) tier"))
d.write("pyrogiant-2026", rows)
