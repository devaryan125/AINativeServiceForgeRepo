# Feature 2 — Parts Stock and Reservation

## Overview

- **Status:** Candidate-built / in progress.
- **Intent:** Check part stock availability and reserve requested quantities for a scheduled job.
- **Depends on:** None — no named Feature 1 decision governs inventory behavior. Reservation requests reference jobs and statuses provided by Feature 1.

## In scope

- Check each known part's on-hand, reserved, and available quantities, where available equals on-hand minus active reservations.
- For a positive whole-unit request against an existing `SCHEDULED` job, reserve available units up to the requested amount. For partial stock, report the unfilled amount without storing it as an order or backorder.
- Reject unknown parts/jobs, ineligible jobs, invalid quantities, and requests when no stock is available.
- Apply reservation updates atomically and prevent concurrent over-reservation.
- Require an `Idempotency-Key` header: replay a previously accepted response for the same key and payload, and reject reuse of that key with a different payload. Do not cache validation or availability rejections for keys without a prior accepted request.
- Keep inventory, reservations, and successful idempotency records in the in-memory mock store.
- Add a Parts Reservation panel alongside the Technician Calendar; allow users to select an existing scheduled job using the existing API, enter a part ID and quantity, inspect stock, submit a reservation, and view the result.
- Show known part IDs, stock quantities and availability status in the reservation panel, with a way to refresh the list.
- Accepted reservations and their idempotency records remain active for the lifetime of the mock data; they are not automatically released or expired.

## Out of scope

- Backorder tracking or fulfillment; purchasing, replenishment, receiving, and stock adjustments.
- Low-stock alerts and external inventory integrations.
- Manual or automatic reservation release, expiry, consumption, transfer, or automatic cancellation when a job changes or is removed. A reservation critic is also outside this feature.
- Persisting idempotency records across application restarts.

## Definition of Done

- A stock check reports correct on-hand, reserved, and available quantities.
- A fully stocked request reserves the full quantity; a partially stocked request reserves only available units and reports the unfilled amount without persisting it.
- A zero-stock request is rejected without creating an order or reservation or changing state.
- Reservations for different jobs aggregate for the same part.
- Invalid quantities and unknown part/job references fail without state changes.
- Completed or cancelled jobs cannot receive new reservations.
- Concurrent requests cannot cause reserved stock to exceed on-hand stock.
- Accepted partial requests account for the requested quantity as reserved plus unfilled, with no unfilled quantity stored.
- A successful request retried with the same idempotency key and payload returns the original success without creating another reservation.
- Reusing a successful request's key with a different payload returns `409` and does not change state; rejected attempts without a prior successful key are not cached and are re-evaluated if retried.
- Missing or blank idempotency keys return `400` with `ApiError` and no state change.
- The Angular panel loads scheduled jobs from the existing API, lets the user inspect a part's stock and request a quantity, and displays full, partial, unavailable, and validation/error results.
- The Angular panel lists known parts and their current on-hand, reserved, available and availability status, and refreshes the list on request and after an accepted reservation.
- All rejected requests return the specified `ApiError` response.

## Artifacts this feature touches

