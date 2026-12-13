# Grafana Dashboards Specification & Operations Guide

## 1. Overview

The monitoring suite for the Egyptian Civil Code RAG & AI Agent Platform consists of seven purpose-built Grafana dashboards located in `monitoring/grafana/dashboards/`. These dashboards provide 360-degree observability spanning infrastructure health, pipeline stage latencies, agent tool performance, LLM generation quality, and token cost economics.

---

## 2. Dashboards Inventory

| Dashboard File | Title | UID | Primary Target Audience |
|---|---|---|---|
| `civil_code_rag.json` | Egyptian Civil Code RAG — Monitoring | `civil-code-rag` | Operations & Platform Engineers |
| `rag_quality.json` | RAG Quality & Evaluation | `rag-quality-eval` | AI Engineers & Legal ML Researchers |
| `retrieval_performance.json` | Retrieval Performance | `rag-retrieval-perf` | Search & Vector Database Engineers |
| `tool_performance.json` | Agent & Tool Performance | `agent-tool-performance` | Agent Architects & Core Engineers |
| `mlflow_experiments.json` | MLflow Experiment Monitoring | `mlflow-experiments` | MLOps & Experimentation Specialists |
| `cost_efficiency.json` | Cost and Efficiency | `cost-efficiency` | Engineering Leadership & FinOps |
| `infrastructure.json` | Infrastructure | `infrastructure-overview` | DevOps & Site Reliability Engineers |

### Direct URLs (local stack)

With Grafana on `http://127.0.0.1:3000` and Prometheus provisioned as the default
datasource, every page is reachable directly:

| Dashboard | URL |
|---|---|
| System overview | http://127.0.0.1:3000/d/civil-code-rag |
| RAG quality & evaluation | http://127.0.0.1:3000/d/rag-quality-eval |
| Retrieval performance | http://127.0.0.1:3000/d/rag-retrieval-perf |
| Agent & tool performance | http://127.0.0.1:3000/d/agent-tool-performance |
| MLflow experiments | http://127.0.0.1:3000/d/mlflow-experiments |
| Cost & efficiency | http://127.0.0.1:3000/d/cost-efficiency |
| Infrastructure | http://127.0.0.1:3000/d/infrastructure-overview |

