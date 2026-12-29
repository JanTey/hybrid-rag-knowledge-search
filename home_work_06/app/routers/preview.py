from fastapi import APIRouter, HTTPException

from app.deps.preview import ClientDep
from app.schemas.preview import PreviewIn, PreviewOut
from app.services.preview import build_preview

router = APIRouter()


@router.post(
    "/v1/preview",
    response_model=PreviewOut,
    responses={404: {"description": "Черновик не найден"}},
)
async def preview(data: PreviewIn, client: ClientDep) -> dict[str, str | int]:
    """Собирает текст и подпись для выбранного канала без отправки сообщения.

    Если канал пропущен, используется чат. Неизвестный номер черновика
    даёт 404, а ошибка в полях запроса даёт 422.
    """
    result = await build_preview(data, client)
    if result is None:
        raise HTTPException(404, detail="Черновик не найден")
    # FastAPI применит PreviewOut и исключит служебное поле internal_channel.
    return result
