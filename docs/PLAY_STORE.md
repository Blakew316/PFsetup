# Publishing the TV app on Google Play

The Android TV / Google TV app (`android/`) as one Google Play listing that every store installs.
Everything to paste or upload is below, in the order Play Console asks for it.

| What | Where |
|---|---|
| App bundle | `android/app/build/outputs/bundle/release/app-release.aab` (build below) |
| Package name | `com.processorfreedom.pffireworks` (permanent once uploaded) |
| Version | 1.0.0 (versionCode 1), targets Android 16 (API 36) |
| Privacy policy | https://blakew316.github.io/PFsetup/privacy.html |
| Store graphics | icon 512×512, feature graphic 1024×500, TV banner 1280×720, TV screenshots 1920×1080 |

## Before you start: three things that decide the timeline

1. **Personal developer accounts need a 14-day closed test first.** Google requires personal accounts
   created after November 2023 to run a closed test with **at least 12 testers opted in for 14 days in a
   row** before production can be requested. Organization accounts (registered with a D-U-N-S number)
   skip this. Check yours under *Settings › Developer account › About you*.
2. **TV apps get an extra Android TV review** (D-pad navigation, TV banner, no phone-only features).
   The app is built for it: leanback launcher, banner, remote-only navigation, TV-only listing.
3. **Install it on a real Google TV from the internal test track before sending it for review.** Its
   unit and screenshot tests pass, but the release build has not yet run on a TV.

## Build the signed bundle

The upload key lives outside the repository. With a properties file holding
`storeFile`, `storePassword`, `keyAlias`, `keyPassword`:

```bash
cd android && ./gradlew bundleRelease -Ppf.signing=/path/to/pf-upload.properties
```

Keep the upload key and its password in a password manager. If it is lost, Google can reset the
upload key (Play App Signing holds the real signing key), but it takes a support request and a few days.

## 1. Create the app
*All apps › Create app*
- App name: **PF Fireworks**
- Default language: English (United States)
- App or game: **App** · Free or paid: **Free**
- Tick the Developer Program Policies and US export laws declarations › **Create app**

## 2. App content (*Policy and programs › App content*)
- **Privacy policy:** `https://blakew316.github.io/PFsetup/privacy.html`
- **App access:** *All functionality is available without special access* (no sign-in).
- **Ads:** *No, my app does not contain ads.*
- **Content rating:** start the questionnaire, email = your support email, category
  **"All Other App Types"**, answer **No** to every question (no violence, sexuality, language,
  controlled substances, gambling, user interaction or sharing, location, or purchases). Expected rating: Everyone / PEGI 3.
- **Target audience and content:** **18 and over** only. "Could the app unintentionally appeal to children?" **No**
  (it is a demo player for fireworks retailers).
- **News app:** No. **Government app:** No. **Financial features:** none. **Health:** none.
- **Advertising ID:** *No* (the app does not use it).
- **Photo and video permissions** (asked because the app reads the USB drive's videos):
  > PF Fireworks is a video player for fireworks stores. The store plugs in a USB drive with hundreds
  > to thousands of product demo videos; when staff scan a product, the app must immediately open that
  > product's video, chosen by the app, not the user. The system photo picker cannot do this: it would
  > ask staff to find the file by hand for every scan, while customers wait. Videos are only played on
  > the TV; they are never uploaded or shared.
- **Data safety:** see the answers at the end of this page.

## 3. Store settings (*Grow users › Store presence › Store settings*)
- App category: **Business** · Tags: Business, Productivity
- Contact email: your support email (shown publicly) · Website: `https://blakew316.github.io/PFsetup/`

## 4. Main store listing (*Store presence › Main store listing*)
**Short description** (max 80):
> Fireworks store demo player: scan a product and its video plays on the TV.

**Full description:**
> PF Fireworks turns any Google TV or Android TV in a fireworks store into a demo screen.
>
> Staff scan a product's barcode with their phone and the TV plays that firework's demo video right
> away, so customers see exactly what it does before they buy.
>
> HOW IT WORKS
> • Open PF Fireworks on the store TV. A pairing code is always on screen.
> • Scan it once with any phone. The phone becomes a wireless scanner, with no app to install on the phone.
> • Scan a product. Its demo plays on the TV with the name, brand, shots and effects.
>
> BUILT FOR THE SALES FLOOR
> • A shared catalogue of tens of thousands of consumer fireworks, with their barcodes and demo videos.
> • Your own videos: plug in a USB drive with your demos and they play first, even with no internet.
> • Products with no barcode? The phone can read the box instead.
> • A fireworks showcase plays between scans to draw people in.
> • Made for the TV remote: no touchscreen, mouse or keyboard needed.
>
> PF Fireworks is a tool for fireworks retailers and their staff. It does not sell fireworks.

**Graphics:** app icon `icon-512.png`, feature graphic `feature-graphic-1024x500.png`.
Phone screenshots: none (the app is TV-only).

## 5. Add the Android TV form factor
*Test and release › Advanced settings › Form factors › + Add form factor › Android TV*
- Upload the **TV banner** `tv-banner-1280x720.png` and the **TV screenshots** `tv-screenshot-1..4.png`
  (Main store listing › Android TV section).
- Opt in to Android TV and accept the TV terms. Choose **Android TV only** if asked about release tracks.

## 6. Internal test, then closed test, then production
1. *Test and release › Testing › Internal testing › Create new release.*
   - Accept **Play App Signing** (Google manages the app signing key; you keep the upload key).
   - Upload `app-release.aab`. Release name `1.0.0`. Notes: "First release."
   - *Testers* tab: create a list with your Google account(s) › copy the opt-in link.
   - **Save › Review release › Start rollout to Internal testing.** Open the opt-in link on your
     phone, accept, then install "PF Fireworks" from the Play Store on the Google TV and test it.
2. Personal account: *Closed testing* › same bundle (promote the release) › add **12+ testers**
   (Google accounts that opt in via the link and keep it installed) › run **14 days**.
3. *Production › Create new release* (or promote the tested release) › select countries
   (United States) › **Review release › Send for review.** Reviews usually take a few days; TV
   review can add more.

## Data safety answers
*App content › Data safety*
- Does your app collect or share any of the required user data types? **No.**
  - The TV exchanges the scanned product code, product name, store name and demo count with the
    paired phone through our relay. These describe products and the store, not a person, and are
    deleted within a day.
  - Product catalogue downloads send nothing.
- Is all of the user data collected by your app encrypted in transit? Not asked when nothing is collected
  (all connections are HTTPS anyway).
- Do you provide a way for users to request that their data is deleted? Not applicable.
- Note on YouTube demos: they play in YouTube's own embedded player, under Google's privacy policy (linked
  from ours). If a reviewer asks, that is the answer.
