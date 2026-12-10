Language: **English** \| [Russian](chapter_02_ru.md)

# 2. System Architecture Design and Economic Rationale

## 2.1. Topic Justification and Workload Profile

This diploma project focuses on an enterprise knowledge-base search engine built on a Retrieval-Augmented Generation (RAG) architecture with hybrid query routing for an organization of approximately 300 employees. The topic is driven by strong practical demand for internal search across company policies, operational guides, onboarding materials, and technical documentation, as well as the engineering scope required across the full AI pipeline—from document parsing, chunking, embeddings, and reranking to inference management, semantic caching, and traffic routing.

In production deployments over internal knowledge bases, organizations face a trade-off between external API costs, latency under load, and information security requirements (NDA, trade secrets, and personal data). Below are the engineering workload estimates (modeled over a 30-day month) used to evaluate system economics [estimate]:

* **Per-query token volume:**
  * **Input:** system prompt, relevant knowledge-base snippets, and employee query — approximately 1,200 tokens per request in a baseline scenario (while experimental benchmarks also evaluate thresholds around ~700, ~2.2K, and ~4K tokens) [estimate].
  * **Output:** structured response grounded in retrieved sources with citations or document/section references — approximately 200 tokens per request [estimate].
* **30-day workload profiles:**
  * **Pilot / Starter (1 department):** 500 requests/day (15,000/month) $\rightarrow$ 18.0M input tokens and 3.0M output tokens/month [estimate].
  * **Baseline / Planned (company-wide, ~300 employees):** 3,000 requests/day (90,000/month) $\rightarrow$ 108.0M input tokens and 18.0M output tokens/month [estimate].
  * **Peak (mass onboarding, policy updates, reporting close):** 10,000 requests/day (300,000/month), with local bursts of 15–20 requests/min $\rightarrow$ 360.0M input tokens and 60.0M output tokens/month [estimate].

---

## 2.2. Cloud API Candidates and Caching Model

Two external API candidates are modeled using public pricing benchmarks fixed on 10.12.2026 [estimate]:

* **Candidate #1 — OpenAI `gpt-4o` (flagship tier):** $\$2.50$ per 1M input tokens ($\$1.25$ with Prompt Cache hits, 50% discount) and $\$10.00$ per 1M output tokens; pay-as-you-go billing, availability SLA, initial RPM/TPM rate limits, and data-protection requirements (DPA) when sending internal document excerpts externally [estimate].
* **Candidate #2 — OpenAI `gpt-4o-mini` (cost-efficient tier):** $\$0.15$ per 1M input tokens ($\$0.075$ with Prompt Cache hits, 50% discount) and $\$0.60$ per 1M output tokens; pay-as-you-go billing, higher throughput limits, and asynchronous Batch API support at a 50% discount [estimate].

To reduce redundant computation and response latency, the architecture incorporates a semantic response cache (e.g., backed by Redis / Qdrant): when a query achieves cosine similarity $\ge 0.92$ against a cached reference query, the system returns the precomputed answer with source links without invoking an LLM (100% token cost savings for that request) [estimate]. Three cache hit rates are evaluated: 0%, 25%, and 50% [estimate].

---

## 2.3. Local Baseline Node, TCO, and Capacity Check

An existing Apple MacBook Pro 14" with an M3 Pro chip, 18 GB Unified Memory, and a 512 GB SSD serves as the local baseline testbed. Initial memory budgeting allocates approximately 4.5 GB for macOS, system services, vector storage (Qdrant), and an embedding model (`bge-m3` / `multilingual-e5`), plus approximately 7.7 GB for a 7B–8B model in `Q4_K_M` quantization with KV cache—totaling roughly 12.2 GB out of 18 GB [estimate]. Practical measurements with `qwen3.5:9b` in `/set nothink` mode observed used memory around 12.90–15.41 GB and swap usage around 5.26–6.89 GB as context sizes and session history accumulated, underscoring sensitivity to context length and concurrency on an 18 GB node.

For generation throughput, M3 Pro memory bandwidth (150 GB/s) supports roughly 35–45 tokens/sec on a single stream (with observed average generation rates of 35.70–42.46 tokens/sec across benchmark tiers). Generating ~200 output tokens takes roughly 5 seconds, setting a practical ceiling of ~12 requests/min under sequential execution [estimate].

**Monthly Total Cost of Ownership (TCO) for the local node [estimate]:**

* **Hardware amortization (CAPEX $\rightarrow$ monthly share):** assuming an existing $\$2,000$ laptop amortized over 36 months at 50% dedicated service utilization: $\$2,000 / 36 \times 0.5 = \$27.78/\text{month}$ (zero new upfront capital expenditure).
* **Operations (OPEX):** estimated ~45 W average power draw under load (32.4 kWh/month at $\$0.22/\text{kWh} \approx \$7.13$) plus administration and monitoring ($1.5\text{ h/month} \times \$20 = \$30.00$) $\rightarrow$ $\$37.13/\text{month}$.
* **Fallback reserve:** 15% contingency for cloud fallback during outages or reboots $\rightarrow$ $\$9.74/\text{month}$.
* **Total local TCO:** approximately $\$74.65/\text{month}$ (fixed up to throughput saturation).

**Break-even and capacity check [estimate]:**

* **Vs. `gpt-4o`:** local TCO ($\$74.65/\text{month}$) breaks even at roughly 14,930 requests/month (~500 requests/day) with 0% cache, making local inference advantageous nearly from the start.
* **Vs. `gpt-4o-mini`:** at ~$\$0.0003$ per uncached query, break-even occurs at roughly 248,800 requests/month (~8,300 requests/day) with 0% cache, or roughly 497,700 requests/month with a 50% cache hit rate.
* **Capacity check:** Starter (500/day) and Baseline (3,000/day) loads average 2–3 requests/min and fit comfortably on the M3 Pro node, whereas Peak load (10,000/day with 15–20 requests/min bursts) exceeds the ~12 requests/min ceiling and introduces queue latency if unrouted.

