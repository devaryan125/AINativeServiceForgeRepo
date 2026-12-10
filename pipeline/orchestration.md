# The "develop this feature" pipeline

This is the single, tool-agnostic description of how any feature in this repo gets built. It exists so the same workflow can be followed whether you're driving it from Claude Code, GitHub Copilot, Codex, or reading it yourself. Every tool-specific file in this repo (`CLAUDE.md`, `.github/copilot-instructions.md`, `AGENTS.md`) points here.

## The trigger

Anyone — human or agent — can kick this off with a single instruction:

> **"Develop this feature: `<intent>`"**

That one line is the only input. Everything else below is how it gets turned into a shipped feature.

## Interactive orchestrator

In a VS Code Copilot agent session, the assistant receiving the trigger acts
as the orchestrator. Read this file and `AGENTS.md`, then delegate the stages
below; do not implement application code or tests yourself. Use the existing
named BA, Developer, Tester and review agents. For design, delegate a bounded
design-only task to an available general-purpose subagent; require it to
return a plan without editing files or running commands, then save that plan.
Its tool access is host-dependent, so instructions alone are not a permission
boundary. Only the orchestrator asks the human for approvals.

Check that the required named agents and tools are actually available before
starting. If a required agent cannot be invoked, stop and tell the human;
do not silently impersonate it. Give each subagent the relevant approved
inputs, scope, rules and a clear output contract. Wait for its response and
inspect the output before handing it on. This document and agent definitions
are instructions, not a code-enforced runner or proof of host behavior.

## Stages and handoffs

1. **Preflight and context.** Record the intent, base revision, worktree and
   index status, and existing relevant specs, decisions and rules. Preserve
   unrelated changes. Read the authoritative repository facts needed for
   this intent and cite their sources. If a necessary fact is missing or
   conflicting, stop for a human decision. Record whether live dispatch/MCP
   acceptance is applicable, the selected existing SKU/job/technician and the
   local backend origin. Inventory available host usage/limit controls and
   agree any required time/token budget with the human; do not invent credit
   availability or claim an unenforceable hard cap.
   Record the memory store, truthful repository/environment namespace,
   relevant topics and mandatory fact IDs for BA. Inspect existing rules,
   decisions and store metadata to identify dependencies; do not rely on
   similarity alone to discover mandatory facts. Retrieve BA memory before
   delegation using the automatic preflight gate below. A missing, failed or
   stale preflight report blocks every worker invocation; it is not another
   human approval gate.
2. **BA.** Invoke `ba-agent`, defined in `.claude/agents/ba-agent.md`, with
   `.claude/skills/spec-generation-skill/SKILL.md`. It examines all existing
   feature specs and decisions and produces exactly one feature spec with
   testable criteria, edge cases, dependencies and measurable metrics.
   The spec must be committed before development. If the user has identified
   an existing spec, inspect it instead of creating a duplicate.
3. **Spec approval.** Show the spec, revision, assumptions and unresolved
   questions. Stop and wait for an explicit human decision. A change request
   goes back to the BA for a revision and a new approval; never infer approval
   from silence or an agent response.
4. **Design.** The design subagent reads the approved spec, applicable rules
   and decisions, build skill, and migration skill when the model changes.
   It returns a feature-specific design and implementation plan: affected
   paths, API/data changes, tradeoffs, risks, test approach and open decisions,
   all traceable to the spec. The orchestrator saves it under the feature's
   `pipeline/planning/feature-N-<slug>/implementation-plan.md`. It must not
   expand the approved feature scope. Include the Developer memory topics
   and mandatory IDs required by the approved dependencies; use an explicit
   empty list only when no indexed fact is mandatory.
5. **Design approval.** Show the plan and open decisions; stop for explicit
   human approval. A requested revision returns to design and requires new
   approval. A scope change returns to the spec and its approval gate.
6. **Developer.** Invoke `developer-agent` with the approved spec and design,
   cited decisions, every applicable rule, and the build skill; include the
   migration skill for data-model changes. It implements only the approved
   scope, reports changed paths and commits the implementation. It must not
   change the approved spec or design. Immediately before every Developer
   attempt, retrieve fresh Developer memory for the approved topic/ID list
   and pass the receipt and block as additional inputs.
7. **Tester.** Invoke `tester-agent` with the approved inputs and implementation.
   It adds focused tests, runs the relevant suites and maps every acceptance
   criterion and Definition-of-Done item to actual evidence. Missing coverage,
   skipped tests and unavailable tools are reported, not treated as passing.
   Require exact test-case names, commands, fresh output paths and observed
   results for each criterion, not merely links to test source files.
8. **Reviewer.** Obtain verification and a secrets scan of the exact review
   scope independently, then invoke the read-only `review-agent` with the
   approved inputs, applicable rules, base/head or explicit worktree snapshot,
   actual test results and scan/hook evidence. Follow the executable checks
   below before invoking it; a missing applicable live check blocks review
   readiness. It reads
   `.github/instructions/review-checklist.instructions.md` first and returns
   a report; retain its response unchanged outside the repository until the
   stage/completion gates pass, then publish it under a new feature-specific
   path in `docs/reviews/`. A Fail or unresolved
   required check is No-Ship. For the original Feature 2/C1 C2 review, retain
   the full committed checklist and the user's repository-specification source
   decision; explicitly state that Jira was not fetched.
