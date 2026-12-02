"""Pruebas de los manejadores de Telegram (`comandos.py`) con objetos falsos, sin red ni Telegram."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from harvest_bot.cliente import ErrorConexion, RecursoNoEncontrado
from harvest_bot.comandos import ManejadoresBot


# ------------------------------------------------------------------ dobles de prueba


class MensajeFalso:
    def __init__(self, texto: str = "", reply_markup=None):
        self.texto = texto
        self.reply_markup = reply_markup
        self.respuestas: list[MensajeFalso] = []
        self.ediciones: list[tuple[str, object]] = []
        self.documentos: list[tuple[str, bytes, str]] = []

    async def reply_text(self, texto: str, reply_markup=None):
        nuevo = MensajeFalso(texto, reply_markup)
        self.respuestas.append(nuevo)
        return nuevo

    async def edit_text(self, texto: str, reply_markup=None):
        self.texto = texto
        self.reply_markup = reply_markup
        self.ediciones.append((texto, reply_markup))
        return self

    async def reply_document(self, document, caption=None):
        self.documentos.append((document.filename, document.input_file_content, caption))
        return self


class CallbackQueryFalso:
    def __init__(self, data: str):
        self.data = data
        self.answers: list[tuple[str | None, bool]] = []
        self.ediciones: list[tuple[str, object]] = []

    async def answer(self, text: str | None = None, show_alert: bool = False):
        self.answers.append((text, show_alert))

    async def edit_text(self, texto: str, reply_markup=None):
        self.ediciones.append((texto, reply_markup))


def _update(chat_id: int = 100, *, callback_data: str | None = None):
    msg = MensajeFalso()
    query = CallbackQueryFalso(callback_data) if callback_data is not None else None
    upd = SimpleNamespace(
        effective_chat=SimpleNamespace(id=chat_id),
        effective_message=None if query is not None else msg,
        callback_query=query,
    )
    return upd, msg, query


def _ctx(*args: str):
    return SimpleNamespace(args=list(args))


class ClienteFalso:
    def __init__(self):
        self.base_url = "http://127.0.0.1:8000"
        self.falla_salud = False
        self.simulaciones_pedidas = 0
        self.traces_descargados = 0
        self.dashboards_pedidos: list[str] = []
        self.estados_rec: list[dict | Exception] = []
        self._indice_rec = 0

    async def salud(self):
        if self.falla_salud:
            raise ErrorConexion("No pude conectar con el servidor de harvest_sim.")
        return {"estado": "ok", "schema_version": "2.2", "simulador": "real"}

    async def escenarios(self):
        return {
            "grupos": {"principal": {"titulo": "Campo real", "orden": 1}},
            "estrategias_info": {"anticipada_plus": {"titulo": "Aviso anticipado + bodega"}},
            "escenarios": [
                {
                    "nombre": "escenario_g_real",
                    "titulo": "El Pueblito · máquinas reales",
                    "descripcion": "Campo real.",
                    "grupo": "principal",
                    "recomendado": True,
                    "duracion_aprox_s": 40,
                    "con_azar": True,
                    "estrategia_sugerida": "anticipada_plus",
                    "estrategias": ["base", "anticipada_plus"],
                }
            ],
        }

    async def correr_escenario(self, nombre: str, estrategia=None, seed=None):
        if nombre == "no_existe":
            raise RecursoNoEncontrado("escenario 'no_existe' no existe", status_code=404)
        return {
            "meta": {"escenario": nombre},
            "metricas": {
                "agentes": {"cosechadoras": 2, "carros": 2},
                "hectareas": 25.5,
                "tiempo_completacion_h": 2.84,
                "tiempo_ocioso_total_h": 0.1,
                "porcentaje_ocioso": 3.5,
                "toneladas_entregadas": 114.8,
                "porcentaje_entregado": 100.0,
                "combustible_usado": 380.0,
                "litros_por_ha": 14.9,
                "colisiones": 0,
            },
        }

    async def limites_campo(self):
        return {
            "lado_minimo_m": 60,
            "hectareas_max": 200,
            "max_cosechadoras": 4,
            "max_carros": 4,
            "plazo_dias_max": 30,
            "modos_de_cobro": ["hora", "dia", "ha"],
        }

    async def simular_campo(self, largo_m, ancho_m, cosechadoras, carros, *, seed=0, estrategia=None):
        self.traces_descargados += 1
        return {"metricas": {}}

    async def economia_campo(self, largo_m, ancho_m, cosechadoras, carros, *, seed=0, estrategia=None, modo="hora"):
        self.simulaciones_pedidas += 1
        return {
            "modo_cobro": modo,
            "flota": {"cosechadoras": cosechadoras, "carros": carros},
            "hectareas": largo_m * ancho_m / 1e4,
            "horas": 8.5,
            "dias": 1,
            "toneladas_entregadas": 450.0,
            "toneladas_perdidas": 0.0,
            "litros_diesel": 1500.0,
            "litros_por_ha": 15.0,
            "costos": {
                "renta_cosechadoras": 30000.0,
                "renta_carros": 15000.0,
                "diesel": 35000.0,
                "perdidas_por_retraso": 0.0,
                "total_cosecha": 80000.0,
            },
            "valor_cosecha": 2000000.0,
            "ganancia_cosecha": 1920000.0,
            "ganancia_cosecha_por_ha": 19200.0,
            "utilidad_ciclo": -200000.0,
            "punto_de_equilibrio_t_ha": 11.4,
            "ocio_h": {"cosechadora_1": 0.2},
        }

    async def crear_recomendacion(self, largo_m, ancho_m, *, plazo_dias=None, **_kwargs):
        return {
            "id": "r1",
            "estado": "en_fila",
            "lugar_en_fila": 1,
            "campo": {"largo_m": largo_m, "ancho_m": ancho_m},
            "plazo_dias": plazo_dias,
            "avance": {"hechas": 0, "total": None},
        }

    async def estado_recomendacion(self, rid: str):
        item = self.estados_rec[min(self._indice_rec, len(self.estados_rec) - 1)]
        self._indice_rec += 1
        if isinstance(item, Exception):
            raise item
        return item

    async def dashboard_simulacion(self, largo_m, ancho_m, cosechadoras, carros, **_kwargs):
        self.dashboards_pedidos.append("simulacion")
        return b"<!DOCTYPE html><img src='data:image/png;base64,AAA'>"

    async def dashboard_recomendacion(self, rid: str):
        self.dashboards_pedidos.append(rid)
        return b"<!DOCTYPE html>recomendacion"

    def url_trace(self, nombre, estrategia=None, seed=None):
        return f"{self.base_url}/api/escenarios/{nombre}/trace"

    def url_dashboard_simulacion(self, largo_m, ancho_m, cosechadoras, carros, **_kwargs):
        return f"{self.base_url}/dashboard/simulacion?largo_m={largo_m}&ancho_m={ancho_m}"

    def url_dashboard_recomendacion(self, rid: str):
        return f"{self.base_url}/dashboard/{rid}"


# ------------------------------------------------------------------ pruebas


def test_chat_no_autorizado_es_rechazado():
    async def ejecutar():
        bot = ManejadoresBot(ClienteFalso(), chats_permitidos={100})
        upd, msg, _ = _update(chat_id=999)
        await bot.estado(upd, _ctx())
        assert "no está autorizado" in msg.respuestas[0].texto
        assert "999" in msg.respuestas[0].texto

        upd_cb, _, query = _update(chat_id=999, callback_data="esc:escenario_g_real")
        await bot.boton_escenario(upd_cb, _ctx())
        assert query.answers == [("Chat no autorizado.", True)]

    asyncio.run(ejecutar())


def test_prioridad_estado_y_ayuda():
    async def ejecutar():
        cliente = ClienteFalso()
        bot = ManejadoresBot(cliente, chats_permitidos={100})

        upd, msg, _ = _update()
        await bot.ayuda(upd, _ctx())
        assert "/estado" in msg.respuestas[0].texto and "/recomendar" in msg.respuestas[0].texto

        upd, msg, _ = _update()
        await bot.estado(upd, _ctx())
        assert "Estado del servidor: OK" in msg.respuestas[0].texto

        cliente.falla_salud = True
        upd, msg, _ = _update()
        await bot.estado(upd, _ctx())
        assert "No se pudo consultar el estado" in msg.respuestas[0].texto

    asyncio.run(ejecutar())


def test_escenarios_con_botones_y_ejecucion_por_callback():
    async def ejecutar():
        bot = ManejadoresBot(ClienteFalso(), chats_permitidos={100})
        upd, msg, _ = _update()
        await bot.escenarios(upd, _ctx())
        resp = msg.respuestas[0]
        assert "El Pueblito · máquinas reales" in resp.texto
        assert resp.reply_markup is not None
        assert resp.reply_markup.inline_keyboard[0][0].callback_data == "esc:escenario_g_real"

        upd_det, _, q_det = _update(callback_data="esc:escenario_g_real")
        await bot.boton_escenario(upd_det, _ctx())
        texto_det, markup_det = q_det.ediciones[-1]
        assert "Elige una estrategia" in texto_det
        botones = [b.callback_data for fila in markup_det.inline_keyboard for b in fila]
        assert "run:escenario_g_real|anticipada_plus" in botones
        assert "esc_lista" in botones

        upd_run, _, q_run = _update(callback_data="run:escenario_g_real|anticipada_plus")
        await bot.boton_escenario(upd_run, _ctx())
        assert "Corriendo escenario_g_real" in q_run.ediciones[0][0]
        assert "2.8 h" in q_run.ediciones[-1][0]
        assert "114.8 t" in q_run.ediciones[-1][0]

    asyncio.run(ejecutar())


def test_correr_valido_y_errores():
    async def ejecutar():
        bot = ManejadoresBot(ClienteFalso(), chats_permitidos={100})

        upd, msg, _ = _update()
        await bot.correr(upd, _ctx("escenario_g_real", "anticipada_plus", "3"))
        progreso = msg.respuestas[0]
        assert "Corriendo escenario_g_real" in progreso.ediciones[0][0] or "2.8 h" in progreso.texto
        assert "2.8 h" in progreso.texto
        assert "seed: 3" in progreso.texto

        upd, msg, _ = _update()
        await bot.correr(upd, _ctx("no_existe"))
        assert "no existe" in msg.respuestas[0].texto

        upd, msg, _ = _update()
        await bot.correr(upd, _ctx())
        assert "Uso: /correr" in msg.respuestas[0].texto

    asyncio.run(ejecutar())


def test_campo_valida_limites_antes_de_simular_y_devuelve_pesos():
    async def ejecutar():
        cliente = ClienteFalso()
        bot = ManejadoresBot(cliente, chats_permitidos={100})

        upd, msg, _ = _update()
        await bot.campo(upd, _ctx("50", "200", "2", "2"))
        assert "el lado más corto debe medir al menos 60 m" in msg.respuestas[0].texto
        assert cliente.simulaciones_pedidas == 0, "no debe simular si falla validación local"

        upd, msg, _ = _update()
        await bot.campo(upd, _ctx("1000", "1000", "2", "2"))
        assert cliente.simulaciones_pedidas == 1
        assert cliente.traces_descargados == 0, "el resumen sale de /api/economia; no descarga el trace"
        assert "$1,920,000 MXN" in msg.respuestas[0].texto
        assert "/dashboard/simulacion?" in msg.respuestas[0].texto
        assert len(msg.documentos) == 1, "el dashboard va adjunto (la liga a 127.0.0.1 no abre desde el celular)"
        nombre, contenido, _ = msg.documentos[0]
        assert nombre == "dashboard_campo_1000x1000m_2+2.html"
        assert contenido.startswith(b"<!DOCTYPE html>")

    asyncio.run(ejecutar())


def test_recomendar_edita_un_solo_mensaje_y_maneja_404():
    async def ejecutar():
        cliente = ClienteFalso()
        campo = {"largo_m": 1000.0, "ancho_m": 1000.0}
        corriendo_1 = {"id": "r1", "estado": "corriendo", "campo": campo, "plazo_dias": 1, "avance": {"hechas": 1, "total": 4}}
        terminada = {
            "id": "r1",
            "estado": "terminada",
            "campo": campo,
            "plazo_dias": 1,
            "avance": {"hechas": 4, "total": 4},
            "resultado": {
                "campo": {**campo, "hectareas": 100.0},
                "plazo_dias": 1,
                "recomendada": [2, 2],
                "mayor_ganancia": [2, 2],
                "empate": False,
                "flotas": [
                    {"flota": [2, 2], "ganancia_media": 1900000.0, "ganancia_ic95": 4000.0, "costo_cosecha_medio": 90000.0, "horas_medias": 8.4, "dias_medios": 1.0}
                ],
                "fuera_de_plazo": [],
                "sensibilidad": [],
            },
        }
        # Se repite `corriendo_1` dos veces para verificar que no edita si el texto no cambió
        cliente.estados_rec = [corriendo_1, corriendo_1, terminada]
        bot = ManejadoresBot(cliente, chats_permitidos={100}, intervalo_consulta=0.001)

        upd, msg, _ = _update()
        await bot.recomendar(upd, _ctx("1000", "1000", "1"))
        assert len(msg.respuestas) == 1, "siempre edita el mismo mensaje"
        progreso = msg.respuestas[0]
        assert len(progreso.ediciones) == 2, "solo edita cuando cambia el texto (corriendo y terminada)"
        assert "1 de 4 corridas" in progreso.ediciones[0][0]
        assert "Flota recomendada: 2+2" in progreso.texto
        assert "http://127.0.0.1:8000/dashboard/r1" in progreso.texto
        assert [d[0] for d in msg.documentos] == ["dashboard_recomendacion_r1.html"], "adjunta el dashboard al terminar"

        # Caso 404 (reinicio del servidor)
        cliente._indice_rec = 0
        cliente.estados_rec = [RecursoNoEncontrado("no existe", status_code=404)]
        upd2, msg2, _ = _update()
        await bot.recomendar(upd2, _ctx("1000", "1000", "1"))
        assert "probablemente se reinició" in msg2.respuestas[0].texto
        assert "404" not in msg2.respuestas[0].texto
        assert msg2.documentos == [], "sin resultado no hay dashboard"

    asyncio.run(ejecutar())
