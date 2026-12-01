"""Fichas de máquinas y del cultivo con el origen de cada dato (plan G realista, R0).

Cada campo de una ficha (`config/maquinas/*.json`) es `{"valor": "<número> <unidad>", "fuente": "<id>"}` o
`{"valor": ..., "supuesto": "<por qué>"}`, nunca los dos ni ninguno. Las fuentes están en `config/fuentes.json`.
El cargador rechaza un dato sin origen, una fuente que no existe, un campo desconocido o una unidad de otra
dimensión, y devuelve los valores en SI.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from . import unidades as u

RAIZ = Path(__file__).resolve().parents[2]
FUENTES = RAIZ / "config" / "fuentes.json"

# campo -> dimensión esperada, por tipo de ficha
CAMPOS: dict[str, dict[str, tuple[int, ...]]] = {
    "cosechadora": {
        "tolva": u.VOLUMEN, "descarga": u.CAUDAL, "tanque": u.VOLUMEN, "potencia": u.POTENCIA,
        "ancho_cabezal": u.LONGITUD, "radio_giro": u.LONGITUD,
        "velocidad_cosecha": u.VELOCIDAD, "velocidad_traslado": u.VELOCIDAD, "velocidad_vuelta": u.VELOCIDAD,
        "carga_motor_cosechando": u.ADIMENSIONAL, "carga_motor_traslado": u.ADIMENSIONAL,
        "consumo_ralenti": u.CAUDAL, "consumo_especifico": u.MASA_POR_ENERGIA,
    },
    "carro": {
        "capacidad": u.VOLUMEN, "descarga": u.CAUDAL, "tanque": u.VOLUMEN, "potencia": u.POTENCIA,
        "radio_giro": u.LONGITUD, "velocidad_vacio": u.VELOCIDAD, "velocidad_cargado": u.VELOCIDAD,
        "potencia_cargado": u.POTENCIA, "consumo_especifico_cargado": u.MASA_POR_ENERGIA,
        "potencia_vacio": u.POTENCIA, "consumo_especifico_vacio": u.MASA_POR_ENERGIA,
        "consumo_ralenti": u.CAUDAL,
    },
    "cultivo": {
        "peso_bushel": u.MASA, "volumen_bushel": u.VOLUMEN, "rendimiento": u.MASA_POR_AREA,
        "cv_rendimiento": u.ADIMENSIONAL, "densidad_diesel": u.MASA_POR_VOLUMEN, "longitud_correlacion": u.LONGITUD,
    },
    # Plan de costos y flota, F3: lo que cuesta y lo que paga la cosecha (config/precios/*.json)
    "precios": {
        "tarifa_cosecha": u.DINERO_POR_AREA, "proporcion_carro": u.ADIMENSIONAL,
        "renta_cosechadora": u.DINERO_POR_TIEMPO, "renta_carro": u.DINERO_POR_TIEMPO,
        "renta_incluye_diesel": u.ADIMENSIONAL, "precio_diesel": u.DINERO_POR_VOLUMEN, "precio_maiz": u.DINERO_POR_MASA,
        "perdida_por_dia": u.POR_TIEMPO, "jornada": u.ADIMENSIONAL, "costo_produccion": u.DINERO_POR_AREA,
        "limite_area": u.AREA, "area_por_defecto": u.AREA,
    },
}
# Campos que una ficha puede traer o no. Velocidad del carro sobre rastrojo, entre los surcos ya cosechados
# (politica.velocidad_por_suelo): si falta, va por el rastrojo a la misma velocidad que por el camino.
CAMPOS_OPCIONALES: dict[str, dict[str, tuple[int, ...]]] = {
    "carro": {"velocidad_rastrojo_vacio": u.VELOCIDAD, "velocidad_rastrojo_cargado": u.VELOCIDAD},
}


@dataclass(frozen=True)
class Ficha:
    """Valores en SI (`si`) y el origen de cada uno (`origen`: {campo: {"fuente": id} o {"supuesto": texto}})."""
    tipo: str
    modelo: str
    si: dict[str, float]
    origen: dict[str, dict[str, str]]
    texto: dict[str, str]  # el valor tal como está en la ficha, para el trace y los reportes


def cargar_fuentes(ruta: Path = FUENTES) -> dict[str, dict]:
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    fuentes = {k: v for k, v in datos.items() if not k.startswith("_")}
    for clave, f in fuentes.items():
        faltan = {"cita", "url", "consultada", "verificada"} - set(f)
        if faltan:
            raise ValueError(f"fuente {clave!r}: faltan {sorted(faltan)}")
    return fuentes


def cargar_ficha(ruta: str | Path, fuentes: dict[str, dict] | None = None) -> Ficha:
    """Carga y valida una ficha; falla con un mensaje claro si algún dato no tiene origen."""
    ruta = Path(ruta)
    if not ruta.is_absolute() and not ruta.exists():
        ruta = RAIZ / "config" / ruta
    fuentes = cargar_fuentes() if fuentes is None else fuentes
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    tipo = datos.get("tipo")
    if tipo not in CAMPOS:
        raise ValueError(f"{ruta.name}: tipo {tipo!r}; se esperaba uno de {sorted(CAMPOS)}")
    esperados = {**CAMPOS[tipo], **CAMPOS_OPCIONALES.get(tipo, {})}
    campos = {k: v for k, v in datos.items() if k not in ("tipo", "modelo")}
    desconocidos = set(campos) - set(esperados)
    if desconocidos:
        raise ValueError(f"{ruta.name}: campos desconocidos {sorted(desconocidos)}")
    faltan = set(CAMPOS[tipo]) - set(campos)
    if faltan:
        raise ValueError(f"{ruta.name}: faltan {sorted(faltan)}")
    si, origen, texto = {}, {}, {}
    for campo, dato in campos.items():
        if not isinstance(dato, dict) or "valor" not in dato:
            raise ValueError(f"{ruta.name}: {campo} debe ser {{'valor', 'fuente' | 'supuesto'}}")
        tiene = [k for k in ("fuente", "supuesto") if k in dato]
        if len(tiene) != 1:
            raise ValueError(f"{ruta.name}: {campo} necesita exactamente uno de 'fuente' o 'supuesto' (tiene {tiene})")
        extra = set(dato) - {"valor", "fuente", "supuesto"}
        if extra:
            raise ValueError(f"{ruta.name}: {campo} tiene claves desconocidas {sorted(extra)}")
        if "fuente" in dato and dato["fuente"] not in fuentes:
            raise ValueError(f"{ruta.name}: {campo} cita la fuente {dato['fuente']!r}, que no está en config/fuentes.json")
        if "supuesto" in dato and not str(dato["supuesto"]).strip():
            raise ValueError(f"{ruta.name}: {campo} tiene un supuesto vacío")
        if u.dimension(dato["valor"]) != esperados[campo]:
            raise ValueError(f"{ruta.name}: {campo} = {dato['valor']!r} no tiene la dimensión esperada")
        si[campo] = u.a_si(dato["valor"])
        origen[campo] = {tiene[0]: dato[tiene[0]]}
        texto[campo] = str(dato["valor"])
    return Ficha(tipo=tipo, modelo=str(datos.get("modelo", ruta.stem)), si=si, origen=origen, texto=texto)


@dataclass(frozen=True)
class Flota:
    """Lo que la simulación usa, ya derivado de las fichas: kg, s, m y m/s."""
    tolva_kg: int
    descarga_cosechadora_kg_s: float
    capacidad_carro_kg: int
    descarga_carro_kg_s: float
    rendimiento_kg_m2: float
    kg_por_litro: float  # densidad del grano
    cosechadora: Ficha
    carro: Ficha
    cultivo: Ficha


def flota(cosechadora: Ficha, carro: Ficha, cultivo: Ficha) -> Flota:
    """Deriva capacidades y tasas de grano en kg: volumen × (peso del bushel / volumen del bushel)."""
    densidad = cultivo.si["peso_bushel"] / cultivo.si["volumen_bushel"]  # kg/m³
    return Flota(
        tolva_kg=round(cosechadora.si["tolva"] * densidad),
        descarga_cosechadora_kg_s=cosechadora.si["descarga"] * densidad,
        capacidad_carro_kg=round(carro.si["capacidad"] * densidad),
        descarga_carro_kg_s=carro.si["descarga"] * densidad,
        rendimiento_kg_m2=cultivo.si["rendimiento"],
        kg_por_litro=densidad / 1000,
        cosechadora=cosechadora, carro=carro, cultivo=cultivo,
    )


def contrastes(f: Flota) -> dict[str, float]:
    """Órdenes de magnitud que una flota real debe cumplir (pruebas de R0):
    minutos para llenar la tolva, segundos para descargarla, tolvas que caben en el carro y ha/h teóricas."""
    c = f.cosechadora.si
    kg_por_s_cosechando = f.rendimiento_kg_m2 * c["ancho_cabezal"] * c["velocidad_cosecha"]
    return {
        "llenado_tolva_min": f.tolva_kg / kg_por_s_cosechando / 60,
        "descarga_tolva_s": f.tolva_kg / f.descarga_cosechadora_kg_s,
        "tolvas_por_carro": f.capacidad_carro_kg / f.tolva_kg,
        "ha_por_hora_teoricas": c["ancho_cabezal"] * c["velocidad_cosecha"] * 3600 / 1e4,
        "descarga_carro_min": f.capacidad_carro_kg / f.descarga_carro_kg_s / 60,
    }


def litros_por_hora_dlg(carro: Ficha, cultivo: Ficha, cargado: bool) -> float:
    """Consumo medido por el DLG del tractor del carro (cargado = transporte pesado), en L/h."""
    clave = "cargado" if cargado else "vacio"
    kw = carro.si[f"potencia_{clave}"] / 1e3
    g_kwh = carro.si[f"consumo_especifico_{clave}"] * 1e3 * 3.6e6  # kg/J -> g/kWh
    return kw * g_kwh / 1e3 / (cultivo.si["densidad_diesel"] / 1e3)  # kg/h ÷ kg/L


# ------------------------------------------------------------------ R1: tiempo real

# modo de cada máquina -> campo de velocidad de su ficha
MODOS = {
    "cosechadora": {"cosecha": "velocidad_cosecha", "traslado": "velocidad_traslado", "vuelta": "velocidad_vuelta"},
    "carro": {"vacio": "velocidad_vacio", "cargado": "velocidad_cargado"},
}
# modo sobre rastrojo -> (campo opcional de la ficha, campo de siempre que se usa si falta)
MODOS_RASTROJO = {
    "carro": {"vacio_rastrojo": ("velocidad_rastrojo_vacio", "velocidad_vacio"),
              "cargado_rastrojo": ("velocidad_rastrojo_cargado", "velocidad_cargado")},
}
CLAVES_REAL = {"segundos_por_tick", "horizonte_s", "jornada_max_s", "cosechadora", "carro", "cultivo"}
OPCIONALES_REAL = {"factores"}


def ticks_por_celda(velocidad_m_s: float, tamano_celda_m: float, segundos_por_tick: float) -> int:
    """Ticks que tarda una máquina en cruzar una celda (D1 del plan): el entero k ≥ 1 cuya velocidad
    resultante, celda / (k · dt), se acerca más a la real. Empate: el más lento (k mayor).
    Ejemplo: 12 km/h con celdas de 12 m y dt = 1.44 s da 2.5 ticks; k = 3 (10 km/h) erra por 2 km/h y k = 2
    (15 km/h) por 3, así que k = 3. Un `round` simple daría 2 (redondeo al par)."""
    exacto = tamano_celda_m / (velocidad_m_s * segundos_por_tick)
    candidatos = {max(1, math.floor(exacto)), max(1, math.ceil(exacto))}
    def error(k):
        return abs(tamano_celda_m / (k * segundos_por_tick) - velocidad_m_s)
    return min(candidatos, key=lambda k: (round(error(k), 12), -k))


def resolver_real(real: dict, tamano_celda_m: float) -> dict:
    """La sección `real` de un escenario, resuelta: fichas cargadas, flota en kg y ticks por celda por modo.

    Devuelve lo que el escenario necesita (capacidades y tasas por tick en kg, max_ticks, horizonte en ticks,
    `maquinas` para las hileras) y lo que va al trace (las fichas con su origen y las fuentes citadas)."""
    if not isinstance(real, dict):
        raise ValueError("config: real debe ser un objeto")
    desconocidas = set(real) - CLAVES_REAL - OPCIONALES_REAL
    if desconocidas:
        raise ValueError(f"config: real tiene claves desconocidas {sorted(desconocidas)}")
    faltan = CLAVES_REAL - set(real)
    if faltan:
        raise ValueError(f"config: a real le faltan {sorted(faltan)}")
    dt = real["segundos_por_tick"]
    for clave in ("segundos_por_tick", "horizonte_s", "jornada_max_s"):
        if not isinstance(real[clave], (int, float)) or isinstance(real[clave], bool) or real[clave] <= 0:
            raise ValueError(f"config: real.{clave} debe ser un número positivo")
    fuentes = cargar_fuentes()
    fichas = {rol: cargar_ficha(real[rol], fuentes) for rol in ("cosechadora", "carro", "cultivo")}
    fichas = _aplicar_factores(fichas, real.get("factores") or {})
    for rol in ("cosechadora", "carro"):
        if fichas[rol].tipo != rol:
            raise ValueError(f"config: real.{rol} apunta a una ficha de tipo {fichas[rol].tipo!r}")
    if fichas["cultivo"].tipo != "cultivo":
        raise ValueError("config: real.cultivo debe ser una ficha de tipo 'cultivo'")
    f = flota(fichas["cosechadora"], fichas["carro"], fichas["cultivo"])
    k = {rol: {modo: ticks_por_celda(fichas[rol].si[campo], tamano_celda_m, dt) for modo, campo in modos.items()}
         for rol, modos in MODOS.items()}
    for rol, modos in MODOS_RASTROJO.items():
        for modo, (campo, respaldo) in modos.items():
            si = fichas[rol].si
            k[rol][modo] = ticks_por_celda(si.get(campo, si[respaldo]), tamano_celda_m, dt)
    co, ca = fichas["cosechadora"].si, fichas["carro"].si
    citadas = sorted({o["fuente"] for fi in fichas.values() for o in fi.origen.values() if "fuente" in o})
    return {
        "segundos_por_tick": dt,
        "horizonte_ticks": max(1, round(real["horizonte_s"] / dt)),
        "max_ticks": math.ceil(real["jornada_max_s"] / dt - 1e-9),
        "ticks_por_celda": k,
        "capacidad_cosechadora": f.tolva_kg,
        "capacidad_carro": f.capacidad_carro_kg,
        "tasa_transferencia": max(1, round(f.descarga_cosechadora_kg_s * dt)),
        "tasa_descarga": max(1, round(f.descarga_carro_kg_s * dt)),
        "grano_por_celda": max(1, round(f.rendimiento_kg_m2 * tamano_celda_m ** 2)),
        # R3: mapa de rendimiento (media en kg por celda, coeficiente de variación y correlación en celdas)
        "rendimiento": {"media_kg": f.rendimiento_kg_m2 * tamano_celda_m ** 2, "cv": fichas["cultivo"].si["cv_rendimiento"],
                        "correlacion_celdas": max(1, round(fichas["cultivo"].si["longitud_correlacion"] / tamano_celda_m))},
        "maquinas": {
            "radio_giro_m": round(co["radio_giro"], 6), "velocidad_cosecha_kmh": round(co["velocidad_cosecha"] * 3.6, 6),
            "velocidad_vuelta_kmh": round(co["velocidad_vuelta"] * 3.6, 6), "radio_giro_carro_m": round(ca["radio_giro"], 6),
            "velocidad_carro_kmh": round(ca["velocidad_vacio"] * 3.6, 6),
        },
        # R4: litros por hora según el estado y los tanques (L). Carro: mediciones del DLG; cosechadora:
        # potencia × carga del motor × consumo específico (supuesto); ralentí: supuesto de cada ficha.
        "litros_por_hora": litros_por_hora(fichas["cosechadora"], fichas["carro"], fichas["cultivo"]),
        "tanques_l": {"cosechadora": round(co["tanque"] * 1e3, 3), "carro": round(ca["tanque"] * 1e3, 3)},
        "fichas": {rol: {"modelo": fi.modelo, "valores": fi.texto, "origen": fi.origen} for rol, fi in fichas.items()},
        "fuentes": {clave: fuentes[clave] for clave in citadas},
        "rutas": {rol: str(real[rol]) for rol in ("cosechadora", "carro", "cultivo")},
    }


def litros_por_hora(cosechadora: Ficha, carro: Ficha, cultivo: Ficha) -> dict[str, dict[str, float]]:
    """Consumo de diésel en L/h por máquina y modo (R4, docs/decisiones.md).

    - Cosechadora: P · X · consumo específico / densidad del diésel, con X la carga del motor (cosechando o en
      traslado); ralentí con el supuesto de la ficha.
    - Carro: lo que midió el DLG del tractor (transporte pesado = cargado, ligero = vacío); ralentí, supuesto."""
    co = cosechadora.si
    rho = cultivo.si["densidad_diesel"] / 1e3  # kg/L
    g_kwh = co["consumo_especifico"] * 1e3 * 3.6e6
    def cos(carga):
        return co["potencia"] / 1e3 * carga * g_kwh / 1e3 / rho
    return {
        "cosechadora": {"cosecha": round(cos(co["carga_motor_cosechando"]), 3),
                        "traslado": round(cos(co["carga_motor_traslado"]), 3),
                        "ralenti": round(co["consumo_ralenti"] * 3.6e6, 3)},
        "carro": {"cargado": round(litros_por_hora_dlg(carro, cultivo, True), 3),
                  "vacio": round(litros_por_hora_dlg(carro, cultivo, False), 3),
                  "ralenti": round(carro.si["consumo_ralenti"] * 3.6e6, 3)},
    }


def _aplicar_factores(fichas: dict[str, Ficha], factores: dict) -> dict[str, Ficha]:
    """R5, análisis de sensibilidad: `real.factores = {rol: {campo: multiplicador}}` multiplica el valor de la ficha
    (por ejemplo {"carro": {"velocidad_vacio": 1.2}}). El origen del dato queda anotado con el factor."""
    if not isinstance(factores, dict):
        raise ValueError("config: real.factores debe ser {rol: {campo: multiplicador}}")
    nuevas = dict(fichas)
    for rol, campos in factores.items():
        if rol not in fichas or not isinstance(campos, dict):
            raise ValueError(f"config: real.factores: rol {rol!r} desconocido (cosechadora, carro o cultivo)")
        ficha = fichas[rol]
        si, origen, texto = dict(ficha.si), {k: dict(v) for k, v in ficha.origen.items()}, dict(ficha.texto)
        for campo, factor in campos.items():
            if campo not in si:
                raise ValueError(f"config: real.factores.{rol}: campo {campo!r} desconocido")
            if not isinstance(factor, (int, float)) or isinstance(factor, bool) or factor <= 0:
                raise ValueError(f"config: real.factores.{rol}.{campo} debe ser un número positivo")
            si[campo] *= factor
            origen[campo]["factor"] = factor
            texto[campo] = f"{texto[campo]} × {factor}"
        nuevas[rol] = Ficha(tipo=ficha.tipo, modelo=ficha.modelo, si=si, origen=origen, texto=texto)
    return nuevas


# ------------------------------------------------------------------ F3: precios

DIA_S = 86400.0


def cargar_precios(ruta: str | Path = "precios/mexico_2026.json", fuentes: dict[str, dict] | None = None) -> dict:
    """Ficha de precios (plan de costos y flota, F3) en las unidades del dueño: MXN/día, MXN/L, MXN/t, MXN/ha, h y
    ha; la pérdida como fracción por día. Además el origen de cada dato (`origen`) y el texto de la ficha (`texto`)
    para los reportes. Falla si la ficha no es de precios o si `renta_incluye_diesel` no es 0 o 1."""
    ficha = cargar_ficha(ruta, fuentes)
    if ficha.tipo != "precios":
        raise ValueError(f"{Path(ruta).name}: tipo {ficha.tipo!r}; se esperaba 'precios'")
    si = ficha.si
    if si["renta_incluye_diesel"] not in (0.0, 1.0):
        raise ValueError(f"{Path(ruta).name}: renta_incluye_diesel debe ser 0 o 1")
    for campo in ("tarifa_cosecha", "renta_cosechadora", "renta_carro", "precio_diesel", "precio_maiz", "jornada",
                  "limite_area", "area_por_defecto"):
        if si[campo] <= 0:
            raise ValueError(f"{Path(ruta).name}: {campo} debe ser positivo")
    if not 0 <= si["perdida_por_dia"] * DIA_S < 1:
        raise ValueError(f"{Path(ruta).name}: perdida_por_dia debe estar entre 0 y 100 %/día")
    if not 0 < si["jornada"] <= 1:
        raise ValueError(f"{Path(ruta).name}: jornada debe estar entre 0 y 24 h/día")
    if si["area_por_defecto"] > si["limite_area"]:
        raise ValueError(f"{Path(ruta).name}: area_por_defecto pasa del límite")
    def r(x: float) -> float:
        return round(x, 6)  # quita el ruido de las conversiones (187999.99999999997 -> 188000.0)
    return {
        "modelo": ficha.modelo,
        "tarifa_cosecha_ha": r(si["tarifa_cosecha"] * 1e4),
        "proporcion_carro": r(si["proporcion_carro"]),
        "renta_cosechadora_dia": r(si["renta_cosechadora"] * DIA_S),
        "renta_carro_dia": r(si["renta_carro"] * DIA_S),
        "renta_incluye_diesel": si["renta_incluye_diesel"] == 1.0,
        "precio_diesel_l": r(si["precio_diesel"] * 1e-3),
        "precio_maiz_t": r(si["precio_maiz"] * 1e3),
        "perdida_por_dia": r(si["perdida_por_dia"] * DIA_S),
        "jornada_h": r(si["jornada"] * 24),
        "costo_produccion_ha": r(si["costo_produccion"] * 1e4),
        "limite_ha": r(si["limite_area"] / 1e4),
        "area_por_defecto_ha": r(si["area_por_defecto"] / 1e4),
        "origen": ficha.origen,
        "texto": ficha.texto,
    }
