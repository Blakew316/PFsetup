// PF Fireworks admin: add stores, send activation codes, switch stores and TVs on or off.
//
// Callers are signed in with Supabase Auth (email + password) and must be listed in pf_admins; the
// request carries "Authorization: Bearer <access token>". POST JSON {action, ...}:
//   add_merchant {store, email, tv, brand} -> new store + a 6-digit code, emailed with that TV's install steps
//   new_code {merchant_id, tv, brand}      -> another code for an existing store (e.g. a second TV), emailed
//   list                                   -> stores with their TVs
//   set_merchant {merchant_id, disabled}  /  set_device {device_id, disabled}
// Without signing in: setup_status -> {setup_needed}; setup {email, password} with header x-pf-admin:
// <PF_ADMIN_KEY> creates the first admin account, and only while there is none.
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

const SITE = "https://blakew316.github.io/PFsetup/";
const LOGO = SITE + "icons/icon-512.png";
const TV_PAGE = SITE + "tv/";

/** Install steps for one kind of TV: [title, steps (HTML), button label, button link]. */
export const TV_TYPES: Record<string, { label: string; steps: string[]; button?: [string, string] }> = {
  google: {
    label: "Google TV, Sony or TCL Google TV",
    steps: [
      "On the TV, install the free <b>Downloader</b> app from the app store.",
      "Go to <b>Settings › System › About</b> and click <b>Android TV OS build</b> 7 times.",
      "Go to <b>Settings › Apps › Security &amp; restrictions › Unknown sources</b> and turn on <b>Downloader</b>.",
      `Open Downloader, type this address and choose <b>Install</b>:<br><span style="color:#e7b866;word-break:break-all">${DOWNLOADS}pf-fireworks-android-tv.apk</span>`,
    ],
  },
  firetv: {
    label: "Fire TV (Insignia, Toshiba, Fire TV Stick)",
    steps: [
      "On the TV, install the free <b>Downloader</b> app from the Amazon Appstore.",
      "Go to <b>Settings › My Fire TV › About</b> and click the device name 7 times.",
      "Go to <b>Settings › My Fire TV › Developer options › Install unknown apps</b> and turn on <b>Downloader</b>.",
      `Open Downloader, type this address and choose <b>Install</b>:<br><span style="color:#e7b866;word-break:break-all">${DOWNLOADS}pf-fireworks-android-tv.apk</span>`,
    ],
  },
  roku: {
    label: "Roku (Roku, TCL Roku TV, Insignia Roku TV)",
    steps: [
      "On the Roku remote press <b>Home ×3, Up ×2, Right, Left, Right, Left, Right</b>. Note the IP address shown, turn on the installer and set a password.",
      "On a computer on the same Wi-Fi, download the app with the button below.",
      "In the computer's browser open <b>http://</b><i>the TV's IP address</i>, sign in as <b>rokudev</b> with your password, choose <b>Upload</b>, pick the file, then <b>Install with zip</b>.",
    ],
    button: ["Download the Roku app", DOWNLOADS + "pf-fireworks-roku.zip"],
  },
  lg: {
    label: "LG",
    steps: [
      "On the TV, open the <b>Web Browser</b> app.",
      `Go to <b>blakew316.github.io/PFsetup/tv</b> and bookmark it (or set it as the home page).`,
    ],
    button: ["Open the TV app", TV_PAGE],
  },
  samsung: {
    label: "Samsung",
    steps: [
      "On the TV, open the <b>Internet</b> app.",
      `Go to <b>blakew316.github.io/PFsetup/tv</b> and add it to your bookmarks.`,
    ],
    button: ["Open the TV app", TV_PAGE],
  },
  browser: {
    label: "Another smart TV with a web browser",
    steps: [
      "On the TV, open its web browser.",
      `Go to <b>blakew316.github.io/PFsetup/tv</b> and bookmark it.`,
    ],
    button: ["Open the TV app", TV_PAGE],
  },
};

