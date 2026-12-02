"""Recomendación de flota por ganancia neta (plan de costos y flota, F5; docs/planes/plan_finanzas_flota.md D5).

Para un campo rectangular y una ficha de precios:

1. **Estimación rápida** (`estimar`, sin simular): horas de cosecha con el ritmo de las cosechadoras (rendimiento ×
   ancho del cabezal × velocidad × eficiencia de campo) o el de los carros (ciclo de ir a la bodega, descargar,
   volver y recibir), el más lento de los dos; con eso, días, renta, pérdidas y ganancia estimadas.
2. **Candidatas** (`candidatas`): la mejor estimada y sus vecinas (±1 cosechadora o ±1 carro), hasta `maximo`.
   Así una flota que la estimación subestima por poco todavía se simula.
3. **Simulación** (`recomendar`): cada candidata con `anticipada_plus` y las mismas s seeds; la economía de cada
   corrida sale del trace (`datos.finanzas.economia`).
4. **Ranking** (`clasificar`): gana la de mayor ganancia de la cosecha media. La diferencia contra cada otra se mide
   pareada (mismas seeds) con su IC 95 %; si no es significativa contra una más barata, se recomienda la más barata
   y se dice que hubo empate.
5. **Sensibilidad** (`sensibilidad`): cada precio × 0.8 y × 1.2, recalculado sobre los mismos traces, sin volver a
   simular; reporta si cambia la flota recomendada.

**Plazo** (`plazo_dias`, opcional): los días que el dueño tiene para cosechar (solo consigue la renta por 2 días, o
tiene que terminar antes de las lluvias o de la siguiente siembra). Una flota que no termina dentro del plazo no es
una opción: no entra a las candidatas si la estimación dice que no alcanza y, ya simulada, se descarta si en alguna
seed se pasa. Si ninguna alcanza, no se recomienda ninguna y se dice cuál fue la más rápida.
"""

from __future__ import annotations

import json
import logging
import math
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .. import fichas
from .experimentos import intervalo_95
from .finanzas import economia

RAIZ = Path(__file__).resolve().parents[3]
BASE = RAIZ / "config" / "escenario_g_real.json"
ESTRATEGIA = "anticipada_plus"

# Supuesto calibrado: en el campo generado de 100 ha con 1+1 la cosechadora entregó 25.1 t/h contra 32.8 t/h
# teóricas (ancho × velocidad × rendimiento), 0.76 (docs/decisiones.md, F5). En El Pueblito, más irregular, da 0.62.
EFICIENCIA_CAMPO = 0.76
# Supuesto calibrado: con pocos carros (100 ha con 2+1, 3+1, 4+1 y 4+2; 50 ha con 2+1 y 3+1) cada carro movió de 38 a
# 52 t/h, 0.35–0.42 (media 0.39) de lo que da su ciclo ideal (ir a la bodega, volver, recibir y descargar): además
# cruza el campo hasta la cosechadora, espera a que se llene la tolva y respeta las hileras.
EFICIENCIA_CARRO = 0.39
# Supuesto calibrado: cada cosechadora de más rinde menos (comparten carros y caminos). En 100 ha cada cosechadora
# entregó 25.1 t/h con 1+1, 23.5 con 2+2 y 22.7 con 3+3: 0.76, 0.72 y 0.69 de eficiencia, unos 4 puntos menos por
# cada cosechadora extra. Sin esto todas las flotas usaban las mismas horas-máquina y la estimación dejaba fuera a
# la flota mínima, que en 100 ha es la que más gana (docs/decisiones.md, F5).
INTERFERENCIA = 0.04
# Precios que mueve la sensibilidad (los que cambian de una región o un año a otro)
PRECIOS_SENSIBLES = ("renta_cosechadora_dia", "renta_carro_dia", "precio_maiz_t", "perdida_por_dia", "jornada_h",
                     "precio_diesel_l")
FACTORES = (0.8, 1.2)
LITROS_POR_HA = 15.0  # para estimar el diésel si la renta no lo incluye (G real midió 14–15 L/ha)


# ------------------------------------------------------------------ 1. estimación rápida

def flota_de_fichas(base: dict | None = None) -> fichas.Flota:
    """Las fichas de máquinas del escenario base, ya derivadas en kg."""
    real = (base or json.loads(BASE.read_text(encoding="utf-8")))["real"]
    return fichas.flota(*(fichas.cargar_ficha(real[rol]) for rol in ("cosechadora", "carro", "cultivo")))


