from src import agent, modules, store
from types import SimpleNamespace

from tests.fakes import call, scripted, text


def _module(name, fn):
    return SimpleNamespace(TOOLS=[{"name": name, "description": "", "parameters": {"type": "object"}}], HANDLERS={name: fn})


def test_plain_reply_uses_history(monkeypatch, tenant):
    store.record_inbound(1, "569", "Jose", "hola")
    seen = scripted(monkeypatch, text("¡Hola Jose!"))
    assert agent.reply(tenant, "569") == "¡Hola Jose!"
    assert seen[0][0].parts[0].text == "hola"


def test_tool_call_roundtrip(monkeypatch, tenant):
    monkeypatch.setitem(modules.MODULES, "calc", _module("sumar", lambda tenant, wa_id, a, b: str(a + b)))
    monkeypatch.setattr(modules, "DEFAULT", [*modules.DEFAULT, "calc"])
    store.record_inbound(1, "569", "Jose", "suma 2 y 3")
    seen = scripted(monkeypatch, call("sumar", a=2, b=3), text("Da 5"))
    assert agent.reply(tenant, "569") == "Da 5"
    assert seen[1][-1].parts[0].function_response.response == {"result": "5"}


def test_unknown_tool_and_errors_go_back_to_model(monkeypatch, tenant):
    def boom(tenant, wa_id):
        raise ValueError("fecha inválida")
    monkeypatch.setitem(modules.MODULES, "boom", _module("boom", boom))
    monkeypatch.setattr(modules, "DEFAULT", [*modules.DEFAULT, "boom"])
    store.record_inbound(1, "569", "Jose", "x")
    seen = scripted(monkeypatch, call("nope"), call("boom"), text("ok"))
    agent.reply(tenant, "569")
    assert "no existe" in seen[1][-1].parts[0].function_response.response["result"]
    assert "fecha inválida" in seen[2][-1].parts[0].function_response.response["result"]


def test_falls_back_to_second_model(monkeypatch, tenant):
    from tests.fakes import text as text_resp
    tried = []

    def gen(model, contents, config):
        tried.append(model)
        if model == "principal":
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return text_resp("respaldo ok")
    monkeypatch.setattr(agent, "_client", SimpleNamespace(models=SimpleNamespace(generate_content=gen)))
    monkeypatch.setattr(agent.config, "GEMINI_MODEL", "principal")
    monkeypatch.setattr(agent.config, "GEMINI_FALLBACK_MODELS", "respaldo")
    store.record_inbound(1, "569", "Jose", "hola")
    assert agent.reply(tenant, "569") == "respaldo ok"
    assert tried == ["principal", "respaldo"]


def test_tenant_personality_and_enabled_modules(monkeypatch, tenant):
    seen_tools, seen_system = [], []

    def fake(contents, system, tools):
        seen_system.append(system)
        seen_tools.append([t["name"] for t in tools])
        return call("crear_recordatorio", texto="x", en_minutos=5) if len(seen_tools) == 1 else text("listo")
    monkeypatch.setattr(agent, "_generate", fake)
    tenant |= {"system_prompt": "Eres el barbero de El Vestidor.", "modulos": []}  # sin módulos habilitados
    store.record_inbound(1, "569", "Jose", "recuérdame algo")
    assert agent.reply(tenant, "569") == "listo"
    assert seen_system[0].startswith("Eres el barbero de El Vestidor.") and "Ahora es" in seen_system[0]
    assert seen_tools[0] == ["mostrar_opciones"]  # solo la tool de interfaz, común a todos
    with store.connect() as c:  # la IA pidió una tool no habilitada: no se ejecutó
        assert c.execute("SELECT COUNT(*) AS n FROM reminders").fetchone()["n"] == 0


def test_registered_client_name_goes_to_the_model(monkeypatch, tenant):
    from src import registro
    tenant |= {"requiere_registro": True, "nombre": "Demo"}
    for m in ["hola", "si", "1", "1020304050", "Ana Ruiz", "a@x.co", "si"]:
        registro.handle(tenant, "569", m)
    seen = []
    monkeypatch.setattr(agent, "_generate", lambda contents, system, tools: seen.append(system) or text("¡Hola Ana!"))
    store.record_inbound(1, "569", "Ana", "hola")
    agent.reply(tenant, "569")
    assert "se llama Ana Ruiz" in seen[0]


def test_mostrar_opciones_sale_como_botones_o_lista(monkeypatch, tenant):
    store.record_inbound(1, "569", "Jose", "quiero una cita")
    scripted(monkeypatch, call("mostrar_opciones", texto="¿En qué sede? 💈",
                               opciones=[{"titulo": "Malasaña"}, {"titulo": "Chamberí"}, {"titulo": "Un nombre larguísimo de sede"}]))
    assert agent.reply(tenant, "569") == {"text": "¿En qué sede? 💈", "buttons": [
        ("op0", "Malasaña"), ("op1", "Chamberí"), ("op2", "Un nombre larguísimo")]}  # botones: máx. 20 caracteres

    horas = [{"titulo": f"{h}:00", "descripcion": "Kike"} for h in range(10, 22)]  # 12: se recorta a 10
    scripted(monkeypatch, call("mostrar_opciones", texto="Horas libres ⏰", opciones=horas, boton="Ver horas"))
    r = agent.reply(tenant, "569")
    assert r["boton"] == "Ver horas" and len(r["lista"]) == 10 and r["lista"][0] == ("op0", "10:00", "Kike")


def test_las_opciones_quedan_en_el_historial(monkeypatch, tenant):
    from src import app as app_module, whatsapp
    monkeypatch.setattr(whatsapp, "_post", lambda t, payload: {})
    app_module.reply(tenant, "569", "¿Confirmo? ✂️", buttons=[("op0", "Sí"), ("op1", "No")])
    assert store.history(1, "569")[-1]["content"] == "¿Confirmo? ✂️\n[Opciones: Sí | No]"


def test_opciones_escritas_en_texto_se_vuelven_botones(monkeypatch, tenant):
    store.record_inbound(1, "569", "Jose", "qué citas tengo")
    scripted(monkeypatch, text("Tienes la cita #1 💈\n¿Qué hacemos?\n[Opciones: Reprogramar | Cancelar | Volver al inicio]"))
    assert agent.reply(tenant, "569") == {"text": "Tienes la cita #1 💈\n¿Qué hacemos?", "buttons": [
        ("op0", "Reprogramar"), ("op1", "Cancelar"), ("op2", "Volver al inicio")]}
