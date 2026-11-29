-- Universal product catalogue: every store's phone looks scans up here.
-- Filled from the published products.json by the pf-sync-products edge function.

create table if not exists public.pf_products (
  id          integer primary key,
  name        text not null,
  brand       text,
  sku         text,
  category    text,
  video       text,          -- YouTube id, or a direct video / Vimeo / Wistia URL
  video_kind  text,          -- 'youtube' | 'url'
  confidence  text,
  aliases     text[]
);

create table if not exists public.pf_codes (
  key         text primary key,   -- matchKey(code): same rules as web/match.js, Barcode.kt, barcode.py
  product_id  integer not null references public.pf_products(id) on delete cascade
);

create index if not exists pf_codes_product_id on public.pf_codes (product_id);

create table if not exists public.pf_catalog_sync (
  id          integer primary key default 1 check (id = 1),
  synced_at   timestamptz,
  products    integer,
  codes       integer
);

-- Locked down: read only through the functions below.
alter table public.pf_products enable row level security;
alter table public.pf_codes enable row level security;
alter table public.pf_catalog_sync enable row level security;

-- Look up one scanned code. The phone sends matchKey(code); the same clean-up is repeated here
-- (letters and digits only, upper case, leading zeros off an all-digit code) so an older phone still matches.
create or replace function public.pf_key(p_raw text)
returns text language sql immutable set search_path = public as $$
  select case when k ~ '^[0-9]+$' then coalesce(nullif(ltrim(k, '0'), ''), '0') else k end
  from (select upper(regexp_replace(left(coalesce(p_raw, ''), 64), '[^A-Za-z0-9]', '', 'g')) as k) t
$$;

create or replace function public.pf_lookup(p_key text)
returns jsonb language sql stable security definer set search_path = public as $$
  select jsonb_build_object('id', p.id, 'name', p.name, 'brand', p.brand, 'sku', p.sku, 'category', p.category,
                            'video', p.video, 'kind', p.video_kind, 'confidence', p.confidence)
  from public.pf_codes c join public.pf_products p on p.id = c.product_id
  where c.key = public.pf_key(p_key)
$$;

create or replace function public.pf_catalog_info()
returns jsonb language sql stable security definer set search_path = public as $$
  select coalesce((select jsonb_build_object('synced_at', synced_at, 'products', products, 'codes', codes)
                   from public.pf_catalog_sync where id = 1), '{}'::jsonb)
$$;

-- Replace the whole catalogue in one transaction (service role only).
create or replace function public.pf_replace_catalog(p_products jsonb, p_codes jsonb)
returns jsonb language plpgsql security definer set search_path = public as $$
declare n_products integer; n_codes integer;
begin
  -- One step for both tables: deleting row by row re-checks every code for each product and times out.
  -- Readers wait the few seconds this takes and then see the new catalogue (or the old one if it fails).
  truncate public.pf_codes, public.pf_products;
  insert into public.pf_products (id, name, brand, sku, category, video, video_kind, confidence, aliases)
  select (e->>'id')::int, e->>'name', nullif(e->>'brand', ''), nullif(e->>'sku', ''), nullif(e->>'category', ''),
         nullif(e->>'video', ''), nullif(e->>'kind', ''), nullif(e->>'confidence', ''),
         coalesce(array(select jsonb_array_elements_text(e->'aliases')), '{}')
  from jsonb_array_elements(p_products) e;
  get diagnostics n_products = row_count;
  insert into public.pf_codes (key, product_id)
  select e->>'key', (e->>'id')::int from jsonb_array_elements(p_codes) e;   -- keys arrive unique; a duplicate aborts the sync
  get diagnostics n_codes = row_count;
  insert into public.pf_catalog_sync (id, synced_at, products, codes) values (1, now(), n_products, n_codes)
  on conflict (id) do update set synced_at = excluded.synced_at, products = excluded.products, codes = excluded.codes;
  return jsonb_build_object('products', n_products, 'codes', n_codes);
end $$;

revoke all on function public.pf_replace_catalog(jsonb, jsonb) from public, anon, authenticated;
grant execute on function public.pf_replace_catalog(jsonb, jsonb) to service_role;
grant execute on function public.pf_lookup(text) to anon, authenticated;
grant execute on function public.pf_key(text) to anon, authenticated;
grant execute on function public.pf_catalog_info() to anon, authenticated;
