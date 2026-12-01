"""Plan de costos y flota, F7: dashboard económico y de flota (`viz/dashboard_finanzas.py`) y sus rutas del servidor.

La página se genera sin ventana, trae los indicadores y las tablas, incrusta sus gráficas (se abre sin servidor ni
red) y muestra el origen de cada precio.
"""

import json
import re
import threading

import pytest

from ayuda_datos import RAIZ, cargar_script
from harvest_sim.datos.finanzas import economia
from harvest_sim.fichas import cargar_precios

D = cargar_script("viz/dashboard_finanzas.py")
FINANZAS = cargar_script("tests/test_finanzas.py")


@pytest.fixture(scope="module")
def precios():
    return cargar_precios()


def recomendacion(plazo=2, recomendada=(2, 2), fuera=True):
    fila = {"ganancia_ic95": 1000.0, "costo_cosecha_medio": 400000.0, "dias_medios": 1.0, "significativa": False,
            "diferencia_contra_mejor": 0.0, "diferencia_ic95": 0.0}
    flotas = [dict(fila, flota=[2, 2], ganancia_media=1900000.0, horas_medias=9.5, estimacion={"horas": 9.4}),
              dict(fila, flota=[3, 2], ganancia_media=1880000.0, horas_medias=7.1, significativa=True,
                   diferencia_contra_mejor=20000.0, estimacion={"horas": 7.0})]
    sens = [{"precio": "jornada_h", "factor": 0.8, "valor": 8.0, "recomendada": [3, 2], "cambia": True},
            {"precio": "precio_maiz_t", "factor": 1.2, "valor": 6291.42, "recomendada": [2, 2], "cambia": False}]
    return {"campo": {"largo_m": 1000.0, "ancho_m": 1000.0, "hectareas": 100.0}, "modo_cobro": "hora", "seeds": 3,
            "plazo_dias": plazo, "jornada_h": 10.0, "recomendada": list(recomendada) if recomendada else None,
            "mayor_ganancia": [2, 2] if recomendada else None, "empate": False,
            "flotas": flotas if recomendada else [],
            "fuera_de_plazo": [{"flota": [1, 1], "dias_max": 2, "horas_max": 17.8}] if fuera else [],
            "sensibilidad": sens}


def _texto(html):
    return re.sub(r"<[^>]+>", " ", html)


def _sin_recursos_externos(html):
    assert not re.search(r'(src|href)="https?://', html), "la página se abre sola, sin red"
    assert "data:image/png;base64," in html


def test_pagina_de_una_simulacion(precios):
    e = economia(FINANZAS._trace(), dict(precios, renta_incluye_diesel=False), "hora")
    html = D.pagina_simulacion(e, precios)
    _sin_recursos_externos(html)
    assert html.count("data:image/png;base64,") == 2  # costos y toneladas por día
    texto = _texto(html)
    for esperado in ("Días de cosecha", "Costo de cosechar", "Ganancia de la cosecha", "Utilidad del ciclo",
                     "Punto de equilibrio", "Grano perdido por retraso", "Diésel", "Renta de cosechadoras",
                     "Toneladas por día", "Ocio por máquina", "Precios y su origen"):
        assert esperado in texto, esperado
    assert f"{e['costos']['total_cosecha']:,.0f} MXN" in texto


def test_el_origen_de_cada_precio(precios):
    html = D.pagina_simulacion(economia(FINANZAS._trace(), precios), precios)
    texto = _texto(html)
    assert "Ley Agraria" in texto and "Profeco" in texto and "Supuesto:" in texto
    assert texto.count("consultada 2026-12-01") >= 6


def test_pagina_de_una_recomendacion_con_plazo(precios):
    html = D.pagina_recomendacion(recomendacion(), precios)
    _sin_recursos_externos(html)
    texto = _texto(html)
    assert "2 cosechadora(s) y 2 carro(s)" in texto
    assert "plazo de 2 día(s) de 10 h" in texto
    assert "Descartadas por el plazo" in texto and "17.8" in texto
    assert "La recomendación cambia en 1 caso(s)" in texto
    assert "2+2 ★" in texto and "(significativa)" in texto


def test_pagina_cuando_ninguna_flota_alcanza(precios):
    html = D.pagina_recomendacion(recomendacion(plazo=1, recomendada=None), precios)
    texto = _texto(html)
    assert "Ninguna flota termina en 1 día(s)" in texto and "1+1 (17.8 h)" in texto


def test_el_texto_se_escapa(precios):
    r = recomendacion()
    r["sensibilidad"][0]["precio"] = "<script>alert(1)</script>"
    assert "<script>alert" not in D.pagina_recomendacion(r, precios)


def test_linea_de_comandos(tmp_path, precios):
    ruta = tmp_path / "r.json"
    ruta.write_text(json.dumps(recomendacion()), encoding="utf-8")
    salida = tmp_path / "r.html"
    assert D.main(["--recomendacion", str(ruta), "--salida", str(salida)]) == 0
    assert "Recomendación de flota" in salida.read_text(encoding="utf-8")
    trace = tmp_path / "t.json"
    trace.write_text(json.dumps(FINANZAS._trace()), encoding="utf-8")
    assert D.main(["--trace", str(trace), "--salida", str(tmp_path / "t.html"), "--modo", "ha"]) == 0
    assert "cobro de la renta por ha" in (tmp_path / "t.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------- rutas del servidor

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from harvest_sim.datos.experimentos import simulador_real  # noqa: E402
from harvest_sim.servidor import crear_app  # noqa: E402


def test_dashboard_de_una_recomendacion_en_curso_y_terminada():
    soltar = threading.Event()

    def recomendador(campo, precios, opciones, avance):
        avance(1, 4)
        soltar.wait(5)
        return recomendacion()

    c = TestClient(crear_app(simulador=simulador_real, carpeta_config=RAIZ / "config", recomendador=recomendador))
    rid = c.post("/api/recomendaciones", json={"campo": {"largo_m": 1000, "ancho_m": 1000}}).json()["id"]
    import time
    for _ in range(100):
        if c.get(f"/api/recomendaciones/{rid}").json()["avance"]["hechas"] == 1:
            break
        time.sleep(0.02)
    espera = c.get(f"/dashboard/{rid}")
    assert espera.status_code == 202 and "1 de 4 corridas" in espera.text and 'http-equiv="refresh"' in espera.text
    soltar.set()
    for _ in range(100):
        if c.get(f"/api/recomendaciones/{rid}").json()["estado"] == "terminada":
            break
        time.sleep(0.02)
    lista = c.get(f"/dashboard/{rid}")
    assert lista.status_code == 200 and "text/html" in lista.headers["content-type"]
    assert "2 cosechadora(s) y 2 carro(s)" in lista.text
    assert c.get("/dashboard/r999").status_code == 404


def test_dashboard_de_una_simulacion_real():
    c = TestClient(crear_app(simulador=simulador_real, carpeta_config=RAIZ / "config"))
    r = c.get("/dashboard/simulacion", params={"largo_m": 300, "ancho_m": 200, "cosechadoras": 1, "carros": 1})
    assert r.status_code == 200 and "Días de cosecha" in r.text and "6.12 ha con 1+1" in r.text
    assert c.get("/dashboard/simulacion", params={"largo_m": 30, "ancho_m": 200}).status_code == 422
