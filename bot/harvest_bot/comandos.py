"""Manejadores de comandos y botones de Telegram (python-telegram-bot).

Prioridad:
1. /estado, /ayuda (y /start)
2. /escenarios (con botones), /correr, /campo y /recomendar

Toda llamada al servidor pasa por `ClienteHarvest` y todo formato por `textos.py`.
"""

from __future__ import annotations

import asyncio
import io
from collections.abc import Iterable

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputFile, Update
from telegram.error import BadRequest
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from .cliente import ClienteHarvest, ErrorServidor, RecursoNoEncontrado
from . import textos

COMANDOS_MENU: list[tuple[str, str]] = [
    ("estado", "Comprueba si el servidor responde y su versión"),
    ("ayuda", "Muestra todos los comandos con ejemplos"),
    ("escenarios", "Lista escenarios y estrategias con botones"),
    ("correr", "Corre un escenario y muestra el resumen de métricas"),
    ("campo", "Simula un campo rectangular y muestra costos en MXN"),
    ("recomendar", "Recomienda la flota óptima y muestra el avance"),
]


def _parsear_float(valor: str, nombre: str) -> float:
    try:
        return float(valor.replace(",", "."))
    except ValueError as exc:
        raise ValueError(f"«{nombre}» debe ser un número (recibí {valor!r}).") from exc


def _parsear_entero(valor: str, nombre: str) -> int:
    try:
        return int(valor)
    except ValueError as exc:
        raise ValueError(f"«{nombre}» debe ser un número entero (recibí {valor!r}).") from exc


def _teclado_escenarios(escenarios: list[dict]) -> InlineKeyboardMarkup:
    filas: list[list[InlineKeyboardButton]] = []
    for esc in escenarios:
        etiqueta = esc.get("titulo") or esc["nombre"]
        if esc.get("recomendado"):
            etiqueta = f"★ {etiqueta}"
        filas.append([InlineKeyboardButton(etiqueta, callback_data=f"esc:{esc['nombre']}")])
    return InlineKeyboardMarkup(filas)


def _teclado_estrategias(esc: dict, estrategias_info: dict) -> InlineKeyboardMarkup:
    filas: list[list[InlineKeyboardButton]] = []
    nombre = esc["nombre"]
    sugerida = esc.get("estrategia_sugerida")
    for est in esc.get("estrategias") or []:
        titulo = (estrategias_info.get(est) or {}).get("titulo") or est
        marca = "★ " if est == sugerida else ""
        filas.append([InlineKeyboardButton(f"{marca}Correr: {titulo}", callback_data=f"run:{nombre}|{est}")])
    filas.append([InlineKeyboardButton("← Volver a escenarios", callback_data="esc_lista")])
    return InlineKeyboardMarkup(filas)


async def _editar_seguro(mensaje, texto: str, reply_markup=None) -> None:
    """Edita un mensaje ignorando «Message is not modified» de Telegram."""
    try:
        await mensaje.edit_text(texto, reply_markup=reply_markup)
    except BadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise


class ManejadoresBot:
    """Agrupa los manejadores de Telegram con sus dependencias inyectadas."""

    def __init__(
        self,
        cliente: ClienteHarvest,
        chats_permitidos: Iterable[int],
        *,
        intervalo_consulta: float = 3.0,
    ):
        self.cliente = cliente
        self.chats_permitidos: set[int] = set(chats_permitidos)
        self.intervalo_consulta = intervalo_consulta

    def _esta_autorizado(self, update: Update) -> bool:
        chat = update.effective_chat
        return chat is not None and chat.id in self.chats_permitidos

    async def _verificar_acceso(self, update: Update) -> bool:
        if self._esta_autorizado(update):
            return True
        chat_id = update.effective_chat.id if update.effective_chat else None
        aviso = textos.texto_no_autorizado(chat_id)
        if update.callback_query is not None:
            await update.callback_query.answer("Chat no autorizado.", show_alert=True)
        elif update.effective_message is not None:
            await update.effective_message.reply_text(aviso)
        return False

    # ------------------------------------------------------------------ Prioridad 1: /start, /ayuda, /estado

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._verificar_acceso(update):
            return
        if update.effective_message is not None:
            await update.effective_message.reply_text(textos.texto_bienvenida())

    async def ayuda(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._verificar_acceso(update):
            return
        if update.effective_message is not None:
            await update.effective_message.reply_text(textos.texto_ayuda())

    async def estado(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._verificar_acceso(update):
            return
        mensaje = update.effective_message
        if mensaje is None:
            return
        try:
            datos = await self.cliente.salud()
        except ErrorServidor as exc:
            await mensaje.reply_text(f"No se pudo consultar el estado del servidor.\n{exc.texto_usuario()}")
            return
        await mensaje.reply_text(textos.texto_estado(datos, self.cliente.base_url))

    # ------------------------------------------------------------------ Prioridad 2: /escenarios y botones

    async def escenarios(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._verificar_acceso(update):
            return
        mensaje = update.effective_message
        if mensaje is None:
            return
        try:
            datos = await self.cliente.escenarios()
        except ErrorServidor as exc:
            await mensaje.reply_text(f"No se pudo obtener la lista de escenarios.\n{exc.texto_usuario()}")
            return
        lista = datos.get("escenarios") or []
        teclado = _teclado_escenarios(lista) if lista else None
        await mensaje.reply_text(textos.texto_escenarios(datos), reply_markup=teclado)

    async def boton_escenario(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._verificar_acceso(update):
            return
        query = update.callback_query
        if query is None or query.data is None:
            return
        await query.answer()

        data = query.data
        if data == "esc_lista":
            try:
                datos = await self.cliente.escenarios()
            except ErrorServidor as exc:
                await _editar_seguro(query, f"No se pudo cargar la lista de escenarios.\n{exc.texto_usuario()}")
                return
            lista = datos.get("escenarios") or []
            teclado = _teclado_escenarios(lista) if lista else None
            await _editar_seguro(query, textos.texto_escenarios(datos), reply_markup=teclado)
            return

        if data.startswith("esc:"):
            nombre = data[4:]
            try:
                datos = await self.cliente.escenarios()
            except ErrorServidor as exc:
                await _editar_seguro(query, f"No se pudo consultar el escenario.\n{exc.texto_usuario()}")
                return
            encontrado = next((e for e in (datos.get("escenarios") or []) if e["nombre"] == nombre), None)
            if encontrado is None:
                await _editar_seguro(query, f"El escenario {nombre!r} ya no está disponible en el servidor.")
                return
            estrategias_info = datos.get("estrategias_info") or {}
            await _editar_seguro(
                query,
                textos.texto_detalle_escenario(encontrado, estrategias_info),
                reply_markup=_teclado_estrategias(encontrado, estrategias_info),
            )
            return

        if data.startswith("run:"):
            resto = data[4:]
            if "|" not in resto:
                await _editar_seguro(query, "Botón inválido.")
                return
            nombre, estrategia = resto.split("|", 1)
            await _editar_seguro(
                query,
                f"Corriendo {nombre} con estrategia {estrategia}… te aviso en cuanto termine.",
            )
            await self._ejecutar_y_editar_escenario(query, nombre, estrategia=estrategia, seed=None)

    async def _ejecutar_y_editar_escenario(
        self,
        destino,
        nombre: str,
        *,
        estrategia: str | None,
        seed: int | None,
    ) -> None:
        try:
            trace = await self.cliente.correr_escenario(nombre, estrategia=estrategia, seed=seed)
        except ErrorServidor as exc:
            await _editar_seguro(destino, f"No se pudo correr {nombre}.\n{exc.texto_usuario()}")
            return
        url = self.cliente.url_trace(nombre, estrategia=estrategia, seed=seed)
        resumen = textos.texto_resumen_corrida(
            nombre,
            trace,
            estrategia=estrategia,
            seed=seed,
            url_trace=url,
        )
        await _editar_seguro(destino, resumen)

    # ------------------------------------------------------------------ /correr

    async def correr(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._verificar_acceso(update):
            return
        mensaje = update.effective_message
        if mensaje is None:
            return
        args = list(context.args or [])
        if not args or len(args) > 3:
            await mensaje.reply_text(
                "Uso: /correr <escenario> [estrategia] [seed]\n"
                "Ejemplo: /correr escenario_g_real anticipada_plus 3"
            )
            return

        nombre = args[0]
        estrategia: str | None = None
        seed: int | None = None
        try:
            if len(args) == 2:
                try:
                    seed = int(args[1])
                except ValueError:
                    estrategia = args[1]
            elif len(args) == 3:
                estrategia = args[1]
                seed = _parsear_entero(args[2], "seed")
            if seed is not None and seed < 0:
                raise ValueError("«seed» debe ser un entero mayor o igual a 0.")
        except ValueError as exc:
            await mensaje.reply_text(
                f"{exc}\nUso: /correr <escenario> [estrategia] [seed]"
            )
            return

        detalles = []
        if estrategia:
            detalles.append(f"estrategia {estrategia}")
        if seed is not None:
            detalles.append(f"seed {seed}")
        extra = f" ({', '.join(detalles)})" if detalles else ""
        progreso = await mensaje.reply_text(
            f"Corriendo {nombre}{extra}… esto puede tardar desde < 1 s hasta ~40 s en El Pueblito."
        )
        await self._ejecutar_y_editar_escenario(progreso, nombre, estrategia=estrategia, seed=seed)

    # ------------------------------------------------------------------ /campo

    async def campo(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._verificar_acceso(update):
            return
        mensaje = update.effective_message
        if mensaje is None:
            return
        args = list(context.args or [])
        if len(args) < 4 or len(args) > 6:
            await mensaje.reply_text(
                "Uso: /campo <largo_m> <ancho_m> <cosechadoras> <carros> [seed] [modo]\n"
                "Ejemplo: /campo 1000 1000 2 2"
            )
            return

        try:
            largo_m = _parsear_float(args[0], "largo_m")
            ancho_m = _parsear_float(args[1], "ancho_m")
            cosechadoras = _parsear_entero(args[2], "cosechadoras")
            carros = _parsear_entero(args[3], "carros")
            seed = _parsear_entero(args[4], "seed") if len(args) >= 5 else 0
            modo = args[5] if len(args) == 6 else "hora"
            if seed < 0:
                raise ValueError("«seed» debe ser un entero mayor o igual a 0.")
        except ValueError as exc:
            await mensaje.reply_text(f"{exc}\nEjemplo: /campo 1000 1000 2 2")
            return

        try:
            limites = await self.cliente.limites_campo()
        except ErrorServidor as exc:
            await mensaje.reply_text(f"No se pudieron consultar los límites del servidor.\n{exc.texto_usuario()}")
            return

        errores = textos.validar_parametros_campo(
            limites,
            largo_m,
            ancho_m,
            cosechadoras=cosechadoras,
            carros=carros,
            modo=modo,
        )
        if errores:
            detalle = "\n".join(f"• {e}" for e in errores)
            await mensaje.reply_text(f"Campo inválido:\n{detalle}")
            return

        ha = largo_m * ancho_m / 1e4
        progreso = await mensaje.reply_text(
            f"Simulando campo de {largo_m:g} × {ancho_m:g} m ({ha:.1f} ha) con "
            f"{textos.formato_flota(cosechadoras, carros)}…\n"
            "Te aviso con el resumen en pesos cuando termine."
        )
        try:
            # /api/economia simula el campo si no está en la caché del servidor: no hace falta descargar el trace
            eco = await self.cliente.economia_campo(
                largo_m,
                ancho_m,
                cosechadoras,
                carros,
                seed=seed,
                modo=modo,
            )
        except ErrorServidor as exc:
            await _editar_seguro(progreso, f"No se pudo completar la simulación del campo.\n{exc.texto_usuario()}")
            return

        url = self.cliente.url_dashboard_simulacion(
            largo_m,
            ancho_m,
            cosechadoras,
            carros,
            seed=seed,
            modo=modo,
        )
        await _editar_seguro(progreso, textos.texto_resumen_campo(largo_m, ancho_m, eco, url_dashboard=url))
        await self._adjuntar_dashboard(
            mensaje,
            self.cliente.dashboard_simulacion(largo_m, ancho_m, cosechadoras, carros, seed=seed, modo=modo),
            f"dashboard_campo_{largo_m:g}x{ancho_m:g}m_{cosechadoras}+{carros}.html",
        )

    async def _adjuntar_dashboard(self, mensaje, descarga, nombre_archivo: str) -> None:
        """
        Manda el dashboard como archivo HTML. Las ligas apuntan a la máquina del servidor (127.0.0.1) y no abren desde
        el celular; la página es autocontenida (gráficas en base64), así que el archivo se abre sin el servidor.
        """
        try:
            html = await descarga
        except ErrorServidor as exc:
            await mensaje.reply_text(f"No se pudo adjuntar el dashboard.\n{exc.texto_usuario()}")
            return
        await mensaje.reply_document(
            document=InputFile(io.BytesIO(html), filename=nombre_archivo),
            caption="Dashboard: ábrelo en el navegador (funciona sin conexión al servidor).",
        )

    # ------------------------------------------------------------------ /recomendar

    async def recomendar(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._verificar_acceso(update):
            return
        mensaje = update.effective_message
        if mensaje is None:
            return
        args = list(context.args or [])
        if len(args) < 2 or len(args) > 3:
            await mensaje.reply_text(
                "Uso: /recomendar <largo_m> <ancho_m> [plazo_dias]\n"
                "Ejemplo: /recomendar 1000 1000 1"
            )
            return

        try:
            largo_m = _parsear_float(args[0], "largo_m")
            ancho_m = _parsear_float(args[1], "ancho_m")
            plazo_dias = _parsear_entero(args[2], "plazo_dias") if len(args) == 3 else None
        except ValueError as exc:
            await mensaje.reply_text(f"{exc}\nEjemplo: /recomendar 1000 1000 1")
            return

        try:
            limites = await self.cliente.limites_campo()
        except ErrorServidor as exc:
            await mensaje.reply_text(f"No se pudieron consultar los límites del servidor.\n{exc.texto_usuario()}")
            return

        errores = textos.validar_parametros_campo(
            limites,
            largo_m,
            ancho_m,
            plazo_dias=plazo_dias,
        )
        if errores:
            detalle = "\n".join(f"• {e}" for e in errores)
            await mensaje.reply_text(f"Parámetros inválidos:\n{detalle}")
            return

        try:
            estado = await self.cliente.crear_recomendacion(largo_m, ancho_m, plazo_dias=plazo_dias)
        except ErrorServidor as exc:
            await mensaje.reply_text(f"No se pudo iniciar la recomendación.\n{exc.texto_usuario()}")
            return

        rid = estado["id"]
        url = self.cliente.url_dashboard_recomendacion(rid)
        ultimo_texto = textos.texto_avance_recomendacion(estado, url_dashboard=url)
        progreso = await mensaje.reply_text(ultimo_texto)

        while estado.get("estado") not in ("terminada", "error"):
            await asyncio.sleep(self.intervalo_consulta)
            try:
                estado = await self.cliente.estado_recomendacion(rid)
            except RecursoNoEncontrado:
                await _editar_seguro(progreso, textos.texto_recomendacion_perdida(rid))
                return
            except ErrorServidor as exc:
                await _editar_seguro(
                    progreso,
                    f"Se perdió la consulta del avance de {rid}.\n{exc.texto_usuario()}",
                )
                return

            nuevo_texto = textos.texto_avance_recomendacion(estado, url_dashboard=url)
            if nuevo_texto != ultimo_texto:
                await _editar_seguro(progreso, nuevo_texto)
                ultimo_texto = nuevo_texto

        if estado.get("estado") == "terminada":
            await self._adjuntar_dashboard(
                mensaje, self.cliente.dashboard_recomendacion(rid), f"dashboard_recomendacion_{rid}.html"
            )

    # ------------------------------------------------------------------ registro

    def registrar(self, app: Application) -> None:
        app.add_handler(CommandHandler("start", self.start))
        app.add_handler(CommandHandler("ayuda", self.ayuda))
        app.add_handler(CommandHandler("estado", self.estado))
        app.add_handler(CommandHandler("escenarios", self.escenarios))
        app.add_handler(CommandHandler("correr", self.correr))
        app.add_handler(CommandHandler("campo", self.campo))
        app.add_handler(CommandHandler("recomendar", self.recomendar))
        app.add_handler(CallbackQueryHandler(self.boton_escenario, pattern=r"^(esc:|run:|esc_lista$)"))
