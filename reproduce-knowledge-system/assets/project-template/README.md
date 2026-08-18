# Portable Knowledge System Reference

원본 자료에서 검증 코퍼스, 검색 색인, 근거형 RAG, 지식그래프, 온톨로지, 검색 웹서비스까지 실행하는 계정 독립형 참조 구현이다. 기본 모드는 외부 API 없이 Python 표준 라이브러리만 사용한다.

## 빠른 실행

Python 3.11 이상에서 프로젝트 루트를 기준으로 실행한다.

```bash
export PYTHONPATH="$PWD/src"
python3 -m knowledge_pipeline load-sample --run
python3 -m knowledge_pipeline validate
python3 -m knowledge_pipeline query "100만 원 이상 장비 구매는 언제 승인받아야 하나?"
python3 -m knowledge_pipeline serve
```

브라우저에서 `http://127.0.0.1:8080/`을 연다. 샘플은 가상 자료이며 실제 규정이나 기관과 무관하다.

상태와 API는 다음으로 확인한다.

```bash
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/version
curl -fsS "http://127.0.0.1:8080/search?q=질문"
curl -fsS -X POST http://127.0.0.1:8080/answer \
  -H 'Content-Type: application/json' \
  -d '{"query":"질문"}'
```

## 실제 자료 사용

1. `data/sources/`에 원본을 넣는다.
2. 최신성·제외 상태가 중요하면 `contracts/source-metadata.schema.json`에 맞춰 `data/source-metadata.jsonl`을 작성한다.
3. `knowledge-project.toml`에서 `trust_supplied_corpus`와 품질 기준을 정한다.
4. 다음을 실행한다.

```bash
export PYTHONPATH="$PWD/src"
python3 -m knowledge_pipeline run all
python3 -m knowledge_pipeline validate
```

PDF는 `opendataloader-pdf`, HWP/HWPX는 `unhwp`가 설치되어 있을 때 처리한다. DOCX와 텍스트·Markdown·HTML·JSON·CSV·XML은 내장 추출기를 사용한다. 추출 실패 파일은 `needs-human-check`로 남고 후속 색인에서 제외된다.

## 단계별 실행

```bash
python3 -m knowledge_pipeline run corpus
python3 -m knowledge_pipeline run index
python3 -m knowledge_pipeline run rag
python3 -m knowledge_pipeline run graph
python3 -m knowledge_pipeline run ontology
python3 -m knowledge_pipeline run service
```

직전 단계 manifest가 `validated`가 아니면 다음 단계는 실행되지 않는다.

## 컨테이너 실행

```bash
docker compose up --build -d
docker compose ps
curl -fsS http://127.0.0.1:8080/health
docker compose logs --tail=100
```

Compose는 호스트의 `127.0.0.1:8080`에만 서비스를 노출한다. 다른 포트에서 후보 버전을 병행 검증하려면 다음을 사용한다.

```bash
KNOWLEDGE_PORT=8081 docker compose -p knowledge-candidate up --build -d
curl -fsS http://127.0.0.1:8081/health
```

bitwise 재현을 주장하려면 `Dockerfile`의 `PYTHON_IMAGE`를 digest로 고정하고 `config/components.lock.json`에도 같은 digest를 기록한다. 기본 참조 설정은 기능 재현 모드다.

## HTTPS reverse proxy

내장 Python 서버를 인터넷에 직접 노출하지 않는다. 외부 `/knowledge/` 경로를 로컬 서비스로 전달하는 Caddy 조각은 다음과 같다.

```caddyfile
handle_path /knowledge/* {
    reverse_proxy 127.0.0.1:8080
}
```

공개 배포 계층에서 TLS, 인증, rate limit, 요청·피드백 보존 정책을 추가한다. 새 버전은 별도 프로젝트와 포트에서 검증한 뒤 reverse proxy upstream만 전환한다. 오류가 발생하면 이전 포트로 되돌린다.

컨테이너를 중지할 때 `docker compose down`은 사용할 수 있지만, named volume을 함께 삭제하는 `docker compose down -v`는 원격 또는 별도 백업의 readback과 복원 시험 전에는 사용하지 않는다.

## API

- `GET /health`
- `GET /version`
- `GET /search?q=질문`
- `POST /answer` with `{"query":"질문"}`

공개 응답에는 상대·절대 파일 경로, 계정, 비밀값을 반환하지 않는다. 공개 게시 전에는 별도 인증, TLS, rate limit, 로그 보존 정책을 배포 계층에서 추가한다.

## 테스트

```bash
export PYTHONPATH="$PWD/src"
python3 -m unittest discover -s tests -v
```

테스트는 임시 디렉터리에서 샘플 전체 빌드를 두 번 수행하고 결정론 산출물, 생애주기 차단, 검색 답변, HTTP API를 확인한다.
