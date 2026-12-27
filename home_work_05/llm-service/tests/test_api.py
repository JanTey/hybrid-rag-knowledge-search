from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.data import MODELS
from app.main import app

CHAT_ID = "11111111-1111-4111-8111-111111111111"
MISSING_ID = "11111111-1111-4111-8111-111111111112"


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Отправляет запросы прямо в приложение без запуска сетевого сервера."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as api:
        yield api


async def test_health(client: AsyncClient) -> None:
    """Проверка доступности возвращает ожидаемый статус и тело."""
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_models(client: AsyncClient) -> None:
    """Каталог моделей возвращает список из двух объектов с нужными полями."""
    response = await client.get("/models")
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, list)
    assert len(payload) == 2
    assert payload == MODELS
    required_keys = {"id", "provider", "input_per_1m", "output_per_1m", "context_window"}
    assert all(required_keys.issubset(item.keys()) for item in payload)


async def test_chat(client: AsyncClient) -> None:
    """Карточка содержит пять полей и сохраняет идентификатор между запросами."""
    for _ in range(2):
        response = await client.get(f"/chats/{CHAT_ID}")
        assert response.status_code == 200
        assert response.json() == {
            "id": CHAT_ID,
            "owner_external_id": "user-1",
            "interface": "telegram",
            "system_prompt": None,
            "created_at": "2026-01-15T10:00:00Z",
        }


async def test_missing_chat(client: AsyncClient) -> None:
    """Отсутствующий чат даёт 404 для карточки и пустой список для истории."""
    response = await client.get(f"/chats/{MISSING_ID}")
    assert response.status_code == 404
    assert response.json() == {"detail": "chat not found"}
    history = await client.get(f"/chats/{MISSING_ID}/messages")
    assert history.status_code == 200
    assert history.json() == []


async def test_history(client: AsyncClient) -> None:
    """Запрос последней реплики не обрезает историю для следующего клиента."""
    path = f"/chats/{CHAT_ID}/messages"
    latest = await client.get(path, params={"limit": 1})
    full = await client.get(path)
    assert latest.status_code == full.status_code == 200
    messages = full.json()
    assert [item["role"] for item in messages] == ["user", "assistant"]
    assert all(item["chat_id"] == CHAT_ID for item in messages)
    assert latest.json() == messages[-1:]
    assert latest.json()[0]["content"] == "Нажмите «Забыли пароль?» на странице входа."
    assert (await client.get(path, params={"limit": 500})).json() == messages


@pytest.mark.parametrize(
    "path, location",
    [
        ("/chats/abc", ["path", "chat_id"]),
        (f"/chats/{CHAT_ID}/messages?limit=abc", ["query", "limit"]),
        (f"/chats/{CHAT_ID}/messages?limit=0", ["query", "limit"]),
        (f"/chats/{CHAT_ID}/messages?limit=501", ["query", "limit"]),
        (f"/chats/{MISSING_ID}/messages?limit=0", ["query", "limit"]),
    ],
)
async def test_invalid_parameters(
    client: AsyncClient, path: str, location: list[str]
) -> None:
    """Ошибка 422 указывает, какой параметр пути или строки запроса исправить."""
    response = await client.get(path)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == location


async def test_routing(client: AsyncClient) -> None:
    """Различаем неизвестный путь и неподдерживаемый метод."""
    assert (await client.get("/other")).status_code == 404
    assert (await client.post(f"/chats/{CHAT_ID}")).status_code == 405


async def test_docs(client: AsyncClient) -> None:
    """В документации видны формат идентификатора и границы размера истории."""
    assert (await client.get("/docs")).status_code == 200
    schema = (await client.get("/openapi.json")).json()
    assert schema["info"]["title"] == "Сервис чатов"
    operation = schema["paths"]["/chats/{chat_id}/messages"]["get"]
    params = {item["name"]: item["schema"] for item in operation["parameters"]}
    assert params["chat_id"]["format"] == "uuid"
    limit = params["limit"]
    assert (limit["default"], limit["minimum"], limit["maximum"]) == (50, 1, 500)
