"""Три коротких документа, полный корпус и замена одного описания."""

from sentence_transformers import SentenceTransformer, util
from torch import Tensor

from embeddings import load_model

SHORT_DOCS = [
    "FastAPI помогает создавать веб-сервисы на Python",
    "Docker помогает упаковать и запустить приложение",
    "Ollama запускает языковые модели на компьютере",
]

COURSE_DOCS = [
    "FastAPI — Python-фреймворк для создания REST API с автодокументацией",
    "Docker контейнеризирует приложения для единообразного деплоя",
    "PostgreSQL — реляционная СУБД с поддержкой JSON и расширений",
    "pgvector — расширение PostgreSQL для хранения и поиска векторов",
    "Redis — in-memory хранилище для кэширования и очередей",
    "LangChain — фреймворк для построения цепочек вызовов LLM",
    "Ollama запускает LLM локально через простой CLI и REST API",
    "Pinecone — облачная векторная база данных для RAG-систем",
    "Telegram Bot API позволяет создавать ботов на Python через aiogram",
    "MCP (Model Context Protocol) — стандарт подключения инструментов к LLM",
]

QUERIES = [
    "как сделать API на Python",
    "где хранить векторы для поиска",
    "как запустить нейросеть на своём компьютере",
]
EXPECTED = ["FastAPI", "pgvector", "Ollama"]
REVISED = "Ollama позволяет запустить нейросеть на своём компьютере без отправки данных в облако"


def search(
    model: SentenceTransformer,
    docs: list[str],
    doc_embeddings: Tensor,
    query: str,
    top_k: int = 3,
) -> list[tuple[str, float]]:
    if top_k < 1:
        raise ValueError("top_k должен быть положительным")
    query_emb = model.encode(query, convert_to_tensor=True)
    scores = util.cos_sim(query_emb, doc_embeddings)[0]
    indices = scores.argsort(descending=True)[:top_k]
    return [(docs[i], scores[i].item()) for i in indices.tolist()]


def evaluate(
    model: SentenceTransformer, docs: list[str], queries: list[str], expected: list[str]
) -> int:
    doc_embeddings = model.encode(docs, convert_to_tensor=True)
    print("Размер массива", doc_embeddings.shape)
    hits = 0
    for query, target in zip(queries, expected, strict=True):
        print("\nЗапрос", query)
        ranks = search(model, docs, doc_embeddings, query)
        for rank, (doc, score) in enumerate(ranks, 1):
            print(f"{rank}. [{score:.2f}] {doc}")
        hit = any(doc.startswith(target + " ") for doc, _ in ranks)
        hits += hit
        print(target, "найден" if hit else "вне тройки")
    print(f"Попаданий в первую тройку {hits}/{len(queries)}")
    return hits


def main() -> None:
    model = load_model()
    print("Короткий пример")
    evaluate(model, SHORT_DOCS, QUERIES[:1], EXPECTED[:1])
    print("\nИсходный корпус")
    evaluate(model, COURSE_DOCS, QUERIES, EXPECTED)
    print("\nМеняем только описание Ollama и повторяем тот же запрос")
    revised = [REVISED if doc.startswith("Ollama ") else doc for doc in COURSE_DOCS]
    evaluate(model, revised, QUERIES[-1:], EXPECTED[-1:])


if __name__ == "__main__":
    main()
