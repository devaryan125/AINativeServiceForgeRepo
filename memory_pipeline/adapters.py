"""Local embedding and demonstration tokenizer adapters."""

import os

from memory_pipeline.core import MemoryError


class LocalEmbedder:
    model_id = "sentence-transformers/all-MiniLM-L6-v2"

    def __init__(self, *, offline: bool = False) -> None:
        os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise MemoryError("install the memory pipeline requirements to use local embeddings") from exc
        self._model = SentenceTransformer(self.model_id, local_files_only=offline)

    def embed(self, text: str) -> list[float]:
        return self._model.encode(text, normalize_embeddings=True).tolist()


def training_tokenizer():
    try:
        import tiktoken
    except ImportError as exc:
        raise MemoryError("install memory_pipeline/requirements-core.txt to count memory tokens") from exc
    encoder = tiktoken.get_encoding("cl100k_base")
    return lambda text: len(encoder.encode(text))
