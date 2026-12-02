from datetime import timedelta

from src import store


def test_dedupe():
    assert store.first_time("wamid.1")
    assert not store.first_time("wamid.1")


def test_history_and_window(tenant):
    assert not store.in_window(1, "569")
    store.record_inbound(1, "569", "Jose", "hola")
    store.record_outbound(1, "569", "¡hola!")
    assert store.history(1, "569") == [{"role": "user", "content": "hola"}, {"role": "assistant", "content": "¡hola!"}]
    assert store.in_window(1, "569")
    assert not store.in_window(1, "569", at=store.now() + timedelta(hours=25))


def test_data_is_isolated_per_tenant():
    with store.connect() as c:
        c.execute("INSERT INTO tenants (slug, nombre) VALUES ('barberia', 'El Vestidor')")
    store.record_inbound(1, "569", "Jose", "hola personal")
    store.record_inbound(2, "569", "Jose", "hola barbería")
    assert store.history(2, "569") == [{"role": "user", "content": "hola barbería"}]
