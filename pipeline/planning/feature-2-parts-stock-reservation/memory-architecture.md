# Memory Architecture for Parts Reservation

**Status:** Original B1 proposed design; see the [B2 audit](../../../memory_pipeline/memory-audit-report.md) for the later local demonstration and remaining gaps.

**Project:** ServiceForge Feature 2, [Parts Stock and Reservation](../../features/feature-2-parts-stock-reservation.md)

## Purpose

The coding assistant needs to remember project rules and decisions across sessions without carrying entire conversations into every task. This design outlines how relevant information is retained, retrieved, and kept within a token budget. It applies to the assistant's memory, not to the application's inventory store.

## Memory pipeline

```text
                  relevant facts and source references
 +-------------------+ <----------------------- +-------------------+
 |  WORKING MEMORY   |                          |     READ PATH     |
 | Current task,     |                          | Scope, retrieve,  |
 | instructions and  |                          | rank, budget and  |
 | selected context  |                          | inject as needed  |
 +-------------------+                          +-------------------+
          |                                              ^
          | after a turn: candidate facts                |
          v                                              |
 +-------------------+   status-tagged records   +-------------------+
 |    WRITE PATH     | ------------------------> |  LONG-TERM STORE  |
 | Extract, filter,  |                          | Scoped facts and  |
 | verify and tag    |                          | source references |
 +-------------------+                          +-------------------+
          |
          +--> Discard: chatter, raw logs, secrets, temporary state
```

The write path captures durable information after a turn. The read path retrieves relevant information immediately before an assistant call. Session checkpoints can preserve work in progress separately from long-term memory.

## Memory types and stores

| Type | Feature 2 example | Location and use |
|---|---|---|
| **Working** | Current request, relevant source excerpts, and current test output | Context window and optional session checkpoint; not a durable fact store. |
| **Semantic** | Available stock is on-hand minus active reservations; the stock check and reservation write form one protected operation | [Copilot instructions](../../../.github/copilot-instructions.md), the [no-over-reservation rule](../../rules/no-over-reservation.md), and a structured, source-linked file index. |
| **Procedural** | Feature approval and agent handoff steps; backend and frontend coding conventions | [Orchestration](../../orchestration.md) and [build-code skill](../../../.claude/skills/build-code-skill/SKILL.md). MCP can provide tools or resources; it is not itself a memory type or store. |
| **Episodic** | A prior booking-overlap defect and its resolution, relevant when a later task changes booking | Source-linked, timestamped event records in a proposed local persistent vector store for similarity search. |

### Storage selection

- **Files:** Repository documents remain the source of truth. A durable structured file index supports exact lookups by feature, type, status, and namespace.
- **Vector store:** A local persistent vector store indexes scoped episodic records for similarity search. Each result points to its original evidence; the index is not authoritative for project rules. The specific embedded technology is subject to approval.
- **SQL:** Not selected for this design; a file index is sufficient for the initial exact lookups and avoids introducing a separate database.
- **Graph:** Not selected; the initial use case does not require multi-hop relationship queries.
- Assistant-memory storage is separate from the application's mock data; no application database or external service is introduced.
- Feature 1's [booking decision](../../decisions/feature-1-decisions.md) is relevant when booking behavior changes; it is not a stock-reservation rule.
- At the time of this design, the indexes, vector store, and retrieval pipeline were proposals. The later B2 demonstration implements a limited local JSON-based pipeline rather than the full design; see the [audit](../../../memory_pipeline/memory-audit-report.md).

## Scope and provenance

- Each record contains one fact, an ID, type, `repo:branch:env` namespace, related feature or entities, source task, source file or session and turn, timestamp, status, and importance.
- Task-specific memories are limited to the exact repository, branch, and environment. Explicitly marked repository-wide rules can be retrieved within the same repository; other cross-scope reuse requires review.
- For example, `devaryan125/AINativeServiceForgeRepo:SessionB1/HomeTask:local` identifies this repository and branch in a local environment; the environment value must reflect the actual session. A branch-specific record in this namespace is not returned for a different branch or environment.
- Repository-wide records are checked against the current branch's source. Changed or absent rules are not replaced by stale memories.
- Status distinguishes current standing rules, proposed or approved decisions, and superseded or rejected information. For example, the [Feature 2 ADR](architecture-adr.md) identifies release and critic behavior as proposals, not approved Feature 2 requirements.

### Example memory record

| Field | Example |
|---|---|
| ID and type | `stock-reservation-atomicity`; semantic |
| Fact | The stock availability check and reservation write must be one protected operation. |
| Namespace | `devaryan125/AINativeServiceForgeRepo:SessionB1/HomeTask:local` |
| Feature and source task | Feature 2; parts reservation |
| Source | [No-over-reservation rule](../../rules/no-over-reservation.md) |
| Timestamp | Time the record is written, in UTC |
| Status and importance | Current standing rule; high |

This is an illustrative record, not a stored memory. Repository-wide reuse would require explicit scope marking and verification against the current branch.

