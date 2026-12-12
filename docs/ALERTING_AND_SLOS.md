# Service Level Objectives (SLOs) & Alerting Rules

## 1. Service Level Objectives (SLOs) & Error Budgets

To ensure high availability, fast response times, and authoritative legal correctness, the Egyptian Civil Code RAG & AI Agent Platform defines formal Service Level Objectives (SLOs) over a 30-day rolling window.

| Service Level Indicator (SLI) | Production Target (SLO) | Error Budget (30 days) | Metric Reference |
|---|---|---|---|
| **API Availability** | $\ge 99.9\%$ successful HTTP requests | $0.1\%$ failed requests ($\approx 43.8$ minutes downtime) | `rag_http_requests_total{status!~"5.."}` |
| **P95 Latency** | $\le 4.0$ seconds for end-to-end query | $5\%$ requests $> 4.0\text{s}$ | `rag_query_duration_seconds` |
| **P99 Latency** | $\le 8.0$ seconds for complex multi-issue queries | $1\%$ requests $> 8.0\text{s}$ | `rag_query_duration_seconds` |
| **Legal Faithfulness** | $\ge 0.85$ average RAGAS score | Evaluated on scheduled runs; alert if $<0.70$ | `rag_faithfulness_score` |
| **Tool Execution Reliability** | $\ge 99.0\%$ tool success rate | $1.0\%$ tool execution failures | `agent_tool_calls_total` |
| **Citation Hallucination Rate** | $0.0\%$ non-existent articles cited | 0 tolerated fictitious citations | `CitationValidator` / audit logs |

---

## 2. Prometheus Alerting Rules Specification

All alert rules are maintained in `monitoring/alerts.yml` and evaluated against Prometheus metrics scraped from `api:8000/metrics`.

```yaml
groups:
  - name: rag_system_alerts
    rules:
      - alert: ServiceDown
        expr: up{job="civil-code-rag"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Civil Code RAG service is unreachable"
          description: "Prometheus has failed to scrape the API endpoint for more than 1 minute."

      - alert: HighErrorRate
        expr: rate(rag_queries_total{status="error"}[5m]) / rate(rag_queries_total[5m]) > 0.05
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "High query error rate (>5%)"
          description: "Over 5% of RAG requests are failing in the last 5 minutes."

      - alert: HighQueryLatency
        expr: histogram_quantile(0.95, rate(rag_query_duration_seconds_bucket[5m])) > 8.0
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "P95 Query Latency exceeded 8 seconds"
          description: "End-to-end P95 query execution duration has exceeded 8.0 seconds for over 3 minutes."

      - alert: LowFaithfulnessScore
        expr: rag_faithfulness_score > 0 and rag_faithfulness_score < 0.70
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "RAG Faithfulness degraded below 0.70"
          description: "The RAGAS faithfulness judge score has dropped below the acceptable threshold (0.70). Review LLM grounding and chunk assembly."

      - alert: HighToolFailureRate
        expr: (sum(rate(agent_tool_calls_total{status="failure"}[5m])) / sum(rate(agent_tool_calls_total[5m]))) > 0.05
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Agent tool failure rate exceeded 5%"
          description: "Agent tools are experiencing elevated failure rates. Inspect tool error logs and external API connectivity."

      - alert: HighToolTimeoutRate
        expr: sum(rate(agent_tool_timeouts_total[5m])) > 0.1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Elevated agent tool timeouts"
          description: "Tools are timing out frequently (>0.1 timeouts/sec). Check network connectivity to Qdrant or search services."
```

---

## 3. Incident Runbooks & Triage Protocols

### 3.1 Runbook: `ServiceDown`
1. Check container status: `docker compose ps`
2. Inspect API logs: `docker compose logs -n 100 api`
3. Verify if port 8000 is blocked or if process encountered an Out-Of-Memory (OOM) error:
   ```bash
   Get-Process -Name python | Select-Object Id, CPU, WorkingSet64
   ```
4. Verify database / Qdrant lock status:
   - Ensure `./data/qdrant_new/.lock` is not held by an orphaned process.

### 3.2 Runbook: `HighQueryLatency`
1. Check the **Grafana Stage Breakdown Panel** to isolate the slow stage:
   - If `retrieval` is slow: check Qdrant CPU/memory utilization and BM25 index size.
   - If `reranking` is slow: check if GPU acceleration is active or if `top_k_retrieval` is set too high (keep $\le 40$).
   - If `generation` is slow: verify Ollama / LLM endpoint responsiveness; check if prompt context is bloated.

### 3.3 Runbook: `LowFaithfulnessScore`
1. Verify if the evaluation was affected by a model hallucination or judge parsing failure.
2. Check `data/eval/ragas_scores.json` and MLflow experiment runs under `rag-evaluation-experiments`.
3. Check the `CitationValidator` rejection log in API output. If the response state is `SOURCE_UNVERIFIED` or `INSUFFICIENT_EVIDENCE`, confirm whether retrieval captured the governing statutory articles.
4. If articles were missed during retrieval, inspect `src/rag/query_processing/query_analysis.py` to ensure appropriate statutory synonym expansion is active.

### 3.4 Runbook: `HighToolFailureRate`
1. Inspect the **Tool Performance Dashboard** error panel.
2. Determine which tool is failing:
   - If `search_documents`: verify Qdrant availability and vector collection integrity.
   - If `tavily_search`: verify external network access and API key quota.
3. Check error types: `TimeoutError`, `ValidationError`, `ConnectionError`, or `InternalError`.
