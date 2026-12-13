# Report Format Fix - Add Retry Column to Summary Table

## Issue

Feature 5's PIPELINE-REPORT.md was manually created and missing retry counts in summary tables.

## Discovery

The `pipeline/report_generator.py` **ALREADY includes retry tracking** in the Per Stage Execution Summary table:

```python
# Line 93-94
lines.append("| Stage | Input Tokens | Input % | Output Tokens | Output % | Time | Time % | Retries | Status |")
```

It properly tracks:
- Individual stage retries (line 122: `retries = stage_data.get("retries", 0)`)
- Total retries across all stages (line 130: `total_retries += retries`)
- Displays "-" for stages with 0 retries, actual count for >0
- Shows total in TOTAL row for at-a-glance visibility

## Root Cause

Feature 5's report was **manually created** instead of using `report_generator.py`, resulting in:
- Two separate tables (Token Consumption + Time Spent)
- No retry column in either table
- Retry counts buried in prose under each stage section

## Fix Applied

### 1. Updated orchestration.md

**Changed from:** Separate "Token Consumption Summary" and "Time Spent Summary" tables

**Changed to:** Single "Per Stage Execution Summary" table with:
- Input Tokens + % of budget
- Output Tokens + % of budget
- Time + % of limit
- **Retries** (new column, always visible)
- Status

**Documentation updates:**
- Section 2: Combined table format with Retries column
- Section 3-7: Renumbered (was 4-8)
- Added note: "Retries column shows actual count if > 0, '-' if none, total in TOTAL row"
- Issues & Warnings: Added "[INFO] Stage X required N retry(ies)" auto-generation note

### 2. Format Specification

The `report_generator.py` already implements the correct format. No code changes needed.

### 3. For Future Features

Orchestrators MUST use `report_generator.py`:

```python
from pipeline.report_generator import generate_pipeline_report

report_path = generate_pipeline_report(
    run_dir=Path("pipeline/runs/feature-N-run-001"),
    state=state,
    spec_path=state["spec"],
    design_path=state.get("design")
)
```

Do NOT manually create PIPELINE-REPORT.md.

## Table Format Comparison

### OLD (Manual, Feature 5)
```markdown
## Token Consumption Summary
| Stage | Input Tokens | Input Budget | Input % | Output Tokens | Output Budget | Output % | Status |
...

## Time Spent Summary
| Stage | Time Spent | Time Limit | % of Limit | Status |
...
```
❌ No retry visibility in tables
❌ Retries buried in prose sections

### NEW (Generated, All Future Features)
```markdown
## Per Stage Execution Summary
| Stage | Input Tokens | Input % | Output Tokens | Output % | Time | Time % | Retries | Status |
|-------|-------------|---------|---------------|----------|------|--------|---------|--------|
| Ba | 25,000 | 31% | 1,500 | 10% | 5.0m | - | 0 | [OK] |
| Developer | 27,231 | 14% | 2,856 | 10% | 15.0m | 25% | 0 | [OK] |
| **TOTAL** | **208,249** | **34%** | **33,506** | **35%** | **63.0m** | - | **0** | **[OK]** |

**Total Retries:** 0
```
✅ Retry counts visible in table
✅ Total retries prominently displayed
✅ At-a-glance pattern visibility

## Enforcement

### Pre-Commit Hook Enhancement (Future)

Could add check that PIPELINE-REPORT.md contains "Retries" column header:

```bash
if ! grep -q "| Retries |" "$RUN_DIR/PIPELINE-REPORT.md"; then
    echo "ERROR: PIPELINE-REPORT.md missing Retries column"
    echo "Use pipeline/report_generator.py, do not create manually"
    exit 1
fi
```

### Stage Contracts Enhancement

Add to `pipeline/stage_contracts.py`:

```python
def validate_report_format(report_path: Path) -> bool:
    """Validate PIPELINE-REPORT.md has required format."""
    content = report_path.read_text()
    
    # Check for Retries column in summary table
    if "| Retries |" not in content:
        print("[ERROR] Report missing Retries column in summary table")
        return False
    
    # Check for Total Retries metric
    if "**Total Retries:**" not in content:
        print("[ERROR] Report missing Total Retries metric")
        return False
    
    return True
```

## Status

✅ orchestration.md updated with correct format specification
✅ report_generator.py already implements correct format (no changes needed)
✅ Documentation fixed for future features
⚠️ Feature 5 report still has old format (can regenerate if needed)

## For Feature 6 and Beyond

1. Orchestrator MUST call `generate_pipeline_report()` from `pipeline/report_generator.py`
2. Do NOT manually create PIPELINE-REPORT.md
3. Verify report contains "| Retries |" column before committing
4. controls.finalize() should validate report format

---

**Implementation Date:** 2026-12-13
**Enforcement Gap Closed:** Retry visibility in summary tables
