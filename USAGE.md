# 사용법

## 1. 스킬 묶음 설치

배포 archive를 받은 경우 무결성을 확인한 뒤 압축을 푼다.

```bash
shasum -a 256 -c knowledge-system-skills-1.0.0.tar.gz.sha256
tar -xzf knowledge-system-skills-1.0.0.tar.gz
cd knowledge-system-skills-1.0.0
```

스킬 묶음을 검증하고 기본 Codex 스킬 위치에 설치한다.

```bash
python3 scripts/validate_suite.py --smoke
python3 scripts/install_suite.py
```

다른 스킬 위치를 사용할 때만 대상을 명시한다.

```bash
python3 scripts/install_suite.py --target /path/to/codex/skills
```

기존 설치와 내용이 다르면 기본 설치는 중단한다. 검토 후 갱신할 때만 다음을 실행한다.

```bash
python3 scripts/install_suite.py --target /path/to/codex/skills --upgrade
```

갱신 전 스킬은 대상의 `.knowledge-system-skills-backups/` 아래에 보존된다. 같은 패키지를 다시 설치했을 때 `changed`가 빈 목록이면 설치본과 배포본이 일치한다.

설치 후 새 Codex 세션에서 `$reproduce-knowledge-system`을 시작점으로 사용한다.

## 2. 프로젝트 초기화

```bash
python3 reproduce-knowledge-system/scripts/bootstrap_project.py --target /path/to/project
cd /path/to/project
export PYTHONPATH="$PWD/src"
```

동기화 폴더에서 사용하는 경우 가상환경은 프로젝트 안에 만들지 말고 머신 로컬 경로에 둔다. 참조 구현 자체는 외부 Python 패키지를 요구하지 않는다.

## 3. 가상 샘플 실행

```bash
python3 -m knowledge_pipeline load-sample --run
python3 -m knowledge_pipeline validate
python3 -m knowledge_pipeline query "100만 원 이상 장비 구매는 언제 승인받아야 하나?"
```

샘플은 다음을 함께 시험한다.

- 개정 전 문서의 `superseded`, `eligible=false` 처리
- 개정본과 별도 지침의 검색
- FTS5와 고정 해시 벡터 융합
- 인용이 붙은 추출형 답변
- 문서·segment·term·관계 provenance
- 승인된 구조 관계만 포함하는 governed graph
- golden query에서 과거본 검색 누출 차단

## 4. 실제 자료 준비

원본은 수정하지 않고 `data/sources/`에 둔다. 텍스트·Markdown·HTML·JSON·CSV·XML·DOCX는 내장 추출기로 처리한다. PDF와 HWP/HWPX는 각각 `opendataloader-pdf`, `unhwp` 설치를 확인한다.

최신성·과거본·중복·제외가 중요한 코퍼스는 `contracts/source-metadata.schema.json`에 맞춰 `data/source-metadata.jsonl`을 작성한다. 메타데이터가 없을 때의 정책은 `knowledge-project.toml`의 다음 값으로 통제한다.

```toml
[corpus]
trust_supplied_corpus = true
require_currentness_metadata = false
```

공식 최신성 검증이 필요한 서비스에서는 `trust_supplied_corpus = false`, `require_currentness_metadata = true`로 바꾸고 검증 메타데이터를 제공한다.

## 5. 전체 또는 단계별 실행

```bash
python3 -m knowledge_pipeline run all
python3 -m knowledge_pipeline validate
```

단계별 명령은 다음과 같다.

```bash
python3 -m knowledge_pipeline run corpus
python3 -m knowledge_pipeline run index
python3 -m knowledge_pipeline run rag
python3 -m knowledge_pipeline run graph
python3 -m knowledge_pipeline run ontology
python3 -m knowledge_pipeline run service
```

각 단계는 `artifacts/01-corpus`부터 `artifacts/06-service`까지 독립 manifest를 만든다. 직전 manifest가 검증되지 않으면 다음 단계는 중단된다.

## 6. 검색과 웹서비스

전체 빌드·검증을 먼저 통과시킨다.

```bash
python3 -m knowledge_pipeline run all
python3 -m knowledge_pipeline validate
python3 -m knowledge_pipeline query "질문"
python3 -m knowledge_pipeline serve --host 127.0.0.1 --port 8080
```

