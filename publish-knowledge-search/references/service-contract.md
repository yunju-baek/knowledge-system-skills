# 검색 웹서비스 계약

## 버전 경계

각 서비스 버전은 독립 backend와 고정 경로를 가진다. 버전 없는 대표 경로는 설정에 명시된 승인 버전으로만 전환한다. 최신 번호라는 이유로 자동 승격하지 않는다.

## 배포 상태

`candidate -> validated -> approved -> published -> deprecated|rolled_back`을 사용한다. 빌드와 검증은 승인·게시를 수행하지 않는다. 상태 변경마다 actor 역할, 이유, 이전·새 manifest 해시를 감사 로그에 남긴다.

## 공개 API 최소 집합

- `GET /health`: 상태와 비민감 version tuple
- `GET /version`: 서비스·artifact 버전
- `GET /search`: 검색 결과와 근거
- `POST /answer`: RAG 답변, 주장-근거 연결, 상태

경로 이름은 프로젝트에서 바꿀 수 있지만 OpenAPI와 회귀 테스트를 함께 고정한다.

## 비밀과 개인정보

자격증명은 환경 변수 또는 런타임 secret store에서만 읽는다. 저장소의 `.env.example`에는 변수 이름만 둔다. 요청 본문·질문·피드백은 보존 기간과 접근 정책을 선언하고 공개 캐시로 자동 승격하지 않는다.

## 장애 축소

- 생성기 장애: 검색·근거 전용 응답
- 벡터 장애: 어휘·메타데이터 검색
- 그래프 장애: 일반 RAG
- 온톨로지 장애: 확장 없는 검색
- 최신성 검증 실패: 확정 답변 차단

축소 응답은 정상 답변처럼 표시하지 말고 상태와 누락 기능을 명시한다.

## 회귀

API schema, UI 핵심 흐름, 동시성, timeout, cache key, 보안 header, rate limit, 공개 필드, 금지 문서, 인용, rollback을 자동화한다. 로컬 성공만으로 공개 성공을 주장하지 않는다.
