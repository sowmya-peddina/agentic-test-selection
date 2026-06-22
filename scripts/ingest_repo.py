"""
Repository ingestion script.

Feeds a GitHub repo that contains BOTH dev source code and test code into the
data artifacts the agent pipeline consumes:

    data/normalized_csv/files.csv          <- one row per src/ file
    data/normalized_csv/dependencies.csv   <- import-based file dependencies
    data/normalized_csv/cr.csv             <- (optional) sample CR over real files
    data/faiss_index/testcases_meta.json   <- one row per test file
    data/faiss_index/testcases.index       <- FAISS index over test embeddings
    data/embeddings/                       <- cached embedding vectors

Designed for repos shaped like:
    <subdir>/src/<feature>/<name>_service.py
    <subdir>/tests/<feature>/test_<name>.py

Usage:
    # clone from GitHub
    py scripts/ingest_repo.py --repo-url https://github.com/sowmya-peddina/hcl-ai-hackathon \
        --subdir hci_repo_structure --with-sample-cr

    # or use an already-checked-out copy
    py scripts/ingest_repo.py --repo-path C:/path/to/checkout --subdir hci_repo_structure
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import os
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional

# Allow running as `py scripts/ingest_repo.py` from the project root.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

NORMALIZED_CSV_DIR = os.path.join(PROJECT_ROOT, "data", "normalized_csv")
FAISS_DIR = os.path.join(PROJECT_ROOT, "data", "faiss_index")


# --------------------------------------------------------------------------- #
# Source parsing helpers
# --------------------------------------------------------------------------- #
def _feature_from_path(rel_path: str) -> str:
    """Derive a human feature name from .../<feature>/<file>.py."""
    parts = rel_path.replace("\\", "/").split("/")
    feature = parts[-2] if len(parts) >= 2 else "general"
    return feature.replace("_", " ").title()


def _parse_python(path: str) -> Dict[str, object]:
    """Extract a summary, top-level functions/classes, and imports from a file."""
    with open(path, encoding="utf-8") as fh:
        source = fh.read()

    summary = ""
    functions: List[str] = []
    imports: List[str] = []

    try:
        tree = ast.parse(source)
        summary = ast.get_docstring(tree) or ""
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                functions.append(node.name)
            elif isinstance(node, ast.Import):
                imports.extend(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
    except SyntaxError:
        pass

    # Fall back to the first comment line as the summary.
    if not summary:
        for line in source.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                summary = stripped.lstrip("# ").strip()
                break

    return {"summary": summary, "functions": functions, "imports": imports, "source": source}


# --------------------------------------------------------------------------- #
# Ingestion steps
# --------------------------------------------------------------------------- #
def ingest_sources(src_root: str, repo_subdir: str) -> List[Dict[str, object]]:
    """Walk src/ and return per-file metadata records."""
    records: List[Dict[str, object]] = []
    for dirpath, _, filenames in os.walk(src_root):
        for fname in filenames:
            if not fname.endswith(".py") or fname == "__init__.py":
                continue
            abs_path = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(abs_path, src_root).replace("\\", "/")
            logical = f"{repo_subdir}/src/{rel_path}"
            parsed = _parse_python(abs_path)
            records.append(
                {
                    "file_path": logical,
                    "summary": parsed["summary"] or f"{_feature_from_path(rel_path)} service module",
                    "feature": _feature_from_path(rel_path),
                    "functions": ";".join(parsed["functions"]),
                    "imports": parsed["imports"],
                }
            )
    return records


def ingest_tests(tests_root: str, repo_subdir: str) -> List[Dict[str, object]]:
    """Walk tests/ and return one test-case record per test file."""
    records: List[Dict[str, object]] = []
    for dirpath, _, filenames in os.walk(tests_root):
        for fname in filenames:
            if not fname.startswith("test_") or not fname.endswith(".py"):
                continue
            abs_path = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(abs_path, tests_root).replace("\\", "/")
            logical = f"{repo_subdir}/tests/{rel_path}"
            parsed = _parse_python(abs_path)
            feature = _feature_from_path(rel_path)
            tc_id = "TC-" + rel_path.replace("/", "-").replace(".py", "")
            test_fns = [f for f in parsed["functions"] if str(f).startswith("test")]
            records.append(
                {
                    "testcase_id": tc_id,
                    "title": parsed["summary"] or f"{feature} tests",
                    "description": f"{feature} tests covering: {', '.join(test_fns) or fname}",
                    "feature": feature,
                    "file_path": logical,
                    "source": "repo",
                    "test_functions": test_fns,
                }
            )
    return records


def write_files_csv(records: List[Dict[str, object]]) -> None:
    os.makedirs(NORMALIZED_CSV_DIR, exist_ok=True)
    path = os.path.join(NORMALIZED_CSV_DIR, "files.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["file_path", "summary", "feature", "functions"])
        for r in records:
            writer.writerow([r["file_path"], r["summary"], r["feature"], r["functions"]])
    print(f"  wrote {path} ({len(records)} files)")


def write_dependencies_csv(records: List[Dict[str, object]]) -> None:
    """Derive intra-repo dependencies from imports (best-effort)."""
    by_module: Dict[str, str] = {}
    for r in records:
        module = os.path.splitext(os.path.basename(str(r["file_path"])))[0]
        by_module[module] = str(r["file_path"])

    path = os.path.join(NORMALIZED_CSV_DIR, "dependencies.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["file_path", "depends_on"])
        for r in records:
            deps: List[str] = []
            for imp in r["imports"]:  # type: ignore[union-attr]
                leaf = str(imp).split(".")[-1]
                if leaf in by_module and by_module[leaf] != r["file_path"]:
                    deps.append(by_module[leaf])
            writer.writerow([r["file_path"], ";".join(sorted(set(deps)))])
    print(f"  wrote {path}")


def write_sample_cr(records: List[Dict[str, object]]) -> None:
    """Create a demo CR that touches the first one or two real source files."""
    if not records:
        return
    touched = [str(r["file_path"]) for r in records[:2]]
    feature = str(records[0]["feature"])
    path = os.path.join(NORMALIZED_CSV_DIR, "cr.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["cr_id", "title", "description", "changed_files", "jira_refs", "author"])
        writer.writerow(
            [
                "CR-1001",
                f"Update {feature} service behaviour",
                f"Changes to the {feature} service module that may affect related HCI behaviour.",
                ";".join(touched),
                "JIRA-1001",
                "demo",
            ]
        )
    print(f"  wrote {path} (sample CR over {touched})")


def write_testcases_meta(records: List[Dict[str, object]]) -> List[Dict[str, object]]:
    os.makedirs(FAISS_DIR, exist_ok=True)
    meta = [
        {
            "testcase_id": r["testcase_id"],
            "title": r["title"],
            "description": r["description"],
            "feature": r["feature"],
            "file_path": r["file_path"],
        }
        for r in records
    ]
    path = os.path.join(FAISS_DIR, "testcases_meta.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print(f"  wrote {path} ({len(meta)} test cases)")
    return meta


def build_faiss_index(meta: List[Dict[str, object]]) -> None:
    """Embed test cases and build a FAISS index. Skips if libs are missing."""
    try:
        import faiss  # type: ignore
        import numpy as np  # type: ignore

        from mcp_server import embedding_tools
    except ImportError as exc:
        print(
            f"  [skip] FAISS index not built (missing dependency: {exc}).\n"
            f"         Install faiss-cpu + sentence-transformers, then re-run."
        )
        return

    vectors = []
    for item in meta:
        text = f"{item['title']}\n{item['description']}"
        vectors.append(embedding_tools.get_testcase_embedding(str(item["testcase_id"]), text))

    arr = np.asarray(vectors, dtype="float32")
    index = faiss.IndexFlatL2(arr.shape[1])
    index.add(arr)
    out = os.path.join(FAISS_DIR, "testcases.index")
    faiss.write_index(index, out)
    print(f"  wrote {out} (dim={arr.shape[1]}, n={arr.shape[0]})")


# --------------------------------------------------------------------------- #
# Repo acquisition
# --------------------------------------------------------------------------- #
def clone_repo(repo_url: str, dest: str) -> None:
    print(f"  cloning {repo_url} ...")
    subprocess.run(
        ["git", "clone", "--depth", "1", repo_url, dest],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest a src+tests repo into pipeline data.")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--repo-url", help="GitHub URL to clone")
    src.add_argument("--repo-path", help="Path to an existing checkout")
    parser.add_argument("--subdir", default="", help="Subdirectory holding src/ and tests/")
    parser.add_argument("--with-sample-cr", action="store_true", help="Also write a demo cr.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    tmpdir: Optional[str] = None
    try:
        if args.repo_url:
            tmpdir = tempfile.mkdtemp(prefix="ingest_")
            clone_repo(args.repo_url, tmpdir)
            repo_root = tmpdir
        else:
            repo_root = args.repo_path

        base = os.path.join(repo_root, args.subdir) if args.subdir else repo_root
        src_root = os.path.join(base, "src")
        tests_root = os.path.join(base, "tests")

        if not os.path.isdir(src_root) or not os.path.isdir(tests_root):
            raise SystemExit(f"Expected '{src_root}' and '{tests_root}' to exist.")

        print("Ingesting sources ...")
        file_records = ingest_sources(src_root, args.subdir or os.path.basename(base))
        write_files_csv(file_records)
        write_dependencies_csv(file_records)
        if args.with_sample_cr:
            write_sample_cr(file_records)

        print("Ingesting tests ...")
        test_records = ingest_tests(tests_root, args.subdir or os.path.basename(base))
        meta = write_testcases_meta(test_records)

        print("Building FAISS index ...")
        build_faiss_index(meta)

        print("Done.")
    finally:
        if tmpdir and os.path.isdir(tmpdir):
            import shutil

            shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
