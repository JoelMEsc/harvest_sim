"""Servidor FastAPI (especificación de la segunda entrega §14).  [Dueño: Joel]

Se prueba con un simulador falso (el generador de ejemplo): así no depende de la simulación completa.
"""

import copy

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from ayuda_datos import RAIZ, cargar_script  # noqa: E402
from harvest_sim.servidor import crear_app  # noqa: E402

GENERADOR = cargar_script("tools/generar_trace_ejemplo.py")


class Simulador:
    """Cuenta las llamadas y devuelve el trace de ejemplo (1 + 1) de la configuración recibida."""

    def __init__(self, falla=None, romper_trace=False):
        self.llamadas = []
        self.falla = falla
        self.romper_trace = romper_trace

    def __call__(self, config):
        self.llamadas.append(copy.deepcopy(config))
        if self.falla:
            raise self.falla
        # lo que el generador no recibe (un campo generado no trae ancho ni alto) toma su valor por defecto
        trace = GENERADOR.generar({**GENERADOR.CONFIG, **{k: config[k] for k in GENERADOR.CONFIG if k in config}})
        if self.romper_trace:
            trace["schema_version"] = "9.9"
        return trace


@pytest.fixture
def cliente():
    simulador = Simulador()
    return TestClient(crear_app(simulador=simulador, carpeta_config=RAIZ / "config")), simulador


def test_salud(cliente):
    c, _ = cliente
    r = c.get("/api/salud")
    assert r.status_code == 200
    d = r.json()
    # lo que comparan los clientes viejos (Unity) no cambia
    assert {k: d[k] for k in ("estado", "schema_version", "simulador")} == {
        "estado": "ok", "schema_version": "2.2", "simulador": "personalizado"}
    # campos nuevos del tiempo real y del dashboard
    assert d["schema_version_max"] == d["schema_versiones"][-1] and "2.2" in d["schema_versiones"]
    assert d["sesiones"] is True and isinstance(d["firestore"], bool)


def test_lista_de_escenarios_y_estrategias(cliente):
    c, _ = cliente
    datos = c.get("/api/escenarios").json()
    nombres = [e["nombre"] for e in datos["escenarios"]]
    assert {"escenario_a", "escenario_b", "escenario_c"} <= set(nombres)
    a = datos["escenarios"][nombres.index("escenario_a")]["parametros"]
    assert (a["ancho"], a["alto"], a["capacidad_cosechadora"], a["obstaculos"]) == (8, 7, 10, 0)
    assert datos["estrategias"] == ["base", "subasta", "anticipada", "anticipada_plus", "qlearning", "sarsa"]
    por_escenario = {e["nombre"]: e["estrategias"] for e in datos["escenarios"]}
    # M1: las aprendidas solo donde hay tabla entrenada (config/aprendizaje/)
    assert por_escenario["escenario_a"] == ["base", "subasta", "anticipada", "anticipada_plus"]
    assert por_escenario["escenario_d"][-2:] == ["qlearning", "sarsa"]
    assert por_escenario["escenario_g"][-2:] == ["qlearning", "sarsa"]


def test_trace_de_un_escenario_con_estrategia_y_seed(cliente):
    c, simulador = cliente
    r = c.get("/api/escenarios/escenario_a/trace", params={"seed": 3, "estrategia": "anticipada"})
    assert r.status_code == 200
    trace = r.json()
    assert trace["schema_version"] == "2.2" and trace["meta"]["escenario"] == "escenario_a"
    config = simulador.llamadas[0]
    assert config["seed"] == 3 and config["politica"]["umbral_aviso"] == 0.7


def test_cache_por_configuracion(cliente):
    c, simulador = cliente
    for _ in range(3):
        assert c.get("/api/escenarios/escenario_b/trace").status_code == 200
    assert len(simulador.llamadas) == 1
    c.get("/api/escenarios/escenario_b/trace", params={"seed": 1})
    assert len(simulador.llamadas) == 2