브라우저에서 `http://127.0.0.1:8080/`을 연다. 제공 API는 `/health`, `/version`, `/search`, `/answer`다. 결과에는 문서·segment ID와 제목만 반환하며 내부 파일 경로는 반환하지 않는다.

```bash
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/version
curl -fsS "http://127.0.0.1:8080/search?q=질문"
curl -fsS -X POST http://127.0.0.1:8080/answer \
  -H 'Content-Type: application/json' \
  -d '{"query":"질문"}'
```

컨테이너를 백그라운드로 실행하고 상태와 로그를 확인한다.

```bash
docker compose up --build -d
docker compose ps
curl -fsS http://127.0.0.1:8080/health
docker compose logs --tail=100
```

Compose의 기본 바인딩은 `127.0.0.1:8080`이다. 별도 후보를 병행 검증하려면 포트와 Compose 프로젝트명을 분리한다.

```bash
KNOWLEDGE_PORT=8081 docker compose -p knowledge-candidate up --build -d
curl -fsS http://127.0.0.1:8081/health
```

인터넷 공개 시 reverse proxy에서 HTTPS를 종료하고 로컬 서비스로 전달한다. `/knowledge/` 경로에 붙이는 Caddy 조각은 다음과 같다.

```caddyfile
handle_path /knowledge/* {
    reverse_proxy 127.0.0.1:8080
}
```

`handle_path`가 외부 접두사를 제거하므로 현재 서비스의 `/`, `/health`, `/search`, `/answer` 경로를 그대로 사용할 수 있다. 공개 전에는 TLS, 인증, rate limit, 요청·피드백 보존 정책과 공개 경로 회귀를 배포 계층에서 추가한다.

## 7. 안전한 게시와 롤백

실행 중인 프로젝트 루트에서 새 색인을 직접 덮어쓰지 않는다. 동일 자료·설정으로 별도 후보 프로젝트를 만들고 다른 포트에서 실행한다.

1. 후보에서 `run all`과 `validate`를 통과시킨다.
2. `/health`, 대표 `/search`, `/answer`, 브라우저 화면을 확인한다.
3. reverse proxy의 upstream을 기존 포트에서 후보 포트로 변경한다.
4. 기존 컨테이너와 artifact는 롤백 확인이 끝날 때까지 보존한다.
5. 문제가 생기면 upstream을 이전 포트로 되돌린다.

참조 구현은 공개 대표 전환과 인증서·계정 생성을 자동화하지 않는다. 컨테이너만 중지할 때는 `docker compose down`을 사용한다. named volume까지 삭제하는 `docker compose down -v`는 백업 readback과 복원 시험 전에는 사용하지 않는다.

## 8. 재현 검증

동일 원본·설정·lock·코드를 빈 디렉터리 두 곳에 초기화하고 각각 전체 빌드를 실행한다. 단계 manifest는 다음으로 비교한다.

```bash
python3 reproduce-knowledge-system/scripts/verify_rebuild.py \
  --left /path/to/build-a/artifacts/06-service/manifest.json \
  --right /path/to/build-b/artifacts/06-service/manifest.json
```

SQLite는 물리 파일뿐 아니라 `artifacts/02-index/logical-index.jsonl`을 함께 비교한다. 외부 모델과 컨테이너를 사용하는 bitwise 모드에서는 image digest와 모델 파일 SHA-256이 반드시 필요하다.

## 9. Codex 호출 예시

```text
$reproduce-knowledge-system 이 자료 폴더로 새 지식검색 프로젝트를 만들고 샘플이 아닌 실제 자료로 전체 검증해줘.
$curate-source-corpus 최신성 메타데이터를 확인하고 과거본이 후속 색인에 들어가지 않게 코퍼스를 구축해줘.
$build-search-index 검증 코퍼스로 전체 재빌드와 증분 빌드의 ID 집합을 비교해줘.
$build-evidence-rag golden query를 추가하고 과거본 누출과 근거 없는 답변을 검사해줘.
$build-evidence-graph 모든 관계가 원본 segment로 돌아가는지 감사해줘.
$govern-domain-ontology 고위험 관계는 후보로 남기고 구조 관계만 승인 snapshot에 넣어줘.
$publish-knowledge-search 후보 컨테이너를 실행하고 API·브라우저·롤백 게이트를 검증해줘.
```
