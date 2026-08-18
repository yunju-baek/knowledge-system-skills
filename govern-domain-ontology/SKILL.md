---
name: govern-domain-ontology
description: 후보 지식그래프를 바탕으로 클래스·속성·관계·동의어·제약·추론 규칙을 형식화하고 후보·검토·승인·폐기 상태를 분리해 도메인 온톨로지를 관리한다. 검색 확장, 범위 판정, 의미 추론, 관계 승인, SHACL 검증, 온톨로지 버전 승격·롤백이 필요할 때 사용한다.
---

# 도메인 온톨로지 관리

## 목표

자유로운 그래프 후보를 검토 가능한 의미 계약으로 바꾸고 승인 snapshot만 운영 검색과 추론에 제공한다. 자동 생성과 운영 승인을 같은 단계에서 수행하지 않는다.

## 사전조건

1. `artifacts/04-graph/manifest.json`과 provenance 게이트를 확인한다.
2. 기존 ontology snapshot, 변경 정책, 승인 역할, 고위험 관계 목록을 설정에서 확인한다.
3. 상세 상태·버전·검증 계약은 [references/ontology-contract.md](references/ontology-contract.md)를 따른다.

참조 구현에서는 `PYTHONPATH=src python3 -m knowledge_pipeline run ontology`를 실행한다.

## 워크플로

1. competency question을 작성하고 온톨로지가 답해야 할 범위를 고정한다.
2. 그래프의 실제 표기와 관계 분포에서 클래스·속성·동의어·후보 관계를 도출한다.
3. 상위 개념, domain/range, cardinality, disjointness, 시간·범위 한정자를 정의한다.
4. 구조 검증은 SHACL 또는 동등한 기계검증 제약으로 표현한다.
5. 관계와 동의어를 `candidate -> pending -> approved` 흐름으로 검토한다. 거절·대체·폐기는 삭제하지 않고 감사 이력을 남긴다.
6. 우선·예외·대체·적용 범위처럼 결과를 바꾸는 고위험 관계는 독립 근거와 명시적 승인을 요구한다.
7. 승인 ontology로 후보 그래프를 다시 투영하고 추론 결과와 사용된 공리를 trace한다.
8. competency question, SHACL, 비일관성, 회귀, 검색 확장 오염을 검증한 뒤 immutable snapshot을 게시한다.

## 필수 게이트

- ontology parse와 SHACL 제약 통과
- 승인되지 않은 개념·관계가 운영 투영 그래프와 질의 확장에 없음
- 고위험 관계의 직접 근거와 승인 감사 레코드 존재
- 순환, disjointness 위반, domain/range 오류, 고아 개념 0건 또는 명시적 예외
- 이전 competency question 회귀 없음
- 검색 확장이 금지 문서·비활성 문서를 되살리지 않음

## 출력

- `artifacts/05-ontology/ontology.ttl`
- `artifacts/05-ontology/shapes.ttl`
- `artifacts/05-ontology/terms.jsonl`
- `artifacts/05-ontology/reviews.jsonl`
- `artifacts/05-ontology/governed-graph.*`
- `artifacts/05-ontology/validation-report.json`
- `artifacts/05-ontology/manifest.json`

운영 서비스 연결은 `$publish-knowledge-search`에서 수행한다.
