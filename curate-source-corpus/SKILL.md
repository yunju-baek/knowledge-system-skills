---
name: curate-source-corpus
description: 공급된 PDF, HWP, HWPX, DOCX, HTML, 이미지와 기타 원본을 변경하지 않고 수집·검증·추출·정규화하며, 문서 계열과 최신성·중복·제외 상태를 관리하는 재현 가능한 코퍼스를 구축한다. 새 문서 지식시스템의 원본 계층을 만들거나 기존 코퍼스의 증분 갱신, 최신본 교체, 추출 품질 감사, 원본 계보 복구가 필요할 때 사용한다.
---

# 자료 코퍼스 구축

## 목표

원본 바이트, 출처 계보, 추출 결과, 문서 생애주기를 분리하고 후속 단계가 읽을 수 있는 검증 코퍼스를 만든다. 원본은 어떤 구현 버전에도 귀속시키지 않는다.

## 입력 계약 확인

1. 프로젝트 루트의 `knowledge-project.toml`과 `config/components.lock.json`을 읽는다.
2. 원본 입력 디렉터리와 기존 `state/source-registry.jsonl`을 확인한다.
3. 레지스트리가 없으면 새로 만들되 원본 파일은 이동하거나 이름을 바꾸지 않는다.
4. 자세한 필드와 상태 전이는 [references/corpus-contract.md](references/corpus-contract.md)를 따른다.

참조 구현에서는 프로젝트 루트에서 `PYTHONPATH=src python3 -m knowledge_pipeline run corpus`를 실행한다.

## 워크플로

1. 원본을 읽기 전용으로 인벤토리화한다. 상대경로, 바이트 크기, MIME, SHA-256을 기록한다.
2. 출처 URL·첨부 URL·문서 계열·발행일·시행일·버전 순위를 가능한 범위에서 기록한다. 확인되지 않은 값은 추정하지 않는다.
3. PDF는 우선 `opendataloader-pdf -f markdown,json`으로, HWP/HWPX는 우선 `unhwp convert ... --formats md,txt,json`으로 별도 작업 디렉터리에 추출한다. 실패·저품질이면 대체 도구와 사유를 manifest에 남긴다.
4. 스캔·도식·복잡한 표는 페이지 렌더링과 OCR 또는 구조 리뷰를 병행한다. 불명확한 셀과 작은 글자는 `needs-human-check`로 남긴다.
5. 문서·절·문단·표·행에 안정 ID를 부여한다. ID는 로컬 절대경로나 계정명이 아니라 원본 해시와 문서 내부 위치에서 만든다.
6. 동일 계열의 최신본을 판정한다. 최신성이나 계열 대응이 불명확하면 검색 가능 상태로 올리지 않는다.
7. 동일 바이트와 실질 중복을 구분한다. 확정 중복과 과거본은 보존하되 모든 파생 경로에서 제외하도록 상태를 기록한다.
8. 정규화 문서, 구조화 표, 추출 로그, 레지스트리, 단계 manifest를 원자적으로 게시한다.

## 필수 게이트

- 원본 SHA-256 재계산 일치
- 레지스트리의 모든 파일이 존재하고 모든 원본 파일이 레지스트리에 존재
- `verified` 문서의 추출 산출물과 추출기 버전 기록 존재
- `superseded`, `duplicate`, `excluded`, `needs-human-check` 문서의 `eligible=false`
- 내부 절대경로·계정·비밀값이 공개 메타데이터에 없음
- 이전 코퍼스와의 추가·변경·비활성 차이 보고서 생성

게이트가 하나라도 실패하면 기존 승인 코퍼스를 유지하고 후보만 보존한다. 후속 `$build-search-index`를 실행하지 않는다.

## 출력

- `state/source-registry.jsonl`
- `artifacts/01-corpus/documents.jsonl`
- `artifacts/01-corpus/segments.jsonl`
- `artifacts/01-corpus/tables.jsonl`
- `artifacts/01-corpus/extracts/`
- `artifacts/01-corpus/manifest.json`
- `artifacts/01-corpus/change-report.json`

완료 보고에서 확정, `needs-human-check`, 제외, 추출 실패를 분리한다.
