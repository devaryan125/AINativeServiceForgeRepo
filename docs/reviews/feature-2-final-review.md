# Independent final review — Feature 2 / C1 / C2

**Scope and revisions.** Base: committed `HEAD 5ab40fad22657b38c45fcfd797da0a845346a588`. The reviewed working-tree scope is the user-listed uncommitted paths; unrelated pre-existing lockfiles and caches are excluded. The final scanned snapshot is identified as tree `082cc4e9b7364c1a762c1f09423bd876dde4a639`; there is no final commit. Requirements are the committed `pipeline/features/feature-2-parts-stock-reservation.md` and `pipeline/features/feature-c1-guarded-reservations.md`, as present at base `5ab40fad22657b38c45fcfd797da0a845346a588`. The user selected these specs because no Jira story was provided. **No Jira fetch was made.**

I read `AGENTS.md`, `pipeline/orchestration.md`, the checklist, both specs, the Feature 1 decision, the Feature 2 ADR and planning records, both committed rules, relevant implementation and test paths, and supplied verification and scan evidence. This was read-only; I did not run tests or the scanner. The runner evidence reports backend 55, frontend 4, MCP 6; verification-harness tests 6 and hook tests 4 passed. Those tests ran against a working tree matching snapshot `a877e58f994d1ab548e8ea1bb651b546291b3ba7` before and after the runs. The supplied Gitleaks v8.24.2 report says no leaks on the isolated-index diff for final snapshot `082cc4e9b7364c1a762c1f09423bd876dde4a639`.

## 1. Acceptance criteria

### 1.1 — **Pass** (aggregate)

Every Feature 2 criterion below passes on code inspection and substantive test assertions. Evidence does not establish a separate-JVM restart test; the in-memory reset is supported by the Spring context restart test and store initialization.

**Feature 2 — `pipeline/features/feature-2-parts-stock-reservation.md`**

| AC | Result and evidence |
|---|---|
| 1. Stock summary | **Pass** — `MockDataStore.getStock`; `PartsReservationAcceptanceTest.stockCheckReportsOnHandReservedAndAvailable`. |
| 2. Fully stocked request | **Pass** — `MockDataStore.reserve`; `reservationOfFourFromSevenLeavesThreeAvailable`. |
| 3. Insufficient stock | **Pass** — `requireStock` precedes publication; `fullAndExactRequestsSucceedAndInsufficientStockIsRejected` checks 409 and unchanged stock. |
| 4. No stock | **Pass** — `zeroStockRejectedWithoutStateChange` checks 409 and unchanged state. “No order” is not applicable: this feature has no order model. |
| 5. Exact available amount | **Pass** — `fullAndExactRequestsSucceedAndInsufficientStockIsRejected`. |
| 6. Reservations aggregate | **Pass** — `MockDataStore.getStock`; `reservationsForDifferentJobsAggregate`. |
| 7. Invalid quantity | **Pass** — `quantity`; `invalidQuantitiesAndUnknownReferencesDoNotChangeState` checks zero, negative and fractional inputs. |
| 8. Unknown references | **Pass** — not-found paths and controller handlers; same acceptance test checks unknown part/job and unchanged stock. |
| 9. Ineligible job | **Pass** — `scheduledJob`; `completedAndCancelledJobsCannotReceiveReservations`. |
| 10. Concurrent requests | **Pass** — synchronized store operations; `concurrentRequestsCannotOverReserve` and `twoRequestsForTheLastUnitHaveExactlyOneWinner`. |
| 11. New request | **Pass** — `identicalRequestWithNewKeyUsesCurrentStock`. |
| 12. Response and error shape | **Pass** — `PartsReservationController` response/exception mappings; `allRejectedRequestsReturnSpecifiedApiError` and success assertions. |
| 13. Idempotent success retry | **Pass** — existing-key lookup precedes revalidation; `successfulRetryReplaysOriginalResponseEvenAfterStockAndStatusChange`. |
| 14. Key payload conflict | **Pass** — key lookup and `successfulKeyConflictsAndRejectedKeysAreReevaluated` check changed part, job and quantity. |
| 15. Rejected request not cached | **Pass** — failed paths do not publish; `successfulKeyConflictsAndRejectedKeysAreReevaluated` and `rejectedInsufficientRequestDoesNotClaimItsIdempotencyKey`. |
| 16. Missing or blank key | **Pass** — `requireKey`; `missingOrBlankIdempotencyKeyReturns400AndDoesNotMutate`. |
| 17. Reservation panel | **Pass** — component, template and reservation service; Angular test `renders scheduled jobs and stock, then displays success and refreshed stock`. |
| 18. Panel errors and retry | **Pass** — service key lifecycle; Angular tests check error display, retry-key reuse, new key and invalid input. |
| 19. Idempotency lifetime | **Pass** — in-memory `MockDataStore` initialization; `restartingApplicationResetsStockAndAcceptedKeys` checks reset across Spring application contexts. Separate JVM restart was not tested. |
| 20. Replay before current-state validation | **Pass** — existing-key lookup precedes job/stock checks; `successfulRetryReplaysOriginalResponseEvenAfterStockAndStatusChange`. |
| 21. Part stock overview | **Pass** — component/template list and refresh behavior; `partsListReportsCurrentStockForEachPart` and Angular refresh/failure tests. |

