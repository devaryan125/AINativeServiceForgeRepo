# C1 validation report

**Status: review required; C1 gaps remain.** These results do not establish
automatic Tester-agent execution or post-publication rollback.
The [test plan](./test-plan.md) is the intended coverage, not a claim that
every case has run.

## Captured runs

| Command | Result | Evidence |
|---|---|---|
| From `backend`: `mvn -Dtest=PartsReservationAcceptanceTest,DispatchControllerTest test` | 22 tests passed, including 19 reservation and 3 dispatch tests. | [Backend output](./backend-test-output.txt) |
| From repo root: `mcp_server\.venv\Scripts\python.exe -m unittest mcp_server.test_server -v` | 6 tests passed; the MCP integration uses a local HTTP fixture, not the live backend. | [MCP output](./mcp-test-output.txt) |
| From `frontend`: `npm test -- --watch=false --browsers=ChromeHeadless` | 4 Angular component tests passed in headless Chrome with mocked HTTP. | [Frontend output](./frontend-test-output.txt) |
| From `frontend`: `npm run build` | Build passed. This is not a UI behavior test. | Observed command output; not a captured test run. |
| From repo root: `mcp_server\.venv\Scripts\python.exe pipeline\verify.py --output-dir pipeline\feature2\verification-run-2026-12-08` | Full backend: 43 passed; frontend: 4 passed; MCP: 6 passed. The runner reports all three suites passed. | [Captured run and summary](./verification-run-2026-12-08/) |
| From repo root: `python -m unittest pipeline.test_verify -v` | 6 result-handling tests passed, including failure, skipped, timeout, missing-command, and overall exit-status cases. | Observed command output. |
| From repo root: `mcp_server\.venv\Scripts\python.exe pipeline\verify.py --output-dir <session-workspace>\files\verification-c1-guarded-20261208` | Full backend: 54 passed, including 11 guarded-reservation tests; frontend: 4 passed; MCP: 6 passed. | Captured `backend.txt`, `frontend.txt`, `mcp.txt` and `summary.json` in the session workspace. The worktree was dirty; raw files contain machine-specific paths and must be reviewed before sharing. |

## Acceptance-criterion mapping

Unless noted otherwise, method names refer to
[`PartsReservationAcceptanceTest`](../../backend/src/test/java/com/serviceforge/controller/PartsReservationAcceptanceTest.java)
in the passing backend run. A partial mapping identifies evidence, not a
claim that the whole criterion has passed.

| AC | Result | Evidence or gap |
|---|---|---|
| 1 | Pass | `stockCheckReportsOnHandReservedAndAvailable` |
| 2 | Pass | `reservationOfFourFromSevenLeavesThreeAvailable` |
| 3 | Pass | `fullAndExactRequestsSucceedAndInsufficientStockIsRejected` |
| 4 | Pass for applicable checks | `zeroStockRejectedWithoutStateChange` checks the 409 ApiError, stock summary and dispatch job reservations. The no-order clause is not applicable: this feature has no order model. |
| 5 | Pass | `fullAndExactRequestsSucceedAndInsufficientStockIsRejected` |
| 6 | Pass | `reservationsForDifferentJobsAggregate` |
| 7 | Pass | `invalidQuantitiesAndUnknownReferencesDoNotChangeState` |
| 8 | Pass | `invalidQuantitiesAndUnknownReferencesDoNotChangeState` |
| 9 | Pass | `completedAndCancelledJobsCannotReceiveReservations` |
| 10 | Pass | `concurrentRequestsCannotOverReserve`; `twoRequestsForTheLastUnitHaveExactlyOneWinner` also tests final-unit contention. |
| 11 | Pass | `identicalRequestWithNewKeyUsesCurrentStock` |
| 12 | Pass | `allRejectedRequestsReturnSpecifiedApiError`; `fullAndExactRequestsSucceedAndInsufficientStockIsRejected` checks accepted response fields. |
| 13 | Pass | `successfulRetryReplaysOriginalResponseEvenAfterStockAndStatusChange` |
| 14 | Pass | `successfulKeyConflictsAndRejectedKeysAreReevaluated` |
| 15 | Pass | `successfulKeyConflictsAndRejectedKeysAreReevaluated` |
| 16 | Pass | `missingOrBlankIdempotencyKeyReturns400AndDoesNotMutate` |
| 17 | Pass | Angular test `renders scheduled jobs and stock, then displays success and refreshed stock`. |
| 18 | Pass | Angular tests `shows rejection and reuses the retry key but gives a new submission a new key` and `shows invalid input without sending a reservation or showing success`. |
| 19 | Pass for application-context restart | `restartingApplicationResetsStockAndAcceptedKeys` closes and starts the full Spring Boot application again in the same JVM, verifies stock resets and proves the old key is no longer claimed. A separate JVM/process restart was not tested. |
| 20 | Pass | `successfulRetryReplaysOriginalResponseEvenAfterStockAndStatusChange` |
| 21 | Pass | `partsListReportsCurrentStockForEachPart` and the Angular success and failed-refresh tests cover backend data, displayed quantities/status and refresh behavior. |

The Angular cases are in
[`parts-reservation.component.spec.ts`](../../frontend/src/app/parts-reservation/parts-reservation.component.spec.ts).

## Definition-of-Done mapping

| Checklist item | Related evidence |
|---|---|
| Accurate stock summary | AC 1 |
| Full reservation or unchanged rejection | AC 2-5 |
| Aggregate different jobs' reservations | AC 6 |
| Invalid quantity and unknown references preserve state | AC 7-8 |
| Completed and cancelled jobs rejected | AC 9 |
| Concurrent requests cannot over-reserve | AC 10 |
| Success reports full quantity and zero unfilled | AC 2, 5, 12 |
| Same-key retry does not duplicate | AC 13, 20 |
| Key conflicts and rejected-key re-evaluation | AC 14-15 |
| Missing or blank key rejected | AC 16 |
| Panel loads jobs, shows stock, submits and displays results or errors | AC 17-18 |
| Panel lists and refreshes parts | AC 21 |
| Rejections use the specified ApiError | AC 12 |

Each item inherits the result and limitations of the referenced ACs above.

## Approved C1 extension mapping

The following methods are in
[`GuardedReservationAcceptanceTest`](../../backend/src/test/java/com/serviceforge/controller/GuardedReservationAcceptanceTest.java)
and passed in the full backend run above. They exercise in-process controllers
and an in-memory store, not a deployed system.

| AC | Result | Evidence |
|---|---|---|
| 1 | Pass for tested compatibility | Existing `PartsReservationAcceptanceTest`; `realCriticApprovesScheduledJobBeforeAnyPublication` |
| 2-3 | Pass for tested notes | `notesAreInertForValidAndInsufficientRequests`; `criticRejectionAndUnavailabilityFailClosedForBothEndpoints` |
| 4-5 | Pass | `localCriticChecksStructuredEligibilityAndResultingTotals`; `realCriticApprovesScheduledJobBeforeAnyPublication`; `criticRejectionAndUnavailabilityFailClosedForBothEndpoints`; `unexpectedCriticExceptionSurfacesWithoutPublishingOrClaimingEitherKey` |
| 6 | Pass | `singleReplayIgnoresNotesStockAndJobChangesAndConflictsOnIdentity` |
| 7, 10-11 | Pass | `orderedBatchReplaysAndRejectsChangedIdentityAndCrossEndpointKeys` |
| 8-9 | Pass for staged failure | `batchValidationAndLaterItemFailureDoNotPublishOrClaimKeys` |
| 12 | Pass for tested contention | `competingSingleAndBatchForLastUnitNeverPublishPartialBatch`; `competingSingleWaitsUntilBatchCriticAndPublicationFinish` |
| 13 | Pass | `realCriticApprovesScheduledJobBeforeAnyPublication` schedules a job, checks stock and observes the real local critic before publication. |
| 14 | Review required | Test results and staging limitation are documented here; human completion review remains pending. |

`freshStoreResetsBatchReservationsAndKeys` checks a new store instance, not a
batch reservation across an application or JVM restart.

## Other checks and limitations

- The passing MCP `test_protocol_and_dispatch_workflow` covers valid and
  unknown SKUs, reservation success, conflict and retry using a fixture.
  `test_stock_lookup_timeout_reports_error_without_reservation` simulates
  a lookup timeout and verifies no reservation call is made.
- `failedPublicationDoesNotReserveStockOrClaimTheKey` simulates a failure
  **before** publication. It does not prove rollback after publication.
- `reservationDoesNotApplyTravelBufferToAlreadyScheduledJobs` uses
  already-scheduled fixtures with no gap and checks both reservations.
  It does not test scheduling or prove that no code reads the constant.
- The restart test starts two isolated Spring Boot application contexts with
  loopback-only ephemeral ports, closes each context, and exercises their
  controllers using MockMvc. It does not restart an existing application or
  launch separate JVMs. The first test run failed because low-priority test
  defaults were overridden by the configured port 8080; passing port 0 as
  a command-line property fixed the test. No existing process was stopped.
- The approved C1 extension adds a deterministic runtime critic and accepts
  untrusted notes as inert data. Hostile-note tests show that the tested
  requests cannot override stock checks or critic rejection. There is no
  language-model agent or general prompt-injection detector; the tests do not
  establish resistance in an AI agent.
- A later batch-item failure proves staged items are not published. It does
  not demonstrate rollback after a partial published write. Instructor
  acceptance of this adaptation to the assignment remains unconfirmed.
- With human approval, this change adds an Angular test target and extends the
  existing Tester instructions. A local verification runner passed all
  suites, and a CI workflow is configured in the worktree, but the workflow
  has not been run remotely. The test job does not invoke an AI agent.
- The [optimization report](./optimization-report.md) is a review draft of
  candidates; earlier in-session optimization work and savings have not been
  verified. The [automation design](./automation-design.md) records the
  implemented runner and remaining CI/agent limitations.
- The recorded local verification run used a dirty worktree; its revision
  identifies the base commit, not all tested changes. Raw local output
  includes machine-specific paths; review it before committing or sharing.

## Time and AI-use log

| Activity | Homework estimate | Actual |
|---|---:|---|
| Test planning | 15 min | Not separately timed; planning and investigation overlapped. |
| Build and verification | 35 min | Not separately timed; execution ran in parallel. |
| Write-up and wiring | 10 min | In progress; automatic wiring not done. |

The observed session interval 14:52:49-14:57:30 on 2026-12-07 was
approximately 4 minutes 41 seconds of elapsed time. It includes overlapping
work and excludes earlier preparation; it is not a per-part effort total.
After human approval, the observed interval 15:00:13-15:03:19 was
approximately 3 minutes 6 seconds; review wait time is excluded.

On 2026-12-07, Copilot read the local spec, prepared the plan, assessed
coverage with a Tester subagent, added focused tests, and ran the commands
above. The subagent could not execute commands; the main assistant executed
the test runs. After human approval, the assistant strengthened the restart
test and documented AC 4's inapplicable order clause. A human must review the
mappings, gaps and changes.

On 2026-12-08, after human approval of the separate C1 scope, the Developer
agent implemented the extension and the Tester agent added its acceptance
tests. Neither agent could execute commands in its environment; the main
assistant ran the full verification above. Implementation and evidence await
human completion review.