- `pipeline/rules/no-over-reservation.md` — standing rule for the atomic stock check-and-reserve invariant
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java` — mock stock, reservations and idempotent responses
- `backend/src/main/java/com/serviceforge/dto/StockSummary.java`, `ReservationRequest.java`, `ReservationResponse.java` — API shapes
- `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` and `controller/PartsReservationController.java` — stock and reservation API
- `frontend/src/app/models/reservation.model.ts` and `services/parts-reservation.service.ts` — reservation types and HTTP calls
- `frontend/src/app/parts-reservation/` and `app.component.*`, `app.module.ts` — reservation panel alongside the calendar
- `backend/src/test/java/com/serviceforge/controller/PartsReservationAcceptanceTest.java` — backend acceptance and concurrency checks

## Requirements detail

### Dependencies

- **Feature 1 job model:** reservations reference jobs created by the scheduling feature. A job must exist and have status `SCHEDULED` when the reservation is made.
- **Feature 1 decisions:** no named calendar decision is required. The 45-minute travel buffer and half-open technician-booking interval rules do not affect stock calculations or reservation eligibility.
- **Project constraints:** use the in-memory mock store; do not introduce a database or external service.

### Definitions and assumptions

- **On-hand:** the seeded quantity of a part in the mock inventory.
- **Reserved:** the sum of active reservations for that part.
- **Available:** `onHand - reserved`.
- **Unfilled quantity:** requested quantity minus quantity reserved by the current request. It is returned only for a partially fulfilled request and is not stored as a backorder or future order.
- Quantities are whole, non-negative units; a reservation quantity must be a positive whole number.
- A request is made for exactly one part and one job.
- Every accepted reservation stays active for the lifetime of the mock data. Changes to a job's status do not release an existing reservation.
- A new logical reservation submission uses a new idempotency key. Retrying that same submission uses the original key; a successful same-key/same-payload retry replays the original result before re-checking current job status or stock. A new key evaluates current availability independently. No unfilled quantity from an earlier request is retained.

### Functional requirements

1. The system shall expose each known part's on-hand, reserved, and available quantities.
2. The system shall calculate reserved stock from active reservations and available stock as `onHand - reserved`.
3. The system shall allow a request for exactly one known part and one existing `SCHEDULED` job.
4. The system shall reject a request if its quantity is zero, negative, or fractional.
5. The system shall reject requests referencing an unknown part, unknown job, or job that is not `SCHEDULED`.
6. If available stock is positive, the system shall reserve `min(requested quantity, available quantity)`. If the request is only partially fulfilled, the system shall report the unfilled quantity without storing it as an order or backorder. On-hand stock shall remain unchanged.
7. If available stock is zero, the system shall reject the request with `409` and an `ApiError`; it shall not create an order or reservation or change state.
8. For an accepted request, reserved quantity plus unfilled quantity shall equal requested quantity. Unfilled quantity shall be zero when the full request is reserved and shall not be persisted.
9. Idempotency lookup, reservation validation, and successful reservation/key-response update shall be atomic, including when concurrent requests compete for the same remaining stock or key. The system shall not allow reserved stock to exceed on-hand stock.
10. A rejected request shall not create a reservation or change inventory or reservation values.
11. Validation errors shall follow project response conventions: malformed or invalid quantities return `400` with an `ApiError`; unknown part/job references return `404` with an `ApiError`; a job that is no longer scheduled or zero available stock returns `409` with an `ApiError`.
12. A successful response shall identify the requested quantity, reserved quantity, unfilled quantity, and outcome (`RESERVED` or `PARTIALLY_RESERVED`). A fully or partially fulfilled valid request returns `201`.
13. A reservation request shall include a non-blank `Idempotency-Key` HTTP header. A missing or blank header returns `400` with an `ApiError` and no state change.
14. The system shall atomically associate each accepted idempotency key with its request payload and original `201` response. A repeated key with the same part, job, and quantity shall replay that response without re-checking current job status or stock and without creating another reservation. A repeated key with a different payload shall return `409` with an `ApiError` and leave state unchanged.
15. Rejected attempts for a key with no prior successful reservation shall not be stored. A retry is evaluated again against current validation and stock state. A key already associated with a successful reservation continues to reject a different payload with `409`.
16. The Angular Parts Reservation panel shall load scheduled jobs using the existing technician/job APIs, accept a part ID and positive whole-unit quantity, show stock in the parts overview, and submit the reservation through an Angular service. It shall display full and partial reservation results and show unavailable or validation errors without representing a rejected request as successful.
17. The UI shall generate a distinct idempotency key for each new logical reservation submission and reuse that key when retrying that submission. Starting a new submission generates a new key.
18. Successful idempotency records shall remain available for the lifetime of in-memory mock data and reset when the application restarts.
19. The reservation panel shall list known part IDs with current on-hand, reserved and available quantities, distinguish available parts from out-of-stock parts, and refresh the list on request and after an accepted reservation.

### Use cases

- **UC-1 — Full stock:** When the requested quantity is less than or equal to available stock, reserve the full quantity and report unfilled quantity as `0`.
- **UC-2 — Partial stock:** When some stock is available, but less than requested, reserve all available units and report the remaining quantity as unfilled. Do not store an order or backorder for it.
- **UC-3 — No stock:** When no stock is available for a valid request, reject with `409`; create no order or reservation and leave state unchanged.
- **UC-4 — Multiple jobs:** When multiple jobs request the same part, aggregate reservations against the same available stock; never reserve more than on-hand stock.
- **UC-5 — Retried request:** When the same accepted reservation request is retried with its original key, replay the original response and do not create a second reservation.

### Acceptance criteria

1. **Stock summary:** Given a part with on-hand quantity `10` and active reservations totaling `3`, when stock is checked, the response reports on-hand `10`, reserved `3`, and available `7`.
2. **UC-1 — Fully stocked request:** Given a scheduled job and a part with available quantity `7`, when `4` units are requested, the system reserves `4`, reports unfilled quantity `0`, leaves on-hand unchanged, and reports available quantity `3`.
3. **UC-2 — Partial stock:** Given a scheduled job, a part with available quantity `3`, and a request for `5`, the system reserves `3`, reports unfilled quantity `2` and outcome `PARTIALLY_RESERVED`, reports available quantity `0`, and stores no order or backorder for the remaining `2`.
4. **UC-3 — No stock:** Given a scheduled job and a part with available quantity `0`, when `5` units are requested, the request returns `409` with an `ApiError`; no order or reservation is created and all inventory/reservation values remain unchanged.
5. **Exact available amount:** Given a part with available quantity `5`, when exactly `5` units are requested, the system reserves `5`, reports unfilled quantity `0`, and reports available quantity `0`.
6. **Reservations aggregate:** Given reservations for different scheduled jobs against the same part, when stock is checked, reserved equals the sum of those reservations.
7. **Invalid quantity:** Given any known part and scheduled job, when quantity is zero, negative, or fractional, the request returns `400` and inventory and reservation data remain unchanged.
8. **Unknown references:** When a request uses an unknown part ID or job ID, it returns `404` and does not change inventory or reservation data.
9. **Ineligible job:** When a request references a completed or cancelled job, it returns `409` and does not change inventory or reservation data.
10. **Concurrent requests:** Given only `5` units available, when concurrent valid requests collectively request more than `5`, accepted reservations total no more than `5`; each successful response reports its own unfilled amount; requests evaluated after stock reaches zero are rejected without state changes.
11. **New request:** Given the same part, job, and quantity are submitted as a new logical request with a new idempotency key, the request is independently evaluated against current availability; an unfilled quantity from the earlier request is not retained or ordered.
12. **Response shape:** Each accepted request returns `201` with requested quantity, reserved quantity, unfilled quantity, and outcome. Each rejected request returns the specified HTTP status and an `ApiError` body.
13. **Idempotent success retry:** Given a request was accepted with key `K`, when the same part, job, and quantity are submitted again with `K`, the response is the original `201` outcome and the reservation total is unchanged.
14. **Idempotency-key payload conflict:** Given key `K` was accepted for one payload, when `K` is submitted with a different part, job, or quantity, the request returns `409` with `ApiError` and reservation state is unchanged.
15. **Rejected request is not cached:** Given a request with key `K` has no prior successful reservation and is rejected for a validation or availability condition, when the same key and payload are submitted again, the request is evaluated against current state; if the rejection condition no longer applies, it may succeed.
16. **Missing idempotency key:** Given a valid reservation payload without a non-blank `Idempotency-Key`, the request returns `400` with `ApiError` and does not change state.
17. **Reservation panel:** Given scheduled jobs and known parts are available, the panel shows on-hand, reserved, and available values in the parts overview. When the user selects a scheduled job and part, enters a quantity, and submits a valid request, the panel displays its full or partial outcome.
18. **Panel errors and retry:** Given the panel submits a no-stock or invalid request, it displays the error without a success confirmation. A retry of the same logical submission reuses its key; a new logical submission uses a new key.
19. **Idempotency lifetime:** Given the application is running, accepted keys remain available to replay their responses; after restart, mock inventory and idempotency records are both reset.
20. **Replay precedes current-state validation:** Given a request succeeded, when its same key and payload are retried after stock is exhausted or the job status changes, the system replays the original `201` response and does not create another reservation.
21. **Part stock overview:** Given known parts, the panel lists each part's ID, stock quantities and availability status. Refreshing the list or accepting a reservation displays current stock; a failed refresh reports an error instead of presenting stale stock as current.

### Edge cases

- **Zero on-hand stock and no reservations:** Report available as `0`; reject a reservation request with `409`; create no order or reservation.
- **All on-hand stock already reserved:** Report available as `0`; reject further requests without mutation.
- **Request exactly equals availability:** Reserve the full request, report unfilled quantity `0`, and leave available at `0`.
- **Request exceeds positive availability:** Reserve the available amount and report the remainder as unfilled; do not persist the remainder.
- **Zero, negative, or fractional quantity:** Return `400`; preserve state.
- **Unknown part or job:** Return `404`; preserve state.
- **Completed or cancelled job before a new reservation:** Return `409`; preserve state.
- **Job status changes after a reservation succeeds:** Keep the existing reservation; do not auto-release or cancel it.
- **Same payload submitted as a new logical request with a new key:** Evaluate against current availability; do not retain any previously unfilled amount.
- **Concurrent requests compete for the final units:** Atomically allocate stock so total reservations cannot exceed on-hand.
- **Successful request retried with the same key and payload:** Replay the original success and do not create another reservation.
- **Successful key reused with a different payload:** Return `409` with `ApiError`; preserve all state.
- **Rejected request with no prior successful reservation retried with the same key:** Re-evaluate the request; rejected outcomes are not cached.
- **Absent or blank idempotency key:** Return `400` with `ApiError`; preserve all state.
- **Application restart:** Clear in-memory reservations and successful idempotency records together.
- **New reservation from the Angular panel:** Generate a new key; use existing APIs to load scheduled jobs and the parts overview to show availability.

### Metrics and verification targets

- **Availability calculation accuracy:** Stock checks where `available = onHand - reserved` and all values match current reservations. **Target:** 100%.
- **Stock invariant violations:** Observed states where `reserved > onHand` or `available < 0`. **Target:** 0.
- **Rejected-request mutation rate:** Rejected requests that change inventory or reservation state, divided by all rejected requests. **Target:** 0%.
- **Request quantity accounting accuracy:** Accepted requests where reserved quantity plus reported unfilled quantity differs from requested quantity. **Target:** 0%.
- **Idempotent replay accuracy:** Successful same-key/same-payload retries that replay the original response without adding a reservation. **Target:** 100%.
- **Acceptance criteria pass rate:** Passing acceptance criteria divided by all criteria above. **Target:** 100% before feature completion.
- These are feature correctness metrics for tests and acceptance review; they do not require a new telemetry or analytics system.
- No latency or throughput target is set because the feature uses in-memory mock data and no performance baseline has been defined.

### Error behavior

- **Invalid quantity or malformed request — 400:** No state change.
- **Unknown part or job — 404:** No state change.
- **Job not scheduled or no available stock — 409:** No state change.
- **Idempotency key reused with a different payload — 409:** No state change.
- **Valid request with full or partial stock — 201:** Reserve available units; on-hand is unchanged; report but do not store any unfilled quantity.
- **Successful same-key/same-payload retry — 201, replayed:** No state change beyond the original reservation.
