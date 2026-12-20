"""Обработчики оплаты целиком через aiogram, с подменённым сервером Telegram."""

import time

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import AnswerPreCheckoutQuery, CreateInvoiceLink, SendMessage
from aiogram.types import Update
from cryptography.fernet import Fernet

from app.bot import build_router
from app.config import Settings
from app.db import Database
from app.service import ReplyService
from tests.test_app import FakeGenerator, FakeWB

USER = 4242


class RecordingSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, CreateInvoiceLink):
            return "https://t.me/$invoice"
        if isinstance(method, SendMessage):
            return {"message_id": 1, "date": 0, "chat": {"id": method.chat_id, "type": "private"},
                    "text": method.text}
        return True

    async def stream_content(self, *a, **kw):  # pragma: no cover
        raise NotImplementedError

    async def close(self):
        pass


@pytest.fixture
async def env():
    db = Database(":memory:", Fernet.generate_key().decode())
    await db.connect()
    settings = Settings(telegram_bot_token="1:x", encryption_key="k", subscription_price_stars=750)
    wb = FakeWB()

    async def notify(shop, item):
        pass

    service = ReplyService(db, FakeGenerator(), notify, wb_factory=wb.factory)
    session = RecordingSession()
    bot = Bot("123:abc", session=session)
    dp = Dispatcher()
    dp.include_router(build_router(db, service, settings))
    yield db, bot, dp, session
    await db.close()


def msg(update_id, **extra):
    base = {"message_id": update_id, "date": int(time.time()),
            "chat": {"id": USER, "type": "private"},
            "from": {"id": USER, "is_bot": False, "first_name": "Seller"}}
    base.update(extra)
    return Update.model_validate({"update_id": update_id, "message": base})


async def test_subscribe_checkout_and_payment(env):
    db, bot, dp, session = env

    await dp.feed_update(bot, msg(1, text="/subscribe", entities=[
        {"type": "bot_command", "offset": 0, "length": 10}]))
    invoice = next(c for c in session.calls if isinstance(c, CreateInvoiceLink))
    assert invoice.currency == "XTR" and invoice.prices[0].amount == 750
    assert invoice.subscription_period == 30 * 86400
    shop = await db.get_shop_by_chat(USER)

    async def checkout(update_id, payload, amount):
        await dp.feed_update(bot, Update.model_validate({"update_id": update_id, "pre_checkout_query": {
            "id": f"q{update_id}", "from": {"id": USER, "is_bot": False, "first_name": "S"},
            "currency": "XTR", "total_amount": amount, "invoice_payload": payload}}))
        return [c for c in session.calls if isinstance(c, AnswerPreCheckoutQuery)][-1]

    assert (await checkout(2, invoice.payload, 750)).ok is True
    bad = await checkout(3, invoice.payload, 1)
    assert bad.ok is False and bad.error_message

    exp = int(time.time()) + 37 * 86400
    payment = {"currency": "XTR", "total_amount": 750, "invoice_payload": invoice.payload,
               "telegram_payment_charge_id": "ch_1", "provider_payment_charge_id": "",
               "subscription_expiration_date": exp, "is_recurring": True, "is_first_recurring": True}
    await dp.feed_update(bot, msg(4, successful_payment=payment))
    assert (await db.get_shop(shop.id)).access_until == exp
    thanks = [c for c in session.calls if isinstance(c, SendMessage)][-1]
    assert "Спасибо за оплату" in thanks.text

    # Тот же платёж второй раз (повтор апдейта) — без второго сообщения и без продления
    n = len(session.calls)
    await dp.feed_update(bot, msg(5, successful_payment=payment))
    assert len(session.calls) == n


async def test_admin_commands_ignored_for_regular_users(env):
    db, bot, dp, session = env
    await dp.feed_update(bot, msg(1, text="/grant 4242 365", entities=[
        {"type": "bot_command", "offset": 0, "length": 6}]))
    assert not any(isinstance(c, SendMessage) and "доступ до" in c.text for c in session.calls)
