from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Chat(BaseModel):
    id: UUID
    owner_external_id: str
    interface: str
    system_prompt: str | None = None
    created_at: datetime
