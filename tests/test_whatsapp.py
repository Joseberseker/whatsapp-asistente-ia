import json

from fastapi.testclient import TestClient

from src import app as app_module, store, whatsapp
from tests.conftest import inbound, sign

client = TestClient(app_module.app)


def test_signature():
    body = inbound()
    assert whatsapp.valid_signature("secreto", body, sign(body))
    assert not whatsapp.valid_signature("secreto", body, sign(b"otro"))
    assert not whatsapp.valid_signature("secreto", body, None)
    assert not whatsapp.valid_signature("", body, sign(body, b""))  # negocio sin secreto: nunca válido


def test_parse_ignores_statuses():
    msgs = whatsapp.parse_messages(json.loads(inbound("hola")))
    assert msgs == [{"id": "wamid.1", "from": "56911111111", "name": "Jose", "type": "text", "text": "hola",
                     "reply_id": None, "phone_number_id": "123", "phone": "56911111111"}]
    status = {"entry": [{"changes": [{"value": {"statuses": [{"id": "x", "status": "read"}]}}]}]}
    assert whatsapp.parse_messages(status) == []


def test_username_users_come_with_bsuid_only(monkeypatch, tenant):
    # Payload real de un usuario con nombre de usuario: sin "from" ni "wa_id", solo la BSUID.
    payload = {"entry": [{"changes": [{"value": {
        "metadata": {"phone_number_id": "123"},
        "contacts": [{"profile": {"name": "Jose luis", "username": "jose"}, "user_id": "CO.3130540417327005"}],
        "messages": [{"from_user_id": "CO.3130540417327005", "id": "wamid.B", "type": "text", "text": {"body": "Hola"}}],
    }}]}]}
    msg = whatsapp.parse_messages(payload)[0]
    assert (msg["from"], msg["name"], msg["text"]) == ("CO.3130540417327005", "Jose luis", "Hola")
    calls = []
    monkeypatch.setattr(whatsapp, "_post", lambda t, payload: calls.append(payload) or {})
    whatsapp.send_text(tenant, msg["from"], "hola")
    whatsapp.send_template(tenant, "56911111111", "recordatorio", "es", ["x"])
    assert calls[0]["recipient"] == "CO.3130540417327005" and "to" not in calls[0]
    assert calls[1]["to"] == "56911111111" and "recipient" not in calls[1]



def test_bsuid_with_phone_replies_to_the_phone(monkeypatch, tenant):
    # Payload real del número de prueba: BSUID + teléfono. La conversación sigue siendo la BSUID,
    # pero se responde al teléfono porque el número de prueba rechaza BSUID (131030).
    payload = {"entry": [{"changes": [{"value": {
        "metadata": {"phone_number_id": "123"},
        "contacts": [{"profile": {"name": "Jose"}, "wa_id": "573001112233", "user_id": "CO.1686"}],
        "messages": [{"from": "573001112233", "from_user_id": "CO.1686", "id": "wamid.C", "type": "text", "text": {"body": "Hola"}}],
    }}]}]}
    msg = whatsapp.parse_messages(payload)[0]
    assert (msg["from"], msg["phone"]) == ("CO.1686", "573001112233")
    store.record_inbound(1, msg["from"], msg["name"], "Hola", msg["phone"])
    store.record_inbound(1, msg["from"], msg["name"], "otra vez")  # sin teléfono: no se borra el guardado
    calls = []
    monkeypatch.setattr(whatsapp, "_post", lambda t, payload: calls.append(payload) or {})
    whatsapp.send_text(tenant, "CO.1686", "hola")
    assert calls[0]["to"] == "573001112233" and "recipient" not in calls[0]

def test_verify_handshake():
    ok = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "verificame", "hub.challenge": "42"})
    assert ok.status_code == 200 and ok.text == "42"
    assert client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "mal"}).status_code == 403


def test_post_rejects_bad_signature():
    assert client.post("/webhook", content=inbound(), headers={"X-Hub-Signature-256": "sha256=00"}).status_code == 401


def test_post_dispatches_message_to_its_tenant(monkeypatch):
    seen = []
    monkeypatch.setattr(app_module, "handle_message", lambda tenant, msg: seen.append((tenant["slug"], msg["text"])))
    body = inbound("hola")
    assert client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body)}).status_code == 200
    assert seen == [("personal", "hola")]


def test_post_uses_the_tenants_own_secret(monkeypatch):
    seen = []
    monkeypatch.setattr(app_module, "handle_message", lambda tenant, msg: seen.append(tenant["slug"]))
    with store.connect() as c:
        c.execute("INSERT INTO tenants (slug, nombre, phone_number_id, app_secret) VALUES ('barberia', 'B', '777', 'otro')")
    body = inbound(phone_number_id="777")
    assert client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body)}).status_code == 401
    assert client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body, b"otro")}).status_code == 200
    assert seen == ["barberia"]


def test_post_ignores_unassigned_number(monkeypatch):
    seen = []
    monkeypatch.setattr(app_module, "handle_message", lambda tenant, msg: seen.append(msg))
    body = inbound(phone_number_id="000")
    assert client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body)}).status_code == 200
    assert seen == []


def test_message_marks_read_typing_and_replies(monkeypatch, tenant):
    calls = []
    monkeypatch.setattr(whatsapp, "_post", lambda t, payload: calls.append(payload) or {})
    monkeypatch.setattr(app_module.agent, "reply", lambda t, wa_id: "¡Hola!")
    msg = whatsapp.parse_messages(json.loads(inbound("hola", msg_id="wamid.T")))[0]
    app_module.handle_message(tenant, msg)
    assert calls[0] == {"status": "read", "message_id": "wamid.T", "typing_indicator": {"type": "text"}}
    assert calls[1]["text"] == {"body": "¡Hola!"}


def test_typing_failure_does_not_block_reply(monkeypatch, tenant):
    sent = []
    monkeypatch.setattr(whatsapp, "mark_read_typing", lambda t, mid: 1 / 0)
    monkeypatch.setattr(whatsapp, "send_text", lambda t, to, body: sent.append(body))
    monkeypatch.setattr(app_module.agent, "reply", lambda t, wa_id: "ok")
    app_module.handle_message(tenant, whatsapp.parse_messages(json.loads(inbound(msg_id="wamid.U")))[0])
    assert sent == ["ok"]


def test_agent_failure_still_answers(monkeypatch, tenant):
    sent = []
    monkeypatch.setattr(whatsapp, "mark_read_typing", lambda t, mid: None)
    monkeypatch.setattr(whatsapp, "send_text", lambda t, to, body: sent.append(body))
    monkeypatch.setattr(app_module.agent, "reply", lambda t, wa_id: 1 / 0)
    app_module.handle_message(tenant, whatsapp.parse_messages(json.loads(inbound(msg_id="wamid.V")))[0])
    assert "problema técnico" in sent[0]



def test_list_reply_includes_the_description():
    payload = {"entry": [{"changes": [{"value": {"metadata": {"phone_number_id": "123"}, "contacts": [], "messages": [
        {"from": "569", "id": "wamid.L", "type": "interactive", "interactive": {"type": "list_reply",
         "list_reply": {"id": "op3", "title": "11:30", "description": "Sami 'El 10' Londoño"}}}]}}]}]}
    msg = whatsapp.parse_messages(payload)[0]
    assert (msg["text"], msg["reply_id"]) == ("11:30 · Sami 'El 10' Londoño", "op3")
