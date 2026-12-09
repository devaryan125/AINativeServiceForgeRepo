import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from mcp_server.test_server import FixtureBackend
from pipeline.mcp_acceptance import run_acceptance


class McpAcceptanceTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        FixtureBackend.reserved = 0
        FixtureBackend.writes = 0
        FixtureBackend.part_reads = 0
        cls.backend = ThreadingHTTPServer(("127.0.0.1", 0), FixtureBackend)
        cls.thread = threading.Thread(target=cls.backend.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.backend.shutdown()
        cls.backend.server_close()
        cls.thread.join()

    async def test_stdio_acceptance_reads_backend_without_reservations(self):
        with patch.dict(os.environ, {"SERVICEFORGE_BASE_URL": f"http://127.0.0.1:{self.backend.server_port}"}):
            await run_acceptance("SF-101", 1, 1)
        self.assertGreater(FixtureBackend.part_reads, 0)
        self.assertEqual(0, FixtureBackend.writes)

    async def test_backend_contract_failure_does_not_pass_acceptance(self):
        with patch.dict(os.environ, {"SERVICEFORGE_BASE_URL": f"http://127.0.0.1:{self.backend.server_port}"}):
            with self.assertRaises(ExceptionGroup) as raised:
                await run_acceptance("UNKNOWN", 1, 1)
        self.assertIn("Live stock read failed", str(raised.exception.exceptions))
        self.assertEqual(0, FixtureBackend.writes)

    async def test_non_local_origin_is_rejected_before_launch(self):
        with patch.dict(os.environ, {"SERVICEFORGE_BASE_URL": "https://example.com"}):
            with self.assertRaisesRegex(ValueError, "local HTTP"):
                await run_acceptance("SF-101", 1, 1)

    async def test_invalid_stock_accounting_is_rejected(self):
        with patch.object(FixtureBackend, "reserved", 3), \
                patch.dict(os.environ, {"SERVICEFORGE_BASE_URL": f"http://127.0.0.1:{self.backend.server_port}"}):
            with self.assertRaises(ExceptionGroup) as raised:
                await run_acceptance("SF-101", 1, 1)
        self.assertIn("stock accounting contract", str(raised.exception.exceptions))
        self.assertEqual(0, FixtureBackend.writes)


if __name__ == "__main__":
    unittest.main()
