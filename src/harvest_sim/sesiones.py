"""Sesiones en tiempo real (plan de tiempo real, D4): una simulación que avanza con un reloj y se controla
mientras corre.

- **Un proceso por sesión** (`multiprocessing` con `spawn`): tiene su `Simulacion`, su reloj y dos colas,
  comandos de entrada y mensajes de salida. Si una sesión falla, no tumba al servidor.
- **Un hilo lector por sesión** en el servidor: lee la cola de salida, guarda el estado (último tick,
  agentes, celdas cosechadas) y reparte cada mensaje a los observadores (los WebSocket).
- **El reloj** avanza `ticks_por_s` ticks por segundo; `factor` es la velocidad respecto al tiempo real
  (`factor / segundos_por_tick`). `factor = 0` es «lo más rápido posible». La sesión nunca se salta ticks.
- **Envío:** como mucho ~20 mensajes por segundo; si van más ticks, se agrupan en un mensaje `ticks`.
- **Tope** de sesiones abiertas (`HARVEST_SESIONES_MAX`, 4 por defecto); se cierran tras 10 min sin
  observadores, y al apagar el servidor se terminan todos los procesos.

Mensajes del proceso hacia el servidor (los mismos que van por el WebSocket, `tipo` + campos):
`cabecera`, `ticks`, `estado`, `comando`, `fin`, `error`. El servidor agrega `sincronia` para el
observador que llega tarde (tick actual, agentes y celdas ya cosechadas).
"""

from __future__ import annotations

import itertools
import json
import multiprocessing as mp
import os
import queue
import tempfile
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

INTERVALO_ENVIO_S = 0.05     # ~20 mensajes por segundo por sesión
SEGUNDOS_POR_TICK_SIN_REAL = 1.0  # A–G sin `real`: un tick es un paso abstracto; se toma como 1 s
FACTOR_POR_DEFECTO = 60.0
COMANDOS_DE_RELOJ = ("pausar", "reanudar", "velocidad")


def compactar_tick(paso: dict) -> dict:
    """El tick de `Simulacion.paso()` en el formato del WebSocket: agentes con pose, estado, carga y
    combustible, y los eventos del tick (sin los AGENTE, que ya van en `agentes`)."""
    agentes = []
    for r in paso["agentes"]:
        a = {"id": r["agent_id"], "pose": r["pose"], "estado": r["estado"], "carga": r["carga"]["actual"]}
        if r.get("combustible") is not None:
            a["combustible"] = round(float(r["combustible"]), 2)
        agentes.append(a)
    return {"tick": paso["tick"], "agentes": agentes, "cambios": paso["cambios"]}


def _config_desde_dict(config: dict):
    from .config import cargar_config
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "config.json"
        ruta.write_text(json.dumps(config), encoding="utf-8")
        return cargar_config(ruta)


