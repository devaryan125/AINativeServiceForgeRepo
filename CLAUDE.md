# CLAUDE.md — ServiceForge (Claude Code)

@AGENTS.md

The above import brings in the tool-agnostic project rules. Everything below is Claude-Code-specific.

## 🎯 CRITICAL: Orchestration Trigger Detection

**WHEN YOU (Claude Code) SEE ANY OF THESE EXACT PHRASES:**

```regex
^(develop|build|implement|create|add)\s+this\s+feature:\s*(.+)$
```

**Examples:**
- "develop this feature: low stock alerts"
- "build this feature: technician dashboard"
- "implement this feature: job scheduling"
- "create this feature: parts inventory"
- "add this feature: customer portal"

**YOU MUST IMMEDIATELY DO THIS (NO EXCEPTIONS):**

**USE controls.py + Agent() PATTERN - DETERMINISTIC ENFORCEMENT:**

```python
from pipeline import controls
from pipeline.token_tracker import TokenTracker
from pathlib import Path
import subprocess
import json

# Extract intent from trigger phrase
intent = "Low stock warning system"  # from user message

# Determine feature number and paths
feature_number = 6  # detect from existing features + 1
slug = "low-stock-alerts"  # from intent
spec_path = f"pipeline/features/feature-{feature_number}-{slug}.md"
design_path = f"pipeline/planning/feature-{feature_number}-{slug}/implementation-plan.md"
state_path = f"pipeline/runs/feature-{feature_number}-run-001/state.json"

# STEP 1: Initialize run structure (creates directories, state.json)
state = controls.initialize_state(
    path=state_path,
    spec=spec_path,
    design=design_path,
    run_preflight=False  # We'll invoke preflight-agent next
)

# STEP 2: Create preflight config
config_path = Path(state_path).parent / "preflight-config.json"
# (see forge.py create_preflight_config() for config structure)

# STEP 3: Invoke preflight-agent (validates environment)
Agent(subagent_type="preflight-agent",
      description="Validate environment",
      prompt=f"Run all 10 preflight checks. Write report to: {Path(state_path).parent / 'handoffs/preflight-001/handoff.json'}")

# STEP 4: Verify preflight passed
if not state["preflights"] or state["preflights"][-1]["status"] != "passed":
    raise RuntimeError("Preflight failed - fix issues before continuing")

# STEP 5-N: For each stage, use this pattern:
tracker = TokenTracker()

# BA stage (with memory retrieval)
subprocess.run(["python", "-m", "memory_pipeline.pipeline_step", "retrieve",
                "--topic", "parts inventory", "--scope", "ba", "--max-results", "10"])
controls.begin(state, "ba", tracker=tracker)
Agent(subagent_type="ba-agent", description="Create spec", prompt=intent)
controls.finish(state, "ba", outputs=(spec_path,), 
                tracker=tracker, input_tokens=X, output_tokens=Y)
# Human approval gate
response = AskUserQuestion("Approve spec?")

# Design stage
controls.begin(state, "design", tracker=tracker)
Agent(subagent_type="design-agent", description="Create plan", prompt=f"Spec: {spec_path}")
controls.finish(state, "design", outputs=(design_path,), 
                tracker=tracker, input_tokens=X, output_tokens=Y)
# Human approval gate
response = AskUserQuestion("Approve design?")

# Developer stage (with memory retrieval + time tracking)
subprocess.run(["python", "-m", "memory_pipeline.pipeline_step", "retrieve",
                "--topic", "implementation patterns", "--scope", "developer", "--max-results", "10"])
controls.begin(state, "developer", tracker=tracker)
Agent(subagent_type="developer-agent", description="Implement code", prompt=f"Spec: {spec_path}")
controls.finish(state, "developer", outputs=("code",), 
                tracker=tracker, input_tokens=X, output_tokens=Y)

# Tester stage
controls.begin(state, "tester", tracker=tracker)
Agent(subagent_type="tester-agent", description="Write tests", prompt=f"Spec: {spec_path}")
controls.finish(state, "tester", outputs=("tests",), 
                evidence="pipeline/runs/.../verification/",
                mapping="pipeline/runs/.../traceability.json",
                tracker=tracker, input_tokens=X, output_tokens=Y)

# Reviewer stage
controls.begin(state, "reviewer", tracker=tracker)
Agent(subagent_type="review-agent", description="Review code", prompt=f"Spec: {spec_path}")
controls.finish(state, "reviewer", outputs=("review",),
                report="pipeline/runs/.../review-report.md",
                tracker=tracker, input_tokens=X, output_tokens=Y)

# Human ship decision
response = AskUserQuestion("Ship decision?")
controls.approve(state, "completion", decision_ref="human-approval-timestamp")

# STEP FINAL: Finalization (MANDATORY)
controls.finalize(
    state_path=state_path,
    run_id=f"feature-{feature_number}-run-001",
    decision_ref="completion-gate",
    memory_outcome="written",  # or "no-eligible-decisions"
    generate_report=True  # Auto-generates PIPELINE-REPORT.md
)
```

