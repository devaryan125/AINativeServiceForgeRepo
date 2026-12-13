# Copilot instructions — ServiceForge

Read `AGENTS.md` at the repo root first — it is the tool-agnostic entry point every tool in this repo shares. This file only adds Copilot-specific pointers.

## The pipeline

**UNIVERSAL TRIGGER** (works across all AI platforms):

Any of these trigger phrases:
- **"develop this feature: `<intent>`"** (primary)
- "build this feature: `<intent>`"
- "implement this feature: `<intent>`"
- "create this feature: `<intent>`"
- "add this feature: `<intent>`"

...must go through `pipeline/orchestration.md` stages in order: Preflight → BA → Design → Developer → Tester → Reviewer. See [`.ai-instructions.md`](.ai-instructions.md) for the complete platform-agnostic trigger specification.

In a supported VS Code Copilot session, act as
the orchestrator described there and coordinate the existing agents and human
gates. Always invoke preflight-agent first to validate environment before proceeding to BA stage. Do not jump straight to writing code or claim agent invocation merely
because these instructions exist.
The orchestrator performs the required BA/Developer memory retrievals and
approval-gated decision writes described there; do not skip them silently.
Use `python -m pipeline.controls` for preflight wiring, recorded stage
attempts, explicit human-approval receipts and recovery. It is not a runner
and never authorizes or invokes an agent itself.
Initialize with `--preflight-config` to run the automatic readiness gate.
Do not invoke workers on a missing, blocked or stale report; refresh real
host evidence and run `controls preflight` once after remediation/resumption.
Never fabricate native-hook events or tool availability to pass the gate.
Use three normal human gates: specification, design and combined completion.
After completion, record separately authorized draft-PR delivery and the
GitHub review/check results before memory writes and finalization. A No-Ship
review can take the explicit draft-only exception in the orchestration; failed
tests and unresolved security findings still stop delivery.
The completion approval covers the exact proposed memory plan and archive
contents/run ID; execute those unchanged without separate memory/publication
approval pauses. Changed scope/content or failed safety checks requires a new
human decision. Use `finalize` to publish under `pipeline/runs/`. Keep live
checkpoints external and never overwrite an archived run.

## Review standard

Code review follows `.github/instructions/review-checklist.instructions.md`.
The review agent must read that file explicitly and report each condition
with evidence. For Feature 2, review both the original specification and the
approved C1 extension; do not expand lifecycle or batch scope beyond those
specifications. A passing test run alone is not a ship decision.

The repository pre-tool secrets hook is an early-write check, not a complete
secret-scanning boundary. Follow `pipeline/feature2/c2-validation.md` for its
coverage, the staged-diff scanner setup, and the required native-host proof.

## Role definitions

The source role definitions are under `.claude/agents/*.md`; The reusable slash-command prompts under `.github/prompts/` remain available for manual, single-stage work, but must follow the same handoffs and approval gates in `pipeline/orchestration.md`.

## Skills

Load `.claude/skills/build-code-skill/SKILL.md` before writing backend or frontend code — it has the package layout, DI style, REST conventions, and Angular conventions this repo expects. `.claude/skills/spec-generation-skill/SKILL.md` and `.claude/skills/migration-safety-skill/SKILL.md` apply to the BA role and to data-model changes respectively.

## Conventions to always respect

- No real database — mock/in-memory data only (`MockDataStore` on the backend).
- Constructor injection only on the backend; no HTTP calls inside Angular components, always through a service.
- Every feature has exactly one spec file under `pipeline/features/`, never merged with another feature's spec.
