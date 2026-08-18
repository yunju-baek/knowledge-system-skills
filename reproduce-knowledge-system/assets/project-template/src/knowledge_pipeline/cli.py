from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import corpus, graph, index, ontology, rag, sample, service
from .config import Project
from .validate import validate


BUILDERS = {
    "corpus": corpus.build,
    "index": index.build,
    "rag": rag.build,
    "graph": graph.build,
    "ontology": ontology.build,
    "service": service.build,
}


def _print(value) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="knowledge-pipeline")
    parser.add_argument("--project", type=Path, default=Path.cwd())
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("stage", choices=[*BUILDERS, "all"])
    query_parser = subparsers.add_parser("query")
    query_parser.add_argument("query")
    query_parser.add_argument("--limit", type=int)
    serve_parser = subparsers.add_parser("serve")
    serve_parser.add_argument("--host")
    serve_parser.add_argument("--port", type=int)
    subparsers.add_parser("validate")
    sample_parser = subparsers.add_parser("load-sample")
    sample_parser.add_argument("--run", action="store_true", help="run all stages after loading the sample")
    args = parser.parse_args(argv)
    project = Project.load(args.project)

    if args.command == "run":
        names = list(BUILDERS) if args.stage == "all" else [args.stage]
        result = None
        for name in names:
            result = BUILDERS[name](project)
            print(f"{name}: {result['status']}")
            if result["status"] != "validated":
                return 1
        return 0
    if args.command == "query":
        _print({"query": args.query, **rag.answer(project, args.query, args.limit)})
        return 0
    if args.command == "serve":
        service.serve(project, args.host, args.port)
        return 0
    if args.command == "validate":
        result = validate(project)
        _print(result)
        return 0 if result["status"] == "passed" else 1
    if args.command == "load-sample":
        _print({"copied": sample.load(project)})
        if args.run:
            for name, builder in BUILDERS.items():
                result = builder(project)
                print(f"{name}: {result['status']}")
                if result["status"] != "validated":
                    return 1
        return 0
    return 2
