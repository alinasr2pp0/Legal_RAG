# Monitoring Verification Report

**Audit Date:** 2026-11-19  
**Target Repository:** `D:\Documents\egyptian-civil-code-rag`  
**Configuration File:** `monitoring/alerts.yml`  
**Validation Script:** `scripts/ops/check_monitoring_configs.py`  

---

## 1. Alert Rules Inventory & Static Validation

Static verification using `check_monitoring_configs.py` checked all 10 alerting rules against exported Prometheus metrics in `src/rag/monitoring/exporter.py` and validated syntax via `promql-parser`:

| Rule Name | PromQL Expression | Threshold / Duration | Severity | Static Syntax Check | Metric Bound in Exporter? |
|---|---|---|---|---|---|
| **`FaithfulnessBelowThreshold`** | `rag_faithfulness_score < 0.80` | < 0.80 for 5m | critical | PASSED | YES (`rag_faithfulness_score`) |
| **`EmbeddingDriftHigh`** | `rag_embedding_drift_mmd > 0.15` | > 0.15 for 10m | warning | PASSED | YES (`rag_embedding_drift_mmd`) |
| **`EmbeddingDriftMoving`** | `rag_embedding_drift_delta_alert == 1` | == 1 for 5m | warning | PASSED | YES (`rag_embedding_drift_delta_alert`) |
| **`CriticFailureRateHigh`** | `sum(rate(rag_critic_verdicts_total{verdict="failed"}[15m])) / clamp_min(sum(rate(rag_critic_verdicts_total[15m])), 1e-9) > 0.2` | > 20% for 15m | warning | PASSED | YES (`rag_critic_verdicts_total`) |
| **`HighP95Latency`** | `histogram_quantile(0.95, sum by (le) (rate(rag_query_latency_ms_bucket[5m]))) > 8000` | > 8000 ms for 10m | warning | PASSED | YES (`rag_query_latency_ms`) |
| **`ServiceDown`** | `up == 0` | == 0 for 1m | critical | PASSED | Standard Prometheus metric |
| **`APIDown`** | `up{job="api"} == 0` | == 0 for 1m | critical | PASSED | Standard Prometheus metric |
| **`QdrantDown`** | `up{job="qdrant"} == 0` | == 0 for 1m | critical | PASSED | Standard Prometheus metric |
| **`HighHTTP5xxRate`** | `rate(http_requests_total{status=~"5.."}[5m]) / clamp_min(rate(http_requests_total[5m]), 1e-9) > 0.01` | > 1% for 2m | warning | PASSED | Standard Prometheus metric |
| **`QdrantHighLatency`** | `histogram_quantile(0.95, sum by (le) (rate(qdrant_rest_grpc_duration_seconds_bucket[5m]))) > 0.5` | > 500 ms for 5m | warning | PASSED | Qdrant native metric |

**Summary of Static Run:**
`checked 32 expressions, 20 panels: ok`

---

## 2. Operational Runtime Status

- **Prometheus Service Status:** **NOT RUNNING** during audit (Ports 9090 and 3000 are closed; no Docker daemon active on the host machine).
- **Alert State Transitions (Firing -> Resolved):** **NOT OPERATIONAL IN LIVE RUNTIME**.
  - Controlled simulated transitions (e.g. killing FastAPI container to observe `APIDown` fire, then restoring to observe `Resolved`) could not be executed because the Prometheus server and Alertmanager containers were not running on the local host.
- **Audit Conclusion:**
  The alert definitions and dashboards are **syntactically valid and properly mapped to exported metrics**, but they are **statically verified only**, not operationally verified in a live cluster.
