from datetime import datetime, timedelta, timezone
import asyncio
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import unittest
from unittest.mock import patch

import httpx

from memory_pipeline.pipeline_step import git
from pipeline import controls, preflight
from pipeline.test_controls import SPEC


class PreflightTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.root = self.directory / "repo"
        self.root.mkdir()
        dependencies = set(controls.WIRING_FILES) | {
            reference for _, reference in controls.wiring_references(controls.ROOT)}
        for relative in dependencies:
            target, original = self.root / relative, controls.ROOT / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if original.is_dir():
                target.mkdir(exist_ok=True)
            else:
                shutil.copyfile(original, target)
        git(self.root, "init", "-q")
        self.fact = self.root / "base.txt"
        self.fact.write_text("Fixture authoritative context.", encoding="utf-8")
        git(self.root, "add", "base.txt")
        git(self.root, "-c", "user.name=PreflightTests", "-c", "user.email=preflight@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture base")
        git(self.root, "remote", "add", "origin", "https://github.com/test/repo.git")
        self.store = self.directory / "memory-store.json"
        self.store.write_text('{"version":1,"records":[]}', encoding="utf-8")
        self.events = self.directory / "hook-events.jsonl"
        self.event = {"timestamp": datetime.now(timezone.utc).isoformat(), "scanned": True,
                      "toolName": "apply_patch", "decision": "no-objection", "findings": [],
                      "argsSha256": "a" * 64}
        self.events.write_text(json.dumps(self.event) + "\n", encoding="utf-8")
        self.config = {
            "intent": "Read stock.", "repository": "test/repo", "environment": "local", "feature": "feature-9",
            "sources": ["base.txt"],
            "memory": {"store": str(self.store), "topics": ["reservation"], "required_ids": [], "query": "stock"},
            "host": {"observed_at": datetime.now(timezone.utc).isoformat(),
                     "agents": ["ba-agent", "developer-agent", "tester-agent", "review-agent", "general-purpose"],
                     "tools": {name: "fixture." + name for name in ("delegate", "read", "search", "write")},
                     "evidence": "Synthetic current-session inventory for contract tests.",
                     "hook_events": str(self.events)},
            "integrations": {name: {"required": False, "status": "not-applicable", "evidence": "Not needed for fixture."}
                             for name in ("live-mcp", "c3")},
        }
        self.config_path = self.directory / "preflight-config.json"
        self.state_path = self.directory / "run" / "state.json"
        self.spec = self.root / "feature-9.md"
        self.state = controls.initialize_state(self.state_path, self.spec, self.root / "design.md", root=self.root,
                                               require_delivery=False, run_preflight=False)
        tools = patch("pipeline.preflight.tools", return_value={"fixture": "available"})
        tools.start()
        self.addCleanup(tools.stop)

    def run_gate(self):
        self.config_path.write_text(json.dumps(self.config), encoding="utf-8")
        result = preflight.run(self.state, self.state_path, self.config_path, self.root)
        return result, json.loads(Path(result["report"]).read_text(encoding="utf-8"))

    def test_gate_blocks_ba_until_pass_then_attaches_evidence_and_preserves_dirty_worktree(self):
        with self.assertRaisesRegex(ValueError, "preflight"):
            controls.begin(self.state, "ba", root=self.root)
        before = self.store.read_bytes()
        with patch("pipeline.preflight.backend_readiness") as backend:
            result, report = self.run_gate()
        backend.assert_not_called()
        self.assertEqual("passed", result["preflight"])
        statuses = {check["id"]: check["status"] for check in report["checks"]}
        self.assertEqual("not-applicable", statuses["c3"])
        self.assertEqual("passed", statuses["ba-memory"])
        self.assertEqual(before, self.store.read_bytes())
        entry = controls.begin(self.state, "ba", root=self.root)
        self.assertIn(result["report"], entry["inputs"])
        self.assertIn(report["memory"]["receipt"], entry["inputs"])
        self.spec.write_text(SPEC, encoding="utf-8")
        controls.finish(self.state, "ba", root=self.root)
        self.assertEqual("spec-approval", controls.recover(self.state, self.root)["next_stage"])
        self.assertTrue(self.fact.exists())

    def test_delivery_run_requires_c3_in_preflight_before_workers(self):
        self.state["delivery_required"] = True
        result, report = self.run_gate()
        self.assertEqual("blocked", result["preflight"])
        self.assertEqual("blocked", next(item["status"] for item in report["checks"] if item["id"] == "c3"))
        with self.assertRaises(ValueError):
            controls.begin(self.state, "ba", root=self.root)
        self.config["integrations"]["c3"] = {
            "required": True, "status": "available", "tools": ["fixture.github"],
            "evidence": "Synthetic tool discovery."}
        result, _ = self.run_gate()
        self.assertEqual("passed", result["preflight"])

    def test_missing_memory_blocks_and_fixing_it_preserves_reports_without_consuming_worker_attempts(self):
        self.config["memory"]["required_ids"] = ["missing-mandatory"]
        result, _ = self.run_gate()
        failed_report = Path(result["report"])
        self.assertEqual("blocked", result["preflight"])
        with self.assertRaises(ValueError):
            controls.begin(self.state, "ba", root=self.root)
        self.assertEqual([], self.state["attempts"]["ba"])
        self.config["memory"]["required_ids"] = []
        result, _ = self.run_gate()
        self.assertEqual("passed", result["preflight"])
        self.assertNotEqual(failed_report, Path(result["report"]))
        self.assertTrue(failed_report.exists())

    def test_stale_context_requires_recheck_without_resetting_worker_retries(self):
        self.run_gate()
        controls.begin(self.state, "ba", root=self.root)
        with self.assertRaises(ValueError):
            controls.finish(self.state, "ba", failure="interrupted", failure_kind="interrupted", root=self.root)
        self.fact.write_text("Changed authoritative context.", encoding="utf-8")
        self.assertEqual("preflight", controls.recover(self.state, self.root)["next_stage"])
        self.run_gate()
        self.assertEqual(1, len(self.state["attempts"]["ba"]))
        self.assertEqual("ba", controls.recover(self.state, self.root)["next_stage"])
        git(self.root, "checkout", "-qb", "another-branch")
        self.assertEqual("preflight", controls.recover(self.state, self.root)["next_stage"])

    def test_missing_host_tools_stale_inventory_denied_hook_and_required_c3_block(self):
        original = json.loads(json.dumps(self.config))
        for failure in ("agent", "inventory", "hook", "c3", "live-mcp"):
            with self.subTest(failure=failure):
                self.config = json.loads(json.dumps(original))
                event = dict(self.event)
                if failure == "agent":
                    self.config["host"]["agents"].remove("review-agent")
                elif failure == "inventory":
                    self.config["host"]["observed_at"] = (
                        datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
                elif failure == "hook":
                    event["decision"] = "deny"
                elif failure == "live-mcp":
                    self.state["require_live"] = True
                else:
                    self.config["integrations"]["c3"] = {
                        "required": True, "status": "not-verified", "evidence": "Missing write-tool inventory."}
                self.events.write_text(json.dumps(event) + "\n", encoding="utf-8")
                result, _ = self.run_gate()
                self.assertEqual("blocked", result["preflight"])
                with self.assertRaises(ValueError):
                    controls.begin(self.state, "ba", root=self.root)
                self.state["require_live"] = False

    def test_report_tampering_and_missing_local_tools_fail_closed(self):
        result, _ = self.run_gate()
        path = Path(result["report"])
        path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        self.assertEqual("preflight", controls.recover(self.state, self.root)["next_stage"])
        with patch("pipeline.preflight.tools", side_effect=ValueError("npm missing")):
            result, _ = self.run_gate()
        self.assertEqual("blocked", result["preflight"])

    def test_required_backend_failure_blocks_before_ba_and_is_rechecked_before_workers(self):
        self.state["require_live"] = True
        self.config["integrations"]["live-mcp"] = {
            "required": True, "status": "available", "tools": ["fixture.stock", "fixture.availability"],
            "evidence": "Synthetic advertised MCP tools; backend readiness is independently checked."}
        with patch("pipeline.preflight.backend_readiness", side_effect=ValueError("backend connection refused")):
            result, report = self.run_gate()
        self.assertEqual("blocked", result["preflight"])
        self.assertEqual("blocked", next(check for check in report["checks"] if check["id"] == "live-mcp")["status"])
        self.assertEqual([], self.state["attempts"]["ba"])
        with patch("pipeline.preflight.backend_readiness", return_value={"base_url": "http://127.0.0.1:8080"}):
            result, _ = self.run_gate()
        self.assertEqual("passed", result["preflight"])
        with patch("pipeline.preflight.backend_readiness", side_effect=ValueError("backend stopped after preflight")):
            with self.assertRaisesRegex(ValueError, "backend stopped"):
                controls.begin(self.state, "ba", root=self.root)
        self.assertEqual([], self.state["attempts"]["ba"])
        with patch("pipeline.preflight.backend_readiness", return_value={"base_url": "http://127.0.0.1:9090"}):
            self.assertIn("origin changed", preflight.readiness(self.state, self.root)["reason"])

    def test_only_receipted_completion_approved_store_transitions_preserve_preflight(self):
        self.run_gate()
        before = controls.digest(self.store)
        self.store.write_text('{"version":1,"records":[]}\n', encoding="utf-8")
        self.assertIsNotNone(preflight.readiness(self.state, self.root))
        memory = self.state_path.parent / "memory"
        memory.mkdir()
        plan = memory / "plan.json"
        namespace = {"repository": "test/repo", "branch": "fixture", "environment": "local"}
        plan.write_text(json.dumps({"writes": [{"store_path": str(self.store), "namespace": namespace,
                                               "candidate": {"id": "fact"}, "source_sha256": "source-hash"}]}),
                        encoding="utf-8")
        self.state["attempts"]["completion"].append({
            "status": "passed", "decision_ref": "completion:fixture", "inputs": {str(plan): controls.digest(plan)},
            "post_completion": {"memory_plan": str(plan)}})
        receipt = {"operation": "remember", "outcome": "stored", "id": "fact", "namespace": namespace,
                   "store_path": str(self.store), "source_sha256": "source-hash",
                   "approval_ref": "completion:fixture", "store_before_sha256": before,
                   "store_after_sha256": controls.digest(self.store)}
        (memory / "approved-write.json").write_text(json.dumps(receipt), encoding="utf-8")
        self.assertIsNone(preflight.readiness(self.state, self.root))
        receipt["id"] = "unapproved-fact"
        (memory / "approved-write.json").write_text(json.dumps(receipt), encoding="utf-8")
        self.assertIsNotNone(preflight.readiness(self.state, self.root))


class BackendReadinessTest(unittest.TestCase):
    def probe(self, handler, origin="http://127.0.0.1:8080"):
        client = httpx.AsyncClient
        with patch.dict(os.environ, {"SERVICEFORGE_BASE_URL": origin}), \
                patch("httpx.AsyncClient", side_effect=lambda **arguments: client(
                    transport=httpx.MockTransport(handler), **arguments)):
            return preflight.backend_readiness()

    def test_success_is_one_read_only_request_with_the_required_dispatch_contract(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(200, json={"travelBufferMinutes": 45})

        result = self.probe(handler)
        self.assertEqual([("GET", "/api/dispatch/policy")], [(item.method, item.url.path) for item in requests])
        self.assertEqual("http://127.0.0.1:8080", result["base_url"])

    def test_connection_errors_redirects_bad_responses_and_nonlocal_origins_fail_closed(self):
        for scenario in ("offline", "http-error", "redirect", "invalid-json", "wrong-policy", "invalid-policy"):
            requests = []

            def handler(request):
                requests.append(request)
                if scenario == "offline":
                    raise httpx.ConnectError("fixture refused connection", request=request)
                if scenario == "http-error":
                    return httpx.Response(503)
                if scenario == "redirect":
                    return httpx.Response(302, headers={"location": "https://example.invalid"},
                                          json={"travelBufferMinutes": 45})
                if scenario == "invalid-json":
                    return httpx.Response(200, content=b"{")
                return httpx.Response(200, json={"travelBufferMinutes": 44 if scenario == "wrong-policy" else "45"})

            with self.subTest(scenario=scenario), self.assertRaises(ValueError):
                self.probe(handler)
            self.assertEqual(1, len(requests))
        for origin in ("https://example.invalid", "http://localhost:8080/path", "http://localhost:bad"):
            requests = []
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                self.probe(lambda request: requests.append(request), origin)
            self.assertEqual([], requests)

    def test_slow_backend_is_cut_off_by_the_overall_deadline(self):
        async def handler(request):
            await asyncio.sleep(2)
            return httpx.Response(200, json={"travelBufferMinutes": 45})

        started = time.monotonic()
        with patch("pipeline.preflight.LIVE_BACKEND_TIMEOUT_SECONDS", 0.05), self.assertRaisesRegex(
                ValueError, "exceeded"):
            self.probe(handler)
        self.assertLess(time.monotonic() - started, 1)


if __name__ == "__main__":
    unittest.main()
