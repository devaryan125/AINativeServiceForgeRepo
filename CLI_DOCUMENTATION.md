# ServiceForge CLI - Command Line Orchestration

Complete command-line interface for the ServiceForge orchestration pipeline.

> Current behavior: Forge initializes state and attempts preflight, but its
> current preflight call has no configuration and will fail. Forge does not
> invoke agents. Older examples describing automatic stages, `resume`, or
> `--non-interactive` are not supported by the current CLI.

## Overview

The **ServiceForge CLI** brings the universal orchestration trigger to your terminal. You can now trigger and manage feature development from:
- ✅ Bash/Zsh/Fish shells
- ✅ Windows Command Prompt
- ✅ PowerShell
- ✅ CI/CD pipelines
- ✅ Remote SSH sessions
- ✅ Automated scripts

## Installation

No installation needed! The CLI is part of the repository.

**Make wrapper scripts executable (Linux/Mac):**
```bash
chmod +x forge
chmod +x forge.ps1
```

## Quick Start

### Basic Usage

```bash
# Using Python module directly (works everywhere)
python -m pipeline.forge develop "add user authentication"

# Using wrapper scripts (more convenient)
./forge develop "add user authentication"           # Linux/Mac
forge.bat develop "add user authentication"         # Windows CMD
./forge.ps1 develop "add user authentication"       # PowerShell
```

### All Trigger Variants Work

```bash
# All of these are equivalent
python -m pipeline.forge develop "add search"
python -m pipeline.forge build "add search"
python -m pipeline.forge implement "add search"
python -m pipeline.forge create "add search"
python -m pipeline.forge add "add search"
```

## Commands

### Trigger Orchestration

Start a new feature development pipeline:

```bash
python -m pipeline.forge develop "<intent>"
python -m pipeline.forge build "<intent>"
python -m pipeline.forge implement "<intent>"
python -m pipeline.forge create "<intent>"
python -m pipeline.forge add "<intent>"
```

**Examples:**
```bash
python -m pipeline.forge develop "add PDF export functionality"
python -m pipeline.forge build "integrate Stripe payments"
python -m pipeline.forge implement "real-time notifications"
python -m pipeline.forge create "user dashboard"
python -m pipeline.forge add "help documentation"
```

### Check Status

View all orchestration runs:

```bash
python -m pipeline.forge status
```

**Output:**
```
[14:23:45] ℹ️  Orchestration Runs:
[14:23:45] ✅ feature-1-run-001: add user authentication...
[14:23:45]    Stage: done
[14:23:45] 🔄 feature-2-run-001: integrate payment gateway...
[14:23:45]    Stage: ba
```

### Resume Run (Coming Soon)

Resume an interrupted run:

```bash
python -m pipeline.forge resume feature-2-run-001
```

## Options

### Verbose Mode

Get detailed command output:

```bash
python -m pipeline.forge develop "add search" --verbose
# or
python -m pipeline.forge develop "add search" -v
```

### Non-Interactive Mode (CI/CD)

Auto-approve gates for automated pipelines:

```bash
python -m pipeline.forge develop "add search" --non-interactive
```

**⚠️ Warning:** Non-interactive mode auto-approves all gates and may skip stages that require manual intervention. Use only in CI/CD with proper safeguards.

## Orchestration Flow

When you trigger the CLI, here's what happens:

```
1️⃣  Trigger Detection
    ├─ Validates action (develop/build/etc.)
    ├─ Validates intent (non-empty)
    └─ Creates trigger phrase

2️⃣  Run Initialization
    ├─ Finds next feature number
    ├─ Creates run directory (pipeline/runs/feature-N-run-001/)
    ├─ Creates state.json
    └─ Reports run ID

3️⃣  Preflight Stage
    ├─ Checks pipeline.controls availability
    ├─ Checks memory_pipeline availability
    ├─ Creates preflight report
    └─ Marks stage complete

4️⃣  BA Stage (Interactive)
    ├─ Prompts for spec creation method:
    │   1. Use AI assistant (Claude, Copilot, etc.)
    │   2. Manually create spec file
    │   3. Skip and resume later
    ├─ Waits for spec file creation
    └─ Validates spec exists

5️⃣  Spec Approval Gate 🚦
    ├─ Shows spec artifacts
    ├─ Waits for explicit approval (yes/no/change)
    ├─ Records decision in state
    └─ Proceeds or stops based on decision

6️⃣  Design Stage (Interactive)
    ├─ Prompts for design creation method
    ├─ Waits for implementation plan
    └─ Validates design exists

7️⃣  Design Approval Gate 🚦
    ├─ Shows design artifacts
    ├─ Waits for explicit approval
    ├─ Records decision
    └─ Proceeds or stops

8️⃣  Developer Stage (Interactive)
    ├─ Prompts to use AI assistant for implementation
    ├─ Waits for confirmation
    └─ Records completion

9️⃣  Tester Stage (Interactive)
    ├─ Prompts to use AI assistant for testing
    ├─ Waits for confirmation
    └─ Records completion

🔟 Reviewer Stage (Interactive)
    ├─ Prompts to use AI assistant for review
    ├─ Waits for confirmation
    └─ Records completion

1️⃣1️⃣ Completion Gate 🚦
    ├─ Shows all artifacts and results
    ├─ Waits for Ship/No-Ship decision
    ├─ Records final approval
    └─ Proceeds to delivery or stops

1️⃣2️⃣ Finalization
    ├─ Updates state.json with completion
    ├─ Archives evidence
    ├─ Shows next steps (PR, memory write)
    └─ Exits with success
```

