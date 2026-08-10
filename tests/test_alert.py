from app.triggers import AlertContext, build_alert_text


class TestBuildAlertText:
    def test_single_phrase(self):
        ctx = AlertContext(
            chat_title="Test Chat",
            sender_full_name="Ivan",
            sender_username="ivan",
            message_link="https://t.me/c/123/42",
        )
        text = build_alert_text(["сма"], ctx)
        assert "<b>Сработал триггер!</b>" in text
        assert "Слово:" in text
        assert "<code>сма</code>" in text
        assert "<b>Test Chat</b>" in text
        assert "👤 От: Ivan" in text
        assert "(@ivan)" in text
        assert "https://t.me/c/123/42" in text

    def test_multiple_phrases(self):
        ctx = AlertContext(
            chat_title="Ch",
            sender_full_name=None,
            sender_username=None,
            message_link=None,
        )
        text = build_alert_text(["сма", "ергу"], ctx)
        assert "<b>Сработали триггеры!</b>" in text
        assert "Слова:" in text
        assert "👤 От: канал" in text
        assert "Перейти к сообщению" not in text

    def test_no_username(self):
        ctx = AlertContext("Ch", "Petr", None, None)
        text = build_alert_text(["x"], ctx)
        assert "👤 От: Petr" in text
        assert "@" not in text
