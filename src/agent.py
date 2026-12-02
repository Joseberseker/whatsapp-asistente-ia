"""Agente conversacional: Gemini + historial + function calling sobre las tools de los módulos."""

import logging
import time
from datetime import datetime

from google import genai
from google.genai import types

from . import config, modules, registro, store

log = logging.getLogger("asistente.agent")
MAX_TOOL_ROUNDS = 4

SYSTEM = """Eres un asistente por WhatsApp, cordial y breve (máximo 3-4 líneas, sin markdown pesado).
Responde en el idioma del usuario.
Usa las herramientas disponibles cuando el usuario pida algo que ellas resuelven; no inventes resultados.
Si algo no lo puedes hacer, dilo claramente."""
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


def reply(tenant: dict, wa_id: str) -> str:
    """Genera la respuesta al último mensaje (ya guardado en store) de este contacto, con la personalidad del negocio."""
    contents = [types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part(text=m["content"])])
                for m in store.history(tenant["id"], wa_id)]
    system = (tenant.get("system_prompt") or SYSTEM) + NOW.format(
        now=datetime.now(config.TZ).strftime("%A %Y-%m-%d %H:%M"), tz=config.TZ.key)
    if tenant.get("requiere_registro") and (nombre := registro.nombre(tenant["id"], wa_id)):
        system += f"\nEl cliente ya está registrado y se llama {nombre}; trátalo por su nombre."
    tools, handlers = modules.enabled(tenant)
    for _ in range(MAX_TOOL_ROUNDS):
        t0 = time.monotonic()
        resp = _generate(contents, system, tools)
        log.info("%s respondió en %.1fs%s", resp.model_version or "Gemini", time.monotonic() - t0,
                 f" con tools {[c.name for c in resp.function_calls]}" if resp.function_calls else "")
        if not resp.function_calls:
            return (resp.text or "").strip() or "Perdón, no entendí. ¿Me lo repites?"
        contents.append(resp.candidates[0].content)
        contents.append(types.Content(role="user", parts=[
            # el id enlaza cada resultado con su llamada (los modelos Gemini 3 lo exigen)
            types.Part(function_response=types.FunctionResponse(id=c.id, name=c.name, response={"result": _run_tool(handlers, tenant, wa_id, c)}))
            for c in resp.function_calls
        ]))
    return "Perdón, me enredé con esa solicitud. ¿Puedes intentarlo de otra forma?"
