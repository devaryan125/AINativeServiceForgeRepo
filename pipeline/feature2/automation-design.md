# C1 verification automation: review proposal

**Status:** The deterministic runner and CI workflow are implemented in the
current worktree; the remote CI run is not yet demonstrated. Automatic
Tester-agent invocation remains unimplemented. The existing
[feature pipeline](../orchestration.md) remains authoritative.

## Goal

For Feature 2 now, and later features using this stack, run the relevant
checks consistently and make their results available for review. Keep
automatic **test execution** distinct from automatic **Tester-agent
invocation**: the first does not prove the second.

## Deterministic verification

1. The [verification entry point](../verify.py) can run locally and
   in CI. It runs the configured backend, frontend and MCP suites with
   explicit working directories and prerequisites.
2. The [CI workflow](../../.github/workflows/verification.yml) is configured
   for pull requests and pushes without path filters. It runs commands; it
   does not invoke an AI agent. Its first remote run is still needed to
   validate the workflow and clean environment.
3. Keep the existing Tester responsible for reading the relevant spec and
   mapping actual results to its acceptance criteria. The initial local
   subagent attempt could not execute commands; until a supported handoff
   is demonstrated, the agent-run requirement remains a gap.
4. Preserve both human checkpoints: approve the spec before development,
   then review the implementation and evidence before completion. A green
   test job is not a substitute for either approval.

No background server or deployment is required for these checks. The restart
test starts isolated application contexts; MCP uses its test fixture.

### Candidate commands

The entry point runs these commands in the stated directories using the
project's installed dependencies:

| Area | Command | Expected evidence |
|---|---|---|
| Backend, from `backend` | `mvn test` | Maven output and JUnit results, including reservation tests |
| Frontend, from `frontend` | `npm test -- --watch=false --browsers=ChromeHeadless` | Angular test output; Chrome must be available |
| MCP, from repo root in an environment with `mcp_server/requirements.txt` installed | `python -m unittest mcp_server.test_server -v` | Python unittest output; fixture-based, not a live-backend claim |

For local use, install Java/Maven, Node, Chrome and the frontend dependencies,
and install `mcp_server/requirements.txt` in the Python environment running
the entry point. From the repository root, for example:

```powershell
mcp_server\.venv\Scripts\python.exe pipeline\verify.py --output-dir verification-run
```

Use a new output directory for each run. CI uses Java 17, Node 20, Python
3.12 and Chrome on its hosted runner. It currently uses `npm install
--no-package-lock` and unpinned Python dependency ranges; installations are
not reproducible. The existing untracked frontend lockfile was not changed;
review a lockfile strategy before switching CI to `npm ci`.

## Results and failure behavior

- Record the revision and, for local runs, whether the worktree is dirty.
  Identify the suite, command, status, and captured output for each run.
- Report a nonzero result, missing prerequisite, timeout, or missing output
  as failed or blocked, never as passed. A required skipped or unmapped test
  remains an explicit gap; aggregate green results do not prove every AC.
- The runner requires a new output directory and saves each suite's output
  and `summary.json`. The workflow uploads that directory with a seven-day
  retention setting. CI run logs and artifacts are visible according to
  repository access; inspect tests and outputs for sensitive data before
  pushing changes. Artifact access depends on repository settings.
- The Tester or human maps tests to the **current feature spec** and reports
  `pass`, `partial`, `fail`, or `not run`. A later feature needs its own
  plan and mapping even if the same suites are reused.
- The CI job reports failure when required checks fail. It does not by itself
  prevent a merge; branch protection or an equivalent policy is a separate
  configuration and approval.

## Separate future step: automatic Tester-agent handoff

Investigate the actual selected host's supported agent-invocation mechanism,
permissions, and tool access. Demonstrate that it invokes the intended
Tester after the Developer, receives the approved spec and test plan, runs
or observes the checks, and returns a report tied to the same revision.
Capture invocation and results, including failure and unavailable-agent
cases. Do not equate a VS Code hook, CI job, or prompt file with a verified
agent invocation. If the host cannot provide this behavior, report the gap
instead of simulating success.

## Scope and approval

- This automation proposal does not itself add application features. The
  separately [approved C1 scope](../features/feature-c1-guarded-reservations.md)
  adds a local reservation critic, inert notes and staged batch reservations.
- The staged batch test verifies no partial publication, not rollback after a
  published partial write. Whether this adaptation meets the assignment must
  be confirmed with the instructor. See the [validation report](./validation-report.md).
- Review the entry point, CI triggers, dependency installation, permissions,
  artifact handling, and host compatibility before committing or pushing.
  The workflow is not remotely active until these changes are committed and
  pushed.
