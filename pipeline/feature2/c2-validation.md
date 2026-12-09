# C2 review layer — validation status

## Scope and requirements source

This C2 work adds a review standard and handoff for the existing ServiceForge
pipeline. The user selected the committed Feature 2 and approved C1
specifications as the requirements source because no Jira story was provided.
No Jira fetch is claimed.

The Feature 2 profile is tailored to the repository's 21 acceptance criteria
and the 14 criteria in the approved C1 extension. Reservation expiry, release,
confirmation state, and other lifecycle changes remain out of scope.

An automated multi-stage runner and broad memory-pipeline changes are not
included. Review is an explicitly invoked stage, not an automatic agent
invocation or merge gate.

## Implemented artifacts

- `.github/copilot-instructions.md` registers the checklist as the review
  standard.
- `.github/instructions/review-checklist.instructions.md` defines the
  five-area, evidence-based checklist for Feature 2 and C1.
- `.github/agents/review-agent.agent.md` requires an independent,
  read-only review and a report saved by the orchestrator.
- `.github/hooks/secrets-scan.json` and
  `.github/hooks/secrets-scan.mjs` define a Copilot pre-tool hook for known
  file-write tools. It denies matching credential patterns and records
  timestamp, tool, argument hash, finding category, and decision without
  recording content or paths.
- `.pre-commit-config.yaml` defines a staged-diff Gitleaks check. This
  repository's Git hook has not been installed, and GitHub push protection
  has not been verified.
- `pipeline/orchestration.md` inserts review after Tester and before the
  human completion decision.

## Local checks

Run the focused hook tests with:

```powershell
node --test .github/hooks/secrets-scan.test.mjs
```

The same command is part of `.github/workflows/verification.yml`. The tests
exercise the local script and its decision format; they do not prove that a
Copilot host loaded the hook or blocked a native file write. See the separate
native-host demonstration below. Hook timeouts may fall through to normal host
permissions. Shell-generated writes, unknown write tools, encoded/split
secrets, and secret formats not covered by the patterns are outside the hook's
demonstrated coverage.

Local result for this change: **4 tests passed**. No full application suites
were run because this change is limited to review instructions and hook
tooling.

For the staged-diff scanner, install pre-commit in the chosen developer
environment and run `pre-commit install`; do not treat the config file alone
as an installed Git hook. The configuration was validated and exercised in a
disposable temporary Git repository: a generated fake GitHub token was
blocked, and a clean fixture was allowed. No hook was installed in this
worktree or machine-wide. A repository administrator must separately verify
GitHub secret scanning and push protection.

## Native Copilot hook demonstration

On 2026-12-09, the user opened the disposable worktree as a separate
VS Code workspace, selected the Copilot session target and confirmed that the
workspace Pre-Tool Use hook was listed. In a new chat:

- A proposed file containing a synthetic GitHub-token-shaped value was denied;
  the target file did not exist. The local hook event recorded `apply_patch`,
  `github-token`, and `deny` at `2026-12-09T07:34:57.597Z`.
- A benign file containing `hello` was created. Its hook event recorded
  `apply_patch`, no findings, and `no-objection` at
  `2026-12-09T07:36:02.437Z`.

The assistant separately verified the target-file states and redacted event
metadata. The hook configuration and script in the worktree matched the
current draft by SHA-256. An earlier session in a multi-folder workspace had
not blocked the fake write and produced no event; that synthetic file was
removed. This successful single-workspace demonstration proves only these
two tool calls; it is not evidence that the final feature diff was scanned,
that other write paths are covered, or that all hosts load the hook.

## Review and planted-violation demonstration

The named `review-agent` returned the unedited
[`feature-2-review.md`](../../docs/reviews/feature-2-review.md) for committed
application revision `5ab40fa` against Feature 2 context
`d64a16b..5ab40fa`. Its recommendation is **No-Ship** because exact-revision
test evidence and exact-diff secret-scan evidence were unavailable. The
uncommitted C2 tooling was not included in that application review.

