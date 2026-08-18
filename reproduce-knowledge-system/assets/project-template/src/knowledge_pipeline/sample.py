from __future__ import annotations

import shutil
from pathlib import Path

from .config import Project


def load(project: Project) -> list[str]:
    sample_root = project.root / "examples" / "sample-corpus"
    mappings = (
        (sample_root / "sources", project.path("sources")),
        (sample_root / "source-metadata.jsonl", project.path("source_metadata")),
        (sample_root / "golden-queries.jsonl", project.path("golden_queries")),
    )
    copied: list[str] = []
    for source, destination in mappings:
        if source.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
            for item in sorted(source.iterdir()):
                target = destination / item.name
                if target.exists() and target.read_bytes() != item.read_bytes():
                    raise RuntimeError(f"refusing to overwrite existing sample target: {target.relative_to(project.root)}")
                if not target.exists():
                    shutil.copy2(item, target)
                copied.append(target.relative_to(project.root).as_posix())
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists() and destination.read_bytes() != source.read_bytes():
                raise RuntimeError(f"refusing to overwrite existing sample target: {destination.relative_to(project.root)}")
            if not destination.exists():
                shutil.copy2(source, destination)
            copied.append(destination.relative_to(project.root).as_posix())
    return sorted(copied)
