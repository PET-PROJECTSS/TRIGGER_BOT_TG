import logging
from datetime import UTC, datetime

from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.types import Chat, Message, MessageEntity, Update, User

from app.config import Settings
from app.db import TriggerStore
from app.handlers import create_private_router, create_watch_router

logger = logging.getLogger(__name__)

OWNER_ID = 500699917
OTHER_USER = 141297993
THIRD_USER = 777777777


class FakeSession(BaseSession):
    """Stub Telegram session: absorbs all outgoing API calls."""

    async def close(self) -> None:
        pass

    async def make_request(self, bot, method, timeout=None):
        return None

    async def stream_content(
        self, url, headers=None, timeout=30, chunk_size=65536, raise_for_status=True
    ):
        yield b""


def fake_bot() -> Bot:
    return Bot(token="123456:test", session=FakeSession())


class FakeBot:
    def __init__(self):
        self.sent: list[dict] = []
        self.forwarded: list[dict] = []
        self.blocked: set[int] = set()

    async def send_message(self, chat_id, text, **kwargs):
        if chat_id in self.blocked:
            raise RuntimeError("bot was blocked")
        self.sent.append({"chat_id": chat_id, "text": text, **kwargs})

    async def forward_message(self, chat_id, from_chat_id, message_id, **kwargs):
        self.forwarded.append(
            {
                "chat_id": chat_id,
                "from_chat_id": from_chat_id,
                "message_id": message_id,
                **kwargs,
            }
        )


def make_message(
    text: str | None,
    chat_type: str,
    chat_id: int,
    user_id: int | None,
    chat_title: str = "Test Chat",
    is_bot: bool = False,
    message_id: int = 1,
    entities: list[MessageEntity] | None = None,
) -> Message:
    from_user = None
    if user_id is not None:
        from_user = User(id=user_id, is_bot=is_bot, first_name="User")
    return Message(
        message_id=message_id,
        date=datetime.now(UTC),
        chat=Chat(id=chat_id, type=chat_type, title=chat_title),
        from_user=from_user,
        text=text,
        entities=entities,
    )


def cmd_update(text: str, chat_id: int = 100, user_id: int = OWNER_ID) -> Update:
    cmd_word = text.split(" ", 1)[0]
    entity = MessageEntity(type="bot_command", offset=0, length=len(cmd_word))
    return Update(
        update_id=1,
        message=make_message(
            text,
            chat_type="private",
            chat_id=chat_id,
            user_id=user_id,
            chat_title="Private",
            entities=[entity],
        ),
    )


def _settings(**kwargs) -> Settings:
    defaults = {
        "bot_token": "123456:test",
        "db_path": "data/triggers.db",
        "seed_file": "",
    }
    defaults.update(kwargs)
    return Settings(**defaults)


class TestPrivateCommands:
    def setup_method(self):
        self._store = TriggerStore(":memory:")
        self.settings = _settings()
        dp = Dispatcher()
        dp.include_router(create_private_router(self._store, self.settings))
        self.dp = dp
        self.bot = fake_bot()

    def teardown_method(self):
        self._store.close()

    async def _send(self, text: str) -> str | None:
        await self.dp.feed_update(self.bot, cmd_update(text))
        return None

    async def test_add_trigger(self):
        await self._send("/start")
        await self._send("/add сма")
        assert self._store.for_user(OWNER_ID) == ["сма"]

    async def test_add_short_phrase_rejected(self):
        await self._send("/add x")
        assert self._store.count() == 0

    async def test_add_without_args(self):
        await self._send("/add")
        assert self._store.count() == 0

    async def test_duplicate_add(self):
        await self._send("/add сма")
        await self._send("/add сма")
        assert self._store.count() == 1

    async def test_del_trigger(self):
        self._store.add(OWNER_ID, "сма")
        await self._send("/del сма")
        assert self._store.for_user(OWNER_ID) == []

    async def test_del_missing(self):
        await self._send("/del несуществующий")
        assert self._store.count() == 0

    async def test_list_empty(self):
        assert self._store.for_user(OWNER_ID) == []

    async def test_list_with_triggers(self):
        self._store.add(OWNER_ID, "сма")
        self._store.add(OWNER_ID, "ергу")
        assert self._store.for_user(OWNER_ID) == ["сма", "ергу"]

    async def test_disallowed_user_blocked(self):
        blocked_settings = _settings(allowed_users=(OWNER_ID,))
        dp = Dispatcher()
        dp.include_router(create_private_router(self._store, blocked_settings))
        await dp.feed_update(self.bot, cmd_update("/add сма", user_id=OTHER_USER))
        assert self._store.count() == 0


