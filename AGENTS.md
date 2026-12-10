# AGENTS.md — ServiceForge

This file is the entry point any coding agent (Claude Code, GitHub Copilot, Codex CLI, or equivalent) should read first when working in this repository. It is intentionally tool-agnostic — every tool-specific file in this repo (`.claude/`, `.github/`) points back to it and to `pipeline/orchestration.md`.

## What this repo is

**ServiceForge** is a Field Service Management platform: work orders, technician scheduling, parts inventory, a customer portal, SLA tracking, mobile dispatch. This boilerplate ships with **Feature 1 — Technician Availability Calendar** already built, as the worked reference for everything built on top of it.

- **Backend:** Java 17, Spring Boot 3, in-memory mock data (no real database — this is a training boilerplate, not a production system).
- **Frontend:** Angular, calling the backend REST API, mock data end to end.

## How to run it

```bash
# Backend (from /backend)
mvn spring-boot:run          # serves http://localhost:8080

# Frontend (from /frontend)
npm install
npm start                    # serves http://localhost:4200
```

## ⚠️ CRITICAL: The One Rule Every Agent MUST Follow

### 🚨 TRIGGER PHRASE DETECTED → RUN ORCHESTRATOR

**When you see this exact phrase:**

> **"Develop this feature: <intent>"**

**YOU MUST IMMEDIATELY:**

1. ❌ **STOP** - Do NOT implement the feature manually
2. ❌ **DO NOT** write code directly
3. ❌ **DO NOT** bypass the pipeline

**INSTEAD:**

4. ✅ **RUN THIS COMMAND:**
   ```bash
   python pipeline/run_pipeline.py --intent "<the feature intent>"
   ```

5. ✅ **FOLLOW** the orchestrator's instructions at each stage
6. ✅ **USE** the proper tooling (controls.py, evidence.py, memory_pipeline)
7. ✅ **SCAN** every file for secrets before writing
8. ✅ **WAIT** for human approval at gates

### Why This Matters:

- **State Tracking:** All stages must be recorded in state.json
- **Memory Pipeline:** Context must be read from and written to memory_pipeline
- **Evidence Collection:** Tests, logs, and artifacts must be captured properly
- **Secrets Scanning:** Every file write must be scanned with gitleaks
- **Verification:** All work must pass verification checks
- **Auditability:** Complete audit trail must be maintained

### The Pipeline Flow:

The orchestrator will guide you through:

1. **Preflight** - Automated checks (wiring, hooks, workspace)
2. **BA Stage** - Generate specification (you do this using BA agent instructions)
3. **Spec Approval** - Human gate (wait for approval)
4. **Design Stage** - Generate implementation plan (you do this)
5. **Design Approval** - Human gate (wait for approval)
6. **Developer Stage** - Implement code (you do this, with secrets scanning)
7. **Tester Stage** - Write and run tests, collect evidence (you do this)
8. **Reviewer Stage** - Review code (you do this)
9. **Completion** - Human gate (final approval)
10. **Verification** - Automated checks
11. **Memory Write** - Store context for future features

### For More Details:

See **[`pipeline/orchestration.md`](pipeline/orchestration.md)** for the complete pipeline specification.

## Where things live

| What | Where |
|---|---|
| The orchestration pipeline (tool-agnostic, read this first) | `pipeline/orchestration.md` |
| Agent role definitions (BA / Developer / Tester) | `.claude/agents/*.md` — plain markdown with a small YAML header for Claude Code; readable as-is by any tool |
| Skills (reusable how-to knowledge) | `.claude/skills/*/SKILL.md` |
| Feature specifications (one file per feature — see the [feature-spec convention](pipeline/features/feature-1-technician-availability.md)) | `pipeline/features/feature-N-<slug>.md` |
| Decisions made while building a feature (what later features must remember) | `pipeline/decisions/feature-N-decisions.md` |
| Project-wide rules | [`pipeline/rules/`](pipeline/rules/) — read and follow the applicable rules; currently includes [no-overlap-booking.md](pipeline/rules/no-overlap-booking.md) and [no-over-reservation.md](pipeline/rules/no-over-reservation.md) |

## Coding conventions

- **Booking:** follow [`pipeline/rules/no-overlap-booking.md`](pipeline/rules/no-overlap-booking.md): reject overlapping technician job intervals, reject invalid time ranges, and preserve the documented half-open interval boundaries.
- **Inventory:** follow [`pipeline/rules/no-over-reservation.md`](pipeline/rules/no-over-reservation.md): perform the availability check and reservation write as one protected operation, and never reserve more than on-hand stock.
- **Backend (Java/Spring Boot):** package-by-layer (`model`, `data`, `service`, `controller`, `dto`); constructor injection, no field injection; REST endpoints return `ResponseEntity<T>`; validation errors return `400` with an `ApiError` body; not-found returns `404` with an `ApiError` body.
- **Frontend (Angular):** one component per screen area under `src/app/`; HTTP calls isolated in `services/`; no business logic in components — components render and delegate.
- **Both:** no real database, no external services — mock/in-memory data only, seeded at startup. Do not introduce a database dependency without an explicit decision recorded in `pipeline/decisions/`.

## Cross-tool notes

- **Codex / any AGENTS.md-aware CLI agent:** you're already reading the right file. Go to `pipeline/orchestration.md` next.
- **GitHub Copilot:** see `.github/copilot-instructions.md` and the reusable prompt files in `.github/prompts/`.
- **Claude Code:** see `CLAUDE.md` — it imports this file and adds the subagent/skill wiring specific to Claude Code.
