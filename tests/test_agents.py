"""
Smoke tests for the agent pipeline.

These are data-independent: the CSV / FAISS tools are monkeypatched so the tests
validate the *contract* between stages regardless of whatever is currently in
`data/` (which the ingestion script may overwrite).
"""

from __future__ import annotations

import pytest

from agents import cr_analysis_agent, impact_analysis_agent
from state.workflow_state import new_state


@pytest.fixture
def stub_csv(monkeypatch):
    """Stub the CSV-backed tools with deterministic data."""
    from mcp_server import csv_tools

    crs = {
        "CR-1001": {
            "cr_id": "CR-1001",
            "title": "Update storage rebuild",
            "description": "Adjust rebuild throttling.",
            "changed_files": "src/storage/rebuild.py;src/storage/throttle.py",
            "jira_refs": "JIRA-4521",
            "author": "asmith",
        }
    }
    files = {
        "src/storage/rebuild.py": {
            "file_path": "src/storage/rebuild.py",
            "summary": "Handles data rebuild",
            "feature": "Storage Resiliency",
            "functions": "start_rebuild;throttle_rebuild",
        }
    }
    deps = {"src/storage/rebuild.py": ["src/storage/throttle.py"]}

    monkeypatch.setattr(csv_tools, "query_cr_csv", lambda cr_id: crs.get(cr_id, {}))
    monkeypatch.setattr(csv_tools, "get_file_summary", lambda fp: files.get(fp, {}))
    monkeypatch.setattr(csv_tools, "get_related_files", lambda fp: deps.get(fp, []))


def test_cr_analysis_reads_record(stub_csv):
    state = new_state("CR-1001")
    state = cr_analysis_agent(state)

    ctx = state["cr_context"]
    assert ctx["cr_id"] == "CR-1001"
    assert "src/storage/rebuild.py" in ctx["changed_files"]
    assert "JIRA-4521" in ctx["jira_refs"]
    assert not state["errors"]


def test_cr_analysis_unknown_cr_records_error(stub_csv):
    state = new_state("CR-DOES-NOT-EXIST")
    state = cr_analysis_agent(state)
    assert state["errors"]


def test_impact_analysis_aggregates_features(stub_csv):
    state = new_state("CR-1001")
    state = cr_analysis_agent(state)
    state = impact_analysis_agent(state)

    report = state["impact_report"]
    assert "Storage Resiliency" in report["features"]
    # rebuild.py declares a dependency on throttle.py -> should be impacted.
    assert "src/storage/throttle.py" in report["impacted_files"]


def test_full_pipeline_with_stubs(monkeypatch, stub_csv):
    """Validate Agent 3->4->5 wiring with stubbed FAISS/embedding tools."""
    from mcp_server import embedding_tools, faiss_tools

    monkeypatch.setattr(embedding_tools, "embed_text", lambda *a, **k: [0.1, 0.2, 0.3])
    monkeypatch.setattr(
        embedding_tools, "get_testcase_embedding", lambda *a, **k: [0.1, 0.2, 0.3]
    )
    monkeypatch.setattr(
        faiss_tools,
        "search_testcases",
        lambda emb, top_k=10: [
            {"testcase_id": "TC-1", "title": "Rebuild throttling test", "feature": "Storage Resiliency"},
            {"testcase_id": "TC-1", "title": "Rebuild throttling test", "feature": "Storage Resiliency"},
            {"testcase_id": "TC-2", "title": "Heartbeat retry test", "feature": "Cluster Health"},
        ],
    )

    from graphs.workflow_graph import run_workflow

    state = run_workflow("CR-1001", top_k=5)
    rec_ids = [r["testcase_id"] for r in state["recommendations"]]

    assert "TC-1" in rec_ids
    assert rec_ids.count("TC-1") == 1  # duplicate removed
    assert state["final_report"]
