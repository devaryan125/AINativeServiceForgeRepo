# Finalized pipeline runs

The existing orchestrator publishes a completed, human-approved run here as
`feature-N-run-001`, `feature-N-run-002`, etc. No sample run or successful
handoff is fabricated. See [orchestration](../orchestration.md) for the full
workflow.

```text
feature-N-run-001/
  state.json
  human-decisions.md
  handoffs/
    preflight-001/
      report.json             # current gate checks, context and hashes
      ba-memory.json          # actual bounded retrieval receipt
  memory/
    ba-retrieval.json
    developer-retrieval.json
    plan.json                  # exact writes/no-write reason approved at completion
    approved-write.json        # only when approved writes occurred
  verification/
    summary.json
    backend.txt
    frontend.txt
    mcp.txt
    memory.txt
    hook.txt
    controls.txt
    backend-junit/
  traceability.json
  review.md
  manifest.json
```

Live state and evidence stay **outside the repository** during the run.
Use unique attempt-specific handoff, receipt and verification paths so
retries do not overwrite earlier evidence. The finalizer retains handoffs,
copies the latest passing verification/map/review into the standard paths,
and preserves original file bytes. The manifest records hashes, source
paths, tested revision/snapshot identity, memory outcome, publication time
and the reused completion-approval reference.

New controlled runs record the approved GitHub delivery attempt in live
`state.json` before memory writes and finalization. Its proposal, scan output
and GitHub readbacks stay external; the archived state retains their hashes
and references, not the files. A separately authorized No-Ship draft leaves
the run incomplete and is never archived as a completed Ship run.

Initialization runs preflight automatically. Blocked/in-progress runs retain
their external state and reports for recovery and are not published as
completed archives. Earlier preflight reports are never overwritten.

The orchestrator invokes `python -m pipeline.controls finalize` only after
the combined completion approval covering the proposed memory plan, run ID
and archive contents, and successful execution of that memory plan. There is
no second memory/publication approval pause. Changed contents or failed checks
stop the process for renewed approval. Existing run directories are never overwritten.
The existing secrets-pattern checker runs before publication; this is not
a complete privacy/secret scanner or automatic sanitization. Redactions of
hashed evidence require fresh gates; never silently alter test output.

Archives are evidence-only additions, not part of the recorded tested
snapshot and not resumable checkpoints. State retains its original source
references for provenance. Resume an interrupted run from its external
checkpoint, not an archive. Publication does not commit, push or merge.
