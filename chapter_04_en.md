Language: **English** \| [Russian](chapter_03_ru.md)

# Chapter 4. Software Implementation of the Hybrid RAG System for Enterprise Knowledge Search

## 4.1. System Architecture and Technology Stack

The software implementation of the hybrid RAG system is built as a modular Python application covering the full lifecycle of enterprise policy processing: from document ingestion and clause-level structural chunking to role-based hybrid retrieval (RBAC), data loss prevention (DLP), and agentic generation of verified answers with controlled abstention. This design enables accurate retrieval across mixed lexical and semantic queries while enforcing information security policies at every processing stage.

The technology stack was chosen to support local execution without sending confidential corporate data to external cloud services, experimental reproducibility, and practical performance on workstation hardware. The core runtime uses Python 3.12 together with `Pydantic v2` for strict schema validation and structured model outputs, as well as `httpx` for HTTP requests with explicit timeout control. Local LLM inference and dense embedding generation run via `Ollama`, using a custom `corp-rag-assistant` model (based on `qwen3.5:9b`) configured with low temperature (`temperature = 0.1`) for answer generation and `bge-m3` for dense embeddings. Combining `Qdrant` (cosine-similarity search with metadata filtering) and `rank-bm25` (`BM25Okapi`) balances semantic generalization with exact lexical matching of incident codes, acronyms, and policy numbers.

Architecturally, the repository is organized into decoupled modules and verification scripts: `ingestion/chunker.py`, `retrieval/hybrid_search.py`, `security/dlp.py`, `agent/graph.py`, `tests/test_rbac_dlp_fallback.py`, and `eval/run_eval.py`, backed by Markdown policy files in `data/policies/`. Clear interfaces between layers allow each component to be tested independently while preserving end-to-end traceability from a policy clause to the final response.

## 4.2. Ingestion and Structure-Aware Chunking Subsystem (`ingestion/chunker.py`)

Enterprise policies follow a strict normative structure (sections, numbered clauses, and sub-clauses) and carry access-control classifications. Naive fixed-length text splitting breaks conditional rules and detaches text fragments from clause numbers, degrading citation accuracy and making answer verification harder.

The `ingestion/chunker.py` module implements structure-aware document parsing:
* YAML frontmatter is parsed to extract required metadata (`doc_id`, `doc_title`, `access_level`, `updated_at`);
* policy text is split along normative clause boundaries into chunks identified by `<doc_id>:<clause_id>:<part_idx>`;
* each chunk preserves references to its source document and clause to support post-generation citation verification.

To validate restricted access handling, the corpus includes a confidential policy `data/policies/incident_secrets.md` (`pol-sec-003`) classified as `strict_local_only`, which defines response procedures for compromised access keys and contains sensitive identifiers.

## 4.3. Hybrid Retrieval with Role-Based Access Control (`retrieval/hybrid_search.py`)

To support both semantic paraphrases and exact lexical queries, the `HybridRetriever` class was implemented in `retrieval/hybrid_search.py`. Role-based access control (`RBAC`) is enforced prior to ranking and assembling context for the language model: the `employee` role can access only `public_internal` and `masked_allowed` chunks, while `strict_local_only` chunks are excluded completely, whereas the `security` role accesses all policy tiers within the local perimeter.

Over the role-authorized chunk subset, dense vector search (`Qdrant` + `bge-m3`) and lexical search (`BM25Okapi`) run in parallel. Their ranked lists are combined via **Reciprocal Rank Fusion (RRF)**:

$$\text{Score}_{\text{RRF}}(d) = \sum_{m \in \{\text{vec}, \text{bm25}\}} \frac{1}{k + \text{rank}_m(d)}, \quad k = 60$$

Practical testing confirmed consistent ranking across both targeted and multi-policy queries: for instance, on a query regarding the initial response time for a `P1` incident, chunk `pol-inc-001:1.1:0` ranked at the top across both channels (`score = 0.0328`), while a cross-document query on vacation and business-trip approvals surfaced relevant clauses from both `pol-trip-003` and `pol-vac-004`.

## 4.4. Data Loss Prevention and Perimeter Security Module (`security/dlp.py`)

To prevent leakage of personally identifiable information, credentials, and restricted policies during data handling or potential external model calls, the `security/dlp.py` module implements `DlpFilter`, combining sensitive entity redaction with cloud-boundary enforcement.

