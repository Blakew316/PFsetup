# Drive format

```
<drive>/
└── PFFireworks/
    ├── catalog.json        written by `pf-fireworks build` (optional)
    ├── catalog.csv         human-readable copy; used only if catalog.json is missing
    ├── videos/
    │   ├── BP2453__Light Brigade.mp4
    │   └── 071234567890+RA530290__Archsentinels.mp4
    └── install/            TV app + install scripts (optional)
```

**Video file names** carry their own codes: `<code>[+<code>…]__<product name>.mp4`.
A bare number (`071234567890.mp4`) also works. Names without a code are ignored.

**Matching**: catalog entries first, then any extra videos by file name. If two entries claim
one code, the catalog wins. Codes are compared after normalization (leading zeros, spaces,
dashes and case ignored) — see `spec/barcode-vectors.json`.

**Video format**: H.264 + AAC in MP4, ≤1080p, faststart. `pf-fireworks build` and
`pf-fireworks fix` convert anything else.

**catalog.json**

```json
{
  "version": 1,
  "store": { "name": "Elite Fireworks", "tagline": "Every product. Every demo. On demand." },
  "settings": { "muted": false, "showPrice": true, "showcaseAfterSeconds": 90 },
  "products": [
    { "codes": ["071234567890", "BP2453"], "name": "Light Brigade",
      "video": "videos/071234567890+BP2453__Light Brigade.mp4",
      "brand": "Brothers Pyrotechnics", "category": "500 Gram Multishot",
      "shots": 42, "price": "$98.88", "effects": ["gold crackle"] }
  ]
}
```
