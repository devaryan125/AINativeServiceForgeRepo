# The "develop this feature" pipeline

This is the single, tool-agnostic description of how any feature in this repo gets built. It exists so the same workflow can be followed whether you're driving it from Claude Code, GitHub Copilot, Codex, or reading it yourself. Every tool-specific file in this repo (`CLAUDE.md`, `.github/copilot-instructions.md`, `AGENTS.md`) points here.

## The trigger

**UNIVERSAL ACROSS ALL AI PLATFORMS** (Claude, Copilot, CodeMie, etc.)

Anyone — human or agent — can kick this off with a single instruction:

> **"develop this feature: `<intent>`"**

**Alternative trigger phrases** (all equivalent):
- `build this feature: <intent>`
- `implement this feature: <intent>`
- `create this feature: <intent>`
- `add this feature: <intent>`

**Pattern Recognition** (for AI systems):
```regex
^(develop|build|implement|create|add)\s+this\s+feature:\s*(.+)$
```

That one line is the only input. Everything else below is how it gets turned into a shipped feature.

**For AI Agents**: If you detect this trigger phrase, you MUST:
1. Load `pipeline/orchestration.md` (this file) immediately
2. Act as the interactive orchestrator (see below)
3. Follow ALL stages and gates - never skip directly to code
4. See `.ai-instructions.md` for platform-agnostic trigger specification

## Who coordinates

The **orchestrator** is the coordinator: it runs the stages below in order, checks that each stage produced its handoff file, and stops at human gates and retry limits. It never writes specs, code, tests or reviews itself.

Agents never call each other. Each stage reads the previous stage's file and writes its own.

## Pipeline at a glance

| # | Stage | Input | Output | Check | On Failure | Next |
|---|---|---|---|---|---|---|
| 0 | **Preflight** | intent | Environment & tool checks | All tools available | STOP | BA |
| 1 | **BA** | intent | `pipeline/features/feature-N-<slug>.md` | Template, testable DoD | Retry ≤2, then human | **Human approves spec** |
| 2 | **Design** | Approved spec | `pipeline/planning/feature-N-<slug>/implementation-plan.md` | Every choice traced | Stop, ask human | **Human approves design** |
| 3 | **Developer** | Approved spec + design | Code + artifact list + decision log | Compiles, files in scope | Retry ≤2, then human | Tester |
| 4 | **Tester** | Code | Tests + per-DoD pass/fail report | Every DoD has passing test | Back to Developer | Reviewer |
| 5 | **Reviewer** | Spec, diff, QA evidence | `docs/reviews/feature-N-review.md` | All items resolved | Fail = No-Ship, back to Developer | Memory write |
| 6 | **Memory write** | Approved decision | Memory receipt | Provenance verified | Discarded/needs review halts | Delivery |
| 7 | **Delivery** | Branch | PR + CI run | CI green | Human decides | Human merge |

**Human gates:** Spec approval, design approval, completion decision (Ship/No-Ship), and merge.

**Stop rules:** At most 2 retries per stage; a failure goes back one stage only; the spec never changes to make code pass; nothing is skipped.

**Token limits per stage:**

| Stage | Input Budget | Output Budget | Rationale |
|---|---|---|---|
| **Preflight** | 5K tokens | 2K tokens | Environment checks, tool validation |
| **BA** | 80K tokens | 15K tokens | Read up to 20 existing specs/decisions, write new spec |
| **Design** | 60K tokens | 12K tokens | Read spec, write implementation plan with ADR |
| **Developer** | 200K tokens | 30K tokens | Read spec+design+rules+codebase context, write code |
| **Tester** | 100K tokens | 20K tokens | Read spec+all code changes, write comprehensive tests |
| **Reviewer** | 150K tokens | 15K tokens | Read spec+full diff+test evidence, write review |
| **Memory write** | 10K tokens | 2K tokens | Write approved decisions only |
| **Delivery** | 5K tokens | 1K tokens | Create PR, trigger CI |

**Total pipeline budget:** ~610K input tokens, ~97K output tokens per feature

**If a stage exceeds its budget:**
1. Stop immediately and report what was consumed
2. Ask human: continue with expanded budget, or redesign approach
3. Do NOT silently truncate or continue without approval

## Stages

### 0 — Preflight (checks before starting)

**What it does:** 

**1. Configuration Checks:**
- Required directories exist: `pipeline/features/`, `pipeline/decisions/`, `pipeline/planning/`, `pipeline/rules/`
- Base templates exist: `pipeline/features/feature-1-technician-availability.md` (spec template)
- Review checklist exists: `.github/instructions/review-checklist.instructions.md`

**2. Environment & Tools:**
- Git, Java 17+, Maven 3.8+, Node 16+, Python 3.8+ installed and in PATH
- Repository state: HEAD, branch name, worktree clean/dirty, index status
- No uncommitted changes in critical paths (unless explicitly allowed)

**3. Wiring Validation:**
- **Agents exist and are callable:**
  - GitHub Copilot: `.github/agents/*.agent.md` files present
  - Claude Code: `.claude/agents/*.md` files present
  - Minimum set: ba-agent, developer-agent, tester-agent, review-agent
- **Skills exist:** `.claude/skills/*/SKILL.md` (spec-generation, build-code, migration-safety)
- **Rules exist:** `pipeline/rules/*.md` (all rule files readable)

**4. Guardrails & Hooks:**
- Secrets hook exists: `.github/hooks/secrets-scan.mjs`
- Hook config exists: `.github/hooks/secrets-scan.json` (Copilot) or `.claude/settings.json` (Claude)
- Hook is registered in agent/tool configuration
- Hook canaries pass: `node --test .github/hooks/secrets-scan.test.mjs` (exit 0)
- Pattern file exists: `.github/hooks/secrets-scan.json` with credential patterns

**5. Memory Pipeline:**
- Memory store exists: `memory_pipeline/memory_store.json`
- Memory store is valid JSON
- Memory pipeline module works: `python -m memory_pipeline.pipeline_step --help` (exit 0)
- Required memory commands available: `retrieve`, `remember`

**6. MCP (Model Context Protocol):**
- MCP server config exists (if MCP features are in scope)
- MCP tools are registered: stock-tool, availability-tool
- For live-data features: MCP server reachable via health check
- Fixture mode available: MCP can run with mock data for testing

**7. CI/CD Validation:**
- GitHub Actions workflow exists: `.github/workflows/feature2-validation.yml`
- Workflow includes: backend tests, frontend tests, MCP tests, secrets scan, memory tests

