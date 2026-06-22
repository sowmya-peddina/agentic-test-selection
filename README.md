# Agentic AI Test Case Recommendation System

A multi-agent pipeline that, given a Change Request (CR), recommends the most
relevant regression test cases for a cloud-based **Hyper-Converged
Infrastructure (HCI)** product.

## Workflow

```
Agent 1 (CR Analysis)
   -> Agent 2 (Impact Analysis)
      -> Agent 3 (Test Discovery)
         -> Agent 4 (Semantic Ranking)
            -> Agent 5 (Recommendation)
```

Each agent reads the structured output of the previous one from a shared
`WorkflowState` and writes its own structured output. The agents are wired
together with **LangGraph** (with a pure-Python sequential fallback when
LangGraph is not installed).

| Agent | Role | Reads | Writes | Owner |
|-------|------|-------|--------|-------|
| 1 | CR Analysis | `cr_id` | `cr_context` | Developer 1 |
| 2 | Impact Analysis | `cr_context` | `impact_report` | Developer 2 |
| 3 | Test Discovery | `impact_report` | `test_candidates` | Developer 3 |
| 4 | Semantic Ranking | `test_candidates` | `ranked_testcases` | Developer 4 |
| 5 | Recommendation | `ranked_testcases` | `recommendations`, `final_report` | Developer 5 |

## MCP Tools

The data-access layer is exposed via an **MCP server** (`mcp_server/server.py`)
so any MCP-compatible agent can discover and call the tools:

| Tool | Backed by | Used by |
|------|-----------|---------|
| `query_cr_csv(cr_id)` | `csv_tools` | Agent 1 |
| `get_file_summary(file_path)` | `csv_tools` | Agent 2 |
| `get_related_files(file_path)` | `csv_tools` / `graph_tools` | Agent 2 |
| `search_testcases(query_embedding, top_k)` | `faiss_tools` | Agent 3 |
| `get_file_embedding(file_path, content)` | `embedding_tools` | Agent 4 |
| `get_testcase_embedding(testcase_id, text)` | `embedding_tools` | Agent 4 |

## Project Structure

```
agentic-test-selection/
├── agents/              # The 5 sequential agents (one file each)
├── mcp_server/          # MCP server + CSV / graph / FAISS / embedding tools
├── state/               # Shared WorkflowState + typed payloads
├── graphs/              # LangGraph workflow wiring
├── prompts/             # Prompt templates per agent
├── data/
│   ├── normalized_csv/  # cr.csv, files.csv, dependencies.csv (+ sample data)
│   ├── faiss_index/     # testcases.index, testcases_meta.json
│   └── embeddings/      # cached embedding vectors (.npy)
├── scripts/
│   └── ingest_repo.py   # clone a src+tests repo -> data artifacts
├── tests/               # pytest smoke tests
├── main.py              # CLI entry point
└── requirements.txt
```

## Quick Start (zero ML dependencies)

The pipeline runs end-to-end with **no heavy dependencies** thanks to built-in
fallbacks (a pure-python hashing embedding + brute-force search). On Windows use
the `py` launcher:

```powershell
# 1. Feed a repo of source + test code (clones + builds data artifacts)
py scripts/ingest_repo.py --repo-url https://github.com/sowmya-peddina/hcl-ai-hackathon --subdir hci_repo_structure --with-sample-cr

# 2. Run the full 5-agent pipeline on the generated sample CR
py main.py --cr-id CR-1001 --top-k 5
```

You should see a ranked Test Recommendation Report plus a per-agent trace.

## Feeding a GitHub repo (ingestion)

`scripts/ingest_repo.py` turns a repo shaped like `<subdir>/src/...` +
`<subdir>/tests/...` into the data the agents consume:

| Generated artifact | Used by |
|--------------------|---------|
| `data/normalized_csv/files.csv` | Agent 2 |
| `data/normalized_csv/dependencies.csv` (from imports) | Agent 2 |
| `data/normalized_csv/cr.csv` (with `--with-sample-cr`) | Agent 1 |
| `data/faiss_index/testcases_meta.json` (one row per test file) | Agent 3 |
| `data/faiss_index/testcases.index` (only if FAISS installed) | Agent 3 |

```powershell
# from a GitHub URL
py scripts/ingest_repo.py --repo-url <git-url> --subdir <subdir> --with-sample-cr

# or from an existing local checkout
py scripts/ingest_repo.py --repo-path C:/path/to/checkout --subdir <subdir>
```

## End-to-end testing checklist

1. **Smoke run (no install needed):** run the two Quick Start commands above and
   confirm a report is printed and the trace lists all 5 agents.
2. **Unit/contract tests:**

   ```powershell
   py -m pytest -q
   ```

3. **High-quality embeddings (optional upgrade):** install the ML stack, re-run
   ingestion to build a real FAISS index, then re-run the pipeline:

   ```powershell
   py -m pip install -r requirements.txt
   py scripts/ingest_repo.py --repo-url <git-url> --subdir <subdir> --with-sample-cr
   py main.py --cr-id CR-1001 --top-k 5
   ```

### Corporate network / SSL note

If `pip install` fails with `CERTIFICATE_VERIFY_FAILED`, add trusted-host flags:

```powershell
py -m pip install --user --trusted-host pypi.org --trusted-host files.pythonhosted.org --trusted-host pypi.python.org -r requirements.txt
```

## Run the MCP server

```powershell
py -m mcp_server.server
```

## Notes for the team

- Keep the **tool function signatures stable** — agents and the MCP server both
  depend on them.
- All inter-agent data flows through `state/workflow_state.py`. If you add a new
  field, update the relevant `TypedDict` so the contract stays explicit.
- Each agent file contains a `Contract:` docstring describing exactly what it
  reads and writes; treat it as the integration spec.
```
