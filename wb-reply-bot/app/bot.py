"""Telegram-интерфейс для селлера."""

from __future__ import annotations

import html
import logging
from datetime import datetime, timezone

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)

from . import billing
from .config import Settings
from .db import Database, Item, Shop
from .llm import GenerationError
from .service import NoAccess, ReplyService
from .wb import WBAuthError, WBClient, WBError

log = logging.getLogger(__name__)

HELP = """\
<b>Ассистент ответов на отзывы Wildberries</b>

Я забираю новые отзывы и вопросы покупателей, пишу ответ, а вы отправляете его одной кнопкой.

<b>Как начать</b>
1. В кабинете WB: Настройки → Доступ к API → создать токен с категорией «Вопросы и отзывы».
2. Пришлите его сюда: <code>/token ВАШ_ТОКЕН</code>
3. Нажмите /check, чтобы забрать отзывы прямо сейчас.

<b>Команды</b>
/check — проверить новые отзывы и вопросы
/mode manual — все ответы на подтверждение (по умолчанию)
/mode auto — отзывы на 4–5★ отвечаются сами, остальное на подтверждение
/tone текст — тон и правила магазина (например: «на ты, коротко, без эмодзи»)
/signature текст — подпись в конце ответа
/status — настройки, подписка и статистика
/subscribe — оформить подписку
/paysupport — вопросы по оплате
/terms — условия
"""

NO_ACCESS = "Пробный период или подписка закончились. Оформите подписку: /subscribe"

KIND_LABEL = {"feedback": "Отзыв", "question": "Вопрос"}


class ItemAction(CallbackData, prefix="it"):
    action: str  # send | regen | edit | skip
    item_id: int


