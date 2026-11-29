// Camera barcode scanning. Uses the browser's built-in BarcodeDetector when it exists
// (Chrome on Android) and the bundled zxing-wasm ponyfill everywhere else (iPhone).

// Retail symbologies, plus QR for the TV's pairing code. Fewer formats means faster scans
// and no stray reads from shipping labels.
const FORMATS = ["upc_a", "ean_13", "upc_e", "ean_8", "code_128", "itf", "code_39", "qr_code"];
const RETAIL = new Set(["upc_a", "ean_13", "upc_e", "ean_8"]);

/** GTIN check digit (UPC-A, EAN-8/13, ITF-14). */
export function gtinValid(digits) {
  if (!/^\d{8}$|^\d{12,14}$/.test(digits)) return false;
  let sum = 0;
  for (let i = digits.length - 2, w = 3; i >= 0; i--, w = 4 - w) sum += Number(digits[i]) * w;
  return (10 - (sum % 10)) % 10 === Number(digits[digits.length - 1]);
}

/** Whether a read can be trusted from a single frame. Symbologies without a check digit
    (Code 39, short ITF) must be seen twice in a row before they count. */
function selfChecking(code, format) {
  if (format === "upc_e") return /^\d{8}$/.test(code);
  if (RETAIL.has(format)) return gtinValid(code);
  if (format === "itf") return code.length === 14 && gtinValid(code);
  return format === "code_128" || format === "qr_code"; // both carry their own error checking
}

export async function createDetector() {
  if ("BarcodeDetector" in window) {
    try {
      const supported = await window.BarcodeDetector.getSupportedFormats();
      const formats = FORMATS.filter((f) => supported.includes(f));
      if (formats.length) return new window.BarcodeDetector({ formats });
    } catch { /* fall through to the ponyfill */ }
  }
  await loadScript("vendor/barcode-detector.js");
  const api = window.BarcodeDetectionAPI;
  api.setZXingModuleOverrides({
    locateFile: (path, prefix) => (path.endsWith(".wasm") ? new URL("vendor/zxing_reader.wasm", document.baseURI).href : prefix + path),
  });
  return new api.BarcodeDetector({ formats: FORMATS });
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = src;
    s.onload = resolve;
    s.onerror = () => reject(new Error(`Couldn't load ${src}`));
    document.head.append(s);
  });
}

const RANK = (f) => (RETAIL.has(f) ? 0 : f === "code_128" ? 1 : 2);
const plausible = (b) => {
  const v = b.rawValue?.trim();
  if (!v) return false;
  if (RETAIL.has(b.format)) return b.format === "upc_e" ? /^\d{8}$/.test(v) : gtinValid(v);
  return v.length >= 4;
};

/** Every distinct trustworthy code in a still photo, best first. Tries the whole picture,
    then a smaller copy, then overlapping quarters (small barcodes on big boxes), then the
    picture turned sideways, stopping as soon as something reads. */
export async function decodeImage(detector, bitmap) {
  const tries = [() => bitmap, () => scaled(bitmap, 1600), ...tiles(bitmap),
    () => rotated(bitmap, 1800, 90), () => rotated(bitmap, 1800, 45), () => rotated(bitmap, 1800, -45)];
  for (const source of tries) {
    let found = [];
    try { found = await detector.detect(source()); } catch { continue; }
    const good = found.filter(plausible).sort((a, b) => RANK(a.format) - RANK(b.format));
    if (good.length) return [...new Set(good.map((b) => b.rawValue.trim()))];
  }
  return [];
}

function canvas(w, h) {
  const c = typeof OffscreenCanvas === "function" ? new OffscreenCanvas(w, h) : Object.assign(document.createElement("canvas"), { width: w, height: h });
  return [c, c.getContext("2d")];
}
function scaled(bitmap, max) {
  const k = Math.min(1, max / Math.max(bitmap.width, bitmap.height));
  const [c, g] = canvas(Math.round(bitmap.width * k), Math.round(bitmap.height * k));
  g.drawImage(bitmap, 0, 0, c.width, c.height);
  return c;
}
function rotated(bitmap, max, degrees) {
  const k = Math.min(1, max / Math.max(bitmap.width, bitmap.height));
  const w = bitmap.width * k, h = bitmap.height * k, a = (degrees * Math.PI) / 180;
  const cw = Math.round(Math.abs(w * Math.cos(a)) + Math.abs(h * Math.sin(a)));
  const ch = Math.round(Math.abs(w * Math.sin(a)) + Math.abs(h * Math.cos(a)));
  const [c, g] = canvas(cw, ch);
  g.fillStyle = "#fff"; g.fillRect(0, 0, cw, ch);
  g.translate(cw / 2, ch / 2); g.rotate(a);
  g.drawImage(bitmap, -w / 2, -h / 2, w, h);
  return c;
}
function tiles(bitmap) {
  // 2×2 grid of 60% crops, overlapping so a barcode on a seam is whole in one of them
  const tw = Math.round(bitmap.width * 0.6), th = Math.round(bitmap.height * 0.6);
  return [[0, 0], [1, 0], [0, 1], [1, 1]].map(([x, y]) => () => {
    const sx = x * (bitmap.width - tw), sy = y * (bitmap.height - th);
    const [c, g] = canvas(tw, th); // full resolution: these passes are for small barcodes
    g.drawImage(bitmap, sx, sy, tw, th, 0, 0, tw, th);
    return c;
  });
}

// ---------- one camera for the whole visit ----------
// Phones ask for camera permission each time a page *requests* the camera (iPhone Home Screen apps
// especially). So the camera is requested once and the same stream is reused by every scanner:
// after a result, when pairing, when reading a box, and when the app comes back to the front.
// It is only requested again if the system closed it (e.g. the phone locked) or it was released.

