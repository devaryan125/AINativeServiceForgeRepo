# The "develop this feature" pipeline

This is the single, tool-agnostic description of how any feature in this repo gets built. It exists so the same workflow can be followed whether you're driving it from Claude Code, GitHub Copilot, Codex, or reading it yourself. Every tool-specific file in this repo (`CLAUDE.md`, `.github/copilot-instructions.md`, `AGENTS.md`) points here.

## The trigger

Anyone — human or agent — can kick this off with a single instruction:

> **"Develop this feature: `<intent>`"**

That one line is the only input. Everything else below is how it gets turned into a shipped feature.

## The stages

### 1 — BA (turns intent into a spec)

- **Role definition:** `.claude/agents/ba-agent.md`
- **Skill it loads:** `.claude/skills/spec-generation-skill/SKILL.md`
- **What it does:** takes the raw intent, asks what it needs to (scope, dependencies on prior features, definition of done), and commits a new file at `pipeline/features/feature-N-<slug>.md` following the template in `.claude/skills/spec-generation-skill/SKILL.md`. Every spec includes independently testable acceptance criteria, relevant edge cases, explicit dependencies, and measurable metrics with justified targets and verification sources.
- **What it must check first:** every existing file under `pipeline/features/` and `pipeline/decisions/`, so the new spec correctly names what it depends on instead of guessing.
- **Output:** one committed spec file. Nothing gets built yet.

### 2 — Developer (turns the spec into code)

- **Role definition:** `.claude/agents/developer-agent.md`
- **Skills it loads:** `.claude/skills/build-code-skill/SKILL.md` (stack conventions) and, if the change touches the data model, `.claude/skills/migration-safety-skill/SKILL.md`.
- **Rules it must follow:** every applicable file under `pipeline/rules/*.md` that exists at the time.
- **What it does:** implements the spec from step 1, in the backend and/or frontend as the spec requires, without expanding scope beyond what the spec says.
- **Output:** working code, committed.

### 3 — Tester (checks the code against the spec)

- **Role definition:** `.claude/agents/tester-agent.md`
- **What it does:** writes and runs tests against the Definition of Done in the spec from step 1 — not against what the code happens to do, but against what it was supposed to do.
- **Output:** test results. If they fail, the loop returns to step 2, not step 1 — the spec doesn't change because the code didn't meet it.

### 4 — Reviewer (independently challenges the implementation)

- **Role definition:** `.github/agents/review-agent.agent.md`.
- **Standard:** `.github/instructions/review-checklist.instructions.md`, read
  explicitly by the reviewer before reviewing.
- **Handoff:** After Tester results are available, explicitly invoke the
  reviewer on the same revision and intended change scope. Provide the
  approved spec, applicable rules, design decisions, test results, and
  independently obtained secrets-scan evidence. For the current Feature 2
  C2 review, use the user-selected committed Feature 2 and C1 specifications
  as the requirements source; state that Jira was not fetched.
- **Output:** A read-only reviewer returns a checklist-structured report.
  For Feature 2, the orchestrator saves it as
  `docs/reviews/feature-2-review.md` without changing its findings. Failed or
  unresolved required checks result in No-Ship; fixes return to development
  and testing before another independent review.
- **Execution boundary:** This is an explicit handoff, not proof of
  automatic agent invocation or an enforced merge gate. Host support and
  invocation must be demonstrated for each execution environment.

## Safe recovery

If any step produces something that doesn't match its input (a spec with no Definition of Done, code that doesn't match the spec, tests that can't run), stop and surface that to a human rather than proceeding on a guess. This pipeline has no silent fallback.

## Memory demonstration

The [local memory pipeline](../memory_pipeline/memory-audit-report.md) demonstrates post-turn writes and just-in-time Feature 2 context assembly. It is an opt-in standalone runner, not an automatic hook into Copilot or the BA → Developer → Tester handoffs. Repository files remain authoritative, and its training tokenizer is not a verified token counter for the active assistant model.

## Human checkpoints

A human reviews and approves the output of step 1 (the spec, including its acceptance criteria, edge cases, dependencies, and metrics) before step 2 starts. After development, testing and review, a human reviews the implementation, test results and review recommendation before delivery or a completion claim. A reviewer recommendation does not replace the human decision. Between these checkpoints, work can proceed unless something trips the safe-recovery condition above.

## Running this in each tool

- **Claude Code:** use the three existing role files under `.claude/agents/` in order. The Copilot reviewer definition is a readable standard, but a Claude-specific reviewer and its execution have not been established.
- **GitHub Copilot:** use the matching prompt files in `.github/prompts/` (`ba-agent.prompt.md`, `developer-agent.prompt.md`, `tester-agent.prompt.md`) in order, then explicitly invoke the review agent in a host that has loaded it.
- **Codex / any `AGENTS.md`-reading CLI agent:** follow the stages in order, using the role definitions as readable instructions; do not claim independent agent execution unless it actually occurred.
- **Anyone without an agent tool:** follow the readable role definitions in order and clearly disclose that the review was not performed by an independent agent.
