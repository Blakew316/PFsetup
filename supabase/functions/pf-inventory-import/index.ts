// Imports master-file rows into the private pf_inventory table (it carries supplier costs).
// Called by the build tooling, not a person: the request carries "x-import-token", whose sha256 must match
// pf_secrets 'inventory_import'.
//   POST {rows: [...], batch}  1 to 2,000 rows, stamped with the import's batch id; rows an admin edited or deleted
//                              are left alone.
//   POST {prune: batch}        after every chunk of a batch arrived: remove the untouched master rows that batch
//                              didn't bring (renamed, merged or dropped products). Refused if the batch looks partial.
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
const BATCH = /^[A-Za-z0-9._-]{6,64}$/;

Deno.serve(async (req) => {
  if (req.method !== "POST") return Response.json({ error: "POST only" }, { status: 405 });
  const token = req.headers.get("x-import-token") ?? "";
  const { data: s } = await db.from("pf_secrets").select("hash").eq("name", "inventory_import").maybeSingle();
  const given = hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(token)));
  if (!s?.hash || token.length < 32 || given !== s.hash) {
    await new Promise((r) => setTimeout(r, 500));
    return Response.json({ error: "Not allowed" }, { status: 401 });
  }
  // deno-lint-ignore no-explicit-any
  let body: any;
  try { body = await req.json(); } catch { return Response.json({ error: "Send JSON" }, { status: 400 }); }
  if (body?.prune !== undefined) {
    const batch = String(body.prune);
    if (!BATCH.test(batch)) return Response.json({ error: "Bad batch id" }, { status: 400 });
    const { data, error } = await db.rpc("pf_inventory_prune", { p_batch: batch });
    return error ? Response.json({ error: error.message }, { status: 409 }) : Response.json(data);
  }
  const rows = Array.isArray(body?.rows) ? body.rows : [];
  if (!rows.length || rows.length > 2000) return Response.json({ error: "Send 1 to 2000 rows" }, { status: 400 });
  const batch = body?.batch === undefined || body?.batch === null ? null : String(body.batch);
  if (batch !== null && !BATCH.test(batch)) return Response.json({ error: "Bad batch id" }, { status: 400 });
  const { data, error } = await db.rpc("pf_inventory_import", { p_rows: rows, p_batch: batch });
  if (error) return Response.json({ error: error.message }, { status: 500 });
  return Response.json(data);
});
