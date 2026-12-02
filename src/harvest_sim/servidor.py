"""Servidor FastAPI: corre simulaciones y entrega traces validados (especificación de la segunda entrega §14).  [Joel]

Python sigue siendo la única fuente de verdad: el servidor solo corre la simulación y entrega el trace.
Unity (y más adelante el visor WebGL) lo pide y lo reproduce; no decide nada.

Arrancar:
    uvicorn harvest_sim.servidor:app                          # simulación real
    HARVEST_SIMULADOR=ejemplo uvicorn harvest_sim.servidor:app # generador de ejemplo (1 + 1), para probar

Rutas:
    GET  /api/salud
    GET  /api/escenarios                                       # escenarios de config/, ordenados y con su título,
                                                               # descripción y grupo (config/catalogo_escenarios.json),
                                                               # y estrategias (por escenario,
                                                               # las aprendidas solo si tienen tabla entrenada)
    GET  /api/escenarios/{nombre}/trace?seed=0&estrategia=base
    POST /api/simulaciones   {"config": {...}}  o  {"escenario", "estrategia", "seed", "cambios"}
                             o  {"campo": {"largo_m", "ancho_m"}, "cosechadoras", "carros", "seed", "estrategia"}

Costos y flota (plan docs/planes/plan_finanzas_flota.md, F6):
    GET  /api/campos/limites                                   # lados, hectáreas, flota y plazo permitidos
    POST /api/economia       (el mismo cuerpo que /api/simulaciones) + "modo"   # pesos de esa corrida (caché)
    POST /api/recomendaciones {"campo", "plazo_dias", "max_cosechadoras", "max_carros", "seeds", ...} -> {"id"}
    GET  /api/recomendaciones/{id}                             # estado, avance, lugar en la fila y resultado
    GET  /dashboard/simulacion?largo_m=&ancho_m=&cosechadoras=&carros=&seed=&modo=   # página económica (F7)
    GET  /dashboard/{id}                                       # página de una recomendación (F7)

Errores: 404 escenario o recomendación desconocidos; 422 configuración, estrategia, campo o trace inválidos (con
la lista de errores); 503 si la simulación aún no está disponible.

Las recomendaciones corren de una en una en segundo plano (cada una ya usa varios procesos); las demás esperan en
fila y su estado dice su lugar. Viven en memoria: se pierden si el servidor se reinicia.
"""

from __future__ import annotations

import itertools
import json
import os
import queue
import threading
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .aprendizaje import ruta_tabla
from .datos.experimentos import ESTRATEGIAS, ESTRATEGIAS_APRENDIDAS, aplicar_estrategia, simulador_real
from .datos.formato import SCHEMA_VERSION
from .datos.validacion import validar_trace
from .datos.finanzas import MODOS_DE_COBRO, economia
from .fichas import cargar_precios
from .mapa.rectangulo import ANCHO_MINIMO_CELDAS, TAMANO_CELDA_M

RAIZ = Path(__file__).resolve().parents[2]
TAMANO_CACHE = 64
# Orígenes locales (Editor de Unity no los necesita; el visor WebGL sí, en la entrega final).
ORIGENES_LOCALES = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"


MAX_COSECHADORAS = MAX_CARROS = 4  # el patio del campo generado tiene 8 bases
MAX_PLAZO_DIAS = 30


class Campo(BaseModel):
    largo_m: float = Field(gt=0)
    ancho_m: float = Field(gt=0)


class Simulacion(BaseModel):
    """Cuerpo de POST /api/simulaciones: una configuración completa, un escenario con cambios o un campo generado
    (G realista con máquinas reales; estrategia anticipada_plus si no se pide otra)."""
    config: dict | None = None
    escenario: str | None = None
    estrategia: str | None = None
    seed: int | None = Field(default=None, ge=0)
    cambios: dict = Field(default_factory=dict)
    campo: Campo | None = None
    cosechadoras: int = Field(default=2, ge=1, le=MAX_COSECHADORAS)
    carros: int = Field(default=2, ge=1, le=MAX_CARROS)


class Economia(Simulacion):
    modo: str = "hora"


class Recomendacion(BaseModel):
    campo: Campo
    plazo_dias: int | None = Field(default=None, ge=1, le=MAX_PLAZO_DIAS)
    max_cosechadoras: int = Field(default=MAX_COSECHADORAS, ge=1, le=MAX_COSECHADORAS)
    max_carros: int = Field(default=MAX_CARROS, ge=1, le=MAX_CARROS)
    seeds: int = Field(default=3, ge=1, le=10)
    max_candidatas: int = Field(default=4, ge=1, le=16)
    modo: str = "hora"


