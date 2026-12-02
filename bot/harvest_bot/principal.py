"""Arranque del bot de Telegram, lectura de `.env` y lista de chats permitidos."""

from __future__ import annotations

import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from dotenv import load_dotenv
from telegram import BotCommand
from telegram.ext import Application, ApplicationBuilder

from .cliente import ClienteHarvest
from .comandos import COMANDOS_MENU, ManejadoresBot

CARPETA_BOT = Path(__file__).resolve().parents[1]
RUTA_ENV_POR_DEFECTO = CARPETA_BOT / ".env"


@dataclass(frozen=True)
class ConfigBot:
    telegram_token: str
    harvest_url: str
    chats_permitidos: frozenset[int]


def parsear_chats_permitidos(valor: str) -> frozenset[int]:
    """Convierte una lista separada por comas (`123, 456`) en un conjunto de enteros."""
    elementos = [parte.strip() for parte in valor.split(",") if parte.strip()]
    if not elementos:
        raise ValueError(
            "Falta CHATS_PERMITIDOS en bot/.env. Indica al menos un chat_id separado por comas "
            "(ejemplo: CHATS_PERMITIDOS=123456789) para evitar que cualquiera sature el servidor."
        )
    chats: set[int] = set()
    for elem in elementos:
        try:
            chats.add(int(elem))
        except ValueError as exc:
            raise ValueError(
                f"CHATS_PERMITIDOS contiene un valor no numérico: {elem!r}. Usa solo IDs enteros."
            ) from exc
    return frozenset(chats)


def cargar_config(
    env: Mapping[str, str] | None = None,
    *,
    ruta_env: Path | None = RUTA_ENV_POR_DEFECTO,
) -> ConfigBot:
    """Carga y valida la configuración del bot desde el entorno (y `bot/.env` si existe)."""
    if env is None:
        if ruta_env is not None and ruta_env.is_file():
            load_dotenv(ruta_env)
        env = os.environ

    token = (env.get("TELEGRAM_TOKEN") or "").strip()
    if not token:
        raise ValueError(
            "Falta TELEGRAM_TOKEN. Copia bot/.env.example a bot/.env y pega el token de @BotFather."
        )

    harvest_url = (env.get("HARVEST_URL") or "http://127.0.0.1:8000").strip().rstrip("/")
    chats = parsear_chats_permitidos(env.get("CHATS_PERMITIDOS") or "")
    return ConfigBot(telegram_token=token, harvest_url=harvest_url, chats_permitidos=chats)


def construir_aplicacion(config: ConfigBot) -> Application:
    """Construye la `Application` de python-telegram-bot con long polling y actualizaciones concurrentes."""
    cliente = ClienteHarvest(config.harvest_url)
    manejadores = ManejadoresBot(cliente, config.chats_permitidos)

    async def al_iniciar(app: Application) -> None:
        await app.bot.set_my_commands([BotCommand(cmd, desc) for cmd, desc in COMANDOS_MENU])

    async def al_cerrar(_app: Application) -> None:
        await cliente.cerrar()

    app = (
        ApplicationBuilder()
        .token(config.telegram_token)
        .concurrent_updates(True)
        .post_init(al_iniciar)
        .post_shutdown(al_cerrar)
        .build()
    )
    manejadores.registrar(app)
    return app


def main() -> None:
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        level=logging.INFO,
    )
    try:
        config = cargar_config()
    except ValueError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        sys.exit(1)

    logging.getLogger(__name__).info(
        "Iniciando harvest_bot (servidor=%s, chats_autorizados=%d)",
        config.harvest_url,
        len(config.chats_permitidos),
    )
    app = construir_aplicacion(config)
    app.run_polling()


if __name__ == "__main__":
    main()
