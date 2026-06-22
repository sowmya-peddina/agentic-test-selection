"""
Agent 1 - CR Analysis Agent.

Owner: Developer 1

Responsibility:
    - Read CR details (currently from the normalized CSV).
    - Extract description, changed files, JIRA references, author.
    - Emit a structured CRContext into the workflow state.

Contract:
    reads:  state["cr_id"]
    writes: state["cr_context"]
"""

from __future__ import annotations

from typing import List

from mcp_server import csv_tools
from prompts.cr_prompt import CR_SYSTEM_PROMPT, CR_USER_PROMPT  # noqa: F401 (used when LLM wired)
from state.workflow_state import CRContext, WorkflowState


def _split_list(value: str) -> List[str]:
    """Split a delimited CSV cell (';' or ',') into a clean list."""
    if not value:
        return []
    delim = ";" if ";" in value else ","
    return [v.strip() for v in str(value).split(delim) if v.strip()]


def cr_analysis_agent(state: WorkflowState) -> WorkflowState:
    """Populate `state['cr_context']` for the given CR id."""
    cr_id = state["cr_id"]
    raw = csv_tools.query_cr_csv(cr_id)

    if not raw:
        state.setdefault("errors", []).append(f"CR '{cr_id}' not found in cr.csv")
        return state

    cr_context: CRContext = {
        "cr_id": str(raw.get("cr_id", cr_id)),
        "title": raw.get("title", ""),
        "description": raw.get("description", ""),
        "changed_files": _split_list(raw.get("changed_files", "")),
        "jira_refs": _split_list(raw.get("jira_refs", "")),
        "author": raw.get("author", ""),
        "raw": raw,
    }

    # TODO (optional): pass `raw` through an LLM with CR_SYSTEM_PROMPT /
    # CR_USER_PROMPT to clean up the description and infer missing fields.

    state["cr_context"] = cr_context
    state.setdefault("trace", []).append(
        f"cr_analysis_agent: {len(cr_context['changed_files'])} changed file(s)"
    )
    return state
