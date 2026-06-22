"""
Embedding tools.

Behind the MCP tools `get_file_embedding` and `get_testcase_embedding`.
Generates (or fetches cached) vector embeddings for source files and test cases
so Agent 4 can compute semantic similarity.

Cached vectors live under `data/embeddings/`.
"""

from __future__ import annotations

import hashlib
import os
from typing import List, Optional

EMB_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "embeddings")

# Name of the sentence-transformers / provider model to use. Override via env.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

# Dimension of the pure-python fallback embedding (used when no ML libs).
FALLBACK_DIM = 256

_model = None


def _get_model():
    """Lazily load the embedding model (sentence-transformers by default)."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer  # type: ignore

        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def _cache_path(key: str) -> str:
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
    return os.path.join(EMB_DIR, f"{digest}.npy")


def _fallback_embed(text: str, dim: int = FALLBACK_DIM) -> List[float]:
    """Deterministic, dependency-free embedding via the hashing trick.

    Not as good as a real model, but lets the entire pipeline run end-to-end
    without numpy / sentence-transformers installed. Vectors are L2-normalized
    so cosine similarity behaves sensibly.
    """
    import math
    import re

    vec = [0.0] * dim
    tokens = re.findall(r"[a-zA-Z0-9_]+", text.lower())
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
        vec[h % dim] += 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def embed_text(text: str, use_cache: bool = True) -> List[float]:
    """Return an embedding vector for arbitrary text.

    Uses sentence-transformers (with on-disk numpy caching) when available, and
    transparently falls back to a pure-python hashing embedding otherwise.
    """
    try:
        import numpy as np  # type: ignore

        path = _cache_path(text)
        if use_cache and os.path.exists(path):
            return np.load(path).tolist()

        vector = _get_model().encode(text, normalize_embeddings=True)
        if use_cache:
            os.makedirs(EMB_DIR, exist_ok=True)
            np.save(path, np.asarray(vector, dtype="float32"))
        return list(map(float, vector))
    except ImportError:
        return _fallback_embed(text)


def get_file_embedding(file_path: str, content: Optional[str] = None) -> List[float]:
    """Embedding for a source file (Agent 4).

    Pass `content` directly, or let the caller read the file. In the skeleton we
    embed the path + content string.
    """
    text = content if content is not None else file_path
    return embed_text(f"FILE::{file_path}\n{text}")


def get_testcase_embedding(testcase_id: str, text: str) -> List[float]:
    """Embedding for a test case's title/description (Agent 4)."""
    return embed_text(f"TESTCASE::{testcase_id}\n{text}")
