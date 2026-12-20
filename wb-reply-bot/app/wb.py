"""Клиент API отзывов и вопросов Wildberries.

Документация: https://dev.wildberries.ru/openapi/user-communication
Токен селлер создаёт в личном кабинете: Настройки -> Доступ к API,
категория «Вопросы и отзывы».
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

BASE_URL = "https://feedbacks-api.wildberries.ru"


class WBError(Exception):
    pass


class WBAuthError(WBError):
    pass


@dataclass
class WBEntry:
    kind: str  # feedback | question
    wb_id: str
    product_name: str
    rating: int | None
    customer_name: str
    text: str


def _product_name(details: dict[str, Any] | None) -> str:
    details = details or {}
    parts = [details.get("brandName"), details.get("productName")]
    return " ".join(p for p in parts if p).strip()


def _feedback_text(fb: dict[str, Any]) -> str:
    parts = []
    if fb.get("text"):
        parts.append(fb["text"].strip())
    if fb.get("pros"):
        parts.append("Достоинства: " + fb["pros"].strip())
    if fb.get("cons"):
        parts.append("Недостатки: " + fb["cons"].strip())
    return "\n".join(parts)


class WBClient:
    def __init__(
        self,
        token: str,
        *,
        base_url: str = BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": token},
            timeout=30,
            transport=transport,
        )

    async def __aenter__(self) -> "WBClient":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._client.aclose()

    async def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            resp = await self._client.request(method, url, **kwargs)
        except httpx.HTTPError as e:
            raise WBError(f"Сеть: {e}") from e
        if resp.status_code in (401, 403):
            raise WBAuthError("Токен WB недействителен или без доступа к «Вопросам и отзывам»")
        if resp.status_code >= 400:
            raise WBError(f"WB API {resp.status_code}: {resp.text[:300]}")
        return resp

    async def unanswered_feedbacks(self, take: int = 100) -> list[WBEntry]:
        resp = await self._request(
            "GET",
            "/api/v1/feedbacks",
            params={"isAnswered": "false", "take": take, "skip": 0, "order": "dateAsc"},
        )
        items = (resp.json().get("data") or {}).get("feedbacks") or []
        return [
            WBEntry(
                kind="feedback",
                wb_id=str(fb["id"]),
                product_name=_product_name(fb.get("productDetails")),
                rating=fb.get("productValuation"),
                customer_name=(fb.get("userName") or "").strip(),
                text=_feedback_text(fb),
            )
            for fb in items
        ]

    async def unanswered_questions(self, take: int = 100) -> list[WBEntry]:
        resp = await self._request(
            "GET",
            "/api/v1/questions",
            params={"isAnswered": "false", "take": take, "skip": 0, "order": "dateAsc"},
        )
        items = (resp.json().get("data") or {}).get("questions") or []
        return [
            WBEntry(
                kind="question",
                wb_id=str(q["id"]),
                product_name=_product_name(q.get("productDetails")),
                rating=None,
                customer_name="",
                text=(q.get("text") or "").strip(),
            )
            for q in items
        ]

    async def answer_feedback(self, wb_id: str, text: str) -> None:
        await self._request("POST", "/api/v1/feedbacks/answer", json={"id": wb_id, "text": text})

    async def answer_question(self, wb_id: str, text: str) -> None:
        await self._request(
            "PATCH",
            "/api/v1/questions",
            json={"id": wb_id, "answer": {"text": text}, "state": "wbRu"},
        )

    async def answer(self, kind: str, wb_id: str, text: str) -> None:
        if kind == "feedback":
            await self.answer_feedback(wb_id, text)
        elif kind == "question":
            await self.answer_question(wb_id, text)
        else:
            raise ValueError(kind)
