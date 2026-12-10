"""Test agent handoff token reporting.

This verifies that token capture from agent handoffs works correctly.
"""

import json
import tempfile
from pathlib import Path

from pipeline.token_capture import (
    read_handoff_tokens,
    create_handoff_with_tokens,
    write_handoff,
    get_stage_handoff_path,
    estimate_tokens_from_text
)
from pipeline.orchestrator_helper import (
    finish_stage_with_handoff_tokens,
    print_token_summary
)
from pipeline.token_tracker import TokenTracker


def test_handoff_creation():
    """Test creating a handoff with token usage."""
    print("\n=== Test: Handoff Creation ===\n")
    
    handoff = create_handoff_with_tokens(
        stage="ba",
        output_path="pipeline/features/feature-N-spec.md",
        input_tokens=75234,
        output_tokens=14567,
        additional_data={"files_changed": ["spec.md"], "status": "success"}
    )
    
    assert handoff["stage"] == "ba"
    assert handoff["tokens_used"]["input"] == 75234
    assert handoff["tokens_used"]["output"] == 14567
    assert handoff["files_changed"] == ["spec.md"]
    assert "timestamp" in handoff
    
    print("[OK] Handoff created with token usage")
    print(f"     Input tokens: {handoff['tokens_used']['input']:,}")
    print(f"     Output tokens: {handoff['tokens_used']['output']:,}")


def test_handoff_read_write():
    """Test writing and reading handoffs."""
    print("\n=== Test: Handoff Read/Write ===\n")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        handoff_path = Path(tmpdir) / "handoff.json"
        
        # Create and write handoff
        handoff_data = create_handoff_with_tokens(
            stage="developer",
            output_path="code committed",
            input_tokens=187456,
            output_tokens=28934
        )
        
        write_handoff(handoff_path, handoff_data)
        
        assert handoff_path.exists()
        print("[OK] Handoff written to file")
        
        # Read handoff
        input_tokens, output_tokens = read_handoff_tokens(handoff_path)
        
        assert input_tokens == 187456
        assert output_tokens == 28934
        print("[OK] Handoff read correctly")
        print(f"     Input tokens: {input_tokens:,}")
        print(f"     Output tokens: {output_tokens:,}")


def test_missing_handoff():
    """Test handling of missing handoff file."""
    print("\n=== Test: Missing Handoff ===\n")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        handoff_path = Path(tmpdir) / "nonexistent.json"
        
        input_tokens, output_tokens = read_handoff_tokens(handoff_path)
        
        assert input_tokens == 0
        assert output_tokens == 0
        print("[OK] Missing handoff returns (0, 0)")


def test_handoff_without_tokens():
    """Test handoff file that exists but has no token data."""
    print("\n=== Test: Handoff Without Tokens ===\n")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        handoff_path = Path(tmpdir) / "handoff.json"
        
        # Write handoff without tokens_used
        handoff_data = {
            "stage": "ba",
            "output": "spec.md",
            "timestamp": "2024-01-15T10:00:00Z"
        }
        
        handoff_path.write_text(json.dumps(handoff_data))
        
        input_tokens, output_tokens = read_handoff_tokens(handoff_path)
        
        assert input_tokens == 0
        assert output_tokens == 0
        print("[OK] Handoff without tokens returns (0, 0)")


def test_stage_handoff_path():
    """Test handoff path generation."""
    print("\n=== Test: Stage Handoff Path ===\n")

    run_dir = Path("pipeline/runs/feature-2-run-001")

    path = get_stage_handoff_path(run_dir, "ba", attempt=1)
    expected = run_dir / "handoffs" / "ba-001" / "handoff.json"
    assert path == expected
    print(f"[OK] BA handoff path: {path}")

    path = get_stage_handoff_path(run_dir, "developer", attempt=2)
    expected = run_dir / "handoffs" / "developer-002" / "handoff.json"
    assert path == expected
    print(f"[OK] Developer handoff path (attempt 2): {path}")


