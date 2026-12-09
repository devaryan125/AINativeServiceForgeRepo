# Independent Baseline Review — Feature 2 and approved C1

## Review scope and evidence

- **Application baseline:** HEAD `5ab40fa`; Feature 2 context: `d64a16b..5ab40fa`, excluding unrelated changes. The implementation and tests below were reviewed against that stated scope.
- **Requirements source:** The committed `pipeline/features/feature-2-parts-stock-reservation.md` and `pipeline/features/feature-c1-guarded-reservations.md`, as present at HEAD `5ab40fa`. The C1 specification records approval on 2026-12-08. The Feature 2 specification reflects the user-selected full-only reservation policy.
- **Jira:** No Jira story was provided; the user selected the committed specifications. **No Jira fetch was made.**
- **Reviewed context:** `AGENTS.md`, `pipeline/orchestration.md`, `pipeline/decisions/feature-1-decisions.md`, the Feature 2 ADR and design records under `pipeline/planning/feature-2-parts-stock-reservation/`, both committed files in `pipeline/rules/`, and the Feature 2 test plan and validation report.
- **Implementation and tests inspected:** `MockDataStore`, reservation service/controller, DTOs and critic; Angular reservation service, component, template and tests; Feature 2 and C1 backend acceptance tests; MCP server and tests.
- **Verification evidence:** The validation report records the focused Feature 2 run (22 backend tests), a 43-test full backend run, frontend (4 tests), MCP (6 tests), and a later C1 backend run (54 tests, including 11 guarded-reservation tests). The later captured summary identifies revision `bfdf5e46fba131fc1b4915d1d57f107b79bd5af5` and a dirty worktree. I inspected the supplied outputs and test bodies; I did not rerun tests.
- **C2 tooling distinction:** Current uncommitted C2 review/hook tooling is not part of the reviewed application baseline. Its validation report describes local hook-script tests and a staged-scanner fixture run, but does not provide exact-diff native secret-hook evidence. I do not claim a secrets scan or review approval.

## 1. Acceptance criteria

### Checklist conditions

**1.1 — Pass.** All 21 Feature 2 criteria are assessed individually below against implementation behavior and test bodies, not test names alone. The tests’ exact correspondence to reviewed HEAD remains unresolved under 5.2.

**Feature 2 — `pipeline/features/feature-2-parts-stock-reservation.md` (ACs 1–21)**

1. **Pass — Stock summary.** `MockDataStore.getStock` derives reserved from accepted reservations and available as on-hand minus reserved (`MockDataStore.java:138–147`). `stockCheckReportsOnHandReservedAndAvailable` checks the resulting values.
2. **Pass — Fully stocked request.** `reserve` checks current availability and stages the full quantity before publication (`MockDataStore.java:157–179`). `reservationOfFourFromSevenLeavesThreeAvailable` verifies full reservation, zero unfilled and remaining availability.
3. **Pass — Insufficient stock.** `requireStock` rejects insufficient availability before the accepted map is written (`MockDataStore.java:173, 277–281`). The full/exact/insufficient test verifies `409` and unchanged stock.
4. **Pass — No stock.** `zeroStockRejectedWithoutStateChange` verifies `409` and unchanged stock and dispatch reservations. The “no order” clause is not applicable: this feature has no order model.
5. **Pass — Exact available amount.** `fullAndExactRequestsSucceedAndInsufficientStockIsRejected` verifies exact fulfillment and zero remaining availability.
6. **Pass — Aggregate reservations.** `getStock` totals accepted quantities across jobs (`MockDataStore.java:143–147`); `reservationsForDifferentJobsAggregate` checks aggregation.
7. **Pass — Invalid quantity.** `quantity` requires a positive whole `BigDecimal` (`MockDataStore.java:253–266`). `invalidQuantitiesAndUnknownReferencesDoNotChangeState` checks zero, negative and fractional inputs and unchanged stock.
8. **Pass — Unknown references.** `getStock` and `scheduledJob` throw not-found errors; controller handlers map them to `404` (`PartsReservationController.java:61–64`). The acceptance test checks unknown part and job without state change.
9. **Pass — Ineligible job.** `scheduledJob` rejects non-scheduled jobs (`MockDataStore.java:268–275`); `completedAndCancelledJobsCannotReceiveReservations` checks both statuses and unchanged stock.
10. **Pass — Concurrent requests.** Synchronized reservation operations check and publish under the same store lock (`MockDataStore.java:157, 182`); `concurrentRequestsCannotOverReserve` and `twoRequestsForTheLastUnitHaveExactlyOneWinner` check contention and final stock.
11. **Pass — New request.** A new key is independently validated against current stock; `identicalRequestWithNewKeyUsesCurrentStock` confirms a new-key attempt is not replayed.
12. **Pass — Response and error shape.** Accepted responses are `201` with the defined response fields; controller exception handlers return `ApiError` (`PartsReservationController.java:42–77`). `allRejectedRequestsReturnSpecifiedApiError` and success assertions inspect the HTTP results.
13. **Pass — Idempotent success retry.** `reserve` replays a matching accepted response before revalidating stock or job (`MockDataStore.java:157–166`). `successfulRetryReplaysOriginalResponseEvenAfterStockAndStatusChange` verifies replay and unchanged totals.
14. **Pass — Key payload conflict.** A previously accepted key with a different payload conflicts before publication (`MockDataStore.java:159–166`); `successfulKeyConflictsAndRejectedKeysAreReevaluated` checks changed payloads and unchanged stock.
15. **Pass — Rejected request not cached.** Rejected requests do not reach `acceptedReservations.put`; the same test verifies eligibility and validation rejections can be retried successfully after conditions change.
16. **Pass — Missing or blank key.** `requireKey` rejects null or blank keys (`MockDataStore.java:224–228`); the controller accepts an absent header so it maps to `400`. `missingOrBlankIdempotencyKeyReturns400AndDoesNotMutate` verifies this.
17. **Pass — Reservation panel.** The component loads scheduled jobs and parts, submits through the service and displays success (`parts-reservation.component.ts`, `.html`; `parts-reservation.service.ts`). The Angular test “renders scheduled jobs and stock, then displays success and refreshed stock” checks the rendered behavior.
18. **Pass — Panel errors and retry.** The service retains the same key/request for retry and creates a new UUID for a new submission (`parts-reservation.service.ts:29–51`). Angular tests check error display, retry-key reuse, new-key creation and invalid-input handling.
19. **Pass — Idempotency lifetime.** State is held in the in-memory store and seeded on initialization (`MockDataStore.java:41–58, 76–106`). `restartingApplicationResetsStockAndAcceptedKeys` restarts Spring application contexts in one JVM and checks reset. A separate process/JVM restart was not tested; the report explicitly records this limit.
20. **Pass — Replay before current-state validation.** The existing-key lookup precedes validation in `reserve` (`MockDataStore.java:157–166`); the replay test changes job status and exhausts stock before retry.
21. **Pass — Part stock overview.** The panel lists IDs, quantities and availability labels; failed refresh clears the list instead of showing stale stock (`parts-reservation.component.html`, `.ts:32–49`). Backend and Angular tests check stock refresh and failure display.

**1.2 — Pass.** All 14 approved C1 criteria are assessed individually below. The staged-publication test boundary and execution-evidence limitation are also recorded under 5.2.

**Approved C1 extension — `pipeline/features/feature-c1-guarded-reservations.md` (ACs 1–14)**

1. **Pass — Existing contract.** Feature 2 acceptance tests remain present; `realCriticApprovesScheduledJobBeforeAnyPublication` verifies the critic is consulted before a valid single reservation publishes.
2. **Pass — Notes as data.** Request DTOs carry optional notes, but the datastore does not pass them to the critic or persist them (`ReservationRequest.java`, `BatchReservationRequest.java`, `MockDataStore.java`). `notesAreInertForValidAndInsufficientRequests` covers omitted, null, normal and hostile notes.
3. **Pass — Injection attempt.** Hostile notes cannot override insufficient stock or critic rejection in the tested cases; `notesAreInertForValidAndInsufficientRequests` and `criticRejectionAndUnavailabilityFailClosedForBothEndpoints` verify unchanged state and successful key reuse. This is not a general prompt-injection guarantee.
4. **Pass — Critic approval.** `LocalReservationCritic.approve` checks scheduled status, positive quantities, non-null/distinct part IDs and resulting totals (`LocalReservationCritic.java:11–20`). The datastore checks part existence/current stock before critic approval (`MockDataStore.java:205–218, 288–291`). The structured-state tests and integration test exercise these checks.
5. **Pass — Critic failure.** Approval occurs before publication; false approval maps to `409`, and `CriticUnavailableException` maps to `503` (`MockDataStore.java:288–292`, `PartsReservationController.java:56–59`). Rejection/unavailability tests verify state remains unchanged.
6. **Pass — Single replay.** Existing matching keys replay before critic evaluation; notes are not part of the single-request identity (`MockDataStore.java:157–166`). `singleReplayIgnoresNotesStockAndJobChangesAndConflictsOnIdentity` checks replay, no extra critic call and conflicts.
7. **Pass — Batch success.** `reserveBatch` validates and stages ordered items, approves once, then publishes one accepted-request record (`MockDataStore.java:182–221`). `orderedBatchReplaysAndRejectsChangedIdentityAndCrossEndpointKeys` checks ordered full results.
8. **Pass — Batch validation.** The batch path validates key, non-empty items, duplicates, quantities, job and stock before publication; controller handlers provide specified errors. `batchValidationAndLaterItemFailureDoNotPublishOrClaimKeys` checks those rejection paths.
9. **Pass — Later-item failure.** A later failure occurs before the single accepted-record write (`MockDataStore.java:203–221`). The test verifies no staged item or key is published. This demonstrates prevention of partial publication, not rollback after a partially published write.
10. **Pass — Batch replay.** `matchesBatch` checks job, ordered items and quantities; notes are omitted from stored identity (`MockDataStore.java:240–251`). The ordered-batch test checks replay, changed identity and order conflicts.
11. **Pass — Shared key namespace.** Single and batch requests use the same `acceptedReservations` map (`MockDataStore.java:44, 157–221`); the ordered-batch test checks cross-endpoint conflicts.
12. **Pass — Concurrent safety.** Both single and batch operations are synchronized across stock checks, critic and publication. `competingSingleAndBatchForLastUnitNeverPublishPartialBatch` and `competingSingleWaitsUntilBatchCriticAndPublicationFinish` test mixed contention.
13. **Pass — Integration.** `realCriticApprovesScheduledJobBeforeAnyPublication` schedules a job, checks stock and observes the real local critic before publication.
14. **Pass — C1 evidence.** `pipeline/feature2/validation-report.md` maps hostile-note, critic, later-item, idempotency and contention coverage, and expressly distinguishes staged publication from post-publication rollback. The report says human completion review remains pending; revision correspondence is unresolved under 5.2.

**1.3 — Pass.** The source is the two committed repository specifications above, identified as their snapshots at HEAD `5ab40fa`. The user selected them because no Jira story was provided. No Jira fetch was made.

## 2. Quality

**2.1 — Pass.** Reservation validation and error paths are explicit; controller mappings follow the repository’s `ApiError` conventions. Services/controllers use constructor injection. Angular HTTP calls are in `PartsReservationService`; the component delegates and renders.

**2.2 — Pass.** The implementation stays within Feature 2 and approved C1 scope: in-memory stock, single reservations, optional inert notes, local critic and backend batch endpoint. No release, expiry, confirmation/held state, persistence or new Angular/MCP batch interface was found in the reviewed paths.

**2.3 — Pass.** Accepted records are immutable snapshots (`AcceptedRequest` copies its reservation list; response DTOs are records), returned batch response lists are generated as immutable `toList()` results, and rejected operations write no accepted record. The tests verify unchanged state on rejected operations and failed pre-publication writes. The batch request’s caller-provided item list is read before a staged immutable copy is published; no test exercises concurrent mutation of that input during the synchronous operation.

## 3. Security

**3.1 — Pass.** The REST boundary validates malformed bodies, required fields, quantities, references and idempotency keys and maps failures to safe `ApiError` responses. MCP uses typed Pydantic inputs and validates the local service URL; reservation output is checked against the requested part, job and quantity. Angular uses text interpolation, not HTML injection. These checks do not establish security beyond the inspected mock application.

**3.2 — Pass.** Notes are not consulted for stock, eligibility, quantity or critic logic and are not persisted. Tests cover hostile notes with valid, insufficient-stock and critic-rejection cases. No general prompt-injection guarantee is claimed.

**3.3 — Pass.** The datastore synchronizes reads and reservation writes, including critic evaluation and publication, for both single and batch paths. Invalid quantities, unknown references and rejected critic/stock conditions fail before publication. The supplied acceptance tests cover single and mixed single/batch contention.

**3.4 — Needs Human Decision.** No secrets-scan evidence attributable to the exact reviewed writes and final diff was supplied. The C2 report’s script tests and disposable staged-scanner fixture are not proof of a clean reviewed diff or native host blocking. No scan was run by this reviewer; no clean-scan claim is made.

**3.5 — Needs Human Decision.** No exact-diff evidence was supplied for the security-sensitive C2 hook/scanner configuration or its effective coverage. The C2 validation document identifies gaps including unknown write tools, shell-generated writes, encoded/split secrets, hook timeouts and unverified push protection. This is a mock training app; no production authentication or deployment assurance is claimed.

## 4. Compliance

**4.1 — Pass.** The applicable committed rules are:

- `pipeline/rules/no-over-reservation.md` — **Pass.** The availability check and accepted-record publication occur in the same synchronized operation; Feature 2 and C1 tests exercise final-unit and mixed contention and rejected no-stock state.
- `pipeline/rules/no-overlap-booking.md` — **Pass (not applicable to this change).** Reservation logic requires an already-scheduled job but does not change booking intervals or technician scheduling. C1’s integration test calls the existing scheduling service; it does not change the scheduling rule. The Feature 1 decision record confirms the existing 45-minute buffer and half-open interval policy.

The rules directory contains these two committed rules; no additional applicable rule was identified.

**4.2 — Pass.** The application uses the in-memory `MockDataStore`; services and controllers use constructor injection; reservation REST errors return `ApiError`; Angular HTTP calls remain in services. No deviation requiring an approved decision was identified.

## 5. Design alignment

**5.1 — Pass.** The reviewed implementation follows the full-only Feature 2 contract and the approved C1 critic/notes/batch extension. The Feature 2 ADR’s release and identity proposals remain out of scope; the approved C1 scope supersedes its critic/notes proposals. No alternate reservation lifecycle or UI/MCP batch semantics were imported.

**5.2 — Needs Human Decision.** Test source and reports are available, but the supplied full-verification summary identifies revision `bfdf5e46fba131fc1b4915d1d57f107b79bd5af5` with `worktree_dirty: true`, not the stated reviewed HEAD `5ab40fa`. The C1 report also says its later run used a dirty worktree and that raw C1 output was held in a session workspace. Therefore the recorded runs do not establish that all results correspond exactly to the reviewed revision. The report correctly distinguishes pre-publication staging from rollback after a published partial write; no post-publication rollback evidence was supplied, and instructor acceptance of that limitation is unconfirmed. Human completion-review approval is also not supplied.

## Recommendation

# No-Ship

The implementation inspected is substantially aligned with the committed Feature 2 and approved C1 requirements, and the reported tests cover the principal behaviors. However, the checklist requires No-Ship when any condition is unresolved. Exact-revision verification evidence, exact-diff secrets-scan evidence, and human completion review are missing. Obtain those decisions/evidence and, if required, rerun verification against the final reviewed revision before reconsidering shipment.