def test_post_con_escenario_y_cambios_o_con_config_completa(cliente):
    c, simulador = cliente
    r = c.post("/api/simulaciones", json={"escenario": "escenario_c", "estrategia": "base", "seed": 2,
                                          "cambios": {"tasa_descarga": 3}})
    assert r.status_code == 200
    assert simulador.llamadas[-1]["tasa_descarga"] == 3 and simulador.llamadas[-1]["seed"] == 2
    config = {**GENERADOR.CONFIG, "nombre": "mio"}
    r = c.post("/api/simulaciones", json={"config": config})
    assert r.status_code == 200 and r.json()["meta"]["escenario"] == "mio"


@pytest.mark.parametrize("ruta, cuerpo, codigo, texto", [
    ("/api/escenarios/no_existe/trace", None, 404, "no existe"),
    ("/api/escenarios/escenario_a/trace?estrategia=otra", None, 422, "estrategia inválida"),
    ("/api/escenarios/escenario_a/trace?seed=-1", None, 422, ""),
    ("/api/simulaciones", {}, 422, "falta config, escenario o campo"),
])
def test_errores_del_cliente(cliente, ruta, cuerpo, codigo, texto):
    c, _ = cliente
    r = c.post(ruta, json=cuerpo) if cuerpo is not None else c.get(ruta)
    assert r.status_code == codigo
    assert texto in r.text


def test_configuracion_invalida_trace_invalido_y_simulacion_no_disponible():
    casos = [(Simulador(falla=ValueError("capacidad_carro < capacidad_cosechadora")), 422, "configuración inválida"),
             (Simulador(romper_trace=True), 422, "el trace generado no es válido"),
             (Simulador(falla=NotImplementedError("Bloque B")), 503, "aún no está disponible")]
    for simulador, codigo, texto in casos:
        c = TestClient(crear_app(simulador=simulador, carpeta_config=RAIZ / "config"))
        r = c.get("/api/escenarios/escenario_a/trace")
        assert r.status_code == codigo and texto in r.text, (codigo, r.text)


def test_cors_para_origenes_locales(cliente):
    c, _ = cliente
    local = c.get("/api/salud", headers={"Origin": "http://localhost:8080"})
    assert local.headers.get("access-control-allow-origin") == "http://localhost:8080"
    externo = c.get("/api/salud", headers={"Origin": "https://ejemplo.com"})
    assert "access-control-allow-origin" not in externo.headers


def test_modo_ejemplo_por_variable_de_entorno(monkeypatch):
    monkeypatch.setenv("HARVEST_SIMULADOR", "ejemplo")
    c = TestClient(crear_app(carpeta_config=RAIZ / "config"))
    assert c.get("/api/salud").json()["simulador"] == "ejemplo"
    assert c.get("/api/escenarios/escenario_a/trace").status_code == 200


# ---------------------------------------------------------------- costos y flota (F6)

import threading  # noqa: E402
import time  # noqa: E402

from harvest_sim.datos.finanzas import economia  # noqa: E402
from harvest_sim.fichas import cargar_precios  # noqa: E402

CAMPO = {"largo_m": 300, "ancho_m": 200}


def test_limites_del_campo(cliente):
    c, _ = cliente
    l = c.get("/api/campos/limites").json()
    assert (l["lado_minimo_m"], l["hectareas_max"], l["hectareas_por_defecto"]) == (60, 200, 100)
    assert (l["max_cosechadoras"], l["max_carros"], l["jornada_h"]) == (4, 4, 10)
    assert l["modos_de_cobro"] == ["hora", "dia", "ha"]


def test_simular_un_campo_generado(cliente):
    c, simulador = cliente
    r = c.post("/api/simulaciones", json={"campo": CAMPO, "cosechadoras": 3, "carros": 2, "seed": 4})
    assert r.status_code == 200
    config = simulador.llamadas[-1]
    assert config["campo"] == CAMPO and "mapa" not in config and "real" in config
    assert (config["num_cosechadoras"], config["num_carros"], config["seed"]) == (3, 2, 4)
    assert config["politica"]["atender_desde_bodega"], "anticipada_plus por defecto"


@pytest.mark.parametrize("cuerpo, texto", [
    ({"campo": {"largo_m": 50, "ancho_m": 200}}, "lado más corto"),
    ({"campo": {"largo_m": 2000, "ancho_m": 2000}}, "límite es 200 ha"),
    ({"campo": CAMPO, "cosechadoras": 5}, "less than or equal"),
    ({"campo": {"largo_m": -1, "ancho_m": 200}}, "greater than"),
])
def test_campo_invalido(cliente, cuerpo, texto):
    c, _ = cliente
    r = c.post("/api/simulaciones", json=cuerpo)
    assert r.status_code == 422 and texto in r.text


