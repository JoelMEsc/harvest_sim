"""Publicación de corridas, experimentos y actividad en Firestore para el dashboard web.

El dashboard (carpeta `web/`, en Firebase Hosting) solo lee Firestore; Python es la única fuente de
verdad y es el único que escribe (con una cuenta de servicio, nunca desde el navegador).

Colecciones (los tipos están en `web/src/types/datos.ts`):
- `corridas/{id}`: resumen de una corrida (métricas, unidades reales, economía, series reducidas,
  mapas de calor y tramos de estado por agente) y `corridas/{id}/replay/{i}`: el replay compacto
  partido en trozos (cada doc de Firestore pesa como máximo 1 MiB).
- `experimentos/{nombre}`: resumen y comparación pareada de un experimento.
- `recomendaciones/{id}`: salida de `datos.flota.recomendar`.
- `actividad/{id}`: eventos del servidor, del bot y del publicador.
- `meta/estado`: contadores y fecha de la última publicación.

Las funciones `resumen_corrida`, `replay_de` y `experimento_doc` son puras (sin red) y tienen pruebas;
`Publicador` es la parte que escribe, con `firebase-admin` (requirements-publicar.txt).
Credenciales: `GOOGLE_APPLICATION_CREDENTIALS` o `HARVEST_FIREBASE_CREDENCIALES` (ruta del JSON de la
cuenta de servicio, fuera del repo).
"""

from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

from .datos.formato import COSECHADORA
from .datos.linea_de_tiempo import linea_de_tiempo
from .datos.metricas import mapa_por_celda, series_temporales

PROYECTO = "harvest-db977"
MAX_PUNTOS_SERIE = 600
MAX_CUADROS_REPLAY = 3000
TAMANO_TROZO = 800_000  # caracteres por doc de replay (< 1 MiB con margen)
MAX_TRAMOS_POR_AGENTE = 3000
CLAVES_REALES = ("tiempo_completacion_h", "tiempo_ocioso_total_h", "toneladas_entregadas", "hectareas",
                 "ha_por_hora", "ha_por_hora_por_cosechadora", "litros_por_ha", "litros_por_tonelada")


def ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _escalares(d: dict) -> dict:
    return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in (d or {}).items() if _numero(v)}


def _reducir(valores: list, indices: list[int]) -> list:
    return [None if valores[i] is None else (round(valores[i], 4) if isinstance(valores[i], float) else valores[i])
            for i in indices]


def _indices(n: int, maximo: int) -> list[int]:
    if n <= maximo:
        return list(range(n))
    paso = (n - 1) / (maximo - 1)
    return sorted({round(i * paso) for i in range(maximo)})


def _tramos(estados: list) -> list[dict]:
    tramos: list[dict] = []
    for t, e in enumerate(estados):
        if tramos and tramos[-1]["estado"] == e:
            tramos[-1]["fin"] = t + 1
        else:
            tramos.append({"inicio": t, "fin": t + 1, "estado": e})
    if len(tramos) > MAX_TRAMOS_POR_AGENTE:  # funde los más cortos con el anterior hasta caber
        minimo = 1
        while len(tramos) > MAX_TRAMOS_POR_AGENTE:
            minimo *= 2
            fundidos: list[dict] = []
            for tr in tramos:
                if fundidos and (tr["fin"] - tr["inicio"] < minimo or fundidos[-1]["estado"] == tr["estado"]):
                    fundidos[-1]["fin"] = tr["fin"]
                else:
                    fundidos.append(dict(tr))
            tramos = fundidos
    return tramos


def _celdas(valor) -> list[list[int]]:
    """Lista de [x, y] si el valor tiene esa forma; si no (p. ej. caminos como polilíneas), vacía."""
    if isinstance(valor, list) and all(isinstance(c, list) and len(c) == 2 and all(isinstance(n, int) for n in c)
                                       for c in valor):
        return [list(c) for c in valor]
    return []


def id_corrida(escenario: str, estrategia: str, seed: int) -> str:
    return f"{escenario}__{estrategia}__s{seed}"


