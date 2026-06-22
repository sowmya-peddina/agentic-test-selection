"""
Shared workflow state for the Agentic Test-Selection pipeline.

Every agent receives the `WorkflowState`, reads the keys produced by the
previous agent, and writes its own structured output back. This is the single
contract that ties Agent 1 -> Agent 2 -> ... -> Agent 5 together and is the
state object used by the LangGraph `StateGraph` in `graphs/workflow_graph.py`.

The intermediate payloads (CRContext, ImpactReport, ...) are modelled with
`TypedDict` so they stay JSON-serialisable and easy to pass between an MCP
client/server boundary.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


# --------------------------------------------------------------------------- #
# Per-agent structured payloads
# --------------------------------------------------------------------------- #
class CRContext(TypedDict, total=False):
    """Output of Agent 1 (CR Analysis)."""

    cr_id: str
    title: str
    description: str
    changed_files: List[str]
    jira_refs: List[str]
    author: str
    raw: Dict[str, Any]


class ImpactReport(TypedDict, total=False):
    """Output of Agent 2 (Impact Analysis)."""

    impacted_files: List[str]
    file_summaries: Dict[str, str]
    dependencies: Dict[str, List[str]]
    features: List[str]
    functions: List[str]


class TestCandidate(TypedDict, total=False):
    """A single candidate test surfaced by Agent 3 (Test Discovery)."""

    testcase_id: str
    title: str
    description: str
    feature: str
    source: str  # e.g. "faiss" | "csv" | "graph"


class RankedTestCase(TestCandidate, total=False):
    """A candidate enriched with a similarity score by Agent 4."""

    similarity_score: float
    rank: int


class Recommendation(TypedDict, total=False):
    """Final recommendation entry produced by Agent 5."""

    testcase_id: str
    title: str
    similarity_score: float
    rank: int
    reason: str


# --------------------------------------------------------------------------- #
# The end-to-end workflow state
# --------------------------------------------------------------------------- #
class WorkflowState(TypedDict, total=False):
    """State passed through every node of the workflow graph."""

    # --- inputs ---
    cr_id: str
    top_k: int
    config: Dict[str, Any]

    # --- agent outputs ---
    cr_context: CRContext              # Agent 1
    impact_report: ImpactReport        # Agent 2
    test_candidates: List[TestCandidate]   # Agent 3
    ranked_testcases: List[RankedTestCase]  # Agent 4
    recommendations: List[Recommendation]   # Agent 5
    final_report: str                  # Agent 5

    # --- bookkeeping ---
    errors: List[str]
    trace: List[str]


def new_state(cr_id: str, top_k: int = 10, config: Optional[Dict[str, Any]] = None) -> WorkflowState:
    """Create an initial, empty workflow state for a given CR."""

    return WorkflowState(
        cr_id=cr_id,
        top_k=top_k,
        config=config or {},
        cr_context={},
        impact_report={},
        test_candidates=[],
        ranked_testcases=[],
        recommendations=[],
        final_report="",
        errors=[],
        trace=[],
    )
