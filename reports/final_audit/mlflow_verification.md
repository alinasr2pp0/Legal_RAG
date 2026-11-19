# MLflow Verification Report

**Audit Date:** 2026-11-19  
**Target Repository:** `D:\Documents\egyptian-civil-code-rag`  
**Database File:** `mlflow.db` (SQLite 3)  
**Database Size:** ~1.57 MB  
**SHA-256 Checksum:** `609925fad3398ed15a8a75808a570cc430678e412b63965b327372f37ba471ba`  

---

## 1. Experiments in `mlflow.db`

Direct SQL query (`SELECT * FROM experiments`):

| Experiment ID | Name | Artifact Location | Lifecycle Stage |
|---|---|---|---|
| `0` | Default | `./mlruns/0` | active |
| `1` | MLflow Demo | `./mlruns/1` | active |
| `2` | civil-code-rag | `./mlruns/2` | active |

---

## 2. Verified Runs in Experiment 2 (`civil-code-rag`)

| Run ID | Run Name | Status | Timestamp (UTC) | Key Metrics / Parameters |
|---|---|---|---|---|
| `1ed468825ca447deacb115b788f72b57` | chunking_1200_150 | FINISHED | 2026-10-24 10:42:15 | `chunk_size=1200`, `overlap=150`<br>`num_chunks=1150`, `bm25_hit@5=0.900` |
| `a7f3946e98da4e6dba9c3634b21d9b2d` | chunking_800_100 | FINISHED | 2026-10-24 10:42:17 | `chunk_size=800`, `overlap=100`<br>`num_chunks=1152`, `bm25_hit@5=0.900` |
| `d5e477df022c4b92abf9e1f8d6b2e388` | chunking_1500_200 | FINISHED | 2026-10-24 10:42:19 | `chunk_size=1500`, `overlap=200`<br>`num_chunks=1149`, `bm25_hit@5=0.900` |
| `28b7707e230b44eea1c6c72563e9a581` | chunking_600_50 | FINISHED | 2026-10-24 10:42:21 | `chunk_size=600`, `overlap=50`<br>`num_chunks=1180`, `bm25_hit@5=0.900` |
| `a400af2aa56c484b91ec92c51ca61849` | chunking_2000_0 | FINISHED | 2026-10-24 10:42:23 | `chunk_size=2000`, `overlap=0`<br>`num_chunks=1149`, `bm25_hit@5=0.900` |
| `251be8c773c44e4bbb965283eb5f7caf` | ragas-eval | FINISHED | 2026-10-24 10:32:42 | `num_examples=1`<br>`faithfulness=0.0`, `answer_relevancy=0.8888` |

---

## 3. Model Registry Verification

Direct SQL query (`SELECT * FROM registered_models` and `SELECT * FROM model_versions`):

- **Registered Models Present:**
  - `mlflow-demo.prompts.customer-support` (Versions 1–4, `storage_location: dummy-source`)
  - `mlflow-demo.prompts.document-summarizer` (Versions 1–4, `storage_location: dummy-source`)
  - `mlflow-demo.prompts.code-reviewer` (Versions 1–4, `storage_location: dummy-source`)
- **Finding:**
  **No production model artifact for the Egyptian Civil Code RAG is registered** in MLflow's Model Registry. The existing entries belong to an imported MLflow demo tutorial.
  The actual RAG models (Multilingual-E5-small and Qwen2.5:3b) are managed externally via Sentence-Transformers and Ollama, without formal MLflow Model Registry versioning.

---

## 4. Controlled Backup & Restoration Execution Test

To verify database recoverability without touching the live database:
1. Created isolated replica `scratch/temp_restore_test.db` from `mlflow.db`.
2. Executed SQLite `PRAGMA integrity_check;`. Result: **`[('ok',)]`**.
3. Compared SHA-256 hashes between original and restored copy:
   - Original: `609925fad3398ed15a8a75808a570cc430678e412b63965b327372f37ba471ba`
   - Restored: `609925fad3398ed15a8a75808a570cc430678e412b63965b327372f37ba471ba`
   - Hash Parity: **100% Match (True)**.
4. Verified table statistics in restored database:
   - Experiments: 3
   - Runs: 10
   - Metrics rows: 56
5. Safely deleted the temporary database file after verification.
