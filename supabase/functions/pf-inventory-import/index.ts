// Imports master-file rows into the private pf_inventory table (it carries supplier costs).
// Called by the build tooling, not a person: the request carries "x-import-token", whose sha256 must match
// pf_secrets 'inventory_import'.
//   POST {rows: [...], batch}  1 to 2,000 rows, stamped with the import's batch id; rows an admin edited or deleted
//                              are left alone.
//   POST {prune: batch}        after every chunk of a batch arrived: remove the untouched master rows that batch
//                              didn't bring (renamed, merged or dropped products). Refused if the batch looks partial.
//   POST {export: pipeline, after}  up to 1,000 live rows another pipeline added (key order, after the given key; no
//                              costs), for the tooling to find which of them are copies of a master product.
//   POST {retire: [keys], pipeline}  soft-delete (deleted_at) up to 200 such copies, unedited rows of that pipeline only;
//                              the rows stay in the table and can be restored. Master rows are the prune's job, not this.
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
const BATCH = /^[A-Za-z0-9._-]{6,64}$/;
const PIPELINE = /^[a-z][a-z-]{1,20}$/;  // "claude-": the pipeline part of a batch id, not the master's "m"
const SHOWN = "key,brand,name,market,type,category,item_number,barcode,more_barcodes,store_skus,shots,demo_video," +
  "shelf_low,shelf_median,product_page,stores_selling,sources,import_batch,created_at";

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
  if (body?.export !== undefined) {
    const pipeline = String(body.export);
    if (!PIPELINE.test(pipeline)) return Response.json({ error: "Bad pipeline" }, { status: 400 });
    let q = db.from("pf_inventory").select(SHOWN).eq("import_pipeline", pipeline).is("deleted_at", null).order("key").limit(1000);
    if (body.after) q = q.gt("key", String(body.after));
    const { data, error } = await q;
    return error ? Response.json({ error: error.message }, { status: 500 }) : Response.json({ rows: data });
  }
  if (body?.retire !== undefined) {
    const keys = Array.isArray(body.retire) ? body.retire.map(String).filter((k: string) => /^[A-Za-z0-9_-]{6,64}$/.test(k)) : [];
    const pipeline = String(body.pipeline ?? "");
    if (!keys.length || keys.length > 200) return Response.json({ error: "Send 1 to 200 keys" }, { status: 400 });
    if (!PIPELINE.test(pipeline)) return Response.json({ error: "Bad pipeline" }, { status: 400 });
    const { data, error } = await db.from("pf_inventory").update({ deleted_at: new Date().toISOString() })
      .in("key", keys).eq("import_pipeline", pipeline).is("deleted_at", null).is("edited_at", null).select("key");
    return error ? Response.json({ error: error.message }, { status: 500 }) : Response.json({ retired: data?.length ?? 0 });
  }
  const rows = Array.isArray(body?.rows) ? body.rows : [];
  if (!rows.length || rows.length > 2000) return Response.json({ error: "Send 1 to 2000 rows" }, { status: 400 });
  const batch = body?.batch === undefined || body?.batch === null ? null : String(body.batch);
  if (batch !== null && !BATCH.test(batch)) return Response.json({ error: "Bad batch id" }, { status: 400 });
  const { data, error } = await db.rpc("pf_inventory_import", { p_rows: rows, p_batch: batch });
  if (error) return Response.json({ error: error.message }, { status: 500 });
  return Response.json(data);
});
