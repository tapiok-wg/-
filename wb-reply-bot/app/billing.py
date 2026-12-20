"""Подписка за Telegram Stars: проверка счёта, зачисление оплаты, выдача доступа.

Telegram требует продавать цифровые услуги в ботах за Stars (валюта XTR).
Подписка продлевается сама каждые 30 дней; каждое продление приходит боту
обычным successful_payment с is_recurring=True.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from .db import Database, Shop

CURRENCY = "XTR"
PERIOD_SECONDS = 30 * 86400  # Telegram допускает для подписок только 30 дней
PAYLOAD_PREFIX = "sub:"


def invoice_payload(shop: Shop) -> str:
    return f"{PAYLOAD_PREFIX}{shop.id}"


def checkout_error(
    shop: Shop | None, payload: str, currency: str, amount: int, price: int
) -> str | None:
    """Проверка перед списанием. None — всё в порядке, иначе текст ошибки для покупателя."""
    if shop is None:
        return "Магазин не найден. Нажмите /start и попробуйте снова."
    if payload != invoice_payload(shop):
        return "Этот счёт выставлен для другого магазина. Нажмите /subscribe ещё раз."
    if currency != CURRENCY or amount != price:
        return "Цена изменилась. Нажмите /subscribe, чтобы получить новый счёт."
    return None


@dataclass
class PaymentResult:
    new: bool  # False — этот платёж уже был учтён
    access_until: int


async def apply_payment(
    db: Database,
    shop: Shop,
    *,
    charge_id: str,
    amount: int,
    currency: str,
    is_recurring: bool,
    subscription_expiration_date: int | None,
    now: float | None = None,
) -> PaymentResult:
    """Зачисляет оплату и продлевает доступ. Повтор того же charge_id ничего не меняет."""
    now = time.time() if now is None else now
    # Telegram сообщает точную дату конца оплаченного периода. Если её нет,
    # продлеваем на 30 дней от текущего конца доступа (неиспользованный триал не сгорает).
    paid_until = subscription_expiration_date or int(max(now, shop.access_until) + PERIOD_SECONDS)
    is_new = await db.record_payment(
        shop.id, charge_id, amount, currency, is_recurring, paid_until
    )
    if not is_new:
        return PaymentResult(new=False, access_until=shop.access_until)
    access_until = max(shop.access_until, paid_until)
    await db.update_shop(shop.id, access_until=access_until, expiry_notified=0)
    return PaymentResult(new=True, access_until=access_until)


async def grant_days(db: Database, shop: Shop, days: int, now: float | None = None) -> int:
    """Бесплатный доступ (бета-тестерам, в компенсацию). Возвращает новый срок."""
    now = time.time() if now is None else now
    access_until = int(max(now, shop.access_until) + days * 86400)
    await db.update_shop(shop.id, access_until=access_until, expiry_notified=0)
    return access_until


async def revoke_after_refund(db: Database, shop: Shop, charge_id: str) -> None:
    """После возврата звёзд закрываем оплаченный этим платежом период."""
    await db.mark_refunded(charge_id)
    await db.update_shop(shop.id, access_until=int(time.time()))
