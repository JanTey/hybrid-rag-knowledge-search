from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
import sys
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.chunker import load_and_chunk_policies
from retrieval.hybrid_search import (
    OLLAMA_BASE_URL,
    HybridRetriever,
    SearchResult,
    format_context_for_prompt,
)
from security.dlp import DlpFilter

LOCAL_MODEL = "corp-rag-assistant"


class Citation(BaseModel):
    doc_id: str
    doc_title: str
    clause_id: str


class RagAnswer(BaseModel):
    answer: str = Field(description="Краткий и точный ответ строго по контексту")
    abstain: bool = Field(
        default=False,
        description="True, если в контексте недостаточно данных для ответа",
    )
    abstain_reason: str | None = Field(
        default=None,
        description="Причина отказа, если abstain=True",
    )
    citations: list[Citation] = Field(
        default_factory=list,
        description="Список использованных источников из контекста",
    )
    used_backend: Literal["local_ollama", "cloud_fallback", "abstain_guard"] = (
        "local_ollama"
    )


@dataclass
class AgentState:
    query: str
    role: str = "employee"
    allow_cloud_fallback: bool = False
    route: str = "hybrid_rag"
    results: list[SearchResult] = field(default_factory=list)
    dlp_blocked: bool = False
    dlp_reasons: list[str] = field(default_factory=list)
    answer: RagAnswer | None = None
    trace: list[str] = field(default_factory=list)


def _route_query(query: str) -> str:
    """Простая маршрутизация: отсекает совсем пустые/некорректные запросы."""
    cleaned = query.strip()
    if len(cleaned) < 2:
        return "invalid_query"
    return "hybrid_rag"


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Извлекает JSON-объект из ответа модели (даже если он обёрнут в ```json ... ```)."""
    text = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        return json.loads(fenced.group(1))

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])

    raise ValueError(f"Модель вернула не-JSON ответ: {text[:300]}")


def _call_local_ollama(
    prompt: str,
    model: str = LOCAL_MODEL,
    base_url: str = OLLAMA_BASE_URL,
    timeout: float = 180.0,
) -> dict[str, Any]:
    """Вызывает локальную модель через Ollama /api/chat с запросом JSON."""
    payload = {
        "model": model,
        "think": False,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1, "num_ctx": 4096},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Ты корпоративный RAG-ассистент. Отвечай строго на основе переданного "
                    "КОНТЕКСТА регламентов. Не придумывай факты, суммы, сроки и правила, "
                    "которых нет в КОНТЕКСТЕ.\n"
                    "Правила цитирования:\n"
                    '1. В поле "citations" обязательно перечисли ВСЕ документы и пункты из КОНТЕКСТА, '
                    "на которые опирается твой ответ (если использованы два или три пункта — укажи все, "
                    "не ограничивайся одним).\n"
                    '2. Каждый элемент в "citations" должен точно соответствовать заголовку источника '
                    "из КОНТЕКСТА (doc_id, doc_title, clause_id).\n"
                    '3. Если ответа в КОНТЕКСТЕ нет — выставь "abstain": true, "citations": [] '
                    'и укажи причину в "abstain_reason".\n\n'
                    "Верни строго JSON со схемой:\n"
                    '{"answer": "...", "abstain": false, "abstain_reason": null, '
                    '"citations": ['
                    '{"doc_id": "pol-trip-003", "doc_title": "Регламент служебных командировок", "clause_id": "4.1"}, '
                    '{"doc_id": "pol-vac-004", "doc_title": "Регламент предоставления отпусков", "clause_id": "5.2"}'
                    "]}"
                ),
            },
            {"role": "user", "content": prompt},
        ],
    }

    with httpx.Client(timeout=timeout) as client:
        resp = client.post(f"{base_url}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()

    content = data.get("message", {}).get("content", "")
    return _extract_json_object(content)


def _call_cloud_fallback(sanitized_prompt: str) -> dict[str, Any] | None:
    """Опциональный облачный фолбэк через OpenAI-совместимый API, если задан ключ."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    model = os.getenv("CLOUD_FALLBACK_MODEL", "gpt-4o-mini")
    base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")

    with httpx.Client(timeout=60.0) as client:
        resp = client.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Отвечай строго по КОНТЕКСТУ в формате JSON: "
                            '{"answer": "...", "abstain": false, "abstain_reason": null, '
                            '"citations": [{"doc_id": "...", "doc_title": "...", "clause_id": "..."}]}'
                        ),
                    },
                    {"role": "user", "content": sanitized_prompt},
                ],
            },
        )
        resp.raise_for_status()
        data = resp.json()

    content = data["choices"][0]["message"]["content"]
    return _extract_json_object(content)


def _verify_citations(
    parsed: RagAnswer,
    allowed_results: list[SearchResult],
) -> RagAnswer:
    """Проверяет, что цитаты ссылаются на реально найденные чанки."""
    if parsed.abstain:
        parsed.citations = []
        return parsed

    valid_pairs = {(r.chunk.doc_id, r.chunk.clause_id) for r in allowed_results}
    verified: list[Citation] = []
    for cit in parsed.citations:
        if (cit.doc_id, cit.clause_id) in valid_pairs:
            verified.append(cit)

    # Если модель не указала цитаты, но ответ дан — подставим топ-1 найденный источник
    if not verified and allowed_results:
        top = allowed_results[0].chunk
        verified.append(
            Citation(
                doc_id=top.doc_id,
                doc_title=top.doc_title,
                clause_id=top.clause_id,
            )
        )

    parsed.citations = verified
    return parsed


