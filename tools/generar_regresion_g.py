#!/usr/bin/env python3
"""Genera la línea base de regresión del campo real (G): tests/fixtures/regresion_g.json.  [Joel]

    python tools/generar_regresion_g.py            # corre las 4 configuraciones (~35 s) y escribe el fixture
    python tools/generar_regresion_g.py --revisar  # solo compara contra el fixture; sale con 1 si difiere

A diferencia de la regresión de v0.1 (A, B y C, que no se regenera nunca), la de G se congela desde el
código actual. Si un PR cambia G **a propósito**, se regenera con esta herramienta y el PR explica por qué
cambió; si cambia sin querer, `tests/test_regresion_g.py` falla.

Por corrida se guardan las métricas escalares y una huella: el SHA-256 de los checksums de todos los ticks,
en orden. La huella detecta cualquier cambio en la trayectoria aunque los totales no cambien.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from harvest_sim.datos.experimentos import aplicar_estrategia, simulador_real  # noqa: E402

FIXTURE = RAIZ / "tests" / "fixtures" / "regresion_g.json"
ESTRATEGIA = "anticipada_plus"
# G real (máquinas reales, k ticks por celda) se agregó en F2: la optimización de las rutas no debe cambiarlo.
ESCENARIOS = ("escenario_g", "escenario_g_hileras", "escenario_g_en_marcha", "escenario_g_real")


def huella(trace: dict) -> str:
    """SHA-256 de los checksums de todos los ticks, en orden."""
    return hashlib.sha256("".join(t["checksum"] for t in trace["ticks"]).encode()).hexdigest()


def linea_base(nombre: str) -> dict:
    """Corre `nombre` con la estrategia de referencia (seed de la config) y devuelve lo que se congela."""
    base = json.loads((RAIZ / "config" / f"{nombre}.json").read_text(encoding="utf-8"))
    nivel = logging.root.manager.disable
    logging.disable(logging.WARNING)
    try:
        trace = simulador_real(aplicar_estrategia(base, ESTRATEGIA))
    finally:
        logging.disable(nivel)
    escalares = {k: v for k, v in sorted(trace["metricas"].items())
                 if isinstance(v, (int, float)) and not isinstance(v, bool)}
    return {"schema_version": trace["schema_version"], "estrategia": ESTRATEGIA,
            "total_ticks": trace["meta"]["total_ticks"], "huella": huella(trace), "metricas": escalares}


def diferencias(esperada: dict, actual: dict) -> dict:
    """Campos que cambiaron: {campo: (esperado, actual)}. Los flotantes se comparan con tolerancia 1e-9."""
    distintas = {}
    for clave in ("schema_version", "estrategia", "total_ticks", "huella"):
        if esperada[clave] != actual[clave]:
            distintas[clave] = (esperada[clave], actual[clave])
    for clave, valor in esperada["metricas"].items():
        otro = actual["metricas"].get(clave)
        if otro is None or abs(otro - valor) > 1e-9:
            distintas[f"metricas.{clave}"] = (valor, otro)
    return distintas


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--revisar", action="store_true", help="comparar contra el fixture sin escribirlo")
    args = p.parse_args()

    actual = {n: linea_base(n) for n in ESCENARIOS}
    if args.revisar:
        esperada = json.loads(FIXTURE.read_text(encoding="utf-8"))
        malas = {n: d for n in ESCENARIOS if (d := diferencias(esperada[n], actual[n]))}
        for n, d in malas.items():
            print(f"{n}: {d}")
        print("sin cambios" if not malas else f"{len(malas)} escenario(s) cambiaron")
        return 1 if malas else 0
    FIXTURE.write_text(json.dumps(actual, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for n, r in actual.items():
        print(f"{n}: {r['total_ticks']} ticks, ocio total {r['metricas']['tiempo_ocioso_total']}, huella {r['huella'][:12]}")
    print(f"escrito {FIXTURE.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
