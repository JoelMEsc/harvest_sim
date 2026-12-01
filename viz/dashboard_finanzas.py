"""Dashboard económico y de flota (plan de costos y flota, F7; docs/planes/plan_finanzas_flota.md D7).

Una página HTML sola (gráficas incrustadas, sin archivos ni red) para:
- **una simulación**: indicadores en pesos para el dueño, desglose de costos, toneladas por día, ocio por máquina;
- **una recomendación de flota**: la flota recomendada, la tabla de flotas, ganancia contra horas (con el plazo),
  las descartadas por el plazo y la sensibilidad a precios.
Las dos terminan con el origen de cada precio (fuente o supuesto).

No calcula nada nuevo: muestra lo que ya devolvieron `datos.finanzas.economia` y `datos.flota.recomendar`.

    python viz/dashboard_finanzas.py --recomendacion runs/flota_100ha.json --salida runs/flota_100ha.html
    python viz/dashboard_finanzas.py --trace runs/campo/trace.json --salida runs/campo/economia.html [--modo ha]
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import sys
from html import escape
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dashboard import CSS, tabla  # noqa: E402  (mismo estilo que el dashboard de las corridas)

# Una sola serie por gráfica: el verde del dashboard; la flota recomendada se distingue por forma y etiqueta.
VERDE, TINTA, GRIS, REJILLA = "#267449", "#20372d", "#607067", "#e3e8e2"
CSS_EXTRA = ".nota{font-size:14px;color:var(--muted)}.recomendada{font-size:clamp(28px,4vw,44px);font-weight:700;margin:6px 0}"


def pesos(x: float | None, decimales: int = 0) -> str:
    return "—" if x is None else f"{x:,.{decimales}f} MXN"


def numero(x: float | None, unidad: str = "", decimales: int = 2) -> str:
    if x is None:
        return "—"
    texto = f"{x:,.{decimales}f}".rstrip("0").rstrip(".") if decimales else f"{x:,.0f}"
    return f"{texto} {unidad}".strip()


# ------------------------------------------------------------------ gráficas (PNG incrustado)

def _figura(ancho=7.2, alto=3.4):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(ancho, alto), dpi=110)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(REJILLA)
    ax.tick_params(colors=GRIS, labelsize=9)
    ax.set_axisbelow(True)
    return fig, ax


def _png(fig, titulo: str, pie: str) -> str:
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png")
    plt.close(fig)
    src = base64.b64encode(buf.getvalue()).decode("ascii")
    return (f'<figure><img src="data:image/png;base64,{src}" alt="{escape(titulo)}" loading="lazy">'
            f'<figcaption><strong>{escape(titulo)}.</strong> {escape(pie)}</figcaption></figure>')


def grafica_costos(costos: dict) -> str:
    partes = [("Renta de cosechadoras", costos["renta_cosechadoras"]), ("Renta de carros", costos["renta_carros"]),
              ("Diésel", costos["diesel"]), ("Grano perdido por retraso", costos["perdidas_por_retraso"])]
    fig, ax = _figura(alto=2.6)
    nombres, valores = zip(*reversed(partes))
    ax.barh(nombres, valores, height=0.5, color=VERDE)
    ax.xaxis.grid(True, color=REJILLA, linewidth=0.8)
    tope = max(valores) or 1
    for i, v in enumerate(valores):
        ax.text(v + tope * 0.01, i, f"{v:,.0f}", va="center", fontsize=9, color=TINTA)
    ax.set_xlim(0, tope * 1.18)
    ax.xaxis.set_major_formatter(lambda x, _: f"{x / 1e3:,.0f} mil" if tope >= 1e4 else f"{x:,.0f}")
    ax.set_xlabel("MXN", color=GRIS, fontsize=9)
    return _png(fig, "Desglose del costo de cosechar", "¿En qué se va el dinero de la cosecha? (MXN)")


def grafica_toneladas(por_dia: list[float], perdidas_por_dia: list[float]) -> str:
    fig, ax = _figura(alto=2.8)
    dias = [f"Día {d + 1}" for d in range(len(por_dia))]
    ax.bar(dias, por_dia, width=0.5, color=VERDE)
    ax.yaxis.grid(True, color=REJILLA, linewidth=0.8)
    for i, (t, p) in enumerate(zip(por_dia, perdidas_por_dia)):
        texto = f"{t:,.1f} t" + (f"\npierde {p:,.2f} t" if p else "")
        ax.annotate(texto, (i, t), textcoords="offset points", xytext=(0, 4), ha="center", va="bottom", fontsize=9,
                    color=TINTA)
    ax.set_xlim(-0.6, max(len(por_dia), 5) - 0.4)  # al menos 5 lugares: una sola jornada no llena el ancho
    ax.set_ylim(0, max(por_dia or [1]) * 1.35)
    ax.set_ylabel("toneladas", color=GRIS, fontsize=9)
    return _png(fig, "Toneladas cosechadas por día",
                "¿Cuánto grano se levanta cada jornada y cuánto se pierde por esperar en el campo? (el día 1 no pierde)")


def grafica_flotas(filas: list[dict], recomendada: list[int] | None, fuera: list[dict],
                   plazo_h: float | None) -> str:
    fig, ax = _figura(alto=3.6)
    ax.yaxis.grid(True, color=REJILLA, linewidth=0.8)
    for f in filas:
        x, y, ic = f["horas_medias"], f["ganancia_media"], f["ganancia_ic95"]
        es = f["flota"] == recomendada
        ax.errorbar(x, y, yerr=ic, fmt="D" if es else "o", markersize=10 if es else 7, color=VERDE,
                    ecolor=GRIS, elinewidth=1, capsize=3, markeredgecolor="white", markeredgewidth=1.5)
        ax.annotate(f"{f['flota'][0]}+{f['flota'][1]}" + (" (recomendada)" if es else ""), (x, y),
                    textcoords="offset points", xytext=(8, 6), fontsize=9, color=TINTA,
                    fontweight="bold" if es else "normal")
    if plazo_h:
        ax.axvline(plazo_h, color=GRIS, linewidth=1)
        ax.annotate(f"plazo: {plazo_h:g} h", (plazo_h, 1), xycoords=("data", "axes fraction"), xytext=(4, -12),
                    textcoords="offset points", fontsize=9, color=GRIS)
        for f in fuera:
            ax.axvline(f["horas_max"], color=REJILLA, linewidth=6, alpha=0.9)
            ax.annotate(f"{f['flota'][0]}+{f['flota'][1]} fuera de plazo", (f["horas_max"], 0.02),
                        xycoords=("data", "axes fraction"), rotation=90, fontsize=8, color=GRIS, ha="right",
                        va="bottom")
    ax.yaxis.set_major_formatter(lambda y, _: f"{y / 1e6:,.2f} M")
    ax.set_xlabel("horas de cosecha (media de las seeds)", color=GRIS, fontsize=9)
    ax.set_ylabel("ganancia de la cosecha (MXN)", color=GRIS, fontsize=9)
    return _png(fig, "Ganancia contra tiempo de cada flota",
                "¿Cuánto deja cada flota y cuánto tarda? Las barras son el IC 95 % entre seeds; "
                "el rombo es la recomendada.")


# ------------------------------------------------------------------ piezas

def _indicadores(pares: list[tuple[str, str, str]]) -> str:
    return '<div class="metrics">' + "".join(
        f'<div class="metric"><span>{escape(n)}</span><strong>{escape(v)}</strong><span>{escape(d)}</span></div>'
        for n, v, d in pares) + "</div>"


def _origen_de_precios(precios: dict) -> str:
    from harvest_sim import fichas
    origen, texto = precios.get("origen"), precios.get("texto")
    if not origen:
        return '<p class="missing">La recomendación no trae el origen de los precios.</p>'
    fuentes = fichas.cargar_fuentes()
    filas = []
    for campo, o in origen.items():
        if "fuente" in o:
            f = fuentes.get(o["fuente"], {})
            desde = f'{f.get("cita", o["fuente"])} (consultada {f.get("consultada", "?")})'
        else:
            desde = f"Supuesto: {o['supuesto']}"
        filas.append((campo, texto.get(campo, ""), desde))
    cuerpo = tabla(f"Ficha de precios: {precios.get('modelo', '')}", ["Dato", "Valor", "Origen"], filas)
    return cuerpo.replace("white-space:nowrap", "")  # el origen es largo: que se ajuste


def _pagina(titulo: str, subtitulo: str, secciones: list[tuple[str, str, str]]) -> str:
    nav = "".join(f'<a href="#{i}">{escape(t)}</a>' for i, t, _ in secciones)
    cuerpo = "".join(f'<section id="{i}"><div class="section-head"><h2>{escape(t)}</h2></div>{html}</section>'
                     for i, t, html in secciones)
    return ('<!doctype html><html lang="es"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(titulo)}</title><style>{CSS}{CSS_EXTRA}</style></head><body>'
            f'<header><div class="eyebrow">Harvest Sim · costos y flota</div><h1>{escape(titulo)}</h1>'
            f'<p>{escape(subtitulo)}</p><nav>{nav}</nav></header><main>{cuerpo}</main>'
            '<footer>Generado por viz/dashboard_finanzas.py a partir del trace de la simulación y de la ficha de '
            'precios; no hace cuentas propias.</footer></body></html>')


# ------------------------------------------------------------------ páginas

def pagina_simulacion(e: dict, precios: dict, titulo: str | None = None) -> str:
    """Página de una corrida: `e` es `datos.finanzas.economia(trace, precios, modo)`."""
    c, f = e["costos"], e["flota"]
    titulo = titulo or f"{e['hectareas']:g} ha con {f['cosechadoras']}+{f['carros']}"
    perdidas_dia = [t * precios.get("perdida_por_dia", 0) * d for d, t in enumerate(e["toneladas_por_dia"])]
    kpis = _indicadores([
        ("Días de cosecha", str(e["dias"]), f"{numero(e['horas'], 'h')} de jornadas de {precios['jornada_h']:g} h"),
        ("Costo de cosechar", pesos(c["total_cosecha"]), f"{pesos(e['costo_cosecha_por_ha'])}/ha · "
                                                         f"{pesos(e['costo_cosecha_por_t'])}/t"),
        ("Ganancia de la cosecha", pesos(e["ganancia_cosecha"]), f"{pesos(e['ganancia_cosecha_por_ha'])}/ha · margen "
                                                                 f"{numero((e['margen_cosecha'] or 0) * 100, '%', 1)}"),
        ("Valor del grano", pesos(e["valor_cosecha"]), f"{numero(e['toneladas_entregadas'], 't', 1)} a "
                                                       f"{pesos(precios['precio_maiz_t'])}/t"),
        ("Utilidad del ciclo", pesos(e["utilidad_ciclo"]), f"con producción de {pesos(precios['costo_produccion_ha'])}"
                                                           f"/ha; {pesos(e['utilidad_ciclo_por_ha'])}/ha"),
        ("Punto de equilibrio", numero(e["punto_de_equilibrio_t_ha"], "t/ha"), "rendimiento con utilidad del ciclo 0"),
        ("Grano perdido por retraso", numero(e["toneladas_perdidas"], "t"), pesos(c["perdidas_por_retraso"])),
        ("Diésel", numero(e["litros_diesel"], "L", 0), f"{numero(e['litros_por_ha'], 'L/ha')} · "
                                                     + ("incluido en la renta" if c["diesel"] == 0 else pesos(c["diesel"]))),
        ("Ritmo", numero(e["ha_por_dia"], "ha/día"), f"cobro de la renta por {e['modo_cobro']}"),
    ])
    costos = tabla("Costos", ["Concepto", "MXN"], [
        ("Renta de cosechadoras", pesos(c["renta_cosechadoras"])), ("Renta de carros", pesos(c["renta_carros"])),
        ("Diésel", pesos(c["diesel"])), ("Grano perdido por retraso", pesos(c["perdidas_por_retraso"])),
        ("Total de la cosecha", pesos(c["total_cosecha"])), ("Producción (no depende de la flota)", pesos(c["produccion"]))])
    dias = tabla("Toneladas por día", ["Día", "Toneladas", "Perdidas"],
                 [(d + 1, numero(t, "t"), numero(p, "t", 3)) for d, (t, p) in
                  enumerate(zip(e["toneladas_por_dia"], perdidas_dia))])
    ocio = tabla("Ocio por máquina", ["Máquina", "Horas ociosas"],
                 [(a, numero(h, "h", 3)) for a, h in sorted(e["ocio_h"].items())]) if e["ocio_h"] else ""
    return _pagina(titulo, f"{e['hectareas']:g} ha, {f['cosechadoras']} cosechadora(s) y {f['carros']} carro(s). "
                           "Lo que le cuesta y le deja la cosecha al dueño que renta las máquinas.", [
        ("indicadores", "Indicadores", kpis),
        ("costos", "Costos", f'<div class="grid"><div>{grafica_costos(c)}</div><div>{costos}</div></div>'),
        ("dias", "Días", f'<div class="grid"><div>{grafica_toneladas(e["toneladas_por_dia"], perdidas_dia)}</div>'
                         f'<div>{dias}{ocio}</div></div>'),
        ("precios", "Precios y su origen", _origen_de_precios(precios)),
    ])


def pagina_recomendacion(r: dict, precios: dict) -> str:
    """Página de una recomendación: `r` es lo que devuelve `datos.flota.recomendar`."""
    c = r["campo"]
    plazo = r.get("plazo_dias")
    jornada = r.get("jornada_h", precios["jornada_h"])
    contexto = (f"Campo de {c['largo_m']:,.0f} × {c['ancho_m']:,.0f} m ({c['hectareas']:g} ha); "
                + (f"plazo de {plazo} día(s) de {jornada:g} h; " if plazo else "sin plazo; ")
                + f"{r['seeds']} seeds por flota; cobro por {r['modo_cobro']}.")
    if r["recomendada"] is None:
        rapidas = ", ".join(f"{f['flota'][0]}+{f['flota'][1]} ({numero(f['horas_max'], 'h')})" for f in r["fuera_de_plazo"])
        cabeza = (f'<article><div class="recomendada">Ninguna flota termina en {plazo} día(s)</div>'
                  f'<p>Las más rápidas: {escape(rapidas)}. Opciones: alargar el plazo o la jornada, o permitir más '
                  'máquinas.</p></article>')
        return _pagina("Recomendación de flota", contexto, [("recomendacion", "Recomendación", cabeza),
                                                            ("precios", "Precios y su origen", _origen_de_precios(precios))])
    mejor = next(f for f in r["flotas"] if f["flota"] == r["recomendada"])
    cos, car = r["recomendada"]
    if r["empate"]:
        otras = [f"{f['flota'][0]}+{f['flota'][1]}" for f in r["flotas"]
                 if not f["significativa"] and f["flota"] != r["recomendada"]]
        nota = (f"No se distingue de {', '.join(otras)} con el IC 95 %; se recomienda la de menor costo de cosechar."
                if otras else "")
    else:
        nota = "La diferencia contra cada otra flota es significativa (IC 95 % pareado, mismas seeds)."
    cabeza = (f'<article><div class="eyebrow">Flota recomendada</div>'
              f'<div class="recomendada">{cos} cosechadora(s) y {car} carro(s)</div><p>{escape(nota)}</p>'
              + _indicadores([
                  ("Ganancia de la cosecha", pesos(mejor["ganancia_media"]), f"± {pesos(mejor['ganancia_ic95'])} (IC 95 %)"),
                  ("Costo de cosechar", pesos(mejor["costo_cosecha_medio"]), "renta, diésel y grano perdido"),
                  ("Tiempo", numero(mejor["horas_medias"], "h"), f"{numero(mejor['dias_medios'], 'días')} en promedio"),
              ]) + "</article>")
    flotas = tabla("Flotas simuladas (de mayor a menor ganancia media)",
                   ["Flota", "Ganancia media", "± IC 95 %", "Horas", "Días", "Costo de cosechar", "Contra la mejor",
                    "Estimación (h)"],
                   [(f"{f['flota'][0]}+{f['flota'][1]}" + (" ★" if f["flota"] == r["recomendada"] else ""),
                     pesos(f["ganancia_media"]), pesos(f["ganancia_ic95"]), numero(f["horas_medias"]),
                     numero(f["dias_medios"]), pesos(f["costo_cosecha_medio"]),
                     ("—" if f["flota"] == r["mayor_ganancia"] else
                      f"{pesos(-f['diferencia_contra_mejor'])}" + (" (significativa)" if f["significativa"] else "")),
                     numero(f["estimacion"]["horas"]))
                    for f in r["flotas"]])
    fuera = ""
    if r.get("fuera_de_plazo"):
        fuera = tabla("Descartadas por el plazo (no terminan a tiempo en alguna seed)", ["Flota", "Horas", "Días"],
                      [(f"{f['flota'][0]}+{f['flota'][1]}", numero(f["horas_max"]), f["dias_max"])
                       for f in r["fuera_de_plazo"]])
    nombres = {"renta_cosechadora_dia": "Renta de cosechadora", "renta_carro_dia": "Renta de carro",
               "precio_maiz_t": "Precio del maíz", "perdida_por_dia": "Pérdida por día", "jornada_h": "Jornada",
               "precio_diesel_l": "Diésel"}
    cambios = [s for s in r["sensibilidad"] if s["cambia"]]
    sens = (f'<p>{"Con cada precio ± 20 % la recomendación no cambia." if not cambios else "La recomendación cambia en " + str(len(cambios)) + " caso(s):"}</p>'
            + tabla("Sensibilidad (cada precio × 0.8 y × 1.2, sobre las mismas corridas)",
                    ["Precio", "Factor", "Valor", "Recomendada", "¿Cambia?"],
                    [(nombres.get(s["precio"], s["precio"]), f"× {s['factor']}", numero(s["valor"], decimales=4),
                      f"{s['recomendada'][0]}+{s['recomendada'][1]}" if s["recomendada"] else "ninguna alcanza",
                      "sí" if s["cambia"] else "no") for s in r["sensibilidad"]]))
    grafica = grafica_flotas(r["flotas"], r["recomendada"], r.get("fuera_de_plazo", []),
                             plazo * jornada if plazo else None)
    return _pagina("Recomendación de flota", contexto, [
        ("recomendacion", "Recomendación", cabeza),
        ("flotas", "Flotas", f"{grafica}{flotas}{fuera}"),
        ("sensibilidad", "Sensibilidad a precios", sens),
        ("precios", "Precios y su origen", _origen_de_precios(precios)),
    ])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    fuente = p.add_mutually_exclusive_group(required=True)
    fuente.add_argument("--recomendacion", help="JSON de tools/recomendar_flota.py --salida")
    fuente.add_argument("--trace", help="trace de una corrida de G realista (con segundos_por_tick)")
    p.add_argument("--precios", default="precios/mexico_2026.json")
    p.add_argument("--modo", default="hora", help="cobro de la renta para --trace: hora, dia o ha")
    p.add_argument("--salida", required=True)
    args = p.parse_args(argv)
    from harvest_sim.datos.finanzas import economia
    from harvest_sim.fichas import cargar_precios
    precios = cargar_precios(args.precios)
    if args.recomendacion:
        html = pagina_recomendacion(json.loads(Path(args.recomendacion).read_text(encoding="utf-8")), precios)
    else:
        trace = json.loads(Path(args.trace).read_text(encoding="utf-8"))
        html = pagina_simulacion(economia(trace, precios, args.modo), precios)
    Path(args.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(args.salida).write_text(html, encoding="utf-8")
    print(f"escrito {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
