"""Agente conversacional: Gemini + historial + function calling sobre las tools de los módulos."""

import logging
import re
import time
from datetime import datetime

from google import genai
from google.genai import types

from . import config, modules, registro, store

log = logging.getLogger("asistente.agent")
MAX_TOOL_ROUNDS = 4

SYSTEM = """Eres un asistente por WhatsApp, cordial y breve (máximo 3-4 líneas).
Responde en el idioma del usuario.
Usa las herramientas disponibles cuando el usuario pida algo que ellas resuelven; no inventes resultados.
Si algo no lo puedes hacer, dilo claramente."""

# Estilo WhatsApp, común a todos los negocios: la demo debe verse como un producto, no como texto plano.
ESTILO = """
Formato WhatsApp: usa emojis con gusto, *negrita* con un asterisco y viñetas cortas (•). Nada de párrafos largos ni markdown de títulos (#).
Cuando el usuario deba ELEGIR algo (opciones, sí/no, sede, servicio, hora, confirmar), no las escribas en texto:
llama a mostrar_opciones; con 3 opciones o menos salen como botones y con más como lista (máximo 10)."""

# Tool de interfaz, disponible para todos los negocios: el agente la intercepta y la convierte en botones o lista.
UI_TOOL = {
    "name": "mostrar_opciones",
    "description": "Responde al usuario con opciones tocables de WhatsApp en vez de texto. Úsala SIEMPRE que el usuario deba elegir. "
                   "Es tu respuesta final de ese turno.",
    "parameters": {"type": "object", "properties": {
        "texto": {"type": "string", "description": "Mensaje breve con emojis que acompaña las opciones"},
        "opciones": {"type": "array", "maxItems": 10, "items": {"type": "object", "properties": {
            "titulo": {"type": "string", "description": "Máx. 20 caracteres si son 3 o menos (botones); máx. 24 en lista"},
            "descripcion": {"type": "string", "description": "Opcional, solo en listas: detalle corto (precio, duración…)"},
        }, "required": ["titulo"]}},
        "boton": {"type": "string", "description": "Solo listas: texto del botón que abre la lista, máx. 20 caracteres, ej. 'Ver horas'"},
    }, "required": ["texto", "opciones"]},
}
NOW = "\nAhora es {now} (zona horaria {tz})."

_client = None


def _models() -> list[tuple[str, int]]:
    """(modelo, timeout en s): el principal y luego los de respaldo, cada uno con su propia cuota."""
    fallbacks = [m.strip() for m in config.GEMINI_FALLBACK_MODELS.split(",") if m.strip()]
    return [(config.GEMINI_MODEL, 20)] + [(m, 45) for m in fallbacks]


def _generate(contents, system: str, tools: list[dict]) -> types.GenerateContentResponse:
    global _client
    _client = _client or genai.Client(api_key=config.GEMINI_API_KEY)
    decls = [types.FunctionDeclaration(name=t["name"], description=t["description"],
                                       parameters_json_schema=t["parameters"]) for t in tools]
    error = None
    for model, timeout in _models():
        try:
            return _client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    tools=[types.Tool(function_declarations=decls)] if decls else None,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    # sin timeout el SDK puede esperar indefinidamente; sin reintentos, pasamos al respaldo de inmediato
                    http_options=types.HttpOptions(timeout=timeout * 1000, retry_options=types.HttpRetryOptions(attempts=1)),
                ),
            )
        except Exception as e:  # 429 cuota, 503 saturado, timeout...
            log.warning("Modelo %s falló (%s), probando el siguiente", model, str(e)[:160])
            error = e
    raise error


def _run_tool(handlers: dict, tenant: dict, wa_id: str, call: types.FunctionCall) -> str:
    fn = handlers.get(call.name)  # solo las del negocio: la IA no puede invocar tools de otro módulo
    if fn is None:
        return f"Error: la herramienta {call.name} no existe."
    try:
        result = fn(tenant, wa_id, **(call.args or {}))
        log.info("Tool %s(%s) → %s", call.name, call.args, result)
        return result
    except Exception as e:  # el error vuelve a la IA para que se lo explique al usuario
        log.exception("Tool %s falló", call.name)
        return f"Error: {e}"


