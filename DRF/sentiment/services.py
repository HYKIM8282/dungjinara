"""sentiment 앱 서비스 레이어 — FastAPI 호출 + 응답 저장.

역할: FastAPI 호출 + 응답 검증 + DB 저장 + 에러 처리를 한 곳에 모음.

원칙:
- DRY: 같은 호출 로직이 signal/view/배치 등 여러 곳에서 재사용
- 외부 의존(FastAPI)이 실패해도 Review 자체는 안 깨지도록 try/except
- 실패도 흔적 남김 ('error' 라벨 SentimentResult 저장)
"""
import logging
from typing import Optional

import httpx
from django.conf import settings

from .models import SentimentResult
from .serializers import SentimentRequestSerializer, SentimentResultSerializer

logger = logging.getLogger(__name__)


def analyze_review(review) -> Optional[SentimentResult]:
    """Review 한 건을 FastAPI로 보내 분석 → SentimentResult 저장 → 반환.

    실패 시:
    - 'error' 라벨로 SentimentResult 저장 (실패도 흔적 남김 — 추적 가능)
    - 호출자에게는 그 SentimentResult 인스턴스를 그대로 반환

    Args:
        review: Review 인스턴스

    Returns:
        SentimentResult 인스턴스 (성공/실패 모두)
    """
    payload = dict(SentimentRequestSerializer(review).data)

    try:
        response = httpx.post(
            f"{settings.FASTAPI_URL}/sentiment/analyze",
            json=payload,
            timeout=settings.FASTAPI_TIMEOUT,
        )
        response.raise_for_status()  # 4xx/5xx 면 raise
        result_data = response.json()

    except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as e:
        logger.error("FastAPI 호출 실패 (Review #%s): %s", review.id, e)
        return _save_error_result(review, str(e))

    serializer = SentimentResultSerializer(data=result_data)
    if not serializer.is_valid():
        logger.error(
            "FastAPI 응답 검증 실패 (Review #%s): %s", review.id, serializer.errors
        )
        return _save_error_result(
            review, f"Invalid response: {dict(serializer.errors)}"
        )

    return serializer.save(
        target=review,
        method="ai",
        raw_response=result_data,
    )


def _save_error_result(review, error_msg: str) -> SentimentResult:
    """분석 실패 흔적을 SentimentResult에 'error' 라벨로 저장.

    실패도 row 남기는 이유:
    - "왜 이 리뷰만 점수 없지?" 디버깅 가능
    - 향후 재시도 큐(needs_review=True) 로직 연동 가능
    """
    return SentimentResult.objects.create(
        target=review,
        method="ai",
        score=0.0,
        label="error",
        ai_probability=None,
        model_version="",
        raw_response={"error": error_msg},
    )