**8. Test Infrastructure:**
- Backend test framework: JUnit configured in `pom.xml`
- Frontend test framework: Jasmine + Karma configured in `package.json`
- Test commands work: `mvn test` (backend), `npm test` (frontend)

**9. Git & GitHub Integration (for PR creation in Stage 7):**
- Git remote exists: `git remote get-url origin` returns valid GitHub URL
- Git remote reachable: `git ls-remote origin HEAD` succeeds (exit 0)
- Git authentication working: Can access remote repository
- GitHub CLI installed: `gh --version` succeeds
- GitHub CLI authenticated: `gh auth status` shows logged in to github.com
- PR creation skill exists: `.github/skills/create-pr/SKILL.md` is readable

**10. GitHub Actions Workflow (for CI validation after PR):**
- Workflow exists: `.github/workflows/verification.yml`
- Workflow has `pull_request` trigger configured
- Workflow includes required validation jobs (verify step with pipeline checks)

**Output:** 
- Preflight report saved to handoff directory
- Contains: all checks passed/failed (10 categories), environment snapshot, tool versions
- Report format: JSON for machine parsing, human-readable summary
- Checks: Config, Environment, Wiring, Guardrails, Memory, MCP, CI/CD, Test Infrastructure, Git/GitHub Integration, GitHub Actions

**Token budget:** 5K input / 2K output

**On failure:** 
- STOP immediately - do not proceed to BA stage
- Report exactly what failed and how to fix it
- Common fixes:
  - GitHub CLI not installed: Install from https://cli.github.com/
  - GitHub CLI not authenticated: Run `gh auth login`
  - Git remote not reachable: Check network connection and git credentials
- Do not attempt to auto-fix critical infrastructure
- Human must resolve before retrying

### 1 — BA (turns intent into a spec)

**Role definitions:** 
- GitHub Copilot: `.github/agents/ba-agent.agent.md`
- Claude Code: `.claude/agents/ba-agent.md`

**Skill it loads:** `.claude/skills/spec-generation-skill/SKILL.md`

**What it does:**
- Takes raw intent from trigger phrase
- Examines all existing specs under `pipeline/features/`
- Examines all decisions under `pipeline/decisions/`
- Creates new spec file: `pipeline/features/feature-N-<slug>.md`
- Follows same template as `pipeline/features/feature-1-technician-availability.md`
- Includes testable Definition of Done
- Lists dependencies on prior features

**Output:** One committed spec file

**Token budget:** 80K input / 15K output  
**On budget exceeded:** Stop, report tokens used, ask human to continue or redesign

**Checkpoint:** → Human approves the spec

### 2 — Design (turns approved spec into implementation plan)

**Role definitions:**
- GitHub Copilot: `.github/agents/design-agent.agent.md`
- Claude Code: `.claude/agents/design-agent.md`

**Skills it loads:**
- `.claude/skills/design-planning-skill/SKILL.md`
- `.claude/skills/build-code-skill/SKILL.md`
- `.claude/skills/migration-safety-skill/SKILL.md` (if data model changes)

**What it does:**
- Writes `pipeline/planning/feature-N-<slug>/implementation-plan.md`
- Creates ADR (Architecture Decision Record)
- Creates 4-6 task plan in build order
- Lists affected paths
- Documents API/data changes
- Identifies tradeoffs and risks
- Lists open decisions

**Output:** Design document with implementation plan

**Token budget:** 60K input / 12K output  
**On budget exceeded:** Stop, report tokens used, ask human to continue or redesign

**Checkpoint:** → Human approves the design

### 3 — Developer (turns spec into code)

**Role definitions:**
- GitHub Copilot: `.github/agents/developer-agent.agent.md`
- Claude Code: `.claude/agents/developer-agent.md`

**Inputs:**
- Approved spec from stage 1
- Approved design from stage 2

**Skills it loads:**
- `.claude/skills/build-code-skill/SKILL.md` (stack conventions)
- `.claude/skills/migration-safety-skill/SKILL.md` (if touching data model)

**Rules it must follow:** Every rule under `pipeline/rules/*.md`

**What it does:**
- Implements the spec exactly as written
- Works in backend and/or frontend as spec requires
- Does NOT expand scope beyond the spec
- Commits working code

**Output:** Working code, committed

**Token budget:** 200K input / 30K output  
**Time limit:** 60 minutes  
**On budget exceeded:** Stop, report tokens used, ask human to continue or split into smaller changes  
**On timeout:** Stop, report build status and tokens used, ask human to investigate (likely stuck build/compilation)

### 4 — Tester / QA (checks code against spec)

**Role definitions:**
- GitHub Copilot: `.github/agents/tester-agent.agent.md`
- Claude Code: `.claude/agents/tester-agent.md`

**What it does:**
- Writes tests against Definition of Done from spec
- Tests what code SHOULD do (per spec), not what it happens to do
- Runs all tests
- Maps each DoD item to passing test

**Output:** Test results mapped to each Definition-of-Done item

**Token budget:** 100K input / 20K output  
**Time limit:** 45 minutes  
**On budget exceeded:** Stop, report tokens used, ask human to continue or simplify tests  
**On timeout:** Stop, report test progress, suggest optimizing slow tests or splitting test suite

**On failure:** Loop back to Developer (stage 3) - the spec does NOT change

### 5 — Independent Review (after QA, before PR)

**Role definitions:**
- GitHub Copilot: `.claude/agents/review-agent.md`
- Claude Code: `.claude/agents/review-agent.md`

**Important:** Orchestrator explicitly selects read-only `review-agent`. Do not rely on auto-delegation.

**What it does:**
- Reads `.github/instructions/review-checklist.instructions.md`
- Reviews spec, diff, QA evidence
- Returns read-only report
- Has NO write/execute/push permission

**Output:** `docs/reviews/feature-N-review.md` (saved by orchestrator)

**Verdict options:**
- **Ship** → Proceed to memory write
- **No-Ship** → Back to Developer, then rerun QA and review

**Token budget:** 150K input / 15K output  
**On budget exceeded:** Stop, report tokens used, ask human to continue or reduce review scope

**On any Fail or unresolved Needs Human Decision:** No-Ship verdict

### 6 — Memory Write (after approved review)

**Who:** Orchestrator only, for decisions a human has approved

