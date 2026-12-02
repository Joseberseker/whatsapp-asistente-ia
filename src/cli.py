"""Tareas de administración por consola.

    python -m src.cli acceso correo@dominio.com personal [--rol operador]

Da acceso al dashboard de un negocio a un usuario ya creado en Supabase Auth
(regístralo en el Studio de Supabase o desde el login del dashboard).
"""

import argparse

from . import store


def grant(email: str, slug: str, rol: str = "admin") -> str:
    with store.connect() as c:
        if c.execute("SELECT to_regclass('auth.users') AS t").fetchone()["t"] is None:
            raise SystemExit("Esta base no tiene Supabase Auth (auth.users). ¿Corriste `supabase start`?")
        user = c.execute("SELECT id FROM auth.users WHERE lower(email) = lower(%s)", (email,)).fetchone()
        tenant = c.execute("SELECT id FROM tenants WHERE slug = %s", (slug,)).fetchone()
        if user is None:
            raise SystemExit(f"No existe el usuario {email} en Supabase Auth.")
        if tenant is None:
            raise SystemExit(f"No existe el negocio '{slug}'.")
        c.execute("INSERT INTO memberships (user_id, tenant_id, rol) VALUES (%s, %s, %s) "
                  "ON CONFLICT (user_id, tenant_id) DO UPDATE SET rol = excluded.rol", (user["id"], tenant["id"], rol))
    return f"{email} ahora es {rol} de '{slug}'."


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m src.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    acceso = sub.add_parser("acceso", help="dar acceso a un negocio en el dashboard")
    acceso.add_argument("email")
    acceso.add_argument("negocio", help="slug del negocio, ej. personal")
    acceso.add_argument("--rol", choices=["admin", "operador"], default="admin")
    args = parser.parse_args(argv)
    print(grant(args.email, args.negocio, args.rol))


if __name__ == "__main__":
    main()
