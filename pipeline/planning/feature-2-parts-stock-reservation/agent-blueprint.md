# Feature 2 — Agent Blueprint

**Status:** Planning only; implementation remains on hold. The earlier Feature 2 package was approved, but the [ADR](./architecture-adr.md)'s release, notes, critic, identity, time, and status additions remain proposals requiring approval and appropriate separate specs.

| Agent | Assigned work | Input needed | Output produced | Handoff to |
|---|---|---|---|---|
| Requirements (BA role) | Resolve scope with the human; prepare separate specs for approved extensions, without silently changing Feature 2. | Existing [Feature 2 spec](../../features/feature-2-parts-stock-reservation.md), ADR, open questions | Reviewable requirements, acceptance criteria, and explicit dependencies | Design role and human reviewer |
| Design (planning facilitator role) | Challenge the ADR, record risks and prepare the task plan. This is a planning role, not a new repository agent. | Specs, [design review](./design-review.md), [plan](./implementation-plan.md), project rules | Reviewed design and unresolved decisions | Human reviewer |
| Build (developer role) | Implement only the authorized specs and design, including protected stock operations. | Human-approved specs and design, plan, applicable skills and rules | Code and implementation notes | Test agent |
| Test (tester role) | Test each approved spec's Definition of Done and report failures. | Approved specs and implementation | Focused tests and criterion-by-criterion results | Build agent for fixes; human reviewer for final review |

## Order and controls

1. Requirements → Design → **human design and spec approval**. Resolve the scope conflict and explicitly authorize implementation before Build starts.
2. Build → Test. Failed tests return to Build and are retested. If requirements or design are unclear, stop and ask the human rather than guessing or changing the spec to fit the code.
3. **Human test-results approval** is required before delivery or a completion claim.

These human gates are separate from the proposed trusted local **reservation critic**: if approved and specified, it checks each new reservation before finalization and blocks it when rejecting or unavailable. Notes cannot override rules or the critic. Replaying a successful request is not a new finalization. The human must clarify the critic's rules and identity source before those extensions are built.

Use the existing [BA → Developer → Tester pipeline](../../orchestration.md) for the applicable feature specs; the planning and final-review gates above supplement it for this exercise. Do not add a database, external service, expiry, or other unapproved scope. Follow the [no-over-reservation rule](../../rules/no-over-reservation.md).

## Journal

The planning facilitator's role shifted from writing code to defining small agent handoffs and review gates. I accepted the suggestion to protect the stock check and reservation write together because a preview alone cannot prevent competing requests from claiming the last unit. I kept release and critic behavior as proposals rather than silently expanding the current spec. The identity source, critic rules, and approval of separate extension specs still need clarification.
