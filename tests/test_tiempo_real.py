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
                                    "carro": {"vacio": 2, "cargado": 3}}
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
    # cuarto de vuelta: π · 7.5 m / 2 a 5 km/h = 8.48 s = 6 ticks de 1.44 s, menos 3 del avance en traslado
    assert (giro90, giro180) == (3, 12)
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
