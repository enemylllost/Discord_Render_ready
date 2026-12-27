import os
import json
import cohere
import discord

from discord import app_commands
from datetime import datetime

from config.config import prog_conf

TOKEN_AI = os.getenv("TOKEN_AI")
AI_USERS = json.loads(os.getenv("AI_USERS", "[]"))

PROGRAMMING_CONFIG = prog_conf
LOG_FILE = "logs/logs.json"

co = cohere.ClientV2(api_key=TOKEN_AI)

chat_history = []
MAX_HISTORY = 10


def send_to_ai(prompt, history=None):
    messages = []

    messages.append({"role": "system", "content": PROGRAMMING_CONFIG["system_prompt"]})

    if history:
        messages.extend(history)

    messages.append({"role": "user", "content": prompt})

    try:
        response = co.chat(
            model=PROGRAMMING_CONFIG["model"],
            messages=messages,
            max_tokens=PROGRAMMING_CONFIG["max_tokens"],
            temperature=PROGRAMMING_CONFIG["temperature"]
        )

        return response.message.content[0].text

    except Exception as e:
        return f"Ошибка: {e}"


def save_log(user, prompt, response):
    data = []
    
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                text = f.read().strip()

                if text:
                    data = json.loads(text)

        except Exception as e:
            print(f"Ошибка логгирования: {e}")

    data.append({
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "user_id": user.id,
        "username": user.name,
        "prompt": prompt,
        "response": response
    })

    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    print(f"{datetime.now()} | Logging")


def setup(client):

    @client.tree.command(name="ai", description="Промпт для ИИ")
    @app_commands.describe(prompt="Промпт")
    async def ai(interaction: discord.Interaction, prompt: str):

        global chat_history

        if interaction.user.id not in AI_USERS:
            await interaction.response.send_message("У тебя нет доступа к этой команде", ephemeral=True)

            return

        if prompt.lower() == "history":

            if not chat_history:
                await interaction.response.send_message("История пуста")

                return

            history = ""

            for i, msg in enumerate(chat_history, 1):

                role = ("Ты" if msg["role"] == "user" else "Лосяра")

                history += (
                    f"{i}. "
                    f"{role}: "
                    f"{msg['content'][:100]}...\n"
                )

            if len(history) > 1900:
                history = (history[:1900]+ "\n\n...(история обрезана)")

            await interaction.response.send_message(history)

            return

        await interaction.response.defer()

        response = send_to_ai(prompt, chat_history)

        if len(response) > 1900:
            response = (response[:1900]+ "\n\n...(ответ обрезан)")

        await interaction.followup.send(f"**Лосяра сказал:**\n{response}")

        chat_history.append({
            "role": "user",
            "content": prompt
        })

        chat_history.append({
            "role": "assistant",
            "content": response
        })

        save_log(interaction.user, prompt, response)

        if len(chat_history) > MAX_HISTORY * 2:
            chat_history[:] = chat_history[-MAX_HISTORY * 2:]