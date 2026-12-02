"""Velocidad según el suelo: el carro va a su velocidad de siempre por camino y más lento entre los surcos ya
cosechados (rastrojo). politica.velocidad_por_suelo (requiere `real`); ver docs/decisiones.md y mundo.ticks_de_paso.
"""

import heapq
import json

import pytest

from harvest_sim import rutas
from harvest_sim.config import cargar_config
from harvest_sim.fichas import cargar_ficha, resolver_real
from harvest_sim.mundo import Mundo

from ayuda_datos import RAIZ

REAL = {"segundos_por_tick": 1.44, "horizonte_s": 72, "jornada_max_s": 28800,
        "cosechadora": "maquinas/jd_s7_700.json", "carro": "maquinas/kinze_1121_jd_8r410.json",
        "cultivo": "maquinas/maiz_el_pueblito.json"}
DERIVADOS = ("capacidad_cosechadora", "capacidad_carro", "tasa_transferencia", "tasa_descarga",
             "grano_por_celda", "max_ticks")


def _escenario(tmp_path, politica: dict, real: bool = True):
    g = json.loads((RAIZ / "config" / "escenario_g_hileras.json").read_text(encoding="utf-8"))
    g.update(nombre="prueba_suelo", mapa=str(RAIZ / "config" / "mapas" / "el_pueblito.json"))
    if real:
        for clave in DERIVADOS:
            g.pop(clave)
        g["real"] = dict(REAL)
    g["politica"] = {**g["politica"], **politica}
    ruta = tmp_path / "escenario.json"
    ruta.write_text(json.dumps(g), encoding="utf-8")
    return ruta


@pytest.fixture(scope="module")
def mundo(tmp_path_factory):
    return Mundo(cargar_config(_escenario(tmp_path_factory.mktemp("suelo"), {"velocidad_por_suelo": True})))


def _celdas(m: Mundo):
    """Un paso a lo largo y uno de través dentro del campo (fuera de la cabecera), uno en la cabecera y un paso de
    una celda de campo a una de camino."""
    campo, cab = m._celdas_campo, m.cabecera
    interior = sorted(c for c in campo - cab if (c[0], c[1] + 1) in campo - cab and (c[0] + 1, c[1]) in campo)
    a = interior[0]
    en_cab = sorted(c for c in cab if (c[0], c[1] + 1) in cab)[0]
    a_camino = sorted((c, v) for c in campo for v in m.vecinos(c) if v in m.celdas_camino)[0]
    return a, en_cab, a_camino


# ---------------------------------------------------------------- fichas y política

def test_ficha_del_carro_da_k_por_suelo():
    k = resolver_real(dict(REAL), 12.0)["ticks_por_celda"]["carro"]
    # camino (la velocidad de siempre, 15/10 km/h) y rastrojo (10/7.5 km/h): un tick más por celda
    assert (k["vacio"], k["cargado"], k["vacio_rastrojo"], k["cargado_rastrojo"]) == (2, 3, 3, 4)


def test_sin_velocidad_de_rastrojo_en_la_ficha_usa_la_de_siempre(tmp_path):
    datos = json.loads((RAIZ / "config" / "maquinas" / "kinze_1121_jd_8r410.json").read_text(encoding="utf-8"))
    datos.pop("velocidad_rastrojo_vacio")
    datos.pop("velocidad_rastrojo_cargado")
    ruta = tmp_path / "carro.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    assert "velocidad_rastrojo_vacio" not in cargar_ficha(ruta).si
    k = resolver_real(dict(REAL, carro=str(ruta)), 12.0)["ticks_por_celda"]["carro"]
    assert (k["vacio_rastrojo"], k["cargado_rastrojo"]) == (k["vacio"], k["cargado"])


def test_politica_valida_la_bandera(tmp_path):
    with pytest.raises(ValueError, match="velocidad_por_suelo requiere la sección real"):
        cargar_config(_escenario(tmp_path, {"velocidad_por_suelo": True}, real=False))
    with pytest.raises(ValueError, match="velocidad_por_suelo debe ser true o false"):
        cargar_config(_escenario(tmp_path, {"velocidad_por_suelo": 1}))


def test_g_real_la_trae_encendida():
    pol = cargar_config(RAIZ / "config" / "escenario_g_real.json").politica
    assert pol["velocidad_por_suelo"] is True and "factor_transversal" not in pol


# ---------------------------------------------------------------- mundo.ticks_de_paso

def test_ticks_de_paso_por_suelo(mundo):
    a, en_cab, (campo, camino) = _celdas(mundo)
    abajo, derecha = (a[0], a[1] + 1), (a[0] + 1, a[1])
    # carro: por camino, su velocidad de siempre
    assert mundo.ticks_de_paso("carro_1", "vacio", campo, camino) == 2
    assert mundo.ticks_de_paso("carro_1", "cargado", campo, camino) == 3
    # sobre el rastrojo, más lento, igual a lo largo que de través a los surcos y en la cabecera
    assert mundo.ticks_de_paso("carro_1", "vacio", a, derecha) == 3
    assert mundo.ticks_de_paso("carro_1", "vacio", a, abajo) == 3
    assert mundo.ticks_de_paso("carro_1", "cargado", a, abajo) == 4
    assert mundo.ticks_de_paso("carro_1", "vacio", en_cab, (en_cab[0], en_cab[1] + 1)) == 3
    # cosechadora: se mueve libre por el rastrojo, sin cambio
    assert mundo.ticks_de_paso("cosechadora_1", "traslado", campo, camino) == 3
    assert mundo.ticks_de_paso("cosechadora_1", "traslado", a, abajo) == 3


