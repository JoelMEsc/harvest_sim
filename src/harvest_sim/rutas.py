"""Rutas: BFS y reglas de movimiento sobre el grid.  [Oswaldo]

Funciones puras (sin estado, sin importar Mundo ni agentes) para poder probarlas
solas. Mundo.vecinos y Mundo.ruta_bfs delegan aquí.

Especificación primera entrega: §4.2 (conflictos de celda) y §5.2 (BFS y celda objetivo
del carro). Segunda entrega: §5 (reservas espacio-tiempo), §7 (costo de la oferta) y §10
(restricciones registradas).

Convención de tiempo de las rutas en el tiempo: una entrada (celda, t) es dónde está el
agente AL FINAL del tick t. En el paso del tick t el agente está en (pos, t - 1), así que
llama bfs_tiempo(pos, destino, t - 1, ...) y el primer elemento es la celda donde termina
el tick t.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable

Celda = tuple[int, int]  # (x, y); origen arriba a la izquierda, y crece hacia abajo
PasoEnTiempo = tuple[Celda, int]  # (celda, tick)
Reservas = dict[PasoEnTiempo, str]  # {(celda, tick): agent_id}

HORIZONTE = 10  # ticks en que cuentan las reservas (§5)

# Desplazamientos en el orden fijo N, E, S, O. Como y crece hacia abajo, el norte es y - 1.
# Este orden es el que hace deterministas a vecinos(), bfs() y los desempates.
DIRECCIONES: tuple[Celda, ...] = ((0, -1), (1, 0), (0, 1), (-1, 0))


def vecinos(celda: Celda, ancho: int, alto: int) -> list[Celda]:
    """Vecindad de 4 en el orden N, E, S, O, solo celdas dentro del mapa (R1, R2)."""
    x, y = celda
    resultado = []
    for dx, dy in DIRECCIONES:
        nx, ny = x + dx, y + dy
        if 0 <= nx < ancho and 0 <= ny < alto:
            resultado.append((nx, ny))
    return resultado


def bfs(origen: Celda, destino: Celda, ancho: int, alto: int, bloqueadas: set[Celda]) -> list[Celda] | None:
    """Ruta más corta, determinista (expande vecinos en orden N, E, S, O).

    Devuelve la lista de celdas SIN el origen y CON el destino; [] si origen == destino;
    None si no existe ruta. Nunca pasa por celdas de `bloqueadas`: si el destino está
    bloqueado (por ejemplo, ocupado por otro agente), no hay ruta y devuelve None.
    El origen nunca se considera bloqueado (es donde ya está el agente).
    """
    if origen == destino:
        return []
    if destino in bloqueadas:
        return None

    # padre[c] = celda desde la que se descubrió c; sirve también como "visitadas".
    padre: dict[Celda, Celda | None] = {origen: None}
    fila: deque[Celda] = deque([origen])

    # Vecinos en línea (mismo orden N, E, S, O que vecinos()): la llamada a vecinos() era la mitad del costo
    # del BFS en campos grandes (F2).
    popleft, append = fila.popleft, fila.append
    while fila:
        actual = popleft()
        x, y = actual
        for siguiente in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
            if siguiente in padre or siguiente in bloqueadas:
                continue
            sx, sy = siguiente
            if not (0 <= sx < ancho and 0 <= sy < alto):
                continue
            padre[siguiente] = actual
            if siguiente == destino:
                return _reconstruir(padre, destino)
            append(siguiente)

    return None


def _reconstruir(padre: dict[Celda, Celda | None], destino: Celda) -> list[Celda]:
    """Recorre los padres desde el destino hasta el origen y voltea la lista (sin el origen)."""
    ruta = []
    celda: Celda | None = destino
    while padre[celda] is not None:
        ruta.append(celda)
        celda = padre[celda]
    ruta.reverse()
    return ruta


def elegir_celda_objetivo(
    origen: Celda,
    objetivo: Celda,
    ancho: int,
    alto: int,
    bloqueadas: set[Celda],
    evitar: set[Celda],
) -> Celda | None:
    """Celda vecina de `objetivo` donde se estaciona el carro (§5.2).

    Orden de decisión:
      1. Excluir celdas fuera del mapa, bloqueadas (bodega, ocupadas por otros agentes).
      2. Excluir las de `evitar` (la siguiente celda de la serpentina), salvo que sea
         la única opción.
      3. Elegir la de menor distancia BFS desde `origen`.
      4. Desempate: orden N, E, S, O.
    Devuelve None si ninguna celda es alcanzable.

    Las distancias se miden con `bloqueadas` más la propia celda `objetivo` (ahí está
    la cosechadora, así que el carro no puede cruzarla). "Única opción" se entiende
    como "única alcanzable": si ninguna celda fuera de `evitar` tiene ruta, se usa
    una de `evitar`.
    """
    bloqueadas_ruta = bloqueadas | {objetivo}

    preferida: tuple[int, Celda] | None = None  # (distancia, celda) fuera de `evitar`
    respaldo: tuple[int, Celda] | None = None  # (distancia, celda) dentro de `evitar`

    # vecinos() ya viene en orden N, E, S, O: con "<" estricto, a igual distancia
    # se queda la primera que se vio, que es el desempate del paso 4.
    for candidata in vecinos(objetivo, ancho, alto):
        if candidata in bloqueadas:
            continue
        ruta = bfs(origen, candidata, ancho, alto, bloqueadas_ruta)
        if ruta is None:
            continue
        distancia = len(ruta)
        if candidata in evitar:
            if respaldo is None or distancia < respaldo[0]:
                respaldo = (distancia, candidata)
        elif preferida is None or distancia < preferida[0]:
            preferida = (distancia, candidata)

    if preferida is not None:
        return preferida[1]
    if respaldo is not None:
        return respaldo[1]
    return None


def siguiente_paso(
    pos: Celda,
    ruta: list[Celda],
    destino: Celda,
    ancho: int,
    alto: int,
    ocupadas: set[Celda],
    bloqueadas_fijas: set[Celda],
) -> tuple[Celda | None, list[Celda]]:
    """Un paso de movimiento con resolución de conflictos (§4.2).

    - Si la siguiente celda de `ruta` está libre: devuelve (esa celda, ruta restante).
    - Si está en `ocupadas`: recalcula con BFS tratando `ocupadas | bloqueadas_fijas`
      como bloqueadas y da el primer paso de la nueva ruta.
    - Si no hay ruta: devuelve (None, ruta) -> el agente espera un tick.

    Casos de borde:
    - Si `pos == destino` devuelve (None, []): ya llegó y no hay nada que mover. El
      agente debe revisar si llegó ANTES de pedir un paso; ese (None, []) no es un bloqueo.
    - Si `ruta` viene vacía, o su primera celda no es vecina de `pos` (ruta vieja),
      se recalcula igual que con una celda ocupada.
    No modifica `ruta`: siempre devuelve una lista nueva.
    """
    if pos == destino:
        return None, []

    if ruta and ruta[0] in vecinos(pos, ancho, alto):
        siguiente = ruta[0]
        if siguiente not in ocupadas and siguiente not in bloqueadas_fijas:
            return siguiente, list(ruta[1:])

    nueva = bfs(pos, destino, ancho, alto, ocupadas | bloqueadas_fijas)
    if not nueva:
        return None, list(ruta)
    return nueva[0], nueva[1:]


# ============================================================ segunda entrega


def distancias(origen: Celda, ancho: int, alto: int, bloqueadas: set[Celda]) -> dict[Celda, int]:
    """Distancia BFS (en pasos) desde `origen` a cada celda alcanzable, sin pasar por `bloqueadas`.

    El origen vale 0 y nunca se considera bloqueado. Mismo orden N, E, S, O que `bfs`.
    """
    dist: dict[Celda, int] = {origen: 0}
    fila: deque[Celda] = deque([origen])
    popleft, append = fila.popleft, fila.append
    while fila:
        actual = popleft()
        x, y = actual
        d = dist[actual] + 1
        for siguiente in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
            if siguiente in dist or siguiente in bloqueadas:
                continue
            sx, sy = siguiente
            if not (0 <= sx < ancho and 0 <= sy < alto):
                continue
            dist[siguiente] = d
            append(siguiente)
    return dist


def bfs_tiempo(
    origen: Celda,
    destino: Celda,
    tick: int,
    ancho: int,
    alto: int,
    bloqueadas: set[Celda],
    reservas: Reservas,
    horizonte: int = HORIZONTE,
    permanencia: int | None = None,
) -> list[PasoEnTiempo] | None:
    """Ruta en espacio-tiempo desde (origen, tick) hasta `destino` (§5, idea de A* cooperativo).

    Cada paso es esperar en la celda o moverse a un vecino; se expande en el orden fijo
    esperar, N, E, S, O (determinista). Mientras t <= tick + horizonte:
      - nunca usa una (celda, t) de `reservas` (reservadas por OTROS agentes: el que llama
        pasa mundo.reservas(excepto=su_id));
      - nunca se intercambia: si otro tiene (c2, t) y (c1, t + 1), no va de c1 a c2 entre t y t + 1;
      - solo llega al destino en un tick t si nadie más lo tiene reservado durante los
        `permanencia` ticks siguientes (el tiempo que se va a quedar ahí, por ejemplo lo que
        dura la descarga en la bodega). None = el resto del horizonte (se estaciona).
    Después del horizonte las reservas ya no cuentan: la búsqueda sigue como BFS normal
    (sin esperas), pero siempre sin pasar por `bloqueadas`.

    Devuelve [(celda, t), ...] sin el origen y con el destino (un elemento por tick, así que
    las esperas aparecen como la misma celda repetida); [] si origen == destino; None si el
    destino está bloqueado o no hay ruta. Siempre termina: hay a lo más celdas × (horizonte + 1)
    estados con tiempo, más uno por celda después del horizonte.
    """
    return _bfs_tiempo(
        origen, destino, tick, ancho, alto, bloqueadas, reservas, horizonte, True, permanencia
    )


def _bfs_tiempo(
    origen: Celda,
    destino: Celda,
    tick: int,
    ancho: int,
    alto: int,
    bloqueadas: set[Celda],
    reservas: Reservas,
    horizonte: int,
    evitar_intercambio: bool,
    permanencia: int | None = None,
) -> list[PasoEnTiempo] | None:
    """bfs_tiempo con el chequeo de intercambio opcional (apagarlo solo sirve a clasificar_desvio)."""
    if origen == destino:
        return []
    if destino in bloqueadas:
        return None

    limite = tick + horizonte
    # Ticks (dentro del horizonte) en que otro agente tiene el destino.
    ocupado_destino = sorted(t for (celda, t) in reservas if celda == destino and tick < t <= limite)

    def puede_quedarse(t_llegada: int) -> bool:
        hasta = limite if permanencia is None else t_llegada + permanencia
        return not any(t_llegada < t <= hasta for t in ocupado_destino)

    def clave(celda: Celda, t: int) -> tuple[Celda, int | None]:
        # Después del horizonte el tiempo ya no importa: un solo estado por celda.
        return (celda, t) if t <= limite else (celda, None)

    padre: dict[tuple[Celda, int | None], PasoEnTiempo | None] = {clave(origen, tick): None}
    fila: deque[PasoEnTiempo] = deque([(origen, tick)])

    popleft, append = fila.popleft, fila.append
    while fila:
        celda, t = popleft()
        t_sig = t + 1
        con_reservas = t_sig <= limite
        x, y = celda
        # Esperar solo tiene sentido mientras haya reservas que esquivar. Vecinos en línea, orden N, E, S, O.
        cerca = ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y))
        opciones = ((celda,) + cerca) if con_reservas else cerca

        for siguiente in opciones:
            if siguiente in bloqueadas:
                continue
            sx, sy = siguiente
            if not (0 <= sx < ancho and 0 <= sy < alto):
                continue
            k = clave(siguiente, t_sig)
            if k in padre:
                continue
            if con_reservas:
                if (siguiente, t_sig) in reservas:
                    continue
                if evitar_intercambio and siguiente != celda:
                    otro = reservas.get((siguiente, t))
                    if otro is not None and reservas.get((celda, t_sig)) == otro:
                        continue
            padre[k] = (celda, t)
            if siguiente == destino and puede_quedarse(t_sig):
                return _reconstruir_tiempo(padre, (siguiente, t_sig), clave)
            append((siguiente, t_sig))

    return None


def _reconstruir_tiempo(padre, final: PasoEnTiempo, clave) -> list[PasoEnTiempo]:
    """Sigue los padres desde el estado final hasta el origen (que no se incluye)."""
    ruta: list[PasoEnTiempo] = []
    estado: PasoEnTiempo | None = final
    while estado is not None:
        ruta.append(estado)
        estado = padre[clave(*estado)]
    ruta.pop()  # el origen
    ruta.reverse()
    return ruta


def reservas_de_ruta(
    origen: Celda,
    ruta: list[PasoEnTiempo],
    tick: int,
    horizonte: int = HORIZONTE,
    permanencia: int | None = None,
) -> list[PasoEnTiempo]:
    """Lo que el agente reserva con mundo.reservar: (origen, tick), los pasos de `ruta` hasta
    tick + horizonte y, si la ruta termina antes, su celda final repetida:
      - permanencia None: hasta tick + horizonte (se estaciona ahí);
      - permanencia k: los k ticks siguientes a la llegada COMPLETOS, aunque pasen del horizonte.
        Es una estancia corta y conocida (la descarga); si se cortara en el horizonte, otro
        agente podría reservar el destino justo en el hueco, cuando este todavía lo ocupa.
    Con ruta == [] reserva quedarse en `origen`: así un agente quieto (en su base, esperando la
    transferencia) también se reserva.
    """
    limite = tick + horizonte
    resultado = [(origen, tick)] + [(celda, t) for celda, t in ruta if tick < t <= limite]
    celda_final, t_final = resultado[-1]
    llego = not ruta or ruta[-1][1] <= limite
    if permanencia is None or not llego:
        hasta = limite
    else:
        hasta = t_final + permanencia
    resultado.extend((celda_final, t) for t in range(t_final + 1, hasta + 1))
    return resultado


def estimar_costo(
    desde: Celda, ticks_ocupado: int, hacia: Celda, ancho: int, alto: int, bloqueadas: set[Celda]
) -> int | None:
    """Costo de la oferta de un carro (§7): ticks_ocupado + distancia BFS desde `desde` hasta
    la celda vecina de `hacia` más cercana (no se puede pasar por `hacia`: ahí está la
    cosechadora). 0 pasos si `desde` ya es vecina. None si ninguna vecina libre es alcanzable.
    """
    dist = distancias(desde, ancho, alto, bloqueadas | {hacia})
    candidatas = [dist[v] for v in vecinos(hacia, ancho, alto) if v not in bloqueadas and v in dist]
    if not candidatas:
        return None
    return ticks_ocupado + min(candidatas)


# Reglas del §10 que puede activar una ruta.
R3_CELDA_OCUPADA = "R3_celda_ocupada"
R4_INTERCAMBIO = "R4_intercambio"
R10_OBSTACULO = "R10_obstaculo"


def clasificar_desvio(
    origen: Celda,
    destino: Celda,
    tick: int,
    ancho: int,
    alto: int,
    bloqueadas: set[Celda],
    obstaculos: set[Celda],
    reservas: Reservas,
    horizonte: int = HORIZONTE,
    permanencia: int | None = None,
) -> list[str]:
    """Qué reglas del §10 alargaron la ruta de `origen` a `destino` (para el evento RESTRICCION).

    Compara cuánto tarda en llegar en cuatro versiones del problema:
      - R10_obstaculo: la ruta con obstáculos es más larga que sin ellos;
      - R3_celda_ocupada: las reservas de otros la alargan (esperar o rodear);
      - R4_intercambio: prohibir el intercambio la alarga todavía más.
    `bloqueadas` ya incluye los `obstaculos`. Devuelve las reglas en ese orden, o [] si la ruta
    es la más corta posible o si no hay ruta (eso es un bloqueo, no un desvío).
    """
    ruta = bfs_tiempo(origen, destino, tick, ancho, alto, bloqueadas, reservas, horizonte, permanencia)
    if ruta is None:
        return []
    # Salidas tempranas (F2), con el mismo resultado: ninguna ruta es más corta que la distancia Manhattan, y
    # len(ruta) >= len(con_intercambio) >= len(espacial) (cada versión relaja una restricción de la anterior).
    manhattan = abs(origen[0] - destino[0]) + abs(origen[1] - destino[1])
    if len(ruta) == manhattan:
        return []
    espacial = bfs(origen, destino, ancho, alto, bloqueadas)
    if espacial is None:
        return []

    reglas = []
    if len(espacial) > manhattan:
        sin_obstaculos = bfs(origen, destino, ancho, alto, bloqueadas - obstaculos)
        if sin_obstaculos is not None and len(espacial) > len(sin_obstaculos):
            reglas.append(R10_OBSTACULO)
    if len(ruta) == len(espacial):
        return reglas

    con_intercambio = _bfs_tiempo(
        origen, destino, tick, ancho, alto, bloqueadas, reservas, horizonte, False, permanencia
    )
    if con_intercambio is not None and len(con_intercambio) > len(espacial):
        reglas.append(R3_CELDA_OCUPADA)
    if con_intercambio is None or len(ruta) > len(con_intercambio):
        reglas.append(R4_INTERCAMBIO)
    return reglas


# --- A* con rumbo (plan de hileras y rutas, fase H4) ---------------------------------------------------------------

RUMBOS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "O": (-1, 0)}
_DELTA_A_RUMBO = {v: k for k, v in RUMBOS.items()}
_OPUESTO = {"N": "S", "S": "N", "E": "O", "O": "E"}


def astar_rumbo_tiempo(
    origen: Celda,
    rumbo: str,
    destino: Celda,
    tick: int,
    ancho: int,
    alto: int,
    bloqueadas: set[Celda],
    reservas: Reservas,
    giro90: int = 1,
    giro180: int = 4,
    horizonte: int = HORIZONTE,
    permanencia: int | None = None,
    ticks_por_paso: int = 1,
    ya_esperado: int = 0,
    costo_paso: Callable[[Celda, Celda], int] | None = None,
    paso_minimo: int | None = None,
) -> list[PasoEnTiempo] | None:
    """Ruta en espacio-tiempo con rumbo, para máquinas con radio de giro (A* sobre (celda, rumbo, tick)).

    Es la idea de Hybrid A* / *state lattice* llevada a la cuadrícula: el estado incluye hacia dónde apunta la
    máquina y cambiar de rumbo cuesta tiempo, en lugar del BFS donde voltear es gratis:
    - seguir derecho a la celda de enfrente: 1 tick;
    - girar 90° y pasar a la celda de un lado: `giro90` ticks girando en su celda y 1 de avance;
    - dar media vuelta (vuelta en K) sin moverse: `giro180` ticks en su celda; después queda al revés;
    - esperar: 1 tick (solo dentro del horizonte, para dejar pasar a otros).
    Mientras t <= tick + horizonte respeta las reservas de los demás (cada tick que ocupa una celda debe estar
    libre) y no se intercambia con nadie, igual que `bfs_tiempo`. Después del horizonte el tiempo deja de
    importar y sigue como Dijkstra sobre (celda, rumbo). Heurística: distancia Manhattan (admisible: cada
    celda cuesta al menos un tick). Determinista: desempata por (f, t, orden N, E, S, O).

    G realista (R2): con `ticks_por_paso` = k > 1 avanzar a una celda vecina dura k ticks (k − 1 en su celda y
    el último ya en la vecina); girar 90° dura giro90 + k. El primer avance desde el origen descuenta los
    `ya_esperado` ticks que la máquina ya lleva en su celda (mínimo 1). Con k = 1 es el A* de siempre.

    Costo por suelo y dirección: con `costo_paso(celda, vecina)` cada avance dura lo que diga esa función (por
    ejemplo menos por camino y más al cruzar los surcos) en lugar del `ticks_por_paso` fijo; `paso_minimo` es su
    menor valor posible y sustituye a k en la heurística para que siga siendo admisible. El descuento de
    `ya_esperado` y el giro de 90° (giro90 + avance) se aplican igual. Sin `costo_paso`, todo como antes.

    Devuelve [(celda, t), ...] un elemento por tick, sin el origen y con el destino (las esperas y los giros
    aparecen como la misma celda repetida); [] si origen == destino; None si no hay ruta."""
    import heapq

    if origen == destino:
        return []
    if destino in bloqueadas:
        return None
    limite = tick + horizonte
    ocupado_destino = sorted(t for (celda, t) in reservas if celda == destino and tick < t <= limite)

    def puede_quedarse(t_llegada: int) -> bool:
        hasta = limite if permanencia is None else t_llegada + permanencia
        return not any(t_llegada < t <= hasta for t in ocupado_destino)

    # Ticks reservados por celda (F2): casi todas las celdas no tienen ninguno, así que revisar si una celda está
    # libre no exige recorrer sus ticks uno por uno.
    reservadas: dict[Celda, list[int]] = {}
    for (c, t_r) in reservas:
        reservadas.setdefault(c, []).append(t_r)

    # Con costos por paso la meta se acepta al sacarla de la cola (el A* clásico: así es óptimo); sin ellos se
    # conserva la regla de siempre, que la acepta al generarla (puede dar un tick de más tras un giro, pero cambiarla
    # movería las rutas de los escenarios que ya existen).
    meta_al_sacar = usa_costo = costo_paso is not None
    kmin = max(1, paso_minimo if paso_minimo is not None else 1) if usa_costo else ticks_por_paso

    def h(celda: Celda) -> int:
        # admisible: cada avance cuesta al menos kmin ticks, salvo el primero (al menos 1); con kmin = 1, Manhattan
        d = abs(celda[0] - destino[0]) + abs(celda[1] - destino[1])
        return max(0, kmin * d - (kmin - 1))

    def clave(celda: Celda, r: str, t: int):
        return (celda, r, t) if t <= limite else (celda, r, None)

    inicio = (origen, rumbo, tick)
    padre: dict = {clave(*inicio): None}
    costo = {clave(*inicio): 0}
    cola = [(h(origen), tick, 0, origen, rumbo)]
    contador = 0
    # F2: el bucle va en línea (heurística, clave y reservas) porque es la parte más cara de una corrida grande.
    # Es el mismo algoritmo, con el mismo orden de acciones y los mismos desempates.
    destino_x, destino_y = destino
    k_paso = ticks_por_paso
    k_h, resta_h = kmin, kmin - 1  # heurística admisible (= h); sin costo_paso, kmin = ticks_por_paso
    paso_inicio = max(1, ticks_por_paso - ya_esperado)
    giro90_mas = giro90 + ticks_por_paso
    heappop, heappush = heapq.heappop, heapq.heappush
    reservas_get = reservas.get
    reservadas_get = reservadas.get
    # rumbo -> (rumbo, (dx, dy)) en orden N, E, S, O, sin el opuesto (no se avanza en reversa)
    vecindad = {r0: tuple((nr, RUMBOS[nr]) for nr in ("N", "E", "S", "O") if nr != _OPUESTO[r0]) for r0 in RUMBOS}
    while cola:
        _, t, _, celda, r = heappop(cola)
        dentro = t <= limite
        estado = (celda, r, t) if dentro else (celda, r, None)
        g_estado = costo[estado]
        if t - tick > g_estado:
            # Entrada obsoleta: este estado ya se expandió con menor costo (solo pasa después del horizonte,
            # donde la clave no lleva el tick). Expandirla no agregaría nada: todos sus sucesores se podan.
            continue
        if meta_al_sacar and celda == destino and estado != clave(*inicio) and puede_quedarse(t):
            return _reconstruir_rumbo(padre, estado, origen, tick)
        cx, cy = celda
        # ticks de un avance desde este estado (k, o menos si es el origen y ya llevaba tiempo en su celda)
        es_inicio = t == tick and celda == origen and r == rumbo
        if es_inicio:
            paso, giro_lado = paso_inicio, giro90 + paso_inicio
        else:
            paso, giro_lado = k_paso, giro90_mas
        con_reservas = t + 1 <= limite
        acciones: list[tuple[Celda, str, int]] = []  # (celda destino, rumbo nuevo, ticks)
        if con_reservas:
            acciones.append((celda, r, 1))  # esperar
        for nr, (dx, dy) in vecindad[r]:
            vx, vy = cx + dx, cy + dy
            if not (0 <= vx < ancho and 0 <= vy < alto):
                continue
            vecino = (vx, vy)
            if vecino in bloqueadas:
                continue
            if usa_costo:
                # costo por suelo: el avance dura lo que diga costo_paso (con el descuento del origen)
                p = costo_paso(celda, vecino)
                if es_inicio:
                    p = max(1, p - ya_esperado)
                acciones.append((vecino, nr, p if nr == r else giro90 + p))
            else:
                acciones.append((vecino, nr, paso if nr == r else giro_lado))
        acciones.append((celda, _OPUESTO[r], giro180))  # vuelta en K
        for siguiente, nuevo, dur in acciones:
            t_sig = t + dur
            if con_reservas:
                # mientras gira (o espera) sigue en su celda; el último tick ya está en `siguiente`
                if dur > 1:
                    ticks = reservadas_get(celda)
                    if ticks:
                        hasta = min(t + dur - (0 if siguiente == celda else 1), limite)
                        desde = t + 1
                        if any(desde <= t_r <= hasta for t_r in ticks):
                            continue
                if t_sig <= limite:
                    ticks = reservadas_get(siguiente)
                    if ticks and t_sig in ticks:
                        continue
                if siguiente != celda:
                    otro = reservas_get((siguiente, t_sig - 1))
                    if otro is not None and reservas_get((celda, t_sig)) == otro:
                        continue
            k = (siguiente, nuevo, t_sig) if t_sig <= limite else (siguiente, nuevo, None)
            g = g_estado + dur
            previo = costo.get(k)
            if previo is not None and previo <= g:
                continue
            costo[k] = g
            padre[k] = (estado, siguiente, t_sig, dur)
            if not meta_al_sacar and siguiente == destino and puede_quedarse(t_sig):
                return _reconstruir_rumbo(padre, k, origen, tick)
            contador += 1
            d = abs(siguiente[0] - destino_x) + abs(siguiente[1] - destino_y)
            hs = k_h * d - resta_h
            heappush(cola, (g + (hs if hs > 0 else 0), t_sig, contador, siguiente, nuevo))
    return None


def _reconstruir_rumbo(padre: dict, final, origen: Celda, tick: int) -> list[PasoEnTiempo]:
    """Plan tick por tick: cada acción de `dur` ticks ocupa su celda de origen dur − 1 ticks y luego avanza."""
    acciones = []
    k = final
    while padre[k] is not None:
        anterior, celda, t_sig, dur = padre[k]
        acciones.append((anterior, celda, t_sig, dur))
        k = anterior
    acciones.reverse()
    plan: list[PasoEnTiempo] = []
    actual = origen
    t = tick
    for _, celda, t_sig, dur in acciones:
        for _ in range(dur - 1):
            t += 1
            plan.append((actual, t))
        t += 1
        plan.append((celda, t))
        actual = celda
    return plan


def opuesto(rumbo: str | None) -> str | None:
    """El rumbo contrario (E↔O, N↔S); None si no hay rumbo."""
    return _OPUESTO.get(rumbo)


def empieza_media_vuelta(rumbo_antes: str, rumbo_ahora: str, giro: tuple[str, int] | None) -> bool:
    """¿En este tick empezó una media vuelta en K (según `progreso_de_giro`)? Sí si es el primer tick de un giro
    hacia el rumbo opuesto, o si ya quedó volteada en un solo tick (vuelta en K de un tick)."""
    opuesto = _OPUESTO.get(rumbo_antes)
    if opuesto is None:
        return False
    return (giro is not None and giro[0] == opuesto and giro[1] == 1) or (giro is None and rumbo_ahora == opuesto)


def anunciar_media_vuelta(agente, rumbo_antes: str, mundo, carro: bool) -> None:
    """Si `agente` acaba de empezar una vuelta en K, deja su curva en el log (TRAYECTORIA «vuelta», 2.4) para que
    Unity la anime (adelante, reversa, adelante) en vez de voltear la máquina en su celda."""
    if not empieza_media_vuelta(rumbo_antes, agente.orientacion, getattr(agente, "_giro", None)):
        return
    trayectoria = getattr(mundo, "trayectoria_vuelta_k", None)
    if not callable(trayectoria):
        return
    puntos = trayectoria(agente.posicion, rumbo_antes, carro=carro)
    if len(puntos) >= 2:
        mundo.registrar_trayectoria(agente.agent_id, "vuelta", puntos, max(1, mundo.costos_de_giro(carro=carro)[1]))


def progreso_de_giro(
    posicion: Celda,
    rumbo: str,
    plan: list[PasoEnTiempo],
    giro90: int,
    giro180: int,
    giro: tuple[str, int] | None,
) -> tuple[str, tuple[str, int] | None]:
    """Avance de un giro en el sitio (hileras). Si en este tick la máquina se queda en su celda (`plan[0]`) y su
    siguiente movimiento va hacia otro rumbo, este tick cuenta como parte del giro; cuando acumula los ticks del
    giro (`giro90` o `giro180` para media vuelta) queda apuntando al rumbo nuevo. Sin esto, al replanear la
    máquina empezaba el giro desde cero cada tick y nunca salía. Devuelve (rumbo, giro pendiente o None)."""
    if not plan or plan[0][0] != posicion:
        return rumbo, None
    siguiente = next((celda for celda, _ in plan if celda != posicion), None)
    if siguiente is None:
        return rumbo, giro
    nuevo = _DELTA_A_RUMBO.get((siguiente[0] - posicion[0], siguiente[1] - posicion[1]))
    if nuevo is None or nuevo == rumbo:
        return rumbo, None
    necesarios = giro180 if nuevo == _OPUESTO[rumbo] else giro90
    hechos = giro[1] + 1 if giro is not None and giro[0] == nuevo else 1
    if hechos >= necesarios:
        return nuevo, None
    return rumbo, (nuevo, hechos)
