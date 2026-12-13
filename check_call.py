import json
import httpx

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "corp-rag-assistant"
TIMEOUT_SECONDS = 60.0


def call_local_rag_assistant(context: str, question: str) -> dict:
    payload = {
        "model": MODEL_NAME,
        "stream": False,
        "think": False,  # Отключаем режим рассуждений на уровне запроса к /api/chat
        "options": {
            "temperature": 0.1,
            "num_ctx": 4096,
        },
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Контекст из базы знаний:\n{context}\n\n"
                    f"Вопрос сотрудника: {question}"
                ),
            }
        ],
    }

    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        response = client.post(OLLAMA_CHAT_URL, json=payload)
        response.raise_for_status()
        return response.json()


if __name__ == "__main__":
    sample_context = (
        "[Регламент отпусков, п. 3.2] Ежегодный оплачиваемый отпуск "
        "составляет 28 календарных дней. Заявление подаётся не позднее "
        "чем за 14 календарных дней до начала отпуска."
    )
    sample_question = "За сколько дней нужно подать заявление на отпуск?"

    try:
        raw_response = call_local_rag_assistant(sample_context, sample_question)
        content = raw_response.get("message", {}).get("content", "")
        print("Статус HTTP: OK")
        print("Ответ модели:")
        print(content)
    except httpx.TimeoutException:
        print(f"Ошибка: превышен таймаут ожидания ({TIMEOUT_SECONDS} сек.) от Ollama.")
    except httpx.HTTPError as exc:
        print(f"Ошибка HTTP при обращении к локальному Ollama: {exc}")
    except json.JSONDecodeError as exc:
        print(f"Ошибка декодирования JSON-ответа: {exc}")
