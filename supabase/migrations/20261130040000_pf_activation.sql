-- Merchant activation: each store gets single-use 6-digit codes; a code activates one TV, which then
-- holds a device token. Only the edge functions (service role) touch these tables.

create table if not exists public.pf_merchants (
  id          uuid primary key default gen_random_uuid(),
  store_name  text not null check (length(store_name) between 1 and 80),
  email       text not null check (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$' and length(email) <= 254),
  disabled    boolean not null default false,
  created_at  timestamptz not null default now()
);

-- Codes are stored as an HMAC (keyed with a server secret), never in the clear.
create table if not exists public.pf_activation_codes (
  code_hash   text primary key,
  merchant_id uuid not null references public.pf_merchants(id) on delete cascade,
  expires_at  timestamptz not null,
  used_at     timestamptz,
  created_at  timestamptz not null default now()
);
create index if not exists pf_activation_codes_merchant on public.pf_activation_codes (merchant_id);

create table if not exists public.pf_devices (
  id           uuid primary key default gen_random_uuid(),
  merchant_id  uuid not null references public.pf_merchants(id) on delete cascade,
  token_hash   text not null unique,          -- sha256 of the device token
  platform     text not null default '',
  label        text not null default '',
  disabled     boolean not null default false,
  activated_at timestamptz not null default now(),
  last_seen    timestamptz
);
create index if not exists pf_devices_merchant on public.pf_devices (merchant_id);

-- Wrong-code attempts, for lockouts (per address and overall).
create table if not exists public.pf_activation_attempts (
  id  bigint generated always as identity primary key,
  ip  text not null,
  at  timestamptz not null default now()
);
create index if not exists pf_activation_attempts_at on public.pf_activation_attempts (at);
create index if not exists pf_activation_attempts_ip_at on public.pf_activation_attempts (ip, at);

alter table public.pf_merchants enable row level security;
alter table public.pf_activation_codes enable row level security;
alter table public.pf_devices enable row level security;
alter table public.pf_activation_attempts enable row level security;
-- No policies: the public key can't read or write these tables at all.
