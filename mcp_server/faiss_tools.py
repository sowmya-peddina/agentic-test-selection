"""
FAISS-backed tools.

Behind the MCP tool `search_testcases`. Loads a FAISS index of test-case
embeddings plus a parallel metadata list, and returns the nearest test cases
for a query vector.

Expected artifacts in `data/faiss_index/`:
    testcases.index   -> FAISS index file
    testcases_meta.json -> list[ {testcase_id, title, description, feature} ]
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Any, Dict, List, Sequence

INDEX_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "faiss_index")
INDEX_PATH = os.path.join(INDEX_DIR, "testcases.index")
META_PATH = os.path.join(INDEX_DIR, "testcases_meta.json")


@lru_cache(maxsize=1)
def _load_index():
    """Load and cache the FAISS index. Returns None if not built/available."""
    if not os.path.exists(INDEX_PATH):
        return None
    try:
        import faiss  # type: ignore
    except ImportError:
        return None
    return faiss.read_index(INDEX_PATH)


@lru_cache(maxsize=1)
def _load_meta() -> List[Dict[str, Any]]:
    if not os.path.exists(META_PATH):
        return []
    with open(META_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    import math

    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _brute_force_search(query_embedding: Sequence[float], meta: List[Dict[str, Any]], top_k: int) -> List[Dict[str, Any]]:
    """Pure-python nearest-neighbour over the metadata, used when FAISS is
    unavailable. Embeds each test case on the fly via embedding_tools."""
    from . import embedding_tools

    scored: List[Dict[str, Any]] = []
    for item in meta:
        text = f"{item.get('title', '')}\n{item.get('description', '')}"
        emb = embedding_tools.get_testcase_embedding(str(item.get("testcase_id", "")), text)
        result = dict(item)
        result["similarity_score"] = round(_cosine(query_embedding, emb), 4)
        result["source"] = "brute_force"
        scored.append(result)
    scored.sort(key=lambda r: r["similarity_score"], reverse=True)
    return scored[:top_k]


def search_testcases(query_embedding: Sequence[float], top_k: int = 10) -> List[Dict[str, Any]]:
    """Return the `top_k` nearest test cases for the given query embedding.

    Uses the FAISS index when available; otherwise falls back to a pure-python
    brute-force search over `testcases_meta.json` so the pipeline still runs.
    Each result includes the metadata plus a `similarity_score`.
    """
    meta = _load_meta()
    if not meta:
        return []

    index = _load_index()
    if index is None:
        return _brute_force_search(query_embedding, meta, top_k)

    import numpy as np  # type: ignore

    vec = np.asarray([query_embedding], dtype="float32")
    distances, indices = index.search(vec, top_k)

    results: List[Dict[str, Any]] = []
    for dist, idx in zip(distances[0], indices[0]):
        if idx < 0 or idx >= len(meta):
            continue
        item = dict(meta[idx])
        # Convert L2 distance to a bounded similarity score (tune as needed).
        item["similarity_score"] = float(1.0 / (1.0 + dist))
        item["source"] = "faiss"
        results.append(item)
    return results
