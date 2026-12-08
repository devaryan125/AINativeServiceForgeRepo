"""Run the repository's verification suites and save their actual output."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_SECONDS = 600


def command(program, arguments):
    executable = shutil.which(program + ".cmd" if os.name == "nt" else program)
    if executable is None:
        raise FileNotFoundError(f"Required executable not found: {program}")
    parts = [executable, *arguments]
    if os.name == "nt" and executable.lower().endswith((".cmd", ".bat")):
        return [os.environ["COMSPEC"], "/d", "/c", program + ".cmd", *arguments]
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
    else:
        if not re.search(r"Ran\s+[1-9]\d*\s+tests?", output) or not re.search(
            r"^OK\s*$", output, re.MULTILINE
        ):
            return "failed", "Python tests did not report an unskipped successful run"
    return "passed", ""


def run_suite(name, cwd, args, output_dir):
    try:
        completed = subprocess.run(
            args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_SECONDS,
        )
        output = completed.stdout
        status, reason = suite_result(name, completed.returncode, output)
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
    return {"suite": name, "command": args, "status": status, "reason": reason}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path,
                        help="New directory for output; existing directories are never overwritten")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)

    try:
        revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                                  capture_output=True, text=True, timeout=30).stdout.strip()
        worktree = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, check=True,
                                  capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Cannot determine repository revision and worktree status: {exc}", file=sys.stderr)
        return 1

    suites = [
        ("backend", ROOT / "backend", "mvn", ["test"]),
        ("frontend", ROOT / "frontend", "npm", ["test", "--", "--watch=false", "--browsers=ChromeHeadless"]),
        ("mcp", ROOT, None, [sys.executable, "-m", "unittest", "mcp_server.test_server", "-v"]),
    ]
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

    summary = {"revision": revision, "worktree_dirty": bool(worktree), "suites": results}
    (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0 if all(result["status"] == "passed" for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
