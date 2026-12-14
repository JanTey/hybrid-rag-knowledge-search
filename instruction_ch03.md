# Подробная пошаговая инструкция для Главы 3: подготовка среды, моделей и гибридного поиска

Эта инструкция объясняет простым языком, как с нуля подготовить рабочее окружение, установить локальные нейросети, запустить базу данных для поиска по смыслу и собрать базовые модули чтения регламентов (`ingestion/chunker.py`) и гибридного поиска (`retrieval/hybrid_search.py`).

---

## Что мы создаём на этапе Главы 3 и зачем это нужно

Прежде чем строить сложного ИИ-агента с проверками безопасности (Глава 4), нужно заложить фундамент системы:
1. **Изолированное окружение Python (`.venv`)** — чтобы все библиотеки проекта устанавливались в одну папку и не конфликтовали с другими программами на компьютере.
2. **Локальный сервер нейросетей (`Ollama`)** — чтобы языковая модель и модель поиска работали прямо на вашем компьютере без отправки корпоративных документов в интернет.
3. **Два механизма поиска в `HybridRetriever`:**
   * **Векторный поиск (`Qdrant` + `bge-m3`)** — переводит текст в наборы чисел (векторы) и находит фрагменты **по смыслу**, даже если пользователь написал запрос другими словами.
   * **Лексический поиск (`BM25`)** — ищет **по точным словам, кодам и аббревиатурам** (например, `P1`, `2FA`, номера пунктов `1.1`).
   * **Объединение результатов (`RRF` — Reciprocal Rank Fusion)** — склеивает оба списка в один так, чтобы наверх попадали самые точные и осмысленные фрагменты.
4. **Умный нарезчик документов (`ingestion/chunker.py`)** — читает файлы регламентов, считывает их паспорт (название, ID, уровень доступа) и аккуратно режет текст именно по пунктам (`1.1`, `1.2` и т.д.), а не обрывает предложения посередине.

---

## Шаг 1. Создаём структуру папок и виртуальное окружение Python

### 1.1. Создаём папку проекта и подпапки
Откройте приложение **Терминал** (Terminal) и выполните команды по очереди:

```bash
mkdir -p hybrid-rag-knowledge-search
cd hybrid-rag-knowledge-search
mkdir -p data/policies ingestion retrieval security agent tests eval
```

Теперь у вас внутри `hybrid-rag-knowledge-search` есть аккуратная структура каталогов:
* `data/policies` — сюда кладём текстовые файлы корпоративных регламентов (`.md`);
* `ingestion` — код для чтения и нарезки документов;
* `retrieval` — код для гибридного поиска.

### 1.2. Создаём и включаем виртуальное окружение (`.venv`)
Чтобы не засорять системный Python, создадим отдельное окружение внутри папки проекта:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

> **Как проверить, что всё сработало?**
> В начале строки в терминале появится надпись `(.venv)`. Это значит, что окружение активно. Каждый раз, когда вы открываете новое окно терминала для работы с проектом, нужно заходить в папку проекта и выполнять `source .venv/bin/activate`.

### 1.3. Устанавливаем нужные библиотеки Python
Создайте в корне проекта файл `requirements.txt` со следующим списком пакетов:

```text
qdrant-client>=1.12.0
rank-bm25>=0.2.2
pydantic>=2.9.0
httpx>=0.27.0
pyyaml>=6.0.2
```

Установите их одной командой:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## Шаг 2. Устанавливаем и настраиваем локальные нейросети (Ollama)

Для работы системы нужны две модели:
* **`bge-m3`** — превращает текст регламентов и вопросы пользователей в векторы (числовые представления смысла) на русском и английском языках.
* **`qwen3.5:9b`** (на её основе мы создаём кастомную модель **`corp-rag-assistant`**) — читает найденные отрывки и формулирует ответ.

