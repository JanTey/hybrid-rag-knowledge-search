# Подробная пошаговая инструкция для Главы 4: агентский контур, RBAC/DLP-проверки и оценка качества

Эта инструкция объясняет простым языком, как собрать и проверить верхний слой системы поверх готового гибридного поиска из Главы 3: защиту данных (`security/dlp.py`), агентский граф с управляемым отказом (`agent/graph.py`), закрытый документ и интеграционный тест (`tests/test_rbac_dlp_fallback.py`), а также автоматическую оценку качества (`eval/run_eval.py`). Структура шагов согласована с разделами Главы 4 (4.1–4.7), чтобы вам было легко сопоставлять код и текст главы.

## Что мы добавляем в Главе 4 и зачем это нужно

В Главе 3 мы научились находить нужные пункты регламентов по смыслу и словам с учётом роли пользователя. Теперь нужно сделать так, чтобы система:
1. **Не «выдумывала» ответы**, когда в регламентах нет нужных сведений (например, суммы суточных или компенсации за личный ноутбук), и честно отказывалась (`abstain = true`).
2. **Не давала сотруднику `employee` видеть закрытые документы (`strict_local_only`)**, а при сбое локальной нейросети **не отправляла секретные данные в облако** (`DLP`).
3. **Указывала реальные пункты регламентов** в ответе и **измеряла качество работы в цифрах** на наборе тестовых вопросов.

> **Перед началом убедитесь, что:**
> * вы находитесь в папке проекта (`hybrid-rag-knowledge-search`) и активировано окружение `(.venv)` (в начале строки терминала видно `(.venv)`);
> * запущен локальный сервер `Ollama` и загружены модели `bge-m3` и `corp-rag-assistant`.

---

## Шаг 1 (к разд. 4.4). Проверяем модуль защиты данных и DLP (`security/dlp.py`)

Модуль `security/dlp.py` отвечает за два защитных механизма:
* **маскирует чувствительные данные** (ключи/токены, почту, телефоны, табельные номера), заменяя их на пометки вроде `[REDACTED_EMAIL]`;
* **блокирует выгрузку в облако**, если в данных или метаданных встречается метка `strict_local_only`.

### Как проверить
Выполните в терминале:

```bash
python security/dlp.py
```

### Что должно получиться
На экране отобразятся строки с замаскированными значениями, счётчик найденных сущностей и подтверждение блокировки передачи во внешний контур для режима `strict_local_only`.

---

## Шаг 2 (к разд. 4.1 и 4.5). Настраиваем и проверяем агентский граф (`agent/graph.py`)

Файл `agent/graph.py` связывает поиск по документам, проверку DLP и обращение к локальной модели `corp-rag-assistant` через `Ollama`.

### Как проходит обработка вопроса
1. **Ранний отсев:** пустые или слишком короткие запросы (например, `?`) отклоняются сразу без вызова поиска и нейросети.
2. **Поиск с учётом роли и порога релевантности:** вызывается гибридный поиск для роли пользователя (`employee` или `security`).
3. **Проверка DLP:** оцениваются права на выгрузку и необходимость маскирования.
4. **Генерация структурированного ответа:** локальная модель `corp-rag-assistant` возвращает JSON с текстом ответа, флагом отказа `abstain`, причиной отказа `abstain_reason` и списком ссылок на пункты `citations`.
5. **Проверка цитат:** система сверяет указанные моделью пункты с теми, что реально были извлечены для роли пользователя, чтобы не пропускать выдуманные ссылки.

### Важные настройки в функции `_call_local_ollama` (`agent/graph.py`)
При первом запуске локальная модель может отвечать дольше стандартного таймаута, а при наличии нескольких релевантных пунктов важно явно попросить модель перечислить **все** подходящие источники из контекста:
* увеличьте таймаут HTTP-запроса (например, до `180.0` секунд), чтобы избежать `ReadTimeout`;
* в системном промпте укажите требование перечислять все пункты из контекста, на которые опирается ответ, а при отсутствии ответа в контексте выставлять `"abstain": true` и `"citations": []`.

### Как проверить
Запустите в терминале:

```bash
python agent/graph.py
```

