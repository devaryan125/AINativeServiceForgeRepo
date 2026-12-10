"""Test token tracking and report generation.

This test verifies that token_tracker.py and report_generator.py work correctly.
"""

import json
import tempfile
from pathlib import Path
from datetime import datetime, timezone

from pipeline.token_tracker import TokenTracker, TimeoutMonitor, estimate_cost
from pipeline.report_generator import generate_pipeline_report


def test_token_tracker():
    """Test token tracking functionality."""
    print("\n=== Testing Token Tracker ===\n")
    
    tracker = TokenTracker()
    
    # Test BA stage
    print("1. Starting BA stage...")
    tracker.start_stage("ba")
    
    print("2. Updating tokens (within budget)...")
    within_budget, warnings = tracker.update_tokens("ba", 50000, 10000)
    assert within_budget, "BA should be within budget"
    assert len(warnings) == 0, "Should have no warnings"
    print("   [OK] Within budget, no warnings")
    
    print("3. Updating tokens (approaching budget)...")
    within_budget, warnings = tracker.update_tokens("ba", 70000, 13000)
    assert within_budget, "BA should still be within budget"
    assert len(warnings) > 0, "Should have warnings for approaching budget"
    print(f"   [WARN] {warnings[0]}")
    
    print("4. Updating tokens (exceeded budget)...")
    within_budget, warnings = tracker.update_tokens("ba", 90000, 16000)
    assert not within_budget, "BA should exceed budget"
    assert len(warnings) > 0, "Should have warnings for exceeded budget"
    print(f"   [ERROR] {warnings[0]}")
    
    print("5. Finishing BA stage...")
    metrics = tracker.finish_stage("ba")
    print(f"   Duration: {metrics.duration_minutes:.2f} minutes")
    print(f"   Budget status: {metrics.budget_status}")
    
    # Test Developer stage with timeout
    print("\n6. Starting Developer stage...")
    tracker.start_stage("developer")
    tracker.update_tokens("developer", 150000, 25000)
    
    print("7. Finishing Developer stage...")
    metrics = tracker.finish_stage("developer")
    print(f"   Duration: {metrics.duration_minutes:.2f} minutes")
    print(f"   Budget status: {metrics.budget_status}")
    
    # Check pipeline limit
    print("\n8. Checking pipeline safety limit...")
    within_limit, warning = tracker.check_pipeline_limit()
    if warning:
        print(f"   {warning}")
    else:
        print("   [OK] Within pipeline safety limit")
    
    # Get summary
    print("\n9. Getting summary...")
    summary = tracker.get_summary()
    print(f"   Total input tokens: {summary['total_tokens']['input']:,}")
    print(f"   Total output tokens: {summary['total_tokens']['output']:,}")
    print(f"   Pipeline usage: {summary['pipeline_safety']['percent']}%")
    
    print("\n[OK] Token tracker tests passed!\n")
    return tracker


def test_timeout_monitor():
    """Test timeout monitoring."""
    print("\n=== Testing Timeout Monitor ===\n")
    
    print("1. Creating timeout monitor for developer stage (60 min limit)...")
    monitor = TimeoutMonitor("developer")
    monitor.start()
    
    print("2. Checking timeout immediately (should be within limit)...")
    within_limit, warning = monitor.check()
    assert within_limit, "Should be within limit"
    assert warning is None, "Should have no warning"
    print("   [OK] Within limit")
    
    print("3. Getting elapsed time...")
    elapsed = monitor.get_elapsed_minutes()
    print(f"   Elapsed: {elapsed:.4f} minutes")
    
    print("\n[OK] Timeout monitor tests passed!\n")


def test_cost_estimation():
    """Test cost estimation."""
    print("\n=== Testing Cost Estimation ===\n")
    
    input_tokens = 586989
    output_tokens = 92025
    
    cost = estimate_cost(input_tokens, output_tokens)
    print(f"Input tokens: {input_tokens:,}")
    print(f"Output tokens: {output_tokens:,}")
    print(f"Estimated cost: ${cost:.2f}")
    
    assert cost > 0, "Cost should be positive"
    print("\n[OK] Cost estimation tests passed!\n")


