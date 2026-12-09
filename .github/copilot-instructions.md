# Copilot instructions — ServiceForge

Read `AGENTS.md` at the repo root first — it is the tool-agnostic entry point every tool in this repo shares. This file only adds Copilot-specific pointers.

## The pipeline

Any "develop this feature: `<intent>`" request must go through `pipeline/orchestration.md` (BA → human spec approval → Developer → Tester → human completion review). Do not jump straight to writing code for a new feature.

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
