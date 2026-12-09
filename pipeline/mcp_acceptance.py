"""Read-only stdio MCP acceptance against an already-running local backend."""

import argparse
import asyncio
from datetime import timedelta
import os
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_server.server import AvailabilityResult, StockResult, base_url


ROOT = Path(__file__).resolve().parent.parent


async def check_session(session, sku, job_id, technician_id):
    tools = (await session.list_tools()).tools
    expected = {"get_part_stock", "get_technician_availability", "reserve_part_for_job"}
    if {tool.name for tool in tools} != expected or not all(tool.outputSchema for tool in tools):
        raise ValueError("MCP tool discovery or output schemas do not match the dispatch contract")

    stock_call = await session.call_tool("get_part_stock", {"sku": sku})
    if stock_call.isError:
        raise ValueError("Live stock read failed; inspect backend readiness and the selected SKU")
    stock = StockResult.model_validate(stock_call.structuredContent)
    if (stock.sku != sku or min(stock.onHand, stock.reserved, stock.available) < 0
            or stock.available != stock.onHand - stock.reserved):
        raise ValueError("Live stock response violates the stock accounting contract")

    availability_call = await session.call_tool(
        "get_technician_availability", {"jobId": job_id, "technicianId": technician_id}
    )
    if availability_call.isError:
        raise ValueError("Live availability read failed; inspect the scheduled job and technician selection")
    availability = AvailabilityResult.model_validate(availability_call.structuredContent)
    if (availability.jobId != job_id or availability.travelBufferMinutes != 45
            or availability.windowEnd <= availability.windowStart
            or [item.technicianId for item in availability.technicians] != [technician_id]
            or any(item.available != (not item.conflictingJobIds) for item in availability.technicians)):
        raise ValueError("Live availability response violates the dispatch contract")

    invalid = await session.call_tool("get_technician_availability", {"jobId": job_id})
    if not invalid.isError:
        raise ValueError("MCP accepted an availability request without a technician or skill")


async def run_acceptance(sku, job_id, technician_id):
    base_url()  # Reject non-local origins before starting the server.
    parameters = StdioServerParameters(
        command=sys.executable, args=[str(ROOT / "mcp_server" / "server.py")],
        cwd=str(ROOT), env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    async with stdio_client(parameters) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=10)) as session:
            await session.initialize()
            await check_session(session, sku, job_id, technician_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sku")
    parser.add_argument("job_id", type=int)
    parser.add_argument("technician_id", type=int)
    args = parser.parse_args()
    if not args.sku.strip() or args.job_id <= 0 or args.technician_id <= 0:
        parser.error("Choose a nonblank SKU and positive job and technician IDs")
    asyncio.run(asyncio.wait_for(run_acceptance(args.sku, args.job_id, args.technician_id), timeout=45))
    print("MCP acceptance: passed")


if __name__ == "__main__":
    main()
