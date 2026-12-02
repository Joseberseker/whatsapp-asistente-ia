"""Módulos de negocio enchufables.

Cada módulo expone:
- TOOLS: declaraciones de función (JSON Schema) que el agente le ofrece a la IA.
- HANDLERS: {nombre: fn(tenant, wa_id, **args) -> str} que ejecuta esa tool.
Agregar un módulo = crear el archivo y sumarlo a MODULES. Cada negocio elige cuáles usa (tenants.modulos).
"""

from . import handoff, reminders

MODULES = {"reminders": reminders, "handoff": handoff}


def enabled(tenant: dict) -> tuple[list[dict], dict]:
    """Tools y handlers de los módulos habilitados para este negocio (modulos NULL = todos)."""
    mods = [m for name, m in MODULES.items() if tenant.get("modulos") is None or name in tenant["modulos"]]
    return [t for m in mods for t in m.TOOLS], {n: fn for m in mods for n, fn in m.HANDLERS.items()}
