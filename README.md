# Enterprise Knowledge Base Search Engine Based on RAG Architecture with Hybrid Routing

🌐 **Language:** **English** | [Русский](README.ru.md)

---

## 0. Graduation Project Topic Selection & Justification

As the core topic for the graduation project, an **Enterprise Knowledge Base Search Engine** built on Retrieval-Augmented Generation (RAG) with hybrid request routing was selected.

**Why this topic was chosen:**

1. **High Industry Demand:** 70–80% of real-world commercial generative AI deployments focus on intelligent search across internal policies, SOPs, onboarding materials, and technical documentation.
2. **End-to-End AI Engineering Scope:** The project covers the complete lifecycle of production AI systems — from document parsing and vectorization (chunking, embeddings, reranking) to local/cloud inference management, semantic caching, and dynamic traffic routing.
3. **Real-World Cost vs. Security Trade-off:** Working with internal corporate documents introduces a direct conflict between cloud API costs, latency under load, and strict information security requirements (NDA, proprietary data protection), making TCO and capacity modeling a critical architectural step.

---

## 1. Load Profiles, Input, and Output Specification

> **Note:** All traffic figures, context lengths, cache hit rates, local generation speeds, and operational costs are **engineering estimates** (explicitly marked as *\[estimate\]*) used to model system economics.

* **Input:** System prompt + 3 retrieved documentation chunks from the corporate knowledge base + employee search query $\approx 1\,200$ tokens per request *\[estimate\]*.
* **Output:** Structured response with citations and direct links to source documents/sections $\approx 200$ tokens per request *\[estimate\]*.
* **Load Profiles (30-day billing cycle)** *\[estimate\]*:
  * **Baseline / Pilot (1 department):** $500$ requests/day ($15\,000$/month) $\rightarrow 18.0\text{M}$ input tokens and $3.0\text{M}$ output tokens/month.
  * **Planned (Company-wide, ~300 employees):** $3\,000$ requests/day ($90\,000$/month) $\rightarrow 108.0\text{M}$ input tokens and $18.0\text{M}$ output tokens/month.
  * **Peak (Mass onboarding, policy updates, reporting period close):** $10\,000$ requests/day ($300\,000$/month), with burst spikes up to $15\text{–}20$ requests/min $\rightarrow 360.0\text{M}$ input tokens and $60.0\text{M}$ output tokens/month.

---

## 2. Selected Cloud API Candidates

*(Pricing and terms represent indicative public API tariffs as of the calculation date — December 10, 2026 \[estimate\]):*

1. **API Candidate #1 — OpenAI `gpt-4o` (Flagship Model)**
   * **Source:** Official OpenAI API Pricing (`openai.com/api/pricing`), recorded on December 10, 2026 *\[estimate\]*.
   * **Pricing:** $\$2.50$ per $1\text{M}$ input tokens ($\$1.25$ on Prompt Cache hit — $50\%$ discount); $\$10.00$ per $1\text{M}$ output tokens.
   * **Terms:** Pay-as-you-go, availability SLA, strict RPM/TPM rate limits on lower account tiers, external data processing (requires DPA).

2. **API Candidate #2 — OpenAI `gpt-4o-mini` (Cost-Efficient Model)**
   * **Source:** Official OpenAI API Pricing (`openai.com/api/pricing`), recorded on December 10, 2026 *\[estimate\]*.
   * **Pricing:** $\$0.15$ per $1\text{M}$ input tokens ($\$0.075$ on Prompt Cache hit — $50\%$ discount); $\$0.60$ per $1\text{M}$ output tokens.
   * **Terms:** Pay-as-you-go, high throughput limits, supports asynchronous Batch API with a $50\%$ discount.

---

## 3. Caching Strategy & Monthly API Billing

To reduce API expenditure and improve response latency, the architecture incorporates a **semantic response cache** powered by Redis / Qdrant: when a new query achieves a cosine similarity $\ge 0.92$ against a cached entry, the verified answer and source link are returned immediately without invoking the LLM ($100\%$ token cost savings for that request) *\[estimate\]*.

Three caching scenarios are evaluated:
* **No Cache ($0\%$):** Every search query incurs full API token charges.
* **$25\%$ Cache Hit Rate:** Covers common recurring questions on corporate policies and HR rules.
* **$50\%$ Cache Hit Rate:** Reflects repetitive queries during mass onboarding waves and new policy rollouts.

