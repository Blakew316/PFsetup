#!/bin/bash
# PF Fireworks — install the TV app on a Google TV / Android TV box over Wi-Fi (Mac / Linux).
#
# One-time on the TV box:
#   Settings > System > About > click "Android TV OS build" 7 times (turns on Developer options)
#   Settings > System > Developer options > turn on "USB debugging" / "Network debugging"
#   Note the box's IP address: Settings > Network & Internet > (your Wi-Fi) > IP address
#
# Then double-click this file (or run: bash install-on-tv.sh 192.168.1.50).
set -u
cd "$(dirname "$0")"
APK="$(ls -1 PF-Fireworks*.apk 2>/dev/null | head -n1)"
PKG="com.processorfreedom.pffireworks"

say() { printf "\n\033[1m%s\033[0m\n" "$*"; }

if ! command -v adb >/dev/null 2>&1; then
  say "Installing Android platform tools (adb)…"
  if command -v brew >/dev/null 2>&1; then brew install --cask android-platform-tools
  elif command -v apt-get >/dev/null 2>&1; then sudo apt-get install -y adb
  else echo "Please install Android platform tools: https://developer.android.com/tools/releases/platform-tools"; exit 1; fi
fi
[ -n "$APK" ] || { echo "No PF-Fireworks .apk found next to this script."; exit 1; }

IP="${1:-}"
[ -n "$IP" ] || read -r -p "TV box IP address (for example 192.168.1.50): " IP
IP="${IP%%:*}"

say "Connecting to the TV at $IP…  (accept the prompt on the TV, tick 'Always allow')"
adb connect "$IP:5555" >/dev/null
for i in $(seq 1 30); do
  STATE="$(adb -s "$IP:5555" get-state 2>/dev/null || true)"
  [ "$STATE" = "device" ] && break
  sleep 2; adb connect "$IP:5555" >/dev/null 2>&1
done
[ "${STATE:-}" = "device" ] || { echo "Couldn't connect. Check the IP address and that Network debugging is on, then try again."; exit 1; }
T=(adb -s "$IP:5555")

say "Installing $APK…"
"${T[@]}" install -r -g "$APK" || { echo "Install failed."; exit 1; }

say "Allowing PF Fireworks to open when the box turns on…"
"${T[@]}" shell appops set "$PKG" SYSTEM_ALERT_WINDOW allow >/dev/null 2>&1 || true
"${T[@]}" shell pm grant "$PKG" android.permission.READ_MEDIA_VIDEO >/dev/null 2>&1 || true
"${T[@]}" shell pm grant "$PKG" android.permission.READ_EXTERNAL_STORAGE >/dev/null 2>&1 || true

say "Starting PF Fireworks…"
"${T[@]}" shell monkey -p "$PKG" -c android.intent.category.LEANBACK_LAUNCHER 1 >/dev/null 2>&1 \
  || "${T[@]}" shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
adb disconnect "$IP:5555" >/dev/null 2>&1

say "Done. The TV now shows PF Fireworks."
echo "Next: scan the pairing code on the TV with the merchant's phone camera."
echo "You can turn Network debugging off again on the TV if you like."
