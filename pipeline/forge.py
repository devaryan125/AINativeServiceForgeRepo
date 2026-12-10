#!/usr/bin/env python3
"""
ServiceForge CLI - Universal Orchestration Trigger

Command-line interface for the ServiceForge orchestration pipeline.
Supports the universal trigger pattern from any terminal.

Usage:
    python -m pipeline.forge develop "add user authentication"
    python -m pipeline.forge build "integrate payment gateway"
    python -m pipeline.forge status
    python -m pipeline.forge resume <run-id>

The 'develop/build/implement/create/add' commands trigger the full
orchestration pipeline with human approval gates.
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
    """Main orchestrator for CLI-driven feature development."""
    
    def __init__(self, verbose: bool = False, non_interactive: bool = False):
        self.verbose = verbose
        self.non_interactive = non_interactive
        self.project_root = PROJECT_ROOT
        self.runs_dir = self.project_root / "pipeline" / "runs"
        self.runs_dir.mkdir(parents=True, exist_ok=True)
    
    def log(self, message: str, level: str = "INFO"):
        """Log a message to console."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = {
            "INFO": "[INFO]",
            "SUCCESS": "[OK]",
            "ERROR": "[ERROR]",
            "WARN": "[WARN]",
            "STEP": "[STEP]",
            "WAIT": "[WAIT]",
            "APPROVE": "[APPROVAL]",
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
    
    def request_approval(self, stage: str, artifacts: Dict[str, Any]) -> bool:
        """Request human approval at a gate."""
        if self.non_interactive:
            self.log(f"Non-interactive mode: auto-approving {stage}", "WARN")
            return True
        
        self.log(f"{stage.upper()} APPROVAL REQUIRED", "APPROVE")
        print("\n" + "="*60)
        
        for key, value in artifacts.items():
            print(f"\n{key}:")
            print(f"  {value}")
        
        print("\n" + "="*60)
        
        while True:
            response = input(f"\nApprove {stage}? (yes/no/change): ").strip().lower()
            if response in ['yes', 'y']:
                self.log(f"{stage} approved", "SUCCESS")
                return True
            elif response in ['no', 'n']:
                self.log(f"{stage} rejected", "ERROR")
                return False
            elif response in ['change', 'c']:
                self.log(f"{stage} - changes requested", "WARN")
                return False
            else:
                print("Please enter 'yes', 'no', or 'change'")
    
    def initialize_run(self, intent: str) -> Dict[str, Any]:
        """Initialize a new orchestration run."""
        self.log("Initializing orchestration run...", "STEP")
        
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
        
        # Create run directory
        run_id = f"feature-{next_number}-run-001"
        run_dir = self.runs_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        
        # Create state
        state = {
            "run_id": run_id,
            "feature_number": next_number,
            "intent": intent,
            "created_at": datetime.now().isoformat(),
            "current_stage": "init",
            "stages": {},
            "approvals": {},
            "run_dir": str(run_dir),
        }
        
        state_file = run_dir / "state.json"
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=2)
        
        self.log(f"Run initialized: {run_id}", "SUCCESS")
        return state
    
    def run_preflight(self, state: Dict[str, Any]) -> bool:
        """Run preflight checks."""
        self.log("Running preflight checks...", "STEP")
        
        run_dir = Path(state["run_dir"])
        preflight_dir = run_dir / "handoffs" / "preflight-001"
        preflight_dir.mkdir(parents=True, exist_ok=True)
        
        # Check if controls module exists
        controls_check = self.run_command(
            [sys.executable, "-m", "pipeline.controls", "wiring"],
            capture=True
        )
        
        if controls_check.returncode != 0:
            self.log("Pipeline controls not available", "ERROR")
            return False
        
        # Check if memory pipeline exists
        memory_check = self.run_command(
            [sys.executable, "-m", "memory_pipeline.pipeline_step", "--help"],
            capture=True
        )
        
        # Create preflight report
        report = {
            "timestamp": datetime.now().isoformat(),
            "controls_available": controls_check.returncode == 0,
            "memory_available": memory_check.returncode == 0,
            "project_root": str(self.project_root),
            "run_dir": state["run_dir"],
        }
        
        with open(preflight_dir / "report.json", 'w') as f:
            json.dump(report, f, indent=2)
        
        self.log("Preflight complete", "SUCCESS")
        return True
    
    def run_ba_stage(self, state: Dict[str, Any]) -> Optional[Path]:
        """Run BA agent to create specification."""
        self.log("BA STAGE: Creating feature specification...", "STEP")
        
        feature_num = state["feature_number"]
        intent = state["intent"]
        
        # Create slug from intent
        slug = re.sub(r'[^a-z0-9]+', '-', intent.lower()).strip('-')[:40]
        spec_filename = f"feature-{feature_num}-{slug}.md"
        spec_path = self.project_root / "pipeline" / "features" / spec_filename
        
        self.log(f"Spec will be created at: {spec_path.name}", "INFO")
        
        if self.non_interactive:
            self.log("Non-interactive mode: BA stage requires manual spec creation", "WARN")
            self.log(f"Please create spec at: {spec_path}", "WARN")
            return None
        
        self.log("", "INFO")
        self.log("The BA agent needs to create a feature specification.", "INFO")
        self.log("", "INFO")
        self.log("OPTIONS:", "INFO")
        self.log("1. Use an AI assistant (Claude, Copilot, etc.) to generate the spec", "INFO")
        self.log("2. Manually create the spec file", "INFO")
        self.log("3. Skip for now and resume later", "INFO")
        self.log("", "INFO")
        
        choice = input("Enter choice (1/2/3): ").strip()
        
        if choice == "1":
            self.log("Please use your AI assistant to create the spec.", "INFO")
            self.log(f"Prompt: 'Act as BA agent and create spec for: {intent}'", "INFO")
            self.log(f"Save output to: {spec_path}", "INFO")
            input("\nPress Enter when spec is created...")
        elif choice == "2":
            self.log(f"Please manually create: {spec_path}", "INFO")
            input("\nPress Enter when spec is created...")
        else:
            self.log("BA stage skipped - resume later", "WARN")
            return None
        
        if spec_path.exists():
            self.log(f"Spec created: {spec_path.name}", "SUCCESS")
            return spec_path
        else:
            self.log("Spec file not found", "ERROR")
            return None
    
    def run_design_stage(self, state: Dict[str, Any], spec_path: Path) -> Optional[Path]:
        """Run design stage to create implementation plan."""
        self.log("DESIGN STAGE: Creating implementation plan...", "STEP")
        
        feature_num = state["feature_number"]
        slug = spec_path.stem.replace(f"feature-{feature_num}-", "")
        
        design_dir = self.project_root / "pipeline" / "planning" / f"feature-{feature_num}-{slug}"
        design_dir.mkdir(parents=True, exist_ok=True)
        design_path = design_dir / "implementation-plan.md"
        
        self.log(f"Design will be created at: {design_path.relative_to(self.project_root)}", "INFO")
        
        if self.non_interactive:
            self.log("Non-interactive mode: Design stage requires manual plan creation", "WARN")
            return None
        
        self.log("", "INFO")
        self.log("OPTIONS:", "INFO")
        self.log("1. Use an AI assistant to generate the design", "INFO")
        self.log("2. Manually create the design file", "INFO")
        self.log("3. Skip for now", "INFO")
        self.log("", "INFO")
        
        choice = input("Enter choice (1/2/3): ").strip()
        
        if choice == "1":
            self.log("Please use your AI assistant to create the design.", "INFO")
            self.log(f"Prompt: 'Act as design agent and create implementation plan for spec: {spec_path}'", "INFO")
            self.log(f"Save output to: {design_path}", "INFO")
            input("\nPress Enter when design is created...")
        elif choice == "2":
            self.log(f"Please manually create: {design_path}", "INFO")
            input("\nPress Enter when design is created...")
        else:
            self.log("Design stage skipped", "WARN")
            return None
        
        if design_path.exists():
            self.log(f"Design created: {design_path.relative_to(self.project_root)}", "SUCCESS")
            return design_path
        else:
            self.log("Design file not found", "ERROR")
            return None
    
    def run_developer_stage(self, state: Dict[str, Any], spec_path: Path, design_path: Path) -> bool:
        """Run developer stage to implement the feature."""
        self.log("DEVELOPER STAGE: Implementing feature...", "STEP")
        
        if self.non_interactive:
            self.log("Non-interactive mode: Developer stage requires AI assistant", "WARN")
            return False
        
        self.log("", "INFO")
        self.log("Use your AI assistant to implement the feature.", "INFO")
        self.log(f"Spec: {spec_path.relative_to(self.project_root)}", "INFO")
        self.log(f"Design: {design_path.relative_to(self.project_root)}", "INFO")
        self.log("", "INFO")
        self.log("Prompt: 'Act as developer agent and implement the feature per spec and design'", "INFO")
        
        input("\nPress Enter when implementation is complete...")
        
        self.log("Developer stage complete (manual confirmation)", "SUCCESS")
        return True
    
    def run_tester_stage(self, state: Dict[str, Any]) -> bool:
        """Run tester stage to verify implementation."""
        self.log("TESTER STAGE: Verifying implementation...", "STEP")
        
        if self.non_interactive:
            self.log("Non-interactive mode: Tester stage requires AI assistant", "WARN")
            return False
        
        self.log("", "INFO")
        self.log("Use your AI assistant to write and run tests.", "INFO")
        self.log("Prompt: 'Act as tester agent and verify the implementation'", "INFO")
        
        input("\nPress Enter when testing is complete...")
        
        self.log("Tester stage complete (manual confirmation)", "SUCCESS")
        return True
    
    def run_reviewer_stage(self, state: Dict[str, Any]) -> bool:
        """Run reviewer stage for independent review."""
        self.log("REVIEWER STAGE: Performing independent review...", "STEP")
        
        if self.non_interactive:
            self.log("Non-interactive mode: Reviewer stage requires AI assistant", "WARN")
            return False
        
        self.log("", "INFO")
        self.log("Use your AI assistant to perform independent review.", "INFO")
        self.log("Prompt: 'Act as reviewer agent and review the implementation'", "INFO")
        
        input("\nPress Enter when review is complete...")
        
        self.log("Reviewer stage complete (manual confirmation)", "SUCCESS")
        return True
    
    def finalize_run(self, state: Dict[str, Any]):
        """Finalize the orchestration run."""
        self.log("Finalizing run...", "STEP")
        
        state["completed_at"] = datetime.now().isoformat()
        state["current_stage"] = "done"
        
        state_file = Path(state["run_dir"]) / "state.json"
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=2)
        
        self.log(f"Run complete: {state['run_id']}", "SUCCESS")
        self.log(f"Evidence saved in: {state['run_dir']}", "INFO")
    
    def orchestrate(self, action: str, intent: str) -> int:
        """Main orchestration flow."""
        # Detect trigger
        trigger = self.detect_trigger(action, intent)
        if not trigger["triggered"]:
            self.log(f"Invalid trigger: {trigger['reason']}", "ERROR")
            return 1
        
        self.log(f"Trigger detected: '{trigger['trigger_phrase']}'", "SUCCESS")
        self.log(f"Action: {trigger['action']}", "INFO")
        self.log(f"Intent: {trigger['intent']}", "INFO")
        self.log("", "INFO")
        self.log("Loading orchestration pipeline...", "STEP")
        self.log("Acting as ORCHESTRATOR (not code writer)", "INFO")
        self.log("", "INFO")
        
        # Initialize run
        state = self.initialize_run(intent)
        
        # Stage 1: Preflight
        if not self.run_preflight(state):
            self.log("Preflight failed", "ERROR")
            return 1
        
        state["stages"]["preflight"] = {"status": "complete"}
        
        # Stage 2: BA
        spec_path = self.run_ba_stage(state)
        if not spec_path:
            self.log("BA stage incomplete - save state and resume later", "WARN")
            self.log(f"Resume with: python -m pipeline.forge resume {state['run_id']}", "INFO")
            return 0
        
        state["stages"]["ba"] = {"status": "complete", "spec": str(spec_path)}
        
        # Gate 1: Spec Approval
        spec_artifacts = {
            "Spec File": spec_path.name,
            "Intent": intent,
            "Location": str(spec_path.relative_to(self.project_root)),
        }
        
        if not self.request_approval("SPEC", spec_artifacts):
            self.log("Spec not approved - fix and resume", "ERROR")
            return 1
        
        state["approvals"]["spec"] = {"approved": True, "timestamp": datetime.now().isoformat()}
        
        # Stage 3: Design
        design_path = self.run_design_stage(state, spec_path)
        if not design_path:
            self.log("Design stage incomplete", "WARN")
            return 0
        
        state["stages"]["design"] = {"status": "complete", "design": str(design_path)}
        
        # Gate 2: Design Approval
        design_artifacts = {
            "Design File": design_path.name,
            "Spec": spec_path.name,
            "Location": str(design_path.relative_to(self.project_root)),
        }
        
        if not self.request_approval("DESIGN", design_artifacts):
            self.log("Design not approved - fix and resume", "ERROR")
            return 1
        
        state["approvals"]["design"] = {"approved": True, "timestamp": datetime.now().isoformat()}
        
        # Stage 4: Developer
        if not self.run_developer_stage(state, spec_path, design_path):
            self.log("Developer stage incomplete", "WARN")
            return 0
        
        state["stages"]["developer"] = {"status": "complete"}
        
        # Stage 5: Tester
        if not self.run_tester_stage(state):
            self.log("Tester stage incomplete", "WARN")
            return 0
        
        state["stages"]["tester"] = {"status": "complete"}
        
        # Stage 6: Reviewer
        if not self.run_reviewer_stage(state):
            self.log("Reviewer stage incomplete", "WARN")
            return 0
        
        state["stages"]["reviewer"] = {"status": "complete"}
        
        # Gate 3: Completion Decision
        completion_artifacts = {
            "Feature": state['intent'],
            "Spec": spec_path.name,
            "Design": design_path.name,
            "Implementation": "Complete (manual confirmation)",
            "Tests": "Complete (manual confirmation)",
            "Review": "Complete (manual confirmation)",
        }
        
        if not self.request_approval("COMPLETION (Ship/No-Ship)", completion_artifacts):
            self.log("Feature not approved for shipping", "ERROR")
            return 1
        
        state["approvals"]["completion"] = {"approved": True, "timestamp": datetime.now().isoformat()}
        
        # Finalize
        self.finalize_run(state)
        
        self.log("", "INFO")
        self.log("🎉 Feature development complete!", "SUCCESS")
        self.log("", "INFO")
        self.log("Next steps:", "INFO")
        self.log("1. Create GitHub PR", "INFO")
        self.log("2. Publish review", "INFO")
        self.log("3. Write memory", "INFO")
        
        return 0
    
    def show_status(self):
        """Show status of all runs."""
        self.log("Orchestration Runs:", "INFO")
        
        if not self.runs_dir.exists():
            self.log("No runs found", "WARN")
            return
        
        runs = sorted(self.runs_dir.glob("feature-*-run-*"))
        
        if not runs:
            self.log("No runs found", "WARN")
            return
        
        for run_dir in runs:
            state_file = run_dir / "state.json"
            if state_file.exists():
                with open(state_file, 'r') as f:
                    state = json.load(f)
                
                status_emoji = "✅" if state.get("current_stage") == "done" else "🔄"
                self.log(f"{status_emoji} {state['run_id']}: {state['intent'][:50]}...", "INFO")
                self.log(f"   Stage: {state.get('current_stage', 'unknown')}", "INFO")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="ServiceForge Orchestration CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Natural prompt format (recommended):
  python -m pipeline.forge "develop this feature: add user authentication"
  python -m pipeline.forge "build this feature: integrate payment gateway"

  # Command format (alternative):
  python -m pipeline.forge develop "add user authentication"
  python -m pipeline.forge build "integrate payment gateway"

  # Other commands:
  python -m pipeline.forge status
  python -m pipeline.forge resume feature-5-run-001

The natural prompt format matches the conversational AI trigger exactly.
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
    
    parser.add_argument(
        '--non-interactive',
        action='store_true',
        help='Non-interactive mode (auto-approve gates, for CI/CD)'
    )

    args = parser.parse_args()

    orchestrator = ForgeOrchestrator(
        verbose=args.verbose,
        non_interactive=args.non_interactive
    )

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

    if action.lower() == 'resume':
        if not intent:
            print("Error: resume requires a run-id")
            return 1
        orchestrator.log("Resume not yet implemented", "ERROR")
        return 1

    # Handle trigger actions
    if not intent:
        print(f"Error: '{action}' requires an intent")
        print(f"\nUsage options:")
        print(f"  Natural prompt: python -m pipeline.forge \"develop this feature: <intent>\"")
        print(f"  Command format: python -m pipeline.forge {action} \"<intent>\"")
        return 1

    return orchestrator.orchestrate(action, intent)


if __name__ == "__main__":
    sys.exit(main())
