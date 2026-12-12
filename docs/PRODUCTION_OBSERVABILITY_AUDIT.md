# Production Observability Audit
## Egyptian Civil Code RAG Platform

**Audit Date:** 2026-11-23  
**Auditor:** Senior AI/MLOps Engineer  
**Repository:** `d:\Documents\egyptian-civil-code-rag`

---

## 1. Existing Architecture

### 1.1 Service Topology

```
┌─────────────────────────────────────────────────────────────────┐
│                     Docker Compose Stack                        │
│                                                                 │
│  init-models → indexer → api (:8000) ← prometheus (:9090)     │
│                              ↓              ↓                   │
│                           qdrant       pushgateway (:9091)      │
│                           (:6333)         ↓                     │
│                                        grafana (:3000)          │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 Application Architecture

| Layer | Component | Location |
|---|---|---|
| API | FastAPI + uvicorn | `src/api/main.py` |
| Orchestration | Orchestrator (PII→retrieval→write→critic loop) | `src/agents/orchestrator.py` |
| Retrieval | HybridRetriever (dense + BM25 + RRF) | `src/rag/retrieval/hybrid.py` |
| Embedding | sentence-transformers (multilingual-e5-small) | `src/rag/embedding/embedder.py` |
| Reranking | VoyageAI cross-encoder (optional) | `src/rag/reranking/reranker.py` |
| Generation | OpenAI-compatible LLM client (Ollama) | `src/rag/generation/llm_client.py` |
| Validation | CriticAgent (deterministic, offline) | `src/rag/validation/critic.py` |
| Vector Store | Qdrant (embedded or server mode) | `src/rag/indexing/vector_store.py` |
| Corpus | Egyptian Civil Code (Arabic, ~1500 articles) | `data/serving/chunks.json` |

### 1.3 RAG Pipeline Stages

```
Query → PII Redaction → Injection Guard → Query Analysis → 
  → [BM25 Retrieval + Dense Retrieval] → RRF Fusion → 
  → Article Pinning (explicit numbers) → Reranking →
  → Writer (LLM) → CriticAgent → [Revise if needed] →
  → Citation Assembly → Response
