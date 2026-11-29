"""www.wildwestfireworks.com: Wix site for a fundraising programme (HOME/SERVICES/ABOUT/CONTACT; SERVICES is unedited Wix template text). No product catalogue online.
This script re-checks the home page and writes an empty out file."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import re, sys
sys.path.insert(0, _DRIVE_BUILDER)
from pf_builder.sources import PoliteFetcher, Blocked
CACHE = _WORK + "/cache"
D = "www.wildwestfireworks.com"
OUT = f"{_WORK}/out/{D}.jsonl"
fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=CACHE)
try:
    home = fetch(f"https://{D}/")
    print("home page matches expectation:", bool(re.search(r"Wild West Fireworks|FUNDRAISING", home)))
except Blocked as e:
    print("BLOCKED", e)
open(OUT, "w").close()
print(f"DONE {D}: 0 rows (no catalogue)")
