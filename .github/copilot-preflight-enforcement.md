# GitHub Copilot: Preflight Enforcement

## 🚦 CRITICAL: Run Preflight Before BA Stage

When user triggers pipeline with:
```
"develop this feature: <intent>"
```

**You MUST run preflight checks FIRST before proceeding to BA stage.**

---

## ✅ Implementation for Copilot

```markdown
When detecting trigger "develop this feature: <intent>":

STEP 1: Load pipeline/orchestration.md
  - Read the full orchestration specification
  - Understand all 8 stages
  - Note the preflight stage (Stage 0)

STEP 2: Run Preflight Checks
  - Use Python to execute preflight validation
  - Command: python -c "from pipeline.preflight import run; ..."
  - Wait for preflight to complete
  - Check if status is "passed" or "blocked"

STEP 3: Check Preflight Result
  IF preflight status == "passed":
    - Log: "✅ Preflight passed"
    - Proceed to BA stage
  ELSE:
    - Log: "❌ Preflight failed"
    - Show preflight report to user
    - STOP - do NOT proceed to BA
    - Ask user to fix issues and re-trigger

STEP 4: Only if Preflight Passed
  - Proceed to BA stage
  - Create feature specification
  - Continue with normal orchestration
```

---

## 🔧 Code Example for Copilot

```python
# Copilot should execute this when trigger detected

import json
from pathlib import Path
from pipeline.preflight import run as run_preflight

# 1. Create run directory
run_dir = Path("pipeline/runs/feature-N-run-001")
run_dir.mkdir(parents=True, exist_ok=True)

# 2. Create state
state = {
    "run_id": "feature-N-run-001",
    "intent": "<user intent>",
    "require_live": False,  # Set based on feature needs
    "preflights": []
}

state_path = run_dir / "state.json"
state_path.write_text(json.dumps(state, indent=2))

# 3. Create preflight config
config = {
    "intent": "<user intent>",
    "repository": "owner/repo",  # Get from git remote
    "environment": "local",
    "feature": "feature-N",
    "sources": ["pipeline/orchestration.md"],
    "memory": {
        "store": "memory_pipeline/memory_store.json",
        "required_ids": [],
        "topics": [],
        "query": ""
    },
    "integrations": {
        "live-mcp": {"required": False, "status": "not-applicable", "evidence": "Not needed"},
        "c3": {"required": False, "status": "not-applicable", "evidence": "Not needed"}
    },
    "host": {
        "agents": ["ba-agent", "developer-agent", "tester-agent", "review-agent", "general-purpose"],
        "tools": {
            "delegate": "copilot_delegate",
            "read": "copilot_read_file",
            "search": "copilot_search",
            "write": "copilot_write_file"
        },
        "hook_events": ".github/hooks/events.jsonl",
        "observed_at": datetime.now(timezone.utc).isoformat()
    }
}

config_path = run_dir / "preflight-config.json"
config_path.write_text(json.dumps(config, indent=2))

# 4. Run preflight
try:
    result = run_preflight(state, state_path, config_path)
    
    if result["preflight"] != "passed":
        print(f"❌ Preflight FAILED")
        print(f"📄 Report: {result['report']}")
        print(f"Action: {result['next_action']}")
        # STOP - do not proceed
        exit(1)
    
    print(f"✅ Preflight PASSED")
    print(f"📄 Report: {result['report']}")
    
    # NOW proceed to BA stage
    print("Proceeding to BA stage...")
    
except Exception as e:
    print(f"❌ Preflight ERROR: {e}")
    # STOP - do not proceed
    exit(1)
```

---

## 📋 Checklist for Copilot

Before proceeding to BA stage:

- [ ] User triggered with "develop this feature: <intent>"
- [ ] Loaded pipeline/orchestration.md
- [ ] Created run directory
- [ ] Created state.json
- [ ] Created preflight-config.json
- [ ] Ran preflight checks
- [ ] Checked preflight status == "passed"
- [ ] If passed: proceed to BA
- [ ] If failed: report error and STOP

---

## ❌ What NOT to Do

**NEVER:**
- Skip preflight stage
- Proceed to BA without preflight
- Assume environment is ready
- Auto-approve preflight failures

**ALWAYS:**
- Run preflight first
- Check preflight status
- Stop on failure
- Report issues to user

---

## 📄 Files to Check

**Preflight validates these exist:**
- pipeline/orchestration.md
- pipeline/controls.py
- pipeline/forge.py
- .claude/agents/ba-agent.md
- .claude/agents/developer-agent.md
- .claude/agents/review-agent.md
- memory_pipeline/memory_store.json

**If any missing:**
- Preflight fails
- Report missing files
- User must fix before continuing

---

## 🎯 Success Criteria

**Preflight is enforced when:**
- Copilot runs preflight automatically on trigger
- Preflight blocks BA stage if failed
- User sees clear preflight results
- Pipeline only proceeds if preflight passed

---

**Reference:** `.ai-instructions-preflight.md`  
**Implementation:** `pipeline/preflight.py`  
**Specification:** `pipeline/orchestration.md` (Stage 0)

---

**Last Updated:** 2026-12-11  
**Status:** Mandatory for all Copilot-driven orchestrations
