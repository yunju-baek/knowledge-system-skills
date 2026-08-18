#!/usr/bin/env python3
"""Build a deterministic distribution archive for the skill suite."""

from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
import tarfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def files_to_package(skills: list[str]) -> list[Path]:
    roots = [ROOT / name for name in skills]
    files = [ROOT / "README.md", ROOT / "USAGE.md", ROOT / "suite-manifest.json"]
    files.extend(sorted((ROOT / "scripts").glob("*.py")))
    for skill_root in roots:
        files.extend(sorted(path for path in skill_root.rglob("*") if path.is_file() and "__pycache__" not in path.parts))
    return sorted(set(files), key=lambda path: path.relative_to(ROOT).as_posix())


def main() -> int:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_suite.py")], check=True)
    suite = json.loads((ROOT / "suite-manifest.json").read_text(encoding="utf-8"))
    package_name = f"{suite['package']}-{suite['version']}"
    output_root = ROOT / "dist"
    output_root.mkdir(parents=True, exist_ok=True)
    archive_path = output_root / f"{package_name}.tar.gz"
    with archive_path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for path in files_to_package(suite["skills"]):
                    relative = path.relative_to(ROOT)
                    info = tarfile.TarInfo(f"{package_name}/{relative.as_posix()}")
                    info.size = path.stat().st_size
                    info.mtime = 0
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    info.mode = 0o755 if path.suffix == ".py" else 0o644
                    with path.open("rb") as stream:
                        archive.addfile(info, stream)
    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    checksum_path = archive_path.with_suffix(archive_path.suffix + ".sha256")
    checksum_path.write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
    print(archive_path)
    print(checksum_path)
    print(digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