```

### 1.4 Dependency Versions

| Package | Constraint | Purpose |
|---|---|---|
| fastapi | ≥0.115.0 | API framework |
| mlflow | ≥2.16.0 | Experiment tracking |
| prometheus-client | ≥0.20.0 | Metrics |
| ragas | ≥0.1.16 | RAG evaluation |
| datasets | ≥2.20.0 | HuggingFace datasets |
| qdrant-client | ≥1.10.0 | Vector store |
| sentence-transformers | ≥3.0.0 | Embedding |
| langfuse | ≥2.44.0,<3 | Optional tracing (extra) |

---

## 2. Current Observability Architecture

### 2.1 Prometheus Instrumentation

**Registry:** Custom `CollectorRegistry()` in `src/rag/monitoring/exporter.py`

**Scrape endpoint:** `GET /metrics` (Prometheus pull model)

**Current metrics:**

| Metric Name | Type | Labels | Notes |
|---|---|---|---|
| `rag_queries_total` | Counter | — | Incremented per request (including cached) |
| `rag_query_latency_ms` | Histogram | — | Buckets: 50..60000 ms |
| `rag_cache_events_total` | Counter | `cache`, `result` | embedding / answer, hit / miss |
| `rag_faithfulness_score` | Gauge | — | From `data/eval/ragas_scores.json` at scrape time |
| `rag_embedding_drift_mmd` | Gauge | — | MMD from drift history |
| `rag_embedding_drift_cosine` | Gauge | — | Cosine drift from drift history |
| `rag_critic_verdicts_total` | Counter | `verdict` | passed / failed / refusal |
| `rag_critic_grounding` | Histogram | — | Buckets: 0.2..1.0 |
| `rag_answer_revisions_total` | Counter | — | Writer revisions |
| `rag_pii_redactions_total` | Counter | `kind` | PII types |
| `rag_web_fallback_total` | Counter | — | Web search fallbacks |
| `rag_explicit_article_queries_total` | Counter | — | Queries naming article numbers |
| `rag_ragas_metric` | Gauge | `metric` | All RAGAS scores by name |
| `rag_faithfulness_alert` | Gauge | — | 1 if below threshold |
| `rag_embedding_drift_delta` | Gauge | `kind`, `ref` | Drift change |
| `rag_embedding_drift_delta_alert` | Gauge | — | Drift movement alert |

**Missing metrics (critical gaps):**
- No HTTP request counter (`http_requests_total`) — referenced in alerts but never registered
- No per-stage RAG latency histograms
- No tool-call metrics at all — no `agent_tool_calls_total`, no tool latency
- No in-progress request gauge
- No token usage counters
- No retrieval quality metrics (Recall@K, MRR, NDCG)
- No evaluation coverage metrics

### 2.2 Latency Unit Problem

`rag_query_latency_ms` is in **milliseconds** but Prometheus convention is **seconds**. The alert rule references `> 8000` which is 8 seconds in ms. The `humanizeDuration` Grafana filter interprets values as seconds, causing all latency display values to show ~1000x higher than actual. This is the source of the **p50/p95/p99 = 1 minute** anomaly.

### 2.3 Grafana Dashboard Problems

**Single dashboard:** `civil_code_rag.json` (1231 lines)

**Problems identified:**
1. `rag_query_latency_ms` unit mismatch — Grafana `unit: "s"` on a ms histogram causes wrong display
2. Alert panels reference `http_requests_total{status=~"5.."}` — metric does not exist in the app
3. No Tool Performance Dashboard despite tool calls happening via `SearchDocumentsTool`
4. `[object Object]` legend — this appears in charts where `legendFormat` uses `{{label}}` for a metric with no such label (e.g. `rag_critic_verdicts_total` without `{verdict!=""}` filter, or where the label key interpolation fails because Grafana receives an unlabeled series)
5. Missing dashboards: Agent Tools, MLflow experiments, Cost, Infrastructure
6. Alert thresholds are hardcoded; not environment-configurable

### 2.4 Alert Configuration Problems

| Alert | Problem |
|---|---|
| `FaithfulnessBelowThreshold` | Fires immediately after scrape; no data gap protection |
| `HighHTTP5xxRate` | References `http_requests_total` which is never registered |
| `APIDown` | Uses `up{job="api"}` but job label in prometheus.yml is `civil-code-rag` |
| `QdrantDown` | Uses `up{job="qdrant"}` — no Qdrant scrape job defined |
| `HighP95Latency` | Threshold is 8000 ms on ms histogram — correct numerically but confusing |

---

## 3. Existing MLflow Capabilities

**Version:** ≥2.16.0 (installed in .venv)  
**Backend:** SQLite (`sqlite:///mlflow.db`)  
**Experiment:** Single experiment `civil-code-rag` (config: `settings.mlflow_experiment_name`)  
**UI:** `mlflow ui --backend-store-uri sqlite:///mlflow.db` → localhost:5000

**Currently tracked:**
- Chunking experiments (chunk size, overlap, BM25 hit@K, MRR) — `mlflow_chunking_experiments.py`
- RAGAS scores (faithfulness, relevancy, precision, recall) — `ragas_runner.py`
- Run naming: `run_name` per strategy or `"ragas-eval"`

**MLflow gaps:**
1. Single experiment for all concerns — no logical separation
2. RAGAS runner calls `mlflow.set_experiment()` and `mlflow.start_run()` inside `run()` — coupling evaluation and tracking
3. No MLflow tracing (MLflow ≥2.14 supports `mlflow.tracing`; not used)
4. No dataset versioning via MLflow
5. No model registration
6. No baseline comparison workflow
7. No prompt versioning tracked in MLflow
8. No agent execution tracking
9. No cost tracking

---

## 4. Prometheus Configuration Problems

### 4.1 Scrape Configuration