9. **Human completion decision.** Show the changes, requirement-to-test map,
   review recommendation, unresolved issues, exact proposed memory writes
   (or the reason none are eligible), run ID and complete proposed archive
   contents. Stop for one explicit completion decision covering that entire
   bundle; Ship is a recommendation, not approval. This is the third normal
   human gate, after spec and design. Do not
   create a PR, push, merge, or perform a state-changing MCP action without a
   separate explicit authorization. Never merge automatically.
10. **Delivery.** After a Ship review and completion approval, record the
    separate draft-PR authorization and delivery outcome as described below.
    No-Ship may take the separately approved draft-only exception below,
    without marking review or completion passed. Failed tests do not proceed
    to delivery.
11. **Apply the completion-approved memory plan.** Execute only the exact
    durable, sanitized writes included in completion approval; do not ask for
    a second approval or infer new facts. Sources must already be committed
    and unchanged; committing still needs separate authorization. Save each
    actual receipt. An unexpected fact, changed source, denied/failed write
    or required scope change stops execution for a human decision.
12. **Finalize the run directory.** Follow the publication contract below to
    preserve the completed run under `pipeline/runs/feature-N-run-001/`.
    Reuse completion approval; there is no separate publication pause.
    Publication is an evidence-only addition, not an automatic commit.

### GitHub delivery stage

The independent reviewer decides Ship/No-Ship before PR creation, from the
tested local revision and evidence. A failed test or missing/blocked
verification stops before review and delivery. A No-Ship review normally
returns to Developer. After passing tests and a completed No-Ship review, a
human may separately authorize a draft labelled `[No-Ship]` for inspection.
This exception does not pass the review, completion, memory or archive gates.
Unresolved security findings, a failed/missing exact-diff secrets scan, stale
evidence, missing permissions or unresolved provenance still stop delivery.

For Ship, delivery follows the combined completion decision and precedes
memory writes and run finalization. Use the explicitly invoked
`.github/skills/create-pr/SKILL.md` to propose a draft PR for the exact
reviewed remote diff. Use `.github/skills/publish-pr-review/SKILL.md` to
propose and publish its independent checklist review. Each remote action
requires separate explicit authorization as described in the skill. The
orchestrator fetches PR evidence and performs approved GitHub writes; the
existing `review-agent` retains read/search-only access. Recheck revisions,
preserve the review response, and verify the resulting PR and review on
GitHub. Missing evidence or a No-Ship verdict is not approval. Neither
skill pushes or merges, and neither replaces the feature completion gate.
Commit and push, when needed, need their own authorization before delivery;
the exact committed PR files must match the tested snapshot.

GitHub checks start only after the PR exists. Record their observed status
and the separately approved review publication. Pending or failed GitHub
checks do not become local passes; failure requires human triage and repair
or a fresh valid run. A passing GitHub result does not turn a No-Ship
review into Ship. Report checks as passed only when all required PR checks
for the approved head have passed; missing checks are not passes. Merge
remains a separate human decision.

#### Recording delivery

New controlled runs require the delivery stage; older checkpoints without
the delivery requirement retain their previous behavior. Delivery attempts
are recorded separately in the external `state.json`, so the No-Ship
exception never alters the failed reviewer attempt or enables normal
completion. For a Ship run, `recover` points to delivery after completion
until an approved PR review recommends Ship and GitHub checks pass. A
No-Ship PR review or failed checks blocks the normal run; retain the draft
and ask a human rather than automatically merging or retrying remote writes.

Before PR creation, save a proposal JSON outside the repository. `base_sha`
and `head_sha` are full lowercase commit IDs, and `scan_report` names an
external JSON file:

```json
{
  "repository": "owner/repository", "base": "base-branch", "head": "head-branch",
  "base_sha": "<base commit>", "head_sha": "<head commit>",
  "title": "<approved title>", "body": "<approved body>",
  "draft": true, "verdict": "Ship", "scan_report": "<external scan.json>"
}
```

The scan report contains `status: "passed"`, the same `base_sha` and
`head_sha`, and `evidence` and `evidence_sha256` for the actual nonempty
external exact-diff scan output. For No-Ship, set `verdict` to `"No-Ship"`
and label both title and body; the title begins `[No-Ship]`. Show the exact
proposal, findings and limits to the human, then record their explicit
decision before invoking GitHub:

```powershell
python -m pipeline.controls delivery-authorize --state <external-state.json> --proposal <external-proposal.json> --decision-ref <human-decision>
```

The C3 preflight must be explicitly required and passing before delivery;
declaring it not applicable does not authorize GitHub actions. The control
rechecks prior gates, verifies the report and scan evidence
hashes, requires the tested HEAD and compares each PR-diff file against the
tested snapshot. It validates recorded scan metadata, not the scanner's
identity or the truth of a supplied report; the orchestrator must run and
inspect an appropriate scanner and independently verify remote base/head,
tool permissions and approval. It does not create, commit or push anything.

After the actual GitHub action, save an external result JSON containing the
approved `repository`, `base`, `head`, `base_sha`, `head_sha`, `title` and
`body`, plus `draft: true`, `pr_url`,
`github_checks` (`"pending"`, `"passed"` or `"failed"`), `review`
(`"not-submitted"` or `"submitted"`), and `readback` plus
`readback_sha256` for nonempty actual GitHub readback evidence. A submitted
review additionally needs `review_verdict` (`"Ship"` or `"No-Ship"`),
`review_url` and `review_approval_ref` from the separate human approval.
Record it with:

```powershell
python -m pipeline.controls delivery-record --state <external-state.json> --result <external-result.json>
```

Use a new result file for each subsequent GitHub readback; retain earlier
results unchanged. Record an interrupted or ambiguous operation instead with
`delivery-record --state <external-state.json> --failure <reason>`. Inspect
GitHub for an existing PR or pending review before any newly authorized
attempt; never silently retry. The controls hash supplied evidence but do not
authenticate the human or call GitHub, so actual host actions and readbacks
remain the orchestrator's responsibility.

Delivery proposals, scan outputs and GitHub readbacks remain outside the
repository. A finalized Ship archive includes their hashes/references in its
state, not copies of those later artifacts. A No-Ship exception remains an
external incomplete run; it is not published as a completed archive.

## Deterministic stage gates

The orchestrator must invoke `python -m pipeline.controls` around the actual
agent calls. These bounded local checks reuse installed dependencies and do not invoke models,
launch agents, authenticate a human, or grant approval. Responses contain
IDs/counts rather than full artifact contents to conserve context.

1. Prepare the current-session preflight configuration described below.
   `python -m pipeline.controls wiring` remains a standalone diagnostic;
   the full automatic gate includes it.
2. Choose a persistent external run directory and create `state.json` there:
   `python -m pipeline.controls init --state <external-state.json> --spec
   pipeline\features\feature-N-<slug>.md --design
   pipeline\planning\feature-N-<slug>\implementation-plan.md
   --preflight-config <external-preflight-config.json>`.
   Initialization automatically runs preflight, saves its report and exits
   nonzero on Blocked while preserving the initialized state and report.
   Add `--require-live-mcp` when applicable. Spec/design must be distinct
   repository paths; they may initially be absent.
3. Immediately before each actual worker invocation, run `begin --state
   <state> --stage <ba|design|developer|tester|reviewer>`. Attach actual input
   receipts with repeated `--input <path>` (including BA/Developer memory
   receipts). This durably counts the attempt before the agent starts.
4. After the agent returns, run `finish --state <state> --stage <worker>`,
   with repeated `--output <path>` for handoff artifacts and invocation
   evidence. BA's assigned spec is validated automatically. Design requires
   populated `## Affected paths`, `## API/data changes`, `## Tradeoffs`,
   `## Risks`, `## Test approach` and `## Open decisions` sections.
   Developer needs nonempty outputs and cannot output the approved spec/design.
5. Tester finish additionally requires `--evidence <verification-directory>
   --mapping <external-traceability.json>`. Reviewer finish requires
   `--report <external-review.md>`. Both recheck current test evidence.
6. Only after explicit human decisions, run `approve --state <state>
   --stage <spec-approval|design-approval|completion> --decision-ref
   <recorded-human-decision>`. Byte-level spec/design hashes and time are
   recorded. Changing an artifact invalidates its previous gate and
   downstream dependencies. The spec must be committed before Developer.
   For completion, additionally pass `--run-id feature-N-run-001
   --memory-plan <external-run>\memory\plan.json` to seal the exact
   post-completion actions described below. A legacy completion entry without
   this scope does not authorize memory writes or publication.

All abbreviated commands above use the `python -m pipeline.controls` prefix.
Keep live state, generated maps/reports and test evidence outside the
repository to avoid changing the snapshot being checked. After completion,
publish sanitized evidence with its exact reviewed revision and hashes as
an explicitly identified scope extension. Missing artifacts or changed
attempt inputs fail; an entry alone is not proof an agent was invoked.

### Automatic preflight gate

The existing controls invoke `pipeline/preflight.py`; this is not another
runner or agent. Before BA and every subsequent worker, the gate must have a
current Pass report. There are exactly these checks:

| Report ID | Check | Blocking condition / scope |
|---|---|---|
| `configuration` | Nonempty intent, repository, environment and feature | Missing/malformed run context |
| `wiring` | Existing roles/prompts/skills, read-only reviewer, hook matcher/command, references and CI | Missing or inconsistent wiring; not proof of native discovery |
| `local-tools` | Git, Java, Maven, Node, npm, current Python; import discovery for MCP/tiktoken | Missing executable/dependency; no build/install/version-compatibility claim |
| `workspace` | Git root, HEAD, attached branch, origin identity, index, conflicts and in-progress Git operations/lock | Wrong repository, detached HEAD, conflicts or active operation/lock |
| `worktree` | Record dirty/staged/untracked status | Dirty files alone are allowed and preserved; never stash/reset them |
| `sources-and-bindings` | Hash wiring files, all rule/decision Markdown, declared context sources, configuration and memory store | Missing/unreadable/out-of-repository declared context source |
| `host-inventory` | Current-session discovery evidence for BA/Design/Developer/Tester/Reviewer and delegation/read/search/write tools | Missing agent/tool or stale inventory; host-reported, not an invocation/permission proof |
| `native-hook` | Latest supplied hook JSONL event: recent timestamp, scanned write, no findings, no-objection and argument hash | Missing/stale/malformed/denied event; a config file or canary alone is not enough |
| `ba-memory` | Actual BA retrieval: store/schema, namespace, committed unchanged sources, mandatory IDs, 500-token block | Missing/corrupt store, stale source, mandatory fact/budget failure; valid empty memory is allowed |
| `live-mcp` | Explicit applicability matching `--require-live-mcp`, required host tool inventory/evidence, and a read-only local backend policy probe | Missing tools, unreachable/slow backend, redirect/non-200 response, invalid JSON/schema or a policy other than the required 45 minutes; no backend launch or reservation |
| `c3` | Required for new delivery runs; C3 tool inventory/evidence | Required but unavailable/not verified; no PR/review/plugin write probe |