---

## 4. Memory Footprint & TCO of the Base Local Node

The baseline local deployment node uses existing hardware: **MacBook Pro 14" M3 Pro (18 GB Unified Memory, 512 GB SSD)**.

### Memory Allocation Estimate (18 GB Unified Memory) *\[estimate\]*
* macOS + system overhead + vector database (Qdrant) + embedding model (`bge-m3` / `multilingual-e5`): $\approx 4.5\text{ GB}$.
* Primary LLM: **Qwen 2.5 7B Instruct** or **Llama 3.1 8B Instruct** quantized to `Q4_K_M` ($\approx 5.2\text{ GB}$ model weights + $\approx 2.5\text{ GB}$ KV-cache for 4K–8K context and 2–3 concurrent slots) $\approx 7.7\text{ GB}$.
* **Total Footprint:** $\approx 12.2\text{ GB}$ out of $18\text{ GB}$ ($\approx 5.8\text{ GB}$ headroom prevents SSD swap; 14B+ models do not fit without severe latency degradation).
* **Throughput:** With M3 Pro memory bandwidth ($150\text{ GB/s}$), single-stream generation runs at $\approx 35\text{–}45\text{ tokens/sec}$. Generating 200 output tokens takes $\approx 5\text{ sec}$, capping throughput at $\approx 12\text{ requests/min}$ ($\approx 17\,280\text{ requests/day}$ at 100% continuous utilization).

### Monthly TCO Breakdown *\[estimate\]*
* **Hardware Acquisition (CAPEX $\rightarrow$ Amortization):** Device is already owned; for an accurate TCO, we amortize a $\$2\,000$ value over 36 months at $50\%$ service utilization $\rightarrow \$2\,000 / 36 \times 0.5 = \mathbf{\$27.78/\text{month}}$ (new upfront CAPEX $= \$0$).
* **Operations (OPEX):** Average power draw under load $\approx 45\text{ W}$ ($32.4\text{ kWh/month}$ at $\$0.22/\text{kWh} \approx \$7.13$) + maintenance and monitoring ($1.5\text{ hrs/month} \times \$20 \approx \$30.00$) $\rightarrow \mathbf{\$37.13/\text{month}}$.
* **Reserve:** Contingency buffer for cloud fallback during network outages or reboots ($15\%$ of base) $\rightarrow \mathbf{\$9.74/\text{month}}$.
* **Total Local Node TCO:** **$\approx \$74.65/\text{month}$** (fixed cost up to the hardware throughput ceiling).

---

## 5. Break-Even Threshold & Capacity Verification

* **Break-Even Point** *\[estimate\]*:
  * **vs. `gpt-4o`:** Local TCO ($\$74.65/\text{month}$) breaks even at just $\approx 14\,930\text{ requests/month}$ ($\approx 500\text{ requests/day}$) without caching — local inference is more cost-effective almost from day one.
  * **vs. `gpt-4o-mini`:** Uncached cost per request is $\$0.0003$. Local TCO only breaks even at $\approx 248\,800\text{ requests/month}$ ($\approx 8\,300\text{ requests/day}$) with $0\%$ cache, or $\approx 497\,700\text{ requests/month}$ at a $50\%$ cache hit rate.

* **Capacity Check** *\[estimate\]*:
  * **Pilot ($500/\text{day}$) & Planned ($3\,000/\text{day}$):** Average load is $2\text{–}3\text{ requests/min}$ — MacBook M3 Pro handles this comfortably ($< 25\%$ GPU utilization).
  * **Peak ($10\,000/\text{day}$, bursts of $15\text{–}20\text{ requests/min}$):** The local ceiling ($\approx 12\text{ requests/min}$) is exceeded during bursts. Request queues form (latency $> 15\text{–}30\text{ sec}$), and 18 GB RAM prevents scaling parallel batch slots.

---

## 6. Hybrid Routing & Batch Processing

The enterprise search use case supports both architectural optimizations:

