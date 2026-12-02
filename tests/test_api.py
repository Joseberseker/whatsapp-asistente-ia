import time
import uuid

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from src import api, app as app_module, cli, config, store
from src.modules import reminders
from tests.test_reminders import _future

client = TestClient(app_module.app)
USER = str(uuid.uuid4())
_KEY = ec.generate_private_key(ec.SECP256R1())  # como las llaves asimétricas (ES256) de Supabase


def token(sub=USER, key=_KEY, alg="ES256", **overrides):
    claims = {"sub": sub, "email": "ana@demo.co", "aud": "authenticated", "iss": f"{config.SUPABASE_URL}/auth/v1",
              "exp": int(time.time()) + 600} | overrides
    return {"Authorization": f"Bearer {jwt.encode(claims, key, algorithm=alg)}"}


@pytest.fixture(autouse=True)
def _auth(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", "")
    monkeypatch.setattr(api, "_signing_key", lambda t: _KEY.public_key())  # en vez de bajar el JWKS
    with store.connect() as c:
        c.execute("INSERT INTO tenants (slug, nombre) VALUES ('barberia', 'El Vestidor')")
        c.execute("INSERT INTO memberships (user_id, tenant_id) VALUES (%s, 1)", (USER,))


def test_rejects_missing_invalid_or_expired_tokens():
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer basura"}).status_code == 401
    assert client.get("/api/me", headers=token(exp=int(time.time()) - 10)).status_code == 401
    assert client.get("/api/me", headers=token(aud="anon")).status_code == 401
    otra = ec.generate_private_key(ec.SECP256R1())
    assert client.get("/api/me", headers=token(key=otra)).status_code == 401  # firmado por otro


def test_hs256_secret_for_local_supabase(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", "super-secreto-local-de-al-menos-32-bytes")
    ok = token(key="super-secreto-local-de-al-menos-32-bytes", alg="HS256")
    assert client.get("/api/me", headers=ok).status_code == 200


def test_me_lists_only_my_businesses_without_secrets():
    body = client.get("/api/me", headers=token()).json()
    assert body["email"] == "ana@demo.co"
    assert [n["slug"] for n in body["negocios"]] == ["personal"]
    assert "wa_token" not in body["negocios"][0] and "app_secret" not in body["negocios"][0]


def test_other_business_is_404():
    assert client.get("/api/negocios/2/resumen", headers=token()).status_code == 404
    assert client.get("/api/negocios/1/resumen", headers=token(sub=str(uuid.uuid4()))).status_code == 404


def test_resumen_conversaciones_y_mensajes(tenant):
    store.record_inbound(1, "CO.1", "Ana", "hola")
    store.record_outbound(1, "CO.1", "¡hola Ana!")
    store.record_inbound(2, "CO.9", "Otro", "de otro negocio")
    r = client.get("/api/negocios/1/resumen", headers=token()).json()
    assert r["mensajes"] == 2 and r["contactos"] == 1 and r["contactos_activos_24h"] == 1
    assert r["mensajes_por_dia"][0]["n"] == 2
    convs = client.get("/api/negocios/1/conversaciones", headers=token()).json()
    assert [(c["wa_id"], c["ultimo_mensaje"], c["en_ventana"]) for c in convs] == [("CO.1", "¡hola Ana!", True)]
    chat = client.get("/api/negocios/1/conversaciones/CO.1", headers=token()).json()
    assert [m["content"] for m in chat["mensajes"]] == ["hola", "¡hola Ana!"]
    assert client.get("/api/negocios/1/conversaciones/CO.9", headers=token()).status_code == 404


def test_recordatorios_y_cancelar(tenant):
    reminders.create(tenant, "CO.1", "tomar agua", _future())
    lista = client.get("/api/negocios/1/recordatorios?estado=pending", headers=token()).json()
    assert [r["text"] for r in lista] == ["tomar agua"]
    res = client.post(f"/api/negocios/1/recordatorios/{lista[0]['id']}/cancelar", headers=token()).json()
    assert "cancelado" in res["resultado"]
    assert client.get("/api/negocios/1/recordatorios?estado=pending", headers=token()).json() == []
    assert client.post("/api/negocios/1/recordatorios/999/cancelar", headers=token()).status_code == 404


def test_clientes(tenant):
    from src import registro
    tenant |= {"requiere_registro": True}
    for m in ["hola", "si", "CC", "1020304050", "Ana Ruiz", "ana@x.co", "si"]:
        registro.handle(tenant, "CO.1", m)
    [cli_] = client.get("/api/negocios/1/clientes", headers=token()).json()
    assert (cli_["nombre"], cli_["numero_documento"], cli_["paso"]) == ("Ana Ruiz", "1020304050", "listo")


def test_cors_preflight_for_dashboard():
    r = client.options("/api/me", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET",
                                           "Access-Control-Request-Headers": "authorization"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cli_grant_access():
    with store.connect() as c:
        c.execute("CREATE SCHEMA IF NOT EXISTS auth")
        c.execute("CREATE TABLE IF NOT EXISTS auth.users (id uuid primary key, email text)")
        c.execute("INSERT INTO auth.users VALUES (%s, 'Luis@Demo.co')", (nuevo := str(uuid.uuid4()),))
    try:
        assert "operador de 'barberia'" in cli.grant("luis@demo.co", "barberia", "operador")
        assert [n["slug"] for n in client.get("/api/me", headers=token(sub=nuevo)).json()["negocios"]] == ["barberia"]
        with pytest.raises(SystemExit):
            cli.grant("nadie@demo.co", "barberia")
    finally:
        with store.connect() as c:
            c.execute("DROP SCHEMA auth CASCADE")
