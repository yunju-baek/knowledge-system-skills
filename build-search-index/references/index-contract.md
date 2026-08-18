# 색인 계약

## 청크 레코드

각 청크에 `chunk_id`, `document_id`, `segment_ids`, `ordinal`, `text`, `title_path`, `page_or_section`, `token_count`, `content_sha256`, `eligible`, `is_latest`를 둔다. `chunk_id`는 문서 ID, 경계 설정 버전, 문서 내부 순번, 내용 해시에서 결정론적으로 만든다.

## 모델 고정

임베딩과 reranker마다 다음을 고정한다.

- 모델 식별자와 immutable revision
- 가중치 파일별 SHA-256
- tokenizer revision
- pooling, normalize, truncate 설정
- 출력 차원과 dtype
- 런타임·라이브러리 버전
- CPU/GPU 장치 정책과 허용 오차

원격 API만 제공되는 모델은 bit-for-bit 재현 대상으로 간주하지 않는다. 기능 재현 모드에서만 사용하고 응답 버전과 입력·출력을 별도 기록한다.

## 인덱스 분리

- lexical: 원문·제목·메타데이터·표 사실의 필드와 분석기 버전을 기록한다.
- vector: 컬렉션 또는 파일 스냅샷은 실행 ID로 격리한다.
- active pointer: 검증 후 원자적으로 변경한다.

## 증분 갱신

추가·변경·비활성 문서 집합을 이전 manifest와 비교한다. 변경 문서의 기존 청크·벡터를 안정 ID로 제거한 뒤 새 레코드를 넣는다. 증분 결과와 전체 재빌드 결과의 ID 집합·내용 해시·검색 평가가 같아야 한다.

## 평가

golden query에는 질문, 허용 문서 ID, 금지 문서 ID, 기대 근거 위치, 최소 recall을 둔다. 특정 프로젝트의 질문·답은 스킬에 넣지 말고 프로젝트의 비공개 테스트 데이터로 제공한다.
