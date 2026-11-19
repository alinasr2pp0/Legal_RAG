# Load Test Verification Report

**Audit Date:** 2026-11-19  
**Target Repository:** `D:\Documents\egyptian-civil-code-rag`  
**Inspected Files:**
- `scripts/loadtest/locustfile.py`
- `scripts/loadtest/loadtest_server_stub.py`
- `reports/loadtest_stub.md`
- `.github/workflows/ci.yml` (lines 134–177)

---

## 1. Classification of Previous Benchmarks

| Benchmark Category | Target Under Test | Used in Previous Audit? | Accurate Representation |
|---|---|---|---|
| **A. Mock / Simulation Server** | `scripts/loadtest/loadtest_server_stub.py` (Real FastAPI router, real hybrid retrieval over 1,150 chunks, critic, caches; **Hash-based embedder + Echo LLM**) | **YES** | Conflated as "production-serving latency" |
| **B. Real FastAPI + Embedded Embedder (No LLM)** | Standalone FastAPI `/health`, `/metrics`, cache hits | Tested partially | Valid for routing overhead only |
| **C. Real Production Stack (FastAPI + Multilingual-E5 + Ollama Qwen2.5:3b + Qdrant)** | Complete end-to-end RAG pipeline | **NO** | NOT benchmarked under load |

### Critical Finding
The previous audit claimed:
> "Locust load-test confirms API can handle 50 users at 2 RPS with acceptable latency (< 8 s p95)."

**Evidence from `reports/loadtest_stub.md` and `locustfile.py`:**
The recorded runs were executed against `loadtest_server_stub.py`, which explicitly notes in its docstring:
> *"Latency therefore excludes real LLM generation: it measures the service's own overhead and concurrency behaviour, not production answer latency."*

Presenting these simulation results as proof that production serving meets the < 8 s p95 threshold was an engineering inaccuracy. Real LLM generation time for `qwen2.5:3b` on CPU is typically 3–12 seconds *per single request*, meaning 50 concurrent users would queue heavily on a single CPU host.

---

## 2. Actual Measured Results (Simulation Server Benchmark)

Source: `reports/loadtest_stub.md` (Locust 2.46.7, 2 shared CPU cores):

### Benchmark A1: Realistic Pacing
- **Server:** `loadtest_server_stub.py` (FastAPI + real hybrid retriever + stub models)
- **Concurrent Users:** 20
- **User Spawn Rate:** 2 users/sec
- **Wait Time:** 1–3 seconds
- **Unique-Question Ratio:** 0.3 (70% repeat queries, 30% cache misses)
- **Duration:** 60 seconds
- **Total Requests:** 593
- **Failures / Error Rate:** 0 (0.0%)
- **Throughput (RPS):** 9.9 req/s
- **Latency p50:** 3 ms
- **Latency p95:** 11 ms
- **Latency p99:** 28 ms
- **Server Memory (RSS):** 150 MB -> 164 MB

### Benchmark A2: Stress Test
- **Server:** `loadtest_server_stub.py`
- **Concurrent Users:** 40
- **User Spawn Rate:** 10 users/sec
- **Wait Time:** 0–0.05 seconds
- **Unique-Question Ratio:** 1.0 (100% cache misses)
- **Duration:** 60 seconds
- **Total Requests:** 15,609
- **Failures / Error Rate:** 0 (0.0%)
- **Throughput (RPS):** 260 req/s
- **Latency p50:** 110 ms
- **Latency p95:** 250 ms
- **Latency p99:** 300 ms
- **Server Memory (RSS):** 164 MB -> 239 MB

---

## 3. Production Serving Readiness Assessment

1. **What is verified:**
   - FastAPI concurrency, async event loop, connection pooling, and in-memory caches function without memory leaks or crashes under high request volume (up to 260 RPS on stub).
   - Error handling under concurrency is robust (0.0% failure rate).
2. **What remains unverified:**
   - Production throughput with active Ollama LLM (`qwen2.5:3b`) under multi-user concurrency.
   - GPU / CPU bottleneck behavior when Ollama queues multiple concurrent inference requests.
3. **Recommendation for Production Deployment:**
   - Deploy Ollama on a GPU-enabled node with `OLLAMA_NUM_PARALLEL=4`.
   - Run a dedicated production load test with 5, 10, and 20 users against the GPU instance before opening the service to end users.
