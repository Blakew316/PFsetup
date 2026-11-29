# PF Fireworks on every TV brand

TV apps are made per operating system, not per brand. Six brands, five systems:

| Brand | Runs | Store | PF app |
|---|---|---|---|
| Roku (and TCL / Insignia Roku TVs) | Roku OS | Roku Channel Store | `roku/` |
| Samsung | Tizen | Samsung Seller Office | `tv-apps/` (Tizen package) |
| LG | webOS | LG Seller Lounge | `tv-apps/` (webOS package) |
| Sony, TCL Google TV models | Google TV | Google Play (only store on these TVs) | `android/` |
| Insignia / Toshiba Fire TV models | Fire TV | Amazon Appstore | `android/` (same app, APK) |

Any smart TV with a web browser can also run it with no install at all:
**https://blakew316.github.io/PFsetup/tv/**

## Samsung and LG: one hosted TV app, two small store packages

The TV app itself is `web/tv/` (published by GitHub Pages). The Samsung and LG packages are a shell
(`tv-apps/shell/index.html`) that shows that page full screen. Why:

- YouTube refuses to play embedded demos for pages without a real web address. A packaged app runs
  from local files, so 11,000+ YouTube demos would fail.
- Fixes and new features reach every Samsung and LG TV without a new store review.

What the TV app does:
- Always-on pairing QR. The phone joins the same Supabase room as with the Android TV app (no phone changes).
- Looks scans up in the shared catalogue.
- Plays mp4 files, YouTube (IFrame player), Vimeo and Wistia demos.
- Replies to the phone exactly like the other TV apps.

Back during a demo returns to the home screen; Back on the home screen closes the app (the shell does
the closing).

Not on Samsung/LG (yet): demos from a USB drive. These TVs stream from the shared catalogue.
- LG does not let store apps browse a USB drive.
- Samsung can, through its own APIs, but only for packaged (not hosted) pages. That is a later step if stores need offline demos.

### Build the packages
```bash
tv-apps/build.sh
```
Prepares `tv-apps/dist/pf-fireworks-webos/` and `tv-apps/dist/pf-fireworks-tizen-unsigned/`.

### LG (webOS)
1. Install LG's CLI once: `npm install -g @webos-tools/cli`.
2. Package: `ares-package tv-apps/dist/pf-fireworks-webos -o tv-apps/dist` → `com.processorfreedom.pffireworks_1.0.0_all.ipk`.
3. Test on an LG TV:
   - Install the *Developer Mode* app from the LG Content Store, sign in with an LG developer account and turn on Dev Mode.
   - Run `ares-setup-device` with the TV's IP address.
   - Install with `ares-install --device tv <ipk>`.
4. Submit at **seller.lgappsandfeatures.com** (LG Seller Lounge):
   - register as a seller (company details);
   - *Apps › Create app*;
   - upload the .ipk, icons and screenshots (`web/tv` at 1920×1080);
   - description and privacy policy URL `https://blakew316.github.io/PFsetup/privacy.html`;
   - choose countries;
   - submit for QA.

### Samsung (Tizen)
1. Install **Tizen Studio** with the *TV Extensions* and *Samsung Certificate Extension* (Package Manager).
2. *Certificate Manager › + › Samsung › TV*: sign in with your Samsung account, create an author certificate
   and a distributor certificate. For testing, add your TV's DUID: TV *Settings › Support › About This TV*,
   or Device Manager once connected.
3. *File › Import › Tizen › Tizen Project* (or a new Basic Web project) and copy in the files from
   `pf-fireworks-tizen-unsigned/`. Then *Build Signed Package* → `PFFireworks.wgt`.
4. Test:
   - On the TV, open *Apps*, press 1-2-3-4-5 on the remote, turn Developer mode on and enter your computer's IP.
   - Restart the TV, connect from Device Manager, then *Run As › Tizen Web Application*.
5. Submit at **seller.samsungapps.com/tv** (Samsung Apps TV Seller Office):
   - the account must be approved as a partner (company);
   - *Applications › Create*;
   - upload the .wgt;
   - fill in the listing (icon 512×423, screenshots, privacy policy URL);
   - submit for certification.

   Samsung's review checks remote navigation, the Return key (handled), and stability on its test TVs.

### Same listing text for every store
Use the descriptions in `docs/PLAY_STORE.md` (short and full).
