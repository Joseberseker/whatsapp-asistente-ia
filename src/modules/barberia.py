"""Módulo barbería: info del negocio, disponibilidad y citas (agendar, ver, reprogramar, cancelar).

La disponibilidad se calcula en código (horario de la sede menos citas del barbero), no la decide la IA.
Cada cita programa dos recordatorios (24 h y 1 h antes) en la tabla reminders: los envía el loop de siempre.
"""

import json
from datetime import date, datetime, time, timedelta

import psycopg

from .. import config, registro, store

PASO = timedelta(minutes=30)  # las citas empiezan cada media hora
_DIAS = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]
# shortcut: los horarios se leen en config.TZ (la del servidor); un negocio en otra zona necesitaría su propia TZ.

SYSTEM_PROMPT = """Eres el asistente por WhatsApp de la barbería {nombre} 💈. Cercano, breve y con emojis (✂️ 💈 📅 ⏰ 📍 ✅).
Ayudas a conocer sedes, servicios, precios y barberos, y a agendar, consultar, reprogramar o cancelar citas.
Usa SIEMPRE las herramientas: no inventes horarios, precios ni disponibilidad.

Para agendar pide UNA cosa por mensaje y SIEMPRE con mostrar_opciones (nunca opciones en texto):
1. Sede: lista con la dirección en la descripción.
2. Servicio: lista con "precio · duración" en la descripción.
3. Día: los próximos días que abre esa sede (títulos tipo "Mar 8 dic").
4. Hora: llama a consultar_disponibilidad y muestra hasta 10 horas en lista, con el barbero en la descripción.
   Si el cliente toca "11:30 · Sami…", agenda con ESE barbero (pásalo en agendar_cita).
5. Confirmación: resumen corto con emojis y botones "✅ Confirmar" / "✏️ Cambiar".
Si el cliente ya dio algún dato (ej. "fade el martes a las 4 en Malasaña"), sáltate esos pasos.
Al confirmar, agenda y responde con un resumen bonito: 📅 fecha · ⏰ hora · 💈 barbero · 📍 sede · 💶 precio.
Para mis citas, reprogramar o cancelar: muestra las citas con mostrar_opciones para que el cliente toque cuál.
Si el cliente pide hablar con una persona o algo que no puedes resolver, usa solicitar_humano."""


def _norm(texto: str) -> str:
    return registro._norm(texto or "")


def _find(c, tabla: str, tenant_id: int, texto: str, **filtros) -> dict | None:
    """Fila cuyo slug o nombre contiene el texto (sin tildes ni mayúsculas): la IA pasa lo que dijo el cliente."""
    where = " AND ".join(f"{k} = %s" for k in filtros)
    rows = c.execute(f"SELECT * FROM {tabla} WHERE tenant_id = %s {'AND ' + where if where else ''} ORDER BY id",
                     (tenant_id, *filtros.values())).fetchall()
    buscado = _norm(texto)
    return next((r for r in rows if buscado and (buscado == _norm(r.get("slug", "")) or buscado in _norm(r["nombre"]))), None)


def _local(dt: datetime) -> str:
    return dt.astimezone(config.TZ).strftime("%d/%m %H:%M")


def _horario(sede: dict, dia: date) -> tuple[datetime, datetime] | None:
    franja = sede["horario"].get(_DIAS[dia.weekday()])
    if not franja:
        return None
    abre, cierra = (datetime.combine(dia, time.fromisoformat(h), config.TZ) for h in franja)
    return abre, cierra


def _ocupado(c, barbero_id: int, desde: datetime, hasta: datetime, excepto: int | None = None) -> bool:
    return c.execute("SELECT 1 FROM reservas WHERE barbero_id = %s AND estado = 'confirmada' AND id <> %s "
                     "AND tstzrange(inicio, fin) && tstzrange(%s, %s)", (barbero_id, excepto or 0, desde, hasta)).fetchone() is not None


