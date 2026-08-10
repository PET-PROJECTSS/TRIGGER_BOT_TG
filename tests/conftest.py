"""Shared pytest fixtures."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import TriggerStore  # noqa: E402


@pytest.fixture
def store(tmp_path) -> TriggerStore:
    s = TriggerStore(tmp_path / "triggers.db")
    yield s
    s.close()
