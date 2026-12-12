Language: **English** \| [Russian](chapter_03_ru.md)

# 3. Experimental Evaluation of the Local RAG Node

## 3.1. Testbed and Experimental Methodology

Experimental evaluation of the local generation node for the knowledge-base search assistant was performed on an Apple MacBook Pro with an M3 Pro processor and 18 GB of Unified Memory[cite: 1]. The base model `qwen3.5:9b` was executed via a local Ollama server (`http://localhost:11434`) with internal reasoning disabled (`/set nothink` in interactive sessions and `"think": False` in JSON requests to `/api/chat`) to reduce latency and improve determinism when answering questions grounded in internal policy excerpts[cite: 1].

To standardize the assistant's behavior on top of `qwen3.5:9b`, a custom `Modelfile` was created to build the role-specific model `corp-rag-assistant` with fixed generation parameters (`temperature 0.1`, `num_ctx 4096`) and a system prompt enforcing strict adherence to the provided context, source attribution, and explicit abstention when data is missing. Programmatic verification of the local node was conducted in an isolated `.venv` environment using `httpx` and `pydantic`:

* A baseline HTTP client with an explicit timeout (`TIMEOUT_SECONDS = 60.0`), non-streaming execution (`"stream": False`), and structured exception handling for timeout, HTTP, and JSON decoding errors was implemented in `check_call.py`.
* A structured inference wrapper passing the `RagAnswer` JSON schema (`answer`, `sources`, `grounded_in_context`, `confidence`) via the `format` parameter and validating responses with `RagAnswer.model_validate_json()` was implemented in `structured_call.py`.
* Startup reproducibility was verified through a standard environment diagnostic routine checking the active `.venv/bin/python` interpreter, local model registry (`ollama list`), and `/api/tags` endpoint availability (`HTTP 200`).

Three context-load tiers were constructed to evaluate the impact of prompt size and repeated invocations:

* **Baseline tier ($\sim 700$ tokens):** 6 internal policy excerpts and a three-part question covering P1 incident initial response time, 2FA re-authentication frequency, and restrictions on unmasked external data transfer.
* **Medium tier ($\sim 2.2\text{K}$ tokens):** 12 policy excerpts, an additional reference block (Sections A–D), and a three-part question testing factual recall and explicit abstention when information is missing (daily per-diem allowance in business trips).
* **Threshold tier ($\sim 4\text{K}$ tokens):** 12 policy excerpts, an extended reference block (Articles 1–6), and a control question set testing receipt-submission timelines, chunk metadata fields, and abstention on unstated per-diem limits[cite: 1].

Each tier was run in a series of three consecutive invocations with `/clear` between runs while preserving `/set nothink`. Ollama metrics (`total duration`, `load duration`, `prompt eval count`, `prompt eval cached`, `prompt eval duration`, `prompt eval rate`, `eval count`, `eval duration`, `eval rate`) and memory/swap figures from *Activity Monitor* were recorded[cite: 1].

---

## 3.2. Summary Benchmark Tables

### Table 3.1. Baseline Context Tier (6 excerpts, `/set nothink`)

| Metric | Run 1 | Run 2 | Run 3 | Mean |
| :--- | :---: | :---: | :---: | :---: |
| `prompt eval count` | $5,560\text{ tok}$ | $6,085\text{ tok}$ | $6,605\text{ tok}$ | $6,083.3\text{ tok}$ |
| `prompt eval cached` | $5,106\text{ tok}$ | $5,630\text{ tok}$ | $6,155\text{ tok}$ | $5,630.3\text{ tok}$ |
| `prompt eval duration` | $1.86\text{ s}$ | $1.87\text{ s}$ | $1.88\text{ s}$ | $1.87\text{ s}$ |
| `prompt eval rate` | $244.50\text{ tok/s}$ | $242.86\text{ tok/s}$ | $239.36\text{ tok/s}$ | $242.24\text{ tok/s}$ |
| `eval count` | $63\text{ tok}$ | $63\text{ tok}$ | $63\text{ tok}$ | $63.0\text{ tok}$ |
| `eval duration` | $1.64\text{ s}$ | $1.45\text{ s}$ | $1.38\text{ s}$ | $1.49\text{ s}$ |
| `eval rate` | $38.42\text{ tok/s}$ | $43.31\text{ tok/s}$ | $45.66\text{ tok/s}$ | $42.46\text{ tok/s}$ |
| `total duration` | $3.51\text{ s}$ | $3.34\text{ s}$ | $3.28\text{ s}$ | $3.38\text{ s}$ |
| `load duration` | $2.72\text{ ms}$ | $2.78\text{ ms}$ | $1.81\text{ ms}$ | $2.44\text{ ms}$ |
| Memory (RAM / Swap) | $15.39\text{ GB} / 5.28\text{ GB}$ | $15.35\text{ GB} / 5.28\text{ GB}$ | $15.17\text{ GB} / 5.26\text{ GB}$ | $\sim 15.30\text{ GB} / \sim 5.27\text{ GB}$ |[cite: 1]

