"""Fireworks.us price list PDF (pdfs.fireworks.us/pricelist.pdf): item code (maker number where it is one), name, shots, price."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://pdfs.fireworks.us/pricelist.pdf"
ROW = re.compile(r"^\s*(\S+)\s{2,}(.+?)\s+-\s+\$([\d,]+\.\d\d)\s*$")
rows = []
for ln in d.pdftext(d.download(URL, "fireworksus-pricelist.pdf")).split("\n"):
    m = ROW.match(ln)
    if not m: continue
    sku, name, price = m.groups()
    shots = re.search(r"\s-\s(\d+)\s*shots?\b", name, re.I)
    rows.append(d.row("fireworks.us-pricelist-pdf", URL, name=re.sub(r"\s-\s\d+\s*shots?\b", "", name, flags=re.I).strip(), sku=sku,
                      shots=shots.group(1) if shots else "", price=price.replace(",", ""),
                      price_note="list price as printed (fireworks.us sells by the case)"))
d.write("fireworksus-pricelist", rows)
