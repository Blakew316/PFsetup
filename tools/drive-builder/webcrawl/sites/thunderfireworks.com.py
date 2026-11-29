"""Thunder Fireworks (Tacoma, WA; Black Cat wholesale/retail) catalogue -> out/thunderfireworks.com.jsonl

Custom PHP catalogue: category pages /fireworks/<cat>[/<sub>]/<catid>, product pages
/fireworks/<cat>/<sub>/<slug>/<pid> with <h1> name, 'Stock #: NNNN' and #prodimg. No prices, UPCs or videos shown.
Usage: python3 sites/thunderfireworks.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys, urllib.parse
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids
from crawl import text, shots_of, duration_of

DOMAIN = "thunderfireworks.com"
BASE = "https://" + DOMAIN
CAT = re.compile(r'href="(/(?:fireworks|accessories)/[a-z0-9-]+(?:/[a-z0-9-]+)?/\d+)"')
PROD = re.compile(r'href="(/fireworks/[a-z0-9-]+/[a-z0-9-]+/[a-z0-9-]+/\d+)"')


def log(m): print(m, flush=True)


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    todo, seen, prods = ["/fireworks/"], set(), {}
    while todo:
        c = todo.pop(0)
        if c in seen: continue
        seen.add(c)
        u = BASE + c
        if not fetch.allowed(u): continue
        try: p = fetch(u)
        except Blocked: raise
        except Exception as e: log(f"  {u}: {e}"); continue
        for x in CAT.findall(p):
            if x.startswith("/fireworks/") and x not in seen: todo.append(x)
        for x in PROD.findall(p):
            prods.setdefault(x, c)
    log(f"{DOMAIN}: {len(seen)} category pages, {len(prods)} products")
    n = 0
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as fh:
        for path in sorted(prods):
            u = BASE + path
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: log(f"  {u}: {e}"); continue
            h = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p)
            name = text(h.group(1)) if h else ""
            if not name: continue
            st = re.search(r"Stock #:\s*</strong>\s*([A-Za-z0-9-]+)", p) or re.search(r"Stock #:\s*([A-Za-z0-9-]+)", text(p))
            img = re.search(r'id="prodimg"[^>]*src="[^"]*?src=([^"&]+)', p)
            parts = path.split("/")
            body = text(re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", p))
            d = re.search(r"Stock #:\s*\S+\s+(.*?)\s*<Back", body)
            desc = d.group(1).strip() if d else ""
            yt = list(dict.fromkeys(youtube_ids(p)))
            row = dict(store=DOMAIN, url=u, name=html.unescape(name), brand="", sku=st.group(1) if st else "", upcs=[],
                       price="", compare_at="", currency="USD",
                       category=(parts[2] + " / " + parts[3]).replace("-", " ").title(),
                       shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600],
                       video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "",
                       image=urllib.parse.urljoin(BASE, img.group(1)) if img else "")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n"); fh.flush(); n += 1
    log(f"DONE {DOMAIN}: {n} rows")


if __name__ == "__main__":
    try: main()
    except Blocked as e: print(f"BLOCKED {DOMAIN}: {e}", flush=True)
