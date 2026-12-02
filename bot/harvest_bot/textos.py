"""Formateo puro de respuestas del bot (dato -> texto), sin red ni dependencias de Telegram.

Regla principal del proyecto: aquí solo se formatea lo que devolvió el servidor.
Nunca se recalculan métricas, rutas, costos ni recomendaciones.
"""

from __future__ import annotations


def formato_pesos(valor: float | int | None) -> str:
    if valor is None:
        return "—"
    signo = "-" if valor < 0 else ""
    return f"{signo}${abs(valor):,.0f} MXN"


def formato_horas(valor: float | int | None) -> str:
    if valor is None:
        return "—"
    return f"{valor:.1f} h"


def formato_decimal(valor: float | int | None, decimales: int = 1, sufijo: str = "") -> str:
    if valor is None:
        return "—"
    texto = f"{valor:,.{decimales}f}"
    return f"{texto} {sufijo}".strip()


def formato_flota(cosechadoras: int, carros: int) -> str:
    c_txt = "cosechadora" if cosechadoras == 1 else "cosechadoras"
    k_txt = "carro" if carros == 1 else "carros"
    return f"{cosechadoras}+{carros} ({cosechadoras} {c_txt}, {carros} {k_txt})"


# ------------------------------------------------------------------ ayuda y estado


def texto_bienvenida() -> str:
    return (
        "Hola, soy el bot de harvest_sim (cosecha multiagente).\n"
        "Consulto directamente al servidor de simulación y te muestro sus resultados.\n\n"
        + texto_ayuda()
    )


def texto_ayuda() -> str:
    return (
        "Comandos disponibles:\n\n"
        "/estado\n"
        "  Comprueba si el servidor responde y con qué versión.\n"
        "  Ejemplo: /estado\n\n"
        "/ayuda\n"
        "  Muestra esta lista de comandos con ejemplos.\n"
        "  Ejemplo: /ayuda\n\n"
        "/escenarios\n"
        "  Lista los escenarios y estrategias disponibles con botones para correrlos.\n"
        "  Ejemplo: /escenarios\n\n"
        "/correr <escenario> [estrategia] [seed]\n"
        "  Ejecuta un escenario y devuelve el resumen de métricas.\n"
        "  Ejemplo: /correr escenario_g_real anticipada_plus 3\n\n"
        "/campo <largo_m> <ancho_m> <cosechadoras> <carros> [seed]\n"
        "  Simula un campo rectangular con máquinas reales y reporta costos en MXN y liga al dashboard.\n"
        "  Ejemplo: /campo 1000 1000 2 2\n\n"
        "/recomendar <largo_m> <ancho_m> [plazo_dias]\n"
        "  Busca la flota más rentable (con plazo opcional en días), muestra el avance y avisa al terminar.\n"
        "  Ejemplo: /recomendar 1000 1000 1"
    )


def texto_estado(datos: dict, base_url: str) -> str:
    estado = datos.get("estado", "desconocido")
    version = datos.get("schema_version", "?")
    simulador = datos.get("simulador", "?")
    marca = "OK" if estado == "ok" else str(estado)
    return (
        f"Estado del servidor: {marca}\n"
        f"• Versión de trace: {version}\n"
        f"• Simulador: {simulador}\n"
        f"• Dirección: {base_url}"
    )


def texto_no_autorizado(chat_id: int | None) -> str:
    extra = f" (tu chat_id es {chat_id})" if chat_id is not None else ""
    return (
        f"Este chat no está autorizado para usar el bot{extra}.\n"
        "Agrega tu chat_id a CHATS_PERMITIDOS en bot/.env y reinicia el bot."
    )


# ------------------------------------------------------------------ escenarios


def texto_escenarios(datos: dict) -> str:
    escenarios = datos.get("escenarios") or []
    grupos = datos.get("grupos") or {}
    if not escenarios:
        return "El servidor no devolvió escenarios disponibles."

    lineas = ["Escenarios disponibles (elige uno con los botones o usa /correr):"]
    grupo_actual = None
    for esc in escenarios:
        grupo = esc.get("grupo", "prueba")
        if grupo != grupo_actual:
            grupo_actual = grupo
            titulo_grupo = (grupos.get(grupo) or {}).get("titulo") or grupo.capitalize()
            lineas.append(f"\n[{titulo_grupo}]")
        marca = " (recomendado)" if esc.get("recomendado") else ""
        duracion = esc.get("duracion_aprox_s")
        tiempo = f" · ~{duracion} s" if duracion else ""
        titulo = esc.get("titulo") or esc["nombre"]
        lineas.append(f"• {titulo}{marca}{tiempo}")
        lineas.append(f"  ID: {esc['nombre']} | Estrategias: {', '.join(esc.get('estrategias') or [])}")

    lineas.append("\nEjemplo: /correr escenario_g_real anticipada_plus 0")
    return "\n".join(lineas)


