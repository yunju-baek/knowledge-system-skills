#!/usr/bin/env python3
"""Install the seven skills transactionally without overwriting by default."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file() and "__pycache__" not in item.parts):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    default_codex_root = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    parser.add_argument("--target", type=Path, default=default_codex_root / "skills")
    parser.add_argument("--upgrade", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve()
    target = args.target.resolve()
    suite = json.loads((source / "suite-manifest.json").read_text(encoding="utf-8"))
    skills = suite["skills"]
    source_digests = {}
    conflicts = []
    for name in skills:
        skill_source = source / name
        if not (skill_source / "SKILL.md").is_file():
            raise SystemExit(f"invalid skill source: {name}")
        source_digests[name] = tree_digest(skill_source)
        installed = target / name
        if installed.exists() and tree_digest(installed) != source_digests[name]:
            conflicts.append(name)
    if conflicts and not args.upgrade:
        raise SystemExit("different installed skills exist; rerun with --upgrade after review: " + ", ".join(conflicts))

    target.mkdir(parents=True, exist_ok=True)
    staging_root = Path(tempfile.mkdtemp(prefix=".knowledge-system-skills-staging-", dir=target))
    backup_root = target / ".knowledge-system-skills-backups" / (
        suite["version"] + "-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    )
    changed = [name for name in skills if not (target / name).exists() or tree_digest(target / name) != source_digests[name]]
    moved_existing: list[str] = []
    installed_new: list[str] = []
    try:
        for name in changed:
            shutil.copytree(source / name, staging_root / name)
            if tree_digest(staging_root / name) != source_digests[name]:
                raise RuntimeError(f"staging verification failed: {name}")
        for name in changed:
            destination = target / name
            if destination.exists():
                backup_root.mkdir(parents=True, exist_ok=True)
                os.replace(destination, backup_root / name)
                moved_existing.append(name)
            os.replace(staging_root / name, destination)
            installed_new.append(name)
    except Exception:
        for name in reversed(installed_new):
            destination = target / name
            if destination.exists():
                shutil.rmtree(destination)
        for name in reversed(moved_existing):
            os.replace(backup_root / name, target / name)
        raise
    finally:
        if staging_root.exists():
            shutil.rmtree(staging_root)

    install_manifest = {
        "schema_version": 1,
        "package": suite["package"],
        "version": suite["version"],
        "skills": {name: source_digests[name] for name in skills},
        "changed": changed,
        "backup": backup_root.relative_to(target).as_posix() if moved_existing else None,
    }
    atomic_json(target / ".knowledge-system-skills-install.json", install_manifest)
    print(json.dumps(install_manifest, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
