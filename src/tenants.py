"""Negocios (tenants): cada número de WhatsApp pertenece a uno, con su personalidad y sus módulos."""

import logging

from . import config, store

log = logging.getLogger("asistente.tenants")


def by_phone(phone_number_id: str | None) -> dict | None:
    if not phone_number_id:
        return None
    with store.connect() as c:
        return c.execute("SELECT * FROM tenants WHERE phone_number_id = %s", (phone_number_id,)).fetchone()


def get(tenant_id: int) -> dict | None:
    with store.connect() as c:
        return c.execute("SELECT * FROM tenants WHERE id = %s", (tenant_id,)).fetchone()


def ensure_personal() -> None:
    """Crea o actualiza el negocio "personal" con las credenciales del .env (así lo de siempre sigue andando)."""
    if not config.WHATSAPP_PHONE_NUMBER_ID:
        log.warning("Sin WHATSAPP_PHONE_NUMBER_ID: no se configura el negocio 'personal'")
        return
    with store.connect() as c:
        # Si el número estaba asignado a otro negocio (p. ej. una demo), vuelve al personal.
        c.execute("UPDATE tenants SET phone_number_id = NULL WHERE phone_number_id = %s AND slug <> 'personal'",
                  (config.WHATSAPP_PHONE_NUMBER_ID,))
        c.execute(
            "INSERT INTO tenants (slug, nombre, tipo, phone_number_id, wa_token, app_secret, plantilla, plantilla_lang) "
            "VALUES ('personal', 'Asistente personal', 'personal', %s, %s, %s, %s, %s) "
            "ON CONFLICT (slug) DO UPDATE SET phone_number_id = excluded.phone_number_id, wa_token = excluded.wa_token, "
            "app_secret = excluded.app_secret, plantilla = excluded.plantilla, plantilla_lang = excluded.plantilla_lang",
            (config.WHATSAPP_PHONE_NUMBER_ID, config.WHATSAPP_TOKEN, config.WHATSAPP_APP_SECRET,
             config.WHATSAPP_REMINDER_TEMPLATE, config.WHATSAPP_TEMPLATE_LANG),
        )


def ensure_demo() -> None:
    """El número de prueba de Meta es el de las demos: nace en el negocio "demo" y luego se reasigna en la base
    (p. ej. a la barbería). Al arrancar solo se refrescan sus credenciales; no se le quita a quien lo tenga."""
    if not config.WHATSAPP_DEMO_PHONE_NUMBER_ID:
        return
    phone, creds = config.WHATSAPP_DEMO_PHONE_NUMBER_ID, (config.WHATSAPP_TOKEN, config.WHATSAPP_APP_SECRET)
    with store.connect() as c:
        # misma app de Meta que el número personal → mismo token y App Secret
        c.execute("UPDATE tenants SET wa_token = %s, app_secret = %s WHERE phone_number_id = %s", (*creds, phone))
        c.execute(
            "INSERT INTO tenants (slug, nombre, tipo, phone_number_id, wa_token, app_secret, requiere_registro) "
            "SELECT 'demo', 'Demo', 'demo', %s, %s, %s, true WHERE NOT EXISTS (SELECT 1 FROM tenants WHERE phone_number_id = %s) "
            "ON CONFLICT (slug) DO UPDATE SET phone_number_id = excluded.phone_number_id, "
            "wa_token = excluded.wa_token, app_secret = excluded.app_secret",
            (phone, *creds, phone),
        )
