// PF Fireworks admin: add stores, send activation codes, switch stores and TVs on or off.
//
// Callers are signed in with Supabase Auth (email + password) and must be listed in pf_admins; the
// request carries "Authorization: Bearer <access token>". POST JSON {action, ...}:
//   add_merchant {store, email, tv, brand} -> new store + a 6-digit code, emailed with that TV's install steps
//   new_code {merchant_id, tv, brand}      -> another code for an existing store (e.g. a second TV), emailed
//   list                                   -> stores with their TVs
//   edit_merchant {merchant_id, store, email, tv, brand} -> change a store's name, email or TV
//   set_merchant {merchant_id | merchant_ids, disabled}  /  set_device {device_id, disabled}
//   delete_merchants {ids}                 -> remove stores; their TVs and codes go with them
//   inventory_stats; inventory_list {q, market, type, has, sort, dir, per, page, export?}; inventory_get {id};
//   inventory_save {id?, item}; inventory_delete {ids}; inventory_restore {ids}
//   (the private product inventory, pf_inventory; deleting hides an item and Undo brings it back)
// Admin accounts are created in the Supabase dashboard (Authentication) and given access by adding
// their user id to the pf_admins table; this function never creates accounts.
// Codes work once and expire after 7 days. Email goes through Resend (RESEND_API_KEY, RESEND_FROM);
// if email isn't set up the code is still returned so it can be passed on by hand.
import { createClient } from "npm:@supabase/supabase-js@2.45.4";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const CORS = { "Access-Control-Allow-Origin": "https://blakew316.github.io", "Access-Control-Allow-Headers": "content-type, apikey, authorization", "Access-Control-Allow-Methods": "POST, OPTIONS", "Vary": "Origin",
  // Browsers keep the permission this long (Chrome caps it at 2 hours); without it they ask again after 5 seconds,
  // an extra round trip in front of nearly every search.
  "Access-Control-Max-Age": "86400" };
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json" } });
const CODE_DAYS = 7;
const DOWNLOADS = "https://blakew316.github.io/PFsetup/downloads/";
// The Downloader app's short code for the Android TV / Fire TV app, so the email never shows the file's address.
// 000000 is a placeholder (aftv.news: "code does not exist", so it can't lead to anyone else's download): set the
// real code as the PF_DOWNLOADER_CODE secret, or here, once it is registered.
const DOWNLOADER_CODE = (Deno.env.get("PF_DOWNLOADER_CODE") ?? "").replace(/\D/g, "").slice(0, 8) || "000000";
const CODE_CHIP = `<b style="display:inline-block;padding:0 8px;border:1px solid #3a3223;border-radius:7px;color:#e7b866;` +
  `font-weight:600;letter-spacing:1.5px;font-variant-numeric:tabular-nums">${DOWNLOADER_CODE}</b>`;

const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
async function codeHash(code: string, secret: string) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(code)));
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
      `Open Downloader, type the Downloader code ${CODE_CHIP}, choose <b>Go</b>, then <b>Install</b>.`,
    ],
  },
  firetv: {
    label: "Fire TV (Insignia, Toshiba, Fire TV Stick)",
    steps: [
      "On the TV, install the free <b>Downloader</b> app from the Amazon Appstore.",
      "Go to <b>Settings › My Fire TV › About</b> and click the device name 7 times.",
      "Go to <b>Settings › My Fire TV › Developer options › Install unknown apps</b> and turn on <b>Downloader</b>.",
      `Open Downloader, type the Downloader code ${CODE_CHIP}, choose <b>Go</b>, then <b>Install</b>.`,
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
      ${stepRow(2, "Enter your code", "Open PF Fireworks on the TV and type your activation code with the remote.")}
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
    `\n2. Open PF Fireworks on the TV and type your activation code (${spaced}) with the remote.\n3. Point a phone's camera at the code on the TV, then scan a firework's barcode.`;
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from: sender(from), to: [to], subject: `Your PF Fireworks activation code: ${spaced}`,
      html: emailHtml(store, code, until, tv), text }),
  });
  if (res.ok) return { emailed: true };
  return { emailed: false, email_error: `Email failed (${res.status}): ${(await res.text()).slice(0, 200)}` };
}

// ---- inventory: every product of the master file (private; carries supplier costs)
const INV_TEXT = ["brand", "name", "market", "type", "category", "item_number", "barcode", "more_barcodes", "store_skus",
  "duration", "effects", "case_pack", "terms", "price_list", "all_quotes", "wholesale_seller", "demo_video", "more_videos",
  "possible_video", "product_page", "image", "prices_by_store", "sources", "description"];
