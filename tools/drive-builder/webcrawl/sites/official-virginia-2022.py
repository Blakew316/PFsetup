"""Virginia State Fire Marshal: 2022 Approved Permissible Fireworks (text PDF), the copy Arlington County
posts at arlingtonva.us (public). Layout: DISTRIBUTOR | ITEM # | PRODUCT NAME (pdftotext -layout).
(pwcva.gov, which hosts the 2020/2021/2024/2025 lists, answered 403 to robots.txt, so those were not fetched.)
store = official-virginia-2022; brand only where the list names it (a bracketed brand after the name, or a
distributor that is also the brand on the box); the distributor is kept in "distributor".
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, re, subprocess, sys
sys.path.insert(0, '/home/user/PFsetup/tools/drive-builder')
sys.path.insert(0, '{_WORK}/sites')
from pf_builder.sources import BRAND_WORDS, wholesaler_brand

W = '{_os.path.dirname(_WORK)}/crawl'
URL = 'https://arlingtonva.us/files/sharedassets/public/v/1/fire/documents/virginia-2022-approved-permissible-consumer-fireworks.pdf'
PDF = W + '/official/docs/va-2022.pdf'
STORE = 'official-virginia-2022'
PAREN = re.compile(r'\(\s*([^)]*?)\s*\)')


def title(s):
    if s.isupper():
        return re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), s.lower())
    return s


def parse(text, store, url, label):
    out, seen = [], set()
    for line in text.splitlines():
        parts = [p.strip() for p in re.split(r'\s{2,}', line.strip()) if p.strip()]
        if len(parts) != 3 or parts[0].upper() == 'DISTRIBUTOR':
            continue
        dist, item, name = parts
        if not re.search(r'\d', item) or len(item) > 24:
            continue
        brand = ''
        for inner in PAREN.findall(name):
            mapped = BRAND_WORDS.get(inner.strip().lower())
            if mapped:
                brand = mapped
                name = re.sub(r'\(\s*' + re.escape(inner) + r'\s*\)', '', name)
        brand = brand or wholesaler_brand(dist)
        name = title(re.sub(r'\s+', ' ', name).strip(' -'))
        key = (item.upper(), name.lower())
        if not name or key in seen:
            continue
        seen.add(key)
        out.append({'store': store, 'url': url, 'name': name, 'brand': brand, 'sku': item, 'upcs': [],
                    'price': '', 'compare_at': '', 'currency': 'USD', 'category': label, 'shots': '',
                    'duration': '', 'description': '', 'video': '', 'image': '', 'distributor': dist})
    return out


def main():
    import _docfetch as D
    from pathlib import Path
    D.DOCS = Path(W + '/official/docs')
    D.download(URL, 'va-2022.pdf')
    text = subprocess.run(['pdftotext', '-layout', PDF, '-'], capture_output=True, text=True).stdout
    rows = parse(text, STORE, URL, 'Virginia 2022 approved permissible fireworks')
    with open(W + f'/out/{STORE}.jsonl', 'w') as fh:
        for r in rows:
            fh.write(json.dumps(r) + '\n')
    print(STORE, len(rows), 'rows;', sum(1 for r in rows if r['brand']), 'with brand;',
          len({r['distributor'] for r in rows}), 'distributors')


if __name__ == '__main__':
    main()
