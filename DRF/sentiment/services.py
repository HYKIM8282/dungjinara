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
# ─────────────────────────────────────────────────────────
# 🎀 AgentRibbon 점수 공식 상수 (2026-05-28 — 3신호 가중평균)
# ─────────────────────────────────────────────────────────
# 그 agent 에 묶인 글들의 (view+like+bookmark) 합산이 이 값 이상이면 인터랙션 100점.
# 초기 서비스 calibration — 사용자 늘면 상향 조정 (예: 100, 300).
INTERACTION_THRESHOLD = 30


def update_agent_ribbon(agent) -> Optional["AgentRibbon"]:  # type: ignore[name-defined]
    """🎀 AgentRibbon (부동산 종합 점수) 을 3신호 가중평균으로 갱신.

    ⚠️ 글에 붙는 Ribbon (호명 메타) 과는 별개 — interactions/models.py 의 모델 docstring 참고.

    새 공식 (2026-05-28):
      ┌─ ① Review sentiment 평균 (그 agent 의 댓글들 긍정 점수, 0~100)
      ├─ ② Post sentiment 평균   (Post.related_agent=agent 인 글들 긍정 점수, 0~100)
      └─ ③ 인터랙션 정규화       ((view+like+bookmark) 합산 / INTERACTION_THRESHOLD × 100)
      → 있는 신호만 평균 (None 인 신호는 가중치 재분배)
      → mention_bonus (호명 가산) 는 별도 가산 — 호환성 유지
      → 0~100 → 등급 매핑 (91+ BLUE / 81+ GREEN / 61+ RED / 그 미만 NONE)

    Args:
        agent: brokers.RealEstateAgent 인스턴스

    Returns:
        AgentRibbon 인스턴스, 또는 모든 신호 0 이면 None.
    """
    from interactions.models import AgentRibbon

    # ───── 게이트 (1단계): 공공데이터 '사실'로 먼저 거른다 (2026-06-05) ─────
    # 단순 가중합은 "징계 1건 vs 영업 30년"이 상쇄돼 위험 → 사실로 먼저 컷.
    # 아래 중 하나라도 fail이면 점수와 무관하게 리본 박탈(LEVEL_NONE):
    #   ① 공제(보증) 만료        — coverage_alert
    #   ② 영업중 아님(폐업·휴업)  — sttus_se_code != "1" ("1"=영업중, brokers/views 기준)
    #   (자격 게이트는 다음 단계 — EBBrokerInfo jurirno 조인)
    coverage = agent.coverage_alert
    bojeung_expired = bool(coverage and coverage.get("status") == "expired")
    not_operating   = (agent.sttus_se_code != "1")   # "1"=영업중 외 전부 컷
    if bojeung_expired or not_operating:
        ribbon, _ = AgentRibbon.objects.update_or_create(
            agent=agent,
            defaults={
                "level":           AgentRibbon.LEVEL_NONE,   # 리본 없음
                "score":           0.0,
                "penalty":         0.0,
                "review_count":    0,
                "public_score":    0.0,
                "community_score": 0.0,
            },
        )
        return ribbon

    # ───── 점수 계산 (2026-06-10 새 공식: 사실 30 + 활동 70) ─────
    # 정본: docs/ribbon_score_formula.md
    #   🏢 사실 30 (AI X): 보증 15 + 자격자 비율 15
    #   👥 활동 70 (AI는 글 언급만): 긍정언급 30 + 좋아요 15 + 답변율 10 + 질문 6 + 공감 6 + 북마크 3
    #   등급(색)은 recalc_ribbon_levels 가 구별 순위로 결정 (점수는 절대로 쌓기).
    public_score                  = _calc_public_score(agent)
    community_score, review_count = _calc_community_score(agent)

   
    # ── B-b1: 보증 만료 임박(warning) 감점 (2026-06-05) ──
    # coverage 는 위 게이트(197줄)에서 이미 꺼내둔 값 재활용 (DRY — 재쿼리 X)
    from interactions.constants import COVERAGE_WARNING_PENALTY,  PUBLIC_ONLY_CAP
    penalty = 0.0
    if coverage and coverage.get("status") == "warning":
        penalty = COVERAGE_WARNING_PENALTY
        public_score = max(0.0, public_score - penalty)
        
    final = max(0.0, min(100.0, public_score + community_score))

    # ── E+: 활동0 → 공공만으론 리본 못 받게 (미래 대비 보험, 2026-06-05) ──
    if community_score <= 0.0:
        final = min(final, PUBLIC_ONLY_CAP)

    # 점수 → 등급 (사용자 사양 — interactions/models.py AgentRibbon docstring 참조)
    if final >= 91:
        level = AgentRibbon.LEVEL_DARK_BLUE   # top  (Dark blue)
    elif final >= 81:
        level = AgentRibbon.LEVEL_BLUE        # gem  (Blue)
    elif final >= 61:
        level = AgentRibbon.LEVEL_SKY_BLUE    # rich (Sky blue)
    else:
        level = AgentRibbon.LEVEL_NONE

    # 1:1 캐시 row 생성/갱신
    ribbon, _created = AgentRibbon.objects.update_or_create(
        agent=agent,
        defaults={
            'level':           level,
            'score':           round(final, 1),
            'penalty':         round(penalty, 1),
            'review_count':    review_count,
            'public_score':    round(public_score, 1),     # 사실 0~30 (활동 게이트·투명성용)
            'community_score': round(community_score, 1),   # 활동 0~70
        },
    )
    return ribbon


