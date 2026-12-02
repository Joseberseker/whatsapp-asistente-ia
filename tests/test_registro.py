import json

import pytest

from src import app as app_module, registro, store, whatsapp
from tests.conftest import inbound


@pytest.fixture
def negocio(tenant):
    with store.connect() as c:
        c.execute("UPDATE tenants SET requiere_registro = true, nombre = 'El Vestidor' WHERE id = 1")
    return tenant | {"requiere_registro": True, "nombre": "El Vestidor"}


def _conversar(negocio, *mensajes, wa_id="CO.1"):
    return [registro.handle(negocio, wa_id, m) for m in mensajes]


def test_flujo_completo_con_correcciones(negocio):
    r = _conversar(negocio, "hola", "quizás", "sí", "9", "1", "12a", "1.020.304.050", "J0se", "jose  luis ahumada",
                   "jose@", "Jose@Correo.com", "talvez", "si")
    assert "Bienvenido a El Vestidor" in r[0] and "Ley 1581" in r[0]
    assert r[1].startswith("Por favor responde")
    assert "tipo de documento" in r[2]
    assert r[3].startswith("No reconocí")
    assert "número de documento" in r[4]
    assert "no parece un CC válido" in r[5]
    assert "nombre completo" in r[6]
    assert r[7].startswith("Escribe tu nombre solo con letras")
    assert "correo" in r[8]
    assert "no parece válido" in r[9]
    assert "CC 1020304050" in r[10] and "Jose Luis Ahumada" in r[10] and "jose@correo.com" in r[10]
    assert r[11].startswith("Responde *SÍ*")
    assert r[12].startswith("¡Listo, Jose!")
    assert registro.handle(negocio, "CO.1", "¿qué horarios tienen?") is None  # ya registrado: pasa a la IA
    assert registro.nombre(1, "CO.1") == "Jose Luis Ahumada"
    with store.connect() as c:
        cli = c.execute("SELECT * FROM clientes").fetchone()
    assert cli["acepto_datos_at"] and cli["registrado_at"]


def test_sin_autorizacion_no_avanza(negocio):
    r = _conversar(negocio, "hola", "no", "dime los precios")
    assert "Sin tu autorización" in r[1] and r[2].startswith("Por favor responde")
    assert registro.nombre(1, "CO.1") is None


def test_corregir_datos_y_documento_duplicado(negocio):
    _conversar(negocio, "hola", "si", "PA", "ab12345", "Ana", "ana@x.co")
    assert registro.handle(negocio, "CO.1", "no").startswith("Vamos de nuevo")
    _conversar(negocio, "1", "1020304050", "Ana Ruiz", "ana@x.co", "si")
    assert registro.nombre(1, "CO.1") == "Ana Ruiz"
    otro = _conversar(negocio, "hola", "si", "cc", "1020304050", wa_id="CO.2")
    assert "ya está registrado con otro WhatsApp" in otro[-1]


def test_webhook_no_llama_a_la_ia_hasta_registrarse(monkeypatch, negocio):
    sent, ia = [], []
    monkeypatch.setattr(whatsapp, "mark_read_typing", lambda t, mid: None)
    monkeypatch.setattr(whatsapp, "send_text", lambda t, to, body: sent.append(body))
    monkeypatch.setattr(app_module.agent, "reply", lambda t, wa_id: ia.append(wa_id) or "respuesta IA")
    for i, texto in enumerate(["hola", "si", "1", "1020304050", "Jose", "j@x.co", "si", "precios?"]):
        app_module.handle_message(negocio, whatsapp.parse_messages(json.loads(inbound(texto, msg_id=f"wamid.{i}")))[0])
    assert ia == ["56911111111"] and sent[-1] == "respuesta IA"
    assert "Bienvenido" in sent[0]


def test_negocio_sin_registro_va_directo_a_la_ia(monkeypatch, tenant):
    sent = []
    monkeypatch.setattr(whatsapp, "mark_read_typing", lambda t, mid: None)
    monkeypatch.setattr(whatsapp, "send_text", lambda t, to, body: sent.append(body))
    monkeypatch.setattr(app_module.agent, "reply", lambda t, wa_id: "respuesta IA")
    app_module.handle_message(tenant, whatsapp.parse_messages(json.loads(inbound("hola")))[0])
    assert sent == ["respuesta IA"]
