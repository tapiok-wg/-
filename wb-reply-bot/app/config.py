"""Настройки из переменных окружения (и файла .env, если он есть)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    """Минимальный загрузчик .env без лишних зависимостей."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    encryption_key: str
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "low"
    db_path: str = "data/bot.db"
    poll_interval_seconds: int = 600
    subscription_price_stars: int = 750
    trial_days: int = 7
    admin_ids: frozenset[int] = frozenset()
    support_contact: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv(Path(".env"))
        missing = [
            name
            for name in ("TELEGRAM_BOT_TOKEN", "ENCRYPTION_KEY", "ANTHROPIC_API_KEY")
            if not os.environ.get(name)
        ]
        if missing:
            raise RuntimeError(
                "Не заданы переменные окружения: " + ", ".join(missing) + ". См. .env.example"
            )
        return cls(
            telegram_bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
            encryption_key=os.environ["ENCRYPTION_KEY"],
            llm_model=os.environ.get("LLM_MODEL", cls.llm_model),
            llm_effort=os.environ.get("LLM_EFFORT", cls.llm_effort),
            db_path=os.environ.get("DB_PATH", cls.db_path),
            poll_interval_seconds=int(
                os.environ.get("POLL_INTERVAL_SECONDS", cls.poll_interval_seconds)
            ),
            subscription_price_stars=int(
                os.environ.get("SUBSCRIPTION_PRICE_STARS", cls.subscription_price_stars)
            ),
            trial_days=int(os.environ.get("TRIAL_DAYS", cls.trial_days)),
            admin_ids=frozenset(
                int(x) for x in os.environ.get("ADMIN_IDS", "").replace(" ", "").split(",") if x
            ),
            support_contact=os.environ.get("SUPPORT_CONTACT", ""),
        )
