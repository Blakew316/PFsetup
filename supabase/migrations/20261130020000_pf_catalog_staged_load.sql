-- Load the shared catalogue in chunks: every API request is capped at 8 seconds, and the whole
-- catalogue in one request no longer fits. Chunks go to *_next tables under a load token; the swap
-- into the live tables is one quick copy that only happens when every chunk arrived.

create table if not exists public.pf_products_next (like public.pf_products including all);
create table if not exists public.pf_codes_next (key text primary key, product_id integer not null);
alter table public.pf_products_next enable row level security;
alter table public.pf_codes_next enable row level security;
alter table public.pf_catalog_sync add column if not exists load_token uuid;

-- Start a load. A second load started meanwhile takes over; the first one's chunks are then refused.
create or replace function public.pf_stage_begin()
returns uuid language plpgsql security definer set search_path = public as $$
declare t uuid := gen_random_uuid();
begin
  truncate public.pf_codes_next, public.pf_products_next;
  insert into public.pf_catalog_sync (id, load_token) values (1, t)
  on conflict (id) do update set load_token = t;
  return t;
end $$;

create or replace function public.pf_stage_add(p_token uuid, p_products jsonb, p_codes jsonb)
returns void language plpgsql security definer set search_path = public as $$
begin
  if p_token is distinct from (select load_token from public.pf_catalog_sync where id = 1) then
    raise exception 'another catalogue load took over';
  end if;
  insert into public.pf_products_next (id, name, brand, sku, category, video, video_kind, confidence, aliases)
  select (e->>'id')::int, e->>'name', nullif(e->>'brand', ''), nullif(e->>'sku', ''), nullif(e->>'category', ''),
         nullif(e->>'video', ''), nullif(e->>'kind', ''), nullif(e->>'confidence', ''),
         coalesce(array(select jsonb_array_elements_text(e->'aliases')), '{}')
  from jsonb_array_elements(coalesce(p_products, '[]')) e;
  insert into public.pf_codes_next (key, product_id)
  select e->>'key', (e->>'id')::int from jsonb_array_elements(coalesce(p_codes, '[]')) e;
end $$;

-- Swap in the staged catalogue, only if it is complete and every code points at a staged product.
create or replace function public.pf_stage_commit(p_token uuid, p_products integer, p_codes integer)
returns jsonb language plpgsql security definer set search_path = public as $$
declare n_products integer; n_codes integer;
begin
  if p_token is distinct from (select load_token from public.pf_catalog_sync where id = 1 for update) then
    raise exception 'another catalogue load took over';
  end if;
  select count(*) into n_products from public.pf_products_next;
  select count(*) into n_codes from public.pf_codes_next;
  if n_products <> p_products or n_codes <> p_codes then
    raise exception 'incomplete load: % of % products, % of % codes', n_products, p_products, n_codes, p_codes;
  end if;
  if exists (select 1 from public.pf_codes_next c left join public.pf_products_next p on p.id = c.product_id where p.id is null) then
    raise exception 'a code points at a product that is not in the load';
  end if;
  truncate public.pf_codes, public.pf_products;
  insert into public.pf_products select * from public.pf_products_next;
  insert into public.pf_codes (key, product_id) select key, product_id from public.pf_codes_next;
  update public.pf_catalog_sync set synced_at = now(), products = n_products, codes = n_codes, load_token = null where id = 1;
  truncate public.pf_codes_next, public.pf_products_next;
  return jsonb_build_object('products', n_products, 'codes', n_codes);
end $$;

-- The one-request loader is replaced by the staged one.
drop function if exists public.pf_replace_catalog(jsonb, jsonb);

revoke all on function public.pf_stage_begin() from public, anon, authenticated;
revoke all on function public.pf_stage_add(uuid, jsonb, jsonb) from public, anon, authenticated;
revoke all on function public.pf_stage_commit(uuid, integer, integer) from public, anon, authenticated;
grant execute on function public.pf_stage_begin() to service_role;
grant execute on function public.pf_stage_add(uuid, jsonb, jsonb) to service_role;
grant execute on function public.pf_stage_commit(uuid, integer, integer) to service_role;