let shared = null;

async function cameraStream() {
  if (shared && shared.getVideoTracks().some((t) => t.readyState === "live")) return shared;
  shared = null;
  try {
    shared = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 }, height: { ideal: 1080 } },
    });
  } catch (err) {
    throw Object.assign(new Error(err?.message || "Camera unavailable"), { kind: err?.name === "NotAllowedError" ? "denied" : "camera" });
  }
  const track = shared.getVideoTracks()[0];
  if (track?.getCapabilities?.().focusMode?.includes("continuous")) {
    track.applyConstraints({ advanced: [{ focusMode: "continuous" }] }).catch(() => {});
  }
  return shared;
}

/** Turn the camera off for good (disconnecting, leaving): the next scan asks for it again. */
export function releaseCamera() {
  shared?.getTracks().forEach((t) => t.stop());
  shared = null;
}

export class Scanner {
  /** `aim`: the on-screen box; only what is inside it is read, so other barcodes in view are ignored.
      `hold`: after a read, wait this long before reading anything else (one beep per box, not a burst). */
  constructor(video, onCode, { aim = null, hold = 2000, onHold = null } = {}) {
    this.video = video;
    this.onCode = onCode;
    this.aim = aim;
    this.hold = hold;
    this.onHold = onHold;
    this.stream = null;
    this.detector = null;
    this.running = false;
    this.last = { code: "", at: 0 };
    this.holdUntil = 0;
    this.torchOn = false;
  }

  async start() {
    if (this.running) return;
    if (!navigator.mediaDevices?.getUserMedia) throw Object.assign(new Error("This browser can't use the camera."), { kind: "unsupported" });
    this.detector ??= await createDetector();
    this.stream = await cameraStream();
    if (this.video.srcObject !== this.stream) this.video.srcObject = this.stream;
    await this.video.play().catch(() => {});
    this.running = true;
    this.#loop();
  }

  /** Stop reading codes. The camera itself stays open for the next start (see cameraStream). */
  stop() {
    this.running = false;
    if (this.torchOn) this.toggleTorch();
  }

  /** Stop reading for `ms` (e.g. while a result is on screen). */
  pause(ms) { this.holdUntil = Math.max(this.holdUntil, performance.now() + ms); }

  get canTorch() {
    const track = this.stream?.getVideoTracks()[0];
    return Boolean(track?.getCapabilities?.().torch);
  }

  async toggleTorch() {
    const track = this.stream?.getVideoTracks()[0];
    if (!track) return false;
    this.torchOn = !this.torchOn;
    await track.applyConstraints({ advanced: [{ torch: this.torchOn }] }).catch(() => { this.torchOn = false; });
    return this.torchOn;
  }

  async #loop() {
    let pending = { code: "", seen: 0 };
    while (this.running) {
      const v = this.video;
      const now = performance.now();
      if (now >= this.holdUntil && v.readyState >= 2 && document.visibilityState === "visible") {
        try {
          const found = await this.detector.detect(this.#aimed(v));
          const best = found.filter(plausible).sort((a, b) => RANK(a.format) - RANK(b.format))[0];
          if (best) {
            const code = best.rawValue.trim();
            // The same code on two frames in a row: the box is being held there on purpose,
            // not swept past. Codes without a check digit get one more frame.
            pending = code === pending.code ? { code, seen: pending.seen + 1 } : { code, seen: 1 };
            if (pending.seen >= (selfChecking(code, best.format) ? 2 : 3)) {
              pending = { code: "", seen: 0 };
              this.#emit(code, best.format);
            }
          } else {
            pending = { code: "", seen: 0 };
          }
        } catch { /* a bad frame; keep going */ }
      }
      // next new camera frame, at most ~12 tries a second (battery)
      await Promise.all([
        new Promise((r) => (v.requestVideoFrameCallback && this.running ? v.requestVideoFrameCallback(() => r()) : r())),
        new Promise((r) => setTimeout(r, 80)),
      ]);
    }
  }

  #emit(code, format) {
    const now = performance.now();
    // The same box still in view after the hold must not fire again.
    if (code === this.last.code && now - this.last.at < 6000) {
      this.last.at = now;
      return;
    }
    this.last = { code, at: now };
    this.holdUntil = now + this.hold;
    this.onHold?.(this.hold);
    this.onCode(code, format);
  }

  /** The part of the camera picture behind the on-screen box (plus a margin), at full resolution. */
  #aimed(v) {
    const vw = v.videoWidth, vh = v.videoHeight;
    if (!vw || !vh || !this.aim) return v; // no box on screen: read the whole picture
    let sx = vw * 0.15, sy = vh * 0.25, sw = vw * 0.7, sh = vh * 0.5;
    const box = this.aim?.getBoundingClientRect?.(), view = v.getBoundingClientRect();
    if (box && box.width && view.width) {
      // the video is drawn with object-fit: cover
      const k = Math.max(view.width / vw, view.height / vh);
      const ox = (view.width - vw * k) / 2, oy = (view.height - vh * k) / 2;
      const padX = box.width * 0.12, padY = box.height * 0.25;
      sx = Math.max(0, (box.left - view.left - padX - ox) / k);
      sy = Math.max(0, (box.top - view.top - padY - oy) / k);
      sw = Math.min(vw - sx, (box.width + 2 * padX) / k);
      sh = Math.min(vh - sy, (box.height + 2 * padY) / k);
    }
    const cw = Math.round(sw), ch = Math.round(sh);
    if (cw < 40 || ch < 40) return v;
    this.crop ??= canvas(cw, ch);
    const [c, g] = this.crop;
    if (c.width !== cw || c.height !== ch) { c.width = cw; c.height = ch; }
    g.drawImage(v, sx, sy, sw, sh, 0, 0, cw, ch);
    return c;
  }
}
