"""Northeast Fireworks (PA) 2024 catalogue price list: list number, name, sample retail price, unit. No item codes."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://www.northeastfireworks.com/media/attachments/2024/05/21/northeast-fireworks-2024-catalog.pdf"
ROW = re.compile(r"(?<!\S)(\d{1,3})\.\s+(\S.*?)\s{2,}\$\s*([\d,]+\.\d\d)\s+(\S+(?: \S+)?)(?=\s{2,}|\s*$)")
CAT = re.compile(r"(?:^|\s{2,})([A-Z][A-Z0-9 &'/,-]{3,40}?)\s{2,}Item\s{2,}")
rows, cats = [], {}
for ln in d.pdftext(d.download(URL, "northeast-2024.pdf")).split("\n"):
    for c in CAT.finditer(ln): cats[0 if c.start(1) < 60 else 1] = c.group(1).strip()
    for m in ROW.finditer(ln):
        n, name, price, unit = m.groups()
        rows.append(d.row("northeastfireworks.com-2024-catalog", URL, name=name.strip(), price=price.replace(",", ""), unit=unit,
                          category=cats.get(0 if m.start() < 60 else 1, "").title(), list_no=n, price_note="sample retail price per unit"))
d.write("northeast-2024", rows)