def resumen_corrida(trace: dict, *, id: str, escenario: str, estrategia: str, seed: int, titulo: str | None = None,
                    grupo: str = "prueba", origen: str = "publicador", economia: dict | None = None) -> dict:
    """El doc `corridas/{id}` (sin el replay)."""
    linea = linea_de_tiempo(trace)
    series = series_temporales(linea)
    idx = _indices(len(series["tick"]), MAX_PUNTOS_SERIE)
    por_agente = {}
    for a, s in series["por_agente"].items():
        por_agente[a] = {"carga": _reducir(s["carga"], idx),
                         "combustible": _reducir(s["combustible"], idx) if "combustible" in s else [None] * len(idx),
                         "ocioso_acumulado": _reducir(s["ocioso_acumulado"], idx) if "ocioso_acumulado" in s
                         else [0] * len(idx)}
    metricas = trace.get("metricas") or {}
    mundo = trace["mundo"]
    agentes = []
    m_agente = metricas.get("por_agente") or {}
    for a in trace["agentes"]:
        estados = linea.estado.get(a["id"], [])
        conteo: dict[str, int] = {}
        for e in estados:
            if e is not None:
                conteo[e] = conteo.get(e, 0) + 1
        agentes.append({
            "id": a["id"], "tipo": "COSECHADORA" if a["tipo"] == COSECHADORA else "CARRO",
            "capacidad": a.get("capacidad", 0), "ticks_por_estado": conteo,
            "tramos": _tramos(estados), "metricas": _escalares(m_agente.get(a["id"], {})),
        })

    def mapa(criterio: str) -> dict:
        matriz = mapa_por_celda(linea, criterio)
        return {"ancho": mundo["ancho"], "alto": mundo["alto"], "datos": [v for fila in matriz for v in fila]}

    reales = {k: metricas[k] for k in CLAVES_REALES if _numero(metricas.get(k))}
    tamano = mundo.get("tamano_celda_m")
    return {
        "id": id, "escenario": escenario, "titulo": titulo or escenario, "grupo": grupo,
        "estrategia": estrategia, "seed": seed, "schema_version": trace["schema_version"], "origen": origen,
        "creado": ahora_iso(),
        "mundo": {"ancho": mundo["ancho"], "alto": mundo["alto"], "tamano_celda_m": tamano,
                  "hectareas": metricas.get("hectareas") if _numero(metricas.get("hectareas")) else None,
                  "num_cosechadoras": sum(1 for a in trace["agentes"] if a["tipo"] == COSECHADORA),
                  "num_carros": sum(1 for a in trace["agentes"] if a["tipo"] != COSECHADORA),
                  "segundos_por_tick": mundo.get("segundos_por_tick")},
        "metricas": _escalares(metricas),
        "reales": reales or None,
        "economia": economia,
        "agentes": agentes,
        "series": {
            "tick": _reducir(series["tick"], idx),
            "ocioso_acumulado": _reducir(series["ocioso_acumulado"], idx),
            "cosechado_acumulado": _reducir(series["cosechado_acumulado"], idx),
            "entregado_en_bodega": _reducir(series["entregado_en_bodega"], idx),
            "en_transito": _reducir(series["en_transito"], idx),
            "distancia_cosechadora_carro": _reducir(series["distancia_cosechadora_carro"], idx),
            "bloqueos_acumulados": _reducir(series["bloqueos_acumulados"], idx),
            "por_agente": por_agente,
        },
        "mapas": {"espera": mapa("espera"), "trafico": mapa("trafico")},
        "replay_trozos": 0,
    }


def replay_de(trace: dict) -> dict:
    """Replay compacto para el mapa 2D del dashboard (formato `Replay` de web/src/types/datos.ts)."""
    linea = linea_de_tiempo(trace)
    mundo = trace["mundo"]
    ids = [a["id"] for a in trace["agentes"]]
    estados: list[str] = []
    indice: dict[str, int] = {}

    def idx_estado(e) -> int:
        e = e or "?"
        if e not in indice:
            indice[e] = len(estados)
            estados.append(e)
        return indice[e]

    total = linea.num_ticks
    paso = max(1, math.ceil(total / MAX_CUADROS_REPLAY))
    cuadros = []
    pendientes: list[list[int]] = []
    for t in linea.ticks:
        pendientes.extend([list(c) for c in linea.celdas_nuevas[t]])
        if t % paso and t != total - 1:
            continue
        fila = []
        for a in ids:
            p = linea.pose[a][t]
            x, y = (p[0], p[1]) if p is not None else (-1, -1)
            fila.append([x, y, idx_estado(linea.estado[a][t]), linea.carga[a][t] or 0])
        cuadros.append({"t": t, "a": fila, "c": pendientes})
        pendientes = []
    bases = mundo.get("bases") or {}
    return {
        "mundo": {"ancho": mundo["ancho"], "alto": mundo["alto"], "bodega": list(mundo.get("bodega", [0, 0])),
                  "bases": {k: list(v) for k, v in bases.items()} if isinstance(bases, dict) else {},
                  "obstaculos": _celdas(mundo.get("obstaculos")),
                  "fuera_de_campo": _celdas(mundo.get("fuera_de_campo")),
                  "caminos": _celdas(mundo.get("caminos"))},
        "agentes": [{"id": a["id"], "tipo": "COSECHADORA" if a["tipo"] == COSECHADORA else "CARRO",
                     "capacidad": a.get("capacidad", 0)} for a in trace["agentes"]],
        "estados": estados,
        "paso": paso,
        "cuadros": cuadros,
    }


