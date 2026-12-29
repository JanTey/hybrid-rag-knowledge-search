def find_draft(
    draft_id: int,
    include_source: bool,
) -> dict[str, int | str] | None:
    """Ищет черновик по номеру и возвращает None, если записи нет.

    При include_source=True включает в результат название инструкции.
    """
    if draft_id != 42:
        return None
    # Для каждого запроса создаём новый словарь, чтобы поле source не осталось от прошлого вызова.
    draft: dict[str, int | str] = {
        "id": draft_id,
        "text": "Нажмите «Забыли пароль?» на странице входа.",
    }
    if include_source:
        draft["source"] = "Инструкция поддержки"
    return draft
