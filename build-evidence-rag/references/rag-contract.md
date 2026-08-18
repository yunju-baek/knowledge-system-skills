# RAG 계약

## 실행 레코드

각 질의 실행에 다음을 기록한다.

- `query_id`, 원문 질의, 정규화 질의, 분류와 범위
- corpus, index, retrieval, prompt, model 버전 tuple
- 채널별 전체 후보와 원점수
- 융합·rerank 후 순위와 최종 선택 여부
- 근거 조각, source·document·segment·chunk ID
- 답변의 주장-근거 연결
- 상태, 경고, 평가, 지연시간

## 답변 상태

- `supported`: 선택 근거가 주장을 직접 지지
- `conditional`: 조건 또는 예외가 있어 단정할 수 없음
- `unknown`: 근거가 없거나 범위를 결정할 수 없음
- `conflicted`: 적격 근거끼리 상충
- `needs-human-check`: 원본 해석이나 최신성에 사람 검토 필요

## 평가 분리

검색 평가는 recall, MRR, nDCG, forbidden-hit rate, latest-source accuracy로 측정한다. 생성 평가는 citation precision, claim support, 숫자·조건·예외 정확도, 미답변 적정성으로 측정한다. 생성 점수 상승으로 검색 실패를 숨기지 않는다.

## 재생 조건

corpus manifest, index manifest, retrieval 설정, prompt hash, model revision, decoding 설정이 모두 같을 때만 exact replay를 주장한다. 외부 생성 API의 비결정성은 별도로 표시하고, 저장된 응답 재현과 새 호출 재현을 구분한다.

## 안전 경계

질문이나 생성 답변을 원본 사실로 승격하지 않는다. 사용자 피드백과 자동평가는 개선 후보만 만들며, 승인 전 색인·그래프·온톨로지를 변경하지 않는다.
