import asyncio
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

import discord
from aiohttp import web
from discord import app_commands
from dotenv import load_dotenv

from commands.fun import setup as fun_setup
from commands.ai import setup as ai_setup
from commands.music import setup as music_setup
from commands.spam import setup as spam_setup
from commands.webhook import setup as webhook_setup

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

handlers = [logging.StreamHandler()]
try:
    handlers.append(
        RotatingFileHandler(
            LOG_DIR / "bot.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
    )
except OSError:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=handlers,
)
logger = logging.getLogger("discord_bot")

TOKEN = os.getenv("TOKEN_BOT")


class MyClient(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.guilds = True
        intents.voice_states = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        fun_setup(self)
        ai_setup(self)
        music_setup(self)
        spam_setup(self)
        webhook_setup(self)
        await self.tree.sync()
        logger.info("Команды синхронизированы")


client = MyClient()


@client.event
async def on_ready():
    logger.info(
        "Бот %s запущен (ID: %s)",
        client.user,
        client.user.id if client.user else "unknown",
    )


async def health(request: web.Request) -> web.Response:
    """Render health endpoint."""
    return web.json_response(
        {
            "status": "ok",
            "discord_connected": client.is_ready(),
            "bot": str(client.user) if client.user else None,
        }
    )


async def start_http_server():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)

    runner = web.AppRunner(app)
    await runner.setup()

    port = int(os.getenv("PORT", "10000"))
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()
    logger.info("HTTP health server запущен на порту %s", port)
    return runner


async def main():
    if not TOKEN:
        raise RuntimeError("Не задана переменная окружения TOKEN_BOT")

    runner = await start_http_server()
    try:
        await client.start(TOKEN)
    finally:
        await runner.cleanup()
        if not client.is_closed():
            await client.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except discord.LoginFailure:
        logger.exception("Неверный токен Discord-бота")
        raise
    except KeyboardInterrupt:
        logger.info("Остановка по Ctrl+C")
