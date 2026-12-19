"""Проверка доступности у поставщиков и отдельный вызов выбранной задачи."""

import argparse
import os

from huggingface_hub import HfApi, InferenceClient

from models import SENTIMENT

TASKS = {
    "chat": ("Qwen/Qwen3-1.7B", "conversational"),
    "sentiment": (SENTIMENT, "text-classification"),
    "vectors": ("sentence-transformers/all-MiniLM-L6-v2", "feature-extraction"),
}


def providers(model: str, task: str) -> list[str]:
    info = HfApi(token=False).model_info(model, expand=["inferenceProviderMapping"])
    available = []
    for entry in info.inference_provider_mapping or []:
        # HF Inference обслуживает обе задачи через одну модель эмбеддингов.
        shared = (
            entry.provider == "hf-inference"
            and task == "feature-extraction"
            and entry.task == "sentence-similarity"
        )
        if entry.status == "live" and (entry.task == task or shared):
            available.append(entry.provider)
    return available


def request(client: InferenceClient, action: str, model: str) -> None:
    if action == "chat":
        response = client.chat_completion(
            model=model,
            max_tokens=300,
            temperature=0.5,
            messages=[{"role": "user", "content": "Что такое API? Кратко. /no_think"}],
        )
        print(response.choices[0].message.content)
    elif action == "sentiment":
        result = client.text_classification("Отличный сервис, рекомендую!", model=model)
        for item in result:
            print(item.label, item.score)
    elif action == "vectors":
        vectors = client.feature_extraction("Machine learning", model=model)
        print(vectors.shape)
    else:
        raise ValueError(f"Неизвестная задача {action}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=TASKS)
    parser.add_argument("--model", help="Другой репозиторий для той же задачи")
    parser.add_argument("--provider", default="hf-inference", help="Имя поставщика")
    parser.add_argument(
        "--send", action="store_true", help="Отправить запрос, возможна оплата"
    )
    args = parser.parse_args()
    default_model, task = TASKS[args.action]
    model = args.model or default_model
    live = providers(model, task)
    print(model, task, "Поставщики:", ", ".join(live) or "нет доступных")
    if not args.send:
        return
    if args.provider not in live:
        parser.error(
            "Поставщик не обслуживает эту пару модели и задачи. Проверьте --model и --provider."
        )
    if not os.environ.get("HF_TOKEN"):
        parser.error("Задайте HF_TOKEN с разрешением на вызов Inference Providers.")
    try:
        client = InferenceClient(
            provider=args.provider, token=os.environ["HF_TOKEN"], timeout=60
        )
        request(client, args.action, model)
    except ValueError as exc:
        parser.error(
            f"Проверьте совместимость поставщика и версии huggingface_hub. {exc}"
        )


if __name__ == "__main__":
    main()