def texto_detalle_escenario(esc: dict, estrategias_info: dict | None = None) -> str:
    estrategias_info = estrategias_info or {}
    titulo = esc.get("titulo") or esc["nombre"]
    marca = " (recomendado)" if esc.get("recomendado") else ""
    lineas = [f"{titulo}{marca}", f"ID: {esc['nombre']}"]
    if esc.get("descripcion"):
        lineas.append(f"\n{esc['descripcion']}")
    duracion = esc.get("duracion_aprox_s")
    if duracion:
        lineas.append(f"\nDuración aproximada: ~{duracion} s")
    if esc.get("con_azar"):
        lineas.append("Semilla: influye en el resultado (escenario con azar).")
    else:
        lineas.append("Semilla: determinista (siempre da el mismo resultado).")

    estrategias = esc.get("estrategias") or []
    if estrategias:
        lineas.append("\nElige una estrategia para correrlo:")
        for est in estrategias:
            info = estrategias_info.get(est) or {}
            etiqueta = info.get("titulo") or est
            sug = " (sugerida)" if est == esc.get("estrategia_sugerida") else ""
            lineas.append(f"• {est}: {etiqueta}{sug}")
    return "\n".join(lineas)


# ------------------------------------------------------------------ /correr


def texto_resumen_corrida(
    nombre: str,
    trace: dict,
    *,
    estrategia: str | None = None,
    seed: int | None = None,
    url_trace: str | None = None,
) -> str:
    meta = trace.get("meta") or {}
    metricas = trace.get("metricas") or {}
    escenario = meta.get("escenario") or nombre
    encabezado = f"Resultado de {escenario}"
    detalles = []
    if estrategia:
        detalles.append(f"estrategia: {estrategia}")
    if seed is not None:
        detalles.append(f"seed: {seed}")
    if detalles:
        encabezado += f" ({', '.join(detalles)})"

    lineas = [encabezado]
    agentes = metricas.get("agentes") or {}
    if agentes:
        lineas.append(
            f"• Flota: {formato_flota(agentes.get('cosechadoras', 0), agentes.get('carros', 0))}"
        )

    es_real = metricas.get("tiempo_completacion_h") is not None
    if es_real:
        if metricas.get("hectareas") is not None:
            lineas.append(f"• Superficie: {formato_decimal(metricas['hectareas'], 1, 'ha')}")
        lineas.append(f"• Duración: {formato_horas(metricas.get('tiempo_completacion_h'))}")
        if metricas.get("toneladas_entregadas") is not None:
            pct = metricas.get("porcentaje_entregado")
            pct_txt = f" ({pct:.1f} %)" if pct is not None else ""
            lineas.append(
                f"• Grano entregado: {formato_decimal(metricas['toneladas_entregadas'], 1, 't')}{pct_txt}"
            )
        ocio_h = metricas.get("tiempo_ocioso_total_h")
        pct_ocio = metricas.get("porcentaje_ocioso")
        ocio_txt = formato_horas(ocio_h)
        if pct_ocio is not None:
            ocio_txt += f" ({pct_ocio:.1f} % promedio)"
        lineas.append(f"• Tiempo ocioso total: {ocio_txt}")
        if metricas.get("combustible_usado") is not None:
            l_ha = metricas.get("litros_por_ha")
            l_ha_txt = f" ({l_ha:.1f} L/ha)" if l_ha is not None else ""
            lineas.append(f"• Diésel usado: {formato_decimal(metricas['combustible_usado'], 1, 'L')}{l_ha_txt}")
        if metricas.get("ha_por_hora") is not None:
            lineas.append(f"• Ritmo de cosecha: {formato_decimal(metricas['ha_por_hora'], 1, 'ha/h')}")
    else:
        lineas.append(f"• Duración: {metricas.get('tiempo_completacion', '—')} ticks")
        ocio_prom = metricas.get("tiempo_ocioso_cosechadora")
        ocio_tot = metricas.get("tiempo_ocioso_total")
        pct_ocio = metricas.get("porcentaje_ocioso")
        ocio_txt = f"{ocio_prom} ticks promedio"
        if ocio_tot is not None and ocio_tot != ocio_prom:
            ocio_txt += f" ({ocio_tot} ticks totales)"
        if pct_ocio is not None:
            ocio_txt += f", {pct_ocio:.1f} %"
        lineas.append(f"• Tiempo ocioso: {ocio_txt}")
        grano = metricas.get("grano_total_entregado")
        pct = metricas.get("porcentaje_entregado")
        pct_txt = f" ({pct:.1f} %)" if pct is not None else ""
        lineas.append(f"• Grano entregado: {grano}{pct_txt}")
        if metricas.get("num_ciclos") is not None:
            lineas.append(f"• Ciclos de transferencia: {metricas['num_ciclos']}")
        if metricas.get("combustible_usado") is not None:
            lineas.append(f"• Combustible usado: {formato_decimal(metricas['combustible_usado'], 1)}")
        if metricas.get("costo_total") is not None:
            lineas.append(f"• Costo J: {formato_decimal(metricas['costo_total'], 1)}")

    colisiones = metricas.get("colisiones")
    if colisiones is not None:
        lineas.append(f"• Colisiones: {colisiones}")

    if url_trace:
        lineas.append(f"\nTrace completo (JSON): {url_trace}")
    return "\n".join(lineas)