**What it does:**
- Record decision in `pipeline/decisions/feature-N-decisions.md` first
- Store decision with provenance using:
  ```bash
  python -m memory_pipeline.pipeline_step remember \
    --topic <topic> \
    --text "<decision>" \
    --source-path pipeline/decisions/feature-N-decisions.md \
    --approval-ref "<who/where approved>"
  ```

**Filter:** Raw stdout, secrets, live business state and unverified claims are discarded

**Output:** Updated `memory_pipeline/memory_store.json` committed with decision log

**Token budget:** 10K input / 2K output  
**On budget exceeded:** Stop, report tokens used - memory writes should never be large

### 6.5 — Finalization (MANDATORY)

**CRITICAL:** 
- Do NOT manually edit `state.json` to mark run complete
- Do NOT manually create `PIPELINE-REPORT.md`
- Use `controls.py finalize()` for validation and auto-generation

**What happens:**
```python
from pipeline import controls

# After all stages complete, before declaring "shipped"
result = controls.finalize(
    run_dir="pipeline/runs/feature-N-run-001",
    generate_report=True,  # AUTO-GENERATES PIPELINE-REPORT.md using report_generator.py
    validate_memory=True,  # Checks memory_store.json updated
    validate_tests=True,   # Checks test evidence exists
    validate_review=True   # Checks review report exists
)

if not result.success:
    print(f"❌ Finalization failed: {result.errors}")
    exit(1)
```

**What finalize() does:**
1. Validates all deliverables exist
2. **AUTO-GENERATES PIPELINE-REPORT.md** using `pipeline/report_generator.py`
3. Updates `state.json` with status="complete"
4. Returns manifest of validated artifacts

**What finalize() validates:**
1. **Memory artifacts:** approved-write.json, ba-retrieval.json, developer-retrieval.json, memory_store.json updated
2. **Test artifacts:** backend/frontend test logs, traceability.md
3. **Review artifacts:** review report with verdict
4. **Report generated:** PIPELINE-REPORT.md with generator signature and Retries column

**Output:** 
- Generates `PIPELINE-REPORT.md` with generator signature (for validation)
- Report includes Retries column in summary table
- Updates `state.json` with status="complete"
- Returns manifest of validated artifacts

**Enforcement:** 
- Pre-commit hook validates report has generator signature
- Pre-commit hook validates report has Retries column
- Stage contracts validate report format
- Cannot commit manually-created reports

### 7 — PR and Merge (delivery)

**When:** Only after Ship verdict (or with No-Ship report for training demo)

**What happens:**
- PR is opened
- GitHub Actions runs: `.github/workflows/feature2-validation.yml`
- Reruns backend, frontend, MCP, hook, memory and pipeline-wiring checks
- Human approves merge

**Output:** Merged feature

**Token budget:** 5K input / 1K output  
**Time limit:** 15 minutes  
**On budget exceeded:** Stop, report tokens used - delivery should be lightweight  
**On timeout:** Retry PR creation once; if still fails, report network/GitHub API issues to human

## Human Checkpoints

A human approves:
1. **Spec** (stage 1) — before any code is written
2. **Design** (stage 2) — before implementation starts
3. **Completion decision** (after stage 5) — Ship or No-Ship
4. **Merge** (stage 7) — final deployment approval

Both spec and design are cheap to correct; code is not. Automated work can continue through QA and review unless safe recovery or the review gate stops it.

## Guardrails Active Throughout

**Secrets Hook:**
- `.github/hooks/secrets-scan.mjs` runs before every file-write
- Denies writes containing credential patterns
- Loaded from `.github/hooks/secrets-scan.json` (Copilot) or `.claude/settings.json` (Claude)

**Tool Scoping:**
- Each agent's frontmatter lists only tools its stage needs
- Reviewer is read-only
- MCP write tool requires explicit human approval

**Limits:**
- Max 2 retries per stage
- Stage contracts enforced

**Rules and Skills:** Loaded from `pipeline/rules/*.md` and `.claude/skills/*/SKILL.md`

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
- [ ] **PIPELINE-REPORT.md** generated via `generate_pipeline_report()` from report_generator.py
      - ❌ Do NOT manually create PIPELINE-REPORT.md
      - ✅ MUST have generator signature
      - ✅ MUST include Retries column in summary table
      - ✅ Auto-generated by controls.finalize(generate_report=True)
- [ ] **state.json** marked "complete" via controls.finalize(), NOT manually edited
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

## Stage Time Limits

Stages with external processes (builds, tests, network) have time limits to prevent hangs. Other stages rely on token budgets as implicit time limits.

| Stage | Max Time | Why | On Timeout |
|-------|----------|-----|------------|
| **Developer** | 60 min | External builds (Maven/npm) can hang or be very slow | Stop, report build status and work completed, ask human |
| **Tester** | 45 min | Test suites can be slow or hang | Stop, report test progress, suggest optimization |
| **Delivery** | 15 min | Network/GitHub API can be slow or down | Retry once, then report to human |

**Timeout monitoring:**

At the start of timed stages, the orchestrator MUST:
1. Record start time
2. Display time limit
3. Warn if approaching 80% of time limit

At timeout:
1. Stop external process immediately (kill build/test command)
2. Report actual time spent and work completed
3. Report tokens used at timeout
4. Ask human to:
   - Investigate why process is slow/stuck
   - Continue with extended time, or
   - Split work into smaller parts

**Example timeout output:**
```
[Stage 3: Developer]
Time limit: 60 minutes
─────────────────────────────────────
⏱️  Warning: 80% of time limit reached (48 min)

❌ TIMEOUT: Stage exceeded 60 minute limit
   Actual: 62 minutes
   Build command: mvn clean install (stuck on dependency download)
   Tokens used: 142K input / 18K output (71% of budget)
   Work completed: 3 of 6 files implemented

Options:
1. Investigate build issue (dependency timeout?)
2. Continue with extended time (+30 min)
3. Split remaining work into separate feature

Waiting for human decision...
```

## Token Tracking and Monitoring

**At the start of each stage, the orchestrator MUST:**
1. Record starting token count
2. Display budget for this stage
3. Warn if approaching 80% of budget

**At the end of each stage, the orchestrator MUST:**
1. Report actual tokens used (input + output)
2. Report % of budget consumed
3. Record cumulative pipeline total
4. If exceeded: STOP and ask human for approval before continuing

**Example output:**
```
[Stage 3: Developer]
Budget: 100K input / 20K output
Actual: 87K input (87%) / 18K output (90%)
Status: Within budget ✓
Pipeline total so far: 177K input / 36K output
```

