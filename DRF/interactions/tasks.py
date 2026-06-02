"""interactions 비동기 task — 댓글(Comment) 저장 시 AI 감정분석 → SentimentResult 저장.

원칙 (community/tasks.py 패턴 그대로 차용):
- task 는 sentiment.services.analyze_text() 를 감싸기만 (DRY — 로직 중복 X)
- 인자는 인스턴스 X → comment_id O (JSON 직렬화 가능한 PK 만)
- FastAPI 일시 다운 등 외부 의존 실패 시 자동 재시도

데이터 분산 방지 (사용자 의도 "최적화된 위치"):
- 댓글 AI 긍정점수는 새 필드/테이블 X → 기존 sentiment.SentimentResult(GFK) 한 곳에 저장.
  Review·Post 와 동일한 중앙 저장소라, sentiment.services._pick_latest_per_target 가
  ContentType=Comment 로 그대로 읽어갈 수 있음.
- 향후: 댓글 점수를 AgentRibbon(부동산 종합점수)에 합산하려면
  sentiment/services.py 에 _calc_comment_sentiment_part 를 추가해 update_agent_ribbon 에서 호출.
  (좋아요/북마크 신호는 CommentLike/CommentBookmark 테이블에서 집계 — 형의 다음 단계)

흐름:
    [Comment 저장] → interactions/signals.py → on_commit → .delay() → [Redis 큐]
        → [Worker] → analyze_comment_task(comment_id)
        → Comment 조회 → sentiment.services.analyze_text()
        → 응답 검증 → SentimentResult GFK row 생성 (target=comment)
"""
import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,                      # self 인자 (재시도/요청 정보 접근용)
    autoretry_for=(Exception,),     # 예외 시 자동 재시도 (FastAPI 일시 다운 등)
    retry_backoff=True,             # 1s → 2s → 4s 지수 백오프
    retry_backoff_max=30,           # 최대 30초
    retry_jitter=True,              # 동시 폭주 방지 (랜덤 가산)
    retry_kwargs={"max_retries": 3},
)
def analyze_comment_task(self, comment_id: int):
    """댓글 한 건을 비동기로 감정분석 + SentimentResult 저장.

    Args:
        comment_id: interactions.Comment 의 PK (인스턴스 X — JSON 직렬화 불가)

    Returns:
        SentimentResult.id (성공 시) 또는 None (댓글 없음/분석 실패)
    """
    # 늦은 import — 앱 로딩 순서/순환 의존 방지
    from interactions.models import Comment
    from sentiment.serializers import SentimentResultSerializer
    from sentiment.services import analyze_text

    # 1) 댓글 조회 — 작업 등록 후 삭제됐으면 재시도 의미 없음
    try:
        comment = Comment.objects.get(pk=comment_id)
    except Comment.DoesNotExist:
        logger.warning("Comment #%s 가 사라짐 (재시도 안 함)", comment_id)
        return None

    logger.info("[Celery] Comment #%s 감정분석 시작", comment_id)

    # 2) FastAPI 호출 — 본문 텍스트만 넘김 (target_type/id 는 추적용)
    result = analyze_text(
        text=comment.content,
        target_type="comment",
        target_id=comment.id,
    )
    if result is None:
        logger.error("[Celery] Comment #%s 분석 실패 (result=None)", comment_id)
        return None

    # 3) 중앙 저장소(SentimentResult)에 GFK 로 저장 — analyze_review 와 동일 경로 (DRY)
    serializer = SentimentResultSerializer(data=result)
    if not serializer.is_valid():
        logger.error(
            "[Celery] Comment #%s 응답 검증 실패: %s",
            comment_id, dict(serializer.errors),
        )
        return None

    obj = serializer.save(target=comment, method="ai", raw_response=result)
    logger.info(
        "[Celery] Comment #%s 분석 완료: %s (score=%.2f) → SentimentResult #%s",
        comment_id, obj.label, obj.score, obj.id,
    )
    return obj.id
