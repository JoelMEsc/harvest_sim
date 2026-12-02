"""G realista, R1: sección `real` del escenario (tiempo real y valores derivados de las fichas)."""

import json

import pytest

from harvest_sim.config import cargar_config
from harvest_sim.fichas import resolver_real, ticks_por_celda
from harvest_sim.mundo import Mundo

from ayuda_datos import RAIZ

REAL = {"segundos_por_tick": 1.44, "horizonte_s": 72, "jornada_max_s": 28800,
        "cosechadora": "maquinas/jd_s7_700.json", "carro": "maquinas/kinze_1121_jd_8r410.json",
        "cultivo": "maquinas/maiz_el_pueblito.json"}
DERIVADOS = ("capacidad_cosechadora", "capacidad_carro", "tasa_transferencia", "tasa_descarga",
             "grano_por_celda", "max_ticks")


def _escenario(tmp_path, **cambios):
    g = json.loads((RAIZ / "config" / "escenario_g_hileras.json").read_text(encoding="utf-8"))  # real exige hileras
    for clave in DERIVADOS:
        g.pop(clave)
    g.update(nombre="prueba_real", mapa=str(RAIZ / "config" / "mapas" / "el_pueblito.json"), real=dict(REAL))
    g.update(cambios)
    ruta = tmp_path / "escenario.json"
    ruta.write_text(json.dumps(g), encoding="utf-8")
    return ruta


@pytest.mark.parametrize("kmh, k", [(15, 2), (10, 3), (6, 5), (5, 6), (12, 3), (6.5, 5), (30, 1), (100, 1)])
def test_ticks_por_celda_elige_la_velocidad_mas_cercana(kmh, k):
    """Tabla D1 del plan: 30 / k km/h con celdas de 12 m y 1.44 s; 12 km/h cae en 2.5 y va a 3 (10 km/h)."""
    assert ticks_por_celda(kmh / 3.6, 12.0, 1.44) == k


def test_resolver_real_da_los_valores_del_plan():
    r = resolver_real(dict(REAL), 12.0)
    assert r["ticks_por_celda"] == {"cosechadora": {"cosecha": 5, "traslado": 3, "vuelta": 6},
                                    "carro": {"vacio": 2, "cargado": 3, "vacio_rastrojo": 3, "cargado_rastrojo": 4}}
    assert (r["capacidad_cosechadora"], r["capacidad_carro"]) == (7641, 27941)
    assert (r["tasa_transferencia"], r["tasa_descarga"]) == (156, 335)   # 108 y 233 kg/s × 1.44 s
    assert r["grano_por_celda"] == 65                                      # 0.45 kg/m² × 144 m²
    assert (r["max_ticks"], r["horizonte_ticks"]) == (20000, 50)          # 8 h y 72 s
    assert set(r["fuentes"]) == {"deere-2024", "distribuidores-s7", "kinze-my2026", "dlg-8r410", "usda-bushel"}
    assert r["fichas"]["carro"]["origen"]["radio_giro"] == {"fuente": "dlg-8r410"}


def test_cargar_config_con_real(tmp_path):
    c = cargar_config(_escenario(tmp_path))
    assert (c.capacidad_cosechadora, c.tasa_transferencia, c.max_ticks) == (7641, 156, 20000)
    assert c.maquinas["radio_giro_carro_m"] == 6.31 and c.maquinas["velocidad_carro_kmh"] == 15.0
    m = Mundo(c)
    assert m.ticks_por_celda("carro_1", "vacio") == 2
    assert m.ticks_por_celda("cosechadora_1", "cosecha") == 5


@pytest.mark.parametrize("clave", DERIVADOS)
def test_con_real_los_derivados_no_se_repiten_en_el_escenario(tmp_path, clave):
    with pytest.raises(ValueError, match="sale de las fichas"):
        cargar_config(_escenario(tmp_path, **{clave: 1}))


def test_real_requiere_mapa_y_claves_completas(tmp_path):
    with pytest.raises(ValueError, match="le faltan"):
        cargar_config(_escenario(tmp_path, real={k: v for k, v in REAL.items() if k != "carro"}))
    with pytest.raises(ValueError, match="real.carro apunta"):
        cargar_config(_escenario(tmp_path, real=dict(REAL, carro="maquinas/jd_s7_700.json")))


