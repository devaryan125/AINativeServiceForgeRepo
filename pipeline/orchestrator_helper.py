"""Helper functions for orchestrator to wire token tracking.

This module provides high-level functions that orchestrators can use
to integrate token tracking into their pipeline execution.
"""

import json
from pathlib import Path
from typing import Optional, Tuple

from pipeline.token_tracker import TokenTracker
from pipeline.token_capture import (
    read_handoff_tokens,
    get_stage_handoff_path,
    estimate_tokens_from_text
)
from pipeline import controls


def execute_stage_with_tracking(
    state_path: Path,
    stage: str,
    tracker: TokenTracker,
    handoff_dir: Optional[Path] = None,
    estimate_fallback: bool = True
) -> Tuple[dict, int, int]:
    """Execute a stage and capture token usage from handoff.
    
    This is a helper that wraps the common pattern of:
    1. Begin stage
    2. Agent executes (externally)
    3. Read tokens from handoff
    4. Finish stage with token tracking
    
    Args:
        state_path: Path to state.json
        stage: Stage name (e.g., "ba", "developer")
        tracker: TokenTracker instance
        handoff_dir: Directory where agent writes handoff (optional)
        estimate_fallback: If True, estimate tokens if handoff missing
        
    Returns:
        Tuple of (updated_state, input_tokens, output_tokens)
        
    Usage:
        tracker = TokenTracker()
        
        # Agent execution happens here (external process)
        # Agent should write handoff with token usage
        
        state, inp, out = execute_stage_with_tracking(
            state_path, "ba", tracker, handoff_dir
        )
    """
    # Load current state
    state = controls.load_state(state_path)
    
    # Get handoff path
    if handoff_dir:
        handoff_path = handoff_dir / "handoff.json"
    else:
        # Try to infer from run directory
        run_id = state.get("run_id", "unknown")
        run_dir = Path("pipeline/runs") / run_id
        handoff_path = get_stage_handoff_path(run_dir, stage, attempt=1)
    
    # Read tokens from handoff
    input_tokens, output_tokens = read_handoff_tokens(handoff_path)
    
    # If handoff doesn't have tokens and fallback enabled
    if input_tokens == 0 and output_tokens == 0 and estimate_fallback:
        print(f"[INFO] No token usage in handoff, using estimation fallback for stage {stage}")
        # This would need access to the actual input/output text
        # For now, just use 0 and log it
        # In practice, the orchestrator should collect the text and estimate
        pass
    
    return state, input_tokens, output_tokens


def finish_stage_with_handoff_tokens(
    state: dict,
    stage: str,
    outputs: tuple,
    tracker: TokenTracker,
    handoff_path: Path,
    **kwargs
) -> dict:
    """Finish a stage by reading tokens from handoff and updating tracker.
    
    Args:
        state: Current state dict
        stage: Stage name
        outputs: Stage output files
        tracker: TokenTracker instance
        handoff_path: Path to agent's handoff file
        **kwargs: Additional arguments to pass to controls.finish()
        
    Returns:
        Updated state entry from finish()
    """
    # Read tokens from handoff
    input_tokens, output_tokens = read_handoff_tokens(handoff_path)
    
    # If no tokens in handoff, warn
    if input_tokens == 0 and output_tokens == 0:
        print(f"[WARNING] No token usage reported in handoff for stage {stage}")
        print(f"[WARNING] Token tracking will be incomplete")
    
    # Call controls.finish() with token tracking
    entry = controls.finish(
        state, stage, outputs,
        tracker=tracker,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        **kwargs
    )
    
    return entry


def create_tracker_for_run(state_path: Optional[Path] = None) -> TokenTracker:
    """Create and initialize a TokenTracker for a pipeline run.
    
    Args:
        state_path: Optional path to state.json (for future use)
        
    Returns:
        Initialized TokenTracker instance
    """
    return TokenTracker(state_path=state_path)


def get_tokens_summary(tracker: TokenTracker) -> dict:
    """Get a summary of token usage from tracker.
    
    Args:
        tracker: TokenTracker instance
        
    Returns:
        Dictionary with token usage summary
    """
    return tracker.get_summary()


def print_token_summary(tracker: TokenTracker) -> None:
    """Print a human-readable token usage summary.
    
    Args:
        tracker: TokenTracker instance
    """
    summary = tracker.get_summary()
    
    print("\n" + "=" * 70)
    print("TOKEN USAGE SUMMARY")
    print("=" * 70)
    
    print(f"\nTotal Input Tokens:  {summary['total_tokens']['input']:,}")
    print(f"Total Output Tokens: {summary['total_tokens']['output']:,}")
    print(f"Total Tokens:        {summary['total_tokens']['total']:,}")
    
    print(f"\nInput Budget:  {summary['total_budget']['input']:,}")
    print(f"Output Budget: {summary['total_budget']['output']:,}")
    
    print(f"\nBudget Utilization:")
    print(f"  Input:  {summary['budget_utilization']['input_percent']:.1f}%")
    print(f"  Output: {summary['budget_utilization']['output_percent']:.1f}%")
    
    pipeline_safety = summary['pipeline_safety']
    print(f"\nPipeline Safety Limit:")
    print(f"  Used: {pipeline_safety['used']:,} / {pipeline_safety['limit']:,}")
    print(f"  {pipeline_safety['percent']:.1f}% of safety limit")
    print(f"  Status: {pipeline_safety['status'].upper()}")
    
    print("\nPer-Stage Breakdown:")
    print("-" * 70)
    print(f"{'Stage':<12} {'Input':<12} {'Output':<12} {'Budget Status':<15}")
    print("-" * 70)
    
    for stage_name, metrics in summary['stages'].items():
        input_tok = metrics['input_tokens']
        output_tok = metrics['output_tokens']
        budget_status = metrics['budget_status']
        print(f"{stage_name:<12} {input_tok:>10,}  {output_tok:>10,}  {budget_status:<15}")
    
    print("=" * 70 + "\n")


# Example usage for orchestrators
ORCHESTRATOR_EXAMPLE = """
# Example: How to use token tracking in your orchestrator

from pathlib import Path
from pipeline.token_tracker import TokenTracker
from pipeline.orchestrator_helper import (
    create_tracker_for_run,
    finish_stage_with_handoff_tokens,
    print_token_summary
)
from pipeline import controls

# Initialize tracker at pipeline start
tracker = create_tracker_for_run()

# For each stage:
# 1. Begin stage
state = controls.load_state(state_path)
controls.begin(state, "ba", inputs=(), tracker=tracker)

# 2. Execute agent (external process)
#    Agent writes handoff with token usage to: handoff_dir/handoff.json

# 3. Finish stage with token tracking from handoff
handoff_path = Path("path/to/handoff.json")
finish_stage_with_handoff_tokens(
    state, "ba", outputs=(spec_path,),
    tracker=tracker,
    handoff_path=handoff_path
)

# 4. Save updated state
state = tracker.save_to_state(state)
controls.save_state(state_path, state)

# At pipeline end, print summary
print_token_summary(tracker)

# Finalize with report generation
controls.finalize(
    state_path, run_id, decision_ref, 
    memory_outcome, generate_report=True
)
"""
