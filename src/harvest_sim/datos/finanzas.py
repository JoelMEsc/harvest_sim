"""Costos, ingreso y ganancia de una cosecha a partir del trace (plan de costos y flota, F4; docs/planes/plan_finanzas_flota.md D3–D4).

El dinero no cambia lo que hacen las máquinas: todo se calcula **desde el trace** (G realista, trace 2.5 con
`mundo.segundos_por_tick`) y la ficha de precios (`fichas.cargar_precios`). Así los precios se pueden cambiar sin
volver a simular, que es lo que usa la sensibilidad de la recomendación de flota (F5).

Cuentas (todas en MXN):
- **Días de cosecha** = ceil(horas de la corrida / jornada). La corrida no se detiene de noche (D3): el tick t cae
  en el día floor(t · dt / (jornada · 3600)).
- **Renta**, para cosechadoras y carros, según el modo de cobro:
  - «hora» (por defecto): n · horas de la corrida · renta diaria / jornada. Una máquina que trabaja paga lo mismo que
    la maquila por hectárea (la renta diaria se derivó de ella); una que espera también paga, así que sobrar
    máquinas cuesta;
  - «dia»: n · días completos · renta diaria (renta por día cerrado; castiga mucho a los campos chicos);
  - «ha»: tarifa_cosecha · ha y proporcion_carro · tarifa_cosecha · ha, como se cobra la maquila en México; no
    depende de la flota.
- **Diésel**: litros de la corrida × precio, solo si la renta no lo incluye.
- **Grano perdido por retraso**: Σ_d toneladas cosechadas el día d × p × d (p = pérdida por día; el día 0 no pierde).
  Es grano que se quedó en el campo, así que se cobra al precio del maíz.
- **Valor de la cosecha** = toneladas entregadas × precio del maíz.
- **Ganancia de la cosecha** = valor − renta − diésel − pérdidas. Es lo que compara la recomendación de flota.
- **Utilidad del ciclo** = ganancia de la cosecha − costo de producción × ha. Es igual para todas las flotas.
"""

from __future__ import annotations

import math
from collections import defaultdict

from .formato import COSECHADORA

MODOS_DE_COBRO = ("hora", "dia", "ha")


def _flota(trace: dict) -> dict[str, int]:
    tipos = [a["tipo"] for a in trace["agentes"]]
    return {"cosechadoras": tipos.count(COSECHADORA), "carros": len(tipos) - tipos.count(COSECHADORA)}


def _segundos_por_tick(trace: dict) -> float:
    dt = trace.get("mundo", {}).get("segundos_por_tick")
    if not dt:
        raise ValueError("finanzas: el trace no trae mundo.segundos_por_tick; las cuentas en pesos necesitan G realista "
                         "(sección real, trace 2.5)")
    return float(dt)


def toneladas_por_dia(trace: dict, jornada_h: float) -> list[float]:
    """Toneladas cosechadas en cada día de cosecha, de los eventos CELDA_COSECHADA (su `cantidad` en kg o, si no la
    trae, `mundo.grano_por_celda`). El día d va de d · jornada a (d + 1) · jornada horas de corrida."""
    if jornada_h <= 0:
        raise ValueError("finanzas: la jornada debe ser positiva")
    dt = _segundos_por_tick(trace)
    por_celda = trace["mundo"].get("grano_por_celda", 0)
    kg: dict[int, float] = defaultdict(float)
    for tick in trace["ticks"]:
        dia = math.floor(tick["tick"] * dt / (jornada_h * 3600) + 1e-9)
        for cambio in tick["cambios"]:
            if cambio["tipo"] == "CELDA_COSECHADA":
                kg[dia] += cambio.get("cantidad", por_celda)
    if not kg:
        return []
    return [kg[d] / 1000 for d in range(max(kg) + 1)]


