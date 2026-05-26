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
# 점수 → Ribbon 단계 매핑 헬퍼
# ─────────────────────────────────────────────────────────
# 역할: sentiment 분석 점수(-1~+1) 를 글용 Ribbon 5단계 문자열로 변환.
# 영향: analyze_post_task 안에서만 사용.
# 주의: 임계값은 초기 단순 매핑 — 운영 데이터 보고 조정 필요.
# ─────────────────────────────────────────────────────────
def _score_to_ribbon_level(score: float) -> str:
    """sentiment score(-1~+1) → Ribbon level_N 문자열.

    매핑:
        score < -0.2       →  level_1 (하양 — 부정 강)
        -0.2 ≤ score < 0.2 →  level_2 (연파랑 — 약함/중립)
        0.2  ≤ score < 0.5 →  level_3 (중파랑 — 좋음)
        0.5  ≤ score < 0.8 →  level_4 (진파랑 — 더 좋음)
        0.8  ≤ score       →  level_5 (짙은파랑 — 최고)
    """
    if score < -0.2:
        return "level_1"
    if score < 0.2:
        return "level_2"
    if score < 0.5:
        return "level_3"
    if score < 0.8:
        return "level_4"
    return "level_5"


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

    # 4) Ribbon GFK 부여 — 같은 Post+모델 조합은 update (재분석 시 덮어쓰기)
    #    unique_ribbon_per_target 제약: (content_type, object_id, ribbon_type, model_name)
    #    → model_name 까지 lookup 키로 두면 같은 모델 결과는 항상 1 row 만 유지
    post_ct = ContentType.objects.get_for_model(Post)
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

    return ribbon.id