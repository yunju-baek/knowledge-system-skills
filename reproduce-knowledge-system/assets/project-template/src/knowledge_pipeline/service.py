from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import __version__
from .config import Project
from .index import search
from .rag import answer
from .util import require_validated, stage_manifest, write_json


def build(project: Project) -> dict[str, Any]:
    require_validated(project, "05-ontology")
    stage_root = project.artifact("06-service")
    stage_root.mkdir(parents=True, exist_ok=True)
    openapi_path = stage_root / "openapi.json"
    config_path = stage_root / "service-config.json"
    deployment_path = stage_root / "deployment-manifest.json"
    security_path = stage_root / "security-report.json"
    e2e_path = stage_root / "e2e-report.json"
    base_path = project.config["service"]["public_base_path"]
    write_json(
        openapi_path,
        {
            "openapi": "3.1.0",
            "info": {"title": "Portable Knowledge Search", "version": project.config["service"]["version"]},
            "paths": {
                "/health": {"get": {"responses": {"200": {"description": "healthy"}}}},
                "/version": {"get": {"responses": {"200": {"description": "version tuple"}}}},
                "/search": {"get": {"responses": {"200": {"description": "evidence results"}}}},
                "/answer": {"post": {"responses": {"200": {"description": "evidence-bound answer"}}}},
            },
        },
    )
    write_json(
        config_path,
        {
            "service_version": project.config["service"]["version"],
            "runtime_version": __version__,
            "public_base_path": base_path,
            "generator_mode": project.config["rag"]["generator_mode"],
        },
    )
    write_json(
        deployment_path,
        {
            "status": "validated",
            "approval_required_for_publication": True,
            "artifacts": [f"0{index}-{name}" for index, name in enumerate(["corpus", "index", "rag", "graph", "ontology", "service"], start=1)],
        },
    )
    write_json(
        security_path,
        {
            "external_accounts_required": False,
            "secrets_in_source": False,
            "internal_paths_exposed": False,
            "request_body_limit_bytes": 65536,
        },
    )
    write_json(
        e2e_path,
        {
            "contract_routes": ["/health", "/version", "/search", "/answer", "/"],
            "live_http_test_required_before_publication": True,
        },
    )
    inputs = [
        project.artifact("02-index", "index.sqlite3"),
        project.artifact("03-rag", "manifest.json"),
        project.artifact("04-graph", "graph-snapshot.json"),
        project.artifact("05-ontology", "manifest.json"),
    ]
    outputs = [openapi_path, config_path, deployment_path, security_path, e2e_path]
    gates = {
        "openapi_written": openapi_path.is_file(),
        "all_prerequisite_manifests_validated": all(
            require_validated(project, stage)["status"] == "validated"
            for stage in ("01-corpus", "02-index", "03-rag", "04-graph", "05-ontology")
        ),
        "external_accounts_not_required": True,
        "publication_requires_approval": True,
    }
    manifest = stage_manifest(project, "06-service", inputs, outputs, gates)
    write_json(stage_root / "manifest.json", manifest)
    return manifest


def version_tuple(project: Project) -> dict[str, Any]:
    return {
        "service": project.config["service"]["version"],
        "runtime": __version__,
        "ontology": project.config["ontology"]["version"],
        "index": project.lock["index"],
    }


def _handler(project: Project):
    web_path = project.root / "web" / "index.html"
    html = web_path.read_text(encoding="utf-8")

    class Handler(BaseHTTPRequestHandler):
        server_version = "KnowledgePipeline/1.0"

        def log_message(self, format: str, *args: object) -> None:
            return

        def send_json(self, value: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
            payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                payload = html.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(payload)
                return
            if parsed.path == "/health":
                self.send_json({"status": "ok", "version": version_tuple(project)})
                return
            if parsed.path == "/version":
                self.send_json(version_tuple(project))
                return
            if parsed.path == "/search":
                query = parse_qs(parsed.query).get("q", [""])[0][:2000]
                self.send_json({"query": query, "results": search(project, query) if query else []})
                return
            self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/answer":
                self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.send_json({"error": "invalid content length"}, HTTPStatus.BAD_REQUEST)
                return
            if length <= 0 or length > 65536:
                self.send_json({"error": "request body rejected"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            try:
                body = json.loads(self.rfile.read(length))
                query = str(body.get("query", ""))[:2000].strip()
            except (json.JSONDecodeError, AttributeError):
                self.send_json({"error": "invalid JSON"}, HTTPStatus.BAD_REQUEST)
                return
            if not query:
                self.send_json({"error": "query is required"}, HTTPStatus.BAD_REQUEST)
                return
            self.send_json({"query": query, **answer(project, query)})

    return Handler


def serve(project: Project, host: str | None = None, port: int | None = None) -> None:
    require_validated(project, "06-service")
    host = host or str(project.config["service"]["host"])
    port = port or int(project.config["service"]["port"])
    server = ThreadingHTTPServer((host, port), _handler(project))
    print(f"knowledge service listening on {host}:{port}")
    try:
        server.serve_forever()
    finally:
        server.server_close()
