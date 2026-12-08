import json
import os
import sys
import threading
import unittest
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl
from mcp_server import server


ROOT = Path(__file__).resolve().parent.parent


class FixtureBackend(BaseHTTPRequestHandler):
    reserved = 0
    accepted = {}
    writes = 0
    part_reads = 0

    def log_message(self, format, *args):
        pass

    def respond(self, status, value):
        data = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        today = datetime.now().date().isoformat()
        if self.path == "/api/dispatch/technicians":
            self.respond(200, [
                {"id": 1, "name": "First", "skills": ["HVAC"]},
                {"id": 2, "name": "Second", "skills": ["HVAC"]},
            ])
        elif self.path == "/api/dispatch/parts":
            type(self).part_reads += 1
            self.respond(200, [{"partId": 101, "sku": "SF-101", "name": "Sample clutch",
                                "onHand": 2, "reserved": self.reserved, "available": 2 - self.reserved}])
        elif self.path == "/api/dispatch/policy":
            self.respond(200, {"travelBufferMinutes": 45})
        elif self.path == "/api/dispatch/jobs/1/availability/1":
            self.respond(200, {"jobId": 1, "technicianId": 1, "conflictingJobIds": []})
        elif self.path == "/api/dispatch/jobs/1/availability/2":
            self.respond(200, {"jobId": 1, "technicianId": 2, "conflictingJobIds": [3]})
        elif self.path == "/api/dispatch/jobs":
            def job(id, technician, start, end):
                return {"id": id, "assignedTechnicianId": technician, "customerName": "Sample",
                        "requiredSkill": "HVAC", "startTime": f"{today}T{start}:00",
                        "endTime": f"{today}T{end}:00", "status": "SCHEDULED", "reservations": []}
            self.respond(200, [job(1, 1, "14:00", "15:00"),
                               job(2, 1, "12:15", "13:15"),
                               job(3, 2, "12:16", "13:16")])
        else:
            self.respond(404, {"message": "Unknown route"})

    def do_POST(self):
        if self.path != "/api/reservations":
            self.respond(404, {"message": "Unknown route"})
            return
        type(self).writes += 1
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        key = self.headers.get("Idempotency-Key")
        previous = self.accepted.get(key)
        if previous:
            if previous[0] != data:
                self.respond(409, {"message": "Idempotency-Key was already used for a different request"})
            else:
                self.respond(201, previous[1])
            return
        if data["jobId"] != 1:
            self.respond(404, {"message": "No job with that id"})
            return
        if data["quantity"] > 2 - self.reserved:
            self.respond(409, {"message": f"Insufficient stock: requested {data['quantity']}, available {2 - self.reserved}"})
            return
        type(self).reserved += data["quantity"]
        response = {"partId": data["partId"], "jobId": data["jobId"], "requestedQuantity": data["quantity"],
                    "reservedQuantity": data["quantity"], "unfilledQuantity": 0, "outcome": "RESERVED"}
        self.accepted[key] = (data, response)
        if key == "invalid-json-write":
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "1")
            self.end_headers()
            self.wfile.write(b"{")
            return
        self.respond(201, response)


class StdioProtocolTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        FixtureBackend.reserved = 0
        FixtureBackend.accepted = {}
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

    async def test_protocol_and_dispatch_workflow(self):
        env = dict(os.environ)
        env["SERVICEFORGE_BASE_URL"] = f"http://127.0.0.1:{self.backend.server_port}"
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "mcp_server" / "server.py")],
                                       cwd=str(ROOT), env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                self.assertEqual({tool.name for tool in tools.tools},
                                 {"get_technician_availability", "get_part_stock", "reserve_part_for_job"})
                self.assertTrue(all(tool.outputSchema for tool in tools.tools))
                resources = await session.list_resources()
                self.assertEqual({str(resource.uri) for resource in resources.resources},
                                 {"serviceforge://catalog/parts", "serviceforge://session/dispatch-brief"})
                prompts = await session.list_prompts()
                self.assertEqual([prompt.name for prompt in prompts.prompts], ["prep-job-dispatch"])
                prompt = await session.get_prompt("prep-job-dispatch", {"jobId": "1"})
                self.assertIn("human confirmation", prompt.messages[0].content.text)

                catalogue = await session.read_resource(AnyUrl("serviceforge://catalog/parts"))
                self.assertEqual(json.loads(catalogue.contents[0].text)[0]["sku"], "SF-101")
                brief = await session.read_resource(AnyUrl("serviceforge://session/dispatch-brief"))
                self.assertLess(len(brief.contents[0].text.encode("utf-8")), 2048)
                self.assertEqual(len(json.loads(brief.contents[0].text)["jobs"]), 3)

                availability = await session.call_tool("get_technician_availability", {"jobId": 1, "skill": "HVAC"})
                self.assertFalse(availability.isError)
                result = availability.structuredContent
                self.assertTrue(result["technicians"][0]["available"])
                self.assertTrue(result["technicians"][0]["alreadyAssigned"])
                self.assertFalse(result["technicians"][1]["available"])
                self.assertEqual(result["technicians"][1]["conflictingJobIds"], [3])
                bad_selection = await session.call_tool("get_technician_availability", {"jobId": 1})
                self.assertTrue(bad_selection.isError)

                stock = await session.call_tool("get_part_stock", {"sku": "SF-101"})
                self.assertEqual(stock.structuredContent["available"], 2)
                unknown = await session.call_tool("get_part_stock", {"sku": "BAD"})
                self.assertTrue(unknown.isError)
                self.assertIn("SF-101", unknown.content[0].text)
                invalid = await session.call_tool("reserve_part_for_job",
                                                  {"sku": "SF-101", "jobId": 1, "quantity": 0, "requestId": "a"})
                self.assertTrue(invalid.isError)
                invalid_boolean = await session.call_tool("reserve_part_for_job",
                                                          {"sku": "SF-101", "jobId": 1,
                                                           "quantity": True, "requestId": "a"})
                self.assertTrue(invalid_boolean.isError)
                self.assertEqual(FixtureBackend.writes, 0)
                previous_reads = FixtureBackend.part_reads
                blank_stock = await session.call_tool("get_part_stock", {"sku": "   "})
                blank_reservation = await session.call_tool(
                    "reserve_part_for_job", {"sku": "   ", "jobId": 1, "quantity": 1, "requestId": "blank"})
                self.assertTrue(blank_stock.isError)
                self.assertTrue(blank_reservation.isError)
                self.assertIn("must not be blank", blank_stock.content[0].text)
                self.assertIn("must not be blank", blank_reservation.content[0].text)
                self.assertEqual(previous_reads, FixtureBackend.part_reads)
                self.assertEqual(0, FixtureBackend.writes)
                request = {"sku": "SF-101", "jobId": 1, "quantity": 1, "requestId": "unique-1"}
                first = await session.call_tool("reserve_part_for_job", request)
                replay = await session.call_tool("reserve_part_for_job", request)
                self.assertFalse(first.isError)
                self.assertEqual(first.structuredContent, replay.structuredContent)
                self.assertEqual(FixtureBackend.reserved, 1)
                key_conflict = await session.call_tool(
                    "reserve_part_for_job", {"sku": "SF-101", "jobId": 1, "quantity": 2, "requestId": "unique-1"})
                self.assertTrue(key_conflict.isError)
                self.assertIn("409", key_conflict.content[0].text)
                self.assertEqual(FixtureBackend.reserved, 1)
                conflict = await session.call_tool("reserve_part_for_job",
                                                   {"sku": "SF-101", "jobId": 1, "quantity": 2, "requestId": "new-2"})
                self.assertTrue(conflict.isError)
                self.assertIn("available 1", conflict.content[0].text)
                self.assertEqual(FixtureBackend.reserved, 1)
                missing = await session.call_tool("reserve_part_for_job",
                                                  {"sku": "SF-101", "jobId": 999, "quantity": 1, "requestId": "new-3"})
                self.assertTrue(missing.isError)
                self.assertIn("404", missing.content[0].text)
                ambiguous_request = {"sku": "SF-101", "jobId": 1, "quantity": 1,
                                     "requestId": "invalid-json-write"}
                ambiguous = await session.call_tool("reserve_part_for_job", ambiguous_request)
                self.assertTrue(ambiguous.isError)
                self.assertIn("outcome may be unknown", ambiguous.content[0].text)
                self.assertIn("same requestId and payload", ambiguous.content[0].text)
                self.assertEqual(2, FixtureBackend.reserved)
                safe_retry = await session.call_tool("reserve_part_for_job", ambiguous_request)
                self.assertFalse(safe_retry.isError)
                self.assertEqual(2, FixtureBackend.reserved)


