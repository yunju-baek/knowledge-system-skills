---
name: reproduce-knowledge-system
description: 공급된 원본 자료에서 검증 코퍼스, 검색 색인, 근거형 RAG, 근거 지식그래프, 승인형 온톨로지, 버전 고정 검색 웹서비스까지 여섯 독립 스킬을 순서대로 초기화·실행·검증한다. 새 문서 지식시스템을 만들거나 다른 환경에서 전체 재구축, 재현성 감사, 단계 manifest 복구, 이식성·비밀값 검사를 수행할 때 사용한다.
---

# 지식시스템 완전 재현

## 목표

특정 서비스의 경로, 자료명, 계정, URL, 자격증명을 포함하지 않는 프로젝트 계약을 만들고 여섯 단계를 해시 체인으로 연결한다. 원본 자료와 고정 설정·코드·모델이 준비되면 빈 환경에서 같은 시스템을 재구축한다.

## 재현 모드 결정

- `bitwise`: 같은 컨테이너·아키텍처·고정 모델에서 파일과 레코드 해시까지 일치시킨다.
- `functional`: 하드웨어 또는 외부 생성 API 차이를 허용하되 ID 집합, 스키마, 검색·답변 품질, 금지 누출, API 계약을 허용 오차 내에서 일치시킨다.

두 모드를 섞어 `완전 재현`이라고 보고하지 않는다. 자세한 판정은 [references/reproducibility-contract.md](references/reproducibility-contract.md)를 따른다.

## 프로젝트 초기화

1. 스킬의 `scripts/bootstrap_project.py --target PROJECT_ROOT`를 실행해 완전한 참조 구현을 복사한다.
2. 생성된 `knowledge-project.toml`과 `config/components.lock.json`을 검토한다. 외부 모델을 추가하면 immutable revision과 가중치 해시를 채운다.
3. 계정·토큰·실제 endpoint는 설정 파일에 넣지 말고 환경 변수 또는 secret store에서 주입한다.
4. 원본은 `data/sources/`에 복사하거나 읽기 전용 mount로 제공한다. 원본 바이트를 수정하지 않는다.
5. `scripts/scan_portability.py --root PROJECT_ROOT`로 절대경로·계정·비밀값 흔적을 검사한다.

가상 샘플 전체 실행은 프로젝트 루트에서 `PYTHONPATH=src python3 -m knowledge_pipeline load-sample --run`으로 수행한다. 실제 자료는 `data/sources/`와 선택적 `data/source-metadata.jsonl`을 준비한 뒤 `PYTHONPATH=src python3 -m knowledge_pipeline run all`로 실행한다. 마지막에 `PYTHONPATH=src python3 -m knowledge_pipeline validate`를 반드시 수행한다.

## 단계 실행

다음 순서를 바꾸지 않는다.

1. `$curate-source-corpus`: 원본 검증, 추출, 최신성·중복 생애주기
2. `$build-search-index`: 결정론 청크, 어휘·벡터 색인
3. `$build-evidence-rag`: 다채널 회수, 근거 선택, 인용·답변 평가
4. `$build-evidence-graph`: provenance가 있는 후보 지식그래프
5. `$govern-domain-ontology`: 제약·검토·승인을 거친 ontology와 governed graph
6. `$publish-knowledge-search`: 격리된 후보 검색 API·UI, 승인·게시·롤백

각 단계 시작 전 직전 manifest의 `status=validated`와 입력 해시를 확인한다. 실패하면 이후 단계를 실행하지 않고 기존 승인 artifact를 유지한다.

## 공통 구현 규칙

- 원본 계층을 구현 버전 밖에 한 번만 둔다.
- 모든 산출물에 source→document→segment→chunk/fact→edge/claim 계보를 보존한다.
- `eligible=false`인 원본은 색인, RAG, 그래프, 온톨로지, 캐시, 서비스 어디에서도 운영 결과에 나타나지 않게 한다.
- 후보 빌드와 승인·게시를 분리하고 검증기가 대표 서비스를 바꾸지 못하게 한다.
- 입력을 안정 정렬하고 locale, timezone, seed, tokenizer, 모델 revision, dtype, batch 설정을 고정한다.
- 실행마다 설정·lock·코드·입력·출력 해시와 게이트를 stage manifest에 남긴다.
- 질문, 생성 답변, 사용자 피드백은 승인 없이 지식 원본으로 승격하지 않는다.

## 독립 재빌드 검증

1. 빈 작업 디렉터리 두 곳에 같은 원본·설정·lock·코드를 제공한다.
2. 각각 01~06 단계를 처음부터 실행한다.
3. `scripts/verify_rebuild.py --left LEFT_MANIFEST --right RIGHT_MANIFEST`로 각 단계 manifest를 비교한다.
4. bitwise 불일치가 있으면 첫 불일치 artifact와 비결정 원인을 찾고 고정한 뒤 두 빌드를 다시 수행한다.
5. functional 모드는 golden query, 그래프 제약, ontology competency question, API 종단 회귀와 성능 허용 범위를 추가로 비교한다.

## 완료 기준

- 설정과 구성요소 lock이 현재 실행 방식과 일치함
- 01~06 manifest의 입력 해시 체인이 끊기지 않음
- 두 독립 재빌드가 선택한 재현 모드의 기준을 통과
- 원본 readback 해시와 artifact hash inventory 보존
- 비활성 문서·미승인 관계·내부 경로·계정·비밀값 누출 0건
- 후보 승인, 게시, 이전 버전 고정 경로, 롤백 종단 시험 통과
- 복원 절차가 새 빈 환경에서 실제로 성공

완료 보고에는 bitwise 확정, functional 확정, `needs-human-check`, 외부 서비스 의존으로 재현 불가한 항목을 분리한다.