# ------------------------------------------------------------------ validación local de campo


def validar_parametros_campo(
    limites: dict,
    largo_m: float,
    ancho_m: float,
    *,
    cosechadoras: int | None = None,
    carros: int | None = None,
    plazo_dias: int | None = None,
    modo: str | None = None,
) -> list[str]:
    """Valida con los límites de `/api/campos/limites` usando los mismos mensajes que el servidor."""
    errores: list[str] = []
    minimo = float(limites.get("lado_minimo_m", 60))
    ha_max = float(limites.get("hectareas_max", 200))
    max_cos = int(limites.get("max_cosechadoras", 4))
    max_car = int(limites.get("max_carros", 4))
    max_plazo = int(limites.get("plazo_dias_max", 30))
    modos = limites.get("modos_de_cobro") or ["hora", "dia", "ha"]

    if largo_m <= 0 or ancho_m <= 0:
        errores.append("el largo y el ancho deben ser mayores a 0 m")
    else:
        if min(largo_m, ancho_m) < minimo:
            errores.append(f"el lado más corto debe medir al menos {minimo:.0f} m")
        ha = largo_m * ancho_m / 1e4
        if ha > ha_max:
            errores.append(f"el campo mide {ha:.1f} ha y el límite es {ha_max:g} ha")

    if cosechadoras is not None and not (1 <= cosechadoras <= max_cos):
        errores.append(f"las cosechadoras deben estar entre 1 y {max_cos}")
    if carros is not None and not (1 <= carros <= max_car):
        errores.append(f"los carros deben estar entre 1 y {max_car}")
    if plazo_dias is not None and not (1 <= plazo_dias <= max_plazo):
        errores.append(f"el plazo debe estar entre 1 y {max_plazo} días")
    if modo is not None and modo not in modos:
        errores.append(f"el modo de cobro debe ser uno de: {', '.join(modos)}")

    return errores


# ------------------------------------------------------------------ /campo


