import json
import httpx
from pydantic import BaseModel, Field, ValidationError

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "corp-rag-assistant"
TIMEOUT_SECONDS = 60.0


class RagAnswer(BaseModel):
    answer: str = Field(
        description="Краткий ответ сотруднику строго на основе переданного контекста."
    )
    sources: list[str] = Field(
        default_factory=list,
        description="Список источников или пунктов документа из контекста, подтверждающих ответ.",
    )
    grounded_in_context: bool = Field(
        description="True, если ответ прямо подтверждается контекстом; False, если в контексте нет данных."
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Оценка уверенности в ответе от 0.0 до 1.0.",
    )


def ask_structured_rag(context: str, question: str) -> RagAnswer:
    payload = {
        "model": MODEL_NAME,
        "stream": False,
        "think": False,
        "format": RagAnswer.model_json_schema(),
        "options": {
            "temperature": 0.1,
            "num_ctx": 4096,
        },
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Контекст из базы знаний:\n{context}\n\n"
                    f"Вопрос сотрудника: {question}\n"
                    "Отвечай строго по контексту. В поле sources обязательно "
                    "перечисли названия/пункты источников из контекста (например, "
                    "'Регламент отпусков, п. 3.2'). Если информации в контексте нет, "
                    "укажи grounded_in_context=false, sources=[] и не придумывай факты."
                ),
            }
        ],
    }

    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        response = client.post(OLLAMA_CHAT_URL, json=payload)
        response.raise_for_status()
        raw_data = response.json()

    content = raw_data.get("message", {}).get("content", "")
    return RagAnswer.model_validate_json(content)


if __name__ == "__main__":
    sample_context = (
        "[Регламент отпусков, п. 3.2] Ежегодный оплачиваемый отпуск "
        "составляет 28 календарных дней. Заявление подаётся не позднее "
        "чем за 14 календарных дней до начала отпуска."
    )
    sample_question = "За сколько дней нужно подать заявление на отпуск?"

    try:
        result = ask_structured_rag(sample_context, sample_question)
        print("Валидация Pydantic: УСПЕШНО")
        print(result.model_dump_json(indent=2, ensure_ascii=False))
    except httpx.TimeoutException:
        print(f"Ошибка: превышен таймаут ожидания ({TIMEOUT_SECONDS} сек.) от Ollama.")
    except httpx.HTTPError as exc:
        print(f"Ошибка HTTP при обращении к локальному Ollama: {exc}")
    except (json.JSONDecodeError, ValidationError) as exc:
        print(f"Ошибка разбора или валидации JSON по схеме Pydantic: {exc}")
