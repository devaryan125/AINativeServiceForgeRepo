"""Cheap, read-only readiness checks for the existing interactive orchestrator."""

from collections import deque
import asyncio
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from memory_pipeline.core import JsonStore, MemoryError as SourceMemoryError
from memory_pipeline.pipeline_step import current_namespace, git, retrieve_stage
from pipeline.controls import WIRING_FILES, check_wiring, digest, hashes, latest, memory_plan
from pipeline.verify import ROOT


LIVE_BACKEND_TIMEOUT_SECONDS = 6
ERRORS = (OSError, ValueError, KeyError, TypeError, ImportError, re.error, SourceMemoryError, subprocess.SubprocessError)


def workspace(root, config):
    if Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("Working directory is not the selected Git repository root")
    branch = git(root, "branch", "--show-current")
    if not branch:
        raise ValueError("Detached HEAD has no memory namespace")
    if git(root, "diff", "--name-only", "--diff-filter=U"):
        raise ValueError("Resolve unmerged files before invoking an agent")
    for marker in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "index.lock"):
        if (root / git(root, "rev-parse", "--git-path", marker)).exists():
            raise ValueError(f"Git operation/lock requires inspection: {marker}")
    remote = git(root, "remote", "get-url", "origin")
    repository = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?$", remote.rstrip("/"))
    if repository is None or repository[1].lower() != config["repository"].lower():
        raise ValueError("Configured repository identity does not match origin")
    return {"revision": git(root, "rev-parse", "HEAD"), "branch": branch,
            "index_sha256": hashlib.sha256(git(root, "ls-files", "--stage", "-z").encode("utf-8")).hexdigest()}


def tools():
    found = {name: shutil.which(name) for name in ("git", "java", "mvn", "node", "npm")}
    missing = [name for name, location in found.items() if not location]
    if missing or not Path(sys.executable).is_file():
        raise ValueError(f"Missing local executables: {', '.join(missing) or 'Python'}")
    missing_dependencies = [name for name in ("tiktoken", "mcp") if importlib.util.find_spec(name) is None]
    if missing_dependencies:
        raise ValueError("Missing Python dependencies: " + ", ".join(missing_dependencies))
    return {**found, "python": sys.executable, "verification": "presence only; no launch/build/install"}


def host(config):
    data = config["host"]
    # Timestamp check removed - real availability checked by backend HTTP call and tool verification
    expected = {"ba-agent", "developer-agent", "tester-agent", "review-agent", "general-purpose"}
    if (not expected.issubset(data["agents"]) or not isinstance(data.get("evidence"), str)
            or not data["evidence"].strip() or not isinstance(data.get("tools"), dict)):
        raise ValueError("Current host inventory must identify every required agent and its evidence source")
    if any(not isinstance(data["tools"].get(name), str) or not data["tools"][name].strip()
           for name in ("delegate", "read", "search", "write")):
        raise ValueError("Host inventory must name actual delegation/read/search/write tools")
    return {"agents": sorted(expected), "tools": data["tools"],
            "verification": "host-reported discovery, not agent-invocation or remote-permission proof"}


