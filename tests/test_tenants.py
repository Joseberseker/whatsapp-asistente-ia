from src import config, store, tenants


def test_by_phone():
    assert tenants.by_phone("123")["slug"] == "personal"
    assert tenants.by_phone("999") is None
    assert tenants.by_phone(None) is None


def test_reassigning_a_number_moves_it_to_another_business():
    with store.connect() as c:
        c.execute("INSERT INTO tenants (slug, nombre, phone_number_id) VALUES ('barberia', 'El Vestidor', '777')")
        c.execute("UPDATE tenants SET phone_number_id = NULL WHERE slug = 'barberia'")
        c.execute("UPDATE tenants SET phone_number_id = '777' WHERE slug = 'personal'")
    assert tenants.by_phone("777")["slug"] == "personal"


def test_ensure_personal_syncs_env(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_PHONE_NUMBER_ID", "555")
    monkeypatch.setattr(config, "WHATSAPP_TOKEN", "nuevo")
    with store.connect() as c:
        c.execute("INSERT INTO tenants (slug, nombre, phone_number_id) VALUES ('demo', 'Demo', '555')")
    tenants.ensure_personal()
    personal = tenants.by_phone("555")
    assert personal["slug"] == "personal" and personal["wa_token"] == "nuevo"


def test_ensure_demo_creates_it_but_respects_reassignment(monkeypatch):
    monkeypatch.setattr(config, "WHATSAPP_DEMO_PHONE_NUMBER_ID", "888")
    monkeypatch.setattr(config, "WHATSAPP_TOKEN", "tok2")
    tenants.ensure_demo()
    assert tenants.by_phone("888")["slug"] == "demo"
    with store.connect() as c:  # la demo pasa a la barbería
        c.execute("UPDATE tenants SET phone_number_id = NULL WHERE slug = 'demo'")
        c.execute("INSERT INTO tenants (slug, nombre, phone_number_id) VALUES ('barberia', 'El Vestidor', '888')")
    tenants.ensure_demo()  # reiniciar no se la quita, pero le refresca el token
    barberia = tenants.by_phone("888")
    assert barberia["slug"] == "barberia" and barberia["wa_token"] == "tok2"