class TestWatchRouter:
    def setup_method(self):
        self._store = TriggerStore(":memory:")
        self._store.add(OTHER_USER, "сма")
        self._store.add(OTHER_USER, "ергу")
        self._store.add(OWNER_ID, "gu.data")
        self.fake_bot = FakeBot()
        self.settings = _settings()
        dp = Dispatcher()
        dp.include_router(create_watch_router(self._store, self.settings, self.fake_bot))
        self.dp = dp
        self.bot = fake_bot()

    def teardown_method(self):
        self._store.close()

    async def _feed(self, message: Message):
        await self.dp.feed_update(self.bot, Update(update_id=2, message=message))

    async def test_notifies_and_forwards(self):
        msg = make_message(
            "отчёт по сма сдан", "supergroup", -1001234567890, OWNER_ID, message_id=42
        )
        await self._feed(msg)
        assert len(self.fake_bot.sent) == 1
        assert self.fake_bot.sent[0]["chat_id"] == OTHER_USER
        assert "Сработал триггер" in self.fake_bot.sent[0]["text"]
        assert self.fake_bot.forwarded == [
            {
                "chat_id": OTHER_USER,
                "from_chat_id": -1001234567890,
                "message_id": 42,
                "message_thread_id": None,
            }
        ]

    async def test_multiple_triggers_grouped_in_one_message(self):
        msg = make_message("сма и ергу", "supergroup", -1001, OWNER_ID)
        await self._feed(msg)
        assert len(self.fake_bot.sent) == 1
        assert "Сработали триггеры" in self.fake_bot.sent[0]["text"]
        assert "<code>сма</code>" in self.fake_bot.sent[0]["text"]
        assert "<code>ергу</code>" in self.fake_bot.sent[0]["text"]

    async def test_own_message_not_notified(self):
        msg = make_message("сма", "supergroup", -1001, OTHER_USER)
        await self._feed(msg)
        assert self.fake_bot.sent == []

    async def test_bot_message_ignored(self):
        msg = make_message("сма", "supergroup", -1001, OWNER_ID, is_bot=True)
        await self._feed(msg)
        assert self.fake_bot.sent == []

    async def test_channel_post_notifies_with_no_sender(self):
        msg = make_message("gu.data обновилось", "channel", -100777, None)
        await self._feed(msg)
        assert len(self.fake_bot.sent) == 1
        assert self.fake_bot.sent[0]["chat_id"] == OWNER_ID
        assert "👤 От: канал" in self.fake_bot.sent[0]["text"]

    async def test_no_match_no_notification(self):
        msg = make_message("обычное сообщение", "supergroup", -1001, OWNER_ID)
        await self._feed(msg)
        assert self.fake_bot.sent == []
        assert self.fake_bot.forwarded == []

    async def test_failed_send_does_not_break_other_users(self):
        self._store.add(THIRD_USER, "ергу")
        self.fake_bot.blocked = {OTHER_USER}
        msg = make_message("сма и ергу", "supergroup", -1001, OWNER_ID)
        await self._feed(msg)
        assert len(self.fake_bot.sent) == 1
        assert self.fake_bot.sent[0]["chat_id"] == THIRD_USER

    async def test_caption_used_when_no_text(self):
        msg = make_message(None, "supergroup", -1001, OWNER_ID, message_id=5)
        msg = msg.model_copy(update={"caption": "сма в описании"})
        await self._feed(msg)
        assert len(self.fake_bot.sent) == 1
        assert self.fake_bot.sent[0]["chat_id"] == OTHER_USER

    async def test_empty_message_ignored(self):
        msg = make_message(None, "supergroup", -1001, OWNER_ID)
        await self._feed(msg)
        assert self.fake_bot.sent == []