## Human Approval Gates

The CLI implements the same 3 approval gates as the conversational pipeline:

### Gate 1: Spec Approval

**When:** After BA creates feature specification

**Shows:**
- Spec file name
- Intent
- File location

**Prompts:**
```
Approve SPEC? (yes/no/change):
```

**Options:**
- `yes` or `y` → Proceed to design stage
- `no` or `n` → Stop (requires fixes)
- `change` or `c` → Stop (request changes)

### Gate 2: Design Approval

**When:** After design creates implementation plan

**Shows:**
- Design file name
- Associated spec
- File location

**Prompts:**
```
Approve DESIGN? (yes/no/change):
```

### Gate 3: Completion Decision

**When:** After reviewer completes independent review

**Shows:**
- Feature intent
- All artifacts (spec, design, implementation, tests, review)
- Completion status

**Prompts:**
```
Approve COMPLETION (Ship/No-Ship)? (yes/no/change):
```

**Options:**
- `yes` → Feature approved for shipping
- `no` → No-Ship decision (requires fixes)
- `change` → Request changes before shipping

## Integration with AI Assistants

The CLI is designed to work WITH your AI assistant, not replace it. Here's how:

### BA Stage Integration

```bash
$ python -m pipeline.forge develop "add user login"

[14:30:12] 📋 BA STAGE: Creating feature specification...
[14:30:12] ℹ️  Spec will be created at: feature-5-login.md

OPTIONS:
1. Use an AI assistant (Claude, Copilot, etc.) to generate the spec
2. Manually create the spec file
3. Skip for now and resume later

Enter choice (1/2/3): 1

[14:30:15] ℹ️  Please use your AI assistant to create the spec.
[14:30:15] ℹ️  Prompt: 'Act as BA agent and create spec for: add user login'
[14:30:15] ℹ️  Save output to: pipeline/features/feature-5-login.md

Press Enter when spec is created...
```

**You then:**
1. Open your AI assistant (Claude, Copilot, CodeMie, etc.)
2. Use the provided prompt
3. Save the output to the specified path
4. Press Enter in the CLI

**The CLI:**
- Validates the file exists
- Proceeds to approval gate
- Continues orchestration

### Developer Stage Integration

```bash
[14:35:20] 📋 DEVELOPER STAGE: Implementing feature...

Use your AI assistant to implement the feature.
Spec: pipeline/features/feature-5-login.md
Design: pipeline/planning/feature-5-login/implementation-plan.md

Prompt: 'Act as developer agent and implement the feature per spec and design'

Press Enter when implementation is complete...
```

**You then:**
1. Use your AI assistant with the provided prompt
2. Let it implement the feature
3. Confirm implementation is complete
4. Press Enter in the CLI

This pattern continues for Tester and Reviewer stages.

## CI/CD Integration

### Non-Interactive Mode

For automated pipelines, use `--non-interactive`:

```bash
python -m pipeline.forge develop "automated feature" --non-interactive
```

**Behavior:**
- ⚠️ Auto-approves all gates
- ⚠️ Logs warnings for manual stages
- ⚠️ May skip stages requiring human intervention
- ✅ Suitable for fully automated workflows

### Example CI/CD Workflow

**GitHub Actions:**
```yaml
name: Feature Development

on:
  workflow_dispatch:
    inputs:
      intent:
        description: 'Feature intent'
        required: true

jobs:
  develop:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Trigger orchestration
        run: |
          python -m pipeline.forge develop "${{ github.event.inputs.intent }}" --non-interactive --verbose
      
      - name: Upload evidence
        uses: actions/upload-artifact@v3
        with:
          name: orchestration-evidence
          path: pipeline/runs/
```

