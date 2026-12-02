"""API JSON del dashboard. Login con Supabase Auth: el front manda el access token y aquí se valida el JWT."""

from datetime import timedelta
from functools import lru_cache

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from . import config, store, tenants, whatsapp
from .modules import reminders

router = APIRouter(prefix="/api")

# Columnas públicas del negocio: nunca exponer wa_token ni app_secret.
_TENANT_COLS = "t.id, t.slug, t.nombre, t.tipo, t.modulos, t.requiere_registro, (t.phone_number_id IS NOT NULL) AS con_numero"


@lru_cache
def _jwks() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{config.SUPABASE_URL}/auth/v1/.well-known/jwks.json", cache_keys=True)


def _signing_key(token: str):
    return _jwks().get_signing_key_from_jwt(token).key


def _decode(token: str) -> dict:
    opts = {"audience": "authenticated", "issuer": f"{config.SUPABASE_URL}/auth/v1"}
    if config.SUPABASE_JWT_SECRET:
        return jwt.decode(token, config.SUPABASE_JWT_SECRET, algorithms=["HS256"], **opts)
    return jwt.decode(token, _signing_key(token), algorithms=["RS256", "ES256"], **opts)


def current_user(authorization: str | None = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Falta el token")
    try:
        claims = _decode(authorization.removeprefix("Bearer "))
    except jwt.PyJWTError:
        raise HTTPException(401, "Token inválido o vencido")
    return {"id": claims["sub"], "email": claims.get("email")}


def tenant_access(tenant_id: int, user: dict = Depends(current_user)) -> dict:
    """El negocio, solo si el usuario es miembro. 404 (no 403) para no revelar qué negocios existen."""
    with store.connect() as c:
        row = c.execute(f"SELECT {_TENANT_COLS}, m.rol FROM tenants t JOIN memberships m ON m.tenant_id = t.id "
                        "WHERE t.id = %s AND m.user_id = %s", (tenant_id, user["id"])).fetchone()
    if row is None:
        raise HTTPException(404, "Negocio no encontrado")
    return row


@router.get("/me")
def me(user: dict = Depends(current_user)):
    with store.connect() as c:
        negocios = c.execute(f"SELECT {_TENANT_COLS}, m.rol FROM tenants t JOIN memberships m ON m.tenant_id = t.id "
                             "WHERE m.user_id = %s ORDER BY t.id", (user["id"],)).fetchall()
    return {**user, "negocios": negocios}


@router.get("/negocios/{tenant_id}/resumen")
def resumen(tenant: dict = Depends(tenant_access)):
    tid = tenant["id"]
    with store.connect() as c:
        one = lambda sql, *a: c.execute(sql, (tid, *a)).fetchone()["n"]  # noqa: E731
        estados = {r["status"]: r["n"] for r in c.execute(
            "SELECT status, COUNT(*) AS n FROM reminders WHERE tenant_id = %s GROUP BY status", (tid,))}
        por_dia = c.execute(
            "SELECT to_char(created_at AT TIME ZONE %s, 'YYYY-MM-DD') AS dia, COUNT(*) AS n FROM messages "
            "WHERE tenant_id = %s AND created_at >= %s GROUP BY dia ORDER BY dia",
            (config.TZ.key, tid, store.now() - timedelta(days=7))).fetchall()
        return {
            "negocio": tenant,
            "mensajes": one("SELECT COUNT(*) AS n FROM messages WHERE tenant_id = %s"),
            "contactos": one("SELECT COUNT(*) AS n FROM contacts WHERE tenant_id = %s"),
            "contactos_activos_24h": one("SELECT COUNT(*) AS n FROM contacts WHERE tenant_id = %s AND last_inbound_at >= %s",
                                         store.now() - timedelta(hours=24)),
            "clientes_registrados": one("SELECT COUNT(*) AS n FROM clientes WHERE tenant_id = %s AND paso = 'listo'"),
            "recordatorios": {s: estados.get(s, 0) for s in ("pending", "sent", "failed", "cancelled")},
            "mensajes_por_dia": por_dia,
        }


@router.get("/negocios/{tenant_id}/conversaciones")
def conversaciones(tenant: dict = Depends(tenant_access)):
    with store.connect() as c:
        rows = c.execute(
            "SELECT c.wa_id, c.name, c.last_inbound_at, c.modo, cl.nombre AS cliente, "
            "(SELECT content FROM messages m WHERE m.tenant_id = c.tenant_id AND m.wa_id = c.wa_id "
            " ORDER BY id DESC LIMIT 1) AS ultimo_mensaje "
            "FROM contacts c LEFT JOIN clientes cl ON cl.tenant_id = c.tenant_id AND cl.wa_id = c.wa_id AND cl.paso = 'listo' "
            "WHERE c.tenant_id = %s ORDER BY c.last_inbound_at DESC NULLS LAST", (tenant["id"],)).fetchall()
    corte = store.now() - store.WINDOW
    return [r | {"en_ventana": bool(r["last_inbound_at"] and r["last_inbound_at"] > corte)} for r in rows]


@router.get("/negocios/{tenant_id}/conversaciones/{wa_id}")
def mensajes(wa_id: str, tenant: dict = Depends(tenant_access)):
    with store.connect() as c:
        rows = c.execute("SELECT id, role, content, created_at FROM messages WHERE tenant_id = %s AND wa_id = %s "
                         "ORDER BY id DESC LIMIT 100", (tenant["id"], wa_id)).fetchall()
    if not rows:
        raise HTTPException(404, "Conversación no encontrada")
    return {"wa_id": wa_id, "en_ventana": store.in_window(tenant["id"], wa_id), "modo": store.modo(tenant["id"], wa_id),
            "mensajes": list(reversed(rows))}


def _cambiar_modo(tenant: dict, wa_id: str, modo: str) -> dict:
    if not store.set_modo(tenant["id"], wa_id, modo):
        raise HTTPException(404, "Conversación no encontrada")
    return {"wa_id": wa_id, "modo": modo}


@router.post("/negocios/{tenant_id}/conversaciones/{wa_id}/tomar")
def tomar(wa_id: str, tenant: dict = Depends(tenant_access)):
    """Un operador toma la conversación: la IA deja de responder."""
    return _cambiar_modo(tenant, wa_id, "humano")


@router.post("/negocios/{tenant_id}/conversaciones/{wa_id}/devolver")
def devolver(wa_id: str, tenant: dict = Depends(tenant_access)):
    return _cambiar_modo(tenant, wa_id, "bot")


class Respuesta(BaseModel):
    texto: str = Field(min_length=1, max_length=4096)  # 4096 = límite de un mensaje de texto de WhatsApp


@router.post("/negocios/{tenant_id}/conversaciones/{wa_id}/mensajes")
def responder(wa_id: str, body: Respuesta, tenant: dict = Depends(tenant_access)):
    """El operador escribe al contacto. Solo en modo humano y dentro de la ventana de 24 h (regla de Meta)."""
    if store.modo(tenant["id"], wa_id) != "humano":
        raise HTTPException(409, "Toma la conversación antes de responder")
    if not store.in_window(tenant["id"], wa_id):
        raise HTTPException(409, "La ventana de 24 h está cerrada: WhatsApp solo permite plantillas")
    whatsapp.send_text(tenants.get(tenant["id"]), wa_id, body.texto.strip())  # con credenciales, que la API no expone
    return store.record_outbound(tenant["id"], wa_id, body.texto.strip(), role="operador")


@router.get("/negocios/{tenant_id}/recordatorios")
def recordatorios(estado: str | None = None, tenant: dict = Depends(tenant_access)):
    with store.connect() as c:
        return c.execute("SELECT id, wa_id, text, due_at, status, sent_at, created_at FROM reminders "
                         "WHERE tenant_id = %s AND (%s::text IS NULL OR status = %s) ORDER BY due_at DESC LIMIT 200",
                         (tenant["id"], estado, estado)).fetchall()


@router.post("/negocios/{tenant_id}/recordatorios/{reminder_id}/cancelar")
def cancelar_recordatorio(reminder_id: int, tenant: dict = Depends(tenant_access)):
    with store.connect() as c:
        row = c.execute("SELECT wa_id FROM reminders WHERE id = %s AND tenant_id = %s", (reminder_id, tenant["id"])).fetchone()
    if row is None:
        raise HTTPException(404, "Recordatorio no encontrado")
    return {"resultado": reminders.cancel(tenant, row["wa_id"], reminder_id)}


@router.get("/negocios/{tenant_id}/clientes")
def clientes(tenant: dict = Depends(tenant_access)):
    with store.connect() as c:
        return c.execute("SELECT wa_id, tipo_documento, numero_documento, nombre, email, paso, registrado_at, created_at "
                         "FROM clientes WHERE tenant_id = %s ORDER BY created_at DESC", (tenant["id"],)).fetchall()
