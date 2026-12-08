# Feature 2 — Parts Reservation ADR

**Status:** Baseline approved for implementation on 2026-12-05 and candidate-built; completion review is pending. On 2026-12-08 the separate [C1 reservation scope](../../features/feature-c1-guarded-reservations.md) was approved and implemented locally: its critic, inert request notes and staged batch operation supersede the corresponding proposals below. Release and identity remain proposals.

**Related specification:** [Feature 2 — Parts Stock and Reservation](../../features/feature-2-parts-stock-reservation.md)

**Policy revision:** The user subsequently selected full-only reservations for both the application and MCP, superseding the earlier partial-fulfillment decision.

## Context

Two users may request the last unit of a part for different scheduled jobs. Only one can reserve it. ServiceForge uses an Angular UI, a Spring Boot backend, and an in-memory store that resets on restart. Feature 2 does not change scheduling; the separately approved 45-minute travel buffer is enforced.

## Decision

- **Angular:** Add a reservation panel beside the calendar. Show stock and successful reservation or error results. Use a new request ID for each submission and reuse it for retries.
- **Spring Boot:** Route application and MCP reservations through the same protected action. Within it, check the request ID, validate the scheduled job and part, calculate current availability, and save the accepted reservation and request result together. If stock is insufficient or a check fails, save nothing.
- **Duplicate requests:** Replay the original result for a successful request with the same ID and details; reject reuse of that ID with different details. Do not cache rejected requests.
- **MockDataStore:** Keep parts and accepted reservations in memory, keyed by idempotency key. Available stock is on-hand stock minus accepted reservations; reserving does not change on-hand stock. One combined record stores the job, part, requested and reserved quantities; the response is derived from it. The simulated publication-failure test covers a failure before the record is written, not a failure after publication.
- **Proposed release extension:** Under the same protection, change an active reservation to released once. Repeating the release does not increase availability again.
- **Proposed critic and notes extensions:** Run a trusted, local critic on the proposed reservation before finalization. A rejection or unavailable critic prevents finalization and leaves stock unchanged. Job notes are context only and cannot override system rules or the critic.

**Original scope boundary:** Release, notes, the critic, user identity, time, and status are not in the Feature 2 specification. The separately approved C1 scope defines critic and notes behavior; release, identity, time and status remain outside that scope.

## Reason

Keeping the stock check and reservation write in one protected action prevents two requests from claiming the same last unit. Checking stock first and saving later would allow both requests to see the same availability. Request IDs also prevent retries from creating duplicates.

## Impact

**Risk:** Reservations and request IDs disappear on restart, and a process-local lock cannot protect multiple application instances. **Response:** Treat this as a single-instance mock design, make the reset clear to users, and require a separately approved transactional design before adding persistence or multiple instances.
