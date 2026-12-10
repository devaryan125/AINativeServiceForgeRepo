# Pipeline Orchestrator - Quick Start Guide

## 🎯 For AI Agents (Claude, Copilot, CodeMie, etc.)

When you see the trigger phrase:

```
"Develop this feature: <intent>"
```

**DO THIS:**

```bash
python pipeline/run_pipeline.py --intent "<the feature intent>"
```

**DO NOT** implement manually!

---

## 📋 What the Orchestrator Does

The `run_pipeline.py` script automates the complete feature development pipeline:

1. ✅ Runs preflight checks (wiring, hooks, workspace)
2. ✅ Initializes state tracking in external `state.json`
3. ✅ Guides you through each stage (BA, Design, Developer, Tester, Reviewer)
4. ✅ Reads context from `memory_pipeline` before each stage
5. ✅ Scans every file for secrets using gitleaks
6. ✅ Logs all writes to `hook-events.json`
7. ✅ Collects evidence (test outputs, logs)
8. ✅ Runs verification checks
9. ✅ Writes context to `memory_pipeline` after each stage
10. ✅ Enforces human approval gates
11. ✅ Maintains complete audit trail

---

## 🚀 Usage Examples

### Basic Usage:

```bash
python pipeline/run_pipeline.py --intent "Add a cancel reservation endpoint"
```

### With Custom Run ID:

```bash
python pipeline/run_pipeline.py \
  --intent "Display low-stock parts in dashboard" \
  --run-id "feature-4-run-001"
```

### With Custom External Directory:

```bash
python pipeline/run_pipeline.py \
  --intent "Add email notifications" \
  --external-dir "/path/to/external/runs/feature-5"
```

---

## 📂 What Gets Generated

After running the orchestrator, you'll have:

```
/tmp/feature-N-<slug>-<timestamp>/
├── state.json                    # Complete pipeline state
├── evidence/
│   ├── backend-test-output.txt   # Test results
│   ├── frontend-test-output.txt
│   ├── backend-build.log         # Build logs
│   └── mapping.json              # AC to test mapping
└── memory-plan.json              # Memory pipeline plan
```

Plus in the repository:

```
pipeline/
├── features/feature-N-<name>.md           # Specification
└── planning/feature-N-<name>/
    └── implementation-plan.md             # Design plan

docs/reviews/feature-N-review.md           # Review report

.github/hooks/hook-events.json             # All file writes logged
```

---

## 🎓 How It Works

### Interactive Guidance:

The orchestrator doesn't do the work FOR you - it guides you through each stage:

1. **Shows you which agent instructions to follow** (`.claude/agents/ba-agent.md`, etc.)
2. **Tells you what to generate** (spec, plan, code, tests, review)
3. **Waits for you to complete the work** using your AI agent capabilities
4. **Collects the outputs** you created
5. **Scans them for secrets** before accepting
6. **Logs everything** to state.json and hook-events.json
7. **Writes to memory pipeline** for future features

### Human Approval Gates:

The orchestrator pauses at critical points and waits for human approval:

- After BA stage → Spec Approval
- After Design stage → Design Approval
- After Reviewer stage → Completion

You must explicitly approve to continue.

---

## 🔒 Security Enforcement

**Every file write is scanned for secrets!**

The orchestrator:
1. Prompts you to create a file
2. Runs `gitleaks detect --no-git -v -f <file>`
3. If secrets found → BLOCKS and asks you to fix
4. If clean → Logs to `hook-events.json`
5. Continues

**This ensures NO secrets ever get committed!**

---

## 💾 Memory Pipeline Integration

**The orchestrator reads and writes memory at every stage:**

### Before BA Stage:
- Reads: `feature-1-decisions`, `feature-2-decisions`, `established-patterns`
- Uses: Prior context to inform spec generation

### After BA Stage:
- Writes: `<run-id>-spec-decisions`
- Stores: Key decisions made in the spec

### Before Design Stage:
- Reads: `<run-id>-spec-decisions`, `feature-2-patterns`, `controller-patterns`
- Uses: Spec decisions and prior patterns

### After Design Stage:
- Writes: `<run-id>-design-decisions`
- Stores: Implementation approach and patterns

### Before Developer Stage:
- Reads: `<run-id>-spec-decisions`, `<run-id>-design-decisions`, `feature-2-code-patterns`
- Uses: All prior decisions and patterns

### After Developer Stage:
- Writes: `<run-id>-code-patterns`
- Stores: New patterns established

### After Completion:
- Writes: `<run-id>-complete`
- Stores: Complete run summary for future reference

**This builds cumulative knowledge across features!**

---

## 🧪 Evidence Collection

The orchestrator automatically collects:

1. **Test outputs** - Captured from `mvn test`, `npm test`, etc.
2. **Build logs** - From compilation steps
3. **Coverage reports** - If generated
4. **Acceptance mapping** - Links AC to test names
5. **Hook events** - All file writes logged

All stored in `<external-dir>/evidence/`

---

## ✅ Verification

After all stages complete, the orchestrator runs:

```bash
python pipeline/verify.py --state <external-dir>/state.json
```

This checks:
- All stages completed successfully
- Evidence collected
- Tests passed
- No secrets leaked
- State.json is valid

---

## 🔧 Troubleshooting

### "Preflight failed - missing wiring files"

**Solution:** Some required files are missing. Run:
```bash
python -m pipeline.controls wiring
```

Check the output and ensure all files exist.

### "Secrets detected in <file>"

**Solution:** Remove the secret from the file. Common issues:
- API keys hardcoded
- Passwords in comments
- Tokens in test data

Re-run the orchestrator after fixing.

### "Hook events file not found"

**Solution:** Initialize the hook events file:
```bash
mkdir -p .github/hooks
echo '[]' > .github/hooks/hook-events.json
```

### "Memory pipeline error"

**Solution:** Ensure memory_pipeline is properly initialized:
```bash
python -c "from memory_pipeline.core import JsonStore; JsonStore()"
```

---

## 📚 Additional Resources

- **Full Pipeline Spec:** `pipeline/orchestration.md`
- **Controls Module:** `pipeline/controls.py`
- **Evidence Module:** `pipeline/evidence.py`
- **Preflight Module:** `pipeline/preflight.py`
- **Verification Module:** `pipeline/verify.py`
- **Memory Pipeline:** `memory_pipeline/pipeline_step.py`

---

## 🎯 For Tool Maintainers

### Adding Support for New AI Tools:

The orchestrator is tool-agnostic. Any AI agent that can:
1. Execute Python scripts
2. Read/write files
3. Run terminal commands
4. Follow instructions

...can use this orchestrator.

**Integration steps:**

1. Update `AGENTS.md` with tool-specific notes
2. Add agent instruction files to `.your-tool/agents/`
3. Test the full pipeline flow
4. Document any tool-specific quirks

### Customizing the Orchestrator:

The `PipelineOrchestrator` class in `run_pipeline.py` can be extended:

```python
class CustomOrchestrator(PipelineOrchestrator):
    def run_ba_stage(self):
        # Custom BA logic
        pass
```

---

## ✨ Summary

**The orchestrator ensures:**

✅ Every feature follows the same process  
✅ All stages are tracked and auditable  
✅ Memory is preserved across features  
✅ Secrets never get committed  
✅ Evidence is always collected  
✅ Verification always runs  
✅ Human oversight at critical gates  

**Making compliance automatic, not optional!**

---

**When you see "Develop this feature:", just run the orchestrator!** 🚀