class RagGraphRunner:
    def __init__(
        self,
        retriever: HybridRetriever,
        dlp: DlpFilter | None = None,
        local_model: str = LOCAL_MODEL,
        min_rrf_score: float = 0.015,
    ) -> None:
        self.retriever = retriever
        self.dlp = dlp or DlpFilter()
        self.local_model = local_model
        self.min_rrf_score = min_rrf_score

    def run(
        self,
        query: str,
        role: str = "employee",
        allow_cloud_fallback: bool = False,
    ) -> AgentState:
        state = AgentState(
            query=query,
            role=role,
            allow_cloud_fallback=allow_cloud_fallback,
        )

        # 1. Маршрутизация
        state.route = _route_query(query)
        state.trace.append(f"route -> {state.route}")
        if state.route == "invalid_query":
            state.answer = RagAnswer(
                answer="Запрос слишком короткий или не содержит вопроса по регламентам.",
                abstain=True,
                abstain_reason="invalid_query",
                citations=[],
                used_backend="abstain_guard",
            )
            return state

        # 2. Гибридный поиск с RBAC
        results = self.retriever.search(query=query, role=role, top_k=3)
        state.results = results
        state.trace.append(f"retrieve -> {[r.chunk.chunk_id for r in results]}")

        if not results or results[0].score < self.min_rrf_score:
            state.trace.append("guard -> low_retrieval_score_or_empty")
            state.answer = RagAnswer(
                answer="В доступных регламентах не найдено релевантных положений для ответа на запрос.",
                abstain=True,
                abstain_reason="insufficient_context",
                citations=[],
                used_backend="abstain_guard",
            )
            return state

        context_text = format_context_for_prompt(results)
        prompt = (
            f"ВОПРОС ПОЛЬЗОВАТЕЛЯ:\n{query}\n\nКОНТЕКСТ РЕГЛАМЕНТОВ:\n{context_text}"
        )

        # 3. DLP-проверка для внешней границы
        dlp_scan = self.dlp.evaluate_for_cloud(
            text=prompt,
            access_levels=[r.chunk.access_level for r in results],
        )
        state.dlp_blocked = dlp_scan.blocked_for_cloud
        state.dlp_reasons = dlp_scan.block_reasons
        state.trace.append(
            f"dlp -> blocked={dlp_scan.blocked_for_cloud}, redactions={dlp_scan.redacted_counts}"
        )

        # 4. Генерация (локально в Ollama; при необходимости — фолбэк при разрешении DLP)
        try:
            raw_obj = _call_local_ollama(prompt=prompt, model=self.local_model)
            parsed = RagAnswer.model_validate(raw_obj)
            parsed.used_backend = "local_ollama"
            state.trace.append(f"generate -> local ({self.local_model})")
        except Exception as exc:
            state.trace.append(f"local_error -> {type(exc).__name__}: {exc}")
            if allow_cloud_fallback and not dlp_scan.blocked_for_cloud:
                cloud_obj = _call_cloud_fallback(dlp_scan.sanitized_text)
                if cloud_obj is not None:
                    parsed = RagAnswer.model_validate(cloud_obj)
                    parsed.used_backend = "cloud_fallback"
                    state.trace.append("generate -> cloud_fallback")
                else:
                    parsed = RagAnswer(
                        answer="Локальная модель недоступна, а облачный фолбэк не настроен.",
                        abstain=True,
                        abstain_reason="model_unavailable",
                        citations=[],
                        used_backend="abstain_guard",
                    )
            else:
                parsed = RagAnswer(
                    answer="Не удалось сформировать ответ локальной моделью, отправка во внешний контур ограничена политикой безопасности.",
                    abstain=True,
                    abstain_reason="local_error_or_dlp_blocked",
                    citations=[],
                    used_backend="abstain_guard",
                )

        # 5. Верификация цитат
        state.answer = _verify_citations(parsed=parsed, allowed_results=results)
        state.trace.append(
            f"verify -> abstain={state.answer.abstain}, citations={len(state.answer.citations)}"
        )
        return state


if __name__ == "__main__":
    chunks = load_and_chunk_policies()
    retriever = HybridRetriever(chunks=chunks)
    runner = RagGraphRunner(retriever=retriever, local_model=LOCAL_MODEL)

    test_cases = [
        ("Какой срок первичного ответа при инциденте P1?", "employee"),
        ("Как часто запрашивается 2FA и можно ли слать данные в облако?", "employee"),
        ("За сколько дней согласуется отпуск и командировка?", "employee"),
        ("Какая сумма суточных положена в командировке?", "employee"),
    ]

    try:
        for question, user_role in test_cases:
            print("=" * 75)
            print(f"ВОПРОС ({user_role}): {question}")
            st = runner.run(query=question, role=user_role)
            ans = st.answer
            assert ans is not None
            print(f"ABSTAIN: {ans.abstain} | BACKEND: {ans.used_backend}")
            print(f"ОТВЕТ: {ans.answer}")
            if ans.abstain_reason:
                print(f"ПРИЧИНА ОТКАЗА: {ans.abstain_reason}")
            if ans.citations:
                cits = ", ".join(f"{c.doc_id} п. {c.clause_id}" for c in ans.citations)
                print(f"ИСТОЧНИКИ: {cits}")
            print(f"TRACE: {' -> '.join(st.trace)}")
    finally:
        retriever.close()
