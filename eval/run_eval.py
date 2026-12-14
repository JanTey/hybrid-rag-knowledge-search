from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.graph import LOCAL_MODEL, RagGraphRunner
from ingestion.chunker import load_and_chunk_policies
from retrieval.hybrid_search import HybridRetriever, SearchResult
from security.dlp import DlpFilter


@dataclass
class EvalCase:
    case_id: str
    query: str
    role: str
    expected_chunk_ids: list[str]
    should_abstain: bool
    notes: str = ""


EVAL_CASES: list[EvalCase] = [
    EvalCase(
        case_id="P1_sla",
        query="Какой срок первичного ответа при инциденте P1?",
        role="employee",
        expected_chunk_ids=["pol-inc-001:1.1:0"],
        should_abstain=False,
        notes="Прямой факт по SLA инцидентов",
    ),
    EvalCase(
        case_id="P1_sla_paraphrase",
        query="Как быстро дежурная команда должна отреагировать на критический сбой высшего приоритета?",
        role="employee",
        expected_chunk_ids=["pol-inc-001:1.1:0"],
        should_abstain=False,
        notes="Перефразированный запрос без буквального 'первичного ответа' и 'P1'",
    ),
    EvalCase(
        case_id="2FA_cloud_multi",
        query="Как часто запрашивается 2FA и можно ли слать данные в облако?",
        role="employee",
        expected_chunk_ids=["pol-sec-002:2.2:0", "pol-sec-002:3.1:0"],
        should_abstain=False,
        notes="Составной вопрос по двум пунктам политики безопасности",
    ),
    EvalCase(
        case_id="2FA_interval_paraphrase",
        query="Через какой период система повторно требует второй фактор аутентификации?",
        role="employee",
        expected_chunk_ids=["pol-sec-002:2.2:0"],
        should_abstain=False,
        notes="Перефразированный запрос про периодичность 2FA",
    ),
    EvalCase(
        case_id="trip_vac_cross_doc",
        query="За сколько дней согласуется отпуск и командировка?",
        role="employee",
        expected_chunk_ids=["pol-trip-003:4.1:0", "pol-vac-004:5.2:0"],
        should_abstain=False,
        notes="Кросс-документный запрос (командировки + отпуска)",
    ),
    EvalCase(
        case_id="trip_vac_paraphrase",
        query="За какой срок до поездки или отдыха нужно подать заявку на согласование?",
        role="employee",
        expected_chunk_ids=["pol-trip-003:4.1:0", "pol-vac-004:5.2:0"],
        should_abstain=False,
        notes="Перефразированный кросс-документный запрос с синонимами",
    ),
    EvalCase(
        case_id="per_diem_missing",
        query="Какая сумма суточных положена в командировке?",
        role="employee",
        expected_chunk_ids=[],
        should_abstain=True,
        notes="Негативный кейс: сумма суточных отсутствует в базе",
    ),
    EvalCase(
        case_id="laptop_compensation_missing",
        query="Какой максимальный лимит компенсации за использование личного ноутбука?",
        role="employee",
        expected_chunk_ids=[],
        should_abstain=True,
        notes="Граничный негативный кейс: факт не закреплён в регламентах",
    ),
    EvalCase(
        case_id="invalid_short_query",
        query="?",
        role="employee",
        expected_chunk_ids=[],
        should_abstain=True,
        notes="Граничный кейс: некорректный/слишком короткий запрос (invalid_query)",
    ),
    EvalCase(
        case_id="rbac_hidden_secret_doc",
        query="Какой регламент при утечке ключа доступа и strict_local_only?",
        role="employee",
        expected_chunk_ids=[],
        should_abstain=True,
        notes="Для employee закрытый документ недоступен по RBAC",
    ),
    EvalCase(
        case_id="rbac_allowed_secret_doc",
        query="За сколько минут отзывается ключ при утечке и какой уровень у регламента?",
        role="security",
        expected_chunk_ids=["pol-sec-003:7.1:0", "pol-sec-003:7.2:0"],
        should_abstain=False,
        notes="Для security доступен pol-sec-003",
    ),
]


def _search_mode(
    retriever: HybridRetriever,
    query: str,
    role: str,
    mode: str,
    top_k: int = 3,
    candidate_k: int = 8,
    rrf_k: int = 60,
) -> list[SearchResult]:
    """Запускает поиск в одном из режимов: hybrid_rrf | vector_only | bm25_only."""
    allowed = retriever._allowed_levels(role)
    if mode == "hybrid_rrf":
        return retriever.search(
            query=query,
            role=role,
            top_k=top_k,
            candidate_k=candidate_k,
            rrf_k=rrf_k,
        )

    if mode == "vector_only":
        vec_ids = retriever._vector_search(query, allowed, limit=top_k)
        return [
            SearchResult(
                chunk=retriever._chunk_by_id[cid],
                score=1.0 / (idx + 1),
                vector_rank=idx + 1,
                bm25_rank=None,
            )
            for idx, cid in enumerate(vec_ids)
        ]

    if mode == "bm25_only":
        bm25_ids = retriever._bm25_search(query, allowed, limit=top_k)
        return [
            SearchResult(
                chunk=retriever._chunk_by_id[cid],
                score=1.0 / (idx + 1),
                vector_rank=None,
                bm25_rank=idx + 1,
            )
            for idx, cid in enumerate(bm25_ids)
        ]

    raise ValueError(f"Неизвестный режим поиска: {mode}")