CATALOGO = "catalogo_escenarios.json"


def cargar_catalogo(carpeta: str | Path) -> dict:
    """config/catalogo_escenarios.json: títulos y descripciones para mostrar (plan del selector de escenarios). Lo lee
    solo el servidor: no entra a cargar_config ni al trace. Sin el archivo, un catálogo vacío."""
    ruta = Path(carpeta) / CATALOGO
    if not ruta.is_file():
        return {"grupos": {}, "escenarios": {}, "estrategias": {}}
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return {"grupos": datos.get("grupos", {}), "escenarios": datos.get("escenarios", {}),
            "estrategias": datos.get("estrategias", {}), "duraciones_medidas": datos.get("duraciones_medidas")}


def tiene_azar(config: dict) -> bool:
    """¿La semilla cambia el resultado? Se calcula de la configuración cruda, sin armar el mundo:
    - incertidumbre: rendimiento con mínimo distinto del máximo, duración extra o retraso de mensajes;
    - G realista: un cultivo con cv_rendimiento > 0 (el mapa de rendimiento depende de la semilla)."""
    inc = config.get("incertidumbre") or {}
    rendimiento = inc.get("rendimiento") or {}
    if rendimiento and rendimiento.get("minimo") != rendimiento.get("maximo"):
        return True
    if (inc.get("duracion_extra_maxima") or 0) > 0:
        return True
    retraso = inc.get("retraso_mensajes") or {}
    if (retraso.get("probabilidad") or 0) > 0 and (retraso.get("maximo") or 0) > 0:
        return True
    cultivo = (config.get("real") or {}).get("cultivo")
    if cultivo:
        from .fichas import cargar_ficha
        return cargar_ficha(cultivo).si.get("cv_rendimiento", 0) > 0
    return False


def _dashboard_finanzas():
    """viz/dashboard_finanzas.py (vive fuera del paquete, como las demás vistas)."""
    import importlib.util
    import sys

    ruta = RAIZ / "viz" / "dashboard_finanzas.py"
    if "dashboard_finanzas" not in sys.modules:
        spec = importlib.util.spec_from_file_location("dashboard_finanzas", ruta)
        modulo = importlib.util.module_from_spec(spec)
        sys.modules["dashboard_finanzas"] = modulo
        spec.loader.exec_module(modulo)
    return sys.modules["dashboard_finanzas"]


def _pagina_de_espera(estado: dict) -> str:
    avance = estado["avance"]
    detalle = (f"lugar {estado['lugar_en_fila']} en la fila" if estado["estado"] == "en_fila"
               else f"{avance['hechas']} de {avance['total'] or '?'} corridas")
    return ('<!doctype html><html lang="es"><head><meta charset="utf-8"><meta http-equiv="refresh" content="5">'
            '<title>Recomendación en curso</title></head><body style="font:18px system-ui;margin:48px;color:#20372d;'
            f'background:#f5f3e9"><h1>Recomendación {estado["id"]} en curso</h1><p>{detalle}. La página se '
            'actualiza sola cada 5 s.</p></body></html>')


def recomendador_real(campo: dict, precios: dict, opciones: dict, avance) -> dict:
    """La recomendación de datos/flota.py con todos los núcleos menos uno."""
    from .datos.flota import recomendar
    procesos = max(1, (os.cpu_count() or 2) - 1)
    return recomendar(campo["largo_m"], campo["ancho_m"], precios, procesos=procesos, avance=avance, **opciones)