def test_economia_de_una_simulacion_real():
    """Con la simulación real (6 ha, ~2 s): las cuentas son las de datos/finanzas.py sobre el mismo trace."""
    c = TestClient(crear_app(carpeta_config=RAIZ / "config", nombre_simulador="real",
                             simulador=__import__("harvest_sim.datos.experimentos", fromlist=["x"]).simulador_real))
    cuerpo = {"campo": CAMPO, "cosechadoras": 1, "carros": 1}
    e = c.post("/api/economia", json=cuerpo).json()
    trace = c.post("/api/simulaciones", json=cuerpo).json()
    assert e == economia(trace, cargar_precios(), "hora")
    assert e["flota"] == {"cosechadoras": 1, "carros": 1} and e["dias"] == 1
    assert c.post("/api/economia", json={**cuerpo, "modo": "ha"}).json()["modo_cobro"] == "ha"
    assert c.post("/api/economia", json={**cuerpo, "modo": "mes"}).status_code == 422


def test_economia_sin_tiempo_real(cliente):
    c, _ = cliente
    r = c.post("/api/economia", json={"escenario": "escenario_a"})
    assert r.status_code == 422 and "sin cuentas en pesos" in r.text


class Recomendador:
    """Recomendador falso: avanza 2 de 2 y espera a que la prueba lo suelte (o falla si el campo lo pide)."""

    def __init__(self):
        self.soltar = threading.Event()
        self.orden = []

    def __call__(self, campo, precios, opciones, avance):
        self.orden.append(campo["largo_m"])
        avance(1, 2)
        self.soltar.wait(5)
        if campo["largo_m"] == 666:
            raise ValueError("falla de prueba")
        avance(2, 2)
        return {"recomendada": [2, 2], "plazo": opciones["plazo_dias"], "seeds": opciones["seeds"]}


def _esperar(c, rid, estado, segundos=5):
    fin = time.time() + segundos
    while time.time() < fin:
        r = c.get(f"/api/recomendaciones/{rid}").json()
        if r["estado"] == estado:
            return r
        time.sleep(0.02)
    raise AssertionError(f"{rid} no llegó a {estado}: {r}")


def test_recomendaciones_en_segundo_plano_en_fila_y_con_avance():
    rec = Recomendador()
    c = TestClient(crear_app(simulador=Simulador(), carpeta_config=RAIZ / "config", recomendador=rec))
    primera = c.post("/api/recomendaciones", json={"campo": CAMPO, "plazo_dias": 2, "seeds": 2})
    assert primera.status_code == 202
    r1 = primera.json()["id"]
    segunda = c.post("/api/recomendaciones", json={"campo": {"largo_m": 400, "ancho_m": 200}}).json()
    corriendo = _esperar(c, r1, "corriendo")
    assert corriendo["avance"] == {"hechas": 1, "total": 2}
    espera = c.get(f"/api/recomendaciones/{segunda['id']}").json()
    assert espera["estado"] == "en_fila" and espera["lugar_en_fila"] == 1
    rec.soltar.set()
    hecha = _esperar(c, r1, "terminada")
    assert hecha["resultado"] == {"recomendada": [2, 2], "plazo": 2, "seeds": 2}
    assert hecha["avance"] == {"hechas": 2, "total": 2} and hecha["plazo_dias"] == 2
    _esperar(c, segunda["id"], "terminada")
    assert rec.orden == [300, 400], "en el orden en que llegaron"


def test_recomendacion_que_falla_y_la_que_no_existe():
    rec = Recomendador()
    rec.soltar.set()
    c = TestClient(crear_app(simulador=Simulador(), carpeta_config=RAIZ / "config", recomendador=rec))
    rid = c.post("/api/recomendaciones", json={"campo": {"largo_m": 666, "ancho_m": 200}}).json()["id"]
    assert _esperar(c, rid, "error")["error"] == "falla de prueba"
    assert c.get("/api/recomendaciones/r999").status_code == 404
    assert c.post("/api/recomendaciones", json={"campo": {"largo_m": 30, "ancho_m": 30}}).status_code == 422
    assert c.post("/api/recomendaciones", json={"campo": CAMPO, "plazo_dias": 0}).status_code == 422


