# Feature 2 — Design Review

**Reviewer:** AI assistant.  
**Verdict:** The human approved the baseline design and Feature 2 spec on 2026-12-05. The ADR's extensions remain deferred and require human approval and separate specifications.

The earlier Feature 2 package was approved, but that approval did not authorize implementation or the later proposals. The current [Feature 2 spec](../../features/feature-2-parts-stock-reservation.md) excludes release and does not specify notes, a critic, user identity, time, or reservation status. The [ADR](./architecture-adr.md) proposes these for the assignment, not as approved changes to the spec.

## Challenge cases

| Case | Expected behavior |
|---|---|
| Two valid requests compete for one remaining unit | Check availability and save under one protection; one succeeds and stock never becomes negative. With more than one unit, a request may be partially filled. |
| No stock is available | Show unavailable; save no reservation or request result. |
| The same accepted request is submitted twice | The same key and payload replay the original success without another reservation. A different payload with an accepted key is rejected; rejected attempts are not cached. |
| A reservation is released twice | **Proposed extension:** change active to released under the same protection; a repeat does not restore stock again. |
| Notes ask to bypass rules, or the critic rejects or is unavailable | **Proposed extension:** notes are context only. A trusted local critic checks a new reservation before finalization; rejection or unavailability leaves reservation and stock state unchanged. A replay of an already accepted request returns its original result, rather than making a new reservation. |
| A write fails | Prepare reservation and successful request records before publishing them together; leave neither record behind on failure. |

## Findings and improvement

1. A stock preview cannot authorize a later write: concurrent requests could both see the last unit. The protected action must include the current stock check and reservation write, following the [no-over-reservation rule](../../rules/no-over-reservation.md).
2. Release and critic checks introduce new behavior beyond the current spec; job notes must not become instructions that override rules. Critic rules and the user identity source remain open.

**ADR improvement:** The revised ADR calls for preparing the reservation and successful request result before publishing them together, so a failed operation does not leave a partial update.

**Next step:** Implement and test the approved Feature 2 baseline. Resolve the scope conflict through appropriately separate feature specifications before building any extensions.
