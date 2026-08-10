"""aiogram routers: private commands and group/channel watcher."""

import logging
from html import escape

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from app.config import Settings
from app.db import TriggerStore
from app.triggers import AlertContext, build_alert_text, build_message_link, match_triggers

logger = logging.getLogger("TRIGGER.handlers")


def _is_allowed(user_id: int, allowed_users: tuple[int, ...]) -> bool:
    return not allowed_users or user_id in allowed_users


def create_private_router(store: TriggerStore, settings: Settings) -> Router:
    """Commands available in private chats: /start, /add, /del, /list."""
    router = Router()
    allowed = settings.allowed_users

    @router.message(F.chat.type == ChatType.PRIVATE, Command("start"))
    async def cmd_start(message: Message):
        if not _is_allowed(message.from_user.id, allowed):
            await message.answer("🚫 Доступ запрещён.")
            return
        await message.answer(
            "👋 Привет! Я бот-наблюдатель.\n\n"
            "Команды:\n"
            "/add [слово] - добавить триггер\n"
            "/del [слово] - удалить триггер\n"
            "/list - мои триггеры"
        )

    @router.message(F.chat.type == ChatType.PRIVATE, Command("add"))
    async def cmd_add(message: Message, command: CommandObject):
        if not _is_allowed(message.from_user.id, allowed):
            await message.answer("🚫 Доступ запрещён.")
            return
        if not command.args:
            await message.answer("⚠️ Используй: <code>/add слово</code>")
            return

        phrase = command.args.strip().lower()
        if len(phrase) < 2:
            await message.answer("⚠️ Слишком короткое слово.")
            return

        if store.add(message.from_user.id, phrase):
            await message.answer(
                f"✅ Триггер <b>{escape(phrase)}</b> добавлен. "
                "Теперь я слежу за ним в чатах и каналах."
            )
            logger.info("User %s added trigger: %s", message.from_user.id, phrase)
        else:
            await message.answer(f"ℹ️ Триггер <b>{escape(phrase)}</b> уже существует у вас.")

    @router.message(F.chat.type == ChatType.PRIVATE, Command("del"))
    async def cmd_del(message: Message, command: CommandObject):
        if not _is_allowed(message.from_user.id, allowed):
            await message.answer("🚫 Доступ запрещён.")
            return
        if not command.args:
            await message.answer("⚠️ Используй: <code>/del слово</code>")
            return

        phrase = command.args.strip().lower()
        if store.remove(message.from_user.id, phrase):
            await message.answer(f"🗑 Триггер <b>{escape(phrase)}</b> удалён.")
            logger.info("User %s deleted trigger: %s", message.from_user.id, phrase)
        else:
            await message.answer(f"⚠️ Триггер <b>{escape(phrase)}</b> не найден.")

    @router.message(F.chat.type == ChatType.PRIVATE, Command("list"))
    async def cmd_list(message: Message):
        if not _is_allowed(message.from_user.id, allowed):
            await message.answer("🚫 Доступ запрещён.")
            return
        triggers = store.for_user(message.from_user.id)
        if not triggers:
            await message.answer("У вас нет активных триггеров.")
        else:
            text = "\n".join(f"• <code>{escape(t)}</code>" for t in triggers)
            await message.answer(f"📋 <b>Ваши триггеры:</b>\n{text}")

    return router


def create_watch_router(store: TriggerStore, settings: Settings, bot: Bot) -> Router:
    """Watch group / supergroup / channel messages and notify users."""
    router = Router()

    @router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL}))
    async def watch(message: Message):
        text = message.text or message.caption
        if not text:
            return
        if message.from_user and message.from_user.is_bot:
            return

        sender_id = message.from_user.id if message.from_user else None
        matched = match_triggers(text, store.all(), sender_id, settings.ignore_own_messages)
        if not matched:
            return

        ctx = AlertContext(
            chat_title=message.chat.title or "Unknown Chat",
            sender_full_name=message.from_user.full_name if message.from_user else None,
            sender_username=message.from_user.username if message.from_user else None,
            message_link=build_message_link(
                message.chat.id,
                message.message_id,
                getattr(message, "message_thread_id", None),
            ),
        )

        for user_id, phrases in matched.items():
            alert = build_alert_text(phrases, ctx)
            try:
                await bot.send_message(chat_id=user_id, text=alert, disable_web_page_preview=True)
            except Exception as exc:
                logger.error("Failed to send notification to %s: %s", user_id, exc)
                continue

            try:
                await bot.forward_message(
                    chat_id=user_id,
                    from_chat_id=message.chat.id,
                    message_id=message.message_id,
                    message_thread_id=getattr(message, "message_thread_id", None),
                )
            except Exception as exc:
                logger.error("Failed to forward message to %s: %s", user_id, exc)

            logger.info(
                "Triggers %s fired in chat '%s', notified user %s",
                phrases,
                ctx.chat_title,
                user_id,
            )

    return router
