import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, json, urllib.parse
sys.path.insert(0,'/home/user/PFsetup/tools/drive-builder')
from pf_builder.sources import PoliteFetcher
W='{_os.path.dirname(_WORK)}/crawl'
f=PoliteFetcher(delay=1.5,timeout=120,cache_dir=W+'/cache')
B='https://www.saferproducts.gov/RestWebServices/Recall?format=json&'
allr={r['RecallID']:r for r in json.load(open(W+'/official/cpsc/all.json'))}
qs=[('ProductName',x) for x in ['candle','missile','firecrackers','sparklers','popper','snap','artillery','finale','torch','wheel']]
qs+=[('RecallDescription',x) for x in ['aerial','fountain','roman candle','firecracker','reloadable','mortar','16 CFR 1507','1500.17','explosive']]
qs+=[('RecallTitle',x) for x in ['pyrotechnic','firecracker','candle','cake','federal standard']]
for k,v in qs:
    u=B+urllib.parse.urlencode({k:v})
    try: d=json.loads(f(u))
    except Exception as e: print('ERR',k,v,e); continue
    print(k,v,len(d))
    for r in d: allr[r['RecallID']]=r
json.dump(list(allr.values()),open(W+'/official/cpsc/all.json','w'))
print('total',len(allr))
