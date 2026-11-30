// PF Fireworks: is this TV still allowed? Called by the TV apps at start-up and every few hours.
// POST {token}  ->  200 {active: true, store} | 401 {active: false}
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type, apikey, authorization", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json" } });
const sha256 = async (s: string) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))]
  .map((x) => x.toString(16).padStart(2, "0")).join("");

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return reply(405, { error: "POST only" });
  let token = "";
  try { token = String((await req.json()).token ?? ""); } catch { /* empty */ }
  if (!/^[0-9a-f]{64}$/.test(token)) return reply(401, { active: false });
  const { data: device } = await db.from("pf_devices").select("id, disabled, merchant_id, pf_merchants(store_name, disabled)")
    .eq("token_hash", await sha256(token)).maybeSingle();
  // deno-lint-ignore no-explicit-any
  const merchant = (device as any)?.pf_merchants;
  if (!device || device.disabled || !merchant || merchant.disabled) return reply(401, { active: false });
  await db.from("pf_devices").update({ last_seen: new Date().toISOString() }).eq("id", device.id);
  return reply(200, { active: true, store: merchant.store_name });
});
