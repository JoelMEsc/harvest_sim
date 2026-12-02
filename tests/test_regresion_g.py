"""Regresión del campo real (G): celdas, hileras, descarga en marcha y G real, con `anticipada_plus`.  [Joel]

`tests/fixtures/regresion_g.json` guarda, por configuración, las métricas escalares y la huella de todos
los ticks (ver `tools/generar_regresion_g.py`). Cualquier cambio en una corrida de G, aunque no cambie los
totales, hace fallar esta prueba.

Si el cambio es a propósito: `python tools/generar_regresion_g.py`, y el PR explica por qué cambió G (y se
regeneran los traces de G que usa Unity con `tools/exportar_traces_unity.py`).
"""

import json

import pytest

from ayuda_datos import RAIZ, cargar_script

GENERADOR = cargar_script("tools/generar_regresion_g.py")
ESPERADAS = json.loads((RAIZ / "tests" / "fixtures" / "regresion_g.json").read_text(encoding="utf-8"))


def test_fixture_cubre_las_cuatro_configuraciones():
    assert sorted(ESPERADAS) == sorted(GENERADOR.ESCENARIOS)


@pytest.mark.parametrize("nombre", GENERADOR.ESCENARIOS)
def test_regresion_g(nombre):
    distintas = GENERADOR.diferencias(ESPERADAS[nombre], GENERADOR.linea_base(nombre))
    assert not distintas, (
        f"{nombre} cambió (esperado, actual): {distintas}. Si es a propósito, regenera con "
        "`python tools/generar_regresion_g.py` y explica el cambio en el PR.")


def test_diferencias_detecta_un_cambio_solo_en_la_trayectoria():
    """La huella atrapa cambios que no mueven los totales (el caso del trace de G en Unity, 30 nov 2026)."""
    esperada = ESPERADAS["escenario_g"]
    otra = json.loads(json.dumps(esperada))
    otra["huella"] = "0" * 64
    assert set(GENERADOR.diferencias(esperada, otra)) == {"huella"}
    otra = json.loads(json.dumps(esperada))
    otra["metricas"]["tiempo_ocioso_total"] += 1
    assert set(GENERADOR.diferencias(esperada, otra)) == {"metricas.tiempo_ocioso_total"}
