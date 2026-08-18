#!/usr/bin/env python3
"""Validate the distributable skill suite and optionally run its reference pipeline."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FRONTMATTER = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
USER_PATH_PATTERNS = (
    re.compile(re.escape("/" + "Users/") + r"[^/\s]+/"),
    re.compile(re.escape("/" + "home/") + r"[^/\s]+/"),
    re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+\\"),
)
EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
CONCRETE_LOCATION_PATTERNS = (
    re.compile(r"https?://drive\.google\.com/drive/(?:u/\d+/)?folders/[A-Za-z0-9_-]{10,}", re.I),
    re.compile(r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", re.I),
)
TEXT_SUFFIXES = {"", ".css", ".html", ".json", ".jsonl", ".md", ".py", ".toml", ".txt", ".yaml", ".yml"}


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def validate() -> list[str]:
    errors: list[str] = []
    manifest_path = ROOT / "suite-manifest.json"
    try:
        suite = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as error:
        return [f"invalid suite manifest: {error}"]
    skills = suite.get("skills", [])
    if len(skills) != 7 or len(set(skills)) != len(skills):
        fail(errors, "suite manifest must list seven unique skills")
    for name in skills:
        skill_root = ROOT / name
        skill_md = skill_root / "SKILL.md"
        agent_yaml = skill_root / "agents" / "openai.yaml"
        if not skill_md.is_file() or not agent_yaml.is_file():
            fail(errors, f"missing required skill files: {name}")
            continue
        content = skill_md.read_text(encoding="utf-8")
        match = FRONTMATTER.match(content)
        if not match or f"name: {name}" not in match.group(1):
            fail(errors, f"frontmatter name mismatch: {name}")
        if "description:" not in (match.group(1) if match else ""):
            fail(errors, f"frontmatter description missing: {name}")
        agent = agent_yaml.read_text(encoding="utf-8")
        if f"${name}" not in agent:
            fail(errors, f"default prompt does not name the skill: {name}")

    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or "dist" in path.relative_to(ROOT).parts or "__pycache__" in path.parts:
            continue
        suffix = path.suffix.casefold()
        try:
            if suffix == ".json":
                json.loads(path.read_text(encoding="utf-8"))
            elif suffix == ".toml":
                with path.open("rb") as stream:
                    tomllib.load(stream)
            elif suffix == ".py":
                compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except Exception as error:
            fail(errors, f"syntax error in {path.relative_to(ROOT)}: {error}")
        if suffix not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "[" + "TODO" in text or "TO" + "DO:" in text:
            fail(errors, f"placeholder remains in {path.relative_to(ROOT)}")
        if path.name not in {"validate_suite.py", "scan_portability.py"}:
            for pattern in USER_PATH_PATTERNS:
                if pattern.search(text):
                    fail(errors, f"user-specific absolute path in {path.relative_to(ROOT)}")
            if EMAIL_PATTERN.search(text):
                fail(errors, f"email address in {path.relative_to(ROOT)}")
            for pattern in CONCRETE_LOCATION_PATTERNS:
                if pattern.search(text):
                    fail(errors, f"concrete external location in {path.relative_to(ROOT)}")
    return errors


def smoke_test() -> None:
    bootstrap = ROOT / "reproduce-knowledge-system" / "scripts" / "bootstrap_project.py"
    with tempfile.TemporaryDirectory(prefix="knowledge-suite-smoke-") as temporary:
        project = Path(temporary) / "project"
        subprocess.run([sys.executable, str(bootstrap), "--target", str(project)], check=True)
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(project / "src")
        subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
            cwd=project,
            env=environment,
            check=True,
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    errors = validate()
    if errors:
        print("\n".join(errors))
        return 1
    if args.smoke:
        smoke_test()
    print("skill suite validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
