from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from typing import Any

from .config import Project
from .extractors import extract
from .util import chunk_text, sha256_file, stable_id, stage_manifest, write_json, write_jsonl


def _metadata(project: Project) -> dict[str, dict[str, Any]]:
    path = project.path("source_metadata")
    records: dict[str, dict[str, Any]] = {}
    if not path.is_file():
        return records
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        record = json.loads(raw)
        relative = record.get("relative_path")
        if not relative or relative in records:
            raise ValueError(f"invalid or duplicate source metadata at line {line_number}")
        records[relative] = record
    return records


def build(project: Project) -> dict[str, Any]:
    sources_root = project.path("sources")
    stage_root = project.artifact("01-corpus")
    extracts_root = stage_root / "extracts"
    sources = sorted(path for path in sources_root.rglob("*") if path.is_file() and not path.name.startswith("."))
    metadata = _metadata(project)
    trust_supplied = bool(project.config["corpus"]["trust_supplied_corpus"])
    require_currentness = bool(project.config["corpus"]["require_currentness_metadata"])
    max_chars = int(project.config["corpus"]["chunk_max_chars"])
    overlap = int(project.config["corpus"]["chunk_overlap_chars"])

    registry: list[dict[str, Any]] = []
    documents: list[dict[str, Any]] = []
    segments: list[dict[str, Any]] = []
    extraction_failures = 0
    currentness_verified = True

    for source in sources:
        relative = source.relative_to(sources_root).as_posix()
        source_hash = sha256_file(source)
        source_id = f"source:sha256:{source_hash}"
        item = metadata.get(relative, {})
        series_id = item.get("series_id") or stable_id("series", relative)
        status = item.get("status")
        is_latest = item.get("is_latest")
        if status is None:
            status = "active" if trust_supplied else "needs-human-check"
        if is_latest is None:
            is_latest = bool(trust_supplied)
        if not item:
            currentness_verified = False

        extraction_error = None
        extractor = None
        text = ""
        try:
            text, extractor = extract(source)
            if not text:
                raise RuntimeError("extracted text is empty")
        except Exception as error:  # preserve candidate and fail closed
            extraction_failures += 1
            extraction_error = str(error)
            status = "needs-human-check"
            is_latest = False

        eligible = status == "active" and bool(is_latest) and not extraction_error
        document_id = stable_id("document", source_id, 0)
        extract_path = extracts_root / f"{source_hash}.md"
        if text:
            extract_path.parent.mkdir(parents=True, exist_ok=True)
            extract_path.write_text(text + "\n", encoding="utf-8")

        registry.append(
            {
                "source_id": source_id,
                "series_id": series_id,
                "relative_path": relative,
                "sha256": source_hash,
                "size": source.stat().st_size,
                "mime": mimetypes.guess_type(source.name)[0] or "application/octet-stream",
                "publisher": item.get("publisher"),
                "source_url": item.get("source_url"),
                "attachment_url": item.get("attachment_url"),
                "published_at": item.get("published_at"),
                "effective_at": item.get("effective_at"),
                "version_rank": item.get("version_rank"),
                "status": status,
                "eligible": eligible,
                "is_latest": bool(is_latest),
                "supersedes": item.get("supersedes"),
                "duplicate_of": item.get("duplicate_of"),
                "extraction": {
                    "extractor": extractor,
                    "error": extraction_error,
                    "output": extract_path.relative_to(project.root).as_posix() if text else None,
                    "output_sha256": sha256_file(extract_path) if text else None,
                },
                "review": item.get("review"),
            }
        )
        documents.append(
            {
                "document_id": document_id,
                "source_id": source_id,
                "title": item.get("title") or source.stem,
                "relative_path": relative,
                "eligible": eligible,
                "is_latest": bool(is_latest),
                "status": status,
            }
        )
        for ordinal, chunk in enumerate(chunk_text(text, max_chars, overlap)):
            segment_id = stable_id("segment", document_id, ordinal, chunk)
            segments.append(
                {
                    "segment_id": segment_id,
                    "document_id": document_id,
                    "ordinal": ordinal,
                    "text": chunk,
                    "content_sha256": stable_id("text", chunk).split(":", 1)[1],
                    "eligible": eligible,
                    "is_latest": bool(is_latest),
                    "location": {"section": ordinal + 1},
                }
            )

    registry.sort(key=lambda record: record["source_id"])
    documents.sort(key=lambda record: record["document_id"])
    segments.sort(key=lambda record: record["segment_id"])

    registry_path = project.path("state") / "source-registry.jsonl"
    documents_path = stage_root / "documents.jsonl"
    segments_path = stage_root / "segments.jsonl"
    tables_path = stage_root / "tables.jsonl"
    change_path = stage_root / "change-report.json"
    write_jsonl(registry_path, registry)
    write_jsonl(documents_path, documents)
    write_jsonl(segments_path, segments)
    write_jsonl(tables_path, [])
    write_json(
        change_path,
        {
            "sources": len(registry),
            "active": sum(1 for record in registry if record["eligible"]),
            "inactive": sum(1 for record in registry if not record["eligible"]),
            "segments": len(segments),
            "extraction_failures": extraction_failures,
        },
    )
    outputs = [registry_path, documents_path, segments_path, tables_path, change_path]
    outputs.extend(sorted(extracts_root.glob("*.md")))
    inputs = [project.root / "knowledge-project.toml", project.root / "config" / "components.lock.json", *sources]
    if project.path("source_metadata").is_file():
        inputs.append(project.path("source_metadata"))
    gates = {
        "sources_nonempty": bool(sources),
        "extraction_success": extraction_failures == 0,
        "active_documents_nonempty": any(record["eligible"] for record in registry),
        "currentness_requirement_satisfied": currentness_verified or not require_currentness,
        "inactive_documents_ineligible": all(
            record["eligible"] == (record["status"] == "active" and record["is_latest"] and not record["extraction"]["error"])
            for record in registry
        ),
    }
    warnings = []
    if not currentness_verified:
        warnings.append("one or more sources rely on the supplied-corpus trust policy")
    if extraction_failures:
        warnings.append("one or more source formats require extraction review")
    manifest = stage_manifest(project, "01-corpus", inputs, outputs, gates, warnings)
    write_json(stage_root / "manifest.json", manifest)
    return manifest