### 1.2 — **Pass** (aggregate)

All approved C1 criteria pass on implementation inspection, test bodies and the validation mapping. Staging prevents partial publication; it is **not** evidence of rollback after a partially published write.

**Approved C1 — `pipeline/features/feature-c1-guarded-reservations.md`**

| AC | Result and evidence |
|---|---|
| 1. Existing contract | **Pass** — single path retains Feature 2 behavior and invokes the critic; `realCriticApprovesScheduledJobBeforeAnyPublication`. |
| 2. Notes as data | **Pass** — notes do not reach the critic or persist; `notesAreInertForValidAndInsufficientRequests`. |
| 3. Injection attempt | **Pass** — hostile notes cannot bypass tested stock/critic rejection; `notesAreInertForValidAndInsufficientRequests` and `criticRejectionAndUnavailabilityFailClosedForBothEndpoints`. No general prompt-injection guarantee is claimed. |
| 4. Critic approval | **Pass** — `LocalReservationCritic.approve` validates structured proposal; store checks references and stock before `approve`. Structured-critic and integration tests exercise this path. |
| 5. Critic failure | **Pass** — approval precedes publication; controller maps rejection to 409 and unavailability to 503. `criticRejectionAndUnavailabilityFailClosedForBothEndpoints` checks unchanged state. |
| 6. Single-part replay | **Pass** — replay precedes critic evaluation; `singleReplayIgnoresNotesStockAndJobChangesAndConflictsOnIdentity`. |
| 7. Batch success | **Pass** — `reserveBatch` stages ordered items, approves, then publishes one accepted record; `orderedBatchReplaysAndRejectsChangedIdentityAndCrossEndpointKeys`. |
| 8. Batch validation | **Pass** — batch validation precedes publication; `batchValidationAndLaterItemFailureDoNotPublishOrClaimKeys`. |
| 9. Later-item failure | **Pass** — staged data is not published before all checks pass; same test verifies unchanged state. This is not post-publication rollback. |
| 10. Batch replay | **Pass** — ordered payload identity and replay are checked by `matchesBatch` and `orderedBatchReplaysAndRejectsChangedIdentityAndCrossEndpointKeys`. |
| 11. Shared key namespace | **Pass** — single and batch use the same accepted-key map; same ordered-batch test checks cross-endpoint conflicts. |
| 12. Concurrent safety | **Pass** — synchronized single/batch paths cover checks, critic and publication; mixed-contention tests check stock and partial-publication behavior. |
| 13. Integration | **Pass** — `realCriticApprovesScheduledJobBeforeAnyPublication` schedules a job, checks stock and observes real critic approval before publication. |
| 14. C1 evidence | **Pass** — `pipeline/feature2/validation-report.md` and the acceptance tests map hostile notes, critic failure, batch failure, replay and contention; the report distinguishes staging from post-publication rollback. |

### 1.3 — **Pass**

The requirements source is the two committed specifications named above, at base `5ab40fad22657b38c45fcfd797da0a845346a588`. The user selected these local specs; **no Jira fetch was made**.

## 2. Quality

### 2.1 — **Pass**

Reservation validation and rejection paths are explicit; controller errors follow `ApiError` conventions. Backend services/controllers use constructor injection; Angular HTTP calls remain in `PartsReservationService`.

### 2.2 — **Pass**

The changes stay within Feature 2, approved C1, and C2 review/verification tooling. No release, expiry, held/confirmation state, persistence, or new Angular/MCP batch interface was found.

### 2.3 — **Pass**

