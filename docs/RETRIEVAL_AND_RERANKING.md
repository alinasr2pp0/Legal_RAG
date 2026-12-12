# Hybrid Retrieval, Reranking & Semantic Alignment

## 1. Retrieval Architecture

The Egyptian Civil Code RAG platform employs a multi-stage hybrid retrieval and reranking pipeline designed to guarantee both high recall for complex legal scenarios and high precision for exact statutory citations.

```mermaid
flowchart TD
    UserQuery["User Query\n(Colloquial / Everyday Arabic)"] --> QueryAnalysis["Query Analysis\n& Statutory Expansion"]
    
    QueryAnalysis --> BM25["Sparse BM25 Search\n(Exact Legal Keywords)"]
    QueryAnalysis --> Dense["Dense Vector Search\n(Multilingual-E5 / BGE-M3)"]
    
    BM25 --> ReciprocalFusion["Reciprocal Rank Fusion (RRF)\n/ Hybrid Alpha Blend (α = 0.5)"]
    Dense --> ReciprocalFusion
    
    ReciprocalFusion --> CandidatePool["Candidate Pool\n(Top K = 40)"]
    
    CandidatePool --> CrossEncoder["Cross-Encoder Reranker\n(BGE-Reranker-Large)"]
    
    CrossEncoder --> TopKContext["Reranked Context Window\n(Top K = 15)"]
    TopKContext --> Generation["LLM Prompt Context Assembly"]
```

---

## 2. Dynamic Hybrid Fusion ($\alpha = 0.5$)

Pure dense embeddings frequently fail in statutory law because conceptually related articles (e.g. Article 589 lessor's lien vs Article 977 recovery of stolen property) share dense semantic vector neighborhoods. Conversely, pure BM25 fails when users describe real-world facts using everyday terminology rather than Sanhuri's classical 1948 statutory phrasing.

### The Hybrid Formula:
$$S_{\text{hybrid}}(d, q) = \alpha \cdot S_{\text{dense}}(d, q) + (1 - \alpha) \cdot S_{\text{BM25}}(d, q)$$

Where:
- $\alpha = 0.5$ balances conceptual semantic proximity and exact legal terminology.
- Scores are normalized using Min-Max scaling before linear combination.

---

## 3. Statutory Concept Expansion Engine

To bridge the gap between everyday Arabic and classical legal terminology, `src/rag/query_processing/query_analysis.py` introduces token expansion:

| User Query Phrasing | Expanded Legal / Statutory Concepts | Governing Provisions Target |
|---|---|---|
| `سُرقت` / `سرقة` / `حرامي` | `المسروق`, `السرقة`, `الضياع`, `رد المسروق` | المادة 977, المادة 976 |
| `استرجاع` / `استرداد` / `أرجع` | `يسترد`, `رد الثمن`, `استرداد المبيع` | المادة 977, المادة 207 |
| `سيارة` / `موبايل` / `بضاعة` | `منقول`, `مالك المنقول`, `السند لحامله` | المادة 976, المادة 977 |
| `معرض` / `سوق` / `دكان` | `سوق`, `مزاد علني`, `ممن يتجر في مثله` | المادة 977 (الفقرة 2) |
| `مقاول` / `مهندس` / `عمارة وقعت` | `المقاول`, `المهندس المعماري`, `الضمان العشري`, `تهدم كلي أو جزئي` | المادة 651, المادة 654 |
| `مرض الموت` / `توزيع تركة` | `مرض الموت`, `حكم الوصية`, `ثلث التركة`, `تركة مستقبلية` | المادة 477, المادة 916, المادة 131 |

---

## 4. Cross-Encoder Reranking

The top 40 candidates retrieved from Qdrant and BM25 are passed to a cross-encoder model (`BAAI/bge-reranker-large`). 

Unlike bi-encoders which compute dot products between isolated vectors, the cross-encoder computes cross-attention across all token pairs of `(Query, Statutory Chunk)`. This ensures that subtle legal conditions (e.g. *"...إلا إذا اشتراه من سوق أو مزاد علني..."*) receive heavy attention weights.

### Top-K Configuration:
- `top_k_retrieval = 40`: Ensures candidate coverage across multi-issue prompts.
- `top_k_rerank = 15`: Delivers a compact, high-precision context window to the generative LLM without exceeding context limits or causing attention dilution.
