# Independent Feature 2 / C2 Review

**Scope and revisions.** The application review target is committed HEAD `5ab40fad22657b38c45fcfd797da0a845346a588`; Feature 2 context begins at `d64a16b`. The C2 scope is the current uncommitted draft of `.github/copilot-instructions.md`, `.github/workflows/verification.yml`, `.gitignore`, `pipeline/orchestration.md`, `.github/agents/review-agent.agent.md`, `.github/instructions/review-checklist.instructions.md`, `.github/hooks/secrets-scan.json`, `.github/hooks/secrets-scan.mjs`, `.github/hooks/secrets-scan.test.mjs`, `.pre-commit-config.yaml`, `pipeline/feature2/c2-validation.md`, `pipeline/feature2/c2-ai-use-log.md`, `docs/reviews/feature-2-review.md`, and `docs/reviews/feature-2-planted-review.md`. This draft has no commit hash. Unrelated untracked lockfiles and caches are excluded; no claim is made that I independently computed a Git diff.

**Requirements source.** The reviewed specification snapshots are `pipeline/features/feature-2-parts-stock-reservation.md` and `pipeline/features/feature-c1-guarded-reservations.md`, as committed at `5ab40fad22657b38c45fcfd797da0a845346a588`. C1 records approval on 2026-12-08. The user selected these committed specifications because no Jira story was provided. **No Jira fetch was made.**

**Materials inspected.** This review read `AGENTS.md`, `pipeline/orchestration.md`, both specifications, `pipeline/decisions/feature-1-decisions.md`, the Feature 2 ADR and planning records, both committed rules, relevant backend/frontend/MCP implementation and test paths, verification outputs and reports, C2 hook/configuration files, and both prior review reports. The recorded full verification identifies revision `bfdf5e46fba131fc1b4915d1d57f107b79bd5af5` with `worktree_dirty: true`; the later C1 run is also reported as using a dirty worktree. I do not claim those runs cover exact HEAD. I did not run the scanner or tests.

## 1. Acceptance criteria

### 1.1 — **Pass** (aggregate)

The Feature 2 criteria below pass on independent inspection of the current code paths and substantive test assertions. The supplied run outputs are not proof of exact-HEAD execution; that evidence limitation is recorded under 5.2.

**Feature 2 — `pipeline/features/feature-2-parts-stock-reservation.md`**

1. **Pass — Stock summary.** `MockDataStore.getStock` derives reserved from accepted reservations and available as on-hand minus reserved. `PartsReservationAcceptanceTest.stockCheckReportsOnHandReservedAndAvailable` checks the returned values.
2. **Pass — Fully stocked request.** `MockDataStore.reserve` checks availability before publishing a full accepted reservation. `reservationOfFourFromSevenLeavesThreeAvailable` checks the reservation result and remaining stock.
3. **Pass — Insufficient stock.** `requireStock` rejects before the accepted-record write. `fullAndExactRequestsSucceedAndInsufficientStockIsRejected` checks `409` and unchanged stock.
4. **Pass — No stock.** `zeroStockRejectedWithoutStateChange` checks `409` and unchanged stock/dispatch reservations. The “no order” clause is not applicable: this feature has no order model.
5. **Pass — Exact available amount.** `fullAndExactRequestsSucceedAndInsufficientStockIsRejected` checks exact fulfillment and zero remaining availability.
6. **Pass — Reservations aggregate.** `getStock` sums reservations across jobs; `reservationsForDifferentJobsAggregate` checks the aggregate and available quantity.
7. **Pass — Invalid quantity.** `quantity` requires a positive whole number. `invalidQuantitiesAndUnknownReferencesDoNotChangeState` checks zero, negative, fractional and malformed inputs, with stock unchanged.
8. **Pass — Unknown references.** `getStock`/`scheduledJob` throw not-found errors mapped to `404`. The same acceptance test checks unknown part and job references and unchanged stock.
9. **Pass — Ineligible job.** `scheduledJob` rejects non-scheduled jobs. `completedAndCancelledJobsCannotReceiveReservations` checks both statuses and unchanged stock.
10. **Pass — Concurrent requests.** Synchronized store reservation methods keep stock checks and publication in one protected operation. `concurrentRequestsCannotOverReserve` checks competing requests and final availability; `twoRequestsForTheLastUnitHaveExactlyOneWinner` checks last-unit contention.
11. **Pass — New request.** A new key is evaluated against current stock. `identicalRequestWithNewKeyUsesCurrentStock` checks a new-key submission is not replayed.
12. **Pass — Response and error shape.** The controller returns `201` success responses and maps validation, missing-reference and conflict exceptions to `ApiError`. Success/error assertions in `PartsReservationAcceptanceTest` inspect response fields and error messages.
13. **Pass — Idempotent success retry.** `reserve` looks up accepted keys before current-state checks. `successfulRetryReplaysOriginalResponseEvenAfterStockAndStatusChange` checks response replay and unchanged totals.
14. **Pass — Key payload conflict.** The accepted-key lookup conflicts on a different payload. `successfulKeyConflictsAndRejectedKeysAreReevaluated` checks changed part, job and quantity, with unchanged stock.
15. **Pass — Rejected request not cached.** Failed validation/eligibility checks do not publish an accepted record. `successfulKeyConflictsAndRejectedKeysAreReevaluated` retries a rejected same-payload request after eligibility changes; `rejectedInsufficientRequestDoesNotClaimItsIdempotencyKey` checks a rejected key can later succeed.
16. **Pass — Missing or blank key.** `requireKey` rejects null/blank keys and the controller returns `400`. `missingOrBlankIdempotencyKeyReturns400AndDoesNotMutate` checks absent, empty and whitespace keys.
17. **Pass — Reservation panel.** The component loads jobs and parts, delegates HTTP to `PartsReservationService`, and renders success. The Angular test `renders scheduled jobs and stock, then displays success and refreshed stock` checks those UI results.
18. **Pass — Panel errors and retry.** The service retains the request/key for retry and creates a new UUID for a new submission. Angular tests check error display, retry-key reuse, a new key and invalid input without submission.
19. **Pass — Idempotency lifetime.** State is in the seeded in-memory `MockDataStore`. `restartingApplicationResetsStockAndAcceptedKeys` checks reset across Spring application contexts. A separate process/JVM restart was not tested; the claim is limited to the tested context restart and in-memory design.
20. **Pass — Replay precedes current-state validation.** The key lookup precedes job/stock checks. The replay test changes job status and exhausts stock, then checks the original response and unchanged reservation total.
21. **Pass — Part stock overview.** The panel lists ID, quantities and status; on failed refresh it clears the table and presents an error rather than showing stale stock. Backend and Angular tests inspect stock refresh and failed-refresh display.

