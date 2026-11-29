"""blackscorpionfireworks.com - checked 2026-11-29: the domain is parked (GoDaddy parking lander), no product pages exist.

/ answers a 114-byte page that redirects to /lander, a GoDaddy "parking" app (img1.wsimg.com/parking-lander);
/sitemap.xml lists only /lander.  This script re-checks and, if the site is still parked, writes an empty
out/blackscorpionfireworks.com.jsonl.  If the check ever finds a real site, it says so and writes nothing (needs a real extractor).
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import re, sys
sys.path.insert(0, _DRIVE_BUILDER)
from pf_builder.sources import PoliteFetcher, Blocked

W = _WORK
DOMAIN = "blackscorpionfireworks.com"
fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=None)  # no cache: this is a live re-check

def main():
    home = fetch(f"https://{DOMAIN}/") if fetch.allowed(f"https://{DOMAIN}/") else ""
    lander = ""
    if 'location.href="/lander"' in home:
        lander = fetch(f"https://{DOMAIN}/lander")
    if re.search(r"parking-lander|ap:\"parking\"", lander):
        open(f"{W}/out/{DOMAIN}.jsonl", "w").close()
        print(f"DONE {DOMAIN}: parked domain (GoDaddy lander), 0 rows")
    else:
        print(f"{DOMAIN}: NOT the parking page any more ({len(home)} bytes) - write a real extractor")

if __name__ == "__main__":
    main()
