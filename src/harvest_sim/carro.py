"""Carro recolector: agente con estado; en la segunda entrega, contratista de la subasta.  [Oswaldo]

Especificación primera entrega: §5.2 (tabla de estados y transiciones), §4.2 (conflictos de
celda), §4.3 (duraciones) y §5.3 (reposo en EN_BASE).
Especificación segunda entrega: §5 (reservas espacio-tiempo), §6 (acompañar, fila de
servicios, atender_desde_bodega, encadenar_servicios), §7 (Contract Net: el carro es el
contratista), §9 (combustible y reserva) y §10 (restricciones registradas).

Dos modos, según `mundo.config.politica["asignacion"]`:
  - "directa" (línea base): exactamente la máquina de estados de v0.1. Solo lee su buzón en
    EN_BASE y atiende LLENA. Con un solo carro se mueve con rutas.siguiente_paso, como antes.
  - "subasta": lee su buzón en cada tick, oferta por cada SOLICITUD_SERVICIO, guarda los
    servicios ganados en una fila FIFO y acompaña a la cosechadora de cada uno.
Con subasta o con más de un carro, el movimiento usa reservas en el tiempo (rutas.bfs_tiempo).

Convención de tiempo (igual que el simulador de referencia, tools/generar_trace_ejemplo.py):
  - Una transición que sale de un estado "quieto" (EN_BASE, ESPERANDO_TRANSFERENCIA,
    DESCARGANDO) no incluye movimiento en ese tick.
  - En los estados de viaje, el carro da su paso y, si con ese paso llegó, cambia de
    estado en el mismo tick (no pierde un tick parado en la meta).
"""

from __future__ import annotations

import logging
from collections import deque
from enum import Enum
from typing import TYPE_CHECKING

from . import rutas
from .datos.formato import CARRO, R13_CULTIVO_EN_PIE
from .mensajes import Mensaje, TipoMensaje

if TYPE_CHECKING:
    from .mensajes import Buzon
    from .mundo import Mundo

Celda = tuple[int, int]

registrador = logging.getLogger("harvest_sim.carro")


def _horizonte(mundo) -> int:
    """Ticks en que cuentan las reservas: los del mundo (G realista: horizonte_s / segundos_por_tick) o
    rutas.HORIZONTE (mundos de prueba sin el atributo)."""
    return getattr(mundo, "horizonte", rutas.HORIZONTE)

