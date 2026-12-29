from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PreviewIn(BaseModel):
    """Параметры предпросмотра. Без указания канала используется подпись для чата."""

    # Опечатка в channel должна дать 422, иначе письмо может получить подпись чата.
    model_config = ConfigDict(extra="forbid")

    # Принимаем только целые числа больше нуля. Строка "42" не пройдёт проверку.
    draft_id: int = Field(strict=True, gt=0)
    channel: Literal["chat", "email"] = "chat"


class PreviewOut(BaseModel):
    """Данные для кабинета оператора. Текст и подпись передаются отдельными полями."""

    draft_id: int
    text: str
    signature: str
