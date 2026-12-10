"""Token and time tracking for pipeline stages.

This module provides token budget enforcement and time limit monitoring
for orchestration pipeline stages as specified in orchestration.md.
"""

import json
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple


# Token budgets per stage (from orchestration.md)
TOKEN_BUDGETS = {
    "preflight": {"input": 5000, "output": 2000},
    "ba": {"input": 80000, "output": 15000},
    "design": {"input": 60000, "output": 12000},
    "developer": {"input": 200000, "output": 30000},
    "tester": {"input": 100000, "output": 20000},
    "reviewer": {"input": 150000, "output": 15000},
    "memory": {"input": 10000, "output": 2000},
    "delivery": {"input": 5000, "output": 1000},
}

# Time limits per stage (minutes, from orchestration.md)
TIME_LIMITS = {
    "developer": 60,
    "tester": 45,
    "delivery": 15,
}

# Pipeline safety limit (total tokens)
PIPELINE_SAFETY_LIMIT = 1_000_000


@dataclass
class StageMetrics:
    """Metrics for a single stage execution."""
    stage: str
    started_at: str
    finished_at: Optional[str] = None
    input_tokens: int = 0
    output_tokens: int = 0
    input_budget: int = 0
    output_budget: int = 0
    duration_seconds: Optional[float] = None
    duration_minutes: Optional[float] = None
    time_limit_minutes: Optional[int] = None
    budget_status: str = "unknown"  # "within", "exceeded", "approaching"
    timeout_status: str = "unknown"  # "within", "exceeded", "approaching"
    retries: int = 0
    warnings: list = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


