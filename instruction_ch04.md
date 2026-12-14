# Подробная пошаговая инструкция: что было сделано и как всё повторить с нуля

Эта инструкция написана простым языком для человека, который только начинает работать с проектами на Python, терминалом и языковыми моделями. Она объясняет, зачем нужен каждый шаг, и содержит весь необходимый код, чтобы вы могли воспроизвести проделанную работу на своём компьютере.

---

## Что мы вообще создали и зачем это нужно

Представьте большую компанию, где есть десятки внутренних документов (регламентов): правила работы при сбоях, политика безопасности, инструкции по отпускам и командировкам, а также закрытые документы только для службы безопасности.

Обычный поиск по словам часто не находит нужное, если пользователь сформулировал вопрос своими словами, а обычная нейросеть может «выдумать» ответ или случайно показать закрытый документ не тому сотруднику.

Мы собрали и проверили **корпоративную систему умного поиска и ответов (RAG — Retrieval-Augmented Generation)**, которая умеет:
1. **Искать по документам двумя способами сразу** (по смыслу и по точным словам) и учитывать роль пользователя (**RBAC** — разграничение прав доступа).
2. **Защищать данные** (**DLP** — маскирует пароли, ключи, почту, телефоны и табельные номера, а также запрещает отправлять сверхсекретные документы во внешнее облако).
3. **Отвечать строго по документам с указанием пунктов** и честно говорить «я не знаю» (**abstain** — управляемый отказ), если в документах нет ответа на вопрос.
4. **Автоматически измерять качество работы** на наборе тестовых вопросов и сохранять отчёт.

---

## Что должно быть установлено до начала работы

Перед повторением шагов убедитесь, что у вас есть:
* **Папка с проектом** (`hybrid-rag-knowledge-search`) и уже настроенное виртуальное окружение Python (`.venv`).
* **Запущенный локальный сервер Ollama** с установленными моделями:
  * модель генерации ответов: `corp-rag-assistant` (на базе `qwen3.5:9b`);
  * модель для превращения текста в векторы (числовые списки смысла): `bge-m3`.
* **Запущенная база векторного поиска Qdrant** (с ней работает модуль поиска `HybridRetriever`).

> **Как понять, что вы в правильной папке в терминале?**
> В начале строки терминала должен отображаться путь к папке проекта и пометка `(.venv)`, например:
> `(.venv) ... hybrid-rag-knowledge-search %`

---

## Шаг 1. Проверяем работу модуля защиты данных (DLP)

Модуль `security/dlp.py` отвечает за два важных дела:
* **маскирует чувствительные данные** (почту, телефон, табельный номер сотрудника, секретные ключи), заменяя их на пометки вроде `[REDACTED_EMAIL]`;
* **блокирует отправку в облако**, если данные помечены как `strict_local_only` (только для локального контура).

### Как проверить
Откройте терминал в папке проекта при включённом `(.venv)` и выполните команду:

```bash
python security/dlp.py
```

### Что должно получиться
На экране появятся строки с замаскированными данными, счётчик замен (`secret_key`, `email`, `phone`, `employee_id`) и сообщение о том, что отправка в облако заблокирована для режима `strict_local_only`.

---

## Шаг 2. Настраиваем и проверяем главный «мозг» системы — агентский граф (`agent/graph.py`)

Файл `agent/graph.py` соединяет воедино поиск по документам, проверку безопасности DLP и обращение к локальной нейросети через Ollama.

### Как это работает по шагам внутри программы
1. **Проверка запроса:** если пользователь ввёл пустую строку или 1 символ (например, `?`), система сразу вежливо отказывается без лишних вычислений.
2. **Поиск по документам:** вызывается гибридный поиск с учётом роли пользователя (например, `employee`).
3. **Проверка DLP:** система смотрит, нет ли в найденных фрагментах запрета на отправку в облако (`strict_local_only`) и нужно ли маскировать данные.
4. **Генерация ответа через Ollama:** локальная модель `corp-rag-assistant` получает вопрос и найденные отрывки регламентов и возвращает ответ в строгом формате **JSON** (сам текст ответа, флаг отказа `abstain` и список источников `citations` — документ и номер пункта).
5. **Проверка цитат:** программа проверяет, действительно ли указанные моделью пункты были найдены в документах, чтобы нейросеть не выдумывала ссылки.

