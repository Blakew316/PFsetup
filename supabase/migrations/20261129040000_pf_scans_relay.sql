-- PF Fireworks: hand-off of phone messages to TVs that can't hold a live connection (Roku).
-- Separate from the AutoShop tables. Clients never touch the table: only the two functions.
create table if not exists public.pf_scans (
  id bigint generated always as identity primary key,
  room text not null check (room ~ '^[0-9a-f]{32}$'),
  payload jsonb not null,
  created_at timestamptz not null default now()
);
create index if not exists pf_scans_room_id on public.pf_scans (room, id);
create index if not exists pf_scans_created on public.pf_scans (created_at);
alter table public.pf_scans enable row level security;
revoke all on public.pf_scans from anon, authenticated;

-- Phone -> TV. Returns the new message id.
create or replace function public.pf_send(p_room text, p_payload jsonb)
returns bigint language plpgsql security definer set search_path = public as $$
declare new_id bigint;
begin
  if p_room !~ '^[0-9a-f]{32}$' then raise exception 'bad room'; end if;
  if p_payload is null or jsonb_typeof(p_payload) <> 'object' or length(p_payload::text) > 2000 then
    raise exception 'bad payload';
  end if;
  if (select count(*) from pf_scans where room = p_room and created_at > now() - interval '1 minute') >= 120 then
    raise exception 'too many messages';
  end if;
  delete from pf_scans where created_at < now() - interval '1 day';
  insert into pf_scans (room, payload) values (p_room, p_payload) returning id into new_id;
  return new_id;
end $$;

-- TV polls: messages for its room after the last id it saw (at most 50, oldest first).
-- p_after = -1 returns only the current position, so a TV starting up doesn't replay old scans.
create or replace function public.pf_poll(p_room text, p_after bigint)
returns table (id bigint, payload jsonb) language sql stable security definer set search_path = public as $$
  (select s.id, s.payload from pf_scans s
   where p_room ~ '^[0-9a-f]{32}$' and s.room = p_room and p_after >= 0 and s.id > p_after
   order by s.id limit 50)
  union all
  (select coalesce(max(s.id), 0), null::jsonb from pf_scans s having p_after < 0)
$$;

revoke all on function public.pf_send(text, jsonb) from public;
revoke all on function public.pf_poll(text, bigint) from public;
grant execute on function public.pf_send(text, jsonb) to anon, authenticated;
grant execute on function public.pf_poll(text, bigint) to anon, authenticated;
