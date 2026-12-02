"""Run a source-backed Feature 1 to Feature 2 memory round trip."""

import argparse
import json
import subprocess
from pathlib import Path

from memory_pipeline.adapters import LocalEmbedder, training_tokenizer
from memory_pipeline.core import Candidate, JsonStore, MemoryError, Namespace, WriteHook
from memory_pipeline.feature2 import prepare_input


ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, type=Path, help="Local persistent JSON store path")
    parser.add_argument("--repository", required=True, help="Repository namespace, e.g. owner/repo")
    parser.add_argument("--environment", required=True, help="Actual environment namespace")
    args = parser.parse_args()
    branch = subprocess.run(
        ["git", "-C", str(ROOT), "branch", "--show-current"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    namespace = Namespace(args.repository, branch, args.environment)
    store = JsonStore(args.store)
    store.initialize()
    embedder = LocalEmbedder()
    count_tokens = training_tokenizer()
    hook = WriteHook(store, ROOT, namespace, embedder)
    candidates = [
        Candidate(
            "booking-overlap",
            "Intervals are treated as half-open (`[start, end)`), so adjacent bookings whose end and start times are equal do not overlap.",
            "semantic", "approved", "feature-1", ("booking",), "feature-1", "decision",
            "pipeline/decisions/feature-1-decisions.md", importance="high",
        ),
        Candidate(
            "reservation-atomicity",
            "The availability check and reservation write must happen as one atomic, protected operation.",
            "semantic", "current", "feature-2", ("reservation",), "feature-2", "rule",
            "pipeline/rules/no-over-reservation.md", "repository", "high",
        ),
        Candidate(
            "overlap-defect",
            "At that point I stopped reproducing the defect and chose the interval-overlap predicate and half-open boundary semantics.",
            "episodic", "approved", "feature-1", ("booking",), "feature-1", "regression",
            "pipeline/decisions/feature-1-decisions.md",
        ),
    ]
    try:
        receipts = {item.id: hook.submit(item) for item in candidates}
        outcomes = {key: future.result() for key, future in receipts.items()}
    finally:
        hook.close()
    task = "Review Feature 2 reservation atomicity and its relationship to existing job booking."
    execution_input, selected = prepare_input(task, JsonStore(args.store), ROOT, namespace, embedder, count_tokens)
    block = execution_input.split("\n\n", 1)[1]
    print(json.dumps({
        "writes": outcomes, "selected": selected, "memory_tokens_cl100k_base": count_tokens(block),
        "memory_ceiling": 500, "execution_input": execution_input,
    }, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (MemoryError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Memory demonstration failed: {exc}") from exc
