"""interactions 앱 시그널.

Comment 생성/삭제 시 자동 처리 (모든 경로에서 일관):
  1) Post.comment_count 증감 — 뷰뿐 아니라 admin/shell/cascade 삭제까지 정합 유지
  2) 생성 시 감정분석 task 를 Celery 큐에 등록 (비동기)
  3) 삭제 시 그 댓글의 SentimentResult(GFK) 고아 제거

원칙 (community/signals.py 패턴 동일):
- 비동기 task 는 created=True 일 때만 (수정은 재분석 안 함 — Post/Review 정책 일치)
- transaction.on_commit() 으로 커밋 후 큐 등록 → worker race condition 방지
- count 증감은 같은 트랜잭션 안에서 F() 원자 업데이트 (동시성 안전)

⚠️ count/sentiment 를 뷰가 아닌 signal 에서 처리하는 이유:
  댓글이 UI(delete_comment) 외에 admin/shell/연쇄삭제(User·Post 삭제 → CASCADE)로
  사라져도 Post.comment_count 가 어긋나지 않게 하려는 것. (단일 출처 = signal)

전체 흐름(생성):
    [Comment 저장] → on_comment_created → Post.comment_count +1
        → on_commit → [Redis 큐] → interactions.tasks.analyze_comment_task
"""
import logging

from django.db import transaction
from django.db.models import F
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


def _adjust_post_comment_count(instance, delta):
    """댓글이 community.Post 를 대상으로 할 때만 그 글의 comment_count 를 delta 만큼 조정.

    GFK(content_type/object_id) 라 Post 외 대상(향후 Review 등)에는 영향 없음.
    늦은 import — interactions ↔ community 모듈 로드시점 순환 의존 방지.
    """
    from django.contrib.contenttypes.models import ContentType
    from community.models import Post

    post_ct = ContentType.objects.get_for_model(Post)   # Django 가 캐싱 → 쿼리 거의 없음
    if instance.content_type_id != post_ct.id:
        return  # Post 대상 댓글이 아니면 무시

    if delta > 0:
        Post.objects.filter(pk=instance.object_id).update(
            comment_count=F("comment_count") + 1
        )
    else:
        # 음수 방지 가드 — comment_count 가 0 이면 빼지 않음
        Post.objects.filter(pk=instance.object_id, comment_count__gt=0).update(
            comment_count=F("comment_count") - 1
        )


@receiver(post_save, sender="interactions.Comment")
def on_comment_created(sender, instance, created, **kwargs):
    """Comment 생성 시: Post.comment_count +1 + 감정분석 task 큐 등록."""
    if not created:
        return  # 수정은 카운트/재분석 모두 안 함

    # 1) 댓글수 캐시 +1 (Post 대상일 때만) — 트랜잭션 내 원자 업데이트
    _adjust_post_comment_count(instance, +1)

    # 2) 감정분석 task 큐 등록 (커밋 후) — 늦은 import 로 앱 로딩 순서 보호
    from .tasks import analyze_comment_task

    def enqueue():
        try:
            result = analyze_comment_task.delay(instance.id)
            # 뷰가 응답 meta 에 task_id 를 담아 프론트가 task-status 를 폴링하게 함 (Post 와 동일)
            instance._sentiment_task_id = result.id
            logger.info("Comment #%s 감정분석 task 큐 등록 (task_id=%s)", instance.id, result.id)
        except Exception as e:
            # Redis 다운 등 드문 케이스 — 댓글 저장 자체는 살림
            logger.error("자동 감정분석 task 등록 실패 (Comment #%s): %s", instance.id, e)

    transaction.on_commit(enqueue)


@receiver(post_delete, sender="interactions.Comment")
def on_comment_deleted(sender, instance, **kwargs):
    """Comment 삭제 시: Post.comment_count -1 + SentimentResult(GFK) 고아 제거.

    UI(delete_comment) 든 admin/shell/연쇄삭제든 동일하게 정합 유지.
    """
    # 1) 댓글수 캐시 -1 (Post 대상일 때만)
    _adjust_post_comment_count(instance, -1)

    # 2) 이 댓글에 붙은 SentimentResult(GFK) 정리 — GFK 는 CASCADE 가 자동 적용 안 됨
    from django.contrib.contenttypes.models import ContentType
    from sentiment.models import SentimentResult

    comment_ct = ContentType.objects.get_for_model(sender)  # Comment
    SentimentResult.objects.filter(target_type=comment_ct, target_id=instance.pk).delete()
