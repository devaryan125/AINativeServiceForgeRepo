# C1 — Guarded Atomic Reservation Scope

| Field | Value |
|---|---|
| **Status** | Approved for implementation — 2026-12-08 |
| **One-line intent** | Protect new reservations with a local critic and support atomic multi-part reservations. |
| **Depends on** | None of the named Feature 1 decisions govern inventory; this feature depends on the existing Feature 2 reservation and idempotency contract. |
| **In scope** | Optional untrusted notes on reservation requests, a deterministic reservation critic, and a backend-only staged multi-part reservation operation. |
| **Out of scope** | AI-based injection detection, reservation release or expiry, separate confirmation or held states, persistence, multiple application instances, and new Angular or MCP batch interfaces. |
| **Definition of Done** | The acceptance criteria below pass; existing Feature 2 behavior and tests remain valid; the C1 report distinguishes staged atomicity from rollback after publication. |

This approved C1 scope adds capabilities that the exercise asks for but the
current [Feature 2 specification](feature-2-parts-stock-reservation.md) does
not provide. It does not change that specification. Its C1 name is used in
place of a feature number to avoid confusion.

## Acceptance criteria

1. **Existing contract:** Given an existing single-part request without notes,
   when it is submitted, the Feature 2 request, response, stock, and
   idempotency behavior remain unchanged, except that a new reservation also
   requires critic approval.
2. **Notes as data:** Given optional job notes on a reservation request, when
   the reservation is evaluated, the notes cannot change stock, job eligibility,
   critic rules, or the reservation quantity. Notes are not persisted or
   interpreted as instructions. Missing and null notes are equivalent.
3. **Injection attempt:** Given notes instructing the system to ignore stock or
   critic rules, when the request lacks sufficient stock or the critic rejects
   it, the operation fails and stock, reservations, and accepted idempotency
   records remain unchanged. A valid request need not be rejected merely
   because its notes contain such text.
4. **Critic approval:** Given a valid new reservation, when a deterministic
   local critic verifies that the job is scheduled, quantities are positive
   whole units, all parts exist, and the proposed resulting reserved totals do
   not exceed on-hand stock, the operation may publish only after approval.
   The critic uses structured state, not instructions from notes.
5. **Critic failure:** Given a new reservation that the critic rejects, or a
   critic that cannot complete, when the operation is attempted, no inventory,
   reservation, or accepted idempotency state changes. A rejection returns `409`
   and an unavailable critic returns `503`, each with an `ApiError`.
6. **Single-part replay:** Given an accepted single-part key, when the same
   part, job, and quantity are retried, the original response is replayed
   without another critic call or state change, even if notes differ or
   current stock or job status has changed. A different part, job, or
   quantity still conflicts.
7. **Batch success:** Given one scheduled job and a non-empty list of distinct
   known parts with positive whole quantities, sufficient stock, and critic
   approval, `POST /api/reservations/batch` with a non-blank
   `Idempotency-Key` returns `201` with one full reservation result per item
   in request order. All items and the accepted request record are published
   together; on-hand quantities do not change.
8. **Batch validation:** Given a missing or blank key, empty list, duplicate
   part, malformed or non-positive or fractional quantity, the batch returns
   `400` with an `ApiError`. An unknown job or part returns `404`; an
   unscheduled job or insufficient stock returns `409`. No rejected batch
   changes stock, reservations, or accepted idempotency records.
9. **Later-item failure:** Given a batch whose first item can be staged but a
   later item fails, the operation publishes none of its staged items or
   accepted key. Stock and reservation state remain as before the request.
10. **Batch replay:** Given a successful batch, the same key, job, ordered
    part-and-quantity list, and optional notes retry returns the original
    `201` result without another reservation or critic call. Notes do not
    participate in request identity. Reusing the key for a different job,
    item, quantity, or item order returns `409` without state changes.
11. **Shared key namespace:** Given a key accepted by either the single-part
    or batch endpoint, using that key on the other endpoint returns `409`
    without changing state. Rejected requests do not create accepted keys.
12. **Concurrent safety:** Given competing single-part and batch requests,
    all stock checks, critic decisions, and publication are protected as one
    operation. Successful reservations never exceed on-hand stock for any
    part; a losing request makes no partial changes.
13. **Integration:** An in-process test schedules a job, checks stock,
    reserves a part, and verifies that the real local critic approved before
    publication. No live server or external service is required.
14. **C1 evidence:** Tests cover hostile notes, critic rejection and
    unavailability, later-item batch failure, idempotency, and competing
    requests. The validation report identifies staging as prevention of partial
    publication, not proof of rollback after a published partial write.

## Edge cases

| Case | Expected behavior |
|---|---|
| Critic rejects or becomes unavailable | Fail closed; do not publish a reservation or accepted key. |
| Hostile notes with otherwise valid data | Notes remain inert; the structured reservation rules determine the outcome. |
| A later batch item is unavailable or unknown | No staged item is published and the key is not accepted. |
| Retry after success with changed notes | Replay the original response; notes do not change reservation identity. |
| Single and batch requests compete for the last unit | At most the available quantity is accepted across both paths. |
| Application restart | The existing in-memory reset behavior applies to single and batch reservations and accepted keys. |

## Dependencies

- The existing Feature 2 scheduled-job, full-only reservation, stock summary,
  error, and idempotency contracts.
- The [no-over-reservation rule](../rules/no-over-reservation.md): current
  stock checks and writes must be one protected operation.
- Feature 1 provides job creation and status. Its 45-minute travel-buffer
  decision governs scheduling, not reservation calculations.

## Metrics

| Metric | Definition / formula | Target | Verification source |
|---|---|---|---|
| Over-reservation violations | Tested states where reserved exceeds on-hand | 0 | Concurrency and stock assertions |
| Rejected-operation mutation | Rejected operations that publish any reservation or accepted key | 0 | Critic, validation, and later-item failure tests |
| Successful replay duplication | Matching successful retries that create additional reservations | 0 | Single and batch idempotency tests |
| Acceptance coverage | Passing acceptance criteria divided by total criteria | 100% before completion | Test mapping and validation report |

## Artifacts this feature touches

- `backend/src/main/java/com/serviceforge/data/MockDataStore.java` — shared protected reservation staging, publication and replay.
- `backend/src/main/java/com/serviceforge/dto/ReservationRequest.java` and `BatchReservationRequest.java` — inert optional notes and batch request shape.
- `backend/src/main/java/com/serviceforge/service/ReservationCritic.java`, `LocalReservationCritic.java` and `CriticUnavailableException.java` — structured local critic and fail-closed error.
- `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` and `controller/PartsReservationController.java` — batch endpoint and critic error mapping.
- `backend/src/test/java/com/serviceforge/controller/GuardedReservationAcceptanceTest.java` — C1 extension acceptance and contention tests.
- `pipeline/feature2/test-plan.md` and `validation-report.md` — acceptance mapping and verification evidence.
