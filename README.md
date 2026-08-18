# Knowledge System Skills

자료 수집부터 색인, RAG, 지식그래프, 온톨로지, 검색 웹서비스까지 재현하는 7개 Codex 스킬과 실행 가능한 오프라인 참조 구현이다. 실제 서비스의 자료명, 계정, 운영 URL, 사용자 절대경로, 자격증명을 포함하지 않는다.

## 구성

| 순서 | 스킬 | 실행 단계 |
|---:|---|---|
| 1 | `curate-source-corpus` | 원본 검증·추출·생애주기 |
| 2 | `build-search-index` | SQLite FTS5·결정론 벡터 색인 |
| 3 | `build-evidence-rag` | 하이브리드 검색·추출형 근거 답변 |
| 4 | `build-evidence-graph` | provenance 지식그래프 |
| 5 | `govern-domain-ontology` | 승인형 구조 온톨로지 |
| 6 | `publish-knowledge-search` | 검색 API·웹 UI·배포 manifest |
| 전체 | `reproduce-knowledge-system` | 초기화·전체 실행·재현 검증 |

기본 참조 구현은 Python 3.11 이상과 표준 라이브러리만으로 텍스트 자료 전체 경로를 실행한다. PDF에는 `opendataloader-pdf`, HWP/HWPX에는 `unhwp`를 선택적으로 사용한다.

## 배포 패키지 검증과 생성

```bash
python3 scripts/validate_suite.py --smoke
python3 scripts/build_distribution.py
```

`dist/knowledge-system-skills-1.0.0.tar.gz`와 SHA-256 파일이 생성된다. 패키지는 파일 순서, 소유자, 시각을 고정한 결정론 archive다.

## Codex 스킬 설치

배포 archive를 받은 경우 먼저 SHA-256을 확인하고 압축을 푼다.

```bash
shasum -a 256 -c knowledge-system-skills-1.0.0.tar.gz.sha256
tar -xzf knowledge-system-skills-1.0.0.tar.gz
cd knowledge-system-skills-1.0.0
python3 scripts/validate_suite.py --smoke
```

기본 Codex 스킬 위치에 설치하려면 다음을 실행한다.

```bash
python3 scripts/install_suite.py
```

설치 대상을 직접 통제하려면 명시적으로 지정한다.

```bash
python3 scripts/install_suite.py --target /path/to/codex/skills
```

기존 스킬과 내용이 다르면 설치를 중단한다. 검토 후 갱신할 때만 `--upgrade`를 사용한다. 갱신 전 버전은 대상 아래의 숨김 백업 디렉터리에 보존한다.

```bash
python3 scripts/install_suite.py --target /path/to/codex/skills --upgrade
```

같은 패키지를 다시 설치했을 때 `changed`가 빈 목록이면 설치본과 패키지가 일치한다. 설치 후 새 Codex 세션을 열고 `$reproduce-knowledge-system`을 호출한다.

## 새 지식시스템 실행

설치 후 `$reproduce-knowledge-system`을 호출하거나 다음처럼 참조 구현을 직접 초기화한다.

```bash
python3 reproduce-knowledge-system/scripts/bootstrap_project.py --target /path/to/new/project
cd /path/to/new/project
export PYTHONPATH="$PWD/src"
python3 -m knowledge_pipeline load-sample --run
python3 -m knowledge_pipeline validate
python3 -m knowledge_pipeline serve
```

샘플은 실제 기관·사업과 무관한 가상 문서다. 실제 자료 사용법, 생애주기 메타데이터, 단계별 실행, Docker 배포는 [USAGE.md](USAGE.md)를 따른다.

## 웹으로 실행

전체 빌드와 검증을 통과한 프로젝트에서 로컬 웹서비스를 실행한다.

```bash
export PYTHONPATH="$PWD/src"
python3 -m knowledge_pipeline run all
python3 -m knowledge_pipeline validate
python3 -m knowledge_pipeline serve --host 127.0.0.1 --port 8080
```

브라우저에서 `http://127.0.0.1:8080/`을 열고 다음으로 API를 확인한다.

```bash
curl -fsS http://127.0.0.1:8080/health
curl -fsS "http://127.0.0.1:8080/search?q=질문"
curl -fsS -X POST http://127.0.0.1:8080/answer \
  -H 'Content-Type: application/json' \
  -d '{"query":"질문"}'
```

Docker로 백그라운드 실행할 때는 다음을 사용한다.

```bash
docker compose up --build -d
docker compose ps
curl -fsS http://127.0.0.1:8080/health
docker compose logs --tail=100
```

Compose는 기본적으로 호스트의 `127.0.0.1:8080`에만 공개한다. 후보 버전을 다른 포트로 병행 검증하려면 다음처럼 실행한다.

```bash
KNOWLEDGE_PORT=8081 docker compose -p knowledge-candidate up --build -d
curl -fsS http://127.0.0.1:8081/health
```

인터넷 공개 시 내장 Python 서버를 직접 노출하지 않는다. HTTPS를 처리하는 reverse proxy에서 접두사를 제거하고 로컬 서비스로 전달한다. Caddy 경로 조각은 다음과 같다.

```caddyfile
handle_path /knowledge/* {
    reverse_proxy 127.0.0.1:8080
}
```

공개 전 TLS, 인증, rate limit, 요청·피드백 보존 정책을 추가한다. 새 버전은 별도 프로젝트·포트에서 검증한 뒤 reverse proxy 대상만 전환한다. 문제가 생기면 이전 포트로 되돌린다. 참조 구현은 공개 대표 전환을 자동화하지 않는다.

컨테이너를 중지할 때 `docker compose down`은 사용할 수 있지만, 보존된 색인·상태까지 지우는 `docker compose down -v`는 복구 검증 없이 사용하지 않는다.

## 기본 구현 경계

- 계정 없이 완주할 수 있도록 signed feature hashing과 추출형 RAG를 기본으로 사용한다.
- 외부 임베딩·reranker·생성 모델을 추가할 때는 immutable revision, 가중치 해시, tokenizer와 decoding 설정을 lock에 기록한다.
- 기본 HTTP 서버는 로컬·내부망 참조 배포용이다. 인터넷 공개 시 TLS, 인증, rate limit, 감사 로그 정책을 reverse proxy 또는 배포 플랫폼에서 추가한다.
- 검증기는 후보를 `validated`까지만 만들며 공개 대표 전환이나 계정 생성은 수행하지 않는다.
