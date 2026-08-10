# TRIGGER_BOT_TG

Telegram-бот-наблюдатель: следит за чатами и каналами, куда добавлен,
и присылает пользователю уведомление, когда в сообщении встречается одно из
заданных им слов (триггеров).

## Возможности

- `/add слово` — подписаться на слово/фразу (регистр не важен)
- `/del слово` — отписаться
- `/list` — показать свои триггеры
- Работает в группах, супергруппах и каналах: бот присылает уведомление
  со ссылкой на сообщение и пересылает само сообщение
- Опция `IGNORE_OWN_MESSAGES` — не уведомлять пользователя о его же сообщениях
- Опция `ALLOWED_USERS` — ограничить список пользователей, которые могут
  управлять триггерами

## Структура

- `app/bot.py` — точка входа `python -m app.bot`
- `app/config.py` — настройки из переменных окружения / `.env`
- `app/db.py` — SQLite-хранилище триггеров (`TriggerStore`)
- `app/triggers.py` — чистая логика: поиск триггеров, ссылки, текст уведомлений
- `app/handlers.py` — aiogram-роутеры (команды в ЛС + watcher чатов)
- `scripts/smoke_test.py` — проверка БД и связи с Telegram
- `seed/triggers.json` — стартовые триггеры (применяются при первом запуске)

## Локальный запуск

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt        # Windows
cp .env.example .env                                 # заполнить BOT_TOKEN
python -m app.bot
```

## Тесты и линтер

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest
```

## Деплой

Репозиторий деплоится на сервер через общий reusable-workflow
`PET-PROJECTSS/PET_PROJECTS.ACTIONS` при каждом пуше в `main`:

1. В GitHub-репозитории задан секрет `BOT_TOKEN` (токен бота).
2. При первом деплое workflow создаёт на сервере `/opt/projects/trigger-bot/.env`
   из этого секрета (файл не коммитится в git).
3. Сервер собирает Docker-образ и запускает контейнер с healthcheck'ом
   на `/health` (порт 8000, наружу не публикуется).
4. После деплоя автоматически запускается smoke-тест: проверяет, что
   контейнер healthy и бот может достучаться до Telegram API.

Логи контейнера: `docker compose -f /opt/projects/trigger-bot/docker-compose.yml logs -f app`.

## Предупреждение

Файл `.env` содержит токен бота. Никогда не коммитьте его.
Если он попал в историю git — смените токен через @BotFather.
