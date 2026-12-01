"""Plan de costos y flota, F3: ficha de precios con el origen de cada dato y unidades de dinero, días y %.

La ficha es `config/precios/mexico_2026.json`; las fuentes, `config/fuentes.json` (cada una abierta y leída el
2026-12-01). Estas pruebas no fijan los precios (cambian con la ficha): revisan que cada dato tenga origen, que las
conversiones sean correctas y que las cuentas derivadas de la ficha cuadren con sus fuentes.
"""

import json

import pytest

from harvest_sim import fichas as f
from harvest_sim import unidades as u

PRECIOS = "precios/mexico_2026.json"


@pytest.fixture(scope="module")
def precios():
    return f.cargar_precios(PRECIOS)


# ---------------------------------------------------------------- unidades nuevas (cuentas a mano)

@pytest.mark.parametrize("texto, esperado, dimension", [
    ("4175 MXN/ha", 4175 / 1e4, u.DINERO_POR_AREA),
    ("26.97 MXN/L", 26.97 * 1e3, u.DINERO_POR_VOLUMEN),
    ("5242.85 MXN/t", 5242.85 / 1e3, u.DINERO_POR_MASA),
    ("188000 MXN/día", 188000 / 86400, u.DINERO_POR_TIEMPO),
    ("0.2 %/día", 0.002 / 86400, u.POR_TIEMPO),
    ("10 h/día", 10 / 24, u.ADIMENSIONAL),
    ("200 ha", 2e6, u.AREA),
])
def test_unidades_de_dinero_dias_y_porcentaje(texto, esperado, dimension):
    assert u.a_si(texto) == pytest.approx(esperado, rel=1e-12)
    assert u.dimension(texto) == dimension


def test_el_dinero_no_se_confunde_con_otra_dimension():
    assert u.dimension("1 MXN/L") != u.dimension("1 kg/L")
    assert u.dimension("1 MXN/día") != u.POR_TIEMPO


# ---------------------------------------------------------------- la ficha

def test_la_ficha_carga_y_cada_dato_tiene_origen(precios):
    ficha = f.cargar_ficha(PRECIOS)
    assert ficha.tipo == "precios" and set(ficha.si) == set(f.CAMPOS["precios"])
    assert all(len(o) == 1 for o in ficha.origen.values())
    citadas = {o["fuente"] for o in ficha.origen.values() if "fuente" in o}
    fuentes = f.cargar_fuentes()
    assert citadas <= set(fuentes)
    assert all(fuentes[c]["verificada"] for c in citadas), "las fuentes de los precios se abrieron y leyeron"


def test_valores_en_las_unidades_del_dueno(precios):
    assert precios["precio_diesel_l"] == 26.97
    assert precios["precio_maiz_t"] == 5242.85
    assert precios["perdida_por_dia"] == pytest.approx(0.002)
    assert precios["jornada_h"] == 10
    assert precios["limite_ha"] == 200 and precios["area_por_defecto_ha"] == 100
    assert precios["renta_incluye_diesel"] is True


def test_el_limite_es_la_pequena_propiedad_de_temporal(precios):
    """Ley Agraria: 100 ha de riego, y una de riego se computa por dos de temporal (El Pueblito es de temporal)."""
    assert precios["limite_ha"] == 100 * 2


def test_las_rentas_cuadran_con_su_derivacion(precios):
    """Renta diaria = tarifa por ha × 4.5 ha/h (G real) × jornada; el carro, 9.25 / 46.05 de la cosechadora (Iowa)."""
    por_jornada = precios["tarifa_cosecha_ha"] * 4.5 * precios["jornada_h"]
    assert precios["renta_cosechadora_dia"] == pytest.approx(por_jornada, rel=0.01)
    assert precios["proporcion_carro"] == pytest.approx(9.25 / 46.05, abs=0.005)
    assert precios["renta_carro_dia"] == pytest.approx(precios["renta_cosechadora_dia"] * 9.25 / 46.05, rel=0.01)


def test_ordenes_de_magnitud(precios):
    """Contrastes con las mismas fuentes: el costo de cosechar es una fracción chica del costo de producir, y una
    hectárea de 4.5 t vale menos que su costo de producción a ~5 200 MXN/t (la crisis que reporta la fuente)."""
    assert 0.03 < precios["tarifa_cosecha_ha"] / precios["costo_produccion_ha"] < 0.15
    assert 4.5 * precios["precio_maiz_t"] < precios["costo_produccion_ha"]


# ---------------------------------------------------------------- errores

def _ficha(tmp_path, cambios):
    datos = json.loads((f.RAIZ / "config" / PRECIOS).read_text(encoding="utf-8"))
    datos.update(cambios)
    ruta = tmp_path / "precios.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return ruta


@pytest.mark.parametrize("cambio, mensaje", [
    ({"renta_incluye_diesel": {"valor": "0.5", "supuesto": "x"}}, "0 o 1"),
    ({"precio_maiz": {"valor": "5000 MXN/L", "supuesto": "x"}}, "dimensión"),
    ({"precio_diesel": {"valor": "0 MXN/L", "supuesto": "x"}}, "positivo"),
    ({"jornada": {"valor": "30 h/día", "supuesto": "x"}}, "jornada"),
    ({"perdida_por_dia": {"valor": "150 %/día", "supuesto": "x"}}, "perdida_por_dia"),
    ({"area_por_defecto": {"valor": "300 ha", "supuesto": "x"}}, "límite"),
    ({"tarifa_cosecha": {"valor": "4175 MXN/ha"}}, "exactamente uno"),
])
def test_ficha_mal_formada_falla(tmp_path, cambio, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        f.cargar_precios(_ficha(tmp_path, cambio))


def test_una_ficha_de_maquina_no_es_de_precios():
    with pytest.raises(ValueError, match="precios"):
        f.cargar_precios("maquinas/jd_s7_700.json")
