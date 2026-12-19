"""Размерность векторов и шесть уникальных пар фраз."""

from sentence_transformers import SentenceTransformer, util

from models import MINILM, REVISIONS


def load_model() -> SentenceTransformer:
    return SentenceTransformer(MINILM, revision=REVISIONS[MINILM], device="cpu")


def main() -> None:
    model = load_model()
    texts = [
        "Как установить Python?",
        "How to install Python?",
        "Рецепт борща с мясом",
        "Инструкция по установке Питона",
    ]
    embeddings = model.encode(texts)
    print(embeddings.shape)

    similarities = util.cos_sim(embeddings, embeddings)
    for i, left in enumerate(texts):
        for j, right in enumerate(texts):
            if i < j:
                score = similarities[i, j].item()
                print(round(score, 2), left, right)


if __name__ == "__main__":
    main()