**Cumulative tracking:**
- Keep running total across all stages
- Report at each human gate (spec, design, completion)
- If total exceeds 1M tokens: Stop and require human review
- Typical feature should stay within 610K input / 97K output

**Budget overrun response:**
```
[Stage 3: Developer]
Budget: 100K input / 20K output
Actual: 142K input (142%) / 23K output (115%)
Status: BUDGET EXCEEDED ❌

Options:
1. Continue with expanded budget (approve overrun)
2. Redesign approach (simplify implementation)
3. Split feature into smaller parts

Waiting for human decision...
```

## Safe Recovery

If any step produces something that doesn't match its input, **stop and surface it to a human** rather than proceeding on a guess. This pipeline has **no silent fallback.**

| Failure | Example | Response |
|---|---|---|
| **Output does not meet contract** | Spec with no testable DoD; review missing checklist item | Retry same stage with exact problem stated (max 2 retries), then ask human |
| **Tests or review fail** | DoD item has no passing test; No-Ship verdict | Back to Developer only; spec doesn't change; QA and review rerun |
| **Tool or service unavailable** | MCP server cannot reach backend | Stop and report; do not invent missing data |
| **Limit reached** | Retries, time or tokens exhausted | Stop and report what was spent |
| **Timeout reached** | Build/test/PR creation exceeds time limit | Stop external process, report progress, ask human |
| **Guardrail hit** | Secrets-hook denial; write outside scope | Stop; human decides |

## Running This in Each Tool

### GitHub Copilot (VS Code)
- Select **Copilot** as session target in trusted workspace
- Select `orchestrator` or pick each custom agent from **Agent** dropdown:
  - `ba-agent` → `design-agent` → `developer-agent` → `tester-agent` → `review-agent`

### Claude Code
- Role files under `.claude/agents/` are real Claude Code subagents
- Say "develop this feature: `<intent>`" to `orchestrator` subagent
- It routes through: `ba-agent` → `design-agent` → `developer-agent` → `tester-agent` → `review-agent`
- Secrets hook registered in `.claude/settings.json`

### Codex / Any CLI Agent Reading `AGENTS.md`
- `AGENTS.md` points here
- Read role files as plain markdown (YAML header is harmless to ignore)
- Follow same stages in order

### Anyone Without an Agent Tool
- Role files are readable specs
- Do the stages yourself, in order

## Native Role Locations

| Role | GitHub Copilot | Claude Code |
|---|---|---|
| **Orchestrator** | `.github/agents/orchestrator.agent.md` | `.claude/agents/orchestrator.md` |
| **BA** | `.github/agents/ba-agent.agent.md` | `.claude/agents/ba-agent.md` |
| **Design** | `.github/agents/design-agent.agent.md` | `.claude/agents/design-agent.md` |
| **Developer** | `.github/agents/developer-agent.agent.md` | `.claude/agents/developer-agent.md` |
| **Tester** | `.github/agents/tester-agent.agent.md` | `.claude/agents/tester-agent.md` |
| **Reviewer** | `.claude/agents/review-agent.md` | `.claude/agents/review-agent.md` |

---

## Evidence and Run Structure

Each orchestration run creates a complete evidence archive under `pipeline/runs/`.

**Run directory naming:** `feature-N-run-001`, `feature-N-run-002`, etc.

Evidence is captured in a structured directory that provides complete audit trail and traceability.

### Directory Structure

```
pipeline/runs/feature-N-run-001/
├── state.json                     # Run state, checkpoints, all attempt history
├── human-decisions.md             # All human approvals with references
├── handoffs/                      # Stage handoff reports
│   └── preflight-001/
│       ├── report.json            # Environment checks, tool validation, gate checks, context, hashes
│       └── ba-memory.json         # BA bounded retrieval receipt
├── memory/                        # Memory pipeline evidence
│   ├── ba-retrieval.json          # BA stage memory retrieval
│   ├── developer-retrieval.json   # Developer stage memory retrieval
│   ├── plan.json                  # Exact writes/no-write reason approved at completion
│   └── approved-write.json        # Memory write receipts (only when approved writes occurred)
├── verification/                  # Test suite evidence
│   ├── summary.json               # All suites: status, snapshot hashes, test cases count
│   ├── backend.txt                # Maven test output
│   ├── frontend.txt               # Karma/Jasmine output
│   ├── mcp.txt                    # MCP server tests
│   ├── memory.txt                 # Memory pipeline tests
│   ├── hook.txt                   # Secrets hook canary tests
│   ├── controls.txt               # Pipeline controls tests
│   └── backend-junit/             # JUnit XML reports (raw test results)
├── traceability.json              # AC/DoD → test case mapping with evidence
├── review.md                      # Independent review report (copy from docs/reviews/)
├── manifest.json                  # Run metadata: hashes, source paths, tested revision/snapshot identity, memory outcome, publication time, completion-approval reference
└── PIPELINE-REPORT.md             # Human-readable summary: token usage per stage, time spent, approvals, deliverables, issues
```

**Important implementation notes:**

- Live state and evidence stay **outside the repository** during the run
- Use unique attempt-specific handoff, receipt and verification paths so retries do not overwrite earlier evidence
- The finalizer retains handoffs, copies the latest passing verification/map/review into the standard paths, and preserves original file bytes
- The manifest records hashes, source paths, tested revision/snapshot identity, memory outcome, publication time and the reused completion-approval reference
- New controlled runs record the approved GitHub delivery attempt in live `state.json` before memory writes and finalization
- Blocked/in-progress runs retain their external state and reports for recovery and are not published as completed archives

### Stage Output Locations

| Stage | Evidence Type | Primary Location | Archive Location (in run dir) |
|-------|--------------|------------------|-------------------------------|
| **0. Preflight** | Environment report | External during run | `handoffs/preflight-001/report.json` |
| **1. BA** | Spec + memory receipt | `pipeline/features/feature-N-<slug>.md` | Spec committed; memory receipt in `handoffs/preflight-001/ba-memory.json` |
| **2. Design** | Implementation plan + ADR | `pipeline/planning/feature-N-<slug>/implementation-plan.md` | Committed (no copy in run dir) |
| **3. Developer** | Code + memory receipt | Code committed to repo | Memory retrieval in `memory/developer-retrieval.json` |
| **4. Tester** | Tests + verification results + traceability | Tests committed to repo | `verification/` dir + `traceability.json` |
| **5. Reviewer** | Independent review report | `docs/reviews/feature-N-review.md` | Copied to `review.md` |
| **6. Memory** | Write receipts + decision log | `pipeline/decisions/feature-N-decisions.md` + `memory_pipeline/memory_store.json` | `memory/approved-write.json` (receipts) |
| **7. Delivery** | PR link + CI results | GitHub PR + Actions | Recorded in `state.json` deliveries array |