class TokenTracker:
    """Track token usage and enforce budgets per stage."""

    def __init__(self, state_path: Optional[Path] = None):
        """Initialize tracker.
        
        Args:
            state_path: Path to state.json file (optional)
        """
        self.state_path = state_path
        self.stage_metrics: Dict[str, StageMetrics] = {}
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def start_stage(self, stage: str) -> StageMetrics:
        """Start tracking a stage.
        
        Args:
            stage: Stage name (e.g., "ba", "developer")
            
        Returns:
            StageMetrics object for this stage
        """
        budget = TOKEN_BUDGETS.get(stage, {"input": 0, "output": 0})
        time_limit = TIME_LIMITS.get(stage)

        metrics = StageMetrics(
            stage=stage,
            started_at=datetime.now(timezone.utc).isoformat(),
            input_budget=budget["input"],
            output_budget=budget["output"],
            time_limit_minutes=time_limit,
        )

        self.stage_metrics[stage] = metrics
        return metrics

    def update_tokens(
        self, 
        stage: str, 
        input_tokens: int, 
        output_tokens: int
    ) -> Tuple[bool, list]:
        """Update token counts for a stage and check budget.
        
        Args:
            stage: Stage name
            input_tokens: Input tokens consumed
            output_tokens: Output tokens consumed
            
        Returns:
            Tuple of (within_budget, warnings)
        """
        if stage not in self.stage_metrics:
            self.start_stage(stage)

        metrics = self.stage_metrics[stage]
        metrics.input_tokens = input_tokens
        metrics.output_tokens = output_tokens

        warnings = []

        # Check input budget
        if metrics.input_budget > 0:
            input_pct = (input_tokens / metrics.input_budget) * 100
            if input_pct > 100:
                metrics.budget_status = "exceeded"
                warnings.append(
                    f"[ERROR] Input tokens exceeded budget: {input_tokens:,} / {metrics.input_budget:,} ({input_pct:.0f}%)"
                )
            elif input_pct >= 80:
                metrics.budget_status = "approaching"
                warnings.append(
                    f"[WARN] Input tokens approaching budget: {input_tokens:,} / {metrics.input_budget:,} ({input_pct:.0f}%)"
                )
            else:
                metrics.budget_status = "within"

        # Check output budget
        if metrics.output_budget > 0:
            output_pct = (output_tokens / metrics.output_budget) * 100
            if output_pct > 100:
                if metrics.budget_status == "within":
                    metrics.budget_status = "exceeded"
                warnings.append(
                    f"[ERROR] Output tokens exceeded budget: {output_tokens:,} / {metrics.output_budget:,} ({output_pct:.0f}%)"
                )
            elif output_pct >= 80 and metrics.budget_status == "within":
                metrics.budget_status = "approaching"
                warnings.append(
                    f"[WARN] Output tokens approaching budget: {output_tokens:,} / {metrics.output_budget:,} ({output_pct:.0f}%)"
                )

        metrics.warnings.extend(warnings)
        within_budget = metrics.budget_status != "exceeded"

        return within_budget, warnings

    def finish_stage(self, stage: str) -> StageMetrics:
        """Finish tracking a stage.
        
        Args:
            stage: Stage name
            
        Returns:
            Completed StageMetrics
        """
        if stage not in self.stage_metrics:
            raise ValueError(f"Stage {stage} was not started")

        metrics = self.stage_metrics[stage]
        metrics.finished_at = datetime.now(timezone.utc).isoformat()

        # Calculate duration
        started = datetime.fromisoformat(metrics.started_at)
        finished = datetime.fromisoformat(metrics.finished_at)
        duration = (finished - started).total_seconds()
        metrics.duration_seconds = duration
        metrics.duration_minutes = duration / 60

        # Check time limit
        if metrics.time_limit_minutes:
            time_pct = (metrics.duration_minutes / metrics.time_limit_minutes) * 100
            if time_pct > 100:
                metrics.timeout_status = "exceeded"
                metrics.warnings.append(
                    f"[ERROR] Time limit exceeded: {metrics.duration_minutes:.1f} / {metrics.time_limit_minutes} min ({time_pct:.0f}%)"
                )
            elif time_pct >= 80:
                metrics.timeout_status = "approaching"
                metrics.warnings.append(
                    f"[WARN] Time approaching limit: {metrics.duration_minutes:.1f} / {metrics.time_limit_minutes} min ({time_pct:.0f}%)"
                )
            else:
                metrics.timeout_status = "within"

        # Update totals
        self.total_input_tokens += metrics.input_tokens
        self.total_output_tokens += metrics.output_tokens

        return metrics

    def check_pipeline_limit(self) -> Tuple[bool, Optional[str]]:
        """Check if total pipeline tokens exceed safety limit.
        
        Returns:
            Tuple of (within_limit, warning_message)
        """
        total = self.total_input_tokens + self.total_output_tokens
        if total > PIPELINE_SAFETY_LIMIT:
            return False, f"[ERROR] Pipeline safety limit exceeded: {total:,} / {PIPELINE_SAFETY_LIMIT:,} tokens"
        
        pct = (total / PIPELINE_SAFETY_LIMIT) * 100
        if pct >= 80:
            return True, f"[WARN] Pipeline approaching safety limit: {total:,} / {PIPELINE_SAFETY_LIMIT:,} tokens ({pct:.0f}%)"
        
        return True, None

    def get_summary(self) -> dict:
        """Get summary of all tracked stages.
        
        Returns:
            Dictionary with token usage summary
        """
        total_input_budget = sum(TOKEN_BUDGETS[s]["input"] for s in self.stage_metrics.keys() if s in TOKEN_BUDGETS)
        total_output_budget = sum(TOKEN_BUDGETS[s]["output"] for s in self.stage_metrics.keys() if s in TOKEN_BUDGETS)

        input_pct = (self.total_input_tokens / total_input_budget * 100) if total_input_budget > 0 else 0
        output_pct = (self.total_output_tokens / total_output_budget * 100) if total_output_budget > 0 else 0

        total_tokens = self.total_input_tokens + self.total_output_tokens
        pipeline_pct = (total_tokens / PIPELINE_SAFETY_LIMIT) * 100

        return {
            "total_tokens": {
                "input": self.total_input_tokens,
                "output": self.total_output_tokens,
                "total": total_tokens,
            },
            "total_budget": {
                "input": total_input_budget,
                "output": total_output_budget,
            },
            "budget_utilization": {
                "input_percent": round(input_pct, 1),
                "output_percent": round(output_pct, 1),
            },
            "pipeline_safety": {
                "limit": PIPELINE_SAFETY_LIMIT,
                "used": total_tokens,
                "percent": round(pipeline_pct, 1),
                "status": "exceeded" if total_tokens > PIPELINE_SAFETY_LIMIT else "within",
            },
            "stages": {
                stage: asdict(metrics) 
                for stage, metrics in self.stage_metrics.items()
            },
        }

    def save_to_state(self, state: dict) -> dict:
        """Update state.json with token tracking data.
        
        Args:
            state: Current state dictionary
            
        Returns:
            Updated state dictionary
        """
        # Update each stage in state
        if "stages" not in state:
            state["stages"] = {}

        for stage, metrics in self.stage_metrics.items():
            if stage not in state["stages"]:
                state["stages"][stage] = {}

            state["stages"][stage].update({
                "tokens": {
                    "input": metrics.input_tokens,
                    "output": metrics.output_tokens,
                },
                "budget": {
                    "input": metrics.input_budget,
                    "output": metrics.output_budget,
                },
                "budget_status": metrics.budget_status,
            })

            if metrics.duration_minutes:
                state["stages"][stage]["time_minutes"] = round(metrics.duration_minutes, 1)
            
            if metrics.time_limit_minutes:
                state["stages"][stage]["time_limit_minutes"] = metrics.time_limit_minutes
                state["stages"][stage]["timeout_status"] = metrics.timeout_status

            if metrics.retries > 0:
                state["stages"][stage]["retries"] = metrics.retries

        # Update totals
        summary = self.get_summary()
        state["total_tokens"] = summary["total_tokens"]
        state["total_budget"] = summary["total_budget"]
        state["budget_utilization"] = summary["budget_utilization"]
        state["pipeline_budget_status"] = summary["pipeline_safety"]["status"]

        return state


