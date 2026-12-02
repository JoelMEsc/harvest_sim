"""Publicación para el dashboard web: docs de Firestore (sin red) y el Publicador con un cliente falso."""

from __future__ import annotations

import json
from pathlib import Path

from harvest_sim.config import cargar_config
from harvest_sim.publicar import (MAX_PUNTOS_SERIE, Publicador, _indices, _tramos, experimento_doc, id_corrida,
                                  replay_de, resumen_corrida, trozos)
from harvest_sim.simulacion import ejecutar

RAIZ = Path(__file__).resolve().parents[1]


def trace_a() -> dict:
    return ejecutar(cargar_config(RAIZ / "config" / "escenario_a.json"))


def test_resumen_de_corrida_tiene_lo_que_lee_el_dashboard():
    trace = trace_a()
    doc = resumen_corrida(trace, id="x", escenario="escenario_a", estrategia="base", seed=0, titulo="A")
    assert doc["metricas"]["tiempo_completacion"] == trace["metricas"]["tiempo_completacion"]
    assert all(isinstance(v, (int, float)) for v in doc["metricas"].values())
    n = len(doc["series"]["tick"])
    assert n == trace["meta"]["total_ticks"] + 1 <= MAX_PUNTOS_SERIE
    assert all(len(s["carga"]) == n for s in doc["series"]["por_agente"].values())
    assert doc["mundo"]["num_cosechadoras"] == 1 and doc["mundo"]["num_carros"] == 1
    for a in doc["agentes"]:
        assert a["tramos"][0]["inicio"] == 0 and a["tramos"][-1]["fin"] == n
        assert sum(a["ticks_por_estado"].values()) == n
    espera = doc["mapas"]["espera"]
    assert len(espera["datos"]) == espera["ancho"] * espera["alto"]
    assert len(json.dumps(doc)) < 900_000


def test_replay_reconstruye_todas_las_celdas_cosechadas():
    trace = trace_a()
    r = replay_de(trace)
    celdas = [tuple(c) for cuadro in r["cuadros"] for c in cuadro["c"]]
    cosechadas = [tuple(e["celda"]) for t in trace["ticks"] for e in t["cambios"] if e["tipo"] == "CELDA_COSECHADA"]
    assert sorted(celdas) == sorted(cosechadas)
    assert r["cuadros"][-1]["t"] == trace["meta"]["total_ticks"]
    assert all(len(c["a"]) == len(r["agentes"]) for c in r["cuadros"])
    assert all(0 <= fila[2] < len(r["estados"]) for c in r["cuadros"] for fila in c["a"])


def test_utilidades():
    assert _indices(5, 10) == [0, 1, 2, 3, 4]
    idx = _indices(10_001, 600)
    assert idx[0] == 0 and idx[-1] == 10_000 and len(idx) <= 600
    assert _tramos(["A", "A", "B", "A"]) == [{"inicio": 0, "fin": 2, "estado": "A"},
                                             {"inicio": 2, "fin": 3, "estado": "B"},
                                             {"inicio": 3, "fin": 4, "estado": "A"}]
    assert "".join(trozos("abcdefg", 3)) == "abcdefg" and len(trozos("abcdefg", 3)) == 3
    assert id_corrida("escenario_a", "base", 2) == "escenario_a__base__s2"


def test_documento_de_experimento_convierte_numeros():
    doc = experimento_doc("e", {"descripcion": "d", "escenarios": ["config/escenario_d.json"],
                                "estrategias": ["base"], "metrica": "tiempo_completacion"},
                          [{"escenario": "escenario_d", "tiempo_completacion_media": "120.5", "x": "nan"}],
                          [{"veredicto": "mejora", "diferencia_media": "-3"}], filas=20)
    assert doc["escenarios"] == ["escenario_d"]
    assert doc["resumen"][0]["tiempo_completacion_media"] == 120.5 and doc["resumen"][0]["x"] is None
    assert doc["comparacion"][0] == {"veredicto": "mejora", "diferencia_media": -3.0}


class Doc:
    def __init__(self, db, ruta):
        self.db, self.ruta = db, ruta

    def set(self, datos):
        self.db.datos[self.ruta] = datos

    def collection(self, nombre):
        return Col(self.db, f"{self.ruta}/{nombre}")


class Col:
    def __init__(self, db, ruta):
        self.db, self.ruta = db, ruta

    def document(self, ident=None):
        return Doc(self.db, f"{self.ruta}/{ident or 'auto'}")

    def stream(self):
        return []


class DBFalsa:
    def __init__(self):
        self.datos = {}

    def collection(self, nombre):
        return Col(self, nombre)


def test_publicador_escribe_corrida_y_trozos_de_replay():
    db = DBFalsa()
    pub = Publicador(cliente=db)
    trace = trace_a()
    pub.corrida(trace, id="c1", escenario="escenario_a", estrategia="base", seed=0)
    doc = db.datos["corridas/c1"]
    assert doc["replay_trozos"] == 1
    replay = json.loads(db.datos["corridas/c1/replay/000"]["datos"])
    assert replay["agentes"][0]["id"] == "cosechadora_1"
