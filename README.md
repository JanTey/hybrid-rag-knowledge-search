Enterprise Knowledge-Base Search Engine with Hybrid RAG Architecture and

---

## 2\. Project Overview and Chapter-by-Chapter Navigation

### 2.1. Project Overview

The system is an enterprise question-answering and knowledge-base search platform serving approximately 300 employees from standard office workstations. Incoming queries pass through a hybrid routing and semantic caching layer (`Redis` / `Qdrant`). Routine and confidential requests within safe context limits are processed inside the corporate perimeter on a shared local Apple Silicon node (`MacBook Pro M3 Pro, 18 GB`), whereas critical queries, large-context prompts, or traffic bursts over non-restricted documents are sanitized by a DLP/PII masking gate and routed to cloud fallback APIs (`gpt-4o-mini` / `gpt-4o`). An agentic orchestration layer manages intent routing, query rewriting, citation verification, and quality monitoring.

### 2.2. Chapter-by-Chapter Description and Navigation

* [**Chapter 1\. Introduction and Problem Statement**](http://chapter_01_en.md) ([RU](http://chapter_01_ru.md)) — Relevance and practical significance, conceptual diagram of internal and external trust boundaries, problem statement, project goal, research objectives, object/subject, and study boundaries.  
* [**Chapter 2\. System Architecture Design and Economic Rationale**](http://chapter_02_en.md) ([RU](http://chapter_02_ru.md)) — Enterprise workload profiles (500, 3,000, and 10,000 queries/day over 30 days), cloud API cost modeling (`gpt-4o` vs. `gpt-4o-mini`), semantic caching impact, shared local node TCO (\~\$74.65/month on MacBook Pro M3 Pro, 18 GB), hybrid spillover routing rules, and Apple Silicon hardware comparison.  
* [**Chapter 3\. Experimental Evaluation of the Local RAG Node**](http://chapter_03_en.md) ([RU](http://chapter_03_ru.md)) — Empirical benchmarks of `qwen3.5:9b` (`/set nothink`) across \~700, \~2.2K, and \~4K token context tiers using `/clear`, latency and prefix-cache analysis, RAM/swap pressure profiling, practical implementation of automated fallback and recovery with hysteresis, and monthly cost estimation for the routing/observability layer.  
* [**Chapter 4\. RAG Pipeline and Agentic Orchestration**](http://chapter_04_en.md) ([RU](http://chapter_04_ru.md)) — Document ingestion and chunking strategies, hybrid retrieval (`Qdrant` \+ `BM25`) with cross-encoder reranking, state-machine/graph agentic workflow (intent routing, query rewriting / self-correction, strict citation grounding), and RBAC/DLP security controls.  
* [**Chapter 5\. Quality Evaluation (RAGAS) and LLMOps**](http://chapter_05_en.md) ([RU](http://chapter_05_ru.md)) — Automated retrieval and generation quality evaluation (*Context Precision*, *Context Recall*, *Faithfulness*, *Answer Relevance*), comparative quality benchmarking of local (`qwen3.5:9b`) vs. cloud (`gpt-4o-mini` / `gpt-4o`) models, tracing, user feedback collection, and vector index update workflows.

# [**Conclusion**](http://conclusion_en.md) ([RU](http://conclusion_ru.md)) — Consolidated architectural, experimental, and economic takeaways, practical deployment recommendations for a \~300-employee enterprise, and directions for future system scaling.Hybrid RAG Knowledge-Base Search with Agentic Routing

Language: English \| Russian

## 1\. Topic Choice and Justification

Diploma Project Topic: Design, Economic Rationale, and Experimental Evaluation of an Enterprise Knowledge-Base Search System Based on Hybrid RAG Architecture and Agentic Query Routing.  
The choice of this topic is driven by the following practical and engineering factors:

* High enterprise relevance: intelligent question answering over internal policies, HR regulations, operational runbooks, onboarding guides, and technical specifications with verified source citations is one of the most demanded applied generative AI scenarios in mid-sized organizations (\~300 employees).  
* Full-cycle AI engineering scope: aligned with the complete lifecycle from LLM API integration to autonomous agents, the project covers document ingestion and chunking, hybrid retrieval (vector search \+ BM25), reranking, local and cloud inference, semantic caching, agentic query routing, and automated quality evaluation (RAGAS).  
* Balance of cost, latency, and data security: pairing a shared centralized local inference node on Apple Silicon (qwen3.5:9b in /set nothink mode on MacBook Pro M3 Pro, 18 GB) with semantic caching and policy-gated cloud fallback (gpt-4o-mini / gpt-4o) avoids equipping employee workstations with costly hardware, keeps Total Cost of Ownership (TCO) predictable, protects confidential data (NDA, RBAC, pre-cloud PII masking), and absorbs peak traffic bursts.

---

## 2\. Project Overview and Chapter Navigation

### Project Overview

The system is a centralized corporate knowledge-base assistant serving approximately 300 employees working from standard office workstations. Incoming user queries first pass through a hybrid routing and semantic caching layer (Redis / Qdrant). Routine and confidential queries within normal load and context limits (up to \~4K tokens) are processed inside the corporate security perimeter by a shared local Apple Silicon inference node (qwen3.5:9b, /set nothink). When a query involves non-confidential documents under peak traffic bursts, elevated latency/memory pressure, or complex multi-document synthesis, the controller routes sanitized payloads through a DLP/PII masking gate to cloud fallback models (gpt-4o-mini / gpt-4o).

### Chapter-by-Chapter Navigation

* Chapter 1\. Introduction and Problem Statement (RU) — Relevance of the topic, conceptual diagram of corporate and cloud contours with trust boundaries, problem statement, project goal, objectives, and scope of the study.  
* Chapter 2\. System Architecture Design and Economic Rationale (RU) — Enterprise workload profiles (500, 3,000, and 10,000 queries/day over 30 days), cloud API pricing comparison (gpt-4o vs. gpt-4o-mini), semantic caching impact, shared local node TCO (\~\$74.65/month on MacBook Pro M3 Pro, 18 GB), hybrid spillover routing, and Apple Silicon hardware selection.  
* Chapter 3\. Experimental Evaluation of the Local RAG Node (RU) — Controlled benchmark runs for qwen3.5:9b (/set nothink) across \~700, \~2.2K, and \~4K context tiers with /clear, latency and prefix-cache analysis, RAM/swap pressure under load, practical implementation of automated fallback and recovery with hysteresis, and monthly cost breakdown of the routing layer.  
* Chapter 4\. RAG Pipeline and Agentic Orchestration (RU) — Document parsing and chunking strategies, hybrid retrieval (Qdrant \+ BM25) with cross-encoder reranking, state-machine/graph agentic workflow (intent routing, query rewriting, citation grounding), and RBAC/DLP security controls.  
* Chapter 5\. Quality Evaluation (RAGAS) and LLMOps (RU) — Automated retrieval and generation evaluation (Context Precision, Context Recall, Faithfulness, Answer Relevance), comparative quality benchmarking of local (qwen3.5:9b) vs. cloud (gpt-4o-mini / gpt-4o) models, tracing, user feedback loops, and vector index update workflows.  
* Conclusion (RU) — Consolidated architectural, experimental, and economic conclusions, practical deployment recommendations for a \~300-employee organization, and directions for future scaling.