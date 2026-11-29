"""Dominator Fireworks spreadsheets linked from dominatorfireworks.com:
 * DM-List-7-23-25.xlsx  (2025/2026 item list: item #, brand line, category, name, pack, notes, description, mp4 demo)
 * Dominator-Live-Customer-Stock-Report.xlsx (2018/19 stock report: item, category, name, pack, mp4 demo)
 * 2007_Dominator_Products.xls (2007 export list: item, name, description, shots, pack, FOB price when printed)
Videos are the per-item mp4 links the sheets give for that item number."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl, xlrd
S = lambda v: "" if v is None else str(v).strip()
def shots_of(*t):
    m = re.search(r"(\d+)\s*(?:shots?|'s\b)", " ".join(t), re.I); return m.group(1) if m else ""
U1 = "https://dominatorfireworks.com/assets/files/DM-List-7-23-25.xlsx"
ws = openpyxl.load_workbook(d.download(U1, "dm-list-2025.xlsx"), read_only=True, data_only=True).active
it = ws.iter_rows(values_only=True); hdr = [S(h) for h in next(it)]; ix = {h: i for i, h in enumerate(hdr)}
rows = []
for r in it:
    g = lambda k: S(r[ix[k]]) if k in ix and ix[k] < len(r) else ""
    if not g("Item #"): continue
    vid = g("Physical Video Link"); img = g("Physical Photo Link")
    rows.append(d.row("dominatorfireworks.com-dm-list-2025-xlsx", U1, name=g("Product Name"), brand=g("Brand"), sku=g("Item #"),
                      category=g("Product Category"), description=g("Performance Description")[:600], pack=g("PKG").strip("[]"),
                      shots=shots_of(g("Product Name")), video=vid if vid.endswith(".mp4") else "", image=img if img.endswith(".jpg") else "",
                      notes=g("Notes"), youtube=g("Youtube Video")))
d.write("dominator-list-2025", rows)
U2 = "http://dominatorfireworks.com/blog/wp-content/uploads/2018/12/Dominator-Live-Customer-Stock-Report.xlsx"
ws = openpyxl.load_workbook(d.download(U2, "dm-stock-2018.xlsx"), read_only=True, data_only=True).active
rows, hdr = [], None
for r in ws.iter_rows(values_only=True):
    if hdr is None:
        if S(r[0]) == "Item No.": hdr = {S(h): i for i, h in enumerate(r)}
        continue
    g = lambda k: S(r[hdr[k]]) if k in hdr and hdr[k] < len(r) else ""
    if not g("Item No.") or not g("Item Name"): continue
    vid = g("Video URL"); img = g("Photo URL")
    rows.append(d.row("dominatorfireworks.com-stock-report-2018-xlsx", U2, name=g("Item Name"), brand="Dominator", sku=g("Item No."),
                      category=g("category"), pack=g("PKG").strip("[]"), shots=shots_of(g("Item Name")),
                      video=vid if vid.endswith(".mp4") else "", image=img if img.endswith(".jpg") else "", line=g("type"), region=g("Region Code")))
d.write("dominator-stock-2018", rows)
U3 = "http://dominatorfireworks.com/2007_Dominator_Products.xls"
sh = xlrd.open_workbook(d.download(U3, "dm-2007.xls")).sheet_by_index(0)
rows, hdr, cat = [], None, ""
for i in range(sh.nrows):
    v = [S(x) for x in sh.row_values(i)]
    if hdr is None:
        if v[0] == "Item #": hdr = {h: k for k, h in enumerate(v)}
        continue
    if v[0] and not any(v[1:]): cat = v[0]; continue
    if not v[0] or not v[1]: continue
    g = lambda k: v[hdr[k]] if k in hdr else ""
    sh_ = g("No. Shots"); sh_ = sh_[:-2] if sh_.endswith(".0") else sh_
    price = [x for x in v[hdr.get("Shipping Jan 2007", 6):] if re.fullmatch(r"\$?[\d.]+", x)]
    rows.append(d.row("dominatorfireworks.com-2007-products-xls", U3, name=g("Name"), brand="Dominator", sku=g("Item #"), category=cat,
                      description=g("Performance Description")[:600], shots=sh_, pack=g("Pky"), year="2007"))
d.write("dominator-2007", rows)
