// PF Fireworks: the pairing QR code as a PNG, for TVs that can't draw one (Roku).
//
// GET ?room=<32 hex>  ->  PNG of https://blakew316.github.io/PFsetup/#pair=<room>&tv=roku
// Only ever encodes a PF pairing link, so it can't be used as a general QR service.
import QRCode from "npm:qrcode@1.5.4";

const APP_URL = "https://blakew316.github.io/PFsetup/";

Deno.serve(async (req) => {
  const url = new URL(req.url);
  const room = (url.searchParams.get("room") ?? "").toLowerCase();
  if (req.method !== "GET" || !/^[0-9a-f]{32}$/.test(room)) {
    return new Response("Not found", { status: 404 });
  }
  const size = Math.min(1024, Math.max(128, Number(url.searchParams.get("size")) || 480));
  const png: Uint8Array = await QRCode.toBuffer(`${APP_URL}#pair=${room}&tv=roku`, {
    type: "png", errorCorrectionLevel: "M", margin: 2, width: size,
    color: { dark: "#0B0C10FF", light: "#F5F1E8FF" }, // dark modules on warm white: scans on every phone
  });
  return new Response(png, {
    headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=31536000, immutable" },
  });
});
