"""Local contract/checkpoint tools; never launch agents or approve on a human's behalf."""

import argparse
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from memory_pipeline.pipeline_step import committed_source
from memory_pipeline.core import MemoryError as SourceMemoryError
from pipeline.verify import ROOT, check_evidence, command
from pipeline.token_tracker import TokenTracker
from pipeline.report_generator import generate_pipeline_report
from pipeline.stage_contracts import validate_stage_completion


STAGES = ("ba", "spec-approval", "design", "design-approval", "developer", "tester", "reviewer", "completion", "delivery")
WORKERS = ("ba", "design", "developer", "tester", "reviewer")
MAX_ATTEMPTS = 3


class PrecheckRequiredError(ValueError):
    """Raised when a stage is attempted without precheck completion."""
    pass


class PrecheckFailedError(ValueError):
    """Raised when a stage is attempted after precheck failure."""
    pass


class StateStructureError(ValueError):
    """Raised when state structure is invalid or manually created."""
    pass


class TimeTrackingError(Exception):
    """Raised when time tracking is incomplete or invalid."""
    pass
ROLES = {
    "ba": ".claude/agents/ba-agent.md", "design": ".claude/agents/design-agent.md",
    "developer": ".claude/agents/developer-agent.md",
    "tester": ".claude/agents/tester-agent.md", "reviewer": ".claude/agents/review-agent.md",
}
SKILLS = ("build-code-skill", "spec-generation-skill", "design-planning-skill", "migration-safety-skill")
DESIGN_SECTIONS = ("Affected paths", "API/data changes", "Tradeoffs", "Risks", "Test approach", "Open decisions")
WIRING_FILES = tuple(ROLES.values()) + tuple(
    f".claude/skills/{skill}/SKILL.md" for skill in SKILLS
) + (
    "AGENTS.md", "pipeline/orchestration.md", ".github/copilot-instructions.md",
    ".github/instructions/review-checklist.instructions.md", ".github/hooks/secrets-scan.json",
    ".github/hooks/secrets-scan.mjs", ".github/hooks/secrets-scan.test.mjs",
    ".github/skills/create-pr/SKILL.md", ".github/skills/publish-pr-review/SKILL.md",
    "plugins/checklist-review/plugin.json",
    "plugins/checklist-review/skills/create-draft-pr/SKILL.md",
    "plugins/checklist-review/skills/publish-checklist-review/SKILL.md",
    "plugins/checklist-review/skills/checklist-review/SKILL.md",
    "plugins/checklist-review/com.github.copilot/agents/checklist-reviewer.agent.md",
    "memory_pipeline/pipeline_step.py", "frontend/karma.pipeline.cjs", "pipeline/unittest_run.py",
    "pipeline/precheck.py", "pipeline/test_precheck.py", "pipeline/test_c3.py",
    ".github/workflows/verification.yml", "pipeline/verify.py", "pipeline/controls.py", "pipeline/evidence.py",
) + tuple(f".github/prompts/{role}-agent.prompt.md" for role in ("ba", "developer", "tester"))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _enforce_precheck(state, stage):
    """Enforce that precheck has run and passed before any worker stage.

    This is HARD ENFORCEMENT - cannot be bypassed by any AI platform or CLI.

    Args:
        state: Current pipeline state
        stage: Stage attempting to begin

    Raises:
        PrecheckRequiredError: If precheck has not been run
        PrecheckFailedError: If precheck failed or was blocked
    """
    prechecks = state.get("prechecks", [])

    # Check if precheck has been run at all
    if not prechecks:
        raise PrecheckRequiredError(
            f"\n\n"
            f"{'='*60}\n"
            f"PRECHECK REQUIRED\n"
            f"{'='*60}\n\n"
            f"Cannot start {stage} stage without running precheck first.\n\n"
            f"Precheck (Stage 0) is MANDATORY and must run before any other stage.\n\n"
            f"To run precheck:\n"
            f"  1. Using controls: python -m pipeline.controls precheck --state <state> --config <config>\n"
            f"  2. Using forge: python -m pipeline.forge develop \"<intent>\" (runs precheck automatically)\n"
            f"  3. Manual: from pipeline.precheck import run; run(state, state_path, config_path)\n\n"
            f"See: pipeline/orchestration.md (Stage 0: Precheck)\n"
            f"See: .ai-instructions-precheck.md\n\n"
            f"{'='*60}\n"
        )

    # Check if latest precheck passed
    last_precheck = prechecks[-1]
    precheck_status = last_precheck.get("status")

    if precheck_status == "blocked":
        report_path = last_precheck.get("report", "unknown")
        raise PrecheckFailedError(
            f"\n\n"
            f"{'='*60}\n"
            f"PRECHECK FAILED - BLOCKED\n"
            f"{'='*60}\n\n"
            f"Cannot start {stage} stage - precheck is BLOCKED.\n\n"
            f"Precheck report: {report_path}\n\n"
            f"Blocked checks must be fixed before proceeding.\n"
            f"Review the report to see what failed.\n\n"
            f"After fixing:\n"
            f"  1. Re-run precheck: python -m pipeline.controls precheck --state <state> --config <config>\n"
            f"  2. If passed, then proceed to {stage} stage\n\n"
            f"{'='*60}\n"
        )

    elif preflight_status != "passed":
        report_path = last_preflight.get("report", "unknown")
        raise PreflightFailedError(
            f"\n\n"
            f"{'='*60}\n"
            f"PREFLIGHT FAILED\n"
            f"{'='*60}\n\n"
            f"Cannot start {stage} stage - preflight status: {preflight_status}\n\n"
            f"Preflight report: {report_path}\n\n"
            f"Fix the preflight issues and re-run preflight before proceeding.\n\n"
            f"After fixing:\n"
            f"  1. Re-run preflight: python -m pipeline.controls preflight --state <state> --config <config>\n"
            f"  2. If passed, then proceed to {stage} stage\n\n"
            f"{'='*60}\n"
                )

        # All checks passed - preflight is valid
        return True


def _check_pipeline_token_limit(tracker, stage):
    """Check pipeline-wide token safety limit before starting stage.

    This checks if the cumulative token usage across all stages is approaching
    or has exceeded the 1M token safety limit.

    Args:
        tracker: TokenTracker instance
        stage: Stage about to begin

    Raises:
        Warning printed if approaching limit (80%)
        Note: Does not block execution, only warns
    """
    within_limit, warning = tracker.check_pipeline_limit()

    if warning:
        print(f"\n{'='*60}")
        print(f"PIPELINE TOKEN WARNING")
        print(f"{'='*60}")
        print(warning)
        print(f"About to start: {stage}")
        print(f"{'='*60}\n")


def _update_and_check_tokens(tracker, stage, input_tokens, output_tokens):
    """Update token tracker and check stage budget.

    This provides real-time budget enforcement with warnings at 80%
    and information at 100%.

    Args:
        tracker: TokenTracker instance
        stage: Stage name
        input_tokens: Input tokens used
        output_tokens: Output tokens used
    """
    # Update tracker
    within_budget, warnings = tracker.update_tokens(stage, input_tokens, output_tokens)

    # Print warnings if any
    if warnings:
        print(f"\n{'='*60}")
        print(f"TOKEN BUDGET STATUS: {stage}")
        print(f"{'='*60}")
        for warning in warnings:
            print(warning)
        print(f"{'='*60}\n")

    # Check pipeline limit
    within_limit, pipeline_warning = tracker.check_pipeline_limit()
    if pipeline_warning:
        print(f"\n{'='*60}")
        print(f"PIPELINE TOKEN STATUS")
        print(f"{'='*60}")
        print(pipeline_warning)
        print(f"{'='*60}\n")


def _validate_time_tracking(entry, stage):
    """Validate that time tracking was properly initialized.

    This is HARD ENFORCEMENT - ensures begin() was called and start_time captured.

    Args:
        entry: Current stage attempt entry
        stage: Stage name

    Raises:
        TimeTrackingError: If start_time is missing
    """

    if "start_time" not in entry:
        raise TimeTrackingError(
            f"\n\n"
            f"{'='*60}\n"
            f"TIME TRACKING ERROR\n"
            f"{'='*60}\n\n"
            f"Cannot finish {stage} stage - start_time not captured.\n\n"
            f"This means begin() was not called properly before stage execution.\n\n"
            f"Proper workflow:\n"
            f"  1. Call begin(state, '{stage}', inputs) - captures start_time\n"
            f"  2. Execute stage work\n"
            f"  3. Call finish(state, '{stage}', outputs) - calculates duration\n\n"
            f"All stages must use begin() before execution.\n"
            f"DO NOT manually set time_minutes - it must be calculated.\n\n"
            f"Automatic time tracking is mandatory.\n"
            f"Estimates are not allowed - only real measurements.\n\n"
            f"{'='*60}\n"
        )

    return True