def simulador_ejemplo(config: dict) -> dict:
    """El generador de datos de ejemplo (1 cosechadora y 1 carro, sin obstáculos); no es la simulación."""
    import importlib.util

    ruta = RAIZ / "tools" / "generar_trace_ejemplo.py"
    spec = importlib.util.spec_from_file_location("generar_trace_ejemplo", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.generar(config)


def _parametros(config: dict) -> dict:
    claves = ("ancho", "alto", "num_cosechadoras", "num_carros", "capacidad_cosechadora", "capacidad_carro",
              "tasa_transferencia", "tasa_descarga", "seed")
    obstaculos = config.get("obstaculos") or {}
    return {**{c: config.get(c) for c in claves},
            "obstaculos": len(obstaculos.get("celdas", [])) + len(obstaculos.get("regiones", []))}


def crear_app(simulador: Callable[[dict], dict] | None = None, carpeta_config: str | Path | None = None,
              nombre_simulador: str | None = None, recomendador: Callable | None = None,
              precios: dict | None = None) -> FastAPI:
    """Crea la aplicación. `simulador(config_dict) -> trace` y `recomendador(campo, precios, opciones, avance) ->
    resultado` son inyectables (pruebas y modo de ejemplo); `precios` es la ficha ya cargada (F3)."""
    if simulador is None:
        modo = os.environ.get("HARVEST_SIMULADOR", "real")
        simulador, nombre_simulador = (simulador_ejemplo, "ejemplo") if modo == "ejemplo" else (simulador_real, "real")
    carpeta = Path(carpeta_config) if carpeta_config else RAIZ / "config"
    cache: OrderedDict[str, dict] = OrderedDict()
    recomendador = recomendador or recomendador_real
    ficha = precios
    recomendaciones: dict[str, dict] = {}
    fila: list[str] = []  # ids en espera, en orden; la que corre ya no está aquí
    candado = threading.Lock()  # protege `fila` y `recomendaciones` entre los hilos de las peticiones y el trabajador
    pendientes: queue.Queue[str] = queue.Queue()
    trabajador: list[threading.Thread] = []
    contador = itertools.count(1)

    def precios_de() -> dict:
        nonlocal ficha
        if ficha is None:
            ficha = cargar_precios()
        return ficha

    def validar_campo(campo: Campo) -> dict:
        minimo = ANCHO_MINIMO_CELDAS * TAMANO_CELDA_M
        ha = campo.largo_m * campo.ancho_m / 1e4
        errores = []
        if min(campo.largo_m, campo.ancho_m) < minimo:
            errores.append(f"el lado más corto debe medir al menos {minimo:.0f} m")
        if ha > precios_de()["limite_ha"]:
            errores.append(f"el campo mide {ha:.1f} ha y el límite es {precios_de()['limite_ha']:g} ha")
        if errores:
            raise HTTPException(422, {"mensaje": "campo inválido", "errores": errores})
        return {"largo_m": campo.largo_m, "ancho_m": campo.ancho_m}

    def config_de_campo(cuerpo: Simulacion) -> dict:
        from .datos.flota import config_de_campo as armar
        campo = validar_campo(cuerpo.campo)
        config = armar(campo["largo_m"], campo["ancho_m"], cuerpo.cosechadoras, cuerpo.carros, cuerpo.seed or 0)
        try:
            return aplicar_estrategia(config, cuerpo.estrategia or "anticipada_plus")
        except ValueError as exc:
            raise HTTPException(422, {"mensaje": "estrategia inválida", "errores": [str(exc)]}) from exc

    app = FastAPI(title="harvest_sim", version=SCHEMA_VERSION,
                  description="Corre simulaciones de harvest_sim y entrega traces validados.")
    app.add_middleware(CORSMiddleware, allow_origin_regex=ORIGENES_LOCALES, allow_methods=["GET", "POST"],
                       allow_headers=["*"])

    def escenarios() -> dict[str, dict]:
        return {ruta.stem: json.loads(ruta.read_text(encoding="utf-8"))
                for ruta in sorted(carpeta.glob("escenario_*.json"))}

    def correr(config: dict) -> dict:
        clave = json.dumps(config, sort_keys=True, ensure_ascii=False)
        if clave in cache:
            cache.move_to_end(clave)
            return cache[clave]
        try:
            trace = simulador(config)
        except NotImplementedError as exc:
            raise HTTPException(503, f"la simulación aún no está disponible: {exc}") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(422, {"mensaje": "configuración inválida", "errores": [str(exc)]}) from exc
        errores = validar_trace(trace)
        if errores:
            raise HTTPException(422, {"mensaje": "el trace generado no es válido", "errores": errores[:50]})
        cache[clave] = trace
        if len(cache) > TAMANO_CACHE:
            cache.popitem(last=False)
        return trace

    def config_de(escenario: str, estrategia: str | None, seed: int | None, cambios: dict) -> dict:
        todos = escenarios()
        if escenario not in todos:
            raise HTTPException(404, f"escenario {escenario!r} no existe; hay: {list(todos)}")
        config = {**todos[escenario], **cambios}
        if estrategia is not None:
            try:
                config = aplicar_estrategia(config, estrategia)
            except ValueError as exc:
                raise HTTPException(422, {"mensaje": "estrategia inválida", "errores": [str(exc)]}) from exc
        if seed is not None:
            config["seed"] = seed
        return config

    @app.get("/api/salud")
    def salud() -> dict:
        return {"estado": "ok", "schema_version": SCHEMA_VERSION, "simulador": nombre_simulador or "personalizado"}

    def estrategias_de(nombre: str, config: dict) -> list[str]:
        """Las 4 de coordinación siempre; las aprendidas (M1) solo si el escenario tiene su tabla entrenada."""
        politica = config.get("politica") or {}
        aprendidas = [e for e in ESTRATEGIAS_APRENDIDAS
                      if ruta_tabla({**politica, "aviso": e, "qtabla": None}, config.get("nombre", nombre)).is_file()]
        return list(ESTRATEGIAS) + aprendidas

    @app.get("/api/escenarios")
    def listar() -> dict:
        """Los escenarios ordenados por grupo (campo real, estudio, prueba) y orden, con los textos del catálogo.
        Lo que ya existía (nombre, parametros, estrategias y la lista general) no cambia: un cliente viejo sigue
        funcionando. Un escenario sin entrada en el catálogo sale con su nombre como título, en «prueba»."""
        todos = escenarios()
        catalogo = cargar_catalogo(carpeta)
        grupos = catalogo["grupos"]
        filas = []
        for n, c in todos.items():
            info = catalogo["escenarios"].get(n, {})
            grupo = info.get("grupo", "prueba")
            filas.append({
                "nombre": n, "parametros": _parametros(c), "estrategias": estrategias_de(n, c),
                "titulo": info.get("titulo", n), "descripcion": info.get("descripcion", ""),
                "grupo": grupo, "orden": info.get("orden", 999), "recomendado": bool(info.get("recomendado", False)),
                "duracion_aprox_s": info.get("duracion_aprox_s"), "con_azar": tiene_azar(c),
                "estrategia_sugerida": info.get("estrategia_sugerida"),
            })
        filas.sort(key=lambda f: (grupos.get(f["grupo"], {}).get("orden", 999), f["orden"], f["nombre"]))
        return {"escenarios": filas,
                "estrategias": list(ESTRATEGIAS) + list(ESTRATEGIAS_APRENDIDAS),
                "grupos": grupos, "estrategias_info": catalogo["estrategias"],
                "duraciones_medidas": catalogo.get("duraciones_medidas")}

    @app.get("/api/escenarios/{nombre}/trace")
    def trace_de_escenario(nombre: str, seed: int | None = Query(default=None, ge=0),
                           estrategia: str | None = None) -> dict:
        return correr(config_de(nombre, estrategia, seed, {}))

    def config_de_cuerpo(cuerpo: Simulacion) -> dict:
        if cuerpo.campo is not None:
            return config_de_campo(cuerpo)
        if cuerpo.config is not None:
            config = dict(cuerpo.config)
            if cuerpo.estrategia is not None:
                try:
                    config = aplicar_estrategia(config, cuerpo.estrategia)
                except ValueError as exc:
                    raise HTTPException(422, {"mensaje": "estrategia inválida", "errores": [str(exc)]}) from exc
            if cuerpo.seed is not None:
                config["seed"] = cuerpo.seed
            return config
        if cuerpo.escenario is None:
            raise HTTPException(422, {"mensaje": "falta config, escenario o campo", "errores": []})
        return config_de(cuerpo.escenario, cuerpo.estrategia, cuerpo.seed, cuerpo.cambios)

    @app.post("/api/simulaciones")
    def simular(cuerpo: Simulacion) -> dict:
        return correr(config_de_cuerpo(cuerpo))

    # ---------------------------------------------------------------- costos y flota (F6)

    def modo_valido(modo: str) -> str:
        if modo not in MODOS_DE_COBRO:
            raise HTTPException(422, {"mensaje": "modo de cobro inválido", "errores": [f"use uno de {MODOS_DE_COBRO}"]})
        return modo

    @app.get("/api/campos/limites")
    def limites() -> dict:
        p = precios_de()
        return {"lado_minimo_m": ANCHO_MINIMO_CELDAS * TAMANO_CELDA_M, "hectareas_max": p["limite_ha"],
                "hectareas_por_defecto": p["area_por_defecto_ha"], "max_cosechadoras": MAX_COSECHADORAS,
                "max_carros": MAX_CARROS, "plazo_dias_max": MAX_PLAZO_DIAS, "jornada_h": p["jornada_h"],
                "modos_de_cobro": list(MODOS_DE_COBRO), "precios": p["modelo"]}

    @app.post("/api/economia")
    def economia_de(cuerpo: Economia) -> dict:
        modo = modo_valido(cuerpo.modo)
        trace = correr(config_de_cuerpo(cuerpo))
        try:
            return economia(trace, precios_de(), modo)
        except ValueError as exc:  # un escenario sin tiempo real (A–G sin `real`) no tiene pesos
            raise HTTPException(422, {"mensaje": "sin cuentas en pesos", "errores": [str(exc)]}) from exc

    def estado_publico(rid: str) -> dict:
        with candado:
            r = recomendaciones[rid]
            datos = {k: v for k, v in r.items() if k != "opciones"}
            datos["avance"] = dict(r["avance"])
            if r["estado"] == "en_fila":
                datos["lugar_en_fila"] = fila.index(rid) + 1
        return datos

    def trabajar() -> None:
        """Un solo trabajador: las recomendaciones corren de una en una, en el orden en que llegaron (cada una ya
        usa todos los núcleos)."""
        while True:
            rid = pendientes.get()
            with candado:
                fila.remove(rid)
                r = recomendaciones[rid]
                r["estado"] = "corriendo"

            def avance(hechas: int, total: int) -> None:
                with candado:
                    r["avance"] = {"hechas": hechas, "total": total}
            try:
                resultado = recomendador(r["campo"], precios_de(), r["opciones"], avance)
                with candado:
                    r["resultado"], r["estado"] = resultado, "terminada"
            except Exception as exc:  # noqa: BLE001 — el error se reporta al cliente en el estado
                with candado:
                    r["estado"], r["error"] = "error", str(exc)
            pendientes.task_done()

    @app.post("/api/recomendaciones", status_code=202)
    def nueva_recomendacion(cuerpo: Recomendacion) -> dict:
        campo = validar_campo(cuerpo.campo)
        modo_valido(cuerpo.modo)
        rid = f"r{next(contador)}"
        opciones = {"plazo_dias": cuerpo.plazo_dias, "max_cosechadoras": cuerpo.max_cosechadoras,
                    "max_carros": cuerpo.max_carros, "seeds": cuerpo.seeds, "max_candidatas": cuerpo.max_candidatas,
                    "modo": cuerpo.modo}
        with candado:
            recomendaciones[rid] = {"id": rid, "estado": "en_fila", "campo": campo,
                                    "plazo_dias": cuerpo.plazo_dias, "avance": {"hechas": 0, "total": None},
                                    "resultado": None, "error": None, "opciones": opciones}
            fila.append(rid)
            if not trabajador:
                trabajador.append(threading.Thread(target=trabajar, daemon=True, name="recomendaciones"))
                trabajador[0].start()
        estado = estado_publico(rid)
        pendientes.put(rid)
        return estado

    @app.get("/dashboard/simulacion", response_class=HTMLResponse)
    def dashboard_simulacion(largo_m: float, ancho_m: float, cosechadoras: int = 2, carros: int = 2,
                             seed: int = Query(default=0, ge=0), estrategia: str | None = None,
                             modo: str = "hora") -> str:
        try:
            cuerpo = Economia(campo=Campo(largo_m=largo_m, ancho_m=ancho_m), cosechadoras=cosechadoras,
                              carros=carros, seed=seed, estrategia=estrategia, modo=modo)
        except ValueError as exc:  # pydantic: medidas o flota fuera de rango
            raise HTTPException(422, {"mensaje": "parámetros inválidos", "errores": [str(exc)]}) from exc
        e = economia_de(cuerpo)
        return _dashboard_finanzas().pagina_simulacion(e, precios_de())

    @app.get("/dashboard/{rid}", response_class=HTMLResponse)
    def dashboard_recomendacion(rid: str):
        estado = ver_recomendacion(rid)
        if estado["estado"] == "error":
            raise HTTPException(500, f"la recomendación {rid} falló: {estado['error']}")
        if estado["estado"] != "terminada":
            return HTMLResponse(_pagina_de_espera(estado), status_code=202)
        return _dashboard_finanzas().pagina_recomendacion(estado["resultado"], precios_de())

    @app.get("/api/recomendaciones/{rid}")
    def ver_recomendacion(rid: str) -> dict:
        with candado:
            existe = rid in recomendaciones
        if not existe:
            raise HTTPException(404, f"recomendación {rid!r} no existe")
        return estado_publico(rid)

    return app


app = crear_app()
