"""Сервис чатов с данными в памяти."""

from uuid import UUID

from fastapi import FastAPI, HTTPException, Query  # type: ignore[import-not-found]

from app.data import CHAT, MESSAGES, MODELS

app = FastAPI(title="Сервис чатов")


@app.get("/health")
def health() -> dict[str, str]:
    """Проверяет, что приложение отвечает на запросы."""
    return {"status": "ok"}


@app.get("/models")
def list_models() -> list[dict[str, str]]:
    """Возвращает список доступных моделей для выбора."""
    return MODELS


def find_chat(chat_id: UUID) -> dict | None:
    """Возвращает данные чата или None, если такого чата нет."""
    # В словаре идентификатор хранится строкой, а FastAPI передаёт объект UUID.
    if str(chat_id) == CHAT["id"]:
        return CHAT
    return None


@app.get("/chats/{chat_id}")
def get_chat(chat_id: UUID) -> dict:
    """Возвращает карточку чата без сообщений или ошибку 404."""
    chat = find_chat(chat_id)
    if chat is None:
        raise HTTPException(status_code=404, detail="chat not found")
    return chat


@app.get("/chats/{chat_id}/messages")
def list_messages(
    chat_id: UUID,
    limit: int = Query(50, ge=1, le=500),
) -> list[dict]:
    """Возвращает до 50 последних сообщений по умолчанию, от старых к новым."""
    # У неизвестного чата нет истории. Запрос списка возвращает пустой массив.
    if find_chat(chat_id) is None:
        return []
    return MESSAGES[-limit:]
