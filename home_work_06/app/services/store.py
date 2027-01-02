from typing import Any

MODELS_BY_ID: dict[str, dict[str, Any]] = {
    "gpt-6-luna": {
        "id": "gpt-6-luna",
        "provider": "openai",
        "input_per_1m": 0.10,
        "output_per_1m": 0.50,
        "context_window": 1050000,
    },
    "gpt-6.2-sol": {
        "id": "gpt-6.2-sol",
        "provider": "openai",
        "input_per_1m": 2.0,
        "output_per_1m": 10.0,
        "context_window": 1050000,
    },
}

DRAFTS_BY_ID: dict[str, dict[str, Any]] = {
    "11111111-1111-4111-8111-111111111111": {
        "id": "11111111-1111-4111-8111-111111111111",
        "owner_external_id": "user-1",
        "interface": "telegram",
        "system_prompt": None,
        "created_at": "2026-01-15T10:00:00Z",
    },
}
