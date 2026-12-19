"""Запускайте по одной задаче, чтобы не загружать лишние веса."""

import argparse

from transformers import pipeline

from models import BART, NER, QA, QWEN, REVISIONS, SENTIMENT


def sentiment() -> None:
    sentiment = pipeline(
        "sentiment-analysis",
        function_to_apply="sigmoid",
        model=SENTIMENT,
        revision=REVISIONS[SENTIMENT],
        device="cpu",
    )
    reviews = [
        "Отличный сервис, быстрая доставка!",
        "Ужасное качество, не рекомендую",
        "Нормально, за свои деньги сойдёт",
    ]
    for row in sentiment(reviews, batch_size=3):
        print(row["label"], row["score"])


def ner() -> None:
    ner = pipeline(
        "ner",
        model=NER,
        revision=REVISIONS[NER],
        device="cpu",
        aggregation_strategy="simple",
    )
    text = "Яндекс основан Аркадием Воложем в Москве в 1997 году."
    for ent in ner(text):
        print(ent["word"], ent["entity_group"], ent["score"])


def qa() -> None:
    qa = pipeline("question-answering", model=QA, revision=REVISIONS[QA], device="cpu")
    context = "FastAPI работает на основе Starlette и Pydantic."
    answer = qa(question="На чём основан FastAPI?", context=context)
    print(answer["answer"], answer["score"])


def summary() -> None:
    summarizer = pipeline(
        "summarization", model=BART, revision=REVISIONS[BART], device="cpu"
    )
    article = (
        "Scientists discovered a fish that produces its own light. "
        "It was found at depths of over 3000 meters in the Pacific Ocean. "
        "The light may help the fish attract prey in the dark."
    )
    result = summarizer(article, min_length=10, max_length=30)
    print(result[0]["summary_text"])


def chat() -> None:
    generator = pipeline(
        "text-generation", model=QWEN, revision=REVISIONS[QWEN], device="cpu"
    )
    messages = [{"role": "user", "content": "Что такое API? Кратко. /no_think"}]
    result = generator(messages, max_new_tokens=100)
    print(result[0]["generated_text"][-1]["content"])


TASKS = {"sentiment": sentiment, "ner": ner, "qa": qa, "summary": summary, "chat": chat}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=TASKS)
    TASKS[parser.parse_args().task]()