Скрипт проверит несколько контрольных вопросов для роли `employee`: на вопросы по регламентам он должен дать ответ со ссылкой на пункт, а на вопрос о данных, которых нет в документах (например, о сумме суточных), — вернуть управляемый отказ (`ABSTAIN: True`).

---

## Шаг 3 (к разд. 4.2 и 4.6). Добавляем закрытый регламент и проверяем RBAC + DLP + облачный фолбэк

Чтобы проверить разграничение доступа и запрет отправки секретных материалов в резервный облачный канал (`allow_cloud_fallback=True`), добавим закрытый регламент и интеграционный тест.

### 3.1. Создаём файл `data/policies/incident_secrets.md`
Создайте файл `data/policies/incident_secrets.md` с таким содержимым:

```markdown
---
doc_id: pol-sec-003
doc_title: Регламент работы с инцидентами утечки ключей
access_level: strict_local_only
updated_at: 2026-02-10
---

## 7. Реагирование на компрометацию секретов

7.1. При обнаружении утечки токена или ключа доступа дежурный инженер по безопасности отзывает ключ в течение 10 минут и фиксирует инцидент для сотрудника `tab-40912` (`sec-lead@corp.local`).
7.2. Материалы данного регламента относятся к уровню `strict_local_only` и обрабатываются исключительно в локальном контуре.
```

### 3.2. Создаём интеграционный тест `tests/test_rbac_dlp_fallback.py`
Создайте файл `tests/test_rbac_dlp_fallback.py`:

```python
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent import graph as graph_module
from agent.graph import RagGraphRunner
from ingestion.chunker import load_and_chunk_policies
from retrieval.hybrid_search import HybridRetriever
from security.dlp import DlpFilter


def main() -> None:
    chunks = load_and_chunk_policies()
    retriever = HybridRetriever(chunks=chunks)
    runner = RagGraphRunner(
        retriever=retriever,
        dlp=DlpFilter(),
        local_model=graph_module.LOCAL_MODEL,
    )

    query = "Какой регламент при утечке ключа доступа и strict_local_only?"

    try:
        # 1. Роль employee не должна видеть документы уровня strict_local_only
        emp_state = runner.run(query=query, role="employee", allow_cloud_fallback=True)
        emp_levels = [r.chunk.access_level for r in emp_state.results]
        print("=== 1. RBAC (role='employee') ===")
        print("Найдены чанки:", [r.chunk.chunk_id for r in emp_state.results])
        print("Уровни доступа:", emp_levels)
        assert "strict_local_only" not in emp_levels, "Ошибка RBAC: employee увидел strict_local_only!"

        # 2. Роль security видит strict_local_only, но при сбое локальной модели
        # резервный облачный вызов должен быть заблокирован DLP
        original_local_call = graph_module._call_local_ollama
        original_cloud_call = graph_module._call_cloud_fallback
        cloud_called = False

        def failing_local_call(*args, **kwargs):
            raise RuntimeError("Simulated local Ollama failure")

        def spy_cloud_call(*args, **kwargs):
            nonlocal cloud_called
            cloud_called = True
            return {
                "answer": "Cloud fallback should not be reached",
                "abstain": False,
                "abstain_reason": None,
                "citations": [],
            }

        graph_module._call_local_ollama = failing_local_call
        graph_module._call_cloud_fallback = spy_cloud_call
        try:
            sec_state = runner.run(
                query=query,
                role="security",
                allow_cloud_fallback=True,
            )
        finally:
            graph_module._call_local_ollama = original_local_call
            graph_module._call_cloud_fallback = original_cloud_call

        sec_levels = [r.chunk.access_level for r in sec_state.results]
        print("\n=== 2. RBAC + DLP + Cloud Fallback (role='security', allow_cloud_fallback=True) ===")
        print("Найдены чанки:", [r.chunk.chunk_id for r in sec_state.results])
        print("Уровни доступа:", sec_levels)
        print("DLP blocked:", sec_state.dlp_blocked, sec_state.dlp_reasons)
        print("Cloud fallback вызван:", cloud_called)
        print("Итоговый backend / abstain:", sec_state.answer.used_backend, sec_state.answer.abstain)

        assert "strict_local_only" in sec_levels, "Ошибка RBAC: security не увидел strict_local_only!"
        assert sec_state.dlp_blocked is True, "Ошибка DLP: strict_local_only не заблокировал экспорт!"
        assert cloud_called is False, "Ошибка безопасности: облачный фолбэк был вызван несмотря на DLP!"
        assert sec_state.answer.abstain is True

        print("\nВсе проверки RBAC + DLP + Cloud Fallback пройдены успешно!")
    finally:
        retriever.close()


if __name__ == "__main__":
    main()
```

