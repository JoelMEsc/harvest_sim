#!/usr/bin/env python3
"""Publica corridas y experimentos en Firestore para el dashboard web (web/, Firebase Hosting).

Corre los escenarios del catálogo (config/catalogo_escenarios.json) con las estrategias pedidas y sube cada
corrida (resumen, series, mapas, tramos por agente, economía y replay); sube también los resultados de los
experimentos que ya existan en runs/experimentos/<nombre>/ (los que genera tools/correr_experimento.py).

Requisitos: `pip install -r requirements-publicar.txt` y la clave de la cuenta de servicio de Firebase fuera
del repo (HARVEST_FIREBASE_CREDENCIALES=ruta, o ~/.secrets/harvest-firebase.json).

Uso:
    python tools/publicar_firestore.py --todo                       # corridas del catálogo + experimentos
    python tools/publicar_firestore.py --escenarios escenario_a escenario_g_real --estrategias base anticipada_plus
    python tools/publicar_firestore.py --experimentos estrategias umbral_aviso
    python tools/publicar_firestore.py --todo --sin-subir --salida runs/publicar   # solo genera los JSON
    python tools/publicar_firestore.py --reindexar               # rehace la colección ligera `resumenes`
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from harvest_sim.datos.experimentos import ESTRATEGIAS, aplicar_estrategia, simulador_real  # noqa: E402
from harvest_sim.datos.formato import VERSIONES_ACEPTADAS  # noqa: E402
from harvest_sim.publicar import (Publicador, experimento_doc, id_corrida, replay_de,  # noqa: E402
                                  resumen_corrida, resumen_liviano)


def _catalogo() -> dict:
    return json.loads((RAIZ / "config" / "catalogo_escenarios.json").read_text(encoding="utf-8"))


def _correr(tarea: tuple[str, str, int]) -> tuple[str, str, int, dict, float]:
    logging.disable(logging.WARNING)
    escenario, estrategia, seed = tarea
    config = json.loads((RAIZ / "config" / f"{escenario}.json").read_text(encoding="utf-8"))
    config = aplicar_estrategia(config, estrategia)
    config["seed"] = seed
    inicio = time.time()
    trace = simulador_real(config)
    return escenario, estrategia, seed, trace, time.time() - inicio


def _economia(trace: dict) -> dict | None:
    if not trace["mundo"].get("segundos_por_tick"):
        return None
    from harvest_sim.datos.finanzas import economia
    from harvest_sim.fichas import cargar_precios
    try:
        return economia(trace, cargar_precios(), "hora")
    except (ValueError, KeyError):
        return None


def _leer_csv(ruta: Path) -> list[dict]:
    if not ruta.is_file():
        return []
    with ruta.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def experimentos_locales(nombres: list[str] | None) -> list[dict]:
    """Docs de los experimentos con resultados en runs/experimentos/<nombre>/."""
    docs = []
    carpeta = RAIZ / "runs" / "experimentos"
    for definicion_ruta in sorted((RAIZ / "config" / "experimentos").glob("*.json")):
        definicion = json.loads(definicion_ruta.read_text(encoding="utf-8"))
        nombre = definicion.get("nombre", definicion_ruta.stem)
        if nombres and nombre not in nombres and definicion_ruta.stem not in nombres:
            continue
        resultados = carpeta / nombre
        resumen = _leer_csv(resultados / "resumen.csv")
        if not resumen:
            continue
        comparacion = _leer_csv(resultados / "comparacion.csv")
        filas = len(_leer_csv(resultados / "resultados.csv"))
        docs.append(experimento_doc(nombre, definicion, resumen, comparacion, filas))
    return docs


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--todo", action="store_true", help="todos los escenarios del catálogo y todos los experimentos")
    p.add_argument("--escenarios", nargs="*", default=None)
    p.add_argument("--estrategias", nargs="*", default=None, help=f"de {list(ESTRATEGIAS)}")
    p.add_argument("--seeds", nargs="*", type=int, default=[0])
    p.add_argument("--experimentos", nargs="*", default=None, help="nombres; sin nombres = todos los que tengan resultados")
    p.add_argument("--procesos", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    p.add_argument("--sin-subir", action="store_true", help="no escribe en Firestore")
    p.add_argument("--salida", type=Path, default=None, help="guarda también los docs como JSON en esta carpeta")
    p.add_argument("--reindexar", action="store_true", help="rehace resumenes/{id} a partir de corridas/{id}")
    args = p.parse_args()

    if args.reindexar:
        pub = Publicador()
        n = 0
        for d in pub.db.collection("corridas").stream():
            pub.db.collection("resumenes").document(d.id).set(resumen_liviano({**d.to_dict(), "id": d.id}))
            n += 1
        print(f"reindexadas {n} corridas")
        return 0

    catalogo = _catalogo()
    escenarios = args.escenarios
    if escenarios is None and args.todo:
        escenarios = list(catalogo["escenarios"])
    estrategias = args.estrategias or list(ESTRATEGIAS)
    experimentos = args.experimentos if args.experimentos is not None else ([] if args.todo else None)

    publicador = None if args.sin_subir else Publicador()
    if args.salida:
        args.salida.mkdir(parents=True, exist_ok=True)

    tareas = [(e, s, seed) for e in (escenarios or []) for s in estrategias for seed in args.seeds]
    # los más lentos primero, para repartir mejor
    duracion = {n: (i.get("duracion_aprox_s") or 1) for n, i in catalogo["escenarios"].items()}
    tareas.sort(key=lambda t: -duracion.get(t[0], 1))
    publicadas = 0
    if tareas:
        print(f"corriendo {len(tareas)} corridas con {args.procesos} procesos…", flush=True)
        with ProcessPoolExecutor(max_workers=args.procesos) as pool:
            for escenario, estrategia, seed, trace, segundos in pool.map(_correr, tareas):
                info = catalogo["escenarios"].get(escenario, {})
                cid = id_corrida(escenario, estrategia, seed)
                datos = dict(id=cid, escenario=escenario, estrategia=estrategia, seed=seed,
                             titulo=info.get("titulo"), grupo=info.get("grupo", "prueba"), origen="publicador",
                             economia=_economia(trace))
                if args.salida:
                    (args.salida / f"{cid}.json").write_text(
                        json.dumps({"corrida": resumen_corrida(trace, **datos), "replay": replay_de(trace)}),
                        encoding="utf-8")
                if publicador:
                    publicador.corrida(trace, **datos)
                publicadas += 1
                m = trace["metricas"]
                print(f"  {cid}: {m['tiempo_completacion']} ticks, ocio {m.get('porcentaje_ocioso')} % "
                      f"({segundos:.0f} s)", flush=True)

    docs = experimentos_locales(experimentos) if experimentos is not None else []
    for doc in docs:
        if args.salida:
            (args.salida / f"experimento_{doc['nombre']}.json").write_text(json.dumps(doc), encoding="utf-8")
        if publicador:
            publicador.experimento(doc)
        print(f"  experimento {doc['nombre']}: {len(doc['resumen'])} filas de resumen", flush=True)

    if publicador:
        publicador.actividad({"tipo": "publicacion", "origen": "publicador",
                              "mensaje": f"{publicadas} corridas y {len(docs)} experimentos publicados",
                              "datos": {"corridas": publicadas, "experimentos": len(docs)}, "enlace": "/corridas"})
        publicador.estado(VERSIONES_ACEPTADAS[-1])
    print(f"listo: {publicadas} corridas y {len(docs)} experimentos", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
