# Claude Code: Preflight Enforcement

## 🚦 CRITICAL: Run Preflight Before BA Stage

When user triggers pipeline with:
```
"develop this feature: <intent>"
```
OR
```
"@orchestrator develop this feature: <intent>"
```

**You MUST run preflight checks FIRST before proceeding to BA stage.**

---

## ✅ Implementation for Claude Code

### In .claude/agents/orchestrator.md:

```markdown
# Orchestrator Agent

## Trigger Detection

When user says ANY of these:
- "develop this feature: <intent>"
- "build this feature: <intent>"
- "implement this feature: <intent>"
- "create this feature: <intent>"
- "add this feature: <intent>"

## MANDATORY FIRST STEP: Preflight

BEFORE doing ANYTHING else:

1. Load pipeline/orchestration.md
2. Create run directory: pipeline/runs/feature-N-run-001/
3. Create state.json with initial state
4. Create preflight-config.json
5. Run preflight validation using pipeline/preflight.py
6. Check preflight status

IF preflight passes:
  - Log success
  - Show preflight report location
  - Proceed to BA stage

IF preflight fails:
  - Log failure with clear error message
  - Show preflight report
  - List what needs to be fixed
  - STOP - do NOT proceed to BA
  - Wait for user to fix and re-trigger

## Never Skip Preflight

You must ALWAYS run preflight as Stage 0.
Never jump directly to BA stage.
Never assume environment is ready.
```

---

## 🔧 Code Example for Claude

```python
# Claude should execute this when orchestrator is invoked

import json
from pathlib import Path
from datetime import datetime, timezone
from pipeline.preflight import run as run_preflight

def orchestrate_feature(intent: str):
    """Orchestrate feature development with preflight enforcement."""
    
    print("🚀 Starting orchestration pipeline...")
    print(f"Intent: {intent}")
    print()
    
    # Find next feature number
    features_dir = Path("pipeline/features")
    existing = list(features_dir.glob("feature-*.md"))
    next_num = 1
    if existing:
        numbers = [int(re.search(r'feature-(\d+)', f.name).group(1)) 
                   for f in existing if re.search(r'feature-(\d+)', f.name)]
        next_num = max(numbers) + 1 if numbers else 1
    
    # Create run directory
    run_id = f"feature-{next_num}-run-001"
    run_dir = Path(f"pipeline/runs/{run_id}")
    run_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Run ID: {run_id}")
    print(f"Run directory: {run_dir}")
    print()
    
    # Create initial state
    state = {
        "run_id": run_id,
        "intent": intent,
        "feature": f"feature-{next_num}",
        "require_live": False,  # Adjust based on feature needs
        "preflights": []
    }
    
    state_path = run_dir / "state.json"
    state_path.write_text(json.dumps(state, indent=2))
    
    # Create preflight config
    config = {
        "intent": intent,
        "repository": "owner/repo",  # Get from git remote
        "environment": "local",
        "feature": f"feature-{next_num}",
        "sources": ["pipeline/orchestration.md", "pipeline/controls.py"],
        "memory": {
            "store": "memory_pipeline/memory_store.json",
            "required_ids": [],
            "topics": [],
            "query": ""
        },
        "integrations": {
            "live-mcp": {
                "required": False,
                "status": "not-applicable",
                "evidence": "Not needed for this feature"
            },
            "c3": {
                "required": False,
                "status": "not-applicable",
                "evidence": "Not needed for this feature"
            }
        },
        "host": {
            "agents": [
                "ba-agent",
                "developer-agent",
                "tester-agent",
                "review-agent",
                "general-purpose"
            ],
            "tools": {
                "delegate": "claude_tools.delegate",
                "read": "read_file",
                "search": "search_files",
                "write": "write_file"
            },
            "hook_events": ".github/hooks/events.jsonl",
            "observed_at": datetime.now(timezone.utc).isoformat()
        }
    }
    
    config_path = run_dir / "preflight-config.json"
    config_path.write_text(json.dumps(config, indent=2))
    
    print("=" * 60)
    print("STAGE 0: PREFLIGHT CHECKS")
    print("=" * 60)
    print()
    
    # Run preflight
    try:
        result = run_preflight(state, state_path, config_path)
        
        if result["preflight"] != "passed":
            print()
            print("❌" * 30)
            print("PREFLIGHT FAILED")
            print("❌" * 30)
            print()
            print(f"Status: {result['preflight']}")
            print(f"Report: {result['report']}")
            print(f"Next action: {result['next_action']}")
            print()
            print("Please fix the issues and re-run the trigger:")
            print(f'  "develop this feature: {intent}"')
            print()
            
            # Load and show report details
            report_path = Path(result['report'])
            if report_path.exists():
                report = json.loads(report_path.read_text())
                print("Failed checks:")
                for check in report.get('checks', []):
                    if check['status'] == 'blocked':
                        print(f"  ❌ {check['id']}: {check.get('reason', 'Unknown')}")
            
            return False
        
        print()
        print("✅" * 30)
        print("PREFLIGHT PASSED")
        print("✅" * 30)
        print()
        print(f"Report: {result['report']}")
        print()
        print("Proceeding to BA stage...")
        print()
        
        # NOW safe to proceed to BA stage
        return True
        
    except Exception as e:
        print()
        print("❌" * 30)
        print("PREFLIGHT ERROR")
        print("❌" * 30)
        print()
        print(f"Error: {e}")
        print()
        print("Cannot proceed without successful preflight.")
        return False

# When user triggers:
if trigger_detected:
    if orchestrate_feature(user_intent):
        # Preflight passed, proceed to BA
        invoke_ba_agent(user_intent)
    else:
        # Preflight failed, stop here
        print("Pipeline stopped. Fix preflight issues and try again.")
```

