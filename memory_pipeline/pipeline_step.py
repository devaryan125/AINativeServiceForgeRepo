"""Bounded memory handoffs for the existing interactive feature orchestrator."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from memory_pipeline.adapters import LocalEmbedder, training_tokenizer
from memory_pipeline.core import (
    CEILING, IDENTIFIER, SENSITIVE, Candidate, JsonStore, MemoryError, Namespace, WriteHook, retrieve,
)


ROOT = Path(__file__).resolve().parent.parent


class StageEmbedder:
    model_id = LocalEmbedder.model_id

    def __init__(self):
        self.adapter = None

    def embed(self, text):
        if self.adapter is None:
            self.adapter = LocalEmbedder(offline=True)
        return self.adapter.embed(text)


def git(root, *arguments):
    return subprocess.run(
        ["git", *arguments], cwd=root, check=True, capture_output=True,
        text=True, encoding="utf-8", timeout=30,
    ).stdout.strip()


def current_namespace(root, repository, environment):
    branch = git(root, "branch", "--show-current")
    if not branch:
        raise MemoryError("detached HEAD has no branch namespace; select a branch before memory handoff")
    return Namespace(repository, branch, environment)


def committed_source(root, source_path):
    path = (root / source_path).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise MemoryError("memory source must be a file inside the repository")
    relative = path.relative_to(root.resolve()).as_posix()
    git(root, "ls-files", "--error-unmatch", "--", relative)
    if git(root, "diff", "HEAD", "--", relative):
        raise MemoryError(f"memory source has uncommitted changes: {relative}")
    return relative, hashlib.sha256(path.read_bytes()).hexdigest()


def retrieve_stage(root, store, namespace, role, feature, topics, required_ids, query,
                   *, embedder=None, count_tokens=None):
    if role not in {"ba", "developer"}:
        raise ValueError("memory retrieval role must be ba or developer")
    if not topics:
        raise ValueError("at least one relevant topic is required")
    if any(not IDENTIFIER.fullmatch(value) for value in {feature, *topics, *required_ids}):
        raise ValueError("feature, topics and mandatory IDs must be valid identifiers")
    if SENSITIVE.search(query):
        raise ValueError("use a sanitized feature query, not credentials or raw transcripts")
    records = store.load()
    sources = {}
    for record in records:
        ns = record["namespace"]
        if ns["repository"] != namespace.repository:
            continue
        if record["scope"] != "repository" and ns != asdict(namespace):
            continue
        if record["status"] in {"superseded", "rejected"}:
            continue
        if record["status"] == "proposed":
            if record["id"] in required_ids:
                raise MemoryError("a proposed fact cannot satisfy mandatory memory")
            if role != "ba":
                continue
        if topics.intersection(record["topics"]) or record["id"] in required_ids:
            path, digest = committed_source(root, record["source_path"])
            sources[record["id"]] = {"path": path, "sha256": digest}
    counter = count_tokens if count_tokens is not None else training_tokenizer()
    block, ids = retrieve(
        store, root, namespace, feature, topics, query,
        embedder if embedder is not None else StageEmbedder(), counter,
        required_ids=required_ids, include_proposals=role == "ba",
    )
    return {
        "operation": "retrieve", "role": role, "feature": feature,
        "namespace": asdict(namespace), "revision": git(root, "rev-parse", "HEAD"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "selected_ids": ids, "sources": {key: sources[key] for key in ids},
        "required_ids": sorted(required_ids), "topics": sorted(topics),
        "memory_block": block, "memory_tokens_cl100k_base": counter(block),
        "memory_ceiling": CEILING,
    }


def remember(root, store, namespace, candidate, approval_ref, approved_source_sha256, *,
             embedder=None, completion_state=None):
    if completion_state is not None:
        from pipeline.controls import completion_write_approval

        proposed = {"store_path": str(store.path.resolve()), "namespace": asdict(namespace),
                    "candidate": {**asdict(candidate), "topics": list(candidate.topics)},
                    "source_sha256": approved_source_sha256}
        completion_ref = completion_write_approval(completion_state, root, proposed)
        if approval_ref and approval_ref != completion_ref:
            raise ValueError("Memory approval reference must match the completion approval")
        approval_ref = completion_ref
    if not approval_ref or not approval_ref.strip() or SENSITIVE.search(approval_ref):
        raise ValueError("an explicit, sanitized human approval reference is required")
    if candidate.status != "approved":
        raise ValueError("pipeline writes require an approved candidate")
    path, digest = committed_source(root, candidate.source_path)
    if digest != approved_source_sha256:
        raise MemoryError("source changed since human approval; obtain renewed approval")
    revision = git(root, "rev-parse", "HEAD")
    store_before = hashlib.sha256(store.path.read_bytes()).hexdigest() if store.path.exists() else None
    store.initialize()
    for existing in store.load():
        if existing["namespace"] != asdict(namespace):
            continue
        if existing["id"] == candidate.id:
            expected = asdict(candidate)
            expected["topics"] = list(candidate.topics)
            if any(existing.get(key) != value for key, value in expected.items()):
                raise MemoryError("existing record differs; human-approved memory maintenance is required")
        elif existing["fact"] == candidate.fact and existing["source_path"] == candidate.source_path:
            raise MemoryError(f"fact already exists under ID {existing['id']}; use that ID")
    writer = WriteHook(store, root, namespace, embedder if embedder is not None else StageEmbedder())
    try:
        outcome = writer.submit(candidate, source_revision=revision, approval_ref=approval_ref).result()
    finally:
        writer.close()
    return {
        "operation": "remember", "id": candidate.id, "outcome": outcome,
        "namespace": asdict(namespace), "source_path": path,
        "store_path": str(store.path.resolve()),
        "store_before_sha256": store_before,
        "store_after_sha256": hashlib.sha256(store.path.read_bytes()).hexdigest(),
        "source_sha256": digest, "source_revision": revision, "approval_ref": approval_ref,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    read = commands.add_parser("retrieve")
    write = commands.add_parser("remember")
    initialize = commands.add_parser("init")
    initialize.add_argument("--store", required=True, type=Path)
    for command in (read, write):
        command.add_argument("--store", required=True, type=Path)
        command.add_argument("--repository", required=True)
        command.add_argument("--environment", required=True)
        command.add_argument("--feature", required=True)
        command.add_argument("--topic", action="append", required=True)
    read.add_argument("--role", choices=("ba", "developer"), required=True)
    read.add_argument("--query", required=True)
    read.add_argument("--required-id", action="append", default=[])
    write.add_argument("--id", required=True)
    write.add_argument("--fact", required=True)
    write.add_argument("--kind", choices=("semantic", "procedural", "episodic"), default="semantic")
    write.add_argument("--scope", choices=("branch", "repository"), default="branch")
    write.add_argument("--source-path", required=True)
    write.add_argument("--approval-ref", default="")
    write.add_argument("--completion-state", type=Path,
                       help="Reuse an exact write authorized by the combined completion approval")
    write.add_argument("--approved-source-sha256", required=True)
    args = parser.parse_args()
    try:
        if args.operation == "init":
            store = JsonStore(args.store)
            existed = store.path.exists()
            store.initialize()
            print(json.dumps({"operation": "init", "outcome": "existing" if existed else "initialized",
                              "records": len(store.load())}))
            return 0
        namespace = current_namespace(ROOT, args.repository, args.environment)
        store = JsonStore(args.store)
        if args.operation == "retrieve":
            receipt = retrieve_stage(ROOT, store, namespace, args.role, args.feature,
                                     set(args.topic), set(args.required_id), args.query)
        else:
            candidate = Candidate(
                args.id, args.fact, args.kind, "approved", args.feature, tuple(args.topic),
                args.feature, "human-approved-decision", args.source_path, args.scope,
            )
            receipt = remember(ROOT, store, namespace, candidate, args.approval_ref or None,
                               args.approved_source_sha256, completion_state=args.completion_state)
        print(json.dumps(receipt, indent=2))
        return 0
    except (MemoryError, OSError, UnicodeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"Memory handoff stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