def test_sin_real_todo_es_un_tick_por_celda():
    m = Mundo(cargar_config(RAIZ / "config" / "escenario_g.json"))
    assert m.config.real is None
    assert {m.ticks_por_celda("carro_1", "vacio"), m.ticks_por_celda("cosechadora_1", "cosecha")} == {1}


def test_real_exige_hileras(tmp_path):
    with pytest.raises(ValueError, match="real requiere politica.movimiento = hileras"):
        cargar_config(_escenario(tmp_path, politica={"respetar_cultivo": True}))


# ---------------------------------------------------------------- R2: avanzar k ticks por celda

from harvest_sim import rutas  # noqa: E402


def test_astar_con_k_tarda_k_ticks_por_celda():
    """Pasillo recto de 4 celdas hacia el E con k = 3: llega en 4 × 3 = 12 ticks y repite cada celda 2 veces."""
    plan = rutas.astar_rumbo_tiempo((0, 0), "E", (4, 0), 100, 5, 1, set(), {}, ticks_por_paso=3)
    assert plan[-1] == ((4, 0), 112)
    assert [c for c, _ in plan[:3]] == [(0, 0), (0, 0), (1, 0)]


def test_astar_descuenta_lo_que_ya_espero_en_su_celda():
    plan = rutas.astar_rumbo_tiempo((0, 0), "E", (2, 0), 100, 3, 1, set(), {}, ticks_por_paso=3, ya_esperado=2)
    assert plan[0] == ((1, 0), 101) and plan[-1] == ((2, 0), 104)


def test_astar_con_k_1_es_el_de_siempre():
    bloqueadas = {(1, 1), (2, 1)}
    reservas = {((2, 0), 102): "otro"}
    assert rutas.astar_rumbo_tiempo((0, 0), "E", (4, 2), 100, 5, 3, bloqueadas, reservas) == \
        rutas.astar_rumbo_tiempo((0, 0), "E", (4, 2), 100, 5, 3, bloqueadas, reservas, ticks_por_paso=1)


def test_astar_con_k_respeta_reservas_durante_la_estancia():
    """Otro agente tiene la celda de llegada (1, 0) en el tick 103: con k = 3 no puede llegar ahí en 103 y espera."""
    plan = rutas.astar_rumbo_tiempo((0, 0), "E", (1, 0), 100, 2, 1, set(), {((1, 0), 103): "otro"}, ticks_por_paso=3)
    assert plan[-1][1] > 103 and all(not (c == (1, 0) and t == 103) for c, t in plan)


def test_mundo_con_real_horizonte_y_giros_en_segundos(tmp_path):
    m = Mundo(cargar_config(_escenario(tmp_path)))
    assert m.horizonte == 50
    giro90, giro180 = m.costos_de_giro()
    # cuarto de vuelta: π · 7.5 m / 2 a 5 km/h = 8.48 s = 6 ticks de 1.44 s, menos 3 del avance en traslado;
    # la vuelta en K son tres cuartos de vuelta con su avance (adelante, reversa, adelante): 3 · (3 + 3)
    assert (giro90, giro180) == (3, 18)
    assert Mundo(cargar_config(RAIZ / "config" / "escenario_g_hileras.json")).horizonte == rutas.HORIZONTE


def test_r15_cuenta_cambios_de_celda_demasiado_rapidos():
    from ayuda_datos import cargar_script
    r15 = cargar_script("tools/verificar_terreno.py")._r15

    def pose(t, a, x):
        return {"tick": t, "cambios": [{"tipo": "AGENTE", "id": a, "set": {"pose": {"x": x, "y": 0, "orientacion": "E"}}}]}
    real = {"ticks_por_celda": {"cosechadora": {"cosecha": 5, "traslado": 3, "vuelta": 6}, "carro": {"vacio": 2, "cargado": 3}}}
    ticks = [pose(0, "carro_1", 0), pose(2, "carro_1", 1), pose(3, "carro_1", 2),     # 2 ticks: bien; 1 tick: rápido
             pose(4, "cosechadora_1", 0), pose(6, "cosechadora_1", 1)]               # 2 < 3: rápido
    assert r15({"config": {"real": real}, "ticks": ticks}) == 2
    assert r15({"config": {}, "ticks": ticks}) == 0


