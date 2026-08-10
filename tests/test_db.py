import json

import pytest

from app.config import Settings
from app.db import TriggerStore


class TestSettings:
    def test_validate_raises_without_token(self):
        with pytest.raises(RuntimeError, match="BOT_TOKEN"):
            Settings(bot_token="").validate()

    def test_validate_passes_with_token(self):
        Settings(bot_token="token", proxy_url="", db_path="x.db").validate()

    def test_allowed_users_parsing(self):
        s = Settings(bot_token="t", allowed_users=(1, 2, 3))
        assert s.allowed_users == (1, 2, 3)

    def test_empty_allowed_users_allows_all(self):
        s = Settings(bot_token="t", allowed_users=())
        assert not s.allowed_users

    def test_bool_parsing(self):
        assert Settings(bot_token="t", ignore_own_messages=True).ignore_own_messages
        assert not Settings(bot_token="t", ignore_own_messages=False).ignore_own_messages

    def test_relative_db_path_resolved_against_base(self):
        s = Settings(bot_token="t", db_path="data/triggers.db")
        assert s.resolved_db_path == s.base_dir / "data" / "triggers.db"


class TestTriggerStore:
    def test_add_and_list(self, store):
        assert store.add(1, "сма")
        assert store.for_user(1) == ["сма"]

    def test_add_normalizes_case_and_whitespace(self, store):
        store.add(1, "  СМА  ")
        assert store.for_user(1) == ["сма"]

    def test_add_duplicate_returns_false(self, store):
        assert store.add(1, "сма")
        assert not store.add(1, "сма")
        assert store.count() == 1

    def test_remove(self, store):
        store.add(1, "сма")
        assert store.remove(1, "сма")
        assert store.for_user(1) == []
        assert not store.remove(1, "сма")

    def test_remove_scoped_to_user(self, store):
        store.add(1, "сма")
        assert not store.remove(2, "сма")
        assert store.for_user(1) == ["сма"]

    def test_all(self, store):
        store.add(1, "сма")
        store.add(2, "gu.data")
        assert store.all() == [(1, "сма"), (2, "gu.data")]

    def test_seed_only_when_empty(self, store, tmp_path):
        seed = tmp_path / "seed.json"
        seed.write_text(
            json.dumps([{"user_id": 1, "phrase": "сма"}, {"user_id": 2, "phrase": "ергу"}]),
            encoding="utf-8",
        )
        assert store.seed_from_file(seed) == 2
        assert store.count() == 2
        assert store.seed_from_file(seed) == 0

    def test_seed_missing_file(self, store, tmp_path):
        assert store.seed_from_file(tmp_path / "nope.json") == 0

    def test_persists_across_reopen(self, tmp_path):
        path = tmp_path / "triggers.db"
        first = TriggerStore(path)
        first.add(1, "сма")
        first.close()

        second = TriggerStore(path)
        assert second.for_user(1) == ["сма"]
        second.close()
