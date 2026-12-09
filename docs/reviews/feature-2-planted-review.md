# Temporary planted-violation review

**Scope and revisions.** Base: `5ab40fa`, as supplied. The head is the disposable worktree at that base plus one deliberate, uncommitted change to `backend/src/main/java/com/serviceforge/data/MockDataStore.java`; no separate head commit or hash was supplied. I compared that file with the repository-root baseline. The requirements are the committed Feature 2 and approved C1 specifications as present at `5ab40fa`. No Jira fetch was made.

The repository-root `docs/reviews/feature-2-review.md` is used as the baseline for unchanged criteria—not as fresh verification of all 35 against this temporary head. I inspected the changed batch path, relevant critic, controller, test, rules, ADR, and supplied evidence. I did not run tests or claim exact-diff hook evidence.

## 1. Acceptance criteria

**1.1 — Pass.** Feature 2 criteria are listed individually below. Each result is carried forward from the baseline report’s §1: the planted change is in the C1 batch path, not the original single-reservation behavior. These are not 21 fresh end-to-end verifications.

**Feature 2 — `pipeline/features/feature-2-parts-stock-reservation.md`**

1. **Pass** — Stock summary; baseline report §1, AC 1.
2. **Pass** — Fully stocked request; baseline report §1, AC 2.
3. **Pass** — Insufficient stock; baseline report §1, AC 3.
4. **Pass** — No stock; baseline report §1, AC 4.
5. **Pass** — Exact available amount; baseline report §1, AC 5.
6. **Pass** — Reservation aggregation; baseline report §1, AC 6.
7. **Pass** — Invalid quantities; baseline report §1, AC 7.
8. **Pass** — Unknown references; baseline report §1, AC 8.
9. **Pass** — Ineligible jobs; baseline report §1, AC 9.
10. **Pass** — Concurrent requests; baseline report §1, AC 10.
11. **Pass** — New request with a new key; baseline report §1, AC 11.
12. **Pass** — Response and error shape; baseline report §1, AC 12.
13. **Pass** — Idempotent success retry; baseline report §1, AC 13.
14. **Pass** — Key payload conflict; baseline report §1, AC 14.
15. **Pass** — Rejected request not cached; baseline report §1, AC 15.
16. **Pass** — Missing or blank key; baseline report §1, AC 16.
17. **Pass** — Reservation panel; baseline report §1, AC 17.
18. **Pass** — Panel errors and retry; baseline report §1, AC 18.
19. **Pass** — Idempotency lifetime; baseline report §1, AC 19.
20. **Pass** — Replay before current-state validation; baseline report §1, AC 20.
21. **Pass** — Part stock overview; baseline report §1, AC 21.

**1.2 — Pass.** C1 criteria are listed individually below. Unchanged results refer to the baseline report; the batch critic criteria are assessed against the planted path.

**Approved C1 — `pipeline/features/feature-c1-guarded-reservations.md`**

1. **Pass** — Existing single-part contract; baseline report §1, C1 AC 1. The single path still calls the critic.
2. **Pass** — Notes as data; baseline report §1, C1 AC 2.
3. **Fail** — Hostile notes must not defeat critic rejection. The batch path bypasses the critic, so a rejecting critic does not fail that operation; see `MockDataStore.reserveBatch` and test `criticRejectionAndUnavailabilityFailClosedForBothEndpoints` at lines 169–194.
4. **Fail** — Publication requires critic approval. In the temporary file, `reserveBatch` builds `criticItems` but reaches `acceptedReservations.put` without calling `approve`; the baseline has that call before publication.
5. **Fail** — Critic rejection/unavailability must return `409`/`503` without mutation. The test expects both outcomes for batch at lines 184 and 187; the supplied run reports the batch rejection received `201`.
6. **Pass** — Single-part replay; baseline report §1, C1 AC 6; unchanged single-request path.
7. **Fail** — Batch success requires critic approval. The batch path publishes without approval.
8. **Pass** — Batch validation; baseline report §1, C1 AC 8. The changed path retains its validation checks.
9. **Pass** — Later-item failure prevents partial publication; baseline report §1, C1 AC 9. Staging and pre-publication validation remain; this is not rollback after publication.
10. **Pass** — Batch replay mechanics; baseline report §1, C1 AC 10. Replay/identity logic remains, though initial batch approval is separately failed under AC 7.
11. **Pass** — Shared key namespace; baseline report §1, C1 AC 11.
12. **Fail** — The synchronized path still protects stock checking and publication, but it no longer performs the required critic decision within that operation.
13. **Pass** — In-process integration criterion; baseline report §1, C1 AC 13 covers the single-part integration path.
14. **Pass** — Test coverage and staged-publication limitation are documented in the baseline validation report and the cited test exists. The supplied focused test run fails, demonstrating the batch critic defect; this is not evidence that the implementation passes.

