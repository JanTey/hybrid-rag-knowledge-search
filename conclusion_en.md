Language: **English** \| [Russian](conclusion_ru.md)

# Conclusion

Within this diploma project, a local enterprise assistant based on Retrieval-Augmented Generation (RAG) was designed, implemented, and evaluated to support secure work with internal regulations and organizational policies without sending sensitive data to external cloud services.

## Key Results

* **Architecture and Security:** A local pipeline was built using `Ollama` as the model runtime, `corp-rag-assistant` (`qwen3.5:9b`) for generation, `bge-m3` for embeddings, and hybrid retrieval (`Qdrant` + `BM25` combined via RRF). Document access and response generation incorporate role-based access control (`RBAC`), sensitive data filtering (`DlpFilter`), and the `strict_local_only` policy that blocks external cloud fallback for restricted context.
* **Experimental Evaluation:** On the 11-case benchmark, `hybrid_rrf` achieved `Hit@3 = 1.0`, `Recall@3 = 0.9286`, and `MRR@3 = 0.9286`, with `abstain_accuracy = 1.0`, `mean_citation_recall = 0.7143`, and `mean_latency_ms = 4134.8` ms.
* **Evaluation and Operations Scope:** Methodological extensions for broader evaluation (including RAGAS metrics and comparisons with cloud models), observability and `LLMOps` procedures, and applicability trade-offs across ~300, 50, and 10 users were structured to clearly separate measured results from planned methodology and operations.

## Hardware Foundation

From a hardware standpoint, the system is designed around a local compute node — tested during development and experimentation on an Apple M3 Pro machine with 18 GB of unified memory, and suitable in production for a dedicated server or workstation with sufficient memory capacity. This node hosts the local model server (`Ollama`), the language model (`corp-rag-assistant` based on `qwen3.5:9b`), the embedding model (`bge-m3`), and the retrieval indexes (`Qdrant` and `BM25`). Keeping document processing and generation inside the organization's perimeter helps enforce access roles and security policies without transmitting confidential documents to external clouds or incurring per-query cloud API fees.

## Practical Use for an Everyday User

For an everyday employee, using the assistant is straightforward and requires no familiarity with retrieval mechanics or security policies. Instead of manually browsing folders and lengthy policy documents, the employee asks a plain question in natural language — for example, regarding deadlines, business trips, two-factor authentication, or incident response. The system respects the user's role, retrieves relevant passages by meaning and keywords, and returns a clear answer with source references. When the required information is missing from the knowledge base or restricted by the user's role, the assistant states that directly rather than guessing.

## Future Work

Future development can focus on expanding the evaluation dataset with more multi-part questions, paraphrases, edge cases, and role-access scenarios, automating generation and citation quality checks, improving multi-source citation completeness, and further optimizing response latency and incremental index updates as internal policies evolve.