# ServiceForge Dispatcher MCP Server

A local Python MCP server connects a host to the ServiceForge backend over HTTP and communicates with the host over stdio. It exposes exactly three tools, two resources, and one user-invoked prompt.

## Setup

From the repository root in PowerShell:

```powershell
python -m venv mcp_server\.venv
mcp_server\.venv\Scripts\python -m pip install -r mcp_server\requirements.txt
mcp_server\.venv\Scripts\python -m unittest mcp_server.test_server -v
```

Start the updated backend using the project's normal backend instructions. If an older backend is already running, it must be restarted to load the new dispatch endpoints and full-only policy. **Restarting resets all in-memory jobs, reservations, and idempotency records.** An older backend may partially reserve a request; the MCP server reports an inconsistent response and warns that stock may have changed. Inspect backend state before retrying with the same request ID.

The workspace's `.vscode/mcp.json` uses `${workspaceFolder}` so the Windows configuration works regardless of where the repository is cloned. Open the repository root in VS Code and start `serviceforge-dispatch` from the MCP server controls. Every contributor must create the virtual environment and install dependencies using the setup commands above.

For a VS Code workspace, the following configuration can be pasted into `.vscode/mcp.json`:

```json
{
  "servers": {
    "serviceforge-dispatch": {
      "type": "stdio",
      "command": "${workspaceFolder}\\mcp_server\\.venv\\Scripts\\python.exe",
      "args": ["${workspaceFolder}\\mcp_server\\server.py"],
      "env": {
        "SERVICEFORGE_BASE_URL": "http://localhost:8080"
      }
    }
  }
}
```

This configuration uses the Windows virtual environment layout; macOS and Linux users must configure their host with the virtual environment's `bin/python` instead. Hosts using the portable `mcpServers` format need their own compatible configuration. The URL must be a local HTTP(S) origin. The host starts the server; do not launch a separate HTTP MCP listener.

## Pipeline readiness

The host manages the stdio MCP process, not the Spring Boot backend. Pipeline
preflight does not start or restart either service. If live MCP is required,
preflight checks declared host tools and makes a read-only
`GET /api/dispatch/policy` against `SERVICEFORGE_BASE_URL` (default
`http://localhost:8080`). It requires HTTP 200 and the valid 45-minute policy,
rejects redirects, and has a six-second overall async deadline. Worker entry
rechecks backend readiness; a stopped backend blocks without consuming an attempt.
Explicitly not-applicable live MCP skips the probe.

Use the same origin in the pipeline environment and the host configuration.
This HTTP check does not prove that the IDE's MCP session works. Tester still
checks the real temporary stdio MCP process against the running backend, without
reserving stock. See [the preflight contract](../pipeline/orchestration.md#automatic-preflight-gate).

## Example review

1. Attach `serviceforge://catalog/parts` and `serviceforge://session/dispatch-brief`. The brief contains scheduled jobs overlapping 12:00–18:00 today, assignments, and reservations; it fails explicitly rather than exceeding 2 KB. The host and backend should use the same local time zone.
2. Invoke the `prep-job-dispatch` prompt with a job ID from the brief. If a job's required skill is unknown, the agent must say so.
3. Use `get_technician_availability` with that job ID and either a technician ID or a skill. It checks all existing bookings and the 45-minute buffer. It excludes the job's own assignment, reports whether a technician is already assigned, and does not assign anyone.
4. Resolve the intended part in the catalogue, then call `get_part_stock` with its exact SKU. The mock sample catalogue labels part 101 as `SF-101` (sample compressor clutch), 102 as `SF-102` (sample HVAC filter), and 103 as `SF-103` (sample electrical relay). These names and skills are demonstration metadata, not an external catalogue.
5. Only after the dispatcher confirms the job, SKU and quantity, call `reserve_part_for_job` with a unique `requestId`. Preserve that ID and payload for retries, especially after a timeout. The prompt and tool descriptions request confirmation, but the MCP server cannot verify that a human confirmed; the host must enforce confirmation.

## Compatibility and limits

- The additive `/api/dispatch/technicians`, `/api/dispatch/parts`, and `/api/dispatch/jobs` read APIs supply the metadata and job-level reservations missing from the original backend. `/api/dispatch/jobs/{jobId}/availability/{technicianId}` uses the same backend conflict checks as booking; `/api/dispatch/policy` exposes the travel-buffer value. Newly booked jobs have an unknown required skill; it is not guessed.
- Both the application and MCP use `POST /api/reservations`. Its atomic, full-only operation returns `409` without reserving anything when availability is insufficient. Successful responses retain the existing quantity fields, with `unfilledQuantity` equal to zero.
- Successful keys and reservations exist only until backend restart. The server validates inputs and bounds network waits; if a reservation request times out, its outcome may be unknown, so retry using the same `requestId`.
- The brief is a snapshot, not an availability guarantee. Booking conflicts use the same half-open interval and 45-minute gap rule as the backend, including its current treatment of all existing job statuses. No assignment, release, expiry, stock replenishment, or persistent database is added.
- The MCP test uses a local HTTP fixture and a real stdio MCP client. Backend tests exercise the real Spring controllers and in-memory store separately; the test does not claim a live end-to-end run against a manually started backend.
