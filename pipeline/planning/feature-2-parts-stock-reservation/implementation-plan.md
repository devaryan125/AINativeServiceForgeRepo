# Feature 2 — Implementation Plan

**Status:** The human approved the Feature 2 spec and baseline design for implementation on 2026-12-05. The baseline is candidate-built; human completion review is pending. The [ADR](./architecture-adr.md)'s extensions remain proposals, not approved scope.

The user subsequently selected full-only reservations for the application and MCP, superseding partial fulfillment; the revision awaits completion review.

Estimates are rough effort ranges for planning, not measured durations. Work on release, notes, critic, identity, time, and status is conditional on human approval and appropriate separate feature specifications.

| ID / Task | Owner | Depends on | Output | Estimate | Done check |
|---|---|---|---|---|---|
| T-01 / Resolve requirements and approve design | Requirements agent and human reviewer | None | Approved baseline scope and build authorization; separate specs for any future extensions | 1–2 hours | The human approved the existing [Feature 2 spec](../../features/feature-2-parts-stock-reservation.md), [design review](./design-review.md), and baseline ADR; extensions are deferred. |
| T-02 / Prepare mock data | Build agent | T-01 | Seeded parts, reservations and successful request records; proposed extension data only if approved | 1–2 hours | Availability equals on-hand minus active reservations; no on-hand decrement or stored backorder; approved data resets on restart. |
| T-03 / Build protected backend actions **(highest risk)** | Build agent | T-02 | Stock and reservation APIs | 3–5 hours | One protected operation checks the key and current availability and publishes the reservation and successful response together. One of two requests for the last unit succeeds; no-stock and failed checks leave no changes; accepted retries do not duplicate. If extensions are approved, repeated release restores stock only once and a failed or unavailable critic blocks finalization. |
| T-04 / Build reservation panel | Build agent | T-03 | Angular panel and service calls | 2–3 hours | Users select a scheduled job, enter a part and quantity, inspect stock and see full reservation or error results. A new submission gets a new key; retries reuse it. Add notes or release controls only if separately approved. |
| T-05 / Test approved scope | Test agent | T-03, T-04 | Focused backend and UI tests and results against each applicable spec | 2–4 hours | Verify full, insufficient-stock, zero-stock, invalid and ineligible requests; last-unit contention; replay and key conflicts; failed publication; and UI results. If extensions are approved, also verify double release, notes attempting to bypass rules, and critic rejection and unavailability. |
| T-06 / Review results and approve delivery | Human reviewer | T-05 | Delivery approval or specific corrections | 0.5–1 hour | The human reviews the implementation and test results against approved specs. Failures return to the build agent and are retested; no completion claim without approval. |

The baseline uses the existing in-memory store and [no-over-reservation rule](../../rules/no-over-reservation.md). Feature 2 does not change scheduling; the separately approved 45-minute travel buffer is now enforced. No database, low-stock alerts, or calendar rebuild is planned.

## Historical verification before full-only revision

- The full backend suite passed 32 tests before the two additional reservation tests were added. Subsequently, the reservation acceptance suite passed all 15 tests, including two competing requests for one unit and a simulated failure before publication. The failure test does not simulate a write that fails after publication.
- The Angular build passed. A live UI test reserved one unit for a scheduled job, displayed the successful result, and updated the stock table. After clicking retry, the displayed result and backend stock remained unchanged; the retry's network response was not inspected.
- Full, partial, zero-stock, invalid and ineligible requests, replay and key conflicts had backend acceptance coverage under the earlier policy. The complete set of UI outcomes was not verified live.

## Verification of full-only revision

- The backend suite passed 36 tests, including sufficient and insufficient stock, contention, replay and key conflicts, and failure before publication.
- The Angular build passed. The revised full-only UI flow has not been verified live.
- Five MCP tests passed, including a real stdio client with a local HTTP fixture, insufficient-stock rejection, retry, and an older-backend response warning. A live MCP-to-Spring end-to-end run has not been performed.
- T-05 remains subject to review against all applicable acceptance criteria; T-06 requires human completion review.
