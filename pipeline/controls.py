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


STAGES = ("ba", "spec-approval", "design", "design-approval", "developer", "tester", "reviewer", "completion")
WORKERS = ("ba", "design", "developer", "tester", "reviewer")
MAX_ATTEMPTS = 3
ROLES = {
    "ba": ".claude/agents/ba-agent.md", "developer": ".claude/agents/developer-agent.md",
    "tester": ".claude/agents/tester-agent.md", "reviewer": ".github/agents/review-agent.agent.md",
}
SKILLS = ("build-code-skill", "spec-generation-skill", "migration-safety-skill")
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
    "pipeline/preflight.py", "pipeline/test_preflight.py", "pipeline/test_c3.py",
    ".github/workflows/verification.yml", "pipeline/verify.py", "pipeline/controls.py", "pipeline/evidence.py",
) + tuple(f".github/prompts/{role}-agent.prompt.md" for role in ("ba", "developer", "tester"))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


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
            if any(marker in reference for marker in ("<", ">", "*", "feature-N")):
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
    if not re.search(r"(?m)^tools:\s*\['read',\s*'search'\]\s*$", reviewer):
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


def initialize_state(path, spec, design, root=ROOT, require_live=False, require_delivery=True):
    path = Path(path).resolve()
    if path.is_relative_to(Path(root).resolve()):
        raise ValueError("Checkpoint state must be outside the repository")
    spec, design = (Path(value).resolve() for value in (spec, design))
    if any(not value.is_relative_to(Path(root).resolve()) for value in (spec, design)) or spec == design:
        raise ValueError("Spec/design must be distinct repository paths")
    state = {"version": 1, "spec": str(spec), "design": str(design), "require_live": require_live,
             "delivery_required": require_delivery,
             "next_id": 1, "repair_after": 0, "reopen": {}, "preflights": [],
             "attempts": {stage: [] for stage in STAGES}}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as target:
        json.dump(state, target, indent=2)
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
def updating(path, root=ROOT):
    path = Path(path).resolve()
    if path.is_relative_to(Path(root).resolve()):
        raise ValueError("Published run state is read-only; use the original external checkpoint")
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

    # Start token tracking if tracker provided
    if tracker:
        tracker.start_stage(stage)

    entry = append(state, stage, hashes([*required, *inputs]), "running")

    # Initialize stage metrics
    entry["start_time"] = datetime.now(timezone.utc)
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


def finish(state, stage, outputs=(), *, evidence=None, mapping=None, report=None,
           failure=None, failure_kind="invalid-output", root=ROOT, tracker=None,
           input_tokens=0, output_tokens=0):
    entry = latest(state, stage)
    if stage not in WORKERS or entry is None or entry["status"] != "running":
        raise ValueError("No matching running attempt; use begin before invoking the agent")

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

    # Generate PIPELINE-REPORT.md if requested
    if generate_report:
        try:
            report_path = generate_pipeline_report(
                run_dir=destination,
                state=state,
                spec_path=state["spec"],
                design_path=state["design"]
            )
            print(f"[INFO] Pipeline report generated: {report_path}", file=sys.stderr)
        except Exception as exc:
            print(f"[WARNING] Failed to generate pipeline report: {exc}", file=sys.stderr)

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
                    result = finish(state, args.stage, args.output, evidence=args.evidence, mapping=args.mapping,
                                    report=args.report, failure=args.failure, failure_kind=args.failure_kind)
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