The full list is also available in Grafana under **Dashboards** (URL
http://127.0.0.1:3000/dashboards).

---

## 3. Deep Dive into Dashboards

### 3.1 `tool_performance.json` & The `[object Object]` Legend Fix
- **Root Cause of Original Visualization Bug:**
  In the legacy dashboard, panels aggregated metrics across label dimensions using Grafana transformations without specifying explicit series `legendFormat` strings. Because Prometheus returns metric label sets as JSON objects (`{tool_name: "calculator", status: "success"}`), the default JavaScript renderer converted the dictionary into the string `[object Object]`.
- **Engineering Fix Applied:**
  Every panel query has been explicitly assigned standard Mustache templated format strings:
  - Tool Invocation Rate: `legendFormat: "{{tool_name}} ({{status}})"`
  - Tool Latency: `legendFormat: "{{tool_name}}"`
  - Tool Errors: `legendFormat: "{{tool_name}} - {{error_type}}"`
  - Tool Retries: `legendFormat: "{{tool_name}} - {{retry_reason}}"`
- **Panels Included:**
  1. *Total Tool Calls (Stat Panel):* `sum(agent_tool_calls_total)`
  2. *Tool Execution Rate (Timeseries):* `sum(rate(agent_tool_calls_total[1m])) by (tool_name, status)`
  3. *Tool p95 Latency (Timeseries):* `histogram_quantile(0.95, sum(rate(agent_tool_execution_duration_seconds_bucket[5m])) by (le, tool_name))`
  4. *Tool Error Breakdown (Bar Gauge):* `sum by (tool_name, error_type) (agent_tool_errors_total)`
  5. *Tool Concurrent Executions (Gauge):* `sum by (tool_name) (agent_tool_in_progress)`
  6. *Tool Retries & Timeouts (Timeseries):* `sum(rate(agent_tool_retries_total[5m])) by (tool_name)` and `sum(rate(agent_tool_timeouts_total[5m])) by (tool_name)`

---

### 3.2 `civil_code_rag.json` (System Overview)
- **Purpose:** High-level executive dashboard tracking availability, query volume, end-to-end latency percentiles, and citation validation rates.
- **Key Panels:**
  - *Query Throughput (QPS):* `sum(rate(rag_queries_total[1m]))`
  - *End-to-End Latency Percentiles (p50, p95, p99):* PromQL `histogram_quantile` against `rag_query_duration_seconds_bucket`.
  - *Pipeline Stage Latency Stack:* Area chart showing seconds spent in `query_analysis`, `retrieval`, `reranking`, `generation`, and `validation`.
  - *Citation Response State Distribution:* Proportion of responses marked `ANSWER_SUPPORTED`, `ANSWER_CONDITIONAL`, `INSUFFICIENT_EVIDENCE`, `SOURCE_UNVERIFIED`, and `OUT_OF_SCOPE`.

---

### 3.3 `rag_quality.json` (Quality & Evaluation)
- **Purpose:** Real-time visibility into RAGAS evaluation scores and ground-truth legal regression tests.
- **Key Panels:**
  - *Faithfulness Gauge:* Guarded against false zeroes; displays latest non-null score with green threshold (>0.85), yellow (0.70-0.85), red (<0.70).
  - *Answer Relevancy Gauge:* Target >0.85.
  - *Context Precision & Recall Timeseries:* Tracks historical trends across evaluation runs.
  - *Golden Set Regression Pass Rate:* Direct percentage of statutory queries retrieving ground-truth legal articles.

---

### 3.4 `retrieval_performance.json` (Retrieval & Drift)
- **Purpose:** Deep inspection of the hybrid retrieval layer (BM25 + Dense Qdrant vector search + Cross-Encoder reranking).
- **Key Panels:**
  - *Hybrid Candidate Generation Counts:* Number of candidates fetched before reranking.
  - *Dense vs Sparse Contribution:* Relative scoring weights under `hybrid_search_alpha`.
  - *Reranking Score Shifts:* Difference in rank between raw retrieval and cross-encoder output.
  - *Article ID Distribution:* Heatmap showing most frequently retrieved articles (detecting retrieval hotspots or drift).

---

### 3.5 `mlflow_experiments.json` (MLflow Tracking)
- **Purpose:** Observability into active MLflow experiments and run lineage.
- **Key Panels:**
  - *Active Experiment Registry Status:* Status indicator for the 8 canonical experiments.
  - *Runs Logged per Experiment:* Counter tracking run frequency across chunking, retrieval, and evaluation.
  - *Model Registry Version Tracking:* Current active model version and deployment state.

---

### 3.6 `cost_efficiency.json` (FinOps & Token Economics)
- **Purpose:** Continuous cost tracking, token efficiency ratios, and cache economics.
- **Key Panels:**
  - *Input vs Output Token Throughput:* `sum(rate(rag_tokens_total[5m])) by (type)`.
  - *Token Consumption per Stage & Tool:* Identifies costly prompt contexts or bloated system instructions.
  - *Cost per 1k Queries:* Extrapolated USD cost based on token prices.

---

### 3.7 `infrastructure.json` (Service Health)
- **Purpose:** Low-level container and runtime metrics.
- **Key Panels:**
  - *FastAPI Service Uptime & Request Status Codes:* 2xx, 4xx, 5xx breakdown.
  - *In-flight HTTP Connections:* Active socket gauge.
  - *Qdrant Vector DB Connectivity & Latency:* Healthcheck status.
  - *Prometheus Scrape Health:* Target availability (`up{job="civil-code-rag"}`).

---

## 4. Provisioning & Deployment

Dashboards are configured for automated provisioning via Grafana's standard configuration:
```yaml
# monitoring/grafana/provisioning/dashboards/dashboards.yml
apiVersion: 1
providers:
  - name: civil-code-rag
    folder: ""
    type: file
    options:
      path: /var/lib/grafana/dashboards
```
Any JSON saved in `monitoring/grafana/dashboards/` is automatically detected and refreshed within 10 seconds without restarting Grafana.

### Home dashboard

Grafana is configured to land on the system overview after login, either via
`GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH=/var/lib/grafana/dashboards/civil_code_rag.json`
(in `docker-compose.yml`) or through **Administration → General → Default preferences →
Home Dashboard**. With the API, set it once with:

```bash
curl -u admin:admin -X PUT http://127.0.0.1:3000/api/org/preferences \
  -H 'Content-Type: application/json' \
  -d '{"homeDashboardUID":"civil-code-rag"}'
```
