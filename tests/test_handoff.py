import json
from datetime import timedelta

from src import app as app_module, store, whatsapp
from src.modules import handoff
from tests.conftest import inbound
from tests.test_api import client, token, _auth  # noqa: F401  (_auth: usuario miembro del negocio 1)


def _webhook(monkeypatch, tenant, texto, ia):
    monkeypatch.setattr(whatsapp, "mark_read_typing", lambda t, mid: None)
    monkeypatch.setattr(whatsapp, "send_text", lambda t, to, body: None)
    monkeypatch.setattr(app_module.agent, "reply", lambda t, wa_id: ia.append(wa_id) or "respuesta IA")
    msg = whatsapp.parse_messages(json.loads(inbound(texto)))[0]
    app_module.handle_message(tenant, msg | {"id": f"wamid.{texto}"})
    return msg["from"]


def test_tool_pasa_a_humano_y_la_ia_calla(monkeypatch, tenant):
    ia = []
    wa_id = _webhook(monkeypatch, tenant, "quiero un asesor", ia)
    assert ia == [wa_id]
    handoff.solicitar_humano(tenant, wa_id, motivo="pidió asesor")
    _webhook(monkeypatch, tenant, "¿hola?", ia)
    assert ia == [wa_id]  # la IA no respondió el segundo mensaje
    assert store.history(1, wa_id)[-1]["content"] == "¿hola?"  # pero quedó guardado para el operador


def test_operador_toma_responde_y_devuelve(monkeypatch, tenant):
    enviados = []
    wa_id = _webhook(monkeypatch, tenant, "hola", [])
    monkeypatch.setattr(whatsapp, "send_text", lambda t, to, body: enviados.append((t["wa_token"] is not None, to, body)))
    url = f"/api/negocios/1/conversaciones/{wa_id}"

    assert client.post(f"{url}/mensajes", json={"texto": "hola"}, headers=token()).status_code == 409  # aún es del bot
    assert client.post(f"{url}/tomar", headers=token()).json()["modo"] == "humano"
    r = client.post(f"{url}/mensajes", json={"texto": "Soy Laura, ¿en qué te ayudo?"}, headers=token())
    assert r.status_code == 200 and r.json()["role"] == "operador"
    assert enviados == [(True, wa_id, "Soy Laura, ¿en qué te ayudo?")]
    chat = client.get(url, headers=token()).json()
    assert chat["modo"] == "humano" and chat["mensajes"][-1]["role"] == "operador"
    assert client.get("/api/negocios/1/conversaciones", headers=token()).json()[0]["modo"] == "humano"

    assert client.post(f"{url}/devolver", headers=token()).json()["modo"] == "bot"
    assert store.modo(1, wa_id) == "bot"
    assert client.post("/api/negocios/1/conversaciones/NADIE/tomar", headers=token()).status_code == 404


def test_operador_no_escribe_fuera_de_la_ventana(monkeypatch, tenant):
    wa_id = _webhook(monkeypatch, tenant, "hola", [])
    store.set_modo(1, wa_id, "humano")
    with store.connect() as c:
        c.execute("UPDATE contacts SET last_inbound_at = %s", (store.now() - timedelta(hours=25),))
    r = client.post(f"/api/negocios/1/conversaciones/{wa_id}/mensajes", json={"texto": "hola"}, headers=token())
    assert r.status_code == 409 and "24 h" in r.json()["detail"]
