"""Módulo de recordatorios: la IA los crea, lista y cancela; un loop los envía al vencer."""

import asyncio
import logging
from datetime import datetime, timedelta

from .. import config, store, tenants, whatsapp

log = logging.getLogger("asistente.reminders")


def _local(dt: datetime) -> str:
    return dt.astimezone(config.TZ).strftime("%d/%m %H:%M")


def create(tenant: dict, wa_id: str, texto: str, fecha_hora: str | None = None, en_minutos: float | None = None) -> str:
    # Los tiempos relativos se calculan aquí: la IA se equivoca sumando horas (se ancla en horas del historial).
    if en_minutos is not None:
        due = store.now().replace(microsecond=0) + timedelta(minutes=float(en_minutos))
    elif fecha_hora:
        try:
            due = datetime.fromisoformat(fecha_hora)
        except ValueError:
            return f"Error: fecha_hora '{fecha_hora}' no tiene formato ISO."
        if due.tzinfo is None:
            due = due.replace(tzinfo=config.TZ)
    else:
        return "Error: indica fecha_hora o en_minutos."
    if due <= store.now():
        ahora = store.now().astimezone(config.TZ).strftime("%Y-%m-%d %H:%M")
        return f"Error: esa fecha ya pasó (ahora son las {ahora}). Recalcula a partir de esta hora."
    with store.connect() as c:
        rid = c.execute("INSERT INTO reminders (tenant_id, wa_id, text, due_at) VALUES (%s, %s, %s, %s) RETURNING id",
                        (tenant["id"], wa_id, texto, due)).fetchone()["id"]
    return f"Recordatorio #{rid} creado para el {_local(due)}."


def list_pending(tenant: dict, wa_id: str) -> str:
    with store.connect() as c:
        rows = c.execute("SELECT id, text, due_at FROM reminders WHERE tenant_id = %s AND wa_id = %s AND status = 'pending' "
                         "ORDER BY due_at", (tenant["id"], wa_id)).fetchall()
    if not rows:
        return "No hay recordatorios pendientes."
    return "\n".join(f"#{r['id']} · {_local(r['due_at'])} · {r['text']}" for r in rows)


def cancel(tenant: dict, wa_id: str, id: int) -> str:
    with store.connect() as c:
        n = c.execute("UPDATE reminders SET status = 'cancelled' "
                      "WHERE id = %s AND tenant_id = %s AND wa_id = %s AND status = 'pending'",
                      (int(id), tenant["id"], wa_id)).rowcount
    return f"Recordatorio #{id} cancelado." if n else f"No encontré un recordatorio pendiente #{id}."


def send_due() -> int:
    """Envía los recordatorios vencidos. Texto libre si hay ventana de 24 h, si no plantilla aprobada."""
    with store.connect() as c:
        due = c.execute("SELECT id, tenant_id, wa_id, text FROM reminders WHERE status = 'pending' AND due_at <= %s",
                        (store.now(),)).fetchall()
    for r in due:
        log.info("Enviando recordatorio #%s a %s", r["id"], r["wa_id"])
        status = "sent"
        try:
            tenant = tenants.get(r["tenant_id"])
            if store.in_window(tenant["id"], r["wa_id"]):
                whatsapp.send_text(tenant, r["wa_id"], f"⏰ Recordatorio: {r['text']}")
            else:
                whatsapp.send_template(tenant, r["wa_id"], tenant["plantilla"], tenant["plantilla_lang"], [r["text"]])
            store.record_outbound(tenant["id"], r["wa_id"], f"⏰ Recordatorio: {r['text']}")
        except Exception:
            log.exception("No se pudo enviar el recordatorio #%s", r["id"])
            status = "failed"  # no reintentar en bucle: queda visible en el dashboard
        with store.connect() as c:
            c.execute("UPDATE reminders SET status = %s, sent_at = %s WHERE id = %s", (status, store.now(), r["id"]))
    return len(due)


async def loop(every: int = 30) -> None:
    while True:
        try:
            await asyncio.to_thread(send_due)
        except Exception:
            log.exception("Fallo en el loop de recordatorios")
        await asyncio.sleep(every)


TOOLS = [
    {
        "name": "crear_recordatorio",
        "description": "Programa un recordatorio que se le enviará al usuario por WhatsApp. "
                       "Para tiempos relativos ('en 10 minutos', 'en 2 horas') usa en_minutos; "
                       "para una hora o fecha concreta ('a las 9', 'mañana 15:30') usa fecha_hora.",
        "parameters": {"type": "object", "properties": {
            "texto": {"type": "string", "description": "Qué hay que recordar, redactado breve."},
            "en_minutos": {"type": "number", "description": "Minutos desde ahora, ej. 10 o 120."},
            "fecha_hora": {"type": "string", "description": "Fecha y hora local en ISO 8601, ej. 2026-11-26T09:00"},
        }, "required": ["texto"]},
    },
    {
        "name": "listar_recordatorios",
        "description": "Lista los recordatorios pendientes del usuario.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "cancelar_recordatorio",
        "description": "Cancela un recordatorio pendiente por su número.",
        "parameters": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
    },
]

HANDLERS = {"crear_recordatorio": create, "listar_recordatorios": list_pending, "cancelar_recordatorio": cancel}
