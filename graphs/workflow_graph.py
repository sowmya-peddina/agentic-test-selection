"""
Workflow graph.

Wires the five agents into a linear pipeline:

    Agent 1 (CR Analysis)
        -> Agent 2 (Impact Analysis)
        -> Agent 3 (Test Discovery)
        -> Agent 4 (Semantic Ranking)
        -> Agent 5 (Recommendation)

If LangGraph is installed, a real `StateGraph` is built. Otherwise a simple
sequential fallback runner is used so the skeleton works out of the box.
"""

from __future__ import annotations

from agents import (
    cr_analysis_agent,
    impact_analysis_agent,
    recommendation_agent,
    semantic_ranking_agent,
    testcase_discovery_agent,
)
from state.workflow_state import WorkflowState, new_state

# Ordered pipeline of (node_name, callable).
PIPELINE = [
    ("cr_analysis", cr_analysis_agent),
    ("impact_analysis", impact_analysis_agent),
    ("testcase_discovery", testcase_discovery_agent),
    ("semantic_ranking", semantic_ranking_agent),
    ("recommendation", recommendation_agent),
]


def build_workflow():
    """Build and compile a LangGraph StateGraph for the pipeline.

    Returns a compiled graph exposing `.invoke(state)`. Falls back to a tiny
    sequential runner with the same interface if LangGraph is unavailable.
    """
    try:
        from langgraph.graph import END, START, StateGraph
    except ImportError:
        return _SequentialApp()

    graph = StateGraph(WorkflowState)
    for name, fn in PIPELINE:
        graph.add_node(name, fn)

    graph.add_edge(START, PIPELINE[0][0])
    for (prev_name, _), (next_name, _) in zip(PIPELINE, PIPELINE[1:]):
        graph.add_edge(prev_name, next_name)
    graph.add_edge(PIPELINE[-1][0], END)

    return graph.compile()


class _SequentialApp:
    """Minimal stand-in for a compiled LangGraph app."""

    def invoke(self, state: WorkflowState) -> WorkflowState:
        for _, fn in PIPELINE:
            state = fn(state)
        return state


def run_workflow(cr_id: str, top_k: int = 10) -> WorkflowState:
    """Convenience helper: build the graph and run a single CR end-to-end."""
    app = build_workflow()
    state = new_state(cr_id=cr_id, top_k=top_k)
    return app.invoke(state)