def estimar(largo_m: float, ancho_m: float, cosechadoras: int, carros: int, maquinas: fichas.Flota, precios: dict,
            eficiencia: float = EFICIENCIA_CAMPO) -> dict:
    """Horas, días y ganancia de la cosecha estimadas para una flota (cobro por hora), sin simular."""
    if cosechadoras < 1 or carros < 1:
        raise ValueError("flota: al menos una cosechadora y un carro")
    co, ca = maquinas.cosechadora.si, maquinas.carro.si
    area_m2 = largo_m * ancho_m
    total_kg = maquinas.rendimiento_kg_m2 * area_m2
    eficiencia = eficiencia * max(0.5, 1 - INTERFERENCIA * (cosechadoras - 1))
    ritmo_cosechadora = maquinas.rendimiento_kg_m2 * co["ancho_cabezal"] * co["velocidad_cosecha"] * eficiencia * 3600
    # un carro: de una esquina a un punto al azar del campo hay (largo + ancho) / 2 en promedio (Manhattan)
    distancia = (largo_m + ancho_m) / 2
    ciclo_h = (distancia / ca["velocidad_vacio"] + distancia / ca["velocidad_cargado"]
               + maquinas.capacidad_carro_kg / maquinas.descarga_cosechadora_kg_s
               + maquinas.capacidad_carro_kg / maquinas.descarga_carro_kg_s) / 3600
    ritmo_carro = maquinas.capacidad_carro_kg / ciclo_h * EFICIENCIA_CARRO
    ritmo = min(cosechadoras * ritmo_cosechadora, carros * ritmo_carro)
    horas = total_kg / ritmo
    jornada = precios["jornada_h"]
    dias = max(1, math.ceil(horas / jornada - 1e-9))
    toneladas = total_kg / 1000
    # grano parejo en el tiempo: la parte de las horas que cae en cada día
    por_dia = [toneladas * min(jornada, horas - d * jornada) / horas for d in range(dias)]
    perdidas_t = sum(t * precios["perdida_por_dia"] * d for d, t in enumerate(por_dia))
    renta = (cosechadoras * precios["renta_cosechadora_dia"] + carros * precios["renta_carro_dia"]) * horas / jornada
    diesel = 0.0 if precios["renta_incluye_diesel"] else LITROS_POR_HA * area_m2 / 1e4 * precios["precio_diesel_l"]
    ganancia = (toneladas - perdidas_t) * precios["precio_maiz_t"] - renta - diesel
    return {"cosechadoras": cosechadoras, "carros": carros, "horas": round(horas, 3), "dias": dias,
            "limita": "carros" if carros * ritmo_carro < cosechadoras * ritmo_cosechadora else "cosechadoras",
            "ganancia_cosecha": round(ganancia, 2)}


# ------------------------------------------------------------------ 2. candidatas

def candidatas(estimaciones: list[dict], maximo: int = 4) -> list[tuple[int, int]]:
    """La mejor estimada, luego sus vecinas (±1 cosechadora o carro) de mejor a peor, luego las demás de mejor a
    peor, hasta `maximo`. Determinista: empates por (cosechadoras, carros)."""
    orden = sorted(estimaciones, key=lambda e: (-e["ganancia_cosecha"], e["cosechadoras"], e["carros"]))
    mejor = (orden[0]["cosechadoras"], orden[0]["carros"])
    elegidas = [mejor]
    def vecina(e):
        return abs(e["cosechadoras"] - mejor[0]) + abs(e["carros"] - mejor[1]) == 1
    for grupo in ([e for e in orden if vecina(e)], orden):
        for e in grupo:
            flota = (e["cosechadoras"], e["carros"])
            if len(elegidas) < maximo and flota not in elegidas:
                elegidas.append(flota)
    return elegidas


# ------------------------------------------------------------------ 3. simulación

def config_de_campo(largo_m: float, ancho_m: float, cosechadoras: int, carros: int, seed: int,
                    base: dict | None = None) -> dict:
    """Escenario de G realista con un campo rectangular generado (F1) y la flota pedida."""
    config = json.loads(json.dumps(base or json.loads(BASE.read_text(encoding="utf-8"))))
    config.pop("mapa", None)
    config.update(nombre=f"campo_{round(largo_m)}x{round(ancho_m)}", campo={"largo_m": largo_m, "ancho_m": ancho_m},
                  num_cosechadoras=cosechadoras, num_carros=carros, seed=seed)
    config["real"]["jornada_max_s"] = 30 * 86400  # tope de la corrida; los días de cosecha salen de la jornada
    return config


