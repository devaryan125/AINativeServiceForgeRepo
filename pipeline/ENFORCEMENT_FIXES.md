# Enforcement Fixes — Preventing Missing Deliverables

**Issue:** Feature 5 completed without generating memory_store.json update or PIPELINE-REPORT.md, despite existing enforcement mechanisms.

**Root Cause:** Enforcement exists (controls.py finalize()) but orchestrator bypassed it by manually creating state.json.

---

## Proposed Fixes

### Fix 1: Pre-Commit Hook for Pipeline Deliverables ⭐ HIGH PRIORITY

**Problem:** Git allows committing decision logs without memory_store.json updates.

**Solution:** Add pre-commit hook that validates pipeline deliverables.

**Implementation:**
```bash
# .git/hooks/pre-commit (or .husky/pre-commit)
#!/bin/bash

# Check for decision log commits without memory store updates
if git diff --cached --name-only | grep -q "pipeline/decisions/feature-.*-decisions.md"; then
    echo "⚠️  Decision log detected in commit"
    
    # Check if memory_store.json is also staged
    if ! git diff --cached --name-only | grep -q "memory_pipeline/memory_store.json"; then
        echo "❌ ERROR: Decision log requires memory_store.json update"
        echo "   Run: python -m memory_pipeline.pipeline_step remember ..."
        echo "   Or stage memory_store.json manually"
        exit 1
    fi
    
    echo "✅ memory_store.json update detected"
fi

# Check for state.json "complete" without PIPELINE-REPORT.md
if git diff --cached --name-only | grep -q "pipeline/runs/.*/state.json"; then
    STATE_FILE=$(git diff --cached --name-only | grep "pipeline/runs/.*/state.json" | head -1)
    RUN_DIR=$(dirname "$STATE_FILE")
    
    if git diff --cached "$STATE_FILE" | grep -q '"status".*"complete"'; then
        if [ ! -f "$RUN_DIR/PIPELINE-REPORT.md" ]; then
            echo "❌ ERROR: Run marked complete but PIPELINE-REPORT.md missing"
            echo "   Expected: $RUN_DIR/PIPELINE-REPORT.md"
            echo "   Run: python -c 'from pipeline.report_generator import generate_pipeline_report; generate_pipeline_report(...)'"
            exit 1
        fi
        
        if ! git diff --cached --name-only | grep -q "PIPELINE-REPORT.md"; then
            echo "❌ ERROR: PIPELINE-REPORT.md exists but not staged"
            echo "   Run: git add $RUN_DIR/PIPELINE-REPORT.md"
            exit 1
        fi
        
        echo "✅ PIPELINE-REPORT.md detected"
    fi
fi

exit 0
```

**Impact:** Blocks commits that violate deliverable contracts.

---

### Fix 2: Mandatory controls.finalize() in Orchestrator ⭐ HIGH PRIORITY

**Problem:** Orchestrator can manually create state.json and declare "complete" without validation.

**Solution:** Update orchestration.md to REQUIRE controls.finalize() call, not manual state.json editing.

**Implementation:**

**File:** `pipeline/orchestration.md` (add new section after Stage 6)

```markdown
## Stage 7: Finalization (MANDATORY)

**CRITICAL:** Do NOT manually edit state.json. Use controls.py finalize() for validation.

### Required Call

```python
from pipeline import controls

# After all stages complete, before declaring "shipped"
result = controls.finalize(
    run_dir="pipeline/runs/feature-N-run-001",
    generate_report=True,  # Generates PIPELINE-REPORT.md
    validate_memory=True,  # Checks memory_store.json updated
    validate_tests=True,   # Checks test evidence exists
    validate_review=True   # Checks review report exists
)

if not result.success:
    print(f"❌ Finalization failed: {result.errors}")
    # Fix missing deliverables before proceeding
    exit(1)

