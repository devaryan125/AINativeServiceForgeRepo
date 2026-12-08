# C1 pipeline optimization report

**Status:** Review draft. The candidates below are proposals unless stated
otherwise; no token, cost, or speed savings have been measured.

## Current inventory

| Component | Repository evidence | Role and current limitation |
|---|---|---|
| Orchestration | [Feature pipeline](../orchestration.md) | Defines BA → human spec approval → Developer → Tester → human completion review. It describes handoffs; it does not demonstrate automatic agent execution. |
| Agents and prompts | [BA](../../.claude/agents/ba-agent.md), [Developer](../../.claude/agents/developer-agent.md), [Tester](../../.claude/agents/tester-agent.md), [bugfix](../../.claude/agents/bugfix.md), [Copilot Tester prompt](../../.github/prompts/tester-agent.prompt.md) | The first three are the feature pipeline roles; bugfix is a separate defect role. C1's uncommitted Tester updates add AC mapping and evidence capture. The subagent attempt could not run commands; the main assistant ran them. |
| Skills | [Spec generation](../../.claude/skills/spec-generation-skill/SKILL.md), [build code](../../.claude/skills/build-code-skill/SKILL.md), [migration safety](../../.claude/skills/migration-safety-skill/SKILL.md) | Define spec structure, stack conventions, and compatibility for model changes. The migration skill applies when a model's shape changes, not to every task. |
| Standing rules | [No overlapping bookings](../rules/no-overlap-booking.md), [no over-reservation](../rules/no-over-reservation.md) | Protect scheduling boundaries and atomic stock allocation respectively. Load applicable rules without dropping safety-critical checks. |
| Requirements and decisions | [Feature 2 spec](../features/feature-2-parts-stock-reservation.md), [C1 extension](../features/feature-c1-guarded-reservations.md), [Feature 1 decisions](../decisions/feature-1-decisions.md), [Feature 2 ADR](../planning/feature-2-parts-stock-reservation/architecture-adr.md) | Feature 2 remains the baseline AC source; the approved C1 extension specifies the additional reservation checks. |
| Memory and hooks | [Memory audit](../../memory_pipeline/memory-audit-report.md) | The local demo supports explicit source-verified writes and source-hash checks. It is not an automatic IDE lifecycle hook or live agent handoff; its training tokenizer is not verified for the active model. |
| Dispatch tools | [MCP server](../../mcp_server/README.md) | Exposes stock, availability, and reservation tools through a separate adapter. Human confirmation is requested, but the server cannot verify it; the host must enforce it. |
| Guardrails and critic | [Refund-agent design](../../guardrails_token_economics/refund-agent-design.md), [C1 extension](../features/feature-c1-guarded-reservations.md) | Refund guardrails are a separate proposal. The implemented C1 reservation critic is deterministic application code; notes are inert data, not an AI prompt-injection detector. |
| Tests and automation | [Test plan](./test-plan.md), [validation report](./validation-report.md), [automation design](./automation-design.md) | Captured backend, Angular, and MCP results are mapped to the local spec. MCP tests use a fixture. A verification runner and CI workflow exist in the current worktree; remote CI and automatic Tester-agent invocation are not yet demonstrated. |

This inventory describes repository artifacts, including the current
uncommitted C1 work; it does not assert that every agent, rule, or hook runs
automatically in every host.

## Candidates: change, because, effect

| Change | Because | Expected effect | Evidence needed |
|---|---|---|---|
| At Tester handoff, provide the current spec, relevant rules, test plan, and existing tests; map criteria before adding tests. The uncommitted Tester instructions already describe this. | A named agent needs explicit inputs, and a duplicate test suite can hide rather than close gaps. | Clearer traceability and less duplicate work; no token saving is claimed. | Run the agent with the inputs, check each mapping and captured result, and compare duplicate tests before and after. |
| Use one verification entry point for local runs and an automatic CI test stage; both are implemented in the current worktree and await review. | Separate, manually copied commands can drift. | More repeatable commands and visible failures. CI test execution is not an AI-agent run. | Review the local run and failure checks; run in a clean CI environment and confirm failures and missing suites are not reported as success. |
| Supply only task-relevant context plus all mandatory rules, using source paths and current approved decisions. | The feature pipeline has several roles and skills; unrelated history may add context without helping the current task. | Potentially less input and ambiguity; actual savings are unknown. | For the same task and model, compare provider-reported token usage and outcomes before/after. Verify required rules and approval gates are retained. |

These are not a claim that the earlier in-session Kata 1 work was completed.
The available repository evidence does not establish that work or its
measurements.

## Rejected optimization

**Do not reuse an earlier stock preview instead of checking again during
reservation.** A concurrent request can change availability between preview
and write. The [no-over-reservation rule](../rules/no-over-reservation.md)
requires the availability check and reservation write to be protected
together; avoiding a check would weaken correctness. The concurrency tests
must remain in place.

## Review boundaries

- Do not remove mandatory safety rules or human approvals to reduce tokens.
- CI logs and reports must not expose secrets or private data.
- The reservation critic, inert notes and batch reservations are specified
  separately from Feature 2. They are implemented locally and await human
  completion review; do not present them as an autonomous AI guardrail.
- Review the separate [automation design](./automation-design.md) before
  changing pipeline wiring.
