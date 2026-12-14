# Pipeline Flow Diagram

## High-Level Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      TRIGGER: "develop this feature: <intent>"          │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │
                                     ▼
                        ┌────────────────────────┐
                        │   ORCHESTRATOR STARTS  │
                        │  (Never writes code)   │
                        └────────────┬───────────┘
                                     │
                                     ▼
```

## Stage-by-Stage Flow

```
╔═══════════════════════════════════════════════════════════════════════════╗
║ STAGE 0: PREFLIGHT                                                        ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ Budget: 5K input / 2K output                                              ║
║                                                                           ║
║ Checks:                                                                   ║
║ • Configuration (dirs, templates, review checklist)                       ║
║ • Environment (Git, Java 17+, Maven 3.8+, Node 16+, Python 3.8+)        ║
║ • Wiring (agents, skills, rules)                                         ║
║ • Guardrails & Hooks (secrets-scan.mjs + tests)                         ║
║ • Memory Pipeline (store + commands)                                     ║
║ • MCP (config + tools + health check)                                    ║
║ • CI/CD (workflow exists)                                                ║
║ • Test Infrastructure (JUnit, Jasmine+Karma)                             ║
║                                                                           ║
║ Output: Preflight report                                                  ║
╚═══════════════════════════════════════════════════════════════════════════╝
                                     │
                        ┌────────────┴────────────┐
                        │   ALL CHECKS PASSED?    │
                        └────────────┬────────────┘
                                     │
                           ┌─────────┴─────────┐
                           │ NO                │ YES
                           ▼                   ▼
                     ┌──────────┐         ┌────────────────┐
                     │   STOP   │         │  Continue to   │
                     │  Report  │         │   Stage 1: BA  │
                     │  Errors  │         └────────┬───────┘
                     └──────────┘                  │
                                                   ▼

╔═══════════════════════════════════════════════════════════════════════════╗
║ STAGE 1: BA (Business Analyst)                                            ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ Budget: 80K input / 15K output                                            ║
║                                                                           ║
║ Input: Raw intent from trigger                                            ║
║                                                                           ║
║ What it does:                                                             ║
║ • Reads existing specs (pipeline/features/)                               ║
║ • Reads existing decisions (pipeline/decisions/)                          ║
║ • Creates new spec: pipeline/features/feature-N-<slug>.md                ║
║ • Follows template: feature-1-technician-availability.md                  ║
║ • Includes testable Definition of Done                                    ║
║ • Lists dependencies                                                      ║
║                                                                           ║
║ Output: Committed spec file                                               ║
║                                                                           ║
║ Max Retries: 2 (on failure, ask human)                                   ║
╚═══════════════════════════════════════════════════════════════════════════╝
                                     │
                                     ▼
                     ┌───────────────────────────┐
                     │  🚦 HUMAN GATE #1         │
                     │  APPROVE SPEC?            │
                     │  (yes/no/change)          │
                     └───────────┬───────────────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
              ┌─────▼─────┐           ┌──────▼──────┐
              │    NO     │           │     YES     │
              │  Reject   │           │   Proceed   │
              └───────────┘           └──────┬──────┘
                                             │
                                             ▼

╔═══════════════════════════════════════════════════════════════════════════╗
║ STAGE 2: DESIGN                                                           ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ Budget: 60K input / 12K output                                            ║
║                                                                           ║
║ Input: Approved spec from Stage 1                                         ║
║                                                                           ║
║ What it does:                                                             ║
║ • Creates implementation plan                                             ║
║ • Writes: pipeline/planning/feature-N-<slug>/implementation-plan.md      ║
║ • Creates ADR (Architecture Decision Record)                              ║
║ • Creates 4-6 task plan in build order                                   ║
║ • Lists affected paths                                                    ║
║ • Documents API/data changes                                             ║
║ • Identifies tradeoffs and risks                                         ║
║ • Lists open decisions                                                    ║
║                                                                           ║
║ Skills: build-code-skill, migration-safety-skill (if data model changes) ║
║                                                                           ║
║ Output: Design document with implementation plan                          ║
╚═══════════════════════════════════════════════════════════════════════════╝
                                     │
                                     ▼
                     ┌───────────────────────────┐
                     │  🚦 HUMAN GATE #2         │
                     │  APPROVE DESIGN?          │
                     │  (yes/no/change)          │
                     └───────────┬───────────────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
              ┌─────▼─────┐           ┌──────▼──────┐
              │    NO     │           │     YES     │
              │  Reject   │           │   Proceed   │
              └───────────┘           └──────┬──────┘
                                             │
                                             ▼