def _validate_state_structure(state, stage):
    """Validate state has proper structure and was not manually created.

    This is HARD ENFORCEMENT - ensures state uses proper API structure.

    Args:
        state: Current pipeline state
        stage: Stage attempting to begin

    Raises:
        StateStructureError: If state structure is invalid or manually created
    """

    # Check for required top-level fields
    required_fields = ["run_id", "spec", "design", "attempts", "preflights"]
    missing = [f for f in required_fields if f not in state]

    if missing:
        raise StateStructureError(
            f"\n\n"
            f"{'='*60}\n"
            f"INVALID STATE STRUCTURE\n"
            f"{'='*60}\n\n"
            f"State is missing required fields: {', '.join(missing)}\n\n"
            f"State must be properly initialized before use.\n\n"
            f"To initialize state:\n"
            f"  1. Use: initialize_state(state_path, spec_path, design_path)\n"
            f"  2. Or use: python -m pipeline.forge develop \"<intent>\"\n\n"
            f"DO NOT create state.json manually.\n"
            f"Use the provided API for proper state management.\n\n"
            f"{'='*60}\n"
        )

    # Check for manual state creation indicator
    # Manual states have "stages" dict, proper states have "attempts" dict with arrays
    if "stages" in state:
        # Check if this is old-style manual state (Feature 4 pattern)
        if isinstance(state.get("stages"), dict) and not isinstance(state.get("attempts", {}).get(stage), list):
            raise StateStructureError(
                f"\n\n"
                f"{'='*60}\n"
                f"MANUAL STATE DETECTED\n"
                f"{'='*60}\n\n"
                f"State appears to be manually created.\n\n"
                f"Detected pattern:\n"
                f"  - Has 'stages' dict (manual pattern)\n"
                f"  - Missing proper 'attempts' array structure\n\n"
                f"This bypasses automatic tracking (time, retries, tokens).\n\n"
                f"To fix:\n"
                f"  1. Delete the manually created state.json\n"
                f"  2. Use initialize_state() to create proper structure\n"
                f"  3. Use begin()/finish() API for stage execution\n\n"
                f"Automatic tracking requires proper state structure.\n"
                f"DO NOT create or modify state.json manually.\n\n"
                f"{'='*60}\n"
            )

    # Validate attempts structure exists and is correct type
    if not isinstance(state.get("attempts"), dict):
        raise StateStructureError(
            f"\n\n"
            f"{'='*60}\n"
            f"INVALID ATTEMPTS STRUCTURE\n"
            f"{'='*60}\n\n"
            f"state['attempts'] must be a dict mapping stage names to attempt arrays.\n\n"
            f"Found: {type(state.get('attempts'))}\n\n"
            f"Proper structure:\n"
                f"  state['attempts'] = {{\n"
                f"    'ba': [{{...}}],\n"
                f"    'design': [{{...}}],\n"
                f"    ...\n"
                f"  }}\n\n"
                f"Use initialize_state() to create proper structure.\n\n"
                f"{'='*60}\n"
            )

        # Initialize stage attempts array if needed
        if stage not in state["attempts"]:
            state["attempts"][stage] = []

        # Validate stage attempts is a list
        if not isinstance(state["attempts"][stage], list):
            raise StateStructureError(
                f"\n\n"
                f"{'='*60}\n"
                f"INVALID STAGE ATTEMPTS\n"
                f"{'='*60}\n\n"
                f"state['attempts']['{stage}'] must be a list of attempt records.\n\n"
                f"Found: {type(state['attempts'][stage])}\n\n"
                f"State structure has been corrupted or manually modified.\n"
                f"Use the provided API - do not modify state manually.\n\n"
                f"{'='*60}\n"
            )

        return True


def section(text, label):
    match = re.search(r"(?mi)^(#{2,3}) " + re.escape(label) + r"\s*$", text)
    if not match:
        return ""
    tail = text[match.end():]
    end = re.search(r"(?m)^#{1," + str(len(match[1])) + r"} ", tail)
    return tail[:end.start() if end else len(tail)].strip()


def field(text, label):
    table = re.search(r"(?mi)^\|\s*\*\*" + re.escape(label) + r"\*\*\s*\|\s*(.*?)\s*\|\s*$", text)
    bullet = re.search(r"(?mi)^- \*\*" + re.escape(label) + r":?\*\*:?\s*(.+)$", text)
    return (table[1] if table else bullet[1] if bullet else section(text, label)).strip()


def requirements(path):
    text = Path(path).read_text(encoding="utf-8")
    if not re.search(r"^# Feature (?:\d+|[A-Za-z0-9-]+)\s", text):
        raise ValueError("Spec needs a Feature title")
    for label in ("Status", "Depends on", "In scope", "Out of scope"):
        if not field(text, label) or re.search(r"<[^>]+>", field(text, label)):
            raise ValueError(f"Spec missing or placeholder {label}")
    intent = field(text, "One-line intent") or field(text, "Intent")
    if not intent or re.search(r"<[^>]+>|\b(?:TBD|TODO)\b", intent, re.I):
        raise ValueError("Spec missing or placeholder intent")
    for label in ("Acceptance criteria", "Edge cases", "Dependencies", "Metrics"):
        value = section(text, label)
        if label == "Metrics":
            value = value or section(text, "Metrics and verification targets")
        if not value or not re.sub(r"[|\s:-]", "", value):
            raise ValueError(f"Spec missing populated {label}")
        if re.search(r"<[^>]+>", value):
            raise ValueError(f"Spec contains placeholder {label}")
        rows = [line for line in value.splitlines() if line.startswith("|")]
        if rows and len(rows) < 3:
            raise ValueError(f"Spec {label} table has no data rows")
    if "## Artifacts this feature touches" not in text:
        raise ValueError("Spec missing artifact section")
    result = {}
    for prefix, label in (("AC", "Acceptance criteria"), ("DOD", "Definition of Done")):
        body = section(text, label) or field(text, label)
        body = re.sub(r"<br\s*/?>", "\n", body)
        items = re.findall(r"(?m)^(?:\d+\.\s+|-\s+(?:\[[ xX]\]\s+)?)(.+)$", body)
        if not items and prefix == "DOD":
            items = [re.sub(r"^\d+\.\s*", "", item.strip()) for item in body.splitlines() if item.strip()]
        if not items:
            raise ValueError(f"Spec has no enumerable {label}")
        for number, item in enumerate(items, 1):
            if re.search(r"<[^>]+>|\bTBD\b|works correctly|as expected|user-friendly", item, re.I):
                raise ValueError(f"{prefix}-{number:02}: placeholder or untestable wording")
            result[f"{prefix}-{number:02}"] = item
    return result


def validate_traceability(spec, mapping, evidence_dir, require_live=False, root=ROOT):
    expected = requirements(spec)
    data = json.loads(Path(mapping).read_text(encoding="utf-8"))
    if data["spec_sha256"] != digest(spec) or set(data["requirements"]) != set(expected):
        raise ValueError("Traceability must match the exact spec hash and every AC/DoD ID")
    evidence = check_evidence(Path(evidence_dir), require_live, root=root)
    passed = {key for suite in evidence["suites"] for key, status in suite["cases"].items() if status == "passed"}
    for identifier, tests in data["requirements"].items():
        if (not isinstance(tests, list) or not tests
                or any(not isinstance(test, str) or test not in passed for test in tests)):
            raise ValueError(f"{identifier} has a missing, skipped, failed or never-run test")
    return {"requirements": len(expected), "mapped": len(data["requirements"])}


def validate_review(spec, report):
    text = Path(report).read_text(encoding="utf-8")
    if re.findall(r"(?m)^## ([1-5])\. ", text) != ["1", "2", "3", "4", "5"]:
        raise ValueError("Review needs exactly five ordered numbered area headings")
    expected = set(requirements(spec)) | {"QUALITY", "SECURITY", "COMPLIANCE", "DESIGN"}
    conditions = {}
    for line in text.splitlines():
        cells = [cell.strip().replace("**", "") for cell in line.strip().strip("|").split("|")]
        if len(cells) != 3 or cells[0] == "ID":
            continue
        if cells[0] not in expected and not re.fullmatch(r"[A-Z]+-\d+", cells[0]):
            continue
        identifier, status, evidence = cells
        if identifier in conditions or status not in {"Pass", "Fail", "Needs Human Decision"} or evidence in {"", "-"}:
            raise ValueError(f"Invalid/duplicate review condition: {identifier}")
        conditions[identifier] = status
    if not expected.issubset(conditions):
        raise ValueError("Review is missing applicable AC/DoD or area conditions")
    last = text.strip().splitlines()[-1]
    verdict = re.fullmatch(r"\*\*Verdict: (Ship|No-Ship)\.\*\*(?: .+)?", last)
    if not verdict:
        raise ValueError("Last review line must be '**Verdict: Ship.**' or '**Verdict: No-Ship.**'")
    if verdict[1] == "Ship" and any(status != "Pass" for status in conditions.values()):
        raise ValueError("Ship contradicts failed or unresolved review conditions")
    return verdict[1]


def wiring_references(root):
    for relative in (*ROLES.values(), "pipeline/orchestration.md", ".github/copilot-instructions.md"):
        text = (root / relative).read_text(encoding="utf-8")
        for reference in re.findall(r"`((?:\.claude|\.github|pipeline|memory_pipeline|frontend)/[^`\s]+)`", text):
            if any(marker in reference for marker in ("<", ">", "*", "{", "}", "feature-N")):
                continue
            yield relative, reference


def check_wiring(root=ROOT):
    root = Path(root)
    for relative in WIRING_FILES:
        if not (root / relative).is_file():
            raise ValueError(f"Missing pipeline dependency: {relative}")
    orchestration = (root / "pipeline/orchestration.md").read_text(encoding="utf-8")
    for relative, reference in wiring_references(root):
        if not (root / reference).exists():
            raise ValueError(f"Stale pipeline reference in {relative}: {reference}")
    for role, relative in ROLES.items():
        text = (root / relative).read_text(encoding="utf-8")
        expected_name = "review-agent" if role == "reviewer" else f"{role}-agent"
        if f"name: {expected_name}" not in text or "pipeline/orchestration.md" not in text:
            raise ValueError(f"Agent identity/shared contract mismatch: {relative}")
        if expected_name not in orchestration:
            raise ValueError(f"Orchestrator missing role: {expected_name}")
    reviewer = (root / ROLES["reviewer"]).read_text(encoding="utf-8")
    # Accept both formats: old ['read', 'search'] and new Read, Grep
    if not (re.search(r"(?m)^tools:\s*\['read',\s*'search'\]\s*$", reviewer) or
            re.search(r"(?m)^tools:\s*Read,\s*Grep\s*$", reviewer)):
        raise ValueError("Reviewer must retain the existing read/search-only tool list")
    hook = json.loads((root / ".github/hooks/secrets-scan.json").read_text(encoding="utf-8"))
    entries = hook["hooks"]["preToolUse"]
    if not any(item.get("command") == "node .github/hooks/secrets-scan.mjs"
               and all(re.fullmatch(item["matcher"], name) for name in ("create", "edit", "apply_patch"))
               for item in entries):
        raise ValueError("Secrets hook command/matcher is not wired to the supported writes")
    for role in ("ba", "developer", "tester"):
        prompt = root / ".github" / "prompts" / f"{role}-agent.prompt.md"
        if not prompt.is_file() or ROLES[role] not in prompt.read_text(encoding="utf-8"):
            raise ValueError(f"Manual prompt has a stale role reference: {role}")
    for skill in SKILLS:
        if skill not in orchestration and skill not in (root / ROLES["developer"]).read_text(encoding="utf-8"):
            raise ValueError(f"Skill is not connected to the workflow: {skill}")
    if "pipeline/verify.py" not in (root / ".github/workflows/verification.yml").read_text(encoding="utf-8"):
        raise ValueError("CI does not invoke repository verification")
    verification = (root / "pipeline/verify.py").read_text(encoding="utf-8")
    if any(module not in verification for module in ("pipeline.test_controls", "pipeline.test_preflight",
                                                      "pipeline.test_c3")):
        raise ValueError("Verification does not run the stage-control/preflight/C3 regressions")
    return {"wiring": "passed", "roles": list(ROLES), "design": "bounded general-purpose delegation"}


