from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .config import Project
from .util import read_jsonl, sha256_file, write_json


STAGES = ("01-corpus", "02-index", "03-rag", "04-graph", "05-ontology", "06-service")


def validate(project: Project) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    manifests = {}
    for stage in STAGES:
        path = project.artifact(stage, "manifest.json")
        checks[f"{stage}:manifest_exists"] = path.is_file()
        if not path.is_file():
            continue
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifests[stage] = manifest
        checks[f"{stage}:validated"] = manifest.get("status") == "validated"
        for record in manifest.get("inputs", []) + manifest.get("outputs", []):
            artifact = project.root / record["path"]
            checks[f"{stage}:hash:{record['path']}"] = artifact.is_file() and sha256_file(artifact) == record["sha256"]

    registry = read_jsonl(project.path("state") / "source-registry.jsonl")
    checks["lifecycle:inactive_ineligible"] = all(
        record["eligible"] or record["status"] != "active" or not record["is_latest"] for record in registry
    )
    segments = {record["segment_id"] for record in read_jsonl(project.artifact("01-corpus", "segments.jsonl")) if record["eligible"]}
    chunks = read_jsonl(project.artifact("02-index", "chunks.jsonl"))
    checks["index:active_segment_set_exact"] = {record["segment_id"] for record in chunks} == segments
    database = project.artifact("02-index", "index.sqlite3")
    if database.is_file():
        connection = sqlite3.connect(database)
        try:
            checks["index:sqlite_integrity"] = connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            connection.close()
    graph_nodes = {record["node_id"] for record in read_jsonl(project.artifact("04-graph", "nodes.jsonl"))}
    graph_edges = read_jsonl(project.artifact("04-graph", "edges.jsonl"))
    checks["graph:dangling_edges_zero"] = all(
        edge["subject_id"] in graph_nodes and edge["object_id"] in graph_nodes for edge in graph_edges
    )
    checks["service:manifest_chain_complete"] = len(manifests) == len(STAGES)
    report = {
        "schema_version": 1,
        "status": "passed" if checks and all(checks.values()) else "failed",
        "checks": dict(sorted(checks.items())),
        "stage_status": {stage: manifests.get(stage, {}).get("status", "missing") for stage in STAGES},
    }
    write_json(project.path("artifacts") / "validation-report.json", report)
    return report
