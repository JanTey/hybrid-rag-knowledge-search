from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import httpx
from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
    
from ingestion.chunker import Chunk, load_and_chunk_policies

OLLAMA_BASE_URL = "http://localhost:11434"
EMBED_MODEL = "bge-m3"
COLLECTION_NAME = "corp_policies_bge_m3"

# Какие уровни доступа разрешены для каждой роли пользователя
ROLE_ACCESS_MAP: dict[str, set[str]] = {
    "employee": {"public_internal", "masked_allowed"},
    "security": {"public_internal", "masked_allowed", "strict_local_only"},
    "admin": {"public_internal", "masked_allowed", "strict_local_only"},
}


@dataclass
class SearchResult:
    chunk: Chunk
    score: float
    vector_rank: int | None
    bm25_rank: int | None


def _tokenize_ru(text: str) -> list[str]:
    """Простая токенизация с сохранением слов, чисел и кодов вида P1 / 2FA / 5.1."""
    return re.findall(r"[a-zа-яё0-9]+(?:[._-][a-zа-яё0-9]+)*", text.lower())


def get_embedding(
    text: str,
    model: str = EMBED_MODEL,
    base_url: str = OLLAMA_BASE_URL,
    timeout: float = 30.0,
) -> list[float]:
    """Получает вектор эмбеддинга из локального Ollama."""
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(
            f"{base_url}/api/embed",
            json={"model": model, "input": text},
        )
        if resp.status_code == 404:
            legacy_resp = client.post(
                f"{base_url}/api/embeddings",
                json={"model": model, "prompt": text},
            )
            legacy_resp.raise_for_status()
            return legacy_resp.json()["embedding"]

        resp.raise_for_status()
        data = resp.json()
        embeddings = data.get("embeddings")
        if not embeddings or not embeddings[0]:
            raise ValueError(f"Пустой ответ эмбеддингов от Ollama: {data}")
        return embeddings[0]


