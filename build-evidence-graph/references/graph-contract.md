# 지식그래프 계약

## 노드 최소 필드

`node_id`, `node_type`, `label`, `normalized_label`, `status`, `valid_from`, `valid_to`, `provenance_ids`, `attributes`를 둔다. 속성은 정렬 가능한 JSON으로 저장한다.

## 엣지 최소 필드

`edge_id`, `subject_id`, `predicate_candidate`, `object_id`, `qualifiers`, `confidence`, `extraction_method`, `status`, `provenance_ids`를 둔다. `edge_id`는 주어·후보 술어·목적어·한정자·근거 집합에서 만든다.

## 계보

`edge -> provenance -> span -> segment -> document -> source`가 끊기지 않아야 한다. span에는 시작·끝 오프셋과 span SHA-256을 기록해 추출 텍스트가 바뀌면 감지한다.

## 후보와 승인 분리

그래프 추출 결과의 기본 상태는 `candidate`다. 결정론적 구조 관계라도 온톨로지 제약을 통과하기 전에는 운영 의미 추론에 사용하지 않는다. 승인된 온톨로지 투영 그래프는 별도 snapshot으로 만든다.

## 관계 품질

- 독립 근거 문서 수
- 직접 진술과 추론의 구분
- 시간·범위 한정자
- 반대·상충 근거
- entity resolution 근거
- 추출 방법별 정밀도 표본

근거가 약하면 더 강한 술어로 승격하지 않는다. 포괄적 관련성과 실제 적용·포함·우선 관계를 구분한다.
