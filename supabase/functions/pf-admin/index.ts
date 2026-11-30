// PF Fireworks admin: add stores, send activation codes, switch stores and TVs on or off.
//
// Every request needs the header x-pf-admin: <PF_ADMIN_KEY>. POST JSON {action, ...}:
//   add_merchant {store, email}        -> new store + a 6-digit code, emailed to the store
//   new_code {merchant_id}             -> another code for an existing store (e.g. a second TV), emailed
//   list                               -> stores with their TVs
//   set_merchant {merchant_id, disabled}  /  set_device {device_id, disabled}
// Codes work once and expire after 7 days. Email goes through Resend (RESEND_API_KEY, RESEND_FROM);
// if email isn't set up the code is still returned so it can be passed on by hand.
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const CORS = { "Access-Control-Allow-Origin": "https://blakew316.github.io", "Access-Control-Allow-Headers": "content-type, x-pf-admin, apikey, authorization", "Access-Control-Allow-Methods": "POST, OPTIONS", "Vary": "Origin" };
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json" } });
const CODE_DAYS = 7;
const DOWNLOADS = "https://blakew316.github.io/PFsetup/downloads/";

const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
async function codeHash(code: string, secret: string) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(code)));
}

function sameSecret(a: string, b: string) {
  const x = new TextEncoder().encode(a), y = new TextEncoder().encode(b);
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return diff === 0;
}

/** A uniformly random 6-digit code (rejection sampling, no modulo bias). */
function sixDigits() {
  const buf = new Uint32Array(1);
  for (;;) {
    crypto.getRandomValues(buf);
    if (buf[0] < 4_294_000_000) return String(buf[0] % 1_000_000).padStart(6, "0");
  }
}

async function issueCode(merchantId: string) {
  const secret = Deno.env.get("PF_CODE_SECRET")!;
  const expires = new Date(Date.now() + CODE_DAYS * 86_400_000).toISOString();
  for (let tries = 0; tries < 5; tries++) {
    const code = sixDigits();
    const { error } = await db.from("pf_activation_codes").insert({ code_hash: await codeHash(code, secret), merchant_id: merchantId, expires_at: expires });
    if (!error) return { code, expires_at: expires };
  }
  throw new Error("Couldn't make a unique code");
}

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));

