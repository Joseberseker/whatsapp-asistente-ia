"""Cliente mínimo de la WhatsApp Cloud API: firma del webhook, parseo y envío."""

import hashlib
import hmac
import logging

import httpx

from . import config, store

log = logging.getLogger("asistente.whatsapp")


def valid_signature(app_secret: str, body: bytes, header: str | None) -> bool:
    """Meta firma cada POST con HMAC-SHA256 del App Secret de la app (header X-Hub-Signature-256)."""
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def _user(obj: dict, bsuid_key: str, phone_key: str) -> str:
    # Si el usuario tiene nombre de usuario, Meta puede omitir el teléfono; la BSUID (ej. "CO.3130…") viene siempre.
    # Preferirla mantiene estable la conversación aunque a veces llegue también el teléfono.
    return obj.get(bsuid_key) or obj[phone_key]


def _recipient(tenant: dict, to: str) -> dict:
    """Los teléfonos van en "to"; las BSUID (prefijo de país + punto) en "recipient".
    Si conocemos el teléfono de esa BSUID se usa: los números de prueba de Meta rechazan BSUID (error 131030)."""
    if "." not in to:
        return {"to": to}
    telefono = store.telefono(tenant["id"], to) if tenant.get("id") else None
    return {"to": telefono} if telefono else {"recipient": to}


def parse_messages(payload: dict) -> list[dict]:
    """Extrae los mensajes entrantes con el número que los recibió. Ignora los status (sent/delivered/read)."""
    out = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            names = {_user(c, "user_id", "wa_id"): c.get("profile", {}).get("name", "") for c in value.get("contacts", [])}
            for m in value.get("messages", []):
                text, reply_id = (m["text"]["body"] if m.get("type") == "text" else None), None
                if m.get("type") == "interactive":  # el usuario tocó un botón o eligió de una lista
                    choice = m["interactive"].get("button_reply") or m["interactive"].get("list_reply") or {}
                    # la descripción de una fila de lista también cuenta (ej. "11:30 · Sami"): sin ella se pierde el barbero
                    text = " · ".join(x for x in (choice.get("title"), choice.get("description")) if x) or None
                    reply_id = choice.get("id")
                sender = _user(m, "from_user_id", "from")
                out.append({"id": m["id"], "from": sender, "name": names.get(sender, ""), "phone": m.get("from"),
                            "type": m.get("type"), "text": text, "reply_id": reply_id,
                            "phone_number_id": value.get("metadata", {}).get("phone_number_id")})
    return out


def _post(tenant: dict, payload: dict) -> dict:
    """Envía desde el número del negocio, con su token."""
    r = httpx.post(
        f"{config.GRAPH_API_URL}/{tenant['phone_number_id']}/messages",
        headers={"Authorization": f"Bearer {tenant['wa_token']}"},
        json={"messaging_product": "whatsapp", **payload},
        timeout=15,
    )
    if r.is_error:
        # Meta explica el motivo en el cuerpo (token, número no autorizado, plantilla...)
        log.error("Graph API %s → %s", r.status_code, r.text)
    r.raise_for_status()
    return r.json()


def send_text(tenant: dict, to: str, body: str) -> dict:
    log.info("→ [%s] %s texto: %s", tenant["slug"], to, body[:120])
    return _post(tenant, {**_recipient(tenant, to), "type": "text", "text": {"body": body}})


def send_buttons(tenant: dict, to: str, body: str, buttons: list[tuple[str, str]]) -> dict:
    """Hasta 3 botones de respuesta (id, título de máx. 20 caracteres)."""
    log.info("→ [%s] %s botones %s: %s", tenant["slug"], to, [t for _, t in buttons], body[:80])
    return _post(tenant, {**_recipient(tenant, to), "type": "interactive", "interactive": {
        "type": "button", "body": {"text": body},
        "action": {"buttons": [{"type": "reply", "reply": {"id": i, "title": t}} for i, t in buttons]}}})


def send_list(tenant: dict, to: str, body: str, button: str, rows: list[tuple[str, str]]) -> dict:
    """Lista desplegable de hasta 10 opciones: (id, título de máx. 24 caracteres[, descripción de máx. 72])."""
    log.info("→ [%s] %s lista %s: %s", tenant["slug"], to, [r[1] for r in rows], body[:80])
    return _post(tenant, {**_recipient(tenant, to), "type": "interactive", "interactive": {
        "type": "list", "body": {"text": body},
        "action": {"button": button, "sections": [{"title": "Opciones", "rows": [{"id": r[0], "title": r[1], **({"description": r[2]} if len(r) > 2 and r[2] else {})} for r in rows]}]}}})


def mark_read_typing(tenant: dict, message_id: str) -> None:
    """Marca el mensaje como leído y muestra "escribiendo…" hasta que respondamos (máx. 25 s)."""
    _post(tenant, {"status": "read", "message_id": message_id, "typing_indicator": {"type": "text"}})


def send_template(tenant: dict, to: str, name: str, lang: str, params: list[str] | None = None) -> dict:
    log.info("→ [%s] %s plantilla %s/%s %s", tenant["slug"], to, name, lang, params)
    template = {"name": name, "language": {"code": lang}}
    if params:
        template["components"] = [{"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}]
    return _post(tenant, {**_recipient(tenant, to), "type": "template", "template": template})
