#!/usr/bin/env python3
"""Scan portable configuration and code for host, account, or secret leakage."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


SKIP_PARTS = {".git", ".work", "artifacts", "data", "__pycache__"}
TEXT_SUFFIXES = {"", ".json", ".jsonl", ".md", ".py", ".toml", ".txt", ".yaml", ".yml"}
PATTERNS = {
    "mac-user-path": re.compile(re.escape("/" + "Users/") + r"[^/\s]+/"),
    "linux-user-path": re.compile(re.escape("/" + "home/") + r"[^/\s]+/"),
    "windows-user-path": re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+\\"),
    "email-address": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    "private-key": re.compile(r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    "literal-secret": re.compile(r"(?i)(?:api[_-]?key|token|password)\s*[:=]\s*['\"][^$\s][^'\"]+['\"]"),
}


def iter_text_files(root: Path):
    self_path = Path(__file__).resolve()
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.resolve() == self_path:
            continue
        if any(part in SKIP_PARTS for part in path.relative_to(root).parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        yield path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    findings: list[str] = []
    for path in iter_text_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        for line_number, line in enumerate(text.splitlines(), start=1):
            for label, pattern in PATTERNS.items():
                if pattern.search(line):
                    findings.append(f"{path.relative_to(root)}:{line_number}: {label}")
    if findings:
        print("\n".join(findings))
        return 1
    print("portability scan passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
