"""Estado físico del mundo: campo, agentes, grano, reservas, azar, combustible y eventos.

Especificación: secciones 2, 4.2 y 4.3 (primera entrega); §3, §4, §5, §8, §9 y §10 de la segunda.
"""

from __future__ import annotations

import logging
import math
import random

from .config import Config
from .datos.campo import celdas_de_campo, expandir_obstaculos, grano_esperado
from .datos.formato import REGLAS_RESTRICCION
from . import rutas
from .mapa import cobertura as cob
from .mapa import dubins

Celda = tuple[int, int]

registrador = logging.getLogger("harvest_sim.mundo")

# Estados en que el motor está apagado: no se consume combustible por estar encendido y, en la base,
# se recarga (spec §9).
APAGADO = ("EN_BASE", "FIN")


def _texto(estado) -> str:
    return getattr(estado, "value", estado)


class Mundo:
    """Almacena el estado del entorno y centraliza las operaciones con grano, reservas y combustible."""

    bodega: Celda = (0, 0)

    def __init__(self, config: Config) -> None:
        self.config = config  # los agentes leen las tasas y la política de aquí
        self.ancho = config.ancho
        self.alto = config.alto
        self.grano_por_celda = config.grano_por_celda
        self.entregado = 0

        # Mapa real (trace 2.3, docs/especificacion_terreno.md): bodega, bases, obstáculos, caminos, fuera de
        # campo y lotes vienen del mapa. Sin mapa, el mundo rectangular de siempre.
        self.mapa = config.mapa
        self._bases: dict[str, Celda] = {}
        if self.mapa:
            self.bodega = tuple(self.mapa["bodega"])
            bases = [tuple(b) for b in self.mapa["bases"]]
            for indice in range(1, config.num_carros + 1):
                self._bases[f"carro_{indice}"] = bases[indice - 1]
            for indice in range(1, config.num_cosechadoras + 1):
                self._bases[f"cosechadora_{indice}"] = bases[config.num_carros + indice - 1]
            self._lista_obstaculos = [list(c) for c in self.mapa["obstaculos"]]
            self.celdas_camino: frozenset[Celda] = frozenset(tuple(c) for c in self.mapa["caminos"])
            self.fuera_de_campo: frozenset[Celda] = frozenset(tuple(c) for c in self.mapa["fuera_de_campo"])
            self.tamano_celda_m = float(self.mapa["tamano_celda_m"])
        else:
            for indice in range(1, config.num_carros + 1):
                self._bases[f"carro_{indice}"] = (indice, 0)
            for indice in range(1, config.num_cosechadoras + 1):
                self._bases[f"cosechadora_{indice}"] = (config.num_carros + indice, 0)
            self._lista_obstaculos = expandir_obstaculos(config.obstaculos, self.ancho, self.alto)
            self.celdas_camino = frozenset()
            self.fuera_de_campo = frozenset()
            self.tamano_celda_m = None
        self.obstaculos: frozenset[Celda] = frozenset(tuple(c) for c in self._lista_obstaculos)
        # R10 y R12: nadie entra a obstáculos ni sale del predio
        self._fijas_todos: frozenset[Celda] = self.obstaculos | self.fuera_de_campo
        # R13: solo con mapa y la política activada
        self.respetar_cultivo = bool(self.mapa) and bool(config.politica.get("respetar_cultivo", False))
        # Plan de hileras y rutas: cabeceras, pasadas paralelas a las hileras (eje x) y vueltas con radio de giro
        self.hileras = bool(self.mapa) and config.politica.get("movimiento", "celdas") == "hileras"
        self.cabecera: frozenset[Celda] = frozenset()
        self._entradas: dict[Celda, tuple[Celda, str]] = {}  # inicio de pasada -> (celda de entrada, rumbo)
        self._coberturas: dict[str, cob.Cobertura] = {}
        # Velocidad según el suelo (config.py valida que velocidad_por_suelo venga con `real`)
        self.velocidad_por_suelo = getattr(config, "real", None) is not None and bool(
            config.politica.get("velocidad_por_suelo", False))

        self._agentes = {}
        self._cosechadas: dict[Celda, int] = {}  # celda -> grano obtenido
        self._eventos: list[dict] = []
        self._reservas: dict[tuple[Celda, int], str] = {}
        self._azar: dict[str, random.Random] = {}
        self._caminos: dict[str, list[Celda]] = {}

        descripcion = self._descripcion_sin_rendimiento()
        self._celdas_campo = celdas_de_campo(descripcion)
        # cultivo en pie: baja con cada cosecha (R13 lo usa en cada tick sin recalcularlo)
        self._en_pie: set[Celda] = set(self._celdas_campo)
        self._rendimiento = self._sortear_rendimiento()
        self._franjas = [] if self.mapa else self._calcular_franjas()
        self._zonas = self._calcular_zonas() if self.mapa else {}
        self.grano_total = grano_esperado(self.descripcion())

    # ------------------------------------------------------------------ agentes

    def registrar(self, agente) -> None:
        """Registra el agente, lo coloca en su base y le llena el tanque."""
        identificador = agente.agent_id

        if identificador not in self._bases:
            raise ValueError(f"agente desconocido: {identificador}")
        if identificador in self._agentes:
            raise ValueError(f"agente ya registrado: {identificador}")

        agente.posicion = self.base_de(identificador)
        tanque = float(self.config.combustible[f"tanque_{self._tipo(identificador)}"])
        agente.tanque = tanque
        agente.combustible = tanque
        self._agentes[identificador] = agente

    def base_de(self, agent_id: str) -> Celda:
        """Devuelve la base asignada al agente."""
        return self._bases[agent_id]

    def posicion(self, agent_id: str) -> Celda:
        """Consulta la posición actual del agente (KeyError si no existe)."""
        return self._agentes[agent_id].posicion

    def estado_de(self, agent_id: str) -> str:
        """Consulta el estado del agente como texto."""
        return _texto(self._agentes[agent_id].estado)

    def paso_de(self, agent_id: str) -> set[Celda]:
        """Celdas que el agente necesita libres para su traslado en curso (vacío si no se traslada o no lo
        informa). El carro que acompaña a una cosechadora no se detiene en ellas."""
        necesita = getattr(self._agentes[agent_id], "celdas_de_paso", None)
        return necesita(self) if callable(necesita) else set()

    def ocupadas(self, excepto: str) -> set[Celda]:
        """Devuelve las posiciones ocupadas por otros agentes."""
        return {
            agente.posicion
            for identificador, agente in self._agentes.items()
            if identificador != excepto
        }

    @property
    def horizonte(self) -> int:
        """Ticks en que cuentan las reservas: rutas.HORIZONTE (10) o, con `real`, horizonte_s / segundos_por_tick."""
        real = getattr(self.config, "real", None)
        return rutas.HORIZONTE if real is None else real["horizonte_ticks"]

    def ticks_por_celda(self, agent_id: str, modo: str) -> int:
        """G realista (R1): ticks que tarda el agente en cruzar una celda en `modo` (cosechadora: cosecha,
        traslado o vuelta; carro: vacio o cargado). Sin `config.real`, 1: el movimiento de siempre."""
        real = getattr(self.config, "real", None)
        if real is None:
            return 1
        return real["ticks_por_celda"][self._tipo(agent_id)][modo]

    def ticks_de_paso(self, agent_id: str, modo: str, desde: Celda, hacia: Celda) -> int:
        """Ticks que tarda el agente en avanzar de `desde` a la vecina `hacia` en `modo`, según el suelo (manda la
        celda a la que entra, como en metricas.suelo_de_carros): con velocidad_por_suelo, el carro que entra al
        campo (rastrojo, cabecera incluida) usa `<modo>_rastrojo`, más lento; por camino, su velocidad de siempre.
        La cosechadora no cambia. Sin `real` ni la bandera, `ticks_por_celda(agent_id, modo)`."""
        if self.velocidad_por_suelo and hacia in self._celdas_campo and self._tipo(agent_id) == "carro":
            modo = f"{modo}_rastrojo"
        return self.ticks_por_celda(agent_id, modo)

    def costo_de_paso(self, agent_id: str, modo: str):
        """(costo_paso, paso_minimo) para rutas.astar_rumbo_tiempo: los ticks de cada avance según ticks_de_paso y el
        menor de ellos (para la heurística). (None, None) si todo avance cuesta lo mismo (el A* de siempre)."""
        if not self.velocidad_por_suelo or self._tipo(agent_id) != "carro":
            return None, None
        minimo = min(self.ticks_por_celda(agent_id, modo), self.ticks_por_celda(agent_id, f"{modo}_rastrojo"))

        def costo(desde: Celda, hacia: Celda) -> int:
            return self.ticks_de_paso(agent_id, modo, desde, hacia)
        return costo, minimo

    def bloqueadas_fijas(self, agent_id: str) -> set[Celda]:
        """Obstáculos (R10) y fuera de campo (R12) para todos; además, la bodega para las cosechadoras (R9)."""
        fijas = set(self._fijas_todos)
        if agent_id.startswith("cosechadora_"):
            fijas.add(self.bodega)
        return fijas

    def distancia_fija(self, agent_id: str, origen: Celda, destino: Celda) -> int | None:
        """len(ruta_bfs(origen, destino, bloqueadas_fijas(agent_id))), o None si no hay ruta. Las fijas no cambian
        en la corrida, así que guarda un mapa de distancias por destino (F2: la cosechadora mide en cada tick la
        distancia a su base, y ese BFS era ~10 % de una corrida grande). Da lo mismo que el BFS: en la cuadrícula
        la distancia es simétrica y el origen nunca cuenta como bloqueado."""
        fijas = self._fijas_todos | {self.bodega} if agent_id.startswith("cosechadora_") else self._fijas_todos
        if origen == destino:
            return 0
        if destino in fijas:
            return None
        if origen in fijas:
            ruta = rutas.bfs(origen, destino, self.ancho, self.alto, fijas)
            return None if ruta is None else len(ruta)
        cache = self.__dict__.setdefault("_distancias_fijas", {})
        clave = (self._tipo(agent_id), destino)
        if clave not in cache:
            cache[clave] = rutas.distancias(destino, self.ancho, self.alto, fijas)
        return cache[clave].get(origen)

    def bloqueadas_para(self, agent_id: str) -> set[Celda]:
        """Lo que el agente no puede pisar ahora: las fijas y, para los carros con R13 activa, el cultivo en
        pie (docs/especificacion_terreno.md §7). Crece lo transitable conforme hay más rastrojo."""
        fijas = self.bloqueadas_fijas(agent_id)
        if self.respetar_cultivo and agent_id.startswith("carro_"):
            fijas |= self._en_pie
        return fijas

    def cultivo_en_pie(self) -> set[Celda]:
        """Celdas de campo que todavía no se cosechan (no modificar: es el conjunto del mundo)."""
        return self._en_pie

    @staticmethod
    def _tipo(agent_id: str) -> str:
        return "cosechadora" if agent_id.startswith("cosechadora_") else "carro"

    # ------------------------------------------------------------------ campo

    def _descripcion_sin_rendimiento(self) -> dict:
        return {
            "ancho": self.ancho,
            "alto": self.alto,
            "bodega": list(self.bodega),
            "bases": {identificador: list(celda) for identificador, celda in self._bases.items()},
            "grano_por_celda": self.grano_por_celda,
            "obstaculos": [list(celda) for celda in self._lista_obstaculos],
            **self._descripcion_mapa(),
        }

    def _descripcion_mapa(self) -> dict:
        """Campos del trace 2.3 (solo con mapa)."""
        if not self.mapa:
            return {}
        return {
            "tamano_celda_m": self.tamano_celda_m,
            "caminos": [list(c) for c in self.mapa["caminos"]],
            "fuera_de_campo": [list(c) for c in self.mapa["fuera_de_campo"]],
            "lotes": {n: [list(c) for c in cs] for n, cs in self.mapa["lotes"].items()},
            **({"altura_m": self.mapa["altura_m"]} if "altura_m" in self.mapa else {}),
            "geo": self.mapa["geo"],
        }

    def _sortear_rendimiento(self) -> dict[Celda, int]:
        """Grano de cada celda libre del campo. Fijo: sin llamar al generador (no cambia la secuencia);
        variable: sorteado en orden (y, x), que es determinista (spec §8)."""
        rango = self.config.incertidumbre["rendimiento"]
        minimo, maximo = rango["minimo"], rango["maximo"]
        orden = sorted(self._celdas_campo, key=lambda c: (c[1], c[0]))
        real = getattr(self.config, "real", None)
        if real is not None:
            return self._mapa_de_rendimiento(orden, real["rendimiento"])
        if minimo == maximo:
            return {celda: minimo for celda in orden}
        azar = self.azar("rendimiento")
        return {celda: azar.randint(minimo, maximo) for celda in orden}

    def _mapa_de_rendimiento(self, orden: list[Celda], parametros: dict) -> dict[Celda, int]:
        """G realista (R3): kg por celda con variación espacial. Ruido gaussiano por celda (generador
        «rendimiento» de la seed), suavizado con 3 pasadas de un promedio de caja de radio `correlacion_celdas`
        sobre las celdas del campo (≈ filtro gaussiano), normalizado a media 0 y desviación 1, y llevado a
        media_kg · (1 + cv · z). Mismo seed, mismo mapa; mínimo 1 kg por celda."""
        azar = self.azar("rendimiento")
        z = {c: azar.gauss(0.0, 1.0) for c in orden}
        r = parametros["correlacion_celdas"]
        for _ in range(3):
            z = {c: sum(z[v] for v in ((c[0] + dx, c[1] + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1))
                        if v in z) / sum(1 for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                                         if (c[0] + dx, c[1] + dy) in z)
                 for c in orden}
        media = sum(z.values()) / len(z)
        desviacion = (sum((v - media) ** 2 for v in z.values()) / len(z)) ** 0.5 or 1.0
        m, cv = parametros["media_kg"], parametros["cv"]
        return {c: max(1, round(m * (1 + cv * (z[c] - media) / desviacion))) for c in orden}

    def rendimiento(self, celda: Celda) -> int:
        """Grano que da la celda (0 fuera del campo)."""
        return self._rendimiento.get(tuple(celda), 0)

    def _calcular_franjas(self) -> list[list[int]]:
        """Divide las filas del campo (1..alto-1) en m franjas de filas contiguas con un número de celdas
        libres lo más parejo posible (spec §3). Cada corte va después de la fila cuyo acumulado queda
        más cerca de k·N/m; en empate, la franja de arriba se queda con la fila. Devuelve las filas de
        cada franja."""
        m = self.config.num_cosechadoras
        filas = list(range(1, self.alto))
        por_fila = [sum(1 for x in range(self.ancho) if (x, y) not in self.obstaculos) for y in filas]
        total = sum(por_fila)
        acumulado = []
        suma = 0
        for cantidad in por_fila:
            suma += cantidad
            acumulado.append(suma)

        cortes = []  # índice (en `filas`) de la última fila de cada franja, salvo la última
        anterior = -1
        for k in range(1, m):
            objetivo = k * total / m
            # deja al menos una fila para cada franja que falta
            candidatos = range(anterior + 1, len(filas) - (m - k))
            mejor = min(candidatos, key=lambda i: (abs(acumulado[i] - objetivo), -acumulado[i]))
            cortes.append(mejor)
            anterior = mejor

        franjas = []
        inicio = 0
        for fin in cortes + [len(filas) - 1]:
            franja = filas[inicio:fin + 1]
            if not any(por_fila[i] for i in range(inicio, fin + 1)):
                raise ValueError(f"la franja de las filas {franja} no tiene celdas libres")
            franjas.append(franja)
            inicio = fin + 1
        return franjas

    def franjas(self) -> list[list[int]]:
        """Filas de la franja de cada cosechadora (en orden: cosechadora_1, cosechadora_2, ...)."""
        return [list(f) for f in self._franjas]

    def zonas(self) -> dict[str, list[str]]:
        """Con mapa: los lotes (o partes de lote) de cada cosechadora, en el orden en que los recorre."""
        return {a: [n for n, _ in unidades] for a, unidades in self._zonas.items()}

    @staticmethod
    def _bandas(nombre: str, celdas: set[Celda], b: int) -> list[tuple[str, set[Celda]]]:
        """Parte un lote en b bandas de filas contiguas con el mismo número de celdas (±1 fila)."""
        if b <= 1:
            return [(nombre, celdas)]
        filas = sorted({y for _, y in celdas})
        por_fila = {y: {c for c in celdas if c[1] == y} for y in filas}
        bandas, actual, objetivo, acumulado = [], set(), len(celdas) / b, 0
        for y in filas:
            if actual and acumulado + len(por_fila[y]) / 2 > objetivo * (len(bandas) + 1) and len(bandas) < b - 1:
                bandas.append(actual)
                actual = set()
            actual |= por_fila[y]
            acumulado += len(por_fila[y])
        bandas.append(actual)
        return [(f"{nombre}/{i + 1}", banda) for i, banda in enumerate(bandas) if banda]

    def _unidades_balanceadas(self, lotes: list[tuple[str, set[Celda]]], m: int) -> list[tuple[str, set[Celda]]]:
        """G realista (plan de costos y flota, D2): bandas por lote para que ninguna cosechadora lleve más de
        1.15 × la carga media. Empieza con cada lote entero y, mientras falten unidades o la mayor carga se pase,
        parte en una banda más el lote cuyas bandas son más grandes. Con 2 cosechadoras en El Pueblito no parte
        nada (919 y 853 celdas); con 3 en un rectángulo, 3 bandas iguales."""
        cortes = {nombre: 1 for nombre, _ in lotes}
        celdas_de = dict(lotes)
        media = sum(len(c) for c in celdas_de.values()) / m
        for _ in range(4 * m + len(lotes)):
            unidades = [u for nombre, c in lotes for u in self._bandas(nombre, c, cortes[nombre])]
            cargas = [0] * m
            for _, c in sorted(unidades, key=lambda u: (-len(u[1]), u[0])):
                cargas[cargas.index(min(cargas))] += len(c)
            if len(unidades) >= m and max(cargas) <= 1.15 * media:
                return unidades
            nombre = max(cortes, key=lambda n: (len(celdas_de[n]) / cortes[n], n))
            if cortes[nombre] >= len({y for _, y in celdas_de[nombre]}):
                return unidades  # ya no se puede partir más (una fila por banda)
            cortes[nombre] += 1
        return unidades

    def _calcular_zonas(self) -> dict[str, list[tuple[str, list[Celda]]]]:
        """Reparte los lotes completos entre las cosechadoras (el más grande a la que lleva menos celdas). Si
        hay más cosechadoras que lotes, parte el más grande en bandas de filas. Cada unidad se recorre en
        boustrophedon empezando por la orilla que toca un camino (docs/especificacion_terreno.md §9)."""
        m = self.config.num_cosechadoras
        unidades = [(n, {tuple(c) for c in cs} & self._celdas_campo) for n, cs in self.mapa["lotes"].items()]
        unidades = [u for u in unidades if u[1]]
        if getattr(self.config, "real", None) is not None:
            unidades = self._unidades_balanceadas(unidades, m)
        while len(unidades) < m:
            nombre, celdas = max(unidades, key=lambda u: (len(u[1]), u[0]))
            unidades.remove((nombre, celdas))
            filas = sorted({y for _, y in celdas})
            acumulado, corte = 0, filas[0]
            for y in filas:
                acumulado += sum(1 for c in celdas if c[1] == y)
                corte = y
                if acumulado >= len(celdas) / 2:
                    break
            a = {c for c in celdas if c[1] <= corte}
            b = celdas - a
            if not b:  # una sola fila: se parte por x
                xs = sorted(x for x, _ in celdas)
                a = {c for c in celdas if c[0] <= xs[len(xs) // 2 - 1]}
                b = celdas - a
            unidades += [(f"{nombre}/1", a), (f"{nombre}/2", b)]

        dist = self._distancias_por_camino()
        asignacion = {f"cosechadora_{j}": [] for j in range(1, m + 1)}
        cargas = dict.fromkeys(asignacion, 0)
        for nombre, celdas in sorted(unidades, key=lambda u: (-len(u[1]), u[0])):
            j = min(asignacion, key=lambda a: (cargas[a], int(a.rsplit("_", 1)[1])))
            asignacion[j].append((nombre, celdas))
            cargas[j] += len(celdas)
        zonas = {}
        for agente, lista in asignacion.items():
            lista.sort(key=lambda u: (min(self._a_camino(c, dist) for c in u[1]), u[0]))
            if self.hileras:
                zonas[agente] = [(n, self._cobertura_hileras(n, celdas, dist)) for n, celdas in lista]
            else:
                zonas[agente] = [(n, self._boustrophedon(celdas, dist)) for n, celdas in lista]
        return zonas

    def _distancias_por_camino(self) -> dict[Celda, int]:
        """Distancia (en celdas) de la bodega a cada celda de camino o patio, andando solo por camino."""
        dist = {self.bodega: 0}
        cola = [self.bodega]
        for celda in cola:
            for v in self.vecinos(celda):
                if v in self.celdas_camino and v not in dist:
                    dist[v] = dist[celda] + 1
                    cola.append(v)
        return dist

    def _a_camino(self, celda: Celda, dist: dict[Celda, int]) -> int:
        """Qué tan lejos queda una celda de la bodega por camino: 0 + distancia si toca un camino; si no,
        castigada con la distancia Manhattan al camino más cercano."""
        cerca = [dist[v] for v in self.vecinos(celda) if v in dist]
        if cerca:
            return min(cerca)
        return 10_000 + min(abs(celda[0] - c[0]) + abs(celda[1] - c[1]) for c in dist)

    # ------------------------------------------------------------------ hileras (plan de hileras y rutas)

    def _vuelta_ticks(self, desde: Celda, rumbo_desde: str, hasta: Celda, rumbo_hasta: str) -> int:
        """Ticks de la curva de Dubins entre dos poses de celda (centro y rumbo E/O/N/S), con el radio de giro
        y la velocidad de vuelta de `config.maquinas`. Un tick = una celda a velocidad de cosecha."""
        m = self.config.maquinas
        s = self.tamano_celda_m
        angulo = {"E": 0.0, "S": math.pi / 2, "O": math.pi, "N": 3 * math.pi / 2}
        c = dubins.camino((desde[0] * s, desde[1] * s, angulo[rumbo_desde]),
                          (hasta[0] * s, hasta[1] * s, angulo[rumbo_hasta]), m["radio_giro_m"])
        real = getattr(self.config, "real", None)
        if real is not None:  # G realista: la curva a la velocidad de vuelta, en ticks de segundos_por_tick
            return math.ceil(c.largo / (m["velocidad_vuelta_kmh"] / 3.6) / real["segundos_por_tick"] - 1e-9)
        return math.ceil(c.largo / s * m["velocidad_cosecha_kmh"] / m["velocidad_vuelta_kmh"] - 1e-9)

    def _cobertura_hileras(self, nombre: str, celdas: set[Celda], dist: dict[Celda, int]) -> list[Celda]:
        """Recorrido de una unidad como en la industria: primero la cabecera («abrir el campo»), luego las pasadas
        a lo largo de las hileras en el orden de menor costo de vueltas (snake o boustrophedon), y cada pasada se
        entra desde su celda de cabecera, de frente."""
        k = cob.celdas_de_cabecera(self.config.maquinas["radio_giro_m"], self.tamano_celda_m)
        entrada = min(celdas, key=lambda c: (self._a_camino(c, dist), c))

        r = cob.cobertura(celdas, k, desde=entrada, vuelta=self._vuelta_ticks)
        self._coberturas[nombre] = r
        self.cabecera = self.cabecera | frozenset(r.cabecera)
        # se arranca desde el camino que toca la unidad (o desde su primera celda si no toca ninguno)
        transitables = set(self.celdas_camino)
        junto = [v for v in self.vecinos(entrada) if v in transitables]
        inicio = min(junto) if junto else entrada
        recorrido, entradas, sin_alcance = cob.secuencia_alcanzable(r, inicio, transitables)
        if sin_alcance:
            registrador.warning("unidad %s: %d celdas no se alcanzan sin cruzar cultivo", nombre, sin_alcance)
        self._entradas.update(entradas)
        return recorrido

    def espera_descarga_de(self, cosechadora: str, carro: str) -> bool:
        """H6: ¿la cosechadora tiene contratado a ese carro y grano que pasarle?"""
        agente = self._agentes[cosechadora]
        return getattr(agente, "contratado", None) == carro and agente.carga > 0

    def tramos_por_delante(self, agent_id: str, cuantos: int = 3) -> list[tuple[list[Celda], int]]:
        """H6: lo que esa cosechadora va a cosechar de corrido, en tramos, con los ticks para llegar a cada uno
        (ver Cosechadora.tramos_por_delante). [] si el agente no lo sabe (dobles de prueba)."""
        tramos = getattr(self._agentes[agent_id], "tramos_por_delante", None)
        return tramos(self, cuantos) if callable(tramos) else []

    def costos_de_giro(self, carro: bool = False) -> tuple[int, int]:
        """(giro de 90°, media vuelta en K) en ticks extra para el A* con rumbo de los traslados. 90°: el cuarto de
        circunferencia (πR/2) a su velocidad, en ticks (un tick = una celda a velocidad de cosecha), menos el tick
        de avance; la vuelta en K, tres cuartos de vuelta con su avance (adelante, reversa y adelante otra vez).
        Con dos costaba lo mismo que la vuelta en U por la celda de al lado y el A* la elegía aunque hubiera
        rastrojo para dar la vuelta; ahora solo la usa cuando no hay otra (un callejón). El carro usa su propio
        radio y su velocidad."""
        m = self.config.maquinas
        if carro:
            radio, velocidad = m["radio_giro_carro_m"], m["velocidad_carro_kmh"]
        else:
            radio, velocidad = m["radio_giro_m"], m["velocidad_vuelta_kmh"]
        real = getattr(self.config, "real", None)
        if real is not None:
            # G realista: el cuarto de vuelta en segundos, en ticks de segundos_por_tick, menos el avance de la celda
            avance = real["ticks_por_celda"]["carro" if carro else "cosechadora"]["vacio" if carro else "traslado"]
            segundos = math.pi * radio / 2 / (velocidad / 3.6)
            giro90 = max(0, math.ceil(segundos / real["segundos_por_tick"] - 1e-9) - avance)
            return giro90, 3 * (giro90 + avance)
        cuarto = math.pi * radio / 2 / self.tamano_celda_m * m["velocidad_cosecha_kmh"] / velocidad
        giro90 = max(0, math.ceil(cuarto - 1e-9) - 1)
        return giro90, 3 * (giro90 + 1)

    def trayectoria_vuelta_k(self, celda: Celda, rumbo: str, carro: bool = False, paso_m: float = 2.0
                             ) -> list[list[float]]:
        """La vuelta en K (media vuelta sin salir de la zona de su celda) como curva para Unity (evento TRAYECTORIA,
        tramo «vuelta»): [x, y, rumbo] en metros del marco de la cuadrícula; el rumbo es hacia donde apunta la
        máquina (en la reversa va de reversa, no se voltea). Si la celda de enfrente está libre: cuarto de vuelta
        hacia adelante, cuarto de vuelta en reversa y derecho hasta su celda; si no (un callejón): lo mismo al
        revés, empezando de reversa. Gira hacia el lado que tenga libre."""
        m = self.config.maquinas
        radio = m["radio_giro_carro_m"] if carro else m["radio_giro_m"]
        s = self.tamano_celda_m
        angulo = {"E": 0.0, "S": math.pi / 2, "O": math.pi, "N": 3 * math.pi / 2}[rumbo]
        frente = {"E": (1, 0), "S": (0, 1), "O": (-1, 0), "N": (0, -1)}[rumbo]
        derecha = (-frente[1], frente[0])  # con y hacia abajo (S = +π/2), la derecha de E es S

        def libre(c: Celda) -> bool:
            return (0 <= c[0] < self.ancho and 0 <= c[1] < self.alto and c not in self._fijas_todos
                    and c not in self._en_pie)

        def celda_a(d: tuple[int, int]) -> Celda:
            return celda[0] + d[0], celda[1] + d[1]

        adelante = libre(celda_a(frente))
        # lado: +1 gira a la derecha (hacia derecha), −1 a la izquierda; se mira la celda de ese lado, adelante o atrás
        hacia = frente if adelante else (-frente[0], -frente[1])
        lado = 1
        if not libre(celda_a(derecha)) and not libre((celda[0] + derecha[0] + hacia[0], celda[1] + derecha[1] + hacia[1])):
            lado = -1
        # marco local: x hacia adelante, y hacia el lado del giro, t = cuánto giró (con y hacia abajo, t > 0 es a la
        # derecha). Adelante primero: cuarto de vuelta hacia adelante hasta (R, R, 90°), cuarto de vuelta en reversa
        # hasta (2R, 0, 180°) y derecho de regreso a (0, 0, 180°).
        puntos_local: list[tuple[float, float, float]] = []
        n = max(2, math.ceil(math.pi * radio / 2 / paso_m))
        for i in range(n + 1):
            t = math.pi / 2 * i / n
            puntos_local.append((radio * math.sin(t), radio * (1 - math.cos(t)), t))
        for i in range(1, n + 1):  # en reversa: d(x, y) = −(cos t, sen t)·ds y t sigue creciendo
            t = math.pi / 2 + math.pi / 2 * i / n
            puntos_local.append((2 * radio - radio * math.sin(t), radio + radio * math.cos(t), t))
        recta = max(1, math.ceil(2 * radio / paso_m))
        for i in range(1, recta + 1):
            puntos_local.append((2 * radio * (1 - i / recta), 0.0, math.pi))
        if not adelante:
            # callejón: el mismo camino recorrido al revés y girado 180° (empieza de reversa); se refleja para que
            # ocupe el mismo lado: queda atrás de la celda en vez de adelante
            puntos_local = [(-x, y, math.pi - t) for x, y, t in reversed(puntos_local)]
        cx, cy = celda[0] * s, celda[1] * s
        cos_a, sen_a = math.cos(angulo), math.sin(angulo)
        res = []
        for x, y, t in puntos_local:
            y *= lado
            t *= lado
            res.append([round(cx + x * cos_a - y * sen_a, 3), round(cy + x * sen_a + y * cos_a, 3),
                        round((angulo + t) % (2 * math.pi), 4)])
        return res

    def planear_con_rumbo(self, origen: Celda, rumbo: str, destino: Celda, tick: int, bloqueadas: set[Celda],
                          reservas, horizonte: int | None = None, permanencia: int | None = None,
                          carro: bool = False, ticks_por_paso: int = 1, ya_esperado: int = 0,
                          costo_paso=None, paso_minimo: int | None = None):
        """Con hileras, los traslados usan A* con rumbo (el giro cuesta tiempo); sin hileras, el BFS de siempre.
        G realista: `ticks_por_paso` y `ya_esperado` (ver rutas.astar_rumbo_tiempo); `real` exige hileras.
        Suelo y surcos: `costo_paso` y `paso_minimo` salen de `costo_de_paso` (None = todo avance cuesta lo mismo)."""
        if horizonte is None:
            horizonte = self.horizonte
        if not self.hileras:
            return rutas.bfs_tiempo(origen, destino, tick, self.ancho, self.alto, bloqueadas, reservas, horizonte,
                                    permanencia)
        giro90, giro180 = self.costos_de_giro(carro=carro)
        return rutas.astar_rumbo_tiempo(origen, rumbo, destino, tick, self.ancho, self.alto, bloqueadas, reservas,
                                        giro90, giro180, horizonte, permanencia, ticks_por_paso, ya_esperado,
                                        costo_paso, paso_minimo)

    def trayectoria_de_vuelta(self, desde: Celda, rumbo_desde: str, celda: Celda, paso_m: float = 2.0) -> list[list[float]]:
        """La curva de Dubins de la vuelta hacia la pasada que empieza en `celda`, muestreada cada `paso_m` metros:
        [x, y, rumbo] en metros del marco de la cuadrícula (para el evento TRAYECTORIA del trace 2.4)."""
        entrada = self._entradas.get(celda)
        if entrada is None:
            return []
        s = self.tamano_celda_m
        angulo = {"E": 0.0, "S": math.pi / 2, "O": math.pi, "N": 3 * math.pi / 2}
        c = dubins.camino((desde[0] * s, desde[1] * s, angulo[rumbo_desde]),
                          (celda[0] * s, celda[1] * s, angulo[entrada[1]]), self.config.maquinas["radio_giro_m"])
        return [[round(x, 3), round(y, 3), round(t, 4)] for x, y, t in c.muestrear(paso_m)]

    def es_vuelta_de_cabecera(self, desde: Celda, celda: Celda) -> bool:
        """¿Ir de `desde` al inicio de pasada `celda` es una vuelta de cabecera? Sí si sale del fin de una pasada (no
        de la cabecera) hacia otra a pocas filas y dentro del ancho de la cabecera; un traslado largo no es vuelta
        (su ruta la decide el A* por rastrojo, no una curva que cruzaría el cultivo)."""
        if celda not in self._entradas or desde in self.cabecera:
            return False
        k = cob.celdas_de_cabecera(self.config.maquinas["radio_giro_m"], self.tamano_celda_m)
        return abs(celda[1] - desde[1]) <= 3 and abs(celda[0] - desde[0]) <= 2 * k + 1

    def registrar_trayectoria(self, agent_id: str, tramo: str, puntos: list, ticks: int) -> None:
        """2.4: deja en el log la geometría de una vuelta (evento TRAYECTORIA)."""
        if agent_id not in self._agentes:
            raise ValueError(f"agente no registrado: {agent_id}")
        self._eventos.append({"tipo": "TRAYECTORIA", "agente": agent_id, "tramo": tramo, "puntos": puntos,
                              "ticks": ticks})

    def entrada_de_pasada(self, celda: Celda) -> tuple[Celda, str] | None:
        """Si `celda` es el inicio de una pasada (con hileras): la celda de cabecera desde la que se entra y el
        rumbo de la pasada. R14: a una pasada se entra de frente, a lo largo de las hileras, nunca de lado."""
        return self._entradas.get(celda)

    def ticks_de_vuelta(self, desde: Celda, rumbo_desde: str, celda: Celda) -> int:
        """Ticks que toma llegar de `desde` (con su rumbo) al inicio de la pasada `celda`, según Dubins."""
        entrada = self._entradas.get(celda)
        if entrada is None or not self.hileras:
            return 0
        return self._vuelta_ticks(desde, rumbo_desde, celda, entrada[1])

    def _boustrophedon(self, celdas: set[Celda], dist: dict[Celda, int]) -> list[Celda]:
        """Orden de cosecha de una unidad: una fila es una pasada. Empieza en la fila de una orilla y en el
        extremo más cercano a un camino; cada fila siguiente, en el extremo más cercano al final de la
        anterior."""
        filas = sorted({y for _, y in celdas})
        por_fila = {y: sorted(x for x, yy in celdas if yy == y) for y in filas}
        opciones = []
        for orden in (filas, filas[::-1]):
            primera = por_fila[orden[0]]
            for inicio_x in (primera[0], primera[-1]):
                opciones.append((self._a_camino((inicio_x, orden[0]), dist), orden == filas, inicio_x, orden))
        _, _, inicio_x, orden = min(opciones, key=lambda o: (o[0], not o[1], o[2]))
        recorrido: list[Celda] = []
        for y in orden:
            xs = por_fila[y]
            if not recorrido:
                fila = xs if inicio_x == xs[0] else xs[::-1]
            else:
                ux, uy = recorrido[-1]
                ida = abs(xs[0] - ux) + abs(y - uy)
                vuelta = abs(xs[-1] - ux) + abs(y - uy)
                fila = xs if ida <= vuelta else xs[::-1]
            recorrido.extend((x, y) for x in fila)
        return recorrido

    def camino(self, agent_id: str) -> list[Celda]:
        """Serpentina de la franja de esa cosechadora, sin obstáculos. Paridad global (fila impar:
        x creciente), así que con una cosechadora y sin obstáculos es la serpentina de v0.1."""
        if agent_id not in self._caminos and self.mapa:
            if agent_id not in self._zonas:
                raise KeyError(agent_id)
            self._caminos[agent_id] = [c for _, recorrido in self._zonas[agent_id] for c in recorrido]
        if agent_id not in self._caminos:
            if not agent_id.startswith("cosechadora_"):
                raise ValueError(f"solo las cosechadoras tienen camino: {agent_id}")
            j = int(agent_id.rsplit("_", 1)[1])
            if not 1 <= j <= len(self._franjas):
                raise KeyError(agent_id)
            camino = []
            for y in self._franjas[j - 1]:
                columnas = range(self.ancho) if y % 2 else range(self.ancho - 1, -1, -1)
                camino.extend((x, y) for x in columnas if (x, y) not in self.obstaculos)
            self._caminos[agent_id] = camino
        return list(self._caminos[agent_id])

    def camino_serpentina(self) -> list[Celda]:
        """Camino de la primera cosechadora (se conserva para el código de la primera entrega)."""
        return self.camino("cosechadora_1")

    def vecinos(self, celda: Celda) -> list[Celda]:
        """Obtiene las celdas adyacentes mediante el módulo de rutas."""
        return rutas.vecinos(celda, self.ancho, self.alto)

    def ruta_bfs(
        self, origen: Celda, destino: Celda, bloqueadas: set[Celda]
    ) -> list[Celda] | None:
        """Ruta más corta (módulo de rutas); los obstáculos siempre cuentan como bloqueados."""
        return rutas.bfs(
            origen, destino, self.ancho, self.alto, set(bloqueadas) | self._fijas_todos
        )

    # ---------------------------------------------------------------- reservas

    def reservar(self, agent_id: str, ruta: list[tuple[Celda, int]], forzar: frozenset = frozenset()) -> None:
        """Reemplaza las reservas de `agent_id` desde el primer tick de `ruta` (spec §5).
        Si otro agente ya reservó esa (celda, tick), se respeta la suya: gana quien reservó primero,
        que es quien actúa antes en el tick (cosechadoras, luego carros, por id). Las (celda, tick) de
        `forzar` sí reemplazan la reserva de otro: es el desalojo de un carro encerrado (carro._reservar)."""
        if not ruta:
            return
        desde = min(t for _, t in ruta)
        self._reservas = {
            clave: dueno for clave, dueno in self._reservas.items()
            if not (dueno == agent_id and clave[1] >= desde)
        }
        for celda, t in ruta:
            clave = (tuple(celda), t)
            dueno = self._reservas.get(clave)
            if dueno is None or clave in forzar:
                self._reservas[clave] = agent_id
            elif dueno != agent_id:
                registrador.debug("t=%03d | %s no reserva %s: ya es de %s", t, agent_id, celda, dueno)

    def reservas(self, excepto: str | None = None) -> dict[tuple[Celda, int], str]:
        """Tabla {(celda, tick): agent_id} sin las reservas de `excepto`."""
        return {clave: dueno for clave, dueno in self._reservas.items() if dueno != excepto}

    def nuevo_tick(self, tick: int) -> None:
        """Inicio de un tick: olvida las reservas de ticks pasados."""
        self._reservas = {clave: dueno for clave, dueno in self._reservas.items() if clave[1] >= tick}

    # -------------------------------------------------------------- azar y tiempo

    def azar(self, fuente: str) -> random.Random:
        """Un generador por fuente, derivado de la seed: agregar una fuente no cambia las demás (§8)."""
        if fuente not in self._azar:
            self._azar[fuente] = random.Random(f"{self.config.seed}-{fuente}")
        return self._azar[fuente]

    def duracion(self, cantidad: int, tasa: int) -> int:
        """ceil(cantidad / tasa) (mínimo 1) más el extra aleatorio U{0..duracion_extra_maxima}.
        Con extra 0 no llama al generador (la línea base no cambia)."""
        base = duracion_ticks(cantidad, tasa)
        extra = self.config.incertidumbre["duracion_extra_maxima"]
        if extra > 0:
            base += self.azar("duracion").randint(0, extra)
        return base

    # ---------------------------------------------------------------- grano

    def grano_cosechado(self) -> int:
        """Devuelve el total histórico de grano retirado del campo."""
        return sum(self._cosechadas.values())

    def cosechar(self, agent_id: str, celda: Celda) -> int:
        """Cosecha una celda válida una sola vez, respetando la capacidad. Devuelve el grano obtenido."""
        agente = self._agentes[agent_id]
        celda = tuple(celda)

        if not agent_id.startswith("cosechadora_"):
            raise ValueError("solo las cosechadoras pueden cosechar")
        if celda not in self._celdas_campo:
            raise ValueError(f"celda fuera del campo: {celda}")
        if celda in self._cosechadas:
            raise ValueError(f"celda ya cosechada: {celda}")
        if agente.posicion != celda:
            raise ValueError(f"la cosechadora no está en {celda}")

        cantidad = self.rendimiento(celda)
        if agente.carga + cantidad > agente.capacidad:
            raise ValueError("capacidad insuficiente para cosechar la celda")

        agente.carga += cantidad
        self._cosechadas[celda] = cantidad
        self._en_pie.discard(celda)

        self._eventos.append({
            "tipo": "CELDA_COSECHADA",
            "celda": list(celda),
            "agente": agent_id,
            "cantidad": cantidad,
        })

        return cantidad

    def cosechada(self, celda: Celda) -> bool:
        return tuple(celda) in self._cosechadas

    def transferir(self, de: str, a: str, cantidad: int, diagonal: bool = False) -> int:
        """Transfiere grano de forma atómica entre agentes vecinos. `diagonal` (descarga en marcha): también en una
        celda vecina en diagonal; en un borde en escalera van lado a lado en diagonal y la cuadrícula los separa
        así (≈17 m entre centros con celdas de 12 m, el alcance de un sinfín de descarga de una S7 con cabezal)."""
        origen = self._agentes[de]
        destino = self._agentes[a]

        if type(cantidad) is not int or cantidad < 0:
            raise ValueError("cantidad debe ser un entero no negativo")

        x1, y1 = origen.posicion
        x2, y2 = destino.posicion

        vecinos = (max(abs(x1 - x2), abs(y1 - y2)) == 1) if diagonal else (abs(x1 - x2) + abs(y1 - y2) == 1)
        if not vecinos:
            raise ValueError("la transferencia requiere agentes vecinos")

        espacio_libre = max(0, destino.capacidad - destino.carga)
        transferido = min(cantidad, origen.carga, espacio_libre)

        origen.carga -= transferido
        destino.carga += transferido

        return transferido

    def depositar(self, agent_id: str) -> int:
        """Mueve el grano de un carro situado en la bodega al total entregado."""
        agente = self._agentes[agent_id]

        if not agent_id.startswith("carro_"):
            raise ValueError("solo los carros pueden depositar grano")
        if agente.posicion != self.bodega:
            raise ValueError("el carro debe estar en la bodega para depositar")

        cantidad = agente.carga
        agente.carga = 0
        self.entregado += cantidad

        self._eventos.append({
            "tipo": "DEPOSITO",
            "agente": agent_id,
            "cantidad": cantidad,
            "entregado_total": self.entregado,
        })

        return cantidad

    # ------------------------------------------------------------- combustible

    def combustible_para(self, agent_id: str, celdas: int, ticks_encendido: int) -> float:
        """Litros estimados para recorrer `celdas` y estar `ticks_encendido` ticks quieto con el motor
        encendido (los agentes lo usan para respetar la reserva, §9)."""
        comb = self.config.combustible
        real = getattr(self.config, "real", None)
        if real is not None:
            # R4: en tiempo real; moverse con la carga más pesada (cosechadora en traslado, carro cargado)
            tipo = self._tipo(agent_id)
            lph = real["litros_por_hora"][tipo]
            modo = "traslado" if tipo == "cosechadora" else "cargado"
            k = real["ticks_por_celda"][tipo][modo]
            if self.velocidad_por_suelo and tipo == "carro":
                k = max(k, real["ticks_por_celda"][tipo][f"{modo}_rastrojo"])  # cuenta todo como rastrojo, lo más lento
            horas = real["segundos_por_tick"] / 3600
            return celdas * k * horas * lph[modo] + ticks_encendido * horas * lph["ralenti"]
        return (celdas * comb[f"consumo_por_celda_{self._tipo(agent_id)}"]
                + ticks_encendido * comb["consumo_por_tick_encendido"])

    def altura(self, celda: Celda) -> float | None:
        """Altura de la celda en metros (relieve del mapa) o None si el mundo no tiene relieve."""
        alturas = (self.mapa or {}).get("altura_m")
        if alturas is None:
            return None
        return alturas[celda[1]][celda[0]]

    def factor_pendiente(self, desde: Celda | None, hasta: Celda) -> float:
        """Multiplicador del consumo por celda al moverse de `desde` a `hasta`: 1 + f · pendiente_% / 100 al
        subir, 1 al bajar o en plano (docs/especificacion_terreno.md §8). 1 sin relieve o con f = 0."""
        f = self.config.combustible.get("factor_pendiente", 0.0)
        if not f or desde is None or self.tamano_celda_m is None:
            return 1.0
        h0, h1 = self.altura(desde), self.altura(hasta)
        if h0 is None or h1 is None or h1 <= h0:
            return 1.0
        return 1.0 + f * (h1 - h0) / self.tamano_celda_m

    def actualizar_combustible(self, agente, se_movio: bool, desde: Celda | None = None) -> None:
        """Después del paso de cada agente (§9): consumo por celda o por tick encendido y recarga en su
        base con el motor apagado. Nunca negativo (R11)."""
        if getattr(agente, "combustible", None) is None:
            return
        comb = self.config.combustible
        estado = _texto(agente.estado)
        real = getattr(self.config, "real", None)
        if real is not None:
            self._consumir_real(agente, estado, se_movio, desde, real)
        elif se_movio:
            gasto = comb[f"consumo_por_celda_{self._tipo(agente.agent_id)}"] * \
                self.factor_pendiente(desde, agente.posicion)
        elif estado not in APAGADO:
            gasto = comb["consumo_por_tick_encendido"]
        else:
            gasto = 0.0
        if real is not None:
            gasto = 0.0  # ya se descontó en _consumir_real
        nivel = round(agente.combustible - gasto, 4 if real is not None else 2)
        if nivel <= 0:
            if nivel < 0 or gasto:
                registrador.warning("%s se quedó sin combustible (revisa la configuración)", agente.agent_id)
            nivel = 0.0
        agente.combustible = nivel

        en_base = agente.posicion == self.base_de(agente.agent_id)
        if en_base and estado in APAGADO and agente.combustible < agente.tanque:
            faltante = agente.tanque - agente.combustible
            tasa = comb["tasa_recarga"]
            cantidad = round(faltante if tasa == 0 else min(tasa, faltante), 2)
            agente.combustible = round(agente.combustible + cantidad, 2)
            self._eventos.append({
                "tipo": "RECARGA",
                "agente": agente.agent_id,
                "cantidad": cantidad,
                "nivel": agente.combustible,
            })

    def modo_de_consumo(self, agente, estado: str) -> str | None:
        """R4: con qué consumo va el agente en este estado (None = motor apagado).
        Cosechadora: cosecha; traslado (también al transferir: el sinfín); ralentí llena esperando.
        Carro: cargado o vacío al moverse y en la descarga en marcha; vacío al descargar en la bodega (el
        sinfín por la toma de fuerza, supuesto); ralentí esperando la transferencia."""
        if estado in APAGADO:
            return None
        if self._tipo(agente.agent_id) == "cosechadora":
            if estado == "COSECHANDO":
                return "cosecha"
            return "ralenti" if estado == "LLENA_ESPERANDO" else "traslado"
        if estado == "ESPERANDO_TRANSFERENCIA":
            return "ralenti"
        if estado == "DESCARGANDO":
            return "vacio"
        return "cargado" if agente.carga > 0 else "vacio"

    def _consumir_real(self, agente, estado: str, se_movio: bool, desde: Celda | None, real: dict) -> None:
        """R4: litros de este tick = L/h del modo × segundos_por_tick / 3600 (× factor de pendiente si subió)."""
        modo = self.modo_de_consumo(agente, estado)
        if modo is None:
            return
        litros = real["litros_por_hora"][self._tipo(agente.agent_id)][modo] * real["segundos_por_tick"] / 3600
        if se_movio:
            litros *= self.factor_pendiente(desde, agente.posicion)
        agente.combustible = round(agente.combustible - litros, 4)

    # ------------------------------------------------------------------ eventos

    def registrar_bloqueo(self, agent_id: str) -> None:
        """Registra que un agente no pudo ejecutar un movimiento previsto."""
        if agent_id not in self._agentes:
            raise ValueError(f"agente no registrado: {agent_id}")

        self._eventos.append({
            "tipo": "BLOQUEO",
            "agente": agent_id,
        })

    def registrar_restriccion(self, agent_id: str, regla: str, detalle: str) -> None:
        """Una regla de seguridad cambió una decisión del agente (§10, IEEE 7007)."""
        if agent_id not in self._agentes:
            raise ValueError(f"agente no registrado: {agent_id}")
        if regla not in REGLAS_RESTRICCION:
            raise ValueError(f"regla desconocida: {regla}")
        self._eventos.append({
            "tipo": "RESTRICCION",
            "agente": agent_id,
            "regla": regla,
            "detalle": detalle,
        })

    def registrar_decision(self, evento: dict) -> None:
        """M1: una decisión del despacho aprendido (evento DECISION_DESPACHO; la arma aprendizaje.py)."""
        if evento.get("agente") not in self._agentes:
            raise ValueError(f"agente no registrado: {evento.get('agente')}")
        self._eventos.append({"tipo": "DECISION_DESPACHO", **evento})

    def drenar_eventos(self) -> list[dict]:
        """Entrega los eventos acumulados y vacía la lista interna."""
        eventos = self._eventos
        self._eventos = []
        return eventos

    def descripcion(self) -> dict:
        """Datos estáticos del mundo para el trace. La matriz `rendimiento` (alto × ancho, 0 en servicio
        y obstáculos) va solo si alguna celda da distinto de `grano_por_celda`."""
        descripcion = self._descripcion_sin_rendimiento()
        if self.hileras and self._coberturas:
            # 2.4: cabecera y pasadas (tramos de fila a lo largo de las hileras) para el visor y Unity
            descripcion["cabecera"] = [list(c) for c in sorted(self.cabecera, key=lambda c: (c[1], c[0]))]
            descripcion["pasadas"] = sorted([p.x0, p.y, p.x1] for r in self._coberturas.values() for p in r.pasadas)
        real = getattr(self.config, "real", None)
        if real is not None:  # 2.5: el reloj y la unidad del grano, para métricas en horas y kg y para Unity
            descripcion["segundos_por_tick"] = real["segundos_por_tick"]
            descripcion["unidad_grano"] = "kg"
        if any(v != self.grano_por_celda for v in self._rendimiento.values()):
            descripcion["rendimiento"] = [
                [self._rendimiento.get((x, y), 0) for x in range(self.ancho)] for y in range(self.alto)
            ]
        return descripcion


def duracion_ticks(cantidad: int, tasa: int) -> int:
    """Calcula ceil(cantidad / tasa), con un mínimo de un tick."""
    if type(cantidad) is not int or cantidad < 0:
        raise ValueError("cantidad debe ser un entero no negativo")
    if type(tasa) is not int or tasa <= 0:
        raise ValueError("tasa debe ser un entero positivo")

    return max(1, (cantidad + tasa - 1) // tasa)