def correr_sesion(config: dict, factor: float, entrada, salida) -> None:
    """Cuerpo del proceso de una sesión. Se comunica solo por las colas."""
    try:
        from .simulacion import Simulacion
        from .datos.validacion import validar_trace

        sim = Simulacion(_config_desde_dict(config))
        cabecera = sim.cabecera()
        segundos_por_tick = float(cabecera["mundo"].get("segundos_por_tick") or SEGUNDOS_POR_TICK_SIN_REAL)
        pausada = False

        def ritmo(f: float) -> float | None:
            return None if f <= 0 else f / segundos_por_tick

        ticks_por_s = ritmo(factor)

        def estado() -> dict:
            return {"tipo": "estado", "pausada": pausada, "factor": factor, "ticks_por_s": ticks_por_s,
                    "lo_mas_rapido": ticks_por_s is None, "tick": sim.tick, "segundos_por_tick": segundos_por_tick}

        salida.put({"tipo": "cabecera", **cabecera, "segundos_por_tick": segundos_por_tick})
        salida.put({"tipo": "ticks", "ticks": [compactar_tick(sim.ultimo)]})
        salida.put(estado())

        pendientes: list[dict] = []
        ultimo_envio = time.monotonic()
        credito = 0.0  # ticks que el reloj ya debe
        reloj = time.monotonic()

        while not sim.terminada:
            # 1) comandos
            while True:
                try:
                    msg = entrada.get_nowait()
                except queue.Empty:
                    break
                comando, parametros = msg.get("comando"), msg.get("parametros") or {}
                if comando == "cerrar":
                    return
                if comando in COMANDOS_DE_RELOJ:
                    if comando == "pausar":
                        pausada = True
                    elif comando == "reanudar":
                        pausada, reloj, credito = False, time.monotonic(), 0.0
                    else:
                        if "ticks_por_s" in parametros:
                            tps = float(parametros["ticks_por_s"])
                            factor, ticks_por_s = (0.0, None) if tps <= 0 else (tps * segundos_por_tick, tps)
                        else:
                            factor = float(parametros.get("factor", FACTOR_POR_DEFECTO))
                            ticks_por_s = ritmo(factor)
                    salida.put({"tipo": "comando", "comando": comando, "aplicado_en_tick": sim.tick, "id": msg.get("id")})
                    salida.put(estado())
                    continue
                try:
                    tick = sim.comandar(comando, parametros, msg.get("origen", "api"))
                    salida.put({"tipo": "comando", "comando": comando, "parametros": parametros,
                                "aplicado_en_tick": tick, "id": msg.get("id")})
                except ValueError as exc:
                    salida.put({"tipo": "comando", "comando": comando, "error": str(exc), "id": msg.get("id")})

            # 2) avanzar según el reloj
            ahora = time.monotonic()
            if pausada:
                time.sleep(0.02)
                reloj = ahora
                continue
            if ticks_por_s is None:
                limite = ahora + INTERVALO_ENVIO_S
                while not sim.terminada and time.monotonic() < limite:
                    pendientes.append(compactar_tick(sim.paso()))
            else:
                credito += (ahora - reloj) * ticks_por_s
                reloj = ahora
                hechos = 0
                limite = ahora + INTERVALO_ENVIO_S
                while credito >= 1 and not sim.terminada and time.monotonic() < limite:
                    pendientes.append(compactar_tick(sim.paso()))
                    credito -= 1
                    hechos += 1
                if credito > 5 * ticks_por_s:  # el cálculo no alcanza al reloj: no acumular deuda sin fin
                    credito = ticks_por_s
                if not hechos:
                    espera = (1 - credito) / ticks_por_s if ticks_por_s else 0
                    time.sleep(min(max(espera, 0.002), INTERVALO_ENVIO_S))

            # 3) enviar en lotes
            if pendientes and (time.monotonic() - ultimo_envio >= INTERVALO_ENVIO_S or sim.terminada):
                salida.put({"tipo": "ticks", "ticks": pendientes})
                pendientes = []
                ultimo_envio = time.monotonic()

        if pendientes:
            salida.put({"tipo": "ticks", "ticks": pendientes})
        trace = sim.trace()
        errores = validar_trace(trace)
        salida.put({"tipo": "fin", "metricas": trace["metricas"], "trace": trace,
                    "errores_validacion": errores[:20]})
    except Exception as exc:  # noqa: BLE001 — se reporta al cliente
        salida.put({"tipo": "error", "mensaje": f"{type(exc).__name__}: {exc}"})


class SesionError(Exception):
    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


