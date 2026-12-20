"""Точка входа: python -m app.main"""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from .bot import build_router, make_expired_notifier, make_notifier
from .config import Settings
from .db import Database
from .llm import ClaudeReplyGenerator
from .service import ReplyService

log = logging.getLogger(__name__)


async def poll_loop(service: ReplyService, interval: int) -> None:
    while True:
        try:
            await service.poll_all()
        except Exception:
            log.exception("poll loop error")
        await asyncio.sleep(interval)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings.from_env()

    db = Database(settings.db_path, settings.encryption_key)
    await db.connect()

    bot = Bot(settings.telegram_bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    generator = ClaudeReplyGenerator(model=settings.llm_model, effort=settings.llm_effort)
    service = ReplyService(
        db, generator, notify=make_notifier(bot), notify_expired=make_expired_notifier(bot)
    )

    dp = Dispatcher()
    dp.include_router(build_router(db, service, settings))

    poller = asyncio.create_task(poll_loop(service, settings.poll_interval_seconds))
    try:
        await dp.start_polling(bot)
    finally:
        poller.cancel()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
