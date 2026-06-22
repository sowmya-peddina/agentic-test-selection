"""
Graph-backed tools (Neo4j / optional).

Provides dependency and feature traversal when a graph database is available.
This is an optional enrichment layer for Agent 2 (Impact Analysis); if Neo4j is
not configured, callers should fall back to `csv_tools.get_related_files`.

Connection details come from environment variables:
    NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD
"""

from __future__ import annotations

import os
from typing import List, Optional


class GraphClient:
    """Thin wrapper around a Neo4j driver. Lazily connects on first use."""

    def __init__(self, uri: Optional[str] = None, user: Optional[str] = None, password: Optional[str] = None):
        self.uri = uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = user or os.getenv("NEO4J_USER", "neo4j")
        self.password = password or os.getenv("NEO4J_PASSWORD", "")
        self._driver = None

    def _connect(self):
        if self._driver is None:
            from neo4j import GraphDatabase  # type: ignore

            self._driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
        return self._driver

    def related_files(self, file_path: str, depth: int = 1) -> List[str]:
        """Return files connected to `file_path` up to `depth` hops."""
        # TODO: implement Cypher traversal, e.g.
        #   MATCH (f:File {path:$p})-[:DEPENDS_ON*1..$d]-(g:File) RETURN g.path
        raise NotImplementedError("Wire up Neo4j Cypher query here.")

    def features_for_file(self, file_path: str) -> List[str]:
        """Return product features implemented by `file_path`."""
        raise NotImplementedError("Wire up Neo4j Cypher query here.")

    def close(self) -> None:
        if self._driver is not None:
            self._driver.close()
            self._driver = None


# Module-level singleton other modules can import.
graph_client = GraphClient()