class HybridRetriever:
    def __init__(
        self,
        chunks: list[Chunk],
        qdrant_path: str = "qdrant_storage",
        embed_model: str = EMBED_MODEL,
        collection_name: str = COLLECTION_NAME,
    ) -> None:
        self.chunks = chunks
        self.embed_model = embed_model
        self.collection_name = collection_name
        self.client = QdrantClient(path=qdrant_path)

        # Индекс по chunk_id для быстрого восстановления объекта Chunk
        self._chunk_by_id: dict[str, Chunk] = {c.chunk_id: c for c in chunks}
        self._chunk_ids: list[str] = [c.chunk_id for c in chunks]
        self._tokenized_corpus: list[list[str]] = [
            _tokenize_ru(f"{c.doc_title} {c.section} {c.clause_id} {c.text}")
            for c in chunks
        ]
        self._bm25 = BM25Okapi(self._tokenized_corpus) if chunks else None

        self._build_qdrant_index()

    def _build_qdrant_index(self) -> None:
        if not self.chunks:
            return

        first_vec = get_embedding(self.chunks[0].text, model=self.embed_model)
        vector_size = len(first_vec)

        if self.client.collection_exists(self.collection_name):
            self.client.delete_collection(self.collection_name)

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=models.VectorParams(
                size=vector_size,
                distance=models.Distance.COSINE,
            ),
        )

        points: list[models.PointStruct] = []
        for idx, chunk in enumerate(self.chunks):
            vec = first_vec if idx == 0 else get_embedding(chunk.text, model=self.embed_model)
            points.append(
                models.PointStruct(
                    id=idx,
                    vector=vec,
                    payload={
                        "chunk_id": chunk.chunk_id,
                        "doc_id": chunk.doc_id,
                        "doc_title": chunk.doc_title,
                        "section": chunk.section,
                        "clause_id": chunk.clause_id,
                        "access_level": chunk.access_level,
                        "updated_at": chunk.updated_at,
                        "text": chunk.text,
                    },
                )
            )

        self.client.upsert(collection_name=self.collection_name, points=points)

    def _allowed_levels(self, role: str) -> set[str]:
        return ROLE_ACCESS_MAP.get(role, {"public_internal"})

    def _vector_search(
        self, query: str, allowed_levels: set[str], limit: int
    ) -> list[str]:
        q_vec = get_embedding(query, model=self.embed_model)
        q_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="access_level",
                    match=models.MatchAny(any=sorted(allowed_levels)),
                )
            ]
        )

        # Совместимость с разными версиями qdrant-client
        if hasattr(self.client, "query_points"):
            res = self.client.query_points(
                collection_name=self.collection_name,
                query=q_vec,
                query_filter=q_filter,
                limit=limit,
                with_payload=True,
            )
            hits = res.points
        else:
            hits = self.client.search(
                collection_name=self.collection_name,
                query_vector=q_vec,
                query_filter=q_filter,
                limit=limit,
                with_payload=True,
            )

        ordered_ids: list[str] = []
        for hit in hits:
            payload: dict[str, Any] = hit.payload or {}
            cid = payload.get("chunk_id")
            if cid and cid in self._chunk_by_id:
                ordered_ids.append(cid)
        return ordered_ids

    def _bm25_search(
        self, query: str, allowed_levels: set[str], limit: int
    ) -> list[str]:
        if not self._bm25 or not self.chunks:
            return []

        tokens = _tokenize_ru(query)
        if not tokens:
            return []

        scores = self._bm25.get_scores(tokens)
        ranked_indices = sorted(
            range(len(self.chunks)),
            key=lambda i: scores[i],
            reverse=True,
        )

        ordered_ids: list[str] = []
        for i in ranked_indices:
            chunk = self.chunks[i]
            if chunk.access_level not in allowed_levels:
                continue
            if scores[i] <= 0:
                continue
            ordered_ids.append(chunk.chunk_id)
            if len(ordered_ids) >= limit:
                break
        return ordered_ids

    def search(
        self,
        query: str,
        role: str = "employee",
        top_k: int = 4,
        candidate_k: int = 8,
        rrf_k: int = 60,
    ) -> list[SearchResult]:
        """Гибридный поиск Qdrant + BM25 с RBAC и объединением по RRF."""
        allowed = self._allowed_levels(role)
        vec_ids = self._vector_search(query, allowed, limit=candidate_k)
        bm25_ids = self._bm25_search(query, allowed, limit=candidate_k)

        vec_ranks = {cid: rank + 1 for rank, cid in enumerate(vec_ids)}
        bm25_ranks = {cid: rank + 1 for rank, cid in enumerate(bm25_ids)}

        all_candidate_ids = list(dict.fromkeys(vec_ids + bm25_ids))
        fused: list[SearchResult] = []

        for cid in all_candidate_ids:
            v_rank = vec_ranks.get(cid)
            b_rank = bm25_ranks.get(cid)
            score = 0.0
            if v_rank is not None:
                score += 1.0 / (rrf_k + v_rank)
            if b_rank is not None:
                score += 1.0 / (rrf_k + b_rank)

            fused.append(
                SearchResult(
                    chunk=self._chunk_by_id[cid],
                    score=score,
                    vector_rank=v_rank,
                    bm25_rank=b_rank,
                )
            )

        fused.sort(key=lambda item: item.score, reverse=True)
        return fused[:top_k]

    def close(self) -> None:
        self.client.close()



def format_context_for_prompt(results: list[SearchResult]) -> str:
    if not results:
        return "Релевантные фрагменты регламентов не найдены."
    return "\n\n".join(r.chunk.format_for_context() for r in results)


if __name__ == "__main__":
    chunks = load_and_chunk_policies()
    retriever = HybridRetriever(chunks=chunks)

    test_queries = [
        "Какой срок первичного ответа при инциденте P1?",
        "Как часто запрашивается 2FA и можно ли слать данные в облако?",
        "За сколько дней согласуется отпуск и командировка?",
        "Какая сумма суточных положена в командировке?",
    ]

    try:
        for q in test_queries:
            print("=" * 70)
            print(f"ЗАПРОС: {q}")
            hits = retriever.search(q, role="employee", top_k=3)
            for h in hits:
                print(
                    f"  - [{h.chunk.chunk_id}] score={h.score:.4f} "
                    f"(vec={h.vector_rank}, bm25={h.bm25_rank}) | "
                    f"{h.chunk.doc_title}, п. {h.chunk.clause_id}"
                )
    finally:
        retriever.close()