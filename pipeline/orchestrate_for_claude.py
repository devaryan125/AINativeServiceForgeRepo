#!/usr/bin/env python3
"""
Orchestration wrapper for Claude Code.

This script is called BY Claude Code to handle full pipeline orchestration
with all enforcement mechanisms (tokens, time, retries, state, handoffs).

Usage from Claude Code:
    python pipeline/orchestrate_for_claude.py init "MCP server health check endpoint"
    python pipeline/orchestrate_for_claude.py stage ba <state_path>
    python pipeline/orchestrate_for_claude.py stage design <state_path>
    ...
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from pipeline import controls
from pipeline.token_tracker import TokenTracker


def init_feature(intent: str) -> dict:
    """Initialize a new feature with proper structure."""

    # Find next feature number
    features_dir = PROJECT_ROOT / "pipeline" / "features"
    existing = list(features_dir.glob("feature-*.md"))
    numbers = []
    for f in existing:
        try:
            num = int(f.stem.split('-')[1])
            numbers.append(num)
        except (ValueError, IndexError):
            pass

    next_num = max(numbers, default=0) + 1

    # Create slug from intent
    slug = intent.lower()[:40]
    slug = ''.join(c if c.isalnum() else '-' for c in slug)
    slug = '-'.join(filter(None, slug.split('-')))

    # Set up paths
    spec_path = features_dir / f"feature-{next_num}-{slug}.md"
    design_path = PROJECT_ROOT / "pipeline" / "planning" / f"feature-{next_num}-{slug}" / "implementation-plan.md"
    state_path = PROJECT_ROOT / "pipeline" / "runs" / f"feature-{next_num}-run-001" / "state.json"

    # Initialize state (this runs precheck automatically)
    print(f"[INIT] Initializing Feature {next_num}: {intent}")
    print(f"[INIT] Spec: {spec_path}")
    print(f"[INIT] Design: {design_path}")
    print(f"[INIT] State: {state_path}")

    state = controls.initialize_state(
        path=str(state_path),
        spec=str(spec_path),
        design=str(design_path),
        require_live=True,  # Full pipeline requires live MCP backend
        require_delivery=True,  # Full pipeline requires PR delivery
        run_precheck=True  # Automatic precheck
    )

    # Return instructions for Claude Code
    return {
        "status": "initialized",
        "feature_number": next_num,
        "intent": intent,
        "slug": slug,
        "spec_path": str(spec_path),
        "design_path": str(design_path),
        "state_path": str(state_path),
        "next_stage": "ba",
        "instruction": f"Now call Agent with ba-agent and intent: {intent}"
    }


def prepare_stage(stage: str, state_path: str) -> dict:
    """Prepare a stage for execution (calls controls.begin)."""

    state_path = Path(state_path)
    tracker = TokenTracker()

    # Memory retrieval for ba and developer stages
    if stage in ("ba", "developer"):
        print(f"[MEMORY] Retrieving context for {stage} stage...")

        # Determine topic from spec
        try:
            state = controls.load_state(state_path)
            spec_path = Path(state["spec"])
            if spec_path.exists():
                spec_text = spec_path.read_text()
                # Extract intent from first line or use feature number
                topic = spec_text.split('\n')[0].replace('# Feature', '').strip()
            else:
                topic = "feature development"
        except:
            topic = "feature development"

        # Run memory retrieval
        result = subprocess.run(
            ["python", "-m", "memory_pipeline.pipeline_step", "retrieve",
             "--topic", topic,
             "--scope", stage,
             "--max-results", "10"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            print(f"[WARNING] Memory retrieval failed: {result.stderr}")

    # Call controls.begin via CLI
    print(f"[STAGE] Beginning {stage} stage...")
    result = subprocess.run(
        ["python", "-m", "pipeline.controls", "begin",
         "--state", str(state_path),
         "--stage", stage],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        return {
            "status": "error",
            "message": result.stderr,
            "stage": stage
        }

    # Parse result
    stage_info = json.loads(result.stdout)

    # Save tracker state for finish
    tracker_file = state_path.parent / f"{stage}-tracker.json"
    tracker_file.write_text(json.dumps({
        "stage": stage,
        "start_time": datetime.now().isoformat()
    }))

    # Build stage-specific instructions
    instruction = f"Now call Agent with {stage}-agent"

    if stage == "reviewer":
        try:
            state = controls.load_state(state_path)
            spec_path = state.get("spec", "unknown")
            design_path = state.get("design", "unknown")

            # Get tester outputs
            tester_attempts = state.get("attempts", {}).get("tester", [])
            if tester_attempts:
                latest_tester = tester_attempts[-1]
                evidence_dir = latest_tester.get("evidence", "unknown")
                mapping_file = latest_tester.get("mapping", "unknown")
            else:
                evidence_dir = "unknown"
                mapping_file = "unknown"

            instruction = (
                f"Call Agent(subagent_type='review-agent', prompt='''Review this feature:\n"
                f"- Spec: {spec_path}\n"
                f"- Design: {design_path}\n"
                f"- Evidence: {evidence_dir}\n"
                f"- Traceability: {mapping_file}\n"
                f"Return review report text.''')\n"
                f"Then save output to file and call finish with --report <path>"
            )
        except Exception as e:
            print(f"[WARNING] Could not build reviewer instructions: {e}")

    return {
        "status": "ready",
        "stage": stage,
        "attempt_id": stage_info["attempt_id"],
        "instruction": instruction
    }


def estimate_tokens_from_outputs(outputs: list) -> tuple:
    """Estimate tokens from output files when Agent() doesn't report them.

    This is a rough heuristic: ~4 chars per token for English text.
    Agent() doesn't return token counts, so we estimate from artifacts.
    """
    total_chars = 0

    for output_path in outputs:
        try:
            path = Path(output_path)
            if path.exists() and path.suffix in ('.md', '.java', '.ts', '.js', '.py', '.txt', '.json'):
                total_chars += len(path.read_text(encoding='utf-8'))
        except Exception:
            pass

    # Rough estimate: 4 chars per token
    # Input tokens: estimate 2x output (reading context + writing)
    output_tokens = max(total_chars // 4, 100)
    input_tokens = max(output_tokens * 2, 500)

    return input_tokens, output_tokens


def finish_stage(stage: str, state_path: str, outputs: list, input_tokens: int = 0, output_tokens: int = 0,
                 evidence: str = None, mapping: str = None, report: str = None) -> dict:
    """Finish a stage (calls controls.finish with token tracking)."""

    state_path = Path(state_path)

    # If tokens not provided, estimate from outputs
    if input_tokens == 0 and output_tokens == 0:
        input_tokens, output_tokens = estimate_tokens_from_outputs(outputs)
        print(f"[TOKENS] Estimated from outputs - Input: {input_tokens}, Output: {output_tokens}")
    else:
        print(f"[TOKENS] Provided - Input: {input_tokens}, Output: {output_tokens}")

    # Build CLI arguments with token tracking
    cmd = ["python", "-m", "pipeline.controls", "finish",
           "--state", str(state_path),
           "--stage", stage,
           "--input-tokens", str(input_tokens),
           "--output-tokens", str(output_tokens)]

    for output in outputs:
        cmd.extend(["--output", output])

    if evidence:
        cmd.extend(["--evidence", evidence])
    if mapping:
        cmd.extend(["--mapping", mapping])
    if report:
        cmd.extend(["--report", report])

    print(f"[STAGE] Finishing {stage} stage...")

    result = subprocess.run(
        cmd,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        return {
            "status": "error",
            "message": result.stderr,
            "stage": stage
        }

    stage_info = json.loads(result.stdout)

    return {
        "status": "completed",
        "stage": stage,
        "attempt_id": stage_info["attempt_id"],
        "tokens_tracked": {"input": input_tokens, "output": output_tokens},
        "next": "approval_gate" if stage in ("ba", "design") else "next_stage"
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Init command
    init_parser = subparsers.add_parser("init", help="Initialize new feature")
    init_parser.add_argument("intent", help="Feature intent")

    # Stage command (prepare or finish)
    stage_parser = subparsers.add_parser("stage", help="Manage stage")
    stage_parser.add_argument("action", choices=["prepare", "finish"])
    stage_parser.add_argument("stage", choices=["ba", "design", "developer", "tester", "reviewer"])
    stage_parser.add_argument("state_path", help="Path to state.json")
    stage_parser.add_argument("--output", action="append", default=[])
    stage_parser.add_argument("--input-tokens", type=int, default=0)
    stage_parser.add_argument("--output-tokens", type=int, default=0)
    stage_parser.add_argument("--evidence")
    stage_parser.add_argument("--mapping")
    stage_parser.add_argument("--report")

    args = parser.parse_args()

    try:
        if args.command == "init":
            result = init_feature(args.intent)
        elif args.command == "stage":
            if args.action == "prepare":
                result = prepare_stage(args.stage, args.state_path)
            else:  # finish
                result = finish_stage(
                    args.stage, args.state_path, args.output,
                    args.input_tokens, args.output_tokens,
                    args.evidence, args.mapping, args.report
                )

        print(json.dumps(result, indent=2))
        return 0

    except Exception as e:
        print(json.dumps({
            "status": "error",
            "message": str(e)
        }), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
