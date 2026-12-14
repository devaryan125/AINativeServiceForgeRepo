import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout, redirect_stderr
import sys

from pipeline import controls
from pipeline.evidence import named_cases
from pipeline.test_verify import passed_suite
from memory_pipeline.pipeline_step import main as memory_main


SPEC = """# Feature 9 - Sample
| Field | Value |
|---|---|
| **Status** | Candidate |
| **One-line intent** | Show stock. |
| **Depends on** | None |
| **In scope** | Read stock. |
| **Out of scope** | Changing stock. |
| **Definition of Done** | 1. Return stock.<br>2. Reject invalid IDs. |

## Acceptance criteria
1. Given a valid ID, when read, then return stock.
2. Given an invalid ID, when read, then return 404.

## Edge cases
- Missing ID returns 400.
## Dependencies
None.
## Metrics
| Metric | Definition / formula | Target | Verification source |
|---|---|---|---|
| Valid reads | Correct / all | 100% | tests |
## Artifacts this feature touches
"""


class ControlsTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.root = self.directory / "repo"
        self.root.mkdir()
        self.spec = self.root / "spec.md"
        self.spec.write_text(SPEC, encoding="utf-8")
        self.design = self.root / "design.md"
        self.design.write_text("\n".join(f"## {title}\nSpecific approved choice.\n"
                                         for title in controls.DESIGN_SECTIONS), encoding="utf-8")
        self.code = self.root / "implementation.txt"
        self.code.write_text("implementation", encoding="utf-8")
        self.state_path = self.directory / "state.json"
        self.state = controls.initialize_state(self.state_path, self.spec, self.design, root=self.root,
                                               require_live=False, require_delivery=False, run_preflight=False)
        # These tests isolate stage contracts; test_preflight exercises the real gate.
        readiness = patch("pipeline.preflight.readiness", return_value=None)
        readiness.start()
        self.addCleanup(readiness.stop)
        gate = self.directory / "handoffs" / "preflight-fixture"
        gate.mkdir(parents=True)
        receipt = gate / "ba-memory.json"
        receipt.write_text("{}", encoding="utf-8")
        report = gate / "report.json"
        report.write_text(json.dumps({"status": "passed", "memory": {"receipt": str(receipt)}}), encoding="utf-8")
        self.state["preflights"] = [{"report": str(report), "status": "passed"}]

    def build(self, receipts=None):
        controls.begin(self.state, "ba", inputs=[receipts["ba"]] if receipts else (), root=self.root)
        controls.finish(self.state, "ba", root=self.root)
        controls.approve(self.state, "spec-approval", "chat:spec-approval", root=self.root)
        controls.begin(self.state, "design", root=self.root)
        controls.finish(self.state, "design", root=self.root)
        controls.approve(self.state, "design-approval", "chat:design-approval", root=self.root)
        with patch("pipeline.controls.committed_source"):
            controls.begin(self.state, "developer", inputs=[receipts["developer"]] if receipts else (), root=self.root)
        controls.finish(self.state, "developer", [self.code], root=self.root)

    def completed_archive_source(self, writes=None, secret=False):
        hook = self.root / ".github" / "hooks" / "secrets-scan.mjs"
        hook.parent.mkdir(parents=True)
        shutil.copyfile(controls.ROOT / ".github/hooks/secrets-scan.mjs", hook)
        memory = self.directory / "memory"
        memory.mkdir()
        receipts = {}
        for role in ("ba", "developer"):
            receipts[role] = memory / f"{role}-retrieval.json"
            receipts[role].write_text(json.dumps({"operation": "retrieve", "role": role,
                                                 "selected_ids": [], "required_ids": []}), encoding="utf-8")
        handoffs = self.directory / "handoffs"
        handoffs.mkdir(exist_ok=True)
        (handoffs / "invocations.md").write_text(
            "ghp_" + "x" * 36 if secret else "Synthetic invocation evidence for contract tests.", encoding="utf-8")
        self.build(receipts)
        evidence = handoffs / "tester-attempt-01" / "verification"
        evidence.mkdir(parents=True)
        suites = []
        for name in ("backend", "frontend", "mcp", "hook", "memory", "controls"):
            result = passed_suite(name, None, [], evidence)
            result["output_sha256"] = controls.digest(evidence / f"{name}.txt")
            suites.append(result)
        snapshot = {"revision": "test-revision"}
        (evidence / "summary.json").write_text(json.dumps({
            "revision": "test-revision", "snapshot_before": snapshot, "snapshot_after": snapshot,
            "snapshot_matches": True, "suites": suites,
        }), encoding="utf-8")
        mapping = evidence.parent / "traceability.json"
        mapping.write_text(json.dumps({
            "spec_sha256": controls.digest(self.spec),
            "requirements": {identifier: ["backend:Example#method"] for identifier in controls.requirements(self.spec)},
        }), encoding="utf-8")
        controls.begin(self.state, "tester", root=self.root)
        controls.finish(self.state, "tester", evidence=evidence, mapping=mapping, root=self.root)
        controls.begin(self.state, "reviewer", root=self.root)
        controls.finish(self.state, "reviewer", report=self.review_report(), root=self.root)
        (self.directory / "human-decisions.md").write_text(
            "chat:spec-approval\nchat:design-approval\nchat:accept\n"
            "Completion includes the stated memory plan and archive contents.\n", encoding="utf-8")
        plan = memory / "plan.json"
        plan.write_text(json.dumps({"writes": writes or [], "no_write_reason": "No new durable facts."}), encoding="utf-8")
        controls.approve(self.state, "completion", "chat:accept", root=self.root,
                         run_id="feature-9-run-001", plan=plan)

        # Save state with completion approval before delivery
        self.state_path.write_text(json.dumps(self.state), encoding="utf-8")

        # Complete delivery stage (required after completion)
        # Must match the revision in tester evidence
        head = "test-revision"
        base = "b" * 40
        raw_scan = self.directory / "scan.txt"
        raw_scan.write_text("No secrets detected.", encoding="utf-8")
        scan = self.directory / "scan.json"
        scan.write_text(json.dumps({"status": "passed", "base_sha": base, "head_sha": head,
                                    "evidence": str(raw_scan), "evidence_sha256": controls.digest(raw_scan)}),
                        encoding="utf-8")
        proposal = self.directory / "proposal.json"
        proposal.write_text(json.dumps({"repository": "example/repo", "base": "main", "head": "feature",
                                        "base_sha": base, "head_sha": head,
                                        "title": "Test feature", "body": "Review verdict: Ship", "draft": True,
                                        "verdict": "Ship", "scan_report": str(scan)}), encoding="utf-8")
        with patch("pipeline.controls.validate_traceability"), patch("pipeline.controls.validate_delivery_diff"), \
                patch("pipeline.controls.delivery_c3"), \
                patch("pipeline.verify.snapshot", return_value={"revision": "test-revision"}):
            controls.authorize_delivery(self.state, proposal, "chat:approve-delivery", self.root)
        readback = self.directory / "github.json"
        readback.write_text('{"draft":true}', encoding="utf-8")
        result = self.directory / "result.json"
        result.write_text(json.dumps({"repository": "example/repo", "base_sha": base, "head_sha": head,
                                      "base": "main", "head": "feature", "title": "Test feature",
                                      "body": "Review verdict: Ship", "draft": True,
                                      "pr_url": "https://github.com/example/repo/pull/1",
                                      "github_checks": "passed", "review": "not-submitted",
                                      "readback": str(readback), "readback_sha256": controls.digest(readback)}),
                        encoding="utf-8")
        controls.finish_delivery(self.state, result, root=self.root)

        self.state_path.write_text(json.dumps(self.state), encoding="utf-8")

    def test_finalize_publishes_exact_layout_and_preserves_original_evidence(self):
        with patch("pipeline.verify.snapshot", return_value={"revision": "test-revision"}):
            self.completed_archive_source()
            result = controls.finalize(self.state_path, "feature-9-run-001", None,
                                       "no-eligible-decisions", self.root)
            archive = Path(result["archive"])
            expected = {"state.json", "human-decisions.md", "handoffs", "memory", "verification",
                        "traceability.json", "review.md", "manifest.json"}
            self.assertEqual(expected, {path.name for path in archive.iterdir()})
            manifest = json.loads((archive / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual("chat:accept", manifest["publication_decision_ref"])
            for name, digest in manifest["files_sha256"].items():
                self.assertEqual(digest, controls.digest(archive / name))
                self.assertEqual((archive / name).read_bytes(),
                                 (self.directory / manifest["source_paths"][name]).read_bytes())
            self.assertTrue((archive / "verification" / "backend-junit" / "TEST-example.xml").is_file())
            self.assertTrue((self.directory / "handoffs" / "tester-attempt-01" / "verification").is_dir())
            with self.assertRaisesRegex(ValueError, "never overwrite"):
                controls.finalize(self.state_path, "feature-9-run-001", None,
                                  "no-eligible-decisions", self.root)
            with self.assertRaisesRegex(ValueError, "read-only"):
                with controls.updating(archive / "state.json", root=self.root):
                    self.fail("Published state must not be writable")

    def test_finalize_requires_complete_current_evidence_and_explicit_memory_outcome(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            controls.finalize(self.state_path, "feature-9-run-001", None,
                              "no-eligible-decisions", self.root)
        with patch("pipeline.verify.snapshot", return_value={"revision": "test-revision"}):
            self.completed_archive_source()
            for run_id, approval, outcome in (("../outside", None, "no-eligible-decisions"),
                                              ("feature-9-run-001", "", "no-eligible-decisions"),
                                              ("feature-9-run-001", None, "")):
                with self.subTest(run_id=run_id, approval=approval, outcome=outcome), self.assertRaises(ValueError):
                    controls.finalize(self.state_path, run_id, approval, outcome, self.root)
            receipt = self.directory / "memory" / "ba-retrieval.json"
            original = receipt.read_bytes()
            receipt.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                controls.finalize(self.state_path, "feature-9-run-001", None,
                                  "no-eligible-decisions", self.root)
            receipt.write_bytes(original)
            self.code.write_text("unreviewed change", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid"):
                controls.finalize(self.state_path, "feature-9-run-001", None,
                                  "no-eligible-decisions", self.root)
            self.assertFalse((self.root / "pipeline" / "runs").exists())

    def test_finalize_still_checks_secrets_after_combined_completion_approval(self):
        with patch("pipeline.verify.snapshot", return_value={"revision": "test-revision"}):
            self.completed_archive_source(secret=True)
            with self.assertRaisesRegex(ValueError, "secrets check failed"):
                controls.finalize(self.state_path, "feature-9-run-001", None,
                                  "no-eligible-decisions", self.root)
            self.assertFalse((self.root / "pipeline" / "runs").exists())

    def test_completion_covers_exact_memory_write_and_receipt_without_another_approval(self):
        planned = {"store_path": str((self.directory / "runtime-store.json").resolve()),
                   "namespace": {"repository": "test/repo", "branch": "main", "environment": "local"},
                   "candidate": {"id": "test-fact"}, "source_sha256": "approved-source-hash"}
        with patch("pipeline.verify.snapshot", return_value={"revision": "test-revision"}):
            self.completed_archive_source(writes=[planned])
            self.assertEqual("chat:accept", controls.completion_write_approval(self.state_path, self.root, planned))
            with self.assertRaisesRegex(ValueError, "not included"):
                controls.completion_write_approval(self.state_path, self.root, {**planned, "candidate": {"id": "other"}})
            write = self.directory / "memory" / "approved-write.json"
            write.write_text(json.dumps({"operation": "remember", "outcome": "failed",
                                         "approval_ref": "chat:accept"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "successful"):
                controls.finalize(self.state_path, "feature-9-run-001", None, "written", self.root)
            write.write_text(json.dumps({"operation": "remember", "outcome": "stored",
                                         "approval_ref": "chat:accept", "id": "test-fact",
                                         "store_path": planned["store_path"], "namespace": planned["namespace"],
                                         "source_sha256": planned["source_sha256"]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "contradicts"):
                controls.finalize(self.state_path, "feature-9-run-001", None,
                                  "no-eligible-decisions", self.root)
            result = controls.finalize(self.state_path, "feature-9-run-001", None, "written", self.root)
            archived = Path(result["archive"]) / "memory" / "approved-write.json"
            self.assertEqual(write.read_bytes(), archived.read_bytes())

    def test_combined_completion_rejects_changed_or_added_archive_contents(self):
        with patch("pipeline.verify.snapshot", return_value={"revision": "test-revision"}):
            self.completed_archive_source()
            added = self.directory / "handoffs" / "unapproved.md"
            added.write_text("Not in the approved archive.", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "contents changed"):
                controls.finalize(self.state_path, "feature-9-run-001", None, "no-eligible-decisions", self.root)
            added.unlink()
            (self.directory / "handoffs" / "invocations.md").write_text("Changed after approval.", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid"):
                controls.finalize(self.state_path, "feature-9-run-001", None, "no-eligible-decisions", self.root)

    def review_report(self, status="Pass", verdict="Ship"):
        report = self.directory / "review.md"
        identifiers = [*controls.requirements(self.spec), "QUALITY", "SECURITY", "COMPLIANCE", "DESIGN"]
        rows = [f"| {identifier} | {status} | inspected evidence |" for identifier in identifiers]
        text = "\n".join([*(f"## {index}. Area\n" for index in range(1, 6)),
                          "| ID | Status | Evidence |", "|---|---|---|", *rows,
                          f"**Verdict: {verdict}.**"])
        report.write_text(text, encoding="utf-8")
        return report

    def delivery_fixture(self, verdict):
        self.build()
        evidence = self.directory / "verification"
        evidence.mkdir()
        head = "a" * 40
        base = "b" * 40
        (evidence / "summary.json").write_text(json.dumps({"revision": head}), encoding="utf-8")
        mapping = self.directory / "map.json"
        mapping.write_text("{}", encoding="utf-8")
        controls.begin(self.state, "tester", root=self.root)
        controls.finish(self.state, "tester", evidence=evidence, mapping=mapping, root=self.root)
        controls.begin(self.state, "reviewer", root=self.root)
        report = self.review_report("Fail" if verdict == "No-Ship" else "Pass", verdict)
        if verdict == "No-Ship":
            report.write_text(report.read_text(encoding="utf-8").replace(
                "| SECURITY | Fail |", "| SECURITY | Pass |"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "No-Ship"):
                controls.finish(self.state, "reviewer", report=report, root=self.root)
        else:
            controls.finish(self.state, "reviewer", report=report, root=self.root)
            (self.directory / "human-decisions.md").write_text("chat:completion", encoding="utf-8")
            memory = self.directory / "memory"
            memory.mkdir()
            plan = memory / "plan.json"
            plan.write_text(json.dumps({"writes": [], "no_write_reason": "None"}), encoding="utf-8")
            controls.approve(self.state, "completion", "chat:completion", root=self.root,
                             run_id="feature-9-run-001", plan=plan)
        raw_scan = self.directory / "scan.txt"
        raw_scan.write_text("No leaks found.", encoding="utf-8")
        scan = self.directory / "scan.json"
        scan.write_text(json.dumps({"status": "passed", "base_sha": base, "head_sha": head,
                                    "evidence": str(raw_scan), "evidence_sha256": controls.digest(raw_scan)}),
                        encoding="utf-8")
        proposal = self.directory / "proposal.json"
        proposal.write_text(json.dumps({"repository": "example/project", "base": "main", "head": "feature",
                                        "base_sha": base, "head_sha": head,
                                        "title": "[No-Ship] Example" if verdict == "No-Ship" else "Example",
                                        "body": f"Review verdict: {verdict}", "draft": True, "verdict": verdict,
                                        "scan_report": str(scan)}), encoding="utf-8")
        return proposal, scan, raw_scan

    def test_delivery_records_approved_no_ship_without_passing_review_or_completion(self):
        with patch("pipeline.controls.validate_traceability"), patch("pipeline.controls.validate_delivery_diff"), \
                patch("pipeline.controls.delivery_c3"):
            proposal, _, _ = self.delivery_fixture("No-Ship")
            entry = controls.authorize_delivery(self.state, proposal, "chat:approve-draft", self.root)
            self.assertEqual("authorized", entry["status"])
            self.assertEqual("failed", controls.latest(self.state, "reviewer")["status"])
            self.assertEqual("developer", controls.recover(self.state, self.root)["next_stage"])
            with self.assertRaisesRegex(ValueError, "existing delivery"):
                controls.authorize_delivery(self.state, proposal, "chat:again", self.root)
            readback = self.directory / "github.json"
            readback.write_text('{"draft":true}', encoding="utf-8")
            result = self.directory / "result.json"
            data = {"repository": "example/project", "base_sha": "b" * 40, "head_sha": "a" * 40,
                    "base": "main", "head": "feature", "title": "[No-Ship] Example",
                    "body": "Review verdict: No-Ship",
                    "draft": True, "pr_url": "https://github.com/example/project/pull/42",
                    "github_checks": "pending", "review": "not-submitted",
                    "readback": str(readback), "readback_sha256": controls.digest(readback)}
            result.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual("recorded", controls.finish_delivery(self.state, result, root=self.root)["status"])
            self.assertEqual("developer", controls.recover(self.state, self.root)["next_stage"])
            data.update(github_checks="failed", review="submitted")
            next_result = self.directory / "result-2.json"
            next_result.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "review approval"):
                controls.finish_delivery(self.state, next_result, root=self.root)
            data["review_approval_ref"] = "chat:approve-review"
            data["review_verdict"] = "No-Ship"
            data["review_url"] = data["pr_url"] + "#pullrequestreview-12"
            next_result.write_text(json.dumps(data), encoding="utf-8")
            controls.finish_delivery(self.state, next_result, root=self.root)
            self.assertEqual(2, len(entry["results"]))

    def test_delivery_requires_completion_or_valid_no_ship_and_clean_current_scan(self):
        with patch("pipeline.controls.validate_traceability"), patch("pipeline.controls.validate_delivery_diff"), \
                patch("pipeline.controls.delivery_c3"):
            proposal, scan, raw_scan = self.delivery_fixture("Ship")
            self.assertEqual("authorized", controls.authorize_delivery(
                self.state, proposal, "chat:approve-draft", self.root)["status"])
            controls.finish_delivery(self.state, None, failure="PR creation uncertain; investigate", root=self.root)
            raw_scan.write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Scan evidence"):
                controls.authorize_delivery(self.state, proposal, "chat:again", self.root)
            raw_scan.write_text("No leaks found.", encoding="utf-8")
            data = json.loads(scan.read_text(encoding="utf-8"))
            data["status"] = "failed"
            scan.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "secrets scan"):
                controls.authorize_delivery(self.state, proposal, "chat:again", self.root)

    def test_delivery_is_a_recoverable_gate_until_review_and_github_checks_pass(self):
        with patch("pipeline.controls.validate_traceability"), patch("pipeline.controls.validate_delivery_diff"), \
                patch("pipeline.controls.delivery_c3"):
            proposal, _, _ = self.delivery_fixture("Ship")
            self.state["delivery_required"] = True
            self.assertEqual("delivery", controls.recover(self.state, self.root)["next_stage"])
            controls.authorize_delivery(self.state, proposal, "chat:approve-draft", self.root)
            readback = self.directory / "github.json"
            readback.write_text('{"draft":true}', encoding="utf-8")
            data = {"repository": "example/project", "base_sha": "b" * 40, "head_sha": "a" * 40,
                    "base": "main", "head": "feature", "title": "Example", "body": "Review verdict: Ship",
                    "draft": True, "pr_url": "https://github.com/example/project/pull/42",
                    "github_checks": "pending", "review": "not-submitted",
                    "readback": str(readback), "readback_sha256": controls.digest(readback)}
            for index, (check, review, verdict) in enumerate((("pending", "not-submitted", None),
                                                               ("failed", "submitted", "Ship"),
                                                               ("passed", "submitted", "No-Ship"),
                                                               ("passed", "submitted", "Ship")), 1):
                data.update(github_checks=check, review=review)
                if review == "submitted":
                    data["review_approval_ref"] = "chat:approve-review"
                    data["review_verdict"] = verdict
                    data["review_url"] = data["pr_url"] + "#pullrequestreview-12"
                result = self.directory / f"result-{index}.json"
                result.write_text(json.dumps(data), encoding="utf-8")
                controls.finish_delivery(self.state, result, root=self.root)
                recovered = controls.recover(self.state, self.root)
                self.assertEqual(None if check == "passed" and verdict == "Ship" else "delivery",
                                 recovered["next_stage"])
                self.assertEqual(check == "failed" or verdict == "No-Ship", recovered["blocked"])
            readback.write_text("changed", encoding="utf-8")
            self.assertTrue(controls.recover(self.state, self.root)["blocked"])

    def test_delivery_authorization_is_persisted_and_invalidated_by_changed_proposal(self):
        with patch("pipeline.controls.validate_traceability"), patch("pipeline.controls.validate_delivery_diff"), \
                patch("pipeline.controls.delivery_c3"):
            proposal, _, _ = self.delivery_fixture("Ship")
            self.state["delivery_required"] = True
            self.state_path.write_text(json.dumps(self.state), encoding="utf-8")
            with controls.updating(self.state_path, root=self.root) as state:
                controls.authorize_delivery(state, proposal, "chat:approve-draft", self.root)
            saved = controls.load_state(self.state_path)
            self.assertEqual("authorized", saved["deliveries"][0]["status"])
            self.assertEqual("delivery", controls.recover(saved, self.root)["next_stage"])
            proposal.write_text(proposal.read_text(encoding="utf-8") + " ", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "approval or reviewed evidence changed"):
                controls.finish_delivery(saved, self.directory / "result.json", root=self.root)

    def test_delivery_does_not_override_failed_tests(self):
        self.build()
        with patch("pipeline.controls.validate_traceability"):
            controls.begin(self.state, "tester", root=self.root)
            with self.assertRaisesRegex(ValueError, "test-failure"):
                controls.finish(self.state, "tester", failure="failed tests", failure_kind="test-failure", root=self.root)
            with self.assertRaisesRegex(ValueError, "finished independent review"):
                controls.delivery_review(self.state, self.root)

    def test_delivery_rejects_unresolved_security_even_with_no_ship_approval(self):
        with patch("pipeline.controls.validate_traceability"), patch("pipeline.controls.validate_delivery_diff"), \
                patch("pipeline.controls.delivery_c3"):
            proposal, _, _ = self.delivery_fixture("No-Ship")
            report = Path(controls.latest(self.state, "reviewer")["report"])
            report.write_text(report.read_text(encoding="utf-8").replace(
                "| SECURITY | Pass |", "| SECURITY | Needs Human Decision |"), encoding="utf-8")
            controls.latest(self.state, "reviewer")["outputs"][str(report)] = controls.digest(report)
            with self.assertRaisesRegex(ValueError, "security findings"):
                controls.authorize_delivery(self.state, proposal, "chat:approve-draft", self.root)

    def test_delivery_rejects_unresolved_security_section_despite_passing_matrix(self):
        with patch("pipeline.controls.validate_traceability"), patch("pipeline.controls.validate_delivery_diff"), \
                patch("pipeline.controls.delivery_c3"):
            proposal, _, _ = self.delivery_fixture("No-Ship")
            report = Path(controls.latest(self.state, "reviewer")["report"])
            report.write_text(report.read_text(encoding="utf-8").replace(
                "## 3. Area", "## 3. Area\n### 3.4 - **Needs Human Decision**"), encoding="utf-8")
            controls.latest(self.state, "reviewer")["outputs"][str(report)] = controls.digest(report)
            with self.assertRaisesRegex(ValueError, "security findings"):
                controls.authorize_delivery(self.state, proposal, "chat:approve-draft", self.root)

    def test_delivery_diff_must_match_tested_files_not_only_head_commit(self):
        from pipeline.verify import snapshot

        def git(*args):
            return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True).stdout.decode().strip()

        git("init", "-q")
        git("add", "implementation.txt")
        git("-c", "user.name=Tester", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")
        base = git("rev-parse", "HEAD")
        self.code.write_text("committed change", encoding="utf-8")
        git("add", "implementation.txt")
        git("-c", "user.name=Tester", "-c", "user.email=test@example.invalid", "commit", "-qm", "head")
        head = git("rev-parse", "HEAD")
        controls.validate_delivery_diff(self.root, base, head, {"snapshot_after": snapshot(self.root)})
        self.code.write_text("different tested working-tree content", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "differs from tested snapshot"):
            controls.validate_delivery_diff(self.root, base, head, {"snapshot_after": snapshot(self.root)})

    def test_delivery_requires_passing_required_c3_preflight(self):
        report = Path(self.state["preflights"][-1]["report"])
        with self.assertRaisesRegex(ValueError, "C3 preflight"):
            controls.delivery_c3(self.state)
        report.write_text(json.dumps({"configuration": {"integrations": {"c3": {"required": True}}},
                                      "checks": [{"id": "c3", "status": "passed"}]}), encoding="utf-8")
        controls.delivery_c3(self.state)

    def test_spec_contract_has_stable_ids_and_rejects_missing_or_placeholder_requirements(self):
        self.assertEqual(["AC-01", "AC-02", "DOD-01", "DOD-02"], list(controls.requirements(self.spec)))
        for invalid in (SPEC.replace("## Edge cases", "## Omitted"),
                        SPEC.replace("Show stock.", "<write intent>"),
                        SPEC.replace("Return stock.", "<write objective checks>"),
                        SPEC.replace("100% | tests |", "<target> | tests |")):
            self.spec.write_text(invalid, encoding="utf-8")
            with self.assertRaises(ValueError):
                controls.requirements(self.spec)

    def test_approval_gates_and_changed_hashes_prevent_skipping(self):
        with self.assertRaises(ValueError):
            controls.begin(self.state, "developer", root=self.root)
        self.build()
        self.spec.write_text(SPEC.replace("Show stock.", "Show live stock."), encoding="utf-8")
        self.assertEqual("ba", controls.recover(self.state, self.root)["next_stage"])
        with self.assertRaises(ValueError):
            controls.begin(self.state, "tester", root=self.root)

    def test_recovery_keeps_cumulative_attempts_and_closes_interrupted_attempts(self):
        controls.begin(self.state, "ba", root=self.root)
        self.assertTrue(controls.recover(self.state, self.root)["requires_closing_attempt"])
        with self.assertRaises(ValueError):
            controls.begin(self.state, "ba", root=self.root)
        for number in range(3):
            if number:
                controls.begin(self.state, "ba", root=self.root)
            self.state_path.write_text(json.dumps(self.state), encoding="utf-8")
            with self.assertRaises(ValueError):
                with controls.updating(self.state_path) as state:
                    controls.finish(state, "ba", failure="interrupted", failure_kind="interrupted", root=self.root)
            self.state = controls.load_state(self.state_path)
            self.assertEqual(number + 1, len(self.state["attempts"]["ba"]))
        self.assertTrue(controls.recover(self.state, self.root)["blocked"])
        with self.assertRaises(ValueError):
            controls.begin(self.state, "ba", root=self.root)

    def test_noship_routes_to_developer_and_invalidates_downstream_without_resetting_counts(self):
        self.build()
        mapping = self.directory / "map.json"
        mapping.write_text("{}", encoding="utf-8")
        evidence = self.directory / "evidence"
        evidence.mkdir()
        with patch("pipeline.controls.validate_traceability"):
            controls.begin(self.state, "tester", root=self.root)
            controls.finish(self.state, "tester", evidence=evidence, mapping=mapping, root=self.root)
            controls.begin(self.state, "reviewer", root=self.root)
            with self.assertRaisesRegex(ValueError, "No-Ship"):
                controls.finish(self.state, "reviewer", report=self.review_report("Fail", "No-Ship"), root=self.root)
            report = self.directory / "review.md"
            self.assertEqual(controls.digest(report), controls.latest(self.state, "reviewer")["outputs"][str(report.resolve())])
            self.assertEqual("developer", controls.recover(self.state, self.root)["next_stage"])
            with patch("pipeline.controls.committed_source"):
                controls.begin(self.state, "developer", root=self.root)
            controls.finish(self.state, "developer", [self.code], root=self.root)
            self.assertEqual("tester", controls.recover(self.state, self.root)["next_stage"])
        self.assertEqual(2, len(self.state["attempts"]["developer"]))
        self.assertEqual(1, len(self.state["attempts"]["reviewer"]))

    def test_review_rejects_missing_duplicate_and_contradictory_conditions(self):
        self.assertEqual("Ship", controls.validate_review(self.spec, self.review_report()))
        with self.assertRaisesRegex(ValueError, "contradicts"):
            controls.validate_review(self.spec, self.review_report("Needs Human Decision", "Ship"))
        report = self.review_report()
        report.write_text(report.read_text().replace("| AC-01 | Pass |", "| AC-02 | Pass |"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            controls.validate_review(self.spec, report)
        report = self.review_report()
        report.write_text(report.read_text().replace("**Verdict:", "| S-4 | Fail | dependency issue |\n**Verdict:"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "contradicts"):
            controls.validate_review(self.spec, report)

    def test_traceability_requires_exact_spec_and_actual_named_passes(self):
        mapping = self.directory / "trace.json"
        data = {"spec_sha256": controls.digest(self.spec),
                "requirements": {identifier: ["backend:Example#method"] for identifier in controls.requirements(self.spec)}}
        evidence = {"suites": [{"cases": {"backend:Example#method": "passed"}}]}
        with patch("pipeline.controls.check_evidence", return_value=evidence):
            mapping.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(4, controls.validate_traceability(self.spec, mapping, self.directory)["mapped"])
            for change in ("missing", "never-ran", "changed-spec"):
                changed = json.loads(json.dumps(data))
                if change == "missing":
                    del changed["requirements"]["AC-01"]
                elif change == "never-ran":
                    changed["requirements"]["AC-01"] = ["backend:Example#notRun"]
                else:
                    changed["spec_sha256"] = "stale"
                mapping.write_text(json.dumps(changed), encoding="utf-8")
                with self.assertRaises(ValueError):
                    controls.validate_traceability(self.spec, mapping, self.directory)
            evidence["suites"][0]["cases"]["backend:Example#method"] = "skipped"
            mapping.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                controls.validate_traceability(self.spec, mapping, self.directory)

    def test_reopen_requires_fresh_approvals_and_retains_prior_attempts(self):
        self.build()
        controls.reopen(self.state, "ba", "chat:scope-revision")
        self.assertEqual("ba", controls.recover(self.state, self.root)["next_stage"])
        controls.begin(self.state, "ba", root=self.root)
        controls.finish(self.state, "ba", root=self.root)
        self.assertEqual("spec-approval", controls.recover(self.state, self.root)["next_stage"])
        self.assertEqual(2, len(self.state["attempts"]["ba"]))

    def test_completion_and_blocked_failures_require_their_gates(self):
        controls.begin(self.state, "ba", root=self.root)
        with self.assertRaises(ValueError):
            controls.finish(self.state, "ba", [self.code], failure="quota exhausted", failure_kind="blocked", root=self.root)
        self.assertIn(str(self.code.resolve()), controls.latest(self.state, "ba")["outputs"])
        self.assertTrue(controls.recover(self.state, self.root)["blocked"])
        controls.reopen(self.state, "ba", "chat:quota-restored")
        self.build()
        mapping = self.directory / "map.json"
        mapping.write_text("{}", encoding="utf-8")
        evidence = self.directory / "evidence"
        evidence.mkdir()
        with patch("pipeline.controls.validate_traceability"):
            controls.begin(self.state, "tester", root=self.root)
            controls.finish(self.state, "tester", evidence=evidence, mapping=mapping, root=self.root)
            controls.begin(self.state, "reviewer", root=self.root)
            controls.finish(self.state, "reviewer", report=self.review_report(), root=self.root)
            self.assertEqual("completion", controls.recover(self.state, self.root)["next_stage"])
            controls.approve(self.state, "completion", "chat:accept", root=self.root)
            self.assertIsNone(controls.recover(self.state, self.root)["next_stage"])
            self.code.write_text("changed after review", encoding="utf-8")
            self.assertEqual("developer", controls.recover(self.state, self.root)["next_stage"])

    def test_wiring_detects_missing_hooks_and_writable_reviewer(self):
        dependencies = set(controls.WIRING_FILES) | {reference for _, reference in controls.wiring_references(controls.ROOT)}
        for relative in dependencies:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            if (controls.ROOT / relative).is_dir():
                path.mkdir(exist_ok=True)
            else:
                shutil.copyfile(controls.ROOT / relative, path)
        controls.check_wiring(self.root)
        hook = self.root / ".github/hooks/secrets-scan.mjs"
        hook.unlink()
        with self.assertRaisesRegex(ValueError, "Missing pipeline dependency"):
            controls.check_wiring(self.root)
        shutil.copyfile(controls.ROOT / ".github/hooks/secrets-scan.mjs", hook)
        verification = self.root / "pipeline/verify.py"
        original = verification.read_text(encoding="utf-8")
        verification.write_text(original.replace("pipeline.test_c3", "removed"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "C3 regressions"):
            controls.check_wiring(self.root)
        verification.write_text(original, encoding="utf-8")
        reviewer = self.root / controls.ROLES["reviewer"]
        reviewer.write_text(reviewer.read_text().replace("['read', 'search']", "['read', 'edit']"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "read/search-only"):
            controls.check_wiring(self.root)

    def test_memory_init_preserves_existing_and_corrupt_stores(self):
        store = self.directory / "memory.json"
        arguments = ["pipeline_step", "init", "--store", str(store)]
        with patch.object(sys, "argv", arguments), redirect_stdout(io.StringIO()):
            self.assertEqual(0, memory_main())
            original = store.read_bytes()
            self.assertEqual(0, memory_main())
            self.assertEqual(original, store.read_bytes())
            store.write_text("{", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(1, memory_main())
            self.assertEqual("{", store.read_text())

    def test_named_outcomes_distinguish_skips_and_reject_ambiguous_test_ids(self):
        reports = self.directory / "junit"
        reports.mkdir()
        (reports / "TEST-example.xml").write_text(
            '<testsuite><testcase classname="Example" name="pass"/>'
            '<testcase classname="Example" name="skip"><skipped/></testcase></testsuite>', encoding="utf-8")
        results = named_cases("backend", "", reports)
        self.assertEqual("skipped", results["backend:Example#skip"])
        output = 'PIPELINE_CASE {"id":"case","status":"passed"}\n'
        self.assertEqual({"frontend:case": "passed"}, named_cases("frontend", output))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            named_cases("frontend", output + output)
        with self.assertRaisesRegex(ValueError, "No named"):
            named_cases("frontend", "TOTAL: 4 SUCCESS")


if __name__ == "__main__":
    unittest.main()
