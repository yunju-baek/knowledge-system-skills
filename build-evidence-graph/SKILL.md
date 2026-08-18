---
name: build-evidence-graph
description: 검증 코퍼스와 RAG 근거에서 엔티티·개념·사실·문서·절·표 노드와 근거가 추적되는 관계를 추출해 후보 지식그래프를 구축한다. 관계형 질문, 문서 간 연결, 규범·절차 흐름, 상충·계승 분석을 지원하거나 그래프의 provenance·중복·모순·재구축 가능성을 검증할 때 사용한다.
---

# 근거 지식그래프 구축

## 목표

문서 근거로 되돌아갈 수 있는 후보 그래프를 만든다. 이 단계의 관계 유형은 관찰된 의미를 보존하는 후보이며, 온톨로지 승인이나 정책 효력을 대신하지 않는다.

## 사전조건

1. 코퍼스와 RAG manifest를 확인하고 `eligible=true`인 근거만 선택한다.
2. 추출 규칙·모델, 정규화, entity resolution, confidence 기준을 lock에 고정한다.
3. 상세 스키마와 품질 기준은 [references/graph-contract.md](references/graph-contract.md)를 따른다.

참조 구현에서는 `PYTHONPATH=src python3 -m knowledge_pipeline run graph`를 실행한다.

## 워크플로

1. source, document, segment, table, entity, concept, fact, event 노드 계층을 만든다.
2. 정규식·구조 규칙·통계 모델·LLM 추출을 구분해 실행하고 각 방법과 버전을 기록한다.
3. 모든 사실·관계에 직접 근거 segment ID, 원문 span, 추출 방법, confidence를 붙인다.
4. 원문 표기와 정규화 표기를 모두 보존한다. 동명이인·약어·포괄어를 근거 없이 병합하지 않는다.
5. 문서 1건의 진술과 독립 문서 다수의 지지를 구분한다. 질문·답변·사용자 피드백은 근거로 사용하지 않는다.
6. 상충 관계와 시간 범위를 삭제하지 말고 명시적 후보 관계로 남긴다.
7. 그래프를 결정론적 정렬로 직렬화하고 노드·엣지·provenance 해시를 만든다.
8. 고아 노드, dangling edge, 중복 ID, 근거 없는 edge, 비활성 문서 누출, 제약 위반을 검사한다.

## 필수 게이트

- 모든 fact·edge에 적격 source까지 이어지는 provenance 경로 존재
- 그래프 노드가 참조한 문서·segment가 코퍼스에 존재
- `eligible=false` 근거에서 파생된 운영 edge 0건
- 동일 입력·설정의 정렬 직렬화 해시 일치
- 표본 정밀도와 핵심 관계 recall이 프로젝트 기준 이상
- 모호한 병합과 고위험 관계는 후보 상태로 격리

## 출력

- `artifacts/04-graph/nodes.jsonl`
- `artifacts/04-graph/edges.jsonl`
- `artifacts/04-graph/provenance.jsonl`
- `artifacts/04-graph/conflicts.jsonl`
- `artifacts/04-graph/graph-snapshot.*`
- `artifacts/04-graph/manifest.json`

관계 유형의 정의·제약·승인은 `$govern-domain-ontology`에서 수행한다.