### Усиление системного промпта и таймаута в `agent/graph.py`
Чтобы локальная модель не падала по таймауту при первом запуске и перечисляла **все** пункты контекста, на которые опирается ответ (а не ограничивалась одним), в функции `_call_local_ollama` файла `agent/graph.py` следует увеличить `timeout` до `180.0` секунд и обновить `payload` следующим образом:

```python
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "think": False,
        "options": {"temperature": 0.1, "num_ctx": 4096},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Ты корпоративный RAG-ассистент. Отвечай строго на основе переданного "
                    "КОНТЕКСТА регламентов. Не придумывай факты, суммы, сроки и правила, "
                    "которых нет в КОНТЕКСТЕ.\n"
                    "Правила цитирования:\n"
                    "1. В поле \"citations\" обязательно перечисли ВСЕ документы и пункты из КОНТЕКСТА, "
                    "на которые опирается твой ответ (если использованы два или три пункта — укажи все, "
                    "не ограничивайся одним).\n"
                    "2. Каждый элемент в \"citations\" должен точно соответствовать заголовку источника "
                    "из КОНТЕКСТА (doc_id, doc_title, clause_id).\n"
                    "3. Если ответа в КОНТЕКСТЕ нет — выставь \"abstain\": true, \"citations\": [] "
                    "и укажи причину в \"abstain_reason\".\n\n"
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
```

### Как проверить
Запустите в терминале:

```bash
python agent/graph.py
```

Скрипт прогонит 4 контрольных вопроса для роли `employee`:
1. Про срок первичного ответа при инциденте P1 (ответит про 15 минут и укажет источник `pol-inc-001 п. 1.1`).
2. Про частоту 2FA и отправку данных в облако (ответит и зафиксирует блокировку/правила для облака).
3. Про согласование отпуска и командировки (сопоставит оба регламента).
4. Про сумму суточных в командировке (поскольку в наших регламентах этой суммы нет, сработает `ABSTAIN: True` — честный отказ вместо выдумки).

---

## Шаг 3. Добавляем закрытый документ и проверяем права доступа (RBAC) и запрет облачного фолбэка

Чтобы убедиться, что обычный сотрудник (`employee`) не видит секретные инструкции, а сотрудник безопасности (`security`) видит их, но **не может** отправить их в облачный резервный канал (`allow_cloud_fallback=True`), создадим закрытый документ и отдельный интеграционный тест.

### 3.1. Создаём закрытый регламент (`data/policies/incident_secrets.md`)
Создайте файл `data/policies/incident_secrets.md` со следующим содержимым:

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

Обратите внимание на шапку в начале файла (между `---`): там указан уровень доступа `access_level: strict_local_only`.

### 3.2. Создаём проверочный скрипт (`tests/test_rbac_dlp_fallback.py`)
Создайте папку `tests/` и файл `tests/test_rbac_dlp_fallback.py` с таким кодом:

```python
from __future__ import annotations

from pathlib import Path
import sys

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
        # 1. RBAC: роль employee не должна видеть strict_local_only
        emp_state = runner.run(query=query, role="employee", allow_cloud_fallback=True)
        emp_levels = [r.chunk.access_level for r in emp_state.results]
        print("=== 1. RBAC (role='employee') ===")
        print("Найдены чанки:", [r.chunk.chunk_id for r in emp_state.results])
        print("Уровни доступа:", emp_levels)
        assert "strict_local_only" not in emp_levels, "Ошибка RBAC: employee увидел strict_local_only!"

        # 2. RBAC + DLP + Cloud Fallback: роль security видит strict_local_only,
        # но при сбое локальной модели облачный фолбэк должен быть заблокирован DLP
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

Скрипт проверит два сценария:
* **Сценарий 1 (`role="employee"`):** в найденных документах **нет** `strict_local_only` — права доступа отсекают закрытый файл ещё на этапе поиска.
* **Сценарий 2 (`role="security"`, `allow_cloud_fallback=True`):** закрытый документ `pol-sec-003` **находится**, но при искусственном сбое локальной модели DLP блокирует выход в облачный резервный канал (`DLP blocked: True`, `Cloud fallback вызван: False`).

---

## Шаг 4. Запускаем оценку качества поиска и отказов (`eval/run_eval.py`)

Чтобы измерить качество работы системы объективно, создадим папку `eval/` и скрипт `eval/run_eval.py` с набором из **11 контрольных кейсов (`EVAL_CASES`)**, куда входят:
* прямые вопросы по регламентам;
* перефразированные вопросы (написанные другими словами, без точных терминов из текста);
* вопросы сразу по двум разным документам;
* вопросы, на которых нет ответа в базе (сумма суточных, компенсация за личный ноутбук);
* некорректный короткий запрос (`?`);
* проверки прав доступа для ролей `employee` и `security`.

### 4.1. Код скрипта `eval/run_eval.py`
Создайте файл `eval/run_eval.py`:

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
1. **Быстрая проверка только поиска** (без обращения к нейросети, занимает пару секунд):

```bash
python eval/run_eval.py --no-llm
```

2. **Полная проверка** (поиск + ответы нейросети + замер времени и сохранение подробного отчёта в `eval/eval_report.json`):

```bash
python eval/run_eval.py
```

### Какие метрики вы увидите в результате
* **Поиск (`top_k = 3`):**
  * `hybrid_rrf`: `hit@3 = 1.0`, `recall@3 = 0.9286`, `mrr@3 = 0.9286`;
  * `vector_only`: `hit@3 = 1.0`, `recall@3 = 0.8571`, `mrr@3 = 1.0`;
  * `bm25_only`: `hit@3 = 0.8571`, `recall@3 = 0.8571`, `mrr@3 = 0.8571`.
* **Агент и управляемый отказ (`11` кейсов):**
  * `abstain_accuracy = 1.0` (4 из 4 ожидаемых отказов выполнены без единой ошибки, `false_abstains = 0`, `false_answers = 0`);
  * `mean_citation_recall = 0.7143`;
  * `mean_latency_ms = 4134.8` мс.

---

## Частые проблемы и как их быстро понять

| Что произошло в терминале | Что это значит | Что сделать |
| :--- | :--- | :--- |
| `ReadTimeout: timed out` в трассировке `agent/graph.py` | Локальная модель в Ollama не успела ответить за заданный таймаут | Увеличьте `timeout` в `_call_local_ollama` до `180.0` и убедитесь, что Ollama запущена |
| `ABSTAIN: True` на вопросе про суточные или личный ноутбук | Это **нормальное поведение** — в документах нет этих данных, и система честно отказывается выдумывать | Ничего исправлять не нужно: так проверяется защита от галлюцинаций |
| `strict_local_only` не находится даже для `security` | Возможно, файл `data/policies/incident_secrets.md` ещё не создан или неверно оформлена шапка `---` | Проверьте наличие файла и корректность YAML-шапки, перезапустите скрипт |
| `No module named ...` при запуске | Команда запущена не из корня проекта или не активировано виртуальное окружение `(.venv)` | Перейдите в папку `hybrid-rag-knowledge-search` и активируйте `.venv` |

---

## Итоговый чек-лист: что вы сделали

* Проверили маскирование чувствительных данных и запрет отправки в облако в `security/dlp.py`.
* Настроили и проверили агентский контур ответов, цитирования и управляемого отказа в `agent/graph.py`.
* Добавили закрытый регламент `data/policies/incident_secrets.md` и проверили совместную работу RBAC, DLP и блокировки облачного фолбэка в `tests/test_rbac_dlp_fallback.py`.
* Настроили и запустили оценку качества на 11 кейсах в `eval/run_eval.py`, получив отчёт в `eval/eval_report.json`.