# Desplazamiento (dx, dy) del último movimiento -> orientación. y crece hacia abajo: N es y - 1.
ORIENTACION: dict[Celda, str] = {(0, -1): "N", (1, 0): "E", (0, 1): "S", (-1, 0): "O"}
# Descarga en marcha: celdas de tramo recto que le deben quedar a la cosechadora desde la cita para que valga la pena
# ponerse a su lado (en la cabecera los tramos rectos son cortos: el borde del lote va en escalera)
TRAMO_MINIMO_EN_MARCHA = 3
# Descarga en marcha: dónde puede ir el carro respecto a la cosechadora (sus 8 vecinas; las de delante y detrás de
# su paso se descartan en cada paso)
_DESFASES: tuple[Celda, ...] = ((0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (1, 1), (-1, 1), (-1, -1))

# Tipos de mensaje (README del equipo §3.3). Se comparan por su texto para no depender de
# que el enum del buzón ya los tenga (lo agrega Emilio en mensajes.py).
LLENA = "LLENA"
TRANSFERENCIA_TERMINADA = "TRANSFERENCIA_TERMINADA"
SOLICITUD_SERVICIO = "SOLICITUD_SERVICIO"
PROPUESTA = "PROPUESTA"
RECHAZO = "RECHAZO"
ACEPTACION = "ACEPTACION"
RECHAZO_PROPUESTA = "RECHAZO_PROPUESTA"

# Estados de la cosechadora que el carro percibe con mundo.estado_de.
ESPERANDO_CARRO = ("LLENA_ESPERANDO", "TRANSFIRIENDO")
# Estados en que un agente no se mueve por su cuenta (su celda sigue ocupada).
QUIETOS = frozenset({"EN_BASE", "ESPERANDO_TRANSFERENCIA", "LLENA_ESPERANDO", "TRANSFIRIENDO", "FIN"})
# Estados de viaje del carro: el único caso en que se le puede pedir que se haga a un lado.
VIAJANDO = frozenset({"YENDO_A_COSECHADORA", "YENDO_A_BODEGA", "REGRESANDO_A_BASE"})

# Valores por defecto de la especificación §2 (= línea base).
POLITICA_POR_DEFECTO = {
    "asignacion": "directa",
    "umbral_aviso": 1.0,
    "atender_desde_bodega": False,
    "encadenar_servicios": False,
    "espera_propuestas": 2,
    "reintento_subasta": 3,
}
RESERVA_POR_DEFECTO = 0.15

COMBUSTIBLE_RESERVA = "combustible_reserva"


class EstadoCarro(str, Enum):
    EN_BASE = "EN_BASE"
    YENDO_A_COSECHADORA = "YENDO_A_COSECHADORA"
    ESPERANDO_TRANSFERENCIA = "ESPERANDO_TRANSFERENCIA"
    YENDO_A_BODEGA = "YENDO_A_BODEGA"
    DESCARGANDO = "DESCARGANDO"
    REGRESANDO_A_BASE = "REGRESANDO_A_BASE"
    RECIBIENDO_EN_MARCHA = "RECIBIENDO_EN_MARCHA"  # H6: al lado de la cosechadora, recibiendo sin detenerse


def duracion_descarga(cantidad: int, tasa: int) -> int:
    """ceil(cantidad / tasa), al menos 1 tick (§4.3). Misma fórmula que mundo.duracion_ticks."""
    if tasa <= 0:
        raise ValueError("tasa_descarga debe ser un entero positivo")
    return max(1, (cantidad + tasa - 1) // tasa)


def _tipo(mensaje: Mensaje) -> str:
    """El tipo del mensaje como texto (sirve con el enum del buzón o con un texto)."""
    return getattr(mensaje.tipo, "value", mensaje.tipo)


def _tipo_mensaje(texto: str):
    """El miembro del enum si el buzón ya lo tiene; si no, el texto (solo pasa en pruebas)."""
    try:
        return TipoMensaje(texto)
    except ValueError:
        return texto


class Carro:
    """Máquina de estados del §5.2 (primera entrega) y contratista del §7 (segunda).

    Atributos públicos: agent_id, capacidad, estado, carga, posicion (la asigna
    Mundo.registrar), orientacion y la memoria del agente: objetivo (celda donde se
    estaciona junto a la cosechadora), ruta (celdas que faltan, modo v0.1) y cantidad_recibida
    (la `cantidad` del último TRANSFERENCIA_TERMINADA).
    Segunda entrega: servicios (fila FIFO de servicios ganados; cada uno es un dict con
    servicio, cosechadora, x, y, carga y capacidad), combustible y tanque (los pone el mundo
    al registrarlo; None mientras tanto).

    `tasa_descarga` es opcional: si no se pasa, se lee de `mundo.config.tasa_descarga`
    al empezar a descargar (así lo hace también la cosechadora con su tasa).
    """

    def __init__(self, agent_id: str, capacidad: int, tasa_descarga: int | None = None) -> None:
        self.agent_id = agent_id
        self.capacidad = capacidad
        self.tasa_descarga = tasa_descarga
        self.estado = EstadoCarro.EN_BASE
        self.carga = 0
        self.posicion: Celda | None = None
        self.orientacion = "N"
        self.combustible: float | None = None
        self.tanque: float | None = None

        # Memoria (§5.2).
        self.objetivo: Celda | None = None
        self.ruta: list[Celda] = []
        self.cantidad_recibida: int | None = None
        self._destino: Celda | None = None
        self._ticks_restantes = 0
        # LLENA que se sacaron de la fila sin poder atenderlos todavía. Nunca se descartan:
        # se atienden primero al volver a EN_BASE (regla del carro ocupado).
        self._llenas_guardadas: deque[Mensaje] = deque()

        # Contratista (§7).
        self.servicios: deque[dict] = deque()
        self._solicitudes: dict[str, dict] = {}  # payload de cada llamada a la que se ofertó
        # Rutas en el tiempo (§5): lo que queda de la ruta después del paso de este tick.
        self._plan_restante: list[rutas.PasoEnTiempo] = []
        self._plan: tuple[Celda | None, list[rutas.PasoEnTiempo]] = (None, [])  # (destino, ruta)
        self._desalojo: Celda | None = None  # celda de salida que reclama si quedó encerrado
        # G realista (F2): (carro al que le cede el paso, celda donde lo espera, tick en que empezó)
        self._refugio: tuple[str, Celda, int] | None = None
        self._tick_actual = 0
        # Restricciones ya registradas en este tramo, para no repetirlas cada tick (§10).
        self._tramo: tuple | None = None
        self._restricciones_del_tramo: set[str] = set()
        self._esperando_recarga = False

    # ------------------------------------------------------------------ paso

    def paso(self, tick: int, mundo: Mundo, buzon: Buzon) -> None:
        """Un tick: en modo directa, la tabla del §5.2; en modo subasta, el contratista del §7."""
        if self.posicion is None:
            raise RuntimeError("El carro debe registrarse en el mundo antes de avanzar.")

        self._plan_restante = []
        self._tick_actual = tick
        inicio = self.posicion
        politica = self._politica(mundo)
        if politica["asignacion"] == "subasta":
            self._paso_subasta(tick, mundo, buzon, politica)
        else:
            self._paso_directa(tick, mundo, buzon)

        if self._con_reservas(mundo):
            if self.posicion == inicio:
                self._ceder_paso(tick, mundo)
            self._reservar(tick, mundo)

    def _paso_directa(self, tick: int, mundo: Mundo, buzon: Buzon) -> None:
        """Línea base (v0.1): solo lee su buzón en EN_BASE y atiende LLENA."""
        if self.estado == EstadoCarro.EN_BASE:
            self._atender_llena(mundo, buzon)

        elif self.estado == EstadoCarro.YENDO_A_COSECHADORA:
            if self._avanzar(tick, mundo):
                self.estado = EstadoCarro.ESPERANDO_TRANSFERENCIA

        elif self.estado == EstadoCarro.ESPERANDO_TRANSFERENCIA:
            self._esperar_transferencia(mundo, buzon)

        elif self.estado == EstadoCarro.YENDO_A_BODEGA:
            if self._avanzar(tick, mundo):
                self._empezar_descarga(mundo)

        elif self.estado == EstadoCarro.DESCARGANDO:
            if self._descargar(mundo):
                self._ir_a(mundo.base_de(self.agent_id), EstadoCarro.REGRESANDO_A_BASE, mundo)

        elif self.estado == EstadoCarro.REGRESANDO_A_BASE:
            if self._avanzar(tick, mundo):
                self._llegar_a_base()

    def _paso_subasta(self, tick: int, mundo: Mundo, buzon: Buzon, politica: dict) -> None:
        """Contratista: lee todo su buzón (en cualquier estado) y luego actúa según su estado."""
        if self._leer_buzon_subasta(tick, mundo, buzon, politica):
            return  # acaba de terminar una transferencia: ese tick no se mueve

        if self.estado == EstadoCarro.EN_BASE:
            if self.servicios and self._listo_para_salir(mundo):
                self.estado = EstadoCarro.YENDO_A_COSECHADORA

        elif self.estado in (EstadoCarro.YENDO_A_COSECHADORA, EstadoCarro.ESPERANDO_TRANSFERENCIA,
                             EstadoCarro.RECIBIENDO_EN_MARCHA):
            self._acompanar(tick, mundo)

        elif self.estado == EstadoCarro.YENDO_A_BODEGA:
            if self._avanzar(tick, mundo):
                self._empezar_descarga(mundo)

        elif self.estado == EstadoCarro.DESCARGANDO:
            if self._descargar(mundo):
                self._despues_de_descargar(mundo, politica)

        elif self.estado == EstadoCarro.REGRESANDO_A_BASE:
            if self._avanzar(tick, mundo):
                self._llegar_a_base()

    # ------------------------------------------------------- modo directa

    def _atender_llena(self, mundo: Mundo, buzon: Buzon) -> None:
        """EN_BASE: toma el LLENA más antiguo (FIFO), elige la celda objetivo y calcula la ruta."""
        if self._esperando_recarga and not self._tanque_lleno():
            return  # recargando en la base; el LLENA sigue guardado
        mensaje = self._siguiente_llena(buzon)
        if mensaje is None:
            return

        cosechadora = (mensaje.payload["x"], mensaje.payload["y"])
        if not self._listo_para_salir(mundo, cosechadora, mensaje.payload.get("carga", self.capacidad)):
            self._llenas_guardadas.appendleft(mensaje)
            return

        objetivo = rutas.elegir_celda_objetivo(
            self.posicion,
            cosechadora,
            mundo.ancho,
            mundo.alto,
            bloqueadas=self._ocupadas_para_objetivo(mundo) | {mundo.bodega} | self._obstaculos(mundo)
            | self._bloqueadas(mundo),
            evitar=self._siguiente_del_camino(mundo, mensaje.emisor, cosechadora),
        )
        if objetivo is None:
            # Ninguna vecina alcanzable por ahora: el mensaje no se descarta, se reintenta.
            self._llenas_guardadas.appendleft(mensaje)
            return

        self.objetivo = objetivo
        self._ir_a(objetivo, EstadoCarro.YENDO_A_COSECHADORA, mundo)

    def _esperar_transferencia(self, mundo: Mundo, buzon: Buzon) -> None:
        """ESPERANDO_TRANSFERENCIA: espera inmóvil el TRANSFERENCIA_TERMINADA (no es un bloqueo)."""
        mensaje = buzon.leer(self.agent_id)
        while mensaje is not None and _tipo(mensaje) != TRANSFERENCIA_TERMINADA:
            if _tipo(mensaje) == LLENA:
                self._llenas_guardadas.append(mensaje)  # para después; nunca se descarta
            mensaje = buzon.leer(self.agent_id)
        if mensaje is None:
            return

        # La transferencia física ya la hizo el mundo; el carro solo registra la cantidad.
        self.cantidad_recibida = mensaje.payload["cantidad"]
        if self.cantidad_recibida != self.carga:
            registrador.warning(
                "%s: TRANSFERENCIA_TERMINADA dice %s, pero la carga es %s",
                self.agent_id, self.cantidad_recibida, self.carga,
            )

        self._ir_a(mundo.bodega, EstadoCarro.YENDO_A_BODEGA, mundo)

    def _siguiente_llena(self, buzon: Buzon) -> Mensaje | None:
        """Primero los LLENA guardados; si no hay, el siguiente de la fila (uno por tick)."""
        if self._llenas_guardadas:
            return self._llenas_guardadas.popleft()

        mensaje = buzon.leer(self.agent_id)
        if mensaje is not None and _tipo(mensaje) != LLENA:
            registrador.warning("%s: mensaje %s inesperado en EN_BASE", self.agent_id, _tipo(mensaje))
            return None
        return mensaje

    # ------------------------------------------------------ modo subasta

    def _leer_buzon_subasta(self, tick: int, mundo: Mundo, buzon: Buzon, politica: dict) -> bool:
        """Procesa todos los mensajes de la fila. Devuelve True si terminó una transferencia."""
        termino_transferencia = False
        mensaje = buzon.leer(self.agent_id)
        while mensaje is not None:
            tipo = _tipo(mensaje)
            servicio = mensaje.payload.get("servicio")

            if tipo == SOLICITUD_SERVICIO:
                self._responder_solicitud(tick, mundo, buzon, politica, mensaje)
            elif tipo == ACEPTACION:
                solicitud = self._solicitudes.pop(servicio, None)
                if solicitud is None:
                    registrador.warning("%s: ACEPTACION de %s sin propuesta", self.agent_id, servicio)
                else:
                    self.servicios.append(solicitud)
            elif tipo == RECHAZO_PROPUESTA:
                self._solicitudes.pop(servicio, None)
            elif tipo == TRANSFERENCIA_TERMINADA:
                self._terminar_servicio(mundo, politica, mensaje)
                termino_transferencia = True
            else:
                registrador.warning("%s: mensaje %s inesperado en modo subasta", self.agent_id, tipo)
            mensaje = buzon.leer(self.agent_id)
        return termino_transferencia

    def _responder_solicitud(
        self, tick: int, mundo: Mundo, buzon: Buzon, politica: dict, mensaje: Mensaje
    ) -> None:
        """SOLICITUD_SERVICIO (cfp) -> PROPUESTA (propose) o RECHAZO (refuse) (§7)."""
        payload = mensaje.payload
        servicio = payload["servicio"]
        solicitud = {
            "servicio": servicio,
            "cosechadora": mensaje.emisor,
            "x": payload["x"],
            "y": payload["y"],
            "carga": payload["carga"],
            "capacidad": payload.get("capacidad", payload["carga"]),
        }

        if solicitud["carga"] > self.capacidad:
            self._enviar(buzon, RECHAZO, mensaje.emisor, tick, {"servicio": servicio, "motivo": "sin_capacidad"})
            return

        estimacion = self._estimar_fila(mundo, politica, solicitud)
        if estimacion is None:
            self._enviar(buzon, RECHAZO, mensaje.emisor, tick, {"servicio": servicio, "motivo": "sin_ruta"})
            return
        costo, celdas, ticks_encendido = estimacion

        # Con el tanque lleno no se rechaza por combustible (igual que _listo_para_salir): si el viaje no
        # alcanza ni con el tanque lleno, rechazar siempre dejaría a la cosechadora llamando para siempre.
        if not self._alcanza(mundo, celdas, ticks_encendido) and not self._tanque_lleno():
            self._enviar(buzon, RECHAZO, mensaje.emisor, tick, {"servicio": servicio, "motivo": "combustible"})
            mundo.registrar_restriccion(
                self.agent_id, COMBUSTIBLE_RESERVA,
                f"rechaza {servicio}: no le alcanza el combustible sin bajar de la reserva",
            )
            return

        self._solicitudes[servicio] = solicitud
        self._enviar(buzon, PROPUESTA, mensaje.emisor, tick, {"servicio": servicio, "costo": costo})

    def _terminar_servicio(self, mundo: Mundo, politica: dict, mensaje: Mensaje) -> None:
        """TRANSFERENCIA_TERMINADA (inform): quita el servicio atendido y decide a dónde va."""
        servicio = mensaje.payload.get("servicio")
        for indice, pendiente in enumerate(self.servicios):
            if pendiente["servicio"] == servicio or (servicio is None and pendiente["cosechadora"] == mensaje.emisor):
                del self.servicios[indice]
                break
        else:
            registrador.warning("%s: TRANSFERENCIA_TERMINADA de %s que no tenía", self.agent_id, servicio)
        self.cantidad_recibida = mensaje.payload.get("cantidad")

        if politica["encadenar_servicios"] and self.servicios and self._le_cabe(self.servicios[0]):
            self.estado = EstadoCarro.YENDO_A_COSECHADORA
        else:
            self._ir_a(mundo.bodega, EstadoCarro.YENDO_A_BODEGA, mundo)

    def _acompanar(self, tick: int, mundo: Mundo) -> None:
        """Va hacia la posición ACTUAL de la cosechadora de su primer servicio (§6).

        Recalcula la celda objetivo en cada tick (una vecina libre que no sea la siguiente del
        camino de la cosechadora). Al quedar en ella pasa a ESPERANDO_TRANSFERENCIA; si la
        cosechadora se aleja, vuelve a YENDO_A_COSECHADORA. Mientras ella espera o transfiere y
        el carro ya es vecino, no se mueve (la transferencia exige que sigan vecinos).
        """
        servicio = self.servicios[0]
        cosechadora = servicio["cosechadora"]
        pos_cosechadora = mundo.posicion(cosechadora)

        if self._politica(mundo).get("descarga_en_marcha") and self._en_marcha(tick, mundo, cosechadora):
            return

        if (self.posicion in mundo.vecinos(pos_cosechadora)
                and mundo.estado_de(cosechadora) in ESPERANDO_CARRO):
            self.objetivo = self.posicion
            self.estado = EstadoCarro.ESPERANDO_TRANSFERENCIA
            return

        # Mientras la cosechadora se traslada (rodea un obstáculo o cambia de lote), el carro no se estaciona
        # en las celdas que ella necesita (mundo.paso_de): en un pasillo de una celda la dejaba encerrada para
        # siempre (ella no se llena y el carro solo se mueve después de la transferencia).
        paso = self._paso_de(mundo, cosechadora)
        objetivo = rutas.elegir_celda_objetivo(
            self.posicion,
            pos_cosechadora,
            mundo.ancho,
            mundo.alto,
            bloqueadas=self._ocupadas_para_objetivo(mundo) | {mundo.bodega} | self._obstaculos(mundo)
            | self._bloqueadas(mundo) | paso,
            evitar=self._siguiente_del_camino(mundo, cosechadora, pos_cosechadora),
        )
        if paso and getattr(mundo, "hileras", False):
            # con hileras, la cosechadora se traslada por pasillos de rastrojo de una celda (cabeceras): el carro
            # no la persigue mientras se mueve; solo libra su paso y espera a que vuelva a cosechar
            objetivo = None
        if objetivo is None and paso:
            # no hay dónde esperar junto a ella sin estorbar: se hace a un lado si estorba, o espera donde está
            self.estado = EstadoCarro.YENDO_A_COSECHADORA
            if self.posicion in paso:
                prohibidas = (self._ocupadas_para_objetivo(mundo) | {mundo.bodega} | self._obstaculos(mundo)
                              | self._bloqueadas(mundo))
                libres = sorted(v for v in mundo.vecinos(self.posicion) if v not in paso and v not in prohibidas)
                if not libres:
                    # pasillo de una celda (rastrojo entre cultivo en pie): no hay lado libre, así que avanza por
                    # el pasillo hasta la primera celda fuera del paso de la cosechadora
                    libres = self._fuera_del_paso(mundo, paso, prohibidas)
                if libres:
                    self.objetivo = self._destino = libres[0]
                    self._avanzar(tick, mundo)
                    return
            if getattr(mundo, "hileras", False):
                # espera quieto: suelta el plan viejo para no reservar una ruta que no va a tomar (esas reservas
                # fantasma hacían que la cosechadora pospusiera su traslado para siempre)
                self._plan = (None, [])
                self.objetivo = self._destino = self.posicion
            return
        if objetivo is None:
            # Ninguna vecina libre por ahora (otros agentes alrededor): espera cerca.
            self.estado = EstadoCarro.YENDO_A_COSECHADORA
            return

        self.objetivo = objetivo
        if self.posicion == objetivo:
            self.estado = EstadoCarro.ESPERANDO_TRANSFERENCIA
            return

        self.estado = EstadoCarro.YENDO_A_COSECHADORA
        self._destino = objetivo
        if self._avanzar(tick, mundo):
            self.estado = EstadoCarro.ESPERANDO_TRANSFERENCIA

    def _despues_de_descargar(self, mundo: Mundo, politica: dict) -> None:
        """atender_desde_bodega: con servicios en fila va directo; si no, regresa a su base."""
        if politica["atender_desde_bodega"] and self.servicios and self._listo_para_salir(mundo):
            self.estado = EstadoCarro.YENDO_A_COSECHADORA
        else:
            self._ir_a(mundo.base_de(self.agent_id), EstadoCarro.REGRESANDO_A_BASE, mundo)

    def _le_cabe(self, servicio: dict) -> bool:
        """¿Cabe lo que traerá esa cosechadora? Se usa su capacidad y no la carga anunciada:
        con despacho anticipado ella sigue cosechando hasta llenarse."""
        return self.capacidad - self.carga >= servicio["capacidad"]

    def _estimar_fila(
        self, mundo: Mundo, politica: dict, nueva: dict
    ) -> tuple[int, int, int] | None:
        """(costo, celdas, ticks_encendido) de atender toda su fila y luego `nueva` (§7).

        costo = ticks hasta quedar junto a la cosechadora de `nueva` (rutas.estimar_costo con
        ticks_ocupado = lo que le falta de su fila). celdas y ticks_encendido cubren además
        llevar todo a la bodega y volver a su base: es lo que pide la reserva de combustible.
        Las duraciones usan la fórmula determinista ceil(cantidad / tasa): llamar a
        mundo.duracion para estimar sortearía el extra aleatorio y cambiaría la secuencia.
        """
        config = mundo.config
        # con mapa: lo que el carro puede pisar ahora (sin fuera de campo ni cultivo en pie, R12 y R13)
        obstaculos = self._obstaculos(mundo) | self._bloqueadas(mundo)
        base, bodega = mundo.base_de(self.agent_id), mundo.bodega
        cache: dict[Celda, dict[Celda, int]] = {}

        def distancia(a: Celda, b: Celda) -> int:
            if a not in cache:
                cache[a] = rutas.distancias(a, mundo.ancho, mundo.alto, obstaculos)
            return cache[a].get(b, abs(a[0] - b[0]) + abs(a[1] - b[1]))

        def junto_a(a: Celda, cosechadora: Celda) -> tuple[int, Celda]:
            pasos = rutas.estimar_costo(a, 0, cosechadora, mundo.ancho, mundo.alto, obstaculos)
            if pasos is None:
                return distancia(a, cosechadora), cosechadora
            return pasos, cosechadora

        ticks = celdas = encendido = 0
        pos, carga = self.posicion, self.carga

        def a_la_bodega() -> None:
            nonlocal ticks, celdas, encendido, pos, carga
            pasos = distancia(pos, bodega)
            descarga = duracion_descarga(carga, self._tasa_descarga(mundo))
            ticks += pasos + descarga
            celdas += pasos
            encendido += descarga
            pos, carga = bodega, 0
            if not politica["atender_desde_bodega"]:
                ticks += distancia(bodega, base)
                celdas += distancia(bodega, base)
                pos = base

        # Lo que le falta de lo que está haciendo ahora.
        if self.estado == EstadoCarro.YENDO_A_BODEGA:
            a_la_bodega()
        elif self.estado == EstadoCarro.DESCARGANDO:
            ticks += self._ticks_restantes + 1
            encendido += self._ticks_restantes + 1
            pos, carga = bodega, 0
            if not politica["atender_desde_bodega"]:
                ticks += distancia(bodega, base)
                celdas += distancia(bodega, base)
                pos = base
        elif self.estado == EstadoCarro.REGRESANDO_A_BASE:
            ticks += distancia(pos, base)
            celdas += distancia(pos, base)
            pos = base

        # Su fila de servicios, en orden, y al final la nueva.
        fila = [*self.servicios, nueva]
        for indice, servicio in enumerate(fila):
            if indice > 0:
                encadena = (politica["encadenar_servicios"]
                            and self.capacidad - carga >= servicio["capacidad"])
                if not encadena:
                    a_la_bodega()
            cosechadora = (servicio["x"], servicio["y"])
            if servicio is nueva:
                costo = rutas.estimar_costo(pos, ticks, cosechadora, mundo.ancho, mundo.alto, obstaculos)
                if costo is None:
                    return None
            pasos, pos = junto_a(pos, cosechadora)
            transferencia = duracion_descarga(servicio["capacidad"], config.tasa_transferencia)
            ticks += pasos + transferencia
            celdas += pasos
            encendido += transferencia
            carga = min(self.capacidad, carga + servicio["capacidad"])

        # Para el combustible: llevar la última carga a la bodega y volver a la base.
        pasos = distancia(pos, bodega)
        celdas += pasos + distancia(bodega, base)
        encendido += duracion_descarga(carga, self._tasa_descarga(mundo))
        return costo, celdas, encendido

    # ---------------------------------------------------------- combustible

    def _alcanza(self, mundo: Mundo, celdas: int, ticks_encendido: int) -> bool:
        """¿Puede gastar eso sin bajar de reserva × tanque (§9)? Sin tanque, siempre."""
        if self.tanque is None or self.combustible is None or not hasattr(mundo, "combustible_para"):
            return True
        litros = mundo.combustible_para(self.agent_id, celdas, ticks_encendido)
        return self.combustible - litros >= self._reserva(mundo) * self.tanque

    def _listo_para_salir(self, mundo: Mundo, cosechadora: Celda | None = None, carga: int | None = None) -> bool:
        """Antes de salir a un servicio: si no le alcanza el combustible para ir, atender y volver,
        se queda (o regresa) a recargar en su base. Con el tanque lleno sale de todos modos."""
        if self.tanque is None or self.combustible is None or not hasattr(mundo, "combustible_para"):
            return True
        if cosechadora is None:
            servicio = self.servicios[0]
            cosechadora, carga = (servicio["x"], servicio["y"]), servicio["capacidad"]
        base, bodega = mundo.base_de(self.agent_id), mundo.bodega
        dist = rutas.distancias(cosechadora, mundo.ancho, mundo.alto, self._obstaculos(mundo) | self._bloqueadas(mundo))

        def d(a: Celda, b: Celda) -> int:
            return abs(a[0] - b[0]) + abs(a[1] - b[1])

        celdas = (dist.get(self.posicion, d(self.posicion, cosechadora))
                  + dist.get(bodega, d(cosechadora, bodega)) + d(bodega, base))
        encendido = (duracion_descarga(carga, mundo.config.tasa_transferencia)
                     + duracion_descarga(self.carga + carga, self._tasa_descarga(mundo)))
        if self._alcanza(mundo, celdas, encendido) or self._tanque_lleno():
            self._esperando_recarga = False
            return True

        if not self._esperando_recarga:
            mundo.registrar_restriccion(
                self.agent_id, COMBUSTIBLE_RESERVA,
                f"va a recargar antes de salir: {self.combustible:.2f} L no alcanzan",
            )
            self._esperando_recarga = True
        # En la base espera la recarga (la hace el mundo); desde la bodega,
        # _despues_de_descargar lo manda primero a su base.
        return False

    def _tanque_lleno(self) -> bool:
        return self.tanque is None or self.combustible is None or self.combustible >= self.tanque

    # --------------------------------------------------- movimiento y estados

    def _ir_a(self, destino: Celda, estado: EstadoCarro, mundo: Mundo) -> None:
        self._fijar_destino(destino, mundo)
        self.estado = estado

    def _llegar_a_base(self) -> None:
        self._destino = None
        self.objetivo = None
        self.estado = EstadoCarro.EN_BASE

    def _empezar_descarga(self, mundo: Mundo) -> None:
        """Llegó a la bodega: calcula la duración al entrar al estado (§4.3)."""
        duracion = self._duracion_real(self.carga, self._tasa_descarga(mundo), mundo)
        # El tick de entrada ya cuenta como el primero de los `duracion` snapshots.
        self._ticks_restantes = duracion - 1
        self.estado = EstadoCarro.DESCARGANDO

    def _descargar(self, mundo: Mundo) -> bool:
        """DESCARGANDO: decrementa; al agotarse, el mundo deposita (carga = 0, evento DEPOSITO).
        Devuelve True el tick en que depositó."""
        if self._ticks_restantes > 0:
            self._ticks_restantes -= 1
            return False
        mundo.depositar(self.agent_id)
        return True

    @staticmethod
    def _duracion_real(cantidad: int, tasa: int, mundo: Mundo) -> int:
        """mundo.duracion (con el extra aleatorio, §8) si existe; si no, la fórmula de v0.1."""
        duracion = getattr(mundo, "duracion", None)
        return duracion(cantidad, tasa) if duracion is not None else duracion_descarga(cantidad, tasa)

    def _fijar_destino(self, destino: Celda, mundo: Mundo) -> None:
        """Calcula la ruta BFS hacia `destino` tratando a los otros agentes como bloqueados."""
        self._destino = destino
        bloqueadas = mundo.ocupadas(self.agent_id) | self._bloqueadas(mundo)
        # Si ahora no hay ruta (destino ocupado), se queda vacía y siguiente_paso la recalcula.
        self.ruta = mundo.ruta_bfs(self.posicion, destino, bloqueadas) or []

    def _avanzar(self, tick: int, mundo: Mundo) -> bool:
        """Un paso hacia el destino. Devuelve True si llegó."""
        if self.posicion == self._destino:
            return True
        if self._con_reservas(mundo):
            return self._avanzar_reservando(tick, mundo)

        # Un solo carro en modo directa: la regla de la primera entrega (§4.2), sin cambios.
        paso, self.ruta = rutas.siguiente_paso(
            self.posicion,
            self.ruta,
            self._destino,
            mundo.ancho,
            mundo.alto,
            mundo.ocupadas(self.agent_id),
            self._bloqueadas(mundo),
        )
        if paso is None:
            # Quería moverse y no pudo porque otro agente le tapa el paso.
            mundo.registrar_bloqueo(self.agent_id)
            return False

        self._mover_a(paso)
        return self.posicion == self._destino

    def _avanzar_reservando(self, tick: int, mundo: Mundo) -> bool:
        """Un paso con rutas en el tiempo (§5); si le está cediendo el paso a otro carro (_ceder_de_frente), el paso
        va hacia su refugio y no cuenta como llegada. Devuelve True si llegó a su destino."""
        refugio = self._refugio_vigente(mundo)
        if refugio is None:
            return self._avanzar_reservando_a(tick, mundo)
        if self.posicion == refugio:
            self._plan = (refugio, [])  # ya está en el refugio: espera ahí, sin plan
            return False
        destino, self._destino = self._destino, refugio
        try:
            self._avanzar_reservando_a(tick, mundo)
        finally:
            self._destino = destino
        return False

    def _avanzar_reservando_a(self, tick: int, mundo: Mundo) -> bool:
        """Un paso con rutas en el tiempo (§5). Devuelve True si llegó.

        Compromiso con el plan: si lo que reservó el tick anterior sigue siendo válido con las
        reservas actuales de los demás, lo cumple; solo lo cambia por una ruta que llegue
        estrictamente antes. Replanear sin compromiso deja que un agente posponga para siempre
        un movimiento que otro está esperando (el BFS prefiere esperar primero, y cada tick
        vuelve a «esperar un tick más»). Una espera planeada no es bloqueo; BLOQUEO solo si no
        hay ninguna ruta en el tiempo aunque sin otros agentes sí la habría.
        """
        bloqueadas = self._bloqueadas(mundo) | self._obstaculos(mundo)
        reservas = self._reservas_de_otros(tick, mundo)
        ruta = self._planear(tick - 1, mundo, bloqueadas, reservas)
        vigente = self._plan_vigente(tick, mundo, bloqueadas, reservas)
        # Con hileras, si ya giró 90° en su celda para salir hacia un lado, sale hacia ese lado: cambiar de plan ahí
        # era girar otros 90° en el sitio, una media vuelta sin curva
        girado = getattr(mundo, "hileras", False) and self.orientacion != getattr(self, "_rumbo_llegada", self.orientacion)
        if vigente is not None and (ruta is None or ruta[-1][1] >= vigente[-1][1] or girado):
            ruta = vigente
        espacial = rutas.bfs(self.posicion, self._destino, mundo.ancho, mundo.alto, bloqueadas)
        if ruta is None:
            if espacial is not None:
                mundo.registrar_bloqueo(self.agent_id)
                self._pedir_paso(mundo, bloqueadas, reservas)
                self._ceder_de_frente(mundo, bloqueadas, espacial)
            return False
        if (espacial is not None and len(ruta) > len(espacial)
                and ruta[-1][1] > tick + _horizonte(mundo)):
            # Solo llega después del horizonte: alguien le tapa el paso todo ese tiempo. Si es
            # un carro en viaje que está justo en su camino, le pide que se haga a un lado.
            self._pedir_paso(mundo, bloqueadas, reservas)
            self._ceder_de_frente(mundo, bloqueadas, espacial)

        self._registrar_desvio(tick, mundo, bloqueadas, reservas)
        celda, _ = ruta[0]
        self._guardar_plan(ruta[1:])
        if getattr(mundo, "hileras", False):
            antes = self.orientacion
            self.orientacion, self._giro = rutas.progreso_de_giro(
                self.posicion, self.orientacion, ruta, *mundo.costos_de_giro(carro=True), getattr(self, "_giro", None))
            rutas.anunciar_media_vuelta(self, antes, mundo, carro=True)
        if celda != self.posicion:
            self._mover_a(celda)
        return self.posicion == self._destino

    def _ceder_de_frente(self, mundo: Mundo, bloqueadas: set[Celda], espacial: list[Celda]) -> None:
        """G realista (F2): dos carros de frente en un pasillo de una celda (rastrojo entre cultivo en pie, o el
        camino del campo generado) no se pueden rebasar, y con k ticks por celda el desalojo de una celda a la vez
        no alcanza: el reclamado retrocede una celda y al tick siguiente vuelve a entrar. Cede el que va a la celda
        donde está el otro (un carro cargado que espera entrar a la bodega mientras otro trata de salir); si no, el
        vacío; si los dos van igual, el de id mayor. El que cede se va a la celda más cercana que no esté en la ruta
        del otro y lo espera ahí (_refugio_vigente decide cuándo ya pasó). Sin `real` no hace nada."""
        if not getattr(getattr(mundo, "config", None), "real", None) or self._refugio is not None or not espacial:
            return
        frente = espacial[0]
        otro_id = next((a for a, (pos, estado) in self._otros_agentes(mundo).items()
                        if pos == frente and a.startswith("carro_") and estado in VIAJANDO), None)
        otro = getattr(mundo, "_agentes", {}).get(otro_id)
        if otro is None or otro._destino is None:
            return
        suyo = rutas.bfs(otro.posicion, otro._destino, mundo.ancho, mundo.alto,
                         otro._bloqueadas(mundo) | otro._obstaculos(mundo))
        if not suyo or suyo[0] != self.posicion:
            return  # no van de frente: el otro no necesita pasar por aquí
        if self._destino == otro.posicion:
            pass  # va a donde está el otro (la bodega con un carro adentro): no llega hasta que salga, así que cede
        elif otro._destino == self.posicion:
            return  # al revés: cede el otro
        elif (self.carga > 0) != (otro.carga > 0):
            if self.carga > 0:
                return  # cede el vacío
        elif self.agent_id < otro_id:
            return
        prohibidas = set(suyo) | {otro.posicion, mundo.bodega} | mundo.ocupadas(self.agent_id)
        distancia = rutas.distancias(self.posicion, mundo.ancho, mundo.alto, bloqueadas | {otro.posicion})
        candidatas = [(d, celda) for celda, d in distancia.items() if celda not in prohibidas]
        if candidatas:
            self._refugio = (otro_id, min(candidatas)[1], self._tick_actual)

    def _refugio_vigente(self, mundo: Mundo) -> Celda | None:
        """La celda donde espera mientras le cede el paso a otro carro, o None si ya no hace falta: el otro dejó de
        viajar, o ya se cruzaron (él no está en su camino y él no pasa por aquí). Tope de 1000 ticks por si acaso."""
        if self._refugio is None:
            return None
        otro_id, celda, desde = self._refugio
        otro = getattr(mundo, "_agentes", {}).get(otro_id)
        if (otro is None or otro._destino is None or mundo.estado_de(otro_id) not in VIAJANDO
                or self._tick_actual - desde > 1000 or self._destino is None):
            self._refugio = None
            return None
        mio = rutas.bfs(self.posicion, self._destino, mundo.ancho, mundo.alto,
                        self._bloqueadas(mundo) | self._obstaculos(mundo))
        suyo = rutas.bfs(otro.posicion, otro._destino, mundo.ancho, mundo.alto,
                         otro._bloqueadas(mundo) | otro._obstaculos(mundo))
        if (mio is None or otro.posicion not in mio) and (suyo is None or self.posicion not in suyo):
            self._refugio = None
            return None
        return celda

    def _guardar_plan(self, plan: list[rutas.PasoEnTiempo]) -> None:
        """Lo que queda de la ruta: se reserva en este tick y se intenta cumplir en el siguiente."""
        self._plan_restante = plan
        self._plan = (self._destino, plan)

    def _plan_vigente(
        self, tick: int, mundo: Mundo, bloqueadas: set[Celda], reservas: rutas.Reservas
    ) -> list[rutas.PasoEnTiempo] | None:
        """El plan del tick anterior si sigue siendo válido: mismo destino, empieza en este tick
        y, dentro del horizonte, no pisa reservas de otros, no se intercambia y puede quedarse en
        el destino. None si ya no sirve."""
        destino, plan = self._plan
        if destino != self._destino or not plan or plan[0][1] != tick or plan[-1][0] != destino:
            return None
        limite = tick + _horizonte(mundo)
        anterior = (self.posicion, tick - 1)
        for celda, t in plan:
            c0, t0 = anterior
            if celda in bloqueadas or (celda != c0 and celda not in mundo.vecinos(c0)):
                return None
            if t <= limite:
                if (celda, t) in reservas:
                    return None
                otro = reservas.get((celda, t0))
                if celda != c0 and otro is not None and reservas.get((c0, t)) == otro:
                    return None
            anterior = (celda, t)
        celda_final, t_final = plan[-1]
        permanencia = self._permanencia(mundo)
        hasta = limite if permanencia is None or t_final > limite else t_final + permanencia
        if any((celda_final, t) in reservas for t in range(t_final + 1, hasta + 1)):
            return None
        return plan

    def _planear(
        self, desde_tick: int, mundo: Mundo, bloqueadas: set[Celda], reservas: rutas.Reservas
    ) -> list[rutas.PasoEnTiempo] | None:
        """bfs_tiempo desde (posicion, desde_tick) hasta el destino.

        Horizonte + 1 para revisar hasta desde_tick + 1 + HORIZONTE, lo mismo que se reserva.
        """
        planear = getattr(mundo, "planear_con_rumbo", None)
        if callable(planear):  # con hileras, A* con rumbo; sin hileras, el BFS de siempre
            costo_paso, paso_minimo = self._costo_de_paso(mundo)
            return planear(self.posicion, self.orientacion, self._destino, desde_tick, bloqueadas, reservas,
                           _horizonte(mundo) + 1, self._permanencia(mundo), carro=True,
                           ticks_por_paso=self._k(mundo), ya_esperado=max(0, desde_tick - getattr(self, "_llegada_tick", 0)),
                           costo_paso=costo_paso, paso_minimo=paso_minimo)
        return rutas.bfs_tiempo(
            self.posicion, self._destino, desde_tick, mundo.ancho, mundo.alto,
            bloqueadas, reservas, _horizonte(mundo) + 1, self._permanencia(mundo),
        )

    def _k(self, mundo: Mundo) -> int:
        """G realista (R2): ticks por celda (cargado si lleva grano, vacío si no); 1 sin `real`."""
        ticks = getattr(mundo, "ticks_por_celda", None)
        return ticks(self.agent_id, "cargado" if self.carga > 0 else "vacio") if callable(ticks) else 1

    def _costo_de_paso(self, mundo: Mundo):
        """(costo_paso, paso_minimo) del A* según el suelo (mundo.costo_de_paso); (None, None) si no aplica."""
        costo = getattr(mundo, "costo_de_paso", None)
        return costo(self.agent_id, "cargado" if self.carga > 0 else "vacio") if callable(costo) else (None, None)

    def _k_hacia(self, mundo: Mundo, hacia: Celda) -> int:
        """Ticks de avanzar a la vecina `hacia` según el suelo (mundo.ticks_de_paso); sin eso, `_k`."""
        ticks = getattr(mundo, "ticks_de_paso", None)
        if not callable(ticks):
            return self._k(mundo)
        return ticks(self.agent_id, "cargado" if self.carga > 0 else "vacio", self.posicion, hacia)

    def _permanencia(self, mundo: Mundo) -> int | None:
        """Cuánto se queda en el destino: en la bodega, lo que dura la descarga (después se va,
        y otro carro puede planear entrar); en los demás destinos, todo el horizonte."""
        if self.estado == EstadoCarro.YENDO_A_BODEGA and self._destino == mundo.bodega:
            return duracion_descarga(self.carga, self._tasa_descarga(mundo))
        return None

    def _reservas_de_otros(self, tick: int, mundo: Mundo) -> rutas.Reservas:
        """Reservas de los demás, completadas con lo que el carro percibe:

        - las celdas que ocupan ahora (regla R3 conservadora: el primer paso nunca entra a una
          celda ocupada, aunque ese agente no haya reservado);
        - un agente quieto (en su base, esperando o transfiriendo) se queda en su última celda
          reservada todo el horizonte. Sin esto, quien actúa antes en el tick puede planear pasar
          por la celda de un carro estacionado justo en el borde del horizonte y, tick tras tick,
          ir recortando su reserva hasta quedar esperando a que «se quite» alguien que nunca se
          va. A los que se mueven no se les extiende: cuentan solo sus reservas.
        """
        reservas = dict(mundo.reservas(excepto=self.agent_id))
        for celda in sorted(mundo.ocupadas(self.agent_id)):
            reservas.setdefault((celda, tick), "ocupada")

        limite = tick + _horizonte(mundo) + 1
        por_agente: dict[str, dict[int, Celda]] = {}
        for (celda, t), agente in reservas.items():
            por_agente.setdefault(agente, {})[t] = celda
        real = getattr(getattr(mundo, "config", None), "real", None)
        for agente, (posicion, estado) in self._otros_agentes(mundo).items():
            if estado not in QUIETOS and not (real and self._trabado(agente, estado, por_agente, tick)):
                continue
            suyas = por_agente.get(agente, {})
            celda = posicion
            for t in range(tick, limite + 1):
                celda = suyas.get(t, celda)
                reservas.setdefault((celda, t), agente)
        return reservas

    @staticmethod
    def _trabado(agente: str, estado: str, por_agente: dict[str, dict[int, Celda]], tick: int) -> bool:
        """G realista (F2): un carro en viaje sin reservas después de `tick` no encontró ruta y sigue en su celda.

        Con k ticks por celda no puede salir en un tick, pero quien actúa antes lo veía ocupado solo este tick,
        planeaba entrar a su celda en el siguiente y la reservaba; entonces él tampoco podía quedarse para salir y
        los dos se esperaban para siempre (100 ha con 2+2: un carro en la bodega y otro en su única entrada).
        Tratado como quieto, el otro ve la celda ocupada todo el horizonte, le pide paso (_pedir_paso) y este se
        hace a un lado (_ceder_paso)."""
        return (agente.startswith("carro_") and estado in VIAJANDO
                and max(por_agente.get(agente, {}), default=tick) <= tick)

    def _otros_agentes(self, mundo: Mundo) -> dict[str, tuple[Celda, str]]:
        """{agent_id: (posicion, estado)} de los demás agentes (ids del §3 de la especificación)."""
        config = getattr(mundo, "config", None)
        ids = [f"carro_{i}" for i in range(1, getattr(config, "num_carros", 1) + 1)]
        ids += [f"cosechadora_{j}" for j in range(1, getattr(config, "num_cosechadoras", 1) + 1)]
        otros = {}
        for agente in ids:
            if agente == self.agent_id:
                continue
            try:
                otros[agente] = (mundo.posicion(agente), mundo.estado_de(agente))
            except KeyError:
                continue  # ese agente no existe en este mundo
        return otros

    def _pedir_paso(self, mundo: Mundo, bloqueadas: set[Celda], reservas: rutas.Reservas) -> None:
        """Le tapan el paso (sin ruta, o solo después del horizonte): reclama la siguiente celda
        del camino más corto si ahí está parado un carro EN VIAJE. A las cosechadoras y a los
        carros quietos o descargando nunca se les pide (su lugar es parte de su trabajo).

        _reservar reserva esa celda desde este tick, así que el carro que está ahí no puede
        quedarse (bfs_tiempo no espera en una celda reservada por otro, y _ceder_paso lo hace a un
        lado si no está planeando). Así se deshacen los «abrazos» de dos carros que se esperan
        mutuamente (la bodega con una sola salida, la entrada de un pasillo). Si los dos se
        reclaman al mismo tiempo, gana el de id menor.
        """
        otros = self._otros_agentes(mundo)
        salida = rutas.bfs(self.posicion, self._destino, mundo.ancho, mundo.alto,
                           bloqueadas | self._celdas_fijas(mundo))
        if not salida:
            return
        en_viaje = {pos: a for a, (pos, estado) in otros.items() if a.startswith("carro_") and estado in VIAJANDO}
        # El primer carro en viaje parado en el camino, aunque no esté pegado.
        celda = next((c for c in salida if c in en_viaje), None)
        if celda is None:
            return  # nadie parado en el camino: espera por reservas, no por alguien que estorba
        estorbo = en_viaje[celda]
        if estorbo < self.agent_id and any(
                reservas.get((c, self._tick_actual)) == estorbo for c in (self.posicion, *salida)):
            return  # el otro ya me pidió paso a mí y tiene prioridad
        self._desalojo = celda

    def _ocupadas_para_objetivo(self, mundo: Mundo) -> set[Celda]:
        """Qué celdas descarta al elegir dónde estacionarse. Con un solo carro en modo directa,
        todas las ocupadas (v0.1). Con rutas en el tiempo, solo las de quienes no se van a mover:
        de los carros en viaje se encarga bfs_tiempo; descartarlos podía dejarlo sin objetivo
        justo cuando el que estorba necesita que él avance."""
        if self._con_reservas(mundo):
            return self._celdas_fijas(mundo)
        return mundo.ocupadas(self.agent_id)

    def _celdas_fijas(self, mundo: Mundo) -> set[Celda]:
        """Celdas de los agentes que no se van a mover para dejar pasar: cosechadoras y carros
        quietos o descargando. Los carros en viaje no cuentan (se mueven, o ceden el paso)."""
        return {pos for agente, (pos, estado) in self._otros_agentes(mundo).items()
                if not agente.startswith("carro_") or estado not in VIAJANDO}

    def _ceder_paso(self, tick: int, mundo: Mundo) -> None:
        """Si otro carro reclamó la celda donde este quedó parado (ver _pedir_paso), se hace a un
        lado: a la primera vecina (N, E, S, O) libre ahora y, de preferencia, también el tick que
        sigue. Solo en viaje: quieto o descargando, su lugar es parte de su trabajo."""
        if self.estado.value not in VIAJANDO:
            return
        de_otros = mundo.reservas(excepto=self.agent_id)
        reclamante = de_otros.get((self.posicion, tick))
        if reclamante is None or not reclamante.startswith("carro_"):
            return
        if self._desalojo is not None and reclamante > self.agent_id:
            return  # yo también pedí paso y tengo prioridad
        ocupadas = mundo.ocupadas(self.agent_id)
        bloqueadas = self._bloqueadas(mundo) | self._obstaculos(mundo)
        libres = [c for c in mundo.vecinos(self.posicion)
                  if c not in ocupadas and c not in bloqueadas and (c, tick) not in de_otros]
        if not libres:
            return
        horizonte = range(tick, tick + _horizonte(mundo) + 2)
        # Primero una vecina que nadie usa en todo el horizonte (un hueco a un lado del camino),
        # luego una libre también el tick siguiente; en empate, el orden N, E, S, O.
        mejor = min(libres, key=lambda c: (any((c, t) in de_otros for t in horizonte),
                                           (c, tick + 1) in de_otros))
        if tick - getattr(self, "_llegada_tick", 0) < self._k_hacia(mundo, mejor):
            # G realista (R2): todavía no termina de cruzar hacia esa vecina (según su suelo); se hace a un lado
            # en un tick siguiente
            return
        self._mover_a(mejor)
        self._guardar_plan([])

    def _registrar_desvio(self, tick: int, mundo: Mundo, bloqueadas: set[Celda], reservas: rutas.Reservas) -> None:
        """RESTRICCION (§10) si la ruta rodeó un obstáculo o esquivó a otro agente; una vez por
        regla en cada tramo (un tramo = mismo estado y mismo servicio o destino)."""
        servicio = self.servicios[0]["servicio"] if (
            self.estado == EstadoCarro.YENDO_A_COSECHADORA and self.servicios) else self._destino
        tramo = (self.estado, servicio)
        if tramo != self._tramo:
            self._tramo, self._restricciones_del_tramo = tramo, set()

        reglas = rutas.clasificar_desvio(
            self.posicion, self._destino, tick - 1, mundo.ancho, mundo.alto,
            # con `real` el horizonte de las rutas es de 50 ticks; para solo etiquetar el desvío basta el clásico
            # (10, ~15 s), que cuesta 5 veces menos (era el 68 % del tiempo de una corrida de G real)
            bloqueadas, self._obstaculos(mundo), reservas, min(_horizonte(mundo), rutas.HORIZONTE) + 1,
            self._permanencia(mundo),
        )
        # R13: la ruta se alarga por rodear el cultivo en pie (docs/especificacion_terreno.md §7)
        if getattr(mundo, "respetar_cultivo", False) and self._destino is not None:
            con_cultivo = rutas.bfs(self.posicion, self._destino, mundo.ancho, mundo.alto, bloqueadas)
            manhattan = abs(self.posicion[0] - self._destino[0]) + abs(self.posicion[1] - self._destino[1])
            # si ya es la más corta posible, rodear el cultivo no la alargó (F2: evita el segundo BFS)
            if con_cultivo is not None and len(con_cultivo) > manhattan:
                sin_cultivo = rutas.bfs(self.posicion, self._destino, mundo.ancho, mundo.alto,
                                        bloqueadas - mundo.cultivo_en_pie())
                if sin_cultivo is not None and len(con_cultivo) > len(sin_cultivo):
                    reglas = list(reglas) + [R13_CULTIVO_EN_PIE]
        for regla in reglas:
            if regla not in self._restricciones_del_tramo:
                self._restricciones_del_tramo.add(regla)
                mundo.registrar_restriccion(
                    self.agent_id, regla, f"desvío de {self.posicion} a {self._destino}"
                )

    def _reservar(self, tick: int, mundo: Mundo) -> None:
        """_reservar_a, con el refugio como destino mientras le cede el paso a otro carro (_ceder_de_frente)."""
        if self._refugio is None:
            return self._reservar_a(tick, mundo)
        destino, self._destino = self._destino, self._refugio[1]
        try:
            self._reservar_a(tick, mundo)
        finally:
            self._destino = destino

    def _reservar_a(self, tick: int, mundo: Mundo) -> None:
        """Reserva lo que queda de su ruta (o su celda, si está quieto) hasta tick + HORIZONTE.

        - Si acaba de pasar de un estado quieto a uno de viaje sin moverse (por ejemplo, terminó
          de descargar), planea ya la ruta desde (posicion, tick) y la reserva.
        - DESCARGANDO reserva la bodega solo hasta el tick en que deposita (ya sabe cuándo se va),
          y al ir a la bodega la reserva solo lo que dura la descarga (_permanencia).
        - Se corta antes de cualquier (celda, t) que ya tenga otro agente.
        """
        viajando = self.estado in (
            EstadoCarro.YENDO_A_COSECHADORA, EstadoCarro.YENDO_A_BODEGA, EstadoCarro.REGRESANDO_A_BASE,
        )
        if (not self._plan_restante and viajando
                and self._destino is not None and self.posicion != self._destino):
            bloqueadas = self._bloqueadas(mundo) | self._obstaculos(mundo)
            reservas = dict(mundo.reservas(excepto=self.agent_id))
            self._guardar_plan(self._planear(tick, mundo, bloqueadas, reservas) or [])

        if self._desalojo is not None:
            # Encerrado: su celda ahora y la de salida desde ya (ver _pedir_paso). Esta reserva sí
            # puede pisar la de quien espera en la salida: es justo lo que lo obliga a moverse.
            salida, self._desalojo = self._desalojo, None
            pasos = [(self.posicion, tick)] + [(salida, t) for t in range(tick, tick + 3)]
            if getattr(getattr(mundo, "config", None), "real", None) and salida in mundo.vecinos(self.posicion):
                # G realista (F2): si el carro reclamado ya tenía su celda reservada, la reserva de salida no
                # quedaba (gana quien reservó primero) y él no se hacía a un lado: en un pasillo de una celda entre
                # cultivo en pie, dos carros de frente se esperaban para siempre (200 ha con 2+2). Solo si el
                # reclamado está pegado: forzar la celda de uno lejano lo dejaba sin ruta y sin dónde hacerse a un lado.
                mundo.reservar(self.agent_id, pasos, forzar=frozenset(pasos[1:]))
            else:
                mundo.reservar(self.agent_id, pasos)
            return

        # Un tick más de lo que revisa al planear (tick + HORIZONTE): quien actúa antes en el tick
        # siguiente planea hasta ese tick + 1, y no debe encontrar un hueco al final de esta
        # reserva (si no, puede reservar el destino justo cuando este carro todavía lo usa).
        permanencia = self._permanencia(mundo) if self._plan_restante else None
        pasos = rutas.reservas_de_ruta(
            self.posicion, self._plan_restante, tick, _horizonte(mundo) + 1, permanencia
        )
        if self.estado == EstadoCarro.DESCARGANDO:
            pasos = self._reservas_de_descarga(tick, mundo) or pasos

        de_otros = mundo.reservas(excepto=self.agent_id)
        propias = []
        for paso in pasos:
            if paso in de_otros:
                break
            propias.append(paso)
        if propias:
            mundo.reservar(self.agent_id, propias)

    def _reservas_de_descarga(self, tick: int, mundo: Mundo) -> list[rutas.PasoEnTiempo] | None:
        """DESCARGANDO: la bodega hasta el tick del depósito y, desde ahí, su salida hacia la base.

        Así los demás saben cuándo y por dónde se va, y no planean entrar a la bodega si él no
        tiene por dónde salir (la bodega puede quedar con una sola salida si hay un carro
        estacionado en (1, 0)). Sin salida posible devuelve None: reserva la bodega todo el
        horizonte. La ruta real la vuelve a planear al terminar de descargar.
        """
        deposito = tick + self._ticks_restantes + 1  # ese tick todavía sigue en la bodega
        limite = tick + _horizonte(mundo) + 1
        estancia = [(self.posicion, t) for t in range(tick, min(deposito, limite) + 1)]
        if deposito >= limite:
            return estancia
        bloqueadas = self._bloqueadas(mundo) | self._obstaculos(mundo)
        salida = rutas.bfs_tiempo(
            self.posicion, mundo.base_de(self.agent_id), deposito, mundo.ancho, mundo.alto,
            bloqueadas, self._reservas_de_otros(tick, mundo), limite - deposito,
        )
        if salida is None:
            return None
        return estancia + [(celda, t) for celda, t in salida if t <= limite]

    def _mover_a(self, celda: Celda) -> None:
        delta = (celda[0] - self.posicion[0], celda[1] - self.posicion[1])
        if delta not in ORIENTACION:
            raise ValueError(f"{self.agent_id}: movimiento no válido de {self.posicion} a {celda}")
        self.orientacion = ORIENTACION[delta]
        self.posicion = celda
        self._rumbo_llegada = self.orientacion  # para no voltearse en su celda con dos giros de 90° seguidos
        self._volteo = None

    # ---------------------------------------------------------- auxiliares

    @staticmethod
    def _politica(mundo: Mundo) -> dict:
        politica = dict(POLITICA_POR_DEFECTO)
        politica.update(getattr(getattr(mundo, "config", None), "politica", None) or {})
        return politica

    def _con_reservas(self, mundo: Mundo) -> bool:
        """Rutas en el tiempo con subasta o con varios carros; con uno solo en directa, v0.1 (§5.6)."""
        config = getattr(mundo, "config", None)
        return (self._politica(mundo)["asignacion"] == "subasta"
                or getattr(config, "num_carros", 1) > 1)

    def _bloqueadas(self, mundo: Mundo) -> set[Celda]:
        """Lo que el carro no puede pisar ahora: con mapa, las fijas más el cultivo en pie (R12, R13); si el
        mundo no lo sabe (dobles de prueba), las fijas de siempre."""
        para = getattr(mundo, "bloqueadas_para", None)
        return para(self.agent_id) if callable(para) else mundo.bloqueadas_fijas(self.agent_id)

    @staticmethod
    def _obstaculos(mundo: Mundo) -> set[Celda]:
        return {tuple(celda) for celda in getattr(mundo, "obstaculos", ())}

    def _reserva(self, mundo: Mundo) -> float:
        combustible = getattr(getattr(mundo, "config", None), "combustible", None) or {}
        return combustible.get("reserva", RESERVA_POR_DEFECTO)

    def _en_marcha(self, tick: int, mundo: Mundo, cosechadora: str) -> bool:
        """H6, descarga en marcha (como Machine Sync o Raven Cart Automation). Devuelve True si ya decidió qué hacer
        este tick; False = el comportamiento de siempre (transferencia detenida).

        - El carro busca una «cita»: una celda de rastrojo o camino junto a lo que ella va a cosechar de corrido (en
          una pasada o en la cabecera), a un lado o en diagonal pero nunca delante ni detrás de su paso, desde la
          que pueda acompañarla al menos TRAMO_MINIMO_EN_MARCHA celdas y a la que llegue antes que ella. Ahí la
          espera apuntando como ella.
        - Cuando ella pasa junto a la cita, el carro queda RECIBIENDO_EN_MARCHA con ese desfase y copia cada paso
          que ella da: así la acompaña en línea recta, en las esquinas y en la escalera de un borde en diagonal.
          Cada tick ella le pasa grano. Si el carro pierde el paso (la celda que le toca está en pie, ocupada o ella
          da la vuelta), vuelve a buscar cita o a la transferencia de siempre."""
        recibiendo = self.estado == EstadoCarro.RECIBIENDO_EN_MARCHA
        if (mundo.estado_de(cosechadora) not in ("COSECHANDO", "YENDO_A_CAMPO")
                or not mundo.espera_descarga_de(cosechadora, self.agent_id)):
            if recibiendo:
                self.estado = EstadoCarro.YENDO_A_COSECHADORA
            return False
        h = mundo.posicion(cosechadora)
        tramos = mundo.tramos_por_delante(cosechadora)
        cosechando = mundo.estado_de(cosechadora) == "COSECHANDO"
        # lo que va cosechando de corrido desde donde está (si lo hay)
        actual = tramos[0][0] if tramos and tramos[0][1] == 1 and cosechando else None
        prohibidas = (self._bloqueadas(mundo) | self._obstaculos(mundo) | {mundo.bodega}
                      | mundo.ocupadas(self.agent_id))

        # G realista: la cita no puede estar en el paso del traslado de la cosechadora. Con k ticks por celda ella llega
        # después de lo que estima la cita y el carro, estacionado en su camino, la encerraba (los dos esperando: ella
        # a pasar, él a que se llenara; seeds 7-9 de G real con descarga en marcha). Sin `real` no cambia (regresión
        # de G en marcha); el defecto ahí es latente y no apareció en sus 80 corridas verificadas.
        paso = self._paso_de(mundo, cosechadora) if getattr(mundo.config, "real", None) is not None else set()

        def lado_libre(celda: Celda) -> bool:
            return (0 <= celda[0] < mundo.ancho and 0 <= celda[1] < mundo.alto and celda not in prohibidas
                    and celda not in paso)

        def acompana(cadena: list[Celda], desde: int, desfase: Celda) -> int:
            """Cuántas celdas seguidas de `cadena` (desde la `desde`) puede acompañarla con ese desfase: la celda que
            le toca libre y nunca delante ni detrás de ella."""
            n = 0
            for i in range(desde, len(cadena)):
                celda = (cadena[i][0] + desfase[0], cadena[i][1] + desfase[1])
                if not lado_libre(celda) and celda != self.posicion:
                    break
                if i + 1 < len(cadena):
                    p = (cadena[i + 1][0] - cadena[i][0], cadena[i + 1][1] - cadena[i][1])
                    if desfase == p or desfase == (-p[0], -p[1]):
                        break
                n += 1
            return n

        if recibiendo:
            # ella ya dio su paso este tick (actúa antes que los carros): el carro copia el paso para seguir junto
            desfase = getattr(self, "_desfase", None)
            objetivo = (h[0] + desfase[0], h[1] + desfase[1]) if desfase else None
            siguiente = (actual[0][0] - h[0], actual[0][1] - h[1]) if actual else None
            if (objetivo is not None and siguiente is not None
                    and desfase != siguiente and desfase != (-siguiente[0], -siguiente[1])):
                if self.posicion == objetivo:
                    return True  # ella todavía cruza su celda: van juntos
                if (abs(objetivo[0] - self.posicion[0]) + abs(objetivo[1] - self.posicion[1]) == 1
                        and lado_libre(objetivo) and (objetivo, tick) not in mundo.reservas(excepto=self.agent_id)):
                    self._mover_a(objetivo)
                    self.objetivo = self._destino = objetivo
                    self._plan = (None, [])
                    return True
            self.estado = EstadoCarro.YENDO_A_COSECHADORA  # perdió el paso: vuelve a buscar cita o a lo de siempre
            self._desfase = None

        if actual is not None:
            # junto a ella justo antes de su paso: empieza a recibir si puede acompañarla
            d = (self.posicion[0] - h[0], self.posicion[1] - h[1])
            if max(abs(d[0]), abs(d[1])) == 1 and acompana([h] + actual, 0, d) >= 2:
                rumbo = ORIENTACION[(actual[0][0] - h[0], actual[0][1] - h[1])]
                if not self._apuntar(rumbo, tick, mundo):
                    self.estado = EstadoCarro.ESPERANDO_TRANSFERENCIA  # dando la vuelta en K: la deja pasar
                    return True
                self.estado = EstadoCarro.RECIBIENDO_EN_MARCHA
                self._desfase = d
                self.objetivo = self._destino = self.posicion
                self._plan = (None, [])
                return True

        # cita: la primera celda de lo que ella va a cosechar de corrido junto a la que el carro llega antes que ella
        # y desde la que puede acompañarla; la espera apuntando como ella va a pasar
        dist = rutas.distancias(self.posicion, mundo.ancho, mundo.alto, prohibidas - {self.posicion})
        mejor = None
        for cadena, llegada in tramos:
            for i, celda in enumerate(cadena):
                if len(cadena) - i < TRAMO_MINIMO_EN_MARCHA:
                    break  # le queda muy poco de ese tramo: mejor esperarla en el siguiente
                j = llegada + i
                for desfase in _DESFASES:
                    cita = (celda[0] + desfase[0], celda[1] + desfase[1])
                    if not (lado_libre(cita) or cita == self.posicion) or dist.get(cita, j) > j - 1:
                        continue
                    n = acompana(cadena, i, desfase)
                    if n < TRAMO_MINIMO_EN_MARCHA:
                        continue
                    clave = (-n, abs(desfase[0]) + abs(desfase[1]), cita)  # más largo; de lado antes que en diagonal
                    if mejor is None or clave < mejor[0]:
                        sig = cadena[i + 1]
                        mejor = (clave, cita, ORIENTACION[(sig[0] - celda[0], sig[1] - celda[1])])
                if mejor is not None:
                    break  # la primera celda del recorrido con cita posible
            if mejor is not None:
                break
        if mejor is None:
            return False
        _, cita, rumbo = mejor
        if self.posicion == cita:
            self.estado = EstadoCarro.ESPERANDO_TRANSFERENCIA
            self._apuntar(rumbo, tick, mundo)
            self.objetivo = self._destino = cita
            self._plan = (None, [])
            return True
        self.estado = EstadoCarro.YENDO_A_COSECHADORA
        self.objetivo = self._destino = cita
        self._avanzar(tick, mundo)
        return True

    def _apuntar(self, rumbo: str, tick: int, mundo: Mundo) -> bool:
        """Deja el carro apuntando a `rumbo` en su celda (la cita de la descarga en marcha). Un giro de 90° es
        inmediato, como en las esquinas; si apunta al revés da una vuelta en K: tarda la media vuelta de
        `costos_de_giro` y su curva va al log para Unity (antes se volteaba en un tick, en el sitio). Devuelve True
        cuando ya apunta a `rumbo`."""
        if self.orientacion == rumbo:
            self._volteo = None
            return True
        if rutas.opuesto(self.orientacion) != rumbo or not getattr(mundo, "hileras", False):
            self.orientacion, self._volteo = rumbo, None
            return True
        necesarios = max(1, mundo.costos_de_giro(carro=True)[1])
        volteo = getattr(self, "_volteo", None)
        if volteo is None or volteo[0] != rumbo:
            trayectoria = getattr(mundo, "trayectoria_vuelta_k", None)
            if callable(trayectoria):
                puntos = trayectoria(self.posicion, self.orientacion, carro=True)
                if len(puntos) >= 2:
                    mundo.registrar_trayectoria(self.agent_id, "vuelta", puntos, necesarios)
            volteo = (rumbo, tick)
        self._volteo = volteo
        if tick - volteo[1] + 1 >= necesarios:
            self.orientacion, self._volteo = rumbo, None
            return True
        return False

    def _fuera_del_paso(self, mundo: Mundo, paso: set[Celda], prohibidas: set[Celda]) -> list[Celda]:
        """La celda más cercana (BFS por donde el carro puede andar) que no está en `paso`; [] si no hay."""
        vistos = {self.posicion}
        frente = [self.posicion]
        while frente:
            siguiente = []
            for celda in frente:
                for v in mundo.vecinos(celda):
                    if v in vistos or v in prohibidas:
                        continue
                    if v not in paso:
                        return [v]
                    vistos.add(v)
                    siguiente.append(v)
            frente = sorted(siguiente)
        return []

    @staticmethod
    def _paso_de(mundo: Mundo, cosechadora: str) -> set[Celda]:
        """Lo que la cosechadora necesita libre para su traslado (mundo.paso_de); vacío en mundos de prueba."""
        paso_de = getattr(mundo, "paso_de", None)
        return paso_de(cosechadora) if callable(paso_de) else set()

    @staticmethod
    def _siguiente_del_camino(mundo: Mundo, cosechadora: str, celda: Celda) -> set[Celda]:
        """La celda que sigue a `celda` en el camino de esa cosechadora (§4.2, regla 4).
        Usa su franja (mundo.camino) si el mundo ya la tiene; si no, la serpentina completa."""
        camino_de = getattr(mundo, "camino", None)
        camino = camino_de(cosechadora) if camino_de is not None else mundo.camino_serpentina()
        try:
            indice = camino.index(celda)
        except ValueError:
            return set()
        return {camino[indice + 1]} if indice + 1 < len(camino) else set()

    def _enviar(self, buzon: Buzon, tipo: str, receptor: str, tick: int, payload: dict) -> None:
        buzon.enviar(Mensaje(
            tipo=_tipo_mensaje(tipo),
            emisor=self.agent_id,
            receptor=receptor,
            tick_envio=tick,
            payload=payload,
        ))

    def _tasa_descarga(self, mundo: Mundo) -> int:
        if self.tasa_descarga is not None:
            return self.tasa_descarga
        config = getattr(mundo, "config", None)
        if config is None:
            raise RuntimeError(
                "El carro necesita tasa_descarga: pásala a Carro(...) o expón mundo.config."
            )
        return config.tasa_descarga

    # ------------------------------------------------------------ registro

    def registro(self, tick: int) -> dict:
        """Snapshot del tick: tick, agent_id, tipo, pose, estado y carga (trace 2.1), más
        combustible (trace 2.2) cuando el mundo ya lo puso."""
        if self.posicion is None:
            raise RuntimeError("El carro debe registrarse en el mundo antes de generar su registro.")
        registro = {
            "tick": tick,
            "agent_id": self.agent_id,
            "tipo": CARRO,
            "pose": {"x": self.posicion[0], "y": self.posicion[1], "orientacion": self.orientacion},
            "estado": self.estado.value,
            "carga": {"actual": self.carga, "capacidad": self.capacidad},
        }
        if self.combustible is not None:
            registro["combustible"] = round(self.combustible, 2)
        return registro