def item_keyboard(item: Item) -> InlineKeyboardMarkup:
    def btn(text: str, action: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=text, callback_data=ItemAction(action=action, item_id=item.id).pack()
        )

    rows = []
    if item.draft:
        rows.append([btn("✅ Отправить", "send")])
    rows.append([btn("🔄 Другой вариант", "regen"), btn("✏️ Свой текст", "edit")])
    rows.append([btn("⏭ Пропустить", "skip")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def render_item(item: Item) -> str:
    e = html.escape
    head = KIND_LABEL.get(item.kind, item.kind)
    if item.rating:
        head += " " + "★" * item.rating + "☆" * (5 - item.rating)
    parts = [f"<b>{head}</b>"]
    if item.product_name:
        parts.append(f"Товар: {e(item.product_name)}")
    if item.customer_name:
        parts.append(f"Покупатель: {e(item.customer_name)}")
    parts.append(f"\n<blockquote>{e(item.customer_text or 'без текста')}</blockquote>")
    if item.draft:
        parts.append(f"\n<b>Черновик ответа:</b>\n{e(item.draft)}")
    if item.error:
        parts.append(f"\n⚠️ {e(item.error)}")
    status = {
        "sent": "\n\n✅ <b>Отправлено</b>",
        "skipped": "\n\n⏭ Пропущено",
    }.get(item.status, "")
    return "\n".join(parts) + status


def fmt_date(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%d.%m.%Y")


def access_line(shop: Shop) -> str:
    if shop.has_access():
        return f"активен до {fmt_date(shop.access_until)} (UTC)"
    return "не активен — /subscribe"


def build_router(db: Database, service: ReplyService, settings: Settings) -> Router:
    router = Router()
    # chat_id -> item_id, для которого ждём свой текст ответа
    awaiting_edit: dict[int, int] = {}
    price = settings.subscription_price_stars

    async def get_shop(chat_id: int) -> Shop:
        return await db.get_or_create_shop(chat_id, trial_days=settings.trial_days)

    @router.message(Command("start", "help"))
    async def cmd_start(message: Message) -> None:
        await get_shop(message.chat.id)
        shop = await get_shop(message.chat.id)
        await message.answer(HELP + f"\nДоступ: {access_line(shop)}")

    @router.message(Command("token"))
    async def cmd_token(message: Message, command: CommandObject) -> None:
        token = (command.args or "").strip()
        # Токен — секрет: удаляем сообщение из истории чата.
        try:
            await message.delete()
        except Exception:
            pass
        if not token:
            await message.answer("Пришлите так: <code>/token ВАШ_ТОКЕН</code>")
            return
        try:
            async with WBClient(token) as wb:
                await wb.unanswered_feedbacks(take=1)
        except WBAuthError as e:
            await message.answer(f"❌ {html.escape(str(e))}")
            return
        except WBError as e:
            await message.answer(f"❌ Не удалось проверить токен: {html.escape(str(e))}")
            return
        shop = await get_shop(message.chat.id)
        await db.update_shop(shop.id, wb_token=token)
        await message.answer("✅ Токен сохранён (сообщение с ним я удалил). Нажмите /check.")

    @router.message(Command("mode"))
    async def cmd_mode(message: Message, command: CommandObject) -> None:
        mode = (command.args or "").strip().lower()
        if mode not in ("auto", "manual"):
            await message.answer("Используйте /mode manual или /mode auto")
            return
        shop = await get_shop(message.chat.id)
        await db.update_shop(shop.id, mode=mode)
        text = (
            "Режим auto: отзывы на 4–5★ отвечаются сами, негатив и вопросы — на подтверждение."
            if mode == "auto"
            else "Режим manual: каждый ответ на подтверждение."
        )
        await message.answer(text)

    @router.message(Command("tone"))
    async def cmd_tone(message: Message, command: CommandObject) -> None:
        shop = await get_shop(message.chat.id)
        tone = (command.args or "").strip()[:500]
        await db.update_shop(shop.id, tone=tone)
        await message.answer("Тон сохранён." if tone else "Тон сброшен на стандартный.")

    @router.message(Command("signature"))
    async def cmd_signature(message: Message, command: CommandObject) -> None:
        shop = await get_shop(message.chat.id)
        sig = (command.args or "").strip()[:100]
        await db.update_shop(shop.id, signature=sig)
        await message.answer("Подпись сохранена." if sig else "Подпись убрана.")

    @router.message(Command("status"))
    async def cmd_status(message: Message) -> None:
        shop = await get_shop(message.chat.id)
        st = await db.stats(shop.id)
        await message.answer(
            f"Токен WB: {'подключён' if shop.wb_token else 'нет'}\n"
            f"Режим: {shop.mode}\n"
            f"Тон: {html.escape(shop.tone) or 'стандартный'}\n"
            f"Подпись: {html.escape(shop.signature) or 'нет'}\n"
            f"Доступ: {access_line(shop)}\n\n"
            f"Отправлено: {st.get('sent', 0)}\n"
            f"Ждут решения: {st.get('pending', 0)}\n"
            f"Пропущено: {st.get('skipped', 0)}\n"
            f"Ошибки: {st.get('error', 0)}"
        )

    @router.message(Command("check"))
    async def cmd_check(message: Message) -> None:
        shop = await get_shop(message.chat.id)
        if not shop.wb_token:
            await message.answer("Сначала подключите токен: <code>/token ВАШ_ТОКЕН</code>")
            return
        if not shop.has_access():
            await message.answer(NO_ACCESS)
            return
        await message.answer("Проверяю…")
        res = await service.poll_shop(shop)
        lines = [
            f"Новых: {res.new}",
            f"Отправлено автоматически: {res.auto_sent}",
            f"Ждут вашего решения: {res.pending}",
        ]
        if res.errors:
            lines.append("Ошибки: " + html.escape("; ".join(sorted(set(res.errors)))))
        await message.answer("\n".join(lines))

    @router.callback_query(ItemAction.filter())
    async def on_action(query: CallbackQuery, callback_data: ItemAction) -> None:
        chat_id = query.message.chat.id
        item_id = callback_data.item_id
        try:
            if callback_data.action == "send":
                item = await service.send(item_id, chat_id)
                await query.answer("Отправлено")
            elif callback_data.action == "regen":
                await query.answer("Пишу новый вариант…")
                item = await service.regenerate(item_id, chat_id)
            elif callback_data.action == "skip":
                item = await service.skip(item_id, chat_id)
                await query.answer("Пропущено")
            elif callback_data.action == "edit":
                awaiting_edit[chat_id] = item_id
                await query.answer()
                await query.message.answer("Пришлите текст ответа одним сообщением.")
                return
            else:
                await query.answer()
                return
        except PermissionError:
            await query.answer("Нет доступа", show_alert=True)
            return
        except NoAccess:
            await query.answer(NO_ACCESS, show_alert=True)
            return
        except (WBError, GenerationError, ValueError) as e:
            await query.answer(str(e)[:190], show_alert=True)
            return

        done = item.status in ("sent", "skipped")
        await query.message.edit_text(
            render_item(item), reply_markup=None if done else item_keyboard(item)
        )

    # --- подписка ------------------------------------------------------------

    @router.message(Command("subscribe"))
    async def cmd_subscribe(message: Message, bot: Bot) -> None:
        if message.chat.type != "private":
            await message.answer("Оформить подписку можно только в личном чате с ботом.")
            return
        shop = await get_shop(message.chat.id)
        link = await bot.create_invoice_link(
            title="Подписка на 30 дней",
            description=(
                "Ответы на отзывы и вопросы Wildberries с помощью ИИ. "
                "Продлевается автоматически каждые 30 дней, отменить можно в любой момент."
            ),
            payload=billing.invoice_payload(shop),
            currency=billing.CURRENCY,
            prices=[LabeledPrice(label="30 дней", amount=price)],
            subscription_period=billing.PERIOD_SECONDS,
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text=f"Оплатить {price} ⭐", url=link)]]
        )
        await message.answer(
            f"Подписка: <b>{price} ⭐ за 30 дней</b>, автопродление.\n"
            f"Сейчас доступ: {access_line(shop)}.\n"
            "Оплаченные дни добавятся к текущему сроку.\n\n"
            "Отменить автопродление: Настройки Telegram → Мои звёзды → подписка.",
            reply_markup=kb,
        )

    @router.pre_checkout_query()
    async def on_pre_checkout(query: PreCheckoutQuery) -> None:
        shop = await db.get_shop_by_chat(query.from_user.id)
        error = billing.checkout_error(
            shop, query.invoice_payload, query.currency, query.total_amount, price
        )
        if error:
            await query.answer(ok=False, error_message=error)
        else:
            await query.answer(ok=True)

    @router.message(F.successful_payment)
    async def on_payment(message: Message) -> None:
        sp = message.successful_payment
        shop = await get_shop(message.chat.id)
        res = await billing.apply_payment(
            db,
            shop,
            charge_id=sp.telegram_payment_charge_id,
            amount=sp.total_amount,
            currency=sp.currency,
            is_recurring=bool(sp.is_recurring),
            subscription_expiration_date=sp.subscription_expiration_date,
        )
        if not res.new:
            return
        log.info("payment shop=%s amount=%s charge=%s", shop.id, sp.total_amount,
                 sp.telegram_payment_charge_id)
        renewal = sp.is_recurring and not sp.is_first_recurring
        head = "Подписка продлена" if renewal else "Спасибо за оплату"
        await message.answer(f"✅ {head}! Доступ до {fmt_date(res.access_until)} (UTC).")

    @router.message(Command("paysupport"))
    async def cmd_paysupport(message: Message) -> None:
        contact = html.escape(settings.support_contact) or "ответьте на это сообщение"
        await message.answer(
            "<b>Вопросы по оплате</b>\n"
            f"Напишите нам: {contact}. Укажите дату платежа и опишите проблему.\n\n"
            "Если сервис не работал по нашей вине, вернём звёзды за текущий период.\n"
            "Отменить автопродление: Настройки Telegram → Мои звёзды → подписка."
        )

    @router.message(Command("terms"))
    async def cmd_terms(message: Message) -> None:
        await message.answer(
            "<b>Условия</b>\n"
            f"1. Новый магазин получает {settings.trial_days} дней бесплатно.\n"
            f"2. Подписка стоит {price} ⭐ за 30 дней и продлевается автоматически, "
            "пока вы её не отмените.\n"
            "3. Ответы пишет ИИ. Вы отвечаете за то, что публикуется от имени магазина; "
            "в режиме manual каждый ответ проходит через вас.\n"
            "4. Токен WB хранится в зашифрованном виде и используется только для работы "
            "с отзывами и вопросами. Его можно отозвать в кабинете WB в любой момент.\n"
            "5. Мы не связаны с Wildberries.\n"
            "Вопросы по оплате: /paysupport"
        )

    # --- админ ---------------------------------------------------------------

    def is_admin(message: Message) -> bool:
        return message.from_user is not None and message.from_user.id in settings.admin_ids

    @router.message(Command("grant"))
    async def cmd_grant(message: Message, command: CommandObject) -> None:
        if not is_admin(message):
            return
        try:
            chat_id_s, days_s = (command.args or "").split()
            chat_id, days = int(chat_id_s), int(days_s)
        except ValueError:
            await message.answer("Формат: /grant CHAT_ID ДНЕЙ")
            return
        shop = await db.get_shop_by_chat(chat_id)
        if shop is None:
            await message.answer("Такого магазина нет: пусть сначала нажмёт /start.")
            return
        until = await billing.grant_days(db, shop, days)
        await message.answer(f"Магазин {chat_id}: доступ до {fmt_date(until)}.")

    @router.message(Command("refund"))
    async def cmd_refund(message: Message, command: CommandObject, bot: Bot) -> None:
        if not is_admin(message):
            return
        charge_id = (command.args or "").strip()
        payment = await db.get_payment(charge_id) if charge_id else None
        if payment is None:
            await message.answer("Формат: /refund CHARGE_ID (платёж должен быть в базе)")
            return
        if payment.refunded:
            await message.answer("По этому платежу уже был возврат.")
            return
        shop = await db.get_shop(payment.shop_id)
        try:
            await bot.refund_star_payment(user_id=shop.chat_id, telegram_payment_charge_id=charge_id)
        except Exception as e:
            await message.answer(f"Telegram отказал в возврате: {html.escape(str(e))}")
            return
        await billing.revoke_after_refund(db, shop, charge_id)
        await message.answer(f"Вернул {payment.amount} ⭐ магазину {shop.chat_id}, доступ закрыт.")

    @router.message(F.text & ~F.text.startswith("/"))
    async def on_text(message: Message) -> None:
        item_id = awaiting_edit.pop(message.chat.id, None)
        if item_id is None:
            await message.answer("Не понял. Список команд: /help")
            return
        try:
            item = await service.send(item_id, message.chat.id, text=message.text)
        except PermissionError:
            await message.answer("Нет доступа к этому отзыву.")
            return
        except (WBError, ValueError) as e:
            await message.answer(f"❌ {html.escape(str(e))}")
            return
        await message.answer(render_item(item))

    return router


def make_notifier(bot: Bot):
    async def notify(shop: Shop, item: Item) -> None:
        try:
            await bot.send_message(shop.chat_id, render_item(item), reply_markup=item_keyboard(item))
        except Exception:
            log.exception("notify failed for chat %s", shop.chat_id)

    return notify


def make_expired_notifier(bot: Bot):
    async def notify_expired(shop: Shop) -> None:
        try:
            await bot.send_message(
                shop.chat_id,
                "⏸ Доступ закончился, я перестал проверять отзывы. "
                "Продлить подписку: /subscribe",
            )
        except Exception:
            log.exception("expiry notify failed for chat %s", shop.chat_id)

    return notify_expired
