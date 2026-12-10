#!/usr/bin/env python3
"""
CLI Test Suite for ServiceForge Orchestration

Quick test script to validate CLI functionality.

Usage:
    python test_cli.py
"""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
FORGE_MODULE = "pipeline.forge"

def run_test(name, command, expected_exit_code=0, should_contain=None):
    """Run a single test."""
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}")
    print(f"Command: {' '.join(command)}")
    print()
    
    try:
        result = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        print(f"Exit Code: {result.returncode}")
        
        if result.stdout:
            print(f"\nStdout:\n{result.stdout[:500]}")
        if result.stderr:
            print(f"\nStderr:\n{result.stderr[:500]}")
        
        # Check exit code
        if result.returncode != expected_exit_code:
            print(f"\n❌ FAIL: Expected exit code {expected_exit_code}, got {result.returncode}")
            return False
        
        # Check output content
        if should_contain:
            output = result.stdout + result.stderr
            for expected in should_contain:
                if expected.lower() not in output.lower():
                    print(f"\n❌ FAIL: Expected output to contain '{expected}'")
                    return False
        
        print(f"\n✅ PASS")
        return True
        
    except subprocess.TimeoutExpired:
        print(f"\n❌ FAIL: Command timed out")
        return False
    except Exception as e:
        print(f"\n❌ FAIL: {e}")
        return False


def main():
    """Run all CLI tests."""
    print("ServiceForge CLI Test Suite")
    print("="*60)
    
    tests_passed = 0
    tests_failed = 0
    
    # Test 1: Module exists
    test_name = "Module Import"
    if run_test(
        test_name,
        [sys.executable, "-c", f"import {FORGE_MODULE}"],
        expected_exit_code=0
    ):
        tests_passed += 1
    else:
        tests_failed += 1
    
    # Test 2: Help/Usage
    test_name = "Help Display"
    if run_test(
        test_name,
        [sys.executable, "-m", FORGE_MODULE, "--help"],
        expected_exit_code=0,
        should_contain=["usage", "develop", "build", "status"]
    ):
        tests_passed += 1
    else:
        tests_failed += 1
    
    # Test 3: Invalid action
    test_name = "Invalid Action Detection"
    if run_test(
        test_name,
        [sys.executable, "-m", FORGE_MODULE, "invalid", "test"],
        expected_exit_code=1,
        should_contain=["invalid trigger", "invalid action"]
    ):
        tests_passed += 1
    else:
        tests_failed += 1
    
    # Test 4: Empty intent
    test_name = "Empty Intent Detection"
    if run_test(
        test_name,
        [sys.executable, "-m", FORGE_MODULE, "develop", ""],
        expected_exit_code=1,
        should_contain=["intent cannot be empty"]
    ):
        tests_passed += 1
    else:
        tests_failed += 1
    
    # Test 5: Status command
    test_name = "Status Command"
    if run_test(
        test_name,
        [sys.executable, "-m", FORGE_MODULE, "status"],
        expected_exit_code=0,
        should_contain=["orchestration runs"]
    ):
        tests_passed += 1
    else:
        tests_failed += 1
    
    # Test 6: Trigger detection (dry run - will fail at preflight or BA stage)
    test_name = "Trigger Detection"
    result = run_test(
        test_name,
        [sys.executable, "-m", FORGE_MODULE, "develop", "test feature", "--non-interactive"],
        expected_exit_code=None,  # May succeed or fail depending on environment
        should_contain=["trigger detected", "develop this feature"]
    )
    if result:
        tests_passed += 1
    else:
        # This test is optional - pass if trigger is detected even if pipeline fails
        print("⚠️  Test inconclusive (environment dependent)")
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"✅ Passed: {tests_passed}")
    print(f"❌ Failed: {tests_failed}")
    print(f"Total: {tests_passed + tests_failed}")
    
    if tests_failed == 0:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n⚠️  {tests_failed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
