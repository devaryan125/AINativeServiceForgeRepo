# Feature 2 — Design Review

**Reviewer:** AI assistant.  
**Verdict:** The human approved the baseline design and Feature 2 spec on 2026-12-05. The ADR's extensions remain deferred and require human approval and separate specifications.

The earlier package approval did not itself authorize implementation; the human subsequently approved the baseline for implementation. The current [Feature 2 spec](../../features/feature-2-parts-stock-reservation.md) excludes release and does not specify notes, a critic, user identity, time, or reservation status. The [ADR](./architecture-adr.md) proposes these for the assignment, not as approved changes to the spec.

The user later selected full-only reservations, superseding the original partial-fulfillment design. The revised implementation awaits completion review.

## Challenge cases

| Case | Expected behavior |
|---|---|
| Two valid requests compete for one remaining unit | Check availability and save under one protection; one succeeds and stock never becomes negative. Every accepted request is fulfilled in full. |
| Available stock is below the request | Show the error; save no reservation or request result. |
| The same accepted request is submitted twice | The same key and payload replay the original success without another reservation. A different payload with an accepted key is rejected; rejected attempts are not cached. |
| A reservation is released twice | **Proposed extension:** change active to released under the same protection; a repeat does not restore stock again. |
| Notes ask to bypass rules, or the critic rejects or is unavailable | **Proposed extension:** notes are context only. A trusted local critic checks a new reservation before finalization; rejection or unavailability leaves reservation and stock state unchanged. A replay of an already accepted request returns its original result, rather than making a new reservation. |
| Publication fails before the write | The reservation and successful key record are not published; stock remains unchanged and the key can be reused. Failure after publication has not been simulated. |

## Findings and improvement

1. A stock preview cannot authorize a later write: concurrent requests could both see the last unit. The protected action must include the current stock check and reservation write, following the [no-over-reservation rule](../../rules/no-over-reservation.md).
2. Release and critic checks introduce new behavior beyond the current spec; job notes must not become instructions that override rules. Critic rules and the user identity source remain open.

**ADR improvement:** The baseline prepares the reservation and response before publishing one combined accepted-reservation record. The test evidence covers a failure before that publication, not every possible failure during or after a write.

**Next step:** Review the candidate implementation and [recorded verification](./implementation-plan.md) against the approved spec. Any extensions require human approval and appropriate separate feature specifications.
