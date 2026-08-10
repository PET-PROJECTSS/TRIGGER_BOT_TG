"""SQLite storage for user triggers."""

import json
import logging
import sqlite3
import threading
from pathlib import Path

logger = logging.getLogger("TRIGGER.db")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS triggers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    phrase TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


class TriggerStore:
    """Thread-safe SQLite store for trigger phrases.

    The bot runs async handlers on a single event loop and calls these
    methods synchronously, so every operation is guarded by a lock.
    """

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(_SCHEMA)
            self._conn.commit()

    def add(self, user_id: int, phrase: str) -> bool:
        """Add a phrase for a user. Returns False if it already exists."""
        phrase = phrase.strip().lower()
        with self._lock:
            cur = self._conn.execute(
                "SELECT 1 FROM triggers WHERE user_id = ? AND phrase = ?",
                (user_id, phrase),
            )
            if cur.fetchone():
                return False
            self._conn.execute(
                "INSERT INTO triggers (user_id, phrase) VALUES (?, ?)",
                (user_id, phrase),
            )
            self._conn.commit()
            return True

    def remove(self, user_id: int, phrase: str) -> bool:
        """Delete a phrase for a user. Returns True if something was deleted."""
        phrase = phrase.strip().lower()
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM triggers WHERE user_id = ? AND phrase = ?",
                (user_id, phrase),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def for_user(self, user_id: int) -> list[str]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT phrase FROM triggers WHERE user_id = ? ORDER BY id",
                (user_id,),
            )
            return [row["phrase"] for row in cur.fetchall()]

    def all(self) -> list[tuple[int, str]]:
        """All triggers as (user_id, phrase) pairs."""
        with self._lock:
            cur = self._conn.execute("SELECT user_id, phrase FROM triggers")
            return [(row["user_id"], row["phrase"]) for row in cur.fetchall()]

    def count(self) -> int:
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM triggers").fetchone()[0]

    def seed_from_file(self, seed_file: Path) -> int:
        """Seed initial triggers from a JSON file if the store is empty.

        Returns the number of rows inserted (0 when the store is not empty
        or the seed file does not exist).
        """
        if self.count() > 0 or not seed_file.exists():
            return 0
        data = json.loads(seed_file.read_text(encoding="utf-8"))
        inserted = 0
        for item in data:
            if self.add(int(item["user_id"]), str(item["phrase"])):
                inserted += 1
        return inserted

    def close(self) -> None:
        with self._lock:
            self._conn.close()
