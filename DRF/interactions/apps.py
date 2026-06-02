from django.apps import AppConfig


class InteractionsConfig(AppConfig):
    name = 'interactions'

    def ready(self):
        """앱 로드 완료 시 시그널 연결 (Comment.post_save → 자동 감정분석)."""
        from . import signals  # noqa: F401
