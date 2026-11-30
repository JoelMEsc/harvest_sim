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
    g = json.loads((RAIZ / "config" / "escenario_g.json").read_text(encoding="utf-8"))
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
