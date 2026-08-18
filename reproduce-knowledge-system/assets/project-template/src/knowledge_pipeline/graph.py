from __future__ import annotations

import itertools
from collections import Counter
from typing import Any

from .config import Project
from .util import read_jsonl, require_validated, stable_id, stage_manifest, tokens, write_json, write_jsonl


STOPWORDS = {
    "그리고", "그러나", "대한", "또는", "에서", "으로", "하는", "한다", "있다", "없다", "경우", "따른다",
    "the", "and", "for", "with", "from", "this", "that", "shall", "must",
}


def build(project: Project) -> dict[str, Any]:
    require_validated(project, "03-rag")
    stage_root = project.artifact("04-graph")
    stage_root.mkdir(parents=True, exist_ok=True)
    documents = [record for record in read_jsonl(project.artifact("01-corpus", "documents.jsonl")) if record["eligible"]]
    segments = [record for record in read_jsonl(project.artifact("01-corpus", "segments.jsonl")) if record["eligible"]]
    min_frequency = int(project.config["graph"]["min_term_frequency"])
    max_terms = int(project.config["graph"]["max_terms"])
    max_per_segment = int(project.config["graph"]["max_terms_per_segment"])
    frequency = Counter(token for segment in segments for token in tokens(segment["text"]) if token not in STOPWORDS)
    vocabulary = {
        token for token, count in sorted(frequency.items(), key=lambda item: (-item[1], item[0]))[:max_terms] if count >= min_frequency
    }
    nodes = []
    edges = []
    provenance = []
    for document in documents:
        nodes.append({"node_id": document["document_id"], "node_type": "Document", "label": document["title"], "status": "approved"})
    for token in sorted(vocabulary):
        nodes.append({"node_id": stable_id("term", token), "node_type": "Term", "label": token, "status": "candidate"})
    for segment in segments:
        nodes.append({"node_id": segment["segment_id"], "node_type": "Segment", "label": f"segment {segment['ordinal'] + 1}", "status": "approved"})
        provenance_id = stable_id("provenance", segment["segment_id"], segment["content_sha256"])
        provenance.append(
            {
                "provenance_id": provenance_id,
                "segment_id": segment["segment_id"],
                "document_id": segment["document_id"],
                "content_sha256": segment["content_sha256"],
            }
        )
        edges.append(
            {
                "edge_id": stable_id("edge", segment["document_id"], "HAS_SEGMENT", segment["segment_id"]),
                "subject_id": segment["document_id"],
                "predicate_candidate": "HAS_SEGMENT",
                "object_id": segment["segment_id"],
                "status": "approved",
                "confidence": 1.0,
                "provenance_ids": [provenance_id],
            }
        )
        present = sorted(set(token for token in tokens(segment["text"]) if token in vocabulary))[:max_per_segment]
        for token in present:
            term_id = stable_id("term", token)
            edges.append(
                {
                    "edge_id": stable_id("edge", segment["segment_id"], "MENTIONS", term_id),
                    "subject_id": segment["segment_id"],
                    "predicate_candidate": "MENTIONS",
                    "object_id": term_id,
                    "status": "approved",
                    "confidence": 1.0,
                    "provenance_ids": [provenance_id],
                }
            )
        for left, right in itertools.combinations(present, 2):
            left_id, right_id = stable_id("term", left), stable_id("term", right)
            edges.append(
                {
                    "edge_id": stable_id("edge", left_id, "CO_OCCURS", right_id, segment["segment_id"]),
                    "subject_id": left_id,
                    "predicate_candidate": "CO_OCCURS",
                    "object_id": right_id,
                    "status": "candidate",
                    "confidence": 0.5,
                    "provenance_ids": [provenance_id],
                }
            )
    nodes.sort(key=lambda record: record["node_id"])
    edges.sort(key=lambda record: record["edge_id"])
    provenance.sort(key=lambda record: record["provenance_id"])
    node_ids = {record["node_id"] for record in nodes}
    provenance_ids = {record["provenance_id"] for record in provenance}
    nodes_path = stage_root / "nodes.jsonl"
    edges_path = stage_root / "edges.jsonl"
    provenance_path = stage_root / "provenance.jsonl"
    conflicts_path = stage_root / "conflicts.jsonl"
    snapshot_path = stage_root / "graph-snapshot.json"
    write_jsonl(nodes_path, nodes)
    write_jsonl(edges_path, edges)
    write_jsonl(provenance_path, provenance)
    write_jsonl(conflicts_path, [])
    write_json(snapshot_path, {"nodes": nodes, "edges": edges})
    gates = {
        "nodes_nonempty": bool(nodes),
        "dangling_edges_zero": all(edge["subject_id"] in node_ids and edge["object_id"] in node_ids for edge in edges),
        "missing_provenance_zero": all(set(edge["provenance_ids"]).issubset(provenance_ids) for edge in edges),
        "duplicate_node_ids_zero": len(node_ids) == len(nodes),
        "duplicate_edge_ids_zero": len({edge["edge_id"] for edge in edges}) == len(edges),
    }
    inputs = [
        project.artifact("01-corpus", "documents.jsonl"),
        project.artifact("01-corpus", "segments.jsonl"),
        project.artifact("03-rag", "manifest.json"),
    ]
    outputs = [nodes_path, edges_path, provenance_path, conflicts_path, snapshot_path]
    manifest = stage_manifest(project, "04-graph", inputs, outputs, gates)
    write_json(stage_root / "manifest.json", manifest)
    return manifest
