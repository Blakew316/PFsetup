# PF Fireworks — Loading Demo Videos onto Your Drive

**PF Fireworks by Processor Freedom**

This guide shows you how to download firework demo videos from YouTube onto the
USB drive that plugs into your PF Fireworks TV box. When a customer scans a
product, the TV finds the video whose file name starts with that product's code
and plays it.

You only need a computer, the USB drive, and an internet connection. Plan on
about 15 minutes for the one-time setup.

> **Easiest way: let the website write your download script.** Open
> **https://blakew316.github.io/PFsetup/upload**, choose your inventory spreadsheet
> (Excel or CSV), and the page matches your products to demo videos and item numbers.
> Tap any product to add its barcode or a video link, then tap **Download script for
> Windows** (or Mac). Do the one-time setup below, put the script in the drive's
> `PFFireworks/videos` folder, and double-click it. Your file never leaves your computer.
>
> **Prefer not to do this yourself?** Send us your product list (a spreadsheet,
> an inventory printout or your supplier receipts are all fine). We'll find the
> demos and build the drive for you.

---

## Contents

1. [One-time setup](#1-one-time-setup)
2. [Prepare the drive](#2-prepare-the-drive)
3. [How to name video files](#3-how-to-name-video-files)
4. [Download one video](#4-download-one-video)
5. [Download many videos in one go (chaining)](#5-download-many-videos-in-one-go-chaining)
6. [Build the command list from a spreadsheet](#6-build-the-command-list-from-a-spreadsheet)
7. [Extras: trimming, several barcodes, re-running](#7-extras)
   - [Put the videos on the USB stick](#7b-put-the-videos-on-the-usb-stick)
8. [Before you plug the drive into the TV](#8-before-you-plug-the-drive-into-the-tv)
9. [Troubleshooting](#9-troubleshooting)
10. [Video rights](#10-video-rights)

---

## 1. One-time setup

You need three free programs:

| Program | What it does |
|---|---|
| **yt-dlp** | Downloads the videos |
| **FFmpeg** | Joins the video and sound into one file |
| **Deno** | Needed by yt-dlp for YouTube; without it, some videos won't download |

### Windows 10 / 11

1. Click **Start**, type **Terminal** (or **PowerShell**), and open it.
2. Paste these three lines, pressing **Enter** after each:

   ```powershell
   winget install yt-dlp.yt-dlp
   winget install Gyan.FFmpeg
   winget install DenoLand.Deno
   ```

3. **Close the window and open a new one.** New programs only show up in a fresh window.
4. Check that it worked:

   ```powershell
   yt-dlp --version
   ```

   You should see a date such as `2026.11.23`.

### Mac

1. Open **Terminal** (press ⌘ + Space and type *Terminal*).
2. If you don't have Homebrew yet, install it (it asks for your Mac password):

   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```

3. Install the three programs:

   ```bash
   brew install yt-dlp ffmpeg deno
   ```

4. Check that it worked:

   ```bash
   yt-dlp --version
   ```

---

## 2. Prepare the drive

### Format the drive (new drives only — this erases it)

Use **exFAT**. It holds large files and works on Windows, Mac and the TV box.

- **Windows:** File Explorer → right-click the drive → **Format…** → File system **exFAT** → **Start**.
- **Mac:** Disk Utility → select the drive → **Erase** → Format **ExFAT**, Scheme **Master Boot Record** → **Erase**.

A 64 GB drive holds roughly 1,500–2,500 one-minute demos.

### Create the folders and the settings file

The TV looks for a folder named exactly **`PFFireworks`**, with the videos in a
**`videos`** folder inside it. The settings file makes every download come out in
the format the TV plays best, so you never have to type those options yourself.

**Windows** (PowerShell). Change `E:` to your drive's letter:

```powershell
$videos = "E:\PFFireworks\videos"
New-Item -ItemType Directory -Force -Path $videos | Out-Null
Set-Content -Path "$videos\yt-dlp.conf" -Value @(
  "--no-playlist",
  "-S vcodec:h264,res:1080,acodec:m4a",
  "--merge-output-format mp4",
  "--retries 5"
)
```

**Mac.** Change `PFDRIVE` to your drive's name as it appears in Finder:

```bash
mkdir -p "/Volumes/PFDRIVE/PFFireworks/videos"
printf '%s\n' '--no-playlist' '-S vcodec:h264,res:1080,acodec:m4a' '--merge-output-format mp4' '--retries 5' > "/Volumes/PFDRIVE/PFFireworks/videos/yt-dlp.conf"
```

Your drive should now look like this:

```
PFFireworks/
└── videos/
    └── yt-dlp.conf
```

> The settings file only works when you run yt-dlp **from inside the `videos`
> folder**. Every command in this guide does that.

---

## 3. How to name video files

The file name is how the TV knows which product a video belongs to:

```
<product code>__<product name>.mp4
```

| Product | File name |
|---|---|
| Barcode `071234567890`, "Dragon Fury" | `071234567890__Dragon Fury.mp4` |
| Supplier SKU `BP2453`, "Light Brigade" | `BP2453__Light Brigade.mp4` |

Rules:

- **Two underscores** (`__`) between the code and the name.
- The **code** is whatever your scanner reads off the box: usually the UPC barcode
  number, or the SKU if you label products with it. Leading zeros don't matter,
  so `071234567890` and `0071234567890` both match.
- Keep these characters out of names: `/ \ : * ? " < > | ! $`
- In the commands, write `.%(ext)s` instead of `.mp4`. yt-dlp fills in the
  extension itself.

> **Not sure which code your scanner reads?** Scan one box into Notepad (Windows)
> or TextEdit (Mac). Whatever text appears is the code to use.

---

## 4. Download one video

1. Open the `videos` folder in your terminal.

   **Windows:**
   ```powershell
   cd E:\PFFireworks\videos
   ```
   **Mac:**
   ```bash
   cd "/Volumes/PFDRIVE/PFFireworks/videos"
   ```

2. Run one line per video: the file name, then the YouTube link.

   ```
   yt-dlp -o "BP2453__Light Brigade.%(ext)s" "https://www.youtube.com/watch?v=gKGildFm4og"
   ```

When it finishes, `BP2453__Light Brigade.mp4` is on the drive.

---

## 5. Download many videos in one go (chaining)

Put one `yt-dlp` line per product into a small script file, then run it. The
lines run one after another. **If one video fails, the rest keep going**, and
the errors are listed at the end so you can fix them.

### Windows: `download-videos.bat`

1. Open **Notepad** and paste the following, with your own products:

   ```bat
   @echo off
   cd /d "%~dp0"

   yt-dlp -o "BP2453__Light Brigade.%%(ext)s" "https://www.youtube.com/watch?v=gKGildFm4og"
   yt-dlp -o "RA530290__Archsentinels.%%(ext)s" "https://www.youtube.com/watch?v=VIDEO_ID"
   yt-dlp -o "P5011__Bump Bear 16s.%%(ext)s" "https://www.youtube.com/watch?v=VIDEO_ID"
   yt-dlp -o "071234567890__Dragon Fury.%%(ext)s" "https://www.youtube.com/watch?v=VIDEO_ID"

   echo.
   echo All done. Scroll up to see any errors.
   pause
   ```

   > ⚠️ **In a `.bat` file, write `%%(ext)s` with two percent signs.** With only
   > one, Windows deletes part of the name. (Typed directly into the terminal it's
   > one `%`; inside a `.bat` file it's two.)

2. **File → Save As**, set *Save as type* to **All Files**, name it
   `download-videos.bat`, and save it **in the `videos` folder on the drive**.
3. Double-click `download-videos.bat`. A window opens and works through the list.

### Mac: `download-videos.sh`

1. Open **TextEdit**, choose **Format → Make Plain Text**, and paste:

   ```bash
   #!/bin/bash
   cd "$(dirname "$0")"

   yt-dlp -o "BP2453__Light Brigade.%(ext)s" "https://www.youtube.com/watch?v=gKGildFm4og"
   yt-dlp -o "RA530290__Archsentinels.%(ext)s" "https://www.youtube.com/watch?v=VIDEO_ID"
   yt-dlp -o "P5011__Bump Bear 16s.%(ext)s" "https://www.youtube.com/watch?v=VIDEO_ID"
   yt-dlp -o "071234567890__Dragon Fury.%(ext)s" "https://www.youtube.com/watch?v=VIDEO_ID"

   echo
   echo "All done. Scroll up to see any errors."
   ```

2. Save it as `download-videos.sh` in the drive's `videos` folder.
3. Run it from **Terminal**: type `bash ` (with a space), drag the file into the Terminal window, and press **Return**.

   > Don't double-click script files on a Mac. macOS blocks downloaded and
   > hand-made scripts ("you don't have permission" or "can't be verified");
   > running them with `bash` in Terminal avoids both.

> **Easier:** the Upload page (https://blakew316.github.io/PFsetup/upload) writes this
> script for you. Download it and run `bash ~/Downloads/pf-download-videos.sh`. It finds
> the PF drive by itself and reports which videos failed.

### Quick chain on one line (no script file)

For two or three videos you can chain the commands in the terminal itself:

**Windows PowerShell** (separate with `;`):

```powershell
yt-dlp -o "BP2453__Light Brigade.%(ext)s" "https://www.youtube.com/watch?v=gKGildFm4og"; yt-dlp -o "RA530290__Archsentinels.%(ext)s" "https://www.youtube.com/watch?v=VIDEO_ID"
```

**Mac** (separate with `;`):

```bash
yt-dlp -o "BP2453__Light Brigade.%(ext)s" "https://www.youtube.com/watch?v=gKGildFm4og"; yt-dlp -o "RA530290__Archsentinels.%(ext)s" "https://www.youtube.com/watch?v=VIDEO_ID"
```

> Use `;`, not `&&`. `&&` stops the whole chain at the first video that fails.

---

## 6. Build the command list from a spreadsheet

With a long list, let Excel or Google Sheets write the lines for you.

1. Put your products in columns:

   | | A | B | C |
   |---|---|---|---|
   | 1 | **Code** | **Name** | **YouTube link** |
   | 2 | BP2453 | Light Brigade | https://www.youtube.com/watch?v=gKGildFm4og |
   | 3 | RA530290 | Archsentinels | https://www.youtube.com/watch?v=… |

   > Format column A as **Text** *before* typing barcodes. Otherwise Excel turns
   > `071234567890` into `71234567890` or `7.12346E+10` and the codes stop matching.

2. In **D2**, paste the formula for your computer, then drag it down to the last row.

   **Windows** (for a `.bat` file, with two `%`):
   ```
   ="yt-dlp -o """&A2&"__"&B2&".%%(ext)s"" """&C2&""""
   ```

   **Mac** (for a `.command` file, with one `%`):
   ```
   ="yt-dlp -o """&A2&"__"&B2&".%(ext)s"" """&C2&""""
   ```

3. Copy column D and paste it into your script file from [section 5](#5-download-many-videos-in-one-go-chaining),
   between the top lines and the `echo` lines.

---

## 7. Extras

### Several barcodes, one video

Join the codes with `+`. For example, when a single box and a case both have barcodes:

```
yt-dlp -o "071234567890+071234567999+BP2453__Light Brigade.%(ext)s" "https://www.youtube.com/watch?v=gKGildFm4og"
```

### Cut off a long intro or outro

Add `--download-sections` with the part to keep (minutes:seconds):

```
yt-dlp --download-sections "*0:05-0:50" --force-keyframes-at-cuts -o "BP2453__Light Brigade.%(ext)s" "https://www.youtube.com/watch?v=gKGildFm4og"
```

### Re-running is safe

Run your script again any time. Videos that are already on the drive are skipped
("has already been downloaded"), and only new or failed ones download. To
**replace** a video, delete its file first.

### Removing a product

Delete its `.mp4` file from the `videos` folder.

---

## 7b. Put the videos on the USB stick

**Using the script from the Upload page (easiest):** plug the USB stick in *before*
running it. The script finds the stick, creates the `PFFireworks/videos` folder on it,
and saves the videos straight there. If you ran it without the stick, the videos went
to `PFFireworks/videos` on your Desktop: plug in the stick and run the same command
again. It copies those videos onto the stick and doesn't download them twice.

**Copying by hand:** drag the `PFFireworks` folder from your Desktop onto the USB stick
(Finder on Mac, File Explorer on Windows). Or with one command:

**Mac** (change `PFDRIVE` to the stick's name in Finder):

```bash
mkdir -p "/Volumes/PFDRIVE/PFFireworks/videos" && cp -n ~/Desktop/PFFireworks/videos/*.mp4 "/Volumes/PFDRIVE/PFFireworks/videos/"
```

**Windows** (PowerShell; change `E:` to the stick's drive letter):

```powershell
robocopy "$env:USERPROFILE\Desktop\PFFireworks\videos" "E:\PFFireworks\videos" *.mp4 /XC /XN /XO
```

Then **eject** the stick (Mac: the eject button next to it in Finder; Windows: *Safely
Remove*), and plug it into the TV box.

## 8. Before you plug the drive into the TV

- [ ] Every file in `videos` ends in **`.mp4`**, with no `.part`, `.webm` or `.mkv` files
- [ ] Every name starts with a code followed by `__`
- [ ] Pick 2–3 videos and play them on your computer
- [ ] **Eject** the drive properly before unplugging it (Windows: *Safely Remove*; Mac: ⏏ in Finder)

Then plug the drive into the TV box. New videos appear within a few seconds.

---

## 9. Troubleshooting

| Message or problem | What to do |
|---|---|
| `'yt-dlp' is not recognized` / `command not found` | Close the terminal and open a new one. If it still fails, repeat [setup](#1-one-time-setup). |
| `HTTP Error 403: Forbidden`, or lots of failures at once | YouTube changed something. Update yt-dlp, then re-run your script. **Windows:** `winget upgrade yt-dlp.yt-dlp` **Mac:** `brew upgrade yt-dlp` |
| `No supported JavaScript runtime` | Deno is missing. **Windows:** `winget install DenoLand.Deno` **Mac:** `brew install deno` |
| `Sign in to confirm you're not a bot` | YouTube is rate-limiting your connection. Wait an hour, or download fewer videos at a time. |
| `Video unavailable` / `Private video` | That link no longer works. Find another demo for the product. |
| `ffmpeg not found` / file ends in `.webm` or `.mkv` | FFmpeg is missing. Install it ([setup](#1-one-time-setup)), delete the odd file, re-run. |
| Part of the file name is missing (Windows `.bat`) | You wrote `%(ext)s` in a `.bat` file. Use `%%(ext)s`. |
| Scanned product doesn't play on the TV | Scan the box into Notepad/TextEdit and compare with the start of the file name. Leading zeros don't matter; every other digit and letter does. |
| Video plays with no sound | Some demos have no sound track. Pick a different video if sound matters. |

---

## 10. Video rights

Only put videos on the drive that you're allowed to show in your store. Many
manufacturers publish demo videos for retailers selling their products, which is
the safest source. Downloading from YouTube may be restricted by YouTube's terms
of service and by the video owner's copyright. When in doubt, ask the
manufacturer or your supplier for their demo files.

---

*PF Fireworks by Processor Freedom. Questions? Contact your PF Fireworks representative.*
