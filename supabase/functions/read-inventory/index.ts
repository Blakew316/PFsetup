// PF Fireworks: read photos of inventory sheets, receipts and product boxes.
//
// POST JSON { images: [{ media_type, data }], kind: "paperwork" | "boxes" }
// with header x-pf-access-code. Returns { items: [...], unreadable: [...] }.
//
// Secrets (Supabase dashboard → Edge Functions → Secrets):
//   ANTHROPIC_API_KEY  - Anthropic API key
//   PF_ACCESS_CODES    - comma-separated codes PF hands to merchants
import Anthropic from "npm:@anthropic-ai/sdk@1.14.0";

const ALLOWED_ORIGINS = ["https://blakew316.github.io", "http://localhost:8099"];
const MAX_IMAGES = 8;
const MAX_IMAGE_BYTES = 5 * 1024 * 1024; // base64-decoded size per photo
const MEDIA_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

const SCHEMA = {
  type: "object",
  additionalProperties: false,
  required: ["items", "unreadable"],
  properties: {
    items: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["name", "item_number", "upc", "brand", "category", "quantity", "handwritten", "uncertain", "photo"],
        properties: {
          name: { type: "string", description: "Product name exactly as printed or written, spelling kept" },
          item_number: { type: ["string", "null"], description: "Supplier SKU / item # if shown (e.g. BP2453), else null" },
          upc: { type: ["string", "null"], description: "UPC/EAN digits only if printed as numbers on the photo, else null. Never guess." },
          brand: { type: ["string", "null"] },
          category: { type: ["string", "null"], description: "Section heading or product type, e.g. 500 Gram Multishot, Fountains" },
          quantity: { type: ["number", "null"], description: "On-hand or ordered quantity if shown" },
          handwritten: { type: "boolean" },
          uncertain: { type: "boolean", description: "True if any part of this row was hard to read" },
          photo: { type: "integer", description: "1-based index of the photo this row came from" },
        },
      },
    },
    unreadable: { type: "array", items: { type: "string" }, description: "Parts that could not be read, e.g. 'photo 3: last row cut off'" },
  },
} as const;

const PROMPTS: Record<string, string> = {
  paperwork:
    "These are photos of a fireworks store's inventory sheets, price lists or supplier receipts. " +
    "List every product row. Keep names exactly as written (including misspellings). Use section headings " +
    "(like '500 Gram Multishot' or 'Fountains') as the category of the rows under them. Include handwritten " +
    "additions. Skip totals, column headers, prices, customer names, addresses, phone numbers and emails. " +
    "Item numbers appear as 'SKU : BP2453' on receipts. Only fill upc when barcode digits are printed. " +
    "Mark uncertain rows rather than guessing, and list anything you could not read in unreadable.",
  boxes:
    "These are photos of individual consumer firework boxes or packages. Return one item per product shown: " +
    "the product name printed on the package, brand, item number if printed, the UPC digits if printed under " +
    "the barcode, and the product type (cake, fountain, roman candle, artillery shell, etc.) as category. " +
    "If a photo shows no readable product, add a note to unreadable instead of guessing.",
};

// Created on first use so the function still boots (and answers clearly) before the key is set.
let client: Anthropic | null = null;

function cors(origin: string | null): Record<string, string> {
  const allow = origin && ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0];
  return {
    "Access-Control-Allow-Origin": allow,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "content-type, x-pf-access-code, authorization, apikey",
    "Vary": "Origin",
  };
}

function reply(status: number, body: unknown, origin: string | null): Response {
  return new Response(JSON.stringify(body), { status, headers: { ...cors(origin), "Content-Type": "application/json" } });
}

Deno.serve(async (req) => {
  const origin = req.headers.get("origin");
  if (req.method === "OPTIONS") return new Response(null, { headers: cors(origin) });
  if (req.method !== "POST") return reply(405, { error: "POST only" }, origin);

  const codes = (Deno.env.get("PF_ACCESS_CODES") ?? "").split(",").map((c) => c.trim()).filter(Boolean);
  const code = (req.headers.get("x-pf-access-code") ?? "").trim();
  if (!codes.length || !codes.includes(code)) return reply(401, { error: "Access code not recognized" }, origin);

  let body: { images?: { media_type?: string; data?: string }[]; kind?: string };
  try {
    body = await req.json();
  } catch {
    return reply(400, { error: "Invalid request" }, origin);
  }
  const kind = body.kind === "boxes" ? "boxes" : "paperwork";
  const images = Array.isArray(body.images) ? body.images : [];
  if (!images.length || images.length > MAX_IMAGES) return reply(400, { error: `Send 1 to ${MAX_IMAGES} photos at a time` }, origin);
  for (const img of images) {
    if (!img.media_type || !MEDIA_TYPES.has(img.media_type) || typeof img.data !== "string") {
      return reply(400, { error: "Photos must be JPEG, PNG or WebP" }, origin);
    }
    if (img.data.length * 0.75 > MAX_IMAGE_BYTES) return reply(413, { error: "A photo is too large" }, origin);
  }

  const content: Anthropic.Beta.BetaContentBlockParam[] = [];
  images.forEach((img, i) => {
    content.push({ type: "text", text: `Photo ${i + 1}:` });
    content.push({
      type: "image",
      source: { type: "base64", media_type: img.media_type as "image/jpeg" | "image/png" | "image/webp", data: img.data! },
    });
  });
  content.push({ type: "text", text: PROMPTS[kind] });

  if (!Deno.env.get("ANTHROPIC_API_KEY")) return reply(503, { error: "Photo reading isn't set up yet" }, origin);
  client ??= new Anthropic(); // reads ANTHROPIC_API_KEY

  try {
    const response = await client.beta.messages.create({
      model: "claude-opus-5-5",
      max_tokens: 16000,
      betas: ["server-side-fallback-2026-07-01"],
      fallbacks: "default",
      output_config: { effort: "medium", format: { type: "json_schema", schema: SCHEMA } },
      messages: [{ role: "user", content }],
    });
    if (response.stop_reason === "refusal") return reply(422, { error: "These photos couldn't be processed" }, origin);
    if (response.stop_reason === "max_tokens") return reply(422, { error: "Too many rows in one go. Send fewer photos at a time." }, origin);
    const text = response.content.find((b) => b.type === "text");
    if (!text || text.type !== "text") return reply(502, { error: "No result" }, origin);
    const parsed = JSON.parse(text.text);
    return reply(200, { ...parsed, kind, usage: { input: response.usage.input_tokens, output: response.usage.output_tokens } }, origin);
  } catch (error) {
    if (error instanceof Anthropic.RateLimitError) return reply(429, { error: "Busy right now. Try again in a minute." }, origin);
    if (error instanceof Anthropic.AuthenticationError) return reply(500, { error: "Photo reading isn't set up yet" }, origin);
    if (error instanceof Anthropic.BadRequestError) return reply(400, { error: "A photo couldn't be read" }, origin);
    if (error instanceof Anthropic.APIError) return reply(502, { error: `Reading service error (${error.status})` }, origin);
    if (error instanceof SyntaxError) return reply(502, { error: "Unexpected result. Try again." }, origin);
    return reply(500, { error: "Something went wrong" }, origin);
  }
});