Regular expressions detect and replace API keys and tokens (`sk-...`, `ghp_...`, `Bearer ...`), email addresses, phone numbers, and employee identifiers (`tab-...`, `emp-...`, `таб ...`) with redaction placeholders. In parallel, cloud-egress evaluation inspects retrieved chunk metadata and prompt text: whenever `strict_local_only` is present, external cloud transmission is blocked regardless of fallback settings. Unit testing on a sample string containing all sensitive entity classes and `strict_local_only` confirmed both redaction and cloud egress blocking.

## 4.5. Agentic Orchestrator and Controlled Abstention (`agent/graph.py`)

Request orchestration is encapsulated in `RagGraphRunner` (`agent/graph.py`) operating over `AgentState`. The execution pipeline sequentially handles query routing and validation, RBAC-aware hybrid retrieval with a relevance threshold, DLP auditing, response generation via the local `corp-rag-assistant` model, and citation verification.

Empty or overly short queries are rejected early with zero latency (`invalid_query`), and when the retrieved context lacks the requested facts—such as business-trip per diem rates or personal laptop reimbursement limits—the system triggers controlled abstention (`abstain = true`) with an explicit reason rather than fabricating facts. Structured model outputs undergo post-generation citation verification against the exact set of chunks retrieved for the caller's role, preventing fabricated clause references.

## 4.6. Integration Testing of RBAC, DLP, and Cloud Fallback Blocking

To verify end-to-end enforcement across access control, DLP inspection, and fallback routing under local inference failure, the integration test suite `tests/test_rbac_dlp_fallback.py` was executed using a query on access-key leak procedures and `strict_local_only`.

In the first scenario (`role = "employee"`), restricted policy `pol-sec-003` was excluded from retrieval results, leaving only `masked_allowed` and `public_internal` chunks in context. In the second scenario (`role = "security"`, `allow_cloud_fallback = True` under a simulated local model failure), the retriever returned restricted clauses from `pol-sec-003`; when cloud fallback routing was attempted, `DlpFilter` blocked external transmission, the cloud endpoint was not invoked, and execution terminated safely via controlled abstention (`abstain_guard`).

## 4.7. Experimental Evaluation of Retrieval and Agentic Grounding (`eval/run_eval.py`)

To evaluate system performance quantitatively, `eval/run_eval.py` runs an 11-case benchmark (`EVAL_CASES`) covering direct queries, paraphrased queries without exact keywords, cross-document questions, unanswerable out-of-scope cases, malformed inputs, and role checks for `employee` and `security`. It compares `hybrid_rrf`, `vector_only`, and `bm25_only` at `top_k = 3` using `Hit@3`, `Recall@3`, and `MRR@3`, while measuring abstention accuracy (`abstain_accuracy`), citation recall (`mean_citation_recall`), and mean latency (`mean_latency_ms`), writing the report to `eval/eval_report.json`.

| Retrieval Mode (`top_k = 3`) | `Hit@3` | `Recall@3` | `MRR@3` | Key Observation |
| :--- | :---: | :---: | :---: | :--- |
| `hybrid_rrf` | 1.0000 | 0.9286 | 0.9286 | Highest recall by combining semantic and lexical retrieval |
| `vector_only` | 1.0000 | 0.8571 | 1.0000 | Strong top-1 rank, but lower recall on multi-clause queries |
| `bm25_only` | 0.8571 | 0.8571 | 0.8571 | Degrades on paraphrased queries without exact keyword matches |

Across all 11 benchmark cases, `hybrid_rrf` achieved `Hit@3 = 1.0000` and `Recall@3 = 0.9286`, outperforming both `vector_only` (`0.8571`) and `bm25_only` (`0.8571`) in recall. At the agent layer, `abstain_accuracy` reached `1.0000` (4 of 4 expected abstentions triggered accurately with zero false abstentions and zero false answers), `mean_citation_recall` reached `0.7143` (reaching `1.0` on cross-document vacation and business-trip queries), and `mean_latency_ms` was `4134.8` ms per query.

At the same time, the evaluation highlights areas for deeper investigation: on several multi-clause and paraphrased queries, the model cites a single primary clause rather than all supporting clauses, keeping `mean_citation_recall` below `1.0`, while mean latency around `4.1` s warrants bottleneck analysis as the document corpus and query load grow. A detailed error breakdown, analysis of citation and ranking trade-offs, and a roadmap for system evolution and operations are presented in **Chapter 5**.