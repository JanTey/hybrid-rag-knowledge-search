"""Учебный контракт: форма плюс точное извлечение двух эталонных полей."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    category: Literal["delivery", "payment", "other"]
    order_id: str | None
    summary: str = Field(min_length=1, max_length=160)


def evaluate(text: str, expected: dict) -> dict:
    try:
        ticket = Ticket.model_validate_json(text)
    except ValidationError:
        return {"format_valid": False, "fields_correct": False}
    correct = (ticket.category == expected["category"]
               and ticket.order_id == expected["order_id"])
    return {"format_valid": True, "fields_correct": correct}
