"""
Agent 3 - Test Discovery Agent.

Owner: Developer 3

Responsibility:
    - Build a query from the impacted features/files.
    - Search the FAISS index for candidate test cases.
    - Emit a de-duplicated candidate list.

Contract:
    reads:  state["cr_context"], state["impact_report"], state["top_k"]
    writes: state["test_candidates"]
"""

from __future__ import annotations

from typing import Dict, List

from mcp_server import embedding_tools, faiss_tools
from state.workflow_state import TestCandidate, WorkflowState


def _build_query_text(state: WorkflowState) -> str:
    """Compose a natural-language query from CR + impact context."""
    cr = state.get("cr_context", {})
    impact = state.get("impact_report", {})
    parts = [
        cr.get("title", ""),
        cr.get("description", ""),
        " ".join(impact.get("features", [])),
        " ".join(impact.get("functions", [])),
    ]
    return "\n".join(p for p in parts if p)


def testcase_discovery_agent(state: WorkflowState) -> WorkflowState:
    """Populate `state['test_candidates']` via FAISS search."""
    top_k = state.get("top_k", 10)
    # Over-fetch so Agent 4 has room to re-rank and Agent 5 to de-dupe.
    fetch_k = max(top_k * 3, top_k)

    query_text = _build_query_text(state)
    query_embedding = embedding_tools.embed_text(query_text)
    hits = faiss_tools.search_testcases(query_embedding, top_k=fetch_k)

    seen: set[str] = set()
    candidates: List[TestCandidate] = []
    for hit in hits:
        tc_id = str(hit.get("testcase_id", ""))
        if not tc_id or tc_id in seen:
            continue
        seen.add(tc_id)
        candidates.append(
            TestCandidate(
                testcase_id=tc_id,
                title=hit.get("title", ""),
                description=hit.get("description", ""),
                feature=hit.get("feature", ""),
                source=hit.get("source", "faiss"),
            )
        )

    state["test_candidates"] = candidates
    state.setdefault("trace", []).append(
        f"testcase_discovery_agent: {len(candidates)} candidate(s)"
    )
    return state