**`monitoring/prometheus.yml`**
```yaml
scrape_configs:
  - job_name: civil-code-rag    # ← job name does NOT match alert {job="api"}
    targets: ["127.0.0.1:8000"] # ← breaks in Docker (should be "api:8000")
  - job_name: pushgateway
    targets: ["pushgateway:9091"]
```

**Problems:**
- `127.0.0.1:8000` does not resolve inside Docker network — should be `api:8000`
- Alert `APIDown` uses `up{job="api"}` but job is `civil-code-rag`
- No node_exporter scrape for infrastructure metrics
- No Qdrant scrape job despite `QdrantDown` alert

### 4.2 Metric Naming Convention Violations

- `rag_query_latency_ms` — suffix `_ms` violates Prometheus convention of using base units; should be `rag_query_duration_seconds`
- `rag_critic_grounding` — Histogram without `_seconds` or unit suffix; ambiguous
- No `_total` suffix on `rag_embedding_drift_mmd` (Gauge — correct, not counter, so OK)

### 4.3 Histogram Bucket Problems

`rag_query_latency_ms` buckets: `(50, 100, 250, 500, 1000, 2000, 3000, 5000, 8000, 12000, 20000, 30000, 60000)`

- Units are ms, not seconds — Prometheus histograms should use seconds
- `histogram_quantile()` with `sum by (le)` over ms values gives ms result — the alert `> 8000` works numerically but all Grafana `humanizeDuration` is broken
- After correcting to seconds, buckets should be: `(0.05, 0.1, 0.25, 0.5, 1, 2, 3, 5, 8, 12, 20, 30, 60)`

### 4.4 Missing `http_requests_total` Metric

The alert `HighHTTP5xxRate` and several Grafana panels reference `http_requests_total{status=~"5.."}` but no such metric is registered anywhere in the codebase. This alert will never fire and all HTTP error rate panels show empty results.

---

## 5. Tool Performance Monitoring Gap Analysis

### 5.1 Current State

The Tool Performance Dashboard reporting 14 tool calls across 7 tools (`analyze_retrieval_quality`, `calculator`, `format_currency`, `generate_k8s_manifest`, `get_weather`, `recommend_config_changes`, `search_traces`) refers to **demo/test data** that was pushed to the Pushgateway from a test script. These tools **do not exist in the production codebase**.

The actual production tools are:
- `SearchDocumentsTool` (`src/tools/search_documents.py`) — primary retrieval tool
- `TavilySearchTool` (`src/tools/tavily_search.py`) — web search fallback

**No Prometheus metrics exist for tool execution** in the production code.

### 5.2 `[object Object]` Bug Root Cause

The `[object Object]` legend appears in Grafana when:
1. A `legendFormat` template uses `{{tool_name}}` (or similar) 
2. The metric series has the label present but the query returns no actual data
3. Grafana receives the label key as a JavaScript object rather than a string

**Actual cause:** The Pushgateway-pushed demo data included `tool_name` labels. When Grafana queries `rate(agent_tool_calls_total[5m])` and groups by `{{tool_name}}`, if the data series expires from Prometheus (after 5m+ stale timeout with no new data), Grafana renders an empty string label as `[object Object]` in some panel types, particularly `table` panels with `fieldConfig.overrides` that map display names.

The fix is not to hardcode tool names but to ensure:
- Actual production metrics are continuously scraped (not Pushgateway-only)
- `legendFormat` uses `{{label_name}}` correctly
- The `tool_name` label is populated from the actual metric, not from a transform

---

## 6. RAG Evaluation — Faithfulness = 0% Root Cause

**File:** `data/eval/ragas_scores.json`
```json
{
  "faithfulness": 0.0,
  "answer_relevancy": 0.889,
  "context_precision": 1.0,
  "context_recall": 1.0
}
```

### 6.1 Root Cause Analysis

**Faithfulness = 0.0 is a RAGAS evaluation error, not an actual faithfulness failure.**

