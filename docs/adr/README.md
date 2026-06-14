# Architecture Decision Records (ADR)

이 폴더는 BOOTCAMP_HY 프로젝트의 **아키텍처 결정 기록**을 모아두는 곳입니다.
"왜 이 기술을 골랐는지", "왜 이 구조로 갔는지"를 짧게 남겨서
나중에 봐도 결정의 맥락을 잃지 않도록 합니다.

## ADR 목록

| 번호 | 제목 | Status |
|------|------|--------|
| [0001](0001-viewset-based-drf-structure.md) | ViewSet 기반 DRF 구조 채택 | Accepted |
| [0002](0002-manageable-frontend-layout.md) | 관리 가능한 프론트엔드 레이아웃 | Accepted |
| [0004](0004-national-verified-data.md) | 국가 확인 데이터 통합 원칙 | Accepted |
| ┗ [0004a](0004a-mvp-cut.md) | (부속) 발표 MVP cut | Proposed |
| ┗ [0004b](0004b-sources-license-check.md) | (부속) 데이터 출처 약관·라이선스 확인 | Accepted |
| [0005](0005-public-data-first.md) | 공공데이터 우선 정책 | Accepted |
| [0007](0007-sentiment-pipeline.md) | sentiment 앱 도입 (AI 감정분석 파이프라인) | Proposed |

### 예약된 번호 (옵시디언 `_overview.md` 에 등록되어 작성 대기 중)

| 번호 | 제목 | Status |
|------|------|--------|
| 0003 | axios 채택 | Proposed |
| 0006 | navy/amber 디자인 시스템 | Proposed |

> ⚠️ 번호 0004 는 "국가 확인 데이터 통합 원칙"에 배정됨(위 표). 예약했던 "CSS 3레벨 로드 정책"은 미작성 — 추후 빈 번호로 작성.

## Status 종류

- **Proposed** — 도입은 했지만 확정은 아님 (바뀔 가능성 있음)
- **Accepted** — 확정됨, 현재 적용 중
- **Deprecated** — 더 이상 안 쓰지만 옛 코드 호환용으로 남아있음
- **Superseded by ADR-XXXX** — 다른 ADR로 대체됨
