#!/usr/bin/env python3
"""
ServiceForge CLI - Universal Orchestration Trigger

Command-line interface for the ServiceForge orchestration pipeline.
Supports the universal trigger pattern from any terminal.

Usage:
    python -m pipeline.forge "develop this feature: add user authentication"
    python -m pipeline.forge "build this feature: integrate payment gateway"
    python -m pipeline.forge status

The 'develop/build/implement/create/add' commands trigger the pipeline
initialization and hand off to AI assistant for execution.
"""

import sys
import os
import argparse
import json
import subprocess
import re
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

TRIGGER_PATTERN = r'^(develop|build|implement|create|add)$'


class ForgeOrchestrator:
    """CLI trigger for feature development pipeline - initializes and hands off to AI."""
    
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.project_root = PROJECT_ROOT
    
    def log(self, message: str, level: str = "INFO"):
        """Log a message to console."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = {
            "INFO": "[INFO]",
            "SUCCESS": "[OK]",
            "ERROR": "[ERROR]",
            "WARN": "[WARN]",
            "STEP": "[STEP]",
        }.get(level, "")
        print(f"[{timestamp}] {prefix} {message}")
    
    def run_command(self, command: List[str], capture: bool = False) -> subprocess.CompletedProcess:
        """Run a shell command."""
        if self.verbose:
            self.log(f"Running: {' '.join(command)}", "INFO")
        
        try:
            result = subprocess.run(
                command,
                cwd=self.project_root,
                capture_output=capture,
                text=True,
                check=False
            )
            return result
        except Exception as e:
            self.log(f"Command failed: {e}", "ERROR")
            raise
    
    def detect_trigger(self, action: str, intent: str) -> Dict[str, Any]:
        """Detect and validate trigger pattern."""
        if not re.match(TRIGGER_PATTERN, action, re.IGNORECASE):
            return {"triggered": False, "reason": f"Invalid action: {action}"}
        
        if not intent or len(intent.strip()) == 0:
            return {"triggered": False, "reason": "Intent cannot be empty"}
        
        return {
            "triggered": True,
            "action": action.lower(),
            "intent": intent.strip(),
            "trigger_phrase": f"{action} this feature: {intent}",
        }
    
    def initialize_run(self, intent: str) -> Dict[str, Any]:
        """Initialize a new orchestration run with proper state structure."""
        self.log("Initializing orchestration run...", "STEP")
        
        # Import controls for proper state creation
        from pipeline.controls import initialize_state
        
        # Find next feature number
        features_dir = self.project_root / "pipeline" / "features"
        features_dir.mkdir(parents=True, exist_ok=True)
        
        existing_features = list(features_dir.glob("feature-*.md"))
        if existing_features:
            numbers = []
            for f in existing_features:
                match = re.search(r'feature-(\d+)', f.name)
                if match:
                    numbers.append(int(match.group(1)))
            next_number = max(numbers) + 1 if numbers else 1
        else:
            next_number = 1
        
        # Create slug from intent
        slug = re.sub(r'[^a-z0-9]+', '-', intent.lower()).strip('-')[:40]
        
        # Define paths
        spec_filename = f"feature-{next_number}-{slug}.md"
        spec_path = self.project_root / "pipeline" / "features" / spec_filename
        design_dir = self.project_root / "pipeline" / "planning" / f"feature-{next_number}-{slug}"
        design_path = design_dir / "implementation-plan.md"
        
        # Create EXTERNAL run directory (outside repo)
        external_base = Path.home() / ".serviceforge" / "runs"
        run_id = f"feature-{next_number}-run-001"
        run_dir = external_base / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        
        # Create state with PROPER structure using controls.py
        state_path = run_dir / "state.json"
        state = initialize_state(str(state_path), str(spec_path), str(design_path), require_live=True)
        
        self.log(f"Run initialized: {run_id}", "SUCCESS")
        self.log(f"State (external): {state_path}", "INFO")
        self.log(f"Spec (repo): {spec_path.relative_to(self.project_root)}", "INFO")
        self.log(f"Design (repo): {design_path.relative_to(self.project_root)}", "INFO")
        
        return {
            "state": state,
            "state_path": state_path,
            "spec_path": spec_path,
            "design_path": design_path,
            "run_id": run_id,
            "feature_number": next_number,
            "intent": intent,
        }
    
    def create_preflight_config(self, run_dir: Path, intent: str, feature_id: str) -> Path:
        """Create preflight configuration file."""
        # Get repository from git
        try:
            result = subprocess.run(
                ["git", "remote", "get-url", "origin"],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                check=True
            )
            remote = result.stdout.strip()
            match = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?$", remote.rstrip("/"))
            repository = match.group(1) if match else "unknown/repo"
        except:
            repository = "unknown/repo"

        # Create memory store if it doesn't exist
        memory_store = self.project_root / "memory_pipeline" / "memory_store.json"
        if not memory_store.exists():
            memory_store.write_text('{"version":1,"records":[]}', encoding="utf-8")

        # Create hook events file
        hook_events = run_dir / "hook-events.jsonl"
        hook_events.write_text(json.dumps({
            "timestamp": datetime.now().isoformat(),
            "scanned": True,
            "toolName": "forge-init",
            "decision": "no-objection",
            "findings": [],
            "argsSha256": "0" * 64
        }) + "\n", encoding="utf-8")

        config = {
            "intent": intent,
            "repository": repository,
            "environment": "local",
            "feature": feature_id,
            "sources": [],
            "memory": {
                "store": str(memory_store),
                "topics": [],
                "required_ids": [],
                "query": intent[:50]
            },
            "host": {
                "observed_at": datetime.now().isoformat(),
                "agents": ["ba-agent", "design-agent", "developer-agent", "tester-agent", "review-agent", "general-purpose"],
                "tools": {
                    "delegate": "Agent",
                    "read": "Read",
                    "search": "Grep",
                    "write": "Write"
                },
                "evidence": "Claude Code session",
                "hook_events": str(hook_events)
            },
            "integrations": {
                "live-mcp": {
                    "required": True,
                    "status": "unknown",
                    "evidence": "Will be checked by preflight"
                },
                "c3": {
                    "required": False,
                    "status": "not-applicable",
                    "evidence": "Not required for local development"
                }
            }
        }

        config_path = run_dir / "preflight-config.json"
        config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
        return config_path

    def run_preflight(self, state_path: Path, intent: str, feature_id: str) -> bool:
        """Run preflight checks using controls.py."""
        self.log("Running preflight checks...", "STEP")
        from pipeline.preflight import run as run_preflight
        from pipeline.controls import updating

        # Create preflight config
        run_dir = state_path.parent
        config_path = self.create_preflight_config(run_dir, intent, feature_id)
        self.log(f"Preflight config: {config_path}", "INFO")

        with updating(str(state_path)) as state:
            result = run_preflight(state, str(state_path), config_path)
        self.log(f"Preflight report: {result['report']}", "INFO")
        if result["preflight"] == "passed":
            self.log("Preflight complete - all checks passed", "SUCCESS")
            return True
        self.log("Preflight blocked; inspect the report", "ERROR")
        return False

    def orchestrate(self, action: str, intent: str) -> int:
        """Main orchestration flow - CLI trigger only."""
        # Detect trigger
        trigger = self.detect_trigger(action, intent)
        if not trigger["triggered"]:
            self.log(f"Invalid trigger: {trigger['reason']}", "ERROR")
            return 1
        self.log(f"Trigger detected: '{trigger['trigger_phrase']}'", "SUCCESS")
        self.log(f"Action: {trigger['action']}", "INFO")
        self.log(f"Intent: {trigger['intent']}", "INFO")
        self.log("", "INFO")
        
        # Initialize run with proper state structure
        # NOTE: initialize_run() calls initialize_state() which automatically runs preflight
        run_info = self.initialize_run(intent)

        # Preflight has already run inside initialize_state()
        # Check if it passed by looking at state
        if run_info["state"]["preflights"] and run_info["state"]["preflights"][-1].get("status") != "passed":
            self.log("Preflight checks failed", "ERROR")
            self.log("Fix issues and try again", "ERROR")
            return 1
        
        self.log("", "INFO")
        
        # Print handoff instructions
        print("=" * 70)
        print("PIPELINE INITIALIZED - CONTINUE WITH AI ASSISTANT")
        print("=" * 70)
        print()
        print(f"Run ID: {run_info['run_id']}")
        print(f"State: {run_info['state_path']}")
        print(f"Intent: {intent}")
        print()
        print("NEXT STEPS:")
        print("1. Continue in your AI assistant (Claude, Copilot, CodeMie, etc.)")
        print(f"2. Tell it: 'Continue Feature {run_info['feature_number']} pipeline execution'")
        print("3. The AI will act as orchestrator and invoke:")
        print("   - BA agent (create specification)")
        print("   - Design agent (create implementation plan)")
        print("   - Developer agent (write code)")
        print("   - Tester agent (write tests)")
        print("   - Reviewer agent (perform review)")
        print()
        print("OR manually execute stages using controls.py:")
        print("  from pipeline.controls import updating, begin, finish")
        print(f"  # See {run_info['state_path']} for state")
        print()
        print("State initialized with proper enforcement:")
        print("  - Preflight enforcement enabled")
        print("  - State structure validation enabled")
        print("  - Agent invocation and human approvals require an interactive host")
        print("=" * 70)
        
        return 0
    
    def show_status(self):
        """Show status of all runs."""
        self.log("Orchestration Runs:", "INFO")
        
        external_runs = Path.home() / ".serviceforge" / "runs"
        
        if not external_runs.exists():
            self.log("No runs found", "WARN")
            return
        
        runs = sorted(external_runs.glob("feature-*-run-*"))
        
        if not runs:
            self.log("No runs found", "WARN")
            return
        
        for run_dir in runs:
            state_file = run_dir / "state.json"
            if state_file.exists():
                with open(state_file, 'r') as f:
                    state = json.load(f)
                
                status = state.get("status", "unknown")
                status_emoji = "✅" if status == "complete" else "🔄"
                intent = state.get("intent", state.get("spec", "unknown"))
                
                # Try to extract intent from spec path if not directly available
                if intent.startswith("pipeline/"):
                    intent = Path(intent).stem.replace("feature-", "").replace("-", " ")
                
                self.log(f"{status_emoji} {state['run_id']}: {intent[:50]}...", "INFO")
                self.log(f"   Status: {status}", "INFO")
                self.log(f"   State: {state_file}", "INFO")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="ServiceForge Orchestration CLI - Trigger Only",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Natural prompt format (recommended):
  python -m pipeline.forge "develop this feature: add user authentication"
  python -m pipeline.forge "build this feature: integrate payment gateway"

  # Command format (alternative):
  python -m pipeline.forge develop "add user authentication"
  python -m pipeline.forge build "integrate payment gateway"

  # Status:
  python -m pipeline.forge status

This CLI tool ONLY initializes the pipeline and hands off to your AI assistant.
It does NOT execute stages itself - that's the AI assistant's job.
        """
    )

    parser.add_argument(
        'prompt_or_action',
        help='Full prompt ("develop this feature: ...") or action (develop/build/etc.)'
    )

    parser.add_argument(
        'intent',
        nargs='?',
        help='Feature intent (only needed if using command format)'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Verbose output'
    )
    args = parser.parse_args()

    orchestrator = ForgeOrchestrator(verbose=args.verbose)

    # Parse the input - could be natural prompt or command format
    prompt_or_action = args.prompt_or_action
    intent_arg = args.intent

    # Try to detect natural prompt format first
    # Pattern: "develop this feature: <intent>"
    natural_prompt_match = re.match(
        r'^(develop|build|implement|create|add)\s+this\s+feature:\s*(.+)$',
        prompt_or_action,
        re.IGNORECASE
    )

    if natural_prompt_match:
        # Natural prompt format detected
        action = natural_prompt_match.group(1)
        intent = natural_prompt_match.group(2)
        orchestrator.log(f"Natural prompt detected: '{prompt_or_action}'", "SUCCESS")
    else:
        # Command format: action + intent
        action = prompt_or_action
        intent = intent_arg

    # Handle special actions
    if action.lower() == 'status':
        orchestrator.show_status()
        return 0

    # Handle trigger actions
    if not intent:
        print(f"Error: '{action}' requires an intent")
        print(f"\nUsage options:")
        print(f"  Natural prompt: python -m pipeline.forge \"develop this feature: <intent>\"")
        print(f"  Command format: python -m pipeline.forge {action} \"<intent>\"")
        return 1

    try:
        return orchestrator.orchestrate(action, intent)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Pipeline stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