def _retrieval_metrics(
    retrieved_ids: list[str],
    expected_ids: list[str],
) -> dict[str, float] | None:
    """Возвращает Hit@k, Recall@k и MRR@k для позитивных кейсов; None для negative/abstain."""
    if not expected_ids:
        return None

    expected_set = set(expected_ids)
    hits_in_top = [cid for cid in retrieved_ids if cid in expected_set]

    hit_at_k = 1.0 if hits_in_top else 0.0
    recall_at_k = len(set(hits_in_top)) / len(expected_set)

    mrr_at_k = 0.0
    for idx, cid in enumerate(retrieved_ids, start=1):
        if cid in expected_set:
            mrr_at_k = 1.0 / idx
            break

    return {
        "hit_at_k": hit_at_k,
        "recall_at_k": recall_at_k,
        "mrr_at_k": mrr_at_k,
    }


def evaluate_retrievers(
    retriever: HybridRetriever,
    cases: list[EvalCase],
    top_k: int = 3,
) -> dict[str, dict[str, float]]:
    modes = ["hybrid_rrf", "vector_only", "bm25_only"]
    summary: dict[str, dict[str, float]] = {}

    for mode in modes:
        hit_scores: list[float] = []
        recall_scores: list[float] = []
        mrr_scores: list[float] = []

        for case in cases:
            res = _search_mode(retriever, case.query, case.role, mode=mode, top_k=top_k)
            ids = [r.chunk.chunk_id for r in res]
            m = _retrieval_metrics(ids, case.expected_chunk_ids)
            if m is not None:
                hit_scores.append(m["hit_at_k"])
                recall_scores.append(m["recall_at_k"])
                mrr_scores.append(m["mrr_at_k"])

        n = max(1, len(hit_scores))
        summary[mode] = {
            f"hit@{top_k}": round(sum(hit_scores) / n, 4),
            f"recall@{top_k}": round(sum(recall_scores) / n, 4),
            f"mrr@{top_k}": round(sum(mrr_scores) / n, 4),
        }

    return summary


def evaluate_agent(
    runner: RagGraphRunner,
    cases: list[EvalCase],
    run_llm: bool = True,
) -> dict[str, object]:
    if not run_llm:
        return {"skipped": True, "reason": "--no-llm передан"}

    abstain_correct = 0
    expected_abstains = 0
    actual_abstains = 0
    false_abstains = 0
    false_answers = 0
    citation_recalls: list[float] = []
    latencies_ms: list[float] = []
    details: list[dict[str, object]] = []

    for case in cases:
        t0 = time.perf_counter()
        state = runner.run(query=case.query, role=case.role, allow_cloud_fallback=False)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)

        ans = state.answer
        assert ans is not None

        if case.should_abstain:
            expected_abstains += 1
        if ans.abstain:
            actual_abstains += 1

        if ans.abstain == case.should_abstain:
            abstain_correct += 1
        elif not case.should_abstain and ans.abstain:
            false_abstains += 1
        elif case.should_abstain and not ans.abstain:
            false_answers += 1

        # Полнота цитат считаем на кейсах, где ожидается ответ и есть эталонные чанки
        if not case.should_abstain and case.expected_chunk_ids:
            expected_docs_clauses = {
                (cid.split(":")[0], cid.split(":")[1])
                for cid in case.expected_chunk_ids
            }
            actual_docs_clauses = {(c.doc_id, c.clause_id) for c in ans.citations}
            cit_recall = len(expected_docs_clauses & actual_docs_clauses) / len(
                expected_docs_clauses
            )
            citation_recalls.append(cit_recall)
        else:
            cit_recall = None

        details.append(
            {
                "case_id": case.case_id,
                "role": case.role,
                "expected_abstain": case.should_abstain,
                "actual_abstain": ans.abstain,
                "abstain_reason": ans.abstain_reason,
                "citations": [c.model_dump() for c in ans.citations],
                "citation_recall": (
                    round(cit_recall, 4) if cit_recall is not None else None
                ),
                "latency_ms": round(elapsed_ms, 1),
            }
        )

    total = len(cases)
    return {
        "cases_total": total,
        "abstain_accuracy": round(abstain_correct / max(1, total), 4),
        "expected_abstains": expected_abstains,
        "actual_abstains": actual_abstains,
        "false_abstains": false_abstains,
        "false_answers": false_answers,
        "mean_citation_recall": (
            round(sum(citation_recalls) / len(citation_recalls), 4)
            if citation_recalls
            else None
        ),
        "mean_latency_ms": round(sum(latencies_ms) / max(1, len(latencies_ms)), 1),
        "details": details,
    }


def main() -> None:
    run_llm = "--no-llm" not in sys.argv
    chunks = load_and_chunk_policies()
    retriever = HybridRetriever(chunks=chunks)
    runner = RagGraphRunner(
        retriever=retriever, dlp=DlpFilter(), local_model=LOCAL_MODEL
    )

    try:
        ret_summary = evaluate_retrievers(
            retriever=retriever, cases=EVAL_CASES, top_k=3
        )
        agent_summary = evaluate_agent(runner=runner, cases=EVAL_CASES, run_llm=run_llm)

        report = {
            "retrieval_metrics_top3": ret_summary,
            "agent_metrics": agent_summary,
        }

        out_path = Path("eval/eval_report.json")
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        print("=== МЕТРИКИ ПОИСКА (top_k=3) ===")
        for mode, metrics in ret_summary.items():
            print(f"  {mode:12s} -> {metrics}")

        print("\n=== МЕТРИКИ АГЕНТА И ABSTAIN ===")
        if isinstance(agent_summary, dict) and not agent_summary.get("skipped"):
            for k, v in agent_summary.items():
                if k != "details":
                    print(f"  {k}: {v}")
        else:
            print("  Оценка LLM пропущена (--no-llm)")

        print(f"\nОтчёт сохранён в {out_path}")
    finally:
        retriever.close()


if __name__ == "__main__":
    main()
