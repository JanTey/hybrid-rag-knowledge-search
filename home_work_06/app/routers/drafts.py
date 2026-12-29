from fastapi import APIRouter, HTTPException

from app.services.drafts import find_draft

router = APIRouter()


@router.get(
    "/drafts/{draft_id}",
    responses={404: {"description": "Черновик не найден"}},
)
def read_draft(
    draft_id: int,
    include_source: bool = False,
) -> dict[str, int | str]:
    """Возвращает черновик по номеру.

    При include_source=true добавляет название источника. Если номер
    корректен, но записи нет, возвращает 404. Ошибки параметров дают 422.
    """
    # Номер из пути уже преобразован в int, а include_source взят из строки запроса.
    draft = find_draft(draft_id, include_source)
    # Функция поиска сообщает об отсутствии данных, а маршрут выбирает код HTTP.
    if draft is None:
        raise HTTPException(404, detail="Черновик не найден")
    return draft
