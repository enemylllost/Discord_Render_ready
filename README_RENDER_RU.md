# Discord bot — Render deployment

## Важно
Бот запускается как Docker Web Service. Dockerfile устанавливает FFmpeg и libopus.
Файл `.env` и секреты в архив не включены. Не публикуйте токены в GitHub.

## Деплой
1. Распакуйте архив.
2. Создайте приватный GitHub-репозиторий и загрузите в него содержимое этой папки (файл `render.yaml` должен находиться в корне).
3. В Render выберите **New → Blueprint**, подключите GitHub-репозиторий и подтвердите создание сервиса.
4. В Render откройте сервис `discord-bot` → **Environment** и задайте значения:
   - `TOKEN_BOT` — токен Discord-бота.
   - `TOKEN_WEBHOOK` — URL вебхука, если используете webhook-команды.
   - `TOKEN_AI` — ключ Cohere, если используете `/ai`.
   - `VOICE_ID` — ID голосового канала, если команда `/soundboard` его использует.
   - `AI_USERS` — JSON-массив Discord user ID, например `[]` или `[123456789012345678]`.
   - `USERS` — JSON-массив имён пользователей для команд проверки, например `[]`.
   `FFMPEG_PATH` уже задан в `render.yaml` как `/usr/bin/ffmpeg`.
5. Нажмите **Save, rebuild, and deploy** (если Render попросит).
6. Откройте **Logs**. При успешном запуске должны появиться сообщения о запуске HTTP health server, синхронизации команд и подключении бота к Discord.
7. Проверка: откройте URL сервиса Render и добавьте `/health`. Ответ должен содержать JSON со статусом `ok`.

## Локальный запуск
Установите Python 3.12+, FFmpeg и зависимости:
`pip install -r requirements.txt`
Скопируйте `.env.example` в `.env`, заполните переменные и запустите:
`python main.py`

## Ограничения бесплатного Render
Этот проект использует Discord Gateway (обычный `discord.py`-бот), а не только HTTP Interactions. Render указывает, что бесплатный Web Service предназначен для тестирования HTTP-based ботов; Gateway-боты на Render требуют платный Background Worker. Бесплатный Web Service засыпает после 15 минут без входящего HTTP-трафика и может перезапускаться, поэтому текущая сборка на Free подходит только для эксперимента и не гарантирует работу команд или голосовых функций. Не пытайтесь использовать её как круглосуточный хостинг.

Для постоянной работы создайте на Render **Background Worker** и выберите платный тариф. По актуальной странице Render минимальный тариф для постоянно работающих сервисов/воркеров начинается от $7 в месяц (цена может измениться). См. официальную страницу [Discord bot hosting](https://render.com/hosting/discord-bots) и [Render pricing](https://render.com/pricing).
