---
applyTo: ".github/agents/review-agent.agent.md,docs/reviews/**"
---

# Code-review checklist

Review the implementation and changed paths against the current requirements,
not only against test output. Resolve every item below as **Pass**, **Fail**,
or **Needs Human Decision**, with concrete code or evidence references. Missing
evidence is never Pass. A Fail or unresolved Needs Human Decision means
**No-Ship**. Ship is a recommendation, not human approval.

For 1.1 and 1.2, the aggregate result is Fail if any acceptance criterion
fails; otherwise it is Needs Human Decision if any criterion is unresolved,
and Pass only if every criterion passes. Do not mark the aggregate Pass merely
because all criteria are listed.

## 1. Acceptance criteria

1.1 For Feature 2, inspect each of the 21 acceptance criteria in
`pipeline/features/feature-2-parts-stock-reservation.md` against the actual
code path, observable response/state, and relevant test evidence. Report the
criteria individually; a test name alone is not evidence.

1.2 For the approved C1 extension, inspect each of its 14 acceptance criteria
in `pipeline/features/feature-c1-guarded-reservations.md`. Keep C1 scope
separate from Feature 2's original contract and identify any partial or
unverified result.

1.3 The user selected the committed repository specifications as the
requirements source for this C2 review because no Jira story was provided.
Name those files and their reviewed revisions; do not claim a fresh Jira
fetch or treat Jira verification as passed.

## 2. Quality

2.1 Changed names, control flow, and errors follow surrounding project
conventions and make rejection/failure paths explicit.

2.2 The change stays within Feature 2 and approved C1 scope. Reservation
release, expiry, confirmation/held states, persistence, and batch UI/MCP
interfaces remain out of scope unless a separately approved spec changes that.

2.3 Reservation and idempotency state cannot be mutated through returned
objects or caller-owned request collections; rejected operations leave state
unchanged. Inspect actual publication boundaries and relevant tests.

## 3. Security

3.1 External input is validated at API/MCP boundaries and is not interpreted
as commands or instructions; output is safe for its destination. Identify
applicable paths and error handling.

3.2 Optional job notes remain inert data and cannot override stock validation,
job eligibility, the deterministic critic, or authorization. Do not claim a
general prompt-injection guarantee.

3.3 Current stock checks, critic decisions, and publication are protected
against concurrent over-reservation; check invalid quantities, unknown
references, rejection paths, and mixed single/batch contention.

3.4 Secrets-scan hook evidence is attributable to the exact reviewed writes
and final diff. A unit test, manual scan, missing/stale evidence, or
pre-write event alone is not proof of a clean final diff. Record scanner
coverage and known gaps; do not rerun the scanner as the reviewer.

3.5 Changed dependencies and security-sensitive configuration have evidence
appropriate to the change; missing evidence is Needs Human Decision, not a
clean result. Treat this mock training app as non-production, especially for
authentication and deployment claims.

## 4. Compliance

4.1 Identify every applicable committed rule and verify actual code paths
preserve it, including [`no-over-reservation.md`](../../pipeline/rules/no-over-reservation.md)
and, where scheduling is affected, [`no-overlap-booking.md`](../../pipeline/rules/no-overlap-booking.md).

4.2 The implementation remains in-memory, uses constructor injection, follows
the REST error conventions, and keeps Angular HTTP calls in services. Any
deviation must have an approved decision.

## 5. Design alignment

5.1 The implementation matches the Feature 2 specification, the approved C1
extension, and the current Feature 2 ADR/decision records. Identify drift;
do not expand reservation lifecycle or batch semantics beyond the approved
scope.

5.2 Tests, reports, and hook evidence correspond to the same reviewed
revision and scope. Distinguish prevention of partial publication before a
single publish from rollback after a partially published write.

Finish with **Ship** or **No-Ship**, a justification, and any human decisions
needed. Do not expose secret values in findings.
