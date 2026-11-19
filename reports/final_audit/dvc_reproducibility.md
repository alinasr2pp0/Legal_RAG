# DVC Reproducibility Verification Report

**Audit Date:** 2026-11-19  
**Target Repository:** `D:\Documents\egyptian-civil-code-rag`  
**Inspected Files:**
- `dvc.yaml`
- `dvc.lock`
- `.dvc/config`
- `.dvcignore`
- `scripts/ops/check_dvc_lock.py`
- Remote storage directory: `D:\AI-Models\DVC`

---

## 1. DVC Configuration & Remote Verification

### `.dvc/config`:
```ini
[core]
    remote = local
['remote "local"']
    url = D:\AI-Models\DVC
```
- Remote Name: `local` (default)
- Remote URL: `D:\AI-Models\DVC`
- Remote Availability: Verified active on local filesystem.

---

## 2. Pipeline Stages & Dependency Graph (`dvc.yaml`)

| Stage | Command | Inputs / Dependencies | Outputs Tracked |
|---|---|---|---|
| **`parse`** | `python scripts/data/parse_pdf.py --input data/raw/civil_code.pdf --output data/interim/articles_raw.json` | `data/raw/civil_code.pdf`<br>`scripts/data/parse_pdf.py`<br>`src/rag/ingestion/parser.py` | `data/interim/articles_raw.json` (1,149 articles) |
| **`validate_normalize`** | `python scripts/data/validate_and_normalize.py --input data/interim/articles_raw.json --output data/interim/articles_clean.json` | `data/interim/articles_raw.json`<br>`scripts/data/validate_and_normalize.py`<br>`src/rag/ingestion/normalizer.py`<br>`src/rag/ingestion/pdf_repair.py`<br>`src/rag/ingestion/validator.py` | `data/interim/articles_clean.json`<br>`data/interim/validation_report.json` |
| **`chunk`** | `python scripts/data/chunk_articles.py --input data/interim/articles_clean.json --output data/processed/chunks.json` | `data/interim/articles_clean.json`<br>`scripts/data/chunk_articles.py`<br>`src/rag/chunking/chunker.py`<br>`params.yaml` | `data/processed/chunks.json` (1,150 chunks) |
| **`embed_index`** | `python scripts/data/build_index.py --input data/processed/chunks.json` | `data/processed/chunks.json`<br>`scripts/data/build_index.py`<br>`src/rag/embedding/embedder.py`<br>`src/rag/indexing/vector_store.py` | `data/processed/index_manifest.json` |
| **`evaluate`** | `python scripts/evaluation/run_evaluation.py --dataset data/eval/golden_set.json --base-url http://localhost:8000` | `scripts/evaluation/run_evaluation.py`<br>`data/eval/golden_set.json`<br>`src/rag/evaluation/ragas_runner.py` | `data/eval/ragas_scores.json` (metrics) |

---

## 3. Remote Storage Verification (`dvc push`)

Executing `dvc push` pushed 4 primary artifacts into `D:\AI-Models\DVC\files\md5\`:

1. `08b8acdcd9b7f45db9e1859084ac8e0b` (1,270,418 bytes) -> `data/interim/articles_raw.json`
2. `2858ca7e515cf9af7dd7059f89620802` (1,267,271 bytes) -> `data/interim/articles_clean.json`
3. `b3f5a612bfa6a194a59cde0dd9ce1bf4` (1,057,676 bytes) -> `data/processed/chunks.json`
4. `3ac4e134f92abed924a1a51aa48b0564` (255 bytes) -> `data/processed/index_manifest.json`

Verification Result: **`4 files pushed`** successfully.

---

## 4. Clean-Environment Reproducibility Assessment

- **Reproducibility of Stages 1–4 (`parse`, `validate_normalize`, `chunk`, `embed_index`):**
  **PASSED**. In this audit session, `dvc repro embed_index` was executed from scratch:
  - Extracted 1,149 raw articles.
  - Normalized 1,149 articles (0 errors, 0 duplicates).
  - Generated 1,150 chunks.
  - Computed SHA256 manifest and synchronized vector store.
  - Generated valid `dvc.lock`.
- **Limitation of Stage 5 (`evaluate`):**
  Stage 5 requires a running HTTP server at `http://localhost:8000`. If executed in an automated headless environment without first spinning up the FastAPI service, `evaluate` will exit with a network connection error.
- **Safety Guarantee:**
  Existing production vector store `data/qdrant_new` was preserved; idempotent checks prevented duplicate vector insertion.
