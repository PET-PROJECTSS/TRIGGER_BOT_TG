from app.triggers import build_message_link, match_triggers


class TestBuildMessageLink:
    def test_supergroup(self):
        assert build_message_link(-1001234567890, 42) == "https://t.me/c/1234567890/42"

    def test_basic_group(self):
        assert build_message_link(-123456, 7) == "https://t.me/c/123456/7"

    def test_thread(self):
        assert (
            build_message_link(-1001234567890, 42, thread_id=9) == "https://t.me/c/1234567890/9/42"
        )


class TestMatchTriggers:
    ALL = [(1, "сма"), (2, "gu.data"), (1, "ергу")]

    def test_case_insensitive(self):
        result = match_triggers("СМА отчёт", self.ALL, sender_user_id=None, ignore_own=False)
        assert result == {1: ["сма"]}

    def test_no_match(self):
        assert match_triggers("ничего интересного", self.ALL, None, False) == {}

    def test_multiple_phrases_same_user_grouped(self):
        result = match_triggers("отчёт сма ергу", self.ALL, None, False)
        assert result == {1: ["сма", "ергу"]}

    def test_ignore_own_messages(self):
        result = match_triggers("сма gu.data", self.ALL, sender_user_id=1, ignore_own=True)
        assert 1 not in result
        assert result == {2: ["gu.data"]}

    def test_ignore_own_false_notifies_sender(self):
        result = match_triggers("сма", self.ALL, sender_user_id=1, ignore_own=False)
        assert 1 in result

    def test_empty_text(self):
        assert match_triggers("", self.ALL, None, False) == {}

    def test_channel_post_no_sender(self):
        result = match_triggers("gu.data", self.ALL, sender_user_id=None, ignore_own=True)
        assert result == {2: ["gu.data"]}
