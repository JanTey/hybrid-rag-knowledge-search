# Chapter 4. Software Implementation of the Hybrid RAG System for Enterprise Knowledge Search

## 4.1. System Architecture and Technology Stack

The software implementation of the hybrid RAG system is built as a cohesive, modular Python application covering the full lifecycle of enterprise policy processing: from document ingestion and structure-aware clause chunking to role-based hybrid retrieval (RBAC), data loss prevention (DLP), and agentic generation of grounded answers with controlled abstention. This design enables accurate retrieval across both lexical and semantic queries while enforcing organizational confidentiality policies at every stage of execution.

The technology stack was chosen to meet security, reproducibility, and local-execution requirements so that sensitive corporate records can be processed within an isolated environment without relying on external cloud APIs. The core runtime uses Python 3.12 together with `Pydantic v2` for strict schema validation of data contracts and structured model outputs, and `httpx` for synchronous HTTP communication with explicit timeouts. Local LLM inference and dense embedding generation run through `Ollama`, using a custom `corp-rag-assistant` model (based on `qwen3.5:9b`) configured with a low temperature (`temperature = 0.1`) for answer generation and `bge-m3` for dense embeddings. Combining `Qdrant` (cosine-similarity vector retrieval with metadata filtering) and `rank-bm25` (`BM25Okapi`) balances semantic generalization with exact lexical matching of incident codes, acronyms, and policy numbers.

Architecturally, the repository is organized into five decoupled modules—`ingestion/chunker.py`, `retrieval/hybrid_search.py`, `security/dlp.py`, `agent/graph.py`, and `eval/run_eval.py`—supported by Markdown policy files (`data/policies/`) and an integration test suite (`tests/test_rbac_dlp_fallback.py`). Clean boundaries between modules allow each component to be tested independently while preserving end-to-end traceability from a specific policy clause to the final user response.

## 4.2. Document Ingestion, Structure-Aware Chunking, and RBAC Hybrid Retrieval

Enterprise policies follow a structured normative hierarchy of sections, numbered clauses, and sub-clauses, paired with access-control classifications. Naive fixed-length splitting breaks conditional rules and detaches text from clause numbers, undermining reliable citation. To preserve document structure, `ingestion/chunker.py` parses YAML frontmatter (`doc_id`, `doc_title`, `access_level`, `updated_at`) and segments Markdown policies along clause boundaries into chunks identified by `<doc_id>:<clause_id>:<part_idx>`. To test restricted access handling, the corpus includes a confidential policy `data/policies/incident_secrets.md` (`pol-sec-003`) marked `strict_local_only`, which covers compromised access key revocation and contains sensitive identifiers (`tab-40912`, `sec-lead@corp.local`).

During retrieval, `HybridRetriever` in `retrieval/hybrid_search.py` enforces role-based access control (`RBAC`) **before** ranking and assembling context for the language model. The `employee` role can access only `public_internal` and `masked_allowed` chunks, whereas `strict_local_only` chunks are excluded entirely; the `security` role additionally accesses restricted security policies within the local perimeter.

Across the role-authorized chunk subset, retrieval runs in parallel over a dense vector channel (`Qdrant` + `bge-m3`, `candidate_k = 8`) and a lexical channel (`BM25Okapi`), fusing their rankings via **Reciprocal Rank Fusion (RRF)**:

$$\text{Score}_{\text{RRF}}(d) = \sum_{m \in \{\text{vec}, \text{bm25}\}} \frac{1}{k + \text{rank}_m(d)}, \quad k = 60$$

In practice, this handles both direct queries such as *"Какой срок первичного ответа при инциденте P1?"* (where `pol-inc-001:1.1:0` ranks first in both channels with `score = 0.0328`) and multi-policy queries such as *"За сколько дней согласуется отпуск и командировка?"* (which surfaces relevant clauses from both `pol-trip-003` and `pol-vac-004`).

