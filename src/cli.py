"""Tareas de administración por consola.

    python -m src.cli acceso correo@dominio.com personal [--rol operador]
    python -m src.cli barberia                  # crea la barbería El Vestidor con sus datos de demo
    python -m src.cli numero-demo el-vestidor   # el número de prueba de Meta pasa a atender ese negocio

Da acceso al dashboard de un negocio a un usuario ya creado en Supabase Auth
(regístralo en el Studio de Supabase o desde el login del dashboard).
"""

import argparse

from . import config, store
from .modules import barberia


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


def crear_barberia(slug: str = "el-vestidor", nombre: str = "El Vestidor") -> str:
    with store.connect() as c:
        tid = c.execute(
            "INSERT INTO tenants (slug, nombre, tipo, modulos, requiere_registro, system_prompt) "
            "VALUES (%s, %s, 'barberia', %s, true, %s) ON CONFLICT (slug) DO UPDATE SET modulos = excluded.modulos, "
            "system_prompt = excluded.system_prompt RETURNING id",
            (slug, nombre, ["barberia", "handoff"], barberia.SYSTEM_PROMPT.format(nombre=nombre))).fetchone()["id"]
    barberia.seed(tid)
    return f"Barbería '{slug}' lista (negocio #{tid}). Asígnale el número con: python -m src.cli numero-demo {slug}"


def numero_demo(slug: str) -> str:
    """Reasignar el número de demo = moverlo de fila. Las credenciales se copian de quien lo tenía."""
    phone = config.WHATSAPP_DEMO_PHONE_NUMBER_ID
    if not phone:
        raise SystemExit("Falta WHATSAPP_DEMO_PHONE_NUMBER_ID en el .env")
    with store.connect() as c:
        if c.execute("SELECT 1 FROM tenants WHERE slug = %s", (slug,)).fetchone() is None:
            raise SystemExit(f"No existe el negocio '{slug}'.")
        c.execute("UPDATE tenants SET phone_number_id = NULL WHERE phone_number_id = %s AND slug <> %s", (phone, slug))
        c.execute("UPDATE tenants SET phone_number_id = %s, wa_token = %s, app_secret = %s WHERE slug = %s",
                  (phone, config.WHATSAPP_TOKEN, config.WHATSAPP_APP_SECRET, slug))
    return f"El número de demo ahora atiende a '{slug}'."


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m src.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    acceso = sub.add_parser("acceso", help="dar acceso a un negocio en el dashboard")
    acceso.add_argument("email")
    acceso.add_argument("negocio", help="slug del negocio, ej. personal")
    acceso.add_argument("--rol", choices=["admin", "operador"], default="admin")
    sub.add_parser("barberia", help="crear la barbería de demo (El Vestidor)")
    numero = sub.add_parser("numero-demo", help="asignar el número de prueba de Meta a un negocio")
    numero.add_argument("negocio")
    args = parser.parse_args(argv)
    if args.cmd == "acceso":
        print(grant(args.email, args.negocio, args.rol))
    elif args.cmd == "barberia":
        print(crear_barberia())
    else:
        print(numero_demo(args.negocio))


if __name__ == "__main__":
    main()