print(f"✅ Finalization complete: {result.artifacts_validated}")
```

### What finalize() Validates

1. **Memory artifacts exist:**
   - `memory/approved-write.json` (memory write receipts)
   - `memory/ba-retrieval.json` (BA memory retrieval)
   - `memory/developer-retrieval.json` (Developer memory retrieval)
   - `memory_pipeline/memory_store.json` updated with new records

2. **Test artifacts exist:**
   - `verification/backend-test-output.log`
   - `verification/frontend-test-output.log`
   - `verification/traceability.md`

3. **Review artifacts exist:**
   - `docs/reviews/feature-N-review.md`
   - Review handoff JSON with verdict

4. **Report generated:**
   - `PIPELINE-REPORT.md` created in run directory
   - All token tracking data included
   - All stage handoffs referenced

5. **Traceability complete:**
   - All acceptance criteria mapped to tests
   - All Definition of Done items verified
   - Human approvals recorded

### Output

If validation passes, finalize() automatically:
- Generates PIPELINE-REPORT.md using report_generator.py
- Updates state.json with status="complete"
- Creates finalization timestamp
- Returns manifest of validated artifacts

**ENFORCEMENT:** Pre-commit hook (see Fix 1) validates deliverables are staged.
```

**Impact:** Forces orchestrator to use validation layer instead of bypassing.

---

### Fix 3: Stage Output Contracts ⭐ MEDIUM PRIORITY

**Problem:** Stages can be marked "complete" without producing required outputs.

**Solution:** Add contract validation after each stage.

**Implementation:**

**File:** `pipeline/stage_contracts.py` (new file)

```python
"""Stage output contract validation."""
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass

@dataclass
class ContractViolation:
    stage: str
    missing_artifact: str
    expected_path: str
    severity: str  # "ERROR" or "WARNING"

class StageContract:
    """Defines required outputs for each stage."""
    
    REQUIRED_OUTPUTS = {
        "ba": {
            "files": ["pipeline/features/feature-{feature_id}.md"],
            "handoff": ["handoffs/ba-001/handoff.json"],
            "git_commit": True
        },
        "design": {
            "files": ["pipeline/planning/{feature_id}/implementation-plan.md"],
            "handoff": ["handoffs/design-001/handoff.json"],
            "git_commit": False  # Optional
        },
        "developer": {
            "files": [],  # Variable - check handoff for file list
            "handoff": ["handoffs/developer-001/handoff.json"],
            "git_commit": True,
            "build_success": True  # Must compile/build
        },
        "tester": {
            "files": [],  # Variable - test files
            "handoff": ["handoffs/tester-001/handoff.json"],
            "verification": [
                "verification/backend-test-output.log",
                "verification/frontend-test-output.log",
                "verification/traceability.md"
            ],
            "tests_pass": True  # All tests must pass
        },
        "reviewer": {
            "files": ["docs/reviews/feature-{feature_id}-review.md"],
            "handoff": ["handoffs/reviewer-001/handoff.json"],
            "verdict_required": True
        },
        "memory": {
            "files": ["pipeline/decisions/feature-{feature_id}-decisions.md"],
            "handoff": ["handoffs/memory-001/handoff.json"],
            "memory_store_update": True,  # memory_pipeline/memory_store.json
            "git_commit": True
        }
    }
    
    @classmethod
    def validate(cls, stage: str, run_dir: Path, feature_id: str) -> List[ContractViolation]:
        """Validate stage produced all required outputs."""
        violations = []
        
        if stage not in cls.REQUIRED_OUTPUTS:
            return []  # Unknown stage, skip
        
        contract = cls.REQUIRED_OUTPUTS[stage]
        
        # Check required files
        for file_pattern in contract.get("files", []):
            file_path = file_pattern.replace("{feature_id}", feature_id)
            if not Path(file_path).exists():
                violations.append(ContractViolation(
                    stage=stage,
                    missing_artifact="file",
                    expected_path=file_path,
                    severity="ERROR"
                ))
        
        # Check handoff exists
        for handoff_pattern in contract.get("handoff", []):
            handoff_path = run_dir / handoff_pattern
            if not handoff_path.exists():
                violations.append(ContractViolation(
                    stage=stage,
                    missing_artifact="handoff",
                    expected_path=str(handoff_path),
                    severity="ERROR"
                ))
        
        # Check verification artifacts (tester stage)
        for verif_pattern in contract.get("verification", []):
            verif_path = run_dir / verif_pattern
            if not verif_path.exists():
                violations.append(ContractViolation(
                    stage=stage,
                    missing_artifact="verification",
                    expected_path=str(verif_path),
                    severity="ERROR"
                ))
        
        # Check memory store update (memory stage)
        if contract.get("memory_store_update"):
            memory_store = Path("memory_pipeline/memory_store.json")
            if not memory_store.exists():
                violations.append(ContractViolation(
                    stage=stage,
                    missing_artifact="memory_store",
                    expected_path=str(memory_store),
                    severity="ERROR"
                ))
            # TODO: Validate feature_id records exist in store
        
        return violations

def validate_stage_completion(stage: str, run_dir: str, feature_id: str) -> bool:
    """
    Validate stage completed with all required outputs.
    Returns True if valid, False if contract violated.
    """
    violations = StageContract.validate(stage, Path(run_dir), feature_id)
    
    if not violations:
        print(f"✅ Stage '{stage}' contract validated")
        return True
    
    print(f"❌ Stage '{stage}' contract violations:")
    for v in violations:
        print(f"   [{v.severity}] Missing {v.missing_artifact}: {v.expected_path}")
    
    return False
```