class TimeoutMonitor:
    """Monitor stage execution time and enforce timeouts."""

    def __init__(self, stage: str):
        """Initialize timeout monitor.
        
        Args:
            stage: Stage name
        """
        self.stage = stage
        self.start_time = None
        self.time_limit = TIME_LIMITS.get(stage)
        self.warned_80 = False

    def start(self):
        """Start monitoring."""
        self.start_time = time.time()

    def check(self) -> Tuple[bool, Optional[str]]:
        """Check if timeout is approaching or exceeded.
        
        Returns:
            Tuple of (within_limit, warning_message)
        """
        if not self.start_time or not self.time_limit:
            return True, None

        elapsed_minutes = (time.time() - self.start_time) / 60
        pct = (elapsed_minutes / self.time_limit) * 100

        if pct > 100:
            return False, f"[ERROR] TIMEOUT: Stage {self.stage} exceeded {self.time_limit} min limit (elapsed: {elapsed_minutes:.1f} min)"

        if pct >= 80 and not self.warned_80:
            self.warned_80 = True
            return True, f"[WARN] Stage {self.stage} at {pct:.0f}% of time limit ({elapsed_minutes:.1f} / {self.time_limit} min)"

        return True, None

    def get_elapsed_minutes(self) -> float:
        """Get elapsed time in minutes."""
        if not self.start_time:
            return 0.0
        return (time.time() - self.start_time) / 60


def estimate_cost(input_tokens: int, output_tokens: int, model: str = "default") -> float:
    """Estimate cost based on token usage.
    
    Args:
        input_tokens: Number of input tokens
        output_tokens: Number of output tokens
        model: Model name (for future per-model pricing)
        
    Returns:
        Estimated cost in USD
    """
    # Default pricing (approximate average)
    # This should be updated based on actual model pricing
    INPUT_COST_PER_1K = 0.003  # $3 per 1M tokens = $0.003 per 1K
    OUTPUT_COST_PER_1K = 0.015  # $15 per 1M tokens = $0.015 per 1K

    input_cost = (input_tokens / 1000) * INPUT_COST_PER_1K
    output_cost = (output_tokens / 1000) * OUTPUT_COST_PER_1K

    return round(input_cost + output_cost, 2)
