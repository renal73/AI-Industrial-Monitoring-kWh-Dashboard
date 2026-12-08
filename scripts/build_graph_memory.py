"""Build a code-only knowledge graph for this repo (no LLM, no API key).

Usage (from repo root, project venv):
    .venv/Scripts/python.exe scripts/build_graph_memory.py
    .venv/Scripts/python.exe scripts/build_graph_memory.py --force

Writes graphify-out/graph.json, GRAPH_REPORT.md, graph.html + manifest.
Query later with:
    .venv/Scripts/graphify.exe query "<question>"
    .venv/Scripts/graphify.exe path "A" "B"
    .venv/Scripts/graphify.exe explain "X"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "graphify-out"

EXTRA_EXCLUDES = [
    ".agents/",
    ".taste-skill/",
    ".pytest_cache/",
    ".venv/",
    "apps/web/.taste-skill/",
    "apps/web/.next/",
    "apps/web/node_modules/",
    "backups/",
    "graphify-out/",
    "*.log",
    "*.tsbuildinfo",
]


def build() -> int:
    from graphify.detect import detect, save_manifest
    from graphify.extract import collect_files, extract
    from graphify.build import build_from_json
    from graphify.cluster import cluster, score_all
    from graphify.analyze import god_nodes, surprising_connections, suggest_questions
    from graphify.report import generate
    from graphify.export import to_json, to_html

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / ".graphify_python").write_text(sys.executable, encoding="utf-8")
    (OUT_DIR / ".graphify_root").write_text(str(REPO_ROOT), encoding="utf-8")

    print(f"[graphify-memory] scan root: {REPO_ROOT}")
    detection = detect(REPO_ROOT, extra_excludes=EXTRA_EXCLUDES)
    (OUT_DIR / ".graphify_detect.json").write_text(
        json.dumps(detection, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    files = detection.get("files", {})
    print(
        "[graphify-memory] files: "
        f"code={len(files.get('code', []))} "
        f"doc={len(files.get('document', []))} "
        f"paper={len(files.get('paper', []))} "
        f"image={len(files.get('image', []))} "
        f"total={detection.get('total_files')} "
        f"words~{detection.get('total_words', 0):,}"
    )

    code_files: list[Path] = []
    for f in files.get("code", []):
        code_files.extend(collect_files(Path(f)) if Path(f).is_dir() else [Path(f)])
    print(f"[graphify-memory] AST extracting {len(code_files)} code files ...")
    extraction = extract(code_files, cache_root=REPO_ROOT, root=REPO_ROOT)
    (OUT_DIR / ".graphify_extract.json").write_text(
        json.dumps(extraction, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"[graphify-memory] AST: {len(extraction.get('nodes', []))} nodes, "
        f"{len(extraction.get('edges', []))} edges"
    )

    # Code-only: no semantic layer (docs are covered structurally via AST +
    # report; semantic LLM extraction runs only when an API key is set).
    for n in extraction.get("nodes", []):
        n.setdefault("_origin", "ast")
    for e in extraction.get("edges", []):
        e.setdefault("_origin", "ast")

    graph = build_from_json(extraction, root=str(REPO_ROOT))
    if graph.number_of_nodes() == 0:
        print("[graphify-memory] ERROR: empty graph, aborting.", file=sys.stderr)
        return 1
    communities = cluster(graph)
    cohesion = score_all(graph, communities)
    gods = god_nodes(graph)
    surprises = surprising_connections(graph, communities)
    labels = {cid: f"Community {cid}" for cid in communities}
    questions = suggest_questions(graph, communities, labels)
    tokens = {"input": 0, "output": 0}

    report = generate(
        graph,
        communities,
        cohesion,
        labels,
        gods,
        surprises,
        detection,
        tokens,
        str(REPO_ROOT),
        suggested_questions=questions,
    )
    wrote = to_json(graph, communities, str(OUT_DIR / "graph.json"), community_labels=labels)
    if not wrote:
        print("[graphify-memory] refused to shrink existing graph.json (#479).", file=sys.stderr)
        return 1
    (OUT_DIR / "GRAPH_REPORT.md").write_text(report, encoding="utf-8")

    try:
        to_html(graph, communities, str(OUT_DIR / "graph.html"), community_labels=labels)
    except Exception as exc:  # noqa: BLE001 - viz is optional
        print(f"[graphify-memory] html skipped: {exc}")

    save_manifest(
        {k: v for k, v in files.items() if v},
        root=str(REPO_ROOT),
        scan_corpus={k: v for k, v in files.items() if v},
    )
    print(f"[graphify-memory] done -> {OUT_DIR}/graph.json, GRAPH_REPORT.md, graph.html")
    print(f"[graphify-memory] nodes={graph.number_of_nodes()} edges={graph.number_of_edges()} communities={len(communities)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build code-only graphify memory.")
    parser.add_argument("--force", action="store_true", help="allow graph shrink")
    args = parser.parse_args(argv)
    if args.force:
        import os

        os.environ["GRAPHIFY_FORCE"] = "1"
    return build()


if __name__ == "__main__":
    raise SystemExit(main())