// Branded email in the apps' night-sky look: a fireworks header (email/hero.jpg) with the app icon,
// the icon's own near-black as the page colour, warm white text, gold for the code and the one action.
// Tables, inline styles and bgcolor attributes so it holds up in Gmail, Apple Mail and Outlook.
const FONT = `-apple-system,BlinkMacSystemFont,'SF Pro Text','Helvetica Neue',Helvetica,Arial,sans-serif`;
const HERO = SITE + "email/hero.jpg";
const BG = "#0b0c12", PANEL = "#14151d", TEXT = "#f5f1e8", MUTED = "#a8a297", FAINT = "#6f6a62", GOLD = "#e7b866", RULE = "#23242d";

function stepRow(n: number, title: string, body: string) {
  return `<tr><td style="padding:26px 0;border-top:1px solid ${RULE}">
    <div style="font-size:12px;font-weight:600;letter-spacing:2.4px;color:${GOLD}">STEP ${String(n).padStart(2, "0")}</div>
    <div style="font-size:19px;line-height:1.3;font-weight:600;color:${TEXT};margin:8px 0 8px">${title}</div>
    <div style="font-size:15px;line-height:1.6;color:${MUTED}">${body}</div>
  </td></tr>`;
}

export function emailHtml(store: string, code: string, until: string, tv: string) {
  const t = TV_TYPES[tv] ?? TV_TYPES.google;
  const digits = code.split("").map((d) => `<span style="display:inline-block;width:0.62em">${d}</span>`);
  const shown = digits.slice(0, 3).join("") + `<span style="display:inline-block;width:0.45em"></span>` + digits.slice(3).join("");
  const steps = `<ol style="margin:0;padding-left:20px">${t.steps.map((s) =>
      `<li style="margin:0 0 8px;padding-left:4px">${s.replace(/<b>/g, `<b style="color:${TEXT};font-weight:600">`)}</li>`).join("")}</ol>` +
    (t.button ? `<table role="presentation" cellpadding="0" cellspacing="0" style="margin-top:20px"><tr>
      <td bgcolor="${GOLD}" style="border-radius:999px;background:${GOLD}"><a href="${t.button[1]}" style="display:inline-block;padding:13px 26px;font-family:${FONT};font-size:15px;font-weight:600;color:#14110a;text-decoration:none">${t.button[0]}&nbsp;&rarr;</a></td>
    </tr></table>` : "");
  return `<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark"><meta name="supported-color-schemes" content="dark"></head>
<body bgcolor="${BG}" style="margin:0;padding:0;background:${BG};-webkit-text-size-adjust:100%">
<div style="display:none;max-height:0;overflow:hidden">Your activation code is ${code.slice(0, 3)} ${code.slice(3)}. Set up PF Fireworks on your TV in a few minutes.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="${BG}" style="background:${BG}"><tr><td align="center" style="padding:0 0 48px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;font-family:${FONT};color:${TEXT}">
  <tr><td><img src="${HERO}" width="600" alt="PF Fireworks" style="display:block;width:100%;max-width:600px;height:auto;border:0"></td></tr>
  <tr><td style="padding:8px 36px 0">
    <div style="font-size:30px;line-height:1.2;font-weight:700;letter-spacing:-0.3px;color:${TEXT}">Your store is ready for showtime.</div>
  </td></tr>
  <tr><td style="padding:32px 36px 34px">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="${PANEL}" style="background:${PANEL};border:1px solid #3a3223;border-radius:18px"><tr><td align="center" style="padding:28px 16px 26px">
      <div style="font-size:12px;font-weight:600;letter-spacing:2.4px;color:${GOLD}">ACTIVATION CODE</div>
      <div style="font-size:46px;line-height:1.15;font-weight:700;color:#f6dca6;margin:12px 0 10px;font-variant-numeric:tabular-nums">${shown}</div>
      <div style="font-size:13px;color:${FAINT}">Expires ${esc(until)}</div>
    </td></tr></table>
  </td></tr>
  <tr><td style="padding:0 36px">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
      ${stepRow(1, "Install PF Fireworks", steps)}
      ${stepRow(2, "Enter your code", "Open PF Fireworks on the TV and type the six digits with the remote.")}
      ${stepRow(3, "Pair a phone", "Point any phone's camera at the code on the TV and tap the link. Then scan a firework's barcode, and its demo plays on the big screen.")}
    </table>
  </td></tr>
  <tr><td style="padding:8px 36px 0">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-top:1px solid ${RULE}"><tr>
      <td width="40" style="padding-top:24px" valign="top"><img src="${LOGO}" width="28" height="28" alt="" style="display:block;border:0"></td>
      <td style="padding-top:24px;font-size:12px;line-height:1.6;color:${FAINT}">
        <span style="color:${MUTED};font-weight:600">PF Fireworks</span> &middot; Processor Freedom<br>
        Need it on another TV? Ask PF Fireworks for a new code. Didn't expect this email? Ignore it; the code does nothing on its own.
      </td></tr></table>
  </td></tr>
</table></td></tr></table></body></html>`;
}

