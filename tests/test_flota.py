"""Plan de costos y flota, F5: recomendación de flota (`datos/flota.py`, `tools/recomendar_flota.py`).

Las corridas completas (100 ha, 12 corridas, ~5 min) están en docs/decisiones.md (F5). Aquí: la estimación rápida
contra horas simuladas medidas, el ranking y la sensibilidad con datos sintéticos, y una recomendación de punta a
punta en un campo de 6 ha.
"""

import json

import pytest

from ayuda_datos import RAIZ, cargar_script
from harvest_sim.datos import flota as F
from harvest_sim.fichas import cargar_precios


@pytest.fixture(scope="module")
def precios():
    return cargar_precios()


@pytest.fixture(scope="module")
def maquinas():
    return F.flota_de_fichas()


# ---------------------------------------------------------------- 1. estimación rápida

# Horas simuladas con anticipada_plus, seed 0 (docs/decisiones.md, F2 y F5): (lado en m, cosechadoras, carros) -> h
SIMULADAS = {(1000, 1, 1): 17.79, (1000, 2, 2): 9.50, (1000, 3, 3): 6.54, (1000, 2, 1): 11.71, (1000, 3, 1): 10.37,
             (1000, 4, 1): 11.09, (1000, 4, 2): 6.28, (707.1, 1, 1): 8.51, (707.1, 2, 1): 5.04, (707.1, 3, 1): 4.28,
             (707.1, 3, 2): 3.41}


