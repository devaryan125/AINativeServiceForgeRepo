#!/bin/bash
# Orchestration Pipeline Trigger Hook
# Runs before every user prompt to detect "develop this feature" triggers

PROMPT="$1"

# Pattern match for trigger phrases (case insensitive)
if echo "$PROMPT" | grep -qiE "^(develop|build|implement|create|add) this feature:"; then
    # Extract the intent (everything after "feature:")
    INTENT=$(echo "$PROMPT" | sed -nE 's/^.* feature:\s*(.+)$/\1/ip')

    # Inject orchestration context
    cat <<'ORCHESTRATION_MODE'

================================================================================
🎯 ORCHESTRATION MODE ACTIVATED
================================================================================

TRIGGER DETECTED: "develop this feature"
INTENT: User wants to build a new feature through the pipeline

YOU ARE NOW THE ORCHESTRATOR.

Your role is to coordinate the pipeline stages defined in pipeline/orchestration.md.
You do NOT write code yourself - you delegate to specialized agents.

CRITICAL RULES:
1. Follow pipeline/orchestration.md stages 0-7 in order
2. Never skip stages or approvals
3. Track state in ~/.serviceforge/runs/feature-N-run-001/state.json
4. Use Agent tool to call: ba-agent, design-agent, developer-agent, tester-agent, review-agent
5. Wait for human approval at gates (after BA, after Design)
6. DO NOT explore, ask questions, or write code directly
7. Execute the pipeline immediately

NEXT ACTION: Run Stage 0 (Preflight) checks
Then proceed to Stage 1 (BA agent) to generate the feature spec.

pipeline/orchestration.md is your complete instruction manual.
================================================================================

ORCHESTRATION_MODE

fi

exit 0
