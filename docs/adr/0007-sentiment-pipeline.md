# ADR-0007: sentiment 앱 도입 — AI 감정분석 파이프라인

## Status

Proposed (2026-06-14, 초안)

> 근거 자료: [../adr0007-ai-pipeline-survey-2026-06-14.md](../adr0007-ai-pipeline-survey-2026-06-14.md) (관련 파일 50개 전수 조사).
> 점수 공식 정본: [../ribbon_score_formula.md](../ribbon_score_formula.md).

## Context

둥지날아는 중개사·게시글의 **신뢰도를 점수(리본)로 보여주는** 서비스다.
이때 "사용자가 쓴 글/리뷰/댓글이 긍정적인가 부정적인가"를 판단해야 하는데,
이는 사람이 일일이 읽을 수 없고 규칙(키워드)만으로는 한국어 뉘앙스를 못 잡는다.

그래서 **AI 감정분석**이 필요한데, 여기엔 두 가지 제약이 있었다.

1. **AI 모델은 무겁다** — KoELECTRA + PyTorch/Transformers는 약 420MB+이고
   모델 로딩에 시간이 걸린다. 이를 Django 웹 서버에 그대로 얹으면
   웹 응답이 느려지고 배포가 무거워진다.
2. **사람 평가는 위험하다** — AI가 사람(중개사)을 직접 "좋다/나쁘다" 판정하면
   명예훼손·조작 위험이 있다. AI는 **사실 판단이 아니라 텍스트 해석**에만 써야 한다.

또한 글을 쓰는 **그 순간** AI 분석까지 동기로 기다리면 사용자가 느리다고 느낀다.

## Decision

**별도 FastAPI 추론 서버 + 비동기(Celery) 파이프라인 + GFK 중앙 저장소** 구조를 채택한다.

### 1. AI 추론을 별도 서비스(fastapi_ai)로 분리
- Django(DRF)는 화면·DB·점수계산을 담당, **fastapi_ai는 오직 "텍스트 → 감정점수" 추론만** 담당.
- 둘은 **HTTP(httpx)** 로 통신 (`POST {FASTAPI_URL}/sentiment/analyze`).
- 무거운 torch/모델 의존성을 웹 서버에서 격리 → 각자 따로 배포·확장 가능.

### 2. 모델 = KoELECTRA 2-class
- `Copycats/koelectra-base-v3-generalized-sentiment-analysis` (한국어 긍/부정).
- `score = 긍정확률 − 부정확률` (−1~+1), `|score| < 0.3`이면 중립(neutral).
- 모델 교체는 `MODEL_NAME` **환경변수만** 바꾸면 됨 (코드 수정 X).

### 3. 비동기 처리 (signals → Celery + Redis)
- 글/리뷰/댓글 저장(`post_save`, 신규만) → `transaction.on_commit` 후 `task.delay(pk)` 큐 등록.
- 워커가 FastAPI 호출 → 결과 저장. **사용자는 기다리지 않음.**
- FastAPI/Redis 일시 장애에 대비: 자동 재시도(지수 백오프, 최대 3회) + 실패도 `label='error'`로 흔적 저장 + 본 데이터 저장은 절대 안 깨짐(try/except 격리).

### 4. AI 결과 = SentimentResult(GFK) 중앙 저장소
- Review·Post·Comment **어디서 온 결과든 한 테이블**(`target_type`/`target_id`)에 저장.
- 재분석 시 row 추가(이력), 집계는 target별 최신 1건만(`_pick_latest_per_target`).

### 5. 점수 구조 = 게이트 + 가중합 (사실 30 + 활동 70)
- **게이트 먼저**: 보증 만료 OR 영업 안 함 → 리본 없음. (단순 가중합이 '징계 vs 영업연차'를 상쇄하는 위험 차단)
- **사실 30**: 보증 15 + 자격자 비율 15. (연차 점수 폐지 — 신입 차별 방지)
- **활동 70**: 긍정 글언급 30(**AI가 개입하는 유일 항목**) + 좋아요 15 + 답변율 10 + 질문 6 + 공감 6 + 북마크 3.
- 숫자 SSOT는 `interactions/constants.py`, 공식 정본은 `ribbon_score_formula.md`.

### 6. 등급(색) = 구 단위 상대평가
- 절대점수가 아니라 **구(ld_code) 내 순위/백분위**로 색 결정(`recalc_ribbon_levels` 배치).
- "우리 동네에서 상대적으로 신뢰받는 중개사"를 드러냄 (희소성 유지).

### 7. 긍정 전용
- 글 리본은 `score > 0`일 때만 부여. **부정 글로 점수를 깎지 않는다.**
- 부정 신호는 점수 차감이 아니라 게이트·정보표시·신고로 분리. (법적/조작 리스크 회피)

## Consequences

### 좋은 점
- 웹 서버가 가벼움 — AI 부하·모델 로딩이 웹 응답을 막지 않는다.
- 사용자 체감 빠름 — AI 분석은 백그라운드에서 처리된다.
- 모델 교체 쉬움 — 환경변수 한 줄.
- 결과가 한 테이블(SentimentResult)에 모여 점수 계산이 DRY하다.
- "공공=사실 / AI=해석" 분리로 사람 평가의 법적 위험을 피한다.

### 나쁜 점 / 주의할 점
- **서비스가 2개** — DRF↔FastAPI HTTP 계약(스키마)이 어긋나면 조용히 깨진다.
  `fastapi_ai/schemas/sentiment.py`와 `DRF/sentiment/serializers.py`는 **항상 같이 수정**.
- **signals 등록 함정** — 각 앱 `apps.py`의 `ready()`에서 signals를 import해야 트리거가 걸린다(빠지면 조용히 안 됨).
- **배포 시 env 주입 필요** — 현재 FASTAPI_URL/CELERY_BROKER_URL 기본값이 localhost라, 컨테이너 환경에선 `http://fastapi:8001` 등으로 주입해야 한다.
- **상대평가 배치 의존** — `recalc_ribbon_levels`를 돌리지 않으면 색 등급이 최신이 아니다.

### 알려진 갭 (발표 후 정리 대상)
- 점수 비중 문서 충돌: ADR-0004a/data_sources.md/principles.md가 옛 "공공50" 비중 인용 → 정본(사실30/활동70)으로 정정 필요.
- `sentiment/services.py`·`interactions/models.py` docstring이 폐기된 옛 공식 설명.
- `AGENT_THRESHOLDS` 상수(91/81/61)가 정의만 되고 코드는 하드코딩(DRY 갭).
- 댓글 AI 점수는 저장만 되고 AgentRibbon에 미합산.
- FastAPI INTERNAL_API_KEY 검증 미구현, `sentiment/tests.py` 비어 있음.