class BoundaryTest(unittest.IsolatedAsyncioTestCase):
    async def test_stock_lookup_timeout_reports_error_without_reservation(self):
        timeout = httpx.ReadTimeout("stock lookup timed out")
        with patch.object(httpx.AsyncClient, "request", new_callable=AsyncMock, side_effect=timeout) as request:
            with self.assertRaisesRegex(ValueError, "did not respond"):
                await server.get_part_stock("SF-101")
            request.assert_awaited_once_with("GET", "/api/dispatch/parts", json=None, headers={})

    async def test_old_backend_partial_response_warns_that_stock_may_have_changed(self):
        part = server.Part(partId=101, sku="SF-101", name="Sample", onHand=3, reserved=0, available=3)
        partial = {"partId": 101, "jobId": 1, "requestedQuantity": 5, "reservedQuantity": 3,
                   "unfilledQuantity": 2, "outcome": "PARTIALLY_RESERVED"}
        with patch.object(server, "find_part", AsyncMock(return_value=part)), \
                patch.object(server, "request", AsyncMock(return_value=partial)):
            with self.assertRaisesRegex(ValueError, "stock may have changed"):
                await server.reserve_part_for_job("SF-101", 1, 5, "old-backend")

    async def test_availability_uses_backend_conflicts_and_rejects_mismatched_response(self):
        start = datetime(2026, 12, 6, 14)
        target = server.Job(id=1, assignedTechnicianId=1, customerName="Example", requiredSkill="HVAC",
                            startTime=start, endTime=start + timedelta(hours=1),
                            status="SCHEDULED", reservations=[])
        technician = server.Technician(id=1, name="Example", skills=["HVAC"])
        backend = AsyncMock(side_effect=[
            {"travelBufferMinutes": 45},
            {"jobId": 1, "technicianId": 1, "conflictingJobIds": [2]},
            {"travelBufferMinutes": 45},
            {"jobId": 1, "technicianId": 99, "conflictingJobIds": []},
        ])
        with patch.object(server, "jobs", AsyncMock(return_value=[target])), \
                patch.object(server, "technicians", AsyncMock(return_value=[technician])), \
                patch.object(server, "request", backend):
            result = await server.get_technician_availability(1, technicianId=1)
            self.assertFalse(result.technicians[0].available)
            self.assertEqual([2], result.technicians[0].conflictingJobIds)
            backend.assert_any_await("GET", "/api/dispatch/jobs/1/availability/1")
            with self.assertRaisesRegex(ValueError, "wrong job or technician"):
                await server.get_technician_availability(1, technicianId=1)

    async def test_oversized_brief_fails_instead_of_dumping_data(self):
        now = datetime.now().replace(hour=14, minute=0, second=0, microsecond=0)
        job = server.Job(id=1, assignedTechnicianId=1, customerName="x" * 2100, requiredSkill=None,
                         startTime=now, endTime=now + timedelta(hours=1), status="SCHEDULED", reservations=[])
        with patch.object(server, "jobs", AsyncMock(return_value=[job])), \
                patch.object(server, "technicians", AsyncMock(return_value=[])):
            with self.assertRaisesRegex(ValueError, "2 KB limit"):
                await server.dispatch_brief()

    async def test_unreachable_backend_reports_retry_guidance(self):
        with patch.dict(os.environ, {"SERVICEFORGE_BASE_URL": "http://127.0.0.1:1"}):
            with self.assertRaisesRegex(ValueError, "did not respond"):
                await server.request("GET", "/api/dispatch/parts")
            with self.assertRaisesRegex(ValueError, "same requestId"):
                await server.request("POST", "/api/reservations", payload={}, request_id="retry-1")


if __name__ == "__main__":
    unittest.main()