Evidence:
- `context_precision = 1.0` and `context_recall = 1.0` — retrieval is perfect
- `critic_pass_rate = 1.0` — the deterministic CriticAgent accepted the answer
- `answer_relevancy = 0.889` — answer is relevant to the question

**RAGAS faithfulness** works by decomposing the answer into claims and checking each against the contexts using an LLM-as-judge. The local Ollama model (`qwen2.5:3b`) likely:
1. Fails to decompose Arabic claims correctly (English-centric decomposition prompts)
2. Returns an empty claim list → denominator = 0 → result = NaN → stored as 0.0
3. Or the model responds in an unexpected format and RAGAS returns 0 by default

**Code issue in `ragas_runner.py`:**
```python
scores = {k: float(v) for k, v in raw_scores.items()}
```
If `v` is `NaN`, `float(NaN)` = `nan`, but `json.dumps` serializes `nan` as `NaN` (invalid JSON in strict mode). The file shows `0.0` — meaning RAGAS either returned 0.0 directly or the conversion silently dropped NaN to 0.

**Missing distinction:** The system conflates:
- `EVALUATION_ERROR` (evaluator failed)
- `EVALUATION_NOT_RUN` (not measured)
- `FAIL` (measured and low)

All three currently appear identical as `0.0`.

---

## 7. Performance Bottlenecks

| Bottleneck | Location | Evidence |
|---|---|---|
| LLM generation (Ollama local) | `llm_client.py` | `llm_timeout_seconds=120s` — dominant latency |
| Embedding (CPU inference) | `embedder.py` | No GPU; sentence-transformers on CPU |
| Reranking (VoyageAI API) | `reranker.py` | External API; `voyage_timeout_seconds=15s` |
| BM25 search (RAM) | `sparse.py` | In-process BM25Index rebuilt on each startup |
| Cold start | `main.py` | Pipeline built lazily on first request — first request blocked |

---

## 8. Reliability Risks

| Risk | Severity | Description |
|---|---|---|
| Duplicate code in `main.py` | HIGH | The `_answer()` function body is duplicated (lines 646-756). `ask()` has two return statements (lines 764-765). Dead code path after `return`. |
| `OrchestratorResult` dataclass duplication | HIGH | Fields are defined twice (lines 61-70 repeat lines 51-60) |
| Single experiment for all MLflow runs | MEDIUM | All experiments mixed in one namespace |
| MLflow SQLite in production | MEDIUM | SQLite backend deprecated in MLflow for production |
| `rag_faithfulness_score` stale | MEDIUM | Loaded from file at scrape time — can be stale indefinitely |
| Prometheus target `127.0.0.1:8000` | HIGH | Will fail in Docker networking |
| Alert references non-existent metrics | HIGH | Alerts silently never fire |
| CriticAgent grounding threshold = 0.6 | MEDIUM | May be too lenient for legal accuracy |

---

## 9. Security and Privacy Risks

| Risk | Current State | Required Action |
|---|---|---|
| API keys in metrics labels | Not present — labels are bounded | ✅ No action needed |
| PII in query logs | Redacted before logging | ✅ Existing guard |
| MLflow artifacts | No secrets — only params/metrics | ✅ No action needed |
| Prometheus scrape endpoint | Unauthenticated HTTP `/metrics` | ⚠️ Acceptable for internal; add auth if external |
| VoyageAI key in env | Loaded via pydantic-settings from `.env` | ✅ Not committed |
| `rag_pii_redactions_total` label `kind` | Only PII category, not content | ✅ Safe |

---

## 10. Prioritized Remediation Plan

### Priority 1 — Critical (immediate)

| # | Issue | File(s) | Action |
|---|---|---|---|
| 1.1 | Duplicate code in `main.py` and `orchestrator.py` | `api/main.py`, `agents/orchestrator.py` | Remove dead code blocks |
| 1.2 | `http_requests_total` metric missing | `rag/monitoring/exporter.py` | Add HTTP instrumentation middleware |
| 1.3 | Prometheus target `127.0.0.1:8000` | `monitoring/prometheus.yml` | Fix to `api:8000` for Docker; use `local/prometheus.yml` for local |
| 1.4 | Alert `job` label mismatch | `monitoring/alerts.yml` | Fix `job="api"` → `job="civil-code-rag"` |
| 1.5 | Latency unit (ms vs s) | `exporter.py`, dashboards | Migrate `rag_query_latency_ms` → `rag_query_duration_seconds` |