---

## 📋 Checklist for Claude

Before invoking BA agent:

- [ ] Trigger detected: "develop this feature: <intent>"
- [ ] Loaded pipeline/orchestration.md
- [ ] Created run directory
- [ ] Created state.json
- [ ] Created preflight-config.json
- [ ] Ran preflight checks
- [ ] Preflight status == "passed"
- [ ] Showed preflight report to user
- [ ] Only then invoke BA agent

---

## ❌ What NOT to Do

**NEVER:**
- Skip preflight
- Invoke BA agent before preflight
- Proceed on preflight failure
- Hide preflight errors from user

**ALWAYS:**
- Run preflight first (Stage 0)
- Check status before proceeding
- Show clear error messages
- Wait for user to fix issues

---

## 🎯 Integration Points

**Claude-specific:**
- Use Claude's @-mention system: `@orchestrator develop this feature: ...`
- Claude can read .claude/agents/orchestrator.md automatically
- Use Claude's tool calling to execute Python code
- Show preflight results in Claude's response

**Agent files to update:**
- `.claude/agents/orchestrator.md` - Add preflight enforcement
- `.claude/agents/ba-agent.md` - Expect preflight to be done
- `.claude/agents/developer-agent.md` - Expect preflight to be done

---

## 📄 Expected Behavior

### On Trigger:
```
User: "develop this feature: add search"

Claude (Orchestrator):
  🚀 Starting orchestration pipeline...
  Intent: add search
  
  Run ID: feature-5-run-001
  Run directory: pipeline/runs/feature-5-run-001
  
  ============================================================
  STAGE 0: PREFLIGHT CHECKS
  ============================================================
  
  Running preflight checks...
  
  ✅ configuration                 All required files present
  ✅ wiring                        Agent wiring validated
  ✅ local-tools                   All tools available
  ✅ workspace                     On branch 'feature-5', clean
  ✅ worktree                      Dirty changes recorded
  ✅ sources-and-bindings          All sources hashed
  ✅ host-inventory                5 agents available
  ✅ native-hook                   Secrets hook verified
  ✅ ba-memory                     Memory retrieval successful
  ✅ live-mcp                      Not applicable
  
  ✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅
  PREFLIGHT PASSED
  ✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅
  
  Report: pipeline/runs/feature-5-run-001/handoffs/preflight-001/report.json
  
  Proceeding to BA stage...
  
  [Now invokes BA agent]
```

---

## 🔧 Troubleshooting

**If preflight fails:**

1. Claude shows error clearly
2. Claude shows which checks failed
3. Claude suggests fixes
4. Claude waits for user to fix
5. User re-triggers after fixing
6. Claude runs preflight again

**Example failure:**
```
❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌
PREFLIGHT FAILED
❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌❌

Failed checks:
  ❌ local-tools: Python 3.8+ not found
  ❌ wiring: Missing .claude/agents/ba-agent.md

Please fix these issues:
  1. Install Python 3.8 or higher
  2. Create missing agent file: .claude/agents/ba-agent.md

Then re-run: "develop this feature: add search"
```

---

**Reference:** `.ai-instructions-preflight.md`  
**Implementation:** `pipeline/preflight.py`  
**Specification:** `pipeline/orchestration.md` (Stage 0)

---

**Last Updated:** 2026-12-11  
**Status:** Mandatory for all Claude-driven orchestrations
