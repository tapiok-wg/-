"""Хранилище на SQLite: магазины и отзывы/вопросы с черновиками ответов."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import aiosqlite
from cryptography.fernet import Fernet

SCHEMA = """
CREATE TABLE IF NOT EXISTS shops (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL UNIQUE,
    wb_token    TEXT,              -- зашифрован Fernet
    mode        TEXT NOT NULL DEFAULT 'manual',   -- manual | auto
    tone        TEXT NOT NULL DEFAULT '',
    signature   TEXT NOT NULL DEFAULT '',
    access_until    INTEGER NOT NULL DEFAULT 0,   -- unix time, до когда оплачен/триал
    expiry_notified INTEGER NOT NULL DEFAULT 0,   -- уже напомнили, что доступ кончился
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS payments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    shop_id      INTEGER NOT NULL REFERENCES shops(id),
    charge_id    TEXT NOT NULL UNIQUE,   -- telegram_payment_charge_id
    amount       INTEGER NOT NULL,
    currency     TEXT NOT NULL,
    is_recurring INTEGER NOT NULL DEFAULT 0,
    paid_until   INTEGER NOT NULL,
    refunded     INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    shop_id       INTEGER NOT NULL REFERENCES shops(id),
    kind          TEXT NOT NULL,          -- feedback | question
    wb_id         TEXT NOT NULL,
    product_name  TEXT NOT NULL DEFAULT '',
    rating        INTEGER,                -- только у отзывов
    customer_name TEXT NOT NULL DEFAULT '',
    customer_text TEXT NOT NULL DEFAULT '',
    draft         TEXT NOT NULL DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'new',  -- new | pending | sent | skipped | error
    error         TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (shop_id, kind, wb_id)
);
"""


@dataclass
class Shop:
    id: int
    chat_id: int
    wb_token: str | None
    mode: str
    tone: str
    signature: str
    access_until: int = 0
    expiry_notified: int = 0

    def has_access(self, now: float | None = None) -> bool:
        return self.access_until > (time.time() if now is None else now)


@dataclass
class Payment:
    id: int
    shop_id: int
    charge_id: str
    amount: int
    currency: str
    paid_until: int
    refunded: int


@dataclass
class Item:
    id: int
    shop_id: int
    kind: str
    wb_id: str
    product_name: str
    rating: int | None
    customer_name: str
    customer_text: str
    draft: str
    status: str
    error: str


class Database:
    def __init__(self, path: str, encryption_key: str) -> None:
        self._path = path
        self._fernet = Fernet(encryption_key.encode())
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self._path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.executescript(SCHEMA)
        await self._migrate()
        await self._conn.commit()

    async def _migrate(self) -> None:
        """Добавляет колонки, которых не было в базе первой версии MVP."""
        async with self.conn.execute("PRAGMA table_info(shops)") as cur:
            cols = {row["name"] for row in await cur.fetchall()}
        for name in ("access_until", "expiry_notified"):
            if name not in cols:
                await self.conn.execute(
                    f"ALTER TABLE shops ADD COLUMN {name} INTEGER NOT NULL DEFAULT 0"
                )

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected")
        return self._conn

    # --- shops ---------------------------------------------------------------

    def _row_to_shop(self, row: aiosqlite.Row) -> Shop:
        token = row["wb_token"]
        return Shop(
            id=row["id"],
            chat_id=row["chat_id"],
            wb_token=self._fernet.decrypt(token.encode()).decode() if token else None,
            mode=row["mode"],
            tone=row["tone"],
            signature=row["signature"],
            access_until=row["access_until"],
            expiry_notified=row["expiry_notified"],
        )

    async def get_or_create_shop(self, chat_id: int, trial_days: int = 0) -> Shop:
        """Новый магазин сразу получает пробный период trial_days."""
        trial_until = int(time.time()) + trial_days * 86400
        await self.conn.execute(
            "INSERT OR IGNORE INTO shops (chat_id, access_until) VALUES (?, ?)",
            (chat_id, trial_until),
        )
        await self.conn.commit()
        shop = await self.get_shop_by_chat(chat_id)
        assert shop is not None
        return shop

    async def get_shop_by_chat(self, chat_id: int) -> Shop | None:
        async with self.conn.execute(
            "SELECT * FROM shops WHERE chat_id = ?", (chat_id,)
        ) as cur:
            row = await cur.fetchone()
        return self._row_to_shop(row) if row else None

    async def get_shop(self, shop_id: int) -> Shop | None:
        async with self.conn.execute("SELECT * FROM shops WHERE id = ?", (shop_id,)) as cur:
            row = await cur.fetchone()
        return self._row_to_shop(row) if row else None

    async def list_active_shops(self) -> list[Shop]:
        async with self.conn.execute(
            "SELECT * FROM shops WHERE wb_token IS NOT NULL"
        ) as cur:
            rows = await cur.fetchall()
        return [self._row_to_shop(r) for r in rows]

    async def update_shop(self, shop_id: int, **fields: str | int | None) -> None:
        allowed = {"wb_token", "mode", "tone", "signature", "access_until", "expiry_notified"}
        if not fields or not set(fields) <= allowed:
            raise ValueError(f"Bad fields: {fields}")
        if "wb_token" in fields and fields["wb_token"] is not None:
            fields["wb_token"] = self._fernet.encrypt(fields["wb_token"].encode()).decode()
        sets = ", ".join(f"{k} = ?" for k in fields)
        await self.conn.execute(
            f"UPDATE shops SET {sets} WHERE id = ?", (*fields.values(), shop_id)
        )
        await self.conn.commit()

    # --- payments ------------------------------------------------------------

    async def record_payment(
        self,
        shop_id: int,
        charge_id: str,
        amount: int,
        currency: str,
        is_recurring: bool,
        paid_until: int,
    ) -> bool:
        """Сохраняет платёж. False, если такой charge_id уже был (повтор апдейта)."""
        cur = await self.conn.execute(
            """INSERT OR IGNORE INTO payments
               (shop_id, charge_id, amount, currency, is_recurring, paid_until)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (shop_id, charge_id, amount, currency, int(is_recurring), paid_until),
        )
        await self.conn.commit()
        return cur.rowcount > 0

    async def get_payment(self, charge_id: str) -> Payment | None:
        async with self.conn.execute(
            "SELECT * FROM payments WHERE charge_id = ?", (charge_id,)
        ) as cur:
            row = await cur.fetchone()
        if row is None:
            return None
        return Payment(**{k: row[k] for k in Payment.__dataclass_fields__})

    async def last_payment(self, shop_id: int) -> Payment | None:
        async with self.conn.execute(
            "SELECT * FROM payments WHERE shop_id = ? AND refunded = 0 ORDER BY id DESC LIMIT 1",
            (shop_id,),
        ) as cur:
            row = await cur.fetchone()
        if row is None:
            return None
        return Payment(**{k: row[k] for k in Payment.__dataclass_fields__})

    async def mark_refunded(self, charge_id: str) -> None:
        await self.conn.execute(
            "UPDATE payments SET refunded = 1 WHERE charge_id = ?", (charge_id,)
        )
        await self.conn.commit()

    # --- items ---------------------------------------------------------------

    async def add_item(
        self,
        shop_id: int,
        kind: str,
        wb_id: str,
        product_name: str,
        rating: int | None,
        customer_name: str,
        customer_text: str,
    ) -> Item | None:
        """Добавляет новый отзыв/вопрос. Возвращает None, если он уже был."""
        cur = await self.conn.execute(
            """INSERT OR IGNORE INTO items
               (shop_id, kind, wb_id, product_name, rating, customer_name, customer_text)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (shop_id, kind, wb_id, product_name, rating, customer_name, customer_text),
        )
        await self.conn.commit()
        if cur.rowcount == 0:
            return None
        return await self.get_item(cur.lastrowid)

    async def get_item(self, item_id: int) -> Item | None:
        async with self.conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)) as cur:
            row = await cur.fetchone()
        if row is None:
            return None
        return Item(**{k: row[k] for k in Item.__dataclass_fields__})

    async def update_item(self, item_id: int, **fields: str) -> None:
        allowed = {"draft", "status", "error"}
        if not fields or not set(fields) <= allowed:
            raise ValueError(f"Bad fields: {fields}")
        sets = ", ".join(f"{k} = ?" for k in fields)
        await self.conn.execute(
            f"UPDATE items SET {sets} WHERE id = ?", (*fields.values(), item_id)
        )
        await self.conn.commit()

    async def stats(self, shop_id: int) -> dict[str, int]:
        async with self.conn.execute(
            "SELECT status, COUNT(*) AS n FROM items WHERE shop_id = ? GROUP BY status",
            (shop_id,),
        ) as cur:
            rows = await cur.fetchall()
        return {r["status"]: r["n"] for r in rows}
