"""Token capture utilities for agent handoff reporting.

This module provides utilities to capture token usage from agent handoffs
and wire it into the orchestration pipeline.
"""

import json
from pathlib import Path
from typing import Dict, Optional, Tuple


def read_handoff_tokens(handoff_path: Path) -> Tuple[int, int]:
    """Read token usage from an agent handoff file.
    
    Args:
        handoff_path: Path to the handoff JSON file
        
    Returns:
        Tuple of (input_tokens, output_tokens)
        Returns (0, 0) if handoff doesn't exist or doesn't contain token info
    """
    if not handoff_path.exists():
        return 0, 0
    
    try:
        handoff = json.loads(handoff_path.read_text(encoding="utf-8"))
        tokens_used = handoff.get("tokens_used", {})
        input_tokens = tokens_used.get("input", 0)
        output_tokens = tokens_used.get("output", 0)
        return input_tokens, output_tokens
    except (json.JSONDecodeError, KeyError, ValueError):
        return 0, 0


def create_handoff_with_tokens(
    stage: str,
    output_path: str,
    input_tokens: int,
    output_tokens: int,
    additional_data: Optional[Dict] = None
) -> Dict:
    """Create a handoff dictionary with token usage.
    
    Args:
        stage: Stage name (e.g., "ba", "developer")
        output_path: Path to the stage output file
        input_tokens: Number of input tokens consumed
        output_tokens: Number of output tokens consumed
        additional_data: Optional additional data to include in handoff
        
    Returns:
        Dictionary ready to be written as JSON handoff
    """
    from datetime import datetime, timezone
    
    handoff = {
        "stage": stage,
        "output": output_path,
        "tokens_used": {
            "input": input_tokens,
            "output": output_tokens
        },
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    
    if additional_data:
        handoff.update(additional_data)
    
    return handoff


def write_handoff(handoff_path: Path, handoff_data: Dict) -> None:
    """Write handoff data to file.
    
    Args:
        handoff_path: Path where handoff should be written
        handoff_data: Handoff dictionary to write
    """
    handoff_path.parent.mkdir(parents=True, exist_ok=True)
    handoff_path.write_text(json.dumps(handoff_data, indent=2), encoding="utf-8")


def estimate_tokens_from_text(text: str, model: str = "cl100k_base") -> int:
    """Estimate token count from text (fallback when actual count unavailable).

    This function performs LOCAL calculation with ZERO token cost.
    It does not make any API calls - it uses the tiktoken library to count
    tokens using the same encoding rules as GPT-4/Claude.

    Overhead: ~10-100ms per call, depending on text length.

    Args:
        text: Text to estimate tokens for
        model: Tokenizer model (cl100k_base for GPT-4, Claude)

    Returns:
        Estimated token count

    Note:
        This is for estimation only. Actual token counts from API are preferred.
        Requires tiktoken package: pip install tiktoken
        If tiktoken not available, falls back to character-based estimation.
    """
    try:
        import tiktoken
        enc = tiktoken.get_encoding(model)
        return len(enc.encode(text))
    except ImportError:
        # Fallback: very rough estimation (1 token ≈ 4 characters)
        return len(text) // 4


def get_stage_handoff_path(run_dir: Path, stage: str, attempt: int = 1) -> Path:
    """Get the expected handoff path for a stage.
    
    Args:
        run_dir: Run directory (e.g., pipeline/runs/feature-N-run-001/)
        stage: Stage name (e.g., "ba", "developer")
        attempt: Attempt number (default: 1)
        
    Returns:
        Path where handoff should be written/read
    """
    return run_dir / "handoffs" / f"{stage}-{attempt:03d}" / "handoff.json"


def extract_tokens_from_state(state: dict, stage: str) -> Tuple[int, int]:
    """Extract token counts for a stage from state.json.
    
    Args:
        state: State dictionary
        stage: Stage name
        
    Returns:
        Tuple of (input_tokens, output_tokens)
        Returns (0, 0) if stage not in state or no token data
    """
    stages = state.get("stages", {})
    stage_data = stages.get(stage, {})
    tokens = stage_data.get("tokens", {})
    return tokens.get("input", 0), tokens.get("output", 0)


# Template for agents to include in their output
AGENT_HANDOFF_TEMPLATE = """
## Token Usage Reporting for Agents

Agents SHOULD report token usage in their handoff files for budget tracking.

### Handoff JSON Format

```json
{
  "stage": "ba",
  "output": "pipeline/features/feature-N-<slug>.md",
  "tokens_used": {
    "input": 75234,
    "output": 14567
  },
  "timestamp": "2024-01-15T10:15:00Z",
  "files_changed": ["pipeline/features/feature-2-parts-stock-reservation.md"],
  "status": "success"
}
```

### How to Get Token Counts

**If using API directly:**
```python
response = client.chat.completions.create(...)
input_tokens = response.usage.prompt_tokens
output_tokens = response.usage.completion_tokens
```

**If using Claude Code or similar:**
Check if the agent provides token usage in its response metadata.

**If token counts unavailable:**
```python
from pipeline.token_capture import estimate_tokens_from_text

input_tokens = estimate_tokens_from_text(input_text)
output_tokens = estimate_tokens_from_text(output_text)
```

### Where to Write Handoff

```python
from pipeline.token_capture import write_handoff, create_handoff_with_tokens

handoff_data = create_handoff_with_tokens(
    stage="ba",
    output_path="pipeline/features/feature-N-spec.md",
    input_tokens=75234,
    output_tokens=14567,
    additional_data={
        "files_changed": ["pipeline/features/feature-2-spec.md"],
        "status": "success"
    }
)

write_handoff(handoff_path, handoff_data)
```
"""
