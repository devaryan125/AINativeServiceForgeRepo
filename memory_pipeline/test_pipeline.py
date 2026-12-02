import tempfile
import threading
import unittest
from pathlib import Path

from memory_pipeline.core import Candidate, JsonStore, MemoryError, Namespace, WriteHook, retrieve
from memory_pipeline.feature2 import prepare_input


class TestEmbedder:
    model_id = "deterministic-test-only"

    def embed(self, text):
        return [1.0, 0.1] if "booking" in text.lower() else [0.1, 1.0]


class MemoryPipelineTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "source.md").write_text(
            "Booking intervals are half-open.\nStock reservations must be atomic.\n"
            "Booking overlap defect was corrected.\n", encoding="utf-8"
        )
        self.store = JsonStore(self.root / "store.json")
        self.store.initialize()
        self.ns = Namespace("owner/repo", "branch", "local")
        self.embedder = TestEmbedder()
        self.hook = WriteHook(self.store, self.root, self.ns, self.embedder)

    def tearDown(self):
        self.hook.close()
        self.temp.cleanup()

    def candidate(self, id="booking", fact="Booking intervals are half-open.", **kwargs):
        fields = dict(
            id=id, fact=fact, kind="semantic", status="approved", feature="feature-1",
            topics=("booking",), source_task="feature-1", source_turn="turn-1", source_path="source.md",
        )
        fields.update(kwargs)
        return Candidate(**fields)

    def write(self, candidate):
        return self.hook.submit(candidate).result(timeout=5)

    def read(self, **kwargs):
        options = dict(
            store=self.store, root=self.root, namespace=self.ns, feature="feature-2",
            topics={"booking"}, query="booking overlap", embedder=self.embedder,
            count_tokens=len,
        )
        options.update(kwargs)
        return retrieve(**options)

    def test_round_trip_and_duplicate(self):
        self.assertEqual(self.write(self.candidate()), "stored")
        self.assertEqual(self.write(self.candidate()), "duplicate")
        block, ids = self.read(required_ids={"booking"})
        self.assertEqual(ids, ["booking"])
        self.assertIn("[semantic/approved]", block)
        self.assertIn("source.md", block)
        self.assertEqual(len(self.store.load()), 1)

    def test_discard_unverified_raw_and_sensitive(self):
        for text in ("unverified", "line 1\nline 2", "password=secret"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    self.write(self.candidate(fact=text))
        self.assertEqual(self.store.load(), [])

    def test_scope_and_repository_rule(self):
        self.write(self.candidate())
        self.write(self.candidate(id="rule", fact="Stock reservations must be atomic.", scope="repository"))
        for ns in (Namespace("other/repo", "branch", "local"), Namespace("owner/repo", "other", "local"), Namespace("owner/repo", "branch", "test")):
            _, ids = self.read(namespace=ns)
            self.assertNotIn("booking", ids)
            self.assertEqual("rule" in ids, ns.repository == self.ns.repository)

    def test_status_and_source_staleness(self):
        self.write(self.candidate(status="proposed"))
        self.assertEqual(self.read()[1], [])
        self.assertEqual(self.read(include_proposals=True)[1], ["booking"])
        (self.root / "source.md").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(MemoryError, "source changed"):
            self.read(include_proposals=True)

    def test_approved_episode_outranks_proposed_exact_match(self):
        self.write(self.candidate(status="proposed"))
        self.write(self.candidate(id="episode", fact="Booking overlap defect was corrected.", kind="episodic"))
        self.assertEqual(self.read(include_proposals=True)[1], ["episode", "booking"])

    def test_missing_source_and_corrupt_store_fail_closed(self):
        self.write(self.candidate())
        (self.root / "source.md").unlink()
        with self.assertRaisesRegex(MemoryError, "source unavailable"):
            self.read()
        self.store.path.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(MemoryError, "cannot read memory store"):
            self.read()

    def test_episode_similarity_and_model_mismatch(self):
        self.write(self.candidate(id="episode", fact="Booking overlap defect was corrected.", kind="episodic"))
        self.assertEqual(self.read()[1], ["episode"])
        self.assertEqual(self.read(topics={"reservation"})[1], [])
        class OtherEmbedder(TestEmbedder):
            model_id = "other"
        with self.assertRaisesRegex(MemoryError, "model changed"):
            self.read(embedder=OtherEmbedder())

    def test_complete_block_budget_boundaries(self):
        self.write(self.candidate())
        block, _ = self.read()
        size = len(block)
        self.assertLess(size, 500)
        for ceiling in (size, size + 1):
            with self.subTest(ceiling=ceiling):
                selected_block, ids = self.read(ceiling=ceiling)
                self.assertEqual(selected_block, block)
                self.assertEqual(ids, ["booking"])
        self.assertEqual(self.read(ceiling=size - 1), ("", []))
        with self.assertRaisesRegex(MemoryError, "cannot fit"):
            self.read(ceiling=size - 1, required_ids={"booking"})
        with self.assertRaises(ValueError):
            self.read(ceiling=501)

    def test_real_tokenizer_at_500_token_ceiling(self):
        try:
            from memory_pipeline.adapters import training_tokenizer
            count = training_tokenizer()
        except MemoryError:
            self.skipTest("tiktoken is not installed")
        header = "Memory references (source files remain authoritative):"
        prefix = "\n- [semantic/approved] "
        suffix = " (source: source.md)"
        for target in (499, 500, 501):
            fact = None
            for emoji_count in range(160, 250):
                for word_count in range(0, 60):
                    proposed = "🙂" * emoji_count + "a " * word_count
                    if len(proposed) <= 500 and count(header + prefix + proposed + suffix) == target:
                        fact = proposed
                        break
                if fact:
                    break
            self.assertIsNotNone(fact)
            (self.root / "source.md").write_text(fact, encoding="utf-8")
            self.store.save([])
            self.write(self.candidate(fact=fact))
            block, ids = self.read(count_tokens=count)
            if target <= 500:
                self.assertEqual(count(block), target)
                self.assertEqual(ids, ["booking"])
            else:
                self.assertEqual((block, ids), ("", []))
                with self.assertRaisesRegex(MemoryError, "cannot fit"):
                    self.read(count_tokens=count, required_ids={"booking"})
        with self.assertRaises(ValueError):
            self.read(count_tokens=count, ceiling=501)

    def test_feature_input_requires_retrieval_first(self):
        self.write(self.candidate(id="booking-overlap"))
        self.write(self.candidate(id="reservation-atomicity", fact="Stock reservations must be atomic.", feature="feature-2", topics=("reservation",)))
        text, ids = prepare_input("booking and reservation", self.store, self.root, self.ns, self.embedder, len)
        self.assertIn("Memory references", text)
        self.assertEqual(set(ids), {"booking-overlap", "reservation-atomicity"})
        with self.assertRaisesRegex(MemoryError, "required memory unavailable"):
            prepare_input("task", self.store, self.root, Namespace("other", "branch", "local"), self.embedder, len)

    def test_bounded_queue_reports_overflow(self):
        started = threading.Event()
        release = threading.Event()
        class BlockingEmbedder(TestEmbedder):
            def embed(self, text):
                started.set()
                if not release.wait(5):
                    raise TimeoutError("test writer was not released")
                return super().embed(text)
        writer = WriteHook(self.store, self.root, self.ns, BlockingEmbedder(), queue_size=1)
        try:
            future = writer.submit(self.candidate(kind="episodic"))
            self.assertTrue(started.wait(5))
            with self.assertRaisesRegex(MemoryError, "queue is full"):
                writer.submit(self.candidate(id="second"))
            release.set()
            self.assertEqual(future.result(timeout=5), "stored")
        finally:
            release.set()
            writer.close()


if __name__ == "__main__":
    unittest.main()
