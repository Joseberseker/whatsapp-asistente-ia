import hashlib
import hmac
import json
import os
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from src import config, store, tenants

# Postgres de pruebas: el de `supabase start` en local, un servicio Postgres en CI.
ADMIN_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres")
MIGRATIONS = Path(__file__).resolve().parent.parent / "supabase" / "migrations"
TABLES = "tenants, contacts, messages, processed, reminders, clientes, memberships, sedes, barberos, servicios, reservas"


@pytest.fixture(scope="session")
def db_url():
    """Base de datos desechable con las mismas migraciones que prod."""
    with psycopg.connect(ADMIN_URL, autocommit=True) as c:
        c.execute("DROP DATABASE IF EXISTS asistente_test WITH (FORCE)")
        c.execute("CREATE DATABASE asistente_test")
    url = make_conninfo(ADMIN_URL, dbname="asistente_test")
    with psycopg.connect(url, autocommit=True) as c:
        for f in sorted(MIGRATIONS.glob("*.sql")):
            c.execute(f.read_text())
    return url


@pytest.fixture(autouse=True)
def _env(monkeypatch, db_url):
    monkeypatch.setattr(config, "DATABASE_URL", db_url)
    monkeypatch.setattr(config, "WHATSAPP_VERIFY_TOKEN", "verificame")
    monkeypatch.setattr(config, "WHATSAPP_PHONE_NUMBER_ID", "")  # que el arranque no cree negocios del .env real
    monkeypatch.setattr(config, "WHATSAPP_DEMO_PHONE_NUMBER_ID", "")
    monkeypatch.setattr(config, "DASHBOARD_PASSWORD", "clave")
    with store.connect() as c:
        c.execute(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
        c.execute("INSERT INTO tenants (slug, nombre, phone_number_id, wa_token, app_secret) "
                  "VALUES ('personal', 'Personal', '123', 'tok', 'secreto')")


@pytest.fixture
def tenant():
    return tenants.get(1)


def sign(body: bytes, secret: bytes = b"secreto") -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def inbound(text="hola", msg_id="wamid.1", wa_id="56911111111", phone_number_id="123"):
    """Payload con la forma real que envía Meta."""
    return json.dumps({"object": "whatsapp_business_account", "entry": [{"id": "WABA", "changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "15550000000", "phone_number_id": phone_number_id},
        "contacts": [{"profile": {"name": "Jose"}, "wa_id": wa_id}],
        "messages": [{"from": wa_id, "id": msg_id, "timestamp": "1764000000", "type": "text", "text": {"body": text}}],
    }}]}]}).encode()