class Sesion:
    """Lado del servidor de una sesión: el proceso, el hilo lector y el estado para los observadores."""

    def __init__(self, sid: str, config: dict, etiqueta: dict, factor: float, contexto, objetivo: Callable):
        self.id = sid
        self.etiqueta = etiqueta  # escenario, estrategia, seed (solo para mostrar)
        self.creada = time.time()
        self.ultima_actividad = time.time()
        self.estado = "iniciando"
        self.tick = 0
        self.cabecera: dict | None = None
        self.agentes: list[dict] = []
        self.cosechadas: list[list[int]] = []
        self.ultimo_estado: dict | None = None
        self.metricas: dict | None = None
        self.trace: dict | None = None
        self.error: str | None = None
        self.comandos: list[dict] = []
        self._observadores: dict[int, Callable[[dict], None]] = {}
        self._ids = itertools.count(1)
        self._candado = threading.Lock()
        self._entrada = contexto.Queue()
        self._salida = contexto.Queue()
        self._proceso = contexto.Process(target=objetivo, args=(config, factor, self._entrada, self._salida),
                                         daemon=True, name=f"sesion-{sid}")
        self._proceso.start()
        self._lector = threading.Thread(target=self._leer, daemon=True, name=f"lector-{sid}")
        self._lector.start()

    # --- lectura del proceso ------------------------------------------------------------------------

    def _leer(self) -> None:
        while True:
            try:
                msg = self._salida.get(timeout=0.5)
            except queue.Empty:
                if not self._proceso.is_alive() and self.estado not in ("terminada", "error", "cerrada"):
                    self._registrar({"tipo": "error", "mensaje": "el proceso de la sesión terminó sin avisar"})
                if self.estado in ("terminada", "error", "cerrada"):
                    return
                continue
            except (EOFError, OSError):
                return
            self._registrar(msg)
            if msg["tipo"] in ("fin", "error"):
                return

    def _registrar(self, msg: dict) -> None:
        tipo = msg["tipo"]
        with self._candado:
            if tipo == "cabecera":
                self.cabecera = {k: v for k, v in msg.items() if k != "tipo"}
                self.estado = "corriendo"
            elif tipo == "ticks":
                for t in msg["ticks"]:
                    self.tick = t["tick"]
                    self.agentes = t["agentes"]
                    for e in t["cambios"]:
                        if e["tipo"] == "CELDA_COSECHADA":
                            self.cosechadas.append(e["celda"])
            elif tipo == "estado":
                self.ultimo_estado = {k: v for k, v in msg.items() if k != "tipo"}
                if self.estado in ("corriendo", "pausada"):
                    self.estado = "pausada" if msg["pausada"] else "corriendo"
            elif tipo == "comando" and "error" not in msg:
                self.comandos.append({k: v for k, v in msg.items() if k != "tipo"})
            elif tipo == "fin":
                self.trace = msg.pop("trace")
                self.metricas = msg["metricas"]
                self.estado = "terminada"
                msg = {**msg, "trace_url": f"/api/sesiones/{self.id}/trace"}
            elif tipo == "error":
                self.error = msg["mensaje"]
                self.estado = "error"
            observadores = list(self._observadores.values())
        for enviar in observadores:
            try:
                enviar(msg)
            except Exception:  # noqa: BLE001 — un observador roto no detiene a los demás
                pass

    # --- observadores y comandos --------------------------------------------------------------------

    def observar(self, enviar: Callable[[dict], None]) -> int:
        """Registra un observador y le manda primero la cabecera y la sincronía (el estado actual)."""
        with self._candado:
            oid = next(self._ids)
            self._observadores[oid] = enviar
            self.ultima_actividad = time.time()
            inicial = []
            if self.cabecera is not None:
                inicial.append({"tipo": "cabecera", **self.cabecera})
                inicial.append({"tipo": "sincronia", "tick": self.tick, "agentes": self.agentes,
                                "cosechadas": list(self.cosechadas), "comandos": list(self.comandos)})
            if self.ultimo_estado is not None:
                inicial.append({"tipo": "estado", **self.ultimo_estado})
            if self.estado == "terminada":
                inicial.append({"tipo": "fin", "metricas": self.metricas, "trace_url": f"/api/sesiones/{self.id}/trace"})
            if self.estado == "error":
                inicial.append({"tipo": "error", "mensaje": self.error})
        for msg in inicial:
            enviar(msg)
        return oid

    def dejar(self, oid: int) -> None:
        with self._candado:
            self._observadores.pop(oid, None)
            self.ultima_actividad = time.time()

    @property
    def observadores(self) -> int:
        return len(self._observadores)

    def comandar(self, comando: str, parametros: dict | None, origen: str) -> None:
        if self.estado in ("terminada", "error", "cerrada"):
            raise SesionError(409, f"la sesión está {self.estado}")
        self.ultima_actividad = time.time()
        self._entrada.put({"comando": comando, "parametros": parametros or {}, "origen": origen})

    def cerrar(self) -> None:
        if self.estado in ("iniciando", "corriendo", "pausada"):
            self.estado = "cerrada"
        try:
            self._entrada.put({"comando": "cerrar"})
        except (OSError, ValueError):
            pass
        self._proceso.join(timeout=2)
        if self._proceso.is_alive():
            self._proceso.terminate()
            self._proceso.join(timeout=2)

    def resumen(self) -> dict:
        return {"id": self.id, **self.etiqueta, "tick": self.tick, "estado": self.estado,
                "observadores": self.observadores, "creada": self.creada,
                "pausada": bool(self.ultimo_estado and self.ultimo_estado.get("pausada")),
                "factor": self.ultimo_estado.get("factor") if self.ultimo_estado else None,
                "error": self.error, "metricas": self.metricas}


