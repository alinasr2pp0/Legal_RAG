# MLflow Tracking & Evaluation Architecture

## 1. Executive Summary

This document specifies the upgraded MLflow tracking, experiment governance, and evaluation architecture for the Egyptian Civil Code RAG & AI Agent Platform. MLflow is elevated from an ad-hoc local logger into a central, reproducible experiment tracking, model registry, and AI quality evaluation backbone.

---

## 2. Environment & Dependency Compatibility

- **Installed MLflow Version:** MLflow 2.19.0 (as specified in `pyproject.toml`).
- **Backend Store:** Idempotent SQLite store (`sqlite:///mlflow.db`) in local environments, compatible with PostgreSQL backends in containerized/production staging.
- **Artifact Store:** Local file store (`./mlruns` or mounted artifact store volume), supporting serialized evaluation tables, model run artifacts, and RAGAS metrics JSON.
- **Backward Compatibility Guarantee:** Existing experiment history and runs are preserved. Experiment IDs are never purged or recreated on restart.

---

## 3. Canonical Experiment Taxonomy

To eliminate redundant or dynamically generated experiment clutter on system reboot, all runs are strictly partitioned across eight canonical experiments managed centrally by `src/core/mlflow_manager.py`:

```mermaid
flowchart TD
    MLFLOW["MLflow Tracking System"]
    
    subgraph RAG_Experiments["RAG Lifecyle Experiments"]
        EXP1["rag-retrieval-experiments\n(Dense, Sparse BM25, Hybrid Alpha)"]
        EXP2["rag-chunking-experiments\n(Article-level, Fixed-size, Overlaps)"]
        EXP3["rag-evaluation-experiments\n(Faithfulness, Relevancy, Precision, Recall)"]
        EXP4["embedding-experiments\n(Multilingual-e5, BGE, Text-Embedding-3)"]
        EXP5["reranker-experiments\n(BGE-Reranker-Large, Cohere, None)"]
        EXP6["llm-generation-experiments\n(Prompt versions, Temperature, Context limits)"]
    end

    subgraph Agent_Experiments["Agent & Operational Experiments"]
        EXP7["agent-tool-performance\n(Tool duration, Latency, Output validation, Retries)"]
        EXP8["production-model-monitoring\n(Drift tracking, Live response evaluations)"]
    end

    MLFLOW --> RAG_Experiments
    MLFLOW --> Agent_Experiments
```

### Experiment Registry Mapping (`MLflowManager`):

| Key | Experiment Name | Purpose | Primary Artifacts |
|---|---|---|---|
| `retrieval` | `rag-retrieval-experiments` | Evaluate hybrid dense/sparse retrieval recall@k, mrr@k, ndcg@k | Retrieval benchmark JSON, confusion matrix |
| `chunking` | `rag-chunking-experiments` | Benchmark statutory chunking strategies (article vs window) | Chunk distribution stats, sample splits |
| `evaluation` | `rag-evaluation-experiments` | RAGAS & ground-truth end-to-end quality runs | RAGAS score tables, evaluation summary |
| `embedding` | `embedding-experiments` | Benchmark embedding models on legal Arabic pairs | Cosine similarity distribution, latency |
| `reranker` | `reranker-experiments` | Evaluate cross-encoder reranker performance & NDCG | Top-k reranking accuracy, latency |
| `generation` | `llm-generation-experiments` | Track prompt templates, legal grounding, hallucination | Prompts, system instructions, answers |
| `agent_tools` | `agent-tool-performance` | Monitor tool call durations, error types, validation rates | Tool metrics logs, span trees |
| `production` | `production-model-monitoring` | Monitor drift and canary deployment performance | Live query traces, weekly reports |

---

## 4. Complete RAG Lifecycle Tracking

Every experiment run records standardized parameters, metrics, and tags. Missing measurements are **never** filled with artificial zeroes; they remain explicitly logged as `None` or omitted.

