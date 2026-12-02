-- Quién (usuario de Supabase Auth) administra qué negocio desde el dashboard.

create table memberships (
  user_id    uuid not null,
  tenant_id  bigint not null references tenants on delete cascade,
  rol        text not null default 'admin' check (rol in ('admin', 'operador')),
  created_at timestamptz not null default now(),
  primary key (user_id, tenant_id)
);

-- En Supabase el usuario vive en auth.users; en el Postgres de CI ese esquema no existe.
do $$
begin
  if to_regclass('auth.users') is not null then
    alter table memberships add foreign key (user_id) references auth.users (id) on delete cascade;
  end if;
end $$;

alter table memberships enable row level security;
