#!/usr/bin/env python3
"""Create or verify the portable knowledge-system project scaffold."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path


REQUIRED_DIRS = (
    "data/sources",
    "state",
    "artifacts",
    ".work",
    "tests/golden",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def copy_template(template_root: Path, target: Path) -> list[dict[str, object]]:
    inventory: list[dict[str, object]] = []
    for source in sorted(p for p in template_root.rglob("*") if p.is_file()):
        relative = source.relative_to(template_root)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            if sha256_file(destination) != sha256_file(source):
                raise SystemExit(f"refusing to overwrite modified file: {relative}")
        else:
            shutil.copy2(source, destination)
        inventory.append(
            {
                "path": relative.as_posix(),
                "sha256": sha256_file(source),
                "size": source.stat().st_size,
            }
        )
    return inventory


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, required=True)
    args = parser.parse_args()

    target = args.target.resolve()
    target.mkdir(parents=True, exist_ok=True)
    template_root = Path(__file__).resolve().parent.parent / "assets" / "project-template"
    inventory = copy_template(template_root, target)
    for relative in REQUIRED_DIRS:
        (target / relative).mkdir(parents=True, exist_ok=True)

    manifest = {
        "schema_version": 1,
        "scaffold": "portable-knowledge-system",
        "files": inventory,
    }
    manifest_path = target / "state" / "bootstrap-manifest.json"
    serialized = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if manifest_path.exists() and manifest_path.read_text(encoding="utf-8") != serialized:
        raise SystemExit("bootstrap manifest differs; inspect the project before continuing")
    manifest_path.write_text(serialized, encoding="utf-8")
    print(f"verified scaffold with {len(inventory)} template files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
