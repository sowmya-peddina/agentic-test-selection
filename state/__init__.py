"""Shared workflow state package."""

from .workflow_state import (
    WorkflowState,
    CRContext,
    ImpactReport,
    TestCandidate,
    RankedTestCase,
    Recommendation,
    new_state,
)

__all__ = [
    "WorkflowState",
    "CRContext",
    "ImpactReport",
    "TestCandidate",
    "RankedTestCase",
    "Recommendation",
    "new_state",
]