@pytest.mark.parametrize("caso", sorted(SIMULADAS))
def test_la_estimacion_rapida_se_acerca_a_la_simulacion(caso, maquinas, precios):
    lado, c, k = caso
    e = F.estimar(lado, lado, c, k, maquinas, precios)
    horas = SIMULADAS[caso]
    assert e["horas"] == pytest.approx(horas, rel=0.15)
    assert abs(e["dias"] - max(1, -(-horas // precios["jornada_h"]))) <= 1, "error de días ≤ 1 (listo cuando de F5)"


def test_mas_maquinas_no_tardan_mas_y_un_carro_limita(maquinas, precios):
    horas = {(c, k): F.estimar(1000, 1000, c, k, maquinas, precios)["horas"] for c in (1, 2, 4) for k in (1, 2, 4)}
    assert horas[(2, 2)] < horas[(1, 1)] and horas[(4, 4)] < horas[(2, 2)]
    assert horas[(4, 1)] == horas[(2, 1)], "con un carro, más cosechadoras no adelantan: el carro limita"
    assert F.estimar(1000, 1000, 4, 1, maquinas, precios)["limita"] == "carros"


def test_flota_invalida(maquinas, precios):
    with pytest.raises(ValueError, match="al menos"):
        F.estimar(100, 100, 0, 1, maquinas, precios)


# ---------------------------------------------------------------- 2. candidatas

def _estimaciones(ganancias):
    return [{"cosechadoras": c, "carros": k, "ganancia_cosecha": g} for (c, k), g in ganancias.items()]


def test_candidatas_son_la_mejor_y_sus_vecinas():
    ganancias = {(c, k): -abs(c - 3) - abs(k - 2) * 1.5 for c in range(1, 5) for k in range(1, 5)}
    elegidas = F.candidatas(_estimaciones(ganancias), 4)
    assert elegidas[0] == (3, 2)
    assert set(elegidas[1:]) <= {(2, 2), (4, 2), (3, 1), (3, 3)}
    assert len(elegidas) == 4


def test_con_pocas_vecinas_se_llena_con_las_siguientes():
    elegidas = F.candidatas(_estimaciones({(1, 1): 10, (1, 2): 1, (2, 1): 2, (2, 2): 9}), 4)
    assert elegidas == [(1, 1), (2, 1), (1, 2), (2, 2)]


# ---------------------------------------------------------------- 4. ranking (sintético)

def test_gana_la_de_mayor_ganancia_si_la_diferencia_es_significativa():
    ganancias = {(2, 2): {0: 110, 1: 111, 2: 112}, (1, 1): {0: 100, 1: 100.5, 2: 101}}
    r = F.clasificar(ganancias, {(2, 2): 50, (1, 1): 40})
    assert r["recomendada"] == [2, 2] and not r["empate"]
    otra = next(f for f in r["flotas"] if f["flota"] == [1, 1])
    assert otra["diferencia_contra_mejor"] == pytest.approx(10.5) and otra["significativa"]


def test_empate_dentro_del_ic_recomienda_la_mas_barata():
    ganancias = {(2, 2): {0: 110, 1: 90, 2: 105}, (1, 1): {0: 100, 1: 101, 2: 99}}
    r = F.clasificar(ganancias, {(2, 2): 50, (1, 1): 40})
    assert r["mayor_ganancia"] == [2, 2]
    assert r["recomendada"] == [1, 1] and r["empate"]


def test_la_diferencia_es_pareada_por_seed():
    """Con mucha variación entre seeds pero la misma ventaja en cada una, la diferencia pareada sí es significativa."""
    ganancias = {(2, 1): {0: 100, 1: 200, 2: 300}, (1, 1): {0: 98, 1: 198, 2: 298}}
    r = F.clasificar(ganancias, {(2, 1): 10, (1, 1): 5})
    otra = next(f for f in r["flotas"] if f["flota"] == [1, 1])
    assert otra["diferencia_ic95"] == 0 and otra["significativa"]
    assert r["recomendada"] == [2, 1]


# ---------------------------------------------------------------- 5. sensibilidad (traces de juguete)

def _traza(horas, cosechadoras, carros, kg_por_dia):
    """1 tick = 1 h; kg_por_dia[d] cosechados al inicio del día d (jornada de 10 h)."""
    ticks = [{"tick": 10 * d, "cambios": [{"tipo": "CELDA_COSECHADA", "celda": [0, d], "agente": "cosechadora_1",
                                          "cantidad": kg}]} for d, kg in enumerate(kg_por_dia)]
    agentes = ([{"id": f"cosechadora_{i}", "tipo": "cosechadora"} for i in range(cosechadoras)]
               + [{"id": f"carro_{i}", "tipo": "carro"} for i in range(carros)])
    return {"agentes": agentes, "mundo": {"segundos_por_tick": 3600}, "ticks": ticks,
            "metricas": {"tiempo_completacion": horas, "grano_total_entregado": sum(kg_por_dia), "hectareas": 10.0,
                         "combustible_usado": 0.0}}


def test_la_sensibilidad_detecta_cuando_cambia_la_recomendacion(precios):
    """Flota chica: 30 h (3 días, pierde grano). Flota doble: 15 h (2 días). Con la pérdida de la ficha gana la chica
    (paga casi lo mismo de renta y pierde poco); con la renta 20 % más barata o la pérdida más alta, ¿cambia?"""
    p = dict(precios, perdida_por_dia=0.05, renta_cosechadora_dia=10000.0, renta_carro_dia=2000.0)
    chica = _traza(30, 1, 1, [100000, 100000, 100000])
    doble = _traza(15, 2, 2, [200000, 100000])
    trazas = {(1, 1): {0: chica}, (2, 2): {0: doble}}
    filas = F.sensibilidad(trazas, p, campos=("perdida_por_dia", "precio_maiz_t"))
    assert {(f["precio"], f["factor"]) for f in filas} == {("perdida_por_dia", 0.8), ("perdida_por_dia", 1.2),
                                                           ("precio_maiz_t", 0.8), ("precio_maiz_t", 1.2)}
    base = F._evaluar(trazas, p, "hora")["recomendada"]
    assert all(f["cambia"] == (f["recomendada"] != base) for f in filas)
    # sin pérdida por retraso, la flota doble ya no gana nada y empata en renta: la recomendada es la chica
    sin_perdida = F._evaluar(trazas, dict(p, perdida_por_dia=0.0), "hora")["recomendada"]
    assert sin_perdida == [1, 1]
    assert base == [2, 2], "con 5 %/día la flota doble evita perder grano y gana"


# ---------------------------------------------------------------- de punta a punta

def test_recomendacion_de_punta_a_punta_en_un_campo_chico(precios, tmp_path):
    avances = []
    r = F.recomendar(300, 200, precios, max_cosechadoras=2, max_carros=2, seeds=2, max_candidatas=2,
                     avance=lambda hechas, total: avances.append((hechas, total)))
    assert avances[-1] == (4, 4)
    assert len(r["estimaciones"]) == 4 and len(r["candidatas"]) == 2
    assert r["recomendada"] in r["candidatas"]
    assert {tuple(f["flota"]) for f in r["flotas"]} == {tuple(c) for c in r["candidatas"]}
    assert all(f["dias_medios"] == 1 for f in r["flotas"]), "6 ha se cosechan en menos de una jornada"
    assert len(r["sensibilidad"]) == 2 * len(F.PRECIOS_SENSIBLES)
    json.dumps(r)  # se puede guardar o mandar por HTTP (F6)
    herramienta = cargar_script("tools/recomendar_flota.py")
    resumen = herramienta.texto(r)
    assert "Flota recomendada" in resumen and "Sensibilidad" in resumen


def test_campo_mas_grande_que_el_limite_falla(precios):
    with pytest.raises(ValueError, match="límite"):
        F.recomendar(2000, 2000, precios)


def test_la_base_es_g_real():
    base = json.loads((RAIZ / "config" / "escenario_g_real.json").read_text(encoding="utf-8"))
    config = F.config_de_campo(500, 400, 3, 2, 7, base)
    assert config["campo"] == {"largo_m": 500, "ancho_m": 400} and "mapa" not in config
    assert (config["num_cosechadoras"], config["num_carros"], config["seed"]) == (3, 2, 7)
    assert config["real"]["cosechadora"] == base["real"]["cosechadora"]


# ---------------------------------------------------------------- plazo (los días que el dueño tiene)

def _con_plazo(precios):
    p = dict(precios, perdida_por_dia=0.0, renta_cosechadora_dia=10000.0, renta_carro_dia=2000.0)
    chica = _traza(30, 1, 1, [100000, 100000, 100000])   # 3 días de 10 h
    doble = _traza(15, 2, 2, [200000, 100000])           # 2 días
    return p, {(1, 1): {0: chica}, (2, 2): {0: doble}}


def test_sin_plazo_gana_la_chica_y_con_plazo_solo_cuentan_las_que_alcanzan(precios):
    """Sin pérdida por retraso la flota chica gana (misma renta, menos máquinas ociosas); si el dueño solo tiene 2
    días, la chica no es una opción aunque gane más."""
    p, trazas = _con_plazo(precios)
    assert F._evaluar(trazas, p, "hora")["recomendada"] == [1, 1]
    r = F._evaluar(trazas, p, "hora", plazo_dias=2)
    assert r["recomendada"] == [2, 2]
    assert r["fuera_de_plazo"] == [{"flota": [1, 1], "dias_max": 3, "horas_max": 30.0}]
    assert [f["flota"] for f in r["flotas"]] == [[2, 2]]


def test_una_flota_que_se_pasa_en_una_sola_seed_queda_fuera(precios):
    p, trazas = _con_plazo(precios)
    trazas[(2, 2)][1] = _traza(25, 2, 2, [200000, 50000, 50000])  # otra seed: 3 días
    r = F._evaluar(trazas, p, "hora", plazo_dias=2)
    assert r["recomendada"] is None and {tuple(f["flota"]) for f in r["fuera_de_plazo"]} == {(1, 1), (2, 2)}


def test_ninguna_alcanza(precios):
    p, trazas = _con_plazo(precios)
    r = F._evaluar(trazas, p, "hora", plazo_dias=1)
    assert r["recomendada"] is None and r["flotas"] == []
    assert [f["flota"] for f in r["fuera_de_plazo"]] == [[2, 2], [1, 1]], "de la más rápida a la más lenta"


def test_con_plazo_la_jornada_entra_a_la_sensibilidad(precios):
    p, trazas = _con_plazo(precios)
    filas = F.sensibilidad(trazas, dict(p, jornada_h=15.0), campos=("jornada_h",), plazo_dias=2)
    # jornada de 15 h: la chica (30 h) cabe en 2 días y gana; con 12 h (× 0.8) ya no cabe y queda la doble
    assert F._evaluar(trazas, dict(p, jornada_h=15.0), "hora", 2)["recomendada"] == [1, 1]
    menos = next(f for f in filas if f["factor"] == 0.8)
    assert menos["recomendada"] == [2, 2] and menos["cambia"]


@pytest.mark.parametrize("plazo", [0, -1, 1.5, True])
def test_plazo_invalido(precios, plazo):
    with pytest.raises(ValueError, match="plazo"):
        F.recomendar(300, 200, precios, plazo_dias=plazo)


def test_resumen_sin_flota_en_plazo():
    herramienta = cargar_script("tools/recomendar_flota.py")
    r = {"campo": {"largo_m": 300, "ancho_m": 200, "hectareas": 6}, "modo_cobro": "hora", "seeds": 2, "plazo_dias": 1,
         "jornada_h": 10, "recomendada": None, "fuera_de_plazo": [{"flota": [2, 2], "dias_max": 2, "horas_max": 12.5}]}
    texto = herramienta.texto(r)
    assert "Ninguna flota simulada termina en 1 día(s)" in texto and "2+2: 12.5 h" in texto
