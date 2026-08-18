from __future__ import annotations

import json
import shutil
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from knowledge_pipeline import corpus, graph, index, ontology, rag, sample, service
from knowledge_pipeline.config import Project
from knowledge_pipeline.validate import validate


ROOT = Path(__file__).resolve().parents[1]


class EndToEndTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="knowledge-pipeline-test-")
        self.project_root = Path(self.temporary.name) / "project"
        shutil.copytree(
            ROOT,
            self.project_root,
            ignore=shutil.ignore_patterns("artifacts", "state", ".work", "__pycache__", "*.pyc"),
        )
        self.project = Project.load(self.project_root)
        sample.load(self.project)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def build_all(self) -> None:
        for builder in (corpus.build, index.build, rag.build, graph.build, ontology.build, service.build):
            manifest = builder(self.project)
            self.assertEqual(manifest["status"], "validated")

    def test_pipeline_query_lifecycle_and_http(self) -> None:
        self.build_all()
        report = validate(self.project)
        self.assertEqual(report["status"], "passed")
        registry = [json.loads(line) for line in (self.project_root / "state/source-registry.jsonl").read_text().splitlines()]
        inactive = [record for record in registry if record["status"] == "superseded"]
        self.assertEqual(len(inactive), 1)
        self.assertFalse(inactive[0]["eligible"])
        result = rag.answer(self.project, "100만 원 이상 장비 구매는 언제 승인받아야 하나?")
        self.assertEqual(result["status"], "supported")
        self.assertIn("구매 전에 승인을", result["answer"])
        self.assertNotIn("구매 후 담당자", result["answer"])

        server = ThreadingHTTPServer(("127.0.0.1", 0), service._handler(self.project))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            health = json.loads(urllib.request.urlopen(base + "/health", timeout=3).read())
            self.assertEqual(health["status"], "ok")
            request = urllib.request.Request(
                base + "/answer",
                data=json.dumps({"query": "숙박비 증빙은 언제 제출해야 하나?"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            response = json.loads(urllib.request.urlopen(request, timeout=3).read())
            self.assertEqual(response["status"], "supported")
            self.assertIn("7일 이내", response["answer"])
        finally:
            server.shutdown()
            server.server_close()

    def test_independent_rebuild_outputs_match(self) -> None:
        self.build_all()
        relative_paths = (
            "artifacts/01-corpus/documents.jsonl",
            "artifacts/01-corpus/segments.jsonl",
            "artifacts/02-index/chunks.jsonl",
            "artifacts/02-index/logical-index.jsonl",
            "artifacts/04-graph/nodes.jsonl",
            "artifacts/04-graph/edges.jsonl",
            "artifacts/05-ontology/ontology.ttl",
            "artifacts/05-ontology/governed-graph.json",
            "artifacts/06-service/openapi.json",
        )
        first = {path: (self.project_root / path).read_bytes() for path in relative_paths}
        shutil.rmtree(self.project_root / "artifacts")
        shutil.rmtree(self.project_root / "state")
        self.build_all()
        second = {path: (self.project_root / path).read_bytes() for path in relative_paths}
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