╔═══════════════════════════════════════════════════════════════════════════╗
║ STAGE 3: DEVELOPER                                                        ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ Budget: 200K input / 30K output (LARGEST STAGE)                          ║
║                                                                           ║
║ Input: Approved spec + Approved design                                    ║
║                                                                           ║
║ What it does:                                                             ║
║ • Implements the spec EXACTLY as written                                  ║
║ • Works in backend and/or frontend as spec requires                       ║
║ • Does NOT expand scope beyond the spec                                   ║
║ • Commits working code                                                    ║
║                                                                           ║
║ Skills: build-code-skill, migration-safety-skill (if touching data model)║
║                                                                           ║
║ Rules: ALL rules under pipeline/rules/*.md                                ║
║                                                                           ║
║ Output: Working code, committed                                           ║
║                                                                           ║
║ Max Retries: 2 (on failure, ask human or split into smaller changes)    ║
╚═══════════════════════════════════════════════════════════════════════════╝
                                     │
                                     ▼

╔═══════════════════════════════════════════════════════════════════════════╗
║ STAGE 4: TESTER / QA                                                      ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ Budget: 100K input / 20K output                                           ║
║                                                                           ║
║ Input: Code from Stage 3                                                  ║
║                                                                           ║
║ What it does:                                                             ║
║ • Writes tests against Definition of Done from spec                       ║
║ • Tests what code SHOULD do (per spec), not what it happens to do        ║
║ • Runs all tests                                                          ║
║ • Maps each DoD item to passing test                                     ║
║                                                                           ║
║ Output: Test results mapped to each Definition-of-Done item               ║
╚═══════════════════════════════════════════════════════════════════════════╝
                                     │
                        ┌────────────┴────────────┐
                        │  ALL TESTS PASSED?      │
                        └────────────┬────────────┘
                                     │
                           ┌─────────┴─────────┐
                           │ NO                │ YES
                           ▼                   ▼
                  ┌─────────────────┐    ┌────────────┐
                  │  LOOP BACK TO   │    │  Continue  │
                  │  STAGE 3:       │    │  to Stage  │
                  │  DEVELOPER      │    │  5: Review │
                  │  (Spec NEVER    │    └─────┬──────┘
                  │   changes!)     │          │
                  └─────────────────┘          ▼

╔═══════════════════════════════════════════════════════════════════════════╗
║ STAGE 5: REVIEWER (Independent Review)                                    ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ Budget: 150K input / 15K output                                           ║
║                                                                           ║
║ Input: Spec + Full diff + QA evidence                                     ║
║                                                                           ║
║ IMPORTANT: Read-only agent (NO write/execute/push permission)             ║
║                                                                           ║
║ What it does:                                                             ║
║ • Reads .github/instructions/review-checklist.instructions.md            ║
║ • Reviews spec, diff, QA evidence                                        ║
║ • Returns read-only report                                                ║
║                                                                           ║
║ Output: docs/reviews/feature-N-review.md (saved by orchestrator)         ║
║                                                                           ║
║ Verdict Options:                                                          ║
║ • Ship → Proceed to memory write                                         ║
║ • No-Ship → Back to Developer, then rerun QA and review                  ║
╚═══════════════════════════════════════════════════════════════════════════╝
                                     │
                        ┌────────────┴────────────┐
                        │    VERDICT: SHIP?       │
                        └────────────┬────────────┘
                                     │
                           ┌─────────┴─────────┐
                           │ NO-SHIP           │ SHIP
                           ▼                   ▼
                  ┌─────────────────┐    ┌────────────┐
                  │  LOOP BACK TO   │    │  Continue  │
                  │  STAGE 3:       │    │  to Stage  │
                  │  DEVELOPER      │    │  6: Memory │
                  │  Then rerun     │    │  Write     │
                  │  QA + Review    │    └─────┬──────┘
                  └─────────────────┘          │
                                               ▼
                     ┌───────────────────────────┐
                     │  🚦 HUMAN GATE #3         │
                     │  SHIP / NO-SHIP?          │
                     │  (Completion Decision)    │
                     └───────────┬───────────────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
              ┌─────▼─────┐           ┌──────▼──────┐
              │  NO-SHIP  │           │    SHIP     │
              │  Stop or  │           │   Proceed   │
              │  Rework   │           └──────┬──────┘
              └───────────┘                  │
                                             ▼

╔═══════════════════════════════════════════════════════════════════════════╗
║ STAGE 6: MEMORY WRITE                                                     ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ Budget: 10K input / 2K output                                             ║
║                                                                           ║
║ Who: Orchestrator only (for decisions a human has approved)               ║
║                                                                           ║
║ What it does:                                                             ║
║ • Records decision in pipeline/decisions/feature-N-decisions.md first     ║
║ • Stores decision with provenance:                                        ║
║   python -m memory_pipeline.pipeline_step remember \                     ║
║     --topic <topic> \                                                    ║
║     --text "<decision>" \                                                ║
║     --source-path pipeline/decisions/feature-N-decisions.md \            ║
║     --approval-ref "<who/where approved>"                                ║
║                                                                           ║
║ Filter: Raw stdout, secrets, live business state, unverified claims      ║
║         are DISCARDED                                                     ║
║                                                                           ║
║ Output: Updated memory_pipeline/memory_store.json (committed)             ║
╚═══════════════════════════════════════════════════════════════════════════╝
                                     │
                                     ▼

╔═══════════════════════════════════════════════════════════════════════════╗
║ STAGE 7: DELIVERY (PR and Merge)                                         ║
╠═══════════════════════════════════════════════════════════════════════════╣
║ Budget: 5K input / 1K output                                              ║
║                                                                           ║
║ When: Only after Ship verdict (or with No-Ship report for training demo) ║
║                                                                           ║
║ What happens:                                                             ║
║ • PR is opened                                                            ║
║ • GitHub Actions runs: .github/workflows/feature2-validation.yml         ║
║ • Reruns: backend tests, frontend tests, MCP tests, hook tests,          ║
║   memory tests, pipeline-wiring checks                                    ║
║                                                                           ║
║ Output: PR ready for human merge                                          ║
╚═══════════════════════════════════════════════════════════════════════════╝
                                     │
                                     ▼
                     ┌───────────────────────────┐
                     │  🚦 HUMAN GATE #4         │
                     │  APPROVE MERGE?           │
                     │  (Final deployment gate)  │
                     └───────────┬───────────────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
              ┌─────▼─────┐           ┌──────▼──────┐
              │    NO     │           │     YES     │
              │  Hold PR  │           │    MERGE    │
              └───────────┘           └──────┬──────┘
                                             │
                                             ▼
                               ┌──────────────────────┐
                               │  ✅ FEATURE SHIPPED  │
                               │  Pipeline Complete!  │
                               └──────────────────────┘
```

## Token Budget Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                      TOKEN BUDGET PER STAGE                          │
├─────────────────┬──────────────┬──────────────┬────────────────────┤
│ Stage           │ Input Budget │ Output Budget│ Total              │
├─────────────────┼──────────────┼──────────────┼────────────────────┤
│ 0: Preflight    │     5K       │      2K      │      7K            │
│ 1: BA           │    80K       │     15K      │     95K            │
│ 2: Design       │    60K       │     12K      │     72K            │
│ 3: Developer    │   200K       │     30K      │    230K  ⭐ LARGEST│
│ 4: Tester       │   100K       │     20K      │    120K            │
│ 5: Reviewer     │   150K       │     15K      │    165K            │
│ 6: Memory       │    10K       │      2K      │     12K            │
│ 7: Delivery     │     5K       │      1K      │      6K            │
├─────────────────┼──────────────┼──────────────┼────────────────────┤
│ TOTAL PIPELINE  │   ~610K      │     ~97K     │   ~707K            │
└─────────────────┴──────────────┴──────────────┴────────────────────┘

⚠️  If cumulative total exceeds 1M tokens: STOP and require human review
```

## Human Approval Gates

```
Pipeline has 4 mandatory human gates:

┌──────────────────────────────────────────────────────────────────┐
│ Gate 1: SPEC APPROVAL                                             │
│ When: After BA stage (Stage 1)                                   │
│ Why: Spec is cheap to correct; code is not                       │
│ Decision: Approve / Reject / Request Changes                      │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│ Gate 2: DESIGN APPROVAL                                           │
│ When: After Design stage (Stage 2)                               │
│ Why: Design is cheap to correct; implementation is not            │
│ Decision: Approve / Reject / Request Changes                      │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│ Gate 3: COMPLETION DECISION (Ship / No-Ship)                      │
│ When: After Reviewer stage (Stage 5)                             │
│ Why: Final quality gate before memory write                       │
│ Decision: Ship (proceed) / No-Ship (rework)                       │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│ Gate 4: MERGE APPROVAL                                            │
│ When: After PR created (Stage 7)                                 │
│ Why: Final deployment decision                                    │
│ Decision: Merge / Hold                                            │
└──────────────────────────────────────────────────────────────────┘
```

## Failure Recovery Paths

```
┌──────────────────────────────────────────────────────────────────┐
│ FAILURE SCENARIO                │ RECOVERY PATH                   │
├─────────────────────────────────┼─────────────────────────────────┤
│ Preflight fails                 │ STOP → Fix environment → Retry  │
│ BA retry limit (2) reached      │ STOP → Ask human                │
│ Design retry limit reached      │ STOP → Ask human                │
│ Developer retry limit reached   │ STOP → Ask human / Split feature│
│ Tests fail                      │ Back to Developer (Stage 3)     │
│ Review verdict: No-Ship         │ Back to Developer (Stage 3)     │
│ Token budget exceeded           │ STOP → Ask human (3 options)    │
│ Guardrail hit (secrets)         │ STOP → Human decides            │
│ Tool/service unavailable        │ STOP → Report (no silent guess) │
└─────────────────────────────────┴─────────────────────────────────┘

IMPORTANT: 
• Max 2 retries per stage
• Failure goes back ONE stage only
• Spec NEVER changes to make code pass
• Nothing is skipped
• No silent fallback
```

## Guardrails Active Throughout

```
┌───────────────────────────────────────────────────────────────────┐
│ SECRETS HOOK                                                       │
│ • .github/hooks/secrets-scan.mjs runs BEFORE every file-write     │
│ • Denies writes containing credential patterns                     │
│ • Loaded from secrets-scan.json or .claude/settings.json          │
└───────────────────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────────┐
│ TOOL SCOPING                                                       │
│ • Each agent's frontmatter lists only tools its stage needs       │
│ • Reviewer is READ-ONLY (no write/execute/push)                   │
│ • MCP write tool requires explicit human approval                  │
└───────────────────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────────┐
│ STAGE CONTRACTS                                                    │
│ • Each stage has defined input/output contracts                    │
│ • Max 2 retries per stage enforced                                │
│ • Token budgets enforced (stop if exceeded)                        │
└───────────────────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────────┐
│ RULES & SKILLS                                                     │
│ • All rules under pipeline/rules/*.md are loaded by Developer     │
│ • Skills loaded per stage: spec-generation, build-code, etc.      │
└───────────────────────────────────────────────────────────────────┘
```

## Token Tracking Example

```
[Stage 3: Developer]
Budget: 200K input / 30K output
─────────────────────────────────────
Starting token count recorded...

⚠️  Warning: Approaching 80% of input budget (160K used)

Actual: 187K input (93%) / 28K output (93%)
Status: Within budget ✓
Pipeline total so far: 332K input / 57K output
─────────────────────────────────────
Proceeding to Stage 4: Tester...
```

## Budget Overrun Example

```
[Stage 3: Developer]
Budget: 200K input / 30K output
─────────────────────────────────────
Actual: 242K input (121%) / 35K output (117%)
Status: BUDGET EXCEEDED ❌

Options:
1. Continue with expanded budget (approve overrun)
2. Redesign approach (simplify implementation)
3. Split feature into smaller parts

Waiting for human decision...
```

---

**Pipeline Version:** 1.0  
**Token Budget:** ~610K input / ~97K output (typical feature)  
**Human Gates:** 4 (Spec, Design, Ship/No-Ship, Merge)  
**Max Retries:** 2 per stage  
**Safety Limit:** 1M total tokens (requires human review if exceeded)