def compacto(trace: dict) -> dict:
    """Lo que `economia` necesita del trace (sin los estados de cada tick): pesa ~1 % del trace completo."""
    return {
        "agentes": [{"id": a["id"], "tipo": a["tipo"]} for a in trace["agentes"]],
        "mundo": {k: trace["mundo"][k] for k in ("segundos_por_tick", "grano_por_celda") if k in trace["mundo"]},
        "ticks": [{"tick": t["tick"], "cambios": [c for c in t["cambios"] if c["tipo"] == "CELDA_COSECHADA"]}
                  for t in trace["ticks"] if any(c["tipo"] == "CELDA_COSECHADA" for c in t["cambios"])],
        "metricas": trace["metricas"],
    }


def _corrida(tarea: tuple) -> tuple:
    from .experimentos import aplicar_estrategia, simulador_real
    logging.disable(logging.WARNING)
    flota, seed, config = tarea
    return flota, seed, compacto(simulador_real(aplicar_estrategia(config, ESTRATEGIA)))


def simular(largo_m: float, ancho_m: float, flotas: list[tuple[int, int]], seeds: list[int], procesos: int = 1,
            base: dict | None = None, avance=None) -> dict[tuple[int, int], dict[int, dict]]:
    """{flota: {seed: trace compacto}}. `avance(hechas, total)` se llama al terminar cada corrida."""
    tareas = [((c, k), s, config_de_campo(largo_m, ancho_m, c, k, s, base)) for c, k in flotas for s in seeds]
    resultado: dict = {f: {} for f in flotas}
    if procesos <= 1:
        corridas = map(_corrida, tareas)
        for i, (flota, seed, traza) in enumerate(corridas, 1):
            resultado[flota][seed] = traza
            if avance:
                avance(i, len(tareas))
        return resultado
    # spawn y no fork: el servidor llama esto desde un hilo, y hacer fork de un proceso con hilos puede trabarse
    with ProcessPoolExecutor(procesos, mp_context=multiprocessing.get_context("spawn")) as ex:
        for i, (flota, seed, traza) in enumerate(ex.map(_corrida, tareas), 1):
            resultado[flota][seed] = traza
            if avance:
                avance(i, len(tareas))
    return resultado


# ------------------------------------------------------------------ 4. ranking

def clasificar(ganancias: dict[tuple[int, int], dict[int, float]], costos: dict[tuple[int, int], float]) -> dict:
    """Ranking por ganancia media. `ganancias[flota][seed]`; `costos[flota]` = costo medio de cosechar (para el
    empate). Diferencias pareadas por seed contra la de mayor media, con IC 95 %."""
    filas = []
    for flota, por_seed in ganancias.items():
        media, desv, ic = intervalo_95(list(por_seed.values()))
        filas.append({"flota": list(flota), "ganancia_media": round(media, 2), "ganancia_ic95": round(ic, 2),
                      "costo_cosecha_medio": round(costos[flota], 2)})
    filas.sort(key=lambda f: (-f["ganancia_media"], f["costo_cosecha_medio"], f["flota"]))
    mejor = tuple(filas[0]["flota"])
    for fila in filas:
        flota = tuple(fila["flota"])
        seeds = sorted(set(ganancias[mejor]) & set(ganancias[flota]))
        diferencias = [ganancias[mejor][s] - ganancias[flota][s] for s in seeds]
        media, _, ic = intervalo_95(diferencias) if diferencias else (0.0, 0.0, 0.0)
        fila["diferencia_contra_mejor"] = round(media, 2)
        fila["diferencia_ic95"] = round(ic, 2)
        fila["significativa"] = flota != mejor and media - ic > 0
    # empate: entre las que no son significativamente peores que la mejor, la de menor costo de cosechar
    empatadas = [f for f in filas if not f["significativa"]]
    recomendada = min(empatadas, key=lambda f: (f["costo_cosecha_medio"], f["flota"]))
    return {"recomendada": recomendada["flota"], "mayor_ganancia": list(mejor),
            "empate": recomendada["flota"] != list(mejor) or len(empatadas) > 1, "flotas": filas}