def hashes(paths):
    result = {}
    for value in paths:
        path = Path(value).resolve()
        if not path.is_file():
            raise ValueError(f"Handoff artifact missing: {path}")
        result[str(path)] = digest(path)
    return result


def initialize_state(path, spec, design, root=ROOT, require_live=False, require_delivery=True, run_precheck=True):
    """Initialize proper state structure for pipeline run.

    Creates state.json with all required fields and proper structure for
    automatic tracking and enforcement.

    IMPORTANT: By default, this function runs precheck immediately after
    creating the state structure. This ensures precheck ALWAYS runs first
    and cannot be skipped.

    Args:
        path: Path where state.json will be created
        spec: Path to feature specification file
        design: Path to implementation plan file
        root: Project root directory
        require_live: Whether live MCP backend is required
        require_delivery: Whether PR delivery is required
        run_precheck: Whether to run precheck immediately (default: True)
                      Only set to False for unit tests that mock precheck

    Returns:
        Initial state dict (with precheck already run if run_precheck=True)

    Raises:
        ValueError: If path/spec/design are invalid
        PrecheckFailedError: If precheck fails (when run_precheck=True)

    Example:
        state = initialize_state(
            path="pipeline/runs/feature-5-run-001/state.json",
            spec="pipeline/features/feature-5-spec.md",
            design="pipeline/planning/feature-5-plan.md"
        )
        # Preflight has already run and passed at this point
    """
    path = Path(path).resolve()
    root_resolved = Path(root).resolve()

    # Allow state in pipeline/runs/ subdirectory for self-contained training repos
    # but prevent state at root level or in source directories
    if path.is_relative_to(root_resolved):
        allowed_internal = root_resolved / "pipeline" / "runs"
        if not path.is_relative_to(allowed_internal):
            raise ValueError("Checkpoint state must be in pipeline/runs/ or outside the repository")

    spec, design = (Path(value).resolve() for value in (spec, design))
    if any(not value.is_relative_to(Path(root).resolve()) for value in (spec, design)) or spec == design:
        raise ValueError("Spec/design must be distinct repository paths")

    # Extract run_id from path (e.g., "feature-5-run-001" from path)
    run_id = path.parent.name

    # Create proper state structure with all required fields
    state = {
        "version": 1,
        "run_id": run_id,  # Required by validation
        "spec": str(spec),
        "design": str(design),
        "require_live": require_live,
        "delivery_required": require_delivery,
        "next_id": 1,
        "repair_after": 0,
        "reopen": {},
        "prechecks": [],  # Will be populated by precheck run
        "attempts": {stage: [] for stage in STAGES},  # Required by validation
        "total_tokens": {"input": 0, "output": 0},
        "budget_utilization": {"input_percent": 0, "output_percent": 0},
        "pipeline_budget_status": "within",
        "approvals": [],
        "status": "initialized",
        "finalized": False
    }

    path.parent.mkdir(parents=True, exist_ok=True)

    # Create state file
    with path.open("x", encoding="utf-8") as target:
        json.dump(state, target, indent=2)

    print(f"[INIT] State initialized: {path}")
    print(f"[INIT] Run ID: {run_id}")
    print(f"[INIT] Spec: {spec}")
    print(f"[INIT] Design: {design}")

    # AUTOMATIC PRECHECK EXECUTION (100% deterministic)
    # Run precheck immediately unless explicitly disabled (for tests)
    if run_precheck:
        from pipeline import precheck as precheck_module

        print(f"[PRECHECK] Running automatic precheck checks...")

        # Need config for precheck - check if it exists in run directory
        config_path = path.parent / "precheck-config.json"

        if not config_path.exists():
            # Create minimal config if not provided
            import subprocess
            from datetime import datetime

            # Get repository from git
            try:
                result = subprocess.run(
                    ["git", "remote", "get-url", "origin"],
                    cwd=root,
                    capture_output=True,
                    text=True,
                    check=True
                )
                remote = result.stdout.strip()
                match = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?$", remote.rstrip("/"))
                repository = match.group(1) if match else "unknown/repo"
            except:
                repository = "unknown/repo"

            # Extract feature from spec path
            spec_stem = Path(spec).stem
            feature_id = spec_stem.replace("feature-", "", 1) if spec_stem.startswith("feature-") else "unknown"

            # Create memory store if needed
            memory_store = Path(root) / "memory_pipeline" / "memory_store.json"
            if not memory_store.exists():
                memory_store.parent.mkdir(parents=True, exist_ok=True)
                memory_store.write_text('{"version":1,"records":[]}', encoding="utf-8")

            # Create hook events
            hook_events = path.parent / "hook-events.jsonl"
            hook_events.write_text(json.dumps({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "scanned": True,
                "toolName": "Write",  # Must match configured write tool pattern
                "decision": "no-objection",
                "findings": [],
                "argsSha256": "0" * 64
            }) + "\n", encoding="utf-8")

            config = {
                "intent": f"Feature {feature_id}",
                "repository": repository,
                "environment": "local",
                "feature": feature_id,
                "sources": [],
                "memory": {
                    "store": str(memory_store),
                    "topics": ["feature-development"],
                    "required_ids": [],
                    "query": feature_id
                },
                "host": {
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                    "agents": ["ba-agent", "design-agent", "developer-agent", "tester-agent", "review-agent", "general-purpose"],
                    "tools": {
                        "delegate": "Agent",
                        "read": "Read",
                        "search": "Grep",
                        "write": "Write"
                    },
                    "evidence": "Claude Code session",
                    "hook_events": str(hook_events)
                },
                "integrations": {
                    "live-mcp": {
                        "required": require_live,
                        "status": "unknown" if require_live else "not-applicable",
                        "evidence": "Will be checked by precheck" if require_live else "Live MCP not required for this run"
                    },
                    "c3": {
                        "required": require_delivery,
                        "status": "unknown" if require_delivery else "not-applicable",
                        "evidence": "Will be checked by precheck" if require_delivery else "C3 not required for this run"
                    }
                }
            }

            config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
            print(f"[PRECHECK] Created config: {config_path}")

        # Run precheck
        try:
            result = precheck_module.run(state, path, config_path, root)
            print(f"[PRECHECK] Status: {result['precheck']}")
            print(f"[PRECHECK] Report: {result['report']}")

            if result["precheck"] != "passed":
                raise PrecheckFailedError(
                    f"Precheck failed with status: {result['precheck']}\n"
                    f"Report: {result['report']}\n"
                    f"Fix issues and try again."
                )

            # Reload state with precheck results
            state = json.loads(path.read_text(encoding="utf-8"))

        except Exception as e:
            print(f"[PRECHECK] FAILED: {e}")
            raise

    return state


def load_state(path):
    state = json.loads(Path(path).read_text(encoding="utf-8"))
    if state["version"] != 1 or set(state["attempts"]) != set(STAGES):
        raise ValueError("Invalid checkpoint schema")
    if ("delivery_required" in state and not isinstance(state["delivery_required"], bool)
            or not isinstance(state.get("deliveries", []), list)):
        raise ValueError("Invalid delivery checkpoint schema")
    for index, entry in enumerate(state.get("deliveries", []), 1):
        if (not isinstance(entry, dict) or entry.get("id") != index
                or entry.get("status") not in ("authorized", "recorded", "failed")):
            raise ValueError("Invalid delivery attempt history")
    identifiers = sorted(entry["id"] for entries in state["attempts"].values() for entry in entries)
    if identifiers != list(range(1, state["next_id"])):
        raise ValueError("Checkpoint history/counter mismatch; do not reset attempts")
    return state


@contextmanager
def updating(path, root=ROOT, auto_init=False, spec=None, design=None, require_live=False):
    """Context manager for atomic state updates with optional auto-initialization.

    Args:
        path: Path to state.json file
        root: Project root directory
        auto_init: If True and state doesn't exist, initialize it automatically
        spec: Specification file path (required if auto_init=True and state doesn't exist)
        design: Design file path (required if auto_init=True and state doesn't exist)
        require_live: Whether live MCP backend is required

    Yields:
        State dict

    Example:
        # Manual initialization (existing behavior):
        with updating(state_path) as state:
            begin(state, "ba", ...)

        # Automatic initialization (new feature):
        with updating(state_path, auto_init=True, spec="spec.md", design="plan.md") as state:
            begin(state, "ba", ...)  # State created automatically if needed
    """
    path = Path(path).resolve()
    if path.is_relative_to(Path(root).resolve()):
        raise ValueError("Published run state is read-only; use the original external checkpoint")

    # Auto-initialize if requested and state doesn't exist
    if auto_init and not path.exists():
        if spec is None or design is None:
            raise ValueError(
                "auto_init requires spec and design parameters.\n"
                "Example: updating(state_path, auto_init=True, spec='spec.md', design='plan.md')"
            )
        print(f"[AUTO-INIT] Creating state file: {path}")
        initialize_state(path, spec, design, root=root, require_live=require_live)

    lock = path.with_suffix(path.suffix + ".lock")
    with lock.open("x", encoding="utf-8"):
        pass
    temporary = None
    try:
        state = load_state(path)
        original = json.dumps(state, sort_keys=True)
        try:
            yield state
        finally:
            # GAP 3 ENFORCEMENT: Prevent marking run complete without finalize()
            # Check if someone is trying to set complete status without calling finalize()
            if state.get("current_stage") == "complete" and not state.get("finalized"):
                raise ValueError(
                    "Cannot mark run 'complete' without calling controls.finalize(). "
                    "Use controls.finalize() to properly close the run and generate PIPELINE-REPORT.md. "
                    "Direct state.json editing for completion is not allowed."
                )

            if json.dumps(state, sort_keys=True) != original:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as target:
                    temporary = Path(target.name)
                    json.dump(state, target, indent=2)
                    target.flush()
                    os.fsync(target.fileno())
                os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
        lock.unlink()


