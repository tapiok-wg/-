"""Telegram-интерфейс для селлера."""

from __future__ import annotations

import html
import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.filters.callback_data import CallbackData
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .db import Database, Item, Shop
from .llm import GenerationError
from .service import ReplyService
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
/status — настройки и статистика
"""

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


def build_router(db: Database, service: ReplyService) -> Router:
    router = Router()
    # chat_id -> item_id, для которого ждём свой текст ответа
    awaiting_edit: dict[int, int] = {}

    @router.message(Command("start", "help"))
    async def cmd_start(message: Message) -> None:
        await db.get_or_create_shop(message.chat.id)
        await message.answer(HELP)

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
        shop = await db.get_or_create_shop(message.chat.id)
        await db.update_shop(shop.id, wb_token=token)
        await message.answer("✅ Токен сохранён (сообщение с ним я удалил). Нажмите /check.")

    @router.message(Command("mode"))
    async def cmd_mode(message: Message, command: CommandObject) -> None:
        mode = (command.args or "").strip().lower()
        if mode not in ("auto", "manual"):
            await message.answer("Используйте /mode manual или /mode auto")
            return
        shop = await db.get_or_create_shop(message.chat.id)
        await db.update_shop(shop.id, mode=mode)
        text = (
            "Режим auto: отзывы на 4–5★ отвечаются сами, негатив и вопросы — на подтверждение."
            if mode == "auto"
            else "Режим manual: каждый ответ на подтверждение."
        )
        await message.answer(text)

    @router.message(Command("tone"))
    async def cmd_tone(message: Message, command: CommandObject) -> None:
        shop = await db.get_or_create_shop(message.chat.id)
        tone = (command.args or "").strip()[:500]
        await db.update_shop(shop.id, tone=tone)
        await message.answer("Тон сохранён." if tone else "Тон сброшен на стандартный.")

    @router.message(Command("signature"))
    async def cmd_signature(message: Message, command: CommandObject) -> None:
        shop = await db.get_or_create_shop(message.chat.id)
        sig = (command.args or "").strip()[:100]
        await db.update_shop(shop.id, signature=sig)
        await message.answer("Подпись сохранена." if sig else "Подпись убрана.")

    @router.message(Command("status"))
    async def cmd_status(message: Message) -> None:
        shop = await db.get_or_create_shop(message.chat.id)
        st = await db.stats(shop.id)
        await message.answer(
            f"Токен WB: {'подключён' if shop.wb_token else 'нет'}\n"
            f"Режим: {shop.mode}\n"
            f"Тон: {html.escape(shop.tone) or 'стандартный'}\n"
            f"Подпись: {html.escape(shop.signature) or 'нет'}\n\n"
            f"Отправлено: {st.get('sent', 0)}\n"
            f"Ждут решения: {st.get('pending', 0)}\n"
            f"Пропущено: {st.get('skipped', 0)}\n"
            f"Ошибки: {st.get('error', 0)}"
        )

    @router.message(Command("check"))
    async def cmd_check(message: Message) -> None:
        shop = await db.get_or_create_shop(message.chat.id)
        if not shop.wb_token:
            await message.answer("Сначала подключите токен: <code>/token ВАШ_ТОКЕН</code>")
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
        except (WBError, GenerationError, ValueError) as e:
            await query.answer(str(e)[:190], show_alert=True)
            return

        done = item.status in ("sent", "skipped")
        await query.message.edit_text(
            render_item(item), reply_markup=None if done else item_keyboard(item)
        )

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