# ─────────────────────────────────────────────────────────
# 새 공식 헬퍼 — 공공 50 / 소통 50 (2026-06-05, docs/ribbon_score_formula.md)
# ─────────────────────────────────────────────────────────
def _calc_public_score(agent) -> float:
    """🏢 사실 30점 (AI 없음): 보증 유효 + 자격자 비율.

    - 보증 15: 게이트 통과 = 보증 유효 → 15점 고정 (기한 임박 시 update_agent_ribbon 에서 감점)
    - 자격자 비율 15: 사무소(jurirno) 직원 중 '공인중개사' 비율 × 15.
        · 중개보조원/일반인을 제대로 구분 등록(표시)한, 자격자 위주 사무소에 가점.
        · 연차(취득일)는 보지 않음 → 신입 공인중개사도 불이익 없음 (차별 방지, 2026-06-10).
    """
    from brokers.models import EBBrokerInfo
    from interactions.constants import (
        SCORE_BOJEUNG, SCORE_LICENSED_RATIO, LICENSED_TYPES, STAFF_TYPES,
    )

    bojeung = SCORE_BOJEUNG          # 게이트 통과 = 보증 유효

    # 자격자 비율 15 — 자격자(공인중개사+중개인) / 사람 전체(+중개보조원) × 15 (2026-06-10)
    #   · 연차(취득일) 안 봄 → 신입 차별 X
    #   · 중개보조원 많을수록 ↓ (무자격 실무 의존 = 위험 신호)
    #   · '법인' 行은 사람 아님 → STAFF_TYPES 로 분모에서 제외
    #   ⚠️ 사무소 직원 데이터(EBBrokerInfo)가 있어야 작동 — 없으면 0 (fetch_broker2 재수집 선행)
    staff = EBBrokerInfo.objects.filter(
        jurirno=agent.jurirno, brkr_asort_code_nm__in=STAFF_TYPES,
    )
    total_staff = staff.count()
    if total_staff:
        licensed = staff.filter(brkr_asort_code_nm__in=LICENSED_TYPES).count()
        licensed_score = (licensed / total_staff) * SCORE_LICENSED_RATIO
    else:
        licensed_score = 0.0

    return bojeung + licensed_score


def _calc_community_score(agent):
    """👥 활동 70점: 긍정언급 30(AI) + 좋아요 15 + 답변율 10 + 질문 6 + 공감 6 + 북마크 3. (2026-06-10)

    좋아요·질문 등은 절대 카운트 — 구별 차등(상대평가)은 recalc_ribbon_levels 가 순위로 처리.
    Returns: (활동점수 0~70, 관련 글 수)  — 관련 글 수는 AgentRibbon.review_count 로 저장.
    """
    from interactions.models import Question
    from community.models import Post, PostLike, PostBookmark, PostMeToo
    from interactions.constants import (
        SCORE_MENTION, SCORE_LIKE, SCORE_ANSWER_RATE,
        SCORE_QUESTION, SCORE_EMPATHY, SCORE_BOOKMARK,
        LIKE_FULL_MARK, QUESTION_FULL_MARK, EMPATHY_FULL_MARK, BOOKMARK_FULL_MARK,
    )

    # ✍️ 긍정 글 언급 30 — 관련 글 AI 긍정도 평균(0~100) × 0.3 (⭐ AI는 여기만)
    post_part = _calc_post_sentiment_part(agent)            # 0~100 or None
    mention = (post_part / 100.0 * SCORE_MENTION) if post_part is not None else 0.0
    post_count = Post.objects.filter(related_agent=agent).count()

    # 👍 좋아요 15 — LIKE_FULL_MARK 개 만점 (절대 카운트, 순위는 recalc 가)
    likes      = PostLike.objects.filter(post__related_agent=agent).count()
    like_score = min(SCORE_LIKE, likes / LIKE_FULL_MARK * SCORE_LIKE)

    # 💬 Q&A 답변율 10 — (답변한 질문 / 전체 질문) × 10. ⚠️ 답변 기능 전엔 0 (잠자는 점수)
    q_total    = Question.objects.filter(agent=agent).count()
    q_answered = Question.objects.filter(agent=agent).exclude(answer='').count()
    answer_rate = (q_answered / q_total * SCORE_ANSWER_RATE) if q_total else 0.0

    # ❓ 질문 수 6 — QUESTION_FULL_MARK 개 만점
    question = min(SCORE_QUESTION, q_total / QUESTION_FULL_MARK * SCORE_QUESTION)

    # 🤝 공감(나도 겪었어요) 6 — EMPATHY_FULL_MARK 개 만점
    metoo   = PostMeToo.objects.filter(post__related_agent=agent).count()
    empathy = min(SCORE_EMPATHY, metoo / EMPATHY_FULL_MARK * SCORE_EMPATHY)

    # 🔖 북마크 3 — BOOKMARK_FULL_MARK 개 만점
    bookmarks      = PostBookmark.objects.filter(post__related_agent=agent).count()
    bookmark_score = min(SCORE_BOOKMARK, bookmarks / BOOKMARK_FULL_MARK * SCORE_BOOKMARK)

    total = mention + like_score + answer_rate + question + empathy + bookmark_score
    return total, post_count


