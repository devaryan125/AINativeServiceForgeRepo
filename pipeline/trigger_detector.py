#!/usr/bin/env python3
"""
Universal Trigger Detection for AI Orchestration Pipeline

This script can be used by any AI platform to detect and validate the
orchestration pipeline trigger phrase.

Usage:
    python trigger_detector.py "<user input>"

Returns:
    0 - Trigger detected, outputs JSON with parsed intent
    1 - No trigger detected
"""

import sys
import re
import json


TRIGGER_PATTERN = r'^(develop|build|implement|create|add)\s+this\s+feature:\s*(.+)$'
TRIGGER_FLAGS = re.IGNORECASE | re.MULTILINE


def detect_trigger(user_input: str) -> dict | None:
    """
    Detects if the user input matches the orchestration trigger pattern.
    
    Args:
        user_input: The raw user input string
        
    Returns:
        dict with 'action', 'intent', and 'triggered' if matched, None otherwise
    """
    match = re.search(TRIGGER_PATTERN, user_input.strip(), TRIGGER_FLAGS)
    
    if match:
        return {
            "triggered": True,
            "action": match.group(1).lower(),
            "intent": match.group(2).strip(),
            "original": user_input.strip(),
            "next_steps": [
                "Load pipeline/orchestration.md",
                "Act as interactive orchestrator",
                "Start with Preflight stage",
                "Do NOT write code directly"
            ],
            "required_files": [
                ".ai-instructions.md",
                "pipeline/orchestration.md",
                "AGENTS.md"
            ]
        }
    
    return None


def main():
    if len(sys.argv) < 2:
        print("Usage: python trigger_detector.py \"<user input>\"", file=sys.stderr)
        sys.exit(2)
    
    user_input = " ".join(sys.argv[1:])
    result = detect_trigger(user_input)
    
    if result:
        print(json.dumps(result, indent=2))
        sys.exit(0)
    else:
        print(json.dumps({
            "triggered": False,
            "message": "No orchestration trigger detected",
            "expected_pattern": "develop|build|implement|create|add this feature: <intent>"
        }, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