Optional integrations must explicitly say `not-applicable` with a reason;
missing/unknown required capabilities never become Pass. The host inventory
and latest supplied hook event must be at most 15 minutes old (one minute
future-clock tolerance). Local JSON evidence is not authenticated: the
orchestrator must use actual current-session discovery/events, not fabricate
them. Preflight cannot prove that a later remote write will be permitted.

When live MCP is required, the backend probe makes one `GET /api/dispatch/policy`
using the MCP server's local-origin validator and dispatch-policy schema.
`SERVICEFORGE_BASE_URL` selects the origin (default `http://localhost:8080`),
as for the later live verifier. The HTTP client has a five-second operation
timeout and a six-second overall async deadline; it ignores proxy environment
variables and never follows redirects. The report records the selected origin.
Ensure the IDE's MCP configuration uses the same origin: this direct HTTP check
does not validate the IDE-managed stdio connection, MCP initialization, stock,
availability, or write permissions. Tester still performs the real temporary
stdio acceptance described below. An explicitly not-applicable live integration
performs no backend probe. Do not mark a required integration not applicable
merely because its backend is stopped.

Configuration shape (substitute real observed values and paths):

```json
{
  "intent": "The requested feature intent",
  "repository": "devaryan125/AINativeServiceForgeRepo",
  "environment": "local",
  "feature": "feature-N",
  "sources": ["AGENTS.md", "pipeline/rules/no-over-reservation.md"],
  "memory": {
    "store": "memory_pipeline/memory_store.json",
    "topics": ["reservation"],
    "required_ids": ["reservation-atomicity"],
    "query": "Relevant reservation rules"
  },
  "host": {
    "observed_at": "<current ISO UTC timestamp>",
    "agents": ["ba-agent", "general-purpose", "developer-agent", "tester-agent", "review-agent"],
    "tools": {
      "delegate": "<actual host tool ID>",
      "read": "<actual host tool ID>",
      "search": "<actual host tool ID>",
      "write": "<actual host tool ID>"
    },
    "evidence": "<actual current-session discovery source>",
    "hook_events": "<actual hook events.jsonl path>"
  },
  "integrations": {
    "live-mcp": {"required": false, "status": "not-applicable", "evidence": "<why not needed>"},
    "c3": {"required": true, "status": "available",
           "tools": ["<discovered PR create>", "<discovered PR read>",
                     "<discovered review create/submit>", "<discovered inline comment>"],
           "evidence": "<actual current-session discovery source>"}
  }
}
```

Required integrations use `required: true`, `status: "available"`,
an explicit nonempty `tools` array naming all required host tools, and actual
discovery evidence. For C3, inventory the applicable PR, review and plugin
capabilities; do not mark it optional just because a needed tool is missing.
The source/topic/mandatory-ID lists come from this intent's dependency
inventory, not always the example above. Never weaken requirements to pass.

Reports are append-only under the external run's
`handoffs/preflight-001/report.json`, `preflight-002/`, etc.; an actual bounded
BA memory receipt is saved alongside each report. `state.json` retains their
status, paths and hashes. `begin` attaches the passing report to every worker
and its BA receipt automatically to BA's inputs. Pass/Blocked/Not applicable
are recorded per check; failure consumes no worker attempt and launches no
agent. Reports/receipts are included in the finalized run archive.

Before any worker, `recover`/`begin` recheck report/receipt integrity,
HEAD/branch/index, executable locations, bindings and fresh host/hook evidence.
Required live MCP also repeats the bounded backend probe; a stopped backend or
changed origin blocks before a worker attempt is consumed. Start/check services
separately under the host's approval procedure, then rerun preflight; the gate
does not start or restart either Java or an MCP process.
Changed code in the named wiring files, rules, decisions, context/configuration
or memory store invalidates preflight; expected untracked implementation
edits do not by themselves invalidate it. Refresh evidence on resumption or
after relevant changes, then run one bounded recheck:

```powershell
python -m pipeline.controls preflight --state <external-run>\state.json --config <current-preflight-config.json>
python -m pipeline.controls recover --state <external-run>\state.json
```

Keep previous reports and cumulative worker attempts. Do not retry a blocked
preflight in a loop; report the failed check and next remediation instead.
An interrupted report directory is preserved and the next check uses a new
number. No full test suite, agent launch, dependency installation or remote
permission/write probe is performed. Retrieval reuses existing local memory
adapters/tokenizer/cache behavior; no model inference call is introduced.
After completion, only explicitly planned successful memory-store transitions
with matching before/after-hash receipts are exempted from binding invalidation.
Save each receipt before the next write; other store mutations still block.
These checks do not impose an agent-wide token/credit cap or replace final
verification, semantic review, live acceptance or delivery authorization.