def _opciones(args: dict) -> dict:
    """Convierte la llamada a mostrar_opciones en la respuesta interactiva que entiende app.reply (límites de Meta)."""
    ops = [o for o in (args.get("opciones") or []) if (o.get("titulo") or "").strip()][:10]
    texto = (args.get("texto") or "").strip() or "Elige una opción 👇"
    if not ops:
        return {"text": texto}
    if len(ops) <= 3:
        return {"text": texto, "buttons": [(f"op{i}", o["titulo"].strip()[:20]) for i, o in enumerate(ops)]}
    return {"text": texto, "boton": (args.get("boton") or "Ver opciones")[:20],
            "lista": [(f"op{i}", o["titulo"].strip()[:24], (o.get("descripcion") or "")[:72]) for i, o in enumerate(ops)]}


# El historial guarda las opciones ofrecidas como "[Opciones: a | b]"; a veces el modelo imita ese formato
# en vez de llamar a mostrar_opciones. Se rescata y se envía como botones/lista de verdad.
_OPCIONES_EN_TEXTO = re.compile(r"\s*\[Opciones:\s*(.+?)\]\s*$", re.S)


def _texto_final(texto: str) -> str | dict:
    m = _OPCIONES_EN_TEXTO.search(texto)
    if not m:
        return texto
    return _opciones({"texto": texto[:m.start()], "opciones": [{"titulo": o.strip()} for o in m.group(1).split("|")]})


def reply(tenant: dict, wa_id: str) -> str | dict:
    """Genera la respuesta al último mensaje (ya guardado en store) de este contacto, con la personalidad del negocio.
    Devuelve texto, o {"text", "buttons" | "lista"} si la IA eligió responder con opciones tocables."""
    contents = [types.Content(role="user" if m["role"] == "user" else "model", parts=[types.Part(text=m["content"])])
                for m in store.history(tenant["id"], wa_id)]
    system = (tenant.get("system_prompt") or SYSTEM) + ESTILO + NOW.format(
        now=datetime.now(config.TZ).strftime("%A %Y-%m-%d %H:%M"), tz=config.TZ.key)
    if tenant.get("requiere_registro") and (nombre := registro.nombre(tenant["id"], wa_id)):
        system += f"\nEl cliente ya está registrado y se llama {nombre}; trátalo por su nombre."
    tools, handlers = modules.enabled(tenant)
    tools = [*tools, UI_TOOL]
    for _ in range(MAX_TOOL_ROUNDS):
        t0 = time.monotonic()
        resp = _generate(contents, system, tools)
        log.info("%s respondió en %.1fs%s", resp.model_version or "Gemini", time.monotonic() - t0,
                 f" con tools {[c.name for c in resp.function_calls]}" if resp.function_calls else "")
        if not resp.function_calls:
            return _texto_final((resp.text or "").strip() or "Perdón, no entendí. ¿Me lo repites?")
        ui = next((c for c in resp.function_calls if c.name == UI_TOOL["name"]), None)
        if ui is not None:  # respuesta final con botones/lista; las demás tools del turno igual se ejecutan
            for c in resp.function_calls:
                if c is not ui:
                    _run_tool(handlers, tenant, wa_id, c)
            log.info("Respuesta con opciones: %s", ui.args)
            return _opciones(ui.args or {})
        contents.append(resp.candidates[0].content)
        contents.append(types.Content(role="user", parts=[
            # el id enlaza cada resultado con su llamada (los modelos Gemini 3 lo exigen)
            types.Part(function_response=types.FunctionResponse(id=c.id, name=c.name, response={"result": _run_tool(handlers, tenant, wa_id, c)}))
            for c in resp.function_calls
        ]))
    return "Perdón, me enredé con esa solicitud. ¿Puedes intentarlo de otra forma?"
