import asyncio

from httpx import AsyncClient, Request, Response

from app.schemas.preview import PreviewIn
from app.services.drafts import find_draft

SIGNATURES = {"chat": "Поддержка", "email": "С уважением, служба поддержки"}


async def demo_reply(request: Request) -> Response:
    """Имитирует ответы двух источников без обращения к сети.

    Для текста задержка составляет 300 мс, для подписи 200 мс.
    При отсутствии записи источник возвращает 404.
    """
    # В пути /drafts/42 первый фрагмент пустой из-за начального слеша.
    _, kind, key = request.url.path.split("/")
    if kind == "drafts":
        # Во время паузы цикл событий может продолжить обработку запроса подписи.
        await asyncio.sleep(0.3)
        draft = find_draft(int(key), include_source=False)
        return Response(200, json=draft) if draft else Response(404)
    if kind == "signatures" and key in SIGNATURES:
        await asyncio.sleep(0.2)
        return Response(200, json={"signature": SIGNATURES[key]})
    return Response(404)


async def build_preview(
    data: PreviewIn, client: AsyncClient
) -> dict[str, str | int] | None:
    """Собирает текст и подпись. Возвращает None, если черновик не найден.

    Клиент передаётся извне и остаётся открытым для других запросов.
    Ошибку источника подписи передаём вызывающему коду как исключение.
    """
    # Канал уже известен, поэтому за подписью можно обратиться до получения текста.
    # Результаты gather идут в порядке аргументов, даже если подпись готова раньше.
    draft, sign = await asyncio.gather(
        client.get(f"/drafts/{data.draft_id}"),
        client.get(f"/signatures/{data.channel}"),
    )
    # Разбираем ожидаемый ответ 404 до raise_for_status(), чтобы отличить его от сбоя.
    if draft.status_code == 404:
        return None
    draft.raise_for_status()
    sign.raise_for_status()
    return {
        "draft_id": data.draft_id,
        "text": draft.json()["text"],
        "signature": sign.json()["signature"],
        "internal_channel": data.channel,
    }