### Priority 2 — High (this sprint)

| # | Issue | Action |
|---|---|---|
| 2.1 | Zero tool metrics | Add `agent_tool_*` metrics to `SearchDocumentsTool` and `TavilySearchTool` |
| 2.2 | Faithfulness 0% | Fix `ragas_runner.py` to distinguish NaN/error/0; add `NOT_EVALUATED` state |
| 2.3 | `[object Object]` legend | Fix dashboard `legendFormat` and ensure production metrics populate labels |
| 2.4 | MLflow experiment organization | Create named experiments per domain |
| 2.5 | Missing Grafana dashboards | Create: Tool Performance, MLflow, Cost, Infrastructure |

### Priority 3 — Medium (next sprint)

| # | Issue | Action |
|---|---|---|
| 3.1 | No per-stage RAG latency | Add Histogram per pipeline stage |
| 3.2 | No retrieval quality metrics | Add Recall@K, MRR, NDCG instrumentation |
| 3.3 | No token usage tracking | Add input/output token counters |
| 3.4 | MLflow agent tracing | Integrate MLflow tracing for orchestrator runs |
| 3.5 | Legal regression suite | Expand Mona/Hany test; add adversarial cases |

### Priority 4 — Low (backlog)

| # | Issue | Action |
|---|---|---|
| 4.1 | SQLite MLflow → PostgreSQL | For production multi-user MLflow |
| 4.2 | Alert stale data protection | Add `absent()` guards on RAGAS gauge alerts |
| 4.3 | Load testing | Locust file exists but not in CI |

---

## 11. Code Quality Issues Found

### `src/api/main.py`
- **Dead code:** Lines 646–765 are a copy-paste of lines 512–645. The second `_answer()` body is unreachable. The `ask()` function has two `return` statements; the second (line 765) is never reached.
- **Fix:** Remove lines 646–765 and the duplicate `return` on line 765.

### `src/agents/orchestrator.py`
- **Duplicate dataclass fields:** `OrchestratorResult` defines the same fields twice (lines 51–60 and 61–70). The second block lacks `evidence_chunks` which was added in a later edit.
- **Fix:** Remove the duplicate field block (lines 61–70).

### `src/rag/evaluation/ragas_runner.py`
- **NaN handling:** `float(NaN)` stores NaN silently; JSON serialization loses the NaN → 0.0
- **MLflow inside evaluation runner:** Couples evaluation to tracking; makes testing harder
- **Fix:** Separate evaluation and tracking; handle NaN explicitly

---

## 12. Observability Gap Summary

```
                    ┌─────────────────────────────────┐
                    │         GAP HEATMAP             │
                    │                                 │
Prometheus:         │ HTTP metrics:          MISSING  │
                    │ Tool metrics:          MISSING  │
                    │ RAG stage latency:     MISSING  │
                    │ Token counters:        MISSING  │
                    │ Retrieval quality:     MISSING  │
                    │                                 │
MLflow:             │ Experiment org:        POOR     │
                    │ Agent tracing:         MISSING  │
                    │ Dataset versioning:    MISSING  │
                    │ Cost tracking:         MISSING  │
                    │                                 │
Grafana:            │ Tool dashboard:        MISSING  │
                    │ Cost dashboard:        MISSING  │
                    │ Infra dashboard:       MISSING  │
                    │ [object Object] bug:   PRESENT  │
                    │                                 │
Evaluation:         │ Faithfulness 0%:       BUG      │
                    │ NaN handling:          BROKEN   │
                    │ Offline vs online:     MIXED    │
                    └─────────────────────────────────┘
```
