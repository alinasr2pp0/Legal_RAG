# Legal Corpus Provenance, Ingestion & Boundary Preservation

## 1. Corpus Provenance & Legal Foundations

The ground-truth legal authority for this platform is the **Egyptian Civil Code (القانون المدني المصري)**, promulgated by **Law No. 131 of 1948**, effective since October 15, 1949, drafted under the leadership of Dr. Abd El-Razzak El-Sanhuri.

### Statutory Structure:
- **Preliminary Chapter:** General provisions, application of laws, persons, classification of things and property (Articles 1 – 88).
- **Book 1: Obligations in General:**
  - Part 1: Sources of obligation (Contracts, Unilateral Acts, Unlawful Acts / Tort, Enrichment without Cause, Law) (Articles 89 – 233).
  - Part 2: Effects of obligation, execution, performance, non-performance, damages (Articles 234 – 278).
  - Part 3: Modalities of obligation (Condition, Term, Multiple parties, Joint & Several obligations) (Articles 279 – 302).
  - Part 4: Transfer of obligations (Assignment of Rights, Assignment of Debt) (Articles 303 – 322).
  - Part 5: Extinction of obligations (Performance, Equivalent satisfaction, Release, Impossibility, Prescription) (Articles 323 – 388).
- **Book 2: Specific Contracts:** Sale, Donation, Partnership, Loan, Settlement, Lease, Loan for Use, Contracting / Works (Muqawala), Employment, Agency, Deposit, Sequester, Aleatory Contracts, Insurance, Life Annuity, Suretyship (Articles 389 – 799).
- **Book 3: Primary Real Rights:** Right of ownership, Usufruct, Use, Habitation, Servitudes (Articles 800 – 1029).
- **Book 4: Accessory Real Rights (Security Rights):** Mortgages, Judicial Charges, Pledges, Privileges / Liens (Articles 1030 – 1149).

---

## 2. Ingestion & Boundary Preservation Architecture

Generic document chunking severs sentences at fixed character offsets. In statutory jurisprudence, breaking an article between its general rule and its limiting exception is catastrophic.

### Ingestion Principles:
1. **Article Atomicity:** No chunk boundary may split a single-paragraph statutory article.
2. **Paragraph Sub-chunking with Context Header:** For lengthy multi-paragraph articles (such as Article 651 on Decennial Liability or Article 977 on Possession), each sub-paragraph chunk retains the full article header:
   ```text
   المادة [X] - الفقرة [Y] من القانون المدني المصري:
   [نص الفقرة الكامل]
   ```
3. **Immutable Raw Text:** Diacritic stripping and character normalization are performed strictly on ephemeral search tokens. The statutory text stored in the chunk payload remains identical to the official gazette publication.

---

## 3. Storage Artifacts & Schema

Processed corpus artifacts are persisted in `data/serving/`:

### 3.1 `data/serving/articles_clean.json`
Contains all parsed articles with structured metadata:
```json
{
  "article_number": 977,
  "title": "استرداد المنقول المسروق أو الضائع",
  "book": "الحقوق العينية الأصلية",
  "part": "أسباب كسب الملكية - الحيازة",
  "text": "(1) يجوز لمالك المنقول أو السند لحامله إذا سرق منه أو ضاع أن يسترده ممن يكون حائزا له بحسن نية في خلال ثلاث سنوات من وقت الضياع أو السرقة. (2) فإذا كان من يوجد الشيء المسروق أو الضائع في حيازته قد اشتراه بحسن نية في سوق أو مزاد علني أو اشتراه ممن يتجر في مثله، فإن له أن يطلب ممن يسترده أن يرد له الثمن الذي دفعه.",
  "paragraphs_count": 2,
  "is_amended": false,
  "is_repealed": false,
  "cross_references": [976, 466]
}
```

### 3.2 `data/serving/chunks.json`
Pre-indexed chunk artifacts mapped to Qdrant vector points.

### 3.3 `data/serving/MANIFEST.json`
Cryptographic manifest documenting SHA-256 checksums, chunk counts, model versions, and compilation timestamps for reproducible auditability.
