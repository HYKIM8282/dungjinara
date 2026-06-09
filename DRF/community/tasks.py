"""Community 비동기 task — Post 저장 시 AI 감정분석 → Ribbon 자동 부여.

원칙 (sentiment/tasks.py 패턴 그대로 차용):
- task 는 sentiment.services.analyze_text() 를 감싸기만 (DRY — 로직 중복 X)
- 인자는 Post 인스턴스 X → post_id O (JSON 직렬화 가능한 PK만)
- FastAPI 일시 다운 등 외부 의존 실패 시 자동 재시도

호출:
    community/signals.py 에서 analyze_post_task.delay(post.id) 형태로 호출됨.

흐름:
    [Post 저장] → signals → .delay() → [Redis 큐]
        → [Worker가 꺼냄] → analyze_post_task(post_id)
        → Post 조회 → sentiment.services.analyze_text()
        → 점수(-1~+1) → Ribbon 5단계 매핑 → Ribbon row 생성 (GFK)
"""
import logging

from celery import shared_task
from django.contrib.contenttypes.models import ContentType

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────
# 점수 → Ribbon 단계 매핑 헬퍼 (3단계 통합본 — 2026-05-27)
# ─────────────────────────────────────────────────────────
# 역할: sentiment 분석 점수(-1~+1) → Ribbon 3단계(top/gem/rich) 또는 None.
# 영향: analyze_post_task 안에서만 사용.
# 단일 출처: interactions/constants.py RIBBON_LEVELS 의 임계값을 그대로 참조.
# 정책 (B안 엄격 — 2026-05-27 결정):
#   score <= 0 (음수 + 정확한 중립 0) → 리본 부여 안 함 (None 반환).
#   strictly positive (> 0) 인 글만 등급 부여.
#   "긍정 글에만 리본" 일관성. 피해사례 등 부정 카테고리는 다음 sprint.
# ─────────────────────────────────────────────────────────
def _score_to_ribbon_level(score: float) -> str | None:
    """sentiment score(-1~+1) → Ribbon ribbon_type ('top'/'gem'/'rich') 또는 None.

    score ≤ 0 → None  (리본 부여 안 함)
    score > 0 → RIBBON_LEVELS 임계값으로 매핑:
        score ≥ 0.9  → top  (최상위)
        score ≥ 0.7  → gem  (중간)
        score ≥ 0.5  → rich (최하위)
        score < 0.5  → None (리본 의미 보존 — 약한 점수엔 안 달기)
    """
    from interactions.constants import RIBBON_LEVELS

    if score <= 0:
        return None

    # RIBBON_LEVELS 는 내림차순(top → gem → rich)이라 앞에서부터 첫 매칭이 정답
    for key, _label, _svg, threshold in RIBBON_LEVELS:
        if score >= threshold:
            return key
    # rich 임계값(0.5) 도 못 넘는 약한 양수 score → 리본 없음.
    # (리본을 최소한으로만 부여 — 0 근처 글엔 안 달아 리본 가치 보존)
    return None


def _maybe_update_related_agent_ribbon(post):
    """🏢 Post.related_agent 가 있으면 그 agent 의 AgentRibbon 재계산.

    label(긍정/부정/중립) 무관 호출 — 부정 글이 추가되어 부동산 점수가
    떨어지는 것도 반영해야 정확한 종합 점수가 됨.

    한 부동산 재계산 실패가 다른 작업(글 본인의 Ribbon 생성)에 영향 주지 않도록 격리.
    """
    if not post.related_agent_id:
        return
    try:
        from sentiment.services import update_agent_ribbon
        update_agent_ribbon(post.related_agent)
        logger.info(
            "[AgentRibbon] Post #%s → related_agent #%s 점수 재계산 완료",
            post.id, post.related_agent_id,
        )
    except Exception as e:
        logger.warning(
            "[AgentRibbon] Post #%s → related_agent #%s 재계산 실패: %s",
            post.id, post.related_agent_id, e,
        )