/** Sends as "PF Fireworks <address from RESEND_FROM>", whatever name RESEND_FROM carries. */
function sender(from: string) {
  const addr = (from.match(/<([^>]+)>/)?.[1] ?? from).trim();
  return `PF Fireworks <${addr}>`;
}

async function emailCode(to: string, store: string, code: string, expires: string, tv: string) {
  const key = Deno.env.get("RESEND_API_KEY"), from = Deno.env.get("RESEND_FROM");
  if (!key || !from) return { emailed: false, email_error: "Email isn't set up yet (RESEND_API_KEY / RESEND_FROM)." };
  const until = new Date(expires).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  const t = TV_TYPES[tv] ?? TV_TYPES.google;
  const spaced = code.slice(0, 3) + " " + code.slice(3);
  const text = `PF Fireworks for ${store}\n\nYour activation code: ${spaced} (expires ${until})\n\n` +
    `1. Install PF Fireworks on your ${t.label}:\n` + t.steps.map((s, i) => `   ${i + 1}) ${s.replace(/<br>/g, " ").replace(/<[^>]+>/g, "").replace(/&amp;/g, "&")}`).join("\n") +
    (t.button ? `\n   ${t.button[0]}: ${t.button[1]}` : "") +
    `\n2. Open PF Fireworks on the TV and type the 6 digits with the remote.\n3. Point a phone's camera at the code on the TV, then scan a firework's barcode.`;
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from: sender(from), to: [to], subject: `Your PF Fireworks activation code: ${spaced}`,
      html: emailHtml(store, code, until, tv), text }),
  });
  if (res.ok) return { emailed: true };
  return { emailed: false, email_error: `Email failed (${res.status}): ${(await res.text()).slice(0, 200)}` };
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function adminCount() {
  const { count } = await db.from("pf_admins").select("user_id", { count: "exact", head: true });
  return count ?? 0;
}

/** Who is calling: "none" (no valid Supabase Auth access token), "user" (signed in, not an admin) or "admin". */
async function caller(req: Request): Promise<"none" | "user" | "admin"> {
  const auth = req.headers.get("authorization") ?? "";
  const jwt = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
  if (jwt.split(".").length !== 3) return "none";
  const { data, error } = await db.auth.getUser(jwt);
  if (error || !data?.user) return "none";
  const { data: row } = await db.from("pf_admins").select("user_id").eq("user_id", data.user.id).maybeSingle();
  return row ? "admin" : "user";
}

