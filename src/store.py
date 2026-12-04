"""Persistencia en Postgres (Supabase): contactos, mensajes, ids procesados. Todo por tenant."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row

from . import config

MAX_HISTORY = 20
WINDOW = timedelta(hours=24)  # ventana de servicio de WhatsApp


def now() -> datetime:
    return datetime.now(timezone.utc)


@contextmanager
def connect():
    # shortcut: una conexión por operación; pasar a psycopg_pool si sube el tráfico.
    with psycopg.connect(config.DATABASE_URL, row_factory=dict_row) as conn:
        yield conn


def first_time(msg_id: str) -> bool:
    """True solo la primera vez que vemos este id (Meta puede reenviar el mismo webhook)."""
    with connect() as c:
        return c.execute("INSERT INTO processed (msg_id) VALUES (%s) ON CONFLICT DO NOTHING", (msg_id,)).rowcount == 1


def record_inbound(tenant_id: int, wa_id: str, name: str, text: str, telefono: str | None = None) -> None:
    ts = now()
    with connect() as c:
        c.execute(
            "INSERT INTO contacts (tenant_id, wa_id, name, last_inbound_at, telefono) VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT (tenant_id, wa_id) DO UPDATE SET name = excluded.name, last_inbound_at = excluded.last_inbound_at, "
            "telefono = COALESCE(excluded.telefono, contacts.telefono)",
            (tenant_id, wa_id, name, ts, telefono),
        )
        c.execute("INSERT INTO messages (tenant_id, wa_id, role, content, created_at) VALUES (%s, %s, 'user', %s, %s)",
                  (tenant_id, wa_id, text, ts))


def record_outbound(tenant_id: int, wa_id: str, text: str, role: str = "assistant") -> dict:
    with connect() as c:
        return c.execute("INSERT INTO messages (tenant_id, wa_id, role, content) VALUES (%s, %s, %s, %s) "
                         "RETURNING id, role, content, created_at", (tenant_id, wa_id, role, text)).fetchone()


def telefono(tenant_id: int, wa_id: str) -> str | None:
    with connect() as c:
        row = c.execute("SELECT telefono FROM contacts WHERE tenant_id = %s AND wa_id = %s", (tenant_id, wa_id)).fetchone()
    return row["telefono"] if row else None


def modo(tenant_id: int, wa_id: str) -> str:
    """'bot' (responde la IA) o 'humano' (responde un operador desde el dashboard)."""
    with connect() as c:
        row = c.execute("SELECT modo FROM contacts WHERE tenant_id = %s AND wa_id = %s", (tenant_id, wa_id)).fetchone()
    return row["modo"] if row else "bot"


def set_modo(tenant_id: int, wa_id: str, modo: str) -> bool:
    with connect() as c:
        return c.execute("UPDATE contacts SET modo = %s WHERE tenant_id = %s AND wa_id = %s",
                         (modo, tenant_id, wa_id)).rowcount == 1


def history(tenant_id: int, wa_id: str, limit: int = MAX_HISTORY) -> list[dict]:
    with connect() as c:
        rows = c.execute("SELECT role, content FROM messages WHERE tenant_id = %s AND wa_id = %s ORDER BY id DESC LIMIT %s",
                         (tenant_id, wa_id, limit)).fetchall()
    return list(reversed(rows))


def in_window(tenant_id: int, wa_id: str, at: datetime | None = None) -> bool:
    """¿Podemos mandar texto libre? Solo si el usuario escribió en las últimas 24 h."""
    with connect() as c:
        row = c.execute("SELECT last_inbound_at FROM contacts WHERE tenant_id = %s AND wa_id = %s",
                        (tenant_id, wa_id)).fetchone()
    if not row or not row["last_inbound_at"]:
        return False
    return (at or now()) - row["last_inbound_at"] < WINDOW
