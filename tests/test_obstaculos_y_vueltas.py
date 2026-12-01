"""Obstáculos en medio del lote y medias vueltas: cabecera de ancho constante alrededor del obstáculo, recorrido a
vueltas sin callejones, vuelta en K visible (TRAYECTORIA) y la métrica vueltas_instantaneas en G realista."""

import json
import logging
import math

import pytest

from harvest_sim import rutas
from harvest_sim.config import cargar_config
from harvest_sim.datos.experimentos import aplicar_estrategia, simulador_real
from harvest_sim.datos.metricas import movimiento_cosechadoras
from harvest_sim.mapa import cobertura as cb
from harvest_sim.mundo import Mundo

from ayuda_datos import RAIZ


def _rect(x0, x1, y0, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def _medias_vueltas(orden):
    """Pasos seguidos entre vecinas que van en sentido contrario (a → b → a): voltearse en la celda."""
    malas = 0
    for a, b, c in zip(orden, orden[1:], orden[2:]):
        d1, d2 = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        malas += abs(d1[0]) + abs(d1[1]) == 1 and d2 == (-d1[0], -d1[1])
    return malas


LOTE = _rect(0, 23, 0, 15) - _rect(10, 13, 6, 9)  # obstáculo de 4 × 4 en medio
CAMINOS = {(x, -1) for x in range(-1, 25)}


def test_el_anillo_del_obstaculo_es_cerrado_y_de_ancho_k():
    cab = cb.cabecera(LOTE, 2)
    anillo = (_rect(8, 15, 4, 11) - _rect(10, 13, 6, 9))  # 2 celdas alrededor, esquinas incluidas
    assert anillo <= cab
    assert {(9, 5), (14, 5), (9, 10), (14, 10)} <= cab  # las esquinas que antes faltaban
    prof = cb.profundidad(LOTE)
    assert prof[(9, 6)] == 1 and prof[(8, 6)] == 2 and prof[(7, 6)] == 3


def test_vueltas_rodea_el_anillo_sin_voltearse():
    anillo = _rect(8, 15, 4, 11) - _rect(10, 13, 6, 9)
    prof = cb.profundidad(LOTE)
    orden = cb.vueltas(anillo, (8, 7), prof, (1, 0))
    assert sorted(orden) == sorted(anillo)
    assert _medias_vueltas(orden) == 0
    # empieza por la capa de afuera (la que tocan las pasadas) y termina pegado al obstáculo
    assert all(prof[c] == 2 for c in orden[:len([c for c in anillo if prof[c] == 2])])
    saltos = sum(1 for a, b in zip(orden, orden[1:]) if abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1)
    assert saltos <= 1  # a lo más el paso de una vuelta a la siguiente


def test_secuencia_alcanzable_sin_callejones_alrededor_del_obstaculo():
    r = cb.cobertura(LOTE, 2)
    orden, entradas, sin_alcance = cb.secuencia_alcanzable(r, (0, -1), CAMINOS)
    assert sin_alcance == 0 and sorted(orden) == sorted(LOTE)
    assert _medias_vueltas(orden) == 0
    anillo = _rect(8, 15, 4, 11) - _rect(10, 13, 6, 9)
    indices = sorted(orden.index(c) for c in anillo)
    assert indices[-1] - indices[0] == len(anillo) - 1  # el anillo se cosecha de corrido, en cuanto se alcanza


def test_media_vuelta_cuesta_mas_que_la_vuelta_en_u_por_rastrojo():
    c = cargar_config(RAIZ / "config" / "escenario_g_real.json")
    m = Mundo(c)
    giro90, giro180 = m.costos_de_giro()
    avance = c.real["ticks_por_celda"]["cosechadora"]["traslado"]
    assert giro180 == 3 * (giro90 + avance)
    # con espacio al lado, el A* da la vuelta por la fila vecina en vez de voltearse en su celda
    plan = rutas.astar_rumbo_tiempo((3, 1), "E", (0, 1), 0, 6, 3, set(), {}, giro90=giro90, giro180=giro180)
    rumbos = [p for p in plan]
    assert any(celda[1] != 1 for celda, _ in rumbos)


@pytest.mark.parametrize("rumbo, frente_libre", [("E", True), ("O", True), ("N", False), ("S", False)])
def test_trayectoria_de_la_vuelta_en_k(rumbo, frente_libre):
    m = Mundo(cargar_config(RAIZ / "config" / "escenario_g_real.json"))
    celda = (40, 30)  # campo en pie: sin rastrojo alrededor la curva igual empieza y termina en su celda
    if frente_libre:
        dx, dy = {"E": (1, 0), "O": (-1, 0), "N": (0, -1), "S": (0, 1)}[rumbo]
        m._en_pie.discard((celda[0] + dx, celda[1] + dy))
    puntos = m.trayectoria_vuelta_k(celda, rumbo)
    s = m.tamano_celda_m
    angulo = {"E": 0.0, "S": math.pi / 2, "O": math.pi, "N": 3 * math.pi / 2}[rumbo]
    x0, y0, t0 = puntos[0]
    x1, y1, t1 = puntos[-1]
    assert (x0, y0) == pytest.approx((celda[0] * s, celda[1] * s), abs=1e-6)
    assert (x1, y1) == pytest.approx((celda[0] * s, celda[1] * s), abs=1e-6)
    assert math.cos(t0 - angulo) == pytest.approx(1, abs=1e-6)
    assert math.cos(t1 - angulo) == pytest.approx(-1, abs=1e-6)  # queda al revés
    # nunca se aleja más de 2R de su celda; sin frente libre empieza de reversa (hacia atrás)
    radio = m.config.maquinas["radio_giro_m"]
    assert all(math.hypot(x - x0, y - y0) <= 2 * radio + 1e-6 for x, y, _ in puntos)
    adelante = (math.cos(angulo), math.sin(angulo))
    avance = (puntos[1][0] - x0) * adelante[0] + (puntos[1][1] - y0) * adelante[1]
    assert (avance > 0) == frente_libre


def test_metrica_cuenta_la_media_vuelta_sin_curva_aunque_espere():
    """En G realista la cosechadora siempre se queda k ticks en su celda: esperar no basta, hace falta la curva."""
    poses = [(0, 0, "S"), (1, 0, "E"), (1, 0, "E"), (1, 0, "E"), (1, 0, "O"), (0, 0, "O")]
    agentes = [{"id": "cosechadora_1", "tipo": "cosechadora", "capacidad": 10, "base": [0, 0]}]

    def trace(con_curva):
        ticks = []
        for t, (x, y, o) in enumerate(poses):
            cambios = [{"tipo": "AGENTE", "id": "cosechadora_1",
                        "set": {"pose": {"x": x, "y": y, "orientacion": o},
                                "estado": "EN_BASE" if t == 0 else "YENDO_A_CAMPO", "carga": 0}}]
            if con_curva and t == 2:
                cambios.append({"tipo": "TRAYECTORIA", "agente": "cosechadora_1", "tramo": "vuelta",
                                "puntos": [[12, 0, 0], [12, 0, math.pi]], "ticks": 2})
            ticks.append({"tick": t, "cambios": cambios})
        return {"schema_version": "2.4", "meta": {"total_ticks": len(poses) - 1}, "config": {},
                "mundo": {"ancho": 4, "alto": 4, "bodega": [0, 0], "bases": {"cosechadora_1": [0, 0]},
                          "obstaculos": [], "cabecera": [[0, 0], [1, 0]]},  # con hileras: la regla de la curva
                "agentes": agentes, "ticks": ticks}

    assert movimiento_cosechadoras(trace(False))["vueltas_instantaneas"] == 1
    assert movimiento_cosechadoras(trace(True))["vueltas_instantaneas"] == 0


@pytest.fixture(scope="module")
def corridas_g_real():
    logging.disable(logging.WARNING)
    base = json.loads((RAIZ / "config" / "escenario_g_real.json").read_text(encoding="utf-8"))
    resultado = {}
    for en_marcha in (False, True):
        config = aplicar_estrategia(base, "anticipada_plus")
        config["politica"]["descarga_en_marcha"] = en_marcha
        resultado[en_marcha] = simulador_real(config)
    logging.disable(logging.NOTSET)
    return resultado


@pytest.mark.parametrize("en_marcha", [False, True])
def test_g_real_sin_vueltas_instantaneas(corridas_g_real, en_marcha):
    m = corridas_g_real[en_marcha]["metricas"]
    assert m["porcentaje_entregado"] == 100.0 and m["vueltas_instantaneas"] == 0
    assert m["pasos_sobre_cultivo"] == 0 and m["entradas_de_lado"] == 0 and m["colisiones"] == 0


def test_g_real_en_marcha_pasa_grano_a_la_tasa_del_sinfin(corridas_g_real):
    """Antes solo pasaba grano al cambiar de celda (1 de cada k ticks): ~31 kg/tick en vez de 156."""
    trace = corridas_g_real[True]
    m = trace["metricas"]
    tasa = trace["config"]["tasa_transferencia"]
    assert m["grano_en_marcha"] / m["ticks_en_marcha"] > 0.8 * tasa