## 4.3. Data Loss Prevention (DLP), Agent Graph, and Security Verification

Even with a local primary model, an enterprise RAG system requires explicit boundary enforcement for data egress, particularly when cloud fallback routing is supported. In `security/dlp.py`, `DlpFilter` combines regex-based redaction (`sanitize_text` for `sk-...`/`ghp_...`/`Bearer ...` secrets, email addresses, phone numbers, and employee IDs such as `tab-...`/`emp-...`/`таб ...`) with cloud-export policy evaluation (`evaluate_for_cloud`). When `strict_local_only` appears in retrieved chunk metadata or prompt text, `blocked_for_cloud` is set to `True`, blocking external transmission regardless of fallback flags. Testing `security/dlp.py` on a sample string containing all four entity types and `strict_local_only` confirmed full redaction and cloud export blocking.

Execution flow is coordinated by `RagGraphRunner` (`agent/graph.py`) over `AgentState`. Each query passes through early validation of short or empty inputs (`invalid_query` with `0.0` ms latency), RBAC-filtered hybrid retrieval with a relevance threshold (`min_rrf_score = 0.015`), DLP evaluation, structured JSON generation (`RagAnswer`) via `corp-rag-assistant`, and post-generation citation verification (`_verify_citations`) against retrieved chunks. When the context lacks an answer—such as business-trip per diem amounts or personal laptop reimbursement limits—the model abstains (`abstain = true`) and states why rather than fabricating facts.

End-to-end enforcement of RBAC, DLP, and cloud fallback blocking was verified in `tests/test_rbac_dlp_fallback.py` using a query about access key leak procedures and `strict_local_only`. For `employee`, `pol-sec-003` was excluded from retrieval results; for `security`, with `allow_cloud_fallback = True` and a simulated local model failure, `DlpFilter` set `blocked = True`, prevented cloud fallback invocation, and exited cleanly via `abstain_guard`.

## 4.4. Experimental Evaluation of Retrieval and Agent Grounding

To evaluate system quality quantitatively, `eval/run_eval.py` runs an 11-case benchmark (`EVAL_CASES`) covering direct queries, paraphrased queries without exact keywords, cross-document queries, unanswerable out-of-scope questions, malformed inputs, and role checks for `employee` and `security`. It compares `hybrid_rrf`, `vector_only`, and `bm25_only` at `top_k = 3` using `Hit@3`, `Recall@3`, and `MRR@3`, while measuring abstention accuracy (`abstain_accuracy`), citation recall (`mean_citation_recall`), and mean latency (`mean_latency_ms`) into `eval/eval_report.json`.

| Retrieval Mode (`top_k = 3`) | `Hit@3` | `Recall@3` | `MRR@3` | Key Observation |
| :--- | :---: | :---: | :---: | :--- |
| `hybrid_rrf` | 1.0000 | 0.9286 | 0.9286 | Highest recall by combining semantic and lexical signals |
| `vector_only` | 1.0000 | 0.8571 | 1.0000 | Strong top-1 rank, but lower recall on multi-clause queries |
| `bm25_only` | 0.8571 | 0.8571 | 0.8571 | Drops on paraphrased queries lacking exact keyword matches |

Across all 11 benchmark cases, `hybrid_rrf` achieved `Hit@3 = 1.0000` and `Recall@3 = 0.9286`, outperforming both `vector_only` (`0.8571`) and `bm25_only` (`0.8571`) in recall. At the agent layer, `abstain_accuracy` reached `1.0000` (4 of 4 expected abstentions triggered accurately with zero false abstentions and zero false answers), `mean_citation_recall` reached `0.7143` (reaching `1.0` on cross-document vacation and business-trip queries), and `mean_latency_ms` was `4134.8` ms per query. Overall, the results confirm that the architecture delivers reliable enterprise policy retrieval while enforcing role boundaries, DLP controls, and grounded abstention when evidence is missing.