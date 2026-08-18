from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Iterable

from . import __version__
from .config import Project


TOKEN_RE = re.compile(r"[0-9A-Za-z가-힣_]{2,}")
SENTENCE_RE = re.compile(r"(?<=[.!?。다요])\s+|\n+")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def stable_id(prefix: str, *parts: object) -> str:
    payload = "\x1f".join(str(part) for part in parts).encode("utf-8")
    return f"{prefix}:{sha256_bytes(payload)[:24]}"


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_json(path: Path, value: Any) -> None:
    atomic_write_text(path, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    atomic_write_text(path, "".join(canonical_json(record) + "\n" for record in records))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    records = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if raw.strip():
            try:
                records.append(json.loads(raw))
            except json.JSONDecodeError as error:
                raise ValueError(f"invalid JSONL at {path}:{line_number}: {error}") from error
    return records


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def tokens(text: str) -> list[str]:
    return [match.group(0).casefold() for match in TOKEN_RE.finditer(text)]


def sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_RE.split(text) if part.strip()]


def chunk_text(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n{2,}|(?=^#{1,6}\s)", text, flags=re.M) if part.strip()]
    chunks: list[str] = []
    buffer = ""
    for paragraph in paragraphs or [text]:
        if len(paragraph) > max_chars:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            start = 0
            while start < len(paragraph):
                chunks.append(paragraph[start : start + max_chars].strip())
                start += max(1, max_chars - overlap_chars)
            continue
        candidate = f"{buffer}\n\n{paragraph}".strip() if buffer else paragraph
        if len(candidate) <= max_chars:
            buffer = candidate
        else:
            chunks.append(buffer)
            tail = buffer[-overlap_chars:] if overlap_chars else ""
            buffer = f"{tail}\n\n{paragraph}".strip()
    if buffer:
        chunks.append(buffer)
    return [chunk for chunk in chunks if chunk]


def signed_feature_vector(text: str, dimension: int) -> list[float]:
    vector = [0.0] * dimension
    for token in tokens(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "little")
        index = value % dimension
        sign = -1.0 if value & (1 << 63) else 1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


def file_record(path: Path, root: Path) -> dict[str, Any]:
    return {
        "path": path.relative_to(root).as_posix(),
        "sha256": sha256_file(path),
        "size": path.stat().st_size,
    }


def code_revision(project: Project) -> str:
    digest = hashlib.sha256()
    source_root = project.root / "src"
    for path in sorted(source_root.rglob("*.py")):
        digest.update(path.relative_to(project.root).as_posix().encode("utf-8"))
        digest.update(path.read_bytes())
    return f"sha256:{digest.hexdigest()}"


def stage_manifest(
    project: Project,
    stage: str,
    inputs: Iterable[Path],
    outputs: Iterable[Path],
    gates: dict[str, bool],
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    input_records = [file_record(path, project.root) for path in sorted(set(inputs)) if path.is_file()]
    output_records = [file_record(path, project.root) for path in sorted(set(outputs)) if path.is_file()]
    validated = all(gates.values())
    return {
        "schema_version": 1,
        "stage": stage,
        "status": "validated" if validated else "failed",
        "config_sha256": sha256_file(project.root / "knowledge-project.toml"),
        "lock_sha256": sha256_file(project.root / "config" / "components.lock.json"),
        "code": {"revision": code_revision(project), "dirty": False, "version": __version__},
        "inputs": input_records,
        "outputs": output_records,
        "gates": dict(sorted(gates.items())),
        "determinism": {
            "mode": project.config["project"]["reproducibility_mode"],
            "seed": project.lock["determinism"]["random_seed"],
            "tolerance": 0,
        },
        "warnings": warnings or [],
    }


def require_validated(project: Project, stage: str) -> dict[str, Any]:
    path = project.artifact(stage, "manifest.json")
    if not path.is_file():
        raise RuntimeError(f"missing prerequisite manifest: {stage}")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("status") != "validated":
        raise RuntimeError(f"prerequisite stage is not validated: {stage}")
    return manifest
