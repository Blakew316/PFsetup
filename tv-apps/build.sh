#!/bin/bash
# Prepares the Samsung (Tizen) and LG (webOS) app folders from tv-apps/shell + each platform's files.
#   dist/pf-fireworks-webos/            package with LG's CLI:  ares-package dist/pf-fireworks-webos -o dist
#   dist/pf-fireworks-tizen-unsigned/   import into Tizen Studio and sign with your Samsung certificate
# The app itself is the hosted page web/tv/ (published by GitHub Pages); these folders are only shells.
# Install LG's CLI once with:  npm install -g @webos-tools/cli
set -e
cd "$(dirname "$0")"
rm -rf dist && mkdir -p dist/pf-fireworks-webos dist/pf-fireworks-tizen-unsigned
cp shell/index.html webos/* dist/pf-fireworks-webos/
cp shell/index.html tizen/* dist/pf-fireworks-tizen-unsigned/
if command -v ares-package >/dev/null; then ares-package dist/pf-fireworks-webos -o dist; fi
ls -la dist
