# PF Fireworks — Roku test install

Works on Roku TVs and the Roku Ultra (anything with a USB port). Roku can't use USB barcode
scanners, so staff scan with the phone.

## 1. Developer mode on the Roku (once)

1. With the Roku remote: **Home ×3, Up ×2, Right, Left, Right, Left, Right**.
2. Note the IP address on that screen, choose **Enable installer and restart**, accept the
   license and set a password. The Roku restarts.

## 2. Install the channel

1. On a computer on the same Wi-Fi, open `http://<roku-ip>` in a browser.
2. Sign in as `rokudev` with the password from step 1.
3. **Upload** `PF-Fireworks-roku.zip`, then **Install with zip**. The channel opens.

Or from a terminal:

```bash
curl --user rokudev:<password> --digest -F "mysubmit=Install" -F "archive=@PF-Fireworks-roku.zip" "http://<roku-ip>/plugin_install"
```

## 3. Use it

1. Plug the PF Fireworks USB drive into the TV. If Roku offers to open Roku Media Player, press Back.
2. Scan the QR code in the bottom-right corner with the store phone's camera and open the link.
3. Scan a product with the phone. Its demo plays on the TV.

The small pairing code stays in the bottom-right corner; open the phone app and point it at the code. Remote: **OK** shows the code larger, **Back** stops a demo.

Test a scan without a phone (from a computer on the same Wi-Fi):

```bash
curl -d '' "http://<roku-ip>:8060/input?code=071234567890"
```

## Rebuild the package

```bash
cd roku && zip -qr -X ../PF-Fireworks-roku.zip manifest source components images fonts
```
