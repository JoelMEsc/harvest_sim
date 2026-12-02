"""Plan del selector de escenarios, S1: el catálogo de títulos y descripciones (`config/catalogo_escenarios.json`) y
lo que `GET /api/escenarios` devuelve con él.

El catálogo lo lee solo el servidor; no entra a `cargar_config` ni al trace, así que la regresión no cambia.
"""

import hashlib
import json

import pytest

from ayuda_datos import RAIZ
from harvest_sim.datos.experimentos import (ESTRATEGIAS, ESTRATEGIAS_APRENDIDAS, aplicar_estrategia,
                                            simulador_real)
from harvest_sim.servidor import cargar_catalogo, crear_app, tiene_azar

CONFIG = RAIZ / "config"
CATALOGO = cargar_catalogo(CONFIG)
ESCENARIOS = sorted(p.stem for p in CONFIG.glob("escenario_*.json"))


def _config(nombre):
    return json.loads((CONFIG / f"{nombre}.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- el catálogo está completo

def test_cada_escenario_tiene_su_entrada_y_nada_sobra():
    assert sorted(CATALOGO["escenarios"]) == ESCENARIOS, "un escenario nuevo necesita su título y su descripción"


@pytest.mark.parametrize("nombre", ESCENARIOS)
def test_cada_entrada_esta_completa(nombre):
    info = CATALOGO["escenarios"][nombre]
    assert info["titulo"].strip() and info["descripcion"].strip()
    assert info["grupo"] in CATALOGO["grupos"]
    assert isinstance(info["orden"], int)
    assert isinstance(info["duracion_aprox_s"], (int, float)) and info["duracion_aprox_s"] > 0
    assert info["estrategia_sugerida"] in ESTRATEGIAS, "la sugerida debe correr en cualquier escenario"


def test_hay_un_solo_recomendado_y_es_del_campo_real():
    recomendados = [n for n, i in CATALOGO["escenarios"].items() if i.get("recomendado")]
    assert recomendados == ["escenario_g_real"]
    assert CATALOGO["escenarios"]["escenario_g_real"]["grupo"] == "principal"


def test_las_estrategias_estan_descritas():
    assert sorted(CATALOGO["estrategias"]) == sorted([*ESTRATEGIAS, *ESTRATEGIAS_APRENDIDAS])
    assert all(e["titulo"].strip() and e["descripcion"].strip() for e in CATALOGO["estrategias"].values())
    assert [n for n, e in CATALOGO["estrategias"].items() if e.get("recomendada")] == ["anticipada_plus"]


def test_los_titulos_no_se_repiten():
    titulos = [i["titulo"] for i in CATALOGO["escenarios"].values()]
    assert len(titulos) == len(set(titulos))


# ---------------------------------------------------------------- ¿la semilla cambia algo?

@pytest.mark.parametrize("nombre, esperado", [
    ("escenario_a", False), ("escenario_b", False), ("escenario_c", False), ("escenario_d", False),
    ("escenario_e", False), ("escenario_f", True), ("escenario_g", False), ("escenario_g_hileras", False),
    ("escenario_g_en_marcha", False), ("escenario_g_incertidumbre", True), ("escenario_g_real", True),
    ("escenario_g_real_incertidumbre", True),
])
def test_tiene_azar(nombre, esperado):
    assert tiene_azar(_config(nombre)) is esperado


def _huella(nombre, seed):
    config = aplicar_estrategia(_config(nombre), "anticipada_plus")
    config["seed"] = seed
    trace = simulador_real(config)
    return hashlib.sha256("".join(t["checksum"] for t in trace["ticks"]).encode()).hexdigest()


@pytest.mark.parametrize("nombre", ["escenario_a", "escenario_e"])
def test_sin_azar_la_semilla_no_cambia_nada(nombre):
    assert _huella(nombre, 0) == _huella(nombre, 7)


def test_con_azar_la_semilla_si_cambia_la_corrida():
    assert _huella("escenario_f", 0) != _huella("escenario_f", 7)


def test_sin_azar_sin_incertidumbre():
    assert not tiene_azar({})
    assert not tiene_azar({"incertidumbre": {"rendimiento": {"minimo": 3, "maximo": 3}, "duracion_extra_maxima": 0,
                                             "retraso_mensajes": {"probabilidad": 0.5, "maximo": 0}}})
    assert tiene_azar({"incertidumbre": {"retraso_mensajes": {"probabilidad": 0.1, "maximo": 2}}})


# ---------------------------------------------------------------- GET /api/escenarios

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="module")
def respuesta():
    return TestClient(crear_app(simulador=lambda c: {}, carpeta_config=CONFIG)).get("/api/escenarios").json()


def test_viene_ordenado_y_con_los_textos(respuesta):
    filas = respuesta["escenarios"]
    assert filas[0]["nombre"] == "escenario_g_real" and filas[0]["recomendado"] is True
    orden_grupos = [respuesta["grupos"][f["grupo"]]["orden"] for f in filas]
    assert orden_grupos == sorted(orden_grupos), "principal, luego estudio, luego prueba"
    assert [f["nombre"] for f in filas if f["grupo"] == "prueba"] == [f"escenario_{x}" for x in "abcdef"]
    a = next(f for f in filas if f["nombre"] == "escenario_a")
    assert a["titulo"].startswith("A ·") and a["con_azar"] is False and a["estrategia_sugerida"] == "anticipada_plus"
    assert respuesta["estrategias_info"]["anticipada_plus"]["recomendada"] is True


def test_lo_de_antes_sigue_igual(respuesta):
    """Un Unity viejo lee nombre, estrategias y la lista general: siguen ahí, con los mismos valores."""
    nombres = {f["nombre"] for f in respuesta["escenarios"]}
    assert nombres == set(ESCENARIOS)
    assert respuesta["estrategias"] == [*ESTRATEGIAS, *ESTRATEGIAS_APRENDIDAS]
    d = next(f for f in respuesta["escenarios"] if f["nombre"] == "escenario_d")
    assert d["estrategias"][-2:] == ["qlearning", "sarsa"] and "parametros" in d


def test_sin_catalogo_o_sin_entrada_usa_el_nombre(tmp_path):
    (tmp_path / "escenario_nuevo.json").write_text((CONFIG / "escenario_a.json").read_text(encoding="utf-8"),
                                                   encoding="utf-8")
    r = TestClient(crear_app(simulador=lambda c: {}, carpeta_config=tmp_path)).get("/api/escenarios").json()
    fila = r["escenarios"][0]
    assert (fila["nombre"], fila["titulo"], fila["grupo"], fila["recomendado"]) == ("escenario_nuevo", "escenario_nuevo",
                                                                                     "prueba", False)
    assert r["estrategias_info"] == {}


def test_el_catalogo_no_entra_al_trace():
    trace = simulador_real(aplicar_estrategia(_config("escenario_a"), "anticipada_plus"))
    texto = json.dumps(trace, ensure_ascii=False)
    assert "campo chico" not in texto and "catalogo" not in texto
