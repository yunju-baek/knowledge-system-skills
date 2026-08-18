#!/usr/bin/env python3
"""Compare the reproducibility-relevant fields of two stage manifests."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


AUDIT_ONLY_KEYS = {"created_at", "finished_at", "hostname", "run_id", "runtime_seconds"}


def normalized(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: normalized(item)
            for key, item in sorted(value.items())
            if key not in AUDIT_ONLY_KEYS
        }
    if isinstance(value, list):
        items = [normalized(item) for item in value]
        if all(isinstance(item, dict) and "path" in item for item in items):
            return sorted(items, key=lambda item: str(item["path"]))
        return items
    return value


def first_difference(left: Any, right: Any, path: str = "$") -> str | None:
    if type(left) is not type(right):
        return f"{path}: type {type(left).__name__} != {type(right).__name__}"
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return f"{path}: keys {sorted(left)} != {sorted(right)}"
        for key in left:
            difference = first_difference(left[key], right[key], f"{path}.{key}")
            if difference:
                return difference
        return None
    if isinstance(left, list):
        if len(left) != len(right):
            return f"{path}: length {len(left)} != {len(right)}"
        for index, (left_item, right_item) in enumerate(zip(left, right, strict=True)):
            difference = first_difference(left_item, right_item, f"{path}[{index}]")
            if difference:
                return difference
        return None
    if left != right:
        return f"{path}: {left!r} != {right!r}"
    return None


def load(path: Path) -> Any:
    return normalized(json.loads(path.read_text(encoding="utf-8")))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--left", type=Path, required=True)
    parser.add_argument("--right", type=Path, required=True)
    args = parser.parse_args()

    difference = first_difference(load(args.left), load(args.right))
    if difference:
        print(f"rebuild mismatch: {difference}")
        return 1
    print("rebuild manifests match after audit-field normalization")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
