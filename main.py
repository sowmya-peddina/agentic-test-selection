"""
Entry point for the Agentic Test-Selection pipeline.

Usage:
    python main.py --cr-id CR-1001 --top-k 10

Runs the full workflow:
    Agent 1 -> Agent 2 -> Agent 3 -> Agent 4 -> Agent 5
and prints the final recommendation report.
"""

from __future__ import annotations

import argparse

from graphs.workflow_graph import run_workflow


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Agentic Test-Selection pipeline")
    parser.add_argument("--cr-id", required=True, help="Change Request id, e.g. CR-1001")
    parser.add_argument("--top-k", type=int, default=10, help="Number of test cases to recommend")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    final_state = run_workflow(cr_id=args.cr_id, top_k=args.top_k)

    print(final_state.get("final_report", "(no report generated)"))

    if final_state.get("errors"):
        print("\nErrors:")
        for err in final_state["errors"]:
            print(f"  - {err}")

    print("\nTrace:")
    for step in final_state.get("trace", []):
        print(f"  - {step}")


if __name__ == "__main__":
    main()