### Evidence Validation

All evidence is cryptographically verified:

- **File hashes:** Recorded in `manifest.json` for integrity verification
- **Snapshot integrity:** Checked in `verification/summary.json` (unchanged tested snapshots required)
- **Memory receipts:** Include source file hashes and provenance
- **State changes:** Tracked with predecessor IDs in `state.json`
- **Traceability:** Each AC/DoD item mapped to specific test case with passing evidence

### Accessing Evidence

**Using pipeline.controls module:**

```bash
# Initialize a new run
python -m pipeline.controls init \
  --spec pipeline/features/feature-N-<slug>.md \
  --design pipeline/planning/feature-N-<slug>/implementation-plan.md \
  --preflight-config <current-host-config.json> \
  --state <external-state.json>

# Begin a stage
python -m pipeline.controls begin --state <external-state.json> --stage <stage-name>

# Finish a stage
python -m pipeline.controls finish --state <external-state.json> --stage <stage-name>

# Approve at a gate
python -m pipeline.controls approve --state <external-state.json> --stage <gate-name> --decision-ref <reference>

# Check run readiness and evidence
python -m pipeline.controls recover --state <state.json>

# Validate traceability
python -m pipeline.controls trace \
  --spec pipeline/features/feature-N-<slug>.md \
  --mapping traceability.json \
  --evidence <verification-dir>

# Finalize run (archives evidence)
# See `python -m pipeline.controls finalize --help` for required evidence.
```

**Using CLI orchestrator:**

```bash
# Initialize and attempt preflight; Forge currently lacks a preflight config
python -m pipeline.forge "develop this feature: <intent>"

# Check status of all runs
python -m pipeline.forge status

# Inspect a blocked or interrupted run
python -m pipeline.controls recover --state <external-state.json>
```

The preflight config must contain real, current host inventory and native hook
evidence; do not fabricate these to pass the gate. If blocked, retain the
external state, remediate the reported failures, refresh host evidence, and
rerun `pipeline.controls preflight` with that state. Neither Forge nor controls
launches agents; a supported interactive host coordinates stages and approvals.
For live MCP, add `--require-live-mcp` at initialization.
The config specifies `intent`, `repository`, `environment`, `feature`,
`sources`, memory retrieval settings, integration applicability and the
current host's observed agents, tools, evidence and hook-event path. The
preflight implementation validates these fields; the fixture in
`pipeline/test_preflight.py` illustrates their shape, not real host evidence.

### Pipeline Report

**Location:** `pipeline/runs/feature-N-run-001/PIPELINE-REPORT.md`

A human-readable summary document generated at run finalization that provides complete overview of the pipeline execution.

**Required sections:**

1. **Overview**
   - Feature name and intent
   - Spec and design file references
   - Run start/end timestamps
   - Total duration
   - Final status (Shipped/No-Ship/In Progress)

2. **Per Stage Execution Summary** (Combined tokens + time + retries)
   - Single table showing each stage with:
     - Stage name
     - Input tokens consumed and % of budget
     - Output tokens consumed and % of budget
     - Time spent (minutes) and % of limit (if applicable)
     - **Retries** (number of retry attempts, "-" if none)
     - Status ([OK] / [WARN] / [FAIL])
   - **TOTAL row** must include:
     - Total tokens across all stages
     - Total time spent
     - **Total retries** (sum of all stage retries)
     - Overall status
   - Below table: Token budgets, cost estimate, execution time, **total retries**, pipeline budget status

3. **Stage Results** (Detailed per-stage breakdown)
   - For each stage (0-7):
     - Status (Completed/Failed/Skipped)
     - Duration
     - **Retries** (only shown if > 0)
     - Output produced
     - Evidence location
     - Issues or warnings

4. **Human Approvals**
   - List all approval gates with:
     - Gate name (Spec/Design/Ship/Merge)
     - Decision (Approved/Rejected/Pending)
     - Approver name
     - Timestamp
     - Reference/notes

5. **Issues & Warnings**
   - Budget overruns
   - Timeout warnings
   - **Retry attempts** (auto-generated: "[INFO] Stage X required N retry(ies)")
   - Failed stages
   - Guardrail hits

6. **Deliverables**
   - Links to all produced artifacts:
     - Spec file
     - Design file
     - Code changes (commit hash)
     - Test suite
     - Review report
     - Decision records
     - PR link (if created)

7. **Evidence Archive**
   - Location of complete evidence directory
   - Manifest hash for verification
   - Finalization timestamp

**Example Per Stage Execution Summary:**

```markdown
## Per Stage Execution Summary

| Stage | Input Tokens | Input % | Output Tokens | Output % | Time | Time % | Retries | Status |
|-------|-------------|---------|---------------|----------|------|--------|---------|--------|
| Preflight | 4,821 | 96% | 1,893 | 95% | 0.5m | - | 0 | [OK] |
| Ba | 78,234 | 98% | 14,567 | 97% | 5.0m | - | 1 | [OK] |
| Design | 58,123 | 97% | 11,234 | 94% | 7.0m | - | 0 | [OK] |
| Developer | 187,456 | 94% | 28,934 | 96% | 15.0m | 25% | 0 | [OK] |
| Tester | 98,234 | 98% | 19,123 | 96% | 30.0m | 67% | 0 | [OK] |
| Reviewer | 145,678 | 97% | 14,234 | 95% | 5.0m | - | 0 | [OK] |
| Memory | 9,876 | 99% | 1,987 | 99% | 0.5m | - | 0 | [OK] |
| Delivery | 4,567 | 91% | 987 | 99% | 2.0m | 13% | 0 | [OK] |
| **TOTAL** | **586,989** | **96%** | **92,025** | **95%** | **65.0m** | - | **1** | **[OK]** |

**Token Budgets:** Input 610,000 / Output 97,000
**Cost Estimate:** ~$5.87 (at $0.003/$0.015 per 1K tokens)
**Total Execution Time:** 65.0 minutes (1.1 hours)
**Total Retries:** 1
**Pipeline Budget Status:** [OK] Within 1M token safety limit (679,014 / 1,000,000 = 67.9%)
```

