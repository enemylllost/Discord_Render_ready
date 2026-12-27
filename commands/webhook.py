import os
import aiohttp
import discord

from discord import app_commands
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_URL = os.getenv("TOKEN_WEBHOOK")


def setup(client):

    @client.tree.command(name="message_webhook", description="Отправить сообщение через webhook")
    @app_commands.describe(message="Текст сообщения")
    async def message_webhook(interaction: discord.Interaction, message: str):
        data = {"content": message}

        async with aiohttp.ClientSession() as session:
            async with session.post(WEBHOOK_URL, json=data) as response:
                if response.status == 204:
                    await interaction.response.send_message("Сообщение отправлено!", ephemeral=True)
                else:
                    await interaction.response.send_message(f"Ошибка webhook: {response.status}", ephemeral=True)