1. **Hybrid Routing (Online):**
   * *Tier 1:* Semantic cache absorbs $25\text{–}50\%$ of recurring queries at $\$0$ token cost.
   * *Tier 2:* Local MacBook M3 Pro (`Qwen 2.5 7B`) handles baseline traffic up to $10\text{ requests/min}$ and all queries involving confidential/restricted documents (finance, legal, HR).
   * *Tier 3:* When queue depth exceeds $> 3$ pending requests during peak bursts or complex multi-document synthesis is needed on non-confidential docs, overflow traffic routes to **`gpt-4o-mini` / `gpt-4o`**. At peak, the local node handles $70\%$ of traffic while the API absorbs the remaining $30\%$ ($\approx 90\,000\text{ requests/month}$; with $25\%$ cache $\rightarrow +\$20.25/\text{month}$ on `gpt-4o-mini`), totaling **$\$94.90/\text{month}$** with zero latency degradation.

2. **Batch API (Offline):**
   * Overnight knowledge base re-indexing, summarization of updated policies, and synthetic Q&A pair generation for cache warming run via `gpt-4o-mini` Batch API at a **$50\%$ discount** ($\$0.075 / \$0.30$ per $1\text{M}$ tokens).

---

## 7. Quality Assurance & Key Sensitivity Assumption

* **Quality Assurance:**
  * Evaluated against a "golden" benchmark dataset of $150\text{–}200$ real employee search queries with ground-truth answers and exact document citations *\[estimate\]*.
  * Automated CI/CD quality checks using **RAGAS** metrics (*Faithfulness* to prevent hallucinations outside retrieved chunks, and *Answer Relevance*), paired with a strict similarity threshold ($\ge 0.92$) for serving cached answers.

* **Assumption with the Highest Impact on Conclusions:**
  * **Hardware Amortization Accounting & Actual Cache Hit Rate:** Excluding CAPEX amortization for an already-owned developer MacBook (CAPEX $= \$0$) makes local inference competitive with `gpt-4o-mini` at planned load; conversely, if the semantic cache hit rate reaches $50\%+$, cloud `gpt-4o-mini` ($\$45/\text{month}$ even at peak) becomes cheaper and operationally simpler than maintaining a local node.

---

## Summary Cost & Capacity Comparison (Monthly, USD)

| Architecture / Option | Pilot ($15\text{k}$ req/mo) | Planned ($90\text{k}$ req/mo) | Peak ($300\text{k}$ req/mo) | Throughput & Constraints |
| :--- | :---: | :---: | :---: | :--- |
| **API #1: `gpt-4o` ($0\%$ cache)** | $\$75.00$ | $\$450.00$ | $\$1\,500.00$ | Highest reasoning quality; cost-prohibitive at scale |
| **API #1: `gpt-4o` ($25\%$ cache)** | $\$56.25$ | $\$337.50$ | $\$1\,125.00$ | Cost scales linearly with cache miss rate |
| **API #1: `gpt-4o` ($50\%$ cache)** | $\$37.50$ | $\$225.00$ | $\$750.00$ | Viable only for complex analytical queries |
| **API #2: `gpt-4o-mini` ($0\%$ cache)** | $\$4.50$ | $\$27.00$ | $\$90.00$ | High RPM limits; low per-token cost |
| **API #2: `gpt-4o-mini` ($25\%$ cache)** | $\$3.38$ | $\$20.25$ | $\$67.50$ | Lower than local TCO across all load profiles |
| **API #2: `gpt-4o-mini` ($50\%$ cache)** | $\$2.25$ | $\$13.50$ | $\$45.00$ | Most economical pure-cloud option |
| **Local: MacBook Pro M3 Pro 18GB** | $\$74.65$ | $\$74.65$ | *Capacity Bottleneck* | Capped at $\approx 12\text{ req/min}$; queues form at peak |
| **Hybrid (M3 Pro + $25\%$ cache + `4o-mini` spillover)** | $\$74.65$ | $\$74.65$ | $\$94.90$ | Absorbs peak bursts with low latency and $\$0$ new CAPEX |

---

## Final Conclusion

