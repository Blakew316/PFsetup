// PF Fireworks: load the universal product catalogue into Supabase.
//
// POST (no body)  ->  reads the published products.json and replaces pf_products / pf_codes in one
// transaction (pf_replace_catalog). Every store's phone then looks scans up with rpc/pf_lookup.
// Safe to call by anyone holding the public key: it only ever reads our own published file, and it
// refuses to run again within 10 minutes of the last load.
//
// A barcode is only ever tied to one product:
//  - a UPC/EAN claimed by several entries (the same item in different pack sizes) goes to the one
//    with the best demo video;
//  - an item number claimed by more than one product, or too short / word-like to be specific, is
//    left out (the phone then falls back to reading the box);
//  - alternate names ("a") are names, never codes.

const CATALOG_URL = "https://blakew316.github.io/PFsetup/products.json";
const MIN_GAP_MS = 10 * 60 * 1000;

import { buildCatalog, type Item } from "./catalog.ts";

async function rpc(name: string, body: unknown) {
  const res = await fetch(`${Deno.env.get("SUPABASE_URL")}/rest/v1/rpc/${name}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      apikey: Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,
      Authorization: `Bearer ${Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")}`,
    },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${name}: ${res.status} ${(await res.text()).slice(0, 300)}`);
  return res.json();
}

const reply = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

Deno.serve(async (req) => {
  if (req.method !== "POST") return reply(405, { error: "POST only" });
  try {
    const info = await rpc("pf_catalog_info", {});
    if (info?.synced_at && Date.now() - Date.parse(info.synced_at) < MIN_GAP_MS) {
      return reply(429, { error: "Loaded less than 10 minutes ago", ...info });
    }
    const res = await fetch(CATALOG_URL, { headers: { "Cache-Control": "no-cache" } });
    if (!res.ok) return reply(502, { error: `products.json: ${res.status}` });
    const data = await res.json();
    const items: Item[] = Array.isArray(data?.products) ? data.products.filter((p: Item) => p && typeof p.n === "string") : [];
    if (items.length < 1000) return reply(502, { error: `products.json looks wrong (${items.length} products); nothing changed` });
    const { products, codes, upcShared, skuDropped } = buildCatalog(items);
    const done = await rpc("pf_replace_catalog", { p_products: products, p_codes: codes });
    return reply(200, { ...done, version: data.version ?? null, upc_shared: upcShared, item_numbers_left_out: skuDropped });
  } catch (e) {
    return reply(500, { error: String((e as Error).message ?? e) });
  }
});
