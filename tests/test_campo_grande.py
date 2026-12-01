"""Plan de costos y flota, F2: campos grandes (100–200 ha) sin atascos entre carros.

Con `real` cada celda dura k ticks, y en el campo generado los carros se cruzan en pasillos de una celda
(el camino perimetral, o rastrojo entre cultivo en pie). Antes de F2, 100 ha con 2+2 y 200 ha con 2+2 se
quedaban trabadas para siempre. Estas pruebas cubren las tres reglas que lo evitan (todas solo con `real`):

1. Un carro en viaje que no encontró ruta (sin reservas después de este tick) cuenta como quieto: los demás
   no planean entrar a su celda en el tick siguiente (`Carro._trabado`).
2. La reserva de desalojo sí reemplaza la del carro reclamado si está pegado (`Mundo.reservar(forzar=...)`).
3. Dos carros de frente: cede el vacío (o el de id mayor) y espera en un refugio fuera de la ruta del otro
   (`Carro._ceder_de_frente`, `Carro._refugio_vigente`).

Las corridas completas de 100 y 200 ha tardan minutos; están en la bitácora (docs/planes/bitacora.md, F2).
"""

import dataclasses
import json

import pytest

from ayuda_datos import RAIZ
from harvest_sim import rutas
from harvest_sim.carro import Carro, EstadoCarro
from harvest_sim.config import cargar_config
from harvest_sim.mundo import Mundo


def _mundo(tmp_path, real=True, carros=2):
    g = json.loads((RAIZ / "config" / "escenario_g_real.json").read_text(encoding="utf-8"))
    g.pop("mapa")
    g.update(nombre="campo_prueba", campo={"largo_m": 300, "ancho_m": 200}, num_cosechadoras=1, num_carros=carros)
    ruta = tmp_path / "escenario.json"
    ruta.write_text(json.dumps(g), encoding="utf-8")
    mundo = Mundo(cargar_config(ruta))
    if not real:
        mundo.config = dataclasses.replace(mundo.config, real=None)  # las reglas nuevas solo leen config.real
    agentes = [Carro(f"carro_{i}", 100) for i in range(1, carros + 1)]
    for agente in agentes:
        mundo.registrar(agente)
    return mundo, agentes


def _viajando(carro, posicion, destino, estado=EstadoCarro.YENDO_A_COSECHADORA, carga=0):
    carro.posicion, carro._destino, carro.estado, carro.carga = posicion, destino, estado, carga


# ---------------------------------------------------------------- 1. carro trabado

def test_un_carro_en_viaje_sin_ruta_cuenta_como_quieto(tmp_path):
    mundo, (c1, c2) = _mundo(tmp_path)
    _viajando(c2, mundo.bodega, (0, 10))
    tick = 100
    mundo.reservar("carro_2", [(mundo.bodega, tick - 1)])  # su última reserva es del tick anterior
    reservas = c1._reservas_de_otros(tick, mundo)
    assert reservas.get((mundo.bodega, tick)) == "ocupada"  # como siempre: está ahí ahora
    for t in range(tick + 1, tick + mundo.horizonte + 2):
        assert reservas.get((mundo.bodega, t)) == "carro_2", f"la bodega debe verse ocupada en el tick {t}"


def test_un_carro_con_ruta_no_se_extiende(tmp_path):
    mundo, (c1, c2) = _mundo(tmp_path)
    _viajando(c2, mundo.bodega, (0, 10))
    tick = 100
    mundo.reservar("carro_2", [(mundo.bodega, tick), ((2, 0), tick + 1)])
    reservas = c1._reservas_de_otros(tick, mundo)
    assert reservas.get((mundo.bodega, tick + 1)) is None
    assert reservas.get(((2, 0), tick + 1)) == "carro_2"


def test_sin_real_no_cambia(tmp_path):
    assert not Carro._trabado("cosechadora_1", "COSECHANDO", {}, 5)
    mundo, (c1, c2) = _mundo(tmp_path, real=False)
    _viajando(c2, mundo.bodega, (0, 10))
    mundo.reservar("carro_2", [(mundo.bodega, 99)])
    assert c1._reservas_de_otros(100, mundo).get((mundo.bodega, 101)) is None


# ---------------------------------------------------------------- 2. desalojo forzado

def test_reservar_con_forzar_reemplaza_la_reserva_de_otro(tmp_path):
    mundo, _ = _mundo(tmp_path)
    mundo.reservar("carro_2", [((0, 5), 10), ((0, 5), 11)])
    mundo.reservar("carro_1", [((0, 4), 10), ((0, 5), 10), ((0, 5), 11)])
    assert mundo.reservas()[((0, 5), 10)] == "carro_2", "sin forzar gana quien reservó primero"
    mundo.reservar("carro_1", [((0, 4), 10), ((0, 5), 10), ((0, 5), 11)], forzar=frozenset({((0, 5), 10), ((0, 5), 11)}))
    assert mundo.reservas()[((0, 5), 10)] == mundo.reservas()[((0, 5), 11)] == "carro_1"


def test_el_desalojo_de_un_carro_pegado_se_reserva(tmp_path):
    mundo, (c1, c2) = _mundo(tmp_path)
    _viajando(c1, (0, 4), mundo.bodega, EstadoCarro.YENDO_A_BODEGA, carga=50)
    _viajando(c2, (0, 5), (0, 12))
    mundo.reservar("carro_2", [((0, 5), t) for t in range(10, 20)])
    c1._desalojo = (0, 5)
    c1._reservar_a(10, mundo)
    assert mundo.reservas()[((0, 5), 10)] == "carro_1"


