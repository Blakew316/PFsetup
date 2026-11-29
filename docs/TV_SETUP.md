# PF Fireworks — TV setup

## What a store needs

| Item | Notes |
|---|---|
| TV with HDMI | Any brand. |
| Google TV / Android TV box **with a USB port** | e.g. Walmart onn 4K Pro. Check the box has a full-size USB port before buying. Android-based TVs (Sony, TCL, Hisense Google TV) can run the app directly. |
| USB drive, exFAT | 64 GB holds ~1,500–2,500 one-minute demos. |
| Barcode scanner (optional) | Any USB or Bluetooth "keyboard mode" scanner. With one USB port, use a Bluetooth scanner or a powered USB hub. Staff can also use their phone instead. |

## Install the app (one time)

The TV box can't install anything from the drive by itself (Android blocks auto-run),
so the app is installed from a computer on the same Wi-Fi:

1. On the TV box: **Settings → System → About** → select **Android TV OS build** 7 times.
2. **Settings → System → Developer options** → turn on **Network debugging** (or USB debugging).
3. Note the box's IP address (**Settings → Network & Internet →** your Wi-Fi).
4. Plug the drive into the computer and open `PFFireworks/install/`:
   - Windows: double-click `install-on-tv.bat`
   - Mac: double-click `install-on-tv.command`
5. Type the IP address and accept **Allow debugging?** on the TV.

The script installs the app, lets it open automatically when the box turns on, and starts it.
Developer options can be turned off afterwards.

## First run

1. Plug the drive into the box. The idle screen appears (Settings shows how many demos it found).
2. A small pairing QR code stays in the bottom-right corner. Any phone connects by opening the PF Scanner app and pointing the camera at it; phones stay connected after that.
   Scan it with the store phone's camera and open the link. That phone is now a wireless scanner.
3. Scan a product. Its demo plays; the TV returns to the idle screen when it ends.

## Remote control

| Button | Does |
|---|---|
| OK / Menu (on the idle screen) | Opens settings: sound, reload the drive, choose the drive folder, auto-start, phone scanner |
| Back | Stops a playing demo; closes settings |

## Updating videos

Edit the drive on a computer (see the merchant guide), eject it properly, and plug it back
into the box. The new videos appear within seconds.
