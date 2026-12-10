# 🚀 Quick Reference: Orchestration Trigger

## Universal Trigger (All AI Platforms)

To start the feature development pipeline, use ANY of these phrases:

```
develop this feature: <what you want to build>
build this feature: <what you want to build>
implement this feature: <what you want to build>
create this feature: <what you want to build>
add this feature: <what you want to build>
```

### ✅ Examples (These Work)

```
✅ develop this feature: add user authentication
✅ Build this feature: integrate payment gateway
✅ IMPLEMENT THIS FEATURE: search functionality
✅ create this feature: export reports to PDF
✅ add this feature: email notifications
```

### ❌ Examples (These Don't Work)

```
❌ develop feature X               (missing "this")
❌ let's develop this              (missing "feature:")
❌ create a login feature          (wrong format)
❌ I want to add search            (not using trigger phrase)
```

## What Happens When You Use the Trigger

```
 You say: "develop this feature: add dashboard"
    ↓
 AI loads: pipeline/orchestration.md
    ↓
 AI becomes: Orchestrator (not code writer)
    ↓
 Pipeline starts: Preflight → BA → Design → Developer → Tester → Reviewer
    ↓
 You approve: 3 times (Spec, Design, Completion)
    ↓
 Result: Fully tested, reviewed, documented feature ✨
```

## Human Approval Points (You Control These)

| Gate | When | What You Approve |
|------|------|------------------|
| **1. Spec Approval** | After BA creates spec | Feature requirements, scope, acceptance criteria |
| **2. Design Approval** | After design stage | Implementation approach, affected files, risks |
| **3. Completion Decision** | After review | Ship/No-Ship, test results, memory writes |

## Works With

**Conversational AI:**
- ✅ Claude (Claude Code, Claude Chat, Claude API)
- ✅ GitHub Copilot (VS Code, CLI, Chat)
- ✅ CodeMie (all variants)
- ✅ Any LLM-based coding assistant

**Command-Line Interface (NEW!):**
- ✅ Bash/Zsh/Fish shells
- ✅ Windows Command Prompt
- ✅ PowerShell
- ✅ CI/CD pipelines
- ✅ Remote SSH sessions

💻 **CLI Usage:** See [`CLI_DOCUMENTATION.md`](CLI_DOCUMENTATION.md) for terminal orchestration.

## Stage Flow (Automatic After Trigger)

```
1️⃣  Preflight         → Checks environment, tools, memory
2️⃣  BA Agent          → Creates feature specification
3️⃣  Spec Approval     → 🚦 YOU DECIDE: approve or request changes
4️⃣  Design            → Creates implementation plan
5️⃣  Design Approval   → 🚦 YOU DECIDE: approve or request changes
6️⃣  Developer Agent   → Writes the code
7️⃣  Tester Agent      → Writes and runs tests
8️⃣  Reviewer Agent    → Independent code review
9️⃣  Completion        → 🚦 YOU DECIDE: Ship or No-Ship
🔟 Delivery           → Creates GitHub PR (if approved)
1️⃣1️⃣ Memory Write      → Saves decisions for future features
1️⃣2️⃣ Finalize          → Archives evidence in pipeline/runs/
```

## Commands You Might See

The AI will run these (you don't need to):

```bash
# Stage management
python -m pipeline.controls init
python -m pipeline.controls begin --stage ba
python -m pipeline.controls finish --stage ba
python -m pipeline.controls approve --stage spec-approval

# Memory integration
python -m memory_pipeline.pipeline_step retrieve
python -m memory_pipeline.pipeline_step remember

# Verification
python pipeline/verify.py --output-dir <dir>
```

## What Files Get Created

```
pipeline/features/feature-N-<name>.md           ← Feature spec
pipeline/planning/feature-N-<name>/             ← Design docs
pipeline/decisions/feature-N-decisions.md       ← Decisions made
pipeline/runs/feature-N-run-001/                ← Complete evidence
docs/reviews/feature-N-review.md                ← Review report
backend/src/.../                                ← Your code
frontend/src/.../                               ← Your code
```

## Tips

💡 **Be Specific**: "add login with email and password" is better than "add login"

💡 **One Feature at a Time**: Don't combine multiple features in one trigger

💡 **Trust the Process**: The AI won't skip to code - it follows the pipeline

💡 **Review Approvals**: Read the spec and design before approving

💡 **Check Tests**: The tester will show you all test results before completion

## If Something Goes Wrong

The pipeline has automatic recovery:

```bash
# AI will run this automatically
python -m pipeline.controls recover --state <state.json>
```

You'll see:
- Which stage failed
- Why it failed
- What needs to be fixed
- How many retry attempts remain (max 3 per stage)

## Need Help?

📖 **Full Documentation**:
- `.ai-instructions.md` - Complete trigger specification
- `pipeline/orchestration.md` - Full pipeline details
- `AGENTS.md` - Agent roles and responsibilities
- `AI_PLATFORM_INTEGRATION.md` - For AI developers

🎯 **Quick Links**:
- Example feature: `pipeline/features/feature-1-technician-availability.md`
- Rules: `pipeline/rules/*.md`
- Skills: `.claude/skills/*/SKILL.md`

---

**Version**: 1.0
**Last Updated**: 2025
**Compatible With**: All AI platforms (Claude, Copilot, CodeMie, etc.)

**Start Building**: Just say "develop this feature: <your idea>" to any AI assistant! 🚀