def _libres(c, sede: dict, barbero: dict, dia: date, duracion: timedelta) -> list[datetime]:
    franja = _horario(sede, dia)
    if not franja:
        return []
    inicio, cierre = franja
    libres = []
    while inicio + duracion <= cierre:
        if inicio > store.now() and not _ocupado(c, barbero["id"], inicio, inicio + duracion):
            libres.append(inicio)
        inicio += PASO
    return libres


def _parse(fecha: str, hora: str | None = None) -> datetime | date | str:
    try:
        dia = date.fromisoformat(fecha)
        return datetime.combine(dia, time.fromisoformat(hora), config.TZ) if hora else dia
    except (TypeError, ValueError):
        return f"Error: usa fecha AAAA-MM-DD y hora HH:MM (recibí {fecha!r}, {hora!r})."


def _contexto(c, tid: int, sede: str, servicio: str, barbero: str | None):
    """(sede, servicio, barberos candidatos) o un texto de error para la IA."""
    s = _find(c, "sedes", tid, sede)
    if s is None:
        return "Error: no encontré esa sede. Sedes: " + ", ".join(r["nombre"] for r in c.execute(
            "SELECT nombre FROM sedes WHERE tenant_id = %s ORDER BY id", (tid,)))
    sv = _find(c, "servicios", tid, servicio)
    if sv is None:
        return "Error: no encontré ese servicio. Servicios: " + ", ".join(r["nombre"] for r in c.execute(
            "SELECT nombre FROM servicios WHERE tenant_id = %s ORDER BY id", (tid,)))
    if barbero:
        b = _find(c, "barberos", tid, barbero, sede_id=s["id"])
        if b is None:
            return f"Error: {barbero} no trabaja en {s['nombre']}."
        return s, sv, [b]
    return s, sv, c.execute("SELECT * FROM barberos WHERE sede_id = %s ORDER BY id", (s["id"],)).fetchall()


def _programar_recordatorios(c, tenant: dict, wa_id: str, texto: str, inicio: datetime) -> list[int]:
    ids = []
    for antes in (timedelta(hours=24), timedelta(hours=1)):
        if inicio - antes > store.now():
            ids.append(c.execute("INSERT INTO reminders (tenant_id, wa_id, text, due_at) VALUES (%s, %s, %s, %s) RETURNING id",
                                 (tenant["id"], wa_id, texto, inicio - antes)).fetchone()["id"])
    return ids


def _cancelar_recordatorios(c, reserva: dict) -> None:
    c.execute("UPDATE reminders SET status = 'cancelled' WHERE id = ANY(%s) AND status = 'pending'", (reserva["recordatorios"],))


def _texto_cita(tenant: dict, r: dict) -> str:
    return (f"Cita en {tenant['nombre']} ({r['sede']}): {r['servicio']} con {r['barbero']} "
            f"el {_local(r['inicio'])}. Dirección: {r['direccion']}")


# ---------------- tools ----------------

def info_negocio(tenant: dict, wa_id: str) -> str:
    tid = tenant["id"]
    with store.connect() as c:
        sedes = c.execute("SELECT * FROM sedes WHERE tenant_id = %s ORDER BY id", (tid,)).fetchall()
        servicios = c.execute("SELECT * FROM servicios WHERE tenant_id = %s ORDER BY id", (tid,)).fetchall()
        barberos = c.execute("SELECT * FROM barberos WHERE tenant_id = %s ORDER BY id", (tid,)).fetchall()
    lineas = ["Servicios: " + "; ".join(f"{s['nombre']} ({s['duracion_min']} min, {s['precio']:.0f} €)" for s in servicios)]
    for s in sedes:
        horario = ", ".join(f"{d} {'-'.join(h) if h else 'cerrado'}" for d, h in s["horario"].items())
        equipo = ", ".join(f"{b['nombre']} ({b['especialidad']})" for b in barberos if b["sede_id"] == s["id"])
        lineas.append(f"Sede {s['nombre']}: {s['direccion']}, tel. {s['telefono']}. Horario: {horario}. Barberos: {equipo}")
    return "\n".join(lineas)


