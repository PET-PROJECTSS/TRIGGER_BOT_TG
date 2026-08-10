"""Application settings loaded from environment variables / .env file."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() == "true"


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    try:
        return int(raw) if raw is not None and raw.strip() else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Typed access to configuration. All values come from env / .env."""

    base_dir: Path = Path(__file__).resolve().parent.parent

    bot_token: str = os.getenv("BOT_TOKEN", "")
    proxy_url: str = os.getenv("PROXY_URL", "")

    ignore_own_messages: bool = _get_bool("IGNORE_OWN_MESSAGES", True)
    allowed_users: tuple[int, ...] = tuple(
        int(x) for x in os.getenv("ALLOWED_USERS", "").split(",") if x.strip().isdigit()
    )

    db_path: Path = Path(os.getenv("DB_PATH", "data/triggers.db"))
    seed_file: str = os.getenv("SEED_FILE", "seed/triggers.json")

    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    logs_dir: Path = Path(os.getenv("LOGS_DIR", "logs"))
    health_port: int = _get_int("HEALTH_PORT", 8000)

    def resolve(self, path: Path | str) -> Path:
        path = Path(path)
        if not path.is_absolute():
            return self.base_dir / path
        return path

    @property
    def resolved_db_path(self) -> Path:
        return self.resolve(self.db_path)

    @property
    def resolved_seed_file(self) -> Path | None:
        return self.resolve(self.seed_file) if self.seed_file else None

    def validate(self) -> None:
        missing = []
        if not self.bot_token:
            missing.append("BOT_TOKEN")
        if missing:
            raise RuntimeError("Missing required env vars: " + ", ".join(missing))