def economia(trace: dict, precios: dict, modo: str = "hora") -> dict:
    """Indicadores económicos de una corrida. `precios` es lo que devuelve `fichas.cargar_precios`; `modo` es cómo se
    cobra la renta ("hora", "dia" o "ha")."""
    if modo not in MODOS_DE_COBRO:
        raise ValueError(f"finanzas: modo de cobro {modo!r}; se esperaba uno de {MODOS_DE_COBRO}")
    dt = _segundos_por_tick(trace)
    m = trace["metricas"]
    flota = _flota(trace)
    jornada = precios["jornada_h"]
    horas = m["tiempo_completacion"] * dt / 3600
    dias = max(1, math.ceil(horas / jornada - 1e-9))
    ha = m.get("hectareas") or 0.0
    toneladas = m["grano_total_entregado"] / 1000
    litros = m.get("combustible_usado") or 0.0
    precio = precios["precio_maiz_t"]

    if modo in ("hora", "dia"):
        tiempo = horas / jornada if modo == "hora" else dias  # jornadas cobradas por máquina
        renta_cos = flota["cosechadoras"] * tiempo * precios["renta_cosechadora_dia"]
        renta_car = flota["carros"] * tiempo * precios["renta_carro_dia"]
    else:
        renta_cos = precios["tarifa_cosecha_ha"] * ha
        renta_car = precios["proporcion_carro"] * precios["tarifa_cosecha_ha"] * ha
    diesel = 0.0 if precios["renta_incluye_diesel"] else litros * precios["precio_diesel_l"]

    por_dia = toneladas_por_dia(trace, jornada)
    perdidas_t = sum(t * precios["perdida_por_dia"] * d for d, t in enumerate(por_dia))
    perdidas = perdidas_t * precio
    valor = toneladas * precio
    costo_cosecha = renta_cos + renta_car + diesel + perdidas
    ganancia = valor - costo_cosecha
    produccion = precios["costo_produccion_ha"] * ha
    utilidad = ganancia - produccion

    def por(x, y):
        return round(x / y, 2) if y else None

    return {
        "modo_cobro": modo,
        "flota": flota,
        "hectareas": round(ha, 3),
        "horas": round(horas, 3),
        "dias": dias,
        "ha_por_dia": por(ha, dias),
        "toneladas_entregadas": round(toneladas, 3),
        "toneladas_por_dia": [round(t, 3) for t in por_dia],
        "toneladas_perdidas": round(perdidas_t, 3),
        "litros_diesel": round(litros, 2),
        "litros_por_ha": por(litros, ha),
        "costos": {
            "renta_cosechadoras": round(renta_cos, 2),
            "renta_carros": round(renta_car, 2),
            "diesel": round(diesel, 2),
            "perdidas_por_retraso": round(perdidas, 2),
            "total_cosecha": round(costo_cosecha, 2),
            "produccion": round(produccion, 2),
        },
        "valor_cosecha": round(valor, 2),
        "ganancia_cosecha": round(ganancia, 2),
        "utilidad_ciclo": round(utilidad, 2),
        "costo_cosecha_por_ha": por(costo_cosecha, ha),
        "costo_cosecha_por_t": por(costo_cosecha, toneladas),
        "ganancia_cosecha_por_ha": por(ganancia, ha),
        "margen_cosecha": round(ganancia / valor, 4) if valor else None,
        "utilidad_ciclo_por_ha": por(utilidad, ha),
        # rendimiento (t/ha) con el que la utilidad del ciclo sería 0, con los mismos costos por ha y la misma
        # fracción perdida por retraso
        "punto_de_equilibrio_t_ha": (round((costo_cosecha - perdidas + produccion) / ha
                                           / (precio * (1 - perdidas_t / toneladas)), 3)
                                     if ha and toneladas and perdidas_t < toneladas else None),
        "ocio_h": {a: round(datos.get("tiempo_ocioso", 0) * dt / 3600, 3)
                   for a, datos in (m.get("por_agente") or {}).items()},
    }
