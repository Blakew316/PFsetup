-- One search text per product, so the admin search matches every word typed, in any of the product's fields:
-- "space ranger" finds the maker Space Ranger, "space ranger full deck" finds that maker's Full Deck, and
-- "sr1234" finds item SR-1234. Lowercase, punctuation turned into spaces; codes are also kept without their
-- punctuation. pf-admin adds one "search_text like %word%" per word; the trigram index serves each of them.
alter table public.pf_inventory
  add column if not exists search_text text generated always as (
    ' ' || lower(regexp_replace(
      coalesce(brand, '') || ' ' || coalesce(name, '') || ' ' || coalesce(type, '') || ' ' ||
      coalesce(item_number, '') || ' ' || coalesce(store_skus, '') || ' ' ||
      coalesce(barcode, '') || ' ' || coalesce(more_barcodes, ''),
      '[^[:alnum:]]+', ' ', 'g')) || ' ' ||
    lower(regexp_replace(coalesce(item_number, '') || ' ' || coalesce(store_skus, ''), '[^[:alnum:],]+', '', 'g')) || ' '
  ) stored;

create index if not exists pf_inventory_search_trgm on public.pf_inventory using gin (search_text extensions.gin_trgm_ops);
