from __future__ import annotations

import json
import sqlite3
import struct
from pathlib import Path
from typing import Any

from .config import Project
from .util import (
    cosine,
    read_jsonl,
    require_validated,
    signed_feature_vector,
    stable_id,
    stage_manifest,
    tokens,
    write_json,
    write_jsonl,
)


def _pack(vector: list[float]) -> bytes:
    return struct.pack(f"<{len(vector)}f", *vector)


def _unpack(blob: bytes, dimension: int) -> list[float]:
    return list(struct.unpack(f"<{dimension}f", blob))


def build(project: Project) -> dict[str, Any]:
    require_validated(project, "01-corpus")
    stage_root = project.artifact("02-index")
    stage_root.mkdir(parents=True, exist_ok=True)
    segments_path = project.artifact("01-corpus", "segments.jsonl")
    documents_path = project.artifact("01-corpus", "documents.jsonl")
    segments = [record for record in read_jsonl(segments_path) if record["eligible"] and record["is_latest"]]
    documents = {record["document_id"]: record for record in read_jsonl(documents_path)}
    dimension = int(project.config["index"]["vector_dimension"])
    chunks = []
    for record in segments:
        document = documents[record["document_id"]]
        chunks.append(
            {
                "chunk_id": stable_id("chunk", record["segment_id"], "index-v1"),
                "document_id": record["document_id"],
                "segment_id": record["segment_id"],
                "ordinal": record["ordinal"],
                "title": document["title"],
                "text": record["text"],
                "content_sha256": record["content_sha256"],
                "eligible": True,
                "is_latest": True,
            }
        )
    chunks.sort(key=lambda record: record["chunk_id"])
    chunks_path = stage_root / "chunks.jsonl"
    facts_path = stage_root / "table-facts.jsonl"
    database_path = stage_root / "index.sqlite3"
    logical_path = stage_root / "logical-index.jsonl"
    if database_path.exists():
        database_path.unlink()
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute(
            "CREATE TABLE chunks (chunk_id TEXT PRIMARY KEY, document_id TEXT NOT NULL, segment_id TEXT NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL, vector BLOB NOT NULL)"
        )
        connection.execute("CREATE VIRTUAL TABLE chunks_fts USING fts5(chunk_id UNINDEXED, title, text, tokenize='unicode61')")
        logical = []
        for chunk in chunks:
            vector = signed_feature_vector(f"{chunk['title']} {chunk['text']}", dimension)
            connection.execute(
                "INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?)",
                (chunk["chunk_id"], chunk["document_id"], chunk["segment_id"], chunk["title"], chunk["text"], _pack(vector)),
            )
            connection.execute(
                "INSERT INTO chunks_fts VALUES (?, ?, ?)",
                (chunk["chunk_id"], chunk["title"], chunk["text"]),
            )
            logical.append({**chunk, "vector": [round(value, 8) for value in vector]})
        connection.commit()
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        connection.close()
    write_jsonl(chunks_path, chunks)
    write_jsonl(facts_path, [])
    write_jsonl(logical_path, logical)
    gates = {
        "chunks_nonempty": bool(chunks),
        "sqlite_integrity": integrity == "ok",
        "active_segment_set_exact": {chunk["segment_id"] for chunk in chunks} == {record["segment_id"] for record in segments},
        "inactive_document_leakage_zero": all(documents[chunk["document_id"]]["eligible"] for chunk in chunks),
        "vector_dimension_exact": all(len(record["vector"]) == dimension for record in logical),
    }
    outputs = [chunks_path, facts_path, database_path, logical_path]
    inputs = [project.artifact("01-corpus", "manifest.json"), documents_path, segments_path]
    manifest = stage_manifest(project, "02-index", inputs, outputs, gates)
    write_json(stage_root / "manifest.json", manifest)
    return manifest


def search(project: Project, query: str, limit: int | None = None) -> list[dict[str, Any]]:
    require_validated(project, "02-index")
    dimension = int(project.config["index"]["vector_dimension"])
    limit = limit or int(project.config["rag"]["top_k"])
    lexical_weight = float(project.config["rag"]["lexical_weight"])
    vector_weight = float(project.config["rag"]["vector_weight"])
    query_terms = tokens(query)
    if not query_terms:
        return []
    match = " OR ".join(f'"{term.replace(chr(34), chr(34) * 2)}"' for term in query_terms)
    connection = sqlite3.connect(project.artifact("02-index", "index.sqlite3"))
    connection.row_factory = sqlite3.Row
    try:
        lexical_rows = connection.execute(
            "SELECT c.*, bm25(chunks_fts) AS score FROM chunks_fts JOIN chunks c USING(chunk_id) WHERE chunks_fts MATCH ? ORDER BY score LIMIT ?",
            (match, max(limit * 4, 20)),
        ).fetchall()
        all_rows = connection.execute("SELECT * FROM chunks ORDER BY chunk_id").fetchall()
    finally:
        connection.close()
    lexical_rank = {row["chunk_id"]: rank for rank, row in enumerate(lexical_rows, start=1)}
    query_vector = signed_feature_vector(query, dimension)
    vector_rows = sorted(
        ((cosine(query_vector, _unpack(row["vector"], dimension)), row) for row in all_rows),
        key=lambda item: (-item[0], item[1]["chunk_id"]),
    )
    vector_rank = {row["chunk_id"]: rank for rank, (_, row) in enumerate(vector_rows, start=1)}
    by_id = {row["chunk_id"]: row for row in all_rows}
    results = []
    for chunk_id in sorted(by_id):
        score = 0.0
        channels = {}
        if chunk_id in lexical_rank:
            channels["lexical_rank"] = lexical_rank[chunk_id]
            score += lexical_weight / (60 + lexical_rank[chunk_id])
        if chunk_id in vector_rank:
            channels["vector_rank"] = vector_rank[chunk_id]
            score += vector_weight / (60 + vector_rank[chunk_id])
        row = by_id[chunk_id]
        results.append(
            {
                "chunk_id": chunk_id,
                "document_id": row["document_id"],
                "segment_id": row["segment_id"],
                "title": row["title"],
                "text": row["text"],
                "score": round(score, 8),
                "channels": channels,
            }
        )
    return sorted(results, key=lambda item: (-item["score"], item["chunk_id"]))[:limit]
