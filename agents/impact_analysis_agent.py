"""
Agent 2 - Impact Analysis Agent.

Owner: Developer 2

Responsibility:
    - For each changed file, resolve summary, dependencies, features, functions.
    - Aggregate into an ImpactReport.

Contract:
    reads:  state["cr_context"]
    writes: state["impact_report"]
"""

from __future__ import annotations

from typing import Dict, List

from mcp_server import csv_tools
from prompts.impact_prompt import IMPACT_SYSTEM_PROMPT, IMPACT_USER_PROMPT  # noqa: F401
from state.workflow_state import ImpactReport, WorkflowState


def impact_analysis_agent(state: WorkflowState) -> WorkflowState:
    """Build `state['impact_report']` from the CR context."""
    cr_context = state.get("cr_context", {})
    changed_files: List[str] = cr_context.get("changed_files", [])

    file_summaries: Dict[str, str] = {}
    dependencies: Dict[str, List[str]] = {}
    features: set[str] = set()
    functions: set[str] = set()
    impacted: set[str] = set(changed_files)

    for file_path in changed_files:
        meta = csv_tools.get_file_summary(file_path)
        if meta:
            file_summaries[file_path] = meta.get("summary", "")
            if meta.get("feature"):
                features.add(meta["feature"])
            for fn in str(meta.get("functions", "")).split(";"):
                if fn.strip():
                    functions.add(fn.strip())

        related = csv_tools.get_related_files(file_path)
        dependencies[file_path] = related
        impacted.update(related)

    report: ImpactReport = {
        "impacted_files": sorted(impacted),
        "file_summaries": file_summaries,
        "dependencies": dependencies,
        "features": sorted(features),
        "functions": sorted(functions),
    }

    # TODO (optional): enrich with graph_tools (Neo4j) and/or summarize with an
    # LLM using IMPACT_SYSTEM_PROMPT / IMPACT_USER_PROMPT.

    state["impact_report"] = report
    state.setdefault("trace", []).append(
        f"impact_analysis_agent: {len(report['impacted_files'])} impacted file(s), "
        f"{len(report['features'])} feature(s)"
    )
    return state
