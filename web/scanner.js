// Camera barcode scanning. Uses the browser's built-in BarcodeDetector when it exists
// (Chrome on Android) and the bundled zxing-wasm ponyfill everywhere else (iPhone).

const FORMATS = ["ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39", "code_93", "itf", "codabar", "qr_code", "data_matrix"];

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

export class Scanner {
  constructor(video, onCode) {
    this.video = video;
    this.onCode = onCode;
    this.stream = null;
    this.detector = null;
    this.running = false;
    this.last = { code: "", at: 0 };
    this.torchOn = false;
  }

  async start() {
    if (this.running) return;
    if (!navigator.mediaDevices?.getUserMedia) throw Object.assign(new Error("This browser can't use the camera."), { kind: "unsupported" });
    this.detector ??= await createDetector();
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
      });
    } catch (err) {
      throw Object.assign(new Error(err?.message || "Camera unavailable"), { kind: err?.name === "NotAllowedError" ? "denied" : "camera" });
    }
    this.video.srcObject = this.stream;
    await this.video.play().catch(() => {});
    this.running = true;
    this.#loop();
  }

  stop() {
    this.running = false;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.video.srcObject = null;
    this.torchOn = false;
  }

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
    while (this.running) {
      if (this.video.readyState >= 2 && document.visibilityState === "visible") {
        try {
          const found = await this.detector.detect(this.video);
          const best = found.find((b) => b.rawValue?.trim());
          if (best) {
            const code = best.rawValue.trim();
            const now = performance.now();
            // The same box held in view must not fire again and again.
            if (code !== this.last.code || now - this.last.at > 3000) {
              this.last = { code, at: now };
              this.onCode(code, best.format);
            } else {
              this.last.at = now;
            }
          }
        } catch { /* a bad frame; keep going */ }
      }
      await new Promise((r) => setTimeout(r, 140));
    }
  }
}
