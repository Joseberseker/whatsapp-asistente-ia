-- Núcleo multinegocio: cada fila de datos pertenece a un tenant (negocio simulado).

create table tenants (
  id              bigint generated always as identity primary key,
  slug            text not null unique,
  nombre          text not null,
  tipo            text not null default 'general',
  -- Meta manda metadata.phone_number_id en cada webhook: así sabemos de qué negocio es el mensaje.
  -- Reasignar un número de prueba a otro negocio = mover este valor.
  phone_number_id text unique,
  wa_token        text not null default '',
  app_secret      text not null default '',
  plantilla       text not null default 'recordatorio',
  plantilla_lang  text not null default 'es',
  system_prompt   text,             -- null = personalidad por defecto
  modulos         text[],           -- null = todos los módulos
  faq             text,
  created_at      timestamptz not null default now()
);

create table contacts (
  tenant_id       bigint not null references tenants on delete cascade,
  wa_id           text not null,
  name            text,
  last_inbound_at timestamptz,
  primary key (tenant_id, wa_id)
);

create table messages (
  id         bigint generated always as identity primary key,
  tenant_id  bigint not null references tenants on delete cascade,
  wa_id      text not null,
  role       text not null check (role in ('user', 'assistant')),
  content    text not null,
  created_at timestamptz not null default now()
);
create index messages_conv_idx on messages (tenant_id, wa_id, id desc);

-- ids de mensaje de Meta ya procesados (Meta reintenta webhooks); el wamid es único global.
create table processed (msg_id text primary key, created_at timestamptz not null default now());

create table reminders (
  id         bigint generated always as identity primary key,
  tenant_id  bigint not null references tenants on delete cascade,
  wa_id      text not null,
  text       text not null,
  due_at     timestamptz not null,
  created_at timestamptz not null default now(),
  status     text not null default 'pending' check (status in ('pending', 'sent', 'failed', 'cancelled')),
  sent_at    timestamptz
);
create index reminders_due_idx on reminders (due_at) where status = 'pending';

-- La API pública de Supabase (roles anon/authenticated) no debe ver nada de esto:
-- RLS sin políticas = acceso denegado. El backend usa la conexión directa (rol postgres), que no pasa por RLS.
alter table tenants   enable row level security;
alter table contacts  enable row level security;
alter table messages  enable row level security;
alter table processed enable row level security;
alter table reminders enable row level security;