def texto_resumen_campo(
    largo_m: float,
    ancho_m: float,
    economia: dict,
    *,
    url_dashboard: str | None = None,
) -> str:
    flota = economia.get("flota") or {}
    costos = economia.get("costos") or {}
    ha = economia.get("hectareas", largo_m * ancho_m / 1e4)
    dias = economia.get("dias")
    dias_txt = "1 día" if dias == 1 else f"{dias} días"

    lineas = [
        f"Simulación de campo ({largo_m:g} × {ancho_m:g} m · {formato_decimal(ha, 1, 'ha')})",
        f"• Flota: {formato_flota(flota.get('cosechadoras', 0), flota.get('carros', 0))}",
        f"• Tiempo de cosecha: {formato_horas(economia.get('horas'))} ({dias_txt})",
        f"• Grano entregado: {formato_decimal(economia.get('toneladas_entregadas'), 1, 't')}",
    ]
    perdidas_t = economia.get("toneladas_perdidas")
    if perdidas_t:
        lineas.append(f"• Grano perdido por retraso: {formato_decimal(perdidas_t, 2, 't')}")

    litros = economia.get("litros_diesel")
    if litros is not None:
        l_ha = economia.get("litros_por_ha")
        l_ha_txt = f" ({l_ha:.1f} L/ha)" if l_ha is not None else ""
        lineas.append(f"• Diésel: {formato_decimal(litros, 1, 'L')}{l_ha_txt}")

    ocio_h = economia.get("ocio_h") or {}
    ocio_cos = {k: v for k, v in ocio_h.items() if k.startswith("cosechadora")}
    if ocio_cos:
        detalle_ocio = ", ".join(f"{k}: {formato_horas(v)}" for k, v in ocio_cos.items())
        lineas.append(f"• Tiempo ocioso: {detalle_ocio}")

    lineas.append(f"\nResumen financiero (cobro por {economia.get('modo_cobro', 'hora')}):")
    lineas.append(f"• Valor de la cosecha: {formato_pesos(economia.get('valor_cosecha'))}")
    lineas.append(f"• Costo total de cosechar: {formato_pesos(costos.get('total_cosecha'))}")
    lineas.append(
        f"  - Renta cosechadoras: {formato_pesos(costos.get('renta_cosechadoras'))} | "
        f"Carros: {formato_pesos(costos.get('renta_carros'))}"
    )
    lineas.append(
        f"  - Diésel: {formato_pesos(costos.get('diesel'))} | "
        f"Pérdidas por retraso: {formato_pesos(costos.get('perdidas_por_retraso'))}"
    )
    ganancia_ha = economia.get("ganancia_cosecha_por_ha")
    ganancia_ha_txt = f" ({formato_pesos(ganancia_ha)}/ha)" if ganancia_ha is not None else ""
    lineas.append(f"• Ganancia de la cosecha: {formato_pesos(economia.get('ganancia_cosecha'))}{ganancia_ha_txt}")
    lineas.append(f"• Utilidad del ciclo completo: {formato_pesos(economia.get('utilidad_ciclo'))}")
    eq = economia.get("punto_de_equilibrio_t_ha")
    if eq is not None:
        lineas.append(f"• Punto de equilibrio: {eq:.1f} t/ha")

    if url_dashboard:
        lineas.append(f"\nDashboard en la computadora del servidor: {url_dashboard}\n(abajo va el mismo dashboard como archivo)")
    return "\n".join(lineas)


# ------------------------------------------------------------------ /recomendar


def _barra_avance(hechas: int, total: int | None, ancho: int = 10) -> str:
    if not total or total <= 0:
        return ""
    llenas = max(0, min(ancho, round(ancho * hechas / total)))
    return f"[{'#' * llenas}{'-' * (ancho - llenas)}]"


def texto_avance_recomendacion(estado: dict, *, url_dashboard: str | None = None) -> str:
    situacion = estado.get("estado")
    if situacion == "terminada":
        return texto_resultado_recomendacion(estado, url_dashboard=url_dashboard)

    rid = estado.get("id", "?")
    campo = estado.get("campo") or {}
    largo = campo.get("largo_m", 0)
    ancho = campo.get("ancho_m", 0)
    ha = largo * ancho / 1e4 if largo and ancho else 0
    plazo = estado.get("plazo_dias")
    plazo_txt = f" · plazo: {plazo} {'día' if plazo == 1 else 'días'}" if plazo else " · sin plazo"
    encabezado = f"Recomendación {rid} ({largo:g} × {ancho:g} m · {ha:.1f} ha{plazo_txt})"

    if situacion == "en_fila":
        lugar = estado.get("lugar_en_fila", 1)
        cuerpo = f"Hay otra recomendación corriendo. Estás en el lugar {lugar} de la fila."
    elif situacion == "corriendo":
        avance = estado.get("avance") or {}
        hechas = avance.get("hechas", 0)
        total = avance.get("total")
        if total:
            barra = _barra_avance(hechas, total)
            cuerpo = f"Simulando flotas candidatas: {hechas} de {total} corridas {barra}"
        else:
            cuerpo = "Calculando estimaciones iniciales y preparando simulaciones..."
    elif situacion == "error":
        cuerpo = f"La recomendación falló: {estado.get('error') or 'error desconocido'}"
    else:
        cuerpo = f"Estado actual: {situacion}"

    lineas = [encabezado, cuerpo]
    if url_dashboard and situacion in ("en_fila", "corriendo"):
        lineas.append(f"Avance en el navegador de la computadora del servidor: {url_dashboard}")
    return "\n".join(lineas)