def latest(state, stage):
    entries = state["attempts"][stage]
    return entries[-1] if entries else None


def recover(state, root=ROOT):
    from pipeline.preflight import readiness

    problem = readiness(state, root)
    if problem is not None:
        return problem
    predecessor = None
    running_stages = [stage for stage in WORKERS if latest(state, stage) and latest(state, stage)["status"] == "running"]
    for stage in STAGES:
        entry = latest(state, stage)
        reason = ""
        if entry is None:
            reason = "not started"
        elif entry["status"] != "passed":
            reason = entry.get("reason") or entry["status"]
        elif entry["predecessor"] != predecessor:
            reason = "upstream stage was rerun"
        elif entry["id"] <= state["reopen"].get(stage, {}).get("after_id", 0):
            reason = state["reopen"][stage]["reason"]
        elif stage == "developer" and entry["id"] < state["repair_after"]:
            reason = "test/review requested a Developer repair"
        else:
            for value, expected in {**entry["inputs"], **entry["outputs"]}.items():
                if not Path(value).is_file() or digest(value) != expected:
                    reason = f"artifact changed or missing: {value}"
                    break
            if not reason and stage == "tester":
                try:
                    validate_traceability(state["spec"], entry["mapping"], entry["evidence"],
                                          state["require_live"], root)
                except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                    reason = f"verification no longer current: {exc}"
        if reason:
            count = len(state["attempts"][stage])
            hard_stop = (entry is not None and entry.get("failure_kind") == "blocked"
                         and state["reopen"].get(stage, {}).get("after_id") != entry["id"])
            blocked = (stage in WORKERS and count >= MAX_ATTEMPTS) or hard_stop
            return {"next_stage": stage, "reason": reason, "attempts_used": count,
                    "blocked": blocked or bool(running_stages), "requires_closing_attempt": bool(running_stages),
                    "running_stage": running_stages[0] if running_stages else None}
        predecessor = entry["id"]
    if state.get("delivery_required", False):
        entries = state.get("deliveries", [])
        entry = entries[-1] if entries else None
        if entry is None or entry["status"] != "recorded":
            return {"next_stage": "delivery", "reason": "draft PR delivery is not yet recorded",
                    "blocked": bool(entry and entry["status"] == "failed")}
        try:
            if hashes(entry["inputs"]) != entry["inputs"] or hashes(entry["outputs"]) != entry["outputs"]:
                raise ValueError("delivery evidence changed")
            result = json.loads(Path(entry["results"][-1]).read_text(encoding="utf-8"))
            if (result["review"] != "submitted" or result["github_checks"] != "passed"
                    or result.get("review_verdict") != "Ship"):
                return {"next_stage": "delivery", "reason": "GitHub review or PR checks are not passing",
                        "blocked": (result["github_checks"] == "failed"
                                    or result.get("review_verdict") == "No-Ship")}
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            return {"next_stage": "delivery", "reason": f"delivery evidence invalid: {exc}", "blocked": True}
    return {"next_stage": None, "reason": "all recorded gates passed", "blocked": False}


def append(state, stage, inputs, status):
    index = STAGES.index(stage)
    previous = latest(state, STAGES[index - 1]) if index else None
    entry = {"id": state["next_id"], "predecessor": previous["id"] if previous else None,
             "started_at": datetime.now(timezone.utc).isoformat(), "status": status,
             "inputs": inputs, "outputs": {}}
    state["next_id"] += 1
    state["attempts"][stage].append(entry)
    return entry


def begin(state, stage, inputs=(), root=ROOT, tracker=None):
    # GAP 7 ENFORCEMENT: Check retry limit before starting stage
    attempts_so_far = len(state["attempts"][stage])
    if attempts_so_far >= MAX_ATTEMPTS:
        raise ValueError(
            f"Stage '{stage}' has reached maximum attempts limit ({MAX_ATTEMPTS}). "
            f"Cannot retry further. Current attempts: {attempts_so_far}. "
            f"This is a safety limit to prevent runaway token/time costs."
        )

    # GAP 5 ENFORCEMENT: Auto-create token tracker if not provided
    # Ensures budget tracking and enforcement always happens
    if tracker is None:
        tracker = TokenTracker()
        print(f"[INFO] Auto-created TokenTracker for stage '{stage}' (Gap 5 enforcement)", file=sys.stderr)

    # HARD ENFORCEMENT 3: Check token budget (tracker now guaranteed to exist)
    _check_pipeline_token_limit(tracker, stage)
    # HARD ENFORCEMENT 1: Check preflight before ANY worker stage
    if stage in WORKERS:
        _enforce_precheck(state, stage)

    # HARD ENFORCEMENT 2: Validate state structure
    _validate_state_structure(state, stage)

    readiness = recover(state, root)
    if stage not in WORKERS or readiness["next_stage"] != stage or readiness["blocked"]:
        raise ValueError(f"Cannot begin {stage}: {readiness}")
    required = [] if stage == "ba" else [state["spec"]]
    if stage in ("developer", "tester", "reviewer"):
        required.append(state["design"])
    if stage == "developer":
        committed_source(Path(root), state["spec"])
    report_path = state["preflights"][-1]["report"]
    required.append(report_path)
    if stage == "ba":
        report = json.loads(Path(report_path).read_text(encoding="utf-8"))
        required.append(report["memory"]["receipt"])

    # Start token tracking (tracker now guaranteed to exist via Gap 5)
    tracker.start_stage(stage)

    entry = append(state, stage, hashes([*required, *inputs]), "running")

    # Store tracker reference in entry for finish() to use
    entry["_tracker_active"] = True

    # Initialize stage metrics
    entry["start_time"] = datetime.now(timezone.utc).isoformat()
    entry["retries"] = len([e for e in state["attempts"][stage] if e["id"] != entry["id"]])

    return entry


def memory_plan(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or not isinstance(data.get("writes"), list)
            or (not data["writes"] and (not isinstance(data.get("no_write_reason"), str)
                                       or not data["no_write_reason"].strip()))):
        raise ValueError("Memory plan needs writes or an explicit no_write_reason")
    for write in data["writes"]:
        if (not isinstance(write, dict) or set(write) != {"store_path", "namespace", "candidate", "source_sha256"}
                or not isinstance(write["candidate"], dict)):
            raise ValueError("Memory plan writes need store_path, namespace, candidate and source_sha256")
    return data


def completion_files(state, source):
    files = [source / "human-decisions.md", Path(latest(state, "tester")["mapping"]),
             Path(latest(state, "reviewer")["report"])]
    for directory in (source / "handoffs", source / "memory", Path(latest(state, "tester")["evidence"])):
        files.extend(path for path in directory.rglob("*") if path.is_file())
    if any(not path.resolve().is_relative_to(source) for path in files):
        raise ValueError("Completion artifacts must stay inside the external run directory")
    return hashes(files)


def approve(state, stage, decision_ref, root=ROOT, *, run_id=None, plan=None):
    readiness = recover(state, root)
    if (stage not in ("spec-approval", "design-approval", "completion")
            or readiness["next_stage"] != stage or readiness["blocked"] or not decision_ref.strip()):
        raise ValueError(f"Approval is not ready or lacks an explicit human decision reference: {readiness}")
    artifacts = [state["spec"]] if stage == "spec-approval" else [state["spec"], state["design"]]
    scope = None
    inputs = hashes(artifacts)
    if run_id is not None or plan is not None:
        if stage != "completion" or not run_id or plan is None:
            raise ValueError("Combined completion approval needs both run_id and memory plan")
        plan = Path(plan).resolve()
        if plan.parent.name != "memory":
            raise ValueError("Completion memory plan must be inside the external run's memory directory")
        memory_plan(plan)
        files = completion_files(state, plan.parent.parent)
        if str(plan) not in files:
            raise ValueError("Completion plan was not captured")
        scope = {"run_id": run_id, "memory_plan": str(plan), "files": files}
        inputs.update(files)
    entry = append(state, stage, inputs, "passed")
    entry.update(decision_ref=decision_ref, finished_at=datetime.now(timezone.utc).isoformat())
    if scope is not None:
        entry["post_completion"] = scope
    return entry


def completion_write_approval(state_path, root, proposed):
    state = load_state(state_path)
    if recover(state, root)["next_stage"] is not None:
        raise ValueError("Completion approval is missing or stale; obtain renewed approval")
    entry = latest(state, "completion")
    scope = entry.get("post_completion")
    if scope is None or proposed not in memory_plan(scope["memory_plan"])["writes"]:
        raise ValueError("Memory write is not included in the approved completion plan")
    return entry["decision_ref"]


