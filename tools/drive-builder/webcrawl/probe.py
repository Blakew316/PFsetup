"""Probe candidate fireworks sites: robots.txt, Shopify feed, Woo Store API, sitemaps."""
import json, re, sys, concurrent.futures as cf
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pf_builder.sources import PoliteFetcher, Blocked

def probe(domain):
    f = PoliteFetcher(delay=1.0, timeout=20)
    base = "https://" + domain
    out = {"domain": domain}
    try:
        robots = f._raw(base + "/robots.txt")
        out["sitemaps"] = re.findall(r"(?im)^sitemap:\s*(\S+)", robots)[:5]
    except Blocked as e:
        return {**out, "status": "blocked", "why": str(e)[:120]}
    except Exception as e:
        return {**out, "status": "down", "why": str(e)[:120]}
    try:
        if f.allowed(base + "/products.json"):
            d = json.loads(f(base + "/products.json?limit=250&page=1"))
            ps = d.get("products", [])
            out.update(status="shopify", sample=[p["title"] for p in ps[:4]], page1=len(ps),
                       vendors=sorted({p.get("vendor", "") for p in ps})[:12])
            return out
        out["shopify_disallowed"] = True
    except Blocked as e:
        out["shopify_blocked"] = str(e)[:80]
    except Exception:
        pass
    try:
        url = base + "/wp-json/wc/store/v1/products?per_page=100&page=1"
        if f.allowed(url):
            ps = json.loads(f(url))
            if isinstance(ps, list) and ps:
                out.update(status="woo", sample=[p["name"] for p in ps[:4]], page1=len(ps),
                           has_sku=sum(1 for p in ps if p.get("sku")))
                return out
    except Blocked as e:
        out["woo_blocked"] = str(e)[:80]
    except Exception:
        pass
    out["status"] = "other"
    return out

if __name__ == "__main__":
    domains = [d.strip() for d in open(sys.argv[1]) if d.strip() and not d.startswith("#")]
    with cf.ThreadPoolExecutor(16) as ex, open(sys.argv[2], "w") as out:
        for r in ex.map(probe, domains):
            out.write(json.dumps(r) + "\n"); out.flush()
            print(r["status"], r["domain"], r.get("page1", ""), (r.get("sample") or r.get("why") or "")[:3] if r.get("sample") else r.get("why", ""), flush=True)