### Table 3.2. Medium Context Tier ($\sim 2.2\text{K}$, 12 excerpts + Sections A–D, `/set nothink`)

| Metric | Run 1 | Run 2 | Run 3 | Mean |
| :--- | :---: | :---: | :---: | :---: |
| `prompt eval count` | $8,081\text{ tok}$ | $9,580\text{ tok}$ | $11,079\text{ tok}$ | $9,580.0\text{ tok}$ |
| `prompt eval cached` | $6,675\text{ tok}$ | $8,170\text{ tok}$ | $9,669\text{ tok}$ | $8,171.3\text{ tok}$ |
| `prompt eval duration` | $5.50\text{ s}$ | $5.94\text{ s}$ | $6.10\text{ s}$ | $5.85\text{ s}$ |
| `prompt eval rate` | $255.73\text{ tok/s}$ | $237.43\text{ tok/s}$ | $231.30\text{ tok/s}$ | $241.49\text{ tok/s}$ |
| `eval count` | $82\text{ tok}$ | $82\text{ tok}$ | $82\text{ tok}$ | $82.0\text{ tok}$ |
| `eval duration` | $2.31\text{ s}$ | $2.00\text{ s}$ | $2.32\text{ s}$ | $2.21\text{ s}$ |
| `eval rate` | $35.55\text{ tok/s}$ | $40.94\text{ tok/s}$ | $35.32\text{ tok/s}$ | $37.27\text{ tok/s}$ |
| `total duration` | $7.82\text{ s}$ | $7.96\text{ s}$ | $8.44\text{ s}$ | $8.07\text{ s}$ |
| `load duration` | $2.97\text{ ms}$ | $4.49\text{ ms}$ | $4.93\text{ ms}$ | $4.13\text{ ms}$ |
| Memory (RAM / Swap) | $13.68\text{ GB} / 5.96\text{ GB}$ | $13.12\text{ GB} / 6.49\text{ GB}$ | $13.04\text{ GB} / 6.85\text{ GB}$ | $\sim 13.28\text{ GB} / \sim 6.43\text{ GB}$ |[cite: 1]

### Table 3.3. Threshold Context Tier ($\sim 4\text{K}$, 12 excerpts + Articles 1–6, `/set nothink`)

| Metric | Run 1 | Run 2 | Run 3 | Mean |
| :--- | :---: | :---: | :---: | :---: |
| `prompt eval count` | $12,578\text{ tok}$ | $14,400\text{ tok}$ | $1,772\text{ tok}$ | — |
| `prompt eval cached` | $11,168\text{ tok}$ | $12,573\text{ tok}$ | $9\text{ tok}$ | — |
| `prompt eval duration` | $6.25\text{ s}$ | $8.06\text{ s}$ | $6.10\text{ s}$ | $6.80\text{ s}$ |
| `prompt eval rate` | $225.67\text{ tok/s}$ | $226.64\text{ tok/s}$ | $288.89\text{ tok/s}$ | $247.07\text{ tok/s}$ |
| `eval count` | $82\text{ tok}$ | $85\text{ tok}$ | $70\text{ tok}$ | $79.0\text{ tok}$ |
| `eval duration` | $1.99\text{ s}$ | $2.59\text{ s}$ | $2.12\text{ s}$ | $2.23\text{ s}$ |
| `eval rate` | $41.22\text{ tok/s}$ | $32.80\text{ tok/s}$ | $33.07\text{ tok/s}$ | $35.70\text{ tok/s}$ |
| `total duration` | $8.26\text{ s}$ | $10.69\text{ s}$ | $8.23\text{ s}$ | $9.06\text{ s}$ |
| `load duration` | $4.01\text{ ms}$ | $7.93\text{ ms}$ | $2.63\text{ ms}$ | $4.86\text{ ms}$ |
| Memory (RAM / Swap) | $13.75\text{ GB} / 6.89\text{ GB}$ | $14.44\text{ GB} / 6.32\text{ GB}$ | — | $\sim 14.10\text{ GB} / \sim 6.61\text{ GB}$ |[cite: 1]

