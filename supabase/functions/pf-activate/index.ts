// PF Fireworks: activate a TV with a merchant's 6-digit code.
//
// POST {code, platform, label}  ->  200 {token, store} | 400 {error} | 429 {error}
// A code works once, expires after 7 days, and only for a store that is switched on. Wrong guesses are
// limited per address (10 an hour) and overall (300 per 10 minutes), so a 6-digit code can't be guessed.
// Codes are compared as an HMAC keyed with PF_CODE_SECRET; the device gets a random token (stored hashed).
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type, apikey, authorization", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json" } });

const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
export async function codeHash(code: string, secret: string) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(code)));
}
const sha256 = async (s: string) => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));

async function tooManyTries(ip: string) {
  const hourAgo = new Date(Date.now() - 3600_000).toISOString();
  const tenMinAgo = new Date(Date.now() - 600_000).toISOString();
  const mine = await db.from("pf_activation_attempts").select("id", { count: "exact", head: true }).eq("ip", ip).gte("at", hourAgo);
  const all = await db.from("pf_activation_attempts").select("id", { count: "exact", head: true }).gte("at", tenMinAgo);
  return (mine.count ?? 0) >= 10 || (all.count ?? 0) >= 300;
}

async function wrong(ip: string, message: string) {
  await db.from("pf_activation_attempts").insert({ ip });
  if (Math.random() < 0.05) await db.from("pf_activation_attempts").delete().lt("at", new Date(Date.now() - 86_400_000).toISOString());
  return reply(400, { error: message });
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return reply(405, { error: "POST only" });
  const secret = Deno.env.get("PF_CODE_SECRET");
  if (!secret) return reply(503, { error: "Activation isn't set up yet" });
  const ip = (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim().slice(0, 64) || "unknown";
  if (await tooManyTries(ip)) return reply(429, { error: "Too many tries. Wait an hour, or ask for a new code." });

  let body: { code?: unknown; platform?: unknown; label?: unknown };
  try { body = await req.json(); } catch { return reply(400, { error: "Send the code as JSON" }); }
  const code = String(body.code ?? "").replace(/\D/g, "");
  if (!/^\d{6}$/.test(code)) return wrong(ip, "The code is 6 digits.");

  const hash = await codeHash(code, secret);
  // Claim the code in one step: unused, not expired. A second TV racing for it gets nothing.
  const { data: claimed } = await db.from("pf_activation_codes")
    .update({ used_at: new Date().toISOString() })
    .eq("code_hash", hash).is("used_at", null).gt("expires_at", new Date().toISOString())
    .select("merchant_id").maybeSingle();
  if (!claimed) return wrong(ip, "That code isn't valid. Check the email, or ask for a new code.");

  const { data: merchant } = await db.from("pf_merchants").select("id, store_name, disabled").eq("id", claimed.merchant_id).maybeSingle();
  if (!merchant || merchant.disabled) return wrong(ip, "This store isn't active. Contact PF Fireworks.");

  const token = hex(crypto.getRandomValues(new Uint8Array(32)).buffer);
  const { error } = await db.from("pf_devices").insert({
    merchant_id: merchant.id, token_hash: await sha256(token),
    platform: String(body.platform ?? "").slice(0, 20), label: String(body.label ?? "").slice(0, 60),
  });
  if (error) return reply(500, { error: "Couldn't activate. Try again." });
  return reply(200, { token, store: merchant.store_name });
});