# ─────────────────────────────────────────────────────────
# analyze_text: 텍스트만 받는 일반화 인터페이스 (Post/Comment 등 재사용)
# ─────────────────────────────────────────────────────────
# 역할: Review 한정이던 FastAPI 호출을 어느 모델에서든 호출 가능하게 일반화
# 영향: community/tasks.py 가 Post에 대해 호출 → Ribbon 자동 생성
# 주의: 응답은 raw dict 그대로 반환 (저장은 호출자 책임 — Ribbon/SentimentResult 등)
# ─────────────────────────────────────────────────────────
def analyze_text(
    text: str,
    *,
    target_type: str = "generic",
    target_id: int = 0,
) -> Optional[dict]:
    """텍스트 한 건을 FastAPI 분석 → 응답 dict 반환.

    Args:
        text: 분석할 텍스트
        target_type: 호출 측 식별 ("post" / "review" / "generic" 등)
        target_id: 호출 측 PK (로깅·추적용)

    Returns:
        dict {"score", "label", "ai_probability", ...} 또는 None(실패)
    """
    payload = {
        # FastAPI 기존 스키마 호환을 위한 필드 (text 외엔 메타용 더미)
        "review_id": target_id,
        "text": text,
        "star": 3,  # FastAPI schema는 star 1~5 강제 → Post는 별점 X이므로 중립 3 더미
        "target_type": target_type,
    }

    try:
        response = httpx.post(
            f"{settings.FASTAPI_URL}/sentiment/analyze",
            json=payload,
            timeout=settings.FASTAPI_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as e:
        logger.error(
            "FastAPI 호출 실패 (%s #%s): %s", target_type, target_id, e
        )
        return None


# ─────────────────────────────────────────────────────────
# update_agent_ribbon: 중개사 단위 3단계 리본 캐시 자동 갱신
#   2026-05-22 최초 도입 (비율 패널티 방식)
#   2026-05-22 공식 단순화 — 패널티 제거, 순수 평균 매핑으로 변경 (아래 참고)
# ─────────────────────────────────────────────────────────
# 역할: 한 중개사에 달린 모든 Review의 SentimentResult를 모아
#       sentiment.score 평균을 0~100 점수로 환산하고
#       interactions.AgentRibbon 1:1 캐시 row 를 update_or_create 한다.
# 호출처:
#   - sentiment/tasks.py analyze_review_task() 분석 완료 직후 (즉시 갱신)
#   - 향후 배치/admin action 에서도 동일 함수 재사용 (DRY)
#
# 점수 공식 (사용자 의도 "평균값으로" 반영):
#   final = (avg_sentiment + 1) / 2 × 100         # -1~+1 → 0~100
#
# 이전 공식 (2026-05-22 폐기):
#   base    = (avg + 1) / 2 × 100
#   penalty = 10 × (negative_count / total)       # 부정 비율 패널티
#   final   = max(0, base - penalty)
# 폐기 이유:
#   평균이 약한 긍정(+0.2 ~ +0.3)일 때도 패널티로 60점 아래로 내려가
#   "긍정 위주인데 리본이 안 달리는" 비직관적 결과가 발생.
#   사용자가 "전체 후기 글의 평균이 리본 기준점수에 의해" 라고 강조한
#   의도와 어긋나 폐기.
#
# 단계 매핑 (사용자 사양 그대로):
#   0~60   → 0 (없음)
#   61~80  → 3 (빨강)    ← 평균 sentiment ≥ +0.22
#   81~90  → 2 (녹색)    ← 평균 sentiment ≥ +0.62
#   91~100 → 1 (블루)    ← 평균 sentiment ≥ +0.82
# ─────────────────────────────────────────────────────────
def update_agent_ribbon(agent) -> Optional["AgentRibbon"]:  # type: ignore[name-defined]
    """중개사의 AgentRibbon 캐시를 최신 sentiment 결과로 갱신.

    Args:
        agent: brokers.RealEstateAgent 인스턴스

    Returns:
        AgentRibbon 인스턴스 (성공) 또는 None (분석된 리뷰 0건 → 캐시 갱신 안 함)
    """
    # 늦은 import — sentiment ↔ interactions 순환 import 방지
    from django.contrib.contenttypes.models import ContentType
    from interactions.models import Review, AgentRibbon

    # 1) 해당 중개사의 모든 Review ID 모으기
    review_ids = list(Review.objects.filter(agent=agent).values_list('id', flat=True))
    if not review_ids:
        return None

    # 2) 해당 Review 들의 최신 SentimentResult 만 필터링
    #    - 동일 Review 재분석 시 row 가 여러 개라 'ai' 우선 + 최신 1건만 채택
    review_ct = ContentType.objects.get_for_model(Review)
    results = (
        SentimentResult.objects
        .filter(target_type=review_ct, target_id__in=review_ids)
        .exclude(label='error')               # 분석 실패는 집계에서 제외
        .order_by('target_id', '-created_at') # Review별 최신순
    )

    # Review 1개당 최신 결과 1건만 (Python 측 dedupe — DB independent)
    latest_per_review = {}
    for r in results:
        if r.target_id not in latest_per_review:
            latest_per_review[r.target_id] = r

    if not latest_per_review:
        return None

    # 3) 평균 sentiment 계산 (사용자 강조: "전체 후기 글의 평균")
    #    부정 글 카운트는 디버깅·관찰용으로만 유지 (점수에는 반영 안 함)
    scores = [r.score for r in latest_per_review.values()]
    avg_sentiment = sum(scores) / len(scores)
    total         = len(scores)
    neg_count     = sum(1 for r in latest_per_review.values() if r.label == 'negative')

    # 핵심 공식 — 순수 평균을 0~100 으로 선형 매핑
    final = max(0.0, min(100.0, (avg_sentiment + 1) / 2 * 100))

    # 4) 점수 → 단계 매핑 (사용자 사양 그대로)
    if final >= 91:
        level = AgentRibbon.LEVEL_BLUE
    elif final >= 81:
        level = AgentRibbon.LEVEL_GREEN
    elif final >= 61:
        level = AgentRibbon.LEVEL_RED
    else:
        level = AgentRibbon.LEVEL_NONE

    # 5) 1:1 캐시 row 생성/갱신
    #    penalty 필드는 0.0 으로 채움 — 컬럼은 보존(향후 다른 패널티 도입 시 재활용)
    #    neg_count 는 admin 에서 직접 보고 싶으면 reason 같은 필드를 따로 두는 게 깔끔
    ribbon, _created = AgentRibbon.objects.update_or_create(
        agent=agent,
        defaults={
            'level':        level,
            'score':        round(final, 1),
            'penalty':      0.0,            # 현재 공식에서는 사용 안 함
            'review_count': total,
        },
    )
    return ribbon


def calc_trust_score(
    avg_star: Optional[float], avg_sentiment: Optional[float]
) -> Optional[float]:
    """별점 평균 + 감정점수 평균 → 종합 신뢰점수 (0~100).

    공식 (가중치):
        norm_star      = avg_star / 5            # 1~5 → 0~1
        norm_sentiment = (avg_sentiment + 1) / 2 # -1~+1 → 0~1
        trust          = (norm_star × 0.3 + norm_sentiment × 0.7) × 100

    감정점수가 없으면 별점만으로 정규화 점수 반환.
    """
    if avg_star is None and avg_sentiment is None:
        return None

    norm_star = (avg_star or 0) / 5
    if avg_sentiment is None:
        return round(norm_star * 100, 1)

    norm_sent = (avg_sentiment + 1) / 2
    return round((norm_star * 0.3 + norm_sent * 0.7) * 100, 1)
