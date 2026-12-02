"""Comandos de una sesión en vivo que cambian el resultado (plan de tiempo real, D2).

Se aplican al inicio de un tick (`Simulacion._aplicar_comandos`), antes de entregar los mensajes, y
quedan en el trace como eventos `COMANDO` y en `config.comandos` para repetir la corrida.

- `estrategia` `{"nombre"}`: una de las 4 de coordinación (`datos.experimentos.ESTRATEGIAS`). Los
  contratos en curso se respetan; la estrategia nueva rige para las llamadas siguientes. Las
  aprendidas no se permiten: necesitan su tabla desde el tick 0.
- `falla_mensajes` `{"probabilidad", "maximo", "ticks"?}`: cambia el retraso aleatorio de los
  mensajes; con `ticks`, vuelve al valor anterior después de ese número de ticks.

Pausar, reanudar y la velocidad no cambian el resultado: los maneja la sesión y no llegan aquí.
"""

from __future__ import annotations

from .datos.formato import COMANDOS


def _estrategias() -> dict:
    from .datos.experimentos import ESTRATEGIAS
    return ESTRATEGIAS


def validar_comando(simulacion, comando: str, parametros: dict) -> None:
    """Lanza ValueError con un mensaje legible si el comando o sus parámetros no son válidos."""
    if comando not in COMANDOS:
        raise ValueError(f"comando {comando!r} no es uno de {list(COMANDOS)}")
    if comando == "estrategia":
        nombre = parametros.get("nombre")
        if nombre not in _estrategias():
            raise ValueError(f"estrategia {nombre!r} no es una de {list(_estrategias())} "
                             "(las aprendidas no se pueden cambiar a mitad de la corrida)")
        if simulacion.despachador is not None:
            raise ValueError("esta corrida usa un despacho aprendido: no se le puede cambiar la estrategia")
        if set(parametros) - {"nombre"}:
            raise ValueError(f"parámetros no esperados: {sorted(set(parametros) - {'nombre'})}")
    elif comando == "falla_mensajes":
        p = parametros.get("probabilidad")
        m = parametros.get("maximo")
        t = parametros.get("ticks")
        if not isinstance(p, (int, float)) or isinstance(p, bool) or not 0 <= p <= 1:
            raise ValueError("falla_mensajes: probabilidad debe estar entre 0 y 1")
        if not isinstance(m, int) or isinstance(m, bool) or not 0 <= m <= 50:
            raise ValueError("falla_mensajes: maximo debe ser un entero entre 0 y 50")
        if t is not None and (not isinstance(t, int) or isinstance(t, bool) or t < 1):
            raise ValueError("falla_mensajes: ticks debe ser un entero >= 1")
        if set(parametros) - {"probabilidad", "maximo", "ticks"}:
            raise ValueError("falla_mensajes: parámetros no esperados")


def aplicar_comando(simulacion, comando: str, parametros: dict) -> None:
    """Aplica un comando ya validado al estado de la simulación."""
    if comando == "estrategia":
        simulacion.config.politica.update(_estrategias()[parametros["nombre"]]["politica"])
    elif comando == "falla_mensajes":
        buzon = simulacion.buzon
        anterior = {"probabilidad": buzon._probabilidad, "maximo": buzon._maximo}
        buzon._probabilidad = float(parametros["probabilidad"])
        buzon._maximo = int(parametros["maximo"])
        if parametros.get("ticks"):
            # volver al retraso anterior; el regreso no es un comando del usuario y no se registra
            simulacion._restaurar_en(simulacion.tick + parametros["ticks"], lambda: _restaurar(buzon, anterior))


def _restaurar(buzon, anterior: dict) -> None:
    buzon._probabilidad = anterior["probabilidad"]
    buzon._maximo = anterior["maximo"]