@pytest.fixture(scope="module")
def corrida_g_real():
    import logging
    from harvest_sim.datos.experimentos import aplicar_estrategia, simulador_real
    logging.disable(logging.WARNING)
    base = json.loads((RAIZ / "config" / "escenario_g_real.json").read_text(encoding="utf-8"))
    trace = simulador_real(aplicar_estrategia(base, "anticipada_plus"))
    logging.disable(logging.NOTSET)
    return trace


def test_g_real_termina_valida_y_respeta_las_velocidades(corrida_g_real):
    """G realista de punta a punta (~2 min): 100 % entregado, R12, R13 y R15 en 0, sin colisiones ni bloqueos,
    y menos de las 8 h de jornada."""
    from ayuda_datos import cargar_script
    from harvest_sim.datos import validar_trace
    assert validar_trace(corrida_g_real) == []
    m = corrida_g_real["metricas"]
    assert m["porcentaje_entregado"] == 100.0
    r = cargar_script("tools/verificar_terreno.py").revisar_trace(corrida_g_real)
    assert (r["r12"], r["r13_carros"], r["r15"], r["colisiones"], r["bloqueos"]) == (0, 0, 0, 0, 0)
    assert corrida_g_real["meta"]["total_ticks"] * 1.44 < 8 * 3600
    assert corrida_g_real["config"]["real"]["ticks_por_celda"]["carro"]["vacio"] == 2


# ---------------------------------------------------------------- R3: grano en kg con mapa de rendimiento

def _mundo_real(tmp_path, seed=0):
    return Mundo(cargar_config(_escenario(tmp_path, seed=seed)))


def test_mapa_de_rendimiento_total_media_y_variacion(tmp_path):
    import statistics
    m = _mundo_real(tmp_path)
    valores = list(m._rendimiento.values())
    hectareas = len(valores) * 144 / 1e4
    assert sum(valores) == pytest.approx(4500 * hectareas, rel=0.01)        # 4.5 t/ha × 25.5 ha ≈ 114.8 t
    assert statistics.pstdev(valores) / statistics.mean(valores) == pytest.approx(0.10, abs=0.01)
    assert m.grano_total == sum(valores)


def test_mapa_de_rendimiento_por_seed(tmp_path):
    a, b = _mundo_real(tmp_path, 0)._rendimiento, _mundo_real(tmp_path, 0)._rendimiento
    assert a == b
    assert _mundo_real(tmp_path, 1)._rendimiento != a


def test_mapa_de_rendimiento_tiene_correlacion_espacial(tmp_path):
    """Las celdas vecinas se parecen más que las lejanas (manchas de ~36 m), no es ruido celda por celda."""
    m = _mundo_real(tmp_path)._rendimiento
    def dif(dx):
        pares = [(m[c], m[(c[0] + dx, c[1])]) for c in m if (c[0] + dx, c[1]) in m]
        return sum(abs(x - y) for x, y in pares) / len(pares)
    assert dif(1) < 0.6 * dif(15)


def test_sin_real_el_rendimiento_no_cambia():
    m = Mundo(cargar_config(RAIZ / "config" / "escenario_g.json"))
    assert set(m._rendimiento.values()) == {1}


# ---------------------------------------------------------------- R4: combustible en litros por tiempo

def test_litros_por_hora_y_tanques():
    r = resolver_real(dict(REAL), 12.0)
    lph = r["litros_por_hora"]
    # cosechadora: 402 hp × 0.75 × 240 g/kWh / 0.835 kg/L ≈ 64.6 L/h; carro: mediciones del DLG
    assert lph["cosechadora"]["cosecha"] == pytest.approx(64.6, abs=0.1)
    assert lph["cosechadora"]["traslado"] == pytest.approx(34.5, abs=0.1)
    assert (lph["carro"]["cargado"], lph["carro"]["vacio"]) == pytest.approx((76.3, 23.4), abs=0.1)
    assert lph["cosechadora"]["ralenti"] == lph["carro"]["ralenti"] == pytest.approx(8.0)
    assert r["tanques_l"] == {"cosechadora": 950.0, "carro": 651.0}


def test_con_real_los_tanques_salen_de_las_fichas(tmp_path):
    c = cargar_config(_escenario(tmp_path))
    assert (c.combustible["tanque_cosechadora"], c.combustible["tanque_carro"]) == (950.0, 651.0)
    with pytest.raises(ValueError, match="tanques salen de las fichas"):
        cargar_config(_escenario(tmp_path, combustible={"tanque_carro": 100}))