# ─────────────────────────────────────────────────────────
# 점수 헬퍼 — update_agent_ribbon() 의 3신호 계산 (2026-05-28)
# ─────────────────────────────────────────────────────────
# 규약: "신호 없음" 은 None 반환 → 호출부에서 평균 가중치에서 자동 제외 (재분배).
# Review/Post 모두 GFK 로 SentimentResult 와 연결 — ContentType 으로 분기.
# ─────────────────────────────────────────────────────────

def _calc_review_sentiment_part(agent):
    """그 agent 의 Review 들의 최신 SentimentResult 평균 → 0~100.

    Returns:
        (score_0_to_100, review_count) — 분석된 리뷰 0건이면 (None, 0)
    """
    from django.contrib.contenttypes.models import ContentType
    from interactions.models import Review

    review_ids = list(Review.objects.filter(agent=agent).values_list('id', flat=True))
    if not review_ids:
        return None, 0

    review_ct = ContentType.objects.get_for_model(Review)
    latest = _pick_latest_per_target(review_ct, review_ids)
    if not latest:
        return None, 0

    avg = sum(r.score for r in latest.values()) / len(latest)
    return (avg + 1) / 2 * 100, len(latest)


def _calc_post_sentiment_part(agent):
    """그 agent 에 매칭된 community Post 들의 최신 SentimentResult 평균 → 0~100.

    대상: Post.related_agent FK 가 이 agent 를 가리키는 글들.
    Returns:
        0~100 점수, 또는 None (글 0건이거나 분석 결과 0건)
    """
    from django.contrib.contenttypes.models import ContentType
    from community.models import Post

    post_ids = list(Post.objects.filter(related_agent=agent).values_list('id', flat=True))
    if not post_ids:
        return None

    post_ct = ContentType.objects.get_for_model(Post)
    latest = _pick_latest_per_target(post_ct, post_ids)
    if not latest:
        return None

    avg = sum(r.score for r in latest.values()) / len(latest)
    return (avg + 1) / 2 * 100


def _calc_interaction_part(agent, threshold: int = INTERACTION_THRESHOLD):
    """그 agent 에 매칭된 Post 들의 (view+like+bookmark) 합산을 0~100 으로 정규화.

    공식: min(100, 합산 / threshold × 100)
    Returns:
        0~100 점수, 또는 None (매칭된 글 0건)
    """
    from django.db.models import Sum
    from community.models import Post, PostBookmark

    posts = Post.objects.filter(related_agent=agent)
    if not posts.exists():
        return None

    # view_count / like_count 는 Post 컬럼, bookmark 는 별도 테이블 count
    agg = posts.aggregate(v=Sum('view_count'), l=Sum('like_count'))
    bookmark_total = PostBookmark.objects.filter(post__related_agent=agent).count()
    total = (agg['v'] or 0) + (agg['l'] or 0) + bookmark_total
    if total <= 0:
        return 0.0

    return min(100.0, total / threshold * 100)


