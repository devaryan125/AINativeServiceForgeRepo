# C1 test plan: Feature 2 Parts Stock and Reservation

## Scope and sources

The acceptance criteria (ACs) and edge cases are from the
[current local Feature 2 spec](../features/feature-2-parts-stock-reservation.md).
The [no-over-reservation rule](../rules/no-over-reservation.md) requires an
atomic check and write. An insufficient-stock response is `409`, not the
`400` shown in the homework's example.

Priorities: H = critical behavior or safety; M = other required behavior.
Estimates: S = small, M = moderate, L = large. These are relative estimates,
not measured durations. Existing tests may cover multiple cases.

| Ref | Test case and observable result | Category | Priority | Est. | Dependencies / mocks |
|---|---|---|---|---|---|
| AC 1 | On-hand 10 and reserved 3 report available 7. | Correctness | H | S | In-memory stock and reservations |
| AC 2 | Reserve 4 of 7 for a scheduled job; report 4 reserved, 0 unfilled, unchanged on-hand and 3 available. | Correctness | H | M | Scheduled job, stock, new key |
| AC 3 | Request 5 of 3; return 409 and preserve reservations and stock. | Correctness | H | S | Scheduled job, stock, new key |
| AC 4 | Request stock with none available; return 409 with no reservation or inventory change. The order-record check is not applicable because this feature has no order model. | Correctness | H | S | Empty or fully reserved stock |
| AC 5 | Request exactly the available quantity; reserve all and report zero available and unfilled. | Boundary | H | S | Scheduled job, stock |
| AC 6 | Reserve the same part for different jobs; stock summary aggregates both reservations. | Correctness | H | M | Two scheduled jobs |
| AC 7 | Zero, negative and fractional quantities return 400 and do not mutate state. | Validation | H | M | Valid job and part |
| AC 8 | Unknown part and unknown job each return 404 and preserve state. | Contract | H | S | Unknown IDs |
| AC 9 | Completed and cancelled jobs each return 409 and preserve state. | Validation | H | M | Jobs with both statuses |
| AC 10 | Competing two-unit requests for five available units yield at most two successes and one remaining unit. | Concurrency | H | L | Concurrent workers, shared store, distinct keys |
| AC 11 | The same part, job and quantity with a new key is evaluated as a new request using current availability. | Idempotency | H | M | Two distinct keys |
| AC 12 | Successful response has 201 and required quantities and outcome; each rejection has its specified status and ApiError. | Contract | H | M | Valid and rejected requests |
| AC 13 | Repeat an accepted key and payload; replay the original 201 response without an additional reservation. | Idempotency | H | M | Same key and payload |
| AC 14 | Reuse an accepted key with each changed payload field; return 409 with ApiError and unchanged state. | Idempotency | H | M | Same key, changed part/job/quantity |
| AC 15 | A rejected request with an unused key is re-evaluated and may succeed after the rejecting condition changes. | Idempotency | H | M | Controlled eligibility or stock condition |
| AC 16 | Missing and blank keys return 400 with ApiError and do not change state. | Validation | H | S | Missing and blank headers |
| AC 17 | Panel displays scheduled jobs and part quantities; successful submission displays its outcome. | UI integration | H | L | Angular component/service and mocked API |
| AC 18 | Panel shows errors without success; retry uses the same key and a new submission uses a different key. | UI integration | H | L | Mocked API, deterministic keys |
| AC 19 | Accepted keys replay while the app runs; after restarting the isolated Spring Boot application context, seeded inventory and idempotency records are reset. | Lifecycle | M | L | Two application contexts in one JVM, isolated ports; no shared live data |
| AC 20 | Replay an accepted request after stock is exhausted or job status changes; return the original 201 without another reservation. | Idempotency | H | M | Same key, changed state |
| AC 21 | Panel lists ID, quantities and status; refresh and success show current stock; a failed refresh reports an error, not stale stock. | UI integration | H | L | Mocked successive API responses |

