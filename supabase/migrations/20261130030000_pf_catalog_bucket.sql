-- The phones' copy of the shared catalogue: one public file (catalog.json), rewritten by
-- pf-sync-products after each load. Public read; only the service role writes.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('pf-catalog', 'pf-catalog', true, 20971520, array['application/json'])
on conflict (id) do update set public = true, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;
