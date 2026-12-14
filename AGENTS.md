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

## The one rule every agent follows here

**"develop this feature" is a standing instruction, not a one-off prompt.** 

Whenever anyone (human or agent) says:
- **"develop this feature: <intent>"** (primary trigger)
- "build this feature: <intent>"
- "implement this feature: <intent>"
- "create this feature: <intent>"
- "add this feature: <intent>"

...the work must go through the pipeline defined in **[`pipeline/orchestration.md`](pipeline/orchestration.md)** — Preflight → BA → Design → Developer → Tester → Reviewer, in that order, with the relevant skills and rules loaded dynamically. Do not skip straight to writing code.

**For AI Agents**: This trigger works identically across Claude, Copilot, CodeMie, and all AI platforms. See [`.ai-instructions.md`](.ai-instructions.md) for the complete platform-agnostic specification.

## Where things live

| What | Where |
|---|---|
| The orchestration pipeline (tool-agnostic, read this first) | `pipeline/orchestration.md` |
| Agent role definitions (Preflight / BA / Design / Developer / Tester / Reviewer) | `.claude/agents/*.md` — plain markdown with a small YAML header for Claude Code; readable as-is by any tool |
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
