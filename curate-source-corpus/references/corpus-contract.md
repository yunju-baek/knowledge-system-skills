# 코퍼스 계약

## 상태 전이

`discovered -> collected -> verified -> active` 순서로 승격한다. 어느 단계에서든 근거 부족은 `needs-human-check`, 과거본은 `superseded`, 내용 중복은 `duplicate`, 정책 제외는 `excluded`로 전환한다. `active`만 `eligible=true`가 될 수 있다.

## 원본 레지스트리 최소 필드

| 필드 | 의미 |
|---|---|
| `source_id` | 원본 바이트 SHA-256 기반 안정 ID |
| `series_id` | 동일 문서 계열의 안정 ID |
| `relative_path` | 입력 루트 기준 상대경로 |
| `sha256`, `size`, `mime` | 원본 무결성 |
| `publisher`, `source_url`, `attachment_url` | 공개 출처 계보, 확인된 경우만 기록 |
| `published_at`, `effective_at`, `version_rank` | 최신성 판정 입력 |
| `status`, `eligible`, `is_latest` | 생애주기와 후속 사용 가능 여부 |
| `supersedes`, `duplicate_of` | 과거본·중복 연결 |
| `extraction` | 추출기, 버전, 설정, 산출물 해시, 경고 |
| `review` | 판정자 역할, 판정 근거, 검토 상태 |

계정 식별자, 로컬 절대경로, 접근 토큰, 비공개 저장소 ID를 기록하지 않는다. 외부 보관 ID가 꼭 필요하면 비공개 운영 레지스트리에만 분리하고 공개·이식 가능한 레지스트리에는 넣지 않는다.

## 안정 ID

- `source_id`: 원본 SHA-256으로 만든 URN
- `document_id`: `source_id`와 논리 문서 번호의 해시
- `segment_id`: `document_id`, 구조 유형, 문서 내부 순번의 해시
- `table_cell_id`: `segment_id`, 행·열 좌표, 병합 셀 앵커의 해시

파일명과 절대경로만으로 ID를 만들지 않는다.

## 추출 품질

다음을 수치와 표본 리뷰로 확인한다.

- 페이지 또는 섹션 수 대응
- 제목 계층 보존
- 문단 순서 보존
- 표 수, 행·열 수, 병합 셀 보존
- 이미지·각주·부록의 연결
- 깨진 문자와 빈 추출 비율

문서 유형별 최소 품질 기준은 `knowledge-project.toml`에 선언한다. 기준 미달 산출물은 보존할 수 있지만 `eligible=false`로 둔다.

## 단계 manifest

manifest에는 입력 레지스트리 해시, 설정 해시, 구성요소 lock 해시, 실행 코드 버전, 입력·출력 파일 해시 목록, 경고, 게이트 결과를 기록한다. 실행 시각과 호스트명은 감사 필드일 뿐 재현성 비교에서 제외한다.
