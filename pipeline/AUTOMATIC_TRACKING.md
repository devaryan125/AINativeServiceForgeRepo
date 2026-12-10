# Automatic Time and Retry Tracking in Pipeline

This document explains how the pipeline automatically captures execution time and retry counts for every stage.

## Overview

The pipeline now **automatically tracks**:
- ⏱️ **Execution time per stage** (in minutes)
- 🔄 **Retry count per stage**
- 📊 **Token usage per stage** (if TokenTracker provided)
- 🕐 **Timestamps** (start and end times)

All tracking happens **automatically** in `pipeline/controls.py` without manual intervention.

## How It Works

### 1. Time Tracking

**Automatic Capture:**
```python
# When stage begins (controls.begin):
entry["start_time"] = datetime.now(timezone.utc)  # ← Captured automatically

# When stage finishes (controls.finish):
duration_seconds = (datetime.now(timezone.utc) - start_time).total_seconds()
entry["time_minutes"] = round(duration_seconds / 60, 1)  # ← Calculated automatically
```

**Result in state.json:**
```json
{
  "stages": {
    "developer": {
      "time_minutes": 15.3,  // ← Automatically calculated
      "timestamp": "2026-12-11T01:30:00Z"
    }
  }
}
```

### 2. Retry Tracking

**Automatic Capture:**
```python
# When stage begins (controls.begin):
# Count how many times this stage was attempted before
entry["retries"] = len([e for e in state["attempts"][stage] if e["id"] != entry["id"]])
```

**Result in state.json:**
```json
{
  "stages": {
    "developer": {
      "retries": 0,  // First attempt
      "time_minutes": 15.3
    }
  }
}
```

**If stage is retried:**
```json
{
  "attempts": {
    "developer": [
      {"id": 1, "status": "failed", "time_minutes": 10.5, "retries": 0},  // First attempt
      {"id": 2, "status": "passed", "time_minutes": 15.3, "retries": 1}   // Second attempt (retry)
    ]
  }
}
```

### 3. Token Tracking (Optional)

**Usage with TokenTracker:**
```python
from pipeline.token_tracker import TokenTracker

tracker = TokenTracker()

# In orchestrator:
with updating(state_path) as state:
    # Begin stage
    entry = begin(state, "developer", tracker=tracker)
    
    # ... execute stage ...
    
    # Finish stage
    finish(state, "developer", outputs, 
           tracker=tracker,
           input_tokens=42000,   # From agent/API
           output_tokens=3500)   # From agent/API
```

**Result:**
- Token budget checked automatically
- Warnings printed if approaching limit
- State updated with token metrics
- Pipeline safety limit (1M tokens) enforced

## Usage in Orchestrator

### Minimal Usage (Time + Retries Only)

```python
from pipeline.controls import begin, finish, updating

with updating(state_path) as state:
    # 1. Begin stage - automatically records start time and retry count
    entry = begin(state, "developer", inputs=[spec_path, design_path])
    
    # 2. Execute stage
    # ... call agent, generate code, etc. ...
    
    # 3. Finish stage - automatically calculates duration
    finish(state, "developer", outputs=[code_file1, code_file2])
```

**No manual tracking needed!** Time and retries captured automatically.

### Full Usage (Time + Retries + Tokens)

```python
from pipeline.controls import begin, finish, updating
from pipeline.token_tracker import TokenTracker

tracker = TokenTracker()

with updating(state_path) as state:
    # 1. Begin stage
    entry = begin(state, "developer", inputs=[spec_path, design_path], tracker=tracker)
    
    # 2. Execute stage and capture token usage
    result = call_agent("developer-agent", inputs)
    input_tokens = result.usage.prompt_tokens      # From API response
    output_tokens = result.usage.completion_tokens  # From API response
    
    # 3. Finish stage with token tracking
    finish(state, "developer", outputs=[code_file1, code_file2],
           tracker=tracker,
           input_tokens=input_tokens,
           output_tokens=output_tokens)
```

## Pipeline Report Integration

The pipeline report generator (`pipeline/report_generator.py`) automatically reads these tracked values from `state.json`:

```python
from pipeline.report_generator import generate_pipeline_report

# After pipeline completion:
report_path = generate_pipeline_report(
    run_dir=Path("pipeline/runs/feature-N-run-001"),
    state=state,
    spec_path=state["spec"],
    design_path=state["design"]
)
```

**Report includes:**
- ✅ Time Spent Summary table (with retries column)
- ✅ Total execution time
- ✅ Total retries across all stages
- ✅ Token consumption summary
- ✅ Budget utilization percentages

## Example State.json with Tracking

```json
{
  "run_id": "feature-4-run-001",
  "stages": {
    "developer": {
      "status": "completed",
      "timestamp": "2026-12-11T01:30:00Z",
      "start_time": "2026-12-11T01:15:00Z",
      "time_minutes": 15.3,
      "retries": 0,
      "tokens": {"input": 41600, "output": 3500},
      "budget": {"input": 200000, "output": 30000},
      "budget_status": "within"
    },
    "tester": {
      "status": "completed",
      "timestamp": "2026-12-11T02:00:00Z",
      "start_time": "2026-12-11T01:30:00Z",
      "time_minutes": 30.2,
      "retries": 1,  // ← This was a retry (second attempt)
      "tokens": {"input": 48000, "output": 9500},
      "budget": {"input": 100000, "output": 20000},
      "budget_status": "within"
    }
  },
  "total_tokens": {"input": 248864, "output": 39367},
  "total_time_minutes": 120.5,
  "total_retries": 1
}
```

## Benefits

✅ **Zero manual work** - All tracking automatic  
✅ **Consistent format** - Every run has same data structure  
✅ **Accurate timing** - Uses Python datetime (not estimates)  
✅ **Retry visibility** - See which stages needed retries  
✅ **Budget enforcement** - Automatic token limit checks  
✅ **Report ready** - Data flows directly to pipeline report

## For Future Pipeline Runs

**What you need to do:** Nothing! 🎉

Just use `begin()` and `finish()` from `pipeline/controls.py`:

```python
from pipeline.controls import begin, finish, updating

with updating(state_path) as state:
    entry = begin(state, stage_name, inputs)
    # ... execute stage ...
    finish(state, stage_name, outputs)
```

**What happens automatically:**
- ⏱️ Start time recorded
- 🔄 Retry count calculated
- ⏱️ Duration calculated on finish
- 📊 Tokens tracked (if tracker provided)
- 💾 State.json updated
- 📄 Ready for report generation

## Testing

To verify automatic tracking works:

```bash
# Run a simple test
python -m pipeline.test_controls

# Check state.json has tracking fields:
cat pipeline/runs/test-run/state.json | jq '.stages.developer.time_minutes'
cat pipeline/runs/test-run/state.json | jq '.stages.developer.retries'
```

## Troubleshooting

**Q: Why is `time_minutes` missing?**  
A: Ensure `begin()` is called before `finish()` - start_time must be set.

**Q: Why are retries always 0?**  
A: Retries only increment on subsequent attempts of the same stage.

**Q: Why are timestamps in the past?**  
A: This is expected during development - real runs will have current timestamps.

**Q: Can I override automatic tracking?**  
A: No - tracking is enforced to ensure consistency. All runs must have time/retry data.

---

**Last updated:** 2026-12-11  
**Module:** `pipeline/controls.py`  
**Report generator:** `pipeline/report_generator.py`
