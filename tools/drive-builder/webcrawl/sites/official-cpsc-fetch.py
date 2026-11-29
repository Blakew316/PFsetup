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
qs=[('ProductName',x) for x in ['firework','fireworks','firecracker','fountain','sparkler','roman candle','aerial','rocket','mortar','cake','pyrotechnic','smoke','novelty','spinner','fuse','shell','repeater']]
qs+=[('RecallTitle',x) for x in ['firework','fireworks','sparkler','roman candle','fountain','mortar','aerial','rocket']]
qs+=[('RecallDescription',x) for x in ['firework','fireworks','sparkler','pyrotechnic']]
allr={}
for k,v in qs:
    u=B+urllib.parse.urlencode({k:v})
    try: t=f(u)
    except Exception as e: print('ERR',k,v,e); continue
    try: d=json.loads(t)
    except Exception: print('notjson',k,v,t[:200]); continue
    print(k,v,len(d))
    for r in d: allr[r['RecallID']]=r
json.dump(list(allr.values()),open(W+'/official/cpsc/all.json','w'))
print('total',len(allr))