**GitLab CI:**
```yaml
develop_feature:
  script:
    - python -m pipeline.forge develop "$FEATURE_INTENT" --non-interactive --verbose
  artifacts:
    paths:
      - pipeline/runs/
  only:
    - manual
```

## Run State Management

Each orchestration run maintains state in `pipeline/runs/feature-N-run-001/state.json`:

### State Structure

```json
{
  "run_id": "feature-5-run-001",
  "feature_number": 5,
  "intent": "add user login",
  "created_at": "2025-01-15T14:30:12.123456",
  "current_stage": "ba",
  "stages": {
    "preflight": {
      "status": "complete"
    },
    "ba": {
      "status": "complete",
      "spec": "/path/to/spec.md"
    }
  },
  "approvals": {
    "spec": {
      "approved": true,
      "timestamp": "2025-01-15T14:32:45.789012"
    }
  },
  "run_dir": "/path/to/pipeline/runs/feature-5-run-001"
}
```

### State Transitions

```
init → preflight → ba → spec_approval → design → design_approval 
     → developer → tester → reviewer → completion → done
```

## Evidence Preservation

The CLI preserves all evidence in the run directory:

```
pipeline/runs/feature-N-run-001/
├── state.json                          # Current state
├── handoffs/
│   ├── preflight-001/
│   │   └── report.json                # Preflight check results
│   ├── ba-attempt-01/
│   │   └── spec-ref.txt               # Spec file reference
│   ├── design-attempt-01/
│   │   └── design-ref.txt             # Design file reference
│   ├── developer-attempt-01/
│   │   └── completion-ref.txt         # Completion confirmation
│   ├── tester-attempt-01/
│   │   └── completion-ref.txt         # Test confirmation
│   └── reviewer-attempt-01/
│       └── completion-ref.txt         # Review confirmation
└── approvals/
    ├── spec-approval.json              # Spec approval decision
    ├── design-approval.json            # Design approval decision
    └── completion-approval.json        # Ship/No-Ship decision
```

## Error Handling

### Invalid Trigger

```bash
$ python -m pipeline.forge invalid "test"

[14:40:12] ❌ Invalid trigger: Invalid action: invalid
```

**Valid actions:** develop, build, implement, create, add

### Empty Intent

```bash
$ python -m pipeline.forge develop ""

[14:40:15] ❌ Invalid trigger: Intent cannot be empty
```

### Missing Spec File

```bash
[14:40:20] 📋 BA STAGE: Creating feature specification...
# ... spec creation prompts ...
Press Enter when spec is created... [ENTER]

[14:40:45] ❌ Spec file not found
```

**Solution:** Ensure the spec file is created at the exact path shown.

### Approval Rejection

```bash
[14:41:00] 🚦 SPEC APPROVAL REQUIRED

Spec File: feature-5-login.md
Intent: add user login
...

Approve SPEC? (yes/no/change): no

[14:41:05] ❌ Spec rejected
[14:41:05] ❌ Spec not approved - fix and resume
```

**Solution:** Fix the spec and resume the run (resume command coming soon).

## Examples

### Example 1: Simple Feature

```bash
$ python -m pipeline.forge develop "add help button"

[14:45:00] ✅ Trigger detected: 'develop this feature: add help button'
[14:45:00] ℹ️  Action: develop
[14:45:00] ℹ️  Intent: add help button

[14:45:00] 📋 Loading orchestration pipeline...
[14:45:00] ℹ️  Acting as ORCHESTRATOR (not code writer)

[14:45:00] 📋 Initializing orchestration run...
[14:45:00] ✅ Run initialized: feature-6-run-001

[14:45:01] 📋 Running preflight checks...
[14:45:02] ✅ Preflight complete

[14:45:02] 📋 BA STAGE: Creating feature specification...
# ... continue with BA, approval, design, etc. ...
```

### Example 2: Backend API Feature

```bash
$ python -m pipeline.forge build "add GET /api/users endpoint"

# Full orchestration with spec, design, implementation, tests, review
```

### Example 3: Frontend Feature

```bash
$ python -m pipeline.forge implement "user profile page with avatar"

# Full orchestration for frontend feature
```

### Example 4: Full-Stack Feature

```bash
$ python -m pipeline.forge create "search functionality with backend API and frontend UI"

# Complete orchestration across backend and frontend
```

### Example 5: Check Status

