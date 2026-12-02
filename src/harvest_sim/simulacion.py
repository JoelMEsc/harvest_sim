
"""Bucle principal de la simulación y condición de término.

Especificación: secciones 4.1, 5.4 y 6. La simulación por pasos (`Simulacion`) es el paso T0 del
plan de tiempo real (`docs/planes/plan_tiempo_real.md`): `ejecutar` la usa y da el mismo trace.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import asdict, replace

from .aprendizaje import despachador_de
from .config import Config
from .mundo import Mundo
from .cosechadora import Cosechadora
from .carro import Carro
from .mensajes import Buzon
from .datos import TraceBuilder, calcular_metricas
from .datos.formato import COSECHADORA, CARRO, FIN, EN_BASE


registrador = logging.getLogger("harvest_sim.simulacion")


def ejecutar(config: Config, despachador=None, comandos=None) -> dict:
    """Ejecuta una simulación completa y devuelve su trace con métricas.

    `despachador` (M1): la tabla Q que decide cuándo pedir carro; si no se da y `politica.aviso` es
    qlearning o sarsa, se carga la tabla entrenada (sin aprender). Al entrenar se pasa uno que aprende.
    `comandos` (M4, opcional): lista `[{"tick", "comando", "parametros", "origen"?}]` que se aplican al
    inicio de su tick, igual que en una sesión en vivo; sin comandos el trace no cambia."""

    simulacion = Simulacion(config, despachador, comandos=comandos)
    while not simulacion.terminada:
        simulacion.paso()
    return simulacion.trace()


class Simulacion:
    """La simulación por pasos: `paso()` avanza un tick.

    Hace exactamente lo mismo que el bucle de siempre de `ejecutar` (la regresión exige el mismo
    trace byte a byte). Entre dos `paso()` se puede leer el estado (`tick`, `mundo`, `agentes`,
    `ultimo`) y encolar comandos con `comandar`, que se aplican al inicio del tick siguiente."""

    def __init__(self, config: Config, despachador=None, comandos=None):
        # copia propia de la política: un comando de estrategia la cambia sin tocar la config de quien llama
        config = replace(config, politica=copy.deepcopy(config.politica))
        self.config = config
        mundo = Mundo(config)
        if despachador is None:
            despachador = despachador_de(config)
        mundo.despachador = despachador
        if despachador is not None:
            despachador.nuevo_episodio()
        retraso = config.incertidumbre["retraso_mensajes"]
        self.buzon = Buzon(mundo.azar("mensajes"), retraso["probabilidad"], retraso["maximo"])
        self.mundo = mundo
        self.despachador = despachador

        # orden del tick y del catálogo: cosechadoras y luego carros, por id (spec §3)
        self.cosechadoras = [
            Cosechadora(f"cosechadora_{j}", config.capacidad_cosechadora)
            for j in range(1, config.num_cosechadoras + 1)
        ]
        self.carros = [
            Carro(f"carro_{i}", config.capacidad_carro)
            for i in range(1, config.num_carros + 1)
        ]
        self.agentes = self.cosechadoras + self.carros

        for agente in self.agentes:
            mundo.registrar(agente)

        # crear el catálogo estático de agentes
        self.catalogo = []
        for agente in self.agentes:
            self.catalogo.append({
                "id": agente.agent_id,
                "tipo": COSECHADORA if agente in self.cosechadoras else CARRO,
                "capacidad": agente.capacidad,
                "base": list(mundo.base_de(agente.agent_id)),
            })

        # el mapa ya va completo en `mundo`; en `config` solo se anota cuál es
        config_trace = asdict(config)
        if config.mapa:
            config_trace["mapa"] = {"archivo": config.mapa["archivo"], "sha256": config.mapa["sha256"]}
        else:
            config_trace.pop("mapa", None)
        if config.real is None:
            config_trace.pop("real", None)  # G realista: solo va al trace cuando el escenario lo trae
        if config.politica.get("movimiento", "celdas") == "celdas":
            config_trace.pop("maquinas", None)  # solo cuentan con hileras; A–G de siempre no cambian
        if despachador is not None:
            config_trace["aprendizaje"] = despachador.descripcion()

        self.constructor = TraceBuilder(config_trace, mundo.descripcion(), self.catalogo)

        # comandos (M4): los programados de antemano y los que llegan en vivo
        self._comandos: list[dict] = []
        self._restauraciones: dict[int, list] = {}
        self.comandos_aplicados: list[dict] = []
        self.tick = 0
        self.terminada = False
        for comando in comandos or ():
            self.comandar(comando["comando"], comando.get("parametros", {}),
                          comando.get("origen", "api"), tick=comando["tick"])

        # el tick cero representa el estado inicial
        self.ultimo = self._registrar_tick(0, [])

    # --- comandos ---------------------------------------------------------------------------------

    def comandar(self, comando: str, parametros: dict | None = None, origen: str = "api",
                 tick: int | None = None) -> int:
        """Encola un comando que cambia el resultado; se aplica al inicio de `tick` (por defecto, el
        siguiente). Devuelve ese tick. Lanza ValueError si el comando no es válido."""
        from .comandos import validar_comando
        parametros = dict(parametros or {})
        validar_comando(self, comando, parametros)
        if tick is None:
            tick = self.tick + 1
        if tick <= self.tick:
            raise ValueError(f"el tick {tick} ya pasó (la simulación va en el {self.tick})")
        self._comandos.append({"tick": tick, "comando": comando, "parametros": parametros, "origen": origen})
        self._comandos.sort(key=lambda c: c["tick"])  # estable: los del mismo tick, en orden de llegada
        return tick

    def _restaurar_en(self, tick: int, accion) -> None:
        """Programa una acción interna (fin de una falla temporal) al inicio de `tick`."""
        self._restauraciones.setdefault(tick, []).append(accion)

    def _aplicar_comandos(self, tick: int) -> list[dict]:
        from .comandos import aplicar_comando
        for accion in self._restauraciones.pop(tick, ()):
            accion()
        eventos = []
        while self._comandos and self._comandos[0]["tick"] == tick:
            comando = self._comandos.pop(0)
            aplicar_comando(self, comando["comando"], comando["parametros"])
            self.comandos_aplicados.append(dict(comando))
            eventos.append({"tipo": "COMANDO", "comando": comando["comando"],
                            "parametros": comando["parametros"], "origen": comando["origen"]})
        return eventos

    # --- el bucle --------------------------------------------------------------------------------

    def _registrar_tick(self, tick: int, eventos: list) -> dict:
        registros = [agente.registro(tick) for agente in self.agentes]
        self.constructor.agregar_tick(tick, registros, eventos)
        return {"tick": tick, "agentes": registros, "cambios": eventos}

    def paso(self) -> dict:
        """Avanza un tick y devuelve `{"tick", "agentes", "cambios"}`: los registros completos de
        los agentes al final del tick y los eventos que se agregaron al trace."""
        if self.terminada:
            raise RuntimeError("la simulación ya terminó")
        config, mundo, buzon = self.config, self.mundo, self.buzon
        agentes, despachador = self.agentes, self.despachador
        tick = self.tick + 1
        if tick > config.max_ticks:
            mensaje = (
                f"simulación inconclusa: se alcanzó max_ticks={config.max_ticks}; "
                f"grano entregado: {mundo.entregado}/{mundo.grano_total}"
            )
            registrador.error("t=%03d | %s", config.max_ticks, mensaje)
            raise RuntimeError(mensaje)
        self.tick = tick

        # comandos (M4): antes de todo lo demás, para que no dependan de cuándo llegaron
        eventos_comando = self._aplicar_comandos(tick) if (self._comandos or self._restauraciones) else []

        # olvidar las reservas pasadas y entregar los mensajes que llegan en este tick
        mundo.nuevo_tick(tick)
        buzon.entregar(tick)
        inicio = {agente.agent_id: agente.posicion for agente in agentes}

        # ejecutar primero la cosechadora y después el carro
        for agente in agentes:
            estado_anterior = agente.estado
            posicion_anterior = agente.posicion

            agente.paso(tick, mundo, buzon)
            if agente.posicion != posicion_anterior:
                agente._llegada_tick = tick  # G realista (R2): desde cuándo está en su celda

            if agente.estado != estado_anterior:
                registrador.info(
                    "t=%03d | %s | %s -> %s",
                    tick,
                    agente.agent_id,
                    getattr(estado_anterior, "value", estado_anterior),
                    getattr(agente.estado, "value", agente.estado),
                )

            if agente.posicion != posicion_anterior:
                registrador.debug(
                    "t=%03d | %s | movimiento %s -> %s",
                    tick,
                    agente.agent_id,
                    posicion_anterior,
                    agente.posicion,
                )

        if despachador is not None:
            despachador.tick(self.cosechadoras)

        # combustible: consumo y recarga después de que todos actuaron (spec §9)
        for agente in agentes:
            mundo.actualizar_combustible(agente, agente.posicion != inicio[agente.agent_id],
                                         desde=inicio[agente.agent_id])

        # recoger los eventos producidos durante este tick
        eventos = eventos_comando + buzon.drenar_eventos() + mundo.drenar_eventos()

        for evento in eventos:
            if evento["tipo"] == "DEPOSITO":
                registrador.info(
                    "t=%03d | %s deposita %d en la bodega (entregado: %d/%d)",
                    tick,
                    evento["agente"],
                    evento["cantidad"],
                    evento["entregado_total"],
                    mundo.grano_total,
                )

            elif evento["tipo"] == "RECARGA":
                registrador.info(
                    "t=%03d | %s recarga %.2f L (nivel: %.2f)",
                    tick, evento["agente"], evento["cantidad"], evento["nivel"],
                )

            elif evento["tipo"] == "RESTRICCION":
                registrador.info(
                    "t=%03d | %s RESTRICCION %s: %s",
                    tick, evento["agente"], evento["regla"], evento["detalle"],
                )

            elif evento["tipo"] == "CELDA_COSECHADA":
                registrador.debug(
                    "t=%03d | %s cosecha la celda %s",
                    tick,
                    evento["agente"],
                    evento["celda"],
                )

        # guardar el estado al final del tick
        self.ultimo = self._registrar_tick(tick, eventos)

        # comprobar si todas las operaciones han terminado
        if _terminado(mundo, buzon, self.cosechadoras, self.carros):
            self.terminada = True
            if despachador is not None:
                despachador.terminar()
        return self.ultimo

    # --- resultado -------------------------------------------------------------------------------

    def trace(self) -> dict:
        """Construye el trace con sus métricas. Con comandos aplicados, `config.comandos` los
        guarda para poder repetir la corrida con `ejecutar(config, comandos=...)`."""
        trace = self.constructor.construir()
        if self.comandos_aplicados:
            trace["config"]["comandos"] = [dict(c) for c in self.comandos_aplicados]
        trace["metricas"] = calcular_metricas(trace)
        return trace

    def cabecera(self) -> dict:
        """El inicio de un trace (para el WebSocket): `schema_version`, `config`, `mundo`, `agentes`."""
        parcial = self.constructor.construir()
        return {k: parcial[k] for k in ("schema_version", "meta", "config", "mundo", "agentes") if k in parcial}


def _terminado(mundo: Mundo, buzon: Buzon, cosechadoras: list, carros: list) -> bool:
    """Término (spec §3): todas las cosechadoras en FIN; todos los carros en EN_BASE, vacíos y sin
    servicios en cola; ningún mensaje pendiente; todo el grano entregado."""
    return (
        all(c.estado == FIN for c in cosechadoras)
        and all(c.estado == EN_BASE and c.carga == 0 and not getattr(c, "servicios", ()) for c in carros)
        and not any(buzon.hay_pendientes(a.agent_id) for a in cosechadoras + carros)
        and mundo.entregado == mundo.grano_total
    )
