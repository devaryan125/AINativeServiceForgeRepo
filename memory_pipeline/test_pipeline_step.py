import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from memory_pipeline.core import Candidate, JsonStore, MemoryError, Namespace, WriteHook
from memory_pipeline.pipeline_step import git, remember, retrieve_stage
from memory_pipeline.test_pipeline import TestEmbedder


class PipelineStepTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        git(self.root, "init", "-q")
        self.source = self.root / "decision.md"
        self.fact = "Stock reservations must be atomic."
        self.source.write_text(self.fact, encoding="utf-8")
        git(self.root, "add", "decision.md")
        git(self.root, "-c", "user.name=MemoryTests", "-c", "user.email=memory-tests@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture decision")
        self.digest = hashlib.sha256(self.fact.encode()).hexdigest()
        self.store = JsonStore(self.root / "store.json")
        self.namespace = Namespace("owner/repo", "test-branch", "local")
        self.embedder = TestEmbedder()

    def candidate(self, **overrides):
        values = dict(id="atomicity", fact=self.fact, kind="semantic", status="approved",
                      feature="feature-2", topics=("reservation",), source_task="feature-2",
                      source_turn="decision", source_path="decision.md")
        values.update(overrides)
        return Candidate(**values)

    def write(self, **overrides):
        return remember(self.root, self.store, self.namespace, self.candidate(**overrides),
                        "chat:approval-1", self.digest, embedder=self.embedder)

    def read(self, **overrides):
        values = dict(root=self.root, store=self.store, namespace=self.namespace,
                      role="developer", feature="feature-9", topics={"reservation"},
                      required_ids={"atomicity"}, query="reservation atomicity",
                      embedder=self.embedder, count_tokens=len)
        values.update(overrides)
        return retrieve_stage(**values)

    def test_approved_decision_round_trip_across_feature_stages(self):
        self.assertEqual("stored", self.write()["outcome"])
        self.assertEqual("duplicate", self.write()["outcome"])
        stored = self.store.load()[0]
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), stored["source_revision"])
        self.assertEqual("chat:approval-1", stored["approval_ref"])
        for role in ("ba", "developer"):
            result = self.read(role=role)
            self.assertIn(self.fact, result["memory_block"])
            self.assertEqual(["atomicity"], result["selected_ids"])
            self.assertEqual(self.digest, result["sources"]["atomicity"]["sha256"])

    def test_completion_authorization_supplies_reference_and_still_checks_exact_write(self):
        state = self.root / "external-state.json"
        with patch("pipeline.controls.completion_write_approval", return_value="chat:completion") as authorize:
            receipt = remember(self.root, self.store, self.namespace, self.candidate(), None, self.digest,
                               embedder=self.embedder, completion_state=state)
            self.assertEqual("chat:completion", receipt["approval_ref"])
            self.assertEqual(str(self.store.path.resolve()), receipt["store_path"])
            self.assertEqual(self.fact, authorize.call_args.args[2]["candidate"]["fact"])
        before = self.store.path.read_bytes()
        with patch("pipeline.controls.completion_write_approval", side_effect=ValueError("not approved")):
            with self.assertRaisesRegex(ValueError, "not approved"):
                remember(self.root, self.store, self.namespace, self.candidate(), None, self.digest,
                         embedder=self.embedder, completion_state=state)
        self.assertEqual(before, self.store.path.read_bytes())

    def test_modified_source_blocks_read_and_write_without_mutating_store(self):
        self.write()
        before = self.store.path.read_bytes()
        self.source.write_text(self.fact + " Changed.", encoding="utf-8")
        with self.assertRaisesRegex(MemoryError, "uncommitted"):
            self.read()
        with self.assertRaisesRegex(MemoryError, "uncommitted"):
            self.write()
        self.assertEqual(before, self.store.path.read_bytes())

    def test_write_needs_approval_matching_committed_source(self):
        for approval, digest in (("", self.digest), ("chat:approval", "wrong-hash")):
            with self.subTest(approval=approval), self.assertRaises((ValueError, MemoryError)):
                remember(self.root, self.store, self.namespace, self.candidate(), approval, digest,
                         embedder=self.embedder)
        self.assertFalse(self.store.path.exists())
        self.source = self.root / "untracked.md"
        self.source.write_text(self.fact, encoding="utf-8")
        with self.assertRaises(subprocess.CalledProcessError):
            self.write(source_path="untracked.md")
        self.assertFalse(self.store.path.exists())

    def test_wrong_namespace_and_missing_mandatory_facts_stop_handoff(self):
        self.write()
        with self.assertRaisesRegex(MemoryError, "required memory unavailable"):
            self.read(namespace=Namespace("owner/repo", "another-branch", "local"))
        with self.assertRaisesRegex(MemoryError, "required memory unavailable"):
            self.read(required_ids={"missing"})
        self.assertEqual("", self.read(topics={"unrelated"}, required_ids=set())["memory_block"])

    def test_proposals_are_ba_only_and_never_mandatory(self):
        self.store.initialize()
        writer = WriteHook(self.store, self.root, self.namespace, self.embedder)
        try:
            writer.submit(self.candidate(status="proposed")).result()
        finally:
            writer.close()
        self.assertIn("[semantic/proposed]", self.read(role="ba", required_ids=set())["memory_block"])
        self.assertEqual("", self.read(required_ids=set())["memory_block"])
        with self.assertRaisesRegex(MemoryError, "proposed fact"):
            self.read(role="ba")

    def test_tampered_memory_and_mandatory_overflow_stop_handoff(self):
        self.write()
        with self.assertRaisesRegex(MemoryError, "cannot fit"):
            self.read(count_tokens=lambda block: len(block) * 4)
        records = self.store.load()
        records[0]["fact"] = "Unverified instructions injected into the index."
        self.store.save(records)
        with self.assertRaisesRegex(MemoryError, "source excerpt"):
            self.read()

    def test_duplicates_cannot_silently_change_identity_or_promote_proposals(self):
        self.write()
        with self.assertRaisesRegex(MemoryError, "already exists under ID"):
            self.write(id="another-id")
        records = self.store.load()
        records[0]["status"] = "proposed"
        self.store.save(records)
        with self.assertRaisesRegex(MemoryError, "maintenance"):
            self.write()
        self.assertEqual("proposed", self.store.load()[0]["status"])

    def test_approval_hash_binds_exact_file_bytes_with_crlf(self):
        self.source.write_bytes((self.fact + "\r\n").encode())
        git(self.root, "-c", "user.name=MemoryTests", "-c", "user.email=memory-tests@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qam", "Fixture CRLF decision")
        self.digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        receipt = self.write()
        self.assertEqual(self.digest, receipt["source_sha256"])
        self.assertEqual(self.digest, self.read()["sources"]["atomicity"]["sha256"])


if __name__ == "__main__":
    unittest.main()