## Write path: retain, discard, and maintain

- **Retained:** Approved decisions, standing rules, verified domain facts, corrections, and useful failed approaches that could affect future work. Unapproved proposals remain clearly labelled.
- **Discarded:** Raw conversation dumps, routine output, chatter, temporary state, duplicates, credentials, and sensitive data.
- **Evidence:** Project facts are checked against their sources. Exact diffs or errors needed later are linked to their source rather than represented only by a summary.
- **Maintenance:** Individual facts form the first level; related facts are consolidated into topic summaries, and topic summaries can form a feature-level overview. Each level keeps links to the underlying evidence. Stale or low-value records are demoted; replaced decisions are marked as superseded and linked to their replacements.
- **Importance:** Standing rules and approved decisions receive high importance, useful task-specific findings receive medium importance, and incidental historical details receive low importance. Importance influences ranking but cannot override source authority or scope.

**Retain versus discard:** Retain the atomic stock-check-and-reserve rule because it constrains future changes; discard a successful build's routine output because it does not.

## Read path: query, rank, and inject

For a new session working on a reservation concurrency change, an example query is:

> In repository ServiceForge, branch `<current-branch>`, environment `<current-env>`, find current Feature 2 reservation invariants and relevant prior decisions for concurrent requests, ordered by authority, task relevance, and recency.

- **Query and filter:** The current task and trusted repository, branch, and environment determine the query. Scope and status filters are applied before retrieval.
- **Retrieve:** Exact matches come from the structured index and repository files. The local vector store supplies related episodes as a second pass, with namespace and status filters applied before similarity results are selected. Its absence or failure is reported.
- **Rank:** Applicable rules come first, followed by approved task-specific decisions and relevant episodes. Relevance, importance, and recency determine priority within each group; a recent proposal does not override an approved rule.
- **Load just in time:** Short facts and references are loaded first. Full rules, decisions, diffs, and errors are opened only when needed. Older discussion is summarized only when exact wording is not essential.
- **Enforce the ceiling:** The target model's tokenizer measures facts, labels, metadata, and references before injection. Only complete, highest-priority items that fit are included.
- **Handle gaps:** A necessary item that does not fit is represented by a short reference and opened when needed. If essential context still cannot fit, the task needs to be narrowed or given more context capacity. Missing sources and retrieval failures are reported rather than treated as evidence that no rule exists.

In the example, the stock reservation rule is returned as a high-priority fact with its source. A past booking fix is returned only if the task also concerns booking and its namespace matches; the complete source is opened only if needed.

## Example token budget

For an illustrative **16,000-token total context**, reserve:

| Allocation | Tokens | Purpose |
|---|---:|---|
| Retrieved memory | **500 maximum** | Scoped facts, labels, and references |
| Instructions and tool definitions | 3,500 | System and project instructions, tools |
| Live task and working context | 10,500 | Request, source excerpts, and current tool results |
| Response reserve | 1,500 | Assistant output |
| **Total** | **16,000** | Input plus response |

The **500-token hard ceiling** protects space for the live task while allowing a few high-value facts. It is an initial design choice, not a measured optimum. For a smaller model context, the allocations and memory allowance decrease so that input and the response reserve fit the actual limit. Mandatory instructions and source content have their own allocations; they are not excluded from the total budget.

## Reflection and debrief

- **Raw conversation risk:** The write path could store an entire transcript or stdout as one record. Atomic facts and source references avoid this.
- **Hardest type to place:** Episodic memory, because a past failure is useful only while its context and resolution remain relevant.
- **First cut under pressure:** Low-relevance episodic results, before approved rules or task-critical decisions.
- **Open question:** How should we determine when an episodic fix has become stale enough to demote or retire?

## B2 validation checklist

The following checks were planned for B2 and were not run as part of this design. See the [B2 audit](../../../memory_pipeline/memory-audit-report.md) for recorded results and limitations.

- **Round trip:** Store a source-linked Feature 1 decision, retrieve it in a later relevant Feature 2 task, and confirm its source and status. The booking decision must not be presented as a stock-reservation rule.
- **Retention:** Keep a verified, useful fact; exclude raw stdout, conversation dumps, duplicates, and sensitive data from both the structured and vector stores.
- **Isolation:** Confirm that branch-specific records are not returned across repositories, branches, or environments, and that eligible repository-wide rules are checked against the current branch.
- **Retrieval and budget:** Verify exact lookup and episodic similarity search, JIT injection, and complete memory blocks below, at, and above the 500-token limit. No injected block may exceed the limit.
- **Status and failures:** Confirm that proposed or superseded information is not presented as an approved current rule, and that missing sources or store failures are reported.
- **Design audit:** Compare the implemented paths, storage, scoping, and token checks with this design and record any gaps.

## Next step

The later [B2 audit](../../../memory_pipeline/memory-audit-report.md) compares the demonstration with this design and identifies decisions and gaps remaining before a real deployment.
