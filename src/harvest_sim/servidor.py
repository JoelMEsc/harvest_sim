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
    POST /api/flota_por_plazo {"escenario", "plazo_dias" (o "limite_h"), "estrategia", "seed", "verificar"}
                             # mapas reales: la flota de mayor ganancia que cosecha antes del plazo (días de la
                             # jornada del escenario, 8 h), verificada simulando; luego POST /api/simulaciones
                             # {"escenario", "estrategia", "seed", "cambios"} con los "cambios" que devuelve (caché)
    GET  /dashboard/simulacion?largo_m=&ancho_m=&cosechadoras=&carros=&seed=&modo=   # página económica (F7)
    GET  /dashboard/{id}                                       # página de una recomendación (F7)

Tiempo real (docs/planes/plan_tiempo_real.md, T3–T4) y dashboard web (web/, Firebase):
    POST   /api/sesiones      {"escenario"|"campo", "estrategia", "seed", "factor"} -> 201 {"id", "ws"}; 429 en el tope
    GET    /api/sesiones                                       # id, escenario, tick, estado, observadores
    GET    /api/sesiones/{id}
    POST   /api/sesiones/{id}/comandos {"comando", "parametros", "origen"} -> {"aceptado"}
    GET    /api/sesiones/{id}/trace                            # al terminar
    POST   /api/sesiones/{id}/publicar                         # el trace de la sesión a Firestore
    DELETE /api/sesiones/{id}
    WS     /ws/sesiones/{id}  servidor -> cliente: cabecera, sincronia, ticks, estado, comando, fin, error;
                              cliente -> servidor: {"tipo": "comando", "comando", "parametros", "origen"}
    GET    /api/actividad                                      # últimos eventos (servidor, bot, dashboard)
    POST   /api/actividad     {"tipo", "origen", "mensaje", "datos"}   # el bot registra lo que hace (X-Harvest-Token)
    POST   /api/publicar      (el cuerpo de /api/simulaciones) + "titulo"   # corre y publica en Firestore

Errores: 404 escenario o recomendación desconocidos; 422 configuración, estrategia, campo o trace inválidos (con
la lista de errores); 503 si la simulación aún no está disponible.

Las recomendaciones corren de una en una en segundo plano (cada una ya usa varios procesos); las demás esperan en
fila y su estado dice su lugar. Viven en memoria: se pierden si el servidor se reinicia.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import os
import queue
import threading
from collections import OrderedDict, deque
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .aprendizaje import ruta_tabla
from .datos.experimentos import ESTRATEGIAS, ESTRATEGIAS_APRENDIDAS, aplicar_estrategia, simulador_real
from .datos.formato import COMANDOS, ORIGENES_COMANDO, SCHEMA_VERSION, VERSIONES_ACEPTADAS
from .datos.validacion import validar_trace
from .datos.finanzas import MODOS_DE_COBRO, economia
from .fichas import cargar_precios
from .mapa.rectangulo import ANCHO_MINIMO_CELDAS, TAMANO_CELDA_M

RAIZ = Path(__file__).resolve().parents[2]
TAMANO_CACHE = 64
# Orígenes locales (Editor de Unity no los necesita; el visor WebGL sí, en la entrega final).
ORIGENES_LOCALES = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
# Además, el dashboard publicado en Firebase Hosting, que habla con este servidor en la máquina de quien lo abre.
ORIGENES_PERMITIDOS = (r"(https?://(localhost|127\.0\.0\.1)(:\d+)?"
                       r"|https://harvest-db977\.(web\.app|firebaseapp\.com))")
MAX_ACTIVIDAD = 200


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


class FlotaPorPlazo(BaseModel):
    """Cuerpo de POST /api/flota_por_plazo: un escenario con mapa real (catálogo: "flota_por_plazo") y el plazo para
    cosechar antes de que el grano se eche a perder, en días (de la jornada del escenario) o en horas de trabajo."""
    escenario: str
    plazo_dias: float | None = Field(default=None, gt=0, le=MAX_PLAZO_DIAS)
    limite_h: float | None = Field(default=None, gt=0, le=MAX_PLAZO_DIAS * 24)
    estrategia: str | None = None
    seed: int | None = Field(default=None, ge=0)
    verificar: bool = True
    max_intentos: int = Field(default=3, ge=1, le=6)


