from __future__ import annotations

import hashlib
import importlib.util
import math
from dataclasses import dataclass


@dataclass(slots=True)
class EmbeddingRecord:
    id: str
    workspace_id: str
    source_type: str
    source_id: str
    text: str
    vector: list[float]


class EmbeddingService:
    """Generates embeddings with sentence-transformers when installed and deterministic fallback otherwise."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._model = None

    def _fallback(self, text: str, dimensions: int = 64) -> list[float]:
        buckets = [0.0] * dimensions
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode()).digest()
            buckets[digest[0] % dimensions] += 1.0
        norm = math.sqrt(sum(value * value for value in buckets)) or 1.0
        return [value / norm for value in buckets]

    def embed(self, text: str) -> list[float]:
        if importlib.util.find_spec("sentence_transformers") is None:
            return self._fallback(text)
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        return list(self._model.encode(text, normalize_embeddings=True))

    def similarity(self, left: list[float], right: list[float]) -> float:
        return sum(a * b for a, b in zip(left, right, strict=False))