Note: This is a COMBINED table showing tokens, time, and retries in one view. Retries column shows:
- Actual retry count if > 0
- "-" if no retries occurred
- Total retries in the TOTAL row for at-a-glance visibility

### Orchestrator Token Tracking Implementation

**The orchestrator MUST track token usage programmatically using `pipeline/token_tracker.py`:**

```python
from pipeline.token_tracker import TokenTracker, TimeoutMonitor
from pipeline.report_generator import generate_pipeline_report

# Initialize tracker at pipeline start
tracker = TokenTracker()

# At stage start
tracker.start_stage(stage_name)
timeout_monitor = TimeoutMonitor(stage_name)  # For Developer, Tester, Delivery
timeout_monitor.start()

# During/after stage execution
# Option A: Get from API response headers (best)
input_tokens = api_response.usage.prompt_tokens
output_tokens = api_response.usage.completion_tokens

# Option B: Get from agent handoff (recommended)
handoff = json.loads(handoff_file)
input_tokens = handoff.get("tokens_used", {}).get("input", 0)
output_tokens = handoff.get("tokens_used", {}).get("output", 0)

# Option C: Estimate from text length (fallback)
import tiktoken
enc = tiktoken.get_encoding("cl100k_base")
input_tokens = len(enc.encode(input_text))
output_tokens = len(enc.encode(output_text))

# Update tracker and check budget
within_budget, warnings = tracker.update_tokens(stage_name, input_tokens, output_tokens)
for warning in warnings:
    print(warning)  # Show warnings to user

if not within_budget:
    # Budget exceeded - ask human to continue or stop
    decision = ask_human("Stage exceeded token budget. Continue? (yes/no/split)")
    if decision != "yes":
        raise ValueError("Token budget exceeded, human decided to stop")

# Check timeout (for timed stages)
within_limit, timeout_warning = timeout_monitor.check()
if timeout_warning:
    print(timeout_warning)
if not within_limit:
    raise TimeoutError("Stage exceeded time limit")

# Finish stage tracking
metrics = tracker.finish_stage(stage_name)

# Update state.json with tracking data
state = tracker.save_to_state(state)
save_state(state)

# Check pipeline safety limit
within_limit, warning = tracker.check_pipeline_limit()
if warning:
    print(warning)
if not within_limit:
    raise ValueError("Pipeline exceeded 1M token safety limit")
```

**Integration with controls.py:**

The `pipeline/controls.py` module supports token tracking via optional parameters:

```python
# When calling begin()
controls.begin(state, stage, inputs, tracker=tracker)

# When calling finish()
controls.finish(
    state, stage, outputs,
    tracker=tracker,
    input_tokens=input_tokens,  # Required if tracker provided
    output_tokens=output_tokens  # Required if tracker provided
)
```

**Agents SHOULD report token usage in their handoff files:**

```json
{
  "stage": "ba",
  "output": "pipeline/features/feature-N-spec.md",
  "tokens_used": {
    "input": 75234,
    "output": 14567
  },
  "timestamp": "2024-01-15T10:15:00Z"
}
```

### Agent Handoff File Convention

**The orchestrator MUST communicate handoff paths to agents using this convention:**

**Handoff directory structure:**
```
pipeline/runs/{run_id}/handoffs/{stage}-{attempt:03d}/
```

**Handoff file location:**
```
pipeline/runs/{run_id}/handoffs/{stage}-{attempt:03d}/handoff.json
```

**Examples:**
- Run ID: `feature-2-run-001`, Stage: `ba`, Attempt: 1
  - Path: `pipeline/runs/feature-2-run-001/handoffs/ba-001/handoff.json`
- Run ID: `feature-3-run-002`, Stage: `developer`, Attempt: 2 (retry)
  - Path: `pipeline/runs/feature-3-run-002/handoffs/developer-002/handoff.json`

**How orchestrator provides path to agents:**

When invoking an agent, the orchestrator MUST:
1. Determine the handoff path using the convention above
2. Explicitly tell the agent: "Write your handoff to: `{handoff_path}`"
3. Create the handoff directory if it doesn't exist
4. After agent completes, verify handoff file exists at the specified path

**Handoff JSON format (required fields):**
```json
{
  "stage": "ba",                                    // Stage name
  "output": "pipeline/features/feature-N-spec.md",  // Primary output file
  "timestamp": "2024-01-15T10:15:00Z",             // ISO 8601 timestamp
  "status": "success"                               // "success" or "failed"
}
```

**Handoff JSON format (optional but recommended fields):**
```json
{
  "tokens_used": {                                  // Token usage for budget tracking
    "input": 75234,
    "output": 14567
  },
  "files_changed": ["file1.md", "file2.java"],    // List of files created/modified
  "error": "error message",                        // If status is "failed"
  "metadata": {}                                    // Any additional stage-specific data
}
```

**Token reporting (enables budget tracking):**

Agents SHOULD include `tokens_used` in their handoff files. If not provided:
- Orchestrator logs warning: "No token usage reported for stage {stage}"
- Token tracking for that stage will be incomplete (uses 0)
- Pipeline can still continue

See agent-specific files for token reporting examples:
- `.claude/agents/ba-agent.md`
- `.claude/agents/developer-agent.md`
- `.claude/agents/tester-agent.md`
- `.claude/agents/review-agent.md`

### Token Tracking - Orchestrator Fallback (Budget Enforcement)

**Core Requirement:** Token tracking and budget enforcement MUST work regardless of whether agents can report tokens.

**Implementation Priority:**

The orchestrator MUST track tokens using this priority:

**Priority 1: Agent-Reported Tokens (Preferred)** ✅
- Read `tokens_used` from handoff JSON
- If present and valid, use these values
- Most accurate (from actual API response)

**Priority 2: Orchestrator Estimation (Fallback)** ⚠️
- If handoff missing or no `tokens_used` field
- Orchestrator MUST estimate from captured text
- Ensures budget enforcement always works

**Result:** Token capping works 100% of the time, on any platform.

### Text Capture Requirements

For estimation to work, orchestrator MUST capture text at two points per stage:

**Before agent invocation (input):**
```python
# What goes INTO the agent
input_text = collect_stage_input(stage)

# Examples by stage:
# BA: intent + memory retrieval results
# Design: approved spec content
# Developer: spec + design + rules/skills content
# Tester: spec + code diff
# Reviewer: spec + code diff + test results
```

