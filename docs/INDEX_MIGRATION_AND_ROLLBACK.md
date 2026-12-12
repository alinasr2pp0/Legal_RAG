# Vector Index Migration, Blue/Green Deployment & Rollback Plan

## 1. Executive Summary & Non-Destructive Principles

This document defines the production procedure for migrating, updating, or rebuilding the vector search index in Qdrant and BM25 sparse indices. 

### Mandatory Operational Principles:
- **Zero In-Place Overwrites:** The active production collection is never truncated, modified, or overwritten directly.
- **Blue/Green Collection Shadowing:** New index builds take place in an isolated shadow collection (e.g. `civil_code_v2_20261123`).
- **Instant Atomic Alias Switching:** Clients query an alias (`civil_code`). Traffic cuts over instantaneously via an alias update.
- **One-Command Rollback:** If regressions or latency spikes occur post-deployment, traffic is reverted to the preceding snapshot within seconds.

---

## 2. Blue/Green Architecture & Alias Mechanics

```mermaid
flowchart TD
    Client["API Client / Orchestrator"] --> Alias["Qdrant Collection Alias\n'civil_code'"]
    
    subgraph ActiveState["Active Deployment"]
        Alias -->|Currently Routing| Blue["Collection Blue (Current)\n'civil_code_v1'"]
    end
    
    subgraph StagingState["Staging / Shadow Deployment"]
        IndexJob["Re-indexing Job\n(scripts/indexing/...)"] -->|Populate & Embed| Green["Collection Green (Shadow)\n'civil_code_v2'"]
        TestRunner["Pytest Regression Suite"] -->|Validate| Green
    end
    
    Green -.->|Atomic Alias Swap| Alias
```

---

## 3. Step-by-Step Migration Protocol

### Step 1: Pre-Migration Backup & Snapshot
Create an immutable snapshot of the active collection prior to initiating any index build:
```bash
# Via Qdrant REST API
curl -X POST "http://localhost:6333/collections/civil_code/snapshots"
```
Verify the generated snapshot is recorded in `data/qdrant_new/snapshots/`.

### Step 2: Create Shadow Collection (`Green`)
Initialize the new collection with updated distance metrics, HNSW parameters, and vector dimensions matching the chosen embedding model:
```python
from qdrant_client import QdrantClient
from qdrant_client.http import models

client = QdrantClient(url="http://localhost:6333")

client.create_collection(
    collection_name="civil_code_v2",
    vectors_config=models.VectorParams(
        size=768,  # multilingual-e5-base dimension
        distance=models.Distance.COSINE
    ),
    hnsw_config=models.HnswConfigDiff(
        m=16,
        ef_construct=100,
        full_scan_threshold=10000
    )
)
```

### Step 3: Populate Vectors & Ingest Statutory Chunks
Execute the ingestion script targeting `civil_code_v2`:
```bash
python scripts/indexing/build_index.py --collection civil_code_v2 --data data/serving/chunks.json
```

### Step 4: Staging Validation & Smoke Tests
Before cutover, point the regression test client directly to `civil_code_v2`:
```bash
pytest src/tests/regression/test_stolen_car.py -v --collection civil_code_v2
```
Verify:
1. Ground-truth Article 977 is retrieved at Rank $\le 3$.
2. Latency per vector lookup is $\le 25\text{ms}$.
3. Total point count matches chunk count in `data/serving/MANIFEST.json`.

### Step 5: Atomic Alias Cutover
Execute atomic alias swap in a single transactional request:
```bash
curl -X POST "http://localhost:6333/collections/aliases" \
  -H "Content-Type: application/json" \
  -d '{
    "actions": [
      {
        "delete_alias": {
          "alias_name": "civil_code",
          "collection_name": "civil_code_v1"
        }
      },
      {
        "create_alias": {
          "alias_name": "civil_code",
          "collection_name": "civil_code_v2"
        }
      }
    ]
  }'
```
Clients querying `civil_code` seamlessly hit `civil_code_v2` with zero dropped queries.

---

## 4. Rollback Plan

If an alert fires post-cutover (e.g., `HighQueryLatency` or `LowFaithfulnessScore`):

### Immediate 1-Command Alias Reversion:
```bash
curl -X POST "http://localhost:6333/collections/aliases" \
  -H "Content-Type: application/json" \
  -d '{
    "actions": [
      {
        "delete_alias": {
          "alias_name": "civil_code",
          "collection_name": "civil_code_v2"
        }
      },
      {
        "create_alias": {
          "alias_name": "civil_code",
          "collection_name": "civil_code_v1"
        }
      }
    ]
  }'
```
Because `civil_code_v1` was preserved untouched, cutback is instantaneous (< 100ms) with zero re-indexing required.

### Post-Rollback Quarantine:
1. Export logs from failed `civil_code_v2` queries.
2. Maintain `civil_code_v2` in a quarantined state for debugging.
3. Keep snapshot archives in `data/backups/`.
