from __future__ import annotations

from typing import Any

from .config import Project
from .index import search
from .util import read_jsonl, require_validated, sentences, stage_manifest, tokens, write_json, write_jsonl


def answer(project: Project, query: str, limit: int | None = None) -> dict[str, Any]:
    results = search(project, query, limit)
    query_tokens = set(tokens(query))
    candidates = []
    for citation, result in enumerate(results, start=1):
        for sentence in sentences(result["text"]):
            overlap = len(query_tokens.intersection(tokens(sentence)))
            if overlap:
                candidates.append((overlap, result["score"], citation, sentence, result))
    candidates.sort(key=lambda item: (-item[0], -item[1], item[2], item[3]))
    max_sentences = int(project.config["rag"]["max_answer_sentences"])
    selected = candidates[:max_sentences]
    if not selected:
        return {
            "status": "unknown",
            "answer": "선택된 근거에서 질문을 직접 뒷받침하는 문장을 찾지 못했습니다.",
            "claims": [],
            "sources": [
                {"citation": index, "document_id": result["document_id"], "segment_id": result["segment_id"], "title": result["title"]}
                for index, result in enumerate(results, start=1)
            ],
        }
    claims = []
    answer_lines = []
    seen = set()
    for _, _, citation, sentence, result in selected:
        key = (sentence, result["segment_id"])
        if key in seen:
            continue
        seen.add(key)
        answer_lines.append(f"{sentence} [{citation}]")
        claims.append(
            {
                "text": sentence,
                "citation": citation,
                "document_id": result["document_id"],
                "segment_id": result["segment_id"],
                "support": "direct-extractive",
            }
        )
    return {
        "status": "supported",
        "answer": " ".join(answer_lines),
        "claims": claims,
        "sources": [
            {
                "citation": index,
                "document_id": result["document_id"],
                "segment_id": result["segment_id"],
                "title": result["title"],
                "score": result["score"],
            }
            for index, result in enumerate(results, start=1)
        ],
    }


def _evaluate(project: Project) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cases = read_jsonl(project.path("golden_queries"))
    results = []
    passes = 0
    forbidden_hits = 0
    for case in cases:
        retrieved = search(project, case["query"])
        titles = {item["title"] for item in retrieved}
        document_ids = {item["document_id"] for item in retrieved}
        allowed_titles = set(case.get("allowed_titles", []))
        allowed_ids = set(case.get("allowed_document_ids", []))
        forbidden_titles = set(case.get("forbidden_titles", []))
        forbidden_ids = set(case.get("forbidden_document_ids", []))
        allowed_hit = bool(titles.intersection(allowed_titles) or document_ids.intersection(allowed_ids))
        forbidden_hit = bool(titles.intersection(forbidden_titles) or document_ids.intersection(forbidden_ids))
        case_pass = allowed_hit and not forbidden_hit
        passes += int(case_pass)
        forbidden_hits += int(forbidden_hit)
        results.append(
            {
                "id": case["id"],
                "pass": case_pass,
                "allowed_hit": allowed_hit,
                "forbidden_hit": forbidden_hit,
                "retrieved_titles": sorted(titles),
            }
        )
    count = len(cases)
    return results, {
        "cases": count,
        "passed": passes,
        "recall": passes / count if count else None,
        "forbidden_hit_rate": forbidden_hits / count if count else 0.0,
    }


def build(project: Project) -> dict[str, Any]:
    require_validated(project, "02-index")
    stage_root = project.artifact("03-rag")
    stage_root.mkdir(parents=True, exist_ok=True)
    profile_path = stage_root / "retrieval-profile.json"
    prompt_path = stage_root / "prompt-set.json"
    cases_path = stage_root / "evaluation-cases.jsonl"
    report_path = stage_root / "evaluation-report.json"
    replay_path = stage_root / "replay-fixtures.jsonl"
    write_json(
        profile_path,
        {
            "version": "hybrid-rrf-v1",
            "channels": ["sqlite-fts5", "signed-feature-hash"],
            "top_k": int(project.config["rag"]["top_k"]),
            "lexical_weight": float(project.config["rag"]["lexical_weight"]),
            "vector_weight": float(project.config["rag"]["vector_weight"]),
        },
    )
    write_json(
        prompt_path,
        {
            "version": "extractive-v1",
            "generator_mode": project.config["rag"]["generator_mode"],
            "rule": "answer only with selected evidence and attach a citation to every sentence",
        },
    )
    evaluations, summary = _evaluate(project)
    write_jsonl(cases_path, evaluations)
    write_json(report_path, summary)
    write_jsonl(replay_path, [])
    minimum_recall = float(project.config["quality"]["minimum_retrieval_recall"])
    maximum_forbidden = float(project.config["quality"]["maximum_forbidden_hit_rate"])
    gates = {
        "retrieval_profile_written": profile_path.is_file(),
        "extractive_generator_is_evidence_bound": project.config["rag"]["generator_mode"] == "extractive",
        "golden_recall": summary["recall"] is None or summary["recall"] >= minimum_recall,
        "forbidden_hit_rate": summary["forbidden_hit_rate"] <= maximum_forbidden,
    }
    inputs = [project.artifact("02-index", "manifest.json"), project.artifact("02-index", "index.sqlite3")]
    if project.path("golden_queries").is_file():
        inputs.append(project.path("golden_queries"))
    outputs = [profile_path, prompt_path, cases_path, report_path, replay_path]
    manifest = stage_manifest(project, "03-rag", inputs, outputs, gates)
    write_json(stage_root / "manifest.json", manifest)
    return manifest
