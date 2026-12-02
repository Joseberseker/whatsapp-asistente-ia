"""Traspaso a un humano: la IA pasa la conversación a un operador, que responde desde el dashboard."""

from .. import store

TOOLS = [{
    "name": "solicitar_humano",
    "description": "Pasa la conversación a una persona del equipo. Úsala si el usuario pide hablar con un humano/asesor, "
                   "está molesto, o pide algo que no puedes resolver con tus herramientas.",
    "parameters": {"type": "object", "properties": {"motivo": {"type": "string", "description": "Por qué se pasa, en pocas palabras"}}},
}]


def solicitar_humano(tenant: dict, wa_id: str, motivo: str = "") -> str:
    store.set_modo(tenant["id"], wa_id, "humano")
    return "Listo: una persona del equipo continuará la conversación. Avísale al usuario que pronto le responderán."


HANDLERS = {"solicitar_humano": solicitar_humano}
