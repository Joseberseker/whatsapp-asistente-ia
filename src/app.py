import asyncio
import json
import logging
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from . import agent, api, config, dashboard, registro, store, tenants, whatsapp
from .modules import reminders

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
for noisy in ("httpx", "httpx2"):  # evita loguear la URL de cada request
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("asistente")


@asynccontextmanager
async def lifespan(app: FastAPI):
    tenants.ensure_personal()
    tenants.ensure_demo()
    task = asyncio.create_task(reminders.loop())
    yield
    task.cancel()


app = FastAPI(title="WhatsApp Asistente IA", lifespan=lifespan)
app.include_router(dashboard.router)
app.include_router(api.router)
# El dashboard React corre en otro origen (Vite) y manda el token en Authorization, no cookies.
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/dashboard")


@app.get("/webhook")
def verify(request: Request):
    """Handshake que hace Meta al configurar el webhook."""
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and config.WHATSAPP_VERIFY_TOKEN and q.get("hub.verify_token") == config.WHATSAPP_VERIFY_TOKEN:
        log.info("Webhook verificado por Meta")
        return Response(q.get("hub.challenge", ""), media_type="text/plain")
    log.warning("Verificación de webhook rechazada (verify_token no coincide)")
    raise HTTPException(403)


def reply(tenant: dict, wa_id: str, text: str, buttons: list | None = None, lista: list | None = None,
          boton: str = "Ver opciones") -> None:
    if buttons:
        whatsapp.send_buttons(tenant, wa_id, text, buttons)
    elif lista:
        whatsapp.send_list(tenant, wa_id, text, boton, lista)
    else:
        whatsapp.send_text(tenant, wa_id, text)
    opciones = [o[1] for o in (buttons or lista or [])]
    # las opciones quedan en el historial: la IA sabe qué ofreció cuando el usuario toca una
    store.record_outbound(tenant["id"], wa_id, text + (f"\n[Opciones: {' | '.join(opciones)}]" if opciones else ""))


def handle_message(tenant: dict, msg: dict) -> None:
    if not store.first_time(msg["id"]):
        log.info("Mensaje %s duplicado, se ignora", msg["id"])
        return
    log.info("← [%s] %s (%s) %s: %s", tenant["slug"], msg["from"], msg["name"], msg["type"], msg["text"])
    try:
        whatsapp.mark_read_typing(tenant, msg["id"])
    except Exception:
        log.warning("No se pudo mostrar 'escribiendo…'", exc_info=True)  # no debe impedir la respuesta
    store.record_inbound(tenant["id"], msg["from"], msg["name"], msg["text"] or f"[{msg['type']}]", msg.get("phone"))
    if store.modo(tenant["id"], msg["from"]) == "humano":
        log.info("Conversación en modo humano: la IA no responde")
        return
    if msg["text"] is None:
        reply(tenant, msg["from"], "Por ahora solo entiendo mensajes de texto 🙂")
        return
    if tenant["requiere_registro"]:
        paso = registro.handle(tenant, msg["from"], msg.get("reply_id") or msg["text"])
        if paso is not None:  # aún registrándose: responde el registro, no la IA
            reply(tenant, msg["from"], **paso)
            return
    try:
        answer = agent.reply(tenant, msg["from"])
    except Exception:
        log.exception("Falló el agente (Gemini)")
        answer = "Uy, tuve un problema técnico procesando tu mensaje 😅 ¿Me lo envías de nuevo en un momento?"
    reply(tenant, msg["from"], **answer) if isinstance(answer, dict) else reply(tenant, msg["from"], answer)


def _safe_handle(tenant: dict, msg: dict) -> None:
    try:
        handle_message(tenant, msg)
    except Exception:
        log.exception("Error procesando mensaje %s", msg["id"])


@app.post("/webhook")
async def receive(request: Request, background: BackgroundTasks):
    body = await request.body()
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(400)
    log.debug("Webhook payload: %s", payload)
    msgs = whatsapp.parse_messages(payload)
    if not msgs:
        log.debug("Webhook sin mensajes (status de entrega/lectura)")
    # Todas las apps de Meta apuntan aquí: el número que recibió el mensaje dice de qué negocio es,
    # y la firma se valida con el App Secret de ESE negocio antes de hacer nada.
    jobs = []
    for msg in msgs:
        tenant = tenants.by_phone(msg["phone_number_id"])
        if tenant is None:
            # 200 igual: si no, Meta reintenta por días. Se ignora sin tocar nada.
            log.warning("Mensaje para el número %s, que no está asignado a ningún negocio", msg["phone_number_id"])
            continue
        if not whatsapp.valid_signature(tenant["app_secret"], body, request.headers.get("X-Hub-Signature-256")):
            log.warning("POST /webhook con firma inválida para '%s': revisa su app_secret", tenant["slug"])
            raise HTTPException(401)
        jobs.append((tenant, msg))
    # Responder 200 rápido: Meta reintenta si tardamos, el trabajo va en segundo plano.
    for tenant, msg in jobs:
        background.add_task(_safe_handle, tenant, msg)
    return {"ok": True}