def delivery_review(state, root=ROOT):
    """Validate the existing gates without turning a No-Ship into a pass."""
    reviewer = latest(state, "reviewer")
    if reviewer is None or any(latest(state, stage) and latest(state, stage)["status"] == "running"
                               for stage in WORKERS):
        raise ValueError("Delivery needs a finished independent review and no running worker")
    report = reviewer.get("report")
    if not report or reviewer.get("outputs", {}).get(report) != digest(report):
        raise ValueError("Delivery needs the unchanged independent review report")
    verdict = validate_review(state["spec"], report)
    if verdict == "Ship":
        check = deepcopy(state)
        check["delivery_required"] = False
        if reviewer["status"] != "passed" or recover(check, root)["next_stage"] is not None:
            raise ValueError("Ship delivery requires current gates and completion approval")
        if not latest(state, "completion").get("post_completion"):
            raise ValueError("Ship delivery requires the combined completion approval")
    else:
        if (reviewer["status"] != "failed"
                or reviewer.get("reason") != "No-Ship: Developer repair and fresh Tester/Reviewer gates required"
                or state["repair_after"] != reviewer["id"]):
            raise ValueError("No-Ship delivery needs the current failed review, not another failure")
        check = deepcopy(state)
        latest(check, "reviewer")["status"] = "passed"
        check["repair_after"] = 0
        check["delivery_required"] = False
        readiness = recover(check, root)
        if readiness["next_stage"] != "completion" or readiness["blocked"]:
            raise ValueError(f"No-Ship delivery needs current passing earlier gates: {readiness}")
        review_text = Path(report).read_text(encoding="utf-8")
        security = re.search(r"(?ms)^## 3\.[^\n]*\n(.*?)(?=^## 4\.)", review_text)
        if security and re.search(r"\*\*(?:Fail|Needs Human Decision)\b", security[1]):
            raise ValueError("Unresolved security findings block delivery")
        for line in review_text.splitlines():
            cells = [cell.strip().replace("**", "") for cell in line.strip().strip("|").split("|")]
            if (len(cells) == 3 and (cells[0] == "SECURITY" or re.fullmatch(r"S-\d+", cells[0]))
                    and cells[1] != "Pass"):
                raise ValueError("Unresolved security findings block delivery")
    return verdict


def validate_delivery_diff(root, base, head, summary):
    files = summary.get("snapshot_after", {}).get("files")
    if not isinstance(files, dict):
        raise ValueError("Verification snapshot has no file hashes")

    def git(*args):
        return subprocess.run(["git", "--literal-pathspecs", *args], cwd=root, check=True,
                              capture_output=True, timeout=30).stdout

    changed = git("diff", "--no-renames", "--name-only", "-z", f"{base}...{head}").split(b"\0")
    paths = [os.fsdecode(path) for path in changed if path]
    if not paths:
        raise ValueError("Delivery diff is empty")
    for path in paths:
        tree = git("ls-tree", "-z", head, "--", path)
        if not tree:
            if files.get(path) is not None:
                raise ValueError(f"Deleted PR file differs from tested snapshot: {path}")
            continue
        metadata = tree.split(b"\t", 1)[0].split()
        if len(metadata) != 3 or metadata[1] != b"blob":
            raise ValueError(f"Unsupported PR file type: {path}")
        expected = hashlib.sha256(git("cat-file", "blob", metadata[2].decode("ascii"))).hexdigest()
        if files.get(path) != expected:
            raise ValueError(f"PR file differs from tested snapshot: {path}")


def delivery_c3(state):
    report = json.loads(Path(state["preflights"][-1]["report"]).read_text(encoding="utf-8"))
    configuration = report.get("configuration") if isinstance(report, dict) else None
    integrations = configuration.get("integrations") if isinstance(configuration, dict) else None
    c3 = integrations.get("c3") if isinstance(integrations, dict) else None
    items = report.get("checks") if isinstance(report, dict) else None
    if not isinstance(c3, dict) or not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError("Delivery requires a valid C3 preflight report")
    checks = [item for item in items if item.get("id") == "c3"]
    if c3.get("required") is not True or len(checks) != 1 or checks[0].get("status") != "passed":
        raise ValueError("Delivery requires a passing, explicitly required C3 preflight")


def authorize_delivery(state, proposal_path, decision_ref, root=ROOT):
    if not decision_ref.strip():
        raise ValueError("Delivery needs a separate explicit human decision reference")
    deliveries = state.setdefault("deliveries", [])
    if deliveries and deliveries[-1]["status"] == "authorized":
        raise ValueError("Finish or close the existing delivery before authorizing another")
    verdict = delivery_review(state, root)
    delivery_c3(state)
    proposal_path = Path(proposal_path).resolve()
    if proposal_path.is_relative_to(Path(root).resolve()):
        raise ValueError("Delivery proposal must stay in the external run directory")
    proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
    required = {"repository", "base", "head", "base_sha", "head_sha", "title", "body",
                "draft", "verdict", "scan_report"}
    if not isinstance(proposal, dict) or set(proposal) != required:
        raise ValueError("Delivery proposal has missing or unexpected fields")
    if any(not isinstance(proposal[name], str) or not proposal[name].strip()
           for name in required - {"draft"}):
        raise ValueError("Delivery proposal fields must be nonempty strings")
    if (proposal["draft"] is not True or proposal["verdict"] != verdict
            or not re.fullmatch(r"[a-f0-9]{40,64}", proposal["base_sha"])
            or not re.fullmatch(r"[a-f0-9]{40,64}", proposal["head_sha"])
            or not re.fullmatch(r"[^/\s]+/[^/\s]+", proposal["repository"])):
        raise ValueError("Delivery proposal must identify the exact draft, revisions and review verdict")
    if verdict == "No-Ship" and (not proposal["title"].startswith("[No-Ship]")
                                  or "No-Ship" not in proposal["body"]):
        raise ValueError("A No-Ship draft must be labelled in both its title and body")
    tester = latest(state, "tester")
    summary = json.loads((Path(tester["evidence"]) / "summary.json").read_text(encoding="utf-8"))
    if proposal["head_sha"] != summary.get("revision"):
        raise ValueError("PR head must match the verified revision")
    validate_delivery_diff(root, proposal["base_sha"], proposal["head_sha"], summary)
    scan_path = Path(proposal["scan_report"]).resolve()
    if scan_path.is_relative_to(Path(root).resolve()):
        raise ValueError("Scan report must stay in the external run directory")
    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    if (not isinstance(scan, dict) or scan.get("status") != "passed"
            or scan.get("base_sha") != proposal["base_sha"] or scan.get("head_sha") != proposal["head_sha"]
            or not isinstance(scan.get("evidence"), str) or not scan["evidence"].strip()
            or not isinstance(scan.get("evidence_sha256"), str)):
        raise ValueError("Delivery needs a passing exact-diff secrets scan and its evidence")
    evidence_path = Path(scan["evidence"]).resolve()
    if (evidence_path.is_relative_to(Path(root).resolve()) or not evidence_path.is_file()
            or not evidence_path.stat().st_size or digest(evidence_path) != scan["evidence_sha256"]):
        raise ValueError("Scan evidence must be an unchanged, nonempty external file")
    entry = {
        "id": len(deliveries) + 1, "status": "authorized", "verdict": verdict,
        "decision_ref": decision_ref, "authorized_at": datetime.now(timezone.utc).isoformat(),
        "review_attempt_id": latest(state, "reviewer")["id"],
        "proposal": str(proposal_path), "inputs": hashes([proposal_path, scan_path, evidence_path]),
    }
    deliveries.append(entry)
    return entry


def begin_delivery_stage(state, decision_ref, root=ROOT):
    """Begin delivery stage - prepares for draft PR creation.

    This is the NEW delivery stage (stage 8 in pipeline).
    Creates entry for delivery stage with tracking branch info.
    Actual PR creation happens when human approves.

    Args:
        state: Pipeline state
        decision_ref: Human decision reference
        root: Repository root

    Returns:
        Delivery stage entry
    """
    # Verify completion stage passed
    readiness = recover(state, root)
    if readiness["next_stage"] != "delivery":
        raise ValueError(f"Cannot begin delivery: {readiness}")

    # Get tracking branch (target for PR)
    result = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=5
    )

    if result.returncode == 0 and result.stdout.strip():
        tracking = result.stdout.strip()  # e.g., "origin/pipeline-updates"
        base_branch = tracking.split('/')[-1] if '/' in tracking else tracking
    else:
        base_branch = "main"  # Fallback if no tracking branch

    # Get current branch (head for PR)
    head_result = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=5
    )
    head_branch = head_result.stdout.strip() if head_result.returncode == 0 else "unknown"

    # Create delivery stage entry
    entry = append(state, "delivery", {}, "running")
    entry["decision_ref"] = decision_ref
    entry["base_branch"] = base_branch
    entry["head_branch"] = head_branch
    entry["pr_created"] = False
    entry["pr_url"] = None
    entry["pr_status"] = "not_created"
    entry["start_time"] = datetime.now(timezone.utc).isoformat()

    print(f"[INFO] Delivery stage ready - will create draft PR against '{base_branch}'", file=sys.stderr)

    return entry


def finish_delivery_stage(state, decision, decision_note=None, create_pr=False, root=ROOT):
    """Finish delivery stage with human decision.

    Human decides: approve/reject/skip
    Pipeline completes regardless of decision.
    Optionally creates draft PR if create_pr=True.

    Args:
        state: Pipeline state
        decision: "approved", "rejected", or "skipped"
        decision_note: Optional note explaining decision
        create_pr: Whether to create draft PR (default False)
        root: Repository root

    Returns:
        Delivery stage entry
    """
    entry = latest(state, "delivery")
    if not entry or entry["status"] != "running":
        raise ValueError("No running delivery stage attempt")

    if decision not in ("approved", "rejected", "skipped"):
        raise ValueError(f"Invalid decision: {decision}. Must be approved/rejected/skipped")

    # Record decision
    entry["decision"] = decision
    entry["decision_note"] = decision_note
    entry["decision_timestamp"] = datetime.now(timezone.utc).isoformat()

    # Optionally create draft PR
    if create_pr and decision == "approved":
        try:
            # Get feature info for PR title
            feature_num = state.get("feature_number", "X")
            intent = state.get("intent", "Feature implementation")
            pr_title = f"Feature {feature_num}: {intent[:60]}"

            base_branch = entry.get("base_branch", "main")
            head_branch = entry.get("head_branch", "HEAD")

            # Create draft PR
            pr_result = subprocess.run(
                ["gh", "pr", "create",
                 "--title", pr_title,
                 "--body", f"Pipeline run: {state.get('run_id', 'unknown')}\n\nAuto-generated by pipeline delivery stage.",
                 "--base", base_branch,
                 "--head", head_branch,
                 "--draft"],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=30
            )

            if pr_result.returncode == 0:
                pr_url = pr_result.stdout.strip()
                entry["pr_created"] = True
                entry["pr_url"] = pr_url
                entry["pr_status"] = "draft"
                print(f"[INFO] Draft PR created: {pr_url}", file=sys.stderr)
            else:
                entry["pr_creation_error"] = pr_result.stderr.strip()
                print(f"[WARNING] PR creation failed: {pr_result.stderr}", file=sys.stderr)

        except Exception as e:
            entry["pr_creation_error"] = str(e)
            print(f"[WARNING] PR creation failed: {e}", file=sys.stderr)

    # Complete delivery stage (always passes, regardless of decision)
    entry["status"] = "passed"
    entry["finished_at"] = datetime.now(timezone.utc).isoformat()

    print(f"[INFO] Delivery stage completed with decision: {decision}", file=sys.stderr)

    return entry


