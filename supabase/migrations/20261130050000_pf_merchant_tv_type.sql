-- The kind of TV the store uses, so its activation email shows only that TV's install steps.
alter table public.pf_merchants add column if not exists tv_type text not null default '';
