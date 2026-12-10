"""Run the repository's verification suites and save their actual output."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.evidence import named_cases


ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_SECONDS = 600


def snapshot(root=ROOT):
    def git(*arguments):
        return subprocess.run(
            ["git", *arguments], cwd=root, check=True, capture_output=True, timeout=30
        ).stdout

    files = {}
    for name in sorted(set(git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0")) - {b""}):
        relative = os.fsdecode(name)
        path = root / relative
        if path.is_symlink():
            digest = hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
        elif path.is_file():
            with path.open("rb") as source:
                digest = hashlib.file_digest(source, "sha256").hexdigest()
        elif not path.exists():
            digest = None
        else:
            raise OSError(f"Cannot snapshot non-file path: {relative}")
        files[relative] = digest
    return {
        "revision": git("rev-parse", "HEAD").decode().strip(),
        "index_sha256": hashlib.sha256(git("ls-files", "--stage", "-z")).hexdigest(),
        "files": files,
    }


def command(program, arguments):
    executable = shutil.which(program)
    if executable is None:
        raise FileNotFoundError(f"Required executable not found: {program}")
    parts = [executable, *arguments]
    if os.name == "nt" and executable.lower().endswith((".cmd", ".bat")):
        return [os.environ["COMSPEC"], "/d", "/c", os.path.basename(executable), *arguments]
    return parts


def suite_result(name, returncode, output):
    if returncode != 0:
        return "failed", f"Command exited with status {returncode}"
    output = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", output)
    if name == "backend":
        results = re.findall(
            r"Tests run:\s*(\d+), Failures:\s*(\d+), Errors:\s*(\d+), Skipped:\s*(\d+)",
            output,
        )
        if not results:
            return "failed", "Maven test totals not found"
        count, failures, errors, skipped = map(int, results[-1])
        if not count or failures or errors or skipped:
            return "failed", "Maven reported zero tests, failures, errors, or skipped tests"
    elif name == "frontend":
        if not re.search(r"TOTAL:\s*[1-9]\d*\s+SUCCESS", output):
            return "failed", "Angular successful test total not found"
        if re.search(r"\b(?:PENDING|SKIPPED)\b", output, re.IGNORECASE):
            return "failed", "Angular reported pending or skipped tests"
    elif name == "hook":
        totals = dict(re.findall(r"^# (tests|pass|fail|cancelled|skipped|todo) (\d+)\s*$", output, re.MULTILINE))
        if (set(totals) != {"tests", "pass", "fail", "cancelled", "skipped", "todo"}
                or int(totals["tests"]) == 0 or totals["tests"] != totals["pass"]
                or any(int(totals[key]) for key in ("fail", "cancelled", "skipped", "todo"))):
            return "failed", "Hook tests did not report an unskipped successful TAP run"
    elif name == "mcp-live":
        if not re.search(r"^MCP acceptance: passed\s*$", output, re.MULTILINE):
            return "failed", "Live MCP acceptance did not report success"
    else:
        if not re.search(r"Ran\s+[1-9]\d*\s+tests?", output) or not re.search(
            r"^OK\s*$", output, re.MULTILINE
        ):
            return "failed", "Python tests did not report an unskipped successful run"
    return "passed", ""


def run_suite(name, cwd, args, output_dir):
    cases = {}
    reports = {}
    try:
        completed = subprocess.run(
            args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_SECONDS,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        output = completed.stdout
        status, reason = suite_result(name, completed.returncode, output)
        if status == "passed":
            try:
                report_dir = output_dir / "backend-junit"
                if name == "backend":
                    report_dir.mkdir()
                    for report in (cwd / "target" / "surefire-reports").glob("TEST-*.xml"):
                        target = report_dir / report.name
                        shutil.copyfile(report, target)
                        reports[str(target.relative_to(output_dir))] = hashlib.sha256(target.read_bytes()).hexdigest()
                cases = named_cases(name, re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", output), report_dir)
                if any(value != "passed" for value in cases.values()):
                    raise ValueError(f"{name} contains failed or skipped named tests")
                pattern = (r"Tests run:\s*(\d+)" if name == "backend" else r"TOTAL:\s*(\d+)"
                           if name == "frontend" else r"^# tests (\d+)" if name == "hook"
                           else r"Ran\s+(\d+)\s+tests?")
                totals = re.findall(pattern, re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", output), re.MULTILINE)
                expected = 1 if name == "mcp-live" else int(totals[-1]) if totals else 0
                if len(cases) != expected:
                    raise ValueError(f"{name} named case count does not match the runner total")
            except (OSError, ValueError, KeyError, ET.ParseError) as exc:
                status, reason = "failed", f"Named test evidence invalid: {exc}"
    except subprocess.TimeoutExpired as exc:
        captured = exc.stdout or b""
        if isinstance(captured, bytes):
            captured = captured.decode("utf-8", errors="replace")
        output = f"{captured}\nTimeoutExpired: {exc}\n"
        status, reason = "blocked", f"Command exceeded {TIMEOUT_SECONDS} seconds"
    except OSError as exc:
        output = f"{type(exc).__name__}: {exc}\n"
        status, reason = "blocked", output.strip()
    (output_dir / f"{name}.txt").write_text(output, encoding="utf-8")
    return {"suite": name, "command": args, "status": status, "reason": reason,
            "cases": cases, "reports_sha256": reports}


def check_evidence(output_dir, require_live=False, root=ROOT):
    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    if (summary.get("snapshot_matches") is not True
            or summary.get("snapshot_before") != summary.get("snapshot_after")
            or summary.get("snapshot_after") != snapshot(root)):
        raise ValueError("Verification evidence does not match the current repository snapshot")
    suites = summary.get("suites", [])
    names = [result["suite"] for result in suites]
    required = {"backend", "frontend", "mcp", "hook", "memory", "controls"}
    if require_live or summary.get("live_mcp_requested"):
        required.add("mcp-live")
        if summary.get("live_mcp_requested") is not True:
            raise ValueError("Live MCP evidence is required but was not requested")
    if len(set(names)) != len(names) or set(names) != required:
        raise ValueError("Verification evidence has missing, duplicate or unexpected suites")
    for result in suites:
        if result.get("status") != "passed":
            raise ValueError(f"Verification suite is not passed: {result['suite']}")
        digest = hashlib.sha256((output_dir / f"{result['suite']}.txt").read_bytes()).hexdigest()
        if digest != result.get("output_sha256"):
            raise ValueError(f"Verification output changed: {result['suite']}")
        if not result.get("cases") or any(status != "passed" for status in result["cases"].values()):
            raise ValueError(f"Missing or non-passing named cases: {result['suite']}")
        for relative, expected in result.get("reports_sha256", {}).items():
            path = (output_dir / relative).resolve()
            if not path.is_relative_to(output_dir.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("Saved test report changed or escaped the evidence directory")
        if result["suite"] == "backend":
            reports = {str(path.relative_to(output_dir)) for path in (output_dir / "backend-junit").glob("TEST-*.xml")}
            if not reports or reports != set(result.get("reports_sha256", {})):
                raise ValueError("Saved backend report set does not match the recorded hashes")
        output = (output_dir / f"{result['suite']}.txt").read_text(encoding="utf-8")
        output = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", output)
        try:
            actual = named_cases(result["suite"], output, output_dir / "backend-junit")
        except ET.ParseError as exc:
            raise ValueError(f"Invalid saved JUnit XML: {exc}") from exc
        if actual != result["cases"]:
            raise ValueError(f"Saved named cases differ from actual runner evidence: {result['suite']}")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output-dir", type=Path,
                        help="New directory outside the repository; existing directories are never overwritten")
    action.add_argument("--check-evidence", type=Path,
                        help="Check saved suite statuses/output hashes against the current repository snapshot")
    parser.add_argument("--require-live-mcp", action="store_true",
                        help="Require a live MCP result when checking saved evidence")
    parser.add_argument("--live-mcp", nargs=3, metavar=("SKU", "JOB_ID", "TECHNICIAN_ID"),
                        help="Also check the stdio MCP server against an already-running local backend, read-only")
    args = parser.parse_args()
    if args.check_evidence:
        if args.live_mcp:
            parser.error("--live-mcp cannot be combined with --check-evidence")
        try:
            check_evidence(args.check_evidence, args.require_live_mcp)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            print(f"Evidence check failed: {exc}", file=sys.stderr)
            return 1
        print("Evidence matches the current snapshot and saved output hashes.")
        return 0
    if args.require_live_mcp:
        parser.error("--require-live-mcp requires --check-evidence")
    if args.output_dir.resolve().is_relative_to(ROOT):
        parser.error("--output-dir must be outside the repository so evidence cannot change its own snapshot")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    started_at = datetime.now(timezone.utc).isoformat()

    try:
        before = snapshot()
        worktree = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, check=True,
                                  capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Cannot determine repository revision and worktree status: {exc}", file=sys.stderr)
        return 1

    suites = [
        ("backend", ROOT / "backend", "mvn", ["clean", "test"]),
        ("frontend", ROOT / "frontend", "npm", ["test", "--", "--watch=false", "--browsers=ChromeHeadless",
                                               "--karma-config=karma.pipeline.cjs"]),
        ("mcp", ROOT, None, [sys.executable, "-m", "pipeline.unittest_run", "mcp_server.test_server", "-v"]),
        ("hook", ROOT, "node", ["--test", "--test-reporter=tap", ".github/hooks/secrets-scan.test.mjs"]),
        ("memory", ROOT, None, [sys.executable, "-m", "pipeline.unittest_run",
                               "memory_pipeline.test_pipeline", "memory_pipeline.test_pipeline_step", "-v"]),
        ("controls", ROOT, None, [sys.executable, "-m", "pipeline.unittest_run", "pipeline.test_controls",
                                 "pipeline.test_verify", "pipeline.test_mcp_acceptance", "pipeline.test_preflight",
                                 "pipeline.test_c3", "-v"]),
    ]
    if args.live_mcp:
        suites.append(("mcp-live", ROOT, None,
                       [sys.executable, "-m", "pipeline.mcp_acceptance", *args.live_mcp]))
    results = []
    for name, cwd, program, arguments in suites:
        try:
            args_to_run = command(program, arguments) if program else arguments
            result = run_suite(name, cwd, args_to_run, args.output_dir)
        except (OSError, KeyError) as exc:
            reason = f"Cannot start {name}: {exc}"
            (args.output_dir / f"{name}.txt").write_text(reason + "\n", encoding="utf-8")
            result = {"suite": name, "command": [program, *arguments], "status": "blocked", "reason": reason}
        results.append(result)
        print(f"{name}: {result['status']}" + (f" — {result['reason']}" if result["reason"] else ""))

    try:
        after = snapshot()
        snapshot_matches = before == after
        snapshot_error = "" if snapshot_matches else "Repository changed during verification; rerun on a stable snapshot"
    except (OSError, subprocess.SubprocessError) as exc:
        after = None
        snapshot_matches = False
        snapshot_error = f"Cannot determine final snapshot: {exc}"
    if snapshot_error:
        print(snapshot_error, file=sys.stderr)
    for result in results:
        result["output_sha256"] = hashlib.sha256(
            (args.output_dir / f"{result['suite']}.txt").read_bytes()
        ).hexdigest()
    summary = {
        "revision": before["revision"], "worktree_dirty": bool(worktree),
        "started_at": started_at, "finished_at": datetime.now(timezone.utc).isoformat(),
        "snapshot_before": before, "snapshot_after": after,
        "snapshot_matches": snapshot_matches, "snapshot_error": snapshot_error,
        "live_mcp_requested": bool(args.live_mcp), "suites": results,
    }
    (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0 if snapshot_matches and all(result["status"] == "passed" for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
