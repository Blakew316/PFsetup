"""starspanglednovelties.com (Zen Cart wholesaler, Mosinee WI). All-products listing pages -> product_info pages.
Model = item number as printed; 'Manufactured by' = brand; prices are wholesale CASE prices (pack noted in the name, e.g. 9/1).
Writes out/starspanglednovelties.com.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids, canonical_brand
from crawl import row, text, shots_of, duration_of, codes_in
B = "https://starspanglednovelties.com/index.php"

def main():
    fetch = PoliteFetcher(delay=1.2, timeout=40, cache_dir=WORK + "/cache")
    links, page = [], 1
    while page < 200:
        p = fetch(f"{B}?main_page=products_all&page={page}")
        new = [html.unescape(l) for l in re.findall(r'href="(https://starspanglednovelties\.com/index\.php\?main_page=product_info[^"]+)"', p)]
        new = [re.sub(r"&cPath=[^&]*", "", l) for l in new]
        before = len(set(links)); links += new
        if len(set(links)) == before: break
        page += 1
    links = list(dict.fromkeys(links))
    print(len(links), "products", flush=True)
    n = 0
    with open(f"{WORK}/out/starspanglednovelties.com.jsonl", "w") as fh:
        for i, u in enumerate(links, 1):
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: print(" ", u, e, flush=True); continue
            name = text((re.search(r'(?is)<h1[^>]*id="productName"[^>]*>(.*?)</h1>', p) or re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p) or [0, ""])[1])
            if not name: continue
            model = text((re.search(r"(?is)Model:\s*(.*?)</li>", p) or [0, ""])[1])
            if model and name.startswith(model + " "): name = name[len(model) + 1:]
            brand = text((re.search(r"(?is)Manufactured by:\s*(.*?)</li>", p) or [0, ""])[1])
            price = (re.search(r'(?is)class="productPriceBottomPrice".*?\$([\d,]+\.\d\d)', p) or [0, ""])[1].replace(",", "")
            dm = re.search(r'(?is)id="productDescription"[^>]*>(.*?)</div>', p)
            desc = text(dm.group(1)) if dm else ""
            cat = text((re.search(r'(?is)id="navBreadCrumb"[^>]*>(.*?)</div>', p) or [0, ""])[1]).replace("Home ::", "").split("::")[0].strip()
            img = (re.search(r'(?is)id="productMainImage".*?<img[^>]+src="([^"]+)"', p) or [0, ""])[1]
            yt = list(dict.fromkeys(youtube_ids(dm.group(1) if dm else "")))
            fh.write(json.dumps(row(store="starspanglednovelties.com", url=u, name=name, brand=canonical_brand(brand), sku=model,
                     upcs=codes_in(desc), price=price, compare_at="", currency="USD", category=(cat + " (wholesale case price)").strip(),
                     shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600],
                     video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "",
                     image=("https://starspanglednovelties.com/" + img.lstrip("/")) if img and not img.startswith("http") else img,
                     price_note="wholesale case price"), ensure_ascii=False) + "\n"); n += 1
            if i % 100 == 0: print(f"  {i}/{len(links)}, {n} rows", flush=True)
    print(f"DONE starspanglednovelties.com: {n} rows", flush=True)

if __name__ == "__main__":
    try: main()
    except Blocked as e: print("BLOCKED starspanglednovelties.com:", e, flush=True)