def texto_resultado_recomendacion(estado: dict, *, url_dashboard: str | None = None) -> str:
    rid = estado.get("id", "?")
    res = estado.get("resultado") or {}
    campo = res.get("campo") or estado.get("campo") or {}
    largo = campo.get("largo_m", 0)
    ancho = campo.get("ancho_m", 0)
    ha = campo.get("hectareas") or (largo * ancho / 1e4 if largo and ancho else 0)
    plazo = res.get("plazo_dias", estado.get("plazo_dias"))
    plazo_txt = f" · plazo: {plazo} {'día' if plazo == 1 else 'días'}" if plazo else " · sin plazo"

    lineas = [f"Recomendación de flota ({rid}) — {largo:g} × {ancho:g} m · {ha:.1f} ha{plazo_txt}"]

    recomendada = res.get("recomendada")
    flotas = res.get("flotas") or []
    fuera = res.get("fuera_de_plazo") or []

    if recomendada is None:
        lineas.append("\nNinguna flota simulada termina dentro del plazo pedido.")
    else:
        lineas.append(f"\nFlota recomendada: {formato_flota(recomendada[0], recomendada[1])}")
        ganadora = next((f for f in flotas if f.get("flota") == recomendada), None)
        if ganadora:
            ic = ganadora.get("ganancia_ic95")
            ic_txt = f" (± {formato_pesos(ic)})" if ic else ""
            lineas.append(f"• Ganancia media de la cosecha: {formato_pesos(ganadora.get('ganancia_media'))}{ic_txt}")
            lineas.append(f"• Costo medio de cosechar: {formato_pesos(ganadora.get('costo_cosecha_medio'))}")
            horas_m = ganadora.get("horas_medias")
            dias_m = ganadora.get("dias_medios")
            if horas_m is not None:
                dias_txt = f" ({dias_m:g} días)" if dias_m is not None else ""
                lineas.append(f"• Tiempo estimado: {formato_horas(horas_m)}{dias_txt}")
        if res.get("empate"):
            mayor = res.get("mayor_ganancia")
            if mayor and mayor != recomendada:
                lineas.append(
                    f"• Nota: empatada estadísticamente con {mayor[0]}+{mayor[1]}; "
                    "se eligió la de menor costo de cosecha."
                )
            else:
                lineas.append("• Nota: hay empate estadístico entre las mejores flotas.")

    if len(flotas) > 1:
        lineas.append("\nFlotas comparadas (dentro del plazo):")
        for fila in flotas:
            f = fila["flota"]
            marca = " *" if f == recomendada else ""
            lineas.append(
                f"• {f[0]}+{f[1]}{marca}: ganancia {formato_pesos(fila.get('ganancia_media'))}, "
                f"{formato_horas(fila.get('horas_medias'))}"
            )

    if fuera:
        resumen_fuera = ", ".join(
            f"{f['flota'][0]}+{f['flota'][1]} ({formato_horas(f.get('horas_max'))})" for f in fuera
        )
        lineas.append(f"\nDescartadas por exceder el plazo: {resumen_fuera}")

    sens = res.get("sensibilidad") or []
    cambios = [s for s in sens if s.get("cambia")]
    if sens:
        if not cambios:
            lineas.append("• Sensibilidad (±20 % en precios): la recomendación no cambia.")
        else:
            lineas.append(
                f"• Sensibilidad (±20 % en precios): cambia en {len(cambios)} de {len(sens)} escenarios de precio."
            )

    if url_dashboard:
        lineas.append(f"\nDashboard en la computadora del servidor: {url_dashboard}\n(abajo va el mismo dashboard como archivo)")
    return "\n".join(lineas)


def texto_recomendacion_perdida(rid: str) -> str:
    return (
        f"La recomendación {rid} ya no está disponible en el servidor.\n"
        "El servidor guarda las recomendaciones en memoria y probablemente se reinició; "
        "vuelve a pedirla con /recomendar."
    )
