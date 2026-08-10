"""TRIGGER_BOT_TG entry point: python -m app.bot"""

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from app.config import Settings
from app.db import TriggerStore
from app.handlers import create_private_router, create_watch_router
from app.logging_setup import setup_logger

settings = Settings()
settings.validate()

logger = setup_logger("TRIGGER", settings.log_level, settings.logs_dir)

_store: TriggerStore | None = None


def _build_bot() -> Bot:
    default = DefaultBotProperties(parse_mode=ParseMode.HTML)
    if settings.proxy_url:
        session = AiohttpSession(proxy=settings.proxy_url)
        logger.info("Bot initialized with proxy")
        return Bot(token=settings.bot_token, session=session, default=default)
    return Bot(token=settings.bot_token, default=default)


async def _health_server(port: int):
    from aiohttp import web

    async def health(_request):
        return web.json_response({"status": "ok"})

    app = web.Application()
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logger.info("Health server on :%s", port)


async def main():
    global _store
    _store = TriggerStore(settings.resolved_db_path)
    seeded = _store.seed_from_file(settings.resolved_seed_file)
    if seeded:
        logger.info("Seeded %s triggers from %s", seeded, settings.resolved_seed_file)

    bot = _build_bot()
    dp = Dispatcher()
    dp.include_router(create_private_router(_store, settings))
    dp.include_router(create_watch_router(_store, settings, bot))

    async def on_shutdown():
        logger.info("Shutting down...")
        global _store
        if _store is not None:
            _store.close()
            _store = None
        await bot.session.close()

    dp.shutdown.register(on_shutdown)

    asyncio.create_task(_health_server(settings.health_port))

    logger.info("Bot started")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await on_shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")
