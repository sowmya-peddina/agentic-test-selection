"""
MCP server entry point.

Exposes the data-access tools to any MCP-compatible agent client:

    query_cr_csv(cr_id)                         -> Agent 1
    get_file_summary(file_path)                 -> Agent 2
    get_related_files(file_path)                -> Agent 2
    search_testcases(query_embedding, top_k)    -> Agent 3
    get_file_embedding(file_path, content)      -> Agent 4
    get_testcase_embedding(testcase_id, text)   -> Agent 4

Run locally:
    python -m mcp_server.server

This skeleton uses FastMCP (the `mcp` Python package). If it is not installed,
import will fail with a clear message; the underlying tool functions remain
importable and unit-testable without a running server.
"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

from . import csv_tools, embedding_tools, faiss_tools

try:
    from mcp.server.fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover - server is optional in skeleton
    raise SystemExit(
        "The 'mcp' package is required to run the server.\n"
        "Install it with: pip install mcp\n"
        f"(original import error: {exc})"
    )

mcp = FastMCP("agentic-test-selection")


# --------------------------------------------------------------------------- #
# CR / CSV tools
# --------------------------------------------------------------------------- #
@mcp.tool()
def query_cr_csv(cr_id: str) -> Dict[str, Any]:
    """Return the raw Change Request record for the given CR id."""
    return csv_tools.query_cr_csv(cr_id)


@mcp.tool()
def get_file_summary(file_path: str) -> Dict[str, Any]:
    """Return summary / feature / functions metadata for a source file."""
    return csv_tools.get_file_summary(file_path)


@mcp.tool()
def get_related_files(file_path: str) -> List[str]:
    """Return files related to the given file via the dependency graph/CSV."""
    return csv_tools.get_related_files(file_path)


# --------------------------------------------------------------------------- #
# FAISS / embedding tools
# --------------------------------------------------------------------------- #
@mcp.tool()
def search_testcases(query_embedding: Sequence[float], top_k: int = 10) -> List[Dict[str, Any]]:
    """Return the top_k nearest test cases for a query embedding."""
    return faiss_tools.search_testcases(query_embedding, top_k)


@mcp.tool()
def get_file_embedding(file_path: str, content: str | None = None) -> List[float]:
    """Return an embedding vector for a source file."""
    return embedding_tools.get_file_embedding(file_path, content)


@mcp.tool()
def get_testcase_embedding(testcase_id: str, text: str) -> List[float]:
    """Return an embedding vector for a test case."""
    return embedding_tools.get_testcase_embedding(testcase_id, text)


if __name__ == "__main__":
    # Default transport is stdio, which most MCP clients expect.
    mcp.run()
