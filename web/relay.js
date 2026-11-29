// Minimal Supabase Realtime (Phoenix v1) client for the PF pairing channel.
// Mirrors android/.../pairing/PairingProtocol.kt — keep the two in sync.

const TOPIC_PREFIX = "realtime:pf-pair-";

export class Relay extends EventTarget {
  constructor({ url, key, room }) {
    super();
    this.url = url.replace(/^http/, "ws").replace(/\/$/, "") + `/realtime/v1/websocket?apikey=${encodeURIComponent(key)}&vsn=1.0.0`;
    this.topic = TOPIC_PREFIX + room;
    this.ref = 1;
    this.backoff = 1000;
    this.ws = null;
    this.heartbeat = null;
    this.stopped = false;
    this.state = "connecting"; // connecting | online | offline
  }

  start() {
    this.stopped = false;
    this.#connect();
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible" && (!this.ws || this.ws.readyState > 1)) this.#connect();
    });
    window.addEventListener("online", () => this.#connect());
  }

  stop() {
    this.stopped = true;
    clearInterval(this.heartbeat);
    this.ws?.close();
  }

  send(event, payload) {
    if (this.ws?.readyState !== WebSocket.OPEN) return false;
    this.ws.send(JSON.stringify({
      topic: this.topic, event: "broadcast", ref: String(this.ref++),
      payload: { type: "broadcast", event, payload },
    }));
    return true;
  }

  #setState(state) {
    if (this.state === state) return;
    this.state = state;
    this.dispatchEvent(new CustomEvent("state", { detail: state }));
  }

  #connect() {
    if (this.stopped || (this.ws && this.ws.readyState <= 1)) return;
    this.#setState("connecting");
    const ws = new WebSocket(this.url);
    this.ws = ws;
    ws.onopen = () => {
      ws.send(JSON.stringify({
        topic: this.topic, event: "phx_join", ref: String(this.ref++),
        payload: { config: { broadcast: { self: false, ack: false }, presence: { key: "" }, private: false } },
      }));
      clearInterval(this.heartbeat);
      this.heartbeat = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ topic: "phoenix", event: "heartbeat", ref: String(this.ref++), payload: {} }));
      }, 25000);
    };
    ws.onmessage = (e) => {
      let msg;
      try { msg = JSON.parse(e.data); } catch { return; }
      if (msg.event === "phx_reply" && msg.topic === this.topic && msg.payload?.status === "ok") {
        this.backoff = 1000;
        this.#setState("online");
        this.dispatchEvent(new CustomEvent("joined"));
        return;
      }
      if (msg.event === "broadcast" && msg.topic === this.topic) {
        this.dispatchEvent(new CustomEvent("message", { detail: { event: msg.payload?.event, payload: msg.payload?.payload ?? {} } }));
      }
    };
    ws.onclose = () => {
      clearInterval(this.heartbeat);
      if (this.stopped) return;
      this.#setState("offline");
      setTimeout(() => this.#connect(), this.backoff);
      this.backoff = Math.min(this.backoff * 2, 20000);
    };
    ws.onerror = () => ws.close();
  }
}

export function newId() {
  const b = new Uint8Array(6);
  crypto.getRandomValues(b);
  return [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
}

/** Reads `#pair=<32 hex>` from a URL (or a pasted link). */
export function roomFromUrl(text) {
  const match = String(text || "").match(/[#&?]pair=([0-9a-f]{32})\b/i);
  return match ? match[1].toLowerCase() : null;
}
