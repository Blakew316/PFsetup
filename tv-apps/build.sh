#!/bin/bash
# Prepares the Samsung (Tizen) and LG (webOS) app folders from tv-apps/shell + each platform's files.
#   dist/com.processorfreedom.pffireworks_<version>_all.ipk   the LG install file
#   dist/pf-fireworks-tizen-unsigned/   import into Tizen Studio and sign with your Samsung certificate
# The app itself is the hosted page web/tv/ (published by GitHub Pages); these folders are only shells.
set -e
cd "$(dirname "$0")"
rm -rf dist && mkdir -p dist/pf-fireworks-webos dist/pf-fireworks-tizen-unsigned
cp shell/index.html webos/* dist/pf-fireworks-webos/
cp shell/index.html tizen/* dist/pf-fireworks-tizen-unsigned/
# LG install file (.ipk): LG's CLI if installed, otherwise our own packer (same layout).
if command -v ares-package >/dev/null; then ares-package dist/pf-fireworks-webos -o dist; else python3 -I make_ipk.py; fi
(cd dist && zip -q -r pf-fireworks-samsung-tizen.zip pf-fireworks-tizen-unsigned)
ls -la dist
