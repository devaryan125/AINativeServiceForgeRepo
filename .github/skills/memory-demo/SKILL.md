---
name: memory-demo
description: Run and explain the ServiceForge memory pipeline demonstration for a mentor.
disable-model-invocation: true
---

# Memory pipeline demonstration

Run the following from the repository root in one PowerShell session. It uses
a new temporary store for this run and removes only that store afterwards.

```powershell
python -m unittest memory_pipeline.test_pipeline -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$store = Join-Path $env:TEMP ("serviceforge-demo-" + [guid]::NewGuid().ToString() + ".json")
if (Test-Path -LiteralPath $store) { throw "Temporary store already exists: $store" }
try {
    python -m memory_pipeline.demo --store $store --repository devaryan125/AINativeServiceForgeRepo --environment local
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    python -m memory_pipeline.demo --store $store --repository devaryan125/AINativeServiceForgeRepo --environment local
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    if (Test-Path -LiteralPath $store) { Remove-Item -LiteralPath $store }
}
```

Report the actual test results, first-run write receipts, selected memories and
token count, and second-run duplicate receipts. Explain any failure; do not
claim a check passed if it was skipped or not run. If a dependency is missing,
follow the setup instructions in
[`memory-audit-report.md`](../../../memory_pipeline/memory-audit-report.md)
and report any remaining blocker.

Explain that this is a standalone demonstration, not an automatic connection
to the live IDE agent loop. The 500-token ceiling uses a demonstration
tokenizer, not necessarily the active assistant's tokenizer. Do not modify
application code or use private or sensitive data in the demonstration.
