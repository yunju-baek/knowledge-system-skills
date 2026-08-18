# 온톨로지 계약

## 상태

- `candidate`: 자동 또는 수동 제안
- `pending`: 근거와 영향 분석을 갖춘 검토 대상
- `approved`: 고정 snapshot에 포함 가능
- `rejected`: 근거 부족 또는 의미 오류
- `deprecated`: 과거 승인 항목을 새 버전에서 제외

실행 중인 온톨로지는 immutable approved snapshot만 읽는다.

## 버전

semantic version, parent version, ontology 파일 해시, shapes 해시, 승인 레코드 해시, source graph manifest 해시를 하나의 tuple로 기록한다. 변경마다 추가·수정·폐기 term과 예상 검색·추론 영향을 남긴다.

## 고위험 관계

우선, 예외, 대체, 권한 위임, 직접 적용, 금지·허용처럼 결과를 바꾸는 관계를 고위험으로 분류한다. 다음이 없으면 승인하지 않는다.

- 직접 근거 span
- 적용 범위와 시간 한정
- 반대 근거 검토
- 검토자 역할과 승인 이유
- 관련 competency question 회귀

## 추론 trace

추론 fact마다 사용한 원본 edge, ontology axiom, rule ID, ontology version을 기록한다. 추론 결과를 원본 직접 진술처럼 표시하지 않는다.

## 검색 확장

동의어·상하위어·관련어 확장은 채널별로 점수와 사유를 기록한다. 광범위 용어는 자동 확장하지 않는다. 확장 전후 품질을 비교하고 precision 하락이 기준을 넘으면 후보를 거절한다.