---

## 3.3. Experimental Results and System Behavior

* **Factual grounding and abstention:** across all three tiers and all runs, `qwen3.5:9b` accurately answered questions grounded in the provided excerpts and explicitly reported the absence of per-diem rates for business trips instead of fabricating values[cite: 1]. Consistent behavior was confirmed across a five-scenario edge-case suite (`test_5_inputs.py`) executed against `corp-rag-assistant`: direct factual queries and false-premise checks were answered strictly from the text, unanswerable queries (such as corporate parking and VHI/DMI clinic lists) triggered `grounded_in_context: false` with `confidence: 0.0`, and ambiguous queries enumerated both relevant policy clauses (`Section 3.1` and `Section 4.4`).
* **Structured output and citation behavior:** responses constrained by the `RagAnswer` schema (`answer`, `sources`, `grounded_in_context`, `confidence`) consistently passed Pydantic validation; however, when the source document title changed between test cases (e.g., from a leave policy to a remote-work policy), the model occasionally left `sources` empty if the prompt contained only a single narrow citation example, underscoring the need to standardize chunk metadata formatting in the prompt.
* **Latency scaling with context:** mean `total duration` increased from $3.38\text{ s}$ at the baseline tier to $8.07\text{ s}$ at the $\sim 2.2\text{K}$ tier and $9.06\text{ s}$ at the $\sim 4\text{K}$ threshold tier, driven primarily by `prompt eval duration` ($1.87\text{ s}$, $5.85\text{ s}$, and $6.80\text{ s}$ on average). Token generation speed (`eval rate`) remained consistent across runs ($32.80\text{–}45.66\text{ tok/s}$).
* **Prefix caching and `/clear` behavior:** `prompt eval count` continued to accumulate across consecutive turns in the interactive session even after `/clear`, while `prompt eval cached` absorbed a large share of tokens ($5,106\text{–}6,155$ tokens in the baseline series and $6,675\text{–}12,573$ tokens in subsequent series). Model load overhead remained negligible ($1.81\text{–}7.93\text{ ms}$). When `prompt eval cached` dropped to $9$ tokens in Run 3 of the $\sim 4\text{K}$ tier, `prompt eval rate` rose to $288.89\text{ tok/s}$, yielding $8.23\text{ s}$ total duration.
* **Memory and swap pressure:** on the 18 GB Unified Memory testbed, used memory ranged from $12.90\text{ GB}$ to $15.41\text{ GB}$, while swap reached $5.26\text{–}6.89\text{ GB}$ with transient load spikes on the memory pressure graph during heavier runs[cite: 1].

---

## 3.4. Justification of Cloud Fallback Under Critical Conditions

Under the operating assumption that cloud fallback improves overall system behavior when critical conditions arise, routing from the local M3 Pro node to a cloud model is justified in the following scenarios:

* **High-stakes / critical operational incidents and time-sensitive escalations:** when queries concern critical service incidents (such as P1 escalations) or high-consequence decisions where low latency, high responsiveness, and strong reasoning/synthesis reliability are critical to system effectiveness, offloading to cloud fallback avoids local queue buildup and latency degradation.
* **Complex multi-document synthesis and large-context analysis:** when requests require aggregating broad context windows near or above the $\sim 4\text{K}$ threshold—where local `prompt eval duration` reaches $6.10\text{–}8.06\text{ s}$ and `total duration` reaches up to $10.69\text{ s}$—cloud fallback provides higher headroom without compounding local memory/swap pressure on 18 GB RAM.
* **Peak burst traffic beyond single-node capacity:** during traffic spikes ($15\text{–}20\text{ requests/min}$) that exceed the local node's practical throughput ceiling ($\sim 12\text{ requests/min}$), cloud spillover keeps end-to-end response times predictable while preserving local execution for routine and privacy-sensitive queries (subject to pre-send masking of sensitive entities)[cite: 1].

---

## 3.5. Practical Technical Implementation of Criticality Monitoring and Automatic Fallback