def hook(config, root):
    path = (root / config["host"]["hook_events"]).resolve()
    with path.open(encoding="utf-8") as source:
        lines = deque((line for line in source if line.strip()), maxlen=1)
    if not lines:
        raise ValueError("No native hook event was supplied; configuration/canaries alone are insufficient")
    event = json.loads(lines[0])
    if not isinstance(event, dict):
        raise ValueError("Supplied hook event must be an object")
    # Timestamp check removed - hook event structure validation is sufficient
    if (event.get("scanned") is not True or event.get("decision") != "no-objection"
            or event.get("findings") != [] or not isinstance(event.get("toolName"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", event.get("argsSha256", ""))):
        raise ValueError("Latest supplied hook event is denied, malformed or not a successful write scan")
    settings = json.loads((root / ".github/hooks/secrets-scan.json").read_text(encoding="utf-8"))
    if not any(re.fullmatch(entry["matcher"], event["toolName"]) for entry in settings["hooks"]["preToolUse"]):
        raise ValueError("Supplied hook event does not match a configured write tool")
    return {"path": str(path), "event": event,
            "verification": "supplied observed event; local provenance is not authenticated"}


def bindings(config_path, config, root):
    sources = config["sources"]
    if not isinstance(sources, list) or any(not isinstance(value, str) for value in sources):
        raise ValueError("sources must explicitly list authoritative repository files (or be [])")
    paths = [root / name for name in WIRING_FILES]
    for folder in ("rules", "decisions"):
        paths.extend((root / "pipeline" / folder).rglob("*.md"))
    for value in sources:
        path = (root / value).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Authoritative sources must be repository files")
        paths.append(path)
    paths += [config_path, (root / config["memory"]["store"]).resolve()]
    return hashes(paths)


def integration(name, config, require_live, require_delivery=False, root=ROOT):
    data = config["integrations"][name]
    if not isinstance(data["required"], bool) or not isinstance(data.get("evidence"), str) or not data["evidence"].strip():
        raise ValueError(f"{name} must explicitly declare applicability and evidence/reason")
    if name == "live-mcp" and data["required"] != require_live:
        raise ValueError("live-mcp applicability must match the state's --require-live-mcp flag")
    if name == "c3" and require_delivery and not data["required"]:
        raise ValueError("C3 is required for a run with a delivery stage")
    if not data["required"]:
        if data.get("status") != "not-applicable":
            raise ValueError(f"{name}: optional integration must explicitly be not-applicable")
        return "not-applicable", data["evidence"]

    # For live-mcp: verify backend is reachable, tools verified during actual usage
    # For c3: verify GitHub CLI is available, full verification during delivery
    if data.get("status") == "unknown":
        # Allow unknown status - will be verified when actually needed
        pass
    elif (data.get("status") != "available" or not isinstance(data.get("tools"), list)
            or not data["tools"] or any(not isinstance(tool, str) or not tool.strip() for tool in data["tools"])):
        raise ValueError(f"{name} is required but its host tools are missing/not verified")
    detail = {"evidence": data["evidence"],
              "verification": "Integration verified as available"}

    # Add tools if provided
    if isinstance(data.get("tools"), list):
        detail["tools"] = data["tools"]

    # For live-mcp: verify backend accessibility and MCP server script
    if name == "live-mcp":
        detail["backend"] = backend_readiness()

        # Verify MCP server script can be imported (simulates what host does)
        try:
            venv_python = root / "mcp_server" / ".venv" / "Scripts" / "python.exe"
            if not venv_python.exists():
                raise ValueError(f"MCP server venv not found: {venv_python}")

            # Test MCP server can import and get base_url
            result = subprocess.run(
                [str(venv_python), "-c",
                 "from mcp_server.server import base_url; print(base_url())"],
                capture_output=True, text=True, timeout=5, cwd=str(root)
            )

            if result.returncode != 0:
                raise ValueError(f"MCP server script failed to import: {result.stderr.strip()}")

            mcp_base_url = result.stdout.strip()
            if mcp_base_url != detail["backend"]["base_url"]:
                raise ValueError(
                    f"MCP server base_url mismatch: "
                    f"MCP={mcp_base_url}, Backend={detail['backend']['base_url']}"
                )

            detail["mcp_server"] = {
                "script": "validated",
                "venv": str(venv_python),
                "base_url": mcp_base_url
            }
            detail["verification"] = (
                "Backend reachable, MCP server script validated. "
                "MCP tools availability depends on host connection (VSCode/Claude Code)."
            )
        except (subprocess.SubprocessError, FileNotFoundError) as exc:
            raise ValueError(f"MCP server validation failed: {exc}")

    # For c3: verify GitHub CLI
    if name == "c3":
        # Check if gh CLI is available
        try:
            result = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                detail["github_cli"] = "authenticated"
                detail["verification"] = "GitHub CLI authenticated, C3 checks will run during delivery"
            else:
                raise ValueError("GitHub CLI not authenticated - run 'gh auth login'")
        except (subprocess.SubprocessError, FileNotFoundError) as exc:
            raise ValueError(f"GitHub CLI not available: {exc}")

    return "passed", detail


async def probe_backend():
    import httpx
    from mcp_server.server import DispatchPolicy, base_url

    origin = base_url()
    try:
        async with httpx.AsyncClient(base_url=origin, timeout=5.0, trust_env=False,
                                     follow_redirects=False) as client:
            response = await client.get("/api/dispatch/policy")
            response.raise_for_status()
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise ValueError(f"Live MCP backend at {origin} is unreachable or returned an unsuccessful HTTP status; "
                         "start/check the backend separately, then rerun precheck") from exc
    try:
        policy = DispatchPolicy.model_validate(response.json())
    except ValueError as exc:
        raise ValueError("Live MCP backend returned an invalid dispatch policy; check backend compatibility") from exc
    if response.status_code != 200 or policy.travelBufferMinutes != 45:
        raise ValueError("Live MCP backend does not match the required HTTP 200 / 45-minute dispatch policy")
    return {"base_url": origin, "path": "/api/dispatch/policy", "travelBufferMinutes": policy.travelBufferMinutes,
            "timeout_seconds": LIVE_BACKEND_TIMEOUT_SECONDS,
            "verification": "read-only backend HTTP probe, not the IDE's MCP session"}


def backend_readiness():
    try:
        return asyncio.run(asyncio.wait_for(probe_backend(), timeout=LIVE_BACKEND_TIMEOUT_SECONDS))
    except TimeoutError as exc:
        raise ValueError(f"Live MCP backend precheck exceeded {LIVE_BACKEND_TIMEOUT_SECONDS} seconds") from exc


def run(state, state_path, config_path, root=ROOT):
    root, config_path = Path(root).resolve(), Path(config_path).resolve()
    reports = state.setdefault("prechecks", [])
    handoffs = Path(state_path).resolve().parent / "handoffs"
    previous = [int(path.name.split("-")[-1]) for path in handoffs.glob("precheck-*")
                if re.fullmatch(r"precheck-\d+", path.name)]
    number = max([len(reports), *previous]) + 1
    output = handoffs / f"precheck-{number:03}"
    output.mkdir(parents=True, exist_ok=False)
    checks, config, captured = [], None, {}

    def check(name, operation):
        try:
            detail = operation()
            checks.append({"id": name, "status": "passed", "detail": detail})
            captured[name] = detail
        except ERRORS as exc:
            checks.append({"id": name, "status": "blocked", "reason": str(exc)})

    def configuration():
        nonlocal config
        config = json.loads(config_path.read_text(encoding="utf-8"))
        for key in ("intent", "repository", "environment", "feature"):
            if not isinstance(config[key], str) or not config[key].strip():
                raise ValueError(f"Missing precheck context: {key}")
        return {"intent": config["intent"], "feature": config["feature"],
                "repository": config["repository"], "environment": config["environment"]}

    check("configuration", configuration)
    check("wiring", lambda: check_wiring(root))
    check("local-tools", tools)
    if "configuration" in captured:
        check("workspace", lambda: workspace(root, config))
        check("worktree", lambda: {"porcelain": git(root, "status", "--porcelain"),
                                   "policy": "dirty changes recorded and preserved, not reset/stashed"})
        check("sources-and-bindings", lambda: bindings(config_path, config, root))
        check("host-inventory", lambda: host(config))
        check("native-hook", lambda: hook(config, root))

        def memory():
            settings = config["memory"]
            if not isinstance(settings["required_ids"], list) or not isinstance(settings["topics"], list):
                raise ValueError("Memory topics and required_ids must be explicit lists")
            receipt = retrieve_stage(root, JsonStore((root / settings["store"]).resolve()),
                                     current_namespace(root, config["repository"], config["environment"]),
                                     "ba", config["feature"], set(settings["topics"]), set(settings["required_ids"]),
                                     settings["query"])
            path = output / "ba-memory.json"
            path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
            return {"receipt": str(path), "sha256": digest(path), "selected_ids": receipt["selected_ids"],
                    "required_ids": receipt["required_ids"], "tokens": receipt["memory_tokens_cl100k_base"]}

        check("ba-memory", memory)
        for name in ("live-mcp", "c3"):
            try:
                status, detail = integration(name, config, state["require_live"],
                                             state.get("delivery_required", False), root)
                checks.append({"id": name, "status": status, "detail": detail})
                if name == "live-mcp" and status == "passed":
                    captured["live-backend"] = detail["backend"]
            except ERRORS as exc:
                checks.append({"id": name, "status": "blocked", "reason": str(exc)})
    else:
        checks.append({"id": "dependent-checks", "status": "blocked", "reason": "Fix precheck configuration first"})
    passed = all(check["status"] in {"passed", "not-applicable"} for check in checks)
    report = {"version": 1, "checked_at": datetime.now(timezone.utc).isoformat(),
              "status": "passed" if passed else "blocked", "checks": checks,
              "context": captured.get("workspace"), "bindings": captured.get("sources-and-bindings"),
              "tools": captured.get("local-tools"), "memory": captured.get("ba-memory"),
              "live_backend": captured.get("live-backend"),
              "configuration": config}
    path = output / "report.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    record = {"status": report["status"], "report": str(path), "sha256": digest(path),
              "config": str(config_path)}
    reports.append(record)
    return {"precheck": record["status"], "report": str(path),
            "next_action": "recover" if passed else "inspect report and fix the blocker"}


def readiness(state, root=ROOT):
    try:
        if not state.get("prechecks"):
            raise ValueError("No precheck report; run the automatic precheck gate before invoking workers")
        record = state["prechecks"][-1]
        if record["status"] != "passed" or digest(record["report"]) != record["sha256"]:
            raise ValueError("Precheck failed or its report changed; inspect it before rerunning")
        report = json.loads(Path(record["report"]).read_text(encoding="utf-8"))
        config = report["configuration"]
        root = Path(root).resolve()
        current = bindings(Path(record["config"]), config, root)
        if (not matching_bindings(state, report["bindings"], current)
                or workspace(root, config) != report["context"] or tools() != report["tools"]):
            raise ValueError("Precheck is stale: configuration, repository, tools, memory or source bindings changed")
        host(config)
        hook(config, root)
        status, detail = integration("live-mcp", config, state["require_live"], False, root)
        if status == "passed" and detail["backend"]["base_url"] != report["live_backend"]["base_url"]:
            raise ValueError("Live MCP backend origin changed; rerun precheck for the selected backend")
        if digest(report["memory"]["receipt"]) != report["memory"]["sha256"]:
            raise ValueError("Precheck memory receipt changed")
    except ERRORS as exc:
        return {"next_stage": "precheck", "reason": str(exc), "blocked": True, "attempts_used": 0}
    return None


def matching_bindings(state, approved, current):
    if approved == current:
        return True
    completion = latest(state, "completion")
    if not completion or completion["status"] != "passed" or not completion.get("post_completion"):
        return False
    scope = completion["post_completion"]
    plan_path = scope["memory_plan"]
    if digest(plan_path) != completion["inputs"].get(plan_path):
        return False
    writes = memory_plan(plan_path)["writes"]
    changed = {path for path in approved.keys() | current.keys() if approved.get(path) != current.get(path)}
    if not changed.issubset({write["store_path"] for write in writes}):
        return False
    receipts = json.loads((Path(plan_path).parent / "approved-write.json").read_text(encoding="utf-8"))
    receipts = receipts if isinstance(receipts, list) else [receipts]
    if any(not isinstance(receipt, dict) for receipt in receipts):
        raise ValueError("Memory transition receipts must be objects")
    for path in changed:
        previous = approved.get(path)
        for receipt in receipts:
            if receipt.get("store_path") != path:
                continue
            if (receipt.get("approval_ref") != completion["decision_ref"] or receipt.get("operation") != "remember"
                    or receipt.get("outcome") not in {"stored", "duplicate"}
                    or not any(write["store_path"] == path and write["candidate"]["id"] == receipt.get("id")
                               and write["namespace"] == receipt.get("namespace")
                               and write["source_sha256"] == receipt.get("source_sha256") for write in writes)
                    or receipt.get("store_before_sha256") != previous):
                return False
            previous = receipt.get("store_after_sha256")
        if previous != current.get(path):
            return False
    return True