### 2.1. Установка Ollama и загрузка базовых моделей
1. Скачайте и установите **Ollama** с официального сайта (`ollama.com`) или через Homebrew на macOS (`brew install ollama`).
2. Запустите фоновый сервер Ollama (если приложение ещё не запущено):
   ```bash
   ollama serve
   ```
   *(Оставьте это окно терминала открытым или откройте новую вкладку терминала для следующих команд.)*
3. Скачайте модель для векторов и базовую языковую модель:
   ```bash
   ollama pull bge-m3
   ollama pull qwen3.5:9b
   ```

### 2.2. Создаём настроенную модель `corp-rag-assistant`
Чтобы модель отвечала сухо, точно, без лишней «воды» и строго по документам, создайте в корне проекта файл `Modelfile`:

```dockerfile
FROM qwen3.5:9b
PARAMETER temperature 0.1
PARAMETER num_ctx 4096
SYSTEM """
Ты корпоративный RAG-ассистент. Отвечай строго на основе переданного контекста регламентов. Не придумывай факты, суммы и сроки, которых нет в тексте.
"""
```

Соберите локальную модель командой:

```bash
ollama create corp-rag-assistant -f Modelfile
```

Проверьте, что обе модели появились в списке:

```bash
ollama list
```

В выводе должны отображаться `bge-m3` и `corp-rag-assistant`.

---

## Шаг 3. Подготавливаем тестовые корпоративные регламенты (`data/policies/`)

Каждый регламент хранится в формате Markdown (`.md`) и начинается с **YAML-шапки** (блока между тремя дефисами `---`), где записаны метаданные документа:
* `doc_id` — уникальный код документа;
* `doc_title` — человекочитаемое название;
* `access_level` — уровень секретности (`public_internal`, `masked_allowed` или `strict_local_only`);
* `updated_at` — дата обновления.

Создайте в папке `data/policies/` базовые регламенты:

### 1) `data/policies/incidents.md`
```markdown
---
doc_id: pol-inc-001
doc_title: Регламент управления инцидентами
access_level: public_internal
updated_at: 2026-01-15
---

## 1. Классификация и сроки реакции

1.1. Первичный ответ при инциденте P1 требуется в течение 15 минут с момента регистрации.
1.2. При инциденте P2 первичный ответ предоставляется в течение 1 часа в рабочее время.
1.3. Эскалация критического сбоя P1 руководителю дежурной смены выполняется не позднее 30 минут с момента обнаружения.
```

### 2) `data/policies/security_2fa.md`
```markdown
---
doc_id: pol-sec-002
doc_title: Политика информационной безопасности и 2FA
access_level: masked_allowed
updated_at: 2026-01-20
---

## 2. Двухфакторная аутентификация (2FA)

2.1. Использование 2FA обязательно для всех сотрудников при входе в корпоративные сервисы и VPN.
2.2. Повторный запрос подтверждения 2FA происходит каждые 14 календарных дней или при смене устройства/IP-подсети.

## 3. Передача данных во внешние сервисы

3.1. Передача данных во внешние облачные сервисы запрещается для персональных данных, секретов, ключей доступа и документов с пометкой strict_local_only без предварительного обезличивания/маскирования.
```

### 3) `data/policies/business_trips.md`
```markdown
---
doc_id: pol-trip-003
doc_title: Регламент служебных командировок
access_level: public_internal
updated_at: 2026-01-10
---

## 4. Оформление и отчётность по командировкам

4.1. Служебная командировка согласуется с руководителем подразделения не позднее чем за 3 рабочих дня до начала поездки.
4.2. Авансовый отчёт по итогам командировки сдаётся в бухгалтерию в течение 3 рабочих дней после возвращения.
```

### 4) `data/policies/vacations.md`
```markdown
---
doc_id: pol-vac-004
doc_title: Регламент предоставления отпусков
access_level: public_internal
updated_at: 2026-01-12
---

## 5. Планирование и согласование отпусков

5.1. Ежегодный оплачиваемый отпуск предоставляется в соответствии с утверждённым графиком отпусков.
5.2. Заявление на плановый отпуск подаётся не менее чем за 14 календарных дней до предполагаемой даты начала.
```