### 4.1 Logged Parameters
- **Data & Ingestion:** `corpus_version`, `dataset_version`, `chunk_strategy`, `chunk_size`, `chunk_overlap`, `article_boundary_preserved`.
- **Embeddings & Vector Search:** `embedding_model`, `embedding_dimension`, `retrieval_strategy`, `hybrid_search_alpha`, `top_k_retrieval`.
- **Reranking:** `reranker_model`, `reranking_enabled`, `top_k_rerank`.
- **LLM & Generation:** `llm_provider`, `llm_model`, `prompt_version`, `temperature`, `max_tokens`.
- **Validation:** `citation_validation_enabled`, `strict_mode`, `response_state_taxonomy_version`.

### 4.2 Logged Metrics
- **Retrieval Quality:** `retrieval_recall_at_k`, `mrr_at_k`, `ndcg_at_k`, `statutory_article_hit_rate`.
- **Generation Quality (RAGAS):** `faithfulness`, `answer_relevancy`, `context_precision`, `context_recall`.
- **Statutory Grounding:** `citation_precision`, `citation_recall`, `unsupported_citation_rate`, `party_inversion_rate`.
- **Latency Breakdown (in canonical seconds):** `query_analysis_duration_seconds`, `retrieval_duration_seconds`, `reranking_duration_seconds`, `generation_duration_seconds`, `validation_duration_seconds`, `total_pipeline_duration_seconds`.
- **Cost & Consumption:** `input_tokens`, `output_tokens`, `estimated_cost_usd`.

---

## 5. Agent & Tool Execution Tracing

The platform supports nested span tracking across agent tool orchestrations:

```
Agent Execution (Run / Trace)
  ├── 01_Query_Analysis (Span)
  │    ├── Statutory Concept Token Expansion
  │    └── Multi-intent Classification
  ├── 02_Tool_Selection (Span)
  │    └── Chosen: search_documents
  ├── 03_Tool_Execution (Span)
  │    ├── Tool Name: search_documents
  │    ├── Arguments: { query: "...", limit: 40 }
  │    ├── Execution Status: SUCCESS
  │    └── Duration: 0.145s
  ├── 04_Context_Assembly_&_Rerank (Span)
  ├── 05_LLM_Generation (Span)
  ├── 06_Citation_Validation (Span)
  │    ├── ResponseState: ANSWER_SUPPORTED
  │    └── Validated Citations: [977]
  └── Final Response Generation
```

### Tool Tracking Metrics
When tools are executed via `src/rag/monitoring/exporter.py:tool_execution_context`, the following metrics are captured:
- `tool_name`: Name of tool (e.g. `search_documents`, `tavily_search`).
- `status`: `success` or `failure`.
- `error_type`: Bounded error taxonomy (`None`, `TimeoutError`, `ValidationError`, `ConnectionError`, `InternalError`).
- `duration_seconds`: High-precision timer duration.

---

## 6. Reproducible Model Evaluation Pipeline

The evaluation pipeline (`src/rag/evaluation/ragas_runner.py` and `scripts/evaluation/run_evaluation.py`) is structured as follows:

1. **Fixed Golden Dataset:** Standardized regression and evaluation sets (`data/eval/golden_set.json` and `data/eval/legal_regression_cases.json`).
2. **Deterministic Context Generation:** LLM generation can be mocked (`MockRegressionLLM`) to allow fast, reproducible retrieval evaluation independent of external daemon availability.
3. **Robust NaN / Error Handling:**
   - When an LLM judge fails to parse an Arabic claim (e.g. producing `NaN`), the system catches `math.isnan()`, logs an error warning, and records `None` in the metrics dict.
   - Prometheus metrics update only on valid numerical values, preventing false-zero alarms.
4. **Artifact Archiving:** Evaluation tables are saved to `data/eval/ragas_scores.json` and logged directly to the MLflow active run as artifacts.