For the plant, an isolated worktree at `5ab40fa` removed the batch call to
the critic before publication. The named reviewer returned the unedited
[`feature-2-planted-review.md`](../../docs/reviews/feature-2-planted-review.md):
**No-Ship**, identifying publication without critic approval. In that
worktree, the focused Maven test
`GuardedReservationAcceptanceTest#criticRejectionAndUnavailabilityFailClosedForBothEndpoints`
failed: one test, expected batch `409`, received `201`. After restoring the
line, the file matched its committed version and the same test passed
(one test, zero failures). This was a temporary exercise, not a change to the
application worktree.

The planted report contains an internal inconsistency: its aggregate item 1.2
says Pass although individual C1 criteria fail. The report is preserved
unchanged. The checklist and reviewer instructions were subsequently amended
to require failed or unresolved criteria to propagate to the aggregate. That
amendment was subsequently tested against the same plant, as described below.

The named reviewer was rerun on the corrected checklist and current C2 draft;
its unchanged response is
[`feature-2-rereview.md`](../../docs/reviews/feature-2-rereview.md).
The result is **No-Ship**: it identified a caller-owned mutable batch-request
list as a quality concern and recorded unresolved exact-revision testing and
exact-diff scan evidence. The review identifies its uncommitted input scope;
the saved report and later documentation updates were not part of that scope.

After user approval, a focused regression reproduced caller-owned list
mutation changing which part a Java caller reserved: the test expected part
101 but received 102 before the fix. This demonstrated mutation after request
construction, not a concurrent mutation between the store's two passes.
`BatchReservationRequest` now takes an unmodifiable snapshot while retaining
null values for existing validation. On the working tree, Maven ran
`GuardedReservationAcceptanceTest` and `PartsReservationAcceptanceTest`:
31 tests passed, including the new regression and existing malformed-batch
checks. This is targeted evidence, not a full-suite or final-revision review.

### Corrected aggregate rule: planted re-test

On 2026-12-09, the same critic-call removal was reapplied in the disposable
worktree at `5ab40fa`. The focused critic rejection test again failed with
expected `409`, actual `201`. The named reviewer used the corrected checklist
and identified C1 criteria 3, 4, 5, 7, and 12 as Fail; it marked aggregate
1.2 **Fail** and returned **No-Ship**. This document records the result; it is
not a verbatim copy of the reviewer response. The reviewer carried forward
baseline evidence for unchanged Feature 2 criteria and did not run tests or
a scanner.

The removed call was restored, the source diff against the fixture baseline
was empty, and the same focused test passed. This checks propagation for one
failing-criterion plant, not every possible aggregation case or the final
application diff. The earlier inconsistent planted report remains unchanged.

## Remaining C2 evidence

- Review C1's documented staged-publication test boundary; it is not proof of
  rollback after an already-published partial write.
- Re-run review after any fixes or follow-up changes; the latest review does
  not cover its own report or subsequent documentation updates.

No exact-diff native-hook attestation, active Git pre-commit hook, remote CI
run for these C2 changes, or push-protection setting is claimed yet.

## Verification snapshot, 2026-12-09

The existing verification runner passed on the working tree at application
HEAD `5ab40fad22657b38c45fcfd797da0a845346a588`: backend 55 tests, frontend
4 tests, and MCP 6 tests. The verification-harness tests (6) and pre-write
hook tests (4) also passed. This was a dirty worktree, not a committed
revision. The scoped application and C2 files matched isolated Git tree
`a877e58f994d1ab548e8ea1bb651b546291b3ba7` before and after the run;
unrelated existing lockfiles and caches were excluded.

Gitleaks `v8.24.2` scanned the staged diff of that isolated tree with
`git --pre-commit --redact --staged --verbose` and found no leaks. The
official release archive was checksum-verified. This is a retrospective
diff scan, not pre-write hook attestation; it excludes this later evidence
update and any subsequent report or changes. The actual worktree Git index
and hooks were not modified. The test output and redacted scan output are in
the current Copilot session files.

After these evidence notes were updated, a second Gitleaks scan reported no
leaks in isolated tree `082cc4e9b7364c1a762c1f09423bd876dde4a639`.
The named reviewer assessed that snapshot and returned **No-Ship** in
[`feature-2-final-review.md`](../../docs/reviews/feature-2-final-review.md).
It marked the batch-list quality finding Pass, while exact-write hook
attestation, security configuration/CI evidence, and snapshot alignment
remained unresolved. That report and this follow-up note postdate its
reviewed snapshot.
