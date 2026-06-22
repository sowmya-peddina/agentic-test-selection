"""
Agent 5 - Recommendation Agent.

Owner: Developer 5

Responsibility:
    - Remove duplicate / near-duplicate test cases.
    - Explain why each recommended test matters for this CR.
    - Generate the final, human-readable report.

Contract:
    reads:  state["cr_context"], state["impact_report"], state["ranked_testcases"]
    writes: state["recommendations"], state["final_report"]
"""

from __future__ import annotations

from typing import List

from prompts.recommendation_prompt import (  # noqa: F401
    RECOMMENDATION_SYSTEM_PROMPT,
    RECOMMENDATION_USER_PROMPT,
)
from state.workflow_state import Recommendation, RankedTestCase, WorkflowState


def _dedupe(ranked: List[RankedTestCase]) -> List[RankedTestCase]:
    """Drop duplicates by testcase_id, then by normalized title."""
    seen_ids: set[str] = set()
    seen_titles: set[str] = set()
    out: List[RankedTestCase] = []
    for item in ranked:
        tc_id = str(item.get("testcase_id", ""))
        title_key = item.get("title", "").strip().lower()
        if tc_id in seen_ids or (title_key and title_key in seen_titles):
            continue
        seen_ids.add(tc_id)
        if title_key:
            seen_titles.add(title_key)
        out.append(item)
    return out


def _explain(item: RankedTestCase, state: WorkflowState) -> str:
    """Heuristic explanation; replace with an LLM call for richer reasoning."""
    feature = item.get("feature", "the affected area")
    score = item.get("similarity_score", 0.0)
    confidence = "high" if score >= 0.6 else "medium" if score >= 0.4 else "low"
    return (
        f"Covers '{feature}', which is impacted by this CR "
        f"(similarity {score:.2f}, {confidence} confidence)."
    )


def _build_report(recs: List[Recommendation], state: WorkflowState) -> str:
    cr = state.get("cr_context", {})
    lines = [
        f"Test Recommendation Report for CR {cr.get('cr_id', '?')}",
        f"Title: {cr.get('title', '')}",
        "=" * 60,
        f"Top {len(recs)} recommended test cases:",
        "",
    ]
    for r in recs:
        lines.append(
            f"  #{r.get('rank', '?')} [{r.get('testcase_id')}] "
            f"{r.get('title', '')} (score={r.get('similarity_score', 0.0):.2f})"
        )
        lines.append(f"      -> {r.get('reason', '')}")
    return "\n".join(lines)


def recommendation_agent(state: WorkflowState) -> WorkflowState:
    """Produce final recommendations and a report."""
    ranked = _dedupe(state.get("ranked_testcases", []))

    recommendations: List[Recommendation] = []
    for rank, item in enumerate(ranked, start=1):
        recommendations.append(
            Recommendation(
                testcase_id=item.get("testcase_id", ""),
                title=item.get("title", ""),
                similarity_score=item.get("similarity_score", 0.0),
                rank=rank,
                reason=_explain(item, state),
            )
        )

    # TODO (optional): replace heuristics with an LLM using RECOMMENDATION_*
    # prompts for de-dupe and natural-language justification.

    state["recommendations"] = recommendations
    state["final_report"] = _build_report(recommendations, state)
    state.setdefault("trace", []).append(
        f"recommendation_agent: {len(recommendations)} final recommendation(s)"
    )
    return state
