"""
CSV-backed tools.

These functions are the concrete data-access layer behind the MCP tools
`query_cr_csv`, `get_file_summary`, and (partly) `get_related_files`.

In this skeleton they read from `data/normalized_csv/`. Replace the bodies with
your real pandas/db logic; keep the signatures stable so the MCP server and the
agents do not need to change.

Expected (example) normalized CSV files:
    data/normalized_csv/cr.csv            -> cr_id, title, description, changed_files, jira_refs, author
    data/normalized_csv/files.csv         -> file_path, summary, feature, functions
    data/normalized_csv/dependencies.csv  -> file_path, depends_on
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Dict, List, Optional

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "normalized_csv")


@lru_cache(maxsize=1)
def _load_csv(name: str):
    """Lazily load a CSV into a list-of-dicts. Returns [] if missing.

    Uses pandas if available, otherwise the stdlib csv module so the skeleton
    runs without heavy dependencies installed.
    """
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return []
    try:
        import pandas as pd  # type: ignore

        return pd.read_csv(path).fillna("").to_dict(orient="records")
    except ImportError:
        import csv

        with open(path, newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))


def query_cr_csv(cr_id: str) -> Dict[str, Any]:
    """Return the raw CR record for `cr_id` (used by Agent 1)."""
    for row in _load_csv("cr.csv"):
        if str(row.get("cr_id")) == str(cr_id):
            return dict(row)
    return {}


def get_file_summary(file_path: str) -> Dict[str, Any]:
    """Return summary / feature / functions metadata for a file (Agent 2)."""
    for row in _load_csv("files.csv"):
        if row.get("file_path") == file_path:
            return dict(row)
    return {}


def get_related_files(file_path: str) -> List[str]:
    """Return files that depend on / are depended on by `file_path` (Agent 2)."""
    related: List[str] = []
    for row in _load_csv("dependencies.csv"):
        if row.get("file_path") == file_path:
            deps = row.get("depends_on", "")
            related.extend([d.strip() for d in str(deps).split(";") if d.strip()])
    return related
