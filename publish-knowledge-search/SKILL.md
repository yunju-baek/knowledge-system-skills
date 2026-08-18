---
name: publish-knowledge-search
description: 검증된 코퍼스·색인·RAG·지식그래프·온톨로지 snapshot을 버전 고정 API와 검색 UI로 묶고, 비밀값·내부 경로 비노출, 후보 격리, 승인·게시·롤백, 상태 점검과 종단 회귀를 갖춘 웹서비스로 배포한다. 검색 서비스 생성, 새 버전 병행 운영, 대표 버전 전환, 배포 검증과 복구가 필요할 때 사용한다.
---

# 지식검색 웹서비스 게시

## 목표

검증된 immutable artifact만 읽는 검색 API와 UI를 만들고 후보 빌드, 승인, 게시, 대표 전환을 분리한다. 새 버전은 기존 버전을 덮어쓰지 않는다.

## 사전조건

1. 01~05 단계 manifest의 상태와 해시 체인을 확인한다.
2. 공개 메타데이터 정책, 인증 경계, 모델 제공 방식, 서비스 경로, health 기준을 선언형 설정에서 읽는다.
3. 실제 계정, 토큰, 호스트, 포트, 절대경로는 스킬이나 소스에 넣지 않는다. 배포 환경에서 주입한다.
4. 상세 서비스 계약은 [references/service-contract.md](references/service-contract.md)를 따른다.

참조 구현에서는 `PYTHONPATH=src python3 -m knowledge_pipeline run service`로 서비스 artifact를 만든 뒤 `PYTHONPATH=src python3 -m knowledge_pipeline serve`로 후보 서버를 실행한다.

## 워크플로

1. 서비스 버전이 읽을 corpus·index·RAG·graph·ontology manifest 해시를 고정한다.
2. 검색, 근거 조회, 질의응답, health, version API를 구현한다. 관리자 변경 API는 별도 인증 경계에 둔다.
3. 공개 응답에는 허용된 원본 식별자·제목·공개 링크·근거 위치만 반환한다. 내부 파일, 추출물, 로그, 계정 정보는 숨긴다.
4. 일반 검색과 관계형 검색을 분기한다. 관계·흐름 질문만 그래프/온톨로지 확장을 사용하고 trace를 남긴다.
5. 후보 런타임을 독립 디렉터리·DB·벡터 컬렉션·캐시·로그로 띄운다.
6. 정적 검사, API 계약, 브라우저 UI, 동시 요청, 장애 축소, 보안, 성능, 비활성 문서 누출을 검증한다.
7. 검증기는 `validated`까지만 바꾼다. 명시적 승인 후 게시하고 active pointer를 원자적으로 교체한다.
8. 이전 공개 버전과 고정 경로를 함께 회귀검증한다. 롤백을 실제 후보 포인터로 시험한다.

## 필수 게이트

- health의 artifact version tuple과 로컬 manifest 일치
- 공개 API·HTML·로그 응답에 비밀값·내부 절대경로·계정 식별자 없음
- 비활성·과거·미승인 문서와 ontology 후보의 검색 누출 0건
- 인용 링크와 근거 위치 정확
- 생성기·벡터 저장소 장애 시 정의된 축소 동작 통과
- 고정 URL/API 계약과 브라우저 종단 테스트 통과
- 승인 없는 자동 대표 전환 없음, 롤백 시험 통과

## 출력

- `artifacts/06-service/openapi.json`
- `artifacts/06-service/service-config.json`
- `artifacts/06-service/deployment-manifest.json`
- `artifacts/06-service/security-report.json`
- `artifacts/06-service/e2e-report.json`
- `artifacts/06-service/manifest.json`

전체 초기화와 재생은 `$reproduce-knowledge-system`으로 수행한다.
