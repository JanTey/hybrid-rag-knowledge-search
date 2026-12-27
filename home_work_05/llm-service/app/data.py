"""Один учебный чат, его сообщения и каталог моделей в памяти."""

MODELS = [
    {
        "id": "gpt-6-luna",
        "provider": "openai",
        "input_per_1m": 0.10,
        "output_per_1m": 0.50,
        "context_window": 1050000,
    },
    {
        "id": "gpt-6.2-sol",
        "provider": "openai",
        "input_per_1m": 2.00,
        "output_per_1m": 10.00,
        "context_window": 1050000,
    },
]

CHAT = {
    "id": "11111111-1111-4111-8111-111111111111",
    "owner_external_id": "user-1",
    "interface": "telegram",
    "system_prompt": None,
    "created_at": "2026-01-15T10:00:00Z",
}

MESSAGES = [
    {
        "id": "22222222-2222-4222-8222-222222222222",
        "chat_id": CHAT["id"],
        "role": "user",
        "content": "Как восстановить пароль?",
        "media_refs": None,
        "tokens": None,
        "prompt_id": None,
        "created_at": "2026-01-15T10:01:00Z",
    },
    {
        "id": "33333333-3333-4333-8333-333333333333",
        "chat_id": CHAT["id"],
        "role": "assistant",
        "content": "Нажмите «Забыли пароль?» на странице входа.",
        "media_refs": None,
        "tokens": None,
        "prompt_id": None,
        "created_at": "2026-01-15T10:02:00Z",
    },
]