from sentence_transformers import SentenceTransformer

from models import MINILM, REVISIONS
from search import COURSE_DOCS, evaluate

SMOKE_PAIRS = [
    ("Как искать похожие векторы внутри PostgreSQL?", "pgvector"),
    ("Где держать векторы для поиска в облаке?", "Pinecone"),
]

PAIRS = [
    (
        "Как запустить нейросеть на своём компьютере через локальный CLI и REST API?",
        "Ollama",
    ),
    (
        "Как поднять LLM локально на ноутбуке без облака и с простым интерфейсом командной строки?",
        "Ollama",
    ),
    (
        "Какой Python-фреймворк выбрать для REST API с автоматической документацией?",
        "FastAPI",
    ),
    ("Как хранить и искать векторы внутри существующей реляционной БД?", "pgvector"),
    (
        "Где держать векторы для RAG-поиска в управляемом облачном хранилище?",
        "Pinecone",
    ),
    ("Какое in-memory хранилище подойдёт для кэширования и очередей задач?", "Redis"),
    ("Как упаковать приложение в контейнер для одинакового деплоя?", "Docker"),
    ("Какая реляционная СУБД поддерживает JSON и расширяется плагинами?", "PostgreSQL"),
    ("Как собрать цепочку вызовов LLM в приложении?", "LangChain"),
    (
        "Как написать бота на Python с использованием библиотеки aiogram?",
        "Telegram Bot API",
    ),
]


def run_benchmark(model_id: str, revision: str, pairs: list[tuple[str, str]]) -> int:
    queries, expected = zip(*pairs)
    print(f"\n=== Модель: {model_id} | revision: {revision} ===")
    model = SentenceTransformer(model_id, revision=revision, device="cpu")
    return evaluate(model, COURSE_DOCS, list(queries), list(expected))


def main() -> None:
    # 1. Быстрый smoke-тест на CPU
    run_benchmark(MINILM, REVISIONS[MINILM], SMOKE_PAIRS)

    # 2. Полный прогон для MiniLM
    run_benchmark(MINILM, REVISIONS[MINILM], PAIRS)

    # 3. Запуски ещё двух моделей (подставьте реальные ID и полные SHA)
    candidates = [
        ("sentence-transformers/paraphrase-multilingual-mpnet-base-v2", "4328cf26390c98c5e3c738b4460a05b95f4911f5"),
        ("intfloat/multilingual-e5-base", "d128750597153bb5987e10b1c3493a34e5a4502a"),
    ]
    for model_id, sha in candidates:
        run_benchmark(model_id, sha, PAIRS)


if __name__ == "__main__":
    main()
