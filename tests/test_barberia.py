from datetime import date, timedelta

import psycopg
import pytest

from src import cli, config, modules, store, tenants
from src.modules import barberia as b


def _proximo(dia_semana: int) -> str:
    """Fecha ISO del próximo día de la semana (0=lun) a 2+ días: así los recordatorios de 24 h quedan en el futuro."""
    d = date.today() + timedelta(days=2)
    return (d + timedelta(days=(dia_semana - d.weekday()) % 7)).isoformat()


MARTES, DOMINGO = _proximo(1), _proximo(6)


@pytest.fixture
def vestidor():
    cli.crear_barberia()
    return tenants.get(2)  # el 1 es el personal del conftest


def _recordatorios(estado="pending"):
    with store.connect() as c:
        return c.execute("SELECT due_at, text FROM reminders WHERE status = %s ORDER BY due_at", (estado,)).fetchall()


def test_info_y_seed_idempotente(vestidor):
    b.seed(vestidor["id"])  # segunda vez: no duplica
    info = b.info_negocio(vestidor, "CO.1")
    assert "Fade + Barba (45 min, 25 €)" in info and "Sede Malasaña" in info and "dom cerrado" in info
    assert info.count("Kike") == 1


def test_disponibilidad_y_agendar(vestidor):
    disp = b.consultar_disponibilidad(vestidor, "CO.1", "malasaña", MARTES, "fade", barbero="kike")
    assert disp.splitlines()[1].startswith("Kike 'El 9' Fernández: 10:00, 10:30")
    assert "19:30" in disp and "20:00" not in disp  # el fade (30 min) debe terminar antes del cierre

    res = b.agendar_cita(vestidor, "CO.1", "Malasaña", "Fade + Barba", MARTES, "10:00", barbero="Kike")
    assert res.startswith("Cita #1 confirmada") and "25 €" in res
    disp = b.consultar_disponibilidad(vestidor, "CO.1", "malasaña", MARTES, "fade", barbero="kike")
    assert "10:00" not in disp and "10:30" not in disp and "10:45" not in disp and "11:00" in disp
    assert [r["due_at"] for r in _recordatorios()] == [r for r in sorted(r["due_at"] for r in _recordatorios())]
    assert len(_recordatorios()) == 2 and "Malasaña" in _recordatorios()[0]["text"]

    # sin barbero elegido toma al otro libre; con los dos ocupados, no hay cupo
    assert "Sami" in b.agendar_cita(vestidor, "CO.2", "malasana", "fade", MARTES, "10:00")
    assert "no hay barbero libre" in b.agendar_cita(vestidor, "CO.3", "malasana", "fade", MARTES, "10:15")


def test_horarios_invalidos(vestidor):
    assert "no abre" in b.consultar_disponibilidad(vestidor, "CO.1", "Malasaña", DOMINGO, "fade")
    assert "no atiende" in b.agendar_cita(vestidor, "CO.1", "Malasaña", "fade", MARTES, "19:45")
    assert "ya pasó" in b.agendar_cita(vestidor, "CO.1", "Malasaña", "fade", "2020-01-07", "10:00")
    assert "no encontré esa sede" in b.agendar_cita(vestidor, "CO.1", "Bogotá", "fade", MARTES, "10:00")
    assert "no trabaja en" in b.agendar_cita(vestidor, "CO.1", "Malasaña", "fade", MARTES, "10:00", barbero="Toni")
    assert "AAAA-MM-DD" in b.agendar_cita(vestidor, "CO.1", "Malasaña", "fade", "mañana", "10:00")


def test_mis_citas_reprogramar_y_cancelar(vestidor):
    b.agendar_cita(vestidor, "CO.1", "Malasaña", "fade", MARTES, "10:00", barbero="Kike")
    b.agendar_cita(vestidor, "CO.2", "Malasaña", "fade", MARTES, "12:00", barbero="Kike")
    assert "#1" in b.mis_citas(vestidor, "CO.1") and "#2" not in b.mis_citas(vestidor, "CO.1")

    assert "no está libre" in b.reprogramar_cita(vestidor, "CO.1", 1, MARTES, "11:45")
    assert "movida" in b.reprogramar_cita(vestidor, "CO.1", 1, MARTES, "15:00")
    assert len(_recordatorios("cancelled")) == 2 and len(_recordatorios()) == 4  # los viejos se cancelan
    assert "No encontré" in b.cancelar_cita(vestidor, "CO.2", 1)  # no es suya
    assert "cancelada" in b.cancelar_cita(vestidor, "CO.1", 1)
    assert b.mis_citas(vestidor, "CO.1") == "No tiene citas próximas."
    assert len(_recordatorios()) == 2  # quedan solo los de la cita #2


def test_la_base_impide_doble_reserva(vestidor):
    b.agendar_cita(vestidor, "CO.1", "Malasaña", "fade", MARTES, "10:00", barbero="Kike")
    with pytest.raises(psycopg.errors.ExclusionViolation), store.connect() as c:
        c.execute("INSERT INTO reservas (tenant_id, wa_id, cliente, sede_id, barbero_id, servicio_id, inicio, fin) "
                  "SELECT tenant_id, 'CO.9', 'x', sede_id, barbero_id, servicio_id, inicio + interval '15 min', fin "
                  "FROM reservas WHERE id = 1")


def test_la_barberia_no_se_cuela_en_otros_negocios(vestidor):
    personal_tools = [t["name"] for t in modules.enabled(tenants.get(1))[0]]
    assert "agendar_cita" not in personal_tools and "crear_recordatorio" in personal_tools
    vestidor_tools = [t["name"] for t in modules.enabled(vestidor)[0]]
    assert "agendar_cita" in vestidor_tools and "solicitar_humano" in vestidor_tools and "crear_recordatorio" not in vestidor_tools


def test_numero_demo_se_reasigna(monkeypatch, vestidor):
    monkeypatch.setattr(config, "WHATSAPP_DEMO_PHONE_NUMBER_ID", "999")
    tenants.ensure_demo()
    assert tenants.by_phone("999")["slug"] == "demo"
    cli.numero_demo("el-vestidor")
    assert tenants.by_phone("999")["slug"] == "el-vestidor"
    tenants.ensure_demo()  # al reiniciar no se lo quita
    assert tenants.by_phone("999")["slug"] == "el-vestidor"