### Finalized in-repository run directory

Every completed run is published under `pipeline/runs/feature-N-run-001/`
(increment the positive run number; never overwrite a previous run).
The layout is documented in [runs/README.md](runs/README.md).

During the run, keep `state.json`, `human-decisions.md`, `handoffs/` and
`memory/` together in the external run directory. Save every actual agent
response/invocation record under `handoffs/` with unique stage/attempt names.
Save original memory receipts at unique attempt paths, pass them to
`begin --input`, and retain byte-identical copies of the latest BA/Developer
receipts as `memory/ba-retrieval.json` and `memory/developer-retrieval.json`.
Record approval/change-request rationale, references and time in
`human-decisions.md`; the state only records references/hashes, not the
human's full explanation.

Run each verifier invocation in a new directory inside this external run,
for example `handoffs/tester-attempt-01/verification`. Keep each mapping and
review response in its own attempt path too. Pass their actual paths to
Tester/Reviewer `finish`; the finalizer derives the latest passing artifacts
from state and copies them into top-level `verification/`, `traceability.json`
and `review.md` without rewriting their contents. Previous attempt logs stay
under `handoffs/`.

Before completion approval, save `memory/plan.json`. It has a `writes` array;
when empty, include a nonempty `no_write_reason`. Each write contains exactly:
`store_path` (absolute), `namespace` (repository/branch/environment),
`candidate` (the complete `Candidate` fields, with a JSON array for topics),
and `source_sha256` (the approved source file's byte hash). Candidate fields
are id, fact, kind, status, feature, topics, source_task, source_turn,
source_path, scope and importance. Use status `approved`; CLI writes use
source_task equal to feature, source_turn `human-approved-decision`, and
importance `medium`. Match the exact subsequent CLI values, including the
store path, namespace and scope. No placeholders or inferred extra facts.
Keep writable runtime memory storage outside the sealed evidence directory.

An empty plan is:

```json
{"writes": [], "no_write_reason": "No new durable decisions for this feature."}
```

When completion-approved memory writes occur, save the actual successful receipt (or an
array for multiple writes) as `memory/approved-write.json`. Otherwise record
why no eligible durable decisions exist before approval in the human-decision log. A denied,
failed or deferred required write is not a successful no-memory outcome.

Include the completion decision and all gate/reopening references in
`human-decisions.md` before recording the combined approval. That approval
hashes the plan and all existing publishable files (not the mutable state).
Only the state, derived manifest and planned successful memory-write receipt
may be generated afterward; new or modified archive inputs need renewed
completion approval. Run finalization without another human pause:

```powershell
python -m pipeline.controls finalize --state <external-run>\state.json --run-id feature-N-run-001 --memory-outcome no-eligible-decisions
```

Use `--memory-outcome written` when the approved-write receipt exists.
Finalization reuses the completion reference and rechecks the approved run ID,
unchanged archive inputs, exact planned memory receipts, completed/current gates, retrieval-receipt linkage, required
files and the existing secrets patterns; linked paths, unsupported non-text
artifacts, missing evidence and existing destinations stop publication.
It stages the complete directory and renames it into place, with
`manifest.json` recording file hashes, original relative source paths,
tested revision/snapshot identity and publication provenance. This checker
does not authenticate approval, prove agent execution, or replace human
privacy review and the delivery secrets scan.

The archive is audit evidence, not live state; mutation commands reject
in-repository checkpoints, but files are not OS-locked or tamper-proof.
It is not a fresh tested snapshot: publishing it
changes the worktree, so do not claim the original verifier covered these
new evidence files. Any intervening tracked memory/source/configuration
change must receive fresh testing/review/completion gates before finalization.
Do not overwrite earlier verification directories or bypass freshness to
publish. No commit/push is performed by finalization.

### Machine-readable handoffs

`python -m pipeline.controls spec --spec <path>` checks populated required
fields/sections, enumerable criteria and common placeholders. It returns the
spec hash and ordinal IDs `AC-01`, `DOD-01`, etc. Use top-level numbered or
bulleted criteria; separate DoD items in a table cell with `<br>`. Any spec
change needs renewed approval/mapping. Structure is not business correctness.

Verification stores actual named outcomes in each suite's `cases` object in
`summary.json`: `backend:<fully-qualified-class>#<method>`,
`frontend:<Jasmine suite> / <description>`, `mcp:<Python test ID>`,
`memory:<Python test ID>`, `controls:<Python test ID>` and `hook:<test name>`.
Fresh backend JUnit XML is copied and hashed. The lightweight Jasmine reporter
and unittest wrapper use existing dependencies. Missing, ambiguous, skipped
or failed named cases, or a count differing from the runner total, fail.

Tester supplies JSON with this shape, covering **every** emitted AC/DoD ID:

```json
{
  "spec_sha256": "<approved spec SHA-256 in lowercase>",
  "requirements": {
    "AC-01": ["backend:com.serviceforge.ExampleTest#method"],
    "DOD-01": ["frontend:Example suite / example behavior"]
  }
}
```

`python -m pipeline.controls trace --spec <path> --mapping <map.json>
--evidence <directory>` rejects stale specs, missing IDs and mapped tests
that did not actually pass. Add `--require-live-mcp` when applicable. A mapped
passing test does not prove its assertions cover the requirement; the
independent reviewer must inspect that relationship.
Saved-evidence checks reparse runner outputs/JUnit XML and compare the named
cases to the summary, so editing summary IDs alone cannot invent a test.

For new controlled runs, retain the review's five ordered `## 1.` through
`## 5.` area headings and detailed checklist findings. Add a three-column
`| ID | Status | Evidence |` matrix: every AC/DoD ID plus `QUALITY`, `SECURITY`,
`COMPLIANCE` and `DESIGN`, with nonempty evidence and one of `Pass`, `Fail`,
`Needs Human Decision`. Include additional applicable checklist IDs too.
End with `**Verdict: Ship.**` or `**Verdict: No-Ship.**`, optionally followed
by justification on that line. Ship with any failed/unresolved matrix row is
rejected. This supplements the full Feature 2/C1 profile where applicable;
historical reports are not rewritten as new gate evidence.

### Checkpoint recovery

`python -m pipeline.controls recover --state <state>` identifies the earliest
missing/invalid stage, attempts used, reason and running attempt, rechecking
hashes, predecessor attempt IDs and Tester evidence. An interruption does
not reset counts. After inspecting the original process and resolving unknown
write outcomes, close it with `finish ... --failure '<reason>'
--failure-kind interrupted`, then begin a new attempt.
Attach existing failure logs with `--output <path>`; their hashes and No-Ship
report hashes are retained on failed attempts as well.

Use failure kind `test-failure` for actual failed tests (Developer repair),
`invalid-output` for malformed handoffs (same-stage retry), or `blocked` for
quota, permissions, denied hooks and mandatory evidence/tool failures (hard
stop). `reopen --state <state> --stage <worker> --reason <human-decision-ref>`
records an explicit human revision/unblock without resetting counts. A changed
or reopened upstream stage invalidates downstream gates.

There are at most three worker attempts per stage, including interrupted
attempts and Developer repairs. State creation refuses overwrites; updates
use an exclusive lock and atomic replacement. A leftover lock requires
inspecting the original process before authorized cleanup, not silently
deleting it. Reuse the same state across sessions; do not create a new state
to evade exhausted attempts. State/references are provenance, not tamper-proof
authentication, and correct tool invocation remains the host's responsibility.

## Required memory handoff

The existing orchestrator, not a new runner or agent, invokes
`memory_pipeline.pipeline_step`. Use Python with
`memory_pipeline\requirements-core.txt` installed. This lightweight path
needs the training tokenizer, not an embedding-model download. The full
`memory_pipeline\requirements.txt` is needed only for episodic embedding.

For each new feature, record an explicit store path, repository, environment,
topics and mandatory IDs. Reuse an existing sanitized store or create one
with the explicit initialization command below; a missing/corrupt store is
otherwise an error. Repository
identity is an explicit input: check it against the actual Git remote.
Branch is derived from Git; detached HEAD stops the command. Do not copy
records into a new branch just to bypass namespace isolation.

On first use, run `python -m memory_pipeline.pipeline_step init --store <path>`.
It creates an empty valid index without facts or embeddings, validates an
existing index without changing it, and refuses to replace a corrupt index.
No matching records with an explicitly empty mandatory-ID list is a valid
empty-memory result; initialization never fabricates required facts.

Example retrieval from the repository root (the orchestrator substitutes the
actual feature/dependencies, not a hardcoded Feature 2 profile):

```powershell
python -m memory_pipeline.pipeline_step retrieve --store memory_pipeline\memory_store.json --repository devaryan125/AINativeServiceForgeRepo --environment local --role ba --feature feature-N --topic reservation --required-id reservation-atomicity --query 'Reservation requirements'
```

Repeat with `--role developer` and the approved topic/mandatory-ID list before
build. Repeat `--topic`/`--required-id` for multiple values. Omit
`--required-id` only when the dependency inventory explicitly has no mandatory
indexed facts; still read all applicable committed rules and decisions.
Never weaken that list because retrieval failed. If an applicable source is
not indexed, stop to approve and index its exact excerpt, then retrieve again.

The JSON receipt contains namespace, revision, selected/required IDs, source
paths and SHA-256 values, timestamp, `memory_block`, and its complete
`cl100k_base` token count. Inject only `memory_block` as bounded memory context;
save the receipt separately in the feature handoff. An empty block is an
explicit successful no-match result only when no mandatory ID is missing.

The command reuses source-backed ranking, scope/status filters and the
500-token ceiling. Matching sources must be committed and unchanged;
selected facts must still be exact, sanitized source excerpts. Missing/stale
sources, missing mandatory IDs and mandatory overflow stop the handoff.
Optional facts may be omitted whole, never silently shorten a mandatory fact.
BA may see clearly labelled proposals, but they cannot satisfy mandatory IDs;
Developer never receives proposals. Repository-scope facts may cross branches
and environments only inside the same repository, with current source
verification; branch-scope facts require the exact namespace.

Episodic matching loads the existing local embedder lazily in offline mode.
It never downloads model weights during a stage. A missing dependency/cache
or changed embedding model stops relevant episodic retrieval; do not silently
drop it or substitute fabricated vectors. Use sanitized feature queries,
not personal data, credentials, customer records or untrusted transcripts.
The pattern filter is not a complete privacy boundary. The 500-token measure
is a training budget, not the current Copilot model's billing counter.

For writes already included in the combined completion approval (including
the exact fact and source file's byte-level SHA-256):

```powershell
python -m memory_pipeline.pipeline_step remember --store <approved-store> --repository devaryan125/AINativeServiceForgeRepo --environment local --feature feature-N --topic reservation --id feature-N-decision --source-path pipeline/decisions/feature-N-decisions.md --fact '<exact single-line excerpt>' --completion-state <external-run>\state.json --approved-source-sha256 '<approved file SHA-256>'
```

The command derives the reference from completion and verifies the entire
write against the sealed plan before touching storage. It does not ask for
another approval. Manual/preflight indexing outside a completed feature may
still use `--approval-ref` with an explicit human decision.
Use the approved hash, not a freshly substituted hash after a change.
Default writes are semantic and branch-scoped. Use `--kind procedural` or
`--kind episodic`, or `--scope repository`, only when explicitly approved.
The source must already be tracked, committed and unchanged; the fact must
be an exact eligible excerpt. `Get-FileHash -Algorithm SHA256` can produce
the approval hash (pass its value in lowercase). The write waits for the
existing queued writer's actual outcome and records commit/approval
provenance. Observe `stored` versus `duplicate`; changed existing records
or conflicting IDs stop for human-approved maintenance, never auto-promote
a proposal or auto-supersede a decision.

Only the orchestrator writes the store, serially; the JSON store has no
cross-process lock. Do not run simultaneous pipelines against the same
writable store. Commit only sanitized repository memory with authorization;
keep private runtime stores outside the repository. The shipped
`memory_store.json` is tracked demonstration data, not a private-memory sink.
Post-completion decision/index changes are a separate scope from the earlier
code review: record their exact paths/revision, and obtain fresh verification
and review before including them in a delivery. A supplied approval reference
is provenance, not authentication; the human gate remains host-driven.

## Executable checks, not another runner

The orchestrator invokes these bounded commands as tools; they neither invoke
agents nor make approval decisions. The human still starts with the intent,
not a terminal runner.

Before each writing-agent attempt, run:

```powershell
node --test --test-reporter=tap .github\hooks\secrets-scan.test.mjs
```

Stop on a nonzero exit. These canaries invoke the real hook command with a
synthetic credential, clean content and malformed input. They prove command
behavior, not native host interception. Separately verify host hook loading
and preserve available native events/transcripts for the reviewed writes.
Missing historical coverage remains missing; never backdate an attestation.

After Tester finishes, freeze code, tests and configuration. Run independent
verification from the repository root, using Python with the existing MCP
dependencies installed (on Windows, `mcp_server\.venv\Scripts\python.exe`
when that environment is available):

```powershell
$evidence = Join-Path $env:TEMP ("serviceforge-verification-" + [guid]::NewGuid().ToString("N"))
python pipeline\verify.py --output-dir $evidence
```

The output directory must be new and outside the repository. This runs
`mvn clean test`, frontend tests, fixture-backed MCP tests, memory tests,
stage-control and C3 plugin-inventory regressions, and hook canaries.
It rejects failed, skipped or missing test totals; saves actual stdout/stderr;
hashes each output; and records UTC times, HEAD, index and non-ignored
tracked/untracked file hashes before and after testing. A changed or unreadable
snapshot fails verification even if every test passed. Ignored build output
is not part of that snapshot; these hashes are not a secrets scan.

For changes affecting dispatch APIs or MCP, the same verification must also
exercise the actual, already-running local backend:

```powershell
python pipeline\verify.py --output-dir $evidence --live-mcp <SKU> <JOB_ID> <TECHNICIAN_ID>
```

Use one invocation with the applicable arguments, not both examples against
the same directory. `SERVICEFORGE_BASE_URL` selects a local backend origin
(default `http://localhost:8080`). The check opens a real MCP stdio session,
discovers tools/output schemas, validates live stock accounting and the
45-minute availability contract, and checks invalid read-input rejection.
It never calls the reservation tool. It has a 45-second overall timeout and
10-second protocol read timeout. It neither starts nor stops Java; follow
the host's Java-launch procedure when a backend needs starting. Unavailable
backend, bad fixture selection or failed contract means stop and report,
not silently substitute the fixture backend.

The standalone diagnostic is
`python -m pipeline.mcp_acceptance <SKU> <JOB_ID> <TECHNICIAN_ID>`.
Tests of this diagnostic use a fixture backend; those tests do not establish
live Java-backend acceptance or native host MCP permissions.

Before handing evidence to Reviewer, run:

```powershell
python pipeline\verify.py --check-evidence $evidence
```

Add `--require-live-mcp` when live dispatch acceptance is applicable. This
compares the current repository snapshot with the tested one, requires all
expected suites exactly once with passing status, and rehashes their outputs.
It rejects missing applicable live evidence. Compare the approved spec/design
hashes as well. A file's presence or an agent's "passed" statement cannot
replace these checks. This detects drift, not deliberate forgery of both
evidence and hashes; retain actual command execution records.

Save reports only after recording the tested snapshot. Report/handoff files
added afterwards are evidence-only additions, not part of that tested
snapshot; identify their exact paths and hashes separately. Any code, test,
dependency or configuration change requires fresh verification and review.
Do not silently re-label an older report as covering the new snapshot.

## Evidence, limits and recovery

- Maintain live checkpoints/evidence externally; after completion publish a
  sanitized feature handoff under its planning directory as an explicitly
  identified evidence-only addition. Record
  the base and review revisions or worktree snapshot, invoked agent names,
  paths, commands/results, review report path, failures and retry counts.
  Record actual usage only if the host exposes it; otherwise say unavailable.
  Include each attempt's start/end time, status, failure category, input and
  output hashes, dependency stages, applicable checks and next required action.
  Preserve failed attempts and original test outputs; never overwrite them.
- For each human approval record the decision, time, artifact path and
  SHA-256 of the entire approved spec or design. Before implementation, review
  and completion, recompute both hashes. A mismatch invalidates that approval:
  stop and obtain renewed approval. Keep the approved artifacts unchanged;
  record changed implementation paths in the handoff record instead.
- Allow at most two retries after an initial stage attempt. Report the exact
  contract failure to the relevant agent. Test failures or No-Ship return to
  Developer, then rerun Tester and Reviewer on the new scope. Count these
  repair cycles against the Developer retry limit. If a limit is reached,
  stop for a human; do not alter requirements merely to make tests pass.
- Retry only a known transient read failure or a correctable output-contract
  failure, within that same cumulative limit. Quota/billing exhaustion,
  permissions, denied hooks, unavailable mandatory evidence and unknown write
  outcomes stop immediately. Do not retry quota failures as network errors,
  reset counters by restarting a session, or loop on a pending approval.
- Stop immediately for a denied hook, missing required tool or agent,
  unavailable mandatory evidence, ambiguous requirements, unsafe commit,
  changed approval artifact, or unapproved state-changing action. Do not
  fabricate a result or retry an action with an unknown side-effect outcome.
- Commits must include only the intended feature files; inspect the index and
  worktree first. If safely isolating staged or pre-existing changes is
  uncertain, stop rather than including or discarding them. If a role cannot
  make its required commit, report that and ask the human before proceeding.
- The existing Copilot secrets hook covers only its configured write tools and
  patterns, subject to host support. Shell writes, unknown tools and hook
  failures may be outside its protection. A staged-diff scanner is additional
  evidence, not proof that every historical write was intercepted. See
  `pipeline/feature2/c2-validation.md` for demonstrated coverage and gaps.
- Read relevant committed rules and decisions before BA and Developer
  handoffs. The [local memory pipeline](../memory_pipeline/memory-audit-report.md)
  is invoked at the required handoffs above, not as an IDE-wide post-turn
  hook. Do not treat its training tokenizer as the current model's token
  counter. Save actual retrieval/write receipts; no receipt means no proof
  that a memory operation occurred.

## Recovery after interruption

Resume through the same orchestrator with the feature and handoff-record
path. There is no automatic `--resume` command.

1. Read the recorded attempts and inspect current HEAD, index, worktree and
   available processes/tools; do not launch a duplicate backend or agent.
2. Recompute approved artifact hashes and compare each completed stage's
   input/output hashes and dependency records. A missing record is unverified,
   not a completed stage. Preserve cumulative attempts across sessions.
3. Resume at the earliest invalid/incomplete stage. A changed spec invalidates
   spec approval and every downstream stage; changed design invalidates design
   approval and downstream stages; changed implementation/tests invalidates
   verification and review. Do not discard unrelated user changes.
4. Rerun live checks after interruption even if their old records passed:
   backend availability, stock and host connections are not durable facts.
   Resolve unknown write outcomes before retrying; retain the original
   reservation request ID and payload if a human authorizes that retry.
   Reretrieve memory before the next BA/Developer attempt; recheck source
   hashes, namespace and approved mandatory IDs rather than replaying a stale
   context block. A failed memory write must be inspected before retrying;
   preserve its approval reference and candidate identity.
5. If required state or evidence cannot be reconstructed, stop and give the
   human the failed stage, reason, attempts used and exact next action.

## Host boundary

The VS Code Copilot path requires a host that discovers the existing agents,
supports delegation and loads the configured hook. Verify those behaviors in
the actual session; file presence alone does not establish them. The tools
enforce recorded stage contracts, hashes and cumulative retry counts when
invoked, but the host/model can bypass their invocation. There is no
code-enforced agent timeout, token cap or merge
gate. Claude Code and other hosts may follow these instructions manually but
have not been verified for this integration. Never claim an independent
review if the reviewer was not actually invoked independently.

The verification harness enforces its command timeouts, test-result handling
and in-run snapshot comparison in code. The live MCP diagnostic enforces its
own timeout and read-only call selection. Stage controls enforce checkpoint
readiness, approval hashes, traceability membership and report consistency,
not an agent's inner loop, test meaning, historical-write reconstruction or
human identity. Actual approval collection and tool invocation remain the
orchestrator's duty. An end-to-end feature run, native hook proof and per-host validation
must be recorded before claiming those capabilities demonstrated. Deployment,
automatic merge and an IDE-wide automatic post-turn memory hook are not added
here. Memory commands are executable and tested, but their invocation and
injection at the correct stage remain the interactive orchestrator's duty;
a new feature run is still needed to demonstrate the complete host handoff.