## Additional edge and cross-cutting cases

| Ref | Test case and observable result | Category | Priority | Est. | Dependencies / mocks |
|---|---|---|---|---|---|
| Spec edge cases / AC 4, 5 | Cover zero on-hand, fully reserved stock, exact availability and positive-but-insufficient availability. | Boundary | H | M | Controlled in-memory stock |
| Spec edge / AC 9, 20 | A status change after success does not release the existing reservation; a new request is evaluated against current status. | State transition | H | M | Scheduled then changed job |
| Spec edge / AC 10 | Two concurrent requests for the last unit yield one full success and no over-reservation. | Concurrency | H | L | Shared store and workers |
| Spec edge / AC 11, 13-16, 19 | Exercise new/reused/missing keys, rejection retry and lifecycle reset, including state preservation. | Idempotency | H | L | Keys and isolated store |
| Stock-tool contract | Check valid SKU and unknown SKU, inputs and structured output; simulate a stock lookup timeout and verify an explicit error. | Contract | H | M | Mock MCP/backend transport; no live service |
| Travel-buffer independence / spec dependency | For scheduled jobs with differing scheduling details, equivalent reservation inputs produce equivalent stock outcomes. Scheduling rules remain Feature 1's responsibility. | Correctness | M | M | Scheduled job fixtures, independent stock |
| Reservation path | Exercise an existing scheduled job, stock check and reservation against the in-memory service/controller. | Integration | H | L | In-process backend; no deployment |
| Notes / critic extension | Test adversarial notes, critic approval, rejection and unavailability against the separately approved C1 scope. Do not claim a pass before the tests run. | Security / integration | H | L | [Approved C1 scope](../features/feature-c1-guarded-reservations.md) |

The behavioral travel-buffer test checks observable independence for the
selected scenarios; it does not prove that no code reads a constant.
The stock lookup is in-memory in the application, so a network timeout is a
tool boundary check, not an invented timeout on `PartsReservationService`.
The assignment's mid-reservation rollback example must be evaluated against
the current single-record atomic publication design; a simulated failure
before publication must not be reported as proof of rollback after publication.

## Approved C1 extension test plan

The [approved C1 scope](../features/feature-c1-guarded-reservations.md)
adds the following cases. These are planned coverage, not test results.

| AC | Planned verification |
|---|---|
| 1 | Existing single-part requests and Feature 2 regressions remain compatible. |
| 2-3 | Omitted, null, normal and hostile notes remain data; hostile notes cannot bypass insufficient stock or critic rejection. |
| 4-5 | The real critic checks structured reservation state; rejection and unavailability leave stock, reservations and keys unchanged and return the specified errors. |
| 6 | A successful single-part replay ignores changed notes and current state and does not invoke the critic again. |
| 7-8 | A valid batch returns ordered full results; invalid keys, items, jobs and stock return their specified errors without mutation. |
| 9 | After a first item is staged, a later item fails; no item or key is published. |
| 10-11 | Batch retries replay without a critic call or duplicate write; changed payloads and cross-endpoint key reuse conflict. |
| 12 | Competing single and batch requests cannot over-reserve or publish a partial batch. |
| 13 | In-process scheduling, stock check and single reservation use the real approving critic. |
| 14 | Report actual test evidence and the remaining post-publication rollback limitation. |

## Pipeline and risks

The current [orchestration](../orchestration.md) describes a Tester stage but
does not itself establish that an agent is automatically invoked or that
test output is captured. Any automation change requires review and actual
verification. The repo's current
[Feature 1 decision](../decisions/feature-1-decisions.md) records that
overlap detection and the travel buffer have been implemented; do not
repeat the homework's old known-bug claim as the current state without
verification. Feature 2 tests do not independently establish all scheduling
correctness.

Results and actual times are recorded separately after execution; a planned
case is not a passing test.
