from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Project:
    root: Path
    config: dict[str, Any]
    lock: dict[str, Any]

    @classmethod
    def load(cls, root: Path | str) -> "Project":
        resolved = Path(root).resolve()
        config_path = resolved / "knowledge-project.toml"
        lock_path = resolved / "config" / "components.lock.json"
        if not config_path.is_file() or not lock_path.is_file():
            raise FileNotFoundError("knowledge-project.toml or components.lock.json is missing")
        with config_path.open("rb") as stream:
            config = tomllib.load(stream)
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        return cls(resolved, config, lock)

    def path(self, key: str) -> Path:
        return self.root / self.config["paths"][key]

    def artifact(self, stage: str, *parts: str) -> Path:
        return self.path("artifacts") / stage / Path(*parts)
