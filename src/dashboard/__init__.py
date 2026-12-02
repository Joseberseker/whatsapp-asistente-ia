"""Dashboard de operación: métricas, conversaciones y recordatorios. Protegido con HTTP Basic."""

import secrets
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates

from .. import config, store

security = HTTPBasic()
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def auth(creds: HTTPBasicCredentials = Depends(security)) -> None:
    # Sin contraseña configurada no se abre: el dashboard queda expuesto por el mismo túnel que el webhook.
    ok = bool(config.DASHBOARD_PASSWORD) and secrets.compare_digest(creds.username, config.DASHBOARD_USER) \
        and secrets.compare_digest(creds.password, config.DASHBOARD_PASSWORD)
    if not ok:
        raise HTTPException(401, headers={"WWW-Authenticate": "Basic"})


router = APIRouter(prefix="/dashboard", dependencies=[Depends(auth)])


def _local(dt: datetime | None) -> str:
    return dt.astimezone(config.TZ).strftime("%d/%m %H:%M") if dt else "—"


templates.env.filters["local"] = _local


def _data() -> dict:
    # shortcut: muestra todos los negocios juntos; el selector de negocio llega con el dashboard React (fase C).
    with store.connect() as c:
        status = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) AS n FROM reminders GROUP BY status")}
        per_day = c.execute(
            "SELECT to_char(created_at AT TIME ZONE %s, 'YYYY-MM-DD') AS day, COUNT(*) AS n FROM messages "
            "GROUP BY day ORDER BY day DESC LIMIT 7", (config.TZ.key,)
        ).fetchall()
        contacts = c.execute(
            "SELECT c.tenant_id, t.slug, c.wa_id, c.name, c.last_inbound_at, "
            "(SELECT content FROM messages m WHERE m.tenant_id = c.tenant_id AND m.wa_id = c.wa_id "
            " ORDER BY id DESC LIMIT 1) AS last "
            "FROM contacts c JOIN tenants t ON t.id = c.tenant_id ORDER BY c.last_inbound_at DESC NULLS LAST"
        ).fetchall()
        rems = c.execute("SELECT * FROM reminders ORDER BY due_at DESC LIMIT 50").fetchall()
        active = c.execute("SELECT COUNT(*) AS n FROM contacts WHERE last_inbound_at >= %s",
                           (store.now() - timedelta(hours=24),)).fetchone()["n"]
        total_msgs = c.execute("SELECT COUNT(*) AS n FROM messages").fetchone()["n"]
    per_day = list(reversed(per_day))
    peak = max((r["n"] for r in per_day), default=1)
    return {
        "metrics": {"Mensajes totales": total_msgs, "Contactos activos (24 h)": active,
                    "Recordatorios pendientes": status.get("pending", 0), "Recordatorios enviados": status.get("sent", 0),
                    "Envíos fallidos": status.get("failed", 0)},
        "per_day": [{"day": r["day"][5:], "n": r["n"], "pct": round(100 * r["n"] / peak)} for r in per_day],
        "contacts": contacts, "reminders": rems,
    }


@router.get("")
def index(request: Request):
    return templates.TemplateResponse(request, "index.html", _data())


@router.get("/parcial")
def partial(request: Request):
    return templates.TemplateResponse(request, "_panel.html", _data())


@router.get("/chat/{tenant_id}/{wa_id}")
def chat(request: Request, tenant_id: int, wa_id: str):
    with store.connect() as c:
        contact = c.execute("SELECT * FROM contacts WHERE tenant_id = %s AND wa_id = %s", (tenant_id, wa_id)).fetchone()
        msgs = c.execute("SELECT role, content, created_at FROM messages WHERE tenant_id = %s AND wa_id = %s "
                         "ORDER BY id DESC LIMIT 100", (tenant_id, wa_id)).fetchall()
    if contact is None:
        raise HTTPException(404)
    return templates.TemplateResponse(request, "chat.html", {"contact": contact, "messages": list(reversed(msgs)),
                                                             "in_window": store.in_window(tenant_id, wa_id)})