const INV_INT = ["shots", "units_per_case", "stores_selling"];
const INV_MONEY = ["your_cost_case", "wholesale_case", "shelf_low", "shelf_median", "shelf_high"];
const INV_LINKS = ["demo_video", "possible_video", "product_page", "image"];
const INV_LIST = "id, brand, name, market, type, item_number, barcode, shots, units_per_case, your_cost_case, shelf_median, " +
  "demo_video, image, stores_selling, origin, edited_at, updated_at";
const INV_EXPORT = "brand, name, market, type, category, item_number, barcode, more_barcodes, store_skus, shots, duration, effects, " +
  "case_pack, units_per_case, your_cost_case, terms, price_list, wholesale_case, wholesale_seller, shelf_low, shelf_median, " +
  "shelf_high, demo_video, more_videos, product_page, image, stores_selling, description, origin, edited_at";
// List orders. Each one reads an index (see the pf_inventory migration); id breaks ties so pages never overlap.
// A descending order on a column that is never empty puts nulls first: that is the index read backwards.
// brand_sort / name_sort are generated columns: brandless items and blank names sort last.
const INV_SORT: Record<string, { cols: string[]; nullable: boolean; asc: boolean }> = {
  brand: { cols: ["brand_sort", "name_sort"], nullable: true, asc: true },
  name: { cols: ["name_sort"], nullable: true, asc: true },
  recent: { cols: ["updated_at"], nullable: false, asc: false },
  price: { cols: ["shelf_median"], nullable: true, asc: false },
  cost: { cols: ["your_cost_case"], nullable: true, asc: false },
};
const INV_PER = [25, 50, 100];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** An item from the editor, cleaned: known fields only, numbers parsed, links must be web addresses. */
// deno-lint-ignore no-explicit-any
function inventoryItem(raw: any): Record<string, unknown> | string {
  const item: Record<string, unknown> = {};
  for (const k of INV_TEXT) {
    if (raw?.[k] === undefined) continue;
    const v = String(raw[k] ?? "").trim().slice(0, k === "description" ? 2000 : 600);
    if (INV_LINKS.includes(k) && v && !/^https?:\/\//i.test(v)) return `${k.replace("_", " ")} must be a web address`;
    item[k] = v;
  }
  for (const k of INV_INT) {
    if (raw?.[k] === undefined) continue;
    const v = String(raw[k] ?? "").trim();
    if (v && !/^\d{1,5}$/.test(v)) return `${k.replace(/_/g, " ")} must be a whole number`;
    item[k] = v ? Number(v) : null;
  }
  for (const k of INV_MONEY) {
    if (raw?.[k] === undefined) continue;
    const v = String(raw[k] ?? "").replace(/[$,\s]/g, "");
    if (v && !/^\d{1,6}(\.\d{1,2})?$/.test(v)) return `${k.replace(/_/g, " ")} must be a price like 12.99`;
    item[k] = v ? Number(v) : null;
  }
  if ("name" in item && !item.name) return "The item needs a name";
  return item;
}

// deno-lint-ignore no-explicit-any
async function inventory(b: any): Promise<Response | null> {
  if (b.action === "inventory_stats") {
    const { data, error } = await db.rpc("pf_inventory_stats");
    return error ? reply(500, { error: error.message }) : reply(200, data);
  }
  if (b.action === "inventory_list") {
    // export: the same list, 1,000 rows at a time with every column worth a spreadsheet, at most 20 pages.
    const exporting = b.export === true;
    const per = exporting ? 1000 : INV_PER.includes(Number(b.per)) ? Number(b.per) : 50;
    const page = Math.max(0, Math.min(exporting ? 19 : 5000, Math.floor(Number(b.page)) || 0));
    // "estimated": an exact count for short lists, the planner's estimate for long ones (a full count is slow here).
    let q = db.from("pf_inventory").select(exporting ? INV_EXPORT : INV_LIST, { count: "estimated" }).is("deleted_at", null);
    // Every word typed must appear somewhere in the product: maker, name, type, item number, store SKUs or
    // barcodes (search_text, see the pf_inventory_search_text migration). Words are cut to letters and digits,
    // as search_text is, so "Space-Ranger", "space  ranger" and "SPACE RANGER" all search the same.
    // Without words, the list reads the sort indexes directly.
    const words = [...new Set(String(b.q ?? "").slice(0, 80).toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean))].slice(0, 8);
    const sort = INV_SORT[String(b.sort)] ?? INV_SORT.name;
    const asc = b.dir === "asc" ? true : b.dir === "desc" ? false : sort.asc;
    const sortKey = Object.keys(INV_SORT).find((k) => INV_SORT[k] === sort);
    if (words.length) {
      // A search: pf_inventory_find ranks the matches as a person expects while typing (names starting with
      // what was typed first, A to Z; see the pf_inventory_ranked_search migration).
      // p_cols: the database builds only these columns (whole rows were ten times the size).
      const cols = (exporting ? INV_EXPORT : INV_LIST).split(",").map((c) => c.trim());
      const { data, error } = await db.rpc("pf_inventory_find", {
        p_words: words, p_market: String(b.market ?? ""), p_type: String(b.type ?? ""), p_has: String(b.has ?? ""),
        p_sort: sortKey, p_asc: asc, p_limit: per, p_offset: page * per, p_cols: cols,
      });
      if (error) return reply(500, { error: error.message });
      // deno-lint-ignore no-explicit-any
      const items = (data?.items ?? []).map((r: any) => Object.fromEntries(cols.map((c) => [c, r[c] ?? null])));
      return reply(200, { items, total: Number(data?.total) || 0, page, per, sort: sortKey, dir: asc ? "asc" : "desc" });
    }
    if (b.market) q = q.eq("market", String(b.market));
    if (b.type) q = q.eq("type", String(b.type));
    const has = String(b.has ?? "");
    if (has === "video") q = q.neq("demo_video", "");
    if (has === "no_video") q = q.eq("demo_video", "");
    if (has === "barcode") q = q.neq("barcode", "");
    if (has === "no_barcode") q = q.eq("barcode", "");
    if (has === "cost") q = q.not("your_cost_case", "is", null);
    if (has === "no_cost") q = q.is("your_cost_case", null);
    if (has === "price") q = q.not("shelf_median", "is", null);
    if (has === "no_price") q = q.is("shelf_median", null);
    if (has === "edited") q = q.not("edited_at", "is", null);
    if (has === "added") q = q.eq("origin", "admin").not("edited_at", "is", null);
    for (const col of [...sort.cols, "id"]) {
      q = q.order(col, { ascending: asc, nullsFirst: sort.nullable && col !== "id" ? false : !asc });
    }
    const { data, error, count } = await q.range(page * per, page * per + per - 1);
    if (error) return reply(500, { error: error.message });
    return reply(200, { items: data, total: count ?? 0, page, per, sort: sortKey, dir: asc ? "asc" : "desc" });
  }
  if (b.action === "inventory_get") {
    if (!UUID.test(String(b.id ?? ""))) return reply(404, { error: "No such item" });
    const { data, error } = await db.from("pf_inventory").select("*").eq("id", String(b.id)).is("deleted_at", null).maybeSingle();
    if (error) return reply(500, { error: error.message });
    return data ? reply(200, { item: data }) : reply(404, { error: "No such item" });
  }
  if (b.action === "inventory_save") {
    const item = inventoryItem(b.item);
    if (typeof item === "string") return reply(400, { error: item });
    const now = new Date().toISOString();
    if (b.id) {
      if (!UUID.test(String(b.id))) return reply(404, { error: "No such item" });
      const { data, error } = await db.from("pf_inventory").update({ ...item, edited_at: now, updated_at: now })
        .eq("id", String(b.id)).is("deleted_at", null).select().maybeSingle();
      if (error) return reply(400, { error: error.message });
      return data ? reply(200, { item: data }) : reply(404, { error: "No such item" });
    }
    if (!item.name) return reply(400, { error: "The item needs a name" });
    const { data, error } = await db.from("pf_inventory").insert({ ...item, origin: "admin", edited_at: now }).select().single();
    return error ? reply(400, { error: error.message }) : reply(200, { item: data });
  }
  if (b.action === "inventory_delete" || b.action === "inventory_restore") {
    // Deleting hides the item (the master import never brings it back); restoring is the Undo.
    const ids = [...new Set((Array.isArray(b.ids) ? b.ids : [b.id]).map((x: unknown) => String(x ?? "")))].filter((x) => UUID.test(x));
    if (!ids.length) return reply(400, { error: "Pick at least one item" });
    if (ids.length > 100) return reply(400, { error: "At most 100 items at a time" });
    const now = new Date().toISOString();
    const del = b.action === "inventory_delete";
    let q = db.from("pf_inventory").update(del ? { deleted_at: now, updated_at: now } : { deleted_at: null, updated_at: now }).in("id", ids);
    q = del ? q.is("deleted_at", null) : q.not("deleted_at", "is", null);
    const { data, error } = await q.select("id");
    return error ? reply(400, { error: error.message }) : reply(200, { ok: true, count: data?.length ?? 0 });
  }
  return null;
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

// Tokens already checked as an admin's, kept for a minute: every keystroke of an inventory search is a
// request, and checking the token (Auth) and the admin list each time added two round trips to each one.
// A minute is how long a removed admin or a signed-out token can still be served by this instance.
const ADMIN_TTL = 60_000;
const adminTokens = new Map<string, number>(); // access token -> checked until (ms)

/** Who is calling: "none" (no valid Supabase Auth access token), "user" (signed in, not an admin) or "admin". */
async function caller(req: Request): Promise<"none" | "user" | "admin"> {
  const auth = req.headers.get("authorization") ?? "";
  const jwt = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
  if (jwt.split(".").length !== 3) return "none";
  const now = Date.now();
  if ((adminTokens.get(jwt) ?? 0) > now) return "admin";
  const { data, error } = await db.auth.getUser(jwt);
  if (error || !data?.user) return "none";
  const { data: row } = await db.from("pf_admins").select("user_id").eq("user_id", data.user.id).maybeSingle();
  if (!row) return "user";
  if (adminTokens.size > 200) for (const [k, until] of adminTokens) if (until <= now) adminTokens.delete(k);
  if (adminTokens.size > 200) adminTokens.clear();
  let exp = Infinity;
  try { exp = Number(JSON.parse(atob(jwt.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))).exp) * 1000 || Infinity; } catch { /* checked above */ }
  adminTokens.set(jwt, Math.min(now + ADMIN_TTL, exp));
  return "admin";
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  if (req.method !== "POST") return reply(405, { error: "POST only" });
  if (!Deno.env.get("PF_CODE_SECRET")) return reply(503, { error: "Admin isn't set up yet" });
  // deno-lint-ignore no-explicit-any
  let b: any;
  try { b = await req.json(); } catch { return reply(400, { error: "Send JSON" }); }

  const who = await caller(req);
  if (who !== "admin") {
    await sleep(400);
    return who === "user"
      ? reply(403, { error: "This account isn't a PF Fireworks admin." })
      : reply(401, { error: "Please log in again." });
  }

  try {
    if (String(b.action ?? "").startsWith("inventory_")) {
      const res = await inventory(b);
      if (res) return res;
    }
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
    if (b.action === "edit_merchant") {
      const id = String(b.merchant_id ?? "");
      if (!UUID.test(id)) return reply(404, { error: "No such store" });
      const store = String(b.store ?? "").trim().slice(0, 80), email = String(b.email ?? "").trim().toLowerCase();
      const tv = TV_TYPES[String(b.tv ?? "")] ? String(b.tv) : "";
      const brand = String(b.brand ?? "").replace(/[^a-z0-9-]/g, "").slice(0, 40);
      if (!store) return reply(400, { error: "Store name is required" });
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return reply(400, { error: "That email address doesn't look right" });
      if (!tv) return reply(400, { error: "Choose the store's TV type" });
      const { data, error } = await db.from("pf_merchants").update({ store_name: store, email, tv_type: tv, tv_brand: brand })
        .eq("id", id).select().maybeSingle();
      if (error) return reply(400, { error: error.message });
      return data ? reply(200, { merchant: data }) : reply(404, { error: "No such store" });
    }
    if (b.action === "set_merchant") {
      // one store (merchant_id) or several (merchant_ids, from the bulk selection)
      const ids = [...new Set((Array.isArray(b.merchant_ids) ? b.merchant_ids : [b.merchant_id]).map((x: unknown) => String(x ?? "")))]
        .filter((x) => UUID.test(x));
      if (!ids.length) return reply(400, { error: "Pick at least one store" });
      if (ids.length > 100) return reply(400, { error: "At most 100 stores at a time" });
      const { error } = await db.from("pf_merchants").update({ disabled: Boolean(b.disabled) }).in("id", ids);
      if (!b.disabled || error) return reply(error ? 400 : 200, error ? { error: error.message } : { ok: true });
      // switching a store off also cancels its unused codes
      await db.from("pf_activation_codes").update({ used_at: new Date().toISOString() }).in("merchant_id", ids).is("used_at", null);
      return reply(200, { ok: true });
    }
    if (b.action === "delete_merchants") {
      // Permanent: the stores' TVs and codes are deleted with them (foreign keys cascade), so those TVs stop working.
      const ids = [...new Set((Array.isArray(b.ids) ? b.ids : [b.id]).map((x: unknown) => String(x ?? "")))].filter((x) => UUID.test(x));
      if (!ids.length) return reply(400, { error: "Pick at least one store" });
      if (ids.length > 100) return reply(400, { error: "At most 100 stores at a time" });
      const { data, error } = await db.from("pf_merchants").delete().in("id", ids).select("id");
      return error ? reply(400, { error: error.message }) : reply(200, { ok: true, count: data?.length ?? 0 });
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