def test_costo_de_paso_da_el_minimo_para_la_heuristica(mundo):
    costo, minimo = mundo.costo_de_paso("carro_1", "vacio")
    assert minimo == 2 and callable(costo)
    assert mundo.costo_de_paso("cosechadora_1", "traslado") == (None, None)


def test_sin_bandera_todo_como_antes(tmp_path):
    m = Mundo(cargar_config(_escenario(tmp_path, {})))
    a, _, (campo, camino) = _celdas(m)
    assert m.costo_de_paso("carro_1", "vacio") == (None, None)
    assert m.ticks_de_paso("carro_1", "vacio", campo, camino) == 2
    assert m.ticks_de_paso("carro_1", "vacio", a, (a[0], a[1] + 1)) == 2


def test_la_reserva_de_combustible_cuenta_el_rastrojo(mundo, tmp_path):
    """Con la bandera, la estimación del carro usa el k más lento (rastrojo cargado): nunca se queda corta."""
    sin = Mundo(cargar_config(_escenario(tmp_path, {})))
    assert mundo.combustible_para("carro_1", 10, 0) == pytest.approx(sin.combustible_para("carro_1", 10, 0) * 4 / 3)


# ---------------------------------------------------------------- A* con costo por paso

def _rapido_en_fila_0(desde, hacia):
    """La fila y = 0 es camino (1 tick); el resto, 3 ticks."""
    return 1 if hacia[1] == 0 else 3


def test_astar_prefiere_el_camino_aunque_tenga_mas_celdas():
    """De (0, 1) a (4, 1): derecho son 4 celdas × 3 = 12 ticks; por la fila 0 son 6 celdas, casi todas a 1 tick."""
    plan = rutas.astar_rumbo_tiempo((0, 1), "N", (4, 1), 0, 5, 2, set(), {}, giro90=0, giro180=0,
                                    costo_paso=_rapido_en_fila_0, paso_minimo=1)
    celdas = [c for c, _ in plan]
    assert (2, 0) in celdas
    assert plan[-1][1] < 12


def test_astar_sin_costo_paso_es_el_de_siempre():
    bloqueadas = {(1, 1), (2, 1)}
    reservas = {((2, 0), 2): "otro"}
    assert rutas.astar_rumbo_tiempo((0, 0), "E", (4, 2), 0, 5, 3, bloqueadas, reservas, ticks_por_paso=2) == \
        rutas.astar_rumbo_tiempo((0, 0), "E", (4, 2), 0, 5, 3, bloqueadas, reservas, ticks_por_paso=2,
                                 costo_paso=lambda d, h: 2, paso_minimo=2)


def _dijkstra(origen, rumbo, destino, ancho, alto, bloqueadas, costo, giro90, giro180):
    """Tiempo mínimo sobre (celda, rumbo) sin reservas: el óptimo contra el que se mide el A*."""
    opuesto = {"N": "S", "S": "N", "E": "O", "O": "E"}
    dist = {(origen, rumbo): 0}
    cola = [(0, origen, rumbo)]
    while cola:
        g, celda, r = heapq.heappop(cola)
        if celda == destino:
            return g
        if g > dist[(celda, r)]:
            continue
        sig = [((celda, opuesto[r]), giro180)]
        for nuevo, (dx, dy) in rutas.RUMBOS.items():
            v = (celda[0] + dx, celda[1] + dy)
            if not (0 <= v[0] < ancho and 0 <= v[1] < alto) or v in bloqueadas or nuevo == opuesto[r]:
                continue
            sig.append(((v, nuevo), costo(celda, v) + (0 if nuevo == r else giro90)))
        for estado, d in sig:
            if g + d < dist.get(estado, float("inf")):
                dist[estado] = g + d
                heapq.heappush(cola, (g + d, *estado))
    return None


@pytest.mark.parametrize("destino", [(5, 3), (0, 4), (5, 0), (3, 2)])
def test_astar_con_costos_variables_es_optimo(destino):
    """Con camino en el borde (1 tick), pasos más caros según la dirección y un obstáculo, el A* llega en el tiempo
    mínimo."""
    def costo(desde, hacia):
        if hacia[0] in (0, 5) or hacia[1] == 0:
            return 1
        return 4 if desde[0] == hacia[0] else 2
    bloqueadas = {(2, 1), (2, 2), (3, 3)}
    plan = rutas.astar_rumbo_tiempo((0, 4), "E", destino, 0, 6, 5, bloqueadas, {}, giro90=1, giro180=3,
                                    costo_paso=costo, paso_minimo=1)
    esperado = _dijkstra((0, 4), "E", destino, 6, 5, bloqueadas, costo, 1, 3)
    assert (plan[-1][1] if plan else 0) == esperado
