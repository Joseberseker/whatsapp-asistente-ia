-- Registro de clientes antes de hablar con el bot (conversacional; WhatsApp Flows cuando el negocio esté verificado).

alter table tenants add column requiere_registro boolean not null default false;

create table clientes (
  tenant_id        bigint not null references tenants on delete cascade,
  wa_id            text not null,                 -- teléfono o BSUID
  paso             text not null default 'consentimiento'
                   check (paso in ('consentimiento', 'tipo_documento', 'numero_documento', 'nombre', 'email', 'confirmar', 'listo')),
  tipo_documento   text check (tipo_documento in ('CC', 'CE', 'TI', 'PA', 'PPT', 'NIT')),
  numero_documento text,
  nombre           text,
  email            text,
  acepto_datos_at  timestamptz,                   -- autorización de tratamiento de datos (Ley 1581 de 2012)
  registrado_at    timestamptz,
  created_at       timestamptz not null default now(),
  primary key (tenant_id, wa_id),
  unique (tenant_id, tipo_documento, numero_documento)
);

alter table clientes enable row level security;