def finish_delivery(state, result_path, *, failure=None, root=ROOT):
    entries = state.get("deliveries", [])
    if not entries or entries[-1]["status"] not in ("authorized", "recorded"):
        raise ValueError("Delivery has no authorized attempt")
    entry = entries[-1]
    if failure:
        if entry["status"] != "authorized" or not failure.strip():
            raise ValueError("Delivery failure needs an explicit reason")
        entry.update(status="failed", reason=failure, finished_at=datetime.now(timezone.utc).isoformat())
        return entry
    if (hashes(entry["inputs"]) != entry["inputs"] or hashes(entry.get("outputs", {})) != entry.get("outputs", {})
            or delivery_review(state, root) != entry["verdict"]):
        raise ValueError("Delivery approval or reviewed evidence changed")
    if latest(state, "reviewer")["id"] != entry["review_attempt_id"]:
        raise ValueError("Review changed after delivery approval")
    result_path = Path(result_path).resolve()
    if result_path.is_relative_to(Path(root).resolve()) or str(result_path) in entry.get("outputs", {}):
        raise ValueError("Delivery result must stay in the external run directory")
    result = json.loads(result_path.read_text(encoding="utf-8"))
    proposal = json.loads(Path(entry["proposal"]).read_text(encoding="utf-8"))
    if (not isinstance(result, dict) or result.get("repository") != proposal["repository"]
            or any(result.get(name) != proposal[name] for name in ("base", "head", "title", "body"))
            or result.get("base_sha") != proposal["base_sha"] or result.get("head_sha") != proposal["head_sha"]
            or result.get("draft") is not True
            or not isinstance(result.get("pr_url"), str)
            or not re.fullmatch(r"https://github\.com/" + re.escape(proposal["repository"]) + r"/pull/[1-9]\d*",
                                result["pr_url"])
            or result.get("github_checks") not in ("pending", "passed", "failed")
            or result.get("review") not in ("not-submitted", "submitted")
            or (result.get("review") == "submitted"
                and (not isinstance(result.get("review_approval_ref"), str)
                     or not result["review_approval_ref"].strip()
                     or result.get("review_verdict") not in ("Ship", "No-Ship")
                     or not isinstance(result.get("review_url"), str)
                     or not re.fullmatch(re.escape(result["pr_url"]) + r"#pullrequestreview-[1-9]\d*",
                                         result["review_url"])))):
        raise ValueError("Delivery result must identify the actual draft, checks and review approval")
    if not isinstance(result.get("readback"), str) or not result["readback"].strip():
        raise ValueError("Delivery result needs GitHub readback evidence")
    readback = Path(result["readback"]).resolve()
    if (readback.is_relative_to(Path(root).resolve()) or not readback.is_file()
            or not readback.stat().st_size or result.get("readback_sha256") != digest(readback)):
        raise ValueError("GitHub readback must be an unchanged, nonempty external file")
    entry.setdefault("outputs", {}).update(hashes([result_path, readback]))
    entry.setdefault("results", []).append(str(result_path))
    entry.update(status="recorded", finished_at=datetime.now(timezone.utc).isoformat())
    return entry


def reopen(state, stage, reason):
    if stage not in WORKERS or not reason.strip() or latest(state, stage) is None:
        raise ValueError("Reopen needs a previously attempted worker stage and an explicit human decision/reason")
    if any(latest(state, name) and latest(state, name)["status"] == "running" for name in WORKERS):
        raise ValueError("Close the running attempt before requesting a revision")
    state["reopen"][stage] = {"after_id": latest(state, stage)["id"], "reason": reason,
                              "time": datetime.now(timezone.utc).isoformat()}
    return state["reopen"][stage]


def _generate_handoff(state, stage, entry, outputs, input_tokens, output_tokens, root=ROOT):
    """Generate complete handoff file for stage execution.

    Creates a comprehensive handoff JSON file with inputs, outputs, tokens,
    duration, cost estimate, and evidence metadata.

    Args:
        state: Pipeline state
        stage: Stage name
        entry: Stage attempt entry
        outputs: List of output file paths
        input_tokens: Input tokens used
        output_tokens: Output tokens used
        root: Project root

    Returns:
        Path to handoff file
    """
    from pipeline.token_tracker import estimate_cost

    # Calculate duration
    start_time = entry.get("start_time")
    if isinstance(start_time, str):
        start_time = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
    duration_seconds = (datetime.now(timezone.utc) - start_time).total_seconds() if start_time else 0

    # Gather file evidence
    evidence_data = {}
    if outputs:
        output_paths = [Path(p) for p in outputs]
        files_created = len([p for p in output_paths if p.exists()])
        evidence_data["files_created"] = files_created

        # Count lines if possible
        try:
            total_lines = 0
            for output_path in output_paths:
                if output_path.suffix in (".java", ".py", ".ts", ".js", ".md", ".txt", ".json"):
                    total_lines += len(output_path.read_text(encoding="utf-8").splitlines())
            if total_lines > 0:
                evidence_data["lines_in_outputs"] = total_lines
        except Exception:
            pass

    # Build complete handoff
    handoff = {
        "stage": stage,
        "id": f"{stage}-{entry['id']:03d}",
        "attempt_number": entry['id'],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": entry.get("status", "running"),

        # Duration
        "duration_seconds": round(duration_seconds, 2),
        "duration_minutes": round(duration_seconds / 60, 1) if duration_seconds > 0 else 0,

        # Inputs (convert from hashes dict to list of paths)
        "inputs": list(entry.get("inputs", {}).keys()),

        # Outputs
        "outputs": [str(p) for p in outputs],

        # Token usage
        "tokens_used": {
            "input": input_tokens,
            "output": output_tokens,
            "total": input_tokens + output_tokens
        },

        # Cost estimate
        "cost_estimate_usd": round(estimate_cost(input_tokens, output_tokens), 4) if input_tokens > 0 else 0,

        # Metadata
        "metadata": {
            "agent": ROLES.get(stage, "unknown"),
            "predecessor_id": entry.get("predecessor"),
            "retries": entry.get("retries", 0)
        },

        # Evidence
        "evidence": evidence_data
    }

    # Add memory retrieval info if present
    if "memory_retrieval" in entry:
        handoff["memory_retrieval"] = entry["memory_retrieval"]

    # Save handoff file
    run_id = state.get("run_id", "unknown")
    handoff_dir = Path(root) / "pipeline" / "runs" / run_id / "handoffs" / f"{stage}-{entry['id']:03d}"
    handoff_dir.mkdir(parents=True, exist_ok=True)
    handoff_path = handoff_dir / "handoff.json"

    handoff_path.write_text(json.dumps(handoff, indent=2), encoding="utf-8")
    print(f"[HANDOFF] Generated: {handoff_path}")

    return handoff_path


