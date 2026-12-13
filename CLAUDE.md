# CLAUDE.md — ServiceForge (Claude Code)

@AGENTS.md

The above import brings in the tool-agnostic project rules. Everything below is Claude-Code-specific.

## Automatic Orchestration (via Hook)

This repo uses a **user-prompt-submit hook** (`.claude/hooks/orchestration-trigger.sh`) that automatically detects trigger phrases and injects orchestration context.

**UNIVERSAL TRIGGER** (works across all AI platforms):

Any of these phrases trigger the orchestration pipeline:
- **"develop this feature: <intent>"** (primary)
- "build this feature: <intent>"
- "implement this feature: <intent>"
- "create this feature: <intent>"
- "add this feature: <intent>"

See [`.ai-instructions.md`](.ai-instructions.md) for the complete platform-agnostic specification.

**How it works:**
1. User says: `"develop this feature: <intent>"`
2. Hook detects trigger phrase automatically
3. Injects ORCHESTRATION MODE context
4. Claude Code acts as orchestrator following `pipeline/orchestration.md`
5. Calls agents in sequence: ba-agent → design-agent → developer-agent → tester-agent → review-agent

**Reliability: ~90-95%** - Hook always runs, but LLM interpretation is probabilistic.

## Subagents

This repo defines five subagents under `.claude/agents/`, matching the roles in `pipeline/orchestration.md`:

- `ba-agent` — turns a feature intent into a committed spec under `pipeline/features/`.
- `design-agent` — turns an approved spec into an implementation plan and ADR under `pipeline/planning/`.
- `developer-agent` — implements a committed spec into working code, loading the relevant skills and rules.
- `tester-agent` — writes and runs tests against a spec's Definition of Done.
- `review-agent` — independently reviews implementation against spec and checklist, produces Ship/No-Ship verdict.

## Skills

Skills live under `.claude/skills/<skill-name>/SKILL.md` (standard Claude Agent Skills format) and are loaded automatically when relevant:

- `build-code-skill` — backend + frontend stack conventions for this repo.
- `spec-generation-skill` — how the BA agent turns intent into a feature spec.
- `design-planning-skill` — how to create implementation plans and ADRs with proper task breakdown.
- `migration-safety-skill` — how to evolve the mock data model without breaking existing consumers (there is no real database, but the same discipline applies to the in-memory model).

## Memory note for this repo

Feature-by-feature decisions (the facts a later feature may need to retrieve) are logged under `pipeline/decisions/`, one file per feature — starting with `pipeline/decisions/feature-1-decisions.md`. Do not rely on conversation history alone to carry these facts forward; they are committed here specifically so they can be retrieved on demand instead of kept in context permanently.
