-- Barbería (El Vestidor): sedes, barberos, servicios y reservas por negocio.
create extension if not exists btree_gist;  -- para la restricción anti doble reserva

create table sedes (
  id        bigint generated always as identity primary key,
  tenant_id bigint not null references tenants on delete cascade,
  slug      text not null,
  nombre    text not null,
  direccion text not null,
  telefono  text not null,
  horario   jsonb not null,  -- {"lun": ["10:00","20:00"], ..., "dom": null}
  unique (tenant_id, slug)
);

create table barberos (
  id           bigint generated always as identity primary key,
  tenant_id    bigint not null references tenants on delete cascade,
  sede_id      bigint not null references sedes on delete cascade,
  nombre       text not null,
  especialidad text not null
);

create table servicios (
  id           bigint generated always as identity primary key,
  tenant_id    bigint not null references tenants on delete cascade,
  slug         text not null,
  nombre       text not null,
  duracion_min int not null check (duracion_min > 0),
  precio       numeric(10, 2) not null,
  unique (tenant_id, slug)
);

create table reservas (
  id            bigint generated always as identity primary key,
  tenant_id     bigint not null references tenants on delete cascade,
  wa_id         text not null,
  cliente       text not null,
  sede_id       bigint not null references sedes,
  barbero_id    bigint not null references barberos,
  servicio_id   bigint not null references servicios,
  inicio        timestamptz not null,
  fin           timestamptz not null check (fin > inicio),
  estado        text not null default 'confirmada' check (estado in ('confirmada', 'cancelada')),
  recordatorios bigint[] not null default '{}',  -- ids en reminders (24 h y 1 h antes)
  created_at    timestamptz not null default now(),
  -- Un barbero no puede tener dos citas confirmadas que se crucen, aunque lleguen a la vez.
  exclude using gist (barbero_id with =, tstzrange(inicio, fin) with &&) where (estado = 'confirmada')
);
create index reservas_cliente_idx on reservas (tenant_id, wa_id, inicio);

alter table sedes     enable row level security;
alter table barberos  enable row level security;
alter table servicios enable row level security;
alter table reservas  enable row level security;
