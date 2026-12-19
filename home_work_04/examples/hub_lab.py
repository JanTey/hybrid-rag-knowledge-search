"""Выдача каталога и проверка карточки Qwen без загрузки весов."""

from huggingface_hub import HfApi


def main() -> None:
    api = HfApi()
    models = api.list_models(pipeline_tag="text-generation", sort="downloads", limit=5)
    for item in models:
        print(item.id, item.downloads, item.likes)

    info = api.model_info("Qwen/Qwen3-1.7B")
    card = info.card_data
    print(info.id, info.author, info.sha)
    print(card.get("license") if card else "Нет карточки")
    print(info.tags[:5] if info.tags else [])


if __name__ == "__main__":
    main()
