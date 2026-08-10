"""Pure helpers: message link building, trigger matching, alert formatting.

All functions here are side-effect free and fully unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass


def build_message_link(chat_id: int, message_id: int, thread_id: int | None = None) -> str:
    """Build a t.me deep link to a message in a group / supergroup / channel."""
    numeric_id = str(chat_id)
    if numeric_id.startswith("-100"):
        numeric_id = numeric_id[4:]
    elif numeric_id.startswith("-"):
        numeric_id = numeric_id[1:]

    if thread_id:
        return f"https://t.me/c/{numeric_id}/{thread_id}/{message_id}"
    return f"https://t.me/c/{numeric_id}/{message_id}"


def match_triggers(
    text: str,
    all_triggers: list[tuple[int, str]],
    sender_user_id: int | None,
    ignore_own: bool,
) -> dict[int, list[str]]:
    """Return {user_id: [matched phrases]} for a message text.

    Matching is a case-insensitive substring check. When ``ignore_own`` is
    True, a user is never notified about their own message.
    """
    text_lower = text.lower()
    matched: dict[int, list[str]] = {}
    for user_id, phrase in all_triggers:
        if phrase not in text_lower:
            continue
        if ignore_own and sender_user_id == user_id:
            continue
        matched.setdefault(user_id, []).append(phrase)
    return matched


@dataclass(frozen=True)
class AlertContext:
    chat_title: str
    sender_full_name: str | None
    sender_username: str | None
    message_link: str | None


def build_alert_text(phrases: list[str], ctx: AlertContext) -> str:
    """Build the HTML notification text sent to a triggered user."""
    phrases_str = ", ".join(f"<code>{p}</code>" for p in phrases)
    word_form = "Слова" if len(phrases) > 1 else "Слово"
    trigger_form = "Сработали триггеры" if len(phrases) > 1 else "Сработал триггер"

    text = (
        f"🔔 <b>{trigger_form}!</b>\n\n"
        f"🔑 {word_form}: {phrases_str}\n"
        f"💬 Чат/канал: <b>{ctx.chat_title}</b>\n"
    )

    if ctx.sender_full_name:
        text += f"👤 От: {ctx.sender_full_name}"
        if ctx.sender_username:
            text += f" (@{ctx.sender_username})"
    else:
        text += "👤 От: канал"

    if ctx.message_link:
        text += f"\n\n🔗 <a href='{ctx.message_link}'>Перейти к сообщению (если поддерживается)</a>"
    return text
