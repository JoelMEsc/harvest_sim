"""Plan de costos y flota, F4: costos, ingreso y ganancia desde el trace (`datos/finanzas.py`), con cuentas a mano.

Trace de juguete: 1 tick = 1 h, jornada de 10 h, 2 cosechadoras y 1 carro, 15 h de corrida (2 días), 2 ha y 10 t:
4 t cosechadas en el tick 5 (día 0) y 6 t en el tick 12 (día 1), 100 L de diésel.
"""

import json

import pytest

from harvest_sim.datos.finanzas import economia, toneladas_por_dia
from harvest_sim.fichas import cargar_precios

PRECIOS = {
    "tarifa_cosecha_ha": 100.0, "proporcion_carro": 0.2, "renta_cosechadora_dia": 1000.0, "renta_carro_dia": 200.0,
    "renta_incluye_diesel": False, "precio_diesel_l": 25.0, "precio_maiz_t": 5000.0, "perdida_por_dia": 0.01,
    "jornada_h": 10.0, "costo_produccion_ha": 2000.0, "limite_ha": 200.0, "area_por_defecto_ha": 100.0,
}


def _trace(**cambios):
    ticks = [{"tick": t, "cambios": []} for t in range(16)]
    ticks[5]["cambios"].append({"tipo": "CELDA_COSECHADA", "celda": [1, 1], "agente": "cosechadora_1", "cantidad": 4000})
    ticks[12]["cambios"].append({"tipo": "CELDA_COSECHADA", "celda": [2, 1], "agente": "cosechadora_2", "cantidad": 6000})
    trace = {
        "agentes": [{"id": "cosechadora_1", "tipo": "cosechadora"}, {"id": "cosechadora_2", "tipo": "cosechadora"},
                    {"id": "carro_1", "tipo": "carro"}],
        "mundo": {"segundos_por_tick": 3600, "grano_por_celda": 50},
        "ticks": ticks,
        "metricas": {"tiempo_completacion": 15, "grano_total_entregado": 10000, "hectareas": 2.0,
                     "combustible_usado": 100.0, "por_agente": {"cosechadora_1": {"tiempo_ocioso": 3}}},
    }
    trace.update(cambios)
    return trace


def test_toneladas_por_dia():
    assert toneladas_por_dia(_trace(), 10) == [4.0, 6.0]
    assert toneladas_por_dia(_trace(), 24) == [10.0]  # una jornada de 24 h: todo es el día 0


def test_sin_cantidad_usa_el_grano_por_celda():
    trace = _trace()
    for tick in trace["ticks"]:
        for c in tick["cambios"]:
            c.pop("cantidad")
    assert toneladas_por_dia(trace, 10) == [0.05, 0.05]


def test_cuentas_a_mano_cobro_por_hora():
    e = economia(_trace(), PRECIOS)
    assert (e["horas"], e["dias"], e["flota"]) == (15, 2, {"cosechadoras": 2, "carros": 1})
    c = e["costos"]
    assert c["renta_cosechadoras"] == 2 * 1.5 * 1000       # 15 h = 1.5 jornadas
    assert c["renta_carros"] == 1 * 1.5 * 200
    assert c["diesel"] == 100 * 25
    assert e["toneladas_perdidas"] == pytest.approx(6 * 0.01 * 1)  # las 6 t del día 1; el día 0 no pierde
    assert c["perdidas_por_retraso"] == pytest.approx(0.06 * 5000)
    assert c["total_cosecha"] == pytest.approx(3000 + 300 + 2500 + 300)
    assert e["valor_cosecha"] == 10 * 5000
    assert e["ganancia_cosecha"] == pytest.approx(50000 - 6100)
    assert c["produccion"] == 2 * 2000
    assert e["utilidad_ciclo"] == pytest.approx(43900 - 4000)
    assert e["costo_cosecha_por_ha"] == 3050 and e["costo_cosecha_por_t"] == 610
    assert e["margen_cosecha"] == pytest.approx(43900 / 50000)
    # utilidad 0 con: (renta + diésel + producción) / ha / (precio × (1 − fracción perdida)) = 4900 / 4970
    assert e["punto_de_equilibrio_t_ha"] == pytest.approx(4900 / 4970, abs=1e-3)
    assert e["ocio_h"] == {"cosechadora_1": 3.0}


def test_cobro_por_dia_completo_y_por_hectarea():
    dia = economia(_trace(), PRECIOS, "dia")["costos"]
    assert (dia["renta_cosechadoras"], dia["renta_carros"]) == (2 * 2 * 1000, 1 * 2 * 200)
    ha = economia(_trace(), PRECIOS, "ha")["costos"]
    assert (ha["renta_cosechadoras"], ha["renta_carros"]) == (100 * 2, 0.2 * 100 * 2)


def test_con_la_renta_que_incluye_el_diesel_no_se_cobra_dos_veces():
    e = economia(_trace(), dict(PRECIOS, renta_incluye_diesel=True))
    assert e["costos"]["diesel"] == 0 and e["litros_diesel"] == 100


def test_en_un_solo_dia_no_hay_perdidas():
    e = economia(_trace(), dict(PRECIOS, jornada_h=24))
    assert e["dias"] == 1 and e["toneladas_perdidas"] == 0


def test_sin_tiempo_real_falla_con_un_mensaje_claro():
    trace = _trace(mundo={"grano_por_celda": 50})
    with pytest.raises(ValueError, match="segundos_por_tick"):
        economia(trace, PRECIOS)


def test_modo_desconocido_falla():
    with pytest.raises(ValueError, match="modo de cobro"):
        economia(_trace(), PRECIOS, "mes")


def test_con_la_ficha_real_el_cobro_por_hora_se_parece_a_la_maquila():
    """La renta diaria se derivó de la tarifa por ha a 4.5 ha/h: si la flota trabaja a ese ritmo, cobrar por hora y
    cobrar por hectárea dan casi lo mismo (aquí 1 cosechadora y 1 carro, 4.5 ha en 1 h)."""
    precios = cargar_precios()
    trace = _trace(agentes=[{"id": "cosechadora_1", "tipo": "cosechadora"}, {"id": "carro_1", "tipo": "carro"}])
    trace["metricas"].update(tiempo_completacion=1, hectareas=4.5)
    hora, ha = economia(trace, precios, "hora")["costos"], economia(trace, precios, "ha")["costos"]
    assert hora["renta_cosechadoras"] == pytest.approx(ha["renta_cosechadoras"], rel=0.01)
    assert hora["renta_carros"] == pytest.approx(ha["renta_carros"], rel=0.01)
    assert json.dumps(economia(trace, precios))  # todo el resultado se puede guardar como JSON