def _evaluar(trazas: dict, precios: dict, modo: str, plazo_dias: int | None = None) -> dict:
    """Ranking de las flotas simuladas que terminan dentro del plazo en todas sus seeds; las demás van a
    `fuera_de_plazo` con sus días. Sin ninguna dentro, `recomendada` es None."""
    ganancias, costos, fuera = {}, {}, []
    for flota, por_seed in trazas.items():
        ecos = {s: economia(t, precios, modo) for s, t in por_seed.items()}
        dias = max(e["dias"] for e in ecos.values())
        if plazo_dias is not None and dias > plazo_dias:
            horas = max(e["horas"] for e in ecos.values())
            fuera.append({"flota": list(flota), "dias_max": dias, "horas_max": round(horas, 3)})
            continue
        ganancias[flota] = {s: e["ganancia_cosecha"] for s, e in ecos.items()}
        costos[flota] = sum(e["costos"]["total_cosecha"] for e in ecos.values()) / len(ecos)
    fuera.sort(key=lambda f: (f["horas_max"], f["flota"]))
    if not ganancias:
        return {"recomendada": None, "mayor_ganancia": None, "empate": False, "flotas": [], "fuera_de_plazo": fuera}
    return {**clasificar(ganancias, costos), "fuera_de_plazo": fuera}


# ------------------------------------------------------------------ 5. sensibilidad

def sensibilidad(trazas: dict, precios: dict, modo: str = "hora", campos=PRECIOS_SENSIBLES,
                 factores=FACTORES, plazo_dias: int | None = None) -> list[dict]:
    """Cada precio × factor sobre los mismos traces: la flota recomendada y si cambia contra la de los precios base.
    Con plazo, la jornada también decide qué flotas alcanzan (menos horas por día, más días)."""
    base = _evaluar(trazas, precios, modo, plazo_dias)["recomendada"]
    filas = []
    for campo in campos:
        for factor in factores:
            otros = dict(precios, **{campo: precios[campo] * factor})
            recomendada = _evaluar(trazas, otros, modo, plazo_dias)["recomendada"]
            filas.append({"precio": campo, "factor": factor, "valor": round(otros[campo], 6),
                          "recomendada": recomendada, "cambia": recomendada != base})
    return filas


# ------------------------------------------------------------------ todo junto

def recomendar(largo_m: float, ancho_m: float, precios: dict, max_cosechadoras: int = 4, max_carros: int = 4,
               seeds: int = 3, max_candidatas: int = 4, procesos: int = 1, modo: str = "hora",
               base: dict | None = None, avance=None, plazo_dias: int | None = None) -> dict:
    """La recomendación completa (pasos 1 a 5). Decisión de F2: s = 3 seeds y hasta 4 candidatas."""
    if plazo_dias is not None and (not isinstance(plazo_dias, int) or isinstance(plazo_dias, bool) or plazo_dias < 1):
        raise ValueError("flota: el plazo debe ser un número entero de días, al menos 1")
    area_ha = largo_m * ancho_m / 1e4
    if area_ha > precios["limite_ha"]:
        raise ValueError(f"flota: el campo mide {area_ha:.1f} ha y el límite de la ficha es {precios['limite_ha']} ha")
    maquinas = flota_de_fichas(base)
    estimaciones = [estimar(largo_m, ancho_m, c, k, maquinas, precios)
                    for c in range(1, max_cosechadoras + 1) for k in range(1, max_carros + 1)]
    en_plazo = [e for e in estimaciones if plazo_dias is None or e["dias"] <= plazo_dias]
    if not en_plazo:
        # ninguna alcanza según la estimación: se simulan las más rápidas para confirmarlo (la estimación erra ±11 %)
        en_plazo = [dict(e, ganancia_cosecha=-e["horas"]) for e in estimaciones]
    elegidas = candidatas(en_plazo, max_candidatas)
    trazas = simular(largo_m, ancho_m, elegidas, list(range(seeds)), procesos, base, avance)
    resultado = _evaluar(trazas, precios, modo, plazo_dias)
    estimadas = {(e["cosechadoras"], e["carros"]): e for e in estimaciones}
    for fila in resultado["flotas"]:
        ecos = [economia(t, precios, modo) for t in trazas[tuple(fila["flota"])].values()]
        fila["dias_medios"] = round(sum(e["dias"] for e in ecos) / len(ecos), 2)
        fila["horas_medias"] = round(sum(e["horas"] for e in ecos) / len(ecos), 3)
        fila["estimacion"] = estimadas[tuple(fila["flota"])]
    return {
        "campo": {"largo_m": largo_m, "ancho_m": ancho_m, "hectareas": round(area_ha, 3)},
        "modo_cobro": modo, "seeds": seeds, "estrategia": ESTRATEGIA, "plazo_dias": plazo_dias,
        "jornada_h": precios["jornada_h"],
        "precios": {k: v for k, v in precios.items() if k not in ("origen", "texto")},
        "estimaciones": estimaciones, "candidatas": [list(f) for f in elegidas],
        **resultado,
        "sensibilidad": sensibilidad(trazas, precios, modo, plazo_dias=plazo_dias),
    }
