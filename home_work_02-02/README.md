# Enterprise Knowledge-Base Search Engine Based on Hybrid RAG Architecture and Agentic Routing

Language: **English** \| [Russian](http://README.ru.md)

## 1\. Topic Choice and Justification

**Diploma Project Topic:** *Design, Economic Rationale, and Experimental Evaluation of an Enterprise Knowledge-Base Search System Based on Hybrid RAG Architecture and Agentic Query Routing* (carried out within the Netology and MTUCI program *"AI Developer: From API to Agents"*).

The choice of this topic is driven by the following practical and engineering factors:

* **High enterprise demand:** intelligent question answering over internal policies, HR regulations, operational runbooks, onboarding guides, and technical specifications with source citation verification is one of the most sought-after enterprise generative AI scenarios in mid-sized companies (\~300 employees).  
* **Full-cycle AI engineering scope:** following the end-to-end path from LLM API integration to AI agents, the project covers document ingestion and chunking, hybrid retrieval (vector search in Qdrant \+ BM25), reranking, local and cloud inference, semantic caching, agentic query routing, and automated quality evaluation (RAGAS).  
* **Balance of cost, latency, and information security:** combining a shared centralized local inference node on Apple Silicon (`qwen3.5:9b` in `/set nothink` mode on MacBook Pro M3 Pro, 18 GB) with semantic caching and controlled cloud fallback (`gpt-4o-mini` / `gpt-4o`) avoids equipping employee workstations with costly hardware, keeps Total Cost of Ownership (TCO) predictable, protects confidential data (NDA, RBAC, pre-cloud PII masking), and handles peak traffic bursts.

---

## 2\. Project Overview and Chapter Navigation

### 2.1. Project Overview

The system under development is a centralized enterprise knowledge-base search engine serving approximately 300 employees working from standard office workstations. Incoming user queries arrive at a hybrid routing and semantic caching layer (`Redis` / `Qdrant`). Routine and confidential queries within normal load and the working context window (up to \~4K tokens) are processed inside the corporate security perimeter on a shared local Apple Silicon node (MacBook Pro M3 Pro, 18 GB). When accessing public/non-restricted documents during peak traffic bursts, rising latency or memory pressure, or multi-source synthesis needs, the controller routes the request through a DLP and PII masking gateway into the external cloud contour (`gpt-4o-mini` / `gpt-4o`). The agentic orchestration layer handles intent routing, query rewriting, citation control, and quality monitoring.

### 2.2. Chapter Descriptions and Navigation

* [**Chapter 1\. Introduction and Problem Statement**](http://chapter_01_en.md) ([RU](http://chapter_01_ru.md)) — Relevance of the topic, conceptual diagram of corporate and cloud contours with trust boundaries, problem statement, goal, objectives, object, subject, and scope of the study.  
* [**Chapter 2\. System Architecture Design and Economic Rationale**](http://chapter_02_en.md) ([RU](http://chapter_02_ru.md)) — Enterprise workload profiles (500, 3,000, and 10,000 queries/day over 30 days), cloud API tariff comparison (`gpt-4o` and `gpt-4o-mini`), semantic caching effect, TCO calculation for the shared local node (\~\$74.65/month on MacBook Pro M3 Pro, 18 GB), hybrid routing (spillover), and Apple Silicon hardware selection.  
* [**Chapter 3\. Experimental Evaluation of the Local RAG Node**](http://chapter_03_en.md) ([RU](http://chapter_03_ru.md)) — Benchmark series for `qwen3.5:9b` (`/set nothink`) across \~700, \~2.2K, and \~4K token context tiers with `/clear`, latency and prefix cache analysis, memory and swap load, practical implementation of automatic fallback and recovery with hysteresis, and calculation of additional monthly costs for the routing contour.  
* [**Chapter 4\. RAG Pipeline and Agentic Orchestration**](http://chapter_04_en.md) ([RU](http://chapter_04_ru.md)) — Document parsing and chunking strategies, hybrid retrieval (`Qdrant` \+ `BM25`) with reranking, agentic state graph (intent routing, query rewriting, citation control), and access filtering (RBAC / DLP).  
* [**Chapter 5\. Quality Evaluation (RAGAS) and LLMOps**](http://chapter_05_en.md) ([RU](http://chapter_05_ru.md)) — Automated retrieval and generation quality evaluation (*Context Precision*, *Context Recall*, *Faithfulness*, *Answer Relevance*), comparative testing of the local (`qwen3.5:9b`) and cloud (`gpt-4o-mini` / `gpt-4o`) models, tracing, user feedback collection, and vector index update procedures.  
* [**Conclusion**](http://conclusion_en.md) ([RU](http://conclusion_ru.md)) — Consolidated architectural, experimental, and economic conclusions for the project, practical deployment recommendations for a \~300-employee company, and directions for further scaling.