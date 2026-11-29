"""CPSC recalls of consumer fireworks (public SaferProducts.gov REST API).

Step 1 (network, polite): official/cpsc_fetch.py + cpsc_fetch2.py query
  https://www.saferproducts.gov/RestWebServices/Recall?format=json&<ProductName|RecallTitle|RecallDescription>=<term>
  and store the union in official/cpsc/all.json.
Step 2 (this file): one row per recalled product. Names, brands and item numbers below were read
  off each recall's own text in the API response (CURATED); UPCs come only from the API's
  ProductUPCs field (or the recall text) and are kept only when normalize_gtin() accepts them.
  The script checks that every curated item number really occurs in that recall's text.
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, re, sys
sys.path.insert(0, '/home/user/PFsetup/tools/drive-builder')
from pf_builder.sources import normalize_gtin

W = '{_os.path.dirname(_WORK)}/crawl'
STORE = 'official-cpsc'

# recall number -> [(name, brand, item number as printed, upc as printed)]
CURATED = {
    '91103': [('Patriot Missile Launcher', 'Patriot Fireworks', '', '')],
    '92107': [('#100 Original 4 Shot Rack', 'Starr Display Fireworks', '#100', ''),
              ('#100 Z 4 Shot Rack', 'Starr Display Fireworks', '#100 Z', ''),
              ('#100 Gold and Silver Palm 4 Shot Rack', 'Starr Display Fireworks', '#100', '')],
    '92106': [('Dixie Delight', 'Space Age Manufacturing', 'RP745', '')],
    '92105': [('Black Cat Finale Board', 'Black Cat', '', '')],
    '92112': [('LH Triple', 'Longhorn Manufacturing', '', '')],
    '93087': [('Magnum Force 7 Shot', 'China Pyrotechnics', '', ''), ('Gold Rush 7 Shot', 'China Pyrotechnics', '', '')],
    '93088': [('Night Shell 7 Shot', 'Atlas Imports', '', ''), ('Gorilla Bomb 7 Shot', 'Atlas Imports', '', ''),
              ('Gorilla Bomb II 7 Shot', 'Atlas Imports', '', '')],
    '93086': [('Cosmic Eruption 7 Shot', 'Phantom', '', '')],
    '93081': [('#100 4 Shot Rack', 'Starr Display Fireworks', '#100', ''), ('#200 4 Shot Rack', 'Starr Display Fireworks', '#200', ''),
              ('#300 4 Shot Rack', 'Starr Display Fireworks', '#300', '')],
    '94099': [('Gorilla Bomb II', 'Atlas Imports', '', ''), ('Bombard', 'Atlas Imports', '', ''), ('Alien Invasion', 'Atlas Imports', '', ''),
              ('Bombard 7 Shots', 'Bethany Sales', '', '')],
    '03060': [('Bamboo Gold Sparklers 8 inch (6 pieces)', 'Elkton Sparkler', 'SP08', ''),
              ('Bamboo Gold Sparklers 14 inch (6 pieces)', 'Elkton Sparkler', 'SP14', ''),
              ('Bamboo Gold Sparklers 20 inch (6 pieces)', 'Elkton Sparkler', 'SP20', '')],
    '03083': [('Bamboo Stick Color Sparklers (6 pieces)', 'Fireworks of Alabama', 'LB-N011-7', '')],
    '03106': [('Big Fun Party Popper (4 pack)', 'TNT Fireworks', '', '')],
    '03157': [('Reloadable Tube (6 shells)', 'TNT Fireworks', 'CP983', '')],  # also "Item No 460070"
    '04170': [('T6 Titanium 6 Break Artillery Shell', 'TNT Fireworks', 'CP1104', '')],
    '05165': [('24 Shot Excalibur Reloadable Artillery Shell Kit', 'World Class Fireworks', '', '')],
    '05206': [('Bat Out of Hell', 'TNT Fireworks', 'CP1129', ''), ('Powder House', 'TNT Fireworks', 'CP1130', '')],
    '05588': [('Mammoth Smoke Fountain', 'Phantom', '', '')],
    '05587': [('Blaster Balls', 'Phantom', '', '3826959035')],
    '06191': [('Thunder Stick Rocket (6 pack)', 'Phantom', '', '')],
    '07217': [('Saturn Missiles Battery 300 Shots Finale', '', '', '')],
    '07216': [('March or Die', 'World Class Fireworks', '', '')],
    '08325': [('Screech and Scream Fountain', 'Black Cat', '', '')],
    '08322': [('Oh Chute Parachute with Streamers', 'Fireworks Over America', 'FOA #2085', '')],
    '10281': [('Super Lightning Rocket (4 pack)', 'Big Fireworks', 'GCR3150', '')],
    '14219': [('Contraband 24 Canister Shells', 'Winco Fireworks', 'JP-933', '')],
    '14224': [('Big Sword', 'Big Fireworks', '3609', '')],
    '15180': [('YoYo Sparklers (4 pack)', 'World Class Fireworks', '', '')],
    '16027': [('Space Monkey', 'Fireworks Over America', 'FOA 2936', '')],
    '16051': [('California Candles (Glow Beam, Dazzling Diamonds, Touch of Sparkle) 3 pack', 'Great Grizzly', '', '')],
    '16207': [('Glitter Cone Fountains (3 pack)', 'Black Cat', 'BC269', '')],
    '17181': [('Red, White & Blue Smoke', 'TNT Fireworks', '', '027736036561')],
    '17229': [('Serious Spinout', 'Fireworks Over America', 'FOA 2773', '')],
    '18035': [('Toxic Artillery Rockets (6 pack)', '', '', ''), ('Boom Box Aerial Shells (6 pack)', '', '', '820151600047'),
              ('Detonator Firecrackers (20 pack)', '', 'FP5', '201615861653')],
    '18063': [('Surprise Fountain', 'Jumbo Fireworks', 'JFG4279', '')],
    '18196': [('Ball Bullet Rocket (4 pack)', '', 'LB6103', ''), ('M-150 Cracker 36 Pieces', 'Legend Fireworks', 'LA150B', '')],
    '19147': [('Rise in the East', 'Clown', 'CL1000', ''), ('Safe Cracker', '', '', ''), ('Angry Elf', '', '', ''), ('Mamba', '', '', ''),
              ('Crazy King', '', 'KF0168', ''), ('POW!', '', '', ''), ('Bang', '', '', ''), ('Crazy Robot Flowers', '', 'BW500', ''),
              ('Frog Balls', '', 'FB5015', ''), ('Dragon Artillery (Assorted)', '', 'W515B', ''), ('Small Festival Balls', '', 'N1000', ''),
              ('Cock Rises!', '', 'FF5001', ''), ("Sammy's Best", '', '', ''), ("Katherine's Catapult", '', 'PF0402', ''),
              ('Heavy Bomber', 'Clown', 'GX7502', ''), ('Multiple Rocket', '', '', ''), ('Talon', '', '', ''), ('Block Buster', '', '', '')],
    '19148': [('1.25" Artillery Shells', 'Universal', 'W5016(B)', ''), ('Blast From The Past', 'Universal', 'UN5088', ''),
              ('Born Hero 25 Shot Cake', 'Universal', 'BHL2325', ''), ('Burning Aces 25 Shot Cake', 'Sin City', 'SC5G-1501', ''),
              ('The Closer 100 Shot Cake', '', '', ''), ('Shells', 'Clown', 'W515B', ''), ('Cock Rises Canister Shells', 'Clown', 'FF5001', ''),
              ('Cock-a-doodle-doo 25 Shot Cake', 'Clown', '8299', ''), ('Crazy Labbits 36 Shot Cake', 'Hairy Beaver', 'HB2015', ''),
              ('Dead Heat 100 Shot Cake', 'Clown', 'BHL999TS', ''), ('Defenders 49 Shot Cake', 'Hairy Beaver', 'BHL999T2', ''),
              ("Don't Panic Canister Shells", 'Universal', 'BHL5135', ''), ('Godzilla Roars 36 Shot Cake', 'Universal', 'UN2566', ''),
              ('Horror Night Ball Shells', '', 'W5007 (B)', ''), ('IT Canister Shells', 'Clown', 'DP5135', ''),
              ('Magical Roman Candle', '', 'WW2901(A-D)', ''), ('Monkey Planet 100 Shot Cake', 'Universal', 'UN2102', ''),
              ('Rising Silver - Flowers in Spring 25 Shot Cake', '', 'W2825', ''), ('Shrooms 100 Shot Cake', 'Yeti', 'YT5026', ''),
              ('Sky Jam 96 Shot Cake', 'Yeti', 'YT5026', ''), ('Spider 25 Shot Cake', 'Hairy Beaver', 'HB2002', ''),
              ('Sun Rise Crackers', '', 'W010', ''), ('Thunder King Single Shot Salutes', '', '', ''),
              ('Tommy Gun Single Shot Salute', '', 'WG2018S', ''), ('Top Notch Fireworks 64 Shot Cake', 'Clown', 'BHL2064', ''),
              ('Tsunami Alert 100 Shot Cake', 'Clown', '8670', '')],
    '19149': [('Dog Rules 30 Shot Cake', 'Clown', 'PWF630', ''), ('Bite Me 25 Shot Cake', 'Clown', 'CL2625', ''),
              ('Buster Sword 100 Shot Cake', 'Clown', '', ''), ('Echo Of Freedom 25 Shot Cake', 'Clown', 'BHL999T2', ''),
              ("Man's Best Friend Fireworks Cake", 'Clown', 'PWF680', ''), ('No Fooling Around 130 Shot Cake', 'Clown', 'CL2330', ''),
              ('Top Notch Fireworks Cake', 'Clown', 'BHL2064', ''), ("Dog Don't Stop Barking Artillery Shell 24 Pack", 'Clown', 'KK5032', ''),
              ('Wonder of Galaxy 100 Shot Cake', 'Clown', 'CL2103', ''), ('Horror Night Artillery 6 Pack', '', 'W5007', ''),
              ('American Hero 88 Shot Cake', 'Thunder Star', 'CL2888', ''), ('Romantic Aliens 100 Shot Cake', 'Thunder Star', '', ''),
              ("Three's A Charm Artillery Shell 6 Pack", 'Thunder Star', '5013B', ''),
              ('Desperate Attempt 100 Shot Cake', 'Universal', 'UN2033', ''), ('Monkey Business 100 Shot Cake', 'Universal', 'UN2101', ''),
              ('Monkey Go Ape 100 Shot Cake', 'Universal', 'UN2100', ''), ("Monkey's Revenge 25 Shot Cake", 'Universal', 'BHL2126', ''),
              ('Outcast 49 Shot Cake', 'Universal', 'QS2149', ''), ('Godzilla Roars 36 Shot Cake', 'Universal', 'UN2566', ''),
              ('Monkey Planet 100 Shot Cake', 'Universal', 'UN2102', ''), ('1.25 inch Artillery Shell 18 Pack', 'Universal', 'W5016B', ''),
              ('Double Nuts and Triple Ripples Artillery Shell 24 Pack', 'Windmill', 'W5036B', '')],
    '19150': [('G-Force Artillery Shells (6 pack)', 'G-Force', '', '')],
    '19163': [('Cat Mobile', 'Black Cat', 'BC396', '')],
    '23260': [('American Glory (24 shells)', 'Red Apple Fireworks', '', ''), ("'Merica AF (6 shells)", 'Red Apple Fireworks', '', '')],
    '26566': [('Diablo Rising 9 Shots', 'Pyro Diablo', 'PD-C5001', '')],
    '26603': [('Hometown Roman Candles 8 Shot 3-Pack', '', 'RCLR-W8012', '')],
    '26602': [('Unity 7 Shot 200 Gram Aerial Cake', '', 'MEF6096', '')],
    '26653': [('Skull Strobe Rockets', 'World Class Fireworks', '1004351', '805253435117')],
}


def main():
    recalls = {r['RecallNumber']: r for r in json.load(open(W + '/official/cpsc/all.json'))}
    out, nb, ns = [], 0, 0
    for num, prods in CURATED.items():
        r = recalls[num]
        text = r['Title'] + ' ' + r['Description']
        api_upcs = [u['UPC'] for u in r.get('ProductUPCs') or []]
        importer = '; '.join(x['Name'] for x in (r.get('Importers') or []) + (r.get('Distributors') or []) + (r.get('Manufacturers') or []))
        image = (r.get('Images') or [{}])[0].get('URL', '')
        for name, brand, sku, upc in prods:
            if sku:
                assert sku.replace('#', '').split()[0] in text or sku in text, (num, sku)
            if upc:
                assert upc in text or upc in api_upcs, (num, upc)
            code = normalize_gtin(upc) if upc else ''
            if len(prods) == 1 and not upc:  # single-product recall: the API's UPC list is that product's
                codes = [c for c in (normalize_gtin(u) for u in api_upcs) if c]
            else:
                codes = [code] if code else []
            nb += bool(codes); ns += bool(sku)
            out.append({'store': STORE, 'url': r['URL'], 'name': name, 'brand': brand, 'sku': sku, 'upcs': codes,
                        'price': '', 'compare_at': '', 'currency': 'USD',
                        'category': f"CPSC recall {num} ({r['RecallDate'][:10]})", 'shots': '', 'duration': '',
                        'description': r['Description'][:600], 'video': '', 'image': image,
                        'importer': importer, 'recall_title': r['Title']})
    with open(W + '/out/official-cpsc.jsonl', 'w') as fh:
        for row in out:
            fh.write(json.dumps(row) + '\n')
    print(len(out), 'rows;', nb, 'with barcode;', ns, 'with item number')


if __name__ == '__main__':
    main()
