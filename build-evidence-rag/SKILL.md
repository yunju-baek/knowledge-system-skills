---
name: build-evidence-rag
description: 검증된 어휘·벡터 색인을 결합해 질의 분석, 후보 회수, 융합·재순위화, 근거 선택, 인용, 답변 생성, 불확실성 처리와 평가 추적을 갖춘 근거 제한형 RAG를 구축한다. 새 RAG 파이프라인, 검색 품질 개선, 프롬프트·모델 교체, 근거 밖 주장 차단, 질의 재생과 품질 회귀가 필요할 때 사용한다.
---

# 근거형 RAG 구축

## 목표

답변보다 근거 선택을 먼저 검증하고, 모든 주장과 인용을 재생 가능한 실행 기록에 연결한다. 생성 모델이 없거나 실패해도 검색 결과와 근거는 독립적으로 제공할 수 있게 만든다.

## 사전조건

1. `artifacts/02-index/manifest.json`과 색인 게이트를 확인한다.
2. 검색 채널, 융합식, reranker, 근거 수, 프롬프트, 생성 모델, seed, decoding을 설정과 lock에서 확인한다.
3. 계정·토큰은 파일에 쓰지 않고 환경 변수 이름만 설정에 선언한다.
4. 상세 계약은 [references/rag-contract.md](references/rag-contract.md)를 따른다.

참조 구현에서는 `PYTHONPATH=src python3 -m knowledge_pipeline run rag`를 실행하고 `PYTHONPATH=src python3 -m knowledge_pipeline query "질문"`으로 결과를 확인한다.

## 워크플로

1. 질의를 원문 그대로 보존하고 별도의 정규화·분류 결과를 만든다.
2. 어휘, 벡터, 메타데이터, 표 사실 검색을 독립 채널로 실행한다.
3. 채널별 전체 후보와 점수를 보존한 뒤 고정된 융합식과 reranker로 최종 근거를 고른다.
4. 문서 적격성, 최신성, 범위, 중복, 상충 여부를 근거 선택 전후에 검사한다.
5. 생성 프롬프트에는 선택 근거와 허용된 메타데이터만 넣는다. 내부 경로, 계정, 비밀값은 넣지 않는다.
6. 답변의 주장 단위를 근거 ID에 연결한다. 근거가 없거나 상충·누락이 있으면 `unknown`, `conditional`, `needs-human-check` 중 하나로 낮춘다.
7. 질문, 후보, 선택 근거, prompt hash, 모델 tuple, 답변, 인용, 지연시간, 평가를 실행 레코드에 저장한다.
8. 고정 평가 세트로 검색과 생성 품질을 분리해 검증한다.

## 필수 게이트

- retrieval recall·금지 문서 누출·최신성·범위 검사 통과
- 인용 ID가 실제 선택 근거와 정확히 대응
- 답변의 수치·조건·예외가 근거 텍스트에 존재
- 근거 없는 확정 주장과 내부 경로 노출 0건
- 동일 버전 tuple의 질의 replay 가능
- 생성기 장애 시 검색 전용 응답으로 안전하게 축소

## 출력

- `artifacts/03-rag/retrieval-profile.json`
- `artifacts/03-rag/prompt-set.json`
- `artifacts/03-rag/evaluation-cases.jsonl`
- `artifacts/03-rag/evaluation-report.json`
- `artifacts/03-rag/replay-fixtures.jsonl`
- `artifacts/03-rag/manifest.json`

관계형 질의와 의미 체계 보강은 `$build-evidence-graph`, `$govern-domain-ontology`로 이어간다.