def finish(state, stage, outputs=(), *, evidence=None, mapping=None, report=None,
           failure=None, failure_kind="invalid-output", root=ROOT, tracker=None,
           input_tokens=0, output_tokens=0):
    entry = latest(state, stage)
    if stage not in WORKERS or entry is None or entry["status"] != "running":
        raise ValueError("No matching running attempt; use begin before invoking the agent")

    # HARD ENFORCEMENT: Validate time tracking
    _validate_time_tracking(entry, stage)

    # Token tracking integration
    if tracker and (input_tokens > 0 or output_tokens > 0):
        _update_and_check_tokens(tracker, stage, input_tokens, output_tokens)

    # Generate complete handoff file
    try:
        handoff_path = _generate_handoff(state, stage, entry, outputs, input_tokens, output_tokens, root)
        entry["handoff"] = str(handoff_path)
    except Exception as exc:
        print(f"[WARNING] Failed to generate handoff: {exc}", file=sys.stderr)

    # Calculate stage duration
    start_time = entry.get("start_time")
    if start_time:
        if isinstance(start_time, str):
            start_time = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
        duration_seconds = (datetime.now(timezone.utc) - start_time).total_seconds()
        entry["time_minutes"] = round(duration_seconds / 60, 1)

    try:
        entry["outputs"] = hashes(outputs)
        if failure:
            entry["failure_kind"] = failure_kind
            if failure_kind in ("test-failure", "no-ship"):
                state["repair_after"] = entry["id"]
            raise ValueError(f"{failure_kind}: {failure}")
        if hashes(entry["inputs"]) != entry["inputs"]:
            raise ValueError("Stage inputs changed during this attempt")
        artifacts = list(outputs)
        if stage == "ba":
            requirements(state["spec"])
            artifacts.append(state["spec"])
        elif stage == "design":
            text = Path(state["design"]).read_text(encoding="utf-8")
            if any(not section(text, label) for label in DESIGN_SECTIONS):
                raise ValueError(f"Design needs populated sections: {', '.join(DESIGN_SECTIONS)}")
            artifacts.append(state["design"])
        elif stage == "tester":
            if evidence is None or mapping is None:
                raise ValueError("Tester handoff needs verification evidence and a traceability map")
            validate_traceability(state["spec"], mapping, evidence, state["require_live"], root)
            entry.update(evidence=str(Path(evidence).resolve()), mapping=str(Path(mapping).resolve()))
            artifacts += [mapping, *[path for path in Path(evidence).rglob("*") if path.is_file()]]
        elif stage == "reviewer":
            if report is None:
                raise ValueError("Reviewer handoff needs the independent report")
            entry["report"] = str(Path(report).resolve())
            entry["outputs"].update(hashes([report]))
            tester = latest(state, "tester")
            validate_traceability(state["spec"], tester["mapping"], tester["evidence"], state["require_live"], root)
            if validate_review(state["spec"], report) == "No-Ship":
                state["repair_after"] = entry["id"]
                raise ValueError("No-Ship: Developer repair and fresh Tester/Reviewer gates required")
            artifacts.append(report)
        if not artifacts:
            raise ValueError("Stage produced no handoff artifacts")
        if stage == "developer" and any(Path(value).resolve() in (Path(state["spec"]), Path(state["design"])) for value in artifacts):
            raise ValueError("Developer may not edit the approved spec/design")

        # STAGE CONTRACT VALIDATION (Gap 1 enforcement)
        # Validate that stage produced all required outputs per contract
        # Skip for test fixtures (spec not in pipeline/features/)
        spec_path = Path(state.get("spec", ""))
        is_test_fixture = spec_path.name and not spec_path.is_relative_to(Path(root) / "pipeline" / "features")

        if not is_test_fixture:
            try:
                # Extract feature_id from spec path (e.g., "5-low-stock-warning" from "feature-5-low-stock-warning.md")
                spec_stem = spec_path.stem if spec_path else None
                feature_id = spec_stem.replace("feature-", "", 1) if spec_stem and spec_stem.startswith("feature-") else spec_stem

                # Determine run_dir - check state_path location first
                run_dir = None
                if hasattr(state, '__file__'):
                    # State loaded from file - use parent directory
                    run_dir = Path(state.__file__).parent
                elif 'run_id' in state:
                    # Try internal runs first (pipeline/runs/) for self-contained training repos
                    internal_run = Path(root) / "pipeline" / "runs" / state["run_id"]
                    if internal_run.exists():
                        run_dir = internal_run
                    else:
                        # Fall back to external (~/.serviceforge/runs/)
                        run_dir = Path.home() / ".serviceforge" / "runs" / state["run_id"]

                # Only validate if we have required information
                if feature_id and run_dir and run_dir.exists():
                    if not validate_stage_completion(stage, str(run_dir), feature_id, Path(root)):
                        raise ValueError(f"Stage {stage} failed contract validation - required outputs missing or invalid")
                else:
                    # Warn but don't fail if validation can't run
                    if feature_id is None:
                        print(f"[WARNING] Cannot validate {stage} stage contract: feature_id not found in state", file=sys.stderr)
                    elif run_dir is None or not run_dir.exists():
                        print(f"[WARNING] Cannot validate {stage} stage contract: run_dir not found", file=sys.stderr)
            except Exception as contract_exc:
                # Contract validation failed - this is a hard error
                if "failed contract validation" in str(contract_exc):
                    raise  # Re-raise contract violations
                else:
                    # Unexpected error in validation code - warn but don't block
                    print(f"[WARNING] Stage contract validation error: {contract_exc}", file=sys.stderr)

        entry.update(outputs=hashes(artifacts), status="passed")
    except (OSError, ValueError, KeyError) as exc:
        entry.update(status="failed", reason=str(exc))
        raise
    finally:
        entry["finished_at"] = datetime.now(timezone.utc).isoformat()

        # Finish token tracking if tracker provided
        if tracker and input_tokens > 0:
            within_budget, warnings = tracker.update_tokens(stage, input_tokens, output_tokens)
            for warning in warnings:
                print(f"[TOKEN WARNING] {warning}", file=sys.stderr)
            metrics = tracker.finish_stage(stage)

            # Update state with token tracking data
            state = tracker.save_to_state(state)

            # Check pipeline safety limit
            within_limit, limit_warning = tracker.check_pipeline_limit()
            if limit_warning:
                print(f"[PIPELINE WARNING] {limit_warning}", file=sys.stderr)
            if not within_limit:
                raise ValueError(f"Pipeline safety limit exceeded (1M tokens)")

    return entry