---

## Шаг 4. Реализуем модуль загрузки и нарезки документов (`ingestion/chunker.py`)

Этот модуль читает все `.md`-файлы из `data/policies/`, разбирает YAML-шапку и делит текст строго по номерам пунктов (`1.1`, `1.2`, `2.1` и т.д.). Каждому кусочку (чанку) присваивается понятный идентификатор вида `pol-inc-001:1.1:0`.

Создайте файл `ingestion/chunker.py`:

```python
from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

AccessLevel = Literal["public_internal", "masked_allowed", "strict_local_only"]


class PolicyChunk(BaseModel):
    chunk_id: str
    doc_id: str
    doc_title: str
    access_level: AccessLevel
    updated_at: str
    clause_id: str
    text: str = Field(min_length=1)


CLAUSE_PATTERN = re.compile(r"^(\d+\.\d+)\.\s+(.+)$")


def _parse_frontmatter(raw_text: str) -> tuple[dict, str]:
    if not raw_text.startswith("---"):
        raise ValueError("Документ должен начинаться с YAML frontmatter (---)")
    parts = raw_text.split("---", 2)
    if len(parts) < 3:
        raise ValueError("Некорректный формат YAML frontmatter")
    meta = yaml.safe_load(parts[1]) or {}
    body = parts[2].strip()
    return meta, body


def chunk_policy_file(file_path: Path) -> list[PolicyChunk]:
    raw_text = file_path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw_text)

    doc_id = str(meta["doc_id"])
    doc_title = str(meta["doc_title"])
    access_level: AccessLevel = meta["access_level"]
    updated_at = str(meta.get("updated_at", ""))

    chunks: list[PolicyChunk] = []
    current_clause_id: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if current_clause_id and buffer:
            full_text = " ".join(buffer).strip()
            chunks.append(
                PolicyChunk(
                    chunk_id=f"{doc_id}:{current_clause_id}:0",
                    doc_id=doc_id,
                    doc_title=doc_title,
                    access_level=access_level,
                    updated_at=updated_at,
                    clause_id=current_clause_id,
                    text=full_text,
                )
            )

    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = CLAUSE_PATTERN.match(stripped)
        if match:
            flush()
            current_clause_id = match.group(1)
            buffer = [stripped]
        elif current_clause_id:
            buffer.append(stripped)

    flush()
    return chunks


def load_and_chunk_policies(policies_dir: str | Path = "data/policies") -> list[PolicyChunk]:
    base_path = Path(policies_dir)
    all_chunks: list[PolicyChunk] = []
    for md_file in sorted(base_path.glob("*.md")):
        all_chunks.extend(chunk_policy_file(md_file))
    return all_chunks


if __name__ == "__main__":
    loaded = load_and_chunk_policies()
    print(f"Загружено чанков: {len(loaded)}")
    for ch in loaded[:5]:
        print(f"  [{ch.chunk_id}] ({ch.access_level}) -> {ch.text}")
```

### Проверка Шага 4
Запустите модуль в терминале:

```bash
python ingestion/chunker.py
```

Вы увидите общее количество загруженных пунктов и первые 5 чанков с их кодами и уровнями доступа.

---

## Шаг 5. Реализуем гибридный поиск с ролевой фильтрацией (`retrieval/hybrid_search.py`)

Этот модуль выполняет сразу три задачи:
1. **Проверяет роль пользователя (`RBAC`):**
   * роль `employee` видит только `public_internal` и `masked_allowed`;
   * роль `security` видит всё, включая `strict_local_only`.
2. **Ищет по смыслу через `Qdrant` + `bge-m3`** (используется локальный `QdrantClient(":memory:")`, поэтому на старте ничего отдельно поднимать в Docker не требуется).
3. **Ищет по словам через `BM25Okapi` и объединяет оба списка через формулу `RRF`:**
   $$\text{Score}_{\text{RRF}}(d) = \frac{1}{60 + \text{rank}_{\text{vec}}(d)} + \frac{1}{60 + \text{rank}_{\text{bm25}}(d)}$$