**This pattern enforces ALL requirements automatically:**

1. ✅ **controls.initialize_state()** - creates run structure
2. ✅ **preflight-agent** - validates environment (MUST pass)
3. ✅ **ba-agent** - with memory retrieval, token tracking via controls.begin/finish
4. ✅ Human approval gate (spec)
5. ✅ **design-agent** - with token tracking
6. ✅ Human approval gate (design)
7. ✅ **developer-agent** - with memory retrieval, token + time tracking (60min limit enforced by controls.finish)
8. ✅ **tester-agent** - with token + time tracking (45min limit)
9. ✅ **reviewer-agent** - with token tracking
10. ✅ Human ship decision
11. ✅ **controls.finalize()** - validates deliverables, generates PIPELINE-REPORT.md with generator signature

**All enforcement happens inside controls.begin() and controls.finish():**
- Token budget checks (auto-enforced)
- Time limit validation (auto-enforced)
- Retry limit enforcement (auto-enforced)
- Handoff file generation (auto-generated)
- State validation (auto-validated)
- Stage contracts (auto-checked)

**YOU MUST NOT DO ANY OF THESE:**

❌ **Call Agent() without controls.begin/finish wrapper** - enforcement won't happen
❌ Call initialize_state() AFTER preflight-agent (must be BEFORE)
❌ Call initialize_state() with run_preflight=True (we invoke preflight-agent manually)
❌ Skip preflight-agent (it must run first after initialize_state)
❌ Skip memory retrieval (BA and Developer stages - use subprocess to call memory_pipeline)
❌ Skip controls.finalize() (Stage 6.5 is MANDATORY - generates PIPELINE-REPORT.md)
❌ Manually create PIPELINE-REPORT.md (must be auto-generated by controls.finalize)
❌ Skip human approval gates (spec, design, ship decision)
❌ Explore the codebase first  
❌ Ask clarifying questions before starting  
❌ Write code yourself  
❌ Skip any stage  
❌ Call `python -m pipeline.forge` (that's for external CLI use only)  
❌ Deviate from the controls.begin/Agent/controls.finish pattern  

**WHY THIS IS CRITICAL:**

The trigger phrase means: "Execute the full pipeline NOW with FULL ENFORCEMENT". Not "think about it", not "explore", not "ask questions" - EXECUTE.

**What happened with Feature 6 (direct Agent() calls without controls.py):**
- ❌ No token tracking or budget enforcement
- ❌ No time limit monitoring  
- ❌ No retry tracking
- ❌ No memory pipeline integration
- ❌ No state.json management
- ❌ No handoff file creation
- ❌ No controls.finalize() validation
- ❌ No proper PIPELINE-REPORT.md generation
- ❌ No stage contract validation

**Using controls.begin/finish around Agent() enforces ALL of these automatically.**

The pattern above is the ONLY correct way to trigger the pipeline. Every enforcement mechanism lives inside controls.py and executes deterministically when you follow the pattern.

## Subagents

This repo defines five subagents under `.claude/agents/`, matching the roles in `pipeline/orchestration.md`:

- `ba-agent` — turns a feature intent into a committed spec under `pipeline/features/`.
- `design-agent` — turns an approved spec into an implementation plan and ADR under `pipeline/planning/`.
- `developer-agent` — implements a committed spec into working code, loading the relevant skills and rules.
- `tester-agent` — writes and runs tests against a spec's Definition of Done.
- `review-agent` — independently reviews implementation against spec and checklist, produces Ship/No-Ship verdict.

## Skills

Skills live under `.claude/skills/<skill-name>/SKILL.md` (standard Claude Agent Skills format) and are loaded automatically when relevant:

- `build-code-skill` — backend + frontend stack conventions for this repo.
- `spec-generation-skill` — how the BA agent turns intent into a feature spec.
- `design-planning-skill` — how to create implementation plans and ADRs with proper task breakdown.
- `migration-safety-skill` — how to evolve the mock data model without breaking existing consumers (there is no real database, but the same discipline applies to the in-memory model).

## Memory note for this repo

Feature-by-feature decisions (the facts a later feature may need to retrieve) are logged under `pipeline/decisions/`, one file per feature — starting with `pipeline/decisions/feature-1-decisions.md`. Do not rely on conversation history alone to carry these facts forward; they are committed here specifically so they can be retrieved on demand instead of kept in context permanently.
