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
from django.db.models.signals import post_save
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
            analyze_post_task.delay(instance.id)
            logger.info("Post #%s 감정분석 task 큐 등록", instance.id)
        except Exception as e:
            # Redis 다운 등 매우 드문 케이스 — Post 저장 자체는 살림
            logger.error(
                "자동 감정분석 task 등록 실패 (Post #%s): %s", instance.id, e
            )

    # 트랜잭션 커밋 후 큐 등록
    # → worker 가 즉시 Post 조회해도 DB 에 이미 있음 보장
    transaction.on_commit(enqueue)