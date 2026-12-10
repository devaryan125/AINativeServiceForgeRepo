# Universal Pipeline Orchestrator

## 🚨 ATTENTION AI AGENTS 🚨

**If you see this trigger phrase:**

```
"Develop this feature: <intent>"
```

**Run this command:**

```bash
python pipeline/run_pipeline.py --intent "<intent>"
```

**DO NOT implement manually!**

---

## What This Is

A foolproof orchestrator that ensures every feature is developed with:

- ✅ Proper state tracking
- ✅ Memory pipeline read/write
- ✅ Secrets scanning on every file
- ✅ Evidence collection
- ✅ Verification checks
- ✅ Human approval gates
- ✅ Complete audit trail

---

## For Human Users

### Quick Start:

```bash
# Trigger the pipeline
python pipeline/run_pipeline.py --intent "Add cancel reservation endpoint"

# Follow the prompts at each stage
# The orchestrator will guide you through:
# 1. BA → 2. Approval → 3. Design → 4. Approval → 
# 5. Developer → 6. Tester → 7. Reviewer → 8. Approval →
# 9. Verification → 10. Complete
```

### What You Do:

At each stage, the orchestrator:
1. Shows you which agent instructions to follow
2. Tells you what to generate
3. Waits for you to complete it (using your AI agent)
4. Collects your outputs
5. Scans them for secrets
6. Logs everything
7. Moves to next stage

### Approval Gates:

You'll be prompted to approve:
- Spec (after BA stage)
- Design (after Design stage)
- Completion (after Reviewer stage)

Type `approve`, `reject`, or `reopen <stage>`

---

## For AI Agents

This orchestrator is designed for:
- Claude (Claude Code, Claude Desktop)
- GitHub Copilot
- CodeMie
- Any LLM that can execute Python and follow instructions

### Your Role:

You don't execute the pipeline automatically.
Instead, when prompted by the orchestrator:

1. Read the agent instructions it shows you
2. Generate the requested output (spec, plan, code, tests, review)
3. Ensure secrets scanning passes
4. Return control to the orchestrator

### Integration:

The orchestrator uses standard Python tools:
- `pipeline/controls.py` - State management
- `pipeline/evidence.py` - Evidence collection
- `memory_pipeline/` - Context storage
- `gitleaks` - Secrets scanning

---

## Documentation

- **Quick Start:** `pipeline/ORCHESTRATOR-GUIDE.md`
- **Full Pipeline Spec:** `pipeline/orchestration.md`
- **Entry Point:** `AGENTS.md`

---

## Example Run

```bash
$ python pipeline/run_pipeline.py --intent "Add low-stock parts query"

[2026-12-10T...] [INFO] ======================================================================
[2026-12-10T...] [INFO] PREFLIGHT CHECKS
[2026-12-10T...] [INFO] ======================================================================
[2026-12-10T...] [INFO] Checking wiring files...
[2026-12-10T...] [INFO] ✓ All wiring files present
[2026-12-10T...] [INFO] Checking readiness...
[2026-12-10T...] [INFO] ✓ Workspace ready
[2026-12-10T...] [INFO] ✓ Preflight checks PASSED
[2026-12-10T...] [INFO] ======================================================================
[2026-12-10T...] [INFO] INITIALIZING RUN: feature-low-stock-parts-20261210-151530
[2026-12-10T...] [INFO] ======================================================================
...
[2026-12-10T...] [INFO] BA STAGE - Business Analyst
...
ACTION REQUIRED: Generate Specification
Using your AI agent, generate a feature specification...
Press ENTER when you've generated the spec...
```

---

## Support

For issues or questions:
1. Check `pipeline/ORCHESTRATOR-GUIDE.md`
2. Review `pipeline/orchestration.md`
3. Inspect `state.json` in the external run directory

---

**Making proper pipeline execution automatic for every AI agent!** 🚀
