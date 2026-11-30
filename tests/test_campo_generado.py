"""Plan de costos y flota, F1: campo rectangular generado al momento y reparto balanceado entre cosechadoras."""

import json
import logging

import pytest

from ayuda_datos import RAIZ, cargar_script
from harvest_sim import rutas
from harvest_sim.config import cargar_config
from harvest_sim.mapa.rectangulo import TAMANO_CELDA_M, mapa_rectangular
from harvest_sim.mundo import Mundo


def _escenario(tmp_path, **cambios):
    g = json.loads((RAIZ / "config" / "escenario_g_real.json").read_text(encoding="utf-8"))
    g.pop("mapa")
    g.update(nombre="campo_prueba", campo={"largo_m": 300, "ancho_m": 200})
    g.update(cambios)
    ruta = tmp_path / "escenario.json"
    ruta.write_text(json.dumps(g), encoding="utf-8")
    return ruta


def _cargas(mundo):
    return sorted(sum(len(c) for _, c in zona) for zona in mundo._zonas.values())


# ---------------------------------------------------------------- generador

@pytest.mark.parametrize("largo, ancho", [(300, 200), (1000, 1000), (1414, 707)])
def test_el_area_simulada_es_la_pedida(largo, ancho):
    m = mapa_rectangular(largo, ancho)
    celdas = len(m["lotes"]["A"])
    assert celdas * TAMANO_CELDA_M ** 2 == pytest.approx(largo * ancho, rel=0.03)  # celdas enteras de 12 m


def test_el_camino_rodea_el_campo_y_llega_a_la_bodega():
    m = mapa_rectangular(300, 200)
    transitables = {tuple(c) for c in m["caminos"]}
    desde_bodega = rutas.distancias(tuple(m["bodega"]), m["ancho"], m["alto"],
                                    {(x, y) for x in range(m["ancho"]) for y in range(m["alto"])} - transitables)
    assert transitables <= set(desde_bodega), "toda la red de caminos y el patio, conectados con la bodega"
    campo = {tuple(c) for c in m["lotes"]["A"]}
    assert all(any(v in transitables for v in ((x, y - 1), (x, y + 1), (x - 1, y), (x + 1, y)))
               for x, y in campo if x in (1, m["ancho"] - 2) or y in (2, m["alto"] - 2)), "la orilla toca el camino"


@pytest.mark.parametrize("largo, ancho, mensaje", [
    (300, 40, "al menos 60 m"),
    (0, 200, "número positivo"),
    ("300", 200, "número positivo"),
])
def test_medidas_invalidas(largo, ancho, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        mapa_rectangular(largo, ancho)


def test_campo_en_la_configuracion(tmp_path):
    c = cargar_config(_escenario(tmp_path))
    assert c.mapa["archivo"] == "generado:campo_300x200" and len(c.mapa["sha256"]) == 64
    assert (c.ancho, c.alto) == (27, 20)
    with pytest.raises(ValueError, match="campo o mapa"):
        cargar_config(_escenario(tmp_path, mapa="mapas/el_pueblito.json"))
    with pytest.raises(ValueError, match="largo_m"):
        cargar_config(_escenario(tmp_path, campo={"largo_m": 300}))


def test_un_campo_generado_se_simula_y_respeta_las_reglas(tmp_path):
    from harvest_sim.datos import validar_trace
    from harvest_sim.datos.experimentos import aplicar_estrategia, simulador_real
    logging.disable(logging.WARNING)
    base = json.loads(_escenario(tmp_path).read_text(encoding="utf-8"))
    trace = simulador_real(aplicar_estrategia(base, "anticipada_plus"))
    logging.disable(logging.NOTSET)
    assert validar_trace(trace) == []
    assert trace["schema_version"] == "2.5" and trace["metricas"]["porcentaje_entregado"] == 100.0
    assert trace["metricas"]["hectareas"] == pytest.approx(6.12, abs=0.01)
    r = cargar_script("tools/verificar_terreno.py").revisar_trace(trace)
    assert (r["r12"], r["r13_carros"], r["r15"], r["colisiones"]) == (0, 0, 0, 0)


# ---------------------------------------------------------------- reparto balanceado (solo con real)

@pytest.mark.parametrize("cosechadoras", [2, 3, 4])
def test_rectangulo_en_bandas_iguales(tmp_path, cosechadoras):
    m = Mundo(cargar_config(_escenario(tmp_path, campo={"largo_m": 1000, "ancho_m": 1000},
                                       num_cosechadoras=cosechadoras)))
    cargas = _cargas(m)
    assert len(cargas) == cosechadoras
    assert cargas[-1] - cargas[0] <= 84  # a lo más una fila de 83 celdas de diferencia


def test_el_pueblito_con_tres_cosechadoras_reparte_parejo_y_con_dos_no_cambia(tmp_path):
    g = json.loads((RAIZ / "config" / "escenario_g_real.json").read_text(encoding="utf-8"))
    g["mapa"] = str(RAIZ / "config" / "mapas" / "el_pueblito.json")

    def mundo(n):
        ruta = tmp_path / f"g{n}.json"
        ruta.write_text(json.dumps(dict(g, num_cosechadoras=n)), encoding="utf-8")
        return Mundo(cargar_config(ruta))
    assert _cargas(mundo(2)) == [853, 919]          # lotes completos, como siempre
    tres = _cargas(mundo(3))
    assert max(tres) <= 1.15 * sum(tres) / 3        # antes: 919 / 501 / 352 (el lote C marcaba el tiempo)


def test_sin_real_el_reparto_es_el_de_siempre(tmp_path):
    """G (sin real) con 3 cosechadoras reparte lotes completos como siempre: el lote C (919 celdas) entero."""
    g = json.loads((RAIZ / "config" / "escenario_g_hileras.json").read_text(encoding="utf-8"))
    g["mapa"] = str(RAIZ / "config" / "mapas" / "el_pueblito.json")
    ruta = tmp_path / "g3.json"
    ruta.write_text(json.dumps(dict(g, num_cosechadoras=3)), encoding="utf-8")
    m = Mundo(cargar_config(ruta))
    assert m.config.real is None and max(_cargas(m)) == 919
