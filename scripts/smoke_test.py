"""Smoke test for the trigger bot.

Verifies the SQLite store is readable and the bot can reach the Telegram API
(via get_me). Used in CI after deploy and for manual checks:

    docker compose exec -T app python scripts/smoke_test.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aiogram import Bot

from app.config import Settings
from app.db import TriggerStore


async def main() -> int:
    settings = Settings()
    settings.validate()
    print(f"[test] db path: {settings.resolved_db_path}")
    print(f"[test] bot token ends with: ...{settings.bot_token[-6:]}")

    try:
        store = TriggerStore(settings.resolved_db_path)
        print(f"[test] triggers in db: {store.count()}")
        store.close()
    except Exception as exc:
        print(f"[test] FAIL: db check error: {exc!r}")
        return 2

    bot = Bot(token=settings.bot_token)
    try:
        me = await asyncio.wait_for(bot.get_me(), timeout=15)
        print(f"[test] OK: connected to Telegram, bot=@{me.username} ({me.full_name})")
        return 0
    except Exception as exc:
        print(f"[test] FAIL: cannot reach Telegram: {exc!r}")
        return 1
    finally:
        await bot.session.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
