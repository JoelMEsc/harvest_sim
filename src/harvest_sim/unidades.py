"""Conversión a SI de los valores de las fichas técnicas (plan G realista, R0; docs/planes/plan_g_realista.md D2).

Los valores se escriben como en la ficha («1100 bu», «150 L/s», «402 hp», «6 km/h») y se convierten una sola
vez, al cargar. Unidades SI base del resultado: m, kg, s, m³ y W (más sus cocientes: m/s, kg/s, m³/s…).

Sin dependencias: son pocas unidades y una librería (pint) no vale una dependencia nueva en el CI.
`bu` es volumen (bushel de EE. UU.); pasar de bushels a kg de maíz se hace con el peso del bushel (ficha
del cultivo), no aquí.
"""

from __future__ import annotations

import re

# unidad -> (factor a SI, dimensión). Dimensión = exponentes de (m, kg, s, W, MXN) como tupla. El peso mexicano
# (MXN) es una dimensión más para las fichas de precios (plan de costos y flota, F3); no se convierte a otra moneda.
_BASE: dict[str, tuple[float, tuple[int, int, int, int]]] = {
    "m": (1.0, (1, 0, 0, 0, 0)),
    "mm": (1e-3, (1, 0, 0, 0, 0)),
    "km": (1e3, (1, 0, 0, 0, 0)),
    "in": (0.0254, (1, 0, 0, 0, 0)),
    "ha": (1e4, (2, 0, 0, 0, 0)),
    "L": (1e-3, (3, 0, 0, 0, 0)),
    "m3": (1.0, (3, 0, 0, 0, 0)),
    "bu": (35.2391e-3, (3, 0, 0, 0, 0)),
    "kg": (1.0, (0, 1, 0, 0, 0)),
    "g": (1e-3, (0, 1, 0, 0, 0)),
    "t": (1e3, (0, 1, 0, 0, 0)),
    "lb": (0.45359237, (0, 1, 0, 0, 0)),
    "s": (1.0, (0, 0, 1, 0, 0)),
    "min": (60.0, (0, 0, 1, 0, 0)),
    "h": (3600.0, (0, 0, 1, 0, 0)),
    "W": (1.0, (0, 0, 0, 1, 0)),
    "kW": (1e3, (0, 0, 0, 1, 0)),
    "hp": (745.69987, (0, 0, 0, 1, 0)),
    "kWh": (3.6e6, (0, 0, 1, 1, 0)),
    "día": (86400.0, (0, 0, 1, 0, 0)),
    "%": (0.01, (0, 0, 0, 0, 0)),
    "MXN": (1.0, (0, 0, 0, 0, 1)),
}

_PATRON = re.compile(r"^\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(.*?)\s*$")


def _factor(unidad: str) -> tuple[float, tuple[int, ...]]:
    """Factor y dimensión de una unidad compuesta con un solo «/» (por ejemplo L/s, bu/min, g/kWh, t/ha)."""
    if not unidad:
        return 1.0, (0, 0, 0, 0, 0)
    partes = unidad.split("/")
    if len(partes) > 2:
        raise ValueError(f"unidad no soportada: {unidad!r} (solo un '/')")
    if partes[0] not in _BASE or (len(partes) == 2 and partes[1] not in _BASE):
        raise ValueError(f"unidad desconocida: {unidad!r}")
    f, d = _BASE[partes[0]]
    if len(partes) == 2:
        f2, d2 = _BASE[partes[1]]
        return f / f2, tuple(a - b for a, b in zip(d, d2))
    return f, d


def a_si(texto: str) -> float:
    """«1100 bu» -> 38.763 (m³); «6 km/h» -> 1.6667 (m/s); «0.75» -> 0.75."""
    m = _PATRON.match(str(texto))
    if not m:
        raise ValueError(f"valor sin número: {texto!r}")
    return float(m.group(1)) * _factor(m.group(2))[0]


def dimension(texto: str) -> tuple[int, ...]:
    """Exponentes (m, kg, s, W, MXN) de la unidad del texto; un adimensional da (0, 0, 0, 0, 0)."""
    m = _PATRON.match(str(texto))
    if not m:
        raise ValueError(f"valor sin número: {texto!r}")
    return _factor(m.group(2))[1]


# dimensiones con nombre, para declarar lo que espera cada campo de una ficha
LONGITUD = (1, 0, 0, 0, 0)
VOLUMEN = (3, 0, 0, 0, 0)
MASA = (0, 1, 0, 0, 0)
POTENCIA = (0, 0, 0, 1, 0)
VELOCIDAD = (1, 0, -1, 0, 0)
CAUDAL = (3, 0, -1, 0, 0)
MASA_POR_AREA = (-2, 1, 0, 0, 0)
MASA_POR_ENERGIA = (0, 1, -1, -1, 0)   # g/kWh
MASA_POR_VOLUMEN = (-3, 1, 0, 0, 0)
ADIMENSIONAL = (0, 0, 0, 0, 0)
AREA = (2, 0, 0, 0, 0)
POR_TIEMPO = (0, 0, -1, 0, 0)          # %/día
DINERO_POR_TIEMPO = (0, 0, -1, 0, 1)   # MXN/día
DINERO_POR_AREA = (-2, 0, 0, 0, 1)     # MXN/ha
DINERO_POR_VOLUMEN = (-3, 0, 0, 0, 1)  # MXN/L
DINERO_POR_MASA = (0, -1, 0, 0, 1)     # MXN/t