def test_token_estimation():
    """Test token estimation from text."""
    print("\n=== Test: Token Estimation ===\n")
    
    text = "This is a test sentence for token estimation."
    
    # This will use fallback estimation if tiktoken not available
    estimated = estimate_tokens_from_text(text)
    
    # Should be roughly text length / 4
    expected_range = (len(text) // 5, len(text) // 3)
    assert expected_range[0] <= estimated <= expected_range[1]
    
    print(f"[OK] Token estimation works")
    print(f"     Text length: {len(text)} characters")
    print(f"     Estimated tokens: {estimated}")


def test_full_handoff_workflow():
    """Test complete workflow: agent writes handoff, orchestrator reads it."""
    print("\n=== Test: Full Handoff Workflow ===\n")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Simulate agent writing handoff
        print("1. Agent executes and writes handoff...")
        handoff_dir = tmpdir / "handoffs" / "ba-001"
        handoff_path = handoff_dir / "handoff.json"
        
        agent_handoff = create_handoff_with_tokens(
            stage="ba",
            output_path="pipeline/features/feature-test.md",
            input_tokens=78234,
            output_tokens=14567,
            additional_data={"status": "success"}
        )
        
        write_handoff(handoff_path, agent_handoff)
        print(f"   [OK] Agent wrote handoff to {handoff_path}")
        
        # Simulate orchestrator reading handoff
        print("\n2. Orchestrator reads handoff and captures tokens...")
        input_tokens, output_tokens = read_handoff_tokens(handoff_path)
        
        assert input_tokens == 78234
        assert output_tokens == 14567
        print(f"   [OK] Orchestrator captured tokens")
        print(f"       Input: {input_tokens:,}")
        print(f"       Output: {output_tokens:,}")
        
        # Update tracker
        print("\n3. Orchestrator updates TokenTracker...")
        tracker = TokenTracker()
        tracker.start_stage("ba")
        within_budget, warnings = tracker.update_tokens("ba", input_tokens, output_tokens)
        metrics = tracker.finish_stage("ba")
        
        assert within_budget
        assert metrics.input_tokens == input_tokens
        assert metrics.output_tokens == output_tokens
        print(f"   [OK] TokenTracker updated")
        print(f"       Budget status: {metrics.budget_status}")
        
        print("\n[SUCCESS] Full workflow test passed!")


def test_integration_with_summary():
    """Test integration with token summary printing."""
    print("\n=== Test: Integration with Summary ===\n")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create tracker and simulate multiple stages
        tracker = TokenTracker()
        
        # Stage 1: BA
        handoff = create_handoff_with_tokens("ba", "spec.md", 75000, 14000)
        write_handoff(tmpdir / "ba-handoff.json", handoff)
        
        tracker.start_stage("ba")
        inp, out = read_handoff_tokens(tmpdir / "ba-handoff.json")
        tracker.update_tokens("ba", inp, out)
        tracker.finish_stage("ba")
        
        # Stage 2: Developer
        handoff = create_handoff_with_tokens("developer", "code", 180000, 27000)
        write_handoff(tmpdir / "dev-handoff.json", handoff)
        
        tracker.start_stage("developer")
        inp, out = read_handoff_tokens(tmpdir / "dev-handoff.json")
        tracker.update_tokens("developer", inp, out)
        tracker.finish_stage("developer")
        
        # Print summary
        print_token_summary(tracker)
        
        summary = tracker.get_summary()
        assert summary['total_tokens']['input'] == 255000
        assert summary['total_tokens']['output'] == 41000
        
        print("[SUCCESS] Integration test passed!")


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("AGENT HANDOFF TOKEN REPORTING TEST SUITE")
    print("=" * 70)
    
    try:
        test_handoff_creation()
        test_handoff_read_write()
        test_missing_handoff()
        test_handoff_without_tokens()
        test_stage_handoff_path()
        test_token_estimation()
        test_full_handoff_workflow()
        test_integration_with_summary()
        
        print("\n" + "=" * 70)
        print("[SUCCESS] ALL HANDOFF TOKEN TESTS PASSED!")
        print("=" * 70)
        print("\nVerified:")
        print("  [OK] Handoff creation with token data")
        print("  [OK] Handoff read/write operations")
        print("  [OK] Missing handoff handling")
        print("  [OK] Handoff without token data")
        print("  [OK] Handoff path generation")
        print("  [OK] Token estimation fallback")
        print("  [OK] Full agent->orchestrator workflow")
        print("  [OK] Integration with TokenTracker")
        print("\nAgent handoff token reporting is production ready!")
        print("=" * 70 + "\n")
        
    except AssertionError as e:
        print(f"\n[FAIL] Test failed: {e}\n")
        raise
    except Exception as e:
        print(f"\n[ERROR] Error: {e}\n")
        raise
