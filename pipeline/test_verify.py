from pathlib import Path
import json
import hashlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from pipeline.verify import check_evidence, command, main, run_suite, snapshot, suite_result


def passed_suite(name, cwd, args, output_dir):
    reports = {}
    case = "example"
    output = 'PIPELINE_CASE {"id":"example","status":"passed"}\n'
    if name == "backend":
        case = "Example#method"
        report = output_dir / "backend-junit" / "TEST-example.xml"
        report.parent.mkdir(exist_ok=True)
        report.write_text('<testsuite><testcase classname="Example" name="method"/></testsuite>', encoding="utf-8")
        reports[str(report.relative_to(output_dir))] = hashlib.sha256(report.read_bytes()).hexdigest()
        output = "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0\n"
    elif name == "hook":
        output = "ok 1 - example\n"
    elif name == "mcp-live":
        case = "read-only-dispatch-contract"
        output = "MCP acceptance: passed\n"
    (output_dir / f"{name}.txt").write_text(output, encoding="utf-8")
    return {"suite": name, "command": args, "status": "passed", "reason": "",
            "cases": {f"{name}:{case}": "passed"}, "reports_sha256": reports}


class SuiteResultTest(unittest.TestCase):
    def test_native_executable_does_not_require_a_cmd_shim(self):
        executable = str(Path(tempfile.gettempdir()) / "node.exe")
        with patch("pipeline.verify.shutil.which", return_value=executable) as lookup:
            self.assertEqual([executable, "--version"], command("node", ["--version"]))
        lookup.assert_called_once_with("node")

    def test_backend_requires_actual_unskipped_tests(self):
        self.assertEqual("passed", suite_result(
            "backend", 0, "Tests run: 2, Failures: 0, Errors: 0, Skipped: 0")[0])
        self.assertEqual("failed", suite_result(
            "backend", 0, "Tests run: 2, Failures: 0, Errors: 0, Skipped: 1")[0])
        self.assertEqual("failed", suite_result("backend", 0, "BUILD SUCCESS")[0])

    def test_frontend_requires_success_and_rejects_pending(self):
        self.assertEqual("passed", suite_result("frontend", 0, "TOTAL: 4 SUCCESS")[0])
        self.assertEqual("passed", suite_result("frontend", 0, "TOTAL: \x1b[32m4 SUCCESS\x1b[39m")[0])
        self.assertEqual("failed", suite_result("frontend", 0, "TOTAL: 4 SUCCESS\n1 PENDING")[0])
        self.assertEqual("failed", suite_result("frontend", 0, "no tests")[0])

    def test_python_requires_unskipped_success_and_zero_exit(self):
        self.assertEqual("passed", suite_result("mcp", 0, "Ran 6 tests in 1s\n\nOK\n")[0])
        self.assertEqual("failed", suite_result("mcp", 0, "Ran 6 tests in 1s\n\nOK (skipped=1)\n")[0])
        self.assertEqual("failed", suite_result("mcp", 1, "Ran 6 tests in 1s\n\nOK\n")[0])

    def test_hook_and_live_mcp_require_actual_success(self):
        output = "# tests 4\n# pass 4\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n"
        self.assertEqual("passed", suite_result("hook", 0, output)[0])
        self.assertEqual("failed", suite_result("hook", 0, output.replace("# skipped 0", "# skipped 1"))[0])
        self.assertEqual("failed", suite_result("hook", 0, "hook loaded")[0])
        self.assertEqual("passed", suite_result("mcp-live", 0, "MCP acceptance: passed\n")[0])
        self.assertEqual("failed", suite_result("mcp-live", 0, "")[0])
        self.assertEqual("failed", suite_result("mcp-live", 1, "MCP acceptance: passed\n")[0])

    def test_command_failure_and_timeout_are_reported_with_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory)
            failure = subprocess.CompletedProcess(["test"], 1, "actual failure")
            with patch("pipeline.verify.subprocess.run", return_value=failure):
                result = run_suite("backend", output_dir, ["test"], output_dir)
            self.assertEqual("failed", result["status"])
            self.assertEqual("actual failure", (output_dir / "backend.txt").read_text(encoding="utf-8"))
            timeout = subprocess.TimeoutExpired(["test"], 600, output=b"partial output")
            with patch("pipeline.verify.subprocess.run", side_effect=timeout):
                result = run_suite("frontend", output_dir, ["test"], output_dir)
            self.assertEqual("blocked", result["status"])
            self.assertIn("partial output", (output_dir / "frontend.txt").read_text(encoding="utf-8"))

    def test_missing_command_is_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory)
            with patch("pipeline.verify.subprocess.run", side_effect=FileNotFoundError("missing")):
                result = run_suite("mcp", output_dir, ["missing"], output_dir)
            self.assertEqual("blocked", result["status"])
            self.assertIn("missing", (output_dir / "mcp.txt").read_text(encoding="utf-8"))

    def test_blocked_suite_makes_the_overall_run_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "results"
            def fake_command(program, arguments):
                if program == "npm":
                    raise FileNotFoundError("npm not found")
                return [program, *arguments]

            with patch.object(sys, "argv", ["verify.py", "--output-dir", str(output_dir)]), \
                    patch("pipeline.verify.snapshot", return_value={"revision": "test-revision"}), \
                    patch("pipeline.verify.subprocess.run", return_value=subprocess.CompletedProcess(["git"], 0, "")), \
                    patch("pipeline.verify.command", side_effect=fake_command), \
                    patch("pipeline.verify.run_suite", side_effect=passed_suite):
                self.assertEqual(1, main())
            summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual("blocked", summary["suites"][1]["status"])
            self.assertIn("npm not found", (output_dir / "frontend.txt").read_text(encoding="utf-8"))

    def test_changed_snapshot_fails_even_when_all_suites_pass(self):
        for final_snapshot in ({"revision": "changed"}, OSError("file became unreadable")):
            with self.subTest(final_snapshot=final_snapshot), tempfile.TemporaryDirectory() as directory:
                output_dir = Path(directory) / "results"
                with patch.object(sys, "argv", ["verify.py", "--output-dir", str(output_dir)]), \
                        patch("pipeline.verify.snapshot", side_effect=[{"revision": "before"}, final_snapshot]), \
                        patch("pipeline.verify.subprocess.run", return_value=subprocess.CompletedProcess(["git"], 0, "")), \
                        patch("pipeline.verify.command", side_effect=lambda program, args: [program, *args]), \
                        patch("pipeline.verify.run_suite", side_effect=passed_suite):
                    self.assertEqual(1, main())
                summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
                self.assertFalse(summary["snapshot_matches"])
                self.assertTrue(summary["snapshot_error"])
                self.assertEqual(64, len(summary["suites"][0]["output_sha256"]))

    def test_live_check_is_explicit_and_backend_results_are_fresh(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "results"
            with patch.object(sys, "argv", ["verify.py", "--output-dir", str(output_dir),
                                          "--live-mcp", "SF-101", "1", "2"]), \
                    patch("pipeline.verify.snapshot", return_value={"revision": "same"}), \
                    patch("pipeline.verify.subprocess.run", return_value=subprocess.CompletedProcess(["git"], 0, "")), \
                    patch("pipeline.verify.command", side_effect=lambda program, args: [program, *args]), \
                    patch("pipeline.verify.run_suite", side_effect=passed_suite):
                self.assertEqual(0, main())
            summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertTrue(summary["live_mcp_requested"])
            self.assertEqual(["mvn", "clean", "test"], summary["suites"][0]["command"])
            self.assertEqual("mcp-live", summary["suites"][-1]["suite"])
            self.assertEqual(["SF-101", "1", "2"], summary["suites"][-1]["command"][-3:])

    def test_snapshot_detects_content_index_and_deleted_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "new file.txt"
            path.write_text("before", encoding="utf-8")
            index = b"index-before"

            def git_result(arguments, **kwargs):
                if arguments[1:3] == ["ls-files", "-z"]:
                    output = b"new file.txt\0deleted.txt\0"
                elif arguments[1:3] == ["ls-files", "--stage"]:
                    output = index
                else:
                    output = b"revision\n"
                return subprocess.CompletedProcess(arguments, 0, output)

            with patch("pipeline.verify.subprocess.run", side_effect=git_result):
                before = snapshot(root)
                path.write_text("after", encoding="utf-8")
                after = snapshot(root)
                self.assertNotEqual(before["files"]["new file.txt"], after["files"]["new file.txt"])
                self.assertIsNone(after["files"]["deleted.txt"])
                index = b"index-after"
                self.assertNotEqual(after["index_sha256"], snapshot(root)["index_sha256"])

    def test_evidence_check_rejects_output_tampering_and_source_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory)
            suites = []
            for name in ("backend", "frontend", "mcp", "hook", "memory", "controls"):
                result = passed_suite(name, None, [], output_dir)
                result["output_sha256"] = hashlib.sha256((output_dir / f"{name}.txt").read_bytes()).hexdigest()
                suites.append(result)
            state = {"revision": "reviewed"}
            summary = {"snapshot_before": state, "snapshot_after": state,
                       "snapshot_matches": True, "suites": suites}
            (output_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
            with patch("pipeline.verify.snapshot", return_value=state):
                check_evidence(output_dir)
                suites[2]["cases"] = {"mcp:never_ran": "passed"}
                (output_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "named cases differ"):
                    check_evidence(output_dir)
                suites[2]["cases"] = {"mcp:example": "passed"}
                (output_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Live MCP evidence"):
                    check_evidence(output_dir, require_live=True)
                (output_dir / "backend.txt").write_text("replaced output", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "output changed"):
                    check_evidence(output_dir)
            with patch("pipeline.verify.snapshot", return_value={"revision": "changed"}):
                with self.assertRaisesRegex(ValueError, "current repository"):
                    check_evidence(output_dir)

    def test_evidence_check_rejects_missing_or_failed_suites(self):
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory)
            for suites in ([], [{"suite": name, "status": "blocked"}
                                for name in ("backend", "frontend", "mcp", "hook", "memory", "controls")]):
                summary = {"snapshot_before": {}, "snapshot_after": {},
                           "snapshot_matches": True, "suites": suites}
                (output_dir / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
                with patch("pipeline.verify.snapshot", return_value={}):
                    with self.assertRaises(ValueError):
                        check_evidence(output_dir)


if __name__ == "__main__":
    unittest.main()