### 1.2 — **Pass** (aggregate)

All 14 approved C1 criteria pass on inspection of the implementation, tests and documented coverage. The exact-revision execution limitation remains under 5.2.

**Approved C1 — `pipeline/features/feature-c1-guarded-reservations.md`**

1. **Pass — Existing contract.** The single-part path retains Feature 2 behavior and invokes the critic before publication. `realCriticApprovesScheduledJobBeforeAnyPublication` observes approval before state changes.
2. **Pass — Notes as data.** Notes are not passed to the critic or stored. `notesAreInertForValidAndInsufficientRequests` checks omitted, null, normal and hostile notes.
3. **Pass — Injection attempt.** Notes cannot bypass stock or critic rejection in the tested paths. The notes test and `criticRejectionAndUnavailabilityFailClosedForBothEndpoints` check rejection and unchanged state. This is not a general prompt-injection guarantee.
4. **Pass — Critic approval.** `LocalReservationCritic.approve` checks scheduled status, positive quantities, distinct part IDs and resulting totals. Store paths check references/current stock and call the critic before publication; structured-critic and integration tests inspect those checks.
5. **Pass — Critic failure.** Rejection maps to `409`, unavailability to `503`, and both occur before publication. `criticRejectionAndUnavailabilityFailClosedForBothEndpoints` checks both endpoints and unchanged state.
6. **Pass — Single-part replay.** Matching single keys replay before critic evaluation; notes do not affect identity. `singleReplayIgnoresNotesStockAndJobChangesAndConflictsOnIdentity` checks replay, call count and conflicts.
7. **Pass — Batch success.** `reserveBatch` validates and stages ordered items, calls the critic, then publishes one accepted record. `orderedBatchReplaysAndRejectsChangedIdentityAndCrossEndpointKeys` checks ordered results.
8. **Pass — Batch validation.** `reserveBatch` checks key, list, duplicates, quantities, job and stock before publication. `batchValidationAndLaterItemFailureDoNotPublishOrClaimKeys` checks validation errors and state preservation.
9. **Pass — Later-item failure.** Staged items are published only after all item checks and critic approval. The later-item test checks no staged item or key is published. This is prevention of partial publication, **not** rollback after a partially published write.
10. **Pass — Batch replay.** Batch identity compares job and ordered part/quantity list; notes are excluded. The ordered-batch test checks replay and conflicts on changed order/payload.
11. **Pass — Shared key namespace.** Single and batch requests use the same accepted-key map. The ordered-batch test checks cross-endpoint conflicts and unchanged state.
12. **Pass — Concurrent safety.** Both store methods are synchronized across checks, critic and publication. Mixed-contention tests inspect stock invariants and absence of partial batch publication.
13. **Pass — Integration.** `realCriticApprovesScheduledJobBeforeAnyPublication` schedules a job, checks stock and observes the real local critic before publication.
14. **Pass — C1 evidence.** The validation report and test bodies cover hostile notes, critic rejection/unavailability, batch failure, idempotency and contention. They explicitly distinguish staging from post-publication rollback. Exact-run correspondence is addressed under 5.2.

### 1.3 — **Pass**

Requirements are the two committed repository specifications named above. No Jira story was provided; the user selected these specifications. **No Jira fetch was made.**

## 2. Quality

### 2.1 — **Pass**

Reservation control flow has explicit validation and failure paths, with REST errors mapped to project `ApiError` conventions. Backend services/controllers use constructor injection; Angular HTTP calls remain in services.

### 2.2 — **Pass**

The application remains within Feature 2 and approved C1 scope: in-memory state, single reservations, inert notes, local critic and backend-only batch reservations. No release, expiry, confirmation/held state, persistence, or new Angular/MCP batch interface was found. C2 adds review and verification tooling without importing a different reservation lifecycle.

### 2.3 — **Fail**

Returned stock/response values are immutable records, and `AcceptedRequest` copies its staged reservations. However, `BatchReservationRequest` stores the caller-provided `List<Item>` without a defensive copy, and `MockDataStore.reserveBatch` reads that list in separate validation and staging passes. Synchronizing on the store does not prevent another owner from mutating the list during the operation; the data used for staging can therefore differ from the data validated. The snapshot is made only after those reads, when constructing `AcceptedRequest`. The supplied tests do not exercise caller mutation during the operation. This fails the checklist’s caller-owned-collection condition even though post-publication returned records are not mutable.

## 3. Security

### 3.1 — **Pass**

The REST controller validates malformed bodies, required fields, quantities, references and idempotency keys, with explicit `ApiError` mappings. MCP uses typed Pydantic inputs, restricts the configured backend URL to a local origin, validates backend response shapes and checks reservation results against the request. Angular output uses interpolation. These observations apply to this mock app, not to production deployment.

### 3.2 — **Pass**

Reservation notes are not used in stock, eligibility, quantity or critic decisions and are not persisted. Hostile-note tests cover valid and rejected paths. No general prompt-injection guarantee is claimed.

### 3.3 — **Pass**

Single and batch stock checks, critic decisions and publication occur within synchronized store operations. Invalid quantities, unknown references and stock/critic rejections occur before accepted-state publication. Feature 2 and C1 test bodies inspect final-unit and mixed single/batch contention, rejected state and the critic boundary.

### 3.4 — **Needs Human Decision**

No complete secrets-scan result is supplied for the exact reviewed writes and final diff. The native VS Code evidence in `pipeline/feature2/c2-validation.md` concerns two synthetic fixture writes only; it does not attest to this feature diff. Hook unit tests and the disposable staged-scanner fixture are not proof of a clean reviewed diff. I did not rerun the scanner and make no clean-scan claim.

### 3.5 — **Needs Human Decision**

The C2 draft changes security-sensitive hook, scanner and workflow configuration, but there is no remote CI result for the draft, exact-diff scan evidence, installed pre-commit hook, or verified GitHub push-protection setting. The validation report documents coverage limitations for unknown write tools, shell-generated writes, encoded/split secrets, and hook timeouts. This is a mock training app; no production authentication or deployment assurance is claimed.

## 4. Compliance

### 4.1 — **Pass**

Applicable committed rules:

- `pipeline/rules/no-over-reservation.md` — **Pass.** Current stock checks and accepted-record publication occur in the same synchronized store operation. The inspected tests check no-stock rejection, final-unit contention and mixed single/batch contention.
- `pipeline/rules/no-overlap-booking.md` — **Pass (not applicable to changed reservation behavior).** Reservation code uses existing scheduled jobs and does not change booking intervals. C1’s integration test calls the existing scheduling service. `TechnicianAvailabilityService.bookJob` retains half-open overlap checks, the 45-minute buffer and synchronized check/save behavior; its tests cover interval boundaries and concurrent bookings.

These are both committed files in `pipeline/rules/`; no other applicable committed rule was identified.

### 4.2 — **Pass**

The application uses the in-memory `MockDataStore`, constructor injection, `ResponseEntity`/`ApiError` REST conventions, and Angular services for HTTP. No approved deviation was identified.

## 5. Design alignment

### 5.1 — **Pass**

The inspected application matches the full-only Feature 2 policy and approved C1 critic/notes/backend-batch extension. The ADR’s release and identity proposals remain out of scope; C1 supersedes its earlier critic/notes proposals. No alternate lifecycle or UI/MCP batch semantics were imported.

### 5.2 — **Needs Human Decision**

The test sources contain substantive assertions, but supplied full-suite evidence does not establish exact reviewed-HEAD coverage: the recorded summary identifies `bfdf5e46fba131fc1b4915d1d57f107b79bd5af5` and a dirty worktree, and the later C1 run is also reported as dirty. The C2 validation report records local hook tests and two synthetic native-hook fixture writes, not a scan of the final diff. Pre-commit is not installed, push protection was not verified, and no remote workflow run is supplied. The reports correctly distinguish staged prevention of partial publication from rollback after publication; no post-publication rollback evidence is provided.

**Prior-report inconsistencies reviewed:** `feature-2-planted-review.md` marks aggregate 1.2 Pass despite individual C1 failures, contrary to the corrected aggregate rule. The earlier baseline report also marks 2.3 Pass while acknowledging that caller-owned batch-list mutation during processing was not tested; the current code inspection supports a Fail for that condition. I did not inherit those outcomes.

# No-Ship

Condition 2.3 fails, and conditions 3.4, 3.5 and 5.2 remain unresolved. The caller-owned batch-list boundary should be made defensive and retested; exact-scope verification and appropriate secrets/configuration evidence remain necessary before shipment.
