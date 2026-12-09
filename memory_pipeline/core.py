"""Source-backed storage and just-in-time memory retrieval."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import tempfile
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import BoundedSemaphore
from typing import Callable, Protocol


CEILING = 500
KINDS = {"semantic", "procedural", "episodic"}
STATUSES = {"current", "approved", "proposed", "superseded", "rejected"}
IDENTIFIER = re.compile(r"^[A-Za-z0-9._/-]{1,160}$")
SENSITIVE = re.compile(
    r"(?i)(?:password|secret|api[_ -]?key|access[_ -]?token)\s*[:=]"
    r"|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    r"|(?:sk|ghp|github_pat)_[A-Za-z0-9_-]{12,}"
)
LOGGER = logging.getLogger(__name__)


class MemoryError(RuntimeError):
    """A memory operation failed and must be reported to the caller."""


class Embedder(Protocol):
    @property
    def model_id(self) -> str: ...

    def embed(self, text: str) -> list[float]: ...


@dataclass(frozen=True)
class Namespace:
    repository: str
    branch: str
    environment: str

    def __post_init__(self) -> None:
        for value in (self.repository, self.branch, self.environment):
            if not IDENTIFIER.fullmatch(value):
                raise ValueError("namespace values must be nonempty identifiers")


@dataclass(frozen=True)
class Candidate:
    id: str
    fact: str
    kind: str
    status: str
    feature: str
    topics: tuple[str, ...]
    source_task: str
    source_turn: str
    source_path: str
    scope: str = "branch"
    importance: str = "medium"


def _source(root: Path, source_path: str) -> tuple[str, str]:
    path = (root / source_path).resolve()
    if not path.is_relative_to(root.resolve()) or path == root.resolve():
        raise MemoryError("source must be a file inside the repository")
    try:
        contents = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise MemoryError(f"source unavailable: {source_path}") from exc
    return contents, hashlib.sha256(contents.encode("utf-8")).hexdigest()


def _candidate_valid(candidate: Candidate, root: Path) -> str:
    if candidate.kind not in KINDS or candidate.status not in STATUSES:
        raise ValueError("invalid memory type or status")
    if candidate.scope not in {"branch", "repository"}:
        raise ValueError("invalid scope")
    if candidate.importance not in {"high", "medium", "low"}:
        raise ValueError("invalid importance")
    for value in (candidate.id, candidate.feature, candidate.source_task, candidate.source_turn):
        if not IDENTIFIER.fullmatch(value):
            raise ValueError("invalid candidate identifier")
    if not candidate.topics or any(not IDENTIFIER.fullmatch(topic) for topic in candidate.topics):
        raise ValueError("at least one valid topic is required")
    if (
        not candidate.fact.strip()
        or "\n" in candidate.fact
        or len(candidate.fact) > 500
        or SENSITIVE.search(candidate.fact)
        or SENSITIVE.search(candidate.source_path)
    ):
        raise ValueError("candidate is not an eligible sanitized atomic fact")
    contents, digest = _source(root, candidate.source_path)
    if candidate.fact not in contents:
        raise ValueError("candidate fact is not an exact source excerpt")
    return digest


class JsonStore:
    """A local structured index and persistent episodic vector store in one file."""

    def __init__(self, path: Path):
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.path.open("x", encoding="utf-8") as file:
                json.dump({"version": 1, "records": []}, file)
        except FileExistsError:
            self.load()
        except OSError as exc:
            raise MemoryError(f"cannot initialize store: {self.path}") from exc

    def load(self) -> list[dict]:
        try:
            with self.path.open(encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("records"), list):
                raise ValueError("invalid store format")
            return data["records"]
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            raise MemoryError(f"cannot read memory store: {self.path}") from exc

    def save(self, records: list[dict]) -> None:
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as file:
                temporary = Path(file.name)
                json.dump({"version": 1, "records": records}, file, ensure_ascii=False, indent=2)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.path)
        except OSError as exc:
            raise MemoryError(f"cannot write memory store: {self.path}") from exc
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()


class WriteHook:
    """A bounded, non-blocking post-turn hook with observable write receipts."""

    def __init__(self, store: JsonStore, root: Path, namespace: Namespace, embedder: Embedder, queue_size: int = 32):
        self.store = store
        self.root = root
        self.namespace = namespace
        self.embedder = embedder
        self._slots = BoundedSemaphore(queue_size)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="memory-writer")

    def submit(self, candidate: Candidate, *, source_revision: str | None = None,
               approval_ref: str | None = None) -> Future:
        if not self._slots.acquire(blocking=False):
            raise MemoryError("memory write queue is full")
        try:
            future = self._executor.submit(self._write, candidate, source_revision, approval_ref)
        except RuntimeError:
            self._slots.release()
            raise
        future.add_done_callback(self._finished)
        return future

    def _finished(self, future: Future) -> None:
        self._slots.release()
        if not future.cancelled():
            error = future.exception()
            if error is not None:
                LOGGER.error("memory write failed: %s", error)

    def _write(self, candidate: Candidate, source_revision: str | None = None,
               approval_ref: str | None = None) -> str:
        digest = _candidate_valid(candidate, self.root)
        records = self.store.load()
        scope = asdict(self.namespace)
        for record in records:
            if record["namespace"] == scope and record["id"] == candidate.id:
                if record["fact"] == candidate.fact and record["source_hash"] == digest:
                    return "duplicate"
                raise MemoryError("record ID already exists with different content")
            if record["namespace"] == scope and record["fact"] == candidate.fact and record["source_path"] == candidate.source_path:
                return "duplicate"
        record = asdict(candidate)
        record["topics"] = list(candidate.topics)
        record["namespace"] = scope
        record["source_hash"] = digest
        record["timestamp"] = datetime.now(timezone.utc).isoformat()
        if source_revision is not None:
            record["source_revision"] = source_revision
        if approval_ref is not None:
            record["approval_ref"] = approval_ref
        record["embedding_model"] = self.embedder.model_id if candidate.kind == "episodic" else None
        record["embedding"] = self.embedder.embed(candidate.fact) if candidate.kind == "episodic" else None
        records.append(record)
        self.store.save(records)
        return "stored"

    def close(self) -> None:
        self._executor.shutdown(wait=True)


def _cosine(left: list[float], right: list[float]) -> float:
    if not left or len(left) != len(right):
        raise MemoryError("invalid or mismatched episodic vector")
    product = sum(a * b for a, b in zip(left, right))
    norms = math.sqrt(sum(x * x for x in left) * sum(x * x for x in right))
    return product / norms if norms else 0.0


def retrieve(
    store: JsonStore,
    root: Path,
    namespace: Namespace,
    feature: str,
    topics: set[str],
    query: str,
    embedder: Embedder,
    count_tokens: Callable[[str], int],
    required_ids: set[str] = frozenset(),
    include_proposals: bool = False,
    ceiling: int = CEILING,
) -> tuple[str, list[str]]:
    if ceiling < 0 or ceiling > CEILING:
        raise ValueError("memory ceiling must be between 0 and 500")
    exact = []
    episodes = []
    now = datetime.now(timezone.utc)
    for record in store.load():
        try:
            record_namespace = record["namespace"]
            if record_namespace["repository"] != namespace.repository:
                continue
            if record["scope"] != "repository" and record_namespace != asdict(namespace):
                continue
            if record["status"] in {"superseded", "rejected"}:
                continue
            if record["status"] == "proposed" and not include_proposals:
                continue
            matches = bool(topics.intersection(record["topics"]))
            required = record["id"] in required_ids
            if not (matches or required):
                continue
            contents, digest = _source(root, record["source_path"])
            if digest != record["source_hash"]:
                raise MemoryError(f"source changed: {record['source_path']}")
            if (not record["fact"].strip() or "\n" in record["fact"] or len(record["fact"]) > 500
                    or record["fact"] not in contents
                    or SENSITIVE.search(record["fact"]) or SENSITIVE.search(record["source_path"])):
                raise MemoryError("memory fact is not a sanitized source excerpt")
            if record["kind"] == "episodic" and not required:
                episodes.append(record)
            elif matches or required:
                exact.append(record)
        except (KeyError, TypeError) as exc:
            raise MemoryError("invalid memory record") from exc
    found = {record["id"] for record in exact}
    if required_ids - found:
        raise MemoryError("required memory unavailable: " + ", ".join(sorted(required_ids - found)))
    authority = {"current": 0, "approved": 1, "proposed": 2}
    importance = {"high": 0, "medium": 1, "low": 2}
    try:
        exact.sort(key=lambda r: (
            r["id"] not in required_ids, authority[r["status"]],
            -len(topics.intersection(r["topics"])), r["feature"] != feature,
            importance[r.get("importance", "medium")],
            -datetime.fromisoformat(r["timestamp"]).timestamp(), r["id"],
        ))
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise MemoryError("invalid memory ranking metadata") from exc
    scored = []
    if episodes:
        vector = embedder.embed(query)
        for record in episodes:
            if record["embedding_model"] != embedder.model_id:
                raise MemoryError("episodic embedding model changed; rebuild the index")
            try:
                relevance = _cosine(vector, record["embedding"])
                age = max(0, (now - datetime.fromisoformat(record["timestamp"])).total_seconds() / 86400)
            except (TypeError, ValueError, KeyError) as exc:
                raise MemoryError("invalid episodic record") from exc
            if relevance > 0.25:
                scored.append((0.8 * relevance + 0.2 / (1 + age / 30), record))
    scored.sort(key=lambda item: (-item[0], item[1]["id"]))
    ranked = [record for record in exact if record["status"] != "proposed"]
    ranked += [record for _, record in scored if record["status"] != "proposed"]
    ranked += [record for record in exact if record["status"] == "proposed"]
    ranked += [record for _, record in scored if record["status"] == "proposed"]
    header = "Memory references (source files remain authoritative):"
    block = header
    selected = []
    if count_tokens(block) > ceiling:
        if required_ids:
            raise MemoryError("required memory cannot fit in token budget")
        return "", []
    for record in ranked:
        line = f"\n- [{record['kind']}/{record['status']}] {record['fact']} (source: {record['source_path']})"
        if count_tokens(block + line) <= ceiling:
            block += line
            selected.append(record["id"])
        elif record["id"] in required_ids:
            raise MemoryError(f"required memory cannot fit: {record['id']}")
    return (block if selected else ""), selected
