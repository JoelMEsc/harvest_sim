"""Plan de tiempo real (T0–T4): simulación por pasos, comandos, sesiones en proceso, WebSocket y rutas.

Las sesiones usan el escenario A (≈ 4 500 ticks/s) para que el CI no tarde."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from harvest_sim.config import cargar_config
from harvest_sim.datos.validacion import validar_trace
from harvest_sim.simulacion import Simulacion, ejecutar
from harvest_sim.sesiones import GestorSesiones, SesionError

RAIZ = Path(__file__).resolve().parents[1]
ESCENARIO_A = RAIZ / "config" / "escenario_a.json"


def huella(trace: dict) -> list[str]:
    return [t["checksum"] for t in trace["ticks"]]


# ------------------------------------------------------------------ T0: por pasos


def test_paso_a_paso_da_el_mismo_trace_que_ejecutar():
    config = cargar_config(ESCENARIO_A)
    sim = Simulacion(config)
    pasos = []
    while not sim.terminada:
        pasos.append(sim.paso())
    trace = sim.trace()
    assert trace == ejecutar(cargar_config(ESCENARIO_A))
    assert [p["tick"] for p in pasos] == list(range(1, trace["meta"]["total_ticks"] + 1))
    assert sim.cabecera()["agentes"] == trace["agentes"]


def test_paso_despues_de_terminar_falla():
    sim = Simulacion(cargar_config(ESCENARIO_A))
    while not sim.terminada:
        sim.paso()
    with pytest.raises(RuntimeError):
        sim.paso()


# ------------------------------------------------------------------ T1: comandos


def test_comando_de_estrategia_queda_en_el_trace_y_se_repite_igual():
    config = cargar_config(ESCENARIO_A)
    sim = Simulacion(config)
    for _ in range(10):
        sim.paso()
    assert sim.comandar("estrategia", {"nombre": "anticipada_plus"}, "dashboard") == 11
    while not sim.terminada:
        sim.paso()
    trace = sim.trace()
    assert validar_trace(trace) == []
    comandos = [e for t in trace["ticks"] for e in t["cambios"] if e["tipo"] == "COMANDO"]
    assert comandos == [{"tipo": "COMANDO", "comando": "estrategia", "parametros": {"nombre": "anticipada_plus"},
                         "origen": "dashboard"}]
    assert trace["config"]["comandos"][0]["tick"] == 11
    assert trace["metricas"]["porcentaje_entregado"] == 100
    # repetir con la lista de comandos da la misma huella; la config original no cambió
    assert config.politica == cargar_config(ESCENARIO_A).politica
    otra = ejecutar(cargar_config(ESCENARIO_A), comandos=trace["config"]["comandos"])
    assert huella(otra) == huella(trace)


def test_comandos_invalidos_se_rechazan_sin_registrarse():
    sim = Simulacion(cargar_config(ESCENARIO_A))
    with pytest.raises(ValueError):
        sim.comandar("estrategia", {"nombre": "sarsa"})
    with pytest.raises(ValueError):
        sim.comandar("teletransportar", {})
    with pytest.raises(ValueError):
        sim.comandar("falla_mensajes", {"probabilidad": 2, "maximo": 1})
    sim.paso()
    with pytest.raises(ValueError):
        sim.comandar("estrategia", {"nombre": "base"}, tick=1)  # ya pasó
    assert sim._comandos == []


def test_falla_de_mensajes_temporal_vuelve_al_retraso_anterior():
    sim = Simulacion(cargar_config(ESCENARIO_A))
    antes = (sim.buzon._probabilidad, sim.buzon._maximo)
    sim.comandar("falla_mensajes", {"probabilidad": 0.5, "maximo": 3, "ticks": 4})
    sim.paso()
    assert (sim.buzon._probabilidad, sim.buzon._maximo) == (0.5, 3)
    for _ in range(4):
        sim.paso()
    assert (sim.buzon._probabilidad, sim.buzon._maximo) == antes
    while not sim.terminada:
        sim.paso()
    assert validar_trace(sim.trace()) == []


# ------------------------------------------------------------------ T3: sesiones en proceso


def config_a() -> dict:
    return json.loads(ESCENARIO_A.read_text(encoding="utf-8"))


def esperar(condicion, segundos: float = 60) -> None:
    limite = time.time() + segundos
    while time.time() < limite:
        if condicion():
            return
        time.sleep(0.05)
    raise AssertionError("tiempo agotado")


def test_sesion_corre_se_pausa_y_termina_con_trace_valido():
    gestor = GestorSesiones(maximo=2)
    try:
        mensajes: list[dict] = []
        sesion = gestor.crear(config_a(), {"escenario": "escenario_a", "estrategia": None, "seed": 0}, factor=20)
        sesion.observar(mensajes.append)
        esperar(lambda: sesion.tick > 3)
        sesion.comandar("pausar", {}, "api")
        esperar(lambda: sesion.estado == "pausada")
        congelado = sesion.tick
        time.sleep(0.4)
        assert sesion.tick <= congelado + 1  # a lo más el lote que ya iba en camino
        sesion.comandar("estrategia", {"nombre": "subasta"}, "unity")
        sesion.comandar("velocidad", {"factor": 0}, "api")  # lo más rápido posible
        sesion.comandar("reanudar", {}, "api")
        esperar(lambda: sesion.estado == "terminada")
        assert validar_trace(sesion.trace) == []
        tipos = {m["tipo"] for m in mensajes}
        assert {"cabecera", "ticks", "estado", "comando", "fin"} <= tipos
        aplicados = [m for m in mensajes if m["tipo"] == "comando" and m.get("comando") == "estrategia"]
        assert aplicados and "aplicado_en_tick" in aplicados[0]
        assert any(e["tipo"] == "COMANDO" for t in sesion.trace["ticks"] for e in t["cambios"])
        # un observador que llega tarde recibe cabecera, sincronía y fin
        tarde: list[dict] = []
        sesion.observar(tarde.append)
        assert [m["tipo"] for m in tarde][:2] == ["cabecera", "sincronia"]
        assert tarde[1]["cosechadas"]
        assert tarde[-1]["tipo"] == "fin"
    finally:
        gestor.cerrar_todas()


def test_tope_de_sesiones_y_cierre_sin_procesos_vivos():
    gestor = GestorSesiones(maximo=1)
    try:
        s1 = gestor.crear(config_a(), {"escenario": "escenario_a", "estrategia": None, "seed": 0}, factor=1)
        with pytest.raises(SesionError) as exc:
            gestor.crear(config_a(), {"escenario": "escenario_a", "estrategia": None, "seed": 0})
        assert exc.value.codigo == 429
        gestor.cerrar(s1.id)
        assert not s1._proceso.is_alive()
        with pytest.raises(SesionError):
            gestor.obtener(s1.id)
    finally:
        gestor.cerrar_todas()


# ------------------------------------------------------------------ T4: rutas y WebSocket


class PublicadorFalso:
    def __init__(self):
        self.corridas: list[dict] = []
        self.actividades: list[dict] = []

    def corrida(self, trace, **datos):
        self.corridas.append(datos)
        return datos["id"]

    def actividad(self, evento):
        self.actividades.append(evento)
        return f"a{len(self.actividades)}"


@pytest.fixture()
def cliente():
    from harvest_sim.servidor import crear_app
    gestor = GestorSesiones(maximo=2)
    falso = PublicadorFalso()
    app = crear_app(sesiones=gestor, publicador=lambda: falso, precios={"limite_ha": 200, "jornada_h": 10})
    with TestClient(app) as c:
        c.publicador = falso
        yield c
    gestor.cerrar_todas()


def test_websocket_recibe_cabecera_ticks_y_fin(cliente):
    r = cliente.post("/api/sesiones", json={"escenario": "escenario_a", "factor": 0})
    assert r.status_code == 201
    sid = r.json()["id"]
    assert r.json()["ws"] == f"/ws/sesiones/{sid}"
    tipos = []
    with cliente.websocket_connect(f"/ws/sesiones/{sid}") as ws:
        while True:
            msg = ws.receive_json()
            tipos.append(msg["tipo"])
            if msg["tipo"] == "cabecera":
                assert msg["mundo"]["ancho"] > 0 and msg["agentes"]
                ws.send_json({"tipo": "comando", "comando": "teletransportar", "parametros": {},
                              "origen": "dashboard"})
            if msg["tipo"] in ("fin", "error"):
                break
    assert tipos[0] == "cabecera"
    assert "fin" in tipos
    assert "comando" in tipos  # el rechazo del comando inválido
    estado = cliente.get(f"/api/sesiones/{sid}").json()
    assert estado["estado"] == "terminada"
    trace = cliente.get(f"/api/sesiones/{sid}/trace").json()
    assert validar_trace(trace) == []
    assert cliente.post(f"/api/sesiones/{sid}/publicar").status_code == 200
    assert cliente.publicador.corridas[-1]["grupo"] == "sesion"
    assert cliente.delete(f"/api/sesiones/{sid}").status_code == 200
    assert cliente.get(f"/api/sesiones/{sid}").status_code == 404


def test_comando_por_post_y_errores(cliente):
    sid = cliente.post("/api/sesiones", json={"escenario": "escenario_a", "factor": 1}).json()["id"]
    assert cliente.post(f"/api/sesiones/{sid}/comandos", json={"comando": "pausar"}).status_code == 202
    assert cliente.post(f"/api/sesiones/{sid}/comandos", json={"comando": "volar"}).status_code == 422
    assert cliente.post(f"/api/sesiones/{sid}/comandos",
                        json={"comando": "pausar", "origen": "marte"}).status_code == 422
    assert cliente.get("/api/sesiones/s999").status_code == 404
    assert cliente.get(f"/api/sesiones/{sid}/trace").status_code == 409
    lista = cliente.get("/api/sesiones").json()
    assert lista["maximo"] == 2 and any(s["id"] == sid for s in lista["sesiones"])
    cliente.post("/api/sesiones", json={"escenario": "escenario_a", "factor": 1})
    assert cliente.post("/api/sesiones", json={"escenario": "escenario_a"}).status_code == 429


def test_cors_para_el_dashboard_publicado_y_red_privada(cliente):
    r = cliente.options("/api/salud", headers={
        "Origin": "https://harvest-db977.web.app", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Private-Network": "true"})
    assert r.headers.get("access-control-allow-origin") == "https://harvest-db977.web.app"
    assert r.headers.get("access-control-allow-private-network") == "true"
    r = cliente.options("/api/salud", headers={"Origin": "https://otro.example.com",
                                               "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers
    salud = cliente.get("/api/salud").json()
    assert salud["schema_version"] == "2.2" and salud["schema_version_max"] == "2.5" and salud["sesiones"]


def test_actividad_con_token(cliente, monkeypatch):
    evento = {"tipo": "bot_comando", "origen": "bot", "mensaje": "/correr escenario_a", "datos": {"chat": "x"}}
    assert cliente.post("/api/actividad", json=evento).status_code == 201
    monkeypatch.setenv("HARVEST_BOT_TOKEN", "secreto")
    assert cliente.post("/api/actividad", json=evento).status_code == 401
    assert cliente.post("/api/actividad", json=evento, headers={"X-Harvest-Token": "secreto"}).status_code == 201
    assert cliente.post("/api/actividad", json={**evento, "origen": "hacker"},
                        headers={"X-Harvest-Token": "secreto"}).status_code == 422
    lista = cliente.get("/api/actividad?limite=5").json()["actividad"]
    assert lista[0]["mensaje"] == "/correr escenario_a" and lista[0]["origen"] == "bot"


def test_publicar_corre_y_publica(cliente):
    r = cliente.post("/api/publicar", json={"escenario": "escenario_a", "estrategia": "subasta", "seed": 0})
    assert r.status_code == 200, r.text
    assert r.json()["id"] == "escenario_a__subasta__s0"
    datos = cliente.publicador.corridas[-1]
    assert datos["origen"] == "dashboard" and datos["economia"] is None
