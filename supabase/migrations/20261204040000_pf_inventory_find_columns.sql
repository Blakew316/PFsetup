-- Search payload: pf_inventory_find builds only the columns the list shows (p_cols) instead of whole rows.
-- A page of 50 search results was 70-80 KB from the database, nearly all of it descriptions, store prices and
-- sources the list never shows; the edge function then threw it away.
drop function if exists public.pf_inventory_find(text[], text, text, text, text, boolean, int, int);

create or replace function public.pf_inventory_find(
  p_words text[], p_market text, p_type text, p_has text, p_sort text, p_asc boolean, p_limit int, p_offset int,
  p_cols text[] default null)
returns jsonb
language plpgsql stable security definer set search_path = public, extensions as $$
declare
  w text;
  q text;
  conds text[] := array['p.deleted_at is null'];
  rk text := '0';
  short boolean;
  dir text := case when p_asc then 'asc' else 'desc' end;
  ord text;
  result jsonb;
  item text;
begin
  -- the words as pf-admin cut them (letters and digits only), first eight distinct, in the order typed;
  -- q is the whole query as one phrase, for "starts with"
  select coalesce(array_agg(x order by i), '{}') into p_words
    from (select x, min(i) i from unnest(coalesce(p_words, '{}')) with ordinality t(x, i)
          where x ~ '^[[:alnum:]]+$' and length(x) <= 80 group by x) s;
  p_words := p_words[1:8];
  q := array_to_string(p_words, ' ');
  -- One or two letters: the products whose name or maker starts with them (the prefix indexes answer that in
  -- milliseconds; "contains s" matches most of the file and took most of a second). Three letters and more:
  -- every word anywhere, through the trigram index.
  short := cardinality(p_words) = 1 and length(q) <= 2;
  if short then
    conds := conds || format('(p.name_sort like %1$L or p.brand_sort like %1$L)', q || '%');
  else
    foreach w in array p_words loop
      conds := conds || format('p.search_text like %L', '%' || w || '%');
    end loop;
  end if;
  if coalesce(p_market, '') <> '' then conds := conds || format('p.market = %L', p_market); end if;
  if coalesce(p_type, '') <> '' then conds := conds || format('p.type = %L', p_type); end if;
  conds := conds || case coalesce(p_has, '')
    when 'video' then 'p.demo_video <> '''''
    when 'no_video' then 'p.demo_video = '''''
    when 'barcode' then 'p.barcode <> '''''
    when 'no_barcode' then 'p.barcode = '''''
    when 'cost' then 'p.your_cost_case is not null'
    when 'no_cost' then 'p.your_cost_case is null'
    when 'price' then 'p.shelf_median is not null'
    when 'no_price' then 'p.shelf_median is null'
    when 'edited' then 'p.edited_at is not null'
    when 'added' then 'p.origin = ''admin'' and p.edited_at is not null'
    else 'true' end;

  if short and coalesce(p_sort, 'name') in ('name', 'brand') then
    rk := format('case when p.name_sort like %L then 0 else 1 end', q || '%');
  elsif cardinality(p_words) > 0 and coalesce(p_sort, 'name') in ('name', 'brand') then
    rk := format($r$case
      when p.name_words like %1$L then 0
      when p.brand_words like %1$L then 1
      when p.name_words like %2$L then 2
      when p.search_text like %2$L then 3
      else 4 end$r$, ' ' || q || '%', '% ' || q || '%');
  end if;

  ord := case coalesce(p_sort, 'name')
    when 'brand' then format('p.rk, p.brand_sort %1$s nulls last, p.name_sort %1$s nulls last, p.id', dir)
    when 'recent' then format('p.updated_at %1$s, p.id %1$s', dir)
    when 'price' then format('p.shelf_median %1$s nulls last, p.id %1$s', dir)
    when 'cost' then format('p.your_cost_case %1$s nulls last, p.id %1$s', dir)
    else format('p.rk, p.name_sort %1$s nulls last, p.brand_sort nulls last, p.id', dir) end;

  -- Only the columns the page shows (pf-admin's list or export columns), built in the database: the whole row,
  -- descriptions, store prices and all, was ten times what the list needs. No columns asked: the whole row.
  select 'jsonb_build_object(' || string_agg(format('%L, i.%I', c, c), ', ' order by o) || ')' into item
    from unnest(p_cols) with ordinality t(c, o)
    where c in (select attname from pg_attribute
                where attrelid = 'public.pf_inventory'::regclass and attnum > 0 and not attisdropped
                  and attname not in ('search_text', 'name_words', 'brand_words'));
  item := coalesce(item, $i$(to_jsonb(i) - 'search_text' - 'name_words' - 'brand_words')$i$);

  -- Sort only the ids and sort keys of the matches (a single letter matches most of the file), then fetch
  -- the page's rows: sorting whole rows took seconds.
  execute format($s$
    with p as (
      select p.id, p.name_sort, p.brand_sort, p.updated_at, p.shelf_median, p.your_cost_case, %1$s as rk
      from public.pf_inventory p
      where %3$s),
    pg as (
      select p.id, row_number() over (order by %2$s) as ord from p order by %2$s limit %4$s offset %5$s)
    select jsonb_build_object(
      'total', (select count(*) from p),
      'items', coalesce((select jsonb_agg(%6$s order by pg.ord)
                         from pg join public.pf_inventory i on i.id = pg.id), '[]'::jsonb))$s$,
    rk, ord, array_to_string(conds, ' and '),
    greatest(1, least(coalesce(p_limit, 50), 1000)), greatest(0, coalesce(p_offset, 0)), item)
  into result;
  return result;
end $$;

revoke all on function public.pf_inventory_find(text[], text, text, text, text, boolean, int, int, text[]) from public, anon, authenticated;
grant execute on function public.pf_inventory_find(text[], text, text, text, text, boolean, int, int, text[]) to service_role;

-- A broad word ("cake" matches 31,000 products) sorted its matches through temp files at the default work_mem;
-- the plan never costs enough for JIT to pay off.
alter function public.pf_inventory_find(text[], text, text, text, text, boolean, int, int, text[]) set work_mem = '32MB';
alter function public.pf_inventory_find(text[], text, text, text, text, boolean, int, int, text[]) set jit = off;
