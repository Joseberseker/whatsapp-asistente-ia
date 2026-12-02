"""Registro de clientes antes de hablar con el bot.

Conversacional y determinista (en código, no con la IA): WhatsApp Flows requiere el negocio verificado.
El paso actual vive en la tabla clientes, así que un reinicio no pierde el avance.
"""

import re
import unicodedata

from . import store

TIPOS = {"1": ("CC", "Cédula de ciudadanía"), "2": ("CE", "Cédula de extranjería"), "3": ("TI", "Tarjeta de identidad"),
         "4": ("PA", "Pasaporte"), "5": ("PPT", "Permiso por protección temporal"), "6": ("NIT", "NIT")}
_SOLO_DIGITOS = {"CC", "TI", "PPT", "NIT"}
_SI = {"si", "s", "acepto", "ok", "dale", "claro"}
_NO = {"no", "n"}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)

PREGUNTAS = {
    "consentimiento": "Antes de empezar necesito registrarte 📝\n\nPara atenderte guardaremos tu tipo y número de "
                      "documento, nombre y correo, y los usaremos solo para gestionar tus solicitudes con {negocio}, "
                      "según la Ley 1581 de 2012 (habeas data). Puedes pedir que los actualicemos o eliminemos.\n\n"
                      "¿Autorizas el tratamiento de tus datos? Responde *SÍ* o *NO*.",
    "tipo_documento": "¿Cuál es tu tipo de documento? Responde con el número:\n"
                      + "\n".join(f"{n}. {nombre}" for n, (_, nombre) in TIPOS.items()),
    "numero_documento": "¿Cuál es tu número de documento?",
    "nombre": "¿Cuál es tu nombre completo?",
    "email": "¿Cuál es tu correo electrónico?",
}


def _norm(text: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return sin_tildes.strip().lower().rstrip(".!")


def _get(tenant_id: int, wa_id: str) -> dict | None:
    with store.connect() as c:
        return c.execute("SELECT * FROM clientes WHERE tenant_id = %s AND wa_id = %s", (tenant_id, wa_id)).fetchone()


def _set(tenant_id: int, wa_id: str, **campos) -> None:
    cols = ", ".join(f"{k} = %s" for k in campos)
    with store.connect() as c:
        c.execute(f"UPDATE clientes SET {cols} WHERE tenant_id = %s AND wa_id = %s", (*campos.values(), tenant_id, wa_id))


def nombre(tenant_id: int, wa_id: str) -> str | None:
    """Nombre del cliente si ya terminó el registro."""
    cliente = _get(tenant_id, wa_id)
    return cliente["nombre"] if cliente and cliente["paso"] == "listo" else None


def _resumen(c: dict) -> str:
    return (f"Confirma tus datos:\n• Documento: {c['tipo_documento']} {c['numero_documento']}\n"
            f"• Nombre: {c['nombre']}\n• Correo: {c['email']}\n\n¿Están correctos? Responde *SÍ* o *NO*.")


def handle(tenant: dict, wa_id: str, text: str) -> str | None:
    """Avanza el registro con este mensaje. Devuelve la respuesta del registro, o None si ya está registrado."""
    tid = tenant["id"]
    cliente = _get(tid, wa_id)
    if cliente is None:
        with store.connect() as c:
            c.execute("INSERT INTO clientes (tenant_id, wa_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (tid, wa_id))
        return f"¡Hola! 👋 Bienvenido a {tenant['nombre']}.\n\n" + PREGUNTAS["consentimiento"].format(negocio=tenant["nombre"])
    paso, valor = cliente["paso"], text.strip()

    if paso == "listo":
        return None

    if paso == "consentimiento":
        if _norm(valor) in _SI:
            _set(tid, wa_id, acepto_datos_at=store.now(), paso="tipo_documento")
            return "¡Gracias! " + PREGUNTAS["tipo_documento"]
        if _norm(valor) in _NO:
            return "Entendido. Sin tu autorización no podemos atenderte por este medio. Si cambias de opinión, escribe *SÍ*."
        return "Por favor responde *SÍ* o *NO*. " + PREGUNTAS["consentimiento"].format(negocio=tenant["nombre"])

    if paso == "tipo_documento":
        elegido = TIPOS.get(_norm(valor), (None,))[0] or next(
            (code for code, _ in TIPOS.values() if code.lower() == _norm(valor)), None)
        if not elegido:
            return "No reconocí esa opción. " + PREGUNTAS["tipo_documento"]
        _set(tid, wa_id, tipo_documento=elegido, paso="numero_documento")
        return PREGUNTAS["numero_documento"]

    if paso == "numero_documento":
        numero = re.sub(r"[\s.\-]", "", valor).upper()
        valido = (numero.isdigit() and 5 <= len(numero) <= 11) if cliente["tipo_documento"] in _SOLO_DIGITOS \
            else (numero.isalnum() and 5 <= len(numero) <= 12)
        if not valido:
            return f"Ese número no parece un {cliente['tipo_documento']} válido. " + PREGUNTAS["numero_documento"]
        with store.connect() as c:
            dueño = c.execute("SELECT wa_id FROM clientes WHERE tenant_id = %s AND tipo_documento = %s "
                              "AND numero_documento = %s", (tid, cliente["tipo_documento"], numero)).fetchone()
        if dueño and dueño["wa_id"] != wa_id:
            return "Ese documento ya está registrado con otro WhatsApp. Si es un error, escríbenos por otro canal."
        _set(tid, wa_id, numero_documento=numero, paso="nombre")
        return PREGUNTAS["nombre"]

    if paso == "nombre":
        limpio = " ".join(valor.split())
        if not (3 <= len(limpio) <= 80 and all(ch.isalpha() or ch in " '-" for ch in limpio)):
            return "Escribe tu nombre solo con letras, por favor. " + PREGUNTAS["nombre"]
        _set(tid, wa_id, nombre=limpio.title(), paso="email")
        return PREGUNTAS["email"]

    if paso == "email":
        if not _EMAIL.match(valor):
            return "Ese correo no parece válido (ej. nombre@correo.com). " + PREGUNTAS["email"]
        _set(tid, wa_id, email=valor.lower(), paso="confirmar")
        return _resumen(_get(tid, wa_id))

    # paso == "confirmar"
    if _norm(valor) in _SI:
        _set(tid, wa_id, paso="listo", registrado_at=store.now())
        return f"¡Listo, {cliente['nombre'].split()[0]}! Ya estás registrado ✅ ¿En qué te puedo ayudar?"
    if _norm(valor) in _NO:
        _set(tid, wa_id, paso="tipo_documento")
        return "Vamos de nuevo. " + PREGUNTAS["tipo_documento"]
    return "Responde *SÍ* si los datos están bien o *NO* para corregirlos.\n\n" + _resumen(cliente)
