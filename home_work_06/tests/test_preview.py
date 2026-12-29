import asyncio
from collections.abc import AsyncIterator

import pytest
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient, MockTransport, Request, Response

from app.deps.preview import preview_client
from app.main import app
from app.schemas.preview import PreviewIn
from app.services.preview import build_preview, demo_reply


@pytest.fixture
async def api() -> AsyncIterator[AsyncClient]:
    """Запускает приложение на время теста и предоставляет клиент для запросов к API."""
    # Сам ASGITransport не запускает зависимости приложения со сроком жизни lifespan.
    async with LifespanManager(app) as manager:
        async with AsyncClient(
            transport=ASGITransport(app=manager.app), base_url="http://test"
        ) as client:
            yield client


@pytest.mark.parametrize(
    ("options", "signature"),
    [({}, "Поддержка"), ({"channel": "email"}, "С уважением, служба поддержки")],
)
async def test_preview(
    api: AsyncClient, options: dict[str, str], signature: str
) -> None:
    """Сверяет подпись с каналом и проверяет точный набор публичных полей."""
    response = await api.post("/v1/preview", json={"draft_id": 42, **options})
    assert response.status_code == 200
    assert response.json() == {
        "draft_id": 42,
        "text": "Нажмите «Забыли пароль?» на странице входа.",
        "signature": signature,
    }


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ({}, "draft_id"),
        ({"draft_id": "42"}, "draft_id"),
        # В Python bool является подклассом int. Строгая проверка исключает True как номер.
        ({"draft_id": True}, "draft_id"),
        ({"draft_id": 0}, "draft_id"),
        ({"draft_id": 42, "channel": "sms"}, "channel"),
        ({"draft_id": 42, "chanell": "email"}, "chanell"),
    ],
)
async def test_invalid_body(
    api: AsyncClient, data: dict[str, object], field: str
) -> None:
    """Проверяет, что при ошибке 422 кабинет получит имя неверного поля в теле запроса."""
    response = await api.post("/v1/preview", json=data)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]


async def test_missing_draft(api: AsyncClient) -> None:
    """Проверяет, что допустимый номер без записи даёт 404 после проверки входных данных."""
    response = await api.post("/v1/preview", json={"draft_id": 99})
    assert response.status_code == 404
    assert response.json() == {"detail": "Черновик не найден"}


async def test_schema(api: AsyncClient) -> None:
    """Проверяет обязательные поля, канал по умолчанию и описанные в OpenAPI ответы."""
    schema = (await api.get("/openapi.json")).json()
    models = schema["components"]["schemas"]
    assert models["PreviewIn"]["required"] == ["draft_id"]
    assert models["PreviewIn"]["properties"]["channel"]["default"] == "chat"
    assert "internal_channel" not in models["PreviewOut"]["properties"]
    assert {"200", "404", "422"} <= schema["paths"]["/v1/preview"]["post"][
        "responses"
    ].keys()


async def test_overlap() -> None:
    # Оба запроса должны начаться до завершения любого из них.
    """Проверяет одновременное ожидание двух ответов без сравнения времени на часах."""
    started = asyncio.Barrier(2)

    async def reply(request: Request) -> Response:
        """Задерживает первый запрос, пока второй не дойдёт до барьера."""
        await started.wait()
        return await demo_reply(request)

    async with AsyncClient(
        base_url="https://support.test", transport=MockTransport(reply)
    ) as client:
        # При последовательном запуске первый запрос не дождётся второго. Тайм-аут прервёт тест.
        async with asyncio.timeout(3):
            result = await build_preview(PreviewIn(draft_id=42), client)
    assert result is not None
    assert result["internal_channel"] == "chat"
    assert result["signature"] == "Поддержка"


async def test_shared_client(monkeypatch: pytest.MonkeyPatch) -> None:
    """Проверяет, что два предпросмотра используют один клиент до остановки приложения."""
    clients = []

    async def tracked_client() -> AsyncIterator[AsyncClient]:
        """Запоминает каждый созданный клиент для проверки его состояния после остановки."""
        async for client in preview_client():
            clients.append(client)
            yield client

    # Подменяем зависимость до запуска, пока FastAPI ещё не создал общий клиент.
    monkeypatch.setitem(app.dependency_overrides, preview_client, tracked_client)
    # Сам ASGITransport не запускает зависимости приложения со сроком жизни lifespan.
    async with LifespanManager(app) as manager:
        assert len(clients) == 1 and not clients[0].is_closed
        async with AsyncClient(
            transport=ASGITransport(app=manager.app), base_url="http://test"
        ) as api:
            for _ in range(2):
                response = await api.post("/v1/preview", json={"draft_id": 42})
                assert response.status_code == 200
        assert len(clients) == 1 and not clients[0].is_closed
    assert clients[0].is_closed
