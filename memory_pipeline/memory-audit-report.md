# B2 memory pipeline audit

**Status:** Local demonstration; not integrated into a live IDE agent loop.
**Design:** [B1 memory architecture](../pipeline/planning/feature-2-parts-stock-reservation/memory-architecture.md).

## Run

Python is required. Install [requirements.txt](./requirements.txt) in a suitable Python environment, then run from the repository root in PowerShell:

```powershell
python -m pip install -r memory_pipeline\requirements.txt
python -m unittest memory_pipeline.test_pipeline -v
python -m memory_pipeline.demo --store memory_pipeline\memory_store.json --repository devaryan125/AINativeServiceForgeRepo --environment local
```

The demo determines the branch from Git; use an environment label reflecting where it actually runs. The first run downloads the public `sentence-transformers/all-MiniLM-L6-v2` model and the `cl100k_base` tokenizer data if not cached. Candidate facts and queries are embedded locally. Runtime memory is stored in the specified local JSON file, which is not an application database. The example store path is Git-ignored; do not commit private memory. A later run reads the same file and reports duplicates for unchanged records.

For cached offline runs set `$env:HF_HUB_OFFLINE = '1'` and `$env:TRANSFORMERS_OFFLINE = '1'` before running. The demonstration uses **sanitized, explicitly selected repository excerpts only**. Its pattern filter is not a security or privacy boundary; do not use it for secrets, personal data, untrusted transcripts, or customer data.

## Evidence

The [recorded run evidence](./run-evidence.json) captures an offline run on 2026-12-02, on branch `SessionB2/HomeTask` with base commit `6cc2150` and uncommitted memory pipeline files. A fresh temporary store received the Feature 1 half-open booking decision, the Feature 2 atomic-reservation rule, and a Feature 1 overlap-fix episode. A new store reader assembled a Feature 2 task with both required source-linked decisions: **90 `cl100k_base` tokens**, within the 500-token memory ceiling. The booking rule is shown as booking context, not as an inventory rule.

The second run against the same store reported all three records as duplicates and again selected the two rules in a 90-token block. The temporary demonstration store was removed after the run. The test suite reported **11 passed, 0 failed and 0 skipped**; the rejection messages printed during one test were expected.

A separate offline query, “How was the overlapping booking defect fixed?”, retrieved the persisted overlap episode as well as the booking decision, in a **106-token** block using the local embedding model. These measurements are for this demonstration, not the current IDE model.

The focused unit suite exercises round-trip persistence, duplicates, unverified and sensitive-looking input rejection, namespace isolation and repository-scoped rules, status filtering, stale/missing sources, corrupt storage, semantic adapter compatibility, queue overflow, and required-context failure. It also measures complete blocks of **499, 500 and 501** tokens with `cl100k_base`: the first two fit, and the 501-token item is not injected. The semantic ranking unit test uses a deterministic test double; the offline query above exercises the real model.

## Design comparison and gaps

| B1 design | Build and remaining gap |
|---|---|
| Post-turn write, retain/discard, provenance | `WriteHook.submit` queues explicit, source-verified one-line candidates; callers receive a future and must observe it. Queue overflow and failed writes are reported. This is not an automatic turn hook or automatic fact extraction. Sensitive-data detection is incomplete, including metadata. |
| Exact facts and local episodic vectors | One local JSON file contains structured records and episodic vectors; exact filtering precedes local cosine similarity. This is a linear scan, not a dedicated vector database or scalable multi-process store. |
| Scope and source authority | Branch records require matching repository, branch and environment. Explicit repository-scope records require the same repository; their source hash is checked against the current working tree before use. Source changes or missing files stop retrieval. The caller supplies and is responsible for a truthful namespace; there is no authentication or cross-process locking. |
| Status and maintenance | Current and approved records are retrieved; proposed records require explicit opt-in; rejected and superseded records are excluded. Duplicate writes are detected, but automatic supersession, decay and hierarchical topic/feature summaries are not implemented. |
| Ranking and progressive disclosure | Current and approved structured records rank ahead of topic-filtered episodic similarity; proposals follow current and approved results. Structured ranking uses topic overlap, feature, importance and recency; episodic ranking uses similarity and recency. Facts carry source references, and the caller can open full sources as needed. Automatic source opening and full-detail disclosure are not implemented. |
| Model-aware 500-token ceiling | The complete memory block is counted before inclusion, and complete items that do not fit are excluded. `cl100k_base` is a training tokenizer, **not verified as the actual host model tokenizer**; the full 16,000-token input/output allocation is not enforced. Required items that do not fit stop assembly. |
| Feature 2 pipeline | The standalone entry point retrieves immediately before assembling example Feature 2 input. No live Copilot/agent input is injected and no actual IDE lifecycle is hooked. Integrating a real host requires supported host APIs and its tokenizer. |
| Embedding revisions | Model name is recorded, but weights are not pinned to a content hash. Changed weights under the same name are not detected; rebuild the store when changing the model. |

Before any real deployment, connect supported host lifecycle hooks and the actual model tokenizer, add a robust privacy boundary, pin embedding weights, and add concurrency-safe persistence and a retention/supersession policy. Do not treat this demonstration as proof those capabilities exist.
