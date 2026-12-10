# 1\. Introduction and Problem Statement

Language: **English** \| [Russian](chapter_01_ru.md)

## 1.1. Relevance and Practical Significance

Modern organizations with roughly 300 employees accumulate extensive internal documentation: security policies, HR regulations, onboarding guides, operational runbooks, and technical specifications. Traditional keyword search fails to synthesize answers across fragmented documents, whereas general-purpose cloud Large Language Models (LLMs) lack awareness of company-specific rules and introduce confidentiality risks.

Retrieval-Augmented Generation (RAG) resolves the grounding gap by retrieving verified excerpts from an internal vector index before generating an answer. However, deploying a production RAG assistant inside an enterprise faces a practical architectural dilemma:

* **Cloud-only deployment** offers elastic throughput and strong reasoning on complex prompts, but incurs recurring token costs at scale (from 500 to 10,000 queries/day) and requires strict governance over non-disclosure agreements (NDAs), trade secrets, and personally identifiable information (PII).  
* **Local-only deployment** on compact workstation hardware (such as an Apple MacBook Pro with an M3 Pro processor and 18 GB of Unified Memory running `qwen3.5:9b`) keeps sensitive documents inside the corporate perimeter at a predictable fixed cost, but exhibits latency growth and memory/swap pressure as retrieved context expands (\~700 to \~4K tokens) or during peak request bursts (15–20 requests/min).

Combining local inference, semantic caching, and policy-controlled cloud fallback (`gpt-4o-mini` / `gpt-4o`) offers a balanced middle ground for mid-sized enterprises.

---

## 1.2. High-Level System Contours and Trust Boundaries

To illustrate the architectural scope and security boundaries of the proposed solution, Figure 1.1 shows the interaction between the internal corporate perimeter and the external cloud fallback contour.

```mermaid
flowchart LR
    U["Employees (~300 users)"] --> GW["Hybrid Router & Semantic Cache<br/>(Redis / Qdrant)"]

    subgraph CORP["Corporate Security Perimeter (Local Contour)"]
        GW -->|"Cache Hit"| U
        GW -->|"Confidential / Routine<br/>(<= ~4K tokens, normal load)"| LOCAL["Local RAG Node<br/>MacBook Pro M3 Pro (18 GB)<br/>qwen3.5:9b (/set nothink)"]
        KB[("Internal Knowledge Base<br/>Policies, Guides, Specs")] <--> LOCAL
        LOCAL --> U
    end

    GW -->|"Critical / Peak Burst /<br/>Large Context (Allowed Docs)"| DLP["DLP & PII Masking Gate<br/>(Entity Redaction)"]
    DLP -->|"Sanitized Payload"| CLOUD["Cloud Fallback API<br/>(gpt-4o-mini / gpt-4o)"]
    CLOUD --> U
```

*Figure 1.1. Conceptual interaction between the corporate perimeter, hybrid routing layer, PII masking gate, and cloud fallback contour.*

---

## 1.3. Problem Statement, Goal, and Objectives

**Problem Statement:** How to design and validate a hybrid enterprise RAG search architecture for an organization of \~300 employees that preserves data confidentiality and predictable baseline operating costs while maintaining acceptable response latency under growing context sizes and burst traffic.

**Project Goal:** Design, economically justify, and experimentally evaluate a hybrid RAG knowledge-base search system combining a local Apple Silicon inference node (`qwen3.5:9b`, `/set nothink`), semantic caching, and automated policy-gated cloud fallback.

To achieve this goal, the project addresses the following objectives:

1. **Analyze enterprise workload profiles and baseline economics:** model daily request volumes (500, 3,000, and 10,000 queries/day over a 30-day cycle), compare cloud API pricing (`gpt-4o` vs. `gpt-4o-mini`), and evaluate the impact of semantic caching.  
2. **Design a hybrid routing architecture and calculate TCO:** determine the Total Cost of Ownership (TCO) of a local M3 Pro (18 GB) node, define spillover thresholds, and compare Apple Silicon hardware configurations.  
3. **Conduct experimental benchmarking of the local RAG node:** measure latency (`prompt eval duration`, `eval duration`, `total duration`), prefix cache behavior across `/clear` invocations, and RAM/swap utilization across \~700, \~2.2K, and \~4K context tiers.  
4. **Specify automated fallback control and incremental costs:** define a state-machine controller with hysteresis, cooldown windows, canary recovery, and pre-cloud PII masking, and estimate the monthly cost of the routing and observability layer.

---

## 1.4. Object, Subject, and Scope of the Study

* **Object of study:** corporate knowledge-base information retrieval and question-answering processes in a \~300-employee organization.  
* **Subject of study:** hybrid RAG system architecture, local LLM inference performance and memory behavior, semantic caching efficiency, and automated fallback routing economics.  
* **Scope and boundaries:** experimental measurements are performed directly on the local MacBook Pro M3 Pro (18 GB) testbed using `qwen3.5:9b` (`/set nothink`) across three controlled context tiers. Cloud API costs, semantic cache hit ratios, spillover traffic shares, and fallback gateway expenses are evaluated through analytical and engineering models grounded in published provider tariffs and observed local throughput limits.

---

## 1.5. Structure of the Diploma Project

* **Chapter 1 (`chapter_01_en.md` / `chapter_01_ru.md`):** introduces the relevance, high-level trust boundaries, problem statement, goal, objectives, and scope of the study.  
* **Chapter 2 (`chapter_02_en.md` / `chapter_02_ru.md`):** covers system architecture design, workload modeling, cloud API comparisons, semantic caching, local TCO calculations, hybrid spillover routing, and Apple Silicon hardware selection.  
* **Chapter 3 (`chapter_03_en.md` / `chapter_03_ru.md`):** presents experimental benchmarks of the local RAG node across \~700, \~2.2K, and \~4K context tiers, analyzes latency and RAM/swap pressure, and details the practical implementation and cost of automated cloud fallback with hysteresis.
