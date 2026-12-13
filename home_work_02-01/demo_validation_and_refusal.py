import json
import httpx
from pydantic import ValidationError
from structured_call import RagAnswer, TIMEOUT_SECONDS, ask_structured_rag


def handle_rag_response(result: RagAnswer) -> None:
    """Бизнес-логика обработки проверенного ответа Pydantic."""
    print("Статус схемы Pydantic: ВАЛИДАЦИЯ ПРОЙДЕНА")
    print(result.model_dump_json(indent=2, ensure_ascii=False))

    if result.grounded_in_context and result.confidence >= 0.7:
        print(
            f"Решение системы: ОТВЕТ ПРИНЯТ К ВЫДАЧЕ СОТРУДНИКУ "
            f"(источники: {', '.join(result.sources) or 'указаны в контексте'})."
        )
    else:
        print(
            "Решение системы: УПРАВЛЯЕМЫЙ ОТКАЗ — данных в базе знаний недостаточно, "
            "сотруднику предлагается уточнить запрос или обратиться к HR-специалисту."
        )


def demo_schema_rejection() -> None:
    """Демонстрация технической защиты Pydantic при повреждённом ответе."""
    broken_payload = (
        '{"answer": "Отпуск 28 дней", "grounded_in_context": "да", "confidence": 1.5}'
    )
    try:
        RagAnswer.model_validate_json(broken_payload)
    except ValidationError as exc:
        print("Статус схемы Pydantic: ОТКЛОНЕНО (ValidationError сработал корректно)")
        print(f"Причина отклонения ({exc.error_count()} ошибки):")
        for err in exc.errors():
            print(f"  - Поле {err['loc']}: {err['msg']}")


if __name__ == "__main__":
    context = (
        "[Регламент отпусков, п. 3.2] Ежегодный оплачиваемый отпуск "
        "составляет 28 календарных дней. Заявление подаётся не позднее "
        "чем за 14 календарных дней до начала отпуска."
    )

    print("=" * 72)
    print("ПРИМЕР 1. УСПЕШНАЯ ВАЛИДАЦИЯ И ПРИНЯТИЕ ОТВЕТА")
    print("=" * 72)
    try:
        valid_res = ask_structured_rag(
            context=context,
            question="За сколько дней нужно подать заявление на отпуск?",
        )
        handle_rag_response(valid_res)
    except (
        httpx.TimeoutException,
        httpx.HTTPError,
        json.JSONDecodeError,
        ValidationError,
    ) as exc:
        print(f"Ошибка выполнения: {exc}")

    print("\n" + "=" * 72)
    print("ПРИМЕР 2. УПРАВЛЯЕМЫЙ ОТКАЗ (ОТСУТСТВИЕ ДАННЫХ В КОНТЕКСТЕ)")
    print("=" * 72)
    try:
        refusal_res = ask_structured_rag(
            context=context,
            question="Как оформить корпоративную парковку и какие клиники входят в ДМС?",
        )
        handle_rag_response(refusal_res)
    except (
        httpx.TimeoutException,
        httpx.HTTPError,
        json.JSONDecodeError,
        ValidationError,
    ) as exc:
        print(f"Ошибка выполнения: {exc}")

    print("\n" + "=" * 72)
    print("ПРИМЕР 3. ТЕХНИЧЕСКАЯ БЛОКИРОВКА НЕВАЛИДНОГО JSON СХЕМОЙ PYDANTIC")
    print("=" * 72)
    demo_schema_rejection()
