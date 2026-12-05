# Feature 2 — Implementation Plan

**Status:** The human approved the Feature 2 spec and baseline design for implementation on 2026-12-05. The [ADR](./architecture-adr.md)'s extensions remain proposals, not approved scope.

Estimates are rough effort ranges for planning, not measured durations. Work on release, notes, critic, identity, time, and status is conditional on human approval and appropriate separate feature specifications.

| ID / Task | Owner | Depends on | Output | Estimate | Done check |
|---|---|---|---|---|---|
| T-01 / Resolve requirements and approve design | Requirements agent and human reviewer | None | Approved baseline scope and build authorization; separate specs for any future extensions | 1–2 hours | The human approved the existing [Feature 2 spec](../../features/feature-2-parts-stock-reservation.md), [design review](./design-review.md), and baseline ADR; extensions are deferred. |
| T-02 / Prepare mock data | Build agent | T-01 | Seeded parts, reservations and successful request records; proposed extension data only if approved | 1–2 hours | Availability equals on-hand minus active reservations; no on-hand decrement or stored backorder; approved data resets on restart. |
| T-03 / Build protected backend actions **(highest risk)** | Build agent | T-02 | Stock and reservation APIs; approved release and critic controls | 3–5 hours | One protected operation checks the key and current availability and publishes the reservation and successful response together. One of two requests for the last unit succeeds; no-stock and failed checks leave no changes; accepted retries do not duplicate. If extensions are approved, repeated release restores stock only once and a failed or unavailable critic blocks finalization. |
| T-04 / Build reservation panel | Build agent | T-03 | Angular panel and service calls | 2–3 hours | Users select a scheduled job, enter a part and quantity, inspect stock and see full, partial, unavailable or error results. A new submission gets a new key; retries reuse it. Add notes or release controls only if separately approved. |
| T-05 / Test approved scope | Test agent | T-03, T-04 | Focused backend and UI tests and results against each applicable spec | 2–4 hours | Verify full, partial, zero-stock, invalid and ineligible requests; last-unit contention; replay and key conflicts; failed publication; and UI results. If extensions are approved, also verify double release, notes attempting to bypass rules, and critic rejection and unavailability. |
| T-06 / Review results and approve delivery | Human reviewer | T-05 | Delivery approval or specific corrections | 0.5–1 hour | The human reviews the implementation and test results against approved specs. Failures return to the build agent and are retested; no completion claim without approval. |

The baseline uses the existing in-memory store and [no-over-reservation rule](../../rules/no-over-reservation.md). Scheduling and travel-buffer behavior remain unchanged; no database, low-stock alerts, or calendar rebuild is planned. Planned tests have not been run.
