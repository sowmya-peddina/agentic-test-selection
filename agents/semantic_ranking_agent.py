"""
Agent 4 - Semantic Ranking Agent.

Owner: Developer 4

Responsibility:
    - Embed the changed-file context.
    - Compare against each candidate test case's embedding.
    - Compute cosine similarity and produce a Top-K ranked list.

Contract:
    reads:  state["cr_context"], state["test_candidates"], state["top_k"]
    writes: state["ranked_testcases"]
"""

from __future__ import annotations

from typing import List

from mcp_server import embedding_tools
from prompts.ranking_prompt import RANKING_SYSTEM_PROMPT, RANKING_USER_PROMPT  # noqa: F401
from state.workflow_state import RankedTestCase, TestCandidate, WorkflowState


def _cosine(a: List[float], b: List[float]) -> float:
    """Cosine similarity between two vectors (pure-python fallback)."""
    import math

    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _change_text(state: WorkflowState) -> str:
    cr = state.get("cr_context", {})
    impact = state.get("impact_report", {})
    return "\n".join(
        p
        for p in [
            cr.get("title", ""),
            cr.get("description", ""),
            " ".join(cr.get("changed_files", [])),
            " ".join(impact.get("features", [])),
        ]
        if p
    )


def semantic_ranking_agent(state: WorkflowState) -> WorkflowState:
    """Score candidates by similarity to the change and keep the Top-K."""
    top_k = state.get("top_k", 10)
    candidates: List[TestCandidate] = state.get("test_candidates", [])

    change_embedding = embedding_tools.embed_text(_change_text(state))

    scored: List[RankedTestCase] = []
    for cand in candidates:
        tc_text = f"{cand.get('title', '')}\n{cand.get('description', '')}"
        tc_embedding = embedding_tools.get_testcase_embedding(
            cand.get("testcase_id", ""), tc_text
        )
        score = _cosine(change_embedding, tc_embedding)
        ranked: RankedTestCase = {**cand, "similarity_score": round(score, 4)}
        scored.append(ranked)

    scored.sort(key=lambda r: r.get("similarity_score", 0.0), reverse=True)
    top = scored[:top_k]
    for i, item in enumerate(top, start=1):
        item["rank"] = i

    # TODO (optional): LLM sanity-check / re-rank using RANKING_* prompts.

    state["ranked_testcases"] = top
    state.setdefault("trace", []).append(
        f"semantic_ranking_agent: ranked top {len(top)} of {len(candidates)}"
    )
    return state
