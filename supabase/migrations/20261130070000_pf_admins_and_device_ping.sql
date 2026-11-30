-- Real admin accounts: Supabase Auth users listed here may use the admin page. The project is shared
-- with other apps, so being signed in is not enough; the user must be in this table.
create table if not exists public.pf_admins (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);
alter table public.pf_admins enable row level security;   -- no policies: only the service role reads it

-- TV check-in every few minutes (cheap database call, not an edge function): marks the TV as seen and
-- tells it whether it may keep running. {active: true, store} or {active: false} when switched off.
create or replace function public.pf_device_ping(p_token text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare v_store text;
begin
  if coalesce(p_token, '') !~ '^[0-9a-f]{64}$' then return jsonb_build_object('active', false); end if;
  update public.pf_devices d set last_seen = now()
  from public.pf_merchants m
  where d.token_hash = encode(extensions.digest(p_token, 'sha256'), 'hex')
    and m.id = d.merchant_id and not d.disabled and not m.disabled
  returning m.store_name into v_store;
  if v_store is null then return jsonb_build_object('active', false); end if;
  return jsonb_build_object('active', true, 'store', v_store);
end $$;

revoke all on function public.pf_device_ping(text) from public;
grant execute on function public.pf_device_ping(text) to anon, authenticated;