At pilot ($15\,000$ requests/month) and planned ($90\,000$ requests/month) workloads, the most cost-effective pure-cloud option for the enterprise knowledge base search engine is `gpt-4o-mini`, costing only $\$13.50\text{–}\$20.25/\text{month}$ with a $25\text{–}50\%$ semantic cache hit rate versus $\$74.65/\text{month}$ in full TCO for the local MacBook Pro M3 Pro. Flagship `gpt-4o` becomes cost-prohibitive at planned scale ($\$450/\text{month}$ uncached) and should be reserved strictly for complex multi-document synthesis. The existing MacBook Pro 14" M3 Pro (18 GB RAM) reliably handles planned traffic running a quantized 7B–8B model, but hits a generation ceiling ($\approx 12$ requests/min) during peak bursts. Consequently, a hybrid architecture is optimal: semantic caching eliminates $25\text{–}50\%$ of repetitive queries, the local node processes confidential documents and baseline traffic, and peak bursts plus overnight re-indexing (Batch API) spill over to `gpt-4o-mini`. This keeps total monthly expenditure within $\$75\text{–}\$95/\text{month}$ even at peak load while eliminating latency bottlenecks and server CAPEX.

---

## Appendix: Optimal MacBook Configuration for Fully Air-Gapped Local Deployment

If strict corporate security requires eliminating external cloud APIs entirely — even during peak bursts ($15\text{–}20\text{ requests/min}$) — while upgrading to higher-accuracy **14B–32B** models, Apple Silicon selection is governed by **Memory Bandwidth** and **Unified Memory capacity**.

### Apple Silicon Configuration Comparison

| MacBook Pro Configuration | Memory Bandwidth | Supported Models & Concurrency | Peak Throughput | Est. Monthly TCO (36-mo amort. + OPEX) | Verdict |
| :--- | :---: | :--- | :---: | :---: | :--- |
| **M3 Pro (18 GB / 512 GB)** *(Current)* | $150\text{ GB/s}$ | 7B–8B (`Q4_K_M`), 1–2 slots | $\sim 12\text{ req/min}$ | $\$74.65/\text{mo}$ | **Best for Hybrid** (zero new CAPEX; cloud absorbs bursts). |
| **M3 Max / M4 Max (36–48 GB / 1 TB)** | $400\text{–}546\text{ GB/s}$ | **14B–32B (`Q4_K_M`)**, 3–4 concurrent slots | $\sim 35\text{–}50\text{ req/min}$ | $\sim \$105\text{–}\$115/\text{mo}$ | **Sweet Spot** for autonomous local deployment without cloud fallback. |
| **M5 Pro (48 GB / 1 TB)** | $307\text{ GB/s}$ | 14B–32B (`Q4_K_M`), accelerated long-context prefill | $\sim 25\text{–}35\text{ req/min}$ | $\sim \$100\text{–}\$110/\text{mo}$ | Modern, power-efficient alternative to older Max chips. |
| **M5 Max (48 GB / 1–2 TB, 40-core GPU)** | $614\text{ GB/s}$ | 32B–70B (`Q4`), multimodal VLM pipelines + LoRA | $\sim 55\text{–}70\text{ req/min}$ | $\sim \$125\text{–}\$135/\text{mo}$ | **Over-provisioned TCO** for a single search app, ideal as a primary ML workstation. |

### Hardware Selection Takeaways

1. **Best Project Economics:** Keep the existing **MacBook Pro 14" M3 Pro (18 GB / 512 GB)** paired with `gpt-4o-mini` in a hybrid setup — it minimizes TCO, isolates confidential documents locally, and demonstrates production-grade resilience patterns (spillover routing and semantic caching).
2. **Best for Fully Autonomous Local Deployment:** Choose a **MacBook Pro 14"/16" M3 Max or M4 Max with 36–48 GB RAM and 1 TB SSD** (or **M5 Pro 48 GB**). Memory bandwidth of $307\text{–}546\text{ GB/s}$ increases token generation speed by $2\text{–}3\times$ over the M3 Pro, while $36\text{–}48\text{ GB}$ RAM comfortably fits a Qwen 2.5 14B/32B model alongside a local reranker without swapping.
3. **When to Choose M5 Max (48 GB+):** Purchasing an **M5 Max** ($614\text{ GB/s}$ bandwidth and dedicated GPU Neural Accelerators) does not pay for itself on a single text search service, but is fully justified if used as an engineer's primary AI workstation for local LoRA fine-tuning, VLM-based PDF/scan parsing, and running 32B–70B models.