def resumen_liviano(doc: dict) -> dict:
    """El doc de `resumenes/{id}`: lo que necesitan las listas y tablas del dashboard (sin series, mapas ni
    tramos), para no bajar ~100 KB por corrida al listar."""
    ligero = {k: v for k, v in doc.items() if k not in ("series", "mapas", "agentes")}
    ligero["agentes"] = [{k: v for k, v in a.items() if k != "tramos"} for a in doc.get("agentes", [])]
    return ligero


def trozos(texto: str, tamano: int = TAMANO_TROZO) -> list[str]:
    return [texto[i:i + tamano] for i in range(0, len(texto), tamano)] or [""]


def experimento_doc(nombre: str, definicion: dict, resumen: list[dict], comparacion: list[dict],
                    filas: int) -> dict:
    """El doc `experimentos/{nombre}` a partir de las filas de resumen.csv y comparacion.csv."""
    def limpiar(fila: dict) -> dict:
        salida = {}
        for k, v in fila.items():
            if isinstance(v, str):
                try:
                    v = float(v) if v.strip() not in ("", "nan") else None
                    if v is not None and v.is_integer() and k in ("seed", "repeticion", "rep"):
                        v = int(v)
                except ValueError:
                    pass
            if isinstance(v, float) and not math.isfinite(v):
                v = None
            salida[k] = v
        return salida

    return {
        "nombre": nombre, "descripcion": definicion.get("descripcion", ""),
        "metrica": definicion.get("metrica", "tiempo_completacion"),
        "escenarios": [Path(e).stem for e in definicion.get("escenarios", [])],
        "estrategias": definicion.get("estrategias", []), "referencia": definicion.get("referencia"),
        "barrido": definicion.get("barrido") or {},
        "resumen": [limpiar(f) for f in resumen], "comparacion": [limpiar(f) for f in comparacion],
        "filas": filas, "creado": ahora_iso(),
    }


def ruta_credenciales() -> str | None:
    for var in ("HARVEST_FIREBASE_CREDENCIALES", "GOOGLE_APPLICATION_CREDENTIALS"):
        ruta = os.environ.get(var)
        if ruta and Path(ruta).is_file():
            return ruta
    defecto = Path.home() / ".secrets" / "harvest-firebase.json"
    return str(defecto) if defecto.is_file() else None


class Publicador:
    """Escribe en Firestore con firebase-admin. `cliente` es inyectable (pruebas)."""

    def __init__(self, cliente=None, credenciales: str | None = None):
        if cliente is None:
            import firebase_admin
            from firebase_admin import credentials, firestore

            ruta = credenciales or ruta_credenciales()
            if ruta is None:
                raise RuntimeError("no hay credenciales de Firebase: define HARVEST_FIREBASE_CREDENCIALES con la "
                                   "ruta del JSON de la cuenta de servicio")
            try:
                app = firebase_admin.get_app("harvest")
            except ValueError:
                app = firebase_admin.initialize_app(credentials.Certificate(ruta), {"projectId": PROYECTO},
                                                    name="harvest")
            cliente = firestore.client(app)
        self.db = cliente

    def corrida(self, trace: dict, **datos) -> str:
        doc = resumen_corrida(trace, **datos)
        texto = json.dumps(replay_de(trace), separators=(",", ":"))
        partes = trozos(texto)
        doc["replay_trozos"] = len(partes)
        ref = self.db.collection("corridas").document(doc["id"])
        for viejo in ref.collection("replay").stream():
            viejo.reference.delete()
        ref.set(doc)
        self.db.collection("resumenes").document(doc["id"]).set(resumen_liviano(doc))
        for i, parte in enumerate(partes):
            ref.collection("replay").document(f"{i:03d}").set({"i": i, "datos": parte})
        return doc["id"]

    def experimento(self, doc: dict) -> str:
        self.db.collection("experimentos").document(doc["nombre"]).set(doc)
        return doc["nombre"]

    def recomendacion(self, rid: str, resultado: dict) -> str:
        self.db.collection("recomendaciones").document(rid).set(
            json.loads(json.dumps({**resultado, "id": rid, "creado": ahora_iso()}, default=str)))
        return rid

    def actividad(self, evento: dict) -> str:
        ref = self.db.collection("actividad").document()
        ref.set({**evento, "id": ref.id, "creado": evento.get("creado") or ahora_iso()})
        return ref.id

    def estado(self, version: str) -> None:
        corridas = sum(1 for _ in self.db.collection("corridas").select([]).stream())
        experimentos = sum(1 for _ in self.db.collection("experimentos").select([]).stream())
        self.db.collection("meta").document("estado").set(
            {"actualizado": ahora_iso(), "num_corridas": corridas, "num_experimentos": experimentos,
             "version": version})
