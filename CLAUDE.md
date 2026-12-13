# CLAUDE.md — ServiceForge (Claude Code)

@AGENTS.md

The above import brings in the tool-agnostic project rules. Everything below is Claude-Code-specific.

## 🎯 CRITICAL: Orchestration Trigger Detection

**WHEN YOU (Claude Code) SEE ANY OF THESE EXACT PHRASES:**

```regex
^(develop|build|implement|create|add)\s+this\s+feature:\s*(.+)$
```

**Examples:**
- "develop this feature: low stock alerts"
- "build this feature: technician dashboard"
- "implement this feature: job scheduling"
- "create this feature: parts inventory"
- "add this feature: customer portal"

**YOU MUST IMMEDIATELY DO THIS (NO EXCEPTIONS):**

1. ✅ Load `pipeline/orchestration.md` and follow stages 0-7 in exact order
2. ✅ Create state: `~/.serviceforge/runs/feature-N-run-001/state.json` using `controls.initialize_state()`
3. ✅ Run Stage 0 (Preflight) - this is HARD-ENFORCED by code
4. ✅ Call `ba-agent` via Agent tool with the intent
5. ✅ Wait for human approval before proceeding to next stage
6. ✅ Continue through all stages: Design → Developer → Tester → Reviewer → Memory → Delivery

**YOU MUST NOT DO ANY OF THESE:**

❌ Explore the codebase first  
❌ Ask clarifying questions before starting  
❌ Write code yourself  
❌ Skip any stage  
❌ Call `python -m pipeline.forge` (that's for external CLI use only)  
❌ Deviate from pipeline/orchestration.md flow  

**WHY THIS IS CRITICAL:**

The trigger phrase means: "Execute the full pipeline NOW". Not "think about it", not "explore", not "ask questions" - EXECUTE.

Preflight enforcement is automatic (code level). Your job is to orchestrate the stages.

**Reliability: ~95%** - You will interpret these instructions probabilistically, but they are as explicit as possible.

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
