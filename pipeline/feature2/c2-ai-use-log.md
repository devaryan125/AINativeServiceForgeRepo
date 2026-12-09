# C2 AI-use log

## Scope

At the user's request, this change adapts the C2 review-layer recommendation
to the repository's Feature 2 and approved C1 specifications.

## Assistance and evidence

The assistant drafted the checklist, Copilot review-agent instructions,
pre-tool secret scan hook, staged-scan configuration, and orchestration
handoff. Focused script tests passed locally (4/4). The named review agent
reviewed the application baseline and the isolated planted violation; both
responses were saved unchanged. No Jira fetch, commit, push, or remote CI
run is claimed.

The hook tests validate the script, not Copilot's execution of it. The
staged Gitleaks configuration was exercised only in a disposable temporary
Git repository; it has not been installed into this worktree's Git hooks.
Push protection is an administrator-level setting and was not checked.

On 2026-12-09, the user performed the native hook exercise in a separate
VS Code workspace. The fake-token write was denied and a benign write
succeeded; the assistant checked the redacted hook events and file states.
An earlier multi-folder session did not block its synthetic write. Neither
exercise certifies the final feature diff or every possible write path.

## Reflection

- The baseline reviewer flagged missing exact-revision verification and
  exact-diff secrets-scan evidence, which the reservation tests cannot prove.
- A planted missing critic call produced No-Ship and a concrete finding.
  The focused test also caught it; this is not a defect uniquely visible to
  review. The planted report inconsistently marked aggregate item 1.2 Pass
  while individual criteria failed; instructions were corrected, but the
  revised rule required a subsequent failing-criterion reviewer run.
- C1's critic approval and fail-closed criteria were the closest to being
  superficially satisfied: normal batch validation and atomic publication
  remained even when the plant bypassed the critic.

After the checklist correction, the user requested a fresh named-agent
review. The reviewer independently returned No-Ship and identified a
caller-owned batch-list mutation concern; its unedited response was saved as
`docs/reviews/feature-2-rereview.md`. It did not rerun tests or a scanner.

With the user's approval, the assistant added a defensive batch-request list
snapshot and a regression. The test reproduced a changed reservation before
the fix and passed afterward; 31 targeted reservation acceptance tests passed.
This did not reproduce a concurrent change between validation and staging.
The existing review report predates the fix and remains unchanged.

The assistant repeated the critic-call plant in a disposable worktree and
invoked the named reviewer with the corrected checklist. It marked the
failing C1 criteria and aggregate 1.2 Fail, and returned No-Ship. The
focused test failed with the plant and passed after restoration. The
validation notes summarize this run; the earlier planted report is unchanged.

For the follow-up verification, the assistant ran the existing backend,
frontend, MCP, verification-harness, and hook tests. It also scanned an
isolated staged snapshot with checksum-verified Gitleaks `v8.24.2`. The
validation notes identify the tested snapshot and limits; the scan does not
prove that earlier writes were intercepted by the native pre-write hook.
The named reviewer then returned No-Ship; its report is preserved unchanged.
