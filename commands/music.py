import asyncio
import logging
import os
import time
from pathlib import Path
from urllib.parse import urlparse

import discord
import yt_dlp
from discord import app_commands
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

VOICE_CHANNEL_ID = int(os.getenv("VOICE_ID", "0"))
FFMPEG_PATH = os.getenv("FFMPEG_PATH", "ffmpeg")

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

YDL_OPTIONS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
}

FFMPEG_BEFORE_OPTIONS = (
    "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
)
FFMPEG_OPTIONS = "-vn"

logger = logging.getLogger("discord_bot.music")


def setup(client: discord.Client) -> None:
    """Register YouTube playback and Discord soundboard commands."""

    async def get_configured_voice_channel():
        if VOICE_CHANNEL_ID <= 0:
            raise RuntimeError(
                "Не задан VOICE_ID в .env. Он нужен для команды /soundboard."
            )

        logger.info("Получение голосового канала VOICE_ID=%s", VOICE_CHANNEL_ID)
        channel = client.get_channel(VOICE_CHANNEL_ID)
        if channel is None:
            channel = await client.fetch_channel(VOICE_CHANNEL_ID)

        if not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
            raise RuntimeError("VOICE_ID указывает не на голосовой канал.")

        logger.info("Голосовой канал найден: %s (ID: %s), сервер: %s", channel.name, channel.id, channel.guild.name)
        return channel

    def validate_youtube_url(url: str) -> str:
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Укажи полную ссылку YouTube, начинающуюся с https://")

        hostname = (parsed.hostname or "").lower()
        if hostname not in YOUTUBE_HOSTS:
            raise ValueError("Поддерживаются только ссылки на YouTube.")

        if hostname in {
            "youtube.com", "www.youtube.com", "m.youtube.com",
            "music.youtube.com",
        } and not parsed.path.startswith(("/watch", "/shorts/", "/live/")):
            raise ValueError("Это не похоже на ссылку на видео YouTube.")

        return url.strip()

    async def extract_audio(url: str) -> dict:
        """Run yt-dlp outside the event loop so Discord stays responsive."""
        def _extract():
            with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
                info = ydl.extract_info(url, download=False)
                if "entries" in info:
                    info = next((entry for entry in info["entries"] if entry), None)
                if not info or not info.get("url"):
                    raise RuntimeError("Не удалось получить аудиопоток для этого видео.")
                return {
                    "url": info["url"],
                    "title": info.get("title") or "Без названия",
                    "webpage_url": info.get("webpage_url") or url,
                    "uploader": info.get("uploader") or info.get("channel"),
                }

        logger.info("Получение аудиопотока YouTube: %s", url)
        started = time.monotonic()
        track = await asyncio.to_thread(_extract)
        logger.info(
            "Аудиопоток получен за %.2f сек.: title=%r, uploader=%r, webpage=%s",
            time.monotonic() - started, track["title"], track["uploader"], track["webpage_url"],
        )
        return track

    async def connect_voice(channel) -> discord.VoiceClient:
        guild = channel.guild
        voice_client = guild.voice_client

        if voice_client and voice_client.is_connected():
            if voice_client.channel.id != channel.id:
                logger.info("Перемещение бота из канала %s в %s", voice_client.channel.id, channel.id)
                await voice_client.move_to(channel)
            else:
                logger.info("Бот уже подключён к каналу %s", channel.name)
            return voice_client

        if voice_client:
            logger.warning("Обнаружено старое голосовое подключение; отключаю")
            await voice_client.disconnect(force=True)

        logger.info("Подключение к голосовому каналу %s (ID: %s)", channel.name, channel.id)
        connected = await channel.connect(
            self_deaf=True,
            reconnect=True,
            timeout=30,
        )
        logger.info("Успешно подключились к голосовому каналу %s", channel.name)
        return connected

    async def disconnect_voice(guild: discord.Guild) -> bool:
        voice_client = guild.voice_client
        if voice_client is None:
            return False

        if voice_client.is_playing() or voice_client.is_paused():
            logger.info("Остановка аудио перед отключением: guild=%s", guild.id)
            voice_client.stop()

        logger.info("Отключение от голосового канала: guild=%s", guild.id)
        await voice_client.disconnect(force=True)
        logger.info("Бот отключён от голосового канала: guild=%s", guild.id)
        return True

    @client.tree.command(
        name="youtube",
        description="Включить аудио из видео YouTube в твоём голосовом канале",
    )
    @app_commands.describe(url="Полная ссылка на видео YouTube")
    async def youtube(interaction: discord.Interaction, url: str) -> None:
        await interaction.response.defer(ephemeral=True)

        try:
            if interaction.guild is None:
                raise RuntimeError("Команда доступна только на сервере Discord.")

            member = interaction.user
            if not isinstance(member, discord.Member) or member.voice is None:
                raise RuntimeError(
                    "Сначала зайди в голосовой канал, а затем вызови /youtube."
                )

            channel = member.voice.channel
            if not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
                raise RuntimeError("Не удалось определить твой голосовой канал.")

            url = validate_youtube_url(url)
            bot_member = interaction.guild.me
            if bot_member is None:
                raise RuntimeError("Не удалось получить участника бота.")

            permissions = channel.permissions_for(bot_member)
            if not permissions.connect or not permissions.speak:
                raise PermissionError(
                    "Боту нужны права Connect и Speak в этом голосовом канале."
                )

            logger.info("/youtube вызвана: user=%s (%s), guild=%s (%s), url=%s", interaction.user, interaction.user.id, interaction.guild.name, interaction.guild.id, url)
            voice_client = await connect_voice(channel)
            if voice_client.is_playing() or voice_client.is_paused():
                raise RuntimeError(
                    "Уже играет другая песня. Сначала используй /stop."
                )

            track = await extract_audio(url)
            logger.info("Создание FFmpeg audio source: executable=%s", FFMPEG_PATH)
            source = discord.PCMVolumeTransformer(
                discord.FFmpegPCMAudio(
                    track["url"],
                    executable=FFMPEG_PATH,
                    before_options=FFMPEG_BEFORE_OPTIONS,
                    options=FFMPEG_OPTIONS,
                ),
                volume=0.5,
            )

            playback_started = time.monotonic()

            def after_play(error):
                # after вызывается из voice-потока, поэтому используем thread-safe логгер.
                if error:
                    logger.error(
                        "YouTube playback завершился с ошибкой: title=%r, guild=%s, elapsed=%.2f сек.",
                        track["title"], interaction.guild.id, time.monotonic() - playback_started,
                        exc_info=(type(error), error, error.__traceback__),
                    )
                else:
                    logger.info(
                        "YouTube playback завершён без ошибки: title=%r, guild=%s, elapsed=%.2f сек.",
                        track["title"], interaction.guild.id, time.monotonic() - playback_started,
                    )

            voice_client.play(source, after=after_play)
            logger.info("YouTube playback запущен: title=%r, guild=%s, channel=%s, volume=0.5", track["title"], interaction.guild.id, channel.id)

            embed = discord.Embed(
                title="▶️ Сейчас играет",
                description=f"[{track['title']}]({track['webpage_url']})",
                color=discord.Color.red(),
            )
            if track["uploader"]:
                embed.add_field(name="Канал", value=track["uploader"], inline=True)
            await interaction.followup.send(embed=embed, ephemeral=True)

        except Exception as error:
            logger.exception("Ошибка команды /youtube: user=%s, guild=%s", interaction.user.id, interaction.guild.id if interaction.guild else None)
            await interaction.followup.send(
                f"❌ Не удалось запустить видео: {error}",
                ephemeral=True,
            )

    @client.tree.command(
        name="stop",
        description="Остановить текущую песню",
    )
    async def stop(interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        try:
            if interaction.guild is None:
                raise RuntimeError("Команда доступна только на сервере Discord.")

            voice_client = interaction.guild.voice_client
            if voice_client is None or not voice_client.is_connected():
                raise RuntimeError("Бот не подключён к голосовому каналу.")
            if not voice_client.is_playing() and not voice_client.is_paused():
                raise RuntimeError("Сейчас ничего не воспроизводится.")

            logger.info("/stop: остановка воспроизведения, user=%s, guild=%s", interaction.user.id, interaction.guild.id)
            voice_client.stop()
            await interaction.followup.send("⏹️ Воспроизведение остановлено.", ephemeral=True)
        except Exception as error:
            logger.exception("Ошибка команды /stop: user=%s", interaction.user.id)
            await interaction.followup.send(f"❌ Не удалось остановить: {error}", ephemeral=True)

    @client.tree.command(
        name="leave",
        description="Остановить музыку и отключить бота от голосового канала",
    )
    async def leave(interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        try:
            if interaction.guild is None:
                raise RuntimeError("Команда доступна только на сервере Discord.")
            if not await disconnect_voice(interaction.guild):
                raise RuntimeError("Бот не подключён к голосовому каналу.")
            logger.info("/leave успешно выполнена: user=%s, guild=%s", interaction.user.id, interaction.guild.id)
            await interaction.followup.send(
                "👋 Музыка остановлена, бот отключился от голосового канала.",
                ephemeral=True,
            )
        except Exception as error:
            logger.exception("Ошибка команды /leave: user=%s", interaction.user.id)
            await interaction.followup.send(f"❌ Не удалось отключиться: {error}", ephemeral=True)

    async def play_soundboard_sound(
        sound_name: str,
        count: int,
        interval: float,
        channel: discord.VoiceChannel | discord.StageChannel,
    ) -> str:
        logger.info(
            "Запуск серверного Soundboard: sound=%r, count=%s, interval=%.2f, channel=%s",
            sound_name, count, interval, channel.id,
        )
        guild = channel.guild
        bot_member = guild.me
        if bot_member is None:
            raise RuntimeError("Не удалось получить участника бота.")

        permissions = channel.permissions_for(bot_member)
        if not permissions.connect:
            raise PermissionError("У бота нет права Connect.")
        if not permissions.use_soundboard:
            raise PermissionError("У бота нет права Use Soundboard.")

        await connect_voice(channel)

        logger.info("Запрашиваю список Soundboard звуков: guild=%s", guild.id)
        sounds = await guild.fetch_soundboard_sounds()
        logger.info("Список Soundboard получен: найдено звуков=%s", len(sounds))
        sound = next(
            (item for item in sounds if item.name.casefold() == sound_name.casefold()),
            None,
        )
        if sound is None:
            available = ", ".join(item.name for item in sounds)
            raise ValueError(
                f"Звук '{sound_name}' не найден. Доступные звуки: {available or 'нет звуков'}"
            )

        for index in range(count):
            logger.info("Soundboard: отправка звука %r (%s/%s), guild=%s, channel=%s", sound.name, index + 1, count, guild.id, channel.id)
            await channel.send_sound(sound)
            # Discord API подтверждает отправку команды воспроизведения, но не предоставляет
            # callback о фактическом окончании звука на стороне клиента.
            logger.info("Soundboard: Discord API принял запрос на воспроизведение %r (%s/%s)", sound.name, index + 1, count)
            if index < count - 1:
                await asyncio.sleep(interval)

        return sound.name

    async def run_soundboard_command(
        interaction: discord.Interaction,
        name: str,
        count: int,
        interval: float,
    ) -> None:
        await interaction.response.defer(ephemeral=True)
        try:
            if interaction.guild is None:
                raise RuntimeError("Команда доступна только на сервере.")

            member = interaction.user
            if not isinstance(member, discord.Member) or member.voice is None:
                raise RuntimeError(
                    "Сначала зайди в голосовой канал, а затем вызови команду."
                )

            channel = member.voice.channel
            if not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
                raise RuntimeError("Не удалось определить твой голосовой канал.")

            await interaction.followup.send(
                f"🔊 Запускаю **{name}** в канале **{channel.name}**.\\n"
                f"Количество: **{count}**\\nИнтервал: **{interval} сек.**",
                ephemeral=True,
            )
            sound_name = await play_soundboard_sound(name, count, interval, channel)
            logger.info(
                "Soundboard серия завершена: sound=%r, count=%s, guild=%s, channel=%s",
                sound_name, count, interaction.guild.id, channel.id,
            )
            await interaction.followup.send(
                f"✅ Воспроизведение завершено: **{sound_name}** ({count} раз).",
                ephemeral=True,
            )
        except Exception as error:
            logger.exception(
                "Ошибка команды Soundboard: user=%s, guild=%s",
                interaction.user.id,
                interaction.guild.id if interaction.guild else None,
            )
            await interaction.followup.send(f"❌ Ошибка: {error}", ephemeral=True)


    async def play_local_sound_file(
        voice_client: discord.VoiceClient,
        sound_path: Path,
    ) -> None:
        """Play one local file and wait until FFmpeg playback finishes."""
        loop = asyncio.get_running_loop()
        finished = asyncio.Event()
        playback_errors: list[Exception] = []

        def after_play(error: Exception | None) -> None:
            if error is not None:
                playback_errors.append(error)
            loop.call_soon_threadsafe(finished.set)

        source = discord.PCMVolumeTransformer(
            discord.FFmpegPCMAudio(
                str(sound_path),
                executable=FFMPEG_PATH,
                options="-vn",
            ),
            volume=0.5,
        )

        voice_client.play(source, after=after_play)
        await finished.wait()

        if playback_errors:
            raise RuntimeError(
                f"Ошибка воспроизведения файла {sound_path.name}: {playback_errors[0]}"
            )

    @client.tree.command(
        name="sounds",
        description="Проиграть по очереди все звуки из папки sounds",
    )
    @app_commands.checks.cooldown(1, 10)
    async def sounds(interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)

        try:
            if interaction.guild is None:
                raise RuntimeError("Команда доступна только на сервере Discord.")

            member = interaction.user
            if not isinstance(member, discord.Member) or member.voice is None:
                raise RuntimeError(
                    "Сначала зайди в голосовой канал, а затем вызови /sounds."
                )

            channel = member.voice.channel
            if not isinstance(channel, (discord.VoiceChannel, discord.StageChannel)):
                raise RuntimeError("Не удалось определить твой голосовой канал.")

            bot_member = interaction.guild.me
            if bot_member is None:
                raise RuntimeError("Не удалось получить участника бота.")

            permissions = channel.permissions_for(bot_member)
            if not permissions.connect or not permissions.speak:
                raise PermissionError(
                    "Боту нужны права Connect и Speak в этом голосовом канале."
                )

            sounds_dir = BASE_DIR / "sounds"
            supported_extensions = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}
            sound_files = sorted(
                (
                    path for path in sounds_dir.iterdir()
                    if path.is_file() and path.suffix.lower() in supported_extensions
                ),
                key=lambda path: path.name.casefold(),
            ) if sounds_dir.is_dir() else []

            if not sound_files:
                raise RuntimeError(
                    f"В папке {sounds_dir} не найдено аудиофайлов "
                    f"({', '.join(sorted(supported_extensions))})."
                )

            voice_client = await connect_voice(channel)
            if voice_client.is_playing() or voice_client.is_paused():
                raise RuntimeError(
                    "Сейчас уже воспроизводится другое аудио. Сначала используй /stop."
                )

            logger.info(
                "/sounds запущена: user=%s, guild=%s, channel=%s, files=%s",
                interaction.user.id, interaction.guild.id, channel.id, len(sound_files),
            )
            await interaction.followup.send(
                f"🔊 Начинаю воспроизведение **{len(sound_files)}** звуков "
                f"в канале **{channel.name}**. Порядок — по имени файла.",
                ephemeral=True,
            )

            for index, sound_path in enumerate(sound_files, start=1):
                logger.info(
                    "Локальный звук %s/%s: %s (guild=%s, channel=%s)",
                    index, len(sound_files), sound_path.name,
                    interaction.guild.id, channel.id,
                )
                await play_local_sound_file(voice_client, sound_path)

            logger.info(
                "/sounds завершена: user=%s, guild=%s, files=%s",
                interaction.user.id, interaction.guild.id, len(sound_files),
            )
            await interaction.followup.send(
                f"✅ Все **{len(sound_files)}** звуков воспроизведены!",
                ephemeral=True,
            )

        except Exception as error:
            logger.exception(
                "Ошибка команды /sounds: user=%s, guild=%s",
                interaction.user.id,
                interaction.guild.id if interaction.guild else None,
            )
            await interaction.followup.send(
                f"❌ Не удалось воспроизвести звуки: {error}",
                ephemeral=True,
            )

    @client.tree.command(
        name="play",
        description="Воспроизвести звук в твоём голосовом канале",
    )
    @app_commands.describe(
        name="Название звука из звуковой панели",
        count="Количество воспроизведений (1–20)",
        interval="Интервал между запусками в секундах (0.3–60)",
    )
    @app_commands.checks.cooldown(1, 2)
    async def play(
        interaction: discord.Interaction,
        name: str,
        count: app_commands.Range[int, 1, 20],
        interval: app_commands.Range[float, 0.3, 60.0],
    ) -> None:
        await run_soundboard_command(interaction, name, count, interval)

    # Сохраняем старое имя команды для совместимости.
    @client.tree.command(
        name="soundboard",
        description="Воспроизвести звук в твоём голосовом канале",
    )
    @app_commands.describe(
        name="Название звука из звуковой панели",
        count="Количество воспроизведений (1–20)",
        interval="Интервал между запусками в секундах (0.3–60)",
    )
    @app_commands.checks.cooldown(1, 2)
    async def soundboard(
        interaction: discord.Interaction,
        name: str,
        count: app_commands.Range[int, 1, 20],
        interval: app_commands.Range[float, 0.3, 60.0],
    ) -> None:
        await run_soundboard_command(interaction, name, count, interval)