def _pick_latest_per_target(content_type, target_ids):
    """(content_type, target_id) 별 최신 SentimentResult 1건씩 추출.

    재분석 시 row 가 여러 개 쌓일 수 있어 target 별 최근만 남김.
    label='error' (분석 실패) 는 집계 제외.
    """
    results = (
        SentimentResult.objects
        .filter(target_type=content_type, target_id__in=target_ids)
        .exclude(label='error')
        .order_by('target_id', '-created_at')
    )
    latest = {}
    for r in results:
        if r.target_id not in latest:
            latest[r.target_id] = r
    return latest


# ─────────────────────────────────────────────────────────
# 글 호명 가산 (C안 — stateless 동적 합산, 2026-05-26 신규)
# ─────────────────────────────────────────────────────────
# 흐름:
#   1) 커뮤니티 글이 sentiment=positive 로 분석됨
#   2) community/tasks.py 가 find_mentioned_agents(post.content) 호출
#   3) 매칭된 agent 각각에 대해 update_agent_ribbon(agent) 호출
#   4) update_agent_ribbon 내부에서 _compute_mention_bonus(agent) 가
#      모든 positive Post 본문을 다시 스캔해 호명 가산점을 즉석 계산
# 왜 저장 안 하나 (stateless):
#   - 호명 가산을 score 에 저장하면 update_agent_ribbon 이 review 평균으로
#     덮어쓸 때마다 가산이 날아감 (구조적 충돌)
#   - 별도 필드/테이블 도입은 마이그레이션 + 멱등성 관리 부담
#   - "글 → 호명 카운트 × 0.25" 는 derived 값이라 항상 정답이 계산 가능
# 비용:
#   - 한 중개사 갱신 때마다 본문 풀스캔 (현 규모에선 무시 가능)
#   - 글 수 1만 건 이상 되면 캐시 도입 (다음 스프린트)
# ─────────────────────────────────────────────────────────
def find_mentioned_agents(text: str):
    """본문에 사업자상호(bsnm_cmpnm) 가 한 번 이상 등장하는 중개사 목록.

    Args:
        text: Post.content 본문

    Returns:
        QuerySet[RealEstateAgent] — 매칭된 중개사들 (정확한 카운트는 호출자가 별도로)
    """
    from brokers.models import RealEstateAgent

    if not text:
        return RealEstateAgent.objects.none()

    # bsnm_cmpnm 가 빈 문자열인 중개사는 제외 — 빈 문자열은 모든 텍스트에 포함되어 오탐 폭주
    candidates = RealEstateAgent.objects.exclude(bsnm_cmpnm='').only('id', 'bsnm_cmpnm')

    matched_ids = [a.id for a in candidates if a.bsnm_cmpnm and a.bsnm_cmpnm in text]
    return RealEstateAgent.objects.filter(id__in=matched_ids)


def _compute_mention_bonus(agent) -> float:
    """한 중개사의 누적 호명 가산점 (모든 positive Post 본문 풀스캔).

    공식: Σ min(text.count(bsnm_cmpnm), MAX_MENTIONS_PER_POST) × AGENT_SCORE_PER_MENTION

    Args:
        agent: brokers.RealEstateAgent 인스턴스

    Returns:
        float — 0.0 이상의 가산 점수
    """
    from django.contrib.contenttypes.models import ContentType
    from community.models import Post
    from interactions.constants import AGENT_SCORE_PER_MENTION, MAX_MENTIONS_PER_POST
    from interactions.models import Ribbon

    name = (agent.bsnm_cmpnm or '').strip()
    if not name:
        return 0.0

    # positive 판정된 Post 들의 PK 만 가져온다
    # Ribbon.reason 필드에 FastAPI 응답 label('positive'/'negative'/...) 저장됨
    post_ct = ContentType.objects.get_for_model(Post)
    positive_post_ids = (
        Ribbon.objects
        .filter(content_type=post_ct, reason='positive')
        .values_list('object_id', flat=True)
        .distinct()
    )
    if not positive_post_ids:
        return 0.0

    # 본문 풀스캔 — 글당 호명 카운트 cap 후 합산
    total_mentions = 0
    for content in Post.objects.filter(id__in=positive_post_ids).values_list('content', flat=True):
        if name in content:
            total_mentions += min(content.count(name), MAX_MENTIONS_PER_POST)

    return total_mentions * AGENT_SCORE_PER_MENTION


def calc_trust_score(avg_sentiment: Optional[float]) -> Optional[float]:
    """감정점수 평균(-1~+1) → 종합 신뢰점수 (0~100).

    별점 폐기(2026-05-26) 후: 별점 가중치 제거 → 감정점수만 사용.
    공식: trust = ((avg_sentiment + 1) / 2) × 100

    입력 None 이면 None 반환 (분석된 댓글이 없는 경우).
    """
    if avg_sentiment is None:
        return None
    return round(((avg_sentiment + 1) / 2) * 100, 1)
