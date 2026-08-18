# 재현 계약

## 재현에 필요한 다섯 묶음

1. 원본: 파일 바이트와 source registry
2. 구현: 코드 revision과 dirty 상태
3. 환경: 컨테이너 digest, OS·아키텍처, locale, timezone
4. 구성요소: 패키지 lock, 추출기, tokenizer, 모델 가중치 revision·해시
5. 판정: 단계 manifest, golden tests, 허용 오차, 승인·게시 이력

하나라도 빠지면 자료가 같아도 완전 재현을 주장하지 않는다.

## 단계 해시 체인

| 단계 | 입력 | 핵심 출력 |
|---|---|---|
| 01 corpus | 원본 inventory, 설정, lock | registry, documents, segments, tables |
| 02 index | 01 manifest | chunks, lexical index, vector snapshot |
| 03 RAG | 02 manifest | retrieval profile, prompts, evaluations |
| 04 graph | 01·03 manifest | nodes, edges, provenance, conflicts |
| 05 ontology | 04 manifest | ontology, shapes, approvals, governed graph |
| 06 service | 01~05 manifest | OpenAPI, service config, deployment and E2E reports |

각 manifest는 직전 단계 manifest SHA-256을 입력으로 포함한다.

## Bitwise 기준

- 정렬 직렬화가 가능한 JSONL·JSON·RDF·SQLite export의 해시 일치
- 청크·벡터·노드·엣지 ID 집합 일치
- 모델 가중치와 추론 설정 일치
- SQLite는 파일 바이트 대신 정렬 logical dump 해시를 우선 비교
- 외부 vector DB는 정렬 point export와 collection 설정 해시를 비교

timestamp, hostname, 실행 ID, 로그 순서처럼 본질적이지 않은 감사 필드는 정규화 비교에서 제외한다.

## Functional 기준

- schema와 ID 집합 일치
- golden retrieval의 recall, MRR, 금지 문서 비율 기준 통과
- 주장-근거·수치·조건·예외·미답변 기준 통과
- 그래프 제약과 ontology competency question 통과
- OpenAPI, UI 핵심 흐름, 보안·장애 축소·롤백 통과
- latency와 자원 사용이 설정된 허용 범위 안에 있음

## 외부 생성 API

외부 API 호출은 동일 입력에도 출력이 바뀔 수 있다. 요청 tuple과 실제 응답을 기록해 과거 실행을 재생하는 것과 새 호출에서 동등 품질을 재현하는 것을 분리한다. 전자는 저장 응답 재생, 후자는 functional 재현이다.

## 금지 항목

스킬, 템플릿, 공개 artifact에 실제 절대경로, 개인·조직 계정, 저장소 ID, 운영 URL, 토큰, 비밀번호, 실제 자료명이나 문서 내용을 넣지 않는다. 모든 환경 차이는 상대경로, 역할명, 환경 변수 이름, 배포 시 주입값으로 표현한다.