@shared_task(
    bind=True,                      # self 인자 받기 (재시도/요청 정보 접근용)
    autoretry_for=(Exception,),     # 예외 시 자동 재시도 (FastAPI 일시 다운 등)
    retry_backoff=True,             # 1s → 2s → 4s 점점 늘림 (지수 백오프)
    retry_backoff_max=30,           # 최대 30초까지만 늘림
    retry_jitter=True,              # 같은 시각 폭주 방지 (랜덤 가산)
    retry_kwargs={"max_retries": 3},
)
def analyze_post_task(self, post_id: int):
    """Post 한 건을 비동기로 감정분석 + Ribbon 자동 부여.

    Args:
        post_id: community.Post 의 PK
                 (인스턴스 X — JSON 직렬화 불가)

    Returns:
        Ribbon.id (성공 시) 또는 None (Post 없음/분석 실패)
    """
    # 늦은 import — 앱 로딩 순서/순환 의존 방지
    from community.models import Post
    from interactions.models import Ribbon
    from sentiment.services import analyze_text

    # 1) Post 조회 — 작업 등록 후 삭제됐으면 재시도 의미 없음
    try:
        post = Post.objects.get(pk=post_id)
    except Post.DoesNotExist:
        logger.warning("Post #%s 가 사라짐 (재시도 안 함)", post_id)
        return None

    logger.info("[Celery] Post #%s 감정분석 시작", post_id)

    # 2) sentiment.services.analyze_text 호출 — 본문 텍스트만 넘김
    #    target_type/id 는 FastAPI 측 로깅·추적용
    result = analyze_text(
        text=post.content,
        target_type="post",
        target_id=post.id,
    )

    if result is None:
        logger.error("[Celery] Post #%s 분석 실패 (result=None)", post_id)
        return None

    # 중앙 저장소(SentimentResult) GFK 저장 — 댓글/리뷰와 동일 경로.
    # 글쓰기 점수(_calc_post_sentiment_part)가 이걸 읽어감. (DRY)
    from sentiment.serializers import SentimentResultSerializer
    sr = SentimentResultSerializer(data=result)
    if sr.is_valid():
        sr.save(target=post, method="ai", raw_response=result)
    else:
        logger.error("[Celery] Post #%s SentimentResult 검증 실패: %s", post_id, dict(sr.errors))


    # 3) 응답 dict 에서 필요한 값 추출 (없으면 안전 기본값)
    score = float(result.get("score", 0.0))
    label = result.get("label", "unknown")
    model_name = result.get("model_name", "")
    model_version = result.get("model_version", "")
    confidence = result.get("ai_probability")

    ribbon_type = _score_to_ribbon_level(score)

    logger.info(
        "[Celery] Post #%s 분석 완료: %s (score=%.2f) → %s",
        post_id, label, score, ribbon_type,
    )

    post_ct = ContentType.objects.get_for_model(Post)

    # 4) Ribbon GFK 부여 (B안 — score > 0 인 글에만)
    #    score ≤ 0 (부정/중립) → ribbon_type=None → 리본 부여 안 함.
    #    재분석에서 positive → negative 로 뒤집힌 경우 기존 리본 row 삭제 (정합성 유지).
    if ribbon_type is None:
        deleted, _ = Ribbon.objects.filter(
            content_type=post_ct,
            object_id=post.id,
            model_name=model_name,
        ).delete()
        if deleted:
            logger.info(
                "[Ribbon] Post #%s 재분석 결과 score=%.2f (≤0) — 기존 리본 %s개 삭제",
                post.id, score, deleted,
            )
        # 🏢 부정/중립 글이라도 명시적 매칭(Post.related_agent) 부동산은 점수 재계산
        #    부정 신호가 들어왔으니 부동산 점수가 떨어지는 게 정확한 동작.
        _maybe_update_related_agent_ribbon(post)
        # 부정/중립 글 → mention 가산은 의미 없음. 여기서 종료.
        return None

    #    unique_ribbon_per_target 제약: (content_type, object_id, ribbon_type, model_name)
    #    → model_name 까지 lookup 키로 두면 같은 모델 결과는 항상 1 row 만 유지
    try:
        ribbon, _created = Ribbon.objects.update_or_create(
            content_type=post_ct,
            object_id=post.id,
            model_name=model_name,
            defaults={
                "ribbon_type":   ribbon_type,
                "score":         score,
                "confidence":    confidence,
                "model_version": model_version[:20],  # Ribbon DB 스키마 max_length=20 호환 (마이그레이션 0008 미반영 추정 — sprint 후 정식 해결)
                "reason":        label,
                "is_manual":     False,
            },
        )
        logger.info(
            "[Ribbon] Post #%s 리본 %s: %s (score=%.2f)",
            post.id, "생성" if _created else "갱신", ribbon_type, score,
        )
    except Exception as e:
        logger.exception("[Ribbon] Post #%s 리본 생성 실패: %s", post.id, e)
        return None

    # 5) 긍정 글이면 본문에서 호명된 중개사들의 AgentRibbon 캐시 갱신
    #    호명 가산 자체는 sentiment/services.py 의 _compute_mention_bonus 가
    #    stateless 로 재계산하므로, 여기선 "어떤 agent 의 캐시를 다시 매길지" 만 알리면 끝.
    #    DRY: 호명 매칭 로직은 sentiment.services.find_mentioned_agents 단일 출처.
    if label == 'positive':
        from sentiment.services import find_mentioned_agents, update_agent_ribbon
        for agent in find_mentioned_agents(post.content):
            try:
                update_agent_ribbon(agent)
            except Exception as e:
                # 한 중개사 갱신 실패가 다른 중개사 / 메인 작업에 영향 주지 않도록 격리
                logger.warning(
                    "[Ribbon] Post #%s → agent #%s 캐시 갱신 실패: %s",
                    post.id, agent.id, e,
                )

    # 🏢 명시적 매칭(Post.related_agent FK)된 부동산 점수 재계산 — label 무관
    #    위 mention 가산(본문 호명) 과는 별도 경로 — 형이 글쓰기 모달에서 선택한 그 부동산.
    _maybe_update_related_agent_ribbon(post)

    return ribbon.id