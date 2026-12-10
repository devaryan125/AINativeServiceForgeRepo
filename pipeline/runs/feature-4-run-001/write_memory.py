#!/usr/bin/env python3
"""Write Feature 4 decisions to memory store."""

import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent

# Decision 1: Timestamp update semantics
result1 = subprocess.run([
    sys.executable, "-m", "memory_pipeline.pipeline_step", "remember",
    "--store", "memory_pipeline/memory_store.json",
    "--repository", "devaryan125/AINativeServiceForgeRepo",
    "--environment", "local",
    "--feature", "feature-4",
    "--topic", "timestamp",
    "--id", "timestamp-update-semantics",
    "--fact", "A part's `lastUpdated` timestamp is updated only when a reservation successfully changes stock state. Failed reservations (insufficient stock, invalid job, critic rejection) do not update timestamps. Idempotent replays of already-accepted reservations do not update timestamps.",
    "--kind", "semantic",
    "--scope", "repository",
    "--source-path", "pipeline/decisions/feature-4-decisions.md",
    "--approval-ref", "Human spec approval 2024-01-15, design approval 2024-01-15, SHIP verdict docs/reviews/feature-4-review.md",
    "--approved-source-sha256", "06d13a6327019acbe32db81efeefbdc618367a1c6f9f89f30593a729532933fd"
], cwd=ROOT, capture_output=True, text=True)

print("Decision 1: Timestamp update semantics")
print(result1.stdout)
if result1.returncode != 0:
    print(f"Error: {result1.stderr}", file=sys.stderr)
    sys.exit(1)

# Decision 2: Timestamp format
result2 = subprocess.run([
    sys.executable, "-m", "memory_pipeline.pipeline_step", "remember",
    "--store", "memory_pipeline/memory_store.json",
    "--repository", "devaryan125/AINativeServiceForgeRepo",
    "--environment", "local",
    "--feature", "feature-4",
    "--topic", "timestamp",
    "--topic", "format",
    "--id", "timestamp-format-convention",
    "--fact", "The backend stores timestamps as `LocalDateTime` and serializes to JSON in ISO 8601 format (`\"2024-01-15T14:30:00\"`). The frontend displays timestamps using Angular DatePipe with format `\"yyyy-MM-dd HH:mm\"` (e.g., \"2024-01-15 14:30\").",
    "--kind", "semantic",
    "--scope", "repository",
    "--source-path", "pipeline/decisions/feature-4-decisions.md",
    "--approval-ref", "Human spec approval 2024-01-15, design approval 2024-01-15, SHIP verdict docs/reviews/feature-4-review.md",
    "--approved-source-sha256", "06d13a6327019acbe32db81efeefbdc618367a1c6f9f89f30593a729532933fd"
], cwd=ROOT, capture_output=True, text=True)

print("\nDecision 2: Timestamp format convention")
print(result2.stdout)
if result2.returncode != 0:
    print(f"Error: {result2.stderr}", file=sys.stderr)
    sys.exit(1)

# Decision 3: Batch timestamp consistency
result3 = subprocess.run([
    sys.executable, "-m", "memory_pipeline.pipeline_step", "remember",
    "--store", "memory_pipeline/memory_store.json",
    "--repository", "devaryan125/AINativeServiceForgeRepo",
    "--environment", "local",
    "--feature", "feature-4",
    "--topic", "timestamp",
    "--topic", "reservation",
    "--id", "batch-timestamp-consistency",
    "--fact", "When a batch reservation affects multiple parts (e.g., Parts 101 and 102), all parts receive the same `lastUpdated` timestamp value. This is achieved by capturing `LocalDateTime.now()` once at the start of the timestamp-update loop and using that value for all parts.",
    "--kind", "semantic",
    "--scope", "repository",
    "--source-path", "pipeline/decisions/feature-4-decisions.md",
    "--approval-ref", "Human spec approval 2024-01-15, design approval 2024-01-15, SHIP verdict docs/reviews/feature-4-review.md",
    "--approved-source-sha256", "06d13a6327019acbe32db81efeefbdc618367a1c6f9f89f30593a729532933fd"
], cwd=ROOT, capture_output=True, text=True)

print("\nDecision 3: Batch timestamp consistency")
print(result3.stdout)
if result3.returncode != 0:
    print(f"Error: {result3.stderr}", file=sys.stderr)
    sys.exit(1)

print("\n✅ All memory writes successful")
