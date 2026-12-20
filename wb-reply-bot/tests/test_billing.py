import time

import aiosqlite
import pytest
from cryptography.fernet import Fernet

from app import billing
from app.db import Database
from app.service import NoAccess, ReplyService
from tests.test_app import FakeGenerator, FakeWB

PRICE = 750
DAY = 86400


@pytest.fixture
async def db():
    d = Database(":memory:", Fernet.generate_key().decode())
    await d.connect()
    yield d
    await d.close()


async def test_new_shop_gets_trial(db):
    shop = await db.get_or_create_shop(1, trial_days=7)
    assert shop.has_access()
    assert 6.9 * DAY < shop.access_until - time.time() <= 7 * DAY
    # Повторный /start не продлевает триал
    again = await db.get_or_create_shop(1, trial_days=30)
    assert again.access_until == shop.access_until


async def test_checkout_validation(db):
    shop = await db.get_or_create_shop(1, trial_days=7)
    other = await db.get_or_create_shop(2, trial_days=7)
    ok = billing.invoice_payload(shop)
    assert billing.checkout_error(shop, ok, "XTR", PRICE, PRICE) is None
    assert billing.checkout_error(None, ok, "XTR", PRICE, PRICE)
    assert billing.checkout_error(shop, billing.invoice_payload(other), "XTR", PRICE, PRICE)
    assert billing.checkout_error(shop, ok, "XTR", 1, PRICE)  # подделанная сумма
    assert billing.checkout_error(shop, ok, "USD", PRICE, PRICE)


async def test_payment_extends_from_trial_end_and_is_idempotent(db):
    now = time.time()
    shop = await db.get_or_create_shop(1, trial_days=7)
    res = await billing.apply_payment(
        db, shop, charge_id="c1", amount=PRICE, currency="XTR",
        is_recurring=True, subscription_expiration_date=None, now=now,
    )
    assert res.new
    # Неиспользованные дни триала не сгорают: 7 + 30
    assert abs(res.access_until - (shop.access_until + 30 * DAY)) <= 1

    shop = await db.get_shop(shop.id)
    again = await billing.apply_payment(
        db, shop, charge_id="c1", amount=PRICE, currency="XTR",
        is_recurring=True, subscription_expiration_date=None, now=now,
    )
    assert not again.new and again.access_until == res.access_until


async def test_payment_uses_telegram_expiration_date(db):
    shop = await db.get_or_create_shop(1, trial_days=0)
    exp = int(time.time()) + 30 * DAY
    res = await billing.apply_payment(
        db, shop, charge_id="c1", amount=PRICE, currency="XTR",
        is_recurring=True, subscription_expiration_date=exp,
    )
    assert res.access_until == exp
    assert (await db.get_shop(shop.id)).has_access()


async def test_expired_shop_is_not_polled_and_notified_once(db):
    wb, gen, expired = FakeWB(), FakeGenerator(), []

    async def notify(shop, item):
        pass

    async def notify_expired(shop):
        expired.append(shop.chat_id)

    service = ReplyService(db, gen, notify, wb_factory=wb.factory, notify_expired=notify_expired)
    dead = await db.get_or_create_shop(1, trial_days=0)
    await db.update_shop(dead.id, wb_token="good-token")
    live = await db.get_or_create_shop(2, trial_days=7)
    await db.update_shop(live.id, wb_token="good-token")

    await service.poll_all()
    await service.poll_all()
    assert expired == [1]
    assert len(gen.calls) == 3  # отзывы сгенерированы только для живого магазина

    with pytest.raises(NoAccess):
        await service.poll_shop(await db.get_shop(dead.id))

    # После оплаты магазин снова опрашивается и напоминание сбрасывается
    await billing.apply_payment(
        db, await db.get_shop(dead.id), charge_id="c9", amount=PRICE, currency="XTR",
        is_recurring=True, subscription_expiration_date=None,
    )
    shop = await db.get_shop(dead.id)
    assert shop.has_access() and shop.expiry_notified == 0


async def test_regenerate_needs_access(db):
    wb, gen = FakeWB(), FakeGenerator()
    items = []

    async def notify(shop, item):
        items.append(item)

    service = ReplyService(db, gen, notify, wb_factory=wb.factory)
    shop = await db.get_or_create_shop(1, trial_days=7)
    await db.update_shop(shop.id, wb_token="good-token")
    await service.poll_shop(await db.get_shop(shop.id))
    await db.update_shop(shop.id, access_until=0)

    with pytest.raises(NoAccess):
        await service.regenerate(items[0].id, chat_id=1)
    # Отправить уже готовый черновик можно и без подписки: это не стоит денег
    sent = await service.send(items[0].id, chat_id=1)
    assert sent.status == "sent"


async def test_grant_and_refund(db):
    shop = await db.get_or_create_shop(1, trial_days=0)
    until = await billing.grant_days(db, shop, 14)
    assert 13.9 * DAY < until - time.time() <= 14 * DAY

    shop = await db.get_shop(shop.id)
    await billing.apply_payment(
        db, shop, charge_id="c1", amount=PRICE, currency="XTR",
        is_recurring=True, subscription_expiration_date=None,
    )
    await billing.revoke_after_refund(db, await db.get_shop(shop.id), "c1")
    assert not (await db.get_shop(shop.id)).has_access()
    assert (await db.get_payment("c1")).refunded == 1


async def test_migrates_database_from_first_mvp(tmp_path):
    path = tmp_path / "old.db"
    async with aiosqlite.connect(path) as conn:
        await conn.executescript(
            """CREATE TABLE shops (id INTEGER PRIMARY KEY AUTOINCREMENT,
               chat_id INTEGER NOT NULL UNIQUE, wb_token TEXT,
               mode TEXT NOT NULL DEFAULT 'manual', tone TEXT NOT NULL DEFAULT '',
               signature TEXT NOT NULL DEFAULT '',
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
               INSERT INTO shops (chat_id) VALUES (5);"""
        )
        await conn.commit()
    d = Database(str(path), Fernet.generate_key().decode())
    await d.connect()
    shop = await d.get_shop_by_chat(5)
    assert shop.access_until == 0 and not shop.has_access()
    await d.close()