To prevent oscillation (*flapping*) between the local Ollama node and cloud APIs (`gpt-4o-mini` / `gpt-4o`), criticality monitoring and failover should be implemented inside a dedicated RAG router/orchestrator rather than inside the prompt logic itself[cite: 1]. At the local client boundary, this is reinforced by explicit request timeouts (`httpx.Client(timeout=...)`), separate exception handling for transport/HTTP failures versus schema violations (`ValidationError`), and clear separation between **managed data-insufficiency abstention** (`grounded_in_context: false`, `confidence: 0.0` on valid JSON) and **contract/schema rejection**.

### 3.5.1. Criticality Signals and Sliding-Window Evaluation

The router evaluates telemetry over a rolling window (e.g., the last $30\text{–}60\text{ s}$ or last $M = 10$ requests) across four signal groups:

1. **Response latency & prefill growth:** `total duration` exceeding a SLA threshold (e.g., $> 6.5\text{ s}$ for routine queries or $> 9.0\text{ s}$ near $\sim 4\text{K}$ context) or `prompt eval duration` rising sharply due to large context windows.
2. **Queue depth & arrival rate:** active/queued requests approaching the single-stream local ceiling ($\sim 12\text{ requests/min}$ for $\sim 200$ output tokens) or queue wait time rising above a target bound (e.g., $> 1.5\text{ s}$).
3. **Memory & swap pressure on the 18 GB node:** host memory usage crossing a high-water mark (e.g., $> 15.0\text{ GB}$ of $18\text{ GB}$), active swap expansion above the observed baseline ($\sim 5.26\text{–}6.89\text{ GB}$), or Ollama timeout/HTTP errors.
4. **Request criticality & privacy classification:** explicit priority flags (e.g., P1 incident escalation), complex multi-document synthesis, and document sensitivity labels (`public_internal`, `masked_allowed`, `strict_local_only`)[cite: 1].

### 3.5.2. State Machine, Hysteresis, and Pre-Cloud Masking

Automated switching follows a three-state finite state machine with hysteresis and a cooldown timer [estimate]:

| State | Entry Condition | Router Behavior | Exit Condition |
| :--- | :--- | :--- | :--- |
| `LOCAL_NORMAL` | Initial state or verified recovery | Semantic cache $\rightarrow$ local `qwen3.5:9b` (`/set nothink`) | $\ge K$ of $M$ requests breach latency/error thresholds, queue exceeds limit, or memory/swap/health trigger fires |
| `DEGRADED_FALLBACK` | Criticality trigger activated | Cache $\rightarrow$ cloud fallback (with PII/secret redaction) for eligible requests; `strict_local_only` items stay local | Cooldown window expires (e.g., $180\text{ s}$) and metrics drop below stricter hysteresis thresholds |
| `RECOVERING` | Cooldown finished and window healthy | Canary share (e.g., $10\text{–}20\%$ of eligible traffic) routed to local node to verify latency and memory/swap stability | Consecutive healthy windows $\rightarrow$ `LOCAL_NORMAL`; any breach $\rightarrow$ `DEGRADED_FALLBACK` |[cite: 1]

Practical engineering steps for deployment:

* **Single routing facade:** place a lightweight service (e.g., Python/FastAPI or Go gateway) in front of Redis/Qdrant semantic cache, local Ollama (`http://localhost:11434`), and the cloud LLM client with per-route timeouts and retries.
* **Rule + NER/regex redaction before external calls:** strip/mask emails, phone numbers, tokens/API keys, credentials, and restricted contract identifiers before building the cloud payload; block external export for documents tagged `strict_local_only`.
* **Hysteresis & gradual ramp-up:** use separate enter and exit thresholds (e.g., enter fallback at mean latency $> 7.0\text{ s}$ or queue $> 3$; exit only when mean latency $< 3.8\text{ s}$ and queue $\le 1$ after a $3\text{ min}$ cooldown), then ramp local traffic gradually ($15\% \rightarrow 50\% \rightarrow 100\%$)[cite: 1].

---

## 3.6. Additional Project Cost Calculation for Automated Fallback

To quantify the incremental cost of adding automated fallback control and cloud spillover on top of the baseline local TCO ($\$74.65/\text{month}$ from Chapter 2), below is an engineering cost model over a 30-day month [estimate]:

### 1. Additional Engineering & Gateway Infrastructure Cost [estimate]

