"""Feature 2 demonstration entry point; no IDE agent loop is assumed."""

from memory_pipeline.core import retrieve


def prepare_input(task: str, store, root, namespace, embedder, count_tokens) -> tuple[str, list[str]]:
    memory, ids = retrieve(
        store, root, namespace, "feature-2", {"reservation", "booking"}, task,
        embedder, count_tokens, required_ids={"booking-overlap", "reservation-atomicity"},
    )
    return f"Feature 2 task: {task}\n\n{memory}", ids
