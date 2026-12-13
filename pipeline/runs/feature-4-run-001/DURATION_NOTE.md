# Duration Note for Feature 4 Run 001

## ⚠️ Important: Durations are Estimates

**Feature 4 was an interactive/manual run**, not executed through the automated orchestrator with `pipeline/controls.py`.

### Why Durations Are Estimates

1. **No automatic tracking** - The run didn't use `begin()` and `finish()` calls from `controls.py`
2. **Manual state creation** - `state.json` was created manually after the fact
3. **Timestamp-based calculation** - Durations calculated from completion time gaps, not actual execution measurement

### Actual Execution Pattern

**Feature 4 was built through:**
- Interactive AI assistant conversation
- Manual file creation and editing
- Real-time human approvals
- Ad-hoc testing and fixes

**Not through:**
- Automated orchestrator calling `controls.py`
- Programmatic `begin()` and `finish()` tracking
- Real-time duration measurement

### Duration Values in Report

The times shown in the pipeline report are **reasonable estimates** based on:
- Typical stage completion times
- Gaps between completion timestamps
- Expected duration for each type of work

**Example:**
- Developer: 15 minutes (estimated)
- Tester: 30 minutes (estimated)
- Actual execution may have been different

### For Future Runs (Feature 5+)

**Automated tracking will work correctly** when runs use the proper orchestrator:

```python
from pipeline.controls import begin, finish, updating

with updating(state_path) as state:
    # Automatic start time capture
    entry = begin(state, "developer", inputs)
    
    # ... do work ...
    
    # Automatic duration calculation
    finish(state, "developer", outputs)
```

**Result:** Real measured durations, not estimates!

### Verification

To confirm automatic tracking works, check these in future runs:

1. ✅ `state.json` has `start_time` field for each stage
2. ✅ `time_minutes` calculated as (end - start)
3. ✅ Timestamps are actual execution times, not placeholders
4. ✅ Report shows real durations

### Summary

**Feature 4 durations:** Estimates (manual run) ⚠️  
**Feature 5+ durations:** Actual measured times (automated) ✅

The **tracking infrastructure is in place** in `controls.py`. It just wasn't used for this particular run because it was interactive/manual.

---

**Created:** 2026-12-11  
**Run:** feature-4-run-001  
**Status:** Manual/interactive (durations are estimates)