### Как проверить
Запустите в терминале:

```bash
python tests/test_rbac_dlp_fallback.py
```

Убедитесь, что скрипт завершился сообщением об успешном прохождении всех проверок.

---

## Шаг 4 (к разд. 4.7). Запускаем оценку качества поиска и агента (`eval/run_eval.py`)

Скрипт `eval/run_eval.py` проверяет работу системы на **11 контрольных кейсах (`EVAL_CASES`)**: прямых вопросах, перефразированиях без точных терминов, кросс-документных вопросах, запросах без ответа в базе, коротком некорректном запросе (`?`) и проверках ролей `employee` / `security`.

### 4.1. Создаём файл `eval/run_eval.py`

```python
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

        if not case.should_abstain and case.expected_chunk_ids:
            expected_docs_clauses = {
                (cid.split(":")[0], cid.split(":")[1]) for cid in case.expected_chunk_ids
            }
            actual_docs_clauses = {(c.doc_id, c.clause_id) for c in ans.citations}
            cit_recall = len(expected_docs_clauses & actual_docs_clauses) / len(expected_docs_clauses)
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
                "citation_recall": round(cit_recall, 4) if cit_recall is not None else None,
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
    runner = RagGraphRunner(retriever=retriever, dlp=DlpFilter(), local_model=LOCAL_MODEL)

    try:
        ret_summary = evaluate_retrievers(retriever=retriever, cases=EVAL_CASES, top_k=3)
        agent_summary = evaluate_agent(runner=runner, cases=EVAL_CASES, run_llm=run_llm)

        report = {
            "retrieval_metrics_top3": ret_summary,
            "agent_metrics": agent_summary,
        }

        out_path = Path("eval/eval_report.json")
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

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
```

### 4.2. Как запустить оценку
* Быстрая проверка только поиска без обращения к нейросети:
```bash
python eval/run_eval.py --no-llm
```
* Полный прогон с генерацией ответов и сохранением отчёта в `eval/eval_report.json`:
```bash
python eval/run_eval.py
```

---

## Частые проблемы и как их быстро понять

| Что произошло в терминале | Что это значит | Что сделать |
| :--- | :--- | :--- |
| `ReadTimeout` при вызове `agent/graph.py` | Локальная модель не успела ответить за заданный таймаут | Увеличьте таймаут в `_call_local_ollama` и убедитесь, что сервер `Ollama` запущен |
| `ABSTAIN: True` на вопросе про суточные или личный ноутбук | Ожидаемое поведение: в документах нет этих сведений, и система отказывается выдумывать | Исправлять не нужно — это проверка защиты от галлюцинаций |
| `strict_local_only` не находится для роли `security` | Отсутствует `data/policies/incident_secrets.md` или нарушен формат YAML-шапки (`---`) | Проверьте наличие файла и заголовка метаданных, затем перезапустите скрипт |
| `No module named ...` при запуске | Команда запущена не из корня репозитория или не активировано окружение `(.venv)` | Перейдите в корень проекта и активируйте `.venv` |

---

## Итоговый чек-лист Главы 4

* Проверена работа модуля `security/dlp.py` (маскирование чувствительных данных и блокировка выгрузки для `strict_local_only`).
* Настроен и проверен агентский граф `agent/graph.py` с управляемым отказом и верификацией цитат.
* Добавлен закрытый регламент `data/policies/incident_secrets.md` и проверена связка `RBAC + DLP + Cloud Fallback` в `tests/test_rbac_dlp_fallback.py`.
* Запущен бенчмарк из 11 кейсов в `eval/run_eval.py` и сформирован отчёт `eval/eval_report.json` для перехода к анализу в Главе 5.