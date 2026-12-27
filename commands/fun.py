
import json
import os
import random

import discord
from discord import app_commands
from dotenv import load_dotenv


# ==========================================
# CONFIG
# ==========================================

load_dotenv()

try:
    USERS = json.loads(os.getenv("USERS", "[]"))
except json.JSONDecodeError:
    USERS = []

if not isinstance(USERS, (list, dict, set)):
    USERS = []


# ==========================================
# COMMANDS SETUP
# ==========================================

def setup(client):

    # ==========================================
    # HELLO
    # ==========================================

    @client.tree.command(
        name="hello",
        description="Поздороваться"
    )
    async def hello(interaction: discord.Interaction):

        await interaction.response.send_message(
            "привет! зачетный туз ставлю лосяру)"
        )


    # ==========================================
    # TYZ
    # ==========================================

    @client.tree.command(
        name="tyz",
        description="Проверка туза"
    )
    @app_commands.describe(user="Пользователь")
    async def tyz(
        interaction: discord.Interaction,
        user: discord.Member
    ):

        username = user.name.lower()

        if username in USERS:
            message = (
                f"🔥 **{user.display_name}** — "
                "ТУЗ ЦЕЛЫЙ БРАТАН СПИ СПОКОЙНО 🔥"
            )
        else:
            message = (
                f"💀 **{user.display_name}** — "
                "ТУЗ ПОРВАН ОФИЦИАЛЬНО 💪🔥😂"
            )

        await interaction.response.send_message(message)


    # ==========================================
    # CHECK GEY
    # ==========================================

    @client.tree.command(
        name="check_gey",
        description="Проверка пользователя по списку"
    )
    @app_commands.describe(user="Пользователь")
    async def check_gey(
        interaction: discord.Interaction,
        user: discord.Member
    ):

        username = user.name.lower()

        if username in USERS:
            message = f"✅ **{user.display_name}** найден в списке!"
        else:
            message = f"❌ **{user.display_name}** не найден в списке."

        await interaction.response.send_message(message)


    # ==========================================
    # COINFLIP
    # ==========================================

    @client.tree.command(
        name="coinflip",
        description="Подбросить монетку"
    )
    async def coinflip(interaction: discord.Interaction):

        result = random.choice(["Орёл", "Решка"])

        embed = discord.Embed(
            title="🪙 Подбрасывание монетки",
            description=f"Монетка выпала: **{result}!**",
            color=discord.Color.gold()
        )

        embed.set_footer(
            text=f"Запросил: {interaction.user.display_name}"
        )

        await interaction.response.send_message(embed=embed)


    # ==========================================
    # DICE
    # ==========================================

    @client.tree.command(
        name="dice",
        description="Бросить кубик"
    )
    @app_commands.describe(
        sides="Количество граней кубика (от 2 до 100)"
    )
    async def dice(
        interaction: discord.Interaction,
        sides: app_commands.Range[int, 2, 100] = 6
    ):

        result = random.randint(1, sides)

        embed = discord.Embed(
            title="🎲 Бросок кубика",
            description=(
                f"Кубик: **D{sides}**\n"
                f"Результат: **{result}**"
            ),
            color=discord.Color.blue()
        )

        embed.set_footer(
            text=f"Запросил: {interaction.user.display_name}"
        )

        await interaction.response.send_message(embed=embed)


    # ==========================================
    # 8BALL
    # ==========================================

    @client.tree.command(
        name="8ball",
        description="Задать вопрос магическому шару"
    )
    @app_commands.describe(
        question="Твой вопрос"
    )
    async def eightball(
        interaction: discord.Interaction,
        question: app_commands.Range[str, 1, 500]
    ):

        answers = [
            "🔮 Определённо да!",
            "✨ Скорее всего, да.",
            "😎 Без сомнений!",
            "👍 Можешь рассчитывать на это.",
            "🤔 Пока сложно сказать.",
            "⏳ Спроси позже.",
            "🙃 Лучше не рассчитывай на это.",
            "❌ Мой ответ — нет.",
            "💀 Даже не надейся.",
            "🌟 Звёзды говорят: да!"
        ]

        result = random.choice(answers)

        embed = discord.Embed(
            title="🔮 Магический шар",
            color=discord.Color.purple()
        )

        embed.add_field(
            name="Твой вопрос",
            value=question,
            inline=False
        )

        embed.add_field(
            name="Ответ Лосяры",
            value=result,
            inline=False
        )

        await interaction.response.send_message(embed=embed)


    # ==========================================
    # CHOOSE
    # ==========================================

    @client.tree.command(
        name="choose",
        description="Выбрать случайный вариант"
    )
    @app_commands.describe(
        options="Варианты через запятую"
    )
    async def choose(
        interaction: discord.Interaction,
        options: app_commands.Range[str, 1, 1000]
    ):

        choices = [
            option.strip()
            for option in options.split(",")
            if option.strip()
        ]

        if len(choices) < 2:
            await interaction.response.send_message(
                "❌ Нужно указать минимум 2 варианта через запятую.",
                ephemeral=True
            )
            return

        if len(choices) > 20:
            await interaction.response.send_message(
                "❌ Максимум 20 вариантов.",
                ephemeral=True
            )
            return

        result = random.choice(choices)

        embed = discord.Embed(
            title="🎯 Лосяра сделал выбор!",
            description=(
                f"Из **{len(choices)}** вариантов выбран:\n\n"
                f"## 🏆 {result}"
            ),
            color=discord.Color.green()
        )

        embed.set_footer(
            text=f"Выбирал: {interaction.user.display_name}"
        )

        await interaction.response.send_message(embed=embed)


    # ==========================================
    # RATE
    # ==========================================

    @client.tree.command(
        name="rate",
        description="Оценить что-нибудь от 1 до 10"
    )
    @app_commands.describe(
        subject="Что будем оценивать?"
    )
    async def rate(
        interaction: discord.Interaction,
        subject: app_commands.Range[str, 1, 200]
    ):

        score = random.randint(1, 10)

        stars = "⭐" * score

        embed = discord.Embed(
            title="📊 Оценка Лосяры",
            color=discord.Color.orange()
        )

        embed.add_field(
            name="Объект оценки",
            value=subject,
            inline=False
        )

        embed.add_field(
            name="Оценка",
            value=f"**{score}/10**\n{stars}",
            inline=False
        )

        embed.set_footer(
            text=f"Оценивал: {interaction.user.display_name}"
        )

        await interaction.response.send_message(embed=embed)


    # ==========================================
    # SHIP
    # ==========================================

    @client.tree.command(
        name="ship",
        description="Проверить совместимость двух пользователей"
    )
    @app_commands.describe(
        user1="Первый пользователь",
        user2="Второй пользователь"
    )
    async def ship(
        interaction: discord.Interaction,
        user1: discord.Member,
        user2: discord.Member
    ):

        percentage = random.randint(0, 100)

        if percentage < 20:
            message = "💀 Кажется, тут ничего не получится..."
        elif percentage < 40:
            message = "😬 Есть над чем поработать."
        elif percentage < 60:
            message = "🤔 Возможно, что-то получится!"
        elif percentage < 80:
            message = "❤️ Неплохая совместимость!"
        else:
            message = "💖 Идеальная пара!"

        filled = percentage // 10

        progress = (
            "🟩" * filled +
            "⬜" * (10 - filled)
        )

        embed = discord.Embed(
            title="💘 Проверка совместимости",
            description=(
                f"**{user1.display_name}** ❤️ "
                f"**{user2.display_name}**"
            ),
            color=discord.Color.magenta()
        )

        embed.add_field(
            name="Совместимость",
            value=f"**{percentage}%**\n{progress}",
            inline=False
        )

        embed.add_field(
            name="Вердикт Лосяры",
            value=message,
            inline=False
        )

        await interaction.response.send_message(embed=embed)