**After agent completion (output):**
```python
# What comes OUT of the agent
output_text = collect_stage_output(stage)

# Examples by stage:
# BA: generated spec file content
# Design: generated plan + ADR files
# Developer: all changed file contents concatenated
# Tester: all test file contents + test output
# Reviewer: review report content
```

### Token Estimation Methods

**Method A: Using tiktoken (Accurate - Recommended)**

```python
import tiktoken

def estimate_tokens(text: str, model: str = "cl100k_base") -> int:
    """Estimate tokens using tiktoken (GPT-4/Claude encoding).

    Zero API cost - runs locally on your machine.
    Overhead: ~10-100ms per stage.
    """
    try:
        enc = tiktoken.get_encoding(model)
        return len(enc.encode(text))
    except ImportError:
        # Fall back to Method B if tiktoken not installed
        return len(text) // 4
```

**Method B: Character-based (Rough but Always Works)**

```python
def estimate_tokens_fallback(text: str) -> int:
    """Rough estimation: 1 token ≈ 4 characters.

    Less accurate but requires no dependencies.
    """
    return len(text) // 4
```

**Important:** Token estimation is a **local calculation** using the tiktoken library. It does NOT consume any LLM tokens - it simply counts tokens in text using the same encoding rules as GPT/Claude. The overhead is ~10-100ms per stage, with **zero API calls and zero token cost**.

Only agent execution (generating specs, code, tests) consumes tokens. All orchestration overhead (estimation, budget checks, state management) is local computation with **zero token cost**.

### Complete Token Tracking Flow (Per Stage)

```python
from pipeline.token_capture import read_handoff_tokens, estimate_tokens_from_text
from pipeline.token_tracker import TokenTracker

# Step 1: Capture input text BEFORE agent invocation
input_text = collect_stage_input("ba")
# BA example: intent + memory context
# input_text = intent + "\n" + memory_retrieval_text

estimated_input = estimate_tokens_from_text(input_text)

# Step 2: Invoke agent (this is where tokens are consumed)
invoke_agent("ba", handoff_path)

# Step 3: Capture output text AFTER agent completion
output_text = collect_stage_output("ba")
# BA example: generated spec file
# output_text = Path("pipeline/features/feature-N-spec.md").read_text()

estimated_output = estimate_tokens_from_text(output_text)

# Step 4: Read handoff (check if agent reported tokens)
handoff_path = Path("pipeline/runs/feature-N-run-001/handoffs/ba-001/handoff.json")
input_tokens, output_tokens = read_handoff_tokens(handoff_path)

# Step 5: Use agent-reported OR estimation
if input_tokens > 0 and output_tokens > 0:
    # Agent reported tokens (preferred)
    print(f"[INFO] Using agent-reported tokens for BA")
else:
    # Use estimation (fallback)
    input_tokens = estimated_input
    output_tokens = estimated_output
    print(f"[INFO] Using estimated tokens for BA: {input_tokens:,} input / {output_tokens:,} output")

# Step 6: Update tracker and enforce budget
tracker = TokenTracker()
within_budget, warnings = tracker.update_tokens("ba", input_tokens, output_tokens)

# Step 7: Display warnings
for warning in warnings:
    print(warning)

# Step 8: If budget exceeded, stop and ask human
if not within_budget:
    print(f"\n❌ Stage BA exceeded token budget")
    print(f"   Input: {input_tokens:,} / 80,000 (budget)")
    print(f"   Output: {output_tokens:,} / 15,000 (budget)")
    print(f"\nOptions:")
    print(f"  A) Continue with expanded budget")
    print(f"  B) Redesign approach (simplify requirements)")
    print(f"  C) Split into smaller feature")

    decision = ask_human("How to proceed? (A/B/C)")
    if decision != "A":
        raise ValueError("Budget exceeded, human decided to stop")

# Step 9: Finish stage tracking
metrics = tracker.finish_stage("ba")

# Step 10: Update state.json
state = tracker.save_to_state(state)
save_state(state_path, state)
```

### Stage-Specific Input/Output Examples

**Stage 1: BA**
```python
# Input: Intent + memory retrieval
input_text = intent + "\n" + memory_context

# Output: Generated spec
output_text = Path("pipeline/features/feature-N-spec.md").read_text()
```

**Stage 2: Design**
```python
# Input: Approved spec
input_text = Path("pipeline/features/feature-N-spec.md").read_text()

# Output: Implementation plan + ADR
plan = Path("pipeline/planning/feature-N/implementation-plan.md").read_text()
adr = Path("pipeline/planning/feature-N/adr.md").read_text()
output_text = plan + "\n" + adr
```

**Stage 3: Developer**
```python
# Input: Spec + design + rules
spec = Path("pipeline/features/feature-N-spec.md").read_text()
design = Path("pipeline/planning/feature-N/implementation-plan.md").read_text()
rules = "".join([Path(r).read_text() for r in Path("pipeline/rules").glob("*.md")])
input_text = spec + "\n" + design + "\n" + rules

# Output: All changed files
changed_files = get_git_diff_files()  # From git status
output_text = "".join([Path(f).read_text() for f in changed_files])
```

**Stage 4: Tester**
```python
# Input: Spec + code changes
spec = Path("pipeline/features/feature-N-spec.md").read_text()
code_diff = get_git_diff_content()
input_text = spec + "\n" + code_diff

# Output: Test files + test output
test_files = get_test_files()  # From verification/
test_output = Path("verification/summary.json").read_text()
output_text = "".join([Path(f).read_text() for f in test_files]) + "\n" + test_output
```

**Stage 5: Reviewer**
```python
# Input: Spec + full diff + test results
spec = Path("pipeline/features/feature-N-spec.md").read_text()
full_diff = get_git_diff_content()
test_results = Path("verification/summary.json").read_text()
input_text = spec + "\n" + full_diff + "\n" + test_results

# Output: Review report
output_text = Path("docs/reviews/feature-N-review.md").read_text()
```

### Budget Enforcement with Estimation

**At 80% of budget:**
```
⚠️  Warning: Stage BA at 88% of input token budget (70,400 / 80,000)
```

**At 100% of budget:**
```
❌ ERROR: Stage BA exceeded token budget
   Input tokens: 85,234 / 80,000 (106% of budget)
   Output tokens: 14,567 / 15,000 (97% of budget)

Options:
  A) Continue with expanded budget (+50% = 120,000 input tokens)
  B) Redesign approach (simplify requirements, reduce scope)
  C) Split into smaller feature (break into 2+ features)

Waiting for human decision...
```

**Human must approve to continue.** Pipeline MUST NOT proceed automatically when budget exceeded.

### Pipeline Safety Limit

After each stage, check cumulative total:

```python
within_limit, warning = tracker.check_pipeline_limit()
if warning:
    print(warning)
    # Example: "⚠️  Pipeline at 68% of 1M token safety limit (679,014 tokens)"

if not within_limit:
    print("❌ Pipeline exceeded 1M token safety limit")
    print("   Human review required before continuing")
    raise ValueError("Pipeline safety limit exceeded")
```

**Safety limit (1M tokens) is a hard stop** - requires human review and explicit decision to continue.

### Orchestrator Evidence Responsibilities

**At each stage, the orchestrator MUST:**

1. **Provide handoff path:** Tell agent where to write handoff using convention above
2. **Capture input text:** Collect all text that will go into the agent (for token estimation fallback)
3. **Invoke agent:** Execute the agent with appropriate inputs
4. **Capture output text:** Collect all text produced by the agent (for token estimation fallback)
5. **Record handoff:** Verify stage output handoff file exists at specified path
6. **Validate contract:** Check output meets stage contract (file exists, format valid, required fields present)
7. **Read token usage:** Extract `tokens_used` from handoff JSON (if present) OR estimate from captured text
8. **Update state:** Record stage completion, timestamp, tokens used, time spent in `state.json`
9. **Track token usage:** Use TokenTracker to record input and output tokens, compare against budget, warn if approaching limit
10. **Enforce budget:** Stop and ask human if budget exceeded (see "Token Tracking - Orchestrator Fallback" section)
11. **Monitor timeouts:** Use TimeoutMonitor for Developer, Tester, Delivery stages to detect slow/stuck execution
12. **Check pipeline limit:** Verify cumulative tokens don't exceed 1M token safety limit
13. **Preserve evidence:** Never overwrite evidence from previous attempts (use unique attempt paths with incremented attempt numbers)
14. **Record approvals:** Log all human decisions in `human-decisions.md` with who/when/reference

**At run completion (finalization):**

1. Copy all evidence to run archive directory
2. Generate `manifest.json` with all file hashes
3. **Generate `PIPELINE-REPORT.md` with:**
   - Complete token consumption table (all stages with actual vs budget)
   - Time spent per stage (with timeout warnings if applicable)
   - Stage results with status and evidence links
   - All human approvals with timestamps
   - Issues and warnings encountered
   - Complete deliverables list
   - Use `generate_pipeline_report()` from `pipeline/report_generator.py`
4. Validate all required evidence exists
5. Mark run as completed in `state.json`
6. Commit run directory to repository (preserves full audit trail)

**Example finalization call:**
```python
from pipeline.report_generator import generate_pipeline_report

# After finalize() creates the run archive
report_path = generate_pipeline_report(
    run_dir=Path("pipeline/runs/feature-N-run-001"),
    state=state,
    spec_path=state["spec"],
    design_path=state["design"]
)
print(f"Pipeline report: {report_path}")
```

**Example state.json structure:**

```json
{
  "run_id": "feature-2-run-001",
  "spec": "pipeline/features/feature-2-parts-stock-reservation.md",
  "design": "pipeline/planning/feature-2-parts-stock-reservation/implementation-plan.md",
  "stages": {
    "preflight": {
      "status": "completed", 
      "timestamp": "2024-01-15T10:00:00Z", 
      "tokens": {"input": 4821, "output": 1893},
      "budget": {"input": 5000, "output": 2000},
      "budget_status": "within"
    },
    "ba": {
      "status": "completed", 
      "timestamp": "2024-01-15T10:15:00Z", 
      "tokens": {"input": 78234, "output": 14567},
      "budget": {"input": 80000, "output": 15000},
      "budget_status": "within"
    },
    "design": {
      "status": "completed", 
      "timestamp": "2024-01-15T10:35:00Z", 
      "tokens": {"input": 58123, "output": 11234},
      "budget": {"input": 60000, "output": 12000},
      "budget_status": "within"
    },
    "developer": {
      "status": "completed", 
      "timestamp": "2024-01-15T11:45:00Z", 
      "tokens": {"input": 187456, "output": 28934},
      "budget": {"input": 200000, "output": 30000},
      "budget_status": "within",
      "time_minutes": 58,
      "time_limit_minutes": 60,
      "retries": 1
    },
    "tester": {
      "status": "completed", 
      "timestamp": "2024-01-15T12:30:00Z", 
      "tokens": {"input": 98234, "output": 19123},
      "budget": {"input": 100000, "output": 20000},
      "budget_status": "within",
      "time_minutes": 42,
      "time_limit_minutes": 45
    },
    "reviewer": {
      "status": "completed", 
      "timestamp": "2024-01-15T12:50:00Z", 
      "tokens": {"input": 145678, "output": 14234},
      "budget": {"input": 150000, "output": 15000},
      "budget_status": "within"
    },
    "memory": {
      "status": "completed", 
      "timestamp": "2024-01-15T13:00:00Z", 
      "tokens": {"input": 9876, "output": 1987},
      "budget": {"input": 10000, "output": 2000},
      "budget_status": "within"
    },
    "delivery": {
      "status": "completed", 
      "timestamp": "2024-01-15T13:10:00Z", 
      "tokens": {"input": 4567, "output": 987},
      "budget": {"input": 5000, "output": 1000},
      "budget_status": "within",
      "time_minutes": 10,
      "time_limit_minutes": 15,
      "pr_url": "https://github.com/owner/repo/pull/123"
    }
  },
  "approvals": [
    {"gate": "spec", "approver": "human", "timestamp": "2024-01-15T10:20:00Z", "decision": "approved"},
    {"gate": "design", "approver": "human", "timestamp": "2024-01-15T10:40:00Z", "decision": "approved"},
    {"gate": "completion", "approver": "human", "timestamp": "2024-01-15T13:05:00Z", "decision": "ship"}
  ],
  "total_tokens": {"input": 586989, "output": 92025},
  "total_budget": {"input": 610000, "output": 97000},
  "budget_utilization": {"input_percent": 96, "output_percent": 95},
  "pipeline_budget_status": "within",
  "status": "completed",
  "finalized": true
}
```

---

**Note:** This orchestration file has been streamlined for clarity. For detailed technical implementation (memory pipeline commands, CLI controls, verification procedures), refer to the agent-specific files and skill documents.