# ---------------------------------------------------------------- flota por límite de tiempo (mapas reales)

class SimuladorConHoras(Simulador):
    """El trace de ejemplo con las horas de la flota: 3 h / cosechadoras (los carros no cuentan)."""

    def __call__(self, config):
        trace = super().__call__(config)
        trace["schema_version"] = "2.5"
        trace["mundo"].update(segundos_por_tick=1.44, unidad_grano="kg")
        trace["metricas"]["tiempo_completacion"] = round(3 / config["num_cosechadoras"] * 3600 / 1.44)
        trace["metricas"]["porcentaje_entregado"] = 100.0
        return trace


def test_escenarios_que_admiten_flota_por_plazo(cliente):
    c, _ = cliente
    filas = {f["nombre"]: f for f in c.get("/api/escenarios").json()["escenarios"]}
    assert {n for n, f in filas.items() if f["flota_por_plazo"]} == {"escenario_g_real", "escenario_medio_circulo"}
    assert filas["escenario_g_real"]["horas_por_dia"] == 8 and filas["escenario_a"]["horas_por_dia"] is None


def test_flota_por_plazo_verifica_y_deja_el_trace_en_la_cache():
    simulador = SimuladorConHoras()
    c = TestClient(crear_app(simulador=simulador, carpeta_config=RAIZ / "config"))
    cuerpo = {"escenario": "escenario_medio_circulo", "limite_h": 1.6, "estrategia": "anticipada_plus", "seed": 0}
    r = c.post("/api/flota_por_plazo", json=cuerpo)
    assert r.status_code == 200, r.text
    f = r.json()
    assert f["alcanza"] and f["horas_simuladas"] <= 1.6 and f["cosechadoras"] >= 2 and f["horas_por_dia"] == 8
    assert f["cambios"] == {"num_cosechadoras": f["cosechadoras"], "num_carros": f["carros"]}
    assert 1 <= len(f["probadas"]) <= 3 and len(f["estimaciones"]) == 12
    corridas = len(simulador.llamadas)
    assert corridas == len(f["probadas"])
    trace = c.post("/api/simulaciones", json={"escenario": cuerpo["escenario"], "estrategia": "anticipada_plus",
                                              "seed": 0, "cambios": f["cambios"]})
    assert trace.status_code == 200 and len(simulador.llamadas) == corridas, "el trace sale de la caché"
    sin_verificar = c.post("/api/flota_por_plazo", json={**cuerpo, "verificar": False}).json()
    assert sin_verificar["probadas"] == [] and len(simulador.llamadas) == corridas


def test_flota_por_plazo_en_dias_usa_la_jornada_del_escenario():
    simulador = SimuladorConHoras()
    c = TestClient(crear_app(simulador=simulador, carpeta_config=RAIZ / "config"))
    f = c.post("/api/flota_por_plazo", json={"escenario": "escenario_g_real", "plazo_dias": 14}).json()
    assert f["plazo_h"] == 14 * 8 and f["plazo_dias"] == 14 and f["sobra_plazo"]
    assert f["alcanza"] and f["dias"] == 1 and all(e["dentro"] for e in f["estimaciones"])


@pytest.mark.parametrize("cuerpo, codigo, texto", [
    ({"escenario": "escenario_a", "plazo_dias": 2}, 422, "no admite flota por plazo"),
    ({"escenario": "escenario_g_real", "plazo_dias": 31}, 422, "less than or equal"),
    ({"escenario": "escenario_g_real", "plazo_dias": 0}, 422, "greater than"),
    ({"escenario": "escenario_g_real"}, 422, "uno"),
    ({"escenario": "escenario_g_real", "plazo_dias": 2, "limite_h": 3}, 422, "uno"),
    ({"escenario": "no_existe", "plazo_dias": 2}, 404, "no existe"),
])
def test_flota_por_plazo_invalida(cliente, cuerpo, codigo, texto):
    c, _ = cliente
    r = c.post("/api/flota_por_plazo", json=cuerpo)
    assert r.status_code == codigo and texto in r.text
