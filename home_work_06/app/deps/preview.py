from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from httpx import AsyncClient, MockTransport

from app.services.preview import demo_reply


async def preview_client() -> AsyncIterator[AsyncClient]:
    """При запуске приложения открывает общий клиент для запросов за текстом и подписью.

    FastAPI получает клиент через yield. При остановке приложения
    выполнение продолжится и выход из async with закроет клиент.
    """
    async with AsyncClient(
        base_url="https://support.test",
        # HTTPX передаст запрос в demo_reply вместо подключения к support.test.
        transport=MockTransport(demo_reply),
    ) as client:
        yield client


# Область lifespan позволяет всем запросам одного процесса использовать общий клиент.
ClientDep = Annotated[AsyncClient, Depends(preview_client, scope="lifespan")]
