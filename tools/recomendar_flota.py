#!/usr/bin/env python3
"""Recomienda cuántas cosechadoras y carros rentar para un campo rectangular (plan de costos y flota, F5).

    python tools/recomendar_flota.py --largo 1000 --ancho 1000                      # 100 ha, ~5 min con 12 procesos
    python tools/recomendar_flota.py --largo 1000 --ancho 1000 --salida runs/flota_100ha.json --procesos 12
    python tools/recomendar_flota.py --largo 1000 --ancho 1000 --plazo-dias 1           # solo flotas que terminan en 1 día
    python tools/recomendar_flota.py --largo 300 --ancho 200 --seeds 2 --max-candidatas 3   # prueba rápida

Estima todas las flotas de 1 a --max-cosechadoras y de 1 a --max-carros, simula las --max-candidatas más
prometedoras con --seeds seeds (`anticipada_plus`) y recomienda la de mayor ganancia de la cosecha, con su IC 95 %,
la tabla de flotas y la sensibilidad a precios (± 20 %). Precios: `config/precios/mexico_2026.json` (F3).
Con --plazo-dias, una flota que no termina en esos días (jornadas de la ficha de precios) no es una opción.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from harvest_sim.datos.finanzas import MODOS_DE_COBRO  # noqa: E402
from harvest_sim.datos.flota import recomendar  # noqa: E402
from harvest_sim.fichas import cargar_precios  # noqa: E402


def _pesos(x: float) -> str:
    return f"{x:,.0f} MXN"


def texto(r: dict) -> str:
    """Resumen legible de una recomendación."""
    c = r["campo"]
    plazo = r.get("plazo_dias")
    lineas = [f"Campo de {c['largo_m']:.0f} × {c['ancho_m']:.0f} m ({c['hectareas']:.1f} ha); cobro por {r['modo_cobro']}, "
              f"{r['seeds']} seeds por flota"
              + (f"; plazo de {plazo} día(s) de {r['jornada_h']:g} h." if plazo else "; sin plazo."), ""]
    if r["recomendada"] is None:
        lineas.append(f"Ninguna flota simulada termina en {plazo} día(s). Las más rápidas:")
        for f in r["fuera_de_plazo"]:
            lineas.append(f"  {f['flota'][0]}+{f['flota'][1]}: {f['horas_max']} h ({f['dias_max']} días)")
        lineas.append("Opciones: alargar el plazo o la jornada, o permitir más máquinas (--max-cosechadoras, --max-carros).")
        return "\n".join(lineas)
    cos, car = r["recomendada"]
    lineas.append(f"Flota recomendada: {cos} cosechadora(s) y {car} carro(s).")
    if r["empate"]:
        iguales = [f"{f['flota'][0]}+{f['flota'][1]}" for f in r["flotas"]
                   if not f["significativa"] and f["flota"] != r["recomendada"]]
        if r["mayor_ganancia"] != r["recomendada"]:
            lineas.append(f"  (la de mayor ganancia media es {r['mayor_ganancia'][0]}+{r['mayor_ganancia'][1]}, pero la "
                          "diferencia no es significativa: se recomienda la de menor costo de cosechar)")
        else:
            lineas.append(f"  (es la de mayor ganancia media y la más barata; {', '.join(iguales)} no se distingue(n) de "
                          "ella con el IC 95 %)")
    lineas += ["", f"{'Flota':<7}{'Ganancia media':>22}{'± IC 95 %':>14}{'Días':>7}{'Horas':>8}{'Costo de cosechar':>20}"
               f"{'Δ vs mejor':>16}"]
    for f in r["flotas"]:
        lineas.append(f"{f['flota'][0]}+{f['flota'][1]:<5}{_pesos(f['ganancia_media']):>22}{_pesos(f['ganancia_ic95']):>14}"
                      f"{f['dias_medios']:>7}{f['horas_medias']:>8}{_pesos(f['costo_cosecha_medio']):>20}"
                      f"{_pesos(-f['diferencia_contra_mejor']):>16}{' *' if f['significativa'] else ''}")
    lineas.append("  * diferencia significativa (IC 95 % pareado, mismas seeds)")
    for f in r.get("fuera_de_plazo", []):
        lineas.append(f"  descartada por el plazo: {f['flota'][0]}+{f['flota'][1]} ({f['horas_max']} h, {f['dias_max']} días)")
    cambios = [s for s in r["sensibilidad"] if s["cambia"]]
    lineas.append("")
    if not cambios:
        lineas.append("Sensibilidad: con cada precio ± 20 % la recomendación no cambia.")
    else:
        lineas.append("Sensibilidad: la recomendación cambia con")
        for s in cambios:
            nueva = f"{s['recomendada'][0]}+{s['recomendada'][1]}" if s["recomendada"] else "ninguna alcanza el plazo"
            lineas.append(f"  - {s['precio']} × {s['factor']} ({s['valor']}): {nueva}")
    return "\n".join(lineas)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--largo", type=float, required=True, help="largo del campo en m")
    p.add_argument("--ancho", type=float, required=True, help="ancho del campo en m")
    p.add_argument("--precios", default="precios/mexico_2026.json", help="ficha de precios (relativa a config/)")
    p.add_argument("--max-cosechadoras", type=int, default=4)
    p.add_argument("--max-carros", type=int, default=4)
    p.add_argument("--seeds", type=int, default=3)
    p.add_argument("--max-candidatas", type=int, default=4)
    p.add_argument("--modo", choices=MODOS_DE_COBRO, default="hora", help="cómo se cobra la renta")
    p.add_argument("--plazo-dias", type=int, help="días disponibles para cosechar; las flotas que no alcanzan se descartan")
    p.add_argument("--procesos", type=int, default=min(12, os.cpu_count() or 1))
    p.add_argument("--salida", help="guardar la recomendación completa en este JSON")
    args = p.parse_args()

    def avance(hechas, total):
        print(f"\r  corridas: {hechas}/{total}", end="" if hechas < total else "\n", file=sys.stderr, flush=True)

    r = recomendar(args.largo, args.ancho, cargar_precios(args.precios), args.max_cosechadoras, args.max_carros,
                   args.seeds, args.max_candidatas, args.procesos, args.modo, avance=avance, plazo_dias=args.plazo_dias)
    print(texto(r))
    if args.salida:
        Path(args.salida).parent.mkdir(parents=True, exist_ok=True)
        Path(args.salida).write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nescrito {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
