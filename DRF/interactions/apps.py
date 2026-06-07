from django.apps import AppConfig


class InteractionsConfig(AppConfig):
    default_auto_field = 'django.db.models.AutoField'   # ← 이 줄 추가
    name = 'interactions'

    def ready(self):
        """앱 로드 완료 시 시그널 연결 (Comment.post_save → 자동 감정분석)."""
        from . import signals  # noqa: F401
