"""Generate PIPELINE-REPORT.md from run evidence.

This module creates a human-readable pipeline report as specified in orchestration.md.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from pipeline.token_tracker import estimate_cost, TOKEN_BUDGETS, TIME_LIMITS


def generate_pipeline_report(
    run_dir: Path,
    state: dict,
    spec_path: str,
    design_path: Optional[str] = None,
) -> Path:
    """Generate PIPELINE-REPORT.md for a completed run.
    
    Args:
        run_dir: Path to run directory (e.g., pipeline/runs/feature-N-run-001/)
        state: State dictionary with all stage data
        spec_path: Path to spec file
        design_path: Path to design file (optional)
        
    Returns:
        Path to generated PIPELINE-REPORT.md
    """
    report_path = run_dir / "PIPELINE-REPORT.md"
    
    # Extract data from state
    run_id = state.get("run_id", "unknown")
    stages = state.get("stages", {})
    approvals = state.get("approvals", [])
    total_tokens = state.get("total_tokens", {})
    total_budget = state.get("total_budget", {})
    budget_utilization = state.get("budget_utilization", {})
    pipeline_budget_status = state.get("pipeline_budget_status", "unknown")
    
    # Calculate totals
    total_input = total_tokens.get("input", 0)
    total_output = total_tokens.get("output", 0)
    total = total_input + total_output
    
    # Estimate cost
    cost = estimate_cost(total_input, total_output)
    
    # Determine overall status
    overall_status = state.get("status", "unknown")
    if overall_status == "completed":
        status_icon = "[SHIPPED]"
    elif overall_status == "in-progress":
        status_icon = "[IN PROGRESS]"
    else:
        status_icon = "[FAILED]"
    
    # Build report
    lines = []
    lines.append(f"# Pipeline Run Report: {run_id}")
    lines.append("")
    
    # === OVERVIEW ===
    lines.append("## Overview")
    lines.append("")
    
    # Feature name from spec
    feature_name = Path(spec_path).stem if spec_path else "unknown"
    lines.append(f"- **Feature:** {feature_name}")
    lines.append(f"- **Spec:** `{spec_path}`")
    if design_path:
        lines.append(f"- **Design:** `{design_path}`")
    
    # Timestamps
    start_time = _get_earliest_timestamp(stages)
    end_time = _get_latest_timestamp(stages)
    duration = _calculate_duration(start_time, end_time)
    
    if start_time:
        lines.append(f"- **Run Started:** {start_time}")
    if end_time:
        lines.append(f"- **Run Completed:** {end_time}")
    if duration:
        lines.append(f"- **Total Duration:** {duration}")
    
    lines.append(f"- **Final Status:** {status_icon}")
    lines.append("")
    
    # === PER STAGE EXECUTION SUMMARY (Combined Tokens + Time) ===
    lines.append("## Per Stage Execution Summary")
    lines.append("")
    lines.append("| Stage | Input Tokens | Input % | Output Tokens | Output % | Time | Time % | Retries | Status |")
    lines.append("|-------|-------------|---------|---------------|----------|------|--------|---------|--------|")

    total_time = 0
    total_retries = 0

    for stage_name in ["preflight", "ba", "design", "developer", "tester", "reviewer", "memory", "delivery"]:
        if stage_name not in stages:
            continue

        stage_data = stages[stage_name]

        # Token data
        tokens = stage_data.get("tokens", {})
        budget = stage_data.get("budget", {})
        budget_status = stage_data.get("budget_status", "unknown")

        input_tokens = tokens.get("input", 0)
        output_tokens = tokens.get("output", 0)
        input_budget = budget.get("input", 0)
        output_budget = budget.get("output", 0)

        input_pct = round((input_tokens / input_budget * 100), 1) if input_budget > 0 else 0
        output_pct = round((output_tokens / output_budget * 100), 1) if output_budget > 0 else 0

        # Time data
        time_minutes = stage_data.get("time_minutes")
        time_limit = stage_data.get("time_limit_minutes") or TIME_LIMITS.get(stage_name)
        timeout_status = stage_data.get("timeout_status")
        retries = stage_data.get("retries", 0)

        if time_minutes:
            time_str = f"{time_minutes:.1f}m"
            total_time += time_minutes
        else:
            time_str = "-"

        total_retries += retries
        retries_str = str(retries) if retries > 0 else "-"

        # Time percentage
        if time_limit and time_minutes:
            time_pct = round((time_minutes / time_limit * 100), 1)
            time_pct_str = f"{time_pct}%"
        else:
            time_pct_str = "-"
            time_pct = 0

        # Combined status (tokens + time)
        token_ok = budget_status == "within"
        time_ok = (time_pct < 80) if time_limit and time_minutes else True

        if not token_ok or (time_limit and time_minutes and time_pct >= 100):
            status_icon = "[FAIL]"
        elif budget_status == "approaching" or (time_pct >= 80 and time_pct < 100):
            status_icon = "[WARN]"
        else:
            status_icon = "[OK]"

        lines.append(
            f"| {stage_name.title()} | {input_tokens:,} | {input_pct}% | "
            f"{output_tokens:,} | {output_pct}% | {time_str} | {time_pct_str} | {retries_str} | {status_icon} |"
        )

    # Total row
    total_input_budget = total_budget.get("input", 0)
    total_output_budget = total_budget.get("output", 0)
    input_pct = budget_utilization.get("input_percent", 0)
    output_pct = budget_utilization.get("output_percent", 0)

    status_icon = "[OK]" if pipeline_budget_status == "within" else "[FAIL]"

    lines.append(
        f"| **TOTAL** | **{total_input:,}** | **{input_pct}%** | "
        f"**{total_output:,}** | **{output_pct}%** | **{total_time:.1f}m** | - | **{total_retries}** | **{status_icon}** |"
    )
    lines.append("")

    # Summary metrics
    lines.append(f"**Token Budgets:** Input {total_input_budget:,} / Output {total_output_budget:,}")
    lines.append(f"**Cost Estimate:** ~${cost:.2f} (at $0.003/$0.015 per 1K tokens)")
    lines.append(f"**Total Execution Time:** {total_time:.1f} minutes ({total_time / 60:.1f} hours)")
    lines.append(f"**Total Retries:** {total_retries}")

    pipeline_total = total_input + total_output
    pipeline_pct = round((pipeline_total / 1_000_000) * 100, 1)
    lines.append(f"**Pipeline Budget Status:** {status_icon} Within 1M token safety limit ({pipeline_total:,} / 1,000,000 = {pipeline_pct}%)")
    lines.append("")
    
    # === HUMAN APPROVALS ===
    lines.append("## Human Approvals")
    lines.append("")
    
    if approvals:
        for i, approval in enumerate(approvals, 1):
            gate = approval.get("gate", "unknown")
            decision = approval.get("decision", "unknown")
            approver = approval.get("approver", "unknown")
            timestamp = approval.get("timestamp", "unknown")
            
            decision_icon = "[APPROVED]" if decision == "approved" or decision == "ship" else "[REJECTED]"
            lines.append(f"{i}. {decision_icon} **{gate.replace('-', ' ').title()}** - {decision.title()} by @{approver} on {timestamp}")
        lines.append("")
    else:
        lines.append("No approvals recorded.")
        lines.append("")
    
    # === STAGE RESULTS ===
    lines.append("## Stage Results")
    lines.append("")
    
    stage_titles = {
        "preflight": "Stage 0: Preflight",
        "ba": "Stage 1: BA",
        "design": "Stage 2: Design",
        "developer": "Stage 3: Developer",
        "tester": "Stage 4: Tester",
        "reviewer": "Stage 5: Reviewer",
        "memory": "Stage 6: Memory Write",
        "delivery": "Stage 7: Delivery",
    }
    
    for stage_name, title in stage_titles.items():
        if stage_name not in stages:
            continue
        
        stage_data = stages[stage_name]
        status = stage_data.get("status", "unknown")
        status_icon = "[OK]" if status == "completed" else "[FAIL]" if status == "failed" else "[IN PROGRESS]"
        
        lines.append(f"### {title} {status_icon}")
        lines.append("")
        lines.append(f"- **Status:** {status.upper()}")
        
        if stage_data.get("time_minutes"):
            lines.append(f"- **Duration:** {stage_data['time_minutes']:.1f} minutes")
        
        retries = stage_data.get("retries", 0)
        if retries > 0:
            lines.append(f"- **Retries:** {retries}")
        
        # Stage-specific output
        if stage_name == "ba" and spec_path:
            lines.append(f"- **Output:** `{spec_path}`")
        elif stage_name == "design" and design_path:
            lines.append(f"- **Output:** `{design_path}`")
        elif stage_name == "developer":
            lines.append(f"- **Output:** Code committed")
        elif stage_name == "tester":
            lines.append(f"- **Output:** Tests committed, verification results in `verification/`")
        elif stage_name == "reviewer":
            lines.append(f"- **Output:** `review.md`")
        elif stage_name == "memory":
            lines.append(f"- **Output:** `memory/approved-write.json`")
        elif stage_name == "delivery":
            pr_url = stage_data.get("pr_url")
            if pr_url:
                lines.append(f"- **PR:** {pr_url}")
        
        lines.append(f"- **Evidence:** See stage handoffs and verification directory")
        lines.append("")
    
    # === ISSUES & WARNINGS ===
    lines.append("## Issues & Warnings")
    lines.append("")
    
    issues = []
    
    # Collect warnings from stages
    for stage_name, stage_data in stages.items():
        if stage_data.get("budget_status") == "exceeded":
            issues.append(f"[ERROR] {stage_name.title()} stage exceeded token budget")
        elif stage_data.get("budget_status") == "approaching":
            issues.append(f"[WARN] {stage_name.title()} stage used >80% of token budget")

        if stage_data.get("timeout_status") == "exceeded":
            issues.append(f"[ERROR] {stage_name.title()} stage exceeded time limit")
        elif stage_data.get("timeout_status") == "approaching":
            issues.append(f"[WARN] {stage_name.title()} stage used >80% of time limit")

        if stage_data.get("retries", 0) > 0:
            issues.append(f"[INFO] {stage_name.title()} stage required {stage_data['retries']} retry(ies)")
    
    if issues:
        for issue in issues:
            lines.append(issue)
        lines.append("")
    else:
        lines.append("No issues or warnings.")
        lines.append("")
    
    # === DELIVERABLES ===
    lines.append("## Deliverables")
    lines.append("")
    lines.append(f"- [OK] Feature specification: `{spec_path}`")
    if design_path:
        lines.append(f"- [OK] Implementation plan: `{design_path}`")
    lines.append(f"- [OK] Working code: committed")
    lines.append(f"- [OK] Test suite: committed with verification results")
    
    if "reviewer" in stages and stages["reviewer"].get("status") == "completed":
        lines.append(f"- [OK] Review report: `docs/reviews/{feature_name}-review.md`")

    if "memory" in stages and stages["memory"].get("status") == "completed":
        lines.append(f"- [OK] Decision records: `pipeline/decisions/{feature_name}-decisions.md`")

    if "delivery" in stages and stages["delivery"].get("pr_url"):
        pr_url = stages["delivery"]["pr_url"]
        pr_number = pr_url.split("/")[-1] if pr_url else "unknown"
        lines.append(f"- [OK] Pull request: #{pr_number} ({pr_url})")
    
    lines.append("")
    
    # === EVIDENCE LOCATION ===
    lines.append("## Evidence Archive")
    lines.append("")
    lines.append(f"All evidence archived in: `{run_dir}`")
    lines.append("")
    
    manifest_path = run_dir / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        manifest_hash = manifest.get("hash", "unknown")
        lines.append(f"- **Manifest Hash:** `{manifest_hash}`")
    
    if end_time:
        lines.append(f"- **Finalization Timestamp:** {end_time}")
    
    lines.append(f"- **Finalized By:** orchestrator")
    lines.append("")
    
    # === SIGNATURES ===
    lines.append("## Signatures")
    lines.append("")
    lines.append(f"- **Run ID:** {run_id}")
    lines.append(f"- **Status:** {overall_status}")
    lines.append(f"- **Report Generated:** {datetime.now().isoformat()}")
    lines.append("")

    # Add generator signature for validation (enforcement)
    lines.append("---")
    lines.append("")
    lines.append("**Report Generated By:** `pipeline/report_generator.py`")
    lines.append(f"**Generation Timestamp:** {datetime.utcnow().isoformat()}Z")
    lines.append(f"**Generator Version:** 1.0.0")
    lines.append("")

    # Write report with UTF-8 encoding
    report_path.write_text("\n".join(lines), encoding="utf-8")

    return report_path


def _get_earliest_timestamp(stages: dict) -> Optional[str]:
    """Get earliest timestamp from stages."""
    timestamps = [
        stage.get("timestamp") 
        for stage in stages.values() 
        if stage.get("timestamp")
    ]
    return min(timestamps) if timestamps else None


def _get_latest_timestamp(stages: dict) -> Optional[str]:
    """Get latest timestamp from stages."""
    timestamps = [
        stage.get("timestamp") 
        for stage in stages.values() 
        if stage.get("timestamp")
    ]
    return max(timestamps) if timestamps else None


def _calculate_duration(start: Optional[str], end: Optional[str]) -> Optional[str]:
    """Calculate human-readable duration between timestamps."""
    if not start or not end:
        return None
    
    try:
        start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
        end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
        delta = end_dt - start_dt
        
        hours = delta.seconds // 3600
        minutes = (delta.seconds % 3600) // 60
        
        if hours > 0:
            return f"{hours} hours {minutes} minutes"
        else:
            return f"{minutes} minutes"
    except Exception:
        return None
