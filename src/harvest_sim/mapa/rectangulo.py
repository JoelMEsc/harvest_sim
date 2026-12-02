"""Campo rectangular generado al momento (plan de costos y flota, F1; docs/planes/plan_finanzas_flota.md D1).

El usuario da el largo y el ancho del campo en metros y aquí se arma un mapa con el mismo formato que
`config/mapas/*.json` (el que produce `mapa/convertir.py` desde un KML), sin archivo:

    fila 0          patio de servicio: bodega y bases (transitables, van también en `caminos`), el resto fuera
    fila 1          camino
    filas 2..ny+1   camino | campo (nx columnas, un solo lote «A») | camino
    fila ny+2       camino

Las hileras van a lo largo del eje x (el largo), como en El Pueblito: una fila de la cuadrícula es una pasada.
Sin relieve (no hay `altura_m`) ni georreferencia (`geo.epsg = 0`).
"""

from __future__ import annotations

import math

TAMANO_CELDA_M = 12.0   # una pasada de cabezal maicero de 16 hileras a 76 cm (igual que El Pueblito)
ANCHO_MINIMO_CELDAS = 5  # con menos filas no cabe la cabecera de la vuelta con radio de giro de 7.5 m
N_BASES = 8              # hasta 8 máquinas estacionadas (por ejemplo, 4 cosechadoras + 4 carros)


def celdas_de(largo_m: float, ancho_m: float, tamano_celda_m: float = TAMANO_CELDA_M) -> tuple[int, int]:
    """(columnas, filas) de campo: las celdas enteras que caben, redondeando al más cercano (mínimo 1)."""
    return max(1, round(largo_m / tamano_celda_m)), max(1, round(ancho_m / tamano_celda_m))


def mapa_rectangular(largo_m: float, ancho_m: float, tamano_celda_m: float = TAMANO_CELDA_M) -> dict:
    """El dict del mapa (las claves de config.CLAVES_MAPA más `nombre` y `parametros`) de un campo de
    largo_m × ancho_m con camino perimetral y patio de servicio en la fila 0."""
    for nombre, valor in (("largo_m", largo_m), ("ancho_m", ancho_m)):
        if not isinstance(valor, (int, float)) or isinstance(valor, bool) or not math.isfinite(valor) or valor <= 0:
            raise ValueError(f"campo: {nombre} debe ser un número positivo de metros")
    nx, ny = celdas_de(largo_m, ancho_m, tamano_celda_m)
    if min(nx, ny) < ANCHO_MINIMO_CELDAS:
        raise ValueError(f"campo: el lado más corto debe medir al menos {ANCHO_MINIMO_CELDAS * tamano_celda_m:.0f} m "
                         f"({ANCHO_MINIMO_CELDAS} pasadas): con menos no cabe la vuelta de cabecera")
    ancho, alto = nx + 2, ny + 3
    s = tamano_celda_m

    campo = [[x, y] for y in range(2, ny + 2) for x in range(1, nx + 1)]
    anillo = ([[x, 1] for x in range(ancho)] + [[x, ny + 2] for x in range(ancho)]
              + [[0, y] for y in range(2, ny + 2)] + [[ancho - 1, y] for y in range(2, ny + 2)])
    bodega = [1, 0]
    bases = [[x, 0] for x in range(2, 2 + min(N_BASES, ancho - 2))]
    patio = [bodega] + bases
    ocupadas = {tuple(c) for c in campo + anillo + patio}
    fuera = [[x, 0] for x in range(ancho) if (x, 0) not in ocupadas]

    def rect(x0, y0, x1, y1):
        return [[x0 * s, y0 * s], [x1 * s, y0 * s], [x1 * s, y1 * s], [x0 * s, y1 * s]]

    medio = 0.5 * s
    return {
        "nombre": f"campo_{round(largo_m)}x{round(ancho_m)}",
        "parametros": {"tamano_celda_m": s, "largo_m": largo_m, "ancho_m": ancho_m, "generado": True},
        "tamano_celda_m": s,
        "ancho": ancho,
        "alto": alto,
        "bodega": bodega,
        "bases": bases,
        "obstaculos": [],
        "caminos": anillo + patio,
        "fuera_de_campo": fuera,
        "lotes": {"A": campo},
        "geo": {
            "epsg": 0,
            "origen_utm": [0.0, 0.0],
            "rumbo_grados": 0.0,
            "atribucion": f"Campo rectangular generado de {largo_m:.0f} × {ancho_m:.0f} m (sin georreferencia).",
            "formas": {
                "lotes": {"A": rect(1, 2, nx + 1, ny + 2)},
                "obstaculos": [],
                "caminos": [
                    # línea central del anillo y la entrada al patio, en metros de la cuadrícula
                    [[medio, 1 * s + medio], [(ancho - 1) * s + medio, 1 * s + medio],
                     [(ancho - 1) * s + medio, (ny + 2) * s + medio], [medio, (ny + 2) * s + medio],
                     [medio, 1 * s + medio]],
                    [[1 * s + medio, 1 * s + medio], [1 * s + medio, medio]],
                ],
            },
        },
    }
