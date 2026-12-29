"""Сравнение двух способов ожидания на одной паре учебных запросов."""

import asyncio
from time import perf_counter

from app.deps.preview import preview_client
from app.schemas.preview import PreviewIn
from app.services.preview import build_preview


async def compare() -> None:
    """Сравнивает два способа получить один и тот же ответ и выводит время в миллисекундах."""
    # Вне FastAPI получаем клиент из той же функции и используем его в обоих замерах.
    async for client in preview_client():
        start = perf_counter()
        draft = await client.get("/drafts/42")
        # Второй запрос начнётся только после получения текста.
        sign = await client.get("/signatures/chat")
        sequential = perf_counter() - start

        start = perf_counter()
        result = await build_preview(PreviewIn(draft_id=42), client)
        concurrent = perf_counter() - start
        # Сравнение времени имеет смысл, только если оба варианта дали одинаковый ответ.
        assert result and result["text"] == draft.json()["text"]
        assert result["signature"] == sign.json()["signature"]
        print(f"Последовательно: {sequential * 1000:.0f} мс")
        print(f"Через gather: {concurrent * 1000:.0f} мс")


if __name__ == "__main__":
    asyncio.run(compare())
