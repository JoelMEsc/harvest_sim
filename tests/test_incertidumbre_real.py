"""G realista con incertidumbre: escenario_g_real_incertidumbre y la sincronía aleatoria de la descarga en marcha."""

import json
import logging
import random
from types import SimpleNamespace

import pytest

from harvest_sim.config import cargar_config
from harvest_sim.cosechadora import Cosechadora
from harvest_sim.datos.experimentos import aplicar_estrategia, simulador_real
from harvest_sim.datos.validacion import validar_trace

from ayuda_datos import RAIZ


class _MundoFalso:
    def __init__(self, extra: int):
        self.config = SimpleNamespace(incertidumbre={"duracion_extra_maxima": extra})
        self.pedidos = 0

    def azar(self, fuente):
        assert fuente == "duracion_en_marcha"
        self.pedidos += 1
        return random.Random(fuente)


def test_sin_extra_el_grano_fluye_de_inmediato_y_no_usa_el_azar():
    cosechadora, mundo = Cosechadora("cosechadora_1", 100), _MundoFalso(0)
    cosechadora.servicio = "s1"
    assert cosechadora._fluye_desde(50, mundo) == 50
    assert mundo.pedidos == 0


def test_la_sincronia_se_sortea_una_vez_por_servicio():
    cosechadora, mundo = Cosechadora("cosechadora_1", 100), _MundoFalso(21)
    cosechadora.servicio = "s1"
    desde = cosechadora._fluye_desde(100, mundo)
    assert 100 <= desde <= 121
    assert cosechadora._fluye_desde(110, mundo) == desde  # mismo servicio: no se vuelve a sortear
    assert mundo.pedidos == 1
    cosechadora.servicio = "s2"
    assert 300 <= cosechadora._fluye_desde(300, mundo) <= 321
    assert mundo.pedidos == 2


def test_escenario_g_real_incertidumbre_carga():
    config = cargar_config(RAIZ / "config" / "escenario_g_real_incertidumbre.json")
    assert config.incertidumbre["duracion_extra_maxima"] == 21
    assert config.incertidumbre["retraso_mensajes"] == {"probabilidad": 0.1, "maximo": 7}
    assert config.politica["velocidad_por_suelo"] is True


@pytest.fixture(scope="module")
def corridas():
    logging.disable(logging.WARNING)
    base = json.loads((RAIZ / "config" / "escenario_g_real_incertidumbre.json").read_text(encoding="utf-8"))
    resultado = {}
    for en_marcha in (False, True):
        config = aplicar_estrategia(base, "anticipada_plus")
        config["politica"]["descarga_en_marcha"] = en_marcha
        resultado[en_marcha] = simulador_real(config)
    logging.disable(logging.NOTSET)
    return resultado


@pytest.mark.parametrize("en_marcha", [False, True])
def test_g_real_con_incertidumbre_termina_y_valida(corridas, en_marcha):
    trace = corridas[en_marcha]
    assert validar_trace(trace) == []
    m = trace["metricas"]
    assert m["porcentaje_entregado"] == 100.0 and m["colisiones"] == 0
    assert m["pasos_sobre_cultivo"] == 0
    if en_marcha:
        assert m["grano_en_marcha"] > 0
