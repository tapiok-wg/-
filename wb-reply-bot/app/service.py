"""Бизнес-логика: забрать отзывы с WB, написать черновики, отправить ответы."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from .db import Database, Item, Shop
from .llm import GenerationError, ReplyGenerator, ReplyRequest
from .wb import WBClient, WBError

log = logging.getLogger(__name__)

# В режиме auto сами уходят только отзывы с такой оценкой и выше.
# Негатив и вопросы всегда идут на подтверждение человеку.
AUTO_MIN_RATING = 4

Notify = Callable[[Shop, Item], Awaitable[None]]
NotifyExpired = Callable[[Shop], Awaitable[None]]
WBFactory = Callable[[str], WBClient]


@dataclass
class PollResult:
    new: int = 0
    auto_sent: int = 0
    pending: int = 0
    errors: list[str] = field(default_factory=list)


class NoAccess(Exception):
    """Подписка или пробный период закончились."""


class ReplyService:
    def __init__(
        self,
        db: Database,
        generator: ReplyGenerator,
        notify: Notify,
        wb_factory: WBFactory = WBClient,
        notify_expired: NotifyExpired | None = None,
    ) -> None:
        self.db = db
        self.generator = generator
        self.notify = notify
        self.wb_factory = wb_factory
        self.notify_expired = notify_expired

    @staticmethod
    def is_auto_sendable(shop: Shop, item: Item) -> bool:
        return (
            shop.mode == "auto"
            and item.kind == "feedback"
            and item.rating is not None
            and item.rating >= AUTO_MIN_RATING
        )

    async def _draft(self, shop: Shop, item: Item) -> str:
        return await self.generator.generate(
            ReplyRequest(
                kind=item.kind,
                product_name=item.product_name,
                rating=item.rating,
                customer_name=item.customer_name,
                customer_text=item.customer_text,
                tone=shop.tone,
                signature=shop.signature,
            )
        )

    async def poll_shop(self, shop: Shop) -> PollResult:
        result = PollResult()
        if not shop.has_access():
            raise NoAccess()
        if not shop.wb_token:
            result.errors.append("Не подключён токен WB")
            return result

        async with self.wb_factory(shop.wb_token) as wb:
            try:
                entries = await wb.unanswered_feedbacks() + await wb.unanswered_questions()
            except WBError as e:
                result.errors.append(str(e))
                return result

            for entry in entries:
                item = await self.db.add_item(
                    shop_id=shop.id,
                    kind=entry.kind,
                    wb_id=entry.wb_id,
                    product_name=entry.product_name,
                    rating=entry.rating,
                    customer_name=entry.customer_name,
                    customer_text=entry.text,
                )
                if item is None:  # уже видели
                    continue
                result.new += 1

                try:
                    draft = await self._draft(shop, item)
                except GenerationError as e:
                    await self.db.update_item(item.id, status="error", error=str(e))
                    result.errors.append(str(e))
                    await self.notify(shop, await self.db.get_item(item.id))
                    continue

                if self.is_auto_sendable(shop, item):
                    try:
                        await wb.answer(item.kind, item.wb_id, draft)
                        await self.db.update_item(item.id, draft=draft, status="sent")
                        result.auto_sent += 1
                        continue
                    except WBError as e:
                        await self.db.update_item(item.id, error=str(e))
                        result.errors.append(str(e))

                await self.db.update_item(item.id, draft=draft, status="pending")
                result.pending += 1
                await self.notify(shop, await self.db.get_item(item.id))

        return result

    async def poll_all(self) -> None:
        for shop in await self.db.list_active_shops():
            if not shop.has_access():
                # Без подписки не опрашиваем WB и не тратим запросы к модели.
                # Напоминаем один раз.
                if not shop.expiry_notified and self.notify_expired is not None:
                    await self.db.update_shop(shop.id, expiry_notified=1)
                    await self.notify_expired(shop)
                continue
            try:
                res = await self.poll_shop(shop)
                log.info("shop %s: %s", shop.id, res)
            except Exception:  # один сломанный магазин не должен валить остальных
                log.exception("poll failed for shop %s", shop.id)

    async def _load(self, item_id: int, chat_id: int) -> tuple[Shop, Item]:
        item = await self.db.get_item(item_id)
        shop = await self.db.get_shop_by_chat(chat_id)
        if item is None or shop is None or item.shop_id != shop.id:
            raise PermissionError("Это не ваш отзыв")
        return shop, item

    async def send(self, item_id: int, chat_id: int, text: str | None = None) -> Item:
        shop, item = await self._load(item_id, chat_id)
        if item.status == "sent":
            return item
        answer = (text or item.draft).strip()
        if not answer:
            raise ValueError("Пустой ответ")
        async with self.wb_factory(shop.wb_token) as wb:
            await wb.answer(item.kind, item.wb_id, answer)
        await self.db.update_item(item.id, draft=answer, status="sent", error="")
        return await self.db.get_item(item.id)

    async def regenerate(self, item_id: int, chat_id: int) -> Item:
        shop, item = await self._load(item_id, chat_id)
        if not shop.has_access():
            raise NoAccess()
        draft = await self._draft(shop, item)
        await self.db.update_item(item.id, draft=draft, status="pending", error="")
        return await self.db.get_item(item.id)

    async def skip(self, item_id: int, chat_id: int) -> Item:
        _, item = await self._load(item_id, chat_id)
        await self.db.update_item(item.id, status="skipped")
        return await self.db.get_item(item.id)