```bash
$ python -m pipeline.forge status

[14:50:00] ℹ️  Orchestration Runs:
[14:50:00] ✅ feature-1-run-001: add help button...
[14:50:00]    Stage: done
[14:50:00] ✅ feature-2-run-001: add GET /api/users endpoint...
[14:50:00]    Stage: done
[14:50:00] 🔄 feature-3-run-001: user profile page with avatar...
[14:50:00]    Stage: design
[14:50:00] 🔄 feature-4-run-001: search functionality with backend...
[14:50:00]    Stage: ba
```

## Comparison: CLI vs Conversational

| Aspect | CLI (`forge`) | Conversational (Claude, Copilot, etc.) |
|--------|---------------|----------------------------------------|
| **Trigger** | `python -m pipeline.forge develop "..."` | `develop this feature: ...` |
| **Environment** | Terminal/Command line | IDE/Chat interface |
| **Orchestrator** | Python script | AI assistant |
| **BA Stage** | Manual or AI-assisted | AI agent (automatic) |
| **Developer Stage** | AI-assisted (prompted) | AI agent (automatic) |
| **Approvals** | Interactive prompts | Conversational approval |
| **State Management** | Explicit state.json | Implicit in conversation |
| **CI/CD** | ✅ Supported (--non-interactive) | ❌ Not suitable |
| **Remote SSH** | ✅ Works great | ⚠️ Depends on tool |
| **Scripting** | ✅ Fully scriptable | ❌ Not scriptable |
| **Evidence** | Automatic preservation | Manual collection |

## Best Practices

### 1. Use Descriptive Intents

✅ **Good:**
```bash
python -m pipeline.forge develop "add user authentication with email and password"
```

❌ **Bad:**
```bash
python -m pipeline.forge develop "add auth"
```

### 2. Review Before Approving

Always review the spec and design artifacts before approving at gates.

### 3. Use Verbose Mode for Debugging

```bash
python -m pipeline.forge develop "..." --verbose
```

### 4. Preserve Run Evidence

Don't delete `pipeline/runs/` directories - they contain valuable evidence.

### 5. Use AI Assistants for Agent Stages

The CLI works best when you use AI assistants (Claude, Copilot, etc.) for BA, Developer, Tester, and Reviewer stages.

### 6. Check Status Regularly

```bash
python -m pipeline.forge status
```

### 7. Non-Interactive Mode Only for Automation

Only use `--non-interactive` in CI/CD pipelines with proper safeguards.

## Troubleshooting

### "Module not found: pipeline.controls"

**Problem:** Python can't find the pipeline modules.

**Solution:**
```bash
# Ensure you're in the project root
cd /path/to/AINativeServiceForgeRepo

# Run with explicit module path
python -m pipeline.forge develop "..."
```

### "Spec file not found"

**Problem:** Spec wasn't created at expected location.

**Solution:**
- Check the exact path shown by CLI
- Ensure your AI assistant saved to correct location
- Verify file exists: `ls pipeline/features/feature-N-*.md`

### "Preflight failed"

**Problem:** Required modules not available.

**Solution:**
```bash
# Check pipeline.controls
python -m pipeline.controls wiring

# Check memory_pipeline
python -m memory_pipeline.pipeline_step --help
```

### Approval Loop

**Problem:** CLI keeps asking for approval.

**Solution:**
- Type exact response: `yes`, `no`, or `change`
- Check for typos (case-insensitive but must match)

## Limitations

### Current Limitations

1. **Resume not yet implemented** - If a run is interrupted, you can't resume it yet
2. **No automatic agent invocation** - CLI prompts you to use AI assistants manually
3. **No rollback** - Can't undo approvals within a run
4. **Single run at a time** - No parallel feature development tracking
5. **No progress persistence** - If terminal closes, state is in state.json but no auto-resume

### Future Enhancements

Planned improvements:
- [ ] `resume` command to continue interrupted runs
- [ ] `rollback` command to undo stages
- [ ] `list` command with filtering
- [ ] `cancel` command to abort runs
- [ ] `export` command to generate reports
- [ ] Progress bars for long-running stages
- [ ] Automatic agent invocation (if supported by platform)
- [ ] Parallel run tracking
- [ ] State persistence and recovery

## See Also

- **Universal Trigger Specification:** `.ai-instructions.md`
- **Orchestration Pipeline:** `pipeline/orchestration.md`
- **Integration Guide:** `AI_PLATFORM_INTEGRATION.md`
- **Quick Reference:** `QUICK_REFERENCE.md`
- **Testing Guide:** `TESTING_GUIDE.md`

---

**CLI Version:** 1.0  
**Last Updated:** 2025  
**Compatible With:** All terminals (Bash, Zsh, PowerShell, CMD)  
**Status:** ✅ Ready for use
