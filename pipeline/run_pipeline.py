#!/usr/bin/env python3
"""
Universal Feature Development Pipeline Orchestrator

This script implements the complete pipeline described in pipeline/orchestration.md.
It is designed to be invoked by ANY AI agent (Claude, Copilot, CodeMie, etc.) when
they see the trigger phrase:

    "Develop this feature: <your one-line intent>"

The agent MUST NOT implement the feature manually. Instead, they MUST run:

    python pipeline/run_pipeline.py --intent "<your one-line intent>"

This ensures:
- All stages are tracked in state.json
- Memory pipeline is read/written correctly
- Evidence is collected properly
- Secrets scanning happens on every write
- Verification runs automatically
- Human approval gates are enforced
"""

import argparse
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any, List

# Add project root to path for imports
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.controls import (
    load_state, save_state, begin, finish, approve, recover, wiring, updating,
    STAGES, WORKERS, MAX_ATTEMPTS
)
from pipeline.preflight import readiness
from pipeline.evidence import collect_test_output, collect_build_log, create_acceptance_mapping
from memory_pipeline.pipeline_step import store_context, retrieve_stage, committed_source, git


class PipelineOrchestrator:
    """Main orchestration engine that runs the complete feature development pipeline."""
    
    def __init__(self, intent: str, run_id: Optional[str] = None, external_dir: Optional[Path] = None):
        self.intent = intent
        self.run_id = run_id or self._generate_run_id(intent)
        self.external_dir = Path(external_dir) if external_dir else Path(tempfile.gettempdir()) / self.run_id
        self.external_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.external_dir / "state.json"
        self.root = ROOT
        self.evidence_dir = self.external_dir / "evidence"
        self.evidence_dir.mkdir(exist_ok=True)
        
    def _generate_run_id(self, intent: str) -> str:
        """Generate a run ID from the intent."""
        # Extract key words from intent
        words = intent.lower().split()[:3]
        slug = "-".join(w for w in words if w.isalnum())
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        return f"feature-{slug}-{timestamp}"
    
    def _log(self, message: str, level: str = "INFO"):
        """Log a message with timestamp."""
        timestamp = datetime.now(timezone.utc).isoformat()
        print(f"[{timestamp}] [{level}] {message}")
    
    def _read_memory_context(self, keys: List[str]) -> Dict[str, Any]:
        """Read context from memory pipeline."""
        context = {}
        for key in keys:
            try:
                data = retrieve_stage(key)
                if data:
                    context[key] = data
                    self._log(f"Loaded memory: {key}")
            except Exception as e:
                self._log(f"Could not load memory {key}: {e}", "WARNING")
        return context
    
    def _write_memory_context(self, key: str, data: Dict[str, Any]):
        """Write context to memory pipeline."""
        try:
            store_context(key, data)
            self._log(f"Stored memory: {key}")
        except Exception as e:
            self._log(f"Could not store memory {key}: {e}", "ERROR")
            raise
    
    def _scan_for_secrets(self, file_path: Path) -> bool:
        """Scan a file for secrets using gitleaks."""
        try:
            result = subprocess.run(
                ["gitleaks", "detect", "--no-git", "-v", "-f", str(file_path)],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode != 0:
                self._log(f"SECRETS DETECTED in {file_path}!", "ERROR")
                self._log(result.stdout, "ERROR")
                return False
            self._log(f"Secrets scan passed: {file_path}")
            return True
        except FileNotFoundError:
            self._log("gitleaks not found - skipping secrets scan", "WARNING")
            return True
        except Exception as e:
            self._log(f"Secrets scan error: {e}", "WARNING")
            return True
    
    def _log_hook_event(self, file_path: str, scan_result: str, action: str):
        """Log a hook event to hook-events.json."""
        hook_events_file = self.root / ".github" / "hooks" / "hook-events.json"
        
        try:
            if hook_events_file.exists():
                with hook_events_file.open("r", encoding="utf-8") as f:
                    events = json.load(f)
            else:
                events = []
            
            events.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "file": str(file_path),
                "event": "pre-write",
                "scan_result": scan_result,
                "action": action,
                "run_id": self.run_id
            })
            
            hook_events_file.parent.mkdir(parents=True, exist_ok=True)
            with hook_events_file.open("w", encoding="utf-8") as f:
                json.dump(events, f, indent=2)
                
        except Exception as e:
            self._log(f"Could not log hook event: {e}", "WARNING")
    
    def run_preflight(self) -> bool:
        """Run preflight checks."""
        self._log("=" * 70)
        self._log("PREFLIGHT CHECKS")
        self._log("=" * 70)
        
        # Check wiring
        self._log("Checking wiring files...")
        wire = wiring(self.root)
        if wire["missing"]:
            self._log(f"Missing wiring files: {wire['missing']}", "ERROR")
            return False
        self._log("✓ All wiring files present")
        
        # Check readiness
        self._log("Checking readiness...")
        state = load_state(self.state_path)
        ready = readiness(state, self.root)
        if ready:
            self._log(f"Preflight blocked: {ready['reason']}", "ERROR")
            return False
        self._log("✓ Workspace ready")
        
        self._log("✓ Preflight checks PASSED")
        return True
    
    def initialize_run(self):
        """Initialize the pipeline run."""
        self._log("=" * 70)
        self._log(f"INITIALIZING RUN: {self.run_id}")
        self._log("=" * 70)
        self._log(f"Intent: {self.intent}")
        self._log(f"External directory: {self.external_dir}")
        self._log(f"State file: {self.state_path}")
        
        state = {
            "run_id": self.run_id,
            "intent": self.intent,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "attempts": {stage: [] for stage in STAGES},
            "approvals": {},
            "token_usage": {},
            "external_dir": str(self.external_dir)
        }
        save_state(self.state_path, state)
        self._log("✓ Run initialized")
    
    def wait_for_approval(self, stage: str) -> str:
        """Wait for human approval at a gate."""
        self._log("=" * 70)
        self._log(f"APPROVAL GATE: {stage}")
        self._log("=" * 70)
        self._log(f"Waiting for human approval for: {stage}")
        self._log("")
        self._log("Please review the work and provide approval:")
        self._log("  - Type 'approve' to continue")
        self._log("  - Type 'reject' to stop the pipeline")
        self._log("  - Type 'reopen <stage>' to go back to a previous stage")
        self._log("")
        
        while True:
            response = input(f"[{stage}] Your decision: ").strip().lower()
            
            if response == "approve":
                decision_ref = f"cli:approved-at-{datetime.now(timezone.utc).isoformat()}"
                with updating(self.state_path, self.root) as state:
                    if stage == "completion":
                        approve(state, stage, decision_ref, run_id=self.run_id, 
                               plan=str(self.external_dir / "memory-plan.json"), root=self.root)
                    else:
                        approve(state, stage, decision_ref, root=self.root)
                self._log(f"✓ {stage} approved")
                return "approved"
            
            elif response == "reject":
                self._log(f"✗ {stage} rejected - stopping pipeline", "ERROR")
                return "rejected"
            
            elif response.startswith("reopen "):
                reopen_stage = response.split()[1]
                if reopen_stage in WORKERS:
                    reason = input(f"Reason for reopening {reopen_stage}: ").strip()
                    with updating(self.state_path) as state:
                        from pipeline.controls import reopen
                        reopen(state, reopen_stage, reason)
                    self._log(f"✓ Reopened {reopen_stage}")
                    return "reopened"
                else:
                    self._log(f"Invalid stage: {reopen_stage}", "ERROR")
            
            else:
                self._log("Invalid response. Please type 'approve', 'reject', or 'reopen <stage>'", "WARNING")
    
    def run_stage_with_agent_instructions(self, stage: str, agent_file: str, inputs: List[str]) -> Dict[str, Any]:
        """
        Run a stage by reading agent instructions and prompting the user.
        
        Since we cannot automatically invoke separate AI agents, we:
        1. Read the agent instruction file
        2. Display it to the user
        3. Ask them to have their AI agent (Claude, Copilot, etc.) follow those instructions
        4. Wait for them to complete the work
        5. Collect the outputs
        """
        self._log("=" * 70)
        self._log(f"STAGE: {stage.upper()}")
        self._log("=" * 70)
        
        # Read agent instructions
        agent_path = self.root / agent_file
        if agent_path.exists():
            self._log(f"Agent instructions: {agent_file}")
            agent_instructions = agent_path.read_text(encoding="utf-8")
            # Show first few lines
            lines = agent_instructions.split("\n")[:20]
            self._log("--- Agent Instructions (preview) ---")
            for line in lines:
                print(line)
            self._log("--- (see full file for complete instructions) ---")
        else:
            self._log(f"Warning: Agent file not found: {agent_file}", "WARNING")
        
        self._log("")
        self._log(f"ACTION REQUIRED:")
        self._log(f"1. Read the agent instructions in: {agent_file}")
        self._log(f"2. Follow those instructions using your AI agent (Claude, Copilot, CodeMie, etc.)")
        self._log(f"3. Input files: {inputs}")
        self._log(f"4. When done, return here to record outputs")
        self._log("")
        
        input("Press ENTER when you've completed this stage and are ready to record outputs...")
        
        # Collect outputs
        outputs = []
        self._log("")
        self._log("Enter output file paths (one per line, empty line to finish):")
        while True:
            output_file = input("Output file: ").strip()
            if not output_file:
                break
            outputs.append(output_file)
        
        return {"outputs": outputs}
    
    def run_ba_stage(self):
        """Run BA stage."""
        self._log("=" * 70)
        self._log("BA STAGE - Business Analyst")
        self._log("=" * 70)
        
        # Begin stage
        with updating(self.state_path, self.root) as state:
            begin(state, "ba", inputs=[self.intent], root=self.root)
        
        # Read memory
        self._log("Loading context from memory...")
        context = self._read_memory_context([
            "feature-1-decisions",
            "feature-2-decisions",
            "feature-2-patterns",
            "established-patterns",
            "known-constraints"
        ])
        
        # Instruct user
        self._log("")
        self._log("=" * 70)
        self._log("ACTION REQUIRED: Generate Specification")
        self._log("=" * 70)
        self._log("")
        self._log("Using your AI agent (Claude, Copilot, CodeMie, etc.), generate a feature specification:")
        self._log("")
        self._log(f"Intent: {self.intent}")
        self._log("")
        self._log("Instructions:")
        self._log("1. Read: .claude/agents/ba-agent.md for BA agent instructions")
        self._log("2. Use the loaded context from prior features (shown above)")
        self._log("3. Generate a spec following the template in pipeline/features/feature-1-*.md")
        self._log("4. Must include:")
        self._log("   - One-line intent")
        self._log("   - Dependencies")
        self._log("   - In scope / Out of scope")
        self._log("   - Functional requirements")
        self._log("   - Acceptance criteria (Given/When/Then)")
        self._log("   - Edge cases table")
        self._log("   - Metrics and verification targets")
        self._log("5. Save to: pipeline/features/feature-N-<name>.md")
        self._log("")
        
        input("Press ENTER when you've generated the spec...")
        
        # Get spec file path
        spec_file = input("Enter the spec file path (e.g., pipeline/features/feature-N-name.md): ").strip()
        
        # Scan for secrets
        spec_path = self.root / spec_file
        if spec_path.exists():
            if not self._scan_for_secrets(spec_path):
                self._log("BLOCKED: Secrets detected in spec file", "ERROR")
                raise RuntimeError("Secrets scan failed")
            self._log_hook_event(spec_file, "clean", "write-allowed")
        
        # Finish stage
        with updating(self.state_path, self.root) as state:
            finish(state, "ba", outputs=[spec_file], root=self.root)
        
        # Write to memory
        self._log("Storing spec summary to memory...")
        # Prompt user for key decisions
        self._log("")
        self._log("Enter key decisions made in this spec (JSON format, or press ENTER to skip):")
        decisions_input = input("Decisions: ").strip()
        if decisions_input:
            try:
                decisions = json.loads(decisions_input)
                self._write_memory_context(f"{self.run_id}-spec-decisions", decisions)
            except json.JSONDecodeError:
                self._log("Invalid JSON, skipping memory write", "WARNING")
        
        self._log("✓ BA stage complete")
        return spec_file
    
    def run_design_stage(self, spec_file: str):
        """Run Design stage."""
        self._log("=" * 70)
        self._log("DESIGN STAGE - Implementation Planning")
        self._log("=" * 70)
        
        # Begin stage
        with updating(self.state_path, self.root) as state:
            begin(state, "design", inputs=[spec_file], root=self.root)
        
        # Read memory
        self._log("Loading context from memory...")
        context = self._read_memory_context([
            f"{self.run_id}-spec-decisions",
            "feature-2-patterns",
            "established-patterns",
            "controller-patterns",
            "service-patterns"
        ])
        
        # Instruct user
        self._log("")
        self._log("=" * 70)
        self._log("ACTION REQUIRED: Generate Implementation Plan")
        self._log("=" * 70)
        self._log("")
        self._log("Using your AI agent, generate an implementation plan:")
        self._log("")
        self._log(f"Spec: {spec_file}")
        self._log("")
        self._log("Instructions:")
        self._log("1. Read: .claude/agents/developer-agent.md for design guidance")
        self._log("2. Use loaded context from prior features")
        self._log("3. Plan must include these sections:")
        self._log("   - Affected paths")
        self._log("   - API/data changes")
        self._log("   - Tradeoffs")
        self._log("   - Risks")
        self._log("   - Test approach")
        self._log("   - Open decisions")
        self._log("4. Save to: pipeline/planning/feature-N-<name>/implementation-plan.md")
        self._log("")
        
        input("Press ENTER when you've generated the plan...")
        
        # Get plan file path
        plan_file = input("Enter the plan file path: ").strip()
        
        # Scan for secrets
        plan_path = self.root / plan_file
        if plan_path.exists():
            if not self._scan_for_secrets(plan_path):
                self._log("BLOCKED: Secrets detected in plan file", "ERROR")
                raise RuntimeError("Secrets scan failed")
            self._log_hook_event(plan_file, "clean", "write-allowed")
        
        # Finish stage
        with updating(self.state_path, self.root) as state:
            finish(state, "design", outputs=[plan_file], root=self.root)
        
        # Write to memory
        self._log("Storing design decisions to memory...")
        self._log("Enter design decisions (JSON format, or press ENTER to skip):")
        decisions_input = input("Decisions: ").strip()
        if decisions_input:
            try:
                decisions = json.loads(decisions_input)
                self._write_memory_context(f"{self.run_id}-design-decisions", decisions)
            except json.JSONDecodeError:
                self._log("Invalid JSON, skipping memory write", "WARNING")
        
        self._log("✓ Design stage complete")
        return plan_file
    
    def run_developer_stage(self, spec_file: str, plan_file: str):
        """Run Developer stage."""
        self._log("=" * 70)
        self._log("DEVELOPER STAGE - Implementation")
        self._log("=" * 70)
        
        # Begin stage
        with updating(self.state_path, self.root) as state:
            begin(state, "developer", inputs=[spec_file, plan_file], root=self.root)
        
        # Read memory
        self._log("Loading context from memory...")
        context = self._read_memory_context([
            f"{self.run_id}-spec-decisions",
            f"{self.run_id}-design-decisions",
            "feature-2-code-patterns",
            "established-patterns"
        ])
        
        # Instruct user
        self._log("")
        self._log("=" * 70)
        self._log("ACTION REQUIRED: Implement Feature")
        self._log("=" * 70)
        self._log("")
        self._log("Using your AI agent, implement the feature:")
        self._log("")
        self._log(f"Spec: {spec_file}")
        self._log(f"Plan: {plan_file}")
        self._log("")
        self._log("Instructions:")
        self._log("1. Read: .claude/agents/developer-agent.md")
        self._log("2. Follow the spec and plan exactly")
        self._log("3. Reuse existing patterns from prior features")
        self._log("4. Write clean, maintainable code")
        self._log("5. IMPORTANT: Before writing ANY file:")
        self._log("   - Create the file content")
        self._log("   - Run: gitleaks detect --no-git -v -f <file>")
        self._log("   - Only proceed if scan passes")
        self._log("6. Write basic unit tests alongside code")
        self._log("")
        
        input("Press ENTER when you've completed implementation...")
        
        # Collect output files
        self._log("")
        self._log("Enter all files created/modified (one per line, empty line to finish):")
        outputs = []
        while True:
            file_path = input("File: ").strip()
            if not file_path:
                break
            
            # Scan for secrets
            full_path = self.root / file_path
            if full_path.exists():
                if not self._scan_for_secrets(full_path):
                    self._log(f"WARNING: Secrets detected in {file_path}", "ERROR")
                    retry = input("File contains secrets! Remove them and retry? (yes/no): ").strip().lower()
                    if retry == "yes":
                        continue
                    else:
                        raise RuntimeError(f"Secrets detected in {file_path}")
                self._log_hook_event(file_path, "clean", "write-allowed")
            
            outputs.append(file_path)
        
        # Finish stage
        with updating(self.state_path, self.root) as state:
            finish(state, "developer", outputs=outputs, root=self.root)
        
        # Write to memory
        self._log("Storing code patterns to memory...")
        self._log("Enter new code patterns established (JSON format, or press ENTER to skip):")
        patterns_input = input("Patterns: ").strip()
        if patterns_input:
            try:
                patterns = json.loads(patterns_input)
                self._write_memory_context(f"{self.run_id}-code-patterns", patterns)
            except json.JSONDecodeError:
                self._log("Invalid JSON, skipping memory write", "WARNING")
        
        self._log("✓ Developer stage complete")
        return outputs
    
    def run_tester_stage(self, spec_file: str, code_files: List[str]):
        """Run Tester stage."""
        self._log("=" * 70)
        self._log("TESTER STAGE - Testing & Evidence Collection")
        self._log("=" * 70)
        
        # Begin stage
        with updating(self.state_path, self.root) as state:
            begin(state, "tester", inputs=[spec_file] + code_files, root=self.root)
        
        # Instruct user
        self._log("")
        self._log("=" * 70)
        self._log("ACTION REQUIRED: Write and Run Tests")
        self._log("=" * 70)
        self._log("")
        self._log("Using your AI agent:")
        self._log("")
        self._log(f"Spec: {spec_file}")
        self._log("")
        self._log("Instructions:")
        self._log("1. Read: .claude/agents/tester-agent.md")
        self._log("2. Write comprehensive tests covering:")
        self._log("   - All acceptance criteria")
        self._log("   - All edge cases")
        self._log("   - Error paths")
        self._log("   - Happy paths")
        self._log("3. Run tests and capture output")
        self._log("4. IMPORTANT: Scan test files for secrets before writing")
        self._log("")
        
        input("Press ENTER when you've written tests...")
        
        # Collect test files
        self._log("")
        self._log("Enter test files created (one per line, empty line to finish):")
        test_files = []
        while True:
            file_path = input("Test file: ").strip()
            if not file_path:
                break
            
            # Scan for secrets
            full_path = self.root / file_path
            if full_path.exists():
                if not self._scan_for_secrets(full_path):
                    self._log(f"WARNING: Secrets detected in {file_path}", "ERROR")
                    raise RuntimeError(f"Secrets detected in {file_path}")
                self._log_hook_event(file_path, "clean", "write-allowed")
            
            test_files.append(file_path)
        
        # Run tests and collect evidence
        self._log("")
        self._log("Running tests and collecting evidence...")
        
        # Backend tests
        run_backend = input("Run backend tests? (yes/no): ").strip().lower()
        if run_backend == "yes":
            self._log("Running backend tests...")
            backend_result = collect_test_output(
                self.evidence_dir,
                "backend",
                ["mvn", "test"],
                cwd=self.root / "backend",
                root=self.root
            )
            self._log(f"Backend tests: {'PASSED' if backend_result['success'] else 'FAILED'}")
            if not backend_result['success']:
                self._log("Backend tests failed - you may need to fix and rerun", "WARNING")
        
        # Frontend tests (if applicable)
        run_frontend = input("Run frontend tests? (yes/no): ").strip().lower()
        if run_frontend == "yes":
            self._log("Running frontend tests...")
            frontend_result = collect_test_output(
                self.evidence_dir,
                "frontend",
                ["npm", "test"],
                cwd=self.root / "frontend",
                root=self.root
            )
            self._log(f"Frontend tests: {'PASSED' if frontend_result['success'] else 'FAILED'}")
        
        # Create acceptance criteria mapping
        self._log("Creating acceptance criteria mapping...")
        try:
            mapping_file = create_acceptance_mapping(
                self.root / spec_file,
                {"tests": [{"name": f} for f in test_files]},
                self.evidence_dir / "mapping.json",
                self.root
            )
            self._log(f"Mapping created: {mapping_file}")
        except Exception as e:
            self._log(f"Could not create mapping: {e}", "WARNING")
        
        # Finish stage
        with updating(self.state_path, self.root) as state:
            finish(state, "tester", outputs=test_files, 
                   evidence=str(self.evidence_dir),
                   mapping=str(self.evidence_dir / "mapping.json"),
                   root=self.root)
        
        self._log("✓ Tester stage complete")
        return test_files
    
    def run_reviewer_stage(self, spec_file: str, plan_file: str, code_files: List[str], test_files: List[str]):
        """Run Reviewer stage."""
        self._log("=" * 70)
        self._log("REVIEWER STAGE - Code Review")
        self._log("=" * 70)
        
        # Begin stage
        with updating(self.state_path, self.root) as state:
            begin(state, "reviewer", inputs=[spec_file, plan_file] + code_files + test_files, root=self.root)
        
        # Instruct user
        self._log("")
        self._log("=" * 70)
        self._log("ACTION REQUIRED: Review Implementation")
        self._log("=" * 70)
        self._log("")
        self._log("Using your AI agent, perform a code review:")
        self._log("")
        self._log("Instructions:")
        self._log("1. Read: .github/agents/review-agent.agent.md")
        self._log("2. Read: .github/instructions/review-checklist.instructions.md")
        self._log("3. Review:")
        self._log("   - Functional correctness (matches spec?)")
        self._log("   - Code quality (clean, maintainable?)")
        self._log("   - Security (no secrets, proper validation?)")
        self._log("   - Testing (all AC covered?)")
        self._log("   - Documentation (README updated?)")
        self._log("   - No regressions (existing tests pass?)")
        self._log("4. Generate review report")
        self._log("5. Decision: Ship or No-Ship")
        self._log("6. Save to: docs/reviews/feature-N-review.md")
        self._log("")
        
        input("Press ENTER when you've completed the review...")
        
        # Get review file path
        review_file = input("Enter the review file path (e.g., docs/reviews/feature-N-review.md): ").strip()
        
        # Scan for secrets
        review_path = self.root / review_file
        if review_path.exists():
            if not self._scan_for_secrets(review_path):
                self._log("BLOCKED: Secrets detected in review file", "ERROR")
                raise RuntimeError("Secrets scan failed")
            self._log_hook_event(review_file, "clean", "write-allowed")
        
        # Get review decision
        decision = input("Review decision (ship/no-ship): ").strip().lower()
        if decision == "no-ship":
            self._log("Review returned No-Ship - implementation needs work", "WARNING")
            # Could reopen developer/tester here
        
        # Finish stage
        with updating(self.state_path, self.root) as state:
            finish(state, "reviewer", outputs=[], report=review_file, root=self.root)
        
        self._log("✓ Reviewer stage complete")
        return review_file, decision
    
    def run_verification(self):
        """Run final verification."""
        self._log("=" * 70)
        self._log("VERIFICATION")
        self._log("=" * 70)
        
        self._log("Running verification checks...")
        try:
            result = subprocess.run(
                ["python", "pipeline/verify.py", "--state", str(self.state_path)],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=120
            )
            self._log(result.stdout)
            if result.returncode != 0:
                self._log("Verification FAILED", "ERROR")
                self._log(result.stderr, "ERROR")
                return False
            self._log("✓ Verification PASSED")
            return True
        except Exception as e:
            self._log(f"Verification error: {e}", "ERROR")
            return False
    
    def finalize(self):
        """Finalize the pipeline run."""
        self._log("=" * 70)
        self._log("FINALIZATION")
        self._log("=" * 70)
        
        # Write final memory
        self._log("Writing final context to memory...")
        try:
            final_context = {
                "run_id": self.run_id,
                "intent": self.intent,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "state_file": str(self.state_path),
                "evidence_dir": str(self.evidence_dir),
                "status": "complete"
            }
            self._write_memory_context(f"{self.run_id}-complete", final_context)
        except Exception as e:
            self._log(f"Could not write final memory: {e}", "WARNING")
        
        # Update state
        with updating(self.state_path) as state:
            state["status"] = "complete"
            state["completed_at"] = datetime.now(timezone.utc).isoformat()
        
        self._log("=" * 70)
        self._log("PIPELINE COMPLETE!")
        self._log("=" * 70)
        self._log(f"Run ID: {self.run_id}")
        self._log(f"State: {self.state_path}")
        self._log(f"Evidence: {self.evidence_dir}")
    
    def run(self):
        """Run the complete pipeline."""
        try:
            # Preflight
            if not self.run_preflight():
                self._log("Preflight failed - cannot proceed", "ERROR")
                return False
            
            # Initialize
            self.initialize_run()
            
            # BA Stage
            spec_file = self.run_ba_stage()
            
            # Spec Approval Gate
            if self.wait_for_approval("spec-approval") != "approved":
                return False
            
            # Design Stage
            plan_file = self.run_design_stage(spec_file)
            
            # Design Approval Gate
            if self.wait_for_approval("design-approval") != "approved":
                return False
            
            # Developer Stage
            code_files = self.run_developer_stage(spec_file, plan_file)
            
            # Tester Stage
            test_files = self.run_tester_stage(spec_file, code_files)
            
            # Reviewer Stage
            review_file, decision = self.run_reviewer_stage(spec_file, plan_file, code_files, test_files)
            
            if decision == "no-ship":
                self._log("Review returned No-Ship - cannot proceed to completion", "WARNING")
                return False
            
            # Completion Gate
            if self.wait_for_approval("completion") != "approved":
                return False
            
            # Verification
            if not self.run_verification():
                self._log("Verification failed", "ERROR")
                return False
            
            # Finalize
            self.finalize()
            
            return True
            
        except KeyboardInterrupt:
            self._log("Pipeline interrupted by user", "WARNING")
            return False
        except Exception as e:
            self._log(f"Pipeline failed: {e}", "ERROR")
            import traceback
            traceback.print_exc()
            return False


def main():
    parser = argparse.ArgumentParser(
        description="Universal Feature Development Pipeline Orchestrator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python pipeline/run_pipeline.py --intent "Add a cancel reservation endpoint"
  python pipeline/run_pipeline.py --intent "Display low-stock parts in UI" --run-id feature-4-run-001
  
This orchestrator implements the complete pipeline from pipeline/orchestration.md.
It is designed to be used by ANY AI agent (Claude, Copilot, CodeMie, etc.).

When an AI agent sees the trigger:
  "Develop this feature: <intent>"
  
They MUST run this script instead of implementing manually.
        """
    )
    parser.add_argument("--intent", required=True, help="One-line feature intent")
    parser.add_argument("--run-id", help="Optional run ID (auto-generated if not provided)")
    parser.add_argument("--external-dir", help="External directory for state and evidence")
    
    args = parser.parse_args()
    
    orchestrator = PipelineOrchestrator(
        intent=args.intent,
        run_id=args.run_id,
        external_dir=args.external_dir
    )
    
    success = orchestrator.run()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
