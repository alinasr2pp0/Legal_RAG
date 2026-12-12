# RAG Pipeline End-to-End Audit & Root-Cause Analysis

## 1. Executive Summary

This document presents a comprehensive, stage-by-stage engineering audit of the Egyptian Civil Code Retrieval-Augmented Generation (RAG) pipeline. Legal RAG systems differ fundamentally from generic document search: legal correctness requires exact statutory phrasing, preservation of paragraph boundaries, distinction between general rules and exceptions, strict citation veracity, and resistance to party-role inversion.

---

## 2. Stage-by-Stage Failure Classification & Root Cause Analysis

```mermaid
flowchart LR
    Stage1["1. Corpus & Provenance"] --> Stage2["2. Ingestion & Parsing"]
    Stage2 --> Stage3["3. Chunking & Boundaries"]
    Stage3 --> Stage4["4. Embedding & Indexing"]
    Stage4 --> Stage5["5. Query Analysis"]
    Stage5 --> Stage6["6. Hybrid Retrieval"]
    Stage6 --> Stage7["7. Cross-Encoder Reranking"]
    Stage7 --> Stage8["8. Generation & Grounding"]
    Stage8 --> Stage9["9. Citation Validation"]
```

### Stage 1: Source & Corpus Provenance
- **Audit Findings:** The corpus represents the Egyptian Civil Code (Law No. 131 of 1948). While the primary statutory text contains 1,149 articles, amendments, repeal annotations, and transitional provisions were historically treated as raw text strings without structured temporal metadata (`effective_date`, `is_repealed`, `amended_by`).
- **Failure Risk:** Potential retrieval of repealed or amended legal articles without clear disclaimers.

### Stage 2: Ingestion & Text Normalization
- **Audit Findings:** Arabic text normalization in `src/rag/text_processing/arabic_text_processor.py` correctly handles alef variants (`أ/إ/آ` $\to$ `ا`), removes tatweel (`ـ`), and strips diacritics (tashkeel). However, over-aggressive stripping can occasionally conflate distinct legal concepts (e.g., distinguishing between passive and active verbal nouns).
- **Remediation:** Keep ground-truth raw statutory text immutable in the payload; apply normalization exclusively to search index tokens and dense embedding inputs.

### Stage 3: Chunking & Statutory Article Boundaries
- **Audit Findings:** Traditional fixed-token chunking (e.g., 500 characters with 100 character overlap) frequently cuts an article across its numbered paragraphs or severs an exception clause from its governing general rule.
- **Remediation:** The system enforces **Article-Centric Chunking**. Every chunk preserves the article header (`المادة X`), all paragraphs, and any explicitly appended notes or exceptions.

### Stage 4: Embedding Model Suitability
- **Audit Findings:** The dense retrieval model (`intfloat/multilingual-e5-base` or `bge-m3`) produces strong general multilingual embeddings. However, modern dense embeddings struggle with fine-grained legal technical distinctions. For instance, in property law, dense similarity between Article 589 (lessor's lien on tenant's furniture) and Article 977 (restitution of stolen property from a good-faith possessor) caused false-positive dense matches because both discuss "recovering movables from possessors".
- **Remediation:** Combine dense search with BM25 sparse keyword matching using a balanced hybrid alpha ($\alpha = 0.5$).

### Stage 5: Query Analysis & Statutory Token Expansion
- **Critical Root Cause Discovery (The Mona/Hany Stolen Car Anomaly):**
  - **User Query:** "مونا سيارتها سُرقت ثم باعها السارق لهاني... هل يمكن لمونا استرجاع السيارة من هاني؟"
  - **Statutory Article 977:** "يجوز لمالك المنقول أو السند لحامله إذا سُرق منه أو ضاع أن يسترده ممن يكون حائزاً له بحسن نية..."
  - **Root Cause:** Zero keyword overlap between everyday Arabic terms (`سُرقت`, `استرجاع`, `سيارة`) and classical statutory terminology (`المسروق`, `يسترد`, `مالك المنقول`, `ممن يتجر في مثله`). As a result, raw BM25 scored Article 977 at 0.0, completely missing the article.
  - **Remediation:** Implemented `expand_statutory_tokens` in `src/rag/query_processing/query_analysis.py`. Expanding colloquial terms immediately boosted Article 977 BM25 score to 18.89, placing it at Rank #1.

### Stage 6 & 7: Retrieval Top-K & Reranking Alignment
- **Audit Findings:** The legacy system used `top_k_retrieval = 20` and `top_k_rerank = 5`. In complex Egyptian law bar-style case scenarios (which frequently combine contract validity, tortious liability, statute of limitations, and property rights in one prompt), a top-5 context limit discarded 3 to 4 necessary governing articles.
- **Remediation:** Scaled `top_k_retrieval` to 40 and `top_k_rerank` to 15 in `src/core/config.py`.

### Stage 8: LLM Generation & Grounding
- **Audit Findings:** Generative LLMs are prone to "statutory hallucination" — inventing plausible-sounding article numbers (e.g. attributing tortious liability to "Article 164" or "Article 150" instead of Article 163).
- **Remediation:** Strict system prompt instructions requiring direct reference to article numbers provided in the context; integration of post-generation verification.

### Stage 9: Citation Validation & State Assignment
- **Audit Findings:** The legacy system lacked a structured response verification step. Responses with unsupported claims were delivered to users as verified facts.
- **Remediation:** Developed `src/rag/validation/citation_validator.py` implementing 6 formal `ResponseState` classifications:
  1. `ANSWER_SUPPORTED`: Every legal claim and article number is grounded in retrieved chunks.
  2. `ANSWER_CONDITIONAL`: Answer is generally grounded but subject to unstated factual conditions (e.g. good-faith purchase from a licensed market).
  3. `INSUFFICIENT_EVIDENCE`: Retrieval returned partial or related articles, but the primary governing provision is missing.
  4. `SOURCE_UNVERIFIED`: The generated text references an article number not present in the Egyptian Civil Code or retrieved context.
  5. `OUT_OF_SCOPE`: Query falls outside Egyptian Civil Law (e.g. criminal procedure, commercial maritime law).
  6. `HUMAN_REVIEW_REQUIRED`: High conflict between opposing statutory provisions or potential party inversion.