* **Router & redaction service hosting:** running the routing/masking/telemetry service on existing local/internal container runtime incurs $\$0$ additional hardware CAPEX; if hosted on a small cloud VM/container instance for HA, budget roughly $\$10.00\text{–}\$20.00/\text{month}$ (baseline estimate: $\$12.00/\text{month}$).
* **Maintenance & threshold tuning:** ongoing monitoring, redaction-rule updates, and fallback threshold review—estimated at $0.5\text{ h/month}$ at $\$20/\text{h} = \$10.00/\text{month}$.
* **Subtotal (control plane & ops overhead):** approximately $\$22.00/\text{month}$ (or $\$10.00/\text{month}$ if hosted strictly on existing internal infrastructure without a separate paid VM) [estimate][cite: 1].

### 2. Incremental Cloud Spillover Token Cost (Using Chapter 2 Unit Economics) [estimate]

Using the Chapter 2 token baseline ($\sim 1,200$ input tokens and $\sim 200$ output tokens per query) and `gpt-4o-mini` pricing ($\$0.15 / 1\text{M}$ input, $\$0.60 / 1\text{M}$ output, or $\approx \$0.00030/\text{query}$ uncached; $\approx \$0.000225/\text{query}$ at $25\%$ cache hit rate):

* **Baseline / Planned profile ($90,000\text{ req/month}$, $25\%$ cache $\rightarrow 67,500\text{ LLM queries}$):** if only $\sim 5\%$ of non-cached queries spill over to `gpt-4o-mini` during occasional spikes ($\sim 3,375\text{ cloud queries/month}$), incremental token cost is $3,375 \times \$0.000225 \approx \$0.76/\text{month}$.
* **Peak profile ($300,000\text{ req/month}$, $25\%$ cache $\rightarrow 225,000\text{ LLM queries}$):** with $30\%$ spillover to `gpt-4o-mini` ($\sim 67,500\text{ cloud queries/month}$), incremental token cost is $67,500 \times \$0.000225 \approx \$15.19/\text{month}$ (rounded to $\sim \$20.25/\text{month}$ in Chapter 2 when accounting for uncached/burst variance)[cite: 1].

### Table 3.4. Incremental Monthly Cost of Automated Fallback Control (USD, 30-day basis) [estimate]

| Cost Component | Baseline / Planned ($90\text{k req/mo}$) | Peak ($300\text{k req/mo}$) | Notes & Assumptions [estimate] |
| :--- | :---: | :---: | :--- |
| Local M3 Pro TCO (from Ch. 2) | $\$74.65$ | $\$74.65$ | Fixed baseline across tiers |
| Control-plane VM / hosting (optional) | $\$12.00$ | $\$12.00$ | $\$0$ if co-located on existing internal host |
| Routing & redaction maintenance ($0.5\text{ h/mo}$) | $\$10.00$ | $\$10.00$ | Threshold tuning & rule checks at $\$20/\text{h}$ |
| Cloud spillover tokens (`gpt-4o-mini`, $25\%$ cache) | $\$0.76$ | $\$15.19\text{–}\$20.25$ | $\sim 5\%$ spillover in baseline; $\sim 30\%$ spillover at peak |
| **Total Monthly Cost with Fallback** | **$\$97.41$** | **$\$111.84\text{–}\$116.90$** | **Additional cost: $+\$22.76/\text{mo}$ (planned), $+\$37.19\text{–}\$42.25/\text{mo}$ (peak)** |[cite: 1]

---

## 3.7. Summary Conclusions for the Local RAG Node

1. **Keep retrieved context focused:** passing a compact set of high-relevance chunks reduces `prompt eval duration` and limits memory/swap pressure on an 18 GB node[cite: 1].
2. **Use `/set nothink` (and `"think": False`) for direct policy lookup:** disabling internal reasoning tokens and locking role parameters in `Modelfile` (`corp-rag-assistant`, `temperature: 0.1`, `num_ctx: 4096`) improves response speed and determinism when exact excerpt grounding is required.
3. **Separate managed abstention from schema errors while automating fallback:** combining explicit timeouts, strict response validation (`RagAnswer`), and managed abstention on missing data (`grounded_in_context: false`) with sliding-window criticality checks, hysteresis/cooldown recovery, and pre-cloud masking preserves reliability, privacy, and baseline cost-efficiency under critical or peak conditions.
4. **Maintain cache discipline, environment diagnostics, and index freshness:** prefix/semantic caching, routine `.venv` and Ollama API health verification, and timely re-indexing of updated policies keep latency low and prevent outdated guidance.