**Usage in orchestrator:**

```python
from pipeline.stage_contracts import validate_stage_completion

# After each stage completes
if not validate_stage_completion("memory", run_dir, feature_id):
    raise Exception("Memory stage did not produce required outputs")
```

**Impact:** Catches missing deliverables immediately after stage, not at finalization.

---

### Fix 4: Orchestrator Checklist Enforcement ⭐ MEDIUM PRIORITY

**Problem:** Orchestrator has no explicit checklist to follow.

**Solution:** Add mandatory checklist in orchestration.md that orchestrator must explicitly confirm.

**Implementation:**

**File:** `pipeline/orchestration.md` (add new section at end)

```markdown
## Orchestrator Completion Checklist

Before declaring a feature "complete" and "shipped", the orchestrator MUST verify:

### Stage Outputs Checklist

- [ ] **Stage 0 (Preflight):** `handoffs/preflight-001/report.json` exists, 9+ checks passed
- [ ] **Stage 1 (BA):** `pipeline/features/feature-N-*.md` exists and committed
- [ ] **Stage 2 (Design):** `pipeline/planning/*/implementation-plan.md` exists
- [ ] **Stage 3 (Developer):** Code committed, builds successfully
- [ ] **Stage 4 (Tester):** All tests pass, `verification/traceability.md` exists
- [ ] **Stage 5 (Reviewer):** `docs/reviews/feature-N-review.md` exists with verdict
- [ ] **Stage 6 (Memory):** `pipeline/decisions/feature-N-decisions.md` committed

### Critical Deliverables Checklist

- [ ] **memory_pipeline/memory_store.json** updated with new decision records
- [ ] **PIPELINE-REPORT.md** generated in run directory
- [ ] **state.json** marked "complete" via controls.finalize(), not manually
- [ ] **Git status clean:** All deliverables committed

### Validation Checklist

- [ ] Called `controls.finalize()` and it returned success
- [ ] Pre-commit hook passes (if running git commit)
- [ ] Token consumption within budget (< 1M tokens)
- [ ] All human approvals recorded (spec, design, ship decision)

### Evidence Checklist

- [ ] All handoff JSON files exist under `handoffs/*/`
- [ ] Test output logs exist under `verification/`
- [ ] Review report references correct commit hash
- [ ] Memory retrieval receipts exist (if applicable)

**ENFORCEMENT:** Orchestrator must explicitly state "All checklist items verified" before declaring completion.
```

