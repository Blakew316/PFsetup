"""Florida Division of State Fire Marshal: lists of approved sparklers (fountains, novelties and other
non-aerial items Florida calls "sparklers"), published in the Florida Administrative Register under rule
69A-50.017 (flrules.org, public). Each entry is PRODUCT NAME / BRAND / PHYSICAL DESCRIPTION; there are
no item numbers or barcodes on these lists. Notices found: 2007-08, 2009-10, 2010-11, 2011-12.
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
sys.path.insert(0, '/home/user/PFsetup/tools/drive-builder')
from pf_builder.sources import PoliteFetcher

W = '{_os.path.dirname(_WORK)}/crawl'
STORE = 'official-florida-sparklers'
NOTICES = {'3543330': '2007-02-01 to 2008-01-31', '6738801': '2009-02-01 to 2010-01-31',
           '8247442': '2010-02-01 to 2011-01-31', '9460621': '2011-02-01 to 2012-01-31'}
LABEL = re.compile(r'(?i)\b(PRODUCT NAME|NAME|ITEM|BRAND|PHYSICAL DESCRIPTION|DESCRIPTION)\s*:?\s+')


def title(s):
    s = s.replace('\u2019', "'")
    if not s.isupper():
        return s
    s = re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), s.lower())
    return re.sub(r"\b(Tnt|Cp|Bc|Usa|Ii|Iii)\b", lambda m: m.group(0).upper(), s)


SKU_IN_NAME = re.compile(r"[\s,(#-]+((?:CP|BC|TNT|P|W|C)\s?-?\d{3,5}[A-Z]?)\)?$", re.I)


def parse(page):
    body = page[page.find('ASSORTMENT PACKAGES'):] if 'ASSORTMENT PACKAGES' in page else page
    body = re.sub(r'(?i)<br\s*/?>|</p>', '\n', body)
    text = html.unescape(re.sub(r'<[^>]+>', ' ', body)).replace('\xa0', ' ')
    rows, cur = [], {}
    for line in text.split('\n'):
        line = re.sub(r'\s+', ' ', line).strip()
        if not line:
            continue
        # a line can hold one or several "LABEL value" pairs
        parts = LABEL.split(line)
        if len(parts) < 3:
            continue
        for lab, val in zip(parts[1::2], parts[2::2]):
            lab = lab.upper(); val = val.strip(' :')
            if lab in ('PRODUCT NAME', 'NAME', 'ITEM'):
                if cur.get('name'):
                    rows.append(cur)
                cur = {'name': val}
            elif lab == 'BRAND':
                cur['brand'] = val
            else:
                cur['desc'] = val
    if cur.get('name'):
        rows.append(cur)
    return rows


def main():
    f = PoliteFetcher(delay=2.0, timeout=60, cache_dir=W + '/cache')
    out, seen = [], set()
    for nid, period in NOTICES.items():
        url = f'https://flrules.org/gateway/notice_Files.asp?ID={nid}'
        if not f.allowed(url):
            continue
        rows = parse(f(url))
        print(nid, period, len(rows))
        for r in rows:
            name = title(r['name']).strip()
            if not name or len(name) > 80 or name.upper().startswith(('PLEASE', 'A COMPLETE')):
                continue
            key = (name.lower(), (r.get('brand') or '').lower(), nid)
            if key in seen:
                continue
            seen.add(key)
            sku = ''
            m = SKU_IN_NAME.search(r['name'].strip())
            if m:  # an item number printed as part of the listed name, e.g. "LIL RED DEVIL CP 1502"
                sku = m.group(1).upper()
            out.append({'store': STORE, 'url': url, 'name': name, 'brand': title(r.get('brand', '').strip()), 'sku': sku,
                        'upcs': [], 'price': '', 'compare_at': '', 'currency': 'USD',
                        'category': f'Florida approved sparkler list, {period}', 'shots': '', 'duration': '',
                        'description': r.get('desc', '')[:600], 'video': '', 'image': ''})
    with open(W + '/out/official-florida-sparklers.jsonl', 'w') as fh:
        for row in out:
            fh.write(json.dumps(row) + '\n')
    print(len(out), 'rows')


if __name__ == '__main__':
    main()