async function emailCode(to: string, store: string, code: string, expires: string) {
  const key = Deno.env.get("RESEND_API_KEY"), from = Deno.env.get("RESEND_FROM");
  if (!key || !from) return { emailed: false, email_error: "Email isn't set up yet (RESEND_API_KEY / RESEND_FROM)." };
  const until = new Date(expires).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" });
  const spaced = code.slice(0, 3) + " " + code.slice(3);
  const html = `<div style="font-family:Arial,sans-serif;max-width:560px;color:#1d1c1a">
  <h2 style="margin:0 0 8px">PF Fireworks for ${esc(store)}</h2>
  <p>Your activation code for one TV:</p>
  <p style="font-size:36px;letter-spacing:6px;font-weight:bold;margin:8px 0">${spaced}</p>
  <p style="color:#5f5b55">It works once and expires on ${until}. Need it on more TVs? Ask us for another code.</p>
  <h3>1. Install the app on the TV</h3>
  <ul>
    <li><b>Google TV, Sony, TCL Google TV, Fire TV:</b> install the <b>Downloader</b> app, allow it to install apps, then open
      <br><a href="${DOWNLOADS}pf-fireworks-android-tv.apk">${DOWNLOADS}pf-fireworks-android-tv.apk</a></li>
    <li><b>Roku:</b> <a href="${DOWNLOADS}pf-fireworks-roku.zip">${DOWNLOADS}pf-fireworks-roku.zip</a></li>
    <li><b>LG:</b> <a href="${DOWNLOADS}pf-fireworks-lg.ipk">${DOWNLOADS}pf-fireworks-lg.ipk</a></li>
    <li><b>Samsung, or any TV with a web browser:</b> <a href="https://blakew316.github.io/PFsetup/tv/">blakew316.github.io/PFsetup/tv</a></li>
  </ul>
  <h3>2. Enter the code</h3>
  <p>Open PF Fireworks on the TV and type the 6 digits with the remote.</p>
  <h3>3. Connect a phone</h3>
  <p>Scan the code on the TV with any phone's camera. Then scan a firework's barcode and its demo plays on the TV.</p>
  <p style="color:#5f5b55;font-size:13px">Didn't expect this email? Ignore it; the code does nothing on its own.</p>
</div>`;
  const text = `PF Fireworks for ${store}\n\nActivation code: ${spaced} (works once, expires ${until})\n\n` +
    `Install the app: ${DOWNLOADS} (Android/Fire TV .apk, Roku .zip, LG .ipk) or open https://blakew316.github.io/PFsetup/tv/ in the TV's browser.\n` +
    `Open PF Fireworks on the TV, type the code with the remote, then scan the code on the TV with a phone.`;
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from, to: [to], subject: `Your PF Fireworks activation code: ${spaced}`, html, text }),
  });
  if (res.ok) return { emailed: true };
  return { emailed: false, email_error: `Email failed (${res.status}): ${(await res.text()).slice(0, 200)}` };
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return reply(405, { error: "POST only" });
  const adminKey = Deno.env.get("PF_ADMIN_KEY");
  if (!adminKey || !Deno.env.get("PF_CODE_SECRET")) return reply(503, { error: "Admin isn't set up yet" });
  if (!sameSecret(req.headers.get("x-pf-admin") ?? "", adminKey)) {
    await new Promise((r) => setTimeout(r, 800)); // slow down guessing
    return reply(401, { error: "Wrong admin key" });
  }
  // deno-lint-ignore no-explicit-any
  let b: any;
  try { b = await req.json(); } catch { return reply(400, { error: "Send JSON" }); }

  try {
    if (b.action === "add_merchant") {
      const store = String(b.store ?? "").trim().slice(0, 80), email = String(b.email ?? "").trim().toLowerCase();
      if (!store) return reply(400, { error: "Store name is required" });
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return reply(400, { error: "That email address doesn't look right" });
      const { data: m, error } = await db.from("pf_merchants").insert({ store_name: store, email }).select().single();
      if (error) return reply(400, { error: error.message });
      const c = await issueCode(m.id);
      return reply(200, { merchant: m, ...c, ...(await emailCode(email, store, c.code, c.expires_at)) });
    }
    if (b.action === "new_code") {
      const { data: m } = await db.from("pf_merchants").select().eq("id", String(b.merchant_id ?? "")).maybeSingle();
      if (!m) return reply(404, { error: "No such store" });
      if (m.disabled) return reply(400, { error: "Switch the store on first" });
      const c = await issueCode(m.id);
      return reply(200, { merchant: m, ...c, ...(await emailCode(m.email, m.store_name, c.code, c.expires_at)) });
    }
    if (b.action === "list") {
      const { data, error } = await db.from("pf_merchants")
        .select("id, store_name, email, disabled, created_at, pf_devices(id, platform, label, disabled, activated_at, last_seen)")
        .order("created_at", { ascending: false });
      if (error) return reply(500, { error: error.message });
      return reply(200, { merchants: data, email_ready: Boolean(Deno.env.get("RESEND_API_KEY") && Deno.env.get("RESEND_FROM")) });
    }
    if (b.action === "set_merchant") {
      const { error } = await db.from("pf_merchants").update({ disabled: Boolean(b.disabled) }).eq("id", String(b.merchant_id ?? ""));
      if (!b.disabled || error) return reply(error ? 400 : 200, error ? { error: error.message } : { ok: true });
      // switching a store off also cancels its unused codes
      await db.from("pf_activation_codes").update({ used_at: new Date().toISOString() }).eq("merchant_id", String(b.merchant_id)).is("used_at", null);
      return reply(200, { ok: true });
    }
    if (b.action === "set_device") {
      const { error } = await db.from("pf_devices").update({ disabled: Boolean(b.disabled) }).eq("id", String(b.device_id ?? ""));
      return reply(error ? 400 : 200, error ? { error: error.message } : { ok: true });
    }
    return reply(400, { error: "Unknown action" });
  } catch (e) {
    return reply(500, { error: String((e as Error).message ?? e) });
  }
});