Создайте файл `retrieval/hybrid_search.py`:

```python
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence

import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchAny, PointStruct, VectorParams
from rank_bm25 import BM25Okapi

from ingestion.chunker import AccessLevel, PolicyChunk, load_and_chunk_policies

ROLE_PERMISSIONS: dict[str, set[AccessLevel]] = {
    "employee": {"public_internal", "masked_allowed"},
    "security": {"public_internal", "masked_allowed", "strict_local_only"},
}


@dataclass
class SearchResult:
    chunk: PolicyChunk
    score: float
    vector_rank: int | None
    bm25_rank: int | None


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[а-яёa-z0-9_]+", text.lower())


class HybridRetriever:
    def __init__(
        self,
        chunks: Sequence[PolicyChunk],
        ollama_url: str = "http://localhost:11434",
        embed_model: str = "bge-m3",
        collection_name: str = "corp_policies",
    ) -> None:
        self.chunks = list(chunks)
        self._chunk_by_id = {c.chunk_id: c for c in self.chunks}
        self._id_to_idx = {c.chunk_id: idx for idx, c in enumerate(self.chunks)}
        self.ollama_url = ollama_url.rstrip("/")
        self.embed_model = embed_model
        self.collection_name = collection_name

        self.client = QdrantClient(":memory:")
        self._build_indices()

    def _embed(self, texts: list[str]) -> list[list[float]]:
        with httpx.Client(timeout=60.0) as http:
            resp = http.post(
                f"{self.ollama_url}/api/embed",
                json={"model": self.embed_model, "input": texts},
            )
            resp.raise_for_status()
            return resp.json()["embeddings"]

    def _build_indices(self) -> None:
        if not self.chunks:
            return
        texts = [f"{c.doc_title}. Пункт {c.clause_id}: {c.text}" for c in self.chunks]
        vectors = self._embed(texts)
        dim = len(vectors[0])

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
        )

        points = [
            PointStruct(
                id=idx,
                vector=vec,
                payload={
                    "chunk_id": chunk.chunk_id,
                    "access_level": chunk.access_level,
                },
            )
            for idx, (chunk, vec) in enumerate(zip(self.chunks, vectors))
        ]
        self.client.upsert(collection_name=self.collection_name, points=points)

        tokenized_corpus = [_tokenize(t) for t in texts]
        self._bm25 = BM25Okapi(tokenized_corpus)

    def _allowed_levels(self, role: str) -> set[AccessLevel]:
        if role not in ROLE_PERMISSIONS:
            raise ValueError(f"Неизвестная роль пользователя: {role}")
        return ROLE_PERMISSIONS[role]

    def _vector_search(self, query: str, allowed: set[AccessLevel], limit: int) -> list[str]:
        q_vec = self._embed([query])[0]
        q_filter = Filter(
            must=[
                FieldCondition(
                    key="access_level",
                    match=MatchAny(any=list(allowed)),
                )
            ]
        )
        hits = self.client.query_points(
            collection_name=self.collection_name,
            query=q_vec,
            query_filter=q_filter,
            limit=limit,
        ).points
        return [str(hit.payload["chunk_id"]) for hit in hits if hit.payload]

    def _bm25_search(self, query: str, allowed: set[AccessLevel], limit: int) -> list[str]:
        tokens = _tokenize(query)
        scores = self._bm25.get_scores(tokens)
        scored_pairs: list[tuple[str, float]] = []
        for idx, chunk in enumerate(self.chunks):
            if chunk.access_level in allowed and scores[idx] > 0:
                scored_pairs.append((chunk.chunk_id, float(scores[idx])))
        scored_pairs.sort(key=lambda x: x[1], reverse=True)
        return [cid for cid, _ in scored_pairs[:limit]]

    def search(
        self,
        query: str,
        role: str = "employee",
        top_k: int = 3,
        candidate_k: int = 8,
        rrf_k: int = 60,
    ) -> list[SearchResult]:
        allowed = self._allowed_levels(role)
        vec_ids = self._vector_search(query, allowed, limit=candidate_k)
        bm25_ids = self._bm25_search(query, allowed, limit=candidate_k)

        vec_rank_map = {cid: rank for rank, cid in enumerate(vec_ids, start=1)}
        bm25_rank_map = {cid: rank for rank, cid in enumerate(bm25_ids, start=1)}

        all_candidate_ids = set(vec_rank_map) | set(bm25_rank_map)
        fused: list[SearchResult] = []
        for cid in all_candidate_ids:
            v_rank = vec_rank_map.get(cid)
            b_rank = bm25_rank_map.get(cid)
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

        fused.sort(key=lambda r: r.score, reverse=True)
        return fused[:top_k]

    def close(self) -> None:
        self.client.close()


if __name__ == "__main__":
    chunks = load_and_chunk_policies()
    retriever = HybridRetriever(chunks=chunks)
    try:
        for q in [
            "Какой срок первичного ответа при инциденте P1?",
            "За сколько дней согласуется отпуск и командировка?",
        ]:
            print(f"\nЗАПРОС: {q}")
            for res in retriever.search(q, role="employee", top_k=3):
                print(
                    f"  [{res.chunk.chunk_id}] score={res.score:.4f} "
                    f"(vec={res.vector_rank}, bm25={res.bm25_rank}) | {res.chunk.text}"
                )
    finally:
        retriever.close()
```

