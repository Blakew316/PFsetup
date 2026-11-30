# Installing PF Fireworks on each TV

No app stores: each TV gets its install file directly. Files are published at
`https://blakew316.github.io/PFsetup/downloads/`.

| TV | Runs | Install file |
|---|---|---|
| Roku, TCL Roku TV, Insignia Roku TV | Roku OS | `pf-fireworks-roku.zip` |
| Sony, TCL Google TV | Google TV | `pf-fireworks-android-tv.apk` |
| Insignia / Toshiba Fire TV | Fire TV | `pf-fireworks-android-tv.apk` (same file) |
| LG | webOS | `pf-fireworks-lg.ipk` |
| Samsung | Tizen | `pf-fireworks-samsung.zip` (signed on your computer, see below) |

Any smart TV's web browser can also run it with no install: **https://blakew316.github.io/PFsetup/tv/**

## Roku (Roku, TCL Roku TV, Insignia Roku TV)
1. On the remote press **Home ×3, Up ×2, Right, Left, Right, Left, Right**.
   - Note the TV's IP address.
   - Enable the installer and set a password.
2. Download the app from a computer on the same Wi-Fi:
   ```bash
   curl -L -o pf-fireworks-roku.zip https://blakew316.github.io/PFsetup/downloads/pf-fireworks-roku.zip
   ```
3. Install it on the TV:
   ```bash
   curl --digest -u rokudev:YOUR_PASSWORD -F "mysubmit=Install" -F "archive=@pf-fireworks-roku.zip" http://TV_IP/plugin_install
   ```
   Or open `http://TV_IP` in a browser, sign in as `rokudev`, then *Upload* › *Install with zip*.

## Sony, TCL Google TV
1. *Settings › System › About*: click **Android TV OS build** 7 times to turn on developer options.
2. Install the free **Downloader** app (by AFTVnews) on the TV.
3. *Settings › Apps › Security & restrictions › Unknown sources*: allow **Downloader**.
4. In Downloader, enter `https://blakew316.github.io/PFsetup/downloads/pf-fireworks-android-tv.apk` › **Install**.
   Merchants' activation emails give a Downloader code instead of this address (`DOWNLOADER_CODE` in
   `supabase/functions/pf-admin/index.ts`, or the `PF_DOWNLOADER_CODE` secret). It is the placeholder `000000`
   until the real code is registered at aftv.news.

From a computer instead (after turning on *USB/Network debugging* in developer options):
```bash
adb connect TV_IP
```
```bash
adb install pf-fireworks-android-tv.apk
```

## Insignia / Toshiba Fire TV
1. *Settings › My Fire TV › About*: click the device name 7 times. Developer options appear.
2. Install **Downloader** from the Fire TV app store.
3. *Settings › My Fire TV › Developer options › Install unknown apps*: turn **Downloader** on.
4. In Downloader, enter the same APK address as above › **Install**.

## LG (webOS)
1. On the TV, install **Developer Mode** from the LG Content Store.
2. Sign in with a free LG developer account (webostv.developer.lge.com), turn **Dev Mode Status** on and restart.
3. On a computer, install LG's tool once:
   ```bash
   npm install -g @webos-tools/cli
   ```
4. Add the TV by its IP address (passphrase shown in the Developer Mode app):
   ```bash
   ares-setup-device
   ```
5. Install:
   ```bash
   ares-install --device tv pf-fireworks-lg.ipk
   ```

**LG catch:** apps installed this way are removed when the Developer Mode session runs out (about 50
hours) unless it is extended in the Developer Mode app. The web address above has no such limit.

## Samsung (Tizen)
Samsung TVs only install apps signed with a certificate tied to your Samsung account. Signing has to
happen on your computer:
1. Install **Tizen Studio** with *TV Extensions* and *Samsung Certificate Extension* (Package Manager).
2. *Certificate Manager › + › Samsung › TV*: sign in with your Samsung account and create the certificates.
   Add the TV's DUID: *Settings › Support › About This TV*.
3. On the TV, open *Apps*, press **1 2 3 4 5** on the remote, turn Developer mode on, and enter your computer's IP. Restart the TV.
4. Unzip `pf-fireworks-samsung.zip` into a Tizen Web project and use *Build Signed Package*. Then
   connect the TV in Device Manager and *Run As › Tizen Web Application*.

## How the Samsung / LG apps work
- **The app itself is the hosted page `web/tv/`.** The installed package is a shell that shows it.
  - Demos play from a real web address, which YouTube requires.
  - Updates reach every TV without reinstalling.
- **Back:** during a demo it returns to the home screen; on the home screen it closes the app.
- **No USB drive on these TVs:** they stream from the shared catalogue.

Rebuild the LG and Samsung files with `tv-apps/build.sh`. Rebuild the APK with:
```bash
cd android && ./gradlew assembleRelease -Ppf.signing=/path/to/pf-upload.properties
```