---

## 2.4. Hybrid Routing, Quality Assurance, and Cost Summary

To balance privacy, latency, and cost, the design combines online hybrid routing with offline batch processing:

1. **Online hybrid routing:**
   * **Tier 1 — Semantic cache:** serves repetitive queries (modeled at 25–50% hit rate) at $\$0$ LLM token cost [estimate].
   * **Tier 2 — Local M3 Pro node:** handles baseline traffic and queries over confidential internal documents (HR, finance, legal templates, restricted records) with bounded context.
   * **Tier 3 — Cloud fallback (`gpt-4o-mini` / `gpt-4o`):** absorbs burst queues or complex multi-step synthesis over non-restricted content, subject to mandatory pre-request redaction/masking of sensitive entities (employee PII, passwords, API keys, contracts). Modeling 70% local share and 30% `gpt-4o-mini` spillover at peak (with 25% cache) adds roughly $+\$20.25/\text{month}$, reaching approximately $\$94.90/\text{month}$ without queue stall [estimate].
2. **Offline batch processing (*Batch API*):** nightly re-indexing, policy summarization, and synthetic Q&A generation for cache warming can run asynchronously via `gpt-4o-mini` Batch API at a 50% discount ($\$0.075$ / $\$0.30$ per 1M tokens) [estimate].
3. **Quality assurance:** evaluation on a curated set of 150–200 employee queries with source attribution and abstention/refusal checks when facts are absent from retrieved snippets, paired with a strict semantic cache threshold ($\ge 0.92$) [estimate].
4. **Key sensitivity assumption:** conclusions depend on whether existing hardware amortization is included and on actual cache hit rates; at a 50% hit rate, `gpt-4o-mini` alone is cheaper than local TCO even at peak volume [estimate].

### Table 2.1. Summary of Monthly Cost Estimates (USD, 30-day basis) [estimate]

| Option / Metric | Starter (15k req/mo) | Baseline (90k req/mo) | Peak (300k req/mo) | Throughput & Constraints |
| :--- | :---: | :---: | :---: | :--- |
| `gpt-4o` (0% cache) | $\$75.00$ | $\$450.00$ | $\$1,500.00$ | High quality; costly at scale |
| `gpt-4o` (25% cache) | $\$56.25$ | $\$337.50$ | $\$1,125.00$ | Cost drops linearly with hit rate |
| `gpt-4o` (50% cache) | $\$37.50$ | $\$225.00$ | $\$750.00$ | Best reserved for complex analytical queries |
| `gpt-4o-mini` (0% cache) | $\$4.50$ | $\$27.00$ | $\$90.00$ | High RPM limits; low unit token cost |
| `gpt-4o-mini` (25% cache) | $\$3.38$ | $\$20.25$ | $\$67.50$ | Below modeled local TCO across all tiers |
| `gpt-4o-mini` (50% cache) | $\$2.25$ | $\$13.50$ | $\$45.00$ | Lowest pure-cloud monthly cost |
| Local: MacBook Pro M3 Pro (18 GB) | $\$74.65$ | $\$74.65$ | $\$74.65$ | $\sim 12$ req/min ceiling; peak queues & swap |
| Hybrid (M3 Pro + 25% cache + `4o-mini` spillover) | $\$74.65$ | $\$74.65$ | $\$94.90$ | Handles peaks without new GPU purchase |

---

## 2.5. Appendix: Selecting Apple Silicon for Fully Local Deployment

If a project requires a strictly local/air-gapped deployment without external API calls during 15–20 requests/min bursts while running 14B–32B models, selection depends on Unified Memory capacity and memory bandwidth [estimate]:

| MacBook Pro Configuration | Memory Bandwidth | Model Fit & Concurrency | Peak Throughput | Est. TCO (36-mo amort. + OPEX) | Fit Assessment |
| :--- | :---: | :--- | :---: | :---: | :--- |
| **M3 Pro (18 GB / 512 GB)** (current) | 150 GB/s | 7B–8B (`Q4_K_M`), 1–2 slots | $\sim 12$ req/min | $\$74.65$/mo | Best in hybrid mode with cloud fallback |
| **M3 Max / M4 Max (36–48 GB / 1 TB)** | 400–546 GB/s | 14B–32B (`Q4_K_M`), 3–4 slots | $\sim 35\text{–}50$ req/min | $\sim \$105\text{–}\$115$/mo | Strong balance for air-gapped local search |
| **M5 Pro (48 GB / 1 TB)** | 307 GB/s | 14B–32B (`Q4_K_M`), faster prefill | $\sim 25\text{–}35$ req/min | $\sim \$100\text{–}\$110$/mo | Power-efficient local alternative |
| **M5 Max (48 GB / 1–2 TB, 40-core GPU)** | 614 GB/s | 32B–70B (`Q4`), heavy pipelines + LoRA | $\sim 55\text{–}70$ req/min | $\sim \$125\text{–}\$135$/mo | Overkill for text search alone; suited for ML/VLM/LoRA |

* **For cost efficiency and hybrid architecture:** retain the M3 Pro (18 GB) node paired with semantic caching and `gpt-4o-mini` spillover [estimate].
* **For air-gapped / strict NDA local operation (14B–32B without swap):** target 36–48 GB Unified Memory with high bandwidth (M3/M4 Max or M5 Pro 48 GB) [estimate].
* **For broader ML/VLM/LoRA workloads and 32B–70B models:** M5 Max (48 GB+) is justified as a multi-purpose engineering workstation [estimate].
