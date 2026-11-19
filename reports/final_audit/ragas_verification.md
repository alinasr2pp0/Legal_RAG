# RAGAS Verification Report

**Audit Date:** 2026-11-19  
**Target Repository:** `D:\Documents\egyptian-civil-code-rag`  
**Inspected Files:**
- `.github/workflows/ci.yml` (lines 55–58)
- `scripts/evaluation/eval_retrieval_offline.py`
- `scripts/evaluation/run_evaluation.py`
- `src/rag/evaluation/ragas_runner.py`
- `retrieval_gate.json`
- `data/eval/ragas_scores.json`
- `mlflow.db` (Run `251be8c773c44e4bbb965283eb5f7caf`)

---

## 1. The Discrepancy & Analysis

### What the previous report claimed:
> "RAGAS Gate: hit@5=0.900 (threshold=0.80) PASS"
> `{"hit@1": 0.717, "hit@3": 0.883, "hit@5": 0.900, "hit@10": 0.917, "mrr": 0.790}`

### What the actual code and CI workflow execute:
In `.github/workflows/ci.yml`:
```yaml
      # ── RAGAS gate ─────────────────────────────
      - name: Retrieval quality gate (offline BM25, golden set, no keys)
        run: python scripts/evaluation/eval_retrieval_offline.py --min-hit5 0.80 --output retrieval_gate.json
```
The CI gate runs `scripts/evaluation/eval_retrieval_offline.py`.
This script is a **deterministic BM25 offline ranker** evaluated against `data/eval/golden_set.json` (60 questions). It computes retrieval ranking metrics (`hit@1`, `hit@3`, `hit@5`, `hit@10`, `mrr`).
**It does NOT compute RAGAS metrics** (Faithfulness, Answer Relevancy, Context Precision, Context Recall). The label `# ── RAGAS gate` in the workflow file was a semantic misnomer that caused Hit@5 to be erroneously reported as the RAGAS gate pass.

---

## 2. Actual RAGAS Execution Evidence in `mlflow.db`

Querying SQLite `mlflow.db` for metrics `faithfulness`, `answer_relevancy`, `context_precision`, `context_recall` revealed exactly **one** recorded RAGAS evaluation run:

| Field | Verified Value | Source Evidence |
|---|---|---|
| **MLflow Run ID** | `251be8c773c44e4bbb965283eb5f7caf` | `mlflow.db` (table `runs`) |
| **Run Name** | `ragas-eval` | `mlflow.db` (table `runs`) |
| **Execution Timestamp** | 2026-10-24 10:32:42 UTC (`start_time: 1792874562535`) | `mlflow.db` (table `runs`) |
| **Evaluation Dataset** | `data/eval/golden_set.json` (single item evaluated) | `params.num_examples = 1` |
| **Sample Count** | **1 question** | `params.num_examples = 1` |
| **LLM Model** | `qwen2.5:3b` via Ollama (`settings.llm_model_primary`) | `src/rag/evaluation/ragas_runner.py:55` |
| **Evaluator** | `RagasRunner` (`ragas.evaluate` with `LangchainLLMWrapper`) | `src/rag/evaluation/ragas_runner.py:76` |
| **Faithfulness** | **0.0000** | `mlflow.db` & `data/eval/ragas_scores.json` |
| **Answer Relevancy** | **0.8888** | `mlflow.db` & `data/eval/ragas_scores.json` |
| **Context Precision** | **1.0000** | `mlflow.db` & `data/eval/ragas_scores.json` |
| **Context Recall** | **1.0000** | `mlflow.db` & `data/eval/ragas_scores.json` |
| **Intended Gate Threshold** | `faithfulness ≥ 0.80` | `monitoring/alerts.yml:6` |
| **Status** | **FAILED (Faithfulness 0.0 < 0.80)** | Sample size was 1, failed grounding |

---

## 3. Root Cause Why Full RAGAS Evaluation Is Not In CI

1. **Absence of LLM Provider in GitHub Runner:**
   Standard GitHub Actions runners (`ubuntu-latest`) do not include Ollama with GPU acceleration or a downloaded `qwen2.5:3b` model weights (requires ~2.5 GB download and takes substantial CPU time per inference).
2. **Offline Constraint:**
   CI is configured with `HF_HUB_OFFLINE=1` and does not provide an OpenAI or Anthropic API key to run external cloud-based LLM judges.
3. **Consequence:**
   The offline BM25 gate was substituted as the CI quality gate, but misleadingly named "RAGAS Gate".

---

## 4. Remediation & Smallest Safe Correction

1. **Clarify Workflow Naming:**
   Rename CI step from `Retrieval quality gate (offline BM25, golden set, no keys)` to `Offline Retrieval Quality Gate (BM25 Hit@5 ≥ 0.80)`.
2. **Add a Dedicated RAGAS Evaluation Script / Stage:**
   Keep `eval_retrieval_offline.py` for CI gate (fast, offline, deterministic).
   Add a separate script or documented staging pipeline:
   `python scripts/evaluation/run_evaluation.py --dataset data/eval/golden_set.json --limit 20 --ragas`
   which runs on a staging machine where Ollama is active or an LLM key is provided.
3. **Never substitute Hit@5 for Faithfulness in audit documentation.**