def test_report_generation():
    """Test report generation."""
    print("\n=== Testing Report Generation ===\n")
    
    # Create temporary run directory
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = Path(tmpdir) / "feature-2-run-001"
        run_dir.mkdir(parents=True)
        
        # Create mock state.json
        state = {
            "run_id": "feature-2-run-001",
            "spec": "pipeline/features/feature-2-parts-stock-reservation.md",
            "design": "pipeline/planning/feature-2-parts-stock-reservation/implementation-plan.md",
            "stages": {
                "preflight": {
                    "status": "completed",
                    "timestamp": "2024-01-15T10:00:00Z",
                    "tokens": {"input": 4821, "output": 1893},
                    "budget": {"input": 5000, "output": 2000},
                    "budget_status": "within"
                },
                "ba": {
                    "status": "completed",
                    "timestamp": "2024-01-15T10:15:00Z",
                    "tokens": {"input": 78234, "output": 14567},
                    "budget": {"input": 80000, "output": 15000},
                    "budget_status": "within",
                    "time_minutes": 15.0
                },
                "design": {
                    "status": "completed",
                    "timestamp": "2024-01-15T10:35:00Z",
                    "tokens": {"input": 58123, "output": 11234},
                    "budget": {"input": 60000, "output": 12000},
                    "budget_status": "within",
                    "time_minutes": 20.0
                },
                "developer": {
                    "status": "completed",
                    "timestamp": "2024-01-15T11:45:00Z",
                    "tokens": {"input": 187456, "output": 28934},
                    "budget": {"input": 200000, "output": 30000},
                    "budget_status": "within",
                    "time_minutes": 58.0,
                    "time_limit_minutes": 60,
                    "timeout_status": "approaching",
                    "retries": 1
                },
                "tester": {
                    "status": "completed",
                    "timestamp": "2024-01-15T12:30:00Z",
                    "tokens": {"input": 98234, "output": 19123},
                    "budget": {"input": 100000, "output": 20000},
                    "budget_status": "within",
                    "time_minutes": 42.0,
                    "time_limit_minutes": 45,
                    "timeout_status": "within"
                },
                "reviewer": {
                    "status": "completed",
                    "timestamp": "2024-01-15T12:50:00Z",
                    "tokens": {"input": 145678, "output": 14234},
                    "budget": {"input": 150000, "output": 15000},
                    "budget_status": "within",
                    "time_minutes": 20.0
                },
                "memory": {
                    "status": "completed",
                    "timestamp": "2024-01-15T13:00:00Z",
                    "tokens": {"input": 9876, "output": 1987},
                    "budget": {"input": 10000, "output": 2000},
                    "budget_status": "within",
                    "time_minutes": 10.0
                },
                "delivery": {
                    "status": "completed",
                    "timestamp": "2024-01-15T13:10:00Z",
                    "tokens": {"input": 4567, "output": 987},
                    "budget": {"input": 5000, "output": 1000},
                    "budget_status": "within",
                    "time_minutes": 10.0,
                    "time_limit_minutes": 15,
                    "timeout_status": "within",
                    "pr_url": "https://github.com/owner/repo/pull/123"
                }
            },
            "approvals": [
                {"gate": "spec", "approver": "devisenapati", "timestamp": "2024-01-15T10:20:00Z", "decision": "approved"},
                {"gate": "design", "approver": "devisenapati", "timestamp": "2024-01-15T10:40:00Z", "decision": "approved"},
                {"gate": "completion", "approver": "devisenapati", "timestamp": "2024-01-15T13:05:00Z", "decision": "ship"}
            ],
            "total_tokens": {"input": 586989, "output": 92025, "total": 679014},
            "total_budget": {"input": 610000, "output": 97000},
            "budget_utilization": {"input_percent": 96.2, "output_percent": 94.9},
            "pipeline_budget_status": "within",
            "status": "completed",
            "finalized": True
        }
        
        print("1. Generating pipeline report...")
        report_path = generate_pipeline_report(
            run_dir=run_dir,
            state=state,
            spec_path="pipeline/features/feature-2-parts-stock-reservation.md",
            design_path="pipeline/planning/feature-2-parts-stock-reservation/implementation-plan.md"
        )
        
        assert report_path.exists(), "Report file should exist"
        print(f"   [OK] Report generated at: {report_path}")
        
        print("\n2. Reading report content...")
        content = report_path.read_text()
        
        # Verify key sections exist
        assert "# Pipeline Run Report" in content
        assert "## Overview" in content
        assert "## Token Consumption Summary" in content
        assert "## Time Spent Summary" in content
        assert "## Human Approvals" in content
        assert "## Stage Results" in content
        assert "## Issues & Warnings" in content
        assert "## Deliverables" in content
        assert "## Evidence Archive" in content
        print("   [OK] All required sections present")
        
        # Verify data is in report
        assert "586,989" in content, "Should show total input tokens"
        assert "92,025" in content, "Should show total output tokens"
        assert "96.2%" in content, "Should show budget utilization"
        assert "@devisenapati" in content, "Should show approver"
        assert "58.0 min" in content, "Should show developer time"
        print("   [OK] Data correctly populated")
        
        print("\n3. Report preview (first 50 lines):")
        print("   " + "-" * 70)
        lines = content.split("\n")
        for line in lines[:50]:
            print("   " + line)
        print("   " + "-" * 70)
        
        print(f"\n[OK] Report generation tests passed!")
        print(f"   Full report: {len(lines)} lines, {len(content)} characters")
        print(f"   Location: {report_path}")


