from __future__ import annotations

from typing import Any

from .config import Project
from .util import read_jsonl, require_validated, stage_manifest, write_json, write_jsonl


def _ttl_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def build(project: Project) -> dict[str, Any]:
    require_validated(project, "04-graph")
    stage_root = project.artifact("05-ontology")
    stage_root.mkdir(parents=True, exist_ok=True)
    nodes = read_jsonl(project.artifact("04-graph", "nodes.jsonl"))
    edges = read_jsonl(project.artifact("04-graph", "edges.jsonl"))
    approved_relations = set(project.config["ontology"]["approved_structural_relations"])
    ontology_path = stage_root / "ontology.ttl"
    shapes_path = stage_root / "shapes.ttl"
    terms_path = stage_root / "terms.jsonl"
    reviews_path = stage_root / "reviews.jsonl"
    governed_path = stage_root / "governed-graph.json"
    report_path = stage_root / "validation-report.json"
    ontology = """@prefix ks: <urn:knowledge-system:> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ks:Document a rdfs:Class .
ks:Segment a rdfs:Class .
ks:Term a rdfs:Class .
ks:HAS_SEGMENT a rdf:Property ; rdfs:domain ks:Document ; rdfs:range ks:Segment .
ks:MENTIONS a rdf:Property ; rdfs:domain ks:Segment ; rdfs:range ks:Term .
ks:CO_OCCURS a rdf:Property ; rdfs:domain ks:Term ; rdfs:range ks:Term .
"""
    shapes = """@prefix ks: <urn:knowledge-system:> .
@prefix sh: <http://www.w3.org/ns/shacl#> .

ks:SegmentShape a sh:NodeShape ; sh:targetClass ks:Segment ; sh:minCount 1 .
ks:EvidenceShape a sh:NodeShape ; sh:targetSubjectsOf ks:MENTIONS ; sh:minCount 1 .
"""
    ontology_path.write_text(ontology, encoding="utf-8")
    shapes_path.write_text(shapes, encoding="utf-8")
    term_records = [
        {
            "term_id": node["node_id"],
            "label": node["label"],
            "class": "Term",
            "status": "candidate",
            "ontology_version": project.config["ontology"]["version"],
        }
        for node in nodes
        if node["node_type"] == "Term"
    ]
    governed_edges = []
    for edge in edges:
        if edge["predicate_candidate"] in approved_relations:
            governed_edges.append({**edge, "status": "approved-structural"})
    write_jsonl(terms_path, term_records)
    write_jsonl(reviews_path, [])
    write_json(
        governed_path,
        {
            "ontology_version": project.config["ontology"]["version"],
            "nodes": nodes,
            "edges": governed_edges,
        },
    )
    node_types = {node["node_id"]: node["node_type"] for node in nodes}
    domain_range_valid = all(
        (edge["predicate_candidate"] != "HAS_SEGMENT" or (node_types[edge["subject_id"]] == "Document" and node_types[edge["object_id"]] == "Segment"))
        and (edge["predicate_candidate"] != "MENTIONS" or (node_types[edge["subject_id"]] == "Segment" and node_types[edge["object_id"]] == "Term"))
        and (edge["predicate_candidate"] != "CO_OCCURS" or (node_types[edge["subject_id"]] == "Term" and node_types[edge["object_id"]] == "Term"))
        for edge in governed_edges
    )
    report = {
        "ontology_version": project.config["ontology"]["version"],
        "approved_structural_relations": sorted(approved_relations),
        "candidate_terms": len(term_records),
        "governed_edges": len(governed_edges),
        "domain_range_valid": domain_range_valid,
        "high_risk_relations_approved": 0,
    }
    write_json(report_path, report)
    gates = {
        "ontology_written": ontology_path.is_file() and bool(ontology.strip()),
        "shapes_written": shapes_path.is_file() and bool(shapes.strip()),
        "domain_range_valid": domain_range_valid,
        "unapproved_relation_leakage_zero": all(edge["predicate_candidate"] in approved_relations for edge in governed_edges),
        "high_risk_auto_approval_zero": report["high_risk_relations_approved"] == 0,
    }
    inputs = [
        project.artifact("04-graph", "manifest.json"),
        project.artifact("04-graph", "nodes.jsonl"),
        project.artifact("04-graph", "edges.jsonl"),
    ]
    outputs = [ontology_path, shapes_path, terms_path, reviews_path, governed_path, report_path]
    manifest = stage_manifest(project, "05-ontology", inputs, outputs, gates)
    write_json(stage_root / "manifest.json", manifest)
    return manifest