`BatchReservationRequest` copies the caller’s list into an unmodifiable snapshot while retaining null for validation. Its item record is immutable; accepted records copy their reservation list, and returned DTOs are records. `GuardedReservationAcceptanceTest.batchRequestSnapshotsCallerOwnedItems` checks caller mutation and returned-list immutability. Rejection paths publish no accepted record; acceptance tests check unchanged state.

## 3. Security

### 3.1 — **Pass**

REST boundary validation and `ApiError` mappings are in `PartsReservationController` and `MockDataStore`. MCP inputs and backend response shapes are validated in `mcp_server/server.py`; reservation responses are checked against the requested part, job and quantity. Angular uses interpolation. These observations are limited to the inspected mock application.

### 3.2 — **Pass**

Notes are not persisted or used in stock, eligibility, quantity or critic decisions. The hostile-note tests cover valid and rejected paths. No general prompt-injection guarantee is claimed.

### 3.3 — **Pass**

`MockDataStore.reserve` and `reserveBatch` synchronize current stock checks, critic decisions and publication. Invalid quantities, unknown references and stock/critic rejection occur before publication. Feature 2 and C1 tests inspect single and mixed single/batch contention.

### 3.4 — **Needs Human Decision**

The supplied Gitleaks scan reports no leaks on the isolated-index diff for final snapshot `082cc4e9b7364c1a762c1f09423bd876dde4a639`; this is useful evidence of that final diff’s contents. It is retrospective, not an attestation that the native hook intercepted the original writes. No exact-write native-hook attestation is supplied. The hook tests and two synthetic native-hook demonstrations do not establish coverage of every write path. Known gaps include unrecognized write tools, shell-generated writes, encoded/split secrets, unrecognized formats and timeouts. I did not rerun the scanner.

### 3.5 — **Needs Human Decision**

The C2 change affects hook, scanner, pre-commit and workflow configuration. Local hook and verification tests plus the staged Gitleaks scan are supplied, but there is no remote CI result, installed pre-commit hook, or verified GitHub push-protection setting. The workflow’s dependency installation is not lockfile-reproducible. This mock training app provides no production authentication or deployment assurance.

## 4. Compliance

### 4.1 — **Pass**

Applicable committed rules:

- `pipeline/rules/no-over-reservation.md` — **Pass.** The synchronized store operation checks current availability and publishes reservations/key together; no-stock, final-unit and mixed-contention tests check rejection and invariants.
- `pipeline/rules/no-overlap-booking.md` — **Pass (not applicable to changed reservation behavior).** Reservation code uses already-scheduled jobs and does not change booking intervals. The Feature 1 decision and existing scheduling service retain the half-open interval and 45-minute buffer behavior; C1’s integration test calls the existing scheduler.

These are both committed rules in `pipeline/rules/`; no additional applicable rule was identified.

### 4.2 — **Pass**

The application remains in-memory, uses constructor injection, follows `ResponseEntity`/`ApiError` conventions, and keeps Angular HTTP calls in services. No deviation needing approval was identified.

## 5. Design alignment

### 5.1 — **Pass**

The implementation matches the full-only Feature 2 policy and approved C1 critic/notes/backend-batch scope. The Feature 2 ADR’s release and identity proposals remain out of scope; C1 supersedes its earlier critic/notes proposals. No alternate lifecycle or UI/MCP batch semantics were imported.

### 5.2 — **Needs Human Decision**

Verification ran against scoped snapshot `a877e58f994d1ab548e8ea1bb651b546291b3ba7`; after documenting those results, the C2 validation and AI-use log changed. The supplied final scan is for snapshot `082cc4e9b7364c1a762c1f09423bd876dde4a639`. The current `pipeline/feature2/c2-validation.md` still documents the earlier `a877…` scan, so its scan record does not reflect the supplied final scan. The executable application and hook files were unchanged after the test snapshot, but the complete review/evidence-document scope is not represented by one consistent report snapshot. No remote workflow run or exact-write hook attestation is available. The C1 evidence correctly distinguishes preventing partial publication from rollback after publication. The historical `docs/reviews/feature-2-planted-review.md` has an aggregate inconsistency (1.2 Pass despite failed C1 criteria); `c2-validation.md` records the corrected aggregate re-test, and that historical report is not treated as a current finding.

# No-Ship

Conditions **3.4, 3.5 and 5.2** remain unresolved. Reconcile the final scan evidence in the validation report, decide whether the missing exact-write hook and remote/configuration evidence is acceptable, and confirm the applicable CI and push-protection controls before reconsidering shipment.
