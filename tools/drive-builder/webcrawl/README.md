# Web catalogue crawl

Builds the master product file from public store catalogues, supplier price lists and
brands' YouTube channels, and feeds barcodes and demo videos into the product database.

Rules the code keeps:

- Every request goes through `PoliteFetcher`: an honest user agent, robots.txt, one
  request per ~1.2 s per site, and a full stop on any refusal (403/429, bot check). Sites
  that refuse are skipped, never worked around.
- Prices (store prices and your supplier costs) only ever go into the master spreadsheet in
  `$PF_CRAWL_DIR`. They are never written to the repository or the website.
- A store's own SKU is not printed on the box, so only makers' sites give item numbers to
  the database; stores contribute barcodes, names and videos.

```
export PF_CRAWL_DIR=~/pf-crawl            # output: staged rows, cache, master file
python3 probe.py domains.txt probe.jsonl  # which sites have Shopify / WooCommerce / sitemaps
xargs -P 12 -L 1 sh -c 'python3 crawl.py "$0" "$1" "$PF_CRAWL_DIR/out/$1.jsonl"' < sites.txt
python3 to_db.py                          # barcodes, maker item numbers, videos -> products.csv
python3 youtube_match.py --apply          # demo videos from the brands' channels (see youtube_channels.txt)
python3 tidy_names.py                     # case packs ("Hot Dog 16/1") and a shop's prefix out of product names
python3 unify_brands.py                   # one spelling per brand
python3 join_copies.py                    # a product listed twice under one maker and item number becomes one; so do a
                                          # maker's item-number-only and barcode-only listings of one name
python3 derive_upcs.py                    # barcodes from item numbers (Winda, Bright Star, T-Sky, Brothers, Black Cat, Miracle) where known barcodes follow the rule
python3 video_check.py                    # demo videos that show another maker's product come off
PF_PRICELISTS=~/pricelists python3 supplier_prices.py
PF_PRICELISTS=~/pricelists python3 build_master.py   # -> $PF_CRAWL_DIR/PF-Fireworks-Master.xlsx
```

`youtube_match.py` reads channel listings saved by
`yt-dlp --flat-playlist -J https://www.youtube.com/@<handle>/videos > $PF_CRAWL_DIR/ch/<handle>.json`.

`sites/<domain>.py` are readers for sites the generic crawler can't read (catalogue-only maker
sites, script-built shops, NetSuite/BigCommerce quirks). Each writes `$PF_CRAWL_DIR/out/<domain>.jsonl`
and keeps the same rules: PoliteFetcher, robots.txt honoured, stop on any refusal.