class NuevaSesion(Simulacion):
    """Cuerpo de POST /api/sesiones: lo mismo que una simulación, más la velocidad inicial (×tiempo real; 0 = lo
    más rápido posible)."""
    factor: float = Field(default=60.0, ge=0, le=100_000)


class Comando(BaseModel):
    comando: str
    parametros: dict = Field(default_factory=dict)
    origen: str = "api"


class Actividad(BaseModel):
    tipo: str = Field(pattern="^(corrida|sesion|recomendacion|bot_comando|publicacion|aviso)$")
    origen: str = Field(pattern="^(servidor|bot|publicador|dashboard)$")
    mensaje: str = Field(max_length=500)
    datos: dict = Field(default_factory=dict)
    enlace: str | None = None


class Publicacion(Simulacion):
    titulo: str | None = None
    grupo: str | None = None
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
              precios: dict | None = None, sesiones=None, publicador: Callable | None = None) -> FastAPI:
    """Crea la aplicación. `simulador(config_dict) -> trace` y `recomendador(campo, precios, opciones, avance) ->
    resultado` son inyectables (pruebas y modo de ejemplo); `precios` es la ficha ya cargada (F3). `sesiones` es el
    GestorSesiones (tiempo real) y `publicador()` devuelve un `publicar.Publicador` (Firestore); los dos se crean
    solos si no se dan."""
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
    app.add_middleware(CORSMiddleware, allow_origin_regex=ORIGENES_PERMITIDOS,
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"])

    @app.middleware("http")
    async def red_privada(request: Request, call_next):
        """Private Network Access: el dashboard publicado (https) puede llamar a este servidor en localhost."""
        respuesta = await call_next(request)
        if request.headers.get("access-control-request-private-network") == "true":
            respuesta.headers["Access-Control-Allow-Private-Network"] = "true"
        return respuesta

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
        # `schema_version` se queda en la base (clientes viejos la comparan); las demás dicen qué puede salir.
        return {"estado": "ok", "schema_version": SCHEMA_VERSION, "schema_version_max": VERSIONES_ACEPTADAS[-1],
                "schema_versiones": list(VERSIONES_ACEPTADAS), "simulador": nombre_simulador or "personalizado",
                "sesiones": True, "firestore": publicador_disponible()}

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
                "flota_por_plazo": bool(info.get("flota_por_plazo", False)),
                # horas de trabajo de un día de plazo (la jornada del escenario); None sin tiempo real
                "horas_por_dia": ((c.get("real") or {}).get("jornada_max_s", 28800) / 3600) if c.get("real") else None,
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

    @app.post("/api/flota_por_plazo")
    def flota_por_plazo(cuerpo: FlotaPorPlazo) -> dict:
        """Mapas reales (El Pueblito, medio círculo): la flota de mayor ganancia que cosecha todo antes del plazo.
        El día es la jornada del escenario (`real.jornada_max_s`, 8 h): 14 días son 112 h de trabajo. Estima las
        flotas (hasta 4 cosechadoras × 3 carros) sin simular y, con `verificar`, simula la elegida (y corrige si la
        estimación se equivocó). Las corridas quedan en la caché: pedir luego el trace con los "cambios" de la
        respuesta no vuelve a simular."""
        import math

        from .config import cargar_mapa
        from .datos.flota import PORCENTAJE_COMPLETO, estimar_en_mapa, flota_de_fichas, flota_para_plazo
        if (cuerpo.plazo_dias is None) == (cuerpo.limite_h is None):
            raise HTTPException(422, {"mensaje": "plazo inválido",
                                      "errores": ["da el plazo en días (plazo_dias) o en horas (limite_h), uno"]})
        info = cargar_catalogo(carpeta)["escenarios"].get(cuerpo.escenario, {})
        config = config_de(cuerpo.escenario, cuerpo.estrategia, cuerpo.seed, {})
        if not info.get("flota_por_plazo") or not config.get("mapa") or not config.get("real"):
            raise HTTPException(422, {"mensaje": "este escenario no admite flota por plazo",
                                      "errores": ["solo los mapas reales con máquinas reales del catálogo "
                                                  "(flota_por_plazo)"]})
        jornada_s = config["real"].get("jornada_max_s", 28800)
        horas_por_dia = jornada_s / 3600
        plazo_h = cuerpo.limite_h if cuerpo.limite_h is not None else cuerpo.plazo_dias * horas_por_dia
        mapa = cargar_mapa(config["mapa"], carpeta)
        maquinas = flota_de_fichas(config)

        def cambios(c: int, k: int) -> dict:
            """La flota y, si la estimación pasa de la jornada, un tope de corrida más largo (la corrida no se
            detiene de noche: los días salen de las horas). Igual para la misma flota: el trace sale de la caché."""
            cambio = {"num_cosechadoras": c, "num_carros": k}
            estimada = estimar_en_mapa(mapa, c, k, maquinas, dict(precios_de(), jornada_h=horas_por_dia))["horas"]
            if estimada * 1.5 > jornada_s / 3600:
                cambio["real"] = {**config["real"], "jornada_max_s": math.ceil(estimada * 1.5 + 1) * 3600}
            return cambio

        def simular_flota(c: int, k: int) -> tuple[float, bool]:
            trace = correr(config_de(cuerpo.escenario, cuerpo.estrategia, cuerpo.seed, cambios(c, k)))
            m = trace["metricas"]
            horas = m["tiempo_completacion"] * trace["mundo"].get("segundos_por_tick", 1) / 3600
            return horas, (m.get("porcentaje_entregado") or 0) >= PORCENTAJE_COMPLETO

        try:
            resultado = flota_para_plazo(mapa, plazo_h, maquinas, precios_de(), horas_por_dia, MAX_COSECHADORAS,
                                         MAX_CARROS, simular_flota if cuerpo.verificar else None,
                                         cuerpo.max_intentos)
        except ValueError as exc:
            raise HTTPException(422, {"mensaje": "no se pudo estimar la flota", "errores": [str(exc)]}) from exc
        return {"escenario": cuerpo.escenario, **resultado,
                "cambios": cambios(resultado["cosechadoras"], resultado["carros"])}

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

    # ---------------------------------------------------------------- tiempo real (T3–T4)

    gestor = [sesiones]
    actividad: deque[dict] = deque(maxlen=MAX_ACTIVIDAD)
    publicadores: list = []

    def gestor_sesiones():
        if gestor[0] is None:
            from .sesiones import GestorSesiones
            gestor[0] = GestorSesiones()
        return gestor[0]

    def publicador_disponible() -> bool:
        if publicador is not None:
            return True
        from .publicar import ruta_credenciales
        return ruta_credenciales() is not None

    def publicador_de():
        if not publicadores:
            try:
                if publicador is not None:
                    publicadores.append(publicador())
                else:
                    from .publicar import Publicador
                    publicadores.append(Publicador())
            except Exception as exc:  # noqa: BLE001 — sin credenciales o sin firebase-admin
                raise HTTPException(503, f"Firestore no está disponible: {exc}") from exc
        return publicadores[0]

    def registrar_actividad(evento: dict, a_firestore: bool = True) -> dict:
        from .publicar import ahora_iso
        evento = {"enlace": None, "datos": {}, **evento, "creado": ahora_iso()}
        evento.setdefault("id", f"local-{len(actividad) + 1}")
        actividad.appendleft(evento)
        if a_firestore and os.environ.get("HARVEST_FIRESTORE") == "1" and publicador_disponible():
            try:
                evento["id"] = publicador_de().actividad({k: v for k, v in evento.items() if k != "id"})
            except Exception:  # noqa: BLE001 — la actividad es informativa; no rompe la petición
                pass
        return evento

    def error_sesion(exc) -> HTTPException:
        return HTTPException(exc.codigo, exc.mensaje)

    @app.on_event("shutdown")
    def apagar() -> None:
        if gestor[0] is not None:
            gestor[0].cerrar_todas()

    @app.post("/api/sesiones", status_code=201)
    def nueva_sesion(cuerpo: NuevaSesion) -> dict:
        from .sesiones import SesionError
        config = config_de_cuerpo(cuerpo)
        etiqueta = {"escenario": cuerpo.escenario or ("campo" if cuerpo.campo else config.get("nombre", "config")),
                    "estrategia": cuerpo.estrategia, "seed": config.get("seed")}
        try:
            sesion = gestor_sesiones().crear(config, etiqueta, cuerpo.factor)
        except SesionError as exc:
            raise error_sesion(exc) from exc
        registrar_actividad({"tipo": "sesion", "origen": "servidor",
                             "mensaje": f"sesión {sesion.id} abierta: {etiqueta['escenario']}",
                             "datos": {**etiqueta, "sesion": sesion.id}, "enlace": f"/en-vivo/{sesion.id}"})
        return {"id": sesion.id, "ws": f"/ws/sesiones/{sesion.id}"}

    @app.get("/api/sesiones")
    def listar_sesiones() -> dict:
        g = gestor_sesiones()
        return {"sesiones": g.listar(), "maximo": g.maximo}

    def sesion_de(sid: str):
        from .sesiones import SesionError
        try:
            return gestor_sesiones().obtener(sid)
        except SesionError as exc:
            raise error_sesion(exc) from exc

    @app.get("/api/sesiones/{sid}")
    def ver_sesion(sid: str) -> dict:
        return sesion_de(sid).resumen()

    def validar_comando_http(cuerpo: Comando) -> None:
        validos = (*COMANDOS, "pausar", "reanudar", "velocidad")
        if cuerpo.comando not in validos:
            raise HTTPException(422, {"mensaje": "comando inválido", "errores": [f"use uno de {list(validos)}"]})
        if cuerpo.origen not in ORIGENES_COMANDO:
            raise HTTPException(422, {"mensaje": "origen inválido",
                                      "errores": [f"use uno de {list(ORIGENES_COMANDO)}"]})

    @app.post("/api/sesiones/{sid}/comandos", status_code=202)
    def comandar_sesion(sid: str, cuerpo: Comando) -> dict:
        from .sesiones import SesionError
        validar_comando_http(cuerpo)
        sesion = sesion_de(sid)
        try:
            sesion.comandar(cuerpo.comando, cuerpo.parametros, cuerpo.origen)
        except SesionError as exc:
            raise error_sesion(exc) from exc
        return {"aceptado": True, "tick_actual": sesion.tick,
                "nota": "los comandos que cambian el resultado se aplican al inicio del tick siguiente"}

    @app.get("/api/sesiones/{sid}/trace")
    def trace_de_sesion(sid: str) -> dict:
        sesion = sesion_de(sid)
        if sesion.trace is None:
            raise HTTPException(409, f"la sesión {sid} todavía no termina (estado: {sesion.estado})")
        return sesion.trace

    @app.post("/api/sesiones/{sid}/publicar")
    def publicar_sesion(sid: str) -> dict:
        from .publicar import id_corrida
        sesion = sesion_de(sid)
        if sesion.trace is None:
            raise HTTPException(409, f"la sesión {sid} todavía no termina")
        e = sesion.etiqueta
        cid = f"sesion-{id_corrida(e['escenario'], e['estrategia'] or 'base', e['seed'] or 0)}-{sid}"
        publicar_trace(sesion.trace, cid, e["escenario"], e["estrategia"] or "base", e["seed"] or 0,
                       titulo=f"Sesión en vivo {sid}: {e['escenario']}", grupo="sesion", origen="sesion")
        return {"id": cid}

    @app.delete("/api/sesiones/{sid}")
    def cerrar_sesion(sid: str) -> dict:
        from .sesiones import SesionError
        try:
            gestor_sesiones().cerrar(sid)
        except SesionError as exc:
            raise error_sesion(exc) from exc
        return {"cerrada": sid}

    @app.websocket("/ws/sesiones/{sid}")
    async def ws_sesion(websocket: WebSocket, sid: str) -> None:
        from .sesiones import SesionError
        await websocket.accept()
        try:
            sesion = gestor_sesiones().obtener(sid)
        except SesionError as exc:
            await websocket.send_json({"tipo": "error", "mensaje": exc.mensaje})
            await websocket.close(code=4404)
            return
        cola: asyncio.Queue = asyncio.Queue()
        bucle = asyncio.get_running_loop()
        oid = sesion.observar(lambda msg: bucle.call_soon_threadsafe(cola.put_nowait, msg))

        async def enviar() -> None:
            while True:
                msg = await cola.get()
                await websocket.send_json(msg)

        async def recibir() -> None:
            while True:
                datos = await websocket.receive_json()
                if not isinstance(datos, dict) or datos.get("tipo") != "comando":
                    await websocket.send_json({"tipo": "comando", "error": "se esperaba {tipo: 'comando', ...}"})
                    continue
                try:
                    cuerpo = Comando(comando=str(datos.get("comando")), parametros=datos.get("parametros") or {},
                                     origen=str(datos.get("origen", "api")))
                    validar_comando_http(cuerpo)
                    sesion.comandar(cuerpo.comando, cuerpo.parametros, cuerpo.origen)
                except HTTPException as exc:
                    await websocket.send_json({"tipo": "comando", "comando": datos.get("comando"),
                                               "error": str(exc.detail)})
                except (SesionError, ValueError) as exc:
                    await websocket.send_json({"tipo": "comando", "comando": datos.get("comando"),
                                               "error": getattr(exc, "mensaje", str(exc))})

        tareas = [asyncio.create_task(enviar()), asyncio.create_task(recibir())]
        try:
            await asyncio.wait(tareas, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for t in tareas:
                t.cancel()
            sesion.dejar(oid)

    # ---------------------------------------------------------------- actividad y Firestore (dashboard web)

    @app.get("/api/actividad")
    def ver_actividad(limite: int = Query(default=50, ge=1, le=MAX_ACTIVIDAD)) -> dict:
        return {"actividad": list(actividad)[:limite]}

    @app.post("/api/actividad", status_code=201)
    def nueva_actividad(cuerpo: Actividad, x_harvest_token: str | None = Header(default=None)) -> dict:
        token = os.environ.get("HARVEST_BOT_TOKEN")
        if token and x_harvest_token != token:
            raise HTTPException(401, "falta X-Harvest-Token o no coincide con HARVEST_BOT_TOKEN")
        return registrar_actividad(cuerpo.model_dump())

    def publicar_trace(trace: dict, cid: str, escenario: str, estrategia: str, seed: int, *, titulo: str | None,
                       grupo: str, origen: str, modo: str = "hora") -> str:
        econ = None
        if trace.get("mundo", {}).get("segundos_por_tick"):
            try:
                econ = economia(trace, precios_de(), modo)
            except (ValueError, KeyError):
                econ = None
        pub = publicador_de()
        try:
            pub.corrida(trace, id=cid, escenario=escenario, estrategia=estrategia, seed=seed,
                        titulo=titulo, grupo=grupo, origen=origen, economia=econ)
        except Exception as exc:  # noqa: BLE001 — error de red o de permisos de Firestore
            raise HTTPException(502, f"no se pudo publicar en Firestore: {exc}") from exc
        registrar_actividad({"tipo": "publicacion", "origen": "servidor", "mensaje": f"corrida publicada: {cid}",
                             "datos": {"corrida": cid}, "enlace": f"/corridas/{cid}"})
        return cid

    @app.post("/api/publicar")
    def publicar(cuerpo: Publicacion) -> dict:
        from .publicar import id_corrida
        config = config_de_cuerpo(cuerpo)
        trace = correr(config)
        estrategia = cuerpo.estrategia or ("anticipada_plus" if cuerpo.campo else "base")
        seed = config.get("seed") or 0
        titulo = cuerpo.titulo
        if cuerpo.campo is not None:
            escenario = f"campo_{cuerpo.campo.largo_m:g}x{cuerpo.campo.ancho_m:g}m_{cuerpo.cosechadoras}c{cuerpo.carros}k"
            grupo = "campo"
            titulo = titulo or f"Campo de {cuerpo.campo.largo_m:g} × {cuerpo.campo.ancho_m:g} m"
        else:
            escenario = cuerpo.escenario or config.get("nombre", "config")
            info = cargar_catalogo(carpeta)["escenarios"].get(escenario, {})
            grupo = cuerpo.grupo or info.get("grupo", "prueba")
            titulo = titulo or info.get("titulo")
        cid = id_corrida(escenario, estrategia, seed)
        publicar_trace(trace, cid, escenario, estrategia, seed, titulo=titulo, grupo=grupo,
                       origen="dashboard", modo=cuerpo.modo)
        return {"id": cid}

    return app


app = crear_app()