def test_consumo_por_tick_segun_el_estado(tmp_path):
    from types import SimpleNamespace
    m = _mundo_real(tmp_path)
    cos = SimpleNamespace(agent_id="cosechadora_1", carga=0, combustible=950.0, tanque=950.0, posicion=(5, 5))
    carro = SimpleNamespace(agent_id="carro_1", carga=1000, combustible=651.0, tanque=651.0, posicion=(5, 6))
    por_tick = 1.44 / 3600
    m._consumir_real(cos, "COSECHANDO", False, None, m.config.real)
    assert 950.0 - cos.combustible == pytest.approx(64.621 * por_tick, abs=1e-4)
    m._consumir_real(carro, "YENDO_A_BODEGA", False, None, m.config.real)
    assert 651.0 - carro.combustible == pytest.approx(76.263 * por_tick, abs=1e-4)
    assert m.modo_de_consumo(carro, "ESPERANDO_TRANSFERENCIA") == "ralenti"
    assert m.modo_de_consumo(cos, "EN_BASE") is None


def test_g_real_gasta_lo_de_una_cosecha_de_maiz(corrida_g_real):
    """Orden de magnitud: la cosecha de maíz con cosechadora gasta del orden de 15–20 L/ha; aquí, 10–25 L/ha."""
    litros = corrida_g_real["metricas"]["combustible_usado"]
    hectareas = 1772 * 144 / 1e4
    assert 10 <= litros / hectareas <= 25


# ---------------------------------------------------------------- R5: trace 2.5, métricas reales y factores

def test_trace_2_5_y_metricas_en_unidades_reales(corrida_g_real):
    t, m = corrida_g_real, corrida_g_real["metricas"]
    assert t["schema_version"] == "2.5"
    assert t["mundo"]["segundos_por_tick"] == 1.44 and t["mundo"]["unidad_grano"] == "kg"
    assert m["tiempo_completacion_h"] == pytest.approx(t["meta"]["total_ticks"] * 1.44 / 3600, abs=1e-3)
    assert m["toneladas_entregadas"] == pytest.approx(m["grano_total_entregado"] / 1000, abs=1e-3)
    assert m["hectareas"] == pytest.approx(25.52, abs=0.01)
    assert 3 <= m["ha_por_hora_por_cosechadora"] <= 8                      # contraste del plan
    assert 0 < m["eficiencia_campo"] <= 100                                  # corregida por k


def test_2_5_sin_segundos_por_tick_no_valida(corrida_g_real):
    import copy
    from harvest_sim.datos import validar_trace
    malo = copy.deepcopy(corrida_g_real)
    del malo["mundo"]["segundos_por_tick"]
    assert any("segundos_por_tick" in e for e in validar_trace(malo))
    malo = copy.deepcopy(corrida_g_real)
    malo["schema_version"] = "2.4"
    assert any("2.5" in e for e in validar_trace(malo))


def test_factores_de_sensibilidad():
    r = resolver_real(dict(REAL, factores={"carro": {"velocidad_vacio": 2 / 3}, "cultivo": {"rendimiento": 4 / 3}}), 12.0)
    assert r["ticks_por_celda"]["carro"]["vacio"] == 3                       # 15 → 10 km/h
    assert r["rendimiento"]["media_kg"] == pytest.approx(0.6 * 144)          # 4.5 → 6 t/ha
    assert r["fichas"]["carro"]["origen"]["velocidad_vacio"]["factor"] == pytest.approx(2 / 3)
    with pytest.raises(ValueError, match="campo 'color'"):
        resolver_real(dict(REAL, factores={"carro": {"color": 2}}), 12.0)


def test_g_real_en_marcha_no_encierra_a_la_cosechadora_que_se_traslada():
    """Seed 7 de G real con descarga en marcha: la cita del carro quedaba en el paso del traslado de la cosechadora
    y los dos se esperaban para siempre (max_ticks). La cita ya no puede estar en ese paso."""
    import logging
    from harvest_sim.datos.experimentos import aplicar_estrategia, simulador_real
    logging.disable(logging.WARNING)
    base = json.loads((RAIZ / "config" / "escenario_g_real.json").read_text(encoding="utf-8"))
    config = aplicar_estrategia(base, "anticipada_plus")
    config["seed"] = 7
    config["politica"]["descarga_en_marcha"] = True
    trace = simulador_real(config)
    logging.disable(logging.NOTSET)
    assert trace["metricas"]["porcentaje_entregado"] == 100.0