/** One-time set-up of the first admin account, authorised by PF_ADMIN_KEY, only while there is none. */
// deno-lint-ignore no-explicit-any
async function setUp(req: Request, b: any) {
  if (await adminCount() > 0) return reply(409, { error: "Already set up. Log in with your email and password." });
  if (!sameSecret(req.headers.get("x-pf-admin") ?? "", Deno.env.get("PF_ADMIN_KEY") ?? "")) {
    await sleep(800); // slow down guessing
    return reply(401, { error: "That admin key isn't right." });
  }
  const email = String(b.email ?? "").trim().toLowerCase(), password = String(b.password ?? "");
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return reply(400, { error: "That email address doesn't look right" });
  if (password.length < 10) return reply(400, { error: "Use a password of at least 10 characters." });
  let userId = "";
  const { data: created, error } = await db.auth.admin.createUser({ email, password, email_confirm: true });
  if (created?.user) userId = created.user.id;
  else {
    // The email may already have an account here (this project also runs other apps): its password proves it's yours.
    const res = await fetch(`${Deno.env.get("SUPABASE_URL")}/auth/v1/token?grant_type=password`, {
      method: "POST",
      headers: { apikey: Deno.env.get("SUPABASE_ANON_KEY")!, "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    const session = await res.json().catch(() => ({}));
    if (!res.ok || !session?.user?.id) {
      return reply(400, { error: /already/i.test(error?.message ?? "")
        ? "That email already has an account. Use its existing password."
        : (error?.message ?? "Couldn't create the account.") });
    }
    userId = session.user.id;
  }
  const { error: listError } = await db.from("pf_admins").insert({ user_id: userId });
  if (listError) return reply(500, { error: listError.message });
  return reply(200, { ok: true });
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return reply(405, { error: "POST only" });
  if (!Deno.env.get("PF_CODE_SECRET")) return reply(503, { error: "Admin isn't set up yet" });
  // deno-lint-ignore no-explicit-any
  let b: any;
  try { b = await req.json(); } catch { return reply(400, { error: "Send JSON" }); }

  if (b.action === "setup_status") return reply(200, { setup_needed: (await adminCount()) === 0 });
  if (b.action === "setup") return setUp(req, b);
  const who = await caller(req);
  if (who !== "admin") {
    await sleep(400);
    return who === "user"
      ? reply(403, { error: "This account isn't a PF Fireworks admin." })
      : reply(401, { error: "Please log in again." });
  }

  try {
    if (b.action === "add_merchant") {
      const store = String(b.store ?? "").trim().slice(0, 80), email = String(b.email ?? "").trim().toLowerCase();
      const tv = TV_TYPES[String(b.tv ?? "")] ? String(b.tv) : "";
      if (!tv) return reply(400, { error: "Choose the store's TV type" });
      const brand = String(b.brand ?? "").replace(/[^a-z0-9-]/g, "").slice(0, 40);
      if (!store) return reply(400, { error: "Store name is required" });
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return reply(400, { error: "That email address doesn't look right" });
      const { data: m, error } = await db.from("pf_merchants").insert({ store_name: store, email, tv_type: tv, tv_brand: brand }).select().single();
      if (error) return reply(400, { error: error.message });
      const c = await issueCode(m.id);
      return reply(200, { merchant: m, ...c, ...(await emailCode(email, store, c.code, c.expires_at, tv)) });
    }
    if (b.action === "new_code") {
      const { data: m } = await db.from("pf_merchants").select().eq("id", String(b.merchant_id ?? "")).maybeSingle();
      if (!m) return reply(404, { error: "No such store" });
      if (m.disabled) return reply(400, { error: "Switch the store on first" });
      const tv = TV_TYPES[String(b.tv ?? "")] ? String(b.tv) : (m.tv_type || "google");
      const brand = String(b.brand ?? "").replace(/[^a-z0-9-]/g, "").slice(0, 40);
      if (tv !== m.tv_type || (brand && brand !== m.tv_brand)) await db.from("pf_merchants").update({ tv_type: tv, ...(brand ? { tv_brand: brand } : {}) }).eq("id", m.id);
      const c = await issueCode(m.id);
      return reply(200, { merchant: m, ...c, ...(await emailCode(m.email, m.store_name, c.code, c.expires_at, tv)) });
    }
    if (b.action === "list") {
      const { data, error } = await db.from("pf_merchants")
        .select("id, store_name, email, tv_type, tv_brand, disabled, created_at, pf_devices(id, platform, label, disabled, activated_at, last_seen)")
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
