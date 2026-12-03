-- The private inventory: every product of the master file, searchable and editable from the admin page.
-- Only the admin edge functions (service role) touch it: it carries the owner's supplier costs.
create extension if not exists pg_trgm with schema extensions;

create table if not exists public.pf_inventory (
  id               uuid primary key default gen_random_uuid(),
  key              text unique,               -- the product's identity in the master build; null for items added by hand
  brand            text not null default '',
  name             text not null check (length(name) between 1 and 300),
  market           text not null default 'US consumer (1.4G)',
  type             text not null default '',
  category         text not null default '',
  item_number      text not null default '',
  barcode          text not null default '',
  more_barcodes    text not null default '',
  store_skus       text not null default '',
  shots            integer,
  duration         text not null default '',
  effects          text not null default '',
  case_pack        text not null default '',
  units_per_case   integer,
  your_cost_case   numeric(10, 2),
  terms            text not null default '',
  price_list       text not null default '',
  all_quotes       text not null default '',
  wholesale_case   numeric(10, 2),
  wholesale_seller text not null default '',
  shelf_low        numeric(10, 2),
  shelf_median     numeric(10, 2),
  shelf_high       numeric(10, 2),
  demo_video       text not null default '',
  more_videos      text not null default '',
  possible_video   text not null default '',
  product_page     text not null default '',
  image            text not null default '',
  stores_selling   integer,
  prices_by_store  text not null default '',
  sources          text not null default '',
  description      text not null default '',
  origin           text not null default 'master' check (origin in ('master', 'admin')),
  edited_at        timestamptz,   -- an admin changed it: the master import leaves the row alone from then on
  deleted_at       timestamptz,   -- an admin deleted it: kept so the import doesn't bring it back
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
alter table public.pf_inventory enable row level security;  -- no policies: the public key can't read or write it

create index if not exists pf_inventory_name_trgm on public.pf_inventory using gin (name extensions.gin_trgm_ops);
create index if not exists pf_inventory_brand_trgm on public.pf_inventory using gin (brand extensions.gin_trgm_ops);
create index if not exists pf_inventory_barcode on public.pf_inventory (barcode) where barcode <> '';
create index if not exists pf_inventory_item on public.pf_inventory (upper(item_number)) where item_number <> '';
create index if not exists pf_inventory_list on public.pf_inventory (market, brand, name) where deleted_at is null;

-- Hashes of tokens that let a tool (the master-file import) call a function without an admin login.
create table if not exists public.pf_secrets (
  name       text primary key,
  hash       text not null,
  updated_at timestamptz not null default now()
);
alter table public.pf_secrets enable row level security;

-- The master import: adds new products, refreshes products nobody edited, never touches edited or deleted ones.
create or replace function public.pf_inventory_import(p_rows jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare n int;
begin
  insert into public.pf_inventory as t (key, brand, name, market, type, category, item_number, barcode, more_barcodes,
    store_skus, shots, duration, effects, case_pack, units_per_case, your_cost_case, terms, price_list, all_quotes,
    wholesale_case, wholesale_seller, shelf_low, shelf_median, shelf_high, demo_video, more_videos, possible_video,
    product_page, image, stores_selling, prices_by_store, sources, description, origin)
  select r.key, coalesce(r.brand, ''), left(r.name, 300), coalesce(r.market, 'US consumer (1.4G)'), coalesce(r.type, ''),
    coalesce(r.category, ''), coalesce(r.item_number, ''), coalesce(r.barcode, ''), coalesce(r.more_barcodes, ''),
    coalesce(r.store_skus, ''), r.shots, coalesce(r.duration, ''), coalesce(r.effects, ''), coalesce(r.case_pack, ''),
    r.units_per_case, r.your_cost_case, coalesce(r.terms, ''), coalesce(r.price_list, ''), coalesce(r.all_quotes, ''),
    r.wholesale_case, coalesce(r.wholesale_seller, ''), r.shelf_low, r.shelf_median, r.shelf_high,
    coalesce(r.demo_video, ''), coalesce(r.more_videos, ''), coalesce(r.possible_video, ''), coalesce(r.product_page, ''),
    coalesce(r.image, ''), r.stores_selling, coalesce(r.prices_by_store, ''), coalesce(r.sources, ''),
    coalesce(r.description, ''), 'master'
  from jsonb_to_recordset(p_rows) as r(key text, brand text, name text, market text, type text, category text,
    item_number text, barcode text, more_barcodes text, store_skus text, shots int, duration text, effects text,
    case_pack text, units_per_case int, your_cost_case numeric, terms text, price_list text, all_quotes text,
    wholesale_case numeric, wholesale_seller text, shelf_low numeric, shelf_median numeric, shelf_high numeric,
    demo_video text, more_videos text, possible_video text, product_page text, image text, stores_selling int,
    prices_by_store text, sources text, description text)
  where r.key is not null and coalesce(r.name, '') <> ''
  on conflict (key) do update set brand = excluded.brand, name = excluded.name, market = excluded.market,
    type = excluded.type, category = excluded.category, item_number = excluded.item_number, barcode = excluded.barcode,
    more_barcodes = excluded.more_barcodes, store_skus = excluded.store_skus, shots = excluded.shots,
    duration = excluded.duration, effects = excluded.effects, case_pack = excluded.case_pack,
    units_per_case = excluded.units_per_case, your_cost_case = excluded.your_cost_case, terms = excluded.terms,
    price_list = excluded.price_list, all_quotes = excluded.all_quotes, wholesale_case = excluded.wholesale_case,
    wholesale_seller = excluded.wholesale_seller, shelf_low = excluded.shelf_low, shelf_median = excluded.shelf_median,
    shelf_high = excluded.shelf_high, demo_video = excluded.demo_video, more_videos = excluded.more_videos,
    possible_video = excluded.possible_video, product_page = excluded.product_page, image = excluded.image,
    stores_selling = excluded.stores_selling, prices_by_store = excluded.prices_by_store, sources = excluded.sources,
    description = excluded.description, updated_at = now()
    where t.edited_at is null and t.deleted_at is null;
  get diagnostics n = row_count;
  return jsonb_build_object('upserted', n);
end $$;

-- Totals for the inventory dashboard.
create or replace function public.pf_inventory_stats() returns jsonb
language sql stable security definer set search_path = public as $$
  select jsonb_build_object(
    'items', count(*),
    'with_video', count(*) filter (where demo_video <> ''),
    'with_barcode', count(*) filter (where barcode <> ''),
    'with_cost', count(*) filter (where your_cost_case is not null),
    'with_price', count(*) filter (where shelf_median is not null),
    'brands', count(distinct nullif(brand, '')),
    'markets', (select coalesce(jsonb_agg(market order by n desc), '[]') from (
        select market, count(*) n from public.pf_inventory where deleted_at is null group by market) m),
    'types', (select coalesce(jsonb_agg(type order by n desc), '[]') from (
        select type, count(*) n from public.pf_inventory where deleted_at is null and type <> '' group by type) ty))
  from public.pf_inventory where deleted_at is null
$$;

revoke all on function public.pf_inventory_import(jsonb) from public, anon, authenticated;
revoke all on function public.pf_inventory_stats() from public, anon, authenticated;
grant execute on function public.pf_inventory_import(jsonb) to service_role;
grant execute on function public.pf_inventory_stats() to service_role;

-- Search covers item numbers and store SKUs too: with a text index on every searched column the planner combines them.
create index if not exists pf_inventory_item_trgm on public.pf_inventory using gin (item_number extensions.gin_trgm_ops);
create index if not exists pf_inventory_skus_trgm on public.pf_inventory using gin (store_skus extensions.gin_trgm_ops);

-- Speed on a small database: every list order reads an index (ties broken by id, so pages never repeat or skip an item),
-- UPC search covers the extra barcodes, and the dashboard totals are kept for 15 minutes or until something changes.
create index if not exists pf_inventory_by_name on public.pf_inventory (brand, name, id) where deleted_at is null;
create index if not exists pf_inventory_by_updated on public.pf_inventory (updated_at, id) where deleted_at is null;
create index if not exists pf_inventory_by_price_desc on public.pf_inventory (shelf_median desc nulls last, id desc) where deleted_at is null;
create index if not exists pf_inventory_by_price_asc on public.pf_inventory (shelf_median asc nulls last, id asc) where deleted_at is null;
create index if not exists pf_inventory_by_cost_desc on public.pf_inventory (your_cost_case desc nulls last, id desc) where deleted_at is null;
create index if not exists pf_inventory_by_cost_asc on public.pf_inventory (your_cost_case asc nulls last, id asc) where deleted_at is null;
create index if not exists pf_inventory_edited on public.pf_inventory (brand, name, id) where deleted_at is null and edited_at is not null;
create index if not exists pf_inventory_more_barcodes_trgm on public.pf_inventory using gin (more_barcodes extensions.gin_trgm_ops);

create table if not exists public.pf_inventory_stats_cache (
  id          int primary key default 1 check (id = 1),
  stats       jsonb not null,
  computed_at timestamptz not null default now(),
  stale       boolean not null default false
);
alter table public.pf_inventory_stats_cache enable row level security;

create or replace function public.pf_inventory_touch() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  update public.pf_inventory_stats_cache set stale = true where not stale;
  return null;
end $$;
drop trigger if exists pf_inventory_touch on public.pf_inventory;
create trigger pf_inventory_touch after insert or update or delete on public.pf_inventory
  for each statement execute function public.pf_inventory_touch();

create or replace function public.pf_inventory_stats() returns jsonb
language plpgsql volatile security definer set search_path = public as $$
declare c public.pf_inventory_stats_cache; s jsonb;
begin
  select * into c from public.pf_inventory_stats_cache where id = 1;
  if found and not c.stale and c.computed_at > now() - interval '15 minutes' then
    return c.stats || jsonb_build_object('as_of', c.computed_at);
  end if;
  select jsonb_build_object(
    'items', count(*),
    'with_video', count(*) filter (where demo_video <> ''),
    'with_barcode', count(*) filter (where barcode <> ''),
    'with_cost', count(*) filter (where your_cost_case is not null),
    'with_price', count(*) filter (where shelf_median is not null),
    'edited', count(*) filter (where edited_at is not null),
    'brands', count(distinct nullif(brand, '')),
    'markets', (select coalesce(jsonb_agg(market order by n desc), '[]') from (
        select market, count(*) n from public.pf_inventory where deleted_at is null group by market) m),
    'types', (select coalesce(jsonb_agg(type order by n desc), '[]') from (
        select type, count(*) n from public.pf_inventory where deleted_at is null and type <> '' group by type) ty))
  into s from public.pf_inventory where deleted_at is null;
  insert into public.pf_inventory_stats_cache (id, stats, computed_at, stale) values (1, s, now(), false)
    on conflict (id) do update set stats = excluded.stats, computed_at = excluded.computed_at, stale = false;
  return s || jsonb_build_object('as_of', now());
end $$;
revoke all on function public.pf_inventory_stats() from public, anon, authenticated;
revoke all on function public.pf_inventory_touch() from public, anon, authenticated;
grant execute on function public.pf_inventory_stats() to service_role;

-- Orders that read well: by brand with brandless items last, and by name past leading punctuation and spreadsheet
-- debris ("_x000D_", "??"), so the first page isn't the messiest rows.
alter table public.pf_inventory
  add column if not exists brand_sort text generated always as (nullif(lower(brand), '')) stored,
  add column if not exists name_sort text generated always as (
    nullif(lower(regexp_replace(regexp_replace(name, '_x000D_', ' ', 'gi'), '^[^[:alnum:]]+', '')), '')) stored;
create index if not exists pf_inventory_by_brand on public.pf_inventory (brand_sort, name_sort, id) where deleted_at is null;
create index if not exists pf_inventory_by_name_asc on public.pf_inventory (name_sort asc nulls last, id asc) where deleted_at is null;
create index if not exists pf_inventory_by_name_desc on public.pf_inventory (name_sort desc nulls last, id desc) where deleted_at is null;
drop index if exists public.pf_inventory_by_name;
drop index if exists public.pf_inventory_edited;
create index if not exists pf_inventory_edited on public.pf_inventory (brand_sort, name_sort, id) where deleted_at is null and edited_at is not null;

-- Each master import stamps the rows it brings with a batch id; afterwards the master rows it didn't bring
-- (renamed, merged or dropped products) are removed. Rows an admin edited, added or deleted are never touched.
alter table public.pf_inventory add column if not exists import_batch text;
drop function if exists public.pf_inventory_import(jsonb);

create or replace function public.pf_inventory_import(p_rows jsonb, p_batch text default null)
returns jsonb language plpgsql security definer set search_path = public as $$
declare n int;
begin
  insert into public.pf_inventory as t (key, brand, name, market, type, category, item_number, barcode, more_barcodes,
    store_skus, shots, duration, effects, case_pack, units_per_case, your_cost_case, terms, price_list, all_quotes,
    wholesale_case, wholesale_seller, shelf_low, shelf_median, shelf_high, demo_video, more_videos, possible_video,
    product_page, image, stores_selling, prices_by_store, sources, description, origin, import_batch)
  select r.key, coalesce(r.brand, ''), left(r.name, 300), coalesce(r.market, 'US consumer (1.4G)'), coalesce(r.type, ''),
    coalesce(r.category, ''), coalesce(r.item_number, ''), coalesce(r.barcode, ''), coalesce(r.more_barcodes, ''),
    coalesce(r.store_skus, ''), r.shots, coalesce(r.duration, ''), coalesce(r.effects, ''), coalesce(r.case_pack, ''),
    r.units_per_case, r.your_cost_case, coalesce(r.terms, ''), coalesce(r.price_list, ''), coalesce(r.all_quotes, ''),
    r.wholesale_case, coalesce(r.wholesale_seller, ''), r.shelf_low, r.shelf_median, r.shelf_high,
    coalesce(r.demo_video, ''), coalesce(r.more_videos, ''), coalesce(r.possible_video, ''), coalesce(r.product_page, ''),
    coalesce(r.image, ''), r.stores_selling, coalesce(r.prices_by_store, ''), coalesce(r.sources, ''),
    coalesce(r.description, ''), 'master', p_batch
  from jsonb_to_recordset(p_rows) as r(key text, brand text, name text, market text, type text, category text,
    item_number text, barcode text, more_barcodes text, store_skus text, shots int, duration text, effects text,
    case_pack text, units_per_case int, your_cost_case numeric, terms text, price_list text, all_quotes text,
    wholesale_case numeric, wholesale_seller text, shelf_low numeric, shelf_median numeric, shelf_high numeric,
    demo_video text, more_videos text, possible_video text, product_page text, image text, stores_selling int,
    prices_by_store text, sources text, description text)
  where r.key is not null and coalesce(r.name, '') <> ''
  on conflict (key) do update set brand = excluded.brand, name = excluded.name, market = excluded.market,
    type = excluded.type, category = excluded.category, item_number = excluded.item_number, barcode = excluded.barcode,
    more_barcodes = excluded.more_barcodes, store_skus = excluded.store_skus, shots = excluded.shots,
    duration = excluded.duration, effects = excluded.effects, case_pack = excluded.case_pack,
    units_per_case = excluded.units_per_case, your_cost_case = excluded.your_cost_case, terms = excluded.terms,
    price_list = excluded.price_list, all_quotes = excluded.all_quotes, wholesale_case = excluded.wholesale_case,
    wholesale_seller = excluded.wholesale_seller, shelf_low = excluded.shelf_low, shelf_median = excluded.shelf_median,
    shelf_high = excluded.shelf_high, demo_video = excluded.demo_video, more_videos = excluded.more_videos,
    possible_video = excluded.possible_video, product_page = excluded.product_page, image = excluded.image,
    stores_selling = excluded.stores_selling, prices_by_store = excluded.prices_by_store, sources = excluded.sources,
    description = excluded.description, import_batch = excluded.import_batch, updated_at = now()
    where t.edited_at is null and t.deleted_at is null;
  get diagnostics n = row_count;
  return jsonb_build_object('upserted', n);
end $$;

-- Removes untouched master rows a complete import didn't bring; refuses when the batch looks partial.
create or replace function public.pf_inventory_prune(p_batch text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare fresh int; untouched int; n int;
begin
  if coalesce(p_batch, '') = '' then raise exception 'batch required'; end if;
  select count(*) into fresh from public.pf_inventory where import_batch = p_batch;
  select count(*) into untouched from public.pf_inventory
    where origin = 'master' and edited_at is null and deleted_at is null;
  if fresh < 1000 or fresh < 0.6 * untouched then
    raise exception 'batch % brought % of % master rows; not pruning', p_batch, fresh, untouched;
  end if;
  delete from public.pf_inventory
    where origin = 'master' and edited_at is null and deleted_at is null and import_batch is distinct from p_batch;
  get diagnostics n = row_count;
  return jsonb_build_object('pruned', n, 'kept', fresh);
end $$;

revoke all on function public.pf_inventory_import(jsonb, text) from public, anon, authenticated;
revoke all on function public.pf_inventory_prune(text) from public, anon, authenticated;
grant execute on function public.pf_inventory_import(jsonb, text) to service_role;
grant execute on function public.pf_inventory_prune(text) to service_role;

-- The cleanup must finish inside the API's 8 s statement limit, even right after a large import leaves the table full
-- of dead row versions, so it removes at most 1,000 stale rows a call (the import tooling repeats it until a call
-- removes nothing) and finds them through an index. Several build pipelines import here, each stamping its batches
-- with its own prefix ("m20261130-...", "claude-20261201-...", "master-20261201-..."): the cleanup removes stale rows
-- of the importing pipeline only, so one pipeline never deletes another's rows, and checks completeness against that
-- pipeline's own rows (applied as migrations pf_inventory_prune_in_batches, pf_inventory_prune_by_index,
-- pf_inventory_prune_own_namespace and pf_inventory_import_pipeline).
create index if not exists pf_inventory_by_batch on public.pf_inventory (import_batch);
alter table public.pf_inventory
  add column if not exists import_pipeline text generated always as (substring(import_batch from '^[^0-9]*')) stored;
create index if not exists pf_inventory_by_pipeline on public.pf_inventory (import_pipeline, import_batch);

create or replace function public.pf_inventory_prune(p_batch text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare prefix text; fresh int; own int; n int;
begin
  if coalesce(p_batch, '') = '' then raise exception 'batch required'; end if;
  prefix := substring(p_batch from '^[^0-9]*');
  if coalesce(prefix, '') = '' then raise exception 'batch % has no pipeline prefix; not pruning', p_batch; end if;
  select count(*) into fresh from public.pf_inventory where import_batch = p_batch;
  select count(*) into own from public.pf_inventory
    where import_pipeline = prefix and origin = 'master' and edited_at is null and deleted_at is null;
  if fresh < 1000 or fresh < 0.6 * own then
    raise exception 'batch % brought % of % rows of its pipeline; not pruning', p_batch, fresh, own;
  end if;
  delete from public.pf_inventory where id in (
    select id from public.pf_inventory
    where import_pipeline = prefix and (import_batch < p_batch or import_batch > p_batch)
      and origin = 'master' and edited_at is null and deleted_at is null
    limit 1000);
  get diagnostics n = row_count;
  return jsonb_build_object('pruned', n, 'kept', fresh);
end $$;

revoke all on function public.pf_inventory_prune(text) from public, anon, authenticated;
grant execute on function public.pf_inventory_prune(text) to service_role;

-- Several build pipelines import with their own row keys: a row whose key is new is skipped when another pipeline (or
-- an admin) already holds the same product, by barcode or by market, brand and name; rows whose key exists are
-- refreshed as before. The two checks are separate lookups so each uses its index (applied as migrations
-- pf_inventory_import_skip_other_pipelines_duplicates and pf_inventory_import_duplicate_check_by_index).
create or replace function public.pf_inventory_import(p_rows jsonb, p_batch text default null)
returns jsonb language plpgsql security definer set search_path = public as $$
declare n int; mine text := coalesce(substring(p_batch from '^[^0-9]*'), '');
begin
  insert into public.pf_inventory as t (key, brand, name, market, type, category, item_number, barcode, more_barcodes,
    store_skus, shots, duration, effects, case_pack, units_per_case, your_cost_case, terms, price_list, all_quotes,
    wholesale_case, wholesale_seller, shelf_low, shelf_median, shelf_high, demo_video, more_videos, possible_video,
    product_page, image, stores_selling, prices_by_store, sources, description, origin, import_batch)
  select r.key, coalesce(r.brand, ''), left(r.name, 300), coalesce(r.market, 'US consumer (1.4G)'), coalesce(r.type, ''),
    coalesce(r.category, ''), coalesce(r.item_number, ''), coalesce(r.barcode, ''), coalesce(r.more_barcodes, ''),
    coalesce(r.store_skus, ''), r.shots, coalesce(r.duration, ''), coalesce(r.effects, ''), coalesce(r.case_pack, ''),
    r.units_per_case, r.your_cost_case, coalesce(r.terms, ''), coalesce(r.price_list, ''), coalesce(r.all_quotes, ''),
    r.wholesale_case, coalesce(r.wholesale_seller, ''), r.shelf_low, r.shelf_median, r.shelf_high,
    coalesce(r.demo_video, ''), coalesce(r.more_videos, ''), coalesce(r.possible_video, ''), coalesce(r.product_page, ''),
    coalesce(r.image, ''), r.stores_selling, coalesce(r.prices_by_store, ''), coalesce(r.sources, ''),
    coalesce(r.description, ''), 'master', p_batch
  from jsonb_to_recordset(p_rows) as r(key text, brand text, name text, market text, type text, category text,
    item_number text, barcode text, more_barcodes text, store_skus text, shots int, duration text, effects text,
    case_pack text, units_per_case int, your_cost_case numeric, terms text, price_list text, all_quotes text,
    wholesale_case numeric, wholesale_seller text, shelf_low numeric, shelf_median numeric, shelf_high numeric,
    demo_video text, more_videos text, possible_video text, product_page text, image text, stores_selling int,
    prices_by_store text, sources text, description text)
  where r.key is not null and coalesce(r.name, '') <> ''
    and (exists (select 1 from public.pf_inventory k where k.key = r.key)
         or (not exists (select 1 from public.pf_inventory o
                         where coalesce(r.barcode, '') <> '' and o.barcode <> '' and o.barcode = r.barcode
                           and o.deleted_at is null and coalesce(o.import_pipeline, '') <> mine)
             and not exists (select 1 from public.pf_inventory o
                             where o.deleted_at is null and o.market = coalesce(r.market, 'US consumer (1.4G)')
                               and o.brand = coalesce(r.brand, '') and o.name = left(r.name, 300)
                               and coalesce(o.import_pipeline, '') <> mine)))
  on conflict (key) do update set brand = excluded.brand, name = excluded.name, market = excluded.market,
    type = excluded.type, category = excluded.category, item_number = excluded.item_number, barcode = excluded.barcode,
    more_barcodes = excluded.more_barcodes, store_skus = excluded.store_skus, shots = excluded.shots,
    duration = excluded.duration, effects = excluded.effects, case_pack = excluded.case_pack,
    units_per_case = excluded.units_per_case, your_cost_case = excluded.your_cost_case, terms = excluded.terms,
    price_list = excluded.price_list, all_quotes = excluded.all_quotes, wholesale_case = excluded.wholesale_case,
    wholesale_seller = excluded.wholesale_seller, shelf_low = excluded.shelf_low, shelf_median = excluded.shelf_median,
    shelf_high = excluded.shelf_high, demo_video = excluded.demo_video, more_videos = excluded.more_videos,
    possible_video = excluded.possible_video, product_page = excluded.product_page, image = excluded.image,
    stores_selling = excluded.stores_selling, prices_by_store = excluded.prices_by_store, sources = excluded.sources,
    description = excluded.description, import_batch = excluded.import_batch, updated_at = now()
    where t.edited_at is null and t.deleted_at is null;
  get diagnostics n = row_count;
  return jsonb_build_object('upserted', n, 'sent', jsonb_array_length(p_rows));
end $$;

revoke all on function public.pf_inventory_import(jsonb, text) from public, anon, authenticated;
grant execute on function public.pf_inventory_import(jsonb, text) to service_role;

-- The cleanup with bounded work (applied as migration pf_inventory_prune_bounded_counts): it counts only the stale rows of
-- the importing pipeline, then checks the batch holds at least 1,000 rows and 1.5 times the stale count (the same as "at
-- least 60% of the pipeline's rows"), counting the batch only up to that threshold.
create or replace function public.pf_inventory_prune(p_batch text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare prefix text; stale int; need int; fresh int; n int;
begin
  if coalesce(p_batch, '') = '' then raise exception 'batch required'; end if;
  prefix := substring(p_batch from '^[^0-9]*');
  if coalesce(prefix, '') = '' then raise exception 'batch % has no pipeline prefix; not pruning', p_batch; end if;
  select count(*) into stale from public.pf_inventory
    where import_pipeline = prefix and (import_batch < p_batch or import_batch > p_batch)
      and origin = 'master' and edited_at is null and deleted_at is null;
  if stale = 0 then return jsonb_build_object('pruned', 0); end if;
  need := greatest(1000, ceil(1.5 * stale)::int);
  select count(*) into fresh from (select 1 from public.pf_inventory where import_batch = p_batch limit need) s;
  if fresh < need then
    raise exception 'batch % holds fewer than % rows while % rows of its pipeline are stale; not pruning', p_batch, need, stale;
  end if;
  delete from public.pf_inventory where id in (
    select id from public.pf_inventory
    where import_pipeline = prefix and (import_batch < p_batch or import_batch > p_batch)
      and origin = 'master' and edited_at is null and deleted_at is null
    limit 1000);
  get diagnostics n = row_count;
  return jsonb_build_object('pruned', n, 'stale_before', stale);
end $$;

revoke all on function public.pf_inventory_prune(text) from public, anon, authenticated;
grant execute on function public.pf_inventory_prune(text) to service_role;