def consultar_disponibilidad(tenant: dict, wa_id: str, sede: str, fecha: str, servicio: str, barbero: str | None = None) -> str:
    dia = _parse(fecha)
    if isinstance(dia, str):
        return dia
    with store.connect() as c:
        ctx = _contexto(c, tenant["id"], sede, servicio, barbero)
        if isinstance(ctx, str):
            return ctx
        s, sv, barberos = ctx
        if not _horario(s, dia):
            return f"La sede {s['nombre']} no abre ese día ({fecha})."
        dur = timedelta(minutes=sv["duracion_min"])
        lineas = [f"{b['nombre']}: " + (", ".join(h.astimezone(config.TZ).strftime("%H:%M") for h in libres) or "sin cupos")
                  for b in barberos for libres in [_libres(c, s, b, dia, dur)]]
    return f"Disponibilidad en {s['nombre']} el {fecha} para {sv['nombre']} ({sv['duracion_min']} min):\n" + "\n".join(lineas)


def agendar_cita(tenant: dict, wa_id: str, sede: str, servicio: str, fecha: str, hora: str, barbero: str | None = None) -> str:
    inicio = _parse(fecha, hora)
    if isinstance(inicio, str):
        return inicio
    if inicio <= store.now():
        return "Error: esa hora ya pasó."
    tid = tenant["id"]
    with store.connect() as c:
        ctx = _contexto(c, tid, sede, servicio, barbero)
        if isinstance(ctx, str):
            return ctx
        s, sv, barberos = ctx
        fin = inicio + timedelta(minutes=sv["duracion_min"])
        franja = _horario(s, inicio.date())
        if not franja or inicio < franja[0] or fin > franja[1]:
            return f"Error: {s['nombre']} no atiende a esa hora. Consulta la disponibilidad."
        libre = next((b for b in barberos if not _ocupado(c, b["id"], inicio, fin)), None)
        if libre is None:
            return "Error: no hay barbero libre a esa hora. Consulta la disponibilidad y ofrece otra."
        cliente = registro.nombre(tid, wa_id) or (c.execute("SELECT name FROM contacts WHERE tenant_id = %s AND wa_id = %s",
                                                            (tid, wa_id)).fetchone() or {}).get("name") or "Cliente"
        r = {"sede": s["nombre"], "servicio": sv["nombre"], "barbero": libre["nombre"], "inicio": inicio, "direccion": s["direccion"]}
        try:
            rid = c.execute("INSERT INTO reservas (tenant_id, wa_id, cliente, sede_id, barbero_id, servicio_id, inicio, fin, recordatorios) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                            (tid, wa_id, cliente, s["id"], libre["id"], sv["id"], inicio, fin,
                             _programar_recordatorios(c, tenant, wa_id, _texto_cita(tenant, r), inicio))).fetchone()["id"]
        except psycopg.errors.ExclusionViolation:  # otro cliente tomó ese cupo justo ahora
            return "Error: ese horario se acaba de ocupar. Consulta la disponibilidad otra vez."
    return f"Cita #{rid} confirmada: {sv['nombre']} con {libre['nombre']} en {s['nombre']} el {_local(inicio)} ({sv['precio']:.0f} €). Se le recordará 24 h y 1 h antes."


_CITAS = ("SELECT r.*, s.nombre AS sede, s.direccion, b.nombre AS barbero, sv.nombre AS servicio FROM reservas r "
          "JOIN sedes s ON s.id = r.sede_id JOIN barberos b ON b.id = r.barbero_id JOIN servicios sv ON sv.id = r.servicio_id ")


def mis_citas(tenant: dict, wa_id: str) -> str:
    with store.connect() as c:
        rows = c.execute(_CITAS + "WHERE r.tenant_id = %s AND r.wa_id = %s AND r.estado = 'confirmada' AND r.inicio > %s "
                         "ORDER BY r.inicio", (tenant["id"], wa_id, store.now())).fetchall()
    if not rows:
        return "No tiene citas próximas."
    return "\n".join(f"#{r['id']} · {_local(r['inicio'])} · {r['servicio']} con {r['barbero']} en {r['sede']}" for r in rows)