def test_integration():
    """Test full integration: tracking -> state update -> report generation."""
    print("\n=== Testing Full Integration ===\n")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        run_dir = Path(tmpdir) / "feature-test-run-001"
        run_dir.mkdir(parents=True)
        
        print("1. Initializing tracker...")
        tracker = TokenTracker()
        
        print("2. Simulating pipeline execution...")
        
        # Preflight
        tracker.start_stage("preflight")
        tracker.update_tokens("preflight", 4800, 1900)
        tracker.finish_stage("preflight")
        
        # BA
        tracker.start_stage("ba")
        tracker.update_tokens("ba", 75000, 14000)
        tracker.finish_stage("ba")
        
        # Design
        tracker.start_stage("design")
        tracker.update_tokens("design", 55000, 11000)
        tracker.finish_stage("design")
        
        # Developer
        tracker.start_stage("developer")
        tracker.update_tokens("developer", 180000, 27000)
        tracker.finish_stage("developer")
        
        print("3. Creating state from tracker...")
        state = {
            "run_id": "feature-test-run-001",
            "spec": "pipeline/features/feature-test.md",
            "status": "completed",
        }
        state = tracker.save_to_state(state)
        
        print("4. Adding mock approvals...")
        state["approvals"] = [
            {"gate": "spec", "approver": "test", "timestamp": datetime.now(timezone.utc).isoformat(), "decision": "approved"}
        ]
        
        print("5. Generating report...")
        report_path = generate_pipeline_report(
            run_dir=run_dir,
            state=state,
            spec_path="pipeline/features/feature-test.md"
        )
        
        assert report_path.exists(), "Report should be generated"
        content = report_path.read_text()
        
        print("6. Verifying report content...")
        assert "feature-test-run-001" in content
        assert "180,000" in content  # Developer tokens
        assert "TOTAL" in content or "Total" in content
        print("   [OK] Report correctly generated from tracked data")
        
        print("\n[OK] Integration test passed!\n")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("TOKEN TRACKER AND REPORT GENERATOR TEST SUITE")
    print("=" * 80)
    
    try:
        # Run all tests
        tracker = test_token_tracker()
        test_timeout_monitor()
        test_cost_estimation()
        test_report_generation()
        test_integration()
        
        print("\n" + "=" * 80)
        print("[SUCCESS] ALL TESTS PASSED!")
        print("=" * 80)
        print("\nImplementation verified:")
        print("  [OK] Token tracking with budget enforcement")
        print("  [OK] Timeout monitoring")
        print("  [OK] Cost estimation")
        print("  [OK] PIPELINE-REPORT.md generation")
        print("  [OK] Full integration (tracking -> state -> report)")
        print("\nReady for use in pipeline orchestration!")
        print("=" * 80 + "\n")
        
    except AssertionError as e:
        print(f"\n[FAIL] TEST FAILED: {e}\n")
        raise
    except Exception as e:
        print(f"\n[ERROR] ERROR: {e}\n")
        raise
