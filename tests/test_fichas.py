"""Fichas de máquinas con origen de cada dato, conversiones y contrastes de orden de magnitud (G realista, R0)."""

import json

import pytest

from harvest_sim import fichas as f
from harvest_sim import unidades as u

COSECHADORA, CARRO, CULTIVO = "maquinas/jd_s7_700.json", "maquinas/kinze_1121_jd_8r410.json", "maquinas/maiz_el_pueblito.json"


@pytest.fixture(scope="module")
def flota():
    return f.flota(f.cargar_ficha(COSECHADORA), f.cargar_ficha(CARRO), f.cargar_ficha(CULTIVO))


# ---------------------------------------------------------------- conversiones (calculadas a mano)

@pytest.mark.parametrize("texto, esperado", [
    ("1100 bu", 1100 * 0.0352391),
    ("10600 L", 10.6),
    ("150 L/s", 0.150),
    ("550 bu/min", 550 * 0.0352391 / 60),
    ("6 km/h", 6 / 3.6),
    ("402 hp", 402 * 745.69987),
    ("302 kW", 302_000),
    ("56 lb", 56 * 0.45359237),
    ("4.5 t/ha", 0.45),
    ("6.31 m", 6.31),
    ("0.835 kg/L", 835),
    ("0.75", 0.75),
])
def test_conversiones(texto, esperado):
    assert u.a_si(texto) == pytest.approx(esperado, rel=1e-9)


def test_g_por_kwh_ida_y_vuelta():
    assert u.a_si("398 g/kWh") * 1e3 * 3.6e6 == pytest.approx(398)


@pytest.mark.parametrize("texto", ["12 furlongs", "3 L/s/s", "km/h"])
def test_unidad_invalida(texto):
    with pytest.raises(ValueError):
        u.a_si(texto)


# ---------------------------------------------------------------- origen obligatorio

def _ficha(tmp_path, cambios):
    datos = json.loads((f.RAIZ / "config" / CARRO).read_text(encoding="utf-8"))
    datos.update(cambios)
    ruta = tmp_path / "ficha.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return ruta


def test_las_fichas_reales_cargan_y_todo_dato_tiene_origen():
    for ruta in (COSECHADORA, CARRO, CULTIVO):
        ficha = f.cargar_ficha(ruta)
        # todos los obligatorios; de los opcionales (velocidad por camino del carro), los que traiga
        assert ficha.si and set(ficha.si) == set(ficha.origen)
        assert set(f.CAMPOS[ficha.tipo]) <= set(ficha.si) <= set(f.CAMPOS[ficha.tipo]) | set(f.CAMPOS_OPCIONALES.get(ficha.tipo, {}))
        assert all(len(o) == 1 for o in ficha.origen.values())


@pytest.mark.parametrize("cambio, mensaje", [
    ({"capacidad": {"valor": "1100 bu"}}, "exactamente uno"),
    ({"capacidad": {"valor": "1100 bu", "fuente": "kinze-my2026", "supuesto": "x"}}, "exactamente uno"),
    ({"capacidad": {"valor": "1100 bu", "fuente": "no-existe"}}, "no está en config/fuentes.json"),
    ({"capacidad": {"valor": "1100 bu", "supuesto": "  "}}, "supuesto vacío"),
    ({"capacidad": {"valor": "1100 kg", "fuente": "kinze-my2026"}}, "dimensión"),
    ({"color": {"valor": "1", "supuesto": "x"}}, "desconocidos"),
])
def test_dato_sin_origen_o_mal_formado_falla(tmp_path, cambio, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        f.cargar_ficha(_ficha(tmp_path, cambio))


def test_campo_faltante_falla(tmp_path):
    datos = json.loads((f.RAIZ / "config" / CARRO).read_text(encoding="utf-8"))
    del datos["tanque"]
    ruta = tmp_path / "ficha.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ValueError, match="faltan"):
        f.cargar_ficha(ruta)


def test_cada_fuente_tiene_url_fecha_y_si_se_verifico():
    fuentes = f.cargar_fuentes()
    assert fuentes
    for clave, fuente in fuentes.items():
        assert fuente["url"].startswith("http"), clave
        assert isinstance(fuente["verificada"], bool), clave
        if not fuente["verificada"]:
            assert fuente.get("nota"), f"{clave}: una fuente sin verificar dice por qué"


# ---------------------------------------------------------------- derivados y contrastes (ADR del método)

def test_derivados_en_kg(flota):
    assert flota.kg_por_litro == pytest.approx(0.7208, abs=1e-4)      # 56 lb / 35.24 L
    assert flota.tolva_kg == pytest.approx(7641, abs=1)                 # 10 600 L
    assert flota.capacidad_carro_kg == pytest.approx(27941, abs=1)      # 1100 bu × 56 lb


def test_contrastes_de_orden_de_magnitud(flota):
    c = f.contrastes(flota)
    assert 5 <= c["llenado_tolva_min"] <= 15
    assert 60 <= c["descarga_tolva_s"] <= 90
    assert 3 <= c["tolvas_por_carro"] <= 4
    assert 3 <= c["ha_por_hora_teoricas"] <= 8


def test_consumo_del_tractor_medido_por_el_dlg(flota):
    """Transporte pesado 160 kW × 398 g/kWh ≈ 76 L/h; ligero 26 kW × 751 g/kWh ≈ 23 L/h (diésel a 0.835 kg/L)."""
    assert f.litros_por_hora_dlg(flota.carro, flota.cultivo, cargado=True) == pytest.approx(76.3, abs=0.2)
    assert f.litros_por_hora_dlg(flota.carro, flota.cultivo, cargado=False) == pytest.approx(23.4, abs=0.2)