# ---------------------------------------------------------------- 3. de frente en un pasillo

def _de_frente(tmp_path):
    """carro_1 cargado sube por el camino del oeste (x = 0) hacia la bodega; carro_2 vacío baja por él."""
    mundo, (c1, c2) = _mundo(tmp_path)
    _viajando(c1, (0, 8), mundo.bodega, EstadoCarro.YENDO_A_BODEGA, carga=50)
    _viajando(c2, (0, 7), (0, 14))
    return mundo, c1, c2


def _espacial(carro, mundo):
    return rutas.bfs(carro.posicion, carro._destino, mundo.ancho, mundo.alto,
                     carro._bloqueadas(mundo) | carro._obstaculos(mundo))


def test_el_camino_del_oeste_es_un_pasillo(tmp_path):
    mundo, c1, c2 = _de_frente(tmp_path)
    bloqueadas = c2._bloqueadas(mundo)
    libres = [v for v in mundo.vecinos(c2.posicion) if v not in bloqueadas]
    assert sorted(libres) == [(0, 6), (0, 8)], "solo hay adelante y atrás: no se pueden rebasar"


def test_cede_el_vacio_y_espera_fuera_de_la_ruta_del_otro(tmp_path):
    mundo, c1, c2 = _de_frente(tmp_path)
    c1._ceder_de_frente(mundo, c1._bloqueadas(mundo) | c1._obstaculos(mundo), _espacial(c1, mundo))
    assert c1._refugio is None, "el cargado no cede"
    c2._ceder_de_frente(mundo, c2._bloqueadas(mundo) | c2._obstaculos(mundo), _espacial(c2, mundo))
    assert c2._refugio is not None
    otro, refugio, _ = c2._refugio
    assert otro == "carro_1"
    assert refugio not in _espacial(c1, mundo) and refugio != mundo.bodega
    assert c2._refugio_vigente(mundo) == refugio


def test_iguales_cede_el_de_id_mayor(tmp_path):
    mundo, c1, c2 = _de_frente(tmp_path)
    c1.carga = 0
    c1._ceder_de_frente(mundo, c1._bloqueadas(mundo) | c1._obstaculos(mundo), _espacial(c1, mundo))
    assert c1._refugio is None
    c2._ceder_de_frente(mundo, c2._bloqueadas(mundo) | c2._obstaculos(mundo), _espacial(c2, mundo))
    assert c2._refugio is not None


def test_el_refugio_se_suelta_cuando_ya_se_cruzaron(tmp_path):
    mundo, c1, c2 = _de_frente(tmp_path)
    c2._ceder_de_frente(mundo, c2._bloqueadas(mundo) | c2._obstaculos(mundo), _espacial(c2, mundo))
    _, refugio, _ = c2._refugio
    c2.posicion = refugio
    c1.posicion = (0, 8)
    assert c2._refugio_vigente(mundo) == refugio, "el otro todavía no pasa"
    c1.posicion = mundo.bodega
    c1.estado = EstadoCarro.DESCARGANDO
    assert c2._refugio_vigente(mundo) is None, "el otro ya llegó y dejó de viajar"
    assert c2._refugio is None


def test_sin_real_no_cede(tmp_path):
    mundo, (c1, c2) = _mundo(tmp_path, real=False)
    _viajando(c1, (0, 8), mundo.bodega, EstadoCarro.YENDO_A_BODEGA, carga=50)
    _viajando(c2, (0, 7), (0, 14))
    c2._ceder_de_frente(mundo, c2._bloqueadas(mundo) | c2._obstaculos(mundo), _espacial(c2, mundo))
    assert c2._refugio is None


# ---------------------------------------------------------------- distancia fija (cosechadora)

@pytest.mark.parametrize("agente", ["cosechadora_1", "carro_1"])
def test_distancia_fija_es_la_del_bfs(tmp_path, agente):
    mundo, _ = _mundo(tmp_path)
    fijas = mundo.bloqueadas_fijas(agente)
    destino = mundo.base_de("cosechadora_1")
    for origen in [(0, 5), (10, 1), (24, 17), mundo.bodega, destino, (5, 5)]:
        ruta = rutas.bfs(origen, destino, mundo.ancho, mundo.alto, fijas)
        assert mundo.distancia_fija(agente, origen, destino) == (None if ruta is None else len(ruta))


def test_cede_el_que_espera_entrar_a_donde_esta_el_otro(tmp_path):
    """100 ha con 4+3: un carro vacío trata de salir de la bodega y los dos cargados que esperan entrar le tapan
    las dos salidas. Cede el cargado de enfrente (su destino es la celda del otro), aunque vaya cargado."""
    mundo, (c1, c2) = _mundo(tmp_path)
    salida = (2, 0)
    _viajando(c1, salida, mundo.bodega, EstadoCarro.YENDO_A_BODEGA, carga=50)
    _viajando(c2, mundo.bodega, mundo.base_de("carro_2"), EstadoCarro.REGRESANDO_A_BASE)
    assert _espacial(c2, mundo)[0] == salida, "el vacío sale por la celda del cargado"
    c2._ceder_de_frente(mundo, c2._bloqueadas(mundo) | c2._obstaculos(mundo), _espacial(c2, mundo))
    assert c2._refugio is None, "el que sale no cede"
    c1._ceder_de_frente(mundo, c1._bloqueadas(mundo) | c1._obstaculos(mundo), _espacial(c1, mundo))
    assert c1._refugio is not None and c1._refugio[1] not in _espacial(c2, mundo)
