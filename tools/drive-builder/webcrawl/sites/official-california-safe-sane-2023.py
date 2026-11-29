"""California Office of the State Fire Marshal: "State Approved Safe & Sane Fireworks" book (6/13/2023),
the copy the City of Sacramento Fire Department posts (cityofsacramento.gov, public). osfm.fire.ca.gov and
www.fire.ca.gov answered 403 to robots.txt, so the State's own copy was not fetched.

The book lists, per licensee company (American Promotional Events = TNT, American Promotional Events-West,
Fireworks Over America, Discount Fireworks Superstore) and per category, item NAMES with the year first
classified. There are no item numbers or barcodes. The PDF reflows long names over several lines without
row boundaries, so only rows that are unambiguous are kept: a one-line name with its year on the same
baseline, whose neighbours above and below are also complete rows, category headings or page edges.
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, subprocess, sys
sys.path.insert(0, '{_WORK}/sites')

W = '{_os.path.dirname(_WORK)}/crawl'
URL = 'https://www.cityofsacramento.gov/content/dam/portal/fire/fire-prevention/prevention-documents/safety-tips/safe-and-sane-book.pdf'
PDF = W + '/official/docs/ca-book-sacramento.pdf'
STORE = 'official-california-safe-sane-2023'
YEAR = re.compile(r'^\((19|20)\d\d\)$')
CATS = {'ASSORTMENTS', 'FOUNTAINS', 'HANDHELD', 'HAND HELD', 'NOVELTY ITEMS', 'SMOKE ITEMS', 'SPARKLERS', 'GROUND SPINNERS',
        'SPINNERS', 'WHEELS', 'SNAKES', 'PARTY POPPERS', 'SNAP CAPS', 'NOVELTIES', 'SMOKE', 'CONES', 'NOVELTY', 'TORCHES',
        'HELICOPTERS', 'GROUND SPINNER', 'FLITTER SPARKLERS', 'STROBES', 'SMOKES'}
GENERIC = {'ASSORTMENT', 'ASSORMENT', 'PAK', 'PACK', 'II', 'III', 'TRAY', 'BAG', 'LIST'}


def title(s):
    if s.isupper():
        s = re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), s.lower())
    return s


def pages():
    xml = subprocess.run(['pdftotext', '-bbox-layout', PDF, '-'], capture_output=True, text=True).stdout
    for pg in re.findall(r'<page[^>]*>(.*?)</page>', xml, re.S):
        lines = []
        for ln in re.findall(r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</line>', pg, re.S):
            words = [html.unescape(w) for w in re.findall(r'<word[^>]*>(.*?)</word>', ln[4])]
            lines.append((float(ln[0]), float(ln[1]), float(ln[2]), ' '.join(words)))
        yield lines


def main():
    import _docfetch as D
    from pathlib import Path
    D.DOCS = Path(W + '/official/docs')
    D.download(URL, 'ca-book-sacramento.pdf')
    out, company, listkind, cat, seen = [], '', '', '', set()
    for lines in pages():
        # headings: company name lines appear centred near the top of a company's title page / list page
        for x0, y0, x1, t in lines:
            if re.search(r'(?i)PROMOTIONAL EVENTS|FIREWORKS OVER AMERICA|DISCOUNT FIREWORKS SUPERSTORE', t) and y0 < 130:
                company = t.strip().rstrip(',')
            if re.fullmatch(r'(?i)(NON)?EXCLUSIVE LIST', t.strip()):
                listkind = t.strip().upper()
        names = sorted([l for l in lines if l[0] < 60 and 140 < l[1] < 745], key=lambda l: l[1])
        years = [l for l in lines if 180 < l[0] < 200 and YEAR.match(l[3].strip())]
        def has_year(l):
            return next((y for y in years if abs(y[1] - l[1]) <= 3), None)
        def is_cat(l):
            return l[3].strip().upper() in CATS
        for i, l in enumerate(names):
            t = l[3].strip()
            if is_cat(l):
                cat = title(t); continue
            y = has_year(l)
            if not y or t.upper() in GENERIC or len(t) < 3:
                continue
            ok = True
            for j in (i - 1, i + 1):
                if 0 <= j < len(names):
                    n = names[j]
                    if not (is_cat(n) or has_year(n)):
                        ok = False
            if not ok or not company:
                continue
            name = title(t)
            key = (company, name.lower())
            if key in seen:
                continue
            seen.add(key)
            out.append({'store': STORE, 'url': URL, 'name': name, 'brand': title(company), 'sku': '', 'upcs': [],
                        'price': '', 'compare_at': '', 'currency': 'USD',
                        'category': f"California Safe and Sane 2023: {cat} ({listkind.lower()}, classified {y[3].strip('()')})",
                        'shots': '', 'duration': '', 'description': '', 'video': '', 'image': '', 'distributor': title(company)})
    with open(W + f'/out/{STORE}.jsonl', 'w') as fh:
        for r in out:
            fh.write(json.dumps(r) + '\n')
    print(STORE, len(out), 'rows')


if __name__ == '__main__':
    main()
