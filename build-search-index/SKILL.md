---
name: build-search-index
description: 검증 코퍼스에서 안정 청크, 메타데이터, 표 사실을 생성하고 어휘·벡터 색인을 독립 실행 단위로 구축·검증한다. BM25 또는 FTS와 임베딩 검색을 새로 만들거나 증분 갱신, 임베딩 모델 교체, 중복·과거본 누출 감사, 색인 재현성 검증이 필요할 때 사용한다.
---

# 검색 색인 구축

## 목표

승인 코퍼스만 소비해 반복 실행 가능한 어휘·벡터 색인을 만든다. 색인은 원본의 최신성이나 적격성을 새로 판정하지 않고 코퍼스 레지스트리를 그대로 집행한다.

## 사전조건

1. `artifacts/01-corpus/manifest.json`의 모든 게이트가 통과했는지 확인한다.
2. `knowledge-project.toml`의 청크·어휘·벡터 설정과 `config/components.lock.json`의 정확한 알고리즘·모델 revision·해시를 확인한다.
3. 미고정 모델이나 암묵적 최신 태그가 있으면 중단한다.
4. 상세 계약은 [references/index-contract.md](references/index-contract.md)를 따른다.

참조 구현에서는 `PYTHONPATH=src python3 -m knowledge_pipeline run index`를 실행한다.

## 워크플로

1. `eligible=true AND is_latest=true`인 문서만 선택한다.
2. 제목·절·표 경계를 보존하며 결정론적으로 청크한다. 문장 순서, overlap, 최대 토큰 수, tokenizer revision을 기록한다.
3. 표는 일반 텍스트 청크와 원자 사실 레코드를 함께 만든다. 셀 근거 위치를 잃지 않는다.
4. 어휘 색인과 벡터 색인을 별도 산출물로 만든다. 실행 중 색인을 운영 별칭에 직접 쓰지 않는다.
5. 입력 순서를 안정 정렬하고 batch 크기, 정규화, dtype, 장치, seed를 고정한다.
6. 후보 색인에 대해 개수, ID 집합, 차원, 중복, 고아 레코드, 비활성 문서 누출을 검사한다.
7. 고정 검색 사례의 recall, 순위 안정성, 인용 가능한 위치 반환을 확인한다.
8. 통과한 후보만 원자적으로 게시하고 이전 실행을 롤백 가능하게 보존한다.

## 필수 게이트

- 코퍼스 eligible 문서·청크 집합과 색인 소유 ID 집합의 정확 일치
- 벡터 개수, 차원, 모델 ID·revision·가중치 해시 일치
- 어휘 색인 무결성 검사 통과
- 비활성 문서의 직접 검색, 벡터 검색, 메타데이터 검색 결과 0건
- 같은 입력과 lock으로 재빌드한 청크 해시 일치
- golden query 최소 기준 통과

실패 시 운영 포인터를 바꾸지 말고 후보와 실패 manifest를 남긴다.

## 출력

- `artifacts/02-index/chunks.jsonl`
- `artifacts/02-index/table-facts.jsonl`
- `artifacts/02-index/index.sqlite3`
- `artifacts/02-index/logical-index.jsonl`
- `artifacts/02-index/manifest.json`

다음 단계는 `$build-evidence-rag`이다.