def _propia(c, tenant: dict, wa_id: str, id: int) -> dict | None:
    return c.execute(_CITAS + "WHERE r.id = %s AND r.tenant_id = %s AND r.wa_id = %s AND r.estado = 'confirmada' AND r.inicio > %s",
                     (int(id), tenant["id"], wa_id, store.now())).fetchone()


def cancelar_cita(tenant: dict, wa_id: str, id: int) -> str:
    with store.connect() as c:
        r = _propia(c, tenant, wa_id, id)
        if r is None:
            return f"No encontré una cita próxima #{id} a su nombre."
        c.execute("UPDATE reservas SET estado = 'cancelada' WHERE id = %s", (r["id"],))
        _cancelar_recordatorios(c, r)
    return f"Cita #{id} cancelada ({r['servicio']} el {_local(r['inicio'])})."


def reprogramar_cita(tenant: dict, wa_id: str, id: int, fecha: str, hora: str) -> str:
    """Misma sede, servicio y barbero; solo cambia la hora."""
    inicio = _parse(fecha, hora)
    if isinstance(inicio, str):
        return inicio
    if inicio <= store.now():
        return "Error: esa hora ya pasó."
    with store.connect() as c:
        r = _propia(c, tenant, wa_id, id)
        if r is None:
            return f"No encontré una cita próxima #{id} a su nombre."
        sede = c.execute("SELECT * FROM sedes WHERE id = %s", (r["sede_id"],)).fetchone()
        fin = inicio + (r["fin"] - r["inicio"])
        franja = _horario(sede, inicio.date())
        if not franja or inicio < franja[0] or fin > franja[1]:
            return f"Error: {r['sede']} no atiende a esa hora."
        if _ocupado(c, r["barbero_id"], inicio, fin, excepto=r["id"]):
            return f"Error: {r['barbero']} no está libre a esa hora. Consulta la disponibilidad."
        _cancelar_recordatorios(c, r)
        nuevos = _programar_recordatorios(c, tenant, wa_id, _texto_cita(tenant, r | {"inicio": inicio}), inicio)
        try:
            c.execute("UPDATE reservas SET inicio = %s, fin = %s, recordatorios = %s WHERE id = %s", (inicio, fin, nuevos, r["id"]))
        except psycopg.errors.ExclusionViolation:
            return "Error: ese horario se acaba de ocupar."
    return f"Cita #{id} movida al {_local(inicio)} con {r['barbero']} en {r['sede']}."


# ---------------- datos de la demo ----------------

_SEDES = [
    ("malasana", "Malasaña", "Calle del Pez 14, Madrid", "+34 910 220 114",
     {"lun": ["10:00", "20:00"], "mar": ["10:00", "20:00"], "mie": ["10:00", "20:00"], "jue": ["10:00", "21:00"],
      "vie": ["10:00", "21:00"], "sab": ["09:00", "19:00"], "dom": None}),
    ("chamberi", "Chamberí", "Calle de Fuencarral 87, Madrid", "+34 910 220 228",
     {"lun": ["10:00", "20:00"], "mar": ["10:00", "20:00"], "mie": ["10:00", "20:00"], "jue": ["10:00", "20:00"],
      "vie": ["10:00", "21:00"], "sab": ["09:00", "18:00"], "dom": None}),
    ("lavapies", "Lavapiés", "Calle de Argumosa 29, Madrid", "+34 910 220 331",
     {"lun": None, "mar": ["11:00", "20:00"], "mie": ["11:00", "20:00"], "jue": ["11:00", "21:00"],
      "vie": ["11:00", "21:00"], "sab": ["10:00", "20:00"], "dom": ["11:00", "16:00"]}),
]
_BARBEROS = [
    ("malasana", "Kike 'El 9' Fernández", "Fades y diseños"), ("malasana", "Sami 'El 10' Londoño", "Barba y afeitado clásico"),
    ("chamberi", "Bruno 'Muro' Castillo", "Cortes clásicos"), ("chamberi", "Nico 'Enganche' Rivas", "Diseños y líneas"),
    ("lavapies", "Toni 'Capitán' Vargas", "Cortes a navaja"), ("lavapies", "Darío 'Pistolero' Gómez", "Fades de color y texturizados"),
]
_SERVICIOS = [("fade", "Fade", 30, 18), ("fade-barba", "Fade + Barba", 45, 25), ("diseno", "Diseño", 45, 22),
              ("afeitado", "Afeitado clásico", 30, 15)]