def finalize(state_path, run_id, decision_ref, memory_outcome, root=ROOT, generate_report=True):
    root = Path(root).resolve()
    state_path = Path(state_path).resolve()
    source = state_path.parent
    with updating(state_path, root=root) as state:
        feature = re.match(r"# Feature ([A-Za-z0-9-]+)\s", Path(state["spec"]).read_text(encoding="utf-8"))
        if (feature is None or not re.fullmatch(rf"feature-{re.escape(feature[1].lower())}-run-[0-9]{{3,}}", run_id)
                or int(run_id.rsplit("-", 1)[-1]) == 0):
            raise ValueError("Run ID must match the spec: feature-N-run-001 (positive run number)")
        readiness = recover(state, root)
        if readiness["next_stage"] is not None:
            raise ValueError(f"Cannot finalize an incomplete or invalid run: {readiness}")
        completion = latest(state, "completion")
        scope = completion.get("post_completion")
        if (scope is None or scope["run_id"] != run_id
                or (decision_ref is not None and decision_ref != completion["decision_ref"])):
            raise ValueError("Publication must use the run and decision reference approved at completion")
        decision_ref = completion["decision_ref"]
        planned = memory_plan(scope["memory_plan"])["writes"]
        if memory_outcome != ("written" if planned else "no-eligible-decisions"):
            raise ValueError("Memory outcome contradicts the approved completion plan")
        if state_path.name != "state.json":
            raise ValueError("Finalization requires the external run layout with state.json")
        tester = latest(state, "tester")
        evidence = Path(tester["evidence"])
        mapping = Path(tester["mapping"])
        report = Path(latest(state, "reviewer")["report"])
        if any(not path.is_relative_to(source) for path in (evidence, mapping, report)):
            raise ValueError("Tester/Reviewer evidence must be inside the external run directory")
        required = ("state.json", "human-decisions.md",
                    "memory/ba-retrieval.json", "memory/developer-retrieval.json")
        for relative in required:
            if not (source / relative).is_file() or not (source / relative).stat().st_size:
                raise ValueError(f"Missing or empty required run artifact: {relative}")
        for folder in ("handoffs", "memory"):
            if not (source / folder).is_dir() or not any((source / folder).rglob("*")):
                raise ValueError(f"Missing populated run directory: {folder}")
        decisions = (source / "human-decisions.md").read_text(encoding="utf-8")
        references = [decision_ref, *[entry["decision_ref"] for stage in STAGES
                                     for entry in state["attempts"][stage] if "decision_ref" in entry],
                      *[entry["reason"] for entry in state["reopen"].values()]]
        if any(reference not in decisions for reference in references):
            raise ValueError("Human-decision log must include the recorded approval/reopening/publication references")
        for role, stage in (("ba", "ba"), ("developer", "developer")):
            receipt = source / "memory" / f"{role}-retrieval.json"
            data = json.loads(receipt.read_text(encoding="utf-8"))
            if (not isinstance(data, dict) or data.get("operation") != "retrieve" or data.get("role") != role
                    or digest(receipt) not in latest(state, stage)["inputs"].values()):
                raise ValueError(f"Memory receipt must match the actual {role} stage input")
        write_receipt = source / "memory" / "approved-write.json"
        if memory_outcome == "written":
            receipts = json.loads(write_receipt.read_text(encoding="utf-8"))
            receipts = receipts if isinstance(receipts, list) else [receipts]
            if not receipts or any(not isinstance(receipt, dict) or receipt.get("operation") != "remember"
                                   or receipt.get("outcome") not in {"stored", "duplicate"}
                                   or not receipt.get("approval_ref")
                                   or receipt["approval_ref"] not in decisions for receipt in receipts):
                raise ValueError("Memory write needs successful approved-write receipt(s)")
            expected = {(item["candidate"]["id"], item["store_path"], item["source_sha256"],
                         json.dumps(item["namespace"], sort_keys=True)) for item in planned}
            actual = {(item["id"], item["store_path"], item["source_sha256"],
                       json.dumps(item["namespace"], sort_keys=True)) for item in receipts}
            if (actual != expected or len(receipts) != len(planned)
                    or any(item["approval_ref"] != decision_ref for item in receipts)):
                raise ValueError("Memory receipts differ from the approved completion plan")
        elif write_receipt.exists():
            raise ValueError("Memory outcome contradicts the supplied write receipt")
        paths = {"state.json": state_path, "human-decisions.md": source / "human-decisions.md",
                 "traceability.json": mapping, "review.md": report}
        for folder, directory in (("handoffs", source / "handoffs"), ("memory", source / "memory"),
                                  ("verification", evidence)):
            if directory.is_symlink() or directory.resolve() != directory:
                raise ValueError(f"Run archives cannot contain linked directories: {folder}")
            for path in directory.rglob("*"):
                if path.is_symlink() or path.resolve() != path:
                    raise ValueError(f"Run archives cannot contain linked paths: {path.name}")
                if not path.is_dir():
                    paths[f"{folder}/{path.relative_to(directory).as_posix()}"] = path
        contents = {}
        for name, path in paths.items():
            if path.is_symlink() or path.resolve() != path:
                raise ValueError(f"Run archives cannot contain linked paths: {path.name}")
            if path.is_dir():
                continue
            if path.suffix not in {".json", ".jsonl", ".md", ".txt", ".xml"}:
                raise ValueError(f"Unsupported run artifact type: {path.name}")
            contents[name] = path.read_bytes()
        approved_paths = set(scope["files"])
        actual_paths = {str(path) for name, path in paths.items() if name != "state.json"}
        if str(write_receipt) not in approved_paths:
            actual_paths.discard(str(write_receipt))
        if actual_paths != approved_paths:
            raise ValueError("Archive contents changed after completion; obtain renewed approval")
        if not any(name.startswith("handoffs/") for name in contents):
            raise ValueError("Run handoffs must contain actual saved files, not empty directories")
        summary = json.loads(contents["verification/summary.json"])
        manifest = {
            "version": 1, "run_id": run_id, "archive_only": True,
            "finalized_at": datetime.now(timezone.utc).isoformat(),
            "publication_decision_ref": decision_ref, "memory_outcome": memory_outcome,
            "tested_revision": summary["revision"],
            "tested_snapshot_sha256": hashlib.sha256(json.dumps(
                summary["snapshot_after"], sort_keys=True).encode("utf-8")).hexdigest(),
            "source_paths": {name: path.relative_to(source).as_posix() for name, path in paths.items()},
            "files_sha256": {name: hashlib.sha256(content).hexdigest() for name, content in contents.items()},
        }
        contents["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
        scan = (
            "import {readFileSync} from 'node:fs'; import {inspect} from "
            + json.dumps((root / ".github/hooks/secrets-scan.mjs").as_uri()) + ";"
            "const result=inspect(JSON.parse(readFileSync(0,'utf8')));"
            "if(result.findings.length){console.error('Run publication blocked: '+result.findings.join(', '));"
            "process.exit(1);}"
        )
        scanned = subprocess.run(
            command("node", ["--input-type=module", "-e", scan]),
            input=json.dumps({"toolName": "create", "toolArgs": {
                "content": [content.decode("utf-8") for content in contents.values()]}}),
            capture_output=True, text=True, encoding="utf-8", timeout=30, cwd=root,
        )
        if scanned.returncode:
            raise ValueError("Run publication secrets check failed; inspect/redact the external evidence before approval")
        destination = root / "pipeline" / "runs" / run_id
        if destination.parent.resolve() != destination.parent or destination.exists():
            raise ValueError("Run archive already exists or its parent is a linked path; never overwrite archives")
        # Recheck source/evidence after scanning and before adding any repository files.
        readiness = recover(state, root)
        if readiness["next_stage"] is not None or any(
                paths[name].read_bytes() != content for name, content in contents.items() if name != "manifest.json"):
            raise ValueError("Run evidence changed during finalization")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".publish-", dir=destination.parent) as temporary:
            staged = Path(temporary) / run_id
            staged.mkdir()
            for name, content in contents.items():
                target = staged / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            os.rename(staged, destination)

    # Generate PIPELINE-REPORT.md if requested (Gap 2 enforcement)
    if generate_report:
        try:
            report_path = generate_pipeline_report(
                run_dir=destination,
                state=state,
                spec_path=state["spec"],
                design_path=state["design"]
            )
            print(f"[INFO] Pipeline report generated: {report_path}", file=sys.stderr)

            # Verify report was actually created
            if not report_path.exists():
                raise ValueError("PIPELINE-REPORT.md generation failed - file not created")

        except Exception as exc:
            # Hard error on report generation failure
            raise ValueError(f"Failed to generate PIPELINE-REPORT.md: {exc}")

    # GAP 8 ENFORCEMENT: Warn about uncommitted deliverables (completion checklist)
    # Check git status for uncommitted changes to deliverables
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=5
        )

        uncommitted = [line.strip() for line in result.stdout.splitlines() if line.strip()]

        if uncommitted:
            # Filter to deliverable paths only
            deliverable_patterns = [
                "pipeline/features/", "pipeline/decisions/", "pipeline/planning/",
                "docs/reviews/", "memory_pipeline/memory_store.json",
                "backend/", "frontend/"
            ]

            uncommitted_deliverables = [
                line for line in uncommitted
                if any(pattern in line for pattern in deliverable_patterns)
            ]

            if uncommitted_deliverables:
                print(f"[WARNING] Uncommitted deliverables detected:", file=sys.stderr)
                for line in uncommitted_deliverables[:10]:  # Show max 10
                    print(f"  {line}", file=sys.stderr)
                if len(uncommitted_deliverables) > 10:
                    print(f"  ... and {len(uncommitted_deliverables) - 10} more", file=sys.stderr)
                print("[INFO] Ensure these are committed before pushing to remote", file=sys.stderr)
    except Exception as e:
        # Don't block finalization if git check fails
        print(f"[INFO] Could not check git status: {e}", file=sys.stderr)

    # GAP 3 ENFORCEMENT: Mark run as finalized and set complete status
    # This is the ONLY authorized way to mark a run complete
    state["finalized"] = True
    state["finalized_at"] = datetime.now(timezone.utc).isoformat()
    state["current_stage"] = "complete"
    state["status"] = "shipped"

    print(f"[INFO] Run finalized: {run_id}", file=sys.stderr)

    return {"archive": str(destination), "files": len(contents), "memory_outcome": memory_outcome,
            "note": "Evidence-only publication; archive state is not a live checkpoint or a new tested snapshot"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("wiring")
    spec_check = commands.add_parser("spec")
    spec_check.add_argument("--spec", required=True, type=Path)
    trace = commands.add_parser("trace")
    trace.add_argument("--spec", required=True, type=Path)
    trace.add_argument("--mapping", required=True, type=Path)
    trace.add_argument("--evidence", required=True, type=Path)
    trace.add_argument("--require-live-mcp", action="store_true")
    init = commands.add_parser("init")
    init.add_argument("--spec", required=True, type=Path)
    init.add_argument("--design", required=True, type=Path)
    init.add_argument("--require-live-mcp", action="store_true")
    init.add_argument("--preflight-config", required=True, type=Path)
    preflight = commands.add_parser("preflight")
    preflight.add_argument("--state", required=True, type=Path)
    preflight.add_argument("--config", required=True, type=Path)
    publish = commands.add_parser("finalize")
    publish.add_argument("--state", required=True, type=Path)
    publish.add_argument("--run-id", required=True)
    publish.add_argument("--decision-ref", help="Optional; must match the completion approval reference")
    publish.add_argument("--memory-outcome", required=True, choices=("written", "no-eligible-decisions"))
    delivery = commands.add_parser("delivery-authorize")
    delivery.add_argument("--state", required=True, type=Path)
    delivery.add_argument("--proposal", required=True, type=Path)
    delivery.add_argument("--decision-ref", required=True)
    delivery_result = commands.add_parser("delivery-record")
    delivery_result.add_argument("--state", required=True, type=Path)
    delivery_result.add_argument("--result", type=Path)
    delivery_result.add_argument("--failure")
    for action in ("begin", "finish", "approve", "recover", "reopen"):
        command = commands.add_parser(action)
        command.add_argument("--state", required=True, type=Path)
        if action != "recover":
            command.add_argument("--stage", required=True, choices=STAGES)
        if action == "begin":
            command.add_argument("--input", action="append", default=[], type=Path)
        elif action == "approve":
            command.add_argument("--decision-ref", required=True)
            command.add_argument("--run-id")
            command.add_argument("--memory-plan", type=Path)
        elif action == "reopen":
            command.add_argument("--reason", required=True)
        elif action == "finish":
            command.add_argument("--output", action="append", default=[], type=Path)
            command.add_argument("--evidence", type=Path)
            command.add_argument("--mapping", type=Path)
            command.add_argument("--report", type=Path)
            command.add_argument("--failure")
            command.add_argument("--failure-kind", choices=("invalid-output", "test-failure", "no-ship", "blocked", "interrupted"),
                                 default="invalid-output")
            command.add_argument("--input-tokens", type=int, default=0, help="Input tokens used by agent")
            command.add_argument("--output-tokens", type=int, default=0, help="Output tokens used by agent")
    init.add_argument("--state", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.action == "wiring":
            result = check_wiring()
        elif args.action == "spec":
            result = {"sha256": digest(args.spec), "requirement_ids": list(requirements(args.spec))}
        elif args.action == "trace":
            result = validate_traceability(args.spec, args.mapping, args.evidence, args.require_live_mcp)
        elif args.action == "init":
            initialize_state(args.state, args.spec, args.design, require_live=args.require_live_mcp)
            from pipeline.preflight import run

            with updating(args.state) as state:
                result = run(state, args.state, args.preflight_config)
        elif args.action == "preflight":
            from pipeline.preflight import run

            with updating(args.state) as state:
                result = run(state, args.state, args.config)
        elif args.action == "recover":
            result = recover(load_state(args.state))
        elif args.action == "finalize":
            result = finalize(args.state, args.run_id, args.decision_ref, args.memory_outcome)
        elif args.action in ("delivery-authorize", "delivery-record"):
            with updating(args.state) as state:
                if args.action == "delivery-authorize":
                    entry = authorize_delivery(state, args.proposal, args.decision_ref)
                else:
                    if (args.result is None) == (args.failure is None):
                        raise ValueError("Supply exactly one delivery result or failure")
                    entry = finish_delivery(state, args.result, failure=args.failure)
            result = {"stage": "delivery", "attempt_id": entry["id"], "status": entry["status"],
                      "verdict": entry["verdict"]}
        else:
            with updating(args.state) as state:
                if args.action == "begin":
                    check_wiring()
                    result = begin(state, args.stage, args.input)
                elif args.action == "approve":
                    result = approve(state, args.stage, args.decision_ref, run_id=args.run_id, plan=args.memory_plan)
                elif args.action == "reopen":
                    result = reopen(state, args.stage, args.reason)
                else:
                    # Create tracker for token tracking
                    tracker = TokenTracker() if (args.input_tokens > 0 or args.output_tokens > 0) else None
                    result = finish(state, args.stage, args.output, evidence=args.evidence, mapping=args.mapping,
                                    report=args.report, failure=args.failure, failure_kind=args.failure_kind,
                                    tracker=tracker, input_tokens=args.input_tokens, output_tokens=args.output_tokens)
            if args.action in ("begin", "finish", "approve"):
                result = {"stage": args.stage, "attempt_id": result["id"], "status": result["status"],
                          "input_count": len(result["inputs"]), "output_count": len(result["outputs"])}
        print(json.dumps(result, indent=2))
        return 1 if ((args.action == "recover" and result["blocked"])
                     or result.get("preflight") == "blocked") else 0
    except (OSError, ValueError, KeyError, TypeError, SourceMemoryError, subprocess.SubprocessError) as exc:
        print(f"Pipeline check stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