### Проверка Шага 5
Запустите гибридный поиск в терминале:

```bash
python retrieval/hybrid_search.py
```

### Что должно получиться
На экране выведутся топ-3 найденных пункта для каждого вопроса с итоговым баллом `score` и позициями в векторном (`vec=...`) и словарном (`bm25=...`) поиске:
* для вопроса про `P1` на 1-м месте окажется `pol-inc-001:1.1:0` (`vec=1, bm25=1`, `score=0.0328`);
* для вопроса про отпуск и командировку в топ попадут оба нужных регламента (`pol-trip-003:4.1:0` и `pol-vac-004:5.2:0`).

---

## Частые проблемы на этапе Главы 3 и как их решить

| Ошибка в терминале | Причина | Решение |
| :--- | :--- | :--- |
| `httpx.ConnectError: [Errno 61] Connection refused` | Не запущен фоновый сервер Ollama | Откройте отдельное окно терминала и выполните `ollama serve` (или запустите приложение Ollama) |
| `404 Not Found` при обращении к `/api/embed` | Не скачана модель `bge-m3` или установлена старая версия Ollama | Выполните `ollama pull bge-m3` и обновите Ollama до актуальной версии |
| `No module named 'ingestion'` при запуске `hybrid_search.py` | Запуск выполнен из подпапки, а не из корня репозитория | Перейдите в корень (`cd hybrid-rag-knowledge-search`) и запускайте как `python -m retrieval.hybrid_search` |
| `ValueError: Неизвестная роль пользователя` | Передана роль, которой нет в `ROLE_PERMISSIONS` | Используйте разрешённые роли `"employee"` или `"security"` |

---

## Итоговый чек-лист Главы 3

* Создана структура проекта и активировано виртуальное окружение `.venv`.
* Установлены зависимости (`qdrant-client`, `rank-bm25`, `pydantic`, `httpx`, `pyyaml`).
* Развёрнуты локальные модели `bge-m3` и `corp-rag-assistant` в Ollama.
* Подготовлены нормативные документы с YAML-паспортами в `data/policies/` и проверен парсер пунктов `ingestion/chunker.py`.
* Реализован и протестирован гибридный поиск `HybridRetriever` (`Qdrant + BM25 + RRF`) с предварительной фильтрацией прав доступа `RBAC`.