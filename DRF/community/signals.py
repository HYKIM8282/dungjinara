"""community 앱 시그널.

Post 저장 시 자동으로 감정분석 task 를 Celery 큐에 등록 (비동기).

원칙 (sentiment/signals.py 패턴 동일):
- 비동기 호출 — Post 저장 응답 즉시 반환 (블로킹 X)
- created=True 일 때만 (수정은 재분석 안 함 — 정책)
- transaction.on_commit() 으로 트랜잭션 커밋 후 큐 등록
  → worker 가 너무 빨라서 Post 조회 못 하는 race condition 방지

전체 흐름:
    [Post 저장] → [이 signal] → on_commit → [Redis 큐]
        → [Worker가 꺼냄] → community.tasks.analyze_post_task(post_id)
        → sentiment.services.analyze_text() → score
        → score → Ribbon level 매핑 → interactions.Ribbon GFK row 생성
"""
import logging

from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


@receiver(post_save, sender="community.Post")
def analyze_on_post_save(sender, instance, created, **kwargs):
    """Post 생성 시 자동 감정분석 task 를 Celery 큐에 등록 (비동기).

    Args:
        sender: Post 모델 클래스 (문자열로 lazy 참조 — 순환 의존 방지)
        instance: 저장된 Post 인스턴스
        created: True 면 신규 생성, False 면 수정
    """
    if not created:
        return  # 수정은 재분석 안 함 (sentiment 와 동일 정책)

    # 늦은 import — 앱 로딩 순서 보호 (tasks 가 다른 앱 import 할 수 있음)
    from .tasks import analyze_post_task

    def enqueue():
        try:
            result = analyze_post_task.delay(instance.id)
            # 뷰가 응답 meta 에 task_id 를 담아, 프론트가 task-status 를 폴링하게 함 (라이브 데모)
            instance._sentiment_task_id = result.id
            logger.info("Post #%s 감정분석 task 큐 등록 (task_id=%s)", instance.id, result.id)
        except Exception as e:
            # Redis 다운 등 매우 드문 케이스 — Post 저장 자체는 살림
            logger.error(
                "자동 감정분석 task 등록 실패 (Post #%s): %s", instance.id, e
            )

    # 트랜잭션 커밋 후 큐 등록
    # → worker 가 즉시 Post 조회해도 DB 에 이미 있음 보장
    transaction.on_commit(enqueue)


# ─────────────────────────────────────────────────────────
# 🎀 PostLike / PostBookmark 변동 시 AgentRibbon 점수 재계산 (2026-05-28 신규)
# ─────────────────────────────────────────────────────────
# 흐름:
#   [좋아요/북마크 추가·취소] → PostLike/PostBookmark post_save / post_delete
#       → 이 시그널 → instance.post.related_agent 가 있으면 그 부동산 점수 재계산
# 정책:
#   - PostView (조회수) 는 트래픽 많아 별도 시그널 두지 않음.
#     좋아요/북마크 클릭 시점에 view_count 도 함께 합산되므로 자연스럽게 반영됨.
#   - post_delete 도 받음 — 취소가 점수에 반영되어야 정확 (떨어지면 떨어지는 게 맞음)
#   - 동기 호출 — 가벼운 SQL 몇 개, ~50ms. 트래픽 늘면 Celery 로 전환 가능.
# ─────────────────────────────────────────────────────────

def _update_agent_for_post(post):
    """그 글의 related_agent 가 있으면 AgentRibbon 재계산 (안전 격리).

    실패해도 좋아요/북마크 저장 자체는 영향 받지 않음 — try/except 로 분리.
    """
    if not post or not post.related_agent_id:
        return
    try:
        from sentiment.services import update_agent_ribbon
        update_agent_ribbon(post.related_agent)
        logger.info(
            "[AgentRibbon] Post #%s → agent #%s 인터랙션 변동으로 재계산",
            post.id, post.related_agent_id,
        )
    except Exception as e:
        logger.warning(
            "[AgentRibbon] Post #%s → agent #%s 재계산 실패: %s",
            post.id, post.related_agent_id, e,
        )


@receiver(post_save, sender="community.PostLike")
@receiver(post_delete, sender="community.PostLike")
def update_agent_on_like_change(sender, instance, **kwargs):
    """좋아요 추가·취소 시 그 글의 부동산 점수 재계산."""
    _update_agent_for_post(instance.post)


@receiver(post_save, sender="community.PostBookmark")
@receiver(post_delete, sender="community.PostBookmark")
def update_agent_on_bookmark_change(sender, instance, **kwargs):
    """북마크 추가·취소 시 그 글의 부동산 점수 재계산."""
    _update_agent_for_post(instance.post)