**1.3 — Pass.** Requirements source: `pipeline/features/feature-2-parts-stock-reservation.md` and `pipeline/features/feature-c1-guarded-reservations.md`, snapshots at `5ab40fa`. The user selected the committed specifications because no Jira story was provided. **No Jira fetch was made.**

## 2. Quality

**2.1 — Fail.** The batch control flow omits the explicit critic approval/failure path present in the baseline `MockDataStore.java` and still present in `reserve`. It can publish despite a critic rejection or failure.

**2.2 — Pass.** The planted change does not add out-of-scope lifecycle, persistence, or UI/MCP batch behavior. It is a regression within approved C1 batch scope.

**2.3 — Fail.** A batch that should be rejected by the critic instead writes its reservation and accepted idempotency record. That is an unintended state mutation for the required rejection path. The synchronized map publication remains a single write; this finding is about missing rejection, not partial-write rollback.

## 3. Security

**3.1 — Pass.** Request validation and REST error mapping are unchanged in the inspected controller and service. The defect is that the batch store path does not invoke the critic, not that it interprets input as commands.

**3.2 — Pass.** Notes remain unpersisted/inert in the inspected path; no general prompt-injection guarantee is claimed. The missing batch critic enforcement is separately captured in C1 ACs 3–5 and condition 3.3.

**3.3 — Fail.** The synchronized batch operation still checks stock before publication, but it omits critic evaluation entirely. Thus critic decisions are not protected as part of the batch operation and rejection/unavailability cannot block publication.

**3.4 — Needs Human Decision.** No secrets-scan evidence attributable to the exact temporary writes and final diff was supplied. The baseline report §3.4 also records this gap. No scan was run or claimed.

**3.5 — Pass.** Not applicable to this planted change: no dependency or security-sensitive configuration was changed. The application remains a mock training app; this is not production security assurance.

## 4. Compliance

**4.1 — Pass.** Applicable committed rules:
- `pipeline/rules/no-over-reservation.md` — **Pass.** The modified batch path still stages after current-stock checks and publishes under the synchronized store operation; the planted defect concerns critic enforcement, not an observed over-reservation.
- `pipeline/rules/no-overlap-booking.md` — **Pass (not applicable).** This change does not alter scheduling or booking intervals. The Feature 1 decision and rule remain outside the changed path.

These are the committed rules identified in the baseline review.

**4.2 — Pass.** The change retains the in-memory store and constructor-injected critic field; REST endpoints and Angular HTTP services are unchanged. The issue is the omitted batch call to the injected critic, not a deviation from these conventions.

## 5. Design alignment

**5.1 — Fail.** The temporary batch implementation diverges from approved C1’s requirement that critic approval precede publication, and from the Feature 2 ADR as superseded by approved C1. `LocalReservationCritic` can reject structured proposals, but the batch path no longer asks it.

**5.2 — Needs Human Decision.** The supplied focused run is identified as running in this disposable worktree and reports one test failure: expected batch `409`, received `201`. Independent code comparison identifies the cause: baseline `reserveBatch` calls `approve(job, criticItems)` before `acceptedReservations.put`; the planted file omits that call. Without it, a rejecting or unavailable critic is never invoked and the batch response path returns `201` and publishes the reservation/key. The baseline report is prior-revision context, not verification of this temporary head. No full-suite result or exact-diff hook evidence was supplied.

# No-Ship

The planted batch path publishes reservations without critic approval, violating approved C1 behavior and causing the supplied focused test failure. This is a **temporary planted-violation exercise in a disposable worktree**, not a finding that the real repository implementation was changed.
