"""Pruebas de `cliente.py` contra la app real de FastAPI con simulador y recomendador falsos (sin red)."""

from __future__ import annotations

import asyncio
import copy
import importlib.util
import threading
from pathlib import Path

import httpx
import pytest

fastapi = pytest.importorskip("fastapi")

from harvest_sim.servidor import crear_app  # noqa: E402

from harvest_bot.cliente import ClienteHarvest, ErrorServidor, RecursoNoEncontrado  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]


def _cargar_generador():
    ruta = RAIZ / "tools" / "generar_trace_ejemplo.py"
    spec = importlib.util.spec_from_file_location("generar_trace_ejemplo", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


GENERADOR = _cargar_generador()


class SimuladorFalso:
    def __init__(self):
        self.llamadas = []

    def __call__(self, config):
        self.llamadas.append(copy.deepcopy(config))
        base = {**GENERADOR.CONFIG, **{k: config[k] for k in GENERADOR.CONFIG if k in config}}
        return GENERADOR.generar(base)


class RecomendadorFalso:
    def __init__(self):
        self.soltar = threading.Event()
        self.soltar.set()

    def __call__(self, campo, precios, opciones, avance):
        avance(1, 2)
        self.soltar.wait(5)
        avance(2, 2)
        return {
            "campo": {**campo, "hectareas": campo["largo_m"] * campo["ancho_m"] / 1e4},
            "plazo_dias": opciones["plazo_dias"],
            "seeds": 3,
            "modo_cobro": "hora",
            "recomendada": [2, 2],
            "mayor_ganancia": [2, 2],
            "empate": False,
            "flotas": [
                {
                    "flota": [2, 2],
                    "ganancia_media": 100000.0,
                    "ganancia_ic95": 1000.0,
                    "costo_cosecha_medio": 20000.0,
                    "horas_medias": 2.0,
                    "dias_medios": 1.0,
                    "diferencia_contra_mejor": 0.0,
                    "significativa": False,
                    "estimacion": {"horas": 1.9},
                }
            ],
            "fuera_de_plazo": [],
            "sensibilidad": [],
        }


def _crear_cliente(simulador=None, recomendador=None):
    sim = simulador or SimuladorFalso()
    rec = recomendador or RecomendadorFalso()
    app = crear_app(simulador=sim, carpeta_config=RAIZ / "config", recomendador=rec)
    transport = httpx.ASGITransport(app=app)
    return ClienteHarvest("http://127.0.0.1:8000", transport=transport), sim, rec


def test_salud_escenarios_limites_y_correr():
    async def ejecutar():
        cliente, sim, _ = _crear_cliente()
        async with cliente:
            salud = await cliente.salud()
            assert salud["estado"] == "ok" and salud["schema_version"] == "2.2"

            esc = await cliente.escenarios()
            nombres = [e["nombre"] for e in esc["escenarios"]]
            assert "escenario_a" in nombres and "escenario_g_real" in nombres

            limites = await cliente.limites_campo()
            assert limites["lado_minimo_m"] == 60 and limites["hectareas_max"] == 200

            trace = await cliente.correr_escenario("escenario_a", estrategia="anticipada", seed=3)
            assert trace["meta"]["escenario"] == "escenario_a"
            assert sim.llamadas[-1]["seed"] == 3

            sim_campo = await cliente.simular_campo(300, 200, 2, 2, seed=1)
            assert "metricas" in sim_campo
            assert sim.llamadas[-1]["campo"] == {"largo_m": 300.0, "ancho_m": 200.0}

    asyncio.run(ejecutar())


def test_errores_404_y_422_se_traducen_sin_codigo_http():
    async def ejecutar():
        cliente, _, _ = _crear_cliente()
        async with cliente:
            with pytest.raises(RecursoNoEncontrado) as exc404:
                await cliente.correr_escenario("no_existe")
            assert "no existe" in exc404.value.texto_usuario()
            assert "404" not in exc404.value.texto_usuario()

            with pytest.raises(ErrorServidor) as exc422:
                await cliente.correr_escenario("escenario_a", estrategia="inventada")
            assert "estrategia inválida" in exc422.value.texto_usuario()
            assert "422" not in exc422.value.texto_usuario()

            with pytest.raises(ErrorServidor) as exc_campo:
                await cliente.simular_campo(30, 200, 2, 2)
            assert "lado más corto" in exc_campo.value.texto_usuario()

    asyncio.run(ejecutar())


def test_recomendacion_y_ligas():
    async def ejecutar():
        cliente, _, _ = _crear_cliente()
        async with cliente:
            inicial = await cliente.crear_recomendacion(300, 200, plazo_dias=1)
            rid = inicial["id"]
            assert rid.startswith("r")

            estado = inicial
            for _ in range(50):
                estado = await cliente.estado_recomendacion(rid)
                if estado["estado"] == "terminada":
                    break
                await asyncio.sleep(0.02)
            assert estado["estado"] == "terminada"
            assert estado["resultado"]["recomendada"] == [2, 2]

            html = await cliente.dashboard_recomendacion(rid)
            assert html.lower().startswith(b"<!doctype html>") and b"data:image/png;base64" in html, "página autocontenida"
            with pytest.raises(RecursoNoEncontrado):
                await cliente.dashboard_recomendacion("r999")

            with pytest.raises(RecursoNoEncontrado):
                await cliente.estado_recomendacion("r999")

            assert cliente.url_trace("escenario_a", estrategia="base", seed=2) == (
                "http://127.0.0.1:8000/api/escenarios/escenario_a/trace?estrategia=base&seed=2"
            )
            assert cliente.url_dashboard_recomendacion(rid) == f"http://127.0.0.1:8000/dashboard/{rid}"
            url_sim = cliente.url_dashboard_simulacion(1000, 1000, 2, 2, seed=0, modo="hora")
            assert "largo_m=1000" in url_sim and "/dashboard/simulacion?" in url_sim

    asyncio.run(ejecutar())


def test_manejadores_integrados_con_servidor_real_y_construccion_app():
    from types import SimpleNamespace

    from harvest_bot.comandos import ManejadoresBot
    from harvest_bot.principal import ConfigBot, construir_aplicacion

    class Msg:
        def __init__(self, texto=""):
            self.texto = texto
            self.respuestas = []

        async def reply_text(self, texto, reply_markup=None):
            m = Msg(texto)
            self.respuestas.append(m)
            return m

        async def edit_text(self, texto, reply_markup=None):
            self.texto = texto
            return self

    async def ejecutar():
        cliente, _, _ = _crear_cliente()
        bot = ManejadoresBot(cliente, chats_permitidos={42}, intervalo_consulta=0.01)
        async with cliente:
            msg = Msg()
            upd = SimpleNamespace(effective_chat=SimpleNamespace(id=42), effective_message=msg, callback_query=None)
            await bot.estado(upd, SimpleNamespace(args=[]))
            assert "Estado del servidor: OK" in msg.respuestas[0].texto

            msg2 = Msg()
            upd2 = SimpleNamespace(effective_chat=SimpleNamespace(id=42), effective_message=msg2, callback_query=None)
            await bot.correr(upd2, SimpleNamespace(args=["escenario_a", "base", "0"]))
            assert "Resultado de escenario_a" in msg2.respuestas[0].texto

    asyncio.run(ejecutar())

    app = construir_aplicacion(
        ConfigBot(telegram_token="123456:TESTTOKEN", harvest_url="http://127.0.0.1:8000", chats_permitidos=frozenset({42}))
    )
    assert len(app.handlers[0]) == 8  # 7 CommandHandler + 1 CallbackQueryHandler

