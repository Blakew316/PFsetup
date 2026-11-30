-- The exact TV brand picked for the store (e.g. insignia-roku), so the admin page shows it again.
alter table public.pf_merchants add column if not exists tv_brand text not null default '';
