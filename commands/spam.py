import os
import aiohttp
import asyncio
import discord

from discord import app_commands
from dotenv import load_dotenv
from config.config import PHRASES

load_dotenv()

WEBHOOK_URL = os.getenv("TOKEN_WEBHOOK")

spam_task = None
spam_running = False
spam_delay = 1


def setup(client):
    global spam_task
    global spam_running
    global spam_delay

    async def spam_loop():
        global spam_running

        async with aiohttp.ClientSession() as session:
            while spam_running:
                for phrase in PHRASES:
                    if not spam_running:
                        break

                    await asyncio.sleep(spam_delay)

                    data = {"content": phrase}

                    async with session.post(WEBHOOK_URL, json=data) as response:

                        if response.status == 204:
                            print(f"[SPAM] Отправлено: {phrase}")
                        else:
                            print(f"[SPAM] Ошибка: {response.status}")

    @client.tree.command(name="spam_start", description="Запустить спамер")
    async def spam_start(interaction: discord.Interaction):
        global spam_task
        global spam_running

        if spam_running:
            await interaction.response.send_message("Спамер уже работает", ephemeral=True)

            return

        spam_running = True
        spam_task = asyncio.create_task(spam_loop())

        await interaction.response.send_message("Спамер запущен!")

    @client.tree.command(name="spam_stop", description="Остановить спамер")
    async def spam_stop(interaction: discord.Interaction):
        global spam_running

        if not spam_running:
            await interaction.response.send_message("Спамер уже выключен", ephemeral=True)

            return

        spam_running = False

        await interaction.response.send_message("Спамер остановлен")

    @client.tree.command(name="spam_timer", description="Изменить задержку")
    @app_commands.describe(seconds="Количество секунд")
    async def spam_timer(interaction: discord.Interaction, seconds: float):
        global spam_delay

        spam_delay = seconds

        await interaction.response.send_message(
            f"Таймер изменён: {seconds} секунд"
        )

    @client.tree.command(name="spam_status", description="Статус спамера")
    async def spam_status(interaction: discord.Interaction):
        if spam_running:
            await interaction.response.send_message(f"Спамер включен\n"f"Задержка: {spam_delay} сек")
        else:
            await interaction.response.send_message("Спамер выключен")