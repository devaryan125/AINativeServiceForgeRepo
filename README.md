# ServiceForge

A Field Service Management platform boilerplate: work orders, technician scheduling, parts inventory, a customer portal, SLA tracking, and mobile dispatch — deliberately bigger and messier than a toy app, with features built one after another over time.

**Feature 1 — Technician Availability Calendar** is the worked reference for the agentic-engineering program. Feature 2 — Parts Stock and Reservation — is candidate-built and awaiting completion review; the memory pipeline is a separate local demonstration.

## Quick start

### Backend (Java 17 + Spring Boot 3)
```bash
cd backend
mvn spring-boot:run
```
Runs on `http://localhost:8080`. Key endpoints:
- `GET /api/technicians` — list technicians
- `GET /api/technicians/{id}/jobs` — a technician's jobs, regardless of status
- `POST /api/jobs` — book a new job (`{ "technicianId": 1, "customerName": "...", "startTime": "2026-07-10T09:00:00", "endTime": "2026-07-10T11:00:00" }`)
- `GET /api/parts` — list part IDs with their current stock; `GET /api/parts/{id}/stock` inspects one part.
- `POST /api/reservations` — reserve stock for a scheduled job using an `Idempotency-Key` header and `{ "partId": 101, "jobId": 1, "quantity": 2 }`. A retry of the same submission must reuse its key. Seeded part IDs `101`, `102`, and `103` start with 10, 3, and 0 units respectively; inventory and accepted keys reset on restart.
- `POST /api/reservations/batch` — reserve distinct parts for one scheduled job with the same header, for example `{ "jobId": 1, "items": [{ "partId": 101, "quantity": 2 }, { "partId": 102, "quantity": 1 }] }`. The response is an array of reservation results in request order. All items are staged and published together; a failed item publishes none.

Reservations are full-only: insufficient stock returns `409` and reserves nothing. Manual release and expiry are not implemented: accepted reservations remain active even if a job's status changes, until the backend restarts and resets all mock data.

Both reservation endpoints accept optional `notes`. Notes are untrusted data,
are not persisted, and cannot override reservation rules. A deterministic
local critic must approve each new reservation; rejection returns `409`, and
explicit unavailability returns `503`, without publishing a reservation.
Successful retries replay without another critic call. Notes do not affect
request identity; batch item order does. Keys are shared across both endpoints.
This critic is not an AI prompt-injection detector.

### Frontend (Angular)
```bash
cd frontend
npm install
npm start
```
Runs on `http://localhost:4200` and calls the backend above.

Run frontend tests with `npm test -- --watch=false --browsers=ChromeHeadless`
from `frontend`; Chrome must be installed or `CHROME_BIN` must point to it.

### Verification

Install backend and frontend prerequisites and the MCP server requirements
in a Python environment, then run from the repository root in PowerShell:

```powershell
mcp_server\.venv\Scripts\python.exe pipeline\verify.py --output-dir verification-run
```

Choose a new output directory for each run. The runner executes the backend,
frontend, and MCP suites and records their output and status; missing tools,
failures, and skipped tests are not reported as success. The
[CI workflow](.github/workflows/verification.yml) runs the same checks on
pushes and pull requests. It does not invoke the Tester agent or replace
human review. See the [automation design](pipeline/feature2/automation-design.md)
for setup and limitations.

## For anyone directing an AI coding agent in this repo

**🚀 Quick Start - Universal Trigger (Works with ALL AI platforms AND command-line):**

**Option 1: Conversational AI (Claude, Copilot, CodeMie, etc.)**

To develop a new feature, simply say to your AI assistant:

```
develop this feature: <what you want to build>
```

**Option 2: Command Line (Bash, PowerShell, CMD, etc.)**

To develop a new feature from your terminal:

```bash
# Natural prompt format (recommended - same as AI!):
python -m pipeline.forge "develop this feature: <what you want to build>"

# Or using wrapper scripts:
./forge "develop this feature: <what you want to build>"           # Linux/Mac
forge.bat "develop this feature: <what you want to build>"         # Windows CMD
./forge.ps1 "develop this feature: <what you want to build>"       # PowerShell

# Alternative command format:
python -m pipeline.forge develop "<what you want to build>"
```

The CLI initializes a run and attempts preflight; it does not invoke agents.
Its current preflight call has no configuration and will fail. Chat triggers
still use the interactive host and its readiness and approval gates.

The conversational trigger is documented for:
- ✅ Claude (Claude Code, Chat, API)
- ✅ GitHub Copilot (VS Code, CLI, Chat)
- ✅ CodeMie (all variants)
- ✅ Any LLM-based coding assistant
- ✅ **Command-line interface (NEW!)** - See below

**Alternative trigger phrases** (all equivalent):
- `build this feature: <intent>`
- `implement this feature: <intent>`
- `create this feature: <intent>`
- `add this feature: <intent>`

**What happens next:**
The AI will automatically follow a complete orchestration pipeline:
Preflight → BA (spec) → Design → Developer → Tester → Reviewer → Delivery

You'll approve at 3 key points: Spec, Design, and Completion.

💻 **For command-line users:** See [`CLI_DOCUMENTATION.md`](CLI_DOCUMENTATION.md) for terminal usage.

📖 **For complete details, start at [`AGENTS.md`](AGENTS.md)** - the universal entry point for all AI tools.

📋 **Quick reference:** See [`QUICK_REFERENCE.md`](QUICK_REFERENCE.md) for trigger examples and stage flow.

🔧 **For AI developers:** See [`AI_PLATFORM_INTEGRATION.md`](AI_PLATFORM_INTEGRATION.md) for integration guide.

📝 **Trigger specification:** See [`.ai-instructions.md`](.ai-instructions.md) for the complete platform-agnostic spec.

## What's deliberately here

- A real, working technician-booking flow (list technicians → view their jobs → book a new one).
- The original overlap-booking bug is fixed, with regression tests and a [standing rule](pipeline/rules/no-overlap-booking.md) to prevent recurrence.
- A parts stock and reservation flow using in-memory inventory and idempotent reservation requests.
- A local [dispatcher MCP server](mcp_server/README.md), with setup, sample metadata and compatibility details.
- Agent, skill, and pipeline artifacts, ready to extend with future features.