**Impact:** Forces explicit verification, creates audit trail.

---

### Fix 5: Automated CI Check (Future Enhancement)

**Problem:** Relies on local pre-commit hook which can be bypassed with --no-verify.

**Solution:** Add GitHub Actions workflow that validates pipeline deliverables.

**Implementation:**

**File:** `.github/workflows/validate-pipeline-run.yml`

```yaml
name: Validate Pipeline Run

on:
  push:
    paths:
      - 'pipeline/runs/*/state.json'
      - 'pipeline/decisions/*.md'

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Validate Pipeline Deliverables
        run: |
          # Find changed state.json files
          for state_file in $(git diff --name-only HEAD~1 HEAD | grep "pipeline/runs/.*/state.json"); do
            run_dir=$(dirname "$state_file")
            
            # Check if marked complete
            if grep -q '"status".*"complete"' "$state_file"; then
              echo "Validating completed run: $run_dir"
              
              # Check PIPELINE-REPORT.md exists
              if [ ! -f "$run_dir/PIPELINE-REPORT.md" ]; then
                echo "❌ ERROR: Missing PIPELINE-REPORT.md"
                exit 1
              fi
              
              echo "✅ PIPELINE-REPORT.md exists"
            fi
          done
          
          # Check decision logs have memory updates
          for decision_file in $(git diff --name-only HEAD~1 HEAD | grep "pipeline/decisions/.*-decisions.md"); do
            echo "Validating decision log: $decision_file"
            
            # Check if memory_store.json was updated in same commit
            if ! git diff --name-only HEAD~1 HEAD | grep -q "memory_pipeline/memory_store.json"; then
              echo "❌ ERROR: Decision log without memory_store.json update"
              exit 1
            fi
            
            echo "✅ memory_store.json updated"
          done
          
          echo "✅ All validation checks passed"
```

**Impact:** Catches violations even if pre-commit hook bypassed.

---

## Implementation Priority

### Immediate (Do Now)
1. **Fix 1:** Add pre-commit hook
2. **Fix 2:** Update orchestration.md to require controls.finalize()
3. **Fix 4:** Add orchestrator checklist

### Short-term (Next Feature)
4. **Fix 3:** Implement stage_contracts.py
5. Test all fixes on Feature 6

### Long-term (Optional)
6. **Fix 5:** Add CI validation workflow

---

## Testing the Fixes

### Test Case 1: Try to commit decision log without memory_store.json
**Expected:** Pre-commit hook blocks commit

```bash
git add pipeline/decisions/feature-X-decisions.md
git commit -m "Add decision log"
# Should fail with: "ERROR: Decision log requires memory_store.json update"
```

### Test Case 2: Try to mark run complete without PIPELINE-REPORT.md
**Expected:** Pre-commit hook blocks commit

```bash
# Manually edit state.json to "complete"
git add pipeline/runs/feature-X-run-001/state.json
git commit -m "Complete run"
# Should fail with: "ERROR: Run marked complete but PIPELINE-REPORT.md missing"
```

### Test Case 3: Use controls.finalize() properly
**Expected:** Automatically generates report and validates all deliverables

```python
from pipeline import controls
result = controls.finalize("pipeline/runs/feature-X-run-001", generate_report=True)
# Should: Generate PIPELINE-REPORT.md, update state.json, validate artifacts
```

---

## Summary

**Root Cause:** Orchestrator bypassed validation by manually managing state.json

**Fix Strategy:**
1. **Prevent bypass:** Pre-commit hooks + mandatory controls.finalize()
2. **Catch early:** Per-stage contract validation
3. **Audit trail:** Explicit orchestrator checklist
4. **Safety net:** CI validation (future)

**Expected Outcome:** Impossible to mark feature "complete" without all deliverables present and validated.
