from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from pipeline.verify import main, run_suite, suite_result


class SuiteResultTest(unittest.TestCase):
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
            git_results = [
                subprocess.CompletedProcess(["git"], 0, "test-revision\n"),
                subprocess.CompletedProcess(["git"], 0, ""),
            ]

            def fake_command(program, arguments):
                if program == "npm":
                    raise FileNotFoundError("npm not found")
                return [program, *arguments]

            with patch.object(sys, "argv", ["verify.py", "--output-dir", str(output_dir)]), \
                    patch("pipeline.verify.subprocess.run", side_effect=git_results), \
                    patch("pipeline.verify.command", side_effect=fake_command), \
                    patch("pipeline.verify.run_suite", side_effect=lambda name, *_: {
                        "suite": name, "command": [], "status": "passed", "reason": ""
                    }):
                self.assertEqual(1, main())
            summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual("blocked", summary["suites"][1]["status"])
            self.assertIn("npm not found", (output_dir / "frontend.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