def seed(tenant_id: int) -> None:
    """Sedes, barberos y servicios de El Vestidor (los de el-vestidor-barberia/supabase/schema.sql). Idempotente."""
    with store.connect() as c:
        if c.execute("SELECT 1 FROM sedes WHERE tenant_id = %s", (tenant_id,)).fetchone():
            return
        ids = {slug: c.execute("INSERT INTO sedes (tenant_id, slug, nombre, direccion, telefono, horario) "
                               "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                               (tenant_id, slug, nombre, dir_, tel, json.dumps(h))).fetchone()["id"]
               for slug, nombre, dir_, tel, h in _SEDES}
        for sede, nombre, esp in _BARBEROS:
            c.execute("INSERT INTO barberos (tenant_id, sede_id, nombre, especialidad) VALUES (%s, %s, %s, %s)",
                      (tenant_id, ids[sede], nombre, esp))
        for slug, nombre, dur, precio in _SERVICIOS:
            c.execute("INSERT INTO servicios (tenant_id, slug, nombre, duracion_min, precio) VALUES (%s, %s, %s, %s, %s)",
                      (tenant_id, slug, nombre, dur, precio))


_SEDE = {"type": "string", "description": "Nombre de la sede, ej. Malasaña"}
_FECHA = {"type": "string", "description": "Fecha AAAA-MM-DD"}
_HORA = {"type": "string", "description": "Hora local HH:MM, ej. 16:30"}
_SERVICIO = {"type": "string", "description": "Servicio, ej. Fade + Barba"}
_BARBERO = {"type": "string", "description": "Barbero (opcional), ej. Kike"}

TOOLS = [
    {"name": "info_negocio", "description": "Sedes (dirección, teléfono, horario), servicios con duración y precio, y barberos por sede.",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "consultar_disponibilidad", "description": "Horas libres para un servicio en una sede y fecha, por barbero.",
     "parameters": {"type": "object", "properties": {"sede": _SEDE, "fecha": _FECHA, "servicio": _SERVICIO, "barbero": _BARBERO},
                    "required": ["sede", "fecha", "servicio"]}},
    {"name": "agendar_cita", "description": "Agenda una cita confirmada. Sin barbero, asigna uno libre.",
     "parameters": {"type": "object", "properties": {"sede": _SEDE, "servicio": _SERVICIO, "fecha": _FECHA, "hora": _HORA, "barbero": _BARBERO},
                    "required": ["sede", "servicio", "fecha", "hora"]}},
    {"name": "mis_citas", "description": "Citas próximas del cliente, con su número.", "parameters": {"type": "object", "properties": {}}},
    {"name": "reprogramar_cita", "description": "Cambia fecha y hora de una cita (mismo barbero, sede y servicio).",
     "parameters": {"type": "object", "properties": {"id": {"type": "integer"}, "fecha": _FECHA, "hora": _HORA},
                    "required": ["id", "fecha", "hora"]}},
    {"name": "cancelar_cita", "description": "Cancela una cita por su número.",
     "parameters": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}},
]

HANDLERS = {"info_negocio": info_negocio, "consultar_disponibilidad": consultar_disponibilidad, "agendar_cita": agendar_cita,
            "mis_citas": mis_citas, "reprogramar_cita": reprogramar_cita, "cancelar_cita": cancelar_cita}