class GestorSesiones:
    """Crea, lista y cierra sesiones; aplica el tope y el cierre por inactividad."""

    def __init__(self, maximo: int | None = None, inactividad_s: float = 600, guardar: int = 8,
                 objetivo: Callable = correr_sesion):
        self.maximo = maximo or int(os.environ.get("HARVEST_SESIONES_MAX", "4"))
        self.inactividad_s = inactividad_s
        self.guardar = guardar
        self._objetivo = objetivo
        self._contexto = mp.get_context("spawn")
        self._sesiones: OrderedDict[str, Sesion] = OrderedDict()
        self._contador = itertools.count(1)
        self._candado = threading.Lock()
        self._vigia: threading.Thread | None = None
        self._apagado = threading.Event()

    def _vigilar(self) -> None:
        while not self._apagado.wait(15):
            ahora = time.time()
            for s in list(self._sesiones.values()):
                if (s.estado in ("iniciando", "corriendo", "pausada") and s.observadores == 0
                        and ahora - s.ultima_actividad > self.inactividad_s):
                    s.cerrar()
            self._podar()

    def _podar(self) -> None:
        """Deja solo las últimas `guardar` sesiones terminadas (con su trace) en memoria."""
        with self._candado:
            acabadas = [sid for sid, s in self._sesiones.items() if s.estado in ("terminada", "error", "cerrada")]
            for sid in acabadas[:-self.guardar] if len(acabadas) > self.guardar else []:
                self._sesiones.pop(sid, None)

    def activas(self) -> int:
        return sum(1 for s in self._sesiones.values() if s.estado in ("iniciando", "corriendo", "pausada"))

    def crear(self, config: dict, etiqueta: dict, factor: float = FACTOR_POR_DEFECTO) -> Sesion:
        with self._candado:
            if self.activas() >= self.maximo:
                raise SesionError(429, f"hay {self.maximo} sesiones abiertas; cierra una antes de abrir otra")
            sid = f"s{next(self._contador)}"
            sesion = Sesion(sid, config, etiqueta, factor, self._contexto, self._objetivo)
            self._sesiones[sid] = sesion
            if self._vigia is None:
                self._vigia = threading.Thread(target=self._vigilar, daemon=True, name="vigia-sesiones")
                self._vigia.start()
        self._podar()
        return sesion

    def obtener(self, sid: str) -> Sesion:
        sesion = self._sesiones.get(sid)
        if sesion is None:
            raise SesionError(404, f"la sesión {sid!r} no existe")
        return sesion

    def listar(self) -> list[dict]:
        return [s.resumen() for s in list(self._sesiones.values())]

    def cerrar(self, sid: str) -> None:
        sesion = self.obtener(sid)
        sesion.cerrar()
        with self._candado:
            self._sesiones.pop(sid, None)

    def cerrar_todas(self) -> None:
        self._apagado.set()
        for s in list(self._sesiones.values()):
            s.cerrar()
        self._sesiones.